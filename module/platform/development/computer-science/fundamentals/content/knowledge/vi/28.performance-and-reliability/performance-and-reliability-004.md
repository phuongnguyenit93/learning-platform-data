# Nút thắt CPU, bộ nhớ, lưu trữ, mạng và tài nguyên dùng chung

## 1. Nút thắt hiệu năng là gì?

Khi một hệ thống chậm, nguyên nhân không nhất thiết nằm ở hàm đang xử lý nhiều dữ liệu nhất. Một yêu cầu có thể phải dùng **CPU**, cấp phát **bộ nhớ**, đọc/ghi **lưu trữ**, trao đổi qua **mạng** và chờ nhiều **tài nguyên dùng chung** như khóa, hàng đợi, connection pool hay cơ sở dữ liệu. Một thành phần chỉ cần đạt giới hạn trước các thành phần khác là đã có thể giới hạn thông lượng hoặc làm thời gian phản hồi tăng mạnh.

**Nút thắt hiệu năng** (*performance bottleneck*) là giới hạn tài nguyên, công đoạn hoặc điểm tranh chấp đang hạn chế mục tiêu hiệu năng của hệ thống trong một **tải công việc và cấu hình cụ thể**. Nút thắt không phải thuộc tính cố định của một ứng dụng: khi lượng người dùng, kích thước dữ liệu, cấu hình máy hoặc kiến trúc thay đổi, nút thắt có thể chuyển sang thành phần khác.

Ví dụ:

- Một bộ xử lý ảnh phải tính toán trên hàng triệu pixel: có thể bị giới hạn bởi năng lực CPU.
- Một ứng dụng phân tích tệp lớn phải liên tục đọc dữ liệu từ đĩa: có thể chờ lưu trữ.
- Một API gửi các phản hồi rất lớn đến người dùng: có thể bị giới hạn băng thông mạng.
- Một dịch vụ có 32 luồng xử lý nhưng chỉ 4 kết nối cơ sở dữ liệu: có thể chờ connection pool.
- Một chương trình có nhiều luồng cùng cập nhật một biến dưới một khóa toàn cục: có thể chờ khóa ngay cả khi CPU chưa đầy.

Điểm phân biệt quan trọng:

> **Tài nguyên đang sử dụng nhiều chưa chắc là nút thắt; nút thắt phải được xác định qua tác động của tài nguyên đó lên thông lượng, độ trễ hoặc tỷ lệ lỗi dưới tải đang xét.**

Chủ đề này kết nối trực tiếp kiến thức nền tảng khoa học máy tính: độ phức tạp thuật toán giải thích lượng công việc; kiến trúc máy tính và hệ điều hành giải thích CPU, RAM và I/O; mạng máy tính giải thích độ trễ truyền thông; cấu trúc dữ liệu, đồng bộ và cơ sở dữ liệu giải thích tài nguyên dùng chung.

## 2. Các đại lượng cần phân biệt

| Đại lượng | Ý nghĩa | Ví dụ | Lưu ý khi diễn giải |
| --- | --- | --- | --- |
| **Thông lượng** (*throughput*) | Lượng công việc hoàn tất mỗi đơn vị thời gian | 150 request/giây | Phải nói rõ đơn vị và loại request |
| **Độ trễ** (*latency*) | Thời gian từ lúc bắt đầu đến khi có kết quả quan tâm | Request mất 250 ms | Phân biệt thời gian dịch vụ, thời gian chờ và độ trễ đầu cuối |
| **Mức sử dụng** (*utilization*) | Tỷ lệ thời gian/công suất tài nguyên được dùng | CPU dùng 85% quota | Cao không tự đồng nghĩa có lỗi |
| **Bão hòa** (*saturation*) | Dấu hiệu nhu cầu vượt hoặc tiệm cận khả năng phục vụ | Hàng đợi tăng, nhiều request chờ | Thường là tín hiệu trực tiếp của nút thắt |
| **Lỗi** (*errors*) | Công việc thất bại hoặc bị từ chối | Timeout, 503, OOM | Hệ thống có thể giữ latency thấp vì đã bỏ bớt request |
| **Đồng thời** (*concurrency*) | Số công việc đang diễn ra cùng lúc | 200 request đang mở | Không đồng nghĩa 200 request đang chạy CPU |

Nên theo dõi ít nhất **throughput, latency, saturation và errors** cùng nhau. Một hệ thống tăng thông lượng nhờ dùng thêm tài nguyên có thể hoàn toàn khỏe mạnh. Ngược lại, một hệ thống trả về lỗi ngay lập tức có latency rất thấp nhưng chất lượng dịch vụ kém.

### 2.1. Trung bình và phân vị

Với thời gian phản hồi, chỉ nhìn **trung bình** có thể che khuất nhóm yêu cầu chậm. Các phân vị thường gặp:

- **p50:** một nửa phép đo không lớn hơn giá trị này.
- **p95:** khoảng 95% phép đo không lớn hơn giá trị này.
- **p99:** khoảng 99% phép đo không lớn hơn giá trị này.

Ví dụ minh họa: đa số yêu cầu trả trong 60 ms nhưng 1% mất 2 giây. Độ trễ trung bình có thể trông tương đối tốt trong khi một phần người dùng thường xuyên gặp trải nghiệm kém. Cần đọc phân vị cùng số mẫu, khoảng thời gian và cách tổng hợp; phân vị tính riêng cho từng máy **không thể lấy trung bình đơn giản** để thành phân vị toàn hệ thống.

### 2.2. Thời gian xử lý và thời gian chờ

