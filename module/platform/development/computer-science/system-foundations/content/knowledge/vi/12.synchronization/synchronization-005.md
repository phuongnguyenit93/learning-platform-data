# Monitor và kiểm tra điều kiện chờ bằng vòng lặp

Khi nhiều luồng cùng truy cập một cấu trúc dữ liệu, mutex giúp bảo vệ vùng dữ liệu dùng chung khỏi các thao tác đồng thời không an toàn. Nhưng khóa chỉ giải quyết câu hỏi “ai được vào vùng tới hạn”; nó chưa giải quyết câu hỏi “khi nào một luồng có thể tiếp tục?”. Ví dụ, một consumer muốn lấy phần tử từ hàng đợi nhưng hàng đợi đang rỗng. Consumer cần ngủ để không chiếm CPU trong lúc chờ producer thêm dữ liệu, rồi thức dậy và kiểm tra lại trạng thái.

**Monitor** là một cấu trúc đồng bộ hóa kết hợp dữ liệu dùng chung, các thao tác trên dữ liệu và cơ chế loại trừ tương hỗ. Bên trong monitor, mỗi lần chỉ một luồng được thực thi thao tác bảo vệ trạng thái. Để chờ một điều kiện, monitor thường dùng **condition variable**. Khi gọi wait, luồng nhả khóa và ngủ một cách nguyên tử; khi được đánh thức, nó lấy lại khóa rồi kiểm tra điều kiện.

Quy tắc quan trọng nhất là **luôn kiểm tra điều kiện trong vòng lặp while**. Một luồng được đánh thức không có nghĩa điều kiện đã đúng: nó có thể thức dậy giả, một luồng khác có thể lấy tài nguyên trước, hoặc tín hiệu có thể được gửi cho một waiter trong khi trạng thái thay đổi thêm. Bài học này giải thích monitor, condition variable, lost wakeup, spurious wakeup, semantics của signal/notify và cách áp dụng mẫu chờ đúng trong producer-consumer.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích monitor và các thành phần: trạng thái dùng chung, thao tác, mutex và condition variable.
2. Phân biệt mutex, condition variable và semaphore.
3. Mô tả thao tác wait: nhả mutex, ngủ và lấy lại mutex trước khi tiếp tục.
4. Giải thích vì sao phải kiểm tra predicate trong vòng lặp while.
5. Nhận diện spurious wakeup, lost wakeup và race giữa signal với thao tác chờ.
6. Phân biệt semantics Mesa và Hoare ở mức khái niệm.
7. Chọn signal/notify hoặc broadcast/notifyAll phù hợp với số waiter và điều kiện cần đánh thức.
8. Cài đặt producer-consumer với hàng đợi giới hạn bằng pthread mutex và condition variable.
9. Giải thích cách Java intrinsic monitor triển khai synchronized, wait, notify và notifyAll.
10. Thiết kế timeout, shutdown và đồng bộ trạng thái sao cho tránh deadlock và lỗi đánh thức.

## 1. Monitor là gì?

### 1.1. Monitor kết hợp dữ liệu và thao tác

**Monitor** là một abstraction đồng bộ hóa đóng gói:

- **Shared state:** dữ liệu dùng chung mà nhiều luồng cần truy cập.
- **Monitor procedures/methods:** các thao tác đọc hoặc cập nhật dữ liệu đó.
- **Mutual exclusion:** tại một thời điểm chỉ một luồng được thực thi bên trong monitor theo semantics của monitor.
- **Condition variables:** các hàng đợi chờ giúp luồng ngủ khi predicate chưa thỏa mãn.

Ví dụ monitor cho hàng đợi có giới hạn:

~~~text
Monitor BoundedBuffer
┌────────────────────────────────────────────┐
│ Shared state:                              │
│   buffer, head, tail, count                │
│                                            │
│ Procedures:                                │
│   put(item)                                │
│   take()                                   │
│                                            │
│ Mutual exclusion:                          │
│   một luồng thao tác trạng thái mỗi lúc    │
│                                            │
│ Condition variables:                       │
│   not_empty                                │
│   not_full                                 │
└────────────────────────────────────────────┘
~~~

Producer gọi put để thêm phần tử. Nếu buffer đầy, producer chờ not_full. Consumer gọi take để lấy phần tử. Nếu buffer rỗng, consumer chờ not_empty. Khi trạng thái thay đổi, luồng đang thao tác có thể báo hiệu cho waiter phù hợp.

Monitor giúp đặt quy tắc bảo vệ dữ liệu gần với chính dữ liệu đó. Người dùng monitor không cần tự phối hợp nhiều khóa rời rạc nếu abstraction được thiết kế tốt.

### 1.2. Monitor không phải chỉ là mutex

Mutex chỉ cung cấp quyền sở hữu khóa tại một thời điểm. Nó không tự mô tả điều kiện nghiệp vụ như “hàng đợi không rỗng” hay “tài nguyên đã sẵn sàng”.

Condition variable cho phép một luồng chờ cho đến khi có luồng khác báo rằng trạng thái có thể đã thay đổi. Predicate thực tế vẫn nằm trong dữ liệu dùng chung.

Một monitor thường dùng mutex để bảo vệ predicate và condition variable để chờ thay đổi predicate:

~~~text
                 Mutex
                   │
        ┌──────────┴──────────┐
        │                    │
   Shared state         Condition variable
   predicate             wait / signal
        │                    │
        └────── phối hợp ────┘
