# Deadlock: bốn điều kiện cần và sơ đồ chờ tài nguyên

Trong hệ điều hành và chương trình đồng thời, nhiều tiến trình hoặc luồng cùng cần tài nguyên như mutex, file, thiết bị I/O, kết nối hoặc vùng dữ liệu được bảo vệ. Một **deadlock (tình trạng bế tắc)** xảy ra khi một nhóm tiến trình bị chặn vĩnh viễn vì mỗi tiến trình đang chờ một tài nguyên hoặc sự kiện chỉ có thể được tạo ra bởi một tiến trình khác trong chính nhóm đó. Không tiến trình nào có thể tiếp tục để giải phóng thứ mà tiến trình còn lại đang cần.

Deadlock thường xuất hiện khi thứ tự lấy khóa không thống nhất. Ví dụ, luồng A giữ khóa X và chờ khóa Y, trong khi luồng B giữ Y và chờ X. Hai luồng đều đang chờ, không luồng nào đi đến đoạn mã mở khóa. Để nhận diện và ngăn tình huống này, ta dùng **bốn điều kiện Coffman**, **resource-allocation graph (RAG)** và **wait-for graph (WFG)**.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Định nghĩa deadlock và phân biệt nó với starvation, livelock và một luồng bị treo đơn lẻ.
- Nêu và giải thích bốn điều kiện cần của Coffman.
- Xây dựng resource-allocation graph từ trạng thái cấp phát và yêu cầu tài nguyên.
- Chuyển RAG thành wait-for graph khi tài nguyên có một instance.
- Nhận biết chu trình trong đồ thị và hiểu giới hạn của kết luận khi tài nguyên có nhiều instance.
- Phân tích deadlock do thứ tự khóa không nhất quán trong chương trình đa luồng.
- So sánh prevention, avoidance, detection và recovery.
- Áp dụng thứ tự khóa toàn cục và quy tắc quản lý tài nguyên để giảm nguy cơ deadlock.
- Đọc ví dụ Banker’s algorithm và xác định trạng thái an toàn.
- Lập kế hoạch chẩn đoán deadlock bằng thread dump, lock graph và công cụ hệ điều hành.

## 1. Deadlock là gì?

Giả sử hai luồng dùng hai mutex:

- Luồng T1 khóa mutex A, sau đó cần mutex B.
- Luồng T2 khóa mutex B, sau đó cần mutex A.

Nếu T1 lấy A trước và T2 lấy B trước, T1 phải đợi B còn T2 phải đợi A. Cả hai mutex đều đang được giữ; hai luồng không thể đi tiếp đến lệnh unlock tương ứng.

```mermaid
sequenceDiagram
    participant T1 as Thread T1
    participant A as Mutex A
    participant B as Mutex B
    participant T2 as Thread T2
    T1->>A: lock(A) thành công
    T2->>B: lock(B) thành công
    T1->>B: lock(B), phải chờ T2
    T2->>A: lock(A), phải chờ T1
    Note over T1,T2: Hai luồng không thể tiến tới unlock
```

Deadlock không đơn giản là “chương trình chạy chậm”. Điểm cốt lõi là có một vòng phụ thuộc mà mỗi bên đang giữ tài nguyên cần thiết cho bên khác. Nếu không có hành động bên ngoài như hủy luồng, thu hồi tài nguyên hoặc khởi động lại tiến trình, nhóm này không thể tự thoát.

### Deadlock có thể liên quan tài nguyên nào?

- Mutex, read-write lock, semaphore hoặc monitor.
- Hai file lock hoặc hai tài nguyên hệ thống bị giữ theo thứ tự ngược nhau.
- Kết nối, slot trong thread pool hoặc tài nguyên giới hạn mà tiến trình giữ trong khi chờ tài nguyên khác.
- Thiết bị I/O hoặc tài nguyên độc quyền.
- Tài nguyên phân tán, chẳng hạn hai dịch vụ giữ lease/lock khác nhau và chờ nhau.

Không phải mọi lần chờ khóa đều là deadlock. Một luồng có thể chờ bình thường vì luồng khác đang giữ khóa nhưng sẽ sớm nhả. Deadlock đòi hỏi một chu trình chờ không thể tự tiến triển.

## 2. Bốn điều kiện cần của Coffman

Một deadlock cổ điển có thể hình thành khi đồng thời tồn tại đủ bốn điều kiện sau. Chúng thường được gọi là **Coffman conditions**.

### 2.1. Mutual exclusion — loại trừ tương hỗ

Ít nhất một tài nguyên không thể được nhiều tiến trình sử dụng đồng thời. Tại một thời điểm, chỉ một tiến trình có quyền sở hữu tài nguyên đó.

Ví dụ: mutex bảo vệ một cấu trúc dữ liệu chỉ cho phép một luồng vào critical section tại một thời điểm. Luồng khác muốn dùng mutex phải chờ.