Một request mất 400 ms có thể chỉ cần 12 ms CPU; phần còn lại là chờ cơ sở dữ liệu, mạng, khóa hoặc hàng đợi. Tối ưu 12 ms CPU có thể gần như không cải thiện độ trễ đầu cuối. Vì vậy, trước khi sửa mã, phải biết request **đang làm việc** hay **đang chờ gì**.

## 3. Nhận diện nút thắt CPU

### 3.1. Khi nào CPU là giới hạn?

Các công việc thường tốn CPU bao gồm nén và giải nén dữ liệu, mã hóa, xử lý ảnh, mã hóa video, tính toán số, sắp xếp, phân tích cú pháp lớn và thuật toán có nhiều phép toán.

Dấu hiệu đáng điều tra:

- CPU của tiến trình hoặc nhóm container liên tục ở gần **giới hạn được cấp** khi tải tăng.
- Hàng đợi tác vụ cần CPU lớn hơn, request mất nhiều thời gian chờ để được chạy.
- Thông lượng gần như đứng yên dù tăng số request đồng thời.
- Hồ sơ CPU (*CPU profile*) cho thấy thời gian tính toán tập trung ở một số hàm.
- Với container, chỉ số **CPU throttling** tăng khi CPU quota bị vượt, ngay cả khi CPU của máy vật lý còn rảnh.

Cần nhìn đúng mẫu số. Một tiến trình dùng hết một lõi có thể được báo khoảng **100% một lõi**, trong khi trên máy 16 lõi chỉ bằng khoảng 6,25% tổng công suất. Quy ước báo cáo phụ thuộc công cụ và hệ điều hành. CPU tổng thấp cũng có thể che giấu **một luồng bị giới hạn bởi một lõi**.

### 3.2. Tìm nguyên nhân trong mã

Giả sử chương trình kiểm tra một giá trị có thuộc danh sách hay không:

```python
def contains_id(ids: list[int], target: int) -> bool:
    return target in ids  # Tìm tuyến tính: O(n) trong trường hợp xấu nhất
```

Nếu thao tác được lặp lại nhiều lần trên tập lớn, cân nhắc cấu trúc dữ liệu có tra cứu trung bình nhanh hơn:

```python
ids_set = set(ids)  # Chi phí tạo tập và bộ nhớ bổ sung

def contains_id(target: int) -> bool:
    return target in ids_set  # Trung bình O(1), không phải cam kết mọi trường hợp
```

Đổi cấu trúc dữ liệu có thể giảm lượng phép toán, nhưng chỉ hợp lý nếu tập ID được sử dụng để tra cứu đủ nhiều lần và chi phí dựng/cập nhật tập được bù lại. Đây là nơi **độ phức tạp thuật toán** kết nối trực tiếp với năng lực CPU và dung lượng RAM.

Các biện pháp dựa trên nguyên nhân:

1. Dùng profiler để tìm *hotspot* thật, tránh tối ưu theo suy đoán.
2. Giảm số phép toán không cần thiết: thuật toán tốt hơn, tránh tính lại, gom việc, cache kết quả có vòng đời hợp lệ.
3. Tận dụng song song khi công việc có thể chia độc lập và môi trường chạy hỗ trợ. Kiểm tra chi phí đồng bộ, tuần tự hóa và giới hạn số lõi.
4. Nếu CPU quota thực sự là giới hạn và mã đã phù hợp, cân nhắc tăng CPU hoặc phân phối tải sang nhiều bản sao.

**Đừng suy ngay “CPU cao là xấu”.** Việc dùng hiệu quả CPU để hoàn thành khối lượng lớn là bình thường. Vấn đề xuất hiện khi năng lực CPU không còn đáp ứng mục tiêu về thông lượng, độ trễ hoặc khả năng dự phòng.

## 4. Nút thắt bộ nhớ: thiếu dung lượng hay hoạt động bộ nhớ kém hiệu quả?

### 4.1. Những biểu hiện khác nhau

**Dung lượng bộ nhớ:** tập dữ liệu làm việc (*working set*) không vừa RAM, dẫn đến trang dữ liệu phải lấy từ lưu trữ, hoặc tiến trình/container vượt giới hạn và bị kết thúc. **Hiệu quả truy cập bộ nhớ:** chương trình có thể có đủ RAM nhưng truy cập dữ liệu theo mẫu kém thân thiện với bộ đệm CPU, khiến CPU mất nhiều thời gian chờ dữ liệu.

Các khái niệm thường phải tách biệt:

- **Heap / đối tượng sống:** bộ nhớ dành cho đối tượng ứng dụng; có thể tăng vì cache không giới hạn hoặc rò rỉ tham chiếu.
- **RSS / resident memory:** phần bộ nhớ vật lý đang được ánh xạ vào tiến trình; cách tính có thể chứa trang chia sẻ và không trùng với heap.
- **Page cache:** RAM hệ điều hành dùng để giữ dữ liệu tệp đã đọc/ghi, thường có thể được thu hồi khi ứng dụng cần RAM.
- **Swap và major page fault:** dấu hiệu hệ thống phải lấy trang từ lưu trữ, có thể gây độ trễ lớn.
- **Garbage collection (GC):** bộ gom rác quản lý cấp phát/thu hồi ở một số ngôn ngữ; tăng tần suất hoặc thời gian dừng có thể làm request chậm.
- **Giới hạn container/cgroup:** tiến trình có thể bị OOM trong container dù host còn RAM.

Vì thế, lệnh hiển thị “RAM đang dùng 95%” không đủ để kết luận thiếu RAM. Cần xem **RAM khả dụng, working set, page fault, swap, GC và giới hạn thực tế**.

### 4.2. Ví dụ: đọc toàn bộ tệp hay xử lý theo luồng?

