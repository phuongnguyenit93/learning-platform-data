# Chia sẻ bộ nhớ và truyền thông điệp: hai mô hình giao tiếp

Một ứng dụng thực tế hiếm khi chỉ có một dòng thực thi làm mọi việc. Trình duyệt có thể dùng nhiều tiến trình để tách trang web khỏi phần giao diện; hệ thống xử lý ảnh có thể giao ảnh cho tiến trình khác; máy chủ web có thể chuyển yêu cầu đến các tiến trình worker. Các tiến trình phải trao đổi dữ liệu và phối hợp công việc, nhưng hệ điều hành thường cấp cho mỗi tiến trình **một không gian địa chỉ ảo riêng**. Vì thế, không thể mặc nhiên dùng một biến trong tiến trình A để đọc trực tiếp giá trị của biến cùng tên trong tiến trình B.

**Giao tiếp liên tiến trình** (*interprocess communication* – **IPC**) là tập hợp cơ chế giúp các tiến trình trao đổi thông tin và phối hợp hành động. Hai mô hình nền tảng là:

1. **Chia sẻ bộ nhớ (*shared memory*):** các tiến trình được cấp quyền cùng truy cập một vùng dữ liệu được ánh xạ chung; chúng tự tổ chức việc đọc, ghi và đồng bộ.
2. **Truyền thông điệp (*message passing*):** mỗi tiến trình giữ trạng thái riêng và trao đổi thông tin bằng thao tác gửi, nhận qua một kênh giao tiếp.

Hai mô hình này không đối lập tuyệt đối. Nhiều hệ thống dùng thông điệp để điều khiển công việc và dùng bộ nhớ chia sẻ để chuyển khối dữ liệu lớn. Hiểu bản chất hai mô hình giúp học tiếp hệ điều hành, đồng bộ tiến trình/luồng, bộ nhớ, mạng, container và hệ phân tán, đồng thời giải thích được các hiện tượng như nghẽn dữ liệu, race condition, độ trễ và lỗi khi một tiến trình dừng đột ngột.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt tiến trình với luồng và lý giải vì sao các tiến trình cần IPC.
- Diễn giải cách hai tiến trình ánh xạ cùng vùng bộ nhớ, cũng như vai trò của mutex, semaphore và cơ chế báo hiệu.
- Diễn giải luồng gửi/nhận thông điệp qua pipe, socket và hàng đợi.
- So sánh chi phí truyền dữ liệu, độ phức tạp đồng bộ, phạm vi áp dụng và tình huống lỗi của hai mô hình.
- Chạy ví dụ Python về `multiprocessing.shared_memory` và `multiprocessing.Queue`, sau đó giải thích kết quả.
- Đề xuất cách giao tiếp phù hợp với bài toán cụ thể và xác định các rủi ro về nhất quán, áp lực ngược (*backpressure*) và độ tin cậy.

## 1. Vì sao phải có cơ chế giao tiếp liên tiến trình?

### 1.1. Không gian địa chỉ riêng và ranh giới bảo vệ

Một **tiến trình (process)** là một thực thể thực thi được hệ điều hành quản lý, gắn với tài nguyên như không gian địa chỉ, các tệp đang mở và các luồng thực thi. Trong hệ điều hành có bảo vệ bộ nhớ, mỗi tiến trình thường nhìn thấy không gian địa chỉ ảo của chính nó; hệ điều hành và phần cứng quản lý ánh xạ sang bộ nhớ vật lý.

Giả sử hai tiến trình độc lập có đoạn mã:

```c
int counter = 0;
```

Tiến trình A tăng `counter` lên 5 không làm biến `counter` của tiến trình B tự thay đổi thành 5. Dù hai biến tình cờ có **cùng địa chỉ ảo**, ánh xạ bộ nhớ của chúng có thể trỏ đến các vị trí vật lý khác nhau. Việc ngăn truy cập tùy tiện giúp hạn chế một chương trình làm hỏng dữ liệu của chương trình khác.

Một **luồng (thread)** khác với tiến trình: các luồng trong cùng tiến trình thường chia sẻ không gian địa chỉ và nhiều tài nguyên, nên có thể cùng tham chiếu dữ liệu trong vùng nhớ của tiến trình. Ngược lại, hai tiến trình muốn chia sẻ dữ liệu phải dùng cơ chế thích hợp của hệ điều hành hoặc một dịch vụ trung gian.

> **Cần nhớ:** “Hai tiến trình chạy trên cùng máy” không có nghĩa “hai tiến trình tự động dùng chung mọi biến”.

### 1.2. Bài toán ví dụ: tiến trình xử lý ảnh

Hãy tưởng tượng một hệ thống gồm:

- **Producer:** nhận ảnh từ camera hoặc đọc tệp ảnh.
- **Consumer:** xử lý ảnh và trả kết quả.
- **Coordinator:** yêu cầu bắt đầu/dừng và theo dõi tiến độ.

Producer cần chuyển ảnh sang consumer. Có thể **đặt pixel vào một vùng nhớ chung** rồi gửi tín hiệu “ảnh đã sẵn sàng”, hoặc **đóng gói ảnh thành một thông điệp** rồi gửi qua một kênh IPC. Cả hai phương án đều thực hiện được nhiệm vụ, nhưng khác nhau về nơi dữ liệu được lưu, ai kiểm soát quyền truy cập và cách xử lý khi tốc độ producer vượt consumer.

## 2. Tổng quan hai mô hình

