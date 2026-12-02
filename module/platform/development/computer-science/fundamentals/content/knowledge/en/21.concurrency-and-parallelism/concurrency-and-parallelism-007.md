# Deadlock, livelock, starvation và cách phân biệt triệu chứng

Một hệ thống học tập có bốn worker xử lý bài nộp. Có lúc tất cả worker đều dừng tại thao tác lấy khóa; có lúc các worker vẫn chạy, liên tục thử lại nhưng không bài nào được chấm; cũng có lúc hầu hết bài nộp hoàn thành bình thường trong khi **một bài cụ thể chờ mãi**. Cả ba trường hợp đều có triệu chứng «không tiến triển», nhưng nguyên nhân và cách sửa có thể hoàn toàn khác nhau:

- **Deadlock (bế tắc):** một nhóm tác vụ chờ lẫn nhau theo chu trình, không tác vụ nào trong nhóm có thể tự tiến tiếp nếu các điều kiện không thay đổi.
- **Livelock (bế tắc hoạt động):** các tác vụ vẫn thay đổi trạng thái hoặc phản ứng, nhưng sự phối hợp ấy liên tục khiến công việc cần hoàn thành **không tiến triển**.
- **Starvation (thiếu cơ hội thực thi/phục vụ):** một tác vụ liên tục không được cấp CPU, khóa hoặc tài nguyên cần thiết, **trong khi những tác vụ khác có thể vẫn tiến triển**.

Ba khái niệm cùng thuộc nhóm vấn đề **tính sống** (*liveness*) trong hệ thống đồng thời. Chúng không đồng nghĩa với race condition, không thể chỉ phân biệt bằng câu hỏi «CPU có cao không?» và không tự biến mất khi đổi từ thread sang process, từ mutex sang database, hoặc từ xử lý đồng bộ sang bất đồng bộ.

Bài thuộc chương **Đồng thời và song song** của học phần **COMPUTER_SCIENCE_FUNDAMENTALS**. Ta sử dụng tư duy về trạng thái, điều kiện chờ, đồ thị, bất biến, thuật toán lập lịch và độ phức tạp để phân tích hệ điều hành, thread, process, queue, API và giao dịch cơ sở dữ liệu. Các ví dụ Python/SQL có chú thích phạm vi sử dụng, ưu tiên mô phỏng có giới hạn để không cố ý treo môi trường học.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **concurrency** với **parallelism**, và **safety** với **liveness**.
2. Giải thích deadlock, livelock và starvation bằng **trạng thái, điều kiện chờ, vòng lặp xử lý và quyền truy cập tài nguyên**.
3. Vẽ **resource-allocation graph** và **wait-for graph**, giải thích vai trò của chu trình và các giả định về loại tài nguyên.
4. Phân tích bốn điều kiện Coffman, các chiến lược **ngăn ngừa, tránh, phát hiện và phục hồi deadlock**.
5. Chỉ ra vì sao retry «lịch sự» nhưng đối xứng có thể tạo livelock và vì sao **backoff có jitter**, phân xử hoặc ưu tiên có thể giúp.
6. Nhận diện starvation từ **scheduling không công bằng, khóa không bảo đảm thứ tự, ưu tiên, queue và tài nguyên bị chiếm giữ lâu**.
7. Phân biệt **priority inversion**, convoy, race, lost wakeup, chờ I/O và quá tải với ba hiện tượng chính.
8. Áp dụng các biện pháp: thứ tự khóa ổn định, critical section ngắn, timeout/deadline, hủy an toàn, fairness, admission control và idempotency.
9. Đọc thread dump, thông tin lock, wait-for graph, số liệu hàng đợi và log để **khoanh vùng triệu chứng theo đúng tầng**.
10. Thiết kế kiểm thử hồi quy cho các sự cố đồng thời trên thread, process, hệ thống phân tán và database.

## 1. Đồng thời, song song và sự tiến triển của chương trình

**Đồng thời** (*concurrency*) là cách tổ chức nhiều tác vụ có thể hoạt động và xen kẽ tiến triển trong cùng một khoảng thời gian. **Song song** (*parallelism*) là trường hợp các công việc thực sự được thực hiện đồng thời trên nhiều đơn vị thực thi, ví dụ nhiều lõi CPU.

Một CPU đơn lõi có thể luân phiên chạy hai thread, tạo concurrency nhưng không thực hiện cả hai chỉ thị CPU đúng cùng một lúc. Trên máy đa lõi, nhiều thread/process có thể thực hiện thật sự song song. Trong cả hai trường hợp, khi có tài nguyên chung, lịch xen kẽ có thể ảnh hưởng tính đúng và sự tiến triển.

### 1.1. Safety và liveness trả lời câu hỏi khác nhau

| Thuộc tính | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Safety** | Có điều **sai** nào xảy ra không? | Hai worker không ghi trùng một bản điểm do khóa duy nhất |
| **Liveness** | Điều **tốt** mong đợi có cuối cùng xảy ra không? | Bài nộp được xử lý xong khi đủ tài nguyên và điều kiện hợp lệ |
| **Fairness** | Mỗi tác vụ đủ điều kiện có được cơ hội phù hợp không? | Không có job thường bị bỏ đói mãi vì job ưu tiên cao |
| **Bounded response** | Hoàn tất có nằm trong giới hạn thời gian không? | API phản hồi trong deadline theo cam kết dịch vụ |

Một chương trình có thể bảo vệ dữ liệu **không bao giờ sai** bằng cách giữ khóa mãi, nhưng như vậy **không còn hữu ích**: safety có thể được duy trì một cách tầm thường trong khi liveness thất bại.

Ngược lại, một chương trình hoàn tất rất nhanh nhưng đếm điểm sai vì lost update thì có liveness về mặt chạy xong mà **không có safety** đối với nghiệp vụ.

### 1.2. Các giả định khi nói «cuối cùng sẽ xong»

Trong khoa học máy tính, một phát biểu liveness thường phụ thuộc vào giả định:

- Tác vụ được scheduler cấp cơ hội thực thi theo chính sách được xét.
- Tài nguyên cần thiết cuối cùng có thể sẵn sàng.
- Peer hoặc dịch vụ ngoài không hỏng vĩnh viễn nếu hợp đồng yêu cầu nó phản hồi.
- Không có luồng công việc mới liên tục chiếm hết nguồn lực mà không có chính sách công bằng.

Nếu mạng bị phân vùng mãi hoặc một worker chết và không có cơ chế khôi phục, «chờ rất lâu» không nhất thiết chứng minh deadlock trong nội bộ các mutex.

## 2. Ba khái niệm bằng một bảng đối chiếu

| Tiêu chí | Deadlock | Livelock | Starvation |
| --- | --- | --- | --- |
| Điều cốt lõi | Chờ theo chu trình hoặc trạng thái bế tắc không thể tự giải phóng | Trạng thái liên tục đổi nhưng không hoàn thành nhiệm vụ | Một tác vụ không nhận được cơ hội/tài nguyên dù có thể có tiến triển ở nơi khác |
| Các tác vụ liên quan | Một nhóm bị kẹt với nhau | Một nhóm tiếp tục phản ứng nhưng không tiến bộ hữu ích | Một hoặc một số tác vụ bị thiệt |
| Thread còn chạy CPU? | Thường không, nếu đang chặn trên lock; có ngoại lệ do polling | Thường vẫn có hoạt động, có thể tiêu CPU | Có thể có hoặc không; các tác vụ khác vẫn có thể chạy |
| Có giao hàng/kết quả cuối? | Nhóm bế tắc không tự hoàn tất | Không có tiến triển hữu ích cho nhóm liên quan | Những tác vụ khác có thể hoàn tất; tác vụ đó không |
| Dấu hiệu điển hình | A giữ L1 chờ L2; B giữ L2 chờ L1 | A/B liên tục nhường và đổi chiến lược đối xứng | Job cũ bị bỏ qua khi job mới ưu tiên cao đến mãi |
| Biện pháp trọng tâm | Phá chu trình chờ, tránh giữ-và-chờ, phát hiện phục hồi | Phá đối xứng, phân xử, backoff có jitter, tiến trình được bảo đảm | Fair scheduling, aging, FIFO/quotas, giới hạn giữ khóa |

**Quan trọng:** đây là mô hình so sánh **triệu chứng điển hình**, không phải một bộ luật phân loại chỉ từ biểu đồ CPU. Ví dụ livelock có thể ngủ theo backoff nên CPU thấp, còn deadlock được triển khai bằng busy-wait có thể làm CPU cao.

### 2.1. Ba kịch bản tối thiểu

**Deadlock:**

```text
Worker A: giữ khóa STUDENT, cần khóa COURSE
Worker B: giữ khóa COURSE, cần khóa STUDENT

A không nhả STUDENT trước khi lấy COURSE.
B không nhả COURSE trước khi lấy STUDENT.
→ Vòng chờ không tự được phá.
```

**Livelock:**

```text
A: Thấy B muốn dùng tài nguyên → nhường.
B: Thấy A muốn dùng tài nguyên → nhường.
A và B cùng thử lại theo cùng một nhịp.
Cả hai tiếp tục đổi trạng thái → không ai sử dụng được tài nguyên.
```

**Starvation:**

```text
Scheduler ưu tiên job P1, P2, P3... liên tục xuất hiện.
Job LOW đã chờ từ đầu nhưng không bao giờ được chọn.
Các job ưu tiên cao vẫn hoàn thành.
```

### 2.2. Từ «treo» chưa đủ để kết luận

Khi người vận hành nói «dịch vụ bị treo», cần hỏi thêm:

- **Bao nhiêu tác vụ không tiến triển?** Một job hay toàn bộ hệ thống?
- **Chúng có đang chờ khóa, I/O, queue hay chạy retry?**
- **Đồ thị phụ thuộc có chu trình không?**
- **Trạng thái được thay đổi liên tục hay đóng băng?**
- **Có một nhóm khác tiếp tục hoàn thành bình thường không?**

Không có các bằng chứng đó, kết luận ngay «deadlock» dễ dẫn đến sửa sai tầng.

## 3. Mô hình hóa tài nguyên và trạng thái chờ

Giả sử có hai worker và hai tài nguyên khóa:

- `W1`: worker chấm bài.
- `W2`: worker cập nhật thống kê.
- `L_A`: khóa bản ghi học viên.
- `L_B`: khóa bản ghi khóa học.

Để suy luận, ta cần phân biệt:

1. **Ai đang giữ tài nguyên nào?**
2. **Ai đang yêu cầu tài nguyên nào?**
3. **Khi được cấp tài nguyên, tác vụ có thể tiến tới bước nhả không?**

Một chuỗi chờ là mối quan hệ «muốn tiếp tục, A phải đợi B thực hiện một việc». Với mutex, đó có thể là đợi người giữ lock nhả; với message passing, có thể là đợi phản hồi từ một tiến trình; với database, có thể là đợi một transaction đang giữ row lock.

### 3.1. Resource-allocation graph

Trong **đồ thị cấp phát tài nguyên**:

- Đỉnh **tác vụ** đại diện cho worker/thread/process.
- Đỉnh **tài nguyên** đại diện cho lock hoặc đối tượng tài nguyên.
- Cạnh **tác vụ → tài nguyên**: tác vụ đang yêu cầu.
- Cạnh **tài nguyên → tác vụ**: tài nguyên đang được cấp cho tác vụ.

```mermaid
flowchart LR
    W1["Worker W1"] -->|"yêu cầu"| LB["Khóa L_B"]
    LB -->|"đang cấp cho"| W2["Worker W2"]
    W2 -->|"yêu cầu"| LA["Khóa L_A"]
    LA -->|"đang cấp cho"| W1
```

Trong đồ thị trên, mỗi khóa là **một đỉnh duy nhất**, với cạnh cấp phát và cạnh yêu cầu cùng đi qua đỉnh đó:

```text
W1 → L_B → W2 → L_A → W1
```

Đây là một **chu trình chờ**. Khi mỗi tài nguyên có đúng một instance, không ai tự nhả tài nguyên đang giữ và không có cơ chế hủy/thu hồi, chu trình đó là dấu hiệu deadlock.

### 3.2. Wait-for graph

**Đồ thị chờ tác vụ** bỏ các đỉnh tài nguyên và nối:

```mermaid
flowchart LR
    W1["W1 giữ L_A"] -->|"chờ W2 nhả L_B"| W2["W2 giữ L_B"]
    W2 -->|"chờ W1 nhả L_A"| W1
```

Khi một worker đợi lock độc quyền do worker khác giữ, cạnh `W1 → W2` diễn đạt «W1 không thể tiến vì W2 chưa nhả tài nguyên».

### 3.3. Chu trình có ý nghĩa theo giả định

- Với **một instance cho mỗi loại tài nguyên** và mô hình cấp phát thông thường, chu trình trong đồ thị tài nguyên là **điều kiện cần và đủ** của deadlock theo giả định chuẩn.
- Với **nhiều instance của cùng loại tài nguyên**, một chu trình có thể chỉ là **dấu hiệu nguy cơ**, không tự chứng minh deadlock; vẫn có thể còn instance khác được giải phóng.
- Với hệ thống phân tán, cần biết các cạnh đã được quan sát ở **cùng trạng thái logic** hay chưa; thu thập snapshot không nhất quán có thể tạo kết luận sai.

Do đó, phát hiện một chu trình chỉ là kết luận chắc chắn khi **mô hình tài nguyên, quyền giữ, quyền hủy và thời điểm quan sát** được định nghĩa rõ.

## 4. Bốn điều kiện Coffman của deadlock

Trong mô hình kinh điển cho các tài nguyên không được thu hồi tùy ý, deadlock yêu cầu đồng thời tồn tại bốn điều kiện:

1. **Mutual exclusion (loại trừ lẫn nhau):** ít nhất một tài nguyên chỉ được một tác vụ sở hữu tại một thời điểm.
2. **Hold and wait (giữ và chờ):** tác vụ đang giữ một số tài nguyên nhưng yêu cầu thêm tài nguyên khác.
3. **No preemption (không thu hồi cưỡng bức):** hệ thống không thể tự lấy lại tài nguyên đang do tác vụ sở hữu theo một cách hợp lệ mà không có hợp tác/khôi phục.
4. **Circular wait (chờ vòng):** tồn tại chuỗi tác vụ chờ tài nguyên do các tác vụ khác trong chuỗi giữ, nối thành vòng.

### 4.1. Ngăn deadlock bằng cách phá ít nhất một điều kiện

| Điều kiện | Cách phá hoặc giảm nguy cơ | Đánh đổi |
| --- | --- | --- |
| Mutual exclusion | Dữ liệu bất biến, chia sẻ chỉ đọc, kết quả theo phiên riêng | Không phù hợp với mọi cập nhật mutable |
| Hold and wait | Lấy tất cả khóa theo một giao thức, hoặc nhả rồi thử lại nếu thiếu khóa | Tăng thời gian giữ khóa hoặc phải retry |
| No preemption | Timeout, hủy transaction và rollback khi có khả năng phục hồi | Không phải tài nguyên nào cũng có thể thu hồi an toàn |
| Circular wait | Quy định **thứ tự khóa toàn cục** | Cần thống nhất thứ tự ở mọi nhánh mã |

**Lưu ý:** gọi `release` một mutex đang giữ mà chưa hoàn tất cập nhật có thể làm dữ liệu ở trạng thái hỏng. «Thu hồi cưỡng bức» chỉ là chiến lược hợp lệ nếu có cách **rollback/khôi phục bất biến**.

### 4.2. Bốn điều kiện giúp suy luận, không phải log chẩn đoán tự động

Một hệ thống có mutex, một API chờ và hai worker không tự đồng nghĩa cả bốn điều kiện đều đúng trong một chu trình cụ thể. Phải tìm được chuỗi chờ thực tế.

Ngược lại, deadlock có thể xuất hiện qua **message passing** hoặc giao dịch DB mà không được nhìn thấy trực tiếp bằng những mutex trong mã ứng dụng. Mấu chốt là **quan hệ phụ thuộc tài nguyên/điều kiện hoàn thành**, không phải tên API.

## 5. Ví dụ deadlock với hai mutex

Một lỗi thường gặp:

```python
# CHỈ LÀ MÃ GIẢ PYTHON: KHÔNG CHẠY TRỰC TIẾP.
#
# lock_student = threading.Lock()
# lock_course = threading.Lock()
#
# Thread A:
#     with lock_student:
#         with lock_course:
#             update_student_then_course()
#
# Thread B:
#     with lock_course:
#         with lock_student:
#             update_course_then_student()
#
# Nếu A giữ student còn B giữ course, cả hai sẽ chờ nhau.
```

### 5.1. Vết thực thi có thể gây deadlock

| Bước | Thread A | Thread B |
| --- | --- | --- |
| 1 | Lấy `lock_student` | Chưa chạy |
| 2 | Giữ `lock_student` | Lấy `lock_course` |
| 3 | Muốn `lock_course`, bắt đầu chờ | Giữ `lock_course` |
| 4 | Chờ B nhả `lock_course` | Muốn `lock_student`, bắt đầu chờ |
| 5 | Không thể vào critical section để nhả | Không thể vào critical section để nhả |

Hệ thống có thể vẫn còn CPU rảnh, hệ điều hành vẫn hoạt động và các process khác vẫn chạy; hai thread này vẫn **không thể tự hoàn thành** theo chương trình đã mô tả.

### 5.2. Deadlock không nhất thiết sử dụng 100% CPU

Khi các thread bị chặn trong primitive khóa của OS, chúng thường **không được scheduler cho chạy CPU để thử liên tục**. Một biểu đồ CPU thấp cùng với request treo lâu có thể phù hợp deadlock, nhưng cũng phù hợp chờ I/O hoặc queue rỗng.

### 5.3. Đừng cố tái tạo bằng cách treo môi trường học

Để học, nên phân tích trace, dựng đồ thị chờ hoặc dùng **acquire có timeout**. Không cần tạo hai thread không-daemon chờ vô hạn khiến chương trình thử nghiệm không thể kết thúc.

## 6. Cách phòng ngừa phổ biến: thứ tự khóa thống nhất

Nếu mọi đường cập nhật đều lấy `lock_student` **trước** `lock_course`, không thể có tình huống một thread giữ `lock_course` rồi chờ `lock_student` **theo cùng một quy tắc đó**.

```python
import threading

lock_student = threading.Lock()
lock_course = threading.Lock()

state = {"student_updates": 0, "course_updates": 0}


def update_both() -> None:
    # Mọi tác vụ cần CẢ HAI khóa đều lấy student rồi course.
    with lock_student:
        with lock_course:
            state["student_updates"] += 1
            state["course_updates"] += 1


if __name__ == "__main__":
    threads = [threading.Thread(target=update_both) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    print(state)
    # {'student_updates': 8, 'course_updates': 8}
```

### 6.1. Thứ tự phải được tuân thủ ở mọi nơi

Chỉ sửa một hàm không đủ nếu một hàm khác vẫn lấy `lock_course` trước `lock_student`. Một hướng hữu ích trong dự án lớn là **định nghĩa thứ hạng khóa**:

```text
RANK_STUDENT = 10
RANK_COURSE  = 20
RANK_REPORT  = 30

Quy tắc: mỗi thread chỉ lấy thêm khóa có rank lớn hơn khóa đang giữ.
```

Nếu mọi nhánh cần nhiều khóa đều tuân thủ thứ tự tăng nghiêm ngặt, **chu trình chờ tạo từ những khóa ấy sẽ bị loại trừ**. Tuy nhiên, quy tắc này chưa giải quyết các vòng chờ khác do callback, message, transaction hay tài nguyên ngoài phạm vi.

### 6.2. Cùng một khóa không được lấy hai lần tùy tiện

`threading.Lock` của Python **không phải khóa tái nhập**. Một thread đang giữ `Lock` rồi cố lấy lại chính `Lock` có thể tự deadlock. Nếu cần khóa tái nhập, `RLock` có ngữ nghĩa khác nhưng vẫn không sửa những vòng chờ giữa nhiều khóa.

Chỉ dùng `RLock` khi có lý do thiết kế rõ; nó có thể che cấu trúc gọi hàm phức tạp thay vì đơn giản hóa ranh giới critical section.

### 6.3. Phạm vi khóa nên ngắn

Không nên giữ mutex trong lúc:

- Gọi API mạng có thể timeout.
- Chờ một queue trống.
- Đợi người dùng nhập dữ liệu.
- Chạy tác vụ CPU rất lâu không cần bảo vệ state.

Nên chuẩn bị dữ liệu trước, lấy khóa trong khoảng ngắn cần cập nhật, rồi nhả; khi có nhiều tài nguyên cần cập nhật **nhất quán cùng lúc**, cần cân nhắc lại phạm vi phù hợp thay vì thu ngắn một cách làm sai bất biến.

## 7. Timeout giúp tránh chờ vô hạn, nhưng không tự sửa deadlock

Một thao tác lấy khóa có timeout có thể báo **không lấy được khóa trong khoảng cho phép**:

```python
import threading

lock = threading.Lock()


def bounded_update() -> bool:
    acquired = lock.acquire(timeout=0.2)
    if not acquired:
        return False

    try:
        # Thực hiện một cập nhật nhỏ khi đang giữ khóa.
        return True
    finally:
        lock.release()
```

Ở ví dụ này, timeout ngăn riêng lời gọi `acquire` chờ vô hạn; nó không bảo đảm công việc quan trọng cuối cùng được thực hiện.

### 7.1. Nếu đang giữ một khóa khác thì sao?

Nếu worker đã giữ `L1` rồi timeout khi chờ `L2`, nó phải **nhả `L1` trong đường lỗi phù hợp**, và nếu đã cập nhật một phần trạng thái thì phải **khôi phục hoặc hoàn tất theo hợp đồng**. Nếu chỉ trả lỗi mà giữ `L1` mãi, vấn đề có thể còn nghiêm trọng hơn.

### 7.2. Deadline khác timeout từng bước

Một request có deadline 2 giây có thể gọi:

```text
acquire lock: 1.5 giây
gọi DB:      1.5 giây
gửi response:0.5 giây
```

Nếu mỗi bước có timeout 2 giây độc lập, tổng thời gian có thể vượt deadline. Một cách thiết kế tốt hơn là quản lý **ngân sách thời gian còn lại** cho từng bước, trừ chi phí đã sử dụng.

### 7.3. Timeout là triệu chứng, chưa phải nguyên nhân

Một timeout khi lấy khóa có thể do:

- Deadlock thực sự.
- Một critical section dài.
- Scheduler chưa cấp CPU cho holder.
- Thiết bị lưu trữ/mạng khiến holder đang chờ.
- Starvation của người chờ.
- Hệ thống quá tải.

Do đó, báo cáo «lock timeout» nên đi kèm **ai giữ khóa, đang làm gì, thời gian chờ và các phụ thuộc khác**.

## 8. Tránh, phát hiện và phục hồi deadlock

Không có một phương pháp phù hợp tuyệt đối cho mọi hệ thống. Ta thường chia:

### 8.1. Prevention: thiết kế để không có đủ điều kiện hình thành

Ví dụ:

- Thứ tự khóa toàn cục.
- Tránh giữ khóa khi phải chờ dịch vụ ngoài.
- Giảm lượng state mutable dùng chung.
- Dùng transaction đúng phạm vi thay cho giữ mutex ứng dụng xuyên nhiều tác vụ.

Ngăn ngừa có thể đơn giản hóa lập luận, nhưng đôi khi làm giảm concurrency vì ép các tài nguyên phải được lấy cùng lúc.

### 8.2. Avoidance: chỉ cấp tài nguyên khi trạng thái còn an toàn

Một thuật toán kinh điển là **Banker’s algorithm**, giả định biết trước **nhu cầu tài nguyên tối đa** của các tác vụ, số tài nguyên còn sẵn và lượng đã cấp.

Trạng thái được gọi **an toàn** nếu tồn tại một thứ tự hoàn thành mà theo đó mỗi tác vụ có thể được cấp phần tài nguyên còn cần, hoàn tất và trả lại tài nguyên để tác vụ kế tiếp tiếp tục.

Đây là mô hình dạy học có giá trị về tránh deadlock, nhưng **khó áp dụng trực tiếp** cho nhiều dịch vụ thực vì nhu cầu tối đa hoặc thời điểm tài nguyên trở về không biết trước.