```python
# Dễ làm working set tăng theo kích thước toàn bộ tệp
def count_errors(path: str) -> int:
    with open(path, encoding="utf-8") as stream:
        lines = stream.readlines()
    return sum("ERROR" in line for line in lines)
```

Nếu tệp rất lớn, danh sách `lines` và các chuỗi đi kèm có thể chiếm nhiều bộ nhớ:

```python
def count_errors(path: str) -> int:
    with open(path, encoding="utf-8") as stream:
        return sum("ERROR" in line for line in stream)
```

Phiên bản thứ hai xử lý theo luồng từng dòng nên không cần giữ toàn bộ tệp trong bộ nhớ. Tuy nhiên, nếu có một dòng rất dài, bộ nhớ cho dòng đó vẫn có thể lớn; và nếu thuật toán cần nhiều lần duyệt hoặc truy cập ngẫu nhiên, lựa chọn phải thay đổi.

### 4.3. Chẩn đoán và xử lý

| Quan sát | Nguyên nhân có thể | Cách xác minh |
| --- | --- | --- |
| Bộ nhớ tiến trình tăng đều qua nhiều chu kỳ tải giống nhau | Rò rỉ hoặc cache không giới hạn | Heap snapshot, allocation profile, theo dõi sau khi GC |
| Độ trễ tăng đột biến khi GC chạy | Áp lực cấp phát hoặc cấu hình GC | GC log, pause time, tốc độ cấp phát |
| Swap/major page fault tăng cùng độ trễ | Working set vượt RAM khả dụng | Chỉ số VM, I/O, fault |
| Container bị OOM kill | Vượt memory limit | Cgroup/container events, memory peak |
| CPU tiêu tốn thời gian chờ bộ nhớ | Cache miss, truy cập dữ liệu phân tán | CPU hardware counters, profiler phù hợp |

Các giải pháp gồm giảm số bản sao dữ liệu, stream/chunk, giới hạn cache, chọn cấu trúc dữ liệu tiết kiệm bộ nhớ, xử lý theo lô có giới hạn, phân trang, sửa rò rỉ và tăng RAM khi có bằng chứng nhu cầu thực. Nâng RAM sẽ không sửa được mã giữ đối tượng vô hạn; nó chỉ có thể làm lỗi xảy ra muộn hơn.

## 5. Nút thắt lưu trữ: IOPS, throughput và latency

Lưu trữ gồm ổ cứng, SSD, thiết bị khối, hệ thống tệp và kho lưu trữ qua mạng. Ba đại lượng cơ bản:

- **IOPS:** số thao tác đọc/ghi I/O hoàn thành trong một giây.
- **Throughput:** số byte đọc/ghi trong một giây, ví dụ MB/s.
- **I/O latency:** thời gian hoàn tất thao tác, có thể gồm chờ hàng đợi và xử lý thiết bị.

Truy cập **nhiều khối nhỏ ngẫu nhiên** thường chịu ảnh hưởng mạnh từ IOPS và độ trễ. Truy cập **tệp lớn tuần tự** thường nhạy với băng thông đọc/ghi. Các con số phụ thuộc kích thước yêu cầu, hàng đợi I/O, loại thiết bị, cache và tỷ lệ đọc/ghi.

### 5.1. Ví dụ mô hình truy cập kém

Một chương trình ghi từng bản ghi và bắt buộc đồng bộ xuống thiết bị sau mỗi bản ghi:

```python
import os

def write_records(path: str, records: list[bytes]) -> None:
    with open(path, "ab") as output:
        for record in records:
            output.write(record)
            output.flush()
            os.fsync(output.fileno())
```

Đây là ví dụ về **chi phí durability**: mỗi `fsync` có thể tạo thêm lần chờ lưu trữ. Trong ứng dụng có yêu cầu bảo đảm dữ liệu khác, việc gom nhóm ghi và đồng bộ ít lần hơn có thể tăng thông lượng nhưng đồng thời **thay đổi rủi ro mất dữ liệu khi xảy ra sự cố**. Không được xóa `fsync` chỉ để đạt số throughput cao mà chưa hiểu hợp đồng bền vững dữ liệu.

Cơ sở dữ liệu cũng có thể gặp vấn đề tương tự khi một request thực hiện hàng trăm truy vấn nhỏ (ví dụ lỗi **N+1 query**), quét bảng thiếu chỉ mục, hoặc chờ nhật ký giao dịch ghi xuống đĩa.

### 5.2. Dấu hiệu và phương án

Quan sát nên kết hợp thời gian chờ I/O, độ trễ đọc/ghi, số thao tác đang chờ, tốc độ hoàn thành, tỷ lệ cache hit và truy vấn chậm. Trên Linux, `iostat`, `pidstat`, `vmstat` và công cụ quan sát của cơ sở dữ liệu có thể hữu ích; tên và cách tính chỉ số phụ thuộc phiên bản hệ thống.

Thứ tự can thiệp hợp lý:

1. Xác định dữ liệu được đọc/ghi gì, có thật cần mỗi lần hay không.
2. Giảm I/O thừa, truy vấn thừa, quét toàn bộ, thao tác đồng bộ không cần thiết.
3. Cân nhắc chỉ mục, batch, buffer/cache và cách tổ chức truy cập, đồng thời đánh giá trade-off về độ nhất quán và độ bền.
4. Tăng khả năng song song I/O hoặc năng lực thiết bị nếu nghẽn vật lý được xác nhận.

**CPU iowait cao** có thể là dấu hiệu cần điều tra I/O, nhưng không trực tiếp đo mọi độ trễ I/O của ứng dụng và không đủ để kết luận thiết bị nào là nguồn nghẽn.