```text
MÔ HÌNH 1 — CHIA SẺ BỘ NHỚ          MÔ HÌNH 2 — TRUYỀN THÔNG ĐIỆP

┌─────────────┐ ┌─────────────┐      ┌─────────────┐   gửi     ┌─────────────┐
│ Tiến trình A│ │ Tiến trình B│      │ Tiến trình A│ ────────> │ Tiến trình B│
│   đọc/ghi   │ │   đọc/ghi   │      │ vùng nhớ A  │           │ vùng nhớ B  │
└──────┬──────┘ └──────┬──────┘      └─────────────┘ <──────── └─────────────┘
       │               │                                  nhận/trả lời
       └───────┬───────┘
               ▼
        ┌─────────────┐
        │ Vùng dữ liệu │
        │    chung     │
        └─────────────┘
     (cần đồng bộ truy cập)              (cần thống nhất giao thức thông điệp)
```

| Câu hỏi | Chia sẻ bộ nhớ | Truyền thông điệp |
| --- | --- | --- |
| Dữ liệu ở đâu? | Trong vùng nhớ chung được nhiều tiến trình ánh xạ | Chủ yếu ở không gian riêng của bên gửi/nhận và trong kênh truyền |
| Trao đổi bằng gì? | Đọc/ghi ô nhớ theo cấu trúc dữ liệu thỏa thuận | Gọi thao tác gửi/nhận qua kênh IPC |
| Đồng bộ ở đâu? | Do các bên phối hợp dùng khóa, semaphore, atomic, báo hiệu... | Kênh truyền cung cấp một số cơ chế chờ/đệm; ứng dụng vẫn phải quản lý thứ tự và trạng thái |
| Khối dữ liệu lớn trên cùng máy? | Thường hấp dẫn vì có thể tránh sao chép toàn bộ dữ liệu qua kênh cho mỗi lần truy cập | Có thể chịu chi phí đóng gói/sao chép, tùy cơ chế và tối ưu hệ thống |
| Có thể dùng qua nhiều máy? | Không trực tiếp bằng shared memory thông thường của một hệ điều hành | Có, qua các giao thức mạng như TCP và các giao thức ứng dụng |
| Rủi ro đặc trưng | Race condition, deadlock, dữ liệu chung bị sửa dở, khó quản lý vòng đời | Mất kết nối, nghẽn hàng đợi, trùng/lệch thứ tự, sai định dạng hoặc xử lý thông điệp thất bại |

Không nên kết luận “shared memory luôn nhanh hơn” hay “message passing luôn an toàn hơn”. Hiệu năng và mức an toàn phụ thuộc kích thước dữ liệu, tần suất trao đổi, cơ chế đồng bộ, số bản sao, cách xử lý lỗi và thiết kế cụ thể.

## 3. Mô hình chia sẻ bộ nhớ (*shared memory*)

### 3.1. Ý tưởng và cơ chế hoạt động

Hệ điều hành cho phép hai tiến trình ánh xạ **cùng một đối tượng/vùng bộ nhớ chung** vào không gian địa chỉ ảo của từng tiến trình. Hai địa chỉ ảo không cần giống nhau; điều quan trọng là chúng ánh xạ đến cùng dữ liệu.

```text
Tiến trình A                         Tiến trình B
Địa chỉ ảo: 0x1000                   Địa chỉ ảo: 0x9000
       │                                     │
       ▼                                     ▼
┌───────────────────┐              ┌───────────────────┐
│ mapping trong A   │              │ mapping trong B   │
└─────────┬─────────┘              └─────────┬─────────┘
          │                                  │
          └──────────────┬───────────────────┘
                         ▼
              Cùng trang dữ liệu vật lý
              do hệ điều hành quản lý
```

Lưu ý rằng đây là sơ đồ khái niệm: địa chỉ chỉ mang tính minh họa, và một vùng chung có thể gồm nhiều trang. Phần cứng và hệ điều hành quản lý ánh xạ cùng việc duy trì tính nhất quán cache theo nền tảng. Tuy nhiên, **thấy cùng dữ liệu về mặt bộ nhớ không có nghĩa các phép cập nhật nhiều bước tự động trở thành an toàn**.

Quy trình phổ biến:

1. Một tiến trình **tạo hoặc mở đối tượng bộ nhớ dùng chung**, quy định kích thước và quyền truy cập.
2. Các tiến trình có quyền **ánh xạ/attach** đối tượng này vào không gian địa chỉ riêng.
3. Các bên **thống nhất định dạng dữ liệu**: trường nào ở offset nào, kích thước, ý nghĩa và phiên bản cấu trúc.
4. Các bên đọc/ghi dữ liệu trực tiếp trong vùng đã ánh xạ, kết hợp **cơ chế đồng bộ** khi cần.
5. Khi xong, từng tiến trình bỏ ánh xạ/đóng handle; đối tượng bộ nhớ được giải phóng theo quy tắc của cơ chế sử dụng.

Trên hệ điều hành kiểu Unix, những API có liên quan gồm `mmap` với `MAP_SHARED`, bộ nhớ chia sẻ POSIX qua `shm_open` và `mmap`, hoặc System V shared memory. Trên Windows có cơ chế file mapping tương ứng. Tên API, quy tắc cấp quyền và vòng đời cụ thể thay đổi theo nền tảng.

**Bộ nhớ chia sẻ không phải “file lưu bền vững” theo mặc định.** Chẳng hạn, vùng POSIX shared memory thông thường có vòng đời và cơ chế cấp phát khác một tệp dữ liệu trên SSD; đối với ánh xạ tệp, việc các thay đổi đã được lưu bền vững trên thiết bị cũng phụ thuộc cơ chế ghi và đồng bộ của hệ điều hành.

### 3.2. Vấn đề cập nhật đồng thời: race condition