~~~

### 1.3. Entry queue và condition wait set

Trong mô hình monitor kinh điển, có thể hình dung hai nhóm luồng:

- **Entry queue:** luồng muốn vào monitor nhưng đang chờ quyền truy cập độc quyền.
- **Condition wait set:** luồng đã vào monitor, phát hiện predicate chưa đúng, gọi wait và ngủ trên một condition.

Khi một luồng rời monitor hoặc nhả khóa, luồng trong entry queue có thể được cấp quyền vào. Khi condition được signal, một waiter có thể chuyển về trạng thái sẵn sàng để tranh quyền vào monitor lại. Cách triển khai chi tiết phụ thuộc ngôn ngữ và runtime.

## 2. Predicate: điều kiện thực sự cần chờ

### 2.1. Predicate là trạng thái, không phải tín hiệu

**Predicate** là biểu thức Boolean mô tả khi nào một thao tác có thể tiếp tục an toàn. Ví dụ:

- Consumer: count > 0 — hàng đợi có ít nhất một phần tử.
- Producer: count < capacity — còn chỗ trống trong hàng đợi.
- Worker: shutdown == true hoặc work_available — có công việc hoặc hệ thống đang dừng.
- Thread chờ kết quả: result_ready == true.

Condition variable không lưu giá trị Boolean và không giữ lại signal như một token. Nó chỉ là cơ chế cho các luồng ngủ và được đánh thức. Trạng thái có ý nghĩa nằm trong predicate được bảo vệ bởi mutex.

### 2.2. Vì sao phải kiểm tra predicate dưới mutex?

Giả sử consumer kiểm tra count == 0 mà không giữ mutex. Ngay sau khi consumer thấy hàng đợi rỗng, producer có thể thêm phần tử và gửi signal. Nếu consumer chưa thực sự bắt đầu chờ khi signal xảy ra, nó có thể bỏ lỡ signal rồi ngủ mãi dù hàng đợi đã có dữ liệu.

Để tránh race này:

1. Consumer lấy mutex.
2. Consumer kiểm tra predicate.
3. Nếu predicate sai, consumer gọi wait trên condition variable.
4. Wait nhả mutex và đăng ký việc chờ theo thao tác nguyên tử của API.
5. Producer lấy cùng mutex, thay đổi predicate và signal.
6. Consumer thức dậy, lấy lại mutex rồi kiểm tra predicate lần nữa.

Điều kiện và thao tác cập nhật liên quan phải tuân theo cùng một quy tắc khóa. Không kiểm tra predicate ngoài khóa rồi mới khóa để chờ.

## 3. Condition variable và thao tác wait

### 3.1. Wait làm ba việc gắn liền nhau

Với condition variable gắn với mutex, thao tác wait có ngữ nghĩa khái quát:

1. Đưa luồng vào trạng thái chờ trên condition variable.
2. Nhả mutex một cách nguyên tử với việc bắt đầu chờ, để luồng khác có thể cập nhật predicate và signal.
3. Khi được đánh thức, lấy lại mutex trước khi wait trả quyền điều khiển cho chương trình.

~~~text
Luồng consumer                 Luồng producer
---------------                ---------------
lock(mutex)
kiểm tra count == 0
cond_wait(cv, mutex)
  ├─ đăng ký chờ
  ├─ nhả mutex
  └─ ngủ                         lock(mutex)
                                thêm phần tử
                                signal(cv)
                                unlock(mutex)
được đánh thức
lấy lại mutex
kiểm tra count lần nữa
tiếp tục nếu predicate đúng
~~~

Trong POSIX, pthread_cond_wait(&cv, &mutex) thực hiện thao tác nhả mutex và chờ theo cách tránh khoảng trống giữa hai hành động. Khi hàm trả về, mutex đã được khóa lại bởi luồng gọi.

### 3.2. Wait không có nghĩa là predicate đã đúng

Một waiter có thể thức dậy nhưng vẫn không thể tiếp tục. Ví dụ hai consumer cùng chờ hàng đợi rỗng:

1. Producer thêm đúng một phần tử và signal.
2. Consumer A thức dậy, lấy mutex và lấy phần tử đó.
3. Consumer A nhả mutex.
4. Consumer B cũng thức dậy do một lý do hợp lệ khác hoặc spurious wakeup.
5. Consumer B lấy mutex nhưng hàng đợi lại rỗng.

Vì thế, khi wait trả về, chương trình phải kiểm tra lại predicate. Chỉ tiếp tục khi trạng thái hiện tại dưới mutex thực sự cho phép thao tác.

### 3.3. Spurious wakeup

**Spurious wakeup** là việc một luồng chờ được đánh thức dù không có signal/notify tương ứng làm predicate trở thành đúng. Một số API cho phép hiện tượng này; lập trình viên phải viết mã chịu được nó.

Ngoài spurious wakeup, còn có đánh thức cạnh tranh: một signal hợp lệ đánh thức waiter, nhưng luồng khác lấy tài nguyên trước. Cả hai trường hợp đều dẫn tới cùng quy tắc: kiểm tra lại predicate sau mỗi lần wait.

## 4. Vì sao phải dùng while thay vì if?

### 4.1. Mẫu sai: chỉ kiểm tra một lần

~~~c
pthread_mutex_lock(&mutex);

if (count == 0) {
    pthread_cond_wait(&not_empty, &mutex);
}