## 6. Nút thắt mạng: độ trễ, băng thông và số vòng trao đổi

Đối với dịch vụ phân tán, mạng có thể giới hạn bằng ba cách khác nhau:

1. **Băng thông:** tổng lượng byte mỗi giây đi qua đường truyền hoặc kết nối.
2. **Độ trễ và RTT:** thời gian chờ một vòng trao đổi qua mạng, quan trọng với giao thức có nhiều lần hỏi–đáp nối tiếp.
3. **Mất gói, truyền lại, nghẽn kết nối:** giảm thông lượng hữu dụng và làm đuôi độ trễ dài hơn.

Đơn vị cần thống nhất: **Mb/s** là megabit/giây, còn **MB/s** là megabyte/giây. Nếu dùng đơn vị thập phân, 80 Mb/s tương đương xấp xỉ 10 MB/s **trước overhead giao thức**.

### 6.1. Nhiều chuyến đi qua mạng có thể chậm dù payload nhỏ

Giả sử một ứng dụng lần lượt gọi năm dịch vụ, mỗi lời gọi phải chờ hoàn tất trước khi gọi tiếp. Nếu mỗi lượt có thêm 30 ms độ trễ mạng trung bình, riêng phần mạng có thể cộng thành khoảng 150 ms (giả định bỏ qua xử lý và các biến động khác).

```text
Client -> API -> Service A -> Service B -> Service C -> Database
                     chờ        chờ        chờ
```

Tùy các phụ thuộc dữ liệu, có thể giảm độ trễ bằng cách **gộp các yêu cầu**, tránh mẫu N+1 qua mạng, tái sử dụng kết nối hoặc **song song hóa** những lời gọi độc lập. Tuy nhiên, song song hóa nhiều yêu cầu cùng lúc cũng làm tăng số kết nối, tải dịch vụ phụ thuộc và rủi ro làm nghẽn tài nguyên dùng chung.

### 6.2. Những dấu hiệu cần đo

| Dấu hiệu | Hướng điều tra |
| --- | --- |
| Băng thông ra/vào gần giới hạn thực | Kích thước phản hồi, nén, cache, đường truyền, egress |
| Nhiều thời gian ở trạng thái chờ RPC | RTT, số round trip, DNS, TLS, service time của phía nhận |
| Retransmission/packet loss tăng | Chất lượng mạng, quá tải đường đi, cấu hình TCP, lỗi thiết bị |
| p99 lớn dù p50 ổn | Độ trễ dịch vụ phụ thuộc, nghẽn hàng đợi, kết nối mới, packet loss |
| Nhiều kết nối chờ hoặc timeout | Connection limit, port exhaustion, pool, firewall, retry storm |

Đừng chỉ nhìn “ping nhanh”: độ trễ request thực tế còn gồm thiết lập kết nối, TLS, serialization, số vòng trao đổi, xử lý phía nhận và hàng đợi ở nhiều tầng.

### 6.3. Băng thông × độ trễ

Với một luồng dữ liệu, **bandwidth-delay product** (BDP) xấp xỉ lượng dữ liệu có thể đang trên đường truyền khi muốn sử dụng đầy đủ băng thông:

```text
BDP (byte) = băng thông (byte/giây) × RTT (giây)
```

Ví dụ, đường truyền 100 MB/s và RTT 0,1 giây có BDP khoảng 10 MB. Nếu một cơ chế gửi không cho đủ dữ liệu đang truyền, thông lượng có thể thấp hơn năng lực đường truyền dù chưa đạt giới hạn băng thông. TCP flow/congestion control, kích thước cửa sổ, tổn thất gói và điều kiện mạng quyết định hiệu quả thực tế; không nên hiểu BDP là cấu hình phải áp dụng máy móc.

## 7. Nút thắt tài nguyên dùng chung: khóa, pool, hàng đợi và giới hạn toàn cục

**Tài nguyên dùng chung** xuất hiện khi nhiều công việc cần cùng một tài nguyên có số lượng hữu hạn hoặc phải truy cập tuần tự. Ví dụ:

- Khóa `mutex` bảo vệ vùng dữ liệu chung.
- Connection pool đến cơ sở dữ liệu chỉ có số kết nối cố định.
- Thread pool hoặc worker pool chỉ có số tác vụ đang chạy tối đa.
- Hàng đợi hoặc broker có tốc độ tiêu thụ hữu hạn.
- Bộ đếm toàn cục, file lock, cổng dịch vụ, rate limit hoặc một dịch vụ phụ thuộc.
- Truy vấn và giao dịch có thể chờ **row lock** trong cơ sở dữ liệu.

Ứng dụng có thể bị chậm mặc dù CPU còn rảnh vì các luồng đang **blocked** để chờ một trong các tài nguyên này.

### 7.1. Ví dụ: giữ khóa lâu tạo hàng đợi

```python
from threading import Lock
import time

lock = Lock()
counter = 0

def update_counter_bad():
    global counter
    with lock:
        time.sleep(0.1)  # Mô phỏng một công việc chờ bên ngoài
        counter += 1
```

Hàm giữ khóa khoảng 100 ms mỗi lượt, khiến các luồng khác khó cập nhật `counter` cùng lúc. Nếu tất cả công việc cần khóa này, tốc độ qua vùng khóa về lý thuyết chỉ cỡ 10 lượt/giây **khi 100 ms là thời gian giữ khóa thực và bỏ qua overhead**.

Một cải tiến là đưa thao tác độc lập với dữ liệu chung ra khỏi vùng khóa:

```python
def update_counter_better():
    global counter
    time.sleep(0.1)  # Không cần giữ khóa khi đang chờ
    with lock:
        counter += 1
```