### 8.3. Detection: quan sát trạng thái chờ

Một hệ thống có thể:

1. Thu thập tài nguyên do ai sở hữu.
2. Thu thập yêu cầu nào đang chờ.
3. Dựng đồ thị chờ.
4. Tìm chu trình theo mô hình thích hợp.
5. Xác định những transaction/thread tham gia.

Đối với mô hình **một instance mỗi tài nguyên**, một thuật toán DFS với đánh dấu đang thăm có thể tìm chu trình trong `O(V+E)` theo số đỉnh `V` và cạnh `E` của đồ thị.

### 8.4. Recovery: chọn cách thoát khi deadlock đã hình thành

Trong hệ điều hành hoặc hệ quản trị cơ sở dữ liệu, phục hồi có thể gồm:

- Hủy một tác vụ/transaction làm **nạn nhân** để giải phóng tài nguyên.
- Rollback thay đổi chưa commit.
- Khởi động lại công việc có kiểm soát.
- Yêu cầu người vận hành khi không thể tự động khôi phục an toàn.

**Không được chỉ giải phóng khóa** khi đang có trạng thái chia sẻ nửa cập nhật. Cần xác định **rollback, tính nhất quán và idempotency của retry**.

### 8.5. Lỗi deadlock không đồng nghĩa dữ liệu đã bị hỏng

Một DB có cơ chế phát hiện deadlock có thể hủy một transaction và **rollback nó theo bảo đảm của DB**. Lúc đó các transaction khác có thể tiếp tục, và ứng dụng cần quyết định retry. Điều này khác với deadlock trong mã native giữ mutex nhưng đã sửa dữ liệu không có cơ chế rollback.

## 9. Livelock: hoạt động liên tục mà không hoàn thành

Livelock khác deadlock ở chỗ **tác vụ không bị đóng băng trong trạng thái chờ**. Nó liên tục quan sát, thay đổi quyết định, nhả rồi lấy lại, thử lại hoặc né nhau, nhưng những hoạt động ấy **không dẫn tới kết quả hữu ích**.

Hình ảnh quen thuộc là hai người đứng đối diện nhau trong hành lang hẹp: cả hai cùng bước sang trái để nhường, rồi cùng sang phải, cứ thế không ai đi qua.

### 9.1. Mô phỏng có số vòng hữu hạn

```python
def simulate_polite_livelock(rounds: int = 6) -> None:
    side_a = "left"
    side_b = "left"

    for round_no in range(1, rounds + 1):
        # Hai bên dùng đúng cùng quy tắc, cùng nhịp,
        # nên luôn chọn cùng phía và lại va nhau.
        collision = side_a == side_b
        print(round_no, side_a, side_b, "blocked" if collision else "pass")
        if not collision:
            return

        side_a = "right" if side_a == "left" else "left"
        side_b = "right" if side_b == "left" else "left"

    print("Không tiến triển trong", rounds, "vòng mô phỏng")


simulate_polite_livelock()
```

Đây là một **mô hình trạng thái xác định**, không phải chương trình hai thread thực sự. Nó mô tả đúng ý nghĩa: **mỗi vòng có hoạt động và chuyển trạng thái**, nhưng trạng thái mục tiêu «đi qua» không đạt được.

### 9.2. Trong hệ thống thật, livelock có thể là retry đối xứng

```text
Worker A thấy lock B đang bị giữ → nhả lock A và retry ngay.
Worker B thấy lock A đang bị giữ → nhả lock B và retry ngay.
Hai worker liên tục lặp ở cùng nhịp.
→ Thay trạng thái liên tục, nhưng không worker nào hoàn thành.
```

Không phải mọi `try_lock` thất bại nhiều lần đều là livelock. Nếu cuối cùng một worker thành công sau vài lượt, đó có thể chỉ là **contention** hoặc retry bình thường. Cần xem **xu hướng tiến triển hữu ích**.

### 9.3. Livelock không nhất thiết CPU cao

Nếu mỗi lần thử lại có `sleep` ngắn, hai worker có thể dùng ít CPU nhưng vẫn cùng thức dậy, cùng nhường và cùng thất bại. CPU thấp **không loại trừ livelock**.

## 10. Khắc phục livelock: phá đối xứng và giới hạn retry

Các chiến lược phổ biến:

1. **Phân xử/tie-breaker:** định danh worker hoặc rank tài nguyên quyết định ai nhường, ai tiếp tục.
2. **Backoff có jitter:** thời gian chờ khác nhau làm giảm khả năng các bên cứ va vào nhau ở cùng nhịp.
3. **Hàng đợi công bằng:** thay retry hỗn loạn bằng quyền vào có thứ tự.
4. **Timeout và ngân sách retry:** khi không còn tiến triển, báo lỗi có ngữ nghĩa thay vì thử mãi.
5. **Thiết kế giảm tranh chấp:** chia tài nguyên, giảm critical section, gộp thao tác hợp lệ.

### 10.1. Sửa mô phỏng hành lang bằng quy tắc bất đối xứng

```python
def choose_side(person_id: int) -> str:
    return "left" if person_id % 2 == 0 else "right"


side_a = choose_side(100)
side_b = choose_side(101)

print(side_a, side_b)  # left right
```

Trong mô hình đơn giản này, hai người có ID khác parity nên chọn khác phía. Đây **không phải** giao thức giao thông dùng được trong mọi tình huống; mục đích là chỉ ra **một quy tắc phân xử ổn định có thể phá đối xứng**.

### 10.2. Backoff có jitter

Một chính sách retry thường đặt khoảng chờ:

$$
d_k = \min(d_{\max}, d_0\cdot 2^k),
$$

sau đó chọn thời gian ngẫu nhiên trong khoảng cho phép hoặc áp dụng jitter phù hợp.

Ví dụ minh họa **tính thời gian**, không tự gửi request:

```python
import random


def retry_delay(attempt: int, base: float = 0.05, cap: float = 2.0) -> float:
    if attempt < 0:
        raise ValueError("attempt phải không âm")
    window = min(cap, base * (2 ** min(attempt, 30)))
    return random.uniform(0.0, window)


for attempt in range(4):
    print(attempt, retry_delay(attempt))
```

Jitter giúp các bên **ít đồng bộ lại cùng thời điểm** hơn; không bảo đảm tuyệt đối rằng mọi worker sẽ thành công. Nên giới hạn **số lần thử, tổng deadline và tốc độ truy cập tài nguyên**, đồng thời chỉ retry những lỗi thật sự retryable.

### 10.3. Retry có thể tạo thêm rủi ro

Nếu một yêu cầu ghi DB **đã commit nhưng client chưa nhận phản hồi**, retry không kiểm soát có thể tạo bản ghi trùng hoặc tác động lặp. Cần **idempotency key, giao dịch và cơ chế kiểm tra kết quả** theo hợp đồng. Sửa livelock bằng retry không được đánh đổi bằng sai dữ liệu.

## 11. Starvation: một tác vụ không được phục vụ dù nơi khác vẫn chạy

**Starvation** xảy ra khi một tác vụ đang muốn tiến tiếp nhưng liên tục bị những tác vụ khác chiếm tài nguyên/cơ hội thực thi theo chính sách hiện hành.

Starvation có thể xuất hiện ở:

- **CPU scheduling:** tác vụ ưu tiên thấp không được cấp CPU đủ lâu.
- **Lock acquisition:** một thread chờ khóa rất lâu vì các thread khác liên tục giành lại.
- **Queue scheduling:** job ở cuối hoặc nhóm ít ưu tiên không được chọn.
- **Network/DB pool:** một nhóm request liên tục lấy các slot giới hạn.
- **Reader–writer lock:** reader hoặc writer bị bỏ đói tùy chính sách ưu tiên của lock.

### 11.1. Scheduler luôn ưu tiên công việc mới

```python
def simulate_starvation(slots: int = 8) -> None:
    low_priority_job_waiting = True

    for slot in range(slots):
        high_priority_job = f"HIGH-{slot}"
        # Mỗi slot có thêm job mới ở mức ưu tiên cao;
        # scheduler luôn chọn high_priority_job.
        print("slot", slot, "chạy", high_priority_job)

    print("LOW vẫn chờ:", low_priority_job_waiting)


simulate_starvation()
```

Mô phỏng có giới hạn này chỉ chứng minh **cơ chế gây nguy cơ starvation**: nếu luồng job ưu tiên cao tiếp tục vô hạn, job thấp có thể không bao giờ được chọn. Nó không chứng minh mọi scheduler ưu tiên đều starvation; nhiều hệ thống có **aging, quota hoặc phân chia CPU** để bảo vệ công bằng.

### 11.2. Không cần cả hệ thống ngừng tiến triển

Một service có thể duy trì throughput 2.000 job/phút, nhưng job của một tenant bị chờ vài giờ vì tài nguyên luôn ưu tiên tenant khác. **Throughput toàn hệ thống cao không phủ nhận starvation của một nhóm.**

### 11.3. Starvation là thuộc tính theo tác vụ và chính sách

Cần chỉ rõ **ai** bị bỏ đói và **tiêu chí nào** chứng minh không được phục vụ. Một request mất 10 giây trong khi deadline là 100 giây có thể chỉ là chậm tạm thời; để kết luận starvation, cần bằng chứng về sự trì hoãn **không có giới hạn hoặc bất công kéo dài** trong điều kiện đáng lẽ được phục vụ.

## 12. Fairness: giải pháp cho starvation có nhiều mức

**Fairness** có thể được hiểu ở nhiều mức:

- **FIFO fairness:** yêu cầu đến trước được xét trước theo một hàng đợi xác định.
- **Bounded waiting:** mỗi yêu cầu đủ điều kiện chỉ phải chờ tối đa một số lượt/giới hạn theo giả định.
- **Proportional sharing:** phân chia CPU/quota theo trọng số.
- **Aging:** nhiệm vụ đợi lâu được tăng ưu tiên dần.
- **Work conservation:** không để tài nguyên rảnh khi có công việc đủ điều kiện chờ.

Những khái niệm này **không đồng nghĩa**. Một scheduler có thể work-conserving mà vẫn bỏ đói low-priority job.

### 12.1. Ví dụ FIFO queue ở cấp logic

```python
from collections import deque

pending = deque(["LOW", "HIGH-1", "HIGH-2", "HIGH-3"])

while pending:
    job = pending.popleft()
    print("process:", job)
```

Mỗi job xuất hiện một lần và xử lý hữu hạn sẽ đến lượt theo FIFO. Nhưng trong hệ thực:

- Job có thể được đưa vào queue ở các thời điểm khác nhau.
- Một job có thể chạy rất lâu và làm các job sau chờ.
- Nhiều worker có thể hoàn thành không theo thứ tự lấy việc.
- Retry, hoãn hoặc job phụ thuộc có thể làm thứ tự phục vụ phức tạp hơn.

FIFO giúp về **thứ tự nhận việc**, không tự bảo đảm deadline hoặc công bằng theo **thời gian CPU**.

### 12.2. Aging

Ví dụ một hệ thống cho ưu tiên tăng theo thời gian chờ:

$$
p_{\text{effective}}(t) = p_{\text{base}} + \alpha\cdot \text{wait}(t),
$$

với `α > 0` và cách giới hạn ưu tiên phù hợp. Khi job đợi lâu, nó dần cạnh tranh được với job mới có ưu tiên ban đầu cao hơn.

Đây là **mô hình minh họa**; cách triển khai phải tránh overflow, ưu tiên tăng vô hạn không kiểm soát và hiện tượng một lớp job khác bị bỏ đói.

### 12.3. Fair lock không mặc nhiên có trong mọi thư viện

`threading.Lock` không công bố một hợp đồng rằng **thread chờ lâu nhất luôn lấy được khóa trước**. Không nên tự khẳng định nó là FIFO chỉ vì một lần chạy quan sát đúng thứ tự.

Khi fairness là yêu cầu nghiệp vụ, cần dùng một primitive, cơ chế queue hoặc thuật toán có bảo đảm phù hợp **được tài liệu hóa**. Cũng cần cân nhắc hiệu năng: fairness mạnh có thể làm giảm throughput trong một số workload.

