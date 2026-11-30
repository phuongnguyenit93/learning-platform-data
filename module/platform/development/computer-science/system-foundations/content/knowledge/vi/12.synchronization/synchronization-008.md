# Phòng ngừa, tránh, phát hiện và phục hồi khi deadlock

Deadlock xảy ra khi một nhóm tiến trình hoặc luồng chờ tài nguyên theo vòng và không thể tự tiến triển. Trong bài trước, ta đã dùng bốn điều kiện Coffman cùng resource-allocation graph và wait-for graph để nhận diện tình trạng này. Bài học này tập trung vào cách thiết kế và vận hành hệ thống để **ngăn deadlock hình thành, tránh cấp phát dẫn đến trạng thái không an toàn, phát hiện deadlock đã xảy ra và phục hồi có kiểm soát**.

Bốn chiến lược thường được phân biệt như sau:

- **Prevention (phòng ngừa):** thiết kế để ít nhất một điều kiện Coffman không thể xảy ra.
- **Avoidance (tránh):** chỉ cấp tài nguyên nếu trạng thái sau cấp phát vẫn an toàn.
- **Detection (phát hiện):** cho phép deadlock có thể xảy ra, rồi tìm chu trình hoặc tập tiến trình bị kẹt.
- **Recovery (phục hồi):** phá chu trình bằng cách kết thúc tiến trình, thu hồi tài nguyên có thể preempt hoặc rollback công việc.

Các cách tiếp cận có chi phí và giả định khác nhau. Prevention thường dễ áp dụng cho khóa trong code; avoidance cần biết trước nhu cầu tài nguyên; detection cần theo dõi trạng thái; recovery có thể làm mất công việc đã thực hiện. Hệ điều hành, database và hệ phân tán thường kết hợp nhiều kỹ thuật.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt prevention, avoidance, detection và recovery.
- Chọn cách phá một trong bốn điều kiện Coffman để phòng ngừa deadlock.
- Áp dụng lock hierarchy và thứ tự lấy khóa nhất quán.
- Giải thích safe state, unsafe state và thuật toán Banker.
- Mô tả claim-edge algorithm cho tài nguyên một instance.
- Phát hiện deadlock bằng wait-for graph với một instance và ma trận tài nguyên với nhiều instance.
- Chọn thời điểm chạy deadlock detection và đánh giá chi phí.
- Phân tích các cách recovery: abort, preemption, rollback và checkpoint.
- Chọn victim dựa trên chi phí, độ ưu tiên và tiến độ đã thực hiện.
- Giải thích deadlock detection trong database và hệ phân tán.
- Phân biệt timeout với bằng chứng deadlock và hiểu vai trò của lease/fencing token.
- Xây dựng quy trình chẩn đoán, kiểm thử và giảm nguy cơ deadlock.

## 1. Bốn chiến lược xử lý deadlock

```mermaid
flowchart TD
    D[Quản lý tài nguyên và khóa] --> P[Prevention<br/>Phá một điều kiện Coffman]
    D --> A[Avoidance<br/>Chỉ cấp nếu trạng thái vẫn safe]
    D --> DET[Detection<br/>Tìm chu trình hoặc tập tiến trình kẹt]
    DET --> R[Recovery<br/>Abort, preempt hoặc rollback]
    P --> SAFE[Deadlock bị ngăn từ thiết kế]
    A --> SAFE
    R --> RUN[Hệ thống tiếp tục sau khi phá vòng chờ]
```

| Chiến lược | Thời điểm can thiệp | Câu hỏi chính | Đánh đổi |
|---|---|---|---|
| Prevention | Trước khi chạy hoặc khi thiết kế thứ tự khóa | Làm sao phá ít nhất một điều kiện Coffman? | Có thể giảm concurrency hoặc hiệu suất sử dụng tài nguyên |
| Avoidance | Trước mỗi lần cấp tài nguyên | Nếu cấp yêu cầu này, còn tồn tại thứ tự hoàn tất an toàn không? | Cần biết nhu cầu tối đa và kiểm tra trạng thái |
| Detection | Trong khi hệ thống chạy | Những tiến trình nào đang chờ vòng hoặc không thể hoàn tất? | Tốn chi phí theo dõi và phân tích |
| Recovery | Sau khi phát hiện | Làm sao giải phóng tài nguyên và giữ dữ liệu đúng? | Có thể hủy công việc, rollback hoặc cần chạy lại |

## 2. Prevention: phá ít nhất một điều kiện Coffman

Deadlock cổ điển cần đồng thời có mutual exclusion, hold and wait, no preemption và circular wait. Prevention chủ động thiết kế để ít nhất một điều kiện không thể xuất hiện.

### 2.1. Giảm mutual exclusion khi tài nguyên cho phép chia sẻ

Nếu tài nguyên có thể được chia sẻ an toàn, ta có thể loại bỏ nhu cầu độc quyền.

Ví dụ:

- Nhiều tiến trình có thể đọc cùng một bản dữ liệu bất biến.
- Một dịch vụ in có thể nhận yêu cầu vào hàng đợi spooler; tiến trình gửi lệnh không cần giữ độc quyền máy in trong toàn bộ thời gian chuẩn bị tài liệu.
- Dữ liệu có thể được cập nhật bằng immutable object và thay thế con trỏ nguyên tử thay vì khóa một cấu trúc lớn trong thời gian dài.