Hai ví dụ chỉ minh họa phạm vi khóa; khi áp dụng thật phải bảo đảm thao tác bên ngoài không phụ thuộc trạng thái cần được bảo vệ và vẫn giữ đúng tính nhất quán. Với cập nhật phức tạp, tách khóa sai có thể tạo race condition.

### 7.2. Connection pool không phải cứ lớn hơn là tốt hơn

Giả sử một pool có **10 kết nối** và mỗi request giữ kết nối **trung bình 100 ms**. Nếu tất cả yêu cầu cần một kết nối trong suốt khoảng đó, giới hạn thông lượng lý tưởng theo pool xấp xỉ:

```text
10 kết nối / 0,1 giây mỗi kết nối ≈ 100 lượt/giây
```

Đây là ước lượng công suất trong mô hình đơn giản, **không phải cam kết đạt 100 request/giây**. Còn có overhead, biến động thời gian giữ kết nối và giới hạn máy chủ cơ sở dữ liệu. Khi tăng pool từ 10 lên 50, nếu máy chủ DB chỉ xử lý tốt 15 truy vấn song song, pool lớn hơn có thể làm DB quá tải, tăng thời gian giữ kết nối và không cải thiện thông lượng.

Với pool, cần đo cả **kích thước pool, số kết nối đang dùng, số request chờ, thời gian chờ cấp kết nối, thời gian giữ kết nối** và hiệu năng phía máy chủ phụ thuộc.

### 7.3. Hàng đợi và hệ quả của việc tăng concurrency

Nếu tác vụ đến nhanh hơn tốc độ xử lý trong một khoảng thời gian dài, **hàng đợi sẽ tăng**, kéo theo:

- Latency tăng, nhất là các phân vị cao.
- Bộ nhớ chứa công việc chờ tăng.
- Timeout và retry có thể làm tải tăng thêm.
- Công việc cũ có thể không còn ý nghĩa khi đến lượt thực hiện.

Giải pháp gồm tối ưu tốc độ tiêu thụ, giảm thời gian chiếm tài nguyên, xử lý song song trong giới hạn an toàn, đặt **queue bound**, timeout, backpressure và cơ chế từ chối tải có kiểm soát. Không nên dùng hàng đợi vô hạn để “giữ lại mọi request” nếu hệ thống không có khả năng xử lý kịp.

## 8. Mô hình hóa nút thắt bằng toán học

Mô hình đơn giản giúp kiểm tra giả thuyết, nhưng phải đi kèm giả định và số liệu thực tế.

### 8.1. Công suất của các công đoạn

Một chuỗi xử lý phải đi qua nhiều công đoạn; thông lượng bền vững không thể cao hơn công suất của công đoạn bắt buộc có năng lực thấp nhất. Ví dụ minh họa một API cần cả CPU, đường truyền và cơ sở dữ liệu cho mỗi request:

| Tài nguyên | Giả định | Công suất lý tưởng gần đúng |
| --- | --- | ---: |
| CPU | 4 lõi được cấp; cần 10 ms CPU/request | 400 request/s |
| Mạng đầu ra | 20 MB/s hữu dụng; gửi 200 KB/request | 100 request/s |
| Kết nối DB | Pool 12 kết nối; giữ trung bình 100 ms/request | 120 request/s |

Đơn vị giả sử **MB/KB thập phân** (1 MB = 1.000 KB), mọi request có nhu cầu giống nhau, công việc có thể song song đủ để dùng năng lực, bỏ qua overhead và giới hạn khác.

Trong mô hình này, **mạng là giới hạn đầu tiên** ở xấp xỉ 100 request/s. Việc thêm lõi CPU không nâng công suất lý tưởng của chuỗi. Nếu giảm payload xuống 50 KB/request, công suất lý tưởng qua mạng tăng lên khoảng 400 request/s; lúc đó pool DB có thể trở thành giới hạn ở khoảng 120 request/s. **Giải quyết nút thắt thứ nhất thường làm lộ ra nút thắt thứ hai.**

Trong hệ thống thật, các tài nguyên thường tương tác: tải lớn làm query chậm hơn, kéo dài thời gian giữ connection; cache miss làm tăng I/O; retry làm tăng lượng request. Do đó phép tính trên chỉ là **ước lượng ban đầu**, cần đo khi chạy thử.

### 8.2. Định luật Little

Với hệ thống ổn định trong khoảng quan sát phù hợp, **định luật Little** mô tả quan hệ:

```text
L = λ × W

L: số công việc trung bình trong hệ thống
λ: tốc độ đến/hoàn thành trung bình (công việc/giây) ở trạng thái ổn định
W: thời gian trung bình một công việc ở trong hệ thống (giây)
```

Ví dụ: hệ thống hoàn tất trung bình 50 request/s và mỗi request tồn tại trong hệ thống trung bình 0,2 giây, thì có khoảng `L = 50 × 0,2 = 10` request đang diễn ra tại một thời điểm trung bình.

Nếu quan sát một hàng đợi cụ thể, phải tính **L và W cho cùng ranh giới hàng đợi đó**, không lấy số request toàn hệ thống nhân với thời gian chờ riêng một pool. Công thức không tự cho biết nguyên nhân nghẽn; nó giúp kiểm tra sự nhất quán của chỉ số và tính toán nhu cầu concurrency.

### 8.3. Vì sao gần bão hòa thì thời gian chờ tăng nhanh?

Trong mô hình hàng đợi **M/M/1** lý tưởng: yêu cầu đến theo phân phối Poisson, thời gian phục vụ phân phối mũ, một máy phục vụ và tải ổn định với tốc độ đến `λ < μ`. Thời gian trung bình trong hệ thống (gồm xử lý và chờ) là:

```text
W = 1 / (μ - λ)

μ: tốc độ phục vụ (request/giây)
λ: tốc độ đến (request/giây)
```

Nếu `μ = 100` request/s:

| Tốc độ đến `λ` | Mức tải `ρ = λ/μ` | Thời gian trung bình `W` |
| ---: | ---: | ---: |
| 50 request/s | 50% | 20 ms |
| 80 request/s | 80% | 50 ms |
| 90 request/s | 90% | 100 ms |
| 95 request/s | 95% | 200 ms |

Trong khi thời gian phục vụ trung bình không có hàng đợi là 10 ms, độ trễ tổng tăng mạnh khi công suất bị sử dụng gần hết. Đây là một **mô hình minh họa**, không phải công thức có thể áp dụng nguyên xi cho mọi CPU, DB pool hoặc giao thức. Hệ thống thực thường có nhiều máy phục vụ, phân phối không giống Poisson/mũ, giới hạn hàng đợi và request không đồng nhất.

### 8.4. Giới hạn tăng tốc theo định luật Amdahl

Nếu chỉ một phần chương trình có thể được tăng tốc, tổng lợi ích bị giới hạn bởi phần còn lại. Định luật Amdahl:

```text
S = 1 / ((1 - p) + p/s)

p: tỷ lệ thời gian trước tối ưu thuộc phần được tăng tốc
s: hệ số tăng tốc của phần đó
S: hệ số tăng tốc toàn chương trình
```

Ví dụ, một công việc mất 100 ms, trong đó **20 ms** là tính toán có thể tăng tốc. Dù làm phần tính toán đó nhanh vô hạn, tổng thời gian vẫn còn ít nhất 80 ms và mức tăng tốc lý tưởng tối đa chỉ `100/80 = 1,25` lần. Nếu 80 ms còn lại là chờ khóa hoặc I/O, tối ưu CPU khó tạo khác biệt lớn. Khi áp dụng phải đo đúng tỷ lệ thời gian, tránh cộng chồng các thời gian xảy ra đồng thời.

## 9. Quy trình điều tra nút thắt theo bằng chứng

### Bước 1 — Mô tả hiện tượng và mục tiêu

Ví dụ: “Với 250 request/s trong 15 phút, p95 vượt 500 ms và timeout tăng; mục tiêu là p95 dưới 250 ms với lỗi dưới 0,1%.” Cần thống nhất kiểu request, tải đầu vào, thời gian đo và môi trường. Con số chỉ mang tính minh họa; ngưỡng thật phải dựa trên yêu cầu dịch vụ.

**Không bắt đầu bằng giả định** “CPU phải là vấn đề” chỉ vì máy đang nóng.

### Bước 2 — Tái hiện tải gần với thực tế

Tải thử cần mô phỏng tỷ lệ endpoint, kích thước payload, tỷ lệ đọc/ghi, mức cache warm, tỉ lệ request đồng thời và dữ liệu đại diện. Thử đủ lâu để quan sát tăng trưởng bộ nhớ hoặc hàng đợi. Kiểm tra cả **máy phát tải**: nếu client thử tải đã đầy CPU hay mạng, kết quả có thể phản ánh giới hạn của client.

Phân biệt:

- **Open-loop load:** phát yêu cầu theo tốc độ đến định trước, phù hợp để thấy hệ thống phản ứng khi nhu cầu vượt công suất.
- **Closed-loop load:** mỗi người dùng ảo phát request mới sau khi request trước hoàn thành, thường làm tốc độ đến tự giảm khi máy chủ chậm; phải cẩn thận khi diễn giải.

Nếu loại tải thử không được ghi lại, việc so sánh hai phép đo dễ sai.

### Bước 3 — Thu thập số liệu ở nhiều tầng

| Tầng | Chỉ số ưu tiên | Công cụ/phương thức thường dùng |
| --- | --- | --- |
| Đầu cuối | RPS, p50/p95/p99, tỷ lệ lỗi, timeout | Metrics của API/load test |
| CPU | Sử dụng theo lõi, quota, throttling, run queue, hotspot | Profiler, OS/container metrics |
| Bộ nhớ | Working set, heap/RSS, GC, major faults, OOM | Heap profiler, GC log, OS metrics |
| Lưu trữ | IOPS, MB/s, I/O latency, queue, slow queries | I/O metrics, DB diagnostics |
| Mạng | RTT, throughput, retransmission, kết nối đang chờ | Network telemetry, tracing |
| Dùng chung | Wait time/queue length của lock, pool, worker, DB | Thread dump, pool metrics, tracing |

**Distributed tracing** có thể giúp thấy request tốn thời gian ở bước nào và bước nào đang chờ dịch vụ khác. Nhưng span thời gian dài không tự chứng minh CPU hay mạng: có thể là hàng đợi hoặc thời gian phía dịch vụ nhận. Cần nối trace với số liệu tại đúng thành phần.

### Bước 4 — Đặt giả thuyết có thể kiểm chứng

Ví dụ:

- “p95 tăng vì thời gian chờ lấy kết nối DB vượt 200 ms; nếu giảm thời gian giữ kết nối hoặc tăng năng lực DB, thời gian chờ phải giảm.”
- “CPU của một lõi đạt trần, còn các lõi khác rảnh; nếu giảm hotspot tuần tự, thông lượng sẽ tăng.”
- “Dung lượng phản hồi vượt băng thông egress; nếu giảm payload ở cùng RPS, thời gian truyền và mức bão hòa mạng sẽ giảm.”

Một giả thuyết hữu ích dự đoán được **chỉ số nào sẽ thay đổi** sau can thiệp.