## 13. Priority inversion: hiện tượng liên quan nhưng không đồng nghĩa starvation

**Priority inversion** xảy ra khi một tác vụ ưu tiên cao bị trì hoãn bởi một tác vụ ưu tiên thấp, thường vì tác vụ thấp đang giữ tài nguyên mà tác vụ cao cần.

Ví dụ:

```text
LOW:    lấy mutex L, đang cập nhật trạng thái.
HIGH:   cần mutex L nên bị chặn.
MEDIUM: liên tục chiếm CPU vì có ưu tiên cao hơn LOW.
LOW:    không được chạy đủ để nhả L.
HIGH:   phải chờ dù có ưu tiên cao nhất.
```

Vấn đề gốc là **chuỗi phụ thuộc và chính sách scheduling**: HIGH chờ LOW nhả khóa, còn LOW thiếu cơ hội CPU vì MEDIUM.

### 13.1. Priority inversion không nhất thiết là deadlock

Nếu LOW cuối cùng được chạy, nhả khóa và HIGH tiếp tục, đó có thể là **trì hoãn do priority inversion** chứ không phải vòng chờ bế tắc.

Nếu trì hoãn kéo dài vô hạn, HIGH có thể chịu starvation theo một chính sách scheduling không phù hợp. Tên gọi cần dựa vào **quan hệ nguyên nhân cụ thể**, không chỉ biểu đồ latency cao.

### 13.2. Priority inheritance

Một số cơ chế mutex/scheduler hỗ trợ **priority inheritance**: khi HIGH chờ khóa do LOW giữ, LOW có thể tạm nhận ưu tiên đủ để được chạy và nhả khóa, giảm nguy cơ bị MEDIUM chen ngang.

Việc có hỗ trợ và hiệu lực thực tế phụ thuộc **OS, primitive, cấu hình và scheduler**. Không tự giả định một `threading.Lock` Python chung cung cấp priority inheritance.

### 13.3. Priority ceiling và phân đoạn critical section

Những hệ thống thời gian thực có thể dùng **priority ceiling protocol** hoặc các quy tắc khác để kiểm soát chặn ưu tiên. Với ứng dụng web thông thường, một bước đơn giản hơn là **không giữ khóa trong khi gọi mạng hoặc chờ I/O**, và đo thời gian giữ khóa.

## 14. Những triệu chứng gần giống nhưng không phải cùng lỗi

| Triệu chứng | Có thể là | Câu hỏi phân biệt |
| --- | --- | --- |
| Hai thread chờ nhau trên hai lock | Deadlock | Có chu trình wait-for không? |
| Nhiều lần lấy/nhả và retry không xong | Livelock | Có thay trạng thái nhưng không có commit/hoàn thành không? |
| Một job không bao giờ lấy được CPU/khóa | Starvation | Job khác có liên tục được phục vụ không? |
| Bộ đếm ít hơn số lần tăng | Race/lost update | Có read–modify–write không được đồng bộ không? |
| Consumer chờ dù producer đã gửi signal | Lost wakeup hoặc sai condition protocol | Điều kiện dữ liệu có được kiểm tra dưới lock, theo vòng while không? |
| Mọi request chậm vì một lock giữ quá lâu | Lock contention/convoy | Holder có đang thực sự chạy và tiến triển không? |
| Nhiều worker cùng thức dậy và tranh một job | Thundering herd | Có đánh thức quá nhiều bên cho một tài nguyên không? |
| API chờ network/DB không trả lời | I/O wait, partition, timeout hoặc bế tắc ở service khác | Có chu trình phụ thuộc hay chỉ có peer không phản hồi? |
| CPU 100%, throughput gần 0 | Busy spin, livelock, thuật toán nặng hoặc retry storm | CPU đang làm công việc nào, retry có thay trạng thái hữu ích không? |

**Nguyên tắc:** không phân loại chỉ bằng mức CPU, số thread hoặc cảm giác «treo». Phải xác định **điều kiện tiến triển của công việc**, quan sát **nơi chờ** và **kết quả hữu ích**.

## 15. Condition variable: tránh một dạng chờ vô hạn khác

Một **condition variable** được dùng để chờ một điều kiện về dữ liệu chung, ví dụ «queue có item», «tài nguyên đã sẵn sàng» hoặc «tác vụ đã kết thúc».

Người học thường gặp lỗi:

```text
Consumer: kiểm tra queue đang rỗng.
Producer: thêm item rồi phát notify.
Consumer: bắt đầu wait SAU khi notify đã xảy ra.
→ Consumer có thể chờ mãi nếu không có notify khác.
```

Đây là kiểu **lost wakeup** hoặc giao thức điều kiện chờ sai, không nhất thiết là deadlock có **chu trình giữ khóa**.

### 15.1. Kiểm tra predicate dưới cùng mutex

Một mô hình Python có thể sử dụng `Condition`:

```python
import threading
from collections import deque

condition = threading.Condition()
queue = deque()
closed = False


def producer() -> None:
    global closed
    with condition:
        queue.append("grade-submission-71")
        closed = True
        condition.notify_all()


def consumer() -> list[str]:
    completed = []
    with condition:
        while not queue and not closed:
            condition.wait()

        while queue:
            completed.append(queue.popleft())

    return completed


if __name__ == "__main__":
    worker = threading.Thread(target=producer)
    worker.start()
    print(consumer())  # ['grade-submission-71']
    worker.join()
```

Điểm cốt lõi:

- Kiểm tra `queue` và `closed` khi giữ mutex của condition.
- `wait` nhả mutex rồi chờ và lấy lại mutex theo cơ chế condition.
- Kiểm tra lại điều kiện trong **`while`**, không giả định thức dậy là có dữ liệu.
- Producer sửa trạng thái và thông báo theo cùng giao thức.

Đây là ví dụ **một producer/một consumer, một item**. Với nhiều item liên tục, cần lặp tiêu thụ đúng quy tắc đóng queue; danh sách `completed` và cách dừng phải được thiết kế cho khối lượng công việc thực tế.

### 15.2. Vì sao kiểm tra theo vòng lặp?

Một consumer có thể thức dậy khi:

- Có tín hiệu, nhưng consumer khác đã lấy item trước.
- Điều kiện đã đổi lại giữa lúc notify và lúc lấy khóa.
- Primitive cho phép thức dậy mà điều kiện chưa thật sự đúng (*spurious wakeup*).

Vì vậy, **predicate là nguồn sự thật**, không phải sự kiện `notify` tự nó.

### 15.3. Đừng đánh đồng `notify_all` với fairness

Đánh thức nhiều thread không đảm bảo thread chờ lâu nhất sẽ lấy được mutex trước. Nếu có quá nhiều consumer cùng cạnh tranh một item, `notify_all` còn có thể tạo hiệu ứng **thundering herd** và tăng chi phí.

## 16. Deadlock và chờ vòng trong chương trình bất đồng bộ

**Async/await** cho phép một tác vụ tạm nhường điều khiển khi chờ I/O hoặc tương tác với runtime. Nó **không tự loại bỏ vòng phụ thuộc logic**.

### 16.1. Hai coroutine chờ nhau

Mô hình:

```text
Task A chỉ hoàn thành sau khi thấy event B_done.
Task B chỉ hoàn thành sau khi thấy event A_done.

Không có task nào chủ động phát event của chính nó
trước khi điều kiện bên kia được thỏa mãn.
→ Hai task chờ vòng và không thể tự hoàn thành.
```

Điều này có thể diễn ra trên **một event loop, một thread, một CPU**. Concurrency không bắt buộc chạy song song trên nhiều lõi mới có thể deadlock.

### 16.2. Ví dụ Python async có timeout để không treo

```python
import asyncio


async def wait_for_other(
    name: str,
    other_done: asyncio.Event,
    my_done: asyncio.Event,
) -> str:
    await other_done.wait()
    my_done.set()
    return name + " finished"


async def demo() -> None:
    done_a = asyncio.Event()
    done_b = asyncio.Event()

    task_a = asyncio.create_task(
        wait_for_other("A", done_b, done_a)
    )
    task_b = asyncio.create_task(
        wait_for_other("B", done_a, done_b)
    )

    try:
        await asyncio.wait_for(
            asyncio.gather(task_a, task_b),
            timeout=0.1,
        )
    except asyncio.TimeoutError:
        print("Hai task không thể tự kích hoạt nhau")


asyncio.run(demo())
```

Đây là **deadlock ở mức điều kiện logic**, không phải bắt buộc có hai mutex. `wait_for` cho phép ví dụ kết thúc có kiểm soát bằng **cancellation** khi timeout. Một hệ thống thật phải kiểm tra các tài nguyên/transaction được giữ và cách xử lý cancellation; không chỉ nuốt lỗi timeout.

### 16.3. Tránh khóa bất đồng bộ qua lời gọi dài hoặc không kiểm soát

Một coroutine giữ `asyncio.Lock` rồi `await` một lời gọi có thể chờ chính một tác vụ khác cần khóa đó, tạo vòng phụ thuộc. Nếu phải giữ khóa qua `await`, cần chứng minh lời gọi không phụ thuộc ngược vào khóa đang giữ.

**Không nên dùng khóa thread và khóa async như thể hoàn toàn tương đương**: mỗi primitive có mô hình chờ và phạm vi áp dụng riêng. `asyncio.Lock` không phải mutex liên tiến trình.

### 16.4. Cancellation không phải rollback tự động

Nếu một coroutine đã cập nhật CSDL rồi bị hủy trước khi trả response, dữ liệu có thể đã commit. Deadline và cancellation cần được thiết kế cùng **tính nhất quán và idempotency**, đặc biệt khi yêu cầu có side effect.

## 17. Thread pool: bế tắc do chờ kết quả công việc cùng pool

Không cần hai mutex mới có deadlock. Một **thread pool có số worker hữu hạn** có thể bị bế tắc nếu các job đang chiếm hết worker lại chờ job khác **cũng chỉ có thể chạy trong chính pool đó**.

### 17.1. Một worker chờ công việc con

Đây là **mẫu sai để phân tích, không chạy trực tiếp**:

```python
# KHÔNG CHẠY: pool chỉ có 1 worker.
#
# from concurrent.futures import ThreadPoolExecutor
#
# def parent_job(pool):
#     child_future = pool.submit(lambda: 42)
#     return child_future.result()  # Chờ child chạy.
#
# with ThreadPoolExecutor(max_workers=1) as pool:
#     result = pool.submit(parent_job, pool)
#     print(result.result())
#
# Worker duy nhất đang chạy parent_job.
# child phải chờ worker trống.
# parent_job phải chờ child.
# → Vòng phụ thuộc không thể tiến triển.
```

### 17.2. Đồ thị phụ thuộc

```mermaid
flowchart LR
    P["Parent task đang giữ worker duy nhất"] -->|"chờ kết quả"| C["Child task chờ được chạy"]
    C -->|"cần một worker trống"| P
```

Điểm nghẽn là **số suất thực thi của pool**, không phải một khóa lập trình viên tự tạo.

### 17.3. Các cách sửa

- Không đợi một future cùng pool theo cách chiếm hết worker.
- Tổ chức công việc thành các bước nối tiếp không giữ worker trong lúc chờ.
- Dùng executor phù hợp và thiết kế tránh vòng chờ.
- Tăng worker **chỉ khi** cấu trúc phụ thuộc cho phép tiến triển và tài nguyên đủ; nếu tạo vòng chờ mới, tăng số worker không phải lời giải bền vững.
- Đặt deadline, quan sát queue depth và số worker đang bị chặn.

### 17.4. Starvation trong thread pool

Một thread pool không deadlock vẫn có thể khiến job ưu tiên thấp chờ rất lâu nếu queue hoặc scheduler luôn chọn những job khác. **Số worker đầy** và **queue không giảm** không đủ để phân biệt deadlock với overload hay starvation.

## 18. IPC và hai tiến trình chờ phản hồi lẫn nhau

Deadlock cũng xảy ra trong **inter-process communication (IPC)**:

```text
Process A: chờ B gửi "ready".
Process B: chờ A gửi "config".
Không ai gửi trước.
→ Hai bên cùng chờ vô hạn theo giao thức.
```