Không thể loại bỏ mutual exclusion với mọi tài nguyên. Một mutex bảo vệ cấu trúc dữ liệu mutable, thiết bị chỉ phục vụ một thao tác tại một thời điểm hoặc vùng trạng thái cần cập nhật nguyên tử vẫn có thể cần quyền sở hữu độc quyền.

### 2.2. Phá hold and wait

Có hai cách phổ biến:

1. **Yêu cầu tất cả tài nguyên cần thiết cùng lúc:** tiến trình chỉ bắt đầu khi đã nhận đủ tập tài nguyên cần dùng.
2. **Không giữ tài nguyên khi xin thêm:** trước khi yêu cầu tài nguyên mới, tiến trình phải nhả các tài nguyên đang giữ; sau đó lấy lại toàn bộ theo một quy trình có kiểm tra.

Ví dụ, một thao tác cần cả khóa tài khoản nguồn và tài khoản đích có thể lấy cả hai trước khi cập nhật. Nếu không lấy được đủ, nó nhả khóa đã lấy và thử lại sau.

Đánh đổi:

- Tiến trình có thể giữ tài nguyên chưa dùng, làm giảm utilization.
- Phải biết trước nhu cầu tài nguyên.
- Nếu nhả khóa rồi lấy lại, dữ liệu có thể đã thay đổi; cần kiểm tra lại điều kiện và không được tiếp tục bằng giả định cũ.
- Các tiến trình cần tập tài nguyên lớn có thể chờ lâu hơn.

### 2.3. Phá no preemption khi có thể thu hồi an toàn

Hệ thống có thể thu hồi tài nguyên nếu trạng thái của tiến trình được lưu và khôi phục an toàn. CPU là ví dụ: scheduler có thể preempt một tiến trình để chạy tiến trình khác. Một số thao tác transaction có thể rollback để nhả lock.

Nhưng không thể cưỡng bức lấy mọi tài nguyên:

- Lấy mutex khỏi luồng đang cập nhật cấu trúc dữ liệu có thể để lại dữ liệu ở trạng thái dở dang.
- Ngắt một thao tác thiết bị không hỗ trợ hủy có thể làm thiết bị hoặc giao thức mất đồng bộ.
- Thu hồi socket hoặc file descriptor trong khi code khác đang sử dụng cần cơ chế phối hợp rõ ràng.

Preemption chỉ an toàn khi tài nguyên và thao tác có cơ chế hủy, rollback hoặc phục hồi trạng thái.

### 2.4. Phá circular wait bằng thứ tự toàn cục

Đây là kỹ thuật phổ biến nhất cho nhiều mutex. Gán thứ hạng cố định cho từng khóa, rồi bắt buộc mọi luồng lấy khóa theo thứ tự tăng dần.

Ví dụ:

\[
Lock_A < Lock_B < Lock_C < Lock_D
\]

Nếu một luồng đã giữ `Lock_C`, nó không được xin `Lock_A` hoặc `Lock_B`. Mọi cạnh chờ chỉ đi từ khóa hạng thấp đến khóa hạng cao; không thể tạo vòng quay trở lại khóa thấp hơn.

```mermaid
flowchart LR
    A[Lock A<br/>rank 10] --> B[Lock B<br/>rank 20]
    B --> C[Lock C<br/>rank 30]
    C --> D[Lock D<br/>rank 40]
```

Ví dụ an toàn khi hai luồng cùng cần khóa A và B:

```c
void update_left(void) {
    pthread_mutex_lock(&lock_a);
    pthread_mutex_lock(&lock_b);
    /* Critical section dùng cả A và B. */
    pthread_mutex_unlock(&lock_b);
    pthread_mutex_unlock(&lock_a);
}

void update_right(void) {
    pthread_mutex_lock(&lock_a);
    pthread_mutex_lock(&lock_b);
    /* Cũng lấy A trước B. */
    pthread_mutex_unlock(&lock_b);
    pthread_mutex_unlock(&lock_a);
}
```

Nếu `update_left` và `update_right` chạy đồng thời, một luồng có thể phải chờ khóa A, nhưng không xuất hiện tình huống một luồng giữ A chờ B trong khi luồng kia giữ B chờ A.

### Duy trì lock hierarchy trong code lớn

- Đặt rank hoặc nhóm khóa trong tài liệu thiết kế.
- Dùng helper để lấy nhiều khóa theo thứ tự chuẩn.
- Không gọi callback hoặc plugin không kiểm soát khi đang giữ khóa nếu callback có thể lấy khóa khác.
- Ghi rõ hàm nào được phép gọi khi đang giữ mỗi loại khóa.
- Tuân thủ thứ tự trong cả error path, exception path và cleanup.
- Khi khóa được tạo động, dùng ID thứ tự ổn định; không dựa vào phép so sánh con trỏ không được định nghĩa rõ trong ngôn ngữ.

## 3. Thử khóa và nhả khi không lấy đủ tài nguyên