/* Sai: giả định wait trả về thì count chắc chắn > 0 */
item = remove_item();

pthread_mutex_unlock(&mutex);
~~~

Nếu luồng thức dậy giả hoặc một consumer khác đã lấy phần tử, count vẫn có thể bằng 0. Lệnh remove_item có thể đọc dữ liệu không hợp lệ hoặc làm hỏng trạng thái hàng đợi.

### 4.2. Mẫu đúng: kiểm tra trong vòng lặp

~~~c
pthread_mutex_lock(&mutex);

while (count == 0) {
    pthread_cond_wait(&not_empty, &mutex);
}

item = remove_item();

pthread_mutex_unlock(&mutex);
~~~

Vòng lặp bảo đảm:

- Predicate được kiểm tra khi mutex đang được giữ.
- Nếu predicate vẫn sai sau khi thức dậy, luồng tiếp tục chờ.
- Nếu một luồng khác lấy tài nguyên trước, waiter còn lại không sử dụng dữ liệu đã hết.
- Spurious wakeup không làm chương trình đi qua điều kiện sai.

**Quy tắc thực hành:**

~~~c
lock(mutex);
while (!predicate) {
    wait(condition, mutex);
}
perform_operation();
unlock(mutex);
~~~

Đây là mẫu chuẩn cho condition variable. Không thay while bằng if, kể cả khi trong thử nghiệm chỉ có một producer và một consumer.

### 4.3. Điều kiện có nhiều nhánh kết thúc

Nếu luồng có thể chờ vì nhiều lý do, predicate nên mô tả tất cả điều kiện cho phép tiếp tục hoặc thoát. Ví dụ worker chờ công việc hoặc shutdown:

~~~c
pthread_mutex_lock(&mutex);

while (queue_empty() && !shutdown_requested) {
    pthread_cond_wait(&work_available, &mutex);
}

if (queue_empty() && shutdown_requested) {
    pthread_mutex_unlock(&mutex);
    return NULL;
}

/* Có công việc: lấy và xử lý */
~~~

Khi shutdown được bật, luồng quản lý cần signal hoặc broadcast để các worker đang ngủ thức dậy và kiểm tra cờ shutdown.

## 5. Lost wakeup và cách tránh

### 5.1. Lost wakeup là gì?

**Lost wakeup** xảy ra khi một luồng cần chờ nhưng bỏ lỡ tín hiệu do việc kiểm tra trạng thái và đăng ký chờ không được phối hợp nguyên tử. Signal không phải token được giữ lại cho người đến sau.

Một trình tự lỗi minh họa khi không dùng đúng mutex:

~~~text
Consumer                         Producer
--------                         --------
đọc count == 0
                                 thêm item
                                 signal(not_empty)
bắt đầu wait(not_empty)
ngủ dù item đã tồn tại
~~~

Consumer đã kiểm tra predicate trước khi producer cập nhật, nhưng chưa đăng ký chờ khi producer signal. Vì signal không được lưu lại, consumer có thể ngủ dù hàng đợi không còn rỗng.

### 5.2. Khóa cùng mutex giải quyết race

Trình tự đúng:

~~~text
Consumer                         Producer
--------                         --------
lock(mutex)
kiểm tra count == 0
cond_wait(cv, mutex)
  đăng ký chờ và nhả khóa
                                 lock(mutex)
                                 thêm item
                                 signal(cv)
                                 unlock(mutex)
thức dậy, lấy lại khóa
kiểm tra count > 0
lấy item
unlock(mutex)
~~~

Producer không thể thay đổi predicate giữa lúc consumer kiểm tra dưới mutex và thời điểm consumer thực hiện wait nhả mutex theo cơ chế nguyên tử. Vì vậy, producer hoặc phải chờ consumer bắt đầu wait rồi mới vào cập nhật, hoặc consumer sẽ thấy predicate đã đổi trước khi quyết định chờ ở một lần kiểm tra tiếp theo.

### 5.3. Signal không phải dữ liệu

Nếu không có waiter, pthread_cond_signal không tạo một tín hiệu được lưu để waiter tương lai nhận. Đây là lý do chương trình luôn phải kiểm tra predicate ngay cả khi vừa gọi wait hoặc khi một sự kiện có vẻ đã xảy ra.

Ví dụ, nếu producer thêm phần tử trước khi consumer bắt đầu, consumer lấy mutex và thấy count > 0 thì không cần wait. Nó tiếp tục dựa trên trạng thái hàng đợi, không cần nhận lại signal cũ.

## 6. Signal và broadcast

### 6.1. Signal đánh thức một waiter

pthread_cond_signal đánh thức ít nhất một luồng đang chờ trên condition variable nếu có waiter. API không hứa waiter nào sẽ được chọn hoặc waiter đó sẽ chạy ngay lập tức.

Dùng signal khi một thay đổi trạng thái thường chỉ cho phép một luồng tiếp tục, ví dụ thêm một phần tử vào hàng đợi có thể đánh thức một consumer.

### 6.2. Broadcast đánh thức mọi waiter

pthread_cond_broadcast đánh thức tất cả luồng đang chờ trên condition variable. Chúng trở thành runnable, nhưng phải lần lượt lấy mutex. Khi từng luồng lấy được khóa, mỗi luồng vẫn phải kiểm tra predicate.

Broadcast phù hợp khi:

- Shutdown thay đổi và tất cả worker cần thoát.
- Một thay đổi trạng thái có thể cho phép nhiều waiter tiến triển.
- Không thể xác định chính xác waiter nào cần thức dậy.
- Predicate chung có thể đúng cho nhiều luồng.

Broadcast có thể gây **thundering herd**: nhiều luồng thức dậy cùng lúc, tranh mutex, rồi phần lớn lại ngủ vì điều kiện không còn đúng.

### 6.3. Dùng condition variable riêng cho predicate riêng

Nếu cùng một condition variable chứa nhiều loại waiter với predicate khác nhau, signal có thể đánh thức một waiter không thể tiến triển trong khi waiter phù hợp vẫn ngủ.

Ví dụ hàng đợi giới hạn thường dùng hai condition variable:

- not_empty: consumer chờ có phần tử.
- not_full: producer chờ còn chỗ.

Việc tách condition giúp signal đúng nhóm. Nếu chỉ có một condition chung và dùng signal, cần chứng minh mọi waiter có thể được đánh thức đều có cơ hội tiến triển; nếu không, có thể dùng broadcast hoặc thiết kế lại.

## 7. Mesa semantics và Hoare semantics

### 7.1. Hoare-style monitor

Trong semantics kiểu **Hoare**, khi một luồng gọi signal trên condition, quyền thực thi trong monitor được chuyển ngay cho waiter được đánh thức. Luồng signaler tạm nhường quyền cho waiter; sau đó signaler có thể tiếp tục theo quy tắc monitor.

Với mô hình chuyển quyền tức thời này, waiter có thể dựa vào điều kiện mà signaler vừa thiết lập tại thời điểm bàn giao, nếu monitor và giao thức được thiết kế đúng.

### 7.2. Mesa-style monitor

Trong semantics kiểu **Mesa**, signal chỉ làm waiter trở nên runnable. Luồng signaler tiếp tục giữ monitor cho đến khi rời monitor hoặc nhả khóa. Waiter được đánh thức phải cạnh tranh để lấy lại khóa; trong lúc đó, trạng thái có thể thay đổi thêm.

~~~text
Mesa-style:

Signaler:
  lock monitor
  cập nhật trạng thái
  signal(condition)
  tiếp tục chạy trong monitor
  unlock monitor

Waiter:
  được đánh thức
  chờ lấy lại monitor lock
  lấy được lock
  kiểm tra lại predicate
~~~

POSIX condition variable và Java intrinsic monitor thường được sử dụng theo kiểu Mesa: signal/notify không bàn giao mutex ngay lập tức. Vì vậy, mẫu while là bắt buộc trong thực hành.

### 7.3. Không giả định notify chuyển khóa

Trong Java, notify() hoặc notifyAll() không làm luồng gọi nhả intrinsic lock ngay tại lệnh notify. Luồng được đánh thức chỉ có thể tiếp tục sau khi luồng gọi rời synchronized block/method và nó lấy lại monitor lock.

Tương tự, pthread_cond_signal không tự mở mutex đang được giữ. Waiter được đánh thức phải lấy lại mutex trước khi pthread_cond_wait trả về.

## 8. Ví dụ POSIX: producer-consumer với bounded buffer

### 8.1. Bài toán

Một hàng đợi có dung lượng cố định CAPACITY. Producer tạo các số và thêm vào hàng đợi; consumer lấy số ra xử lý.

Hai điều kiện cần bảo vệ:

- Producer chỉ thêm khi count < CAPACITY.
- Consumer chỉ lấy khi count > 0.

Ta dùng:

- Một mutex bảo vệ buffer, head, tail, count và done.
- not_full để producer chờ khi hàng đợi đầy.
- not_empty để consumer chờ khi hàng đợi rỗng hoặc được đánh thức khi có dữ liệu/shutdown.

### 8.2. Mã C hoàn chỉnh

~~~c
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>

#define CAPACITY 4
#define ITEMS 10

static int buffer[CAPACITY];
static int head = 0;
static int tail = 0;
static int count = 0;
static int done = 0;

static pthread_mutex_t mutex = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t not_empty = PTHREAD_COND_INITIALIZER;
static pthread_cond_t not_full = PTHREAD_COND_INITIALIZER;

#define CHECK_PTHREAD(call) do {                    \
    int rc = (call);                                \
    if (rc != 0) {                                  \
        fprintf(stderr, #call " failed: %d\n", rc); \
        exit(EXIT_FAILURE);                        \
    }                                               \
} while (0)

static void *producer(void *arg) {
    (void)arg;

    for (int value = 1; value <= ITEMS; ++value) {
        CHECK_PTHREAD(pthread_mutex_lock(&mutex));

        while (count == CAPACITY) {
            CHECK_PTHREAD(pthread_cond_wait(&not_full, &mutex));
        }

        buffer[tail] = value;
        tail = (tail + 1) % CAPACITY;
        ++count;
        int current_count = count;

        CHECK_PTHREAD(pthread_cond_signal(&not_empty));
        CHECK_PTHREAD(pthread_mutex_unlock(&mutex));
        printf("produced %d (count=%d)\n", value, current_count);
    }

    CHECK_PTHREAD(pthread_mutex_lock(&mutex));
    done = 1;
    CHECK_PTHREAD(pthread_cond_broadcast(&not_empty));
    CHECK_PTHREAD(pthread_mutex_unlock(&mutex));

    return NULL;
}