Giả sử trong vùng chung có biến `counter = 0`. Tiến trình A và B cùng muốn tăng biến lên 1. Một phép “`counter += 1`” về mặt logic thường gồm nhiều thao tác: đọc giá trị cũ, cộng, rồi ghi giá trị mới.

```text
Thời điểm     Tiến trình A           Tiến trình B        counter chung
─────────     ─────────────          ─────────────       ──────────────
1             đọc 0                                        0
2                                     đọc 0                0
3             tính 0 + 1                                   0
4                                     tính 0 + 1           0
5             ghi 1                                        1
6                                     ghi 1                1
```

Kết quả là 1, dù đã có hai lần tăng và kết quả mong đợi là 2. Đây là tình huống **mất cập nhật** (*lost update*) do **race condition**: kết quả phụ thuộc thứ tự thực thi giữa các bên.

Các cách phối hợp thường dùng:

| Cơ chế | Tác dụng | Khi nào dùng |
| --- | --- | --- |
| **Mutex** | Cho phép chỉ một bên vào đoạn tới hạn tại một thời điểm | Bảo vệ cập nhật trạng thái chung |
| **Semaphore** | Quản lý số lượng “lượt”/tài nguyên sẵn có; có thể dùng để báo dữ liệu đã đến | Bộ đệm hữu hạn, bài toán producer–consumer |
| **Condition variable / sự kiện báo hiệu** | Cho bên chờ ngủ đến khi trạng thái có khả năng đã thay đổi | Chờ hàng đợi có phần tử hoặc có chỗ trống |
| **Phép toán atomic và memory ordering** | Cung cấp thao tác không bị chia nhỏ theo quy tắc của nền tảng và ràng buộc thứ tự quan sát | Cờ trạng thái, bộ đếm, cấu trúc không khóa được thiết kế cẩn thận |

Một mutex dùng giữa **các tiến trình** phải được tạo/cấu hình theo cơ chế có khả năng chia sẻ liên tiến trình. Một mutex chỉ dùng được giữa các luồng bên trong một tiến trình không tự động phù hợp với IPC. Tương tự, dữ liệu `volatile` không thay thế được đồng bộ và không bảo đảm phép tăng biến là atomic.

Khóa bảo vệ đoạn tới hạn giúp tránh ghi đè đồng thời, nhưng đặt khóa sai thứ tự có thể gây **deadlock**: A giữ khóa X để chờ khóa Y, trong khi B giữ Y để chờ X. Khóa quá rộng hoặc nhiều tiến trình liên tục sửa dữ liệu chung cũng có thể làm mất lợi thế hiệu năng vì tranh chấp và lưu lượng giữa các cache CPU.

### 3.3. Ví dụ chạy được: hai tiến trình tăng bộ đếm bằng Python

Python 3.8+ cung cấp `multiprocessing.shared_memory`, cho phép tạo vùng nhớ có tên để tiến trình khác mở. Ví dụ dùng 8 byte lưu số nguyên 64 bit, và một `Lock` dùng chung để thao tác đọc–sửa–ghi an toàn.

Lưu đoạn mã thành `shared_counter.py`:

```python
import multiprocessing as mp
import struct
from multiprocessing import shared_memory


def increment(shared_name, lock, repetitions):
    # Mỗi tiến trình tự mở cùng một đối tượng bộ nhớ.
    segment = shared_memory.SharedMemory(name=shared_name)
    try:
        for _ in range(repetitions):
            with lock:
                old_value = struct.unpack_from("<q", segment.buf, 0)[0]
                struct.pack_into("<q", segment.buf, 0, old_value + 1)
    finally:
        segment.close()


if __name__ == "__main__":
    ctx = mp.get_context("spawn")
    segment = shared_memory.SharedMemory(create=True, size=8)
    lock = ctx.Lock()

    try:
        struct.pack_into("<q", segment.buf, 0, 0)

        workers = [
            ctx.Process(target=increment, args=(segment.name, lock, 1000))
            for _ in range(2)
        ]

        for worker in workers:
            worker.start()
        for worker in workers:
            worker.join()

        if any(worker.exitcode != 0 for worker in workers):
            raise RuntimeError("Có tiến trình con kết thúc với lỗi")

        result = struct.unpack_from("<q", segment.buf, 0)[0]
        print("Giá trị cuối:", result)
    finally:
        segment.close()
        segment.unlink()
```

Chạy từ terminal với Python 3.8 trở lên:

```sh
python shared_counter.py
```

Kết quả mong đợi:

```text
Giá trị cuối: 2000
```

Giải thích:

- `SharedMemory(create=True, size=8)` tạo đúng tám byte để cùng truy cập.
- `segment.name` là tên/định danh để tiến trình con mở **cùng vùng dữ liệu**, chứ không chuyển toàn bộ tám byte qua từng lần gọi.
- `struct.pack_into` và `struct.unpack_from` ghi/đọc số nguyên 64 bit ở offset 0. Ký hiệu `<q` chỉ số nguyên có dấu 64 bit theo thứ tự byte little-endian.
- `ctx.Lock()` tạo khóa có thể được các tiến trình con sử dụng; `with lock` bảo vệ đủ ba bước đọc–cộng–ghi.
- `join()` đợi hai tiến trình hoàn tất trước khi đọc kết quả; `close()` đóng handle của tiến trình hiện tại, `unlink()` yêu cầu xóa đối tượng có tên khi thích hợp.

Nếu xóa `with lock` và cho đủ nhiều lần lặp, kết quả **có thể** nhỏ hơn 2000; mức độ tái hiện phụ thuộc cách các tiến trình được lập lịch. Đừng dùng kết quả một lần chạy để kết luận mã không có race. Ví dụ này nhằm minh họa bộ nhớ chung và đồng bộ; nó không phải benchmark để so tốc độ IPC.