Nếu tài nguyên có thể được chia sẻ an toàn, điều kiện mutual exclusion có thể không tồn tại đối với tài nguyên đó. Ví dụ, nhiều tiến trình có thể cùng đọc một file mà không cần khóa độc quyền.

### 2.2. Hold and wait — giữ và chờ

Một tiến trình đang giữ ít nhất một tài nguyên, đồng thời chờ thêm tài nguyên khác do tiến trình khác giữ.

Ví dụ: T1 giữ mutex A và gọi `lock(B)` trong khi B đang thuộc T2. T1 không nhả A trong lúc chờ B.

Nếu tiến trình phải yêu cầu toàn bộ tài nguyên cần dùng cùng lúc trước khi bắt đầu, hoặc phải nhả tài nguyên đang giữ trước khi xin tài nguyên mới, điều kiện này có thể bị phá vỡ.

### 2.3. No preemption — không thu hồi cưỡng bức

Tài nguyên không thể bị lấy khỏi tiến trình đang giữ một cách tùy ý; tiến trình thường phải tự giải phóng sau khi hoàn tất.

Ví dụ: hệ điều hành không thể an toàn tự ý lấy mutex khỏi một luồng đang sửa cấu trúc dữ liệu ở trạng thái trung gian. Nếu cưỡng bức thu hồi, dữ liệu có thể bị hỏng.

Một số tài nguyên có thể preempt được, chẳng hạn CPU time slice hoặc một số vùng nhớ có thể thu hồi. Nhưng mutex và nhiều thao tác I/O không thể bị thu hồi tùy ý mà vẫn giữ tính đúng đắn.

### 2.4. Circular wait — chờ vòng tròn

Tồn tại một chuỗi tiến trình \(P_1,P_2,\ldots,P_n\), trong đó mỗi tiến trình chờ tài nguyên do tiến trình tiếp theo giữ, và tiến trình cuối chờ tài nguyên do tiến trình đầu giữ:

\[
P_1\rightarrow P_2\rightarrow\cdots\rightarrow P_n\rightarrow P_1
\]

Ví dụ: T1 giữ A chờ B; T2 giữ B chờ C; T3 giữ C chờ A. Mỗi tiến trình đều chờ tiến trình tiếp theo trong vòng.

### Tổng hợp bốn điều kiện

| Điều kiện | Câu hỏi cần đặt ra | Ví dụ |
|---|---|---|
| Mutual exclusion | Tài nguyên có bị độc quyền không? | Mutex chỉ có một owner |
| Hold and wait | Tiến trình có giữ tài nguyên trong lúc xin thêm không? | Giữ A rồi chờ B |
| No preemption | Hệ thống có thể thu hồi tài nguyên an toàn không? | Không thể lấy mutex khỏi owner tùy ý |
| Circular wait | Có chuỗi chờ khép kín không? | T1 chờ T2, T2 chờ T1 |

**Cả bốn điều kiện phải cùng tồn tại** trong mô hình deadlock cổ điển. Nếu phá vỡ được ít nhất một điều kiện, ta có thể ngăn loại deadlock đó hình thành. Việc một điều kiện xuất hiện riêng lẻ không đủ để kết luận chương trình bị deadlock.

## 3. Resource-allocation graph (RAG)

**Resource-allocation graph** mô tả quan hệ giữa tiến trình và tài nguyên tại một thời điểm.

Quy ước ký hiệu:

- Tiến trình được vẽ bằng hình tròn, ví dụ `P1`, `P2`.
- Loại tài nguyên được vẽ bằng hình chữ nhật, ví dụ `R1`, `R2`.
- Mỗi instance của một loại tài nguyên có thể được biểu diễn bằng một chấm bên trong hình chữ nhật.
- Cạnh yêu cầu (*request edge*) `P → R`: tiến trình P đang chờ một instance của R.
- Cạnh cấp phát (*assignment edge*) `R → P`: một instance của R đang được cấp cho P.

Ví dụ hai tiến trình và hai mutex:

```mermaid
flowchart LR
    P1((P1)) -->|request| R2[Mutex B]
    R2 -->|assigned| P2((P2))
    P2 -->|request| R1[Mutex A]
    R1 -->|assigned| P1
```

Đọc đồ thị:

- `R1 → P1`: P1 đang giữ mutex A.
- `P1 → R2`: P1 đang chờ mutex B.
- `R2 → P2`: P2 đang giữ mutex B.
- `P2 → R1`: P2 đang chờ mutex A.

Chu trình `P1 → R2 → P2 → R1 → P1` thể hiện circular wait. Vì mỗi mutex chỉ có một instance, chu trình này tương ứng deadlock trong tình huống ví dụ.