static void *consumer(void *arg) {
    (void)arg;

    for (;;) {
        CHECK_PTHREAD(pthread_mutex_lock(&mutex));

        while (count == 0 && !done) {
            CHECK_PTHREAD(pthread_cond_wait(&not_empty, &mutex));
        }

        if (count == 0 && done) {
            CHECK_PTHREAD(pthread_mutex_unlock(&mutex));
            break;
        }

        int value = buffer[head];
        head = (head + 1) % CAPACITY;
        --count;
        int current_count = count;

        CHECK_PTHREAD(pthread_cond_signal(&not_full));
        CHECK_PTHREAD(pthread_mutex_unlock(&mutex));
        printf("consumed %d (count=%d)\n", value, current_count);
    }

    return NULL;
}

int main(void) {
    pthread_t producer_thread;
    pthread_t consumer_thread;

    CHECK_PTHREAD(pthread_create(
        &consumer_thread, NULL, consumer, NULL));
    CHECK_PTHREAD(pthread_create(
        &producer_thread, NULL, producer, NULL));

    CHECK_PTHREAD(pthread_join(producer_thread, NULL));
    CHECK_PTHREAD(pthread_join(consumer_thread, NULL));

    CHECK_PTHREAD(pthread_cond_destroy(&not_empty));
    CHECK_PTHREAD(pthread_cond_destroy(&not_full));
    CHECK_PTHREAD(pthread_mutex_destroy(&mutex));

    return 0;
}
~~~

Biên dịch trên Linux:

~~~sh
gcc -std=c11 -Wall -Wextra -O2 -pthread bounded_buffer.c -o bounded_buffer
./bounded_buffer
~~~

Thứ tự dòng produced/consumed có thể thay đổi giữa các lần chạy vì scheduler quyết định thời điểm hai luồng được thực thi. Tuy nhiên, mọi giá trị được producer đưa vào phải được consumer lấy ra đúng một lần trong ví dụ này.

### 8.3. Vì sao ví dụ dùng while?

Producer:

~~~c
while (count == CAPACITY) {
    pthread_cond_wait(&not_full, &mutex);
}
~~~

Ngay cả khi producer được đánh thức, một producer khác có thể đã lấy mutex trước và lấp đầy buffer. Vì vậy, producer phải kiểm tra lại count < CAPACITY.

Consumer:

~~~c
while (count == 0 && !done) {
    pthread_cond_wait(&not_empty, &mutex);
}
~~~

Consumer chỉ được lấy phần tử khi count > 0. Nếu producer kết thúc và đặt done, broadcast đánh thức consumer để nó thoát khi hàng đợi đã rỗng. Nếu còn dữ liệu, consumer vẫn lấy hết dữ liệu trước khi thoát.

### 8.4. Vì sao cập nhật trạng thái và signal nằm dưới mutex?

Trong ví dụ, producer cập nhật buffer và count khi giữ mutex, sau đó signal trước khi nhả mutex. Consumer chỉ quan sát các trường này khi giữ cùng mutex.

Điều này bảo đảm:

- Không có hai luồng đồng thời sửa cấu trúc vòng đệm.
- Predicate và dữ liệu được nhìn thấy nhất quán.
- Không có khoảng trống giữa việc kiểm tra predicate và đăng ký wait.
- Consumer không đọc phần tử trước khi producer hoàn tất cập nhật.

POSIX cho phép signal condition variable trong hoặc ngoài mutex tùy giao thức, nhưng cập nhật predicate phải được đồng bộ đúng. Giữ mutex trong lúc cập nhật và signal thường làm luồng điều khiển dễ kiểm tra hơn.

## 9. Monitor trong Java

### 9.1. synchronized là monitor lock

Mỗi object Java có intrinsic monitor. Khối synchronized(object) hoặc synchronized method lấy monitor lock của object. Chỉ một luồng có thể giữ cùng intrinsic monitor tại một thời điểm.

Các phương thức wait, notify và notifyAll thuộc Object và phải được gọi khi luồng đang sở hữu monitor tương ứng.

### 9.2. Ví dụ bounded buffer đơn giản

~~~java
import java.util.ArrayDeque;
import java.util.Queue;

final class BoundedBuffer<T> {
    private final Queue<T> queue = new ArrayDeque<>();
    private final int capacity;

    BoundedBuffer(int capacity) {
        if (capacity <= 0) {
            throw new IllegalArgumentException("capacity must be positive");
        }
        this.capacity = capacity;
    }

    public synchronized void put(T item) throws InterruptedException {
        while (queue.size() == capacity) {
            wait();
        }

        queue.add(item);
        notifyAll();
    }

    public synchronized T take() throws InterruptedException {
        while (queue.isEmpty()) {
            wait();
        }

        T item = queue.remove();
        notifyAll();
        return item;
    }
}
~~~

- synchronized bảo vệ queue và capacity.
- wait nhả intrinsic monitor lock khi luồng ngủ.
- Khi được đánh thức, luồng phải lấy lại monitor lock trước khi wait trả về.
- notifyAll đánh thức các luồng đang chờ trên cùng monitor; mỗi luồng phải chờ lấy khóa và kiểm tra lại predicate.
- while xử lý spurious wakeup và cạnh tranh tài nguyên.

Ví dụ dùng một monitor và notifyAll để đơn giản hóa. Với hệ thống cần throughput cao, java.util.concurrent cung cấp cấu trúc như ArrayBlockingQueue, BlockingQueue và các primitive đồng bộ đã được triển khai, kiểm thử.