> **Lưu ý thiết kế:** Đừng đặt con trỏ/tham chiếu đối tượng trong vùng nhớ chung rồi giả định con trỏ ấy có hiệu lực ở tiến trình khác. Mỗi tiến trình có không gian địa chỉ riêng. Khi thiết kế cấu trúc dùng chung, thường cần dùng offset, độ dài, kiểu dữ liệu có quy ước rõ ràng và cơ chế đồng bộ thích hợp.

### 3.4. Dùng bộ đệm chung cho producer–consumer

Bộ đệm vòng (*ring buffer*) có `N` ô là ứng dụng điển hình của shared memory. Producer ghi vào ô trống; consumer đọc từ ô có dữ liệu. Hai chỉ số `head` và `tail` chỉ vị trí đọc/ghi tiếp theo. Nếu cùng truy cập các chỉ số mà không đồng bộ, producer có thể ghi đè dữ liệu chưa đọc hoặc consumer thấy dữ liệu mới chưa được ghi hoàn tất.

Một thiết kế đơn giản dùng ba cơ chế: semaphore `empty = N`, semaphore `filled = 0`, và mutex bảo vệ trạng thái chung.

```text
Producer                                 Consumer
────────                                 ────────
wait(empty)      # đợi ô trống          wait(filled)    # đợi dữ liệu
lock(mutex)                             lock(mutex)
  ghi buffer[tail]                        đọc buffer[head]
  cập nhật tail                           cập nhật head
unlock(mutex)                           unlock(mutex)
post(filled)     # báo có dữ liệu       post(empty)     # trả ô trống
```

Đây là **mã giả**. Bản cài đặt thực tế phải dùng semaphore/mutex liên tiến trình được khởi tạo đúng, thống nhất cấu trúc bộ đệm và xử lý lỗi khi tiến trình dừng bất thường. Nếu thay semaphore bằng condition variable, cần kiểm tra lại điều kiện trong vòng lặp khi thức dậy, bởi một tín hiệu không mặc nhiên có nghĩa điều kiện vẫn còn đúng.

Cơ chế trên giải quyết hai câu hỏi khác nhau:

- **Mutual exclusion:** ai được sửa trạng thái chung tại một thời điểm?
- **Coordination:** khi nào có phần tử để đọc và khi nào còn chỗ để ghi?

Chỉ dùng khóa mà không có tín hiệu có thể khiến consumer phải kiểm tra vòng lặp liên tục (*busy waiting*), lãng phí CPU. Chỉ có tín hiệu mà không bảo vệ dữ liệu chung lại có thể để xảy ra race condition.

## 4. Mô hình truyền thông điệp (*message passing*)

### 4.1. Ý tưởng: gửi thông tin qua kênh

Trong message passing, tiến trình A đóng gói một yêu cầu hoặc dữ liệu, gửi qua một kênh IPC; tiến trình B nhận và diễn giải thông điệp. Hai tiến trình không cần tự thao tác trên cùng một vùng dữ liệu của ứng dụng.

```mermaid
sequenceDiagram
    participant P as Producer
    participant C as Kênh IPC
    participant W as Worker
    P->>C: send(job_id, payload)
    C->>W: deliver(job_id, payload)
    W->>W: Xử lý yêu cầu
    W->>C: send(job_id, result)
    C->>P: deliver(job_id, result)
```

Trong thực tế, nhiều kênh hoạt động theo dạng **luồng byte**, không tự tạo ranh giới từng thông điệp. Ứng dụng có thể phải tự mã hóa độ dài và tách các thông điệp khi nhận. Những kênh có hàng đợi thông điệp có thể giữ ranh giới thông điệp, nhưng vẫn cần xác định thứ tự, kích thước tối đa, timeout, trường hợp bên nhận đã dừng và cách xử lý lỗi.

### 4.2. Những cơ chế IPC hay gặp

| Cơ chế | Dữ liệu được trao đổi | Phạm vi thường dùng | Đặc điểm đáng chú ý |
| --- | --- | --- | --- |
| **Anonymous pipe** | Luồng byte | Tiến trình có quan hệ và có thể truyền/giữ đầu pipe thích hợp | Thường một chiều; hữu ích để nối đầu ra của chương trình này với đầu vào chương trình khác |
| **Named pipe / FIFO** | Luồng byte | Các tiến trình trên cùng máy thông qua tên kênh | Có thể mở theo tên; thao tác đọc/ghi chịu quy tắc blocking/EOF |
| **Unix domain socket** | Luồng byte hoặc datagram tùy loại socket | Tiến trình trên cùng máy ở hệ Unix | Giao tiếp hai chiều và có thể tận dụng cơ chế quyền của hệ điều hành |
| **TCP socket** | Luồng byte có thứ tự và tin cậy trong một kết nối khi kết nối hoạt động | Cùng máy hoặc khác máy | Ứng dụng tự phân khung thông điệp; phải xử lý kết nối đứt và timeout |
| **UDP socket** | Datagram | Cùng máy hoặc khác máy | Có ranh giới gói; mặc định không bảo đảm đến nơi, đúng thứ tự hay chỉ nhận một lần |
| **Message queue** | Các bản tin hoặc đối tượng được tuần tự hóa | Trong một máy hoặc qua dịch vụ trung gian | Có thể hỗ trợ đệm, ưu tiên, giao thức xác nhận; bảo đảm cụ thể tùy triển khai |

Ví dụ pipeline trên shell:

```sh
printf 'alpha\nbeta\ngamma\n' | grep beta
```