Một kỹ thuật khác là thử lấy khóa không chặn. Nếu không lấy được khóa thứ hai, luồng nhả khóa đã lấy rồi thử lại sau một khoảng thời gian hoặc backoff ngẫu nhiên.

Pseudocode:

```text
repeat:
    lock(A)
    if try_lock(B) succeeds:
        critical_section(A, B)
        unlock(B)
        unlock(A)
        break

    unlock(A)
    backoff_with_jitter()
```

Cách này tránh việc một luồng giữ A trong khi chờ B. Tuy nhiên, nếu các luồng liên tục va chạm và cùng nhả khóa, chúng có thể rơi vào **livelock** hoặc starvation. Backoff ngẫu nhiên, hàng đợi công bằng và giới hạn số lần thử có thể giảm vấn đề nhưng cần đo kiểm trong workload thực tế.

`try_lock` không tự động bảo đảm chương trình không deadlock: code có thể giữ các tài nguyên khác, gọi hàm chặn hoặc có chu trình ở cấp hệ thống lớn hơn. Phải phân tích toàn bộ tập tài nguyên mà thao tác nắm giữ.

## 4. Avoidance: chỉ cấp phát khi trạng thái còn an toàn

Avoidance không cấm mọi tình huống giữ và chờ. Thay vào đó, trước khi cấp thêm tài nguyên, hệ thống kiểm tra xem sau cấp phát có còn tồn tại ít nhất một thứ tự cho phép tất cả tiến trình hoàn tất hay không.

### Safe state và unsafe state

- **Safe state:** tồn tại một chuỗi hoàn tất mà ở mỗi bước, tiến trình tiếp theo có thể nhận đủ tài nguyên còn cần, hoàn thành và trả tài nguyên.
- **Unsafe state:** không tìm được chuỗi hoàn tất theo nhu cầu tối đa đã khai báo. Unsafe không đồng nghĩa deadlock đã xảy ra; nó có nghĩa hệ thống không còn bảo đảm tránh deadlock với mọi yêu cầu tối đa có thể xảy ra.
- **Deadlock state:** một tập tiến trình thực sự bị kẹt, không tiến trình nào trong tập có thể nhận đủ tài nguyên để tiếp tục theo mô hình đã xét.

```mermaid
flowchart TD
    S[Trạng thái hiện tại] --> REQ[Yêu cầu thêm tài nguyên]
    REQ --> TEMP[Cấp phát giả định]
    TEMP --> CHECK[Chạy safety check]
    CHECK -->|Có safe sequence| GRANT[Chấp nhận cấp phát]
    CHECK -->|Không có safe sequence| ROLLBACK[Hoàn tác cấp phát giả định]
    ROLLBACK --> WAIT[Tiến trình chờ]
```

### Banker’s algorithm

Banker’s algorithm là thuật toán avoidance kinh điển cho nhiều loại tài nguyên có số instance hữu hạn. Mỗi tiến trình phải khai báo trước nhu cầu tối đa của nó.

Các cấu trúc dữ liệu:

- `Available[j]`: số instance còn rảnh của loại tài nguyên j.
- `Allocation[i][j]`: số instance loại j đang cấp cho tiến trình i.
- `Max[i][j]`: nhu cầu tối đa tiến trình i khai báo.
- `Need[i][j] = Max[i][j] - Allocation[i][j]`: số instance tiến trình i còn cần.

### Safety algorithm

1. Đặt `Work = Available`.
2. Đặt `Finish[i] = false` cho mọi tiến trình chưa hoàn tất; có thể đặt true cho tiến trình không giữ tài nguyên theo cách triển khai chuẩn.
3. Tìm tiến trình i có `Finish[i] = false` và `Need[i] <= Work` với mọi loại tài nguyên.
4. Giả sử i hoàn tất, trả tài nguyên đang giữ: `Work = Work + Allocation[i]`; đặt `Finish[i] = true`.
5. Lặp bước 3–4. Nếu mọi tiến trình đều Finish, trạng thái safe; nếu còn tiến trình không thể chọn, không tìm được safe sequence.

### Xử lý một request mới

Với request `Request[i]`:

1. Nếu `Request[i] > Need[i]`, tiến trình đã yêu cầu vượt nhu cầu tối đa khai báo; request không hợp lệ.
2. Nếu `Request[i] > Available`, hiện chưa đủ tài nguyên; tiến trình phải chờ.
3. Nếu đủ, cấp phát giả định: trừ Available, cộng Allocation và trừ Need.
4. Chạy safety algorithm.
5. Nếu trạng thái mới safe, giữ cấp phát; nếu unsafe, hoàn tác thay đổi giả định và để tiến trình chờ.

## 5. Ví dụ Banker’s algorithm

Có ba loại tài nguyên A, B, C và năm tiến trình P0–P4. Trạng thái hiện tại:

| Tiến trình | Allocation (A,B,C) | Max (A,B,C) | Need (A,B,C) |
|---|---|---|---|
| P0 | (0,1,0) | (7,5,3) | (7,4,3) |
| P1 | (2,0,0) | (3,2,2) | (1,2,2) |
| P2 | (3,0,2) | (9,0,2) | (6,0,0) |
| P3 | (2,1,1) | (2,2,2) | (0,1,1) |
| P4 | (0,0,2) | (4,3,3) | (4,3,1) |