### RAG với nhiều instance

Nếu một loại tài nguyên có nhiều instance, mỗi instance có thể được cấp cho một tiến trình khác nhau. Ví dụ một pool có ba kết nối cơ sở dữ liệu. Tiến trình đang chờ loại tài nguyên đó có thể được phục vụ khi bất kỳ instance phù hợp nào được giải phóng.

Trong RAG, hình chữ nhật tài nguyên biểu diễn loại tài nguyên, các chấm biểu diễn instance. Cạnh assignment đi từ loại tài nguyên đến tiến trình đang giữ một instance; cạnh request đi từ tiến trình đến loại tài nguyên.

Với nhiều instance, một chu trình trong RAG **là điều kiện cần nhưng không đủ** để kết luận deadlock. Một instance khác có thể được giải phóng và làm chuỗi chờ tiếp tục tiến triển. Cần phân tích số instance, số lượng đang cấp phát, yêu cầu tối đa và trạng thái tiến trình.

## 4. Wait-for graph (WFG)

Với tài nguyên có một instance, ta có thể rút gọn RAG thành **wait-for graph**. Đồ thị chỉ chứa các tiến trình:

- Có cạnh `Pi → Pj` nếu Pi đang chờ một tài nguyên hiện do Pj giữ.
- Không cần vẽ node tài nguyên riêng.
- Một chu trình trong WFG cho thấy nhóm tiến trình chờ lẫn nhau.

Ví dụ từ RAG trước:

```mermaid
flowchart LR
    P1((P1)) -->|đợi mutex B do P2 giữ| P2((P2))
    P2 -->|đợi mutex A do P1 giữ| P1
```

Chu trình `P1 → P2 → P1` là bằng chứng deadlock khi mỗi cạnh biểu diễn một yêu cầu chưa thể cấp và tài nguyên tương ứng chỉ có một instance.

### Ví dụ ba tiến trình

Giả sử:

- P1 giữ R1 và chờ R2.
- P2 giữ R2 và chờ R3.
- P3 giữ R3 và chờ R1.

WFG:

```mermaid
flowchart LR
    P1((P1)) --> P2((P2))
    P2 --> P3((P3))
    P3 --> P1
```

Chu trình ba nút vẫn là circular wait. Deadlock không chỉ giới hạn ở hai luồng.

## 5. Chu trình có luôn đồng nghĩa deadlock không?

Kết luận phụ thuộc số instance tài nguyên và mô hình cấp phát.

| Trường hợp | Ý nghĩa của chu trình |
|---|---|
| Mỗi loại tài nguyên chỉ có một instance | Chu trình trong RAG là điều kiện cần và đủ cho deadlock trong mô hình cơ bản |
| Có nhiều instance của một hoặc nhiều loại tài nguyên | Chu trình là điều kiện cần nhưng không đủ; vẫn có thể có instance được giải phóng để tiến trình tiếp tục |
| WFG được dựng từ tài nguyên một instance | Chu trình cho thấy nhóm tiến trình chờ vòng và bị deadlock |
| WFG rút gọn đơn giản từ pool nhiều instance | Có thể gây kết luận sai nếu không biểu diễn số instance và khả năng cấp phát |

### Minh họa nhiều instance không deadlock

Giả sử loại tài nguyên R có hai instance. P1 giữ một instance và chờ thêm một instance R; P2 giữ instance còn lại nhưng có thể hoàn thành và giải phóng nó mà không cần tài nguyên nào khác. P1 đang chờ P2, nhưng P2 không chờ P1. Không có chu trình trong quan hệ chờ và hệ thống vẫn có thể tiến triển.

Trong các hệ thống nhiều instance, thuật toán phát hiện deadlock thường xem xét vector Available, ma trận Allocation và ma trận Request thay vì chỉ tìm chu trình đơn giản.

## 6. Ví dụ deadlock bằng pthread mutex

Ví dụ sau cố ý tạo deadlock để quan sát. Luồng thứ nhất khóa A rồi chờ barrier; luồng thứ hai khóa B rồi chờ cùng barrier. Khi cả hai đã giữ khóa riêng, barrier cho phép chúng tiếp tục. Mỗi luồng sau đó xin mutex còn lại và bị chặn.