Ký hiệu `|` tạo pipeline: đầu ra chuẩn của `printf` đi vào đầu vào chuẩn của `grep`. Hệ điều hành tổ chức một kênh truyền byte giữa các tiến trình; hai chương trình không cần chia sẻ biến C hay Python để giao tiếp.

**Cần phân biệt “socket” với “bản tin”:** TCP đảm bảo thứ tự byte của luồng kết nối, nhưng một lần `send` không nhất thiết tương ứng đúng một lần `recv`; `recv` có thể nhận ít byte hơn mong muốn hoặc nhiều phần của các lần gửi trước đó. Ứng dụng cần *framing* (ví dụ tiền tố độ dài) để biết ranh giới từng bản tin.

### 4.3. Ví dụ chạy được: gửi thông điệp qua `multiprocessing.Queue`

Python `multiprocessing.Queue` cho các tiến trình trao đổi đối tượng qua kênh và cơ chế đệm phù hợp. Trong quá trình truyền, đối tượng thường được **tuần tự hóa**; tiến trình nhận lấy một bản sao có nội dung tương đương chứ không cùng tham chiếu đến một object đang sửa được ở phía gửi.

Lưu thành `message_queue.py`:

```python
import multiprocessing as mp


def producer(queue, producer_id):
    for number in range(3):
        queue.put(("DATA", producer_id, number))
    queue.put(("DONE", producer_id, None))


if __name__ == "__main__":
    ctx = mp.get_context("spawn")
    queue = ctx.Queue(maxsize=2)

    workers = [
        ctx.Process(target=producer, args=(queue, producer_id))
        for producer_id in (1, 2)
    ]

    for worker in workers:
        worker.start()

    done_count = 0
    data_count = 0

    while done_count < len(workers):
        kind, sender, value = queue.get()
        if kind == "DONE":
            done_count += 1
        else:
            print(f"Nhận từ P{sender}: {value}")
            data_count += 1

    for worker in workers:
        worker.join()

    if any(worker.exitcode != 0 for worker in workers):
        raise RuntimeError("Có producer kết thúc với lỗi")

    print("Số thông điệp dữ liệu:", data_count)
    queue.close()
    queue.join_thread()
```

Chạy:

```sh
python message_queue.py
```

Kết quả có thể có dạng:

```text
Nhận từ P1: 0
Nhận từ P2: 0
Nhận từ P1: 1
Nhận từ P2: 1
Nhận từ P2: 2
Nhận từ P1: 2
Số thông điệp dữ liệu: 6
```

Thứ tự xen kẽ giữa hai producer **không cố định**. Với cùng một producer, những phần tử producer đó đưa vào queue được nhận theo thứ tự tương ứng trong ví dụ này; không nên từ đó suy ra mọi hệ thống message queue đều hứa hẹn cùng một loại thứ tự toàn cục.

Chú ý các chi tiết kỹ thuật:

1. `queue.put(...)` gửi một thông điệp; `queue.get()` nhận một thông điệp. Dữ liệu không được chia sẻ như một biến chung có thể tùy ý sửa.
2. `maxsize=2` minh họa bộ đệm giới hạn: nếu phía nhận chưa kịp lấy dữ liệu, lệnh `put` có thể chờ cho đến khi còn chỗ. Đây là dạng **backpressure**.
3. `("DONE", producer_id, None)` là tín hiệu hoàn thành theo **giao thức tự thiết kế**. Chỉ riêng queue không cho ứng dụng biết khi nào “mọi công việc đã kết thúc”.
4. `get()` có thể chờ vô thời hạn nếu consumer chờ thông điệp mà producer không bao giờ gửi. Trong sản phẩm thật cần timeout, chính sách xử lý producer thất bại và phương án hủy/tắt an toàn.
5. `multiprocessing.Queue` thường dùng cơ chế tuần tự hóa của Python (pickle). Chỉ nhận dữ liệu từ nguồn tin cậy; với dữ liệu đến từ bên ngoài ranh giới tin cậy nên dùng định dạng/giao thức có xác thực và kiểm tra đầu vào phù hợp.

Hai ví dụ Python mô tả **hai kiểu trao đổi khác nhau** (cập nhật bộ đếm chung và gửi chuỗi thông điệp). Chúng không phải phép thử đối chứng hiệu năng.

## 5. Đồng bộ, thứ tự và trạng thái: sự khác nhau cốt lõi

### 5.1. Shared memory: cùng dữ liệu không đồng nghĩa cùng hiểu một trạng thái

Với shared memory, producer có thể ghi một cấu trúc gồm `width`, `height` và `pixels`. Nếu consumer đọc khi producer mới ghi được một nửa, consumer có thể thấy `width` mới nhưng `pixels` cũ. Cần quy tắc **công bố dữ liệu**:

1. Producer ghi đầy đủ nội dung vào vùng trống/được bảo vệ.
2. Producer thực hiện các bước đồng bộ cần thiết rồi báo dữ liệu sẵn sàng.
3. Consumer chờ tín hiệu, nhận quyền truy cập và đọc đúng phiên bản hoàn chỉnh.
4. Consumer báo đã dùng xong để producer tái sử dụng vùng nhớ.

Mutex, semaphore và atomic có quy tắc *memory ordering* phù hợp giúp thiết lập quan hệ thứ tự quan sát dữ liệu. Chỉ đặt cờ `ready = true` bằng thao tác ghi thông thường không phải lúc nào cũng là một giao thức đồng bộ đúng.