Đây là lỗi **thứ tự giao thức**, dù các tiến trình có không gian địa chỉ riêng và không chia sẻ mutex.

### 18.1. Sửa bằng một hợp đồng trao đổi rõ

```text
A: gửi config   ───► B: nhận config
A: chờ ready    ◄─── B: xác thực rồi gửi ready
A: gửi job      ───► B: xử lý job
A: nhận kết quả ◄─── B: gửi kết quả
```

Hợp đồng cần làm rõ:

- Bên nào gửi trước?
- Mỗi thông điệp gồm những trường nào?
- Nếu peer đóng kết nối hoặc gửi dữ liệu không hợp lệ, phải làm gì?
- Có deadline không?
- Có thể gửi nhiều request đồng thời không và ghép response bằng cách nào?

### 18.2. Pipe, socket và buffer có thể tạo vòng chờ

Một tiến trình con viết lượng lớn dữ liệu vào stdout pipe; parent đang chờ child kết thúc mà **không đọc stdout**; pipe đầy khiến child bị chặn khi ghi và không thể kết thúc. Đây là một **vòng chờ tài nguyên/tiến trình**.

Với Python `subprocess.Popen`, `communicate` là công cụ thường phù hợp để trao đổi qua pipe và chờ tiến trình con. Nhưng với output rất lớn, cần đọc theo luồng hoặc chuyển output vào tệp; giữ toàn bộ stdout trong bộ nhớ có thể gây vấn đề tài nguyên.

### 18.3. Shutdown cũng là một giao thức

Consumer chờ queue, producer đã kết thúc nhưng không gửi sentinel hoặc không đóng đầu ghi có thể làm chương trình chờ mãi. Trước khi gọi đó là deadlock, cần xác định **có phụ thuộc vòng thực sự** hay chỉ là **thiếu tín hiệu kết thúc/peer đã chết**.

Không phải mọi indefinite wait là circular deadlock.

## 19. Deadlock trong cơ sở dữ liệu

DB có cơ chế khóa, giao dịch và khả năng phát hiện deadlock tùy sản phẩm/cấu hình. Một mẫu cổ điển là hai transaction cập nhật các bản ghi theo **thứ tự ngược nhau**.

### 19.1. Mô phỏng trình tự giao dịch

Giả sử bảng:

```sql
CREATE TABLE course_progress (
    learner_id BIGINT NOT NULL,
    course_id BIGINT NOT NULL,
    completed_count INTEGER NOT NULL,
    PRIMARY KEY (learner_id, course_id)
);
```

Hai transaction muốn cập nhật hai bản ghi có định danh `A` và `B`:

```text
Transaction T1              Transaction T2
BEGIN                       BEGIN
UPDATE row A  (giữ A)
                            UPDATE row B (giữ B)
UPDATE row B  (chờ B)
                            UPDATE row A (chờ A)

T1 → T2 → T1: deadlock
```

Đây là **lịch thực thi khái niệm**; khả năng một câu SQL thực sự tạo row lock, mức khóa và thời điểm chặn phụ thuộc **hệ quản trị, isolation level, index, execution plan và cách cập nhật**. Không áp dụng một diễn giải khóa duy nhất cho mọi DB.

### 19.2. Database có thể tự phát hiện và chọn nạn nhân

Một DB có deadlock detector có thể hủy một transaction để giải phóng tài nguyên và cho transaction kia tiến tiếp. Ứng dụng nhận mã lỗi đặc thù (ví dụ một loại **deadlock victim**) và phải quyết định retry.

Điều này **không có nghĩa giao dịch bị hủy đã commit một nửa thành công**: hãy dựa vào bảo đảm rollback của engine và ranh giới giao dịch đang dùng.

### 19.3. Những cách giảm nguy cơ

1. Cập nhật bản ghi theo **thứ tự khóa ổn định** khi có thể.
2. Giữ transaction ngắn và tránh gọi mạng trong lúc giữ row locks.
3. Dùng index/phạm vi truy vấn phù hợp để giảm vùng khóa không cần thiết.
4. Dùng isolation level phù hợp hợp đồng tính nhất quán.
5. Bắt lỗi deadlock/transient cụ thể và **retry toàn bộ transaction** với deadline/backoff có giới hạn.
6. Đảm bảo side effect ngoài DB không bị lặp sai khi retry.

### 19.4. Retry đúng phạm vi giao dịch

Không nên chỉ thử lại **một câu UPDATE cuối** sau khi transaction đã bị DB đánh dấu rollback hoặc abort. Trong nhiều DB, cần **bắt đầu transaction mới** và thực hiện lại chuỗi thao tác theo hợp đồng.

Ví dụ giả mã:

```text
for attempt in 0..MAX_ATTEMPTS:
    BEGIN TRANSACTION
    try:
        đọc trạng thái cần thiết
        kiểm tra điều kiện nghiệp vụ
        cập nhật theo thứ tự nhất quán
        COMMIT
        return SUCCESS
    catch DEADLOCK_VICTIM:
        ROLLBACK / đóng transaction lỗi theo API
        nếu hết deadline: trả lỗi có ngữ nghĩa
        chờ backoff có jitter
        tiếp tục bằng TRANSACTION MỚI
```

**Không retry mù quáng lỗi validation, lỗi quyền hay lỗi lược đồ** như thể đó là deadlock tạm thời.

### 19.5. DB lock wait không tự chứng minh deadlock

Một transaction lâu vì đang chờ transaction khác nhả khóa có thể là **contention** hoặc xử lý lâu, chưa có vòng chờ. Cần dùng **deadlock report, lock/wait views, trace transaction** theo engine để xác định.

## 20. Distributed deadlock và hệ thống nhiều dịch vụ

Trong hệ thống phân tán, những phụ thuộc có thể đi qua **nhiều tiến trình, máy và dịch vụ**.

Ví dụ:

```mermaid
flowchart LR
    A["Service A giữ quyền cập nhật hồ sơ"] -->|"RPC chờ B"| B["Service B giữ quyền cập nhật khóa"]
    B -->|"RPC chờ A"| A
```

Nếu A không thể nhả quyền đang giữ khi chưa nhận B, còn B không thể nhả quyền đang giữ khi chưa nhận A, ta có **vòng chờ phân tán**. Một log đơn lẻ ở A chỉ cho thấy «RPC timeout», không đủ để nhận diện vòng.

### 20.1. Mạng mất kết nối khác deadlock

Nếu A đang chờ B nhưng B đã chết hoặc đường mạng bị phân vùng, A có thể chờ tới timeout. Không nhất thiết có B đang **chờ ngược** A. Đây có thể là **failure/partition**, không phải deadlock.

Trong hệ phân tán, không phải lúc nào ta cũng phân biệt được ngay một peer chậm và một peer đã chết từ một khoảng im lặng hữu hạn. Vì vậy cần **deadline, retry policy, health/failure detection và cơ chế khôi phục** phù hợp với mô hình lỗi.

### 20.2. Thu thập wait-for graph là bài toán khó hơn

Một detector phân tán có thể thấy:

- A báo đang chờ B ở thời điểm `t1`.
- B báo đang chờ A ở thời điểm `t2`.

Nếu giữa `t1` và `t2` một phụ thuộc đã được giải phóng, hai báo cáo có thể không cùng mô tả **một snapshot nhất quán**. Cần hiểu thời điểm, phiên bản và thuật toán phát hiện để tránh nhận diện chu trình giả.

### 20.3. Giao dịch dài xuyên RPC tăng rủi ro

Giữ khóa DB trong khi gọi một API khác rồi chờ kết quả có thể tạo chuỗi chờ khó kiểm soát. Nếu dịch vụ kia lại gọi ngược hoặc giữ khóa riêng, deadlock và timeout lan qua hệ thống.

Những chiến lược thiết kế:

- Giảm phạm vi transaction.
- Không giữ lock trong lúc chờ network khi có thể.
- Phân chia tác vụ qua message/queue và dùng trạng thái trung gian bền khi phù hợp.
- Dùng idempotency, version/fencing token để bảo vệ retry và worker cũ.

### 20.4. Saga/compensation không tự là transaction ACID toàn hệ thống

Một **saga** có thể tổ chức nhiều bước với các thao tác bù khi lỗi, nhưng bù không phải lúc nào cũng khôi phục chính xác như chưa từng có side effect. Ví dụ email đã gửi không thể «thu hồi» hoàn toàn chỉ vì một bước DB bị rollback.

Sửa deadlock bằng phân rã quy trình cần gắn với **mô hình nhất quán nghiệp vụ**.

## 21. Phân biệt deadlock với quá tải và chờ I/O

Một hệ thống có backlog lớn có thể không tiến triển nhanh vì **tốc độ đến vượt tốc độ xử lý**, chứ không phải deadlock.

Giả sử API nhận `λ=160` job/giây, worker xử lý tổng cộng `μ=120` job/giây. Trong mô hình tải đơn giản:

$$
\frac{dQ}{dt} \approx \lambda-\mu = 40\ \text{job/giây}.
$$

Sau 5 phút:

$$
\Delta Q \approx 40\cdot300 = 12\,000\ \text{job}.
$$

Nếu **worker vẫn hoàn tất đều 120 job/giây** thì hệ thống **vẫn có tiến triển**; vấn đề là backlog tăng và latency chờ queue không đáp ứng yêu cầu. Không nên gọi đây là deadlock.

### 21.1. Thời gian chờ queue và thời gian thực thi

Tách hai đại lượng:

- **Queue wait time:** từ lúc job được chấp nhận tới lúc worker bắt đầu xử lý.
- **Service time:** từ lúc worker bắt đầu tới lúc hoàn tất xử lý.

Nếu queue wait tăng nhưng service time ổn định, cần xem **năng lực xử lý, admission control, ưu tiên và fairness**. Nếu service time tăng vì lock contention hoặc I/O, phải điều tra ở bên trong worker.

### 21.2. Định luật Little

Trong một hệ thống **ổn định dài hạn** với phạm vi đo nhất quán:

$$
L=\lambda W,
$$

trong đó `L` là số công việc trung bình trong hệ thống, `λ` là throughput/tốc độ công việc dài hạn theo giả định áp dụng và `W` là thời gian công việc trung bình ở trong hệ thống.

Định luật này giúp liên hệ backlog/độ trễ khi hệ ổn định; nó **không tự chứng minh deadlock** và không được suy diễn máy móc với queue tăng không giới hạn.

### 21.3. Head-of-line blocking

Một job rất lâu nằm đầu queue có thể cản các job ngắn phía sau. Đây là **head-of-line blocking** và có thể tạo độ trễ đuôi cao dù không có vòng chờ.

Giải pháp có thể là tách queue theo lớp tác vụ, giới hạn thời gian xử lý, thêm worker, hoặc điều phối theo deadline — tùy yêu cầu công bằng và tính đúng.

## 22. Thu thập bằng chứng từ thread dump, wait state và lock

Khi ứng dụng có dấu hiệu bế tắc, nên thu thập **bằng chứng tại thời điểm lỗi** trước khi restart nếu điều đó an toàn và được phép.

### 22.1. Thread dump cho biết điều gì?

Tùy runtime, một dump có thể hiển thị:

- Stack trace của từng thread.
- Thread đang **RUNNABLE, WAITING, BLOCKED** hoặc các trạng thái khác.
- Vị trí gọi `acquire`, `join`, `wait`, đọc mạng hoặc chờ future.
- Lock đang giữ hoặc đang chờ, nếu công cụ hỗ trợ.

Không nên suy ra rằng `RUNNABLE` luôn đang dùng CPU 100% hoặc `WAITING` luôn là deadlock. Ngữ nghĩa trạng thái phụ thuộc runtime và OS.

### 22.2. Python: xem stack của các thread

Ví dụ công cụ thu thập thông tin tại chỗ trong **ứng dụng được bạn kiểm soát**:

```python
import faulthandler
import sys
import threading


def dump_thread_diagnostics() -> None:
    for thread in threading.enumerate():
        print(
            "thread:",
            thread.name,
            "ident:",
            thread.ident,
            "alive:",
            thread.is_alive(),
        )
    faulthandler.dump_traceback(
        file=sys.stderr,
        all_threads=True,
    )
```