### 9.3. notify và notifyAll

- notify() đánh thức một waiter tùy chọn trên monitor.
- notifyAll() đánh thức tất cả waiter trên monitor.

Nếu một monitor có nhiều loại waiter với predicate khác nhau, notify() có thể đánh thức sai loại luồng. Ví dụ producer và consumer cùng wait trên một object; notify có thể chọn một producer khác đang chờ buffer chưa đầy, trong khi consumer đang cần dữ liệu. Nếu waiter được chọn không thể tiến triển và không có signal tiếp theo, hệ thống có thể bị kẹt.

Dùng condition riêng như Condition notFull và Condition notEmpty trong ReentrantLock, hoặc dùng notifyAll khi phù hợp, giúp tránh vấn đề này. notifyAll có thể gây nhiều luồng thức dậy không cần thiết, nên phải cân bằng tính đúng và chi phí.

## 10. Timeout và chờ có giới hạn thời gian

### 10.1. Timed wait

Một số hệ thống cho phép luồng chờ đến khi predicate đúng hoặc hết thời gian:

- POSIX: pthread_cond_timedwait.
- Java: Object.wait(timeout) hoặc Condition.await(timeout, unit).

Timed wait hữu ích khi ứng dụng cần giới hạn thời gian phản hồi, kiểm tra định kỳ hoặc hủy yêu cầu nếu quá hạn.

### 10.2. Timeout không thay thế predicate

Khi timed wait trả về do timeout, trạng thái có thể vừa thay đổi. Luồng vẫn phải lấy mutex và kiểm tra predicate. Không nên suy ra chỉ từ timeout rằng điều kiện chắc chắn sai hoặc tài nguyên chắc chắn chưa sẵn sàng.

Với POSIX, pthread_cond_timedwait dùng thời điểm tuyệt đối theo clock được cấu hình cho condition variable; mutex được lấy lại khi hàm trả về, kể cả trong trường hợp timeout. Mã phải kiểm tra mã trả về và predicate theo đúng giao thức.

### 10.3. Dùng clock đơn điệu cho timeout

Nếu deadline là khoảng thời gian chờ, clock hệ thống có thể bị điều chỉnh bởi đồng bộ thời gian hoặc người quản trị. Clock đơn điệu (monotonic clock) phù hợp hơn để đo khoảng thời gian vì không lùi theo chỉnh đồng hồ dân sự.

POSIX cho phép cấu hình clock cho condition variable bằng pthread_condattr_setclock trên hệ thống hỗ trợ. API và khả năng hỗ trợ tùy nền tảng.

## 11. Shutdown và hủy luồng đang chờ

Một hệ thống worker cần cách thông báo rằng không còn công việc mới. Cờ shutdown là một phần của predicate:

~~~c
while (queue_empty() && !shutdown_requested) {
    pthread_cond_wait(&work_available, &mutex);
}

if (queue_empty() && shutdown_requested) {
    /* thoát worker */
}
~~~

Luồng điều phối cần:

1. Lấy mutex.
2. Cập nhật shutdown_requested.
3. Signal hoặc broadcast condition phù hợp.
4. Nhả mutex.
5. Join các worker để đợi chúng kết thúc.

Nếu chỉ đặt cờ shutdown mà không đánh thức worker đang ngủ, worker có thể không bao giờ kiểm tra lại cờ. Ngược lại, nếu broadcast mà không cập nhật trạng thái dưới mutex, waiter có thể thức dậy nhưng vẫn thấy predicate cũ và ngủ tiếp.

Hủy luồng bất đồng bộ khi đang giữ mutex có thể làm khóa không bao giờ được nhả. Ưu tiên cooperative cancellation: cập nhật trạng thái, đánh thức waiter, để luồng tự thoát tại điểm an toàn rồi join.

## 12. Memory visibility và quan hệ happens-before

Mutex không chỉ ngăn hai luồng cùng sửa dữ liệu tại một thời điểm. Thao tác unlock và lock còn tạo quan hệ đồng bộ để các cập nhật trước unlock được luồng lấy lại cùng mutex quan sát sau lock theo mô hình bộ nhớ của nền tảng.

Với condition variable, tín hiệu đánh thức không thay thế việc đồng bộ dữ liệu. Predicate và shared state vẫn phải được bảo vệ bởi mutex hoặc cơ chế atomic có memory ordering được thiết kế đúng.

Không nên:

- Ghi cờ ready không đồng bộ rồi chỉ signal condition.
- Đọc queue ngoài mutex vì “đã nhận notify”.
- Dùng volatile như một thay thế cho mutex/atomic trong chương trình đa luồng C/C++.
- Giả định CPU cache coherence tự tạo ra thứ tự đồng bộ mà ngôn ngữ không bảo đảm.

Cách dễ kiểm tra nhất là giữ predicate và dữ liệu liên quan dưới cùng mutex, thay đổi trạng thái trước khi signal, và luôn kiểm tra lại predicate sau wait.

## 13. Monitor, semaphore và event khác nhau thế nào?