Nếu tiến trình nắm khóa bị dừng giữa chừng, những bên khác có thể bị kẹt hoặc nhận dữ liệu chưa hoàn chỉnh. Một hệ thống cần tính chịu lỗi cao có thể phải dùng cơ chế khóa hỗ trợ phát hiện owner chết, đánh dấu phiên bản hợp lệ, nhật ký ghi hoặc chiến lược khôi phục cấu trúc chung.

### 5.2. Message passing: giao thức quyết định ý nghĩa của thông điệp

Một hàng đợi có thể giúp người lập trình tránh cập nhật cùng một mảng dữ liệu, nhưng nhiều vấn đề vẫn thuộc về ứng dụng:

- **Thứ tự:** hai producer gửi gần như đồng thời không mặc nhiên có một thứ tự “đúng” theo nghiệp vụ; cần đánh số, chia partition hoặc dùng một bộ điều phối khi cần.
- **Giới hạn hàng đợi:** producer nhanh hơn consumer làm thông điệp tồn đọng; nếu không giới hạn, có thể cạn RAM hoặc dung lượng lưu trữ.
- **Lỗi và gửi lại:** khi một tiến trình gửi rồi gặp lỗi trước khi nhận xác nhận, nó có thể không biết bên nhận đã xử lý hay chưa.
- **Trùng lặp:** cơ chế gửi lại của ứng dụng hoặc broker có thể làm bên nhận xử lý nhiều lần một yêu cầu.
- **Phiên bản thông điệp:** producer và consumer không đồng thời cập nhật phiên bản phải thống nhất cấu trúc dữ liệu và tính tương thích.

Vì vậy, **việc đặt dữ liệu vào một queue không tự động bảo đảm “xử lý đúng một lần”**. Trong hệ phân tán, một thiết kế hay gặp là dùng `message_id`, thao tác có thể lặp lại an toàn (*idempotent*) hoặc cơ chế lưu trạng thái xử lý để tránh gây tác dụng phụ lặp. Các bảo đảm gửi/nhận phụ thuộc rõ ràng vào hệ thống và giao thức được chọn.

### 5.3. Chặn và không chặn (*blocking* / *non-blocking*)

Cả hai mô hình đều cần xác định lúc nào tiến trình phải chờ:

- `read` từ pipe/socket có thể chờ dữ liệu; `write` hoặc `send` có thể chờ khi bộ đệm đầy.
- `queue.put` có thể chờ nếu hàng đợi giới hạn hết chỗ; `queue.get` chờ khi chưa có thông điệp.
- Với shared memory, đọc/ghi trực tiếp không tự động chờ “dữ liệu đã sẵn sàng”; chương trình phải tự dùng semaphore, condition variable hoặc cơ chế đồng bộ khác.

**Không chặn** không có nghĩa là bỏ qua lỗi và chờ mãi bằng vòng lặp tốn CPU. Hệ thống I/O thường kết hợp non-blocking với cơ chế thông báo sẵn sàng, event loop hoặc công cụ như `select`/`poll` tùy nền tảng.

## 6. Chi phí thực tế: khi nào mô hình nào hiệu quả hơn?

Một phép truyền dữ liệu có thể phải trả nhiều loại chi phí: chuyển ngữ cảnh, system call, sao chép byte, tuần tự hóa/giải mã, đồng bộ cache, tranh chấp khóa và thời gian chờ dữ liệu.

| Tiêu chí | Shared memory | Message passing |
| --- | --- | --- |
| **Kích thước dữ liệu lớn** | Có thể chuyển quyền truy cập một khối dữ liệu mà không gửi lại mọi byte; hữu ích với ảnh/video hoặc khối dữ liệu lớn trên một host | Gửi trực tiếp toàn bộ payload có thể tốn chi phí sao chép/tuần tự hóa; một số cơ chế tối ưu truyền không sao chép |
| **Thông điệp nhỏ, rời rạc** | Phải thiết kế vùng đệm, trạng thái và báo hiệu | Thường đơn giản hơn để diễn đạt “làm việc X với tham số Y” |
| **Tần suất và tranh chấp** | Truy cập chung dày đặc có thể đụng khóa, tranh chấp cache line hoặc gây *false sharing* | Có thể gom nhóm thông điệp hoặc để worker sở hữu trạng thái riêng, nhưng queue cũng có điểm nghẽn |
| **Dễ kiểm tra lỗi** | Cần kiểm tra dữ liệu bị sửa khi nào, ai đang giữ khóa, vùng nhớ có nhất quán không | Thông điệp thường là đơn vị dễ ghi log, đánh số và theo dõi hơn |
| **Phạm vi giao tiếp** | Thường trong cùng máy/OS; chia sẻ qua nhiều máy đòi mô hình chuyên biệt khác | Kênh phù hợp có thể mở rộng sang mạng và hệ phân tán |
| **Khi một bên bị lỗi** | Dữ liệu chung có thể ở trạng thái sửa dở, khóa hoặc tham chiếu cần dọn dẹp | Các thông điệp đã gửi có thể còn, mất hoặc chờ xử lý tùy hệ thống; cần chiến lược retry/ack |
| **Bảo vệ dữ liệu** | Cần cấp quyền mapping đúng và kiểm soát ai được sửa vùng chung | Cần phân quyền kênh, xác thực phía gửi, kiểm tra nội dung và giới hạn tài nguyên |

Một số nhận xét quan trọng về hiệu năng:

- **Không phải mọi message passing đều sao chép nhiều lần.** Kernel, thư viện và giao thức có thể sử dụng cơ chế giảm bản sao; chi phí thực tế tùy đường truyền.
- **Không phải shared memory luôn “không tốn chi phí”.** Giai đoạn tạo/ánh xạ cần hệ điều hành; page fault, mutex, cache coherence và tranh chấp giữa lõi vẫn có thể đáng kể.
- **Một lõi CPU bận 100% không nhất thiết là xử lý dữ liệu có ích.** Vòng lặp kiểm tra cờ liên tục hoặc tranh khóa có thể chiếm CPU mà thông lượng thấp.
- **Độ trễ và thông lượng là hai đại lượng khác nhau.** Một phương án tối ưu khi gửi hàng triệu byte một lần có thể không tối ưu với hàng triệu thông điệp rất nhỏ.