Nên gọi hàm này từ một **đường quản trị/chẩn đoán có kiểm soát**. Đoạn mã cho thấy stack hiện tại; nó **không tự biết ai sở hữu mọi `threading.Lock`** và cũng không chứng minh có deadlock từ riêng stack trace.

### 22.3. Thread dump khác heap dump

**Thread dump** hướng tới luồng điều khiển và chờ; **heap dump** hướng tới đối tượng/bộ nhớ. Một hệ thống memory leak có thể làm GC hoạt động nhiều và latency tăng, nhưng đó là bài toán khác với chờ mutex vòng. Cần dùng công cụ đúng mục tiêu.

### 22.4. Không thu thập bằng cách chạy mã không tin cậy

Lệnh debug, công cụ tracing hoặc script chẩn đoán có thể cần quyền cao và truy cập dữ liệu nhạy cảm. Chỉ thực hiện trên hệ thống được cấp quyền, ghi nhận tác động hiệu năng và tránh đưa secrets/PII từ dump vào kênh log công khai.

## 23. Số liệu phân biệt các dạng mất tiến triển

Một bảng dashboard có thể theo dõi:

| Chỉ số | Dùng để nhận diện gì | Cảnh báo diễn giải |
| --- | --- | --- |
| `completed_jobs_per_sec` | Tiến triển hữu ích toàn hệ thống | Có thể che starvation của một nhóm |
| `oldest_job_wait_seconds` | Job chờ lâu nhất | Cao do overload, ưu tiên hoặc deadlock |
| `lock_wait_duration` | Thời gian chờ tài nguyên | Không tự phân biệt deadlock và contention |
| `lock_hold_duration` | Thời gian mỗi holder giữ khóa | Kéo dài có thể làm các tác vụ khác chờ |
| `retry_attempts_per_job` | Lặp lại khi tranh chấp/lỗi | Nhiều retry chưa chắc livelock |
| `state_changes_without_commit` | Hoạt động không tạo kết quả | Gợi ý livelock/retry storm |
| `per_tenant_wait_p99` | Fairness giữa nhóm công việc | Cần so sánh theo workload/priority |
| `thread_states` | Tỷ lệ blocked/waiting/runnable | Chỉ là snapshot |
| `DB_deadlock_count` | Deadlock được engine phát hiện | Phụ thuộc engine và cấu hình đo |
| `queue_depth` | Backlog và khả năng phục vụ | Độ sâu cao chưa đủ kết luận deadlock |

### 23.1. Dùng dấu vết tiến triển

Một job có thể có log:

```text
17:00:00 accepted job=9381
17:00:00 waiting lock_student
17:00:01 acquired lock_student
17:00:01 waiting lock_course
... không có completed/failed trong thời gian dài ...
```

Nếu một job khác có trace:

```text
17:00:00 acquired lock_course
17:00:01 waiting lock_student
```

thì có chứng cứ về vòng chờ. Cần gắn **định danh lock/tài nguyên và holder**, không chỉ chuỗi «waiting» chung chung.

### 23.2. Sử dụng phân phối thay vì chỉ trung bình

Trong starvation, phần lớn job có thể rất nhanh còn một số job chờ cực lâu. **Thời gian chờ trung bình** thường che các outlier. Nên xem p95/p99, maximum, độ tuổi job cũ nhất và phân phối theo tenant/priority.

### 23.3. CPU cao có thể do công việc hữu ích hoặc vô ích

Nếu CPU cao, cần phân biệt:

- Đang thực sự tính toán thuật toán phức tạp và sinh kết quả.
- Spin/busy-wait không có kết quả.
- Retry liên tục cùng một thao tác thất bại.
- GC hoặc logging chiếm phần lớn thời gian.

**Tỷ lệ kết quả hữu ích trên lượng công việc CPU** là một dấu hiệu chẩn đoán tốt hơn việc xem CPU một mình.

## 24. Sơ đồ quyết định khi dịch vụ «bị treo»

```mermaid
flowchart TD
    A["Có yêu cầu/job không hoàn thành?"] --> B{"Hệ thống vẫn có kết quả hữu ích?"}
    B -- "Có" --> C{"Một nhóm cụ thể chờ bất thường?"}
    C -- "Có" --> D["Nghi starvation, priority, queue hoặc phụ thuộc riêng"]
    C -- "Không" --> E["Kiểm tra SLA, backlog, contention và quá tải"]
    B -- "Không" --> F{"Các tác vụ có đổi trạng thái/retry?"}
    F -- "Có" --> G["Nghi livelock/retry storm; xem chu kỳ state"]
    F -- "Không" --> H["Xem stack, wait-for graph, I/O, peer và owner"]
    H --> I{"Có chu trình chờ không thể tự phá?"}
    I -- "Có" --> J["Nghi deadlock; xác thực mô hình/snapshot"]
    I -- "Không" --> K["Nghi I/O hang, peer chết, thiếu tín hiệu hoặc starvation"]
```

Sơ đồ giúp tổ chức điều tra, **không phải bộ phân loại tự động**. Hệ thống có thể có **deadlock ở một nhóm và starvation ở nhóm khác**, hoặc livelock cục bộ khiến toàn bộ queue tích tụ.

### 24.1. Thứ tự điều tra thực tế

1. **Định nghĩa tiến triển hữu ích:** commit, trả response, hoàn tất job, giải phóng lock?
2. **Xác định phạm vi ảnh hưởng:** tất cả hay một nhóm?
3. **Quan sát trạng thái chờ và mức hoạt động:** thread/queue/CPU/I/O.
4. **Tìm chu trình phụ thuộc:** lock owner, future, transaction, RPC.
5. **Đo thời gian chờ theo từng nhóm:** ai bị bỏ đói?
6. **Xem retry và chuỗi chuyển trạng thái:** có chạy vòng mà không commit?
7. **Xác định cơ chế phục hồi an toàn:** rollback, cancel, restart, failover?
8. **Lập kiểm thử tái hiện và quy tắc phòng ngừa.**

### 24.2. Khi nào không nên restart ngay?

Restart có thể làm mất **thread dump, wait-for snapshot và log trong bộ nhớ**; nhưng không nên trì hoãn phục hồi nếu hệ thống đang gây ảnh hưởng nghiêm trọng. Chính sách vận hành cần cân bằng **giữ bằng chứng** với **khôi phục dịch vụ**, ưu tiên thu thập nhanh dữ liệu quan trọng nếu được phép.

## 25. Case study A: deadlock giữa cập nhật hồ sơ và khóa học

Trong nền tảng học tập:

- API `enroll_student` cập nhật hồ sơ học viên rồi bản ghi khóa.
- Worker `update_course_stats` cập nhật thống kê khóa rồi hồ sơ học viên.

Giả sử cả hai cần khóa độc quyền hai tài nguyên.

### 25.1. Thiết kế ban đầu

```text
API:
    acquire(student_lock)
    acquire(course_lock)
    update enrollment
    release(course_lock)
    release(student_lock)

Worker:
    acquire(course_lock)
    acquire(student_lock)
    update statistics
    release(student_lock)
    release(course_lock)
```

Đây là giao thức nguy hiểm vì thứ tự ngược nhau. Nếu hai bên dừng ở lần acquire thứ hai, một wait-for cycle xuất hiện.

### 25.2. Chẩn đoán bằng log

```text
API:  acquired student_lock
WORK: acquired course_lock
API:  waiting course_lock
WORK: waiting student_lock
```

Sau khi xác nhận cả hai không có cơ chế nhả/timeout phù hợp, có đủ bằng chứng suy luận **deadlock**.

### 25.3. Sửa thiết kế

- Thống nhất lấy **student trước course** ở mọi đường cập nhật.
- Xem lại liệu có cần giữ đồng thời cả hai khóa không.
- Tránh chạy I/O dài trong critical section.
- Thêm timeout có recovery để phát hiện thay vì chờ vô hạn nếu chính sách cần.
- Viết test chạy hai luồng cập nhật đối nghịch nhiều lần và kiểm tra bất biến.

Nếu trạng thái nằm trong CSDL đa tiến trình, cần áp dụng nguyên lý này cho **transaction và trình tự truy vấn**, không chỉ mutex trong một tiến trình.

## 26. Case study B: livelock do worker cùng nhường

Hai worker cần đồng thời tài nguyên A và B. Nhóm phát triển không muốn deadlock nên dùng kiểu:

```text
Worker X:
  lấy A
  thử lấy B
  nếu thất bại: nhả A, retry ngay

Worker Y:
  lấy B
  thử lấy A
  nếu thất bại: nhả B, retry ngay
```

Cách này có thể tránh **chờ vòng bằng blocking lock** trong một số tình huống, nhưng có nguy cơ **livelock** nếu cả hai lặp đối xứng.

### 26.1. Trace đặc trưng

```text
t0: X lấy A, Y lấy B
t1: X thử B thất bại, Y thử A thất bại
t2: X nhả A, Y nhả B
t3: X lấy lại A, Y lấy lại B
t4: quay lại trạng thái t0
```

Nếu trace này lặp lại **rất nhiều lần mà không có kết quả hữu ích**, đó là một dấu hiệu livelock, không phải deadlock bị chặn.

### 26.2. Giải pháp hợp lý

- **Thứ tự khóa cố định** vẫn là giải pháp đơn giản nếu hai bên thật sự cần cả hai khóa.
- Có thể dùng **ngẫu nhiên hóa retry**, backoff và ngân sách thử lại.
- Nếu nghiệp vụ cần chỉ một worker thắng, dùng **hàng đợi/arbitrator** hoặc token sở hữu.
- Đo số lần retry và số lần commit, không chỉ CPU.

Không nên chọn tăng tốc độ retry để «thoát nhanh hơn»: hai bên có thể chỉ gây nhiều contention hơn.

## 27. Case study C: starvation khi chấm bài theo ưu tiên

Một queue có hai lớp job:

- `URGENT`: các bài thi đang diễn ra, ưu tiên cao.
- `NORMAL`: bài tập luyện tập, ưu tiên thường.

Scheduler luôn chọn `URGENT` trước `NORMAL`. Trong một đợt thi, `URGENT` liên tục xuất hiện.

### 27.1. Triệu chứng

```text
Throughput toàn hệ thống: ổn định, nhiều bài URGENT đã chấm.
NORMAL queue oldest age: tăng từ 2 phút lên 40 phút.
Một số job NORMAL: chưa từng được dispatch.
CPU worker: bận xử lý kết quả hợp lệ.
```

Đây là dấu hiệu **starvation của nhóm NORMAL**, không phải deadlock: nhiều job vẫn hoàn tất.

### 27.2. Cách sửa theo yêu cầu nghiệp vụ

- Dành **quota tối thiểu** cho NORMAL.
- Sử dụng weighted fair scheduling.
- Áp dụng aging: NORMAL chờ lâu dần được ưu tiên hơn.
- Tách pool khi cần cách ly tài nguyên.
- Đặt thời gian chờ tối đa theo SLA và admission control cho URGENT.

### 27.3. Kiểm tra đánh đổi

Khi dành tài nguyên cho NORMAL, độ trễ URGENT có thể tăng. Fairness không phải mục tiêu tuyệt đối tách khỏi nghiệp vụ; cần công bố **cam kết ưu tiên và giới hạn chờ** rồi kiểm thử bằng tải đại diện.

### 27.4. Theo dõi mỗi tenant

Ngay trong NORMAL, một tenant có thể gửi rất nhiều job khiến tenant khác ít job nhưng chờ lâu. Fairness nên được xem theo **tenant, người dùng hoặc nhóm ưu tiên** nếu đó là ranh giới nghiệp vụ cần bảo đảm.

## 28. Checklist thiết kế để tránh mất tiến triển