```c
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>

static pthread_mutex_t lock_a = PTHREAD_MUTEX_INITIALIZER;
static pthread_mutex_t lock_b = PTHREAD_MUTEX_INITIALIZER;
static pthread_barrier_t both_hold_one_lock;

static void *thread_one(void *unused) {
    (void)unused;
    pthread_mutex_lock(&lock_a);
    puts("T1: locked A");
    pthread_barrier_wait(&both_hold_one_lock);
    puts("T1: waiting for B");
    pthread_mutex_lock(&lock_b);
    puts("T1: locked B");
    pthread_mutex_unlock(&lock_b);
    pthread_mutex_unlock(&lock_a);
    return NULL;
}

static void *thread_two(void *unused) {
    (void)unused;
    pthread_mutex_lock(&lock_b);
    puts("T2: locked B");
    pthread_barrier_wait(&both_hold_one_lock);
    puts("T2: waiting for A");
    pthread_mutex_lock(&lock_a);
    puts("T2: locked A");
    pthread_mutex_unlock(&lock_a);
    pthread_mutex_unlock(&lock_b);
    return NULL;
}

int main(void) {
    pthread_t t1, t2;
    setvbuf(stdout, NULL, _IONBF, 0);

    int rc = pthread_barrier_init(&both_hold_one_lock, NULL, 2);
    if (rc != 0) {
        fprintf(stderr, "pthread_barrier_init failed: %d\n", rc);
        return EXIT_FAILURE;
    }

    rc = pthread_create(&t1, NULL, thread_one, NULL);
    if (rc != 0) {
        fprintf(stderr, "pthread_create T1 failed: %d\n", rc);
        pthread_barrier_destroy(&both_hold_one_lock);
        return EXIT_FAILURE;
    }

    rc = pthread_create(&t2, NULL, thread_two, NULL);
    if (rc != 0) {
        fprintf(stderr, "pthread_create T2 failed: %d\n", rc);
        return EXIT_FAILURE;
    }

    pthread_join(t1, NULL);
    pthread_join(t2, NULL);
    pthread_barrier_destroy(&both_hold_one_lock);
    return EXIT_SUCCESS;
}
```

Biên dịch trên Linux:

```bash
gcc -Wall -Wextra -O0 deadlock_demo.c -pthread -o deadlock_demo
timeout 3s ./deadlock_demo
```

Chương trình không kết thúc bình thường; `timeout` dừng nó sau ba giây. Đây là hành vi dự kiến của ví dụ minh họa, không phải bài kiểm tra cần chạy trên hệ thống production. Output của hai luồng có thể xen kẽ, nhưng sau barrier mỗi luồng đã giữ một mutex trước khi xin mutex còn lại.

### Bốn điều kiện trong ví dụ

| Điều kiện | Bằng chứng trong code |
|---|---|
| Mutual exclusion | Mỗi `pthread_mutex_t` chỉ có một owner tại một thời điểm |
| Hold and wait | T1 giữ A khi xin B; T2 giữ B khi xin A |
| No preemption | Không luồng nào tự ý lấy mutex khỏi luồng đang giữ |
| Circular wait | T1 chờ B do T2 giữ; T2 chờ A do T1 giữ |

Barrier chỉ làm cho tình huống dễ tái hiện bằng cách bảo đảm cả hai mutex đã được giữ trước khi hai luồng xin khóa thứ hai. Trong ứng dụng thật, deadlock có thể xảy ra không cần barrier nếu lịch thực thi tạo ra thứ tự lấy khóa tương ứng.

## 7. Phá vỡ circular wait bằng thứ tự khóa toàn cục

Một cách phổ biến để phòng tránh deadlock là áp đặt thứ tự toàn cục cho các khóa. Ví dụ quy ước:

\[
Lock\ A < Lock\ B < Lock\ C
\]

Mọi luồng phải lấy khóa theo thứ tự A rồi B rồi C. Không luồng nào được giữ B rồi quay lại xin A. Khi mọi cạnh chờ đều đi từ khóa thứ tự thấp sang khóa thứ tự cao, không thể hình thành vòng tăng dần khép kín.

Phiên bản an toàn hơn của ví dụ:

```c
static void *thread_one_safe(void *unused) {
    (void)unused;
    pthread_mutex_lock(&lock_a);
    pthread_mutex_lock(&lock_b);
    /* Critical section cần cả A và B. */
    pthread_mutex_unlock(&lock_b);
    pthread_mutex_unlock(&lock_a);
    return NULL;
}

static void *thread_two_safe(void *unused) {
    (void)unused;
    pthread_mutex_lock(&lock_a);
    pthread_mutex_lock(&lock_b);
    /* Critical section cần cả A và B. */
    pthread_mutex_unlock(&lock_b);
    pthread_mutex_unlock(&lock_a);
    return NULL;
}
```

Cả hai luồng lấy A trước B nên không thể tạo chu trình chờ A/B theo thứ tự ngược. Trong code thực tế, nên đóng gói quy tắc này thành helper hoặc lock hierarchy được tài liệu hóa.

Nếu một hàm nhận nhiều khóa động, có thể gán ID thứ tự cho khóa rồi sắp xếp trước khi lấy. Cần xử lý trường hợp khóa trùng nhau và bảo đảm mọi đường code, kể cả callback hoặc error path, tuân thủ cùng thứ tự.

## 8. Bốn hướng xử lý deadlock