Giả sử:

\[
Available=(3,3,2)
\]

Một safe sequence là `P1 → P3 → P4 → P0 → P2`:

| Bước | Work trước | Tiến trình có Need ≤ Work | Work sau khi hoàn tất và trả Allocation |
|---|---|---|---|
| 1 | (3,3,2) | P1: Need (1,2,2) | (5,3,2) |
| 2 | (5,3,2) | P3: Need (0,1,1) | (7,4,3) |
| 3 | (7,4,3) | P4: Need (4,3,1) | (7,4,5) |
| 4 | (7,4,5) | P0: Need (7,4,3) | (7,5,5) |
| 5 | (7,5,5) | P2: Need (6,0,0) | (10,5,7) |

Vì có một thứ tự hoàn tất cả năm tiến trình nên trạng thái ban đầu safe. Nếu một request mới làm mất mọi safe sequence, Banker’s algorithm không cấp request đó ngay cả khi tài nguyên hiện còn đủ về mặt số lượng.

### Hạn chế của Banker’s algorithm

- Khó biết trước nhu cầu tối đa thực tế của mọi tiến trình.
- Tiến trình có thể không khai báo đúng hoặc nhu cầu thay đổi theo thời gian.
- Kiểm tra trạng thái có chi phí tăng theo số tiến trình và loại tài nguyên.
- Tài nguyên động, không thể thu hồi hoặc có side effect khó biểu diễn trong ma trận.
- Có thể giảm utilization vì hệ thống từ chối một cấp phát có vẻ hợp lệ ở hiện tại nhưng làm mất safe sequence.

Do đó, Banker’s algorithm thường được dùng để học nguyên lý hoặc trong hệ thống có tập tiến trình/tài nguyên được kiểm soát tốt.

## 6. Avoidance với tài nguyên một instance: claim-edge algorithm

Khi mỗi loại tài nguyên chỉ có một instance và tiến trình khai báo trước các tài nguyên có thể cần, có thể dùng resource-allocation graph với **claim edge**.

- Claim edge `Pi → Rj` (thường vẽ nét đứt) biểu thị Pi có thể yêu cầu Rj trong tương lai.
- Khi Pi thực sự yêu cầu Rj, claim edge chuyển thành request edge.
- Khi Rj được cấp cho Pi, request edge chuyển thành assignment edge.
- Khi Pi trả Rj, assignment edge chuyển lại thành claim edge.

Trước khi cấp một yêu cầu, hệ thống kiểm tra xem chuyển request thành assignment có tạo chu trình trong đồ thị hay không. Nếu tạo chu trình, không cấp ngay vì cấp phát đó sẽ làm trạng thái không an toàn theo mô hình một instance.

Thuật toán này cần biết trước claim của tiến trình và giả định tài nguyên được mô hình hóa đúng. Không dùng kiểm tra chu trình đơn giản này cho tài nguyên nhiều instance mà không chuyển sang thuật toán phù hợp.

## 7. Detection: phát hiện deadlock sau khi nó hình thành

Detection phù hợp khi prevention/avoidance quá tốn kém hoặc hệ thống chấp nhận nguy cơ deadlock để tăng concurrency. Hệ thống cần theo dõi ai đang giữ tài nguyên, ai đang chờ và số instance còn lại.

### Một instance cho mỗi loại tài nguyên

Tạo wait-for graph (WFG):

- Node là tiến trình/luồng.
- Cạnh `Pi → Pj` nếu Pi đang chờ tài nguyên do Pj giữ.
- Nếu WFG có chu trình, có deadlock trong mô hình một instance.

Ví dụ:

```mermaid
flowchart LR
    P1((P1)) --> P2((P2))
    P2 --> P3((P3))
    P3 --> P1
```

Chu trình `P1 → P2 → P3 → P1` cho biết mỗi tiến trình đang đợi tài nguyên do tiến trình tiếp theo giữ.

### Nhiều instance

Với nhiều instance, cần ma trận:

- `Available`: số instance rảnh theo từng loại tài nguyên.
- `Allocation`: số instance đang cấp cho mỗi tiến trình.
- `Request`: số instance mỗi tiến trình đang chờ ngay lúc kiểm tra.

Thuật toán phát hiện:

1. Đặt `Work = Available`.
2. Đặt `Finish[i] = false` với tiến trình có Allocation khác 0; tiến trình không giữ tài nguyên có thể được đánh dấu true theo mô hình chuẩn.
3. Tìm tiến trình i chưa Finish có `Request[i] <= Work`.
4. Giả sử i hoàn tất và trả tài nguyên: `Work = Work + Allocation[i]`; đặt Finish[i] = true.
5. Lặp cho đến khi không còn tiến trình phù hợp.
6. Những tiến trình còn Finish=false là tập tiến trình bị deadlock theo snapshot và mô hình tài nguyên đang xét.

Khác với Banker’s algorithm, detection dùng `Request` hiện tại chứ không dùng `Need = Max - Allocation`. Nó hỏi liệu các request đang chờ có thể được đáp ứng theo một chuỗi giải phóng hay không, không phải liệu mọi nhu cầu tối đa tương lai có thể được đáp ứng.

## 8. Khi nào nên chạy detection?