| Câu hỏi | Nếu câu trả lời là «chưa rõ» |
| --- | --- |
| Ai giữ mỗi tài nguyên và nhả nó khi nào? | Ghi rõ ownership/lifetime và đường cleanup |
| Có hàm nào lấy hai khóa theo thứ tự ngược nhau? | Thiết kế thứ tự khóa toàn cục |
| Có giữ khóa trong lúc chờ I/O/RPC/future không? | Giảm phạm vi khóa hoặc đổi giao thức |
| Có một task chiếm hết suất pool rồi chờ task khác cùng pool? | Thiết kế lại đồ thị phụ thuộc công việc |
| Retry có thay đổi điều kiện tiến triển hay chỉ lặp đối xứng? | Thêm phân xử, backoff/jitter, giới hạn retry |
| Có nhóm tác vụ nào không bao giờ được scheduler chọn? | Thêm fairness/quota/aging |
| Có deadline và đường hủy hợp lệ? | Thiết kế timeout cộng rollback/cleanup |
| Có thể retry sau commit mà response đã mất? | Xây idempotency/lookup by request_id |
| Các trạng thái chờ có thể quan sát được? | Bổ sung lock owner, job age, trace, wait metrics |
| Đã test concurrency dưới tải và lỗi chưa? | Tạo thử nghiệm có kiểm soát, không chỉ happy path |

### 28.1. Mục tiêu không phải «không bao giờ có chờ»

Chờ là **bình thường** trong đồng thời: một consumer chờ queue, một thread chờ mutex trong vài mili giây, một request chờ DB. Cần phân biệt:

- Chờ **có điều kiện giải phóng rõ và mức độ chấp nhận được**.
- Chờ quá lâu vì **contention hoặc overload**.
- Chờ vô hạn vì **chu trình phụ thuộc**.
- Hoạt động liên tục nhưng **không có tiến triển hữu ích**.
- Một nhóm **không được phục vụ công bằng**.

Thiết kế tốt không xóa mọi lần chờ, mà **kiểm soát và quan sát được các điều kiện để công việc có thể tiến triển**.

## 29. Kiểm thử tính sống và tránh để chính test bị treo

Kiểm thử tính đồng thời khác với test hàm thuần: lỗi phụ thuộc **lịch xen kẽ, thời điểm, tải và cơ chế runtime**. Một lần chạy thành công không chứng minh không có deadlock, livelock hoặc starvation.

### 29.1. Các mức kiểm thử

| Mức | Mục đích | Ví dụ |
| --- | --- | --- |
| Unit test | Kiểm tra giao thức và bất biến nhỏ | Thứ tự khóa, điều kiện dừng retry |
| Controlled scheduling | Ép các bước tương tác xảy ra theo thứ tự nguy hiểm | A giữ L1, B giữ L2 trước khi cả hai lấy khóa kế |
| Stress test | Chạy lặp nhiều lần, nhiều worker | Hàng nghìn lượt cập nhật đồng thời |
| Integration test | Gặp lock, transaction, queue thật | Hai giao dịch DB cập nhật ngược thứ tự |
| Fault injection | Làm một tác vụ crash, chậm hoặc mất phản hồi | Worker chết sau commit trước ACK |
| Soak test | Kiểm tra dài hạn dưới tải thực tế | Job wait p99/oldest age có tăng kéo dài không |

### 29.2. Test phải có timeout ở ngoài

Nếu unit test cố tái hiện deadlock thật, **không nên để thread không-daemon hoặc transaction treo vô hạn trong tiến trình chạy test chung**. Có thể:

- Mô phỏng đồ thị chờ và kiểm tra chu trình mà không cấp khóa thật.
- Chạy tiến trình test con trong một **deadline** và thu dump trước khi hủy.
- Dùng barrier hoặc event để ép interleaving, nhưng mọi thao tác chờ cần giới hạn.
- Dọn tài nguyên ở `finally` và có chính sách kiểm tra tiến trình con còn sống.

Chỉ một timeout do môi trường chậm không tự chứng minh deadlock; test cần thu **trace các trạng thái chờ** để giải thích nguyên nhân.

### 29.3. Test thứ tự khóa

Một cách kiểm tra phòng ngừa là thiết kế wrapper **ghi rank các khóa mà mỗi thread đang giữ** rồi từ chối thao tác lấy khóa có rank thấp hơn. Điều này phát hiện sai giao thức **ngay tại thời điểm gọi**, thay vì chờ crash.

Trong hệ thống nhiều thư viện, không nhất thiết kiểm soát được mọi lock bên ngoài. Vì thế, cần quan sát thực tế ở ranh giới API/DB và tránh giữ khóa của mình qua những callback không biết trước.

### 29.4. Test livelock

Tạo một kịch bản có hai worker liên tục gặp xung đột, đặt số lần retry tối đa và đo:

- Tổng số retry.
- Số lần thành công.
- Thời gian mỗi tác vụ tới khi có kết quả.
- Tỷ lệ CPU dành cho retry.

Nếu sửa bằng jitter/fairness, test cần xác nhận **đã có tiến triển trong điều kiện giả định**, không chỉ xác nhận `sleep` được gọi.

### 29.5. Test starvation

Giữ một luồng công việc ưu tiên cao liên tục rồi gửi một job ưu tiên thấp; đo thời gian tới khi nó được nhận. Nếu chính sách yêu cầu **bounded waiting**, phải kiểm tra giới hạn với tải đại diện và công bố những ngoại lệ hợp lệ.

Đo theo **nhóm/tenant và job cũ nhất**, không chỉ throughput toàn hệ thống.

## 30. Lập luận bằng trạng thái và đồ thị

Với hai tác vụ A, B và hai lock X, Y, một trạng thái có thể mô tả bằng:

$$
S=(\operatorname{owner}(X),\operatorname{owner}(Y),
\operatorname{wait}(A),\operatorname{wait}(B)).
$$

Ví dụ:

$$
S_1=(A,B,Y,X).
$$

Nghĩa là A sở hữu X và chờ Y; B sở hữu Y và chờ X. Nếu hai khóa không bị thu hồi và cả A/B không nhả khóa đang giữ trước khi lấy khóa còn thiếu, đây là **trạng thái deadlock**.

### 30.1. Deadlock là trạng thái không có chuyển tiếp hữu ích

Trong mô hình `S_1`, bước «A lấy Y» không thực hiện được vì B đang giữ Y; bước «B lấy X» cũng không được vì A đang giữ X. Không có tác vụ nào đi tới bước nhả khóa, nên **những chuyển tiếp liên quan tới việc hoàn thành** bị chặn.

### 30.2. Livelock là chu trình trạng thái có chuyển tiếp nhưng không đạt mục tiêu

Giả sử `P` là trạng thái «cả hai cùng né trái» và `Q` là «cả hai cùng né phải»:

```text
P --cùng đổi phía--> Q --cùng đổi phía--> P --...--> Q ...
```

Hệ thống vẫn có chuyển tiếp `P ↔ Q`, nhưng **không đi vào trạng thái mục tiêu** «một bên vượt qua». Khác deadlock, vòng chuyển tiếp vẫn xảy ra.

### 30.3. Starvation là tính chất của một đường thực thi dài hạn

Giả sử scheduler luôn phục vụ A:

```text
S0 --A--> S1 --A--> S2 --A--> S3 --A--> ...
                        B vẫn luôn muốn chạy
```

Toàn hệ thống tiến triển, nhưng **B không có bước của mình**. Sửa starvation không chỉ tìm chu trình khóa; cần thay **quy tắc chọn tác vụ** và bảo đảm công bằng phù hợp.

### 30.4. Vì sao ba hiện tượng đôi khi chồng lấp?

Một worker bị starvation không nhận CPU để nhả khóa, khiến các worker khác chờ rất lâu. Nếu những worker khác tạo vòng chờ khác, deadlock có thể tồn tại đồng thời. Hoặc hai worker livelock liên tục retry khiến queue dài và tác vụ ít ưu tiên bị starvation.

**Phân loại theo nguyên nhân và phạm vi**, không bắt buộc gán đúng một nhãn cho toàn bộ hệ thống.

## 31. Khi nào chọn mutex, queue, transaction hay không chia sẻ trạng thái?

Một số cách giảm nguy cơ ngay từ thiết kế:

### 31.1. Hàm thuần và dữ liệu bất biến

Nếu mỗi worker được cấp một bộ dữ liệu độc lập và trả một kết quả, có thể giảm phần lớn nhu cầu khóa:

```python
def compute_score(correct: int, total: int) -> float | None:
    if not 0 <= correct <= total:
        raise ValueError("Đầu vào sai miền")
    if total == 0:
        return None
    return correct / total
```

Hàm không cập nhật global state và có thể chạy trong nhiều worker với các đầu vào độc lập. Nhưng nó vẫn cần **đường ghi kết quả** được tổ chức đúng để tránh trùng hoặc lost update.

### 31.2. Message passing thay vì mutex toàn cục

Nếu một worker duy nhất là **chủ sở hữu** một bảng trạng thái, các worker khác có thể gửi message đến nó. Cách này giảm nhu cầu nhiều writer giành một lock trong bộ nhớ.

Đổi lại, owner có thể trở thành **điểm nghẽn**, queue cần backpressure và hệ thống cần xử lý owner crash.

### 31.3. Database transaction thay vì giữ mutex qua nhiều service

Khi dữ liệu bền vững nằm trong DB, cơ chế **khóa giao dịch, unique constraint và optimistic versioning** thường phù hợp hơn việc giữ một mutex Python dài xuyên request.

Tuy nhiên, DB cũng có deadlock, retry, isolation anomaly và throughput limit; phải hiểu hợp đồng của engine cụ thể.

### 31.4. Phân mảnh khóa và dữ liệu

Một khóa toàn hệ thống có thể được thay bằng **khóa theo khóa học/học viên** khi thao tác thật sự độc lập. Điều này giảm contention, nhưng phải kiểm tra những thao tác cần cập nhật **nhiều khóa cùng lúc** và tuân thủ thứ tự khóa.

**Nhiều khóa hơn** không mặc nhiên tốt hơn: nó có thể làm đồ thị chờ phức tạp và khó kiểm chứng hơn.

## 32. Bài tập tự luyện kèm đáp án gợi ý

### Bài 1 — Chọn đúng tên

Hai worker có tiến trình vẫn sống nhưng cả hai đang chờ mutex do bên kia giữ, không có timeout và không ai nhả khóa. Đó là deadlock, livelock hay starvation?

**Đáp án:** **deadlock**, do có chu trình chờ tài nguyên không thể tự giải phóng.

### Bài 2 — Đổi phía liên tục

Hai tác vụ cùng nhường tài nguyên, cùng thử lại rất nhanh; số lần thử tăng, không có kết quả thành công. Hiện tượng điển hình là gì?

**Đáp án:** **livelock**. Có hoạt động/chuyển trạng thái nhưng không tạo tiến triển hữu ích.

### Bài 3 — Một job không bao giờ đến lượt

Một queue luôn xử lý job HIGH đến liên tục. Job LOW đã nằm chờ một giờ; HIGH vẫn được hoàn tất đều. Đây có phải deadlock toàn hệ thống không?

**Đáp án:** không; đây là dấu hiệu **starvation** của LOW do chính sách ưu tiên, trong khi hệ thống vẫn tiến triển.

### Bài 4 — Điều kiện Coffman

Hãy kể tên bốn điều kiện cần trong mô hình deadlock tài nguyên cổ điển.

**Đáp án:** mutual exclusion, hold and wait, no preemption, circular wait.

### Bài 5 — Đồ thị chờ

A giữ L1 và chờ L2; B giữ L2 và chờ L3; C giữ L3 và chờ L1. Hãy vẽ các cạnh wait-for.

**Đáp án:** `A → B → C → A`. Nếu mỗi lock có một instance, không bên nào nhả lock đang giữ và không có cơ chế phục hồi, đây là chu trình deadlock.

### Bài 6 — Nhiều instance

Trong một resource-allocation graph có nhiều instance cùng loại, phát hiện chu trình có đủ để luôn kết luận deadlock không?

**Đáp án:** **không**. Cần biết số instance, trạng thái cấp phát và khả năng một bên khác hoàn tất/trả tài nguyên.

### Bài 7 — Sửa thứ tự khóa

Thread A lấy L1 rồi L2; B lấy L2 rồi L1. Hãy đề xuất một quy tắc ngăn deadlock do hai lock này.

**Đáp án:** mọi đường cần cả hai đều lấy **L1 trước L2** và nhả theo cách bảo đảm bất biến; không có đường lấy L2 rồi chờ L1.

### Bài 8 — Vì sao timeout chưa đủ?

Thread giữ L1, timeout khi chờ L2, rồi trả lỗi nhưng quên nhả L1. Chức năng timeout đã giải quyết vấn đề chưa?