| Primitive | Trạng thái được biểu diễn | Thường dùng cho |
| --- | --- | --- |
| **Mutex** | Quyền sở hữu khóa | Bảo vệ vùng dữ liệu dùng chung |
| **Condition variable** | Không lưu predicate; có hàng đợi waiter | Ngủ đến khi trạng thái có thể đã thay đổi |
| **Monitor** | Dữ liệu + thao tác + mutual exclusion + condition | Đóng gói giao thức đồng bộ cho một đối tượng |
| **Semaphore** | Bộ đếm token | Giới hạn số tài nguyên hoặc báo số đơn vị công việc |
| **Event** | Cờ hoặc trạng thái sự kiện theo API | Báo một sự kiện đã xảy ra; semantics giữ/trả trạng thái tùy loại |
| **Barrier** | Số luồng cần đến điểm đồng bộ | Chờ một nhóm luồng cùng tới một pha |

Semaphore có bộ đếm: nếu không có waiter, một lần post có thể tăng số token để waiter tương lai nhận. Condition variable không hoạt động như vậy; signal khi không có waiter thường không được lưu. Vì vậy, không thể thay condition variable bằng semaphore hoặc ngược lại mà không xem xét giao thức trạng thái.

## 14. Deadlock và các lỗi khi dùng monitor

### 14.1. Quên nhả khóa

Nếu luồng rời hàm khi vẫn giữ mutex, các luồng khác có thể chờ vô hạn. Dùng cấu trúc cleanup, RAII trong C++ hoặc try/finally/synchronized trong Java để bảo đảm khóa được nhả đúng cách.

### 14.2. Chờ trên condition khi không giữ mutex

POSIX yêu cầu mutex truyền cho pthread_cond_wait phải được khóa bởi luồng gọi. Java yêu cầu luồng sở hữu intrinsic monitor trước khi gọi wait/notify. Vi phạm có thể gây lỗi hoặc ngoại lệ.

### 14.3. Signal mà không cập nhật predicate

Signal không tự làm predicate đúng. Nếu waiter thức dậy, kiểm tra trạng thái và thấy điều kiện vẫn sai, nó phải chờ tiếp. Cần xác định rõ trạng thái nào thay đổi và ai có quyền cập nhật.

### 14.4. Khóa lồng nhau sai thứ tự

Nếu monitor A gọi monitor B trong khi luồng khác giữ B rồi gọi A, có thể tạo chu trình chờ và deadlock. Đặt thứ tự khóa toàn cục hoặc tránh gọi code bên ngoài khi đang giữ monitor.

### 14.5. Gọi hàm chậm trong monitor

I/O, gọi mạng hoặc xử lý lâu bên trong monitor làm các luồng khác không thể vào thao tác được bảo vệ. Giữ vùng tới hạn ngắn; nếu cần, lấy snapshot trạng thái rồi xử lý ngoài khóa khi an toàn.

## 15. Quy trình thiết kế condition wait an toàn

Khi xây dựng một monitor, có thể kiểm tra lần lượt:

1. Xác định shared state và invariant phải luôn đúng.
2. Viết predicate chính xác cho từng thao tác chờ.
3. Chọn mutex bảo vệ predicate và dữ liệu liên quan.
4. Chọn condition variable riêng cho các nhóm waiter khác nhau nếu cần.
5. Khi vào thao tác, lock mutex rồi kiểm tra predicate trong while.
6. Nếu predicate sai, wait để nhả khóa và ngủ nguyên tử.
7. Khi wait trả về, kiểm tra lại predicate.
8. Cập nhật shared state dưới mutex.
9. Signal một waiter nếu chỉ một đơn vị tài nguyên/công việc mới sẵn sàng; broadcast khi nhiều waiter cần thức dậy hoặc khi shutdown.
10. Nhả mutex trên mọi đường thoát.
11. Kiểm tra timeout, interruption, cancellation và shutdown.
12. Kiểm thử với nhiều producer/consumer, tải cạnh tranh và công cụ phát hiện data race.

### 15.1. Checklist cho mỗi condition variable

| Câu hỏi | Điều cần xác nhận |
| --- | --- |
| Predicate là gì? | Biểu thức trạng thái cho phép tiếp tục |
| Ai cập nhật predicate? | Tất cả cập nhật tuân thủ cùng mutex hoặc giao thức atomic rõ ràng |
| Wait có nằm trong while? | Có, kiểm tra lại sau mọi lần thức dậy |
| Wait dùng mutex nào? | Mutex bảo vệ predicate |
| Khi nào signal? | Sau khi cập nhật trạng thái có thể làm predicate đúng |
| Signal hay broadcast? | Phù hợp số waiter và loại predicate |
| Shutdown có đánh thức waiter? | Có, cờ shutdown được cập nhật và broadcast |
| Timeout được xử lý ra sao? | Kiểm tra mã trả về và predicate sau khi lấy lại mutex |
| Có giữ khóa khi gọi code chậm? | Tránh nếu không cần thiết |
| Có đường thoát nào quên unlock? | Kiểm tra mọi nhánh và lỗi |

## 16. Bài tập tự kiểm tra

### Bài 1: monitor và mutex

Một mutex chỉ cho phép một luồng giữ khóa tại một thời điểm. Vì sao monitor còn cần condition variable?

**Gợi ý:** Mutex bảo vệ truy cập độc quyền; condition variable cho phép luồng ngủ khi predicate chưa đúng và được đánh thức khi trạng thái có thể đã thay đổi.

### Bài 2: while hay if?

Một consumer gọi pthread_cond_wait vì queue rỗng. Sau khi thức dậy, queue vẫn rỗng. Nêu hai nguyên nhân có thể xảy ra.

**Gợi ý:** Spurious wakeup; hoặc waiter khác lấy phần tử trước. Vì thế cần while để kiểm tra lại predicate.