### Bước 5 — Thay đổi một nhóm nguyên nhân và đo lại

So sánh trước/sau ở cùng mức tải, cùng dữ liệu và cùng điều kiện môi trường; đo cả độ trễ **và** tỷ lệ lỗi. Ví dụ, thêm cache có thể giảm thời gian DB nhưng gây tăng RAM, rủi ro dữ liệu cũ hoặc tải dồn khi cache hết hạn. Đánh giá tác dụng phụ thay vì chỉ chọn chỉ số đẹp nhất.

### Bước 6 — Kiểm tra nút thắt mới

Khi một giới hạn được tháo gỡ, yêu cầu có thể tiến nhanh đến giới hạn tiếp theo. Lặp lại đo đạc cho mục tiêu thực tế, không mặc định rằng lần tối ưu đầu tiên là đủ.

## 10. Minh họa điều tra một API bị chậm

Giả sử một dịch vụ đặt hàng có các thành phần:

```mermaid
flowchart LR
    C[Khách hàng] --> A[API]
    A --> P[Pool kết nối]
    P --> D[(Cơ sở dữ liệu)]
    A --> R[Phản hồi mạng]
```

Trong lần thử tải, ghi nhận số liệu **giả định**:

| Chỉ số | Khi 80 request/s | Khi 150 request/s |
| --- | ---: | ---: |
| CPU ứng dụng | 35% quota | 48% quota |
| RAM ứng dụng | 1,1 GB | 1,2 GB |
| DB pool đang dùng | 8/10 | 10/10 |
| Thời gian chờ pool p95 | 15 ms | 420 ms |
| API p95 | 140 ms | 710 ms |
| Timeout | 0,0% | 2,5% |

Từ số liệu này, **pool/DB là vùng cần điều tra trước**, bởi thời gian chờ pool tăng mạnh khi pool dùng hết, trong khi CPU và RAM ứng dụng chưa chạm giới hạn. Chưa được kết luận “chỉ cần tăng pool”: cần đo **thời gian giữ kết nối** và tình trạng DB để phân biệt:

1. Kết nối bị giữ quá lâu vì mã mở giao dịch rồi làm việc khác.
2. Truy vấn DB chậm vì thiếu chỉ mục, khóa hàng hoặc I/O.
3. Pool đơn giản được đặt quá nhỏ so với năng lực DB và yêu cầu concurrency.

Giả sử tracing cho thấy mã giữ kết nối trong lúc gọi một dịch vụ ngoài. Việc chuyển lời gọi đó ra ngoài phạm vi giữ kết nối (khi đảm bảo đúng hợp đồng giao dịch) có thể giảm thời gian giữ connection. Sau đó, chạy lại tải và kiểm tra liệu p95 pool wait, API p95 và timeout có giảm, trong khi lỗi dữ liệu vẫn không tăng.

Nếu DB bắt đầu đạt giới hạn CPU sau khi pool wait giảm, **nút thắt đã chuyển vị trí**. Khi đó cần phân tích truy vấn và cấu hình DB thay vì tiếp tục tăng pool.

## 11. Hiệu năng gắn chặt với độ tin cậy

Nút thắt không chỉ làm hệ thống chậm: khi thời gian chờ tăng, request có thể hết hạn, client gửi lại, hệ thống tích tụ nhiều công việc, cạn RAM và phát sinh chuỗi lỗi.

```mermaid
flowchart TD
    A[Tải đến tăng] --> B[Tài nguyên bão hòa]
    B --> C[Hàng đợi và latency tăng]
    C --> D[Timeout và retry]
    D --> E[Tải bổ sung do retry]
    E --> B
```

Các biện pháp ổn định thường dùng:

- **Timeout có ngân sách:** giới hạn thời gian chờ theo deadline đầu cuối, không cho mỗi tầng chờ độc lập quá lâu.
- **Retry có giới hạn, backoff và jitter:** chỉ thử lại khi hợp lý, tránh đồng loạt dồn tải. Đặc biệt phải xét tính **idempotent** để tránh giao dịch bị áp dụng nhiều lần.
- **Backpressure và hàng đợi hữu hạn:** yêu cầu nguồn phát giảm tốc hoặc từ chối sớm khi không thể phục vụ.
- **Giới hạn concurrency:** bảo vệ DB, pool và các dịch vụ phụ thuộc khỏi lượng việc đồng thời quá lớn.
- **Load shedding:** chủ động bỏ/từ chối tải ít ưu tiên trong điều kiện quá tải để bảo vệ phần còn lại.
- **Circuit breaker:** tạm dừng gọi phụ thuộc lỗi liên tục theo chính sách và thử phục hồi có kiểm soát.
- **Dự phòng và phân tải:** thêm bản sao khi công việc có thể phân phối; vẫn phải kiểm tra giới hạn dùng chung phía sau.

Không nên lạm dụng cache, retry hoặc tăng số worker để che một thành phần thiếu công suất. Ví dụ, tăng concurrency khi DB đã bão hòa có thể làm nhiều request đồng thời chờ lâu hơn và khiến p99 tệ hơn.

### 11.1. Chỉ số cho quản lý năng lực

Ngoài đỉnh tải, cần xem khoảng thời gian tải kéo dài, mức dự phòng lúc một bản sao lỗi, tốc độ mở rộng và sự khác biệt giữa tải thường ngày với đợt đột biến. Hệ thống có thể xử lý tốt 500 request/s trong 10 giây nhưng không đủ bền vững trong 30 phút do RAM tăng hoặc hàng đợi chưa kịp thoát.

Một mục tiêu dịch vụ nên kết hợp **số lượng request thành công**, độ trễ theo phân vị, lỗi và điều kiện tải, vì chỉ số riêng lẻ có thể tạo động cơ tối ưu sai.