**Đáp án:** chưa. L1 bị giữ, có thể khiến những tác vụ khác tiếp tục chờ. Đường lỗi cần **dọn dẹp/rollback** đúng hợp đồng.

### Bài 9 — Python GIL và deadlock

Một chương trình Python có GIL dùng hai `threading.Lock` lấy ngược thứ tự. GIL có tự ngăn deadlock không?

**Đáp án:** không. GIL không bảo đảm tránh chu trình chờ mutex của ứng dụng.

### Bài 10 — Async và thread

Hai coroutine cùng một event loop chờ event do coroutine kia phát, nhưng không coroutine nào phát trước. Có thể deadlock dù chỉ một thread không?

**Đáp án:** có, đây là **vòng phụ thuộc logic** trong hệ thống async.

### Bài 11 — Thread pool một worker

Một job chiếm worker duy nhất, tạo child job trên cùng pool rồi gọi `future.result()` và chờ. Vì sao có thể deadlock?

**Đáp án:** child cần worker trống, nhưng worker duy nhất bị parent chiếm và parent chờ child.

### Bài 12 — Mất wakeup

Consumer kiểm tra queue rỗng, producer phát notify, sau đó consumer mới wait. Tại sao consumer có thể chờ lâu dù item đã có?

**Đáp án:** điều kiện dữ liệu và thao tác wait không được phối hợp đúng dưới mutex, làm mất tín hiệu có ý nghĩa. Phải kiểm tra **predicate trong vòng while** theo giao thức condition.

### Bài 13 — Thời gian chờ khóa

Một lock mất 500 ms mới được cấp. Chỉ con số này có chứng minh deadlock không?

**Đáp án:** không. Có thể là critical section dài, scheduler trì hoãn, I/O hoặc contention. Cần biết **holder và đồ thị phụ thuộc**.

### Bài 14 — DB transaction

T1 cập nhật hàng A rồi B; T2 cập nhật B rồi A. DB chọn T2 làm deadlock victim và rollback. Ứng dụng nên retry thế nào?

**Đáp án:** kiểm tra mã lỗi đúng loại, bắt đầu **transaction mới** và thử lại toàn bộ phần việc an toàn với deadline/backoff; kiểm soát side effect và idempotency.

### Bài 15 — Priority inversion

LOW giữ mutex, HIGH chờ, MEDIUM liên tục chiếm CPU khiến LOW không thể nhả mutex. Đây là hiện tượng gì và một hướng giảm thiểu?

**Đáp án:** **priority inversion**; có thể dùng priority inheritance/ceiling trên hệ hỗ trợ, hoặc giảm thời gian giữ khóa và điều chỉnh scheduling.

### Bài 16 — Livelock và random jitter

Vì sao thêm cùng một thời gian `sleep(0.1)` cố định cho cả hai worker đối xứng có thể chưa hết livelock?

**Đáp án:** hai bên có thể vẫn thức dậy cùng nhịp. Backoff với jitter hoặc quy tắc phân xử giúp **phá đồng bộ**, cùng giới hạn retry.

### Bài 17 — CPU cao

CPU của dịch vụ 100%, số retry tăng, throughput gần bằng 0. Có chắc là livelock không?

**Đáp án:** chưa. Có thể là retry storm, busy spin, thuật toán CPU nặng hoặc GC; cần xem **chuỗi trạng thái, điều kiện thành công và kết quả hữu ích**.

### Bài 18 — Bounded waiting

Một lock cho phép FIFO theo hợp đồng. Có thể suy ra mọi request luôn hoàn tất trước 100 ms không?

**Đáp án:** không. FIFO nói về **thứ tự phục vụ**, không tự giới hạn thời gian giữ khóa, I/O hoặc scheduler.

### Bài 19 — Nguyên nhân starvation

Với workload ưu tiên cao đến liên tục, đề xuất hai biện pháp bảo vệ job thường.

**Đáp án:** aging, quota tối thiểu, weighted fair queue hoặc tách tài nguyên theo workload; lựa chọn dựa vào SLA.

### Bài 20 — Throughput cao nhưng job cũ chờ lâu

Dịch vụ xử lý đều 1.000 job/phút nhưng job của tenant B chờ hơn một giờ. Chỉ báo tổng throughput có đủ không?

**Đáp án:** không. Cần phân phối thời gian chờ theo **tenant/priority**, oldest-job age và số job B được dispatch; có thể là starvation.

### Bài 21 — Mạng phân vùng

Service A gọi B rồi timeout. B có thể đã chết hoặc không có đường mạng. Có tự kết luận deadlock phân tán không?

**Đáp án:** không. Cần chứng cứ về **vòng phụ thuộc**. Một timeout do mạng/peer không phản hồi chưa phải deadlock.

### Bài 22 — Tự kiểm tra code

Một callback thực hiện `with lock: response = requests.get(url)`. Nêu hai rủi ro và hướng cải thiện.

**Gợi ý:** giữ khóa trong lúc I/O làm thời gian chặn tăng; callback/peer có thể phụ thuộc ngược tạo vòng chờ. Có thể lấy snapshot và nhả khóa trước network, áp deadline và bảo vệ tính nhất quán khi áp kết quả.

### Bài 23 — Kế hoạch quan sát

Bạn có log `job_started` nhưng không có `job_completed` cho một số ID. Hãy nêu ít nhất bốn thông tin cần bổ sung để chẩn đoán.

**Gợi ý:** stack, trạng thái chờ, lock owner/lock rank, số lần retry, thời gian chờ, queue position, job/tenant/priority, DB transaction wait graph, RPC correlation/deadline và health của peer.

### Bài 24 — Thiết kế chức năng chấm bài

Nền tảng học tập cần xử lý bài thi ưu tiên cao và bài tập thường. Một số thao tác cập nhật cùng hai bảng `submission` và `course_progress`. Hãy nêu một cách phòng deadlock, một cách tránh starvation và một cách xử lý lỗi retry.

**Đáp án gợi ý:** cập nhật hàng/khóa theo thứ tự nhất quán và transaction ngắn; dùng quota/fair scheduling cho job thường; retry có giới hạn theo lỗi transient trong transaction mới kèm idempotency key để không ghi điểm hai lần.

## 33. Bảng kiểm chẩn đoán sự cố đang diễn ra

Khi nhận báo cáo «ứng dụng treo», ghi nhận có cấu trúc:

1. **Thời điểm và phạm vi:** bắt đầu lúc nào, tiến trình/host nào, tất cả hay một số tác vụ?
2. **Định nghĩa kết quả:** thao tác nào được coi là đã tiến triển hữu ích?
3. **Thread/task state:** blocked, waiting, runnable, polling hay đang xử lý CPU?
4. **Wait dependency:** ai đang chờ ai, khóa/transaction/future/RPC nào?
5. **Resource owner:** ai đang giữ lock, slot pool, phiên giao dịch hoặc file handle?
6. **Chu trình:** có vòng wait-for nhất quán với mô hình tài nguyên không?
7. **Retry loop:** có liên tục lấy/nhả và thất bại không, mức retry là bao nhiêu?
8. **Fairness:** một job/tenant/priority cụ thể có bị bỏ lại trong khi nhóm khác vẫn hoàn thành không?
9. **Critical section:** thời gian giữ khóa có vượt mức thường thấy không?
10. **Pool/queue:** queue depth, số worker bận/chờ, thời gian job cũ nhất?
11. **I/O:** mạng, DB, filesystem, DNS và peer health đang ra sao?
12. **Deadline:** timeout nào đã xảy ra, có bị xử lý nuốt lỗi không?
13. **Cơ chế phục hồi:** có thể rollback/hủy mà không phá bất biến không?
14. **Dữ liệu bền:** DB đã commit hay chưa, có nguy cơ retry trùng tác động không?
15. **Bằng chứng:** stack, dump, lock logs, transaction trace và request correlation ID?
16. **Kế hoạch kiểm thử:** có thể tái hiện trong môi trường kiểm soát mà không treo hệ thống thật không?

## 34. Bảng kiểm khi thiết kế mới chức năng đồng thời

1. **Sở hữu dữ liệu:** có thể tránh trạng thái mutable chia sẻ bằng message passing hoặc hàm thuần không?
2. **Khóa:** đã có thứ tự toàn cục và quy tắc xử lý khóa tái nhập?
3. **Thời gian giữ khóa:** có I/O/chờ future/await ở bên trong critical section không?
4. **Đồ thị công việc:** một job có chờ job khác chỉ có thể chạy ở cùng pool đang đầy không?
5. **Điều kiện chờ:** có dùng predicate trong vòng while với mutex/condition thích hợp không?
6. **Timeout:** có deadline tổng và đường cleanup/rollback?
7. **Retry:** có jitter, giới hạn thử lại và phân biệt lỗi tạm thời/vĩnh viễn?
8. **Idempotency:** một thao tác có thể được lặp do mất response hay crash không?
9. **Fairness:** job chờ lâu có được cơ chế aging, quota hoặc lịch phục vụ rõ?
10. **Ưu tiên:** có nguy cơ priority inversion và primitive OS hỗ trợ giảm thiểu không?
11. **Tài nguyên hữu hạn:** thread pool, DB pool, queue và CPU có giới hạn nào?
12. **Giao dịch:** khóa DB và transaction có thứ tự/trạng thái rõ?
13. **Khả năng quan sát:** có log lock wait, task state, retries, oldest wait và completed/sec?
14. **Kiểm thử:** có controlled interleavings, stress, test crash, overload và starvation?
15. **Tính tương thích:** cơ chế khóa và scheduler của runtime/OS có bảo đảm những gì?
16. **Bảo mật:** tránh để peer không tin cậy giữ tài nguyên bằng request không giới hạn?
17. **Khôi phục:** nếu phải hủy một worker, dữ liệu có an toàn và công việc có thể tiếp tục?
18. **Đơn giản:** có thể giảm số lock, số shared states và số phụ thuộc vòng thay vì thêm nhiều retry?

## 35. Tổng kết: ba hiện tượng, ba cách suy luận

**Deadlock** là vấn đề **quan hệ chờ và tài nguyên**: hãy tìm vòng chờ, xác định holder, thứ tự lấy khóa và khả năng rollback/giải phóng. **Livelock** là vấn đề **hoạt động không tạo tiến triển**: hãy tìm vòng thử lại, sự đối xứng, số lần retry và điều kiện thành công; phá đối xứng bằng phân xử hoặc backoff phù hợp. **Starvation** là vấn đề **công bằng và cơ hội phục vụ**: hãy xem từng job/tenant/priority, thời gian chờ dài nhất, cơ chế aging/quota và bảo đảm scheduler.

Ba hiện tượng cùng ảnh hưởng **liveness**, nhưng không thể phân biệt chắc chỉ từ CPU hoặc một lời báo timeout. Một lần chờ lâu có thể do contention hoặc I/O; một queue dài có thể do overload; một dịch vụ đang hoàn thành nhiều job vẫn có thể bỏ đói một nhóm; một hệ thống async một thread vẫn có thể deadlock.

Trước khi tối ưu hoặc tăng số worker, hãy dựng **mô hình trạng thái và đồ thị phụ thuộc**, chọn chỉ số **tiến triển hữu ích**, kiểm tra **bất biến dữ liệu và tính nhất quán giao dịch**, rồi áp dụng chiến lược phù hợp với nguyên nhân. Với nền tảng học tập có API, chấm bài, thống kê và DB, những nguyên tắc đó giúp vừa giảm lỗi «treo», vừa tránh việc sửa sự cố làm hỏng điểm hoặc nhân đôi kết quả.

**Ghi nhớ:** **deadlock = chờ vòng không tự tiến được; livelock = vẫn hoạt động nhưng không tiến bộ; starvation = một tác vụ thiếu cơ hội dù hệ thống có thể vẫn tiến triển**. Để chẩn đoán đúng, cần kết hợp **wait-for graph, thread/task state, retry trace, fairness theo nhóm và kết quả nghiệp vụ**, không chỉ xem CPU cao/thấp. Để phòng ngừa, ưu tiên **thứ tự khóa nhất quán, critical section ngắn, protocol chờ rõ, retry giới hạn, idempotency và cơ chế phục vụ công bằng**.