Có ba cách lập lịch thường gặp:

- **Theo chu kỳ:** chạy mỗi khoảng thời gian cố định. Dễ vận hành nhưng có thể tốn CPU khi không có deadlock hoặc phát hiện muộn.
- **Khi có dấu hiệu:** chạy khi số thread blocked, thời gian chờ khóa hoặc số request timeout vượt ngưỡng.
- **Khi tài nguyên bị tranh chấp cao:** chạy khi mức sử dụng hoặc hàng đợi tài nguyên đạt ngưỡng nhất định.

Tần suất detection tạo ra đánh đổi:

- Chạy quá thường xuyên: tăng overhead, có thể làm hệ thống tải nặng hơn.
- Chạy quá thưa: deadlock tồn tại lâu, giữ tài nguyên và làm nhiều request bị kẹt.
- Chỉ chạy khi timeout: dễ phát hiện nhầm một thao tác chậm thành deadlock nếu không kiểm tra đồ thị owner/waiter.

Snapshot dùng để dựng WFG hoặc ma trận tài nguyên cần nhất quán. Nếu trạng thái khóa thay đổi trong khi thu thập, đồ thị tổng hợp có thể chứa cạnh chưa từng cùng tồn tại tại một thời điểm. Công cụ thực tế cần khóa nội bộ, sequence number hoặc cơ chế snapshot phù hợp.

## 9. Recovery: phá deadlock sau khi phát hiện

Sau khi phát hiện một tập tiến trình deadlock, hệ thống phải phá ít nhất một cạnh chờ hoặc kết thúc một tiến trình để tài nguyên được giải phóng.

### 9.1. Abort tất cả tiến trình trong chu trình

Ưu điểm:

- Đơn giản và nhanh để giải phóng toàn bộ tài nguyên liên quan.
- Không cần lặp detection sau mỗi lần hủy.

Nhược điểm:

- Mất toàn bộ công việc chưa commit của các tiến trình bị hủy.
- Có thể ảnh hưởng nhiều người dùng và dịch vụ.
- Cần khôi phục dữ liệu ở trạng thái nhất quán.

### 9.2. Abort từng tiến trình một

Chọn một tiến trình làm victim, kết thúc nó, giải phóng tài nguyên, rồi chạy detection lại. Lặp cho đến khi chu trình biến mất.

Ưu điểm là có thể chỉ hủy ít tiến trình. Nhược điểm là cần chạy detection nhiều lần và lựa chọn victim tốt.

### 9.3. Thu hồi tài nguyên (resource preemption)

Nếu tài nguyên có thể thu hồi an toàn, hệ thống có thể lấy nó khỏi một tiến trình và cấp cho tiến trình khác. Cần xác định:

- Chọn tiến trình nào làm victim.
- Tài nguyên nào có thể preempt.
- Có thể rollback tiến trình đến checkpoint nào.
- Làm sao tránh chọn cùng một tiến trình liên tục.

Không nên cưỡng bức mở mutex đang bảo vệ dữ liệu mutable. Thu hồi mutex mà không khôi phục trạng thái critical section có thể tạo race condition hoặc hỏng dữ liệu.

### 9.4. Rollback và checkpoint

Nếu tiến trình có checkpoint, hệ thống có thể đưa nó về trạng thái trước khi lấy tài nguyên gây deadlock. Sau rollback, tài nguyên được giải phóng và tiến trình có thể chạy lại.

Rollback cần lưu ý side effect bên ngoài: gửi email, trừ tiền, ghi file hoặc gọi API không tự biến mất khi bộ nhớ tiến trình quay lại trạng thái cũ. Các thao tác đó cần transaction, idempotency key, outbox/inbox hoặc cơ chế bù trừ.

```mermaid
flowchart TD
    D[Phát hiện deadlock] --> V[Chọn victim]
    V --> T{Có thể thu hồi an toàn?}
    T -->|Có| PRE[Preempt tài nguyên / rollback]
    T -->|Không| ABORT[Abort tiến trình hoặc transaction]
    PRE --> FREE[Giải phóng tài nguyên]
    ABORT --> FREE
    FREE --> DET[Chạy detection lại]
    DET -->|Còn chu trình| V
    DET -->|Hết deadlock| RESUME[Tiếp tục hệ thống]
```

## 10. Chọn victim như thế nào?

Không nên chọn victim ngẫu nhiên nếu có thể đánh giá chi phí. Một số tiêu chí:

- Độ ưu tiên và mức quan trọng nghiệp vụ.
- Công việc đã thực hiện và chi phí chạy lại.
- Số lượng và loại tài nguyên đang giữ.
- Số tiến trình khác được giải phóng nếu victim bị hủy.
- Khả năng checkpoint/rollback.
- Tác động đến người dùng và dữ liệu bên ngoài.
- Số lần tiến trình đã bị chọn làm victim trước đó.

Ví dụ, trong database, transaction mới chỉ đọc vài hàng có thể rẻ hơn transaction đã cập nhật hàng nghìn bản ghi. Database thường chọn transaction có chi phí rollback thấp hơn, nhưng chính sách cụ thể phụ thuộc engine.

### Tránh starvation trong recovery