## 12. Những nhầm lẫn thường gặp

| Nhận định vội | Vì sao không đủ | Câu hỏi kiểm chứng |
| --- | --- | --- |
| “CPU 90% nên chắc chắn bị nghẽn CPU.” | CPU cao có thể đang xử lý hữu ích; pool/DB vẫn có thể là giới hạn | Throughput có đứng lại khi tăng tải? Run queue và profile ra sao? |
| “RAM dùng gần hết nên phải tăng RAM.” | Page cache là bộ nhớ có thể thu hồi; cũng có thể rò rỉ | Working set, swap, major faults, OOM và xu hướng heap thế nào? |
| “Ổ SSD có tốc độ quảng cáo rất cao nên không thể nghẽn đĩa.” | IOPS/latency với I/O nhỏ khác thông lượng tuần tự | Kích thước I/O, queue depth, latency thực tế thế nào? |
| “Ping thấp nên mạng không có vấn đề.” | RPC còn có nhiều round trip, TLS, truyền lại và xử lý phía nhận | RTT, retransmit, payload và tracing nói gì? |
| “Thêm thread thì chắc chắn nhanh.” | Thread có thể chờ khóa, pool hay làm tăng context switch | Thời gian blocked và queue wait tăng hay giảm? |
| “Thêm kết nối DB thì giải quyết hết.” | DB có thể quá tải khi concurrency tăng | DB CPU/I/O, lock wait và thời gian query có tốt hơn? |
| “Thêm cache luôn là tối ưu.” | Cache chiếm RAM, phải invalidation và có thể sinh stampede | Hit rate, dữ liệu cũ, miss cost và peak memory ra sao? |
| “Latency trung bình giảm là thành công.” | Có thể tăng lỗi hoặc p99 xấu đi | p95/p99 và success rate trên cùng tải thế nào? |

## 13. Bài tập tự kiểm tra

**Câu 1.** CPU chỉ dùng 25% quota, nhưng API p99 tăng mạnh khi có 100 request đồng thời. DB pool 5 kết nối luôn hết và pool wait p99 vượt 1 giây. Nên điều tra gì trước?

**Gợi ý:** Điểm chờ pool và tình trạng DB. Đo thời gian giữ kết nối, query/transaction slow, lock wait và năng lực DB. CPU ứng dụng thấp không loại trừ tình trạng nghẽn do chờ tài nguyên.

**Câu 2.** Một chương trình xử lý log sử dụng 3 GB RAM để giữ tệp 2 GB nhưng chỉ đếm số dòng có từ khóa. Có phương án giảm RAM không?

**Gợi ý:** Duyệt tệp theo luồng, tích lũy bộ đếm thay vì tạo danh sách tất cả các dòng. Kiểm tra trade-off nếu cần nhiều lượt đọc hoặc truy cập ngẫu nhiên.

**Câu 3.** Từ ví dụ công suất ở mục 8.1, khi giảm kích thước phản hồi từ 200 KB xuống 50 KB nhưng pool DB giữ nguyên, công suất lý tưởng mới của hệ thống là bao nhiêu?

**Lời giải:** Nút thắt trong mô hình chuyển sang pool DB, khoảng `min(400, 400, 120) = 120` request/s. Đây là trần ước lượng, không phải throughput bảo đảm khi chạy thật.

**Câu 4.** Vì sao tăng số thread từ 20 lên 200 có thể làm p99 tăng?

**Gợi ý:** Nhiều request cùng chờ pool/khóa, chi phí chuyển ngữ cảnh và áp lực bộ nhớ tăng; nếu downstream không có thêm công suất, chỉ có nhiều công việc xếp hàng.

**Câu 5.** Ở mô hình M/M/1 với `μ = 100` request/s, nếu `λ` tăng từ 80 lên 95 request/s, thời gian trung bình trong hệ thống thay đổi thế nào?

**Lời giải:** Từ `1/(100-80) = 0,05` giây lên `1/(100-95) = 0,2` giây, tức tăng **4 lần**. Kết quả dựa trên các giả định rất cụ thể của M/M/1.

**Câu 6.** Một thay đổi giảm p50 từ 100 ms xuống 60 ms nhưng timeout tăng từ 0,1% lên 3%. Có thể gọi đó là cải thiện tổng thể không?

**Gợi ý:** Chưa thể. Phải xét tỷ lệ thành công, p95/p99, tải, tác động người dùng và mục tiêu độ tin cậy. Một phần request có thể bị từ chối sớm hơn khiến các request thành công có vẻ nhanh.

## 14. Ghi nhớ và áp dụng

Nút thắt có thể đến từ **CPU** (quá nhiều phép toán hoặc giới hạn lõi), **bộ nhớ** (working set, cấp phát, GC, paging), **lưu trữ** (IOPS, băng thông, latency), **mạng** (RTT, payload, mất gói, round trip) hoặc **tài nguyên dùng chung** (khóa, pool, hàng đợi, DB). Các nguồn nghẽn thường ảnh hưởng lẫn nhau.

Khi hệ thống chậm, hãy đi từ **hiện tượng và mục tiêu đo được**, quan sát công việc đang xử lý hay đang chờ, tìm điểm bão hòa, kiểm chứng giả thuyết bằng số liệu, thay đổi có kiểm soát rồi đo lại ở cùng tải. Đừng tìm một cấu hình “nhanh nhất” cho mọi trường hợp: **nút thắt luôn gắn với công việc, môi trường và mục tiêu cụ thể**, và một hệ thống đáng tin cậy phải kiểm soát cả độ trễ, thông lượng lẫn hành vi khi quá tải.