Các hệ thống có thể dùng một hoặc nhiều chiến lược:

1. **Prevention (ngăn ngừa):** thiết kế để ít nhất một điều kiện Coffman không thể xảy ra.
2. **Avoidance (tránh):** chỉ cấp tài nguyên nếu trạng thái sau cấp phát vẫn an toàn.
3. **Detection (phát hiện):** cho phép deadlock có thể hình thành, định kỳ hoặc theo sự kiện phát hiện nó.
4. **Recovery (phục hồi):** khi phát hiện, phá vòng chờ bằng cách kết thúc tiến trình, thu hồi tài nguyên có kiểm soát hoặc rollback.

Không có chiến lược nào miễn phí. Prevention có thể giảm mức song song; avoidance cần biết yêu cầu tối đa; detection tốn chi phí theo dõi; recovery có thể làm mất công việc đang thực hiện.

## 9. Deadlock prevention: phá một điều kiện Coffman

### Giảm mutual exclusion khi có thể

Thiết kế tài nguyên để chia sẻ an toàn nếu nghiệp vụ cho phép. Ví dụ, nhiều reader có thể cùng đọc dữ liệu bất biến; một hàng đợi thông điệp có thể thay cho quyền sở hữu độc quyền kéo dài.

Không thể loại bỏ mutual exclusion với mọi tài nguyên. Một cấu trúc dữ liệu mutable cần đồng bộ, một thiết bị độc quyền hoặc một thao tác cập nhật nguyên tử có thể vẫn cần quyền loại trừ.

### Phá hold and wait

- Yêu cầu tất cả tài nguyên cần thiết trước khi bắt đầu công việc.
- Hoặc yêu cầu tiến trình nhả các tài nguyên đang giữ trước khi xin thêm tài nguyên mới.
- Giữ critical section ngắn để giảm thời gian nắm tài nguyên.

Nhược điểm: phải biết trước nhu cầu, có thể giữ tài nguyên chưa dùng và giảm concurrency. Nếu nhả khóa rồi lấy lại, dữ liệu có thể thay đổi; chương trình phải kiểm tra lại điều kiện nghiệp vụ.

### Cho phép preemption khi an toàn

Với tài nguyên có thể thu hồi, hệ thống có thể lấy lại hoặc rollback để giải phóng tài nguyên. Ví dụ, CPU được preempt theo time slice. Nhưng thu hồi mutex khi luồng đang sửa dữ liệu không an toàn nếu không có cơ chế rollback hoặc khôi phục trạng thái.

### Phá circular wait

Áp đặt thứ tự tổng trên các loại khóa/tài nguyên và yêu cầu mọi luồng lấy theo thứ tự đó. Đây là kỹ thuật thực tế, dễ kiểm tra trong code review và thường được dùng trong kernel lock hierarchy.

## 10. Deadlock avoidance và trạng thái an toàn

**Avoidance** xem xét trạng thái cấp phát trước khi cấp thêm tài nguyên. Một trạng thái được gọi là **safe state** nếu tồn tại ít nhất một thứ tự hoàn thành các tiến trình sao cho mỗi tiến trình có thể nhận đủ phần tài nguyên còn cần, hoàn thành và trả tài nguyên để tiến trình tiếp theo dùng.

Safe không có nghĩa tất cả tiến trình chạy ngay; nó có nghĩa tồn tại ít nhất một thứ tự giúp toàn bộ tiến trình có thể hoàn tất. Unsafe state chưa chắc đã là deadlock tại thời điểm hiện tại, nhưng không còn bảo đảm có thứ tự hoàn tất an toàn với các yêu cầu tối đa đã khai báo.

### Banker’s algorithm

Banker’s algorithm là ví dụ kinh điển về avoidance cho nhiều loại tài nguyên có số instance hữu hạn. Thuật toán cần biết trước nhu cầu tối đa của từng tiến trình.

Các cấu trúc:

- `Available`: số instance còn rảnh của từng loại tài nguyên.
- `Allocation`: số instance hiện cấp cho mỗi tiến trình.
- `Max`: nhu cầu tối đa mà mỗi tiến trình khai báo.
- `Need = Max - Allocation`: phần còn cần để tiến trình hoàn thành.

Thuật toán kiểm tra trạng thái bằng cách mô phỏng một chuỗi hoàn thành. Bắt đầu `Work = Available`. Tìm tiến trình chưa hoàn tất có `Need <= Work`; giả sử tiến trình đó hoàn thành và trả lại tài nguyên đã cấp, rồi cập nhật `Work = Work + Allocation`. Lặp lại. Nếu có thể đánh dấu mọi tiến trình hoàn tất, trạng thái là safe.

### Ví dụ trạng thái an toàn

Giả sử có ba loại tài nguyên A, B, C và năm tiến trình P0–P4:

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