Nếu cùng một tiến trình luôn bị chọn làm victim, nó có thể không bao giờ hoàn tất. Hệ thống có thể tăng “tuổi” hoặc chi phí ưu tiên của tiến trình sau mỗi lần rollback, giới hạn số lần làm victim liên tiếp hoặc dùng cơ chế fair scheduling.

## 11. Deadlock trong database

Database lock manager cấp khóa cho transaction. Deadlock có thể xảy ra khi hai transaction khóa các hàng theo thứ tự ngược nhau.

Ví dụ:

```text
Transaction T1: lock row A -> chờ row B
Transaction T2: lock row B -> chờ row A
```

Database thường duy trì wait-for graph hoặc cấu trúc tương đương. Khi phát hiện chu trình, nó chọn một transaction làm victim, rollback transaction đó và trả lỗi cho client.

### Cách giảm deadlock ở tầng ứng dụng

- Cập nhật nhiều hàng theo một thứ tự khóa ổn định, ví dụ theo khóa chính tăng dần.
- Giữ transaction ngắn; không gọi dịch vụ mạng hoặc chờ người dùng trong transaction.
- Tạo index phù hợp để tránh quét và khóa nhiều hàng không cần thiết.
- Chọn isolation level phù hợp với invariant, hiểu rõ engine có thể khóa row, range hoặc predicate như thế nào.
- Khi nhận lỗi deadlock victim, retry toàn bộ transaction với giới hạn số lần và backoff.
- Dùng idempotency key hoặc thiết kế transaction để retry không tạo side effect lặp.

Retry không phải cách ngăn deadlock; nó là một phần recovery của ứng dụng sau khi database đã rollback một transaction.

## 12. Deadlock phân tán

Trong hệ phân tán, tiến trình có thể chờ tài nguyên trên các node khác nhau. Mỗi node chỉ nhìn thấy một phần wait-for graph; chu trình có thể trải qua nhiều máy.

Ví dụ:

- Service A giữ lock L1 trên node A và chờ L2 trên node B.
- Service B giữ L2 trên node B và chờ L3 trên node C.
- Service C giữ L3 trên node C và chờ L1 trên node A.

Không node riêng lẻ nào thấy toàn bộ chu trình. Hệ thống cần phối hợp thông tin chờ giữa các node.

### Global wait-for graph

Một coordinator có thể thu thập cạnh chờ từ các node và xây dựng global WFG. Nếu phát hiện chu trình, coordinator chọn victim hoặc yêu cầu node liên quan hủy giao dịch.

Nhược điểm:

- Coordinator có thể thành điểm lỗi hoặc nút thắt cổ chai.
- Thông tin gửi về có độ trễ; snapshot có thể không đồng nhất.
- Một cạnh đã biến mất ở node nguồn nhưng vẫn còn trong snapshot có thể tạo chu trình giả.
- Cần xử lý coordinator failover và quyết định recovery lặp an toàn.

### Edge-chasing / probe

Một số thuật toán phân tán dùng probe message để lần theo chuỗi chờ thay vì gom toàn bộ graph. Ví dụ họ thuật toán Chandy–Misra–Haas cho mô hình AND-dependency dùng thông điệp probe mang thông tin initiator/sender/receiver. Nếu probe quay lại initiator theo quy tắc thuật toán, nó cho thấy có chu trình chờ.

Đây là một họ thuật toán với giả định và biến thể cụ thể; không phải mọi hệ thống đều dùng cùng một định dạng probe hoặc cùng mô hình chờ. Việc phát hiện cần phân biệt chu trình thực với thông tin cũ do thông điệp đến trễ.

## 13. Timeout, lease và fencing token

Timeout là cách thực tế để giới hạn thời gian chờ, nhưng **timeout không phải bằng chứng toán học rằng deadlock đã xảy ra**. Một node có thể chậm, bị pause do garbage collection, mất gói tạm thời hoặc đang xử lý công việc dài.

### Timeout

Nếu một thao tác chờ khóa quá thời hạn, ứng dụng có thể hủy thao tác, nhả các tài nguyên nó đang giữ và trả lỗi. Cách này giới hạn thời gian giữ tài nguyên nhưng phải bảo đảm cleanup an toàn.

### Lease

Lease cấp quyền sử dụng tài nguyên trong một khoảng thời gian hữu hạn. Nếu owner không gia hạn đúng hạn, lease hết hiệu lực và hệ thống có thể cấp quyền cho owner khác.

Lease cần giả định về đồng hồ, độ trễ và cách xác định hết hạn. Nếu owner cũ bị pause lâu rồi tiếp tục chạy sau khi lease đã hết, nó có thể vẫn nghĩ mình là owner.

### Fencing token

Fencing token là số thế hệ tăng dần được cấp cùng quyền sở hữu. Tài nguyên đích từ chối thao tác mang token cũ hơn token lớn nhất đã chấp nhận. Nhờ vậy, một owner cũ tỉnh lại sau khi lease hết hạn không thể ghi đè thao tác của owner mới.

Timeout, lease và fencing token hữu ích để xử lý lock phân tán hoặc thao tác chờ lâu. Chúng không thay thế phân tích dependency; cần chọn đúng cơ chế theo tính chất tài nguyên.