Nếu cần đánh giá hiệu năng, hãy đo trên đúng workload: kích thước payload, số producer/consumer, tần suất, phân phối độ trễ, CPU, bộ nhớ, lưu lượng copy và thời gian chờ. So sánh trên cùng thiết bị và cùng điều kiện; tránh biến hai đoạn mã minh họa thành kết luận benchmark.

## 7. Kết hợp hai mô hình: thông điệp điều khiển, bộ nhớ chung mang dữ liệu

Xét producer tạo khung hình 4K và worker phân tích ảnh trên cùng máy. Gửi toàn bộ ảnh qua mỗi bản tin có thể tạo chi phí không cần thiết. Thay vào đó:

1. Hệ thống tạo một **vùng bộ nhớ chung** chia thành các ô đủ chứa khung hình.
2. Producer chiếm một ô trống, ghi ảnh và hoàn tất bước đồng bộ/công bố dữ liệu.
3. Producer gửi một **thông điệp nhỏ**: `frame_id`, định danh vùng nhớ, `offset`, `length`, định dạng, phiên bản.
4. Worker nhận thông điệp, xác minh độ dài và đọc ảnh từ ô tương ứng.
5. Worker gửi thông điệp xác nhận đã xử lý; hệ thống mới cho phép tái sử dụng ô đó.

```mermaid
sequenceDiagram
    participant P as Producer
    participant M as Shared memory
    participant Q as Queue IPC
    participant W as Worker
    P->>M: Ghi frame #42 vào ô số 3
    P->>Q: FRAME_READY(42, slot=3)
    Q->>W: FRAME_READY(42, slot=3)
    W->>M: Đọc frame #42
    W->>Q: FRAME_DONE(42, slot=3)
    Q->>P: FRAME_DONE(42, slot=3)
    P->>M: Cho phép tái sử dụng ô số 3
```

Thiết kế phối hợp này đòi hỏi quy tắc **quyền sở hữu ô dữ liệu**. Nếu producer ghi đè ô số 3 trước khi worker đọc xong, thông điệp vẫn có thể “đúng” nhưng dữ liệu không còn thuộc frame #42. Vì vậy cần trạng thái ô, số phiên bản hoặc cơ chế trả ô trống, đồng thời xử lý trường hợp worker chết và không bao giờ gửi `FRAME_DONE`.

Đây cũng là cầu nối đến thiết kế hệ phân tán: khi producer và consumer nằm trên **hai máy khác nhau**, không thể chỉ gửi tên vùng shared memory của một host và mong host kia đọc được. Hệ thống cần gửi payload qua mạng hoặc dùng một hạ tầng lưu trữ/chia sẻ dữ liệu có quy tắc riêng.

## 8. Thiết kế IPC vững chắc: những câu hỏi phải trả lời

Khi xây dựng một kênh IPC, cần xác định tối thiểu:

1. **Ai sở hữu dữ liệu?** Ai được phép ghi, ai chỉ đọc, khi nào được giải phóng hoặc tái sử dụng?
2. **Định dạng là gì?** Có version, kích thước, kiểu dữ liệu, byte order và giới hạn payload hay chưa? Đừng trao đổi con trỏ thô giữa tiến trình.
3. **Đơn vị đồng bộ là gì?** Một byte, một bản ghi, một frame, một giao dịch hay cả vùng nhớ? Tín hiệu “sẵn sàng” có xảy ra sau khi dữ liệu đã hoàn chỉnh?
4. **Có giới hạn bộ đệm không?** Khi consumer chậm, producer chờ, bỏ bớt dữ liệu, lưu xuống đĩa hay tăng số consumer?
5. **Bên kia chết thì sao?** Phát hiện timeout/EOF/exit code thế nào? Có khóa bị giữ hoặc đối tượng shared memory không được dọn dẹp không?
6. **Quyền truy cập ra sao?** Kênh socket/queue hay vùng nhớ được đặt quyền cho đúng tiến trình? Có xác thực và kiểm tra input không?
7. **Cần bảo đảm độ tin cậy mức nào?** Chấp nhận mất bản tin? Có được xử lý trùng? Có cần thứ tự theo nguồn gửi hoặc theo khóa nghiệp vụ?
8. **Quan sát hệ thống như thế nào?** Có log `message_id`, độ dài queue, thời gian chờ, tỷ lệ retry và trạng thái tiến trình không?

### Hai tình huống chẩn đoán

**Tình huống 1 – số liệu trên dashboard thỉnh thoảng thấp bất thường**

Hai tiến trình cùng tăng bộ đếm trong shared memory mà không khóa. Kết quả cuối có thể nhỏ hơn tổng số lần tăng. Cần kiểm tra đoạn đọc–sửa–ghi, chọn atomic hoặc mutex phù hợp và kiểm chứng bằng thử nghiệm nhiều tiến trình. Tăng dung lượng RAM không sửa được lỗi mất cập nhật.

**Tình huống 2 – producer vẫn nhận yêu cầu nhưng xử lý ngày càng chậm**