Một chuỗi an toàn là `P1 → P3 → P4 → P0 → P2`:

| Bước | Work trước khi chạy | Tiến trình có Need phù hợp | Work sau khi tiến trình hoàn thành và trả tài nguyên |
|---|---|---|---|
| 1 | (3,3,2) | P1 cần (1,2,2) | (5,3,2) |
| 2 | (5,3,2) | P3 cần (0,1,1) | (7,4,3) |
| 3 | (7,4,3) | P4 cần (4,3,1) | (7,4,5) |
| 4 | (7,4,5) | P0 cần (7,4,3) | (7,5,5) |
| 5 | (7,5,5) | P2 cần (6,0,0) | (10,5,7) |

Vì có thể tìm được thứ tự hoàn tất tất cả tiến trình, trạng thái ban đầu là safe. Khi có request mới, Banker’s algorithm tạm giả định cấp phát rồi chạy kiểm tra an toàn; chỉ cấp nếu trạng thái mới vẫn safe.

### Giới hạn của avoidance

Trong hệ điều hành đa dụng, rất khó yêu cầu mọi tiến trình khai báo chính xác nhu cầu tối đa và giữ mô hình tài nguyên cố định. Banker’s algorithm vì vậy chủ yếu hữu ích để hiểu nguyên lý hoặc trong môi trường có tập tài nguyên và workload kiểm soát được.

## 11. Deadlock detection

Nếu hệ thống không prevention/avoidance hoàn toàn, nó có thể chạy thuật toán phát hiện.

### Một instance cho mỗi loại tài nguyên

Tạo wait-for graph: mỗi node là một tiến trình; cạnh `Pi → Pj` nếu Pi đang đợi tài nguyên do Pj giữ. Nếu đồ thị có chu trình, hệ thống có deadlock trong mô hình một instance.

Ví dụ:

```text
P1 -> P2
P2 -> P3
P3 -> P1
```

Ba tiến trình tạo thành một vòng chờ.

### Nhiều instance

Với nhiều instance, thuật toán phát hiện cần số liệu:

- `Available`: số instance rảnh.
- `Allocation`: số instance từng tiến trình đang giữ.
- `Request`: số instance mỗi tiến trình đang chờ.

Thuật toán mô phỏng khả năng hoàn tất tương tự kiểm tra safe state. Tiến trình có `Request <= Work` có thể được giả định hoàn thành, rồi trả lại Allocation vào Work. Những tiến trình không thể đánh dấu hoàn tất sau khi thuật toán dừng là các tiến trình bị deadlock hoặc bị kẹt trong tập chờ theo mô hình tài nguyên đã xét.

Trong hệ thống thật, việc lấy snapshot Allocation/Request cũng cần nhất quán; nếu trạng thái thay đổi trong khi thu thập, đồ thị có thể không phản ánh một thời điểm hợp lệ.

## 12. Recovery: thoát khỏi deadlock

Sau khi phát hiện, hệ thống cần phá ít nhất một cạnh trong chu trình hoặc kết thúc một tiến trình để tài nguyên được giải phóng.

### Kết thúc tiến trình

- Dừng tất cả tiến trình trong chu trình: đơn giản nhưng mất nhiều công việc.
- Dừng từng tiến trình một cho đến khi chu trình biến mất: cần chọn nạn nhân và chạy phát hiện lại.

Tiêu chí chọn nạn nhân có thể dựa trên mức độ ưu tiên, thời gian đã chạy, lượng công việc đã hoàn thành, tài nguyên đang giữ, khả năng restart và ảnh hưởng đến người dùng.

### Thu hồi tài nguyên và rollback

Nếu tài nguyên có thể thu hồi an toàn, hệ thống có thể lấy lại từ một tiến trình, lưu checkpoint hoặc rollback tiến trình về trạng thái trước đó. Cần tính đến:

- Có thể khôi phục dữ liệu đang sửa không?
- Tiến trình có chịu được việc chạy lại không?
- Có gây starvation nếu luôn chọn cùng một nạn nhân không?
- Tài nguyên có thể chuyển quyền mà không làm hỏng trạng thái không?

Với mutex bảo vệ dữ liệu mutable, cưỡng bức mở khóa thường không an toàn. Trong ứng dụng, recovery phổ biến hơn là timeout, hủy một thao tác ở ranh giới an toàn, rollback transaction hoặc restart một worker/service.

## 13. Deadlock, starvation và livelock

Ba tình trạng này đều có thể khiến công việc không hoàn tất, nhưng nguyên nhân khác nhau:

| Tình trạng | Đặc điểm | Ví dụ |
|---|---|---|
| Deadlock | Nhóm tiến trình chờ vòng; không bên nào tự tiến triển | T1 giữ A chờ B, T2 giữ B chờ A |
| Starvation | Một tiến trình liên tục không được cấp tài nguyên vì chính sách hoặc cạnh tranh | Luồng ưu tiên thấp liên tục bị luồng ưu tiên cao vượt |
| Livelock | Các tiến trình vẫn hoạt động/thay đổi trạng thái nhưng không đạt tiến triển hữu ích | Hai bên liên tục nhường nhau rồi thử lại cùng lúc |

Timeout và random backoff có thể giảm một số livelock hoặc chờ vô hạn, nhưng không tự chứng minh rằng không có deadlock. Fair lock hoặc queueing policy có thể giảm starvation nhưng không loại bỏ chu trình chờ do thứ tự khóa.

## 14. Deadlock với lock, condition variable và thread pool

### Lấy nhiều khóa

Deadlock thường đến từ hai hàm lấy cùng tập khóa theo thứ tự khác nhau. Cần lập lock hierarchy và ghi rõ hàm nào có thể gọi khi đang giữ khóa nào.

### Condition variable

Condition variable thường được dùng cùng mutex. Luồng chờ cần kiểm tra predicate trong vòng lặp và gọi wait theo API để nhả mutex trong lúc ngủ, sau đó lấy lại mutex khi thức dậy. Nếu luồng giữ một mutex khác mà producer cần để cập nhật predicate, có thể tạo deadlock ở cấp ứng dụng.

Ví dụ mẫu:

```c
pthread_mutex_lock(&mutex);
while (!condition_is_true) {
    pthread_cond_wait(&condition, &mutex);
}
/* Dùng dữ liệu khi predicate đúng và mutex đang được giữ. */
pthread_mutex_unlock(&mutex);
```

Không chờ condition bằng cách giữ một khóa khác nếu luồng báo hiệu cần khóa đó để làm predicate đúng.

### Thread pool starvation và deadlock

Một thread pool có số worker cố định có thể bị kẹt nếu mọi worker đều chờ một task khác được xếp vào cùng pool, trong khi không còn worker rảnh để chạy task phụ thuộc. Đây có thể là **thread-starvation deadlock** dù không có chu trình mutex cổ điển.

Thiết kế tránh tình huống này bằng cách không block worker chờ task cùng pool, dùng async composition, tách pool cho công việc phụ thuộc, hoặc bảo đảm đủ năng lực chạy task cần thiết. Tăng số worker có thể che triệu chứng nhưng không giải quyết cấu trúc phụ thuộc nếu số lượng task không giới hạn.

## 15. Chẩn đoán deadlock trong chương trình thật

Khi ứng dụng treo, không nên kết luận ngay là deadlock. Thu thập trạng thái ở cùng thời điểm:

1. Lấy thread dump hoặc stack trace của tất cả thread.
2. Xác định mỗi thread đang chờ mutex, condition, semaphore, I/O hay task future nào.
3. Tìm owner của tài nguyên đang chờ nếu runtime/công cụ cung cấp.
4. Vẽ cạnh `Thread A → Thread B` khi A chờ tài nguyên do B giữ.
5. Tìm chu trình trong wait-for graph.
6. Kiểm tra thread giữ khóa có đang chờ I/O, callback hoặc tài nguyên khác không.
7. Đối chiếu lock order trong các đường code và error path.
8. Kiểm tra pool exhaustion, nested future wait và lock bên trong callback.

### Công cụ thường dùng

- **GDB:** `thread apply all bt` để lấy backtrace của mọi thread trên Linux.
- **pstack/eu-stack:** lấy stack trace của tiến trình khi công cụ có sẵn.
- **Java:** `jstack` hoặc thread dump từ runtime để xem monitor/ownable synchronizer.
- **Go:** goroutine dump và block profile để tìm goroutine chờ channel/mutex.
- **Linux perf/ftrace/eBPF:** quan sát thời gian chờ khóa hoặc scheduler khi cần điều tra sâu.
- **Lockdep:** trong Linux kernel, phát hiện một số chu trình thứ tự khóa khi chạy đường code được instrument.

Một stack trace đơn lẻ chỉ cho biết thread đang dừng ở đâu; để chứng minh deadlock cần ghép thông tin owner và waiter thành đồ thị phụ thuộc.

## 16. Bài tập phân tích sơ đồ chờ

Xét ba tiến trình và ba mutex A, B, C:

| Tiến trình | Đang giữ | Đang chờ |
|---|---|---|
| P1 | A | B |
| P2 | B | C |
| P3 | C | A |

### Yêu cầu

1. Vẽ RAG với process node, resource node và các cạnh request/assignment.
2. Chuyển thành WFG.
3. Chỉ ra chu trình.
4. Nêu bốn điều kiện Coffman trong tình huống.
5. Đề xuất một quy tắc thứ tự khóa có thể phá chu trình.