### Bài 3: lost wakeup

Consumer kiểm tra queue rỗng mà không khóa mutex. Producer thêm item và signal trước khi consumer gọi wait. Điều gì có thể xảy ra?

**Gợi ý:** Consumer bỏ lỡ signal và ngủ dù queue đã có item. Kiểm tra predicate và wait phải được phối hợp bằng cùng mutex và thao tác wait nguyên tử nhả khóa/đăng ký chờ.

### Bài 4: signal không lưu token

Producer signal condition variable khi chưa có consumer nào chờ. Một consumer đến sau có nhận lại signal cũ không?

**Gợi ý:** Không. Consumer phải kiểm tra predicate; nếu queue đã có item thì lấy trực tiếp, nếu chưa có thì wait.

### Bài 5: signal hay broadcast?

Một hệ thống đặt shutdown = true; tất cả worker đang chờ trên condition variable cần thức dậy để thoát. Nên dùng thao tác nào?

**Gợi ý:** Broadcast/notifyAll để đánh thức tất cả waiter, sau khi cập nhật cờ shutdown dưới mutex.

### Bài 6: Mesa semantics

Trong Java, một luồng gọi notify rồi vẫn tiếp tục chạy trong synchronized block. Waiter được đánh thức có thể lập tức truy cập trạng thái không?

**Gợi ý:** Không. Waiter phải chờ notifier rời monitor và waiter lấy lại lock. Trong lúc đó trạng thái có thể thay đổi, nên dùng while.

### Bài 7: hai condition variable

Trong bounded buffer, vì sao nên có not_empty và not_full riêng?

**Gợi ý:** Consumer và producer có predicate khác nhau. Tách condition giúp signal đúng nhóm waiter, tránh đánh thức nhầm loại luồng.

### Bài 8: timeout

pthread_cond_timedwait trả ETIMEDOUT. Có thể kết luận predicate chắc chắn sai không?

**Gợi ý:** Không. Trạng thái có thể thay đổi gần thời điểm timeout. Mutex đã được lấy lại; hãy kiểm tra predicate và xử lý mã trả về.

### Bài 9: shutdown

Worker đang ngủ trong while queue rỗng. Main đặt cờ shutdown nhưng không signal/broadcast. Vì sao worker có thể không kết thúc?

**Gợi ý:** Worker không thức dậy để kiểm tra cờ. Main cần cập nhật trạng thái dưới mutex rồi broadcast condition phù hợp.

### Bài 10: phân biệt semaphore và condition variable

Một semaphore có giá trị 1 khi producer post dù chưa có consumer chờ. Một condition variable được signal khi không có waiter. Hai trường hợp có giống nhau không?

**Gợi ý:** Không. Semaphore giữ token trong bộ đếm; condition variable không lưu signal cho waiter tương lai. Predicate phải được lưu trong shared state riêng.

## 17. Thuật ngữ cốt lõi

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Monitor** | Abstraction đóng gói shared state, thao tác và mutual exclusion |
| **Mutex** | Khóa bảo vệ vùng dữ liệu dùng chung |
| **Condition variable** | Cơ chế ngủ/thức dậy khi trạng thái có thể đã thay đổi |
| **Predicate** | Điều kiện Boolean xác định khi nào thao tác được phép tiếp tục |
| **Wait set** | Tập luồng đang chờ trên một condition |
| **Entry queue** | Luồng chờ quyền vào monitor |
| **Spurious wakeup** | Luồng thức dậy dù predicate không trở thành đúng |
| **Lost wakeup** | Tín hiệu bị bỏ lỡ do race giữa kiểm tra trạng thái và đăng ký chờ |
| **Signal** | Đánh thức một waiter nếu có |
| **Broadcast** | Đánh thức tất cả waiter hiện có |
| **Mesa semantics** | Signal làm waiter runnable; waiter phải lấy lại lock và kiểm tra predicate |
| **Hoare semantics** | Signal bàn giao quyền monitor ngay cho waiter theo mô hình lý thuyết |
| **Bounded buffer** | Hàng đợi có dung lượng giới hạn |
| **Producer-consumer** | Mô hình luồng tạo dữ liệu và luồng tiêu thụ dữ liệu |
| **Timed wait** | Chờ có giới hạn thời gian |
| **Happens-before** | Quan hệ thứ tự đồng bộ bảo đảm khả năng quan sát cập nhật giữa các luồng |
| **Thundering herd** | Nhiều waiter thức dậy cùng lúc nhưng phần lớn không thể tiến triển |
| **Priority inversion** | Luồng ưu tiên cao bị trì hoãn gián tiếp bởi luồng ưu tiên thấp giữ tài nguyên |

Monitor giúp đóng gói dữ liệu và quy tắc đồng bộ thành một abstraction có thể kiểm tra. Mutex bảo vệ shared state; condition variable cho phép luồng chờ; predicate xác định lúc nào thao tác có thể tiếp tục. Vì signal không lưu token và waiter có thể thức dậy giả hoặc mất cơ hội lấy tài nguyên, **hãy luôn chờ bằng vòng lặp while khi predicate chưa đúng, dưới cùng mutex bảo vệ predicate**. Khi áp dụng đúng quy tắc này, producer-consumer, worker pool và nhiều giao thức đồng bộ khác sẽ tránh được lost wakeup, truy cập trạng thái sai và một nhóm lỗi cạnh tranh khó tái hiện.