Producer gửi vào hàng đợi nhanh hơn tốc độ consumer xử lý. Độ dài queue và thời gian chờ tăng dần; nếu hàng đợi không giới hạn, bộ nhớ có thể bị cạn. Cần đo tốc độ vào/ra, cân nhắc giới hạn queue, backpressure, batching hoặc thêm consumer. Chỉ tăng timeout có thể làm triệu chứng kéo dài mà không giải quyết tắc nghẽn.

## 9. Bài tập tự kiểm tra và lời giải gợi ý

### Bài 1: tiến trình hay luồng?

Một ứng dụng có hai luồng cùng truy cập một mảng trong heap, và một ứng dụng khác được chạy thành tiến trình riêng cũng muốn đọc mảng đó. Trường hợp nào dùng chung mảng theo mặc định?

**Gợi ý:** Hai luồng trong cùng tiến trình thường chia sẻ heap. Tiến trình khác có không gian địa chỉ riêng và cần IPC, chẳng hạn tạo vùng shared memory hoặc nhận dữ liệu qua thông điệp. Việc truyền một con trỏ sang tiến trình khác không tự động làm con trỏ hợp lệ.

### Bài 2: vì sao mutex chưa đủ cho hàng đợi hữu hạn?

Producer và consumer dùng shared memory cùng một mutex để bảo vệ mảng nhưng không báo cho nhau khi queue rỗng hoặc đầy. Họ còn thiếu điều gì?

**Gợi ý:** Mutex chỉ bảo đảm truy cập loại trừ nhau. Cần thêm cơ chế báo điều kiện “có dữ liệu” và “còn chỗ trống”, ví dụ hai semaphore `filled` và `empty`, cùng quy tắc kiểm tra/tín hiệu đúng.

### Bài 3: một lần gửi có bằng một lần nhận?

Client gọi `send` hai lần, mỗi lần 100 byte qua TCP. Server gọi `recv(200)`. Server có chắc nhận đủ 200 byte ngay lần gọi đầu tiên và nhận đúng hai đoạn 100 byte không?

**Gợi ý:** Không. TCP là luồng byte; ứng dụng phải đọc lặp đến đủ độ dài theo giao thức, xử lý kết nối đóng giữa chừng và phân khung thông điệp nếu cần.

### Bài 4: chọn IPC cho ba nhu cầu

1. Gửi bản tin `START_JOB` vài chục byte giữa hai tiến trình trên cùng máy.
2. Chuyển video frame vài megabyte, hàng trăm lần mỗi giây, giữa hai tiến trình trên cùng máy.
3. Gọi một dịch vụ xử lý văn bản ở máy chủ khác.

**Gợi ý:** (1) Pipe/socket/queue thường đơn giản và phù hợp; (2) nên đánh giá shared memory kết hợp thông điệp báo hiệu và quyền sở hữu frame, đồng thời đo hiệu năng thực tế; (3) cần giao tiếp qua mạng như TCP cùng giao thức ứng dụng phù hợp. Đây là gợi ý lựa chọn chứ không phải đáp án duy nhất.

### Bài 5: lỗi sau khi gửi thành công

Tiến trình A gửi yêu cầu trừ tiền đến tiến trình B, nhưng bị timeout trước khi thấy phản hồi. Có nên gửi lại nguyên yêu cầu vô điều kiện?

**Gợi ý:** Không thể biết B chưa xử lý hay đã xử lý nhưng phản hồi bị mất. Cần thiết kế `request_id`/khóa idempotency, lưu trạng thái xử lý hoặc cơ chế giao dịch để retry không gây trừ tiền hai lần. Đây là vấn đề về **ngữ nghĩa nghiệp vụ khi xử lý thông điệp**, không được giải quyết chỉ bằng việc dùng một queue.

## 10. Thuật ngữ và mô hình ghi nhớ

| Thuật ngữ | Diễn giải |
| --- | --- |
| **IPC** | Cơ chế trao đổi thông tin và phối hợp giữa các tiến trình |
| **Address space** | Không gian địa chỉ ảo được tiến trình nhìn thấy |
| **Shared memory** | Đối tượng/vùng dữ liệu mà nhiều tiến trình có thể cùng ánh xạ |
| **Message passing** | Trao đổi bằng các thao tác gửi/nhận qua một kênh |
| **Race condition** | Kết quả phụ thuộc thứ tự thực thi không được kiểm soát |
| **Mutex / critical section** | Khóa loại trừ nhau / đoạn mã cần bảo vệ khỏi truy cập đồng thời |
| **Semaphore** | Bộ đếm đồng bộ cho phép chờ/báo tài nguyên hoặc sự kiện |
| **Atomic / memory ordering** | Thao tác nguyên tử / quy tắc thứ tự quan sát và công bố dữ liệu |
| **Serialization / framing** | Mã hóa dữ liệu để truyền / xác định ranh giới thông điệp trong luồng byte |
| **Backpressure** | Cơ chế kìm tốc độ phía gửi khi phía nhận không theo kịp |
| **Deadlock** | Các bên chờ lẫn nhau và không tiến triển |
| **Idempotency** | Đặc tính thực hiện lại một yêu cầu không làm thay đổi kết quả nghiệp vụ ngoài một lần xử lý hợp lệ |

Để chọn mô hình IPC, hãy lần theo **dữ liệu nằm ở đâu → ai sở hữu dữ liệu → ai có thể sửa → khi nào dữ liệu sẵn sàng → một bên bị lỗi thì chuyện gì xảy ra**. Với shared memory, trọng tâm là dữ liệu chung và cơ chế đồng bộ truy cập; với message passing, trọng tâm là giao thức gửi/nhận, hàng đợi và xử lý lỗi giao tiếp. Hai góc nhìn cùng giải thích những vấn đề hiệu năng, đồng bộ và độ tin cậy trong hệ thống máy tính hiện đại.