### Lời giải gợi ý

RAG có các cạnh:

- `A → P1`, `P1 → B`.
- `B → P2`, `P2 → C`.
- `C → P3`, `P3 → A`.

WFG:

```mermaid
flowchart LR
    P1((P1)) --> P2((P2))
    P2 --> P3((P3))
    P3 --> P1
```

Chu trình là `P1 → P2 → P3 → P1`. Nếu mỗi mutex có một instance, nhóm ba tiến trình bị deadlock. Có thể áp đặt thứ tự `A < B < C` và yêu cầu mọi tiến trình lấy khóa theo thứ tự tăng dần.

## 17. Checklist thiết kế để giảm deadlock

- Liệt kê mọi mutex, semaphore và tài nguyên có quyền sở hữu.
- Xác định nơi lấy và nhả từng tài nguyên.
- Đặt thứ tự toàn cục cho các khóa có thể cùng được lấy.
- Tránh gọi callback, plugin hoặc code không kiểm soát khi đang giữ khóa.
- Tránh chờ I/O hoặc future trong critical section nếu thao tác đó cần cùng tài nguyên.
- Giữ critical section ngắn và không thực hiện công việc chậm bên trong.
- Dùng RAII, `defer` hoặc cleanup path để bảo đảm nhả khóa khi có lỗi/exception.
- Thiết kế timeout/cancellation ở ranh giới an toàn, không tự ý cưỡng bức mở mutex.
- Kiểm thử nhiều lịch thực thi và bật công cụ phát hiện lock-order inversion khi có thể.
- Theo dõi thời gian chờ khóa, số thread bị block và thread pool queue depth.

## Câu hỏi tự kiểm tra

1. Deadlock khác một luồng chờ mutex thông thường ở điểm nào?
2. Kể tên và giải thích bốn điều kiện Coffman.
3. Trong RAG, cạnh `P → R` và `R → P` biểu thị điều gì?
4. Vì sao chu trình trong RAG với một instance mỗi loại tài nguyên là bằng chứng deadlock?
5. Vì sao chu trình chưa đủ kết luận deadlock khi một loại tài nguyên có nhiều instance?
6. Wait-for graph được tạo từ RAG như thế nào?
7. Vì sao thứ tự khóa toàn cục phá được circular wait?
8. Safe state khác deadlock state như thế nào?
9. Banker’s algorithm cần những dữ liệu nào?
10. Phân biệt deadlock, starvation và livelock.

### Gợi ý trả lời

- Deadlock là chu trình phụ thuộc khiến nhóm tiến trình không thể tự tiến triển; chờ thông thường có thể kết thúc khi owner giải phóng tài nguyên.
- Bốn điều kiện là mutual exclusion, hold and wait, no preemption và circular wait.
- `P → R` là yêu cầu; `R → P` là cấp phát instance cho tiến trình.
- Với một instance, mỗi cạnh chờ chỉ có một owner; chu trình khép kín khiến mỗi tiến trình chờ tiến trình kế tiếp.
- Với nhiều instance, một instance khác có thể được trả lại và cho phép tiến trình tiếp tục.
- WFG bỏ node tài nguyên; nối Pi đến Pj nếu Pi chờ tài nguyên do Pj giữ.
- Thứ tự khóa tăng dần khiến chuỗi chờ không thể quay về khóa thấp hơn để khép vòng.
- Safe state có ít nhất một thứ tự hoàn tất mọi tiến trình; unsafe chưa chắc đã deadlock ngay.
- Banker’s algorithm dùng Available, Allocation, Max và Need.
- Deadlock là chờ vòng; starvation là bị bỏ đói; livelock là hoạt động liên tục nhưng không tiến triển hữu ích.

## Ghi nhớ

Deadlock xảy ra khi một nhóm tiến trình chờ tài nguyên theo vòng và không thể tự giải phóng vòng chờ. Bốn điều kiện Coffman cần cùng tồn tại là mutual exclusion, hold and wait, no preemption và circular wait. Resource-allocation graph biểu diễn tiến trình, tài nguyên, yêu cầu và cấp phát; với tài nguyên một instance, chu trình cho biết deadlock. Wait-for graph rút gọn quan hệ đó thành các cạnh giữa tiến trình. Với nhiều instance, chu trình đơn thuần chưa đủ kết luận. Có thể ngăn deadlock bằng cách phá ít nhất một điều kiện, phổ biến nhất là áp đặt thứ tự khóa toàn cục; avoidance dùng trạng thái an toàn, detection tìm chu trình hoặc tập tiến trình kẹt, còn recovery phá chu trình bằng kết thúc/rollback/thu hồi có kiểm soát. Khi chẩn đoán, hãy xác định cả waiter lẫn owner rồi dựng đồ thị phụ thuộc trước khi kết luận.