## 14. Deadlock khác starvation và livelock khi phục hồi

| Tình trạng | Dấu hiệu | Cách xử lý thường gặp |
|---|---|---|
| Deadlock | Chu trình chờ; nhóm tiến trình không tự tiến triển | Phá điều kiện Coffman, detection và recovery |
| Starvation | Một tiến trình liên tục không được cấp tài nguyên | Fair queue, aging, giới hạn ưu tiên và phân bổ công bằng |
| Livelock | Tiến trình liên tục đổi trạng thái nhưng không hoàn thành công việc | Backoff, jitter, phân xử có thứ tự, giảm retry đồng thời |

Một cơ chế recovery có thể vô tình tạo starvation nếu luôn chọn cùng victim. Một chiến lược try-lock có thể tránh deadlock cục bộ nhưng tạo livelock nếu các luồng cùng nhả và thử lại theo cùng nhịp.

## 15. Công cụ chẩn đoán và kiểm thử

### Quan sát thread và lock owner

- Linux/GDB: `thread apply all bt` để lấy backtrace của mọi thread.
- Java: `jstack` hoặc thread dump để xem thread đang BLOCKED/WAITING và monitor owner.
- Go: goroutine dump, block profile và mutex profile.
- Linux kernel: lockdep có thể phát hiện một số vi phạm thứ tự khóa khi code được instrument.
- Database: xem transaction đang chờ, lock owner, wait-for graph và deadlock report từ engine.

ThreadSanitizer chủ yếu phát hiện data race; không nên xem nó là công cụ chứng minh chương trình không có deadlock. Công cụ lock-order hoặc runtime-specific detector phù hợp hơn cho một số loại khóa.

### Quy trình chẩn đoán

1. Thu thập stack trace/thread dump của tất cả thread trong cùng khoảng thời gian.
2. Xác định mỗi thread đang giữ khóa/tài nguyên nào.
3. Xác định thread đang chờ tài nguyên nào và owner hiện tại.
4. Dựng wait-for graph từ các quan hệ owner/waiter.
5. Tìm chu trình và xác minh tài nguyên có bao nhiêu instance.
6. Kiểm tra lock order ở cả đường bình thường và error/exception path.
7. Kiểm tra thread pool, future, callback, condition variable và I/O có tạo dependency vòng không.
8. Chọn recovery ở ranh giới an toàn; ghi lại victim và tài nguyên được giải phóng.
9. Tạo test tái hiện lịch chờ tương tự để sửa nguyên nhân gốc.

### Kiểm thử chủ động

- Dùng barrier/latch để tạo lịch thực thi có thể tái hiện.
- Thêm fault injection hoặc trì hoãn có kiểm soát giữa các lần lấy khóa.
- Chạy stress test với nhiều thứ tự khóa và số luồng khác nhau.
- Bật lock-order validator hoặc runtime diagnostics nếu có.
- Kiểm tra cả success path, timeout, cancellation, exception và shutdown.
- Đo thời gian chờ khóa, số thread blocked và số lần retry/rollback.

## 16. Ví dụ chọn chiến lược theo bối cảnh

| Bối cảnh | Kỹ thuật phù hợp | Lý do |
|---|---|---|
| Hai mutex luôn được lấy cùng nhau | Lock hierarchy | Phá circular wait với chi phí thấp |
| Tiến trình xin nhiều tài nguyên có số lượng cố định và khai báo Max | Banker’s algorithm | Có thể kiểm tra safe state trước cấp phát |
| Database transaction cạnh tranh row lock | WFG detection + abort victim | Transaction có thể rollback và chạy lại |
| Tài nguyên có thể checkpoint/restore | Preemption + rollback | Có thể giải phóng tài nguyên mà giữ được khả năng phục hồi |
| Distributed lock có owner có thể pause | Lease + fencing token | Ngăn owner cũ tiếp tục ghi sau khi quyền hết hạn |
| Pool worker chờ task cùng pool | Async composition hoặc pool tách biệt | Loại bỏ dependency chờ worker trong cùng pool |

Không nên áp dụng một kỹ thuật cho mọi tình huống. Ví dụ, timeout hữu ích để giới hạn chờ nhưng không thay thế lock ordering; Banker’s algorithm không phù hợp nếu nhu cầu tối đa không thể khai báo; preemption không an toàn với mọi mutex.

## 17. Bài tập phân tích

Một ứng dụng có ba mutex A, B, C và ba luồng:

| Luồng | Thứ tự lấy khóa hiện tại |
|---|---|
| T1 | A rồi B |
| T2 | B rồi C |
| T3 | C rồi A |

### Yêu cầu

1. Xác định chu trình chờ có thể xuất hiện.
2. Đề xuất một lock hierarchy để ngăn chu trình.
3. Nếu ứng dụng không thể thay đổi thứ tự lấy khóa, nêu cách dùng try-lock và nhả toàn bộ khóa khi không lấy đủ.
4. Nêu một rủi ro mới của cách try-lock/retry.
5. Nếu deadlock đã xảy ra trong production, cần thu thập dữ liệu nào trước khi chọn victim?

### Gợi ý

- Chu trình có thể là T1 giữ A chờ B, T2 giữ B chờ C, T3 giữ C chờ A.
- Chọn thứ tự A < B < C và sửa mọi luồng lấy khóa theo thứ tự đó.
- Nếu try-lock thất bại, nhả khóa đang giữ, backoff rồi thử lại.
- Nhiều luồng có thể retry cùng lúc và livelock; dùng jitter/fairness và giới hạn retry.
- Cần thread dump, lock owner, waiter, tài nguyên đang giữ, tiến độ công việc và khả năng rollback.

## 18. Checklist thiết kế và vận hành

- Liệt kê tài nguyên độc quyền, lock owner và mọi nơi có thể chờ.
- Đặt lock hierarchy và kiểm tra thứ tự lấy khóa trong mọi đường code.
- Giữ critical section ngắn; tránh I/O hoặc callback không kiểm soát khi đang giữ khóa.
- Dùng RAII/cleanup/defer để nhả tài nguyên khi có lỗi.
- Chọn prevention hay avoidance dựa trên khả năng biết trước nhu cầu và chi phí concurrency.
- Nếu dùng detection, xác định cách thu thập snapshot nhất quán và tần suất chạy.
- Nếu dùng recovery, xác định victim policy, rollback boundary và side effect bên ngoài.
- Dùng timeout để giới hạn chờ, nhưng không coi timeout đơn lẻ là bằng chứng deadlock.
- Với distributed lease, dùng fencing token nếu tài nguyên đích cần từ chối owner cũ.
- Theo dõi blocked thread, lock wait duration, deadlock count, rollback/retry và pool saturation.
- Kiểm thử partition, cancellation, shutdown, retry và các lịch thực thi bất lợi.

## Câu hỏi tự kiểm tra

1. Prevention khác avoidance ở thời điểm và cách ra quyết định như thế nào?
2. Vì sao lock hierarchy phá được circular wait?
3. Phá hold and wait bằng cách yêu cầu mọi tài nguyên cùng lúc có nhược điểm gì?
4. Safe state khác unsafe state và deadlock state như thế nào?
5. Banker’s algorithm dùng `Need` để quyết định điều gì?
6. Khi xử lý request mới, vì sao phải cấp phát giả định rồi rollback nếu không safe?
7. Detection cho một instance dùng cấu trúc dữ liệu nào?
8. Detection cho nhiều instance khác Banker’s algorithm ở ma trận nào?
9. Vì sao abort tất cả tiến trình thường đắt hơn chọn victim từng bước?
10. Nêu các tiêu chí chọn victim và một cách giảm starvation.
11. Vì sao timeout không chứng minh chắc chắn deadlock?
12. Fencing token bảo vệ tài nguyên phân tán khỏi tình huống nào?

### Gợi ý trả lời

- Prevention phá một điều kiện Coffman từ thiết kế; avoidance kiểm tra từng yêu cầu để giữ trạng thái safe.
- Mọi cạnh chờ đi theo thứ tự khóa tăng dần nên không thể tạo vòng khép kín.
- Có thể giữ tài nguyên chưa dùng, giảm utilization và yêu cầu biết trước nhu cầu.
- Safe có chuỗi hoàn tất; unsafe không có bảo đảm chuỗi an toàn; deadlock là các tiến trình thực sự bị kẹt.
- `Need = Max - Allocation` cho biết phần tài nguyên còn cần để tiến trình hoàn tất.
- Cấp phát giả định cho biết trạng thái sau request; rollback nếu không còn safe sequence.
- Wait-for graph và kiểm tra chu trình.
- Detection dùng Request hiện tại; Banker dùng Need dựa trên Max khai báo.
- Abort tất cả làm mất nhiều công việc và tăng chi phí phục hồi.
- Xét priority, tiến độ, tài nguyên giữ, chi phí rollback; dùng aging hoặc tăng victim cost sau mỗi lần rollback.
- Node chậm hoặc pause cũng có thể vượt timeout mà không deadlock.
- Fencing token ngăn owner cũ tiếp tục ghi sau khi lease hết hạn và owner mới đã được cấp quyền.

## Ghi nhớ

Prevention ngăn deadlock bằng cách phá ít nhất một điều kiện Coffman, thường là áp đặt thứ tự khóa toàn cục để loại circular wait. Avoidance kiểm tra trạng thái sau mỗi yêu cầu và chỉ cấp khi vẫn có safe sequence; Banker’s algorithm cần Available, Allocation, Max và Need. Detection dùng wait-for graph cho tài nguyên một instance hoặc ma trận Available/Allocation/Request cho nhiều instance. Recovery phá chu trình bằng abort, thu hồi tài nguyên có thể preempt hoặc rollback/checkpoint; victim cần được chọn theo chi phí và không nên bị chọn mãi để tránh starvation. Database thường phát hiện chu trình khóa rồi rollback một transaction. Hệ phân tán cần global wait-for graph hoặc thuật toán probe, đồng thời xử lý thông tin trễ. Timeout giới hạn thời gian chờ nhưng không tự chứng minh deadlock; lease kết hợp fencing token giúp ngăn owner cũ tiếp tục thao tác sau khi mất quyền. Hãy chọn chiến lược theo khả năng thu hồi tài nguyên, yêu cầu nghiệp vụ, concurrency và chi phí phục hồi.
