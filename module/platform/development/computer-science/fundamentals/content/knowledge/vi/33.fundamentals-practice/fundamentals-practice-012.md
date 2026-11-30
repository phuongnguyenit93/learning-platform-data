# Đo hiệu năng, khoanh vùng nút thắt và xác nhận lợi ích của cách cải tiến

Một chương trình cho kết quả đúng chưa chắc đáp ứng được nhu cầu sử dụng: xử lý một tệp dữ liệu có thể mất vài phút, truy vấn có thể chậm khi dữ liệu tăng, hoặc một API có thể phản hồi tốt khi ít người dùng nhưng quá tải vào giờ cao điểm. Ngược lại, một đoạn mã nhìn có vẻ “tối ưu” chưa chắc khiến toàn bộ ứng dụng nhanh hơn. Muốn cải tiến hiệu năng có cơ sở, chúng ta cần **đo trước, tìm nguyên nhân, thay đổi có kiểm soát và đo lại**.

Trong chương **Thực hành nền tảng** của học phần **COMPUTER_SCIENCE_FUNDAMENTALS**, bài này vận dụng thuật toán, cấu trúc dữ liệu, độ phức tạp, cách chương trình thực thi trên hệ điều hành và việc trao đổi dữ liệu qua mạng/cơ sở dữ liệu để trả lời ba câu hỏi:

1. **Hiện tại chậm ở đâu, chậm bao nhiêu và với đầu vào nào?**
2. **Phép toán hoặc tài nguyên nào thực sự giới hạn hiệu năng?**
3. **Cải tiến có giữ kết quả đúng và tạo lợi ích đủ lớn trên cùng điều kiện đo không?**

Ví dụ xuyên suốt dùng **Python 3.10+** và thư viện chuẩn để so sánh hai cách lọc sự kiện theo danh sách mã người dùng cần loại. Đây là một bài toán vừa đủ nhỏ để tự chạy trên máy cá nhân, nhưng cách làm có thể mở rộng sang dịch vụ web, xử lý tệp, tác vụ nền và truy vấn cơ sở dữ liệu.

## 1. Hiệu năng là một yêu cầu có thể đo được

Không nên dùng yêu cầu mơ hồ như “chạy nhanh hơn”. Một yêu cầu cụ thể cần nói rõ **đơn vị công việc**, **đầu vào**, **điều kiện chạy** và **chỉ số đánh giá**.

Ví dụ: “Với 50.000 sự kiện và danh sách 300 mã cần lọc, hoàn tất lọc và giữ nguyên thứ tự trong thời gian phù hợp với ngân sách xử lý; kết quả phải trùng bản chuẩn.” Sau khi có số đo nền, ta mới có thể chọn ngưỡng mục tiêu khả thi.

Các chỉ số thường gặp:

| Chỉ số | Đo điều gì? | Tình huống thích hợp |
|---|---|---|
| **Độ trễ (latency)** | Thời gian hoàn thành một yêu cầu hoặc tác vụ | API tìm kiếm, mở màn hình, xử lý đơn hàng |
| **Thông lượng (throughput)** | Số công việc hoàn tất trong một đơn vị thời gian | Sự kiện/giây, yêu cầu/giây, bản ghi/giây |
| **Thời gian CPU** | CPU thực thi bao lâu | Thuật toán tính toán, mã hóa, phân tích dữ liệu |
| **Thời gian chờ I/O** | Thời gian đợi đĩa, mạng, cơ sở dữ liệu | Đọc tệp, gọi API, truy vấn DB |
| **Bộ nhớ sử dụng** | Dung lượng bộ nhớ hiện tại hoặc đỉnh | Phân tích tệp lớn, cache, tạo chỉ mục |
| **Tài nguyên khác** | Băng thông, số kết nối, dung lượng lưu trữ, năng lượng | Hệ thống phân tán và ứng dụng triển khai thực tế |

**Thông lượng và độ trễ không tương đương.** Một hệ thống có thể xử lý nhiều yêu cầu đồng thời nhưng từng người dùng vẫn chờ lâu. Khi tải tiến sát năng lực phục vụ, hàng đợi có thể tăng và độ trễ tăng rất mạnh dù số yêu cầu hoàn tất mỗi giây gần như không tăng.

### Trung bình, trung vị và phân vị

Giả sử độ trễ của 10 yêu cầu (đơn vị ms) là:

~~~text
10, 11, 12, 12, 13, 13, 14, 14, 15, 120
~~~

- **Trung bình:** 23,4 ms, chịu ảnh hưởng lớn từ yêu cầu 120 ms.
- **Trung vị (median):** 13 ms, mô tả yêu cầu điển hình.
- **p95:** phân vị 95, thường được dùng để quan sát những yêu cầu chậm. Với mẫu nhỏ chỉ 10 giá trị, cách ước lượng p95 có thể thay đổi theo quy ước tính và khá thiếu ổn định; không nên diễn giải quá mức.

Đối với một hệ thống thực, chỉ số p95 thường được báo cáo trên **nhiều yêu cầu trong một khoảng thời gian xác định** cùng loại công việc. Phải nêu rõ mẫu dữ liệu, phương pháp tính phân vị và khoảng đo. p95 của các yêu cầu HTTP cũng khác với p95 của những lần lặp một hàm cục bộ.

## 2. Bắt đầu bằng hợp đồng tính đúng và đường đo

Trước khi cải tiến, hãy ghi lại **hành vi được phép thay đổi** và **hành vi bắt buộc giữ nguyên**.

Trong bài thực hành, đầu vào gồm:

- `events`: dãy mã người dùng phát sinh sự kiện, có thể lặp lại và phải giữ thứ tự gốc.
- `blocked`: dãy mã cần loại; mã có thể trùng nhau trong danh sách này.
- Đầu ra: dãy sự kiện có mã **không nằm trong** `blocked`, giữ nguyên thứ tự và số lần xuất hiện của từng sự kiện được giữ.

Ví dụ:

~~~text
events  = ["U1", "U2", "U1", "U3", "U4"]
blocked = ["U2", "U4", "U2"]
output  = ["U1", "U1", "U3"]
~~~

Ở đây `blocked` là **tập điều kiện loại trừ**, không phải danh sách số lượng lượt được phép xóa. Vì vậy chuyển danh sách blocked thành một tập hợp (`set`) sẽ **không làm thay đổi kết quả nghiệp vụ**, dù loại bỏ các mã trùng trong danh sách blocked. Ngược lại, nếu bài toán quy định mỗi mục trong blocked chỉ được xóa một lượt tương ứng, chuyển thẳng sang set sẽ **sai hợp đồng**.

Các điều kiện phải được kiểm tra:

| Đầu vào | Kết quả mong đợi |
|---|---|
| `events = []` | Trả về `[]` dù blocked chứa gì |
| `blocked = []` | Trả về bản sao dãy events theo đúng thứ tự |
| Không sự kiện nào bị chặn | Kết quả bằng events |
| Tất cả sự kiện bị chặn | Kết quả rỗng |
| Events có mã lặp | Giữ đủ số lần lặp của mã không bị chặn |
| Blocked có mã lặp | Không làm thay đổi ý nghĩa phép kiểm tra thuộc tập |
| ID là chuỗi có phân biệt hoa/thường | Giữ quy tắc so sánh chuỗi của Python nếu hợp đồng chưa quy định chuẩn hóa |

Việc xác định kết quả đúng **trước khi đo** giúp tránh trường hợp “tối ưu” bằng cách bỏ bớt công việc nhưng trả về dữ liệu không còn chính xác.

## 3. Hai bản cài đặt cùng một bài toán

### 3.1. Bản chuẩn: tìm tuyến tính trong danh sách

~~~python
def filter_linear(events: list[str],
                  blocked: list[str]) -> list[str]:
    return [user_id for user_id in events
            if user_id not in blocked]
~~~

Với mỗi mã trong `events`, phép `in` phải tìm qua danh sách `blocked` cho đến khi thấy mã hoặc đến cuối. Gọi `n` là số sự kiện và `m` là số phần tử blocked:

- Một lần kiểm tra thuộc danh sách mất **O(m)** trong trường hợp xấu nhất.
- Lọc n sự kiện mất **O(n × m)** trong trường hợp xấu nhất.
- Bộ nhớ dành cho **danh sách kết quả** là O(k), với k là số sự kiện được giữ (k ≤ n).

Nếu blocked ngắn, tìm tuyến tính có thể rất nhanh vì không cần tạo thêm chỉ mục. Nhưng khi cả n và m lớn, việc quét lại blocked cho mỗi sự kiện có thể trở thành nút thắt.

### 3.2. Bản cải tiến: tạo tập hợp để tra cứu

~~~python
def filter_indexed(events: list[str],
                   blocked: list[str]) -> list[str]:
    blocked_set = set(blocked)
    return [user_id for user_id in events
            if user_id not in blocked_set]
~~~

`set` trong Python dùng bảng băm để hỗ trợ kiểm tra thuộc tập có chi phí **O(1) trung bình**. Xây dựng set từ m phần tử có chi phí **O(m) trung bình**; duyệt n sự kiện có chi phí **O(n) trung bình**. Tổng chi phí dự kiến là **O(n + m) trung bình**, đổi lại cần thêm **O(m) bộ nhớ** cho tập hợp.

Cần đọc đúng các giới hạn của nhận định này:

- O(1) là **chi phí trung bình**, phụ thuộc triển khai bảng băm, phân bố giá trị băm và khả năng băm của khóa; không phải bảo đảm thời gian cố định tuyệt đối cho mọi đầu vào.
- Mã người dùng đang là **chuỗi**, là kiểu có thể băm. Không thể đưa trực tiếp các đối tượng không băm được như `list` lồng nhau vào một set.
- Bản cải tiến tạo set **mỗi lần gọi**. Chi phí tạo set phải được tính vào phép đo nếu ứng dụng cũng thực hiện công việc đó mỗi lần.
- Dãy đầu ra vẫn được sinh ra bằng cách **duyệt events theo thứ tự ban đầu**; không chuyển events thành set, vì làm vậy sẽ đánh mất thứ tự và các sự kiện lặp.

### 3.3. Chứng minh hai bản giữ hành vi như nhau

Lập luận có thể thực hiện độc lập với các phép đo:

1. Tại mỗi vị trí i, hai phiên bản xem cùng mã `events[i]`.
2. Điều kiện “mã thuộc blocked” có cùng giá trị chân lý với “mã thuộc set(blocked)”, vì set giữ đúng các phần tử phân biệt của blocked.
3. Vì vậy cả hai cùng giữ hoặc loại sự kiện tại vị trí i.
4. Cả hai duyệt các vị trí i theo thứ tự tăng dần, nên danh sách kết quả giống nhau, kể cả các sự kiện lặp.

Để kiểm tra bằng mã, dùng một tập ca nhỏ **có đáp án rõ ràng**:

~~~python
cases = [
    ([], [], []),
    ([], ["U2"], []),
    (["U1", "U2"], [], ["U1", "U2"]),
    (["U1", "U2", "U1"], ["U2"], ["U1", "U1"]),
    (["U2", "U2"], ["U2", "U2"], []),
    (["U1", "U2", "U3"], ["U4"], ["U1", "U2", "U3"]),
]

for events, blocked, expected in cases:
    assert filter_linear(events, blocked) == expected
    assert filter_indexed(events, blocked) == expected
~~~

Đây là **kiểm tra chức năng**. Thời gian thực thi chưa được xác định và không thể suy ra chỉ từ việc các khẳng định thành công.

## 4. Dựng dữ liệu đo có thể tái lập

Một phép đo công bằng phải dùng **cùng dữ liệu** và **cùng yêu cầu đầu ra** cho cả hai phiên bản. Ta tạo dữ liệu bằng bộ sinh số giả ngẫu nhiên có seed cố định. Việc tạo dữ liệu cần nằm **ngoài khoảng thời gian đo**.

~~~python
import random


def make_dataset(n_events: int = 30_000,
                 n_users: int = 5_000,
                 stride: int = 17) -> tuple[list[str], list[str]]:
    rng = random.Random(2026)
    user_ids = [f"U{i:05d}" for i in range(n_users)]
    events = [
        user_ids[rng.randrange(n_users)]
        for _ in range(n_events)
    ]
    blocked = user_ids[::stride]
    return events, blocked


events, blocked = make_dataset()

reference = filter_linear(events, blocked)
assert filter_indexed(events, blocked) == reference
~~~

Với các tham số mặc định, mẫu có 30.000 sự kiện, 5.000 ID có thể xuất hiện và gần 300 ID bị chặn. Đây là dữ liệu **giả lập**, không đại diện mặc định cho mọi hệ thống. Nên thử thêm những cấu hình khác:

| Cấu hình | Mục đích |
|---|---|
| n = 0, m = 0 | Đầu vào rỗng; phát hiện chi phí tạo set không cần thiết |
| n rất nhỏ, m nhỏ | Kiểm tra chi phí cố định của bước dựng set |
| n lớn, m = 0 | Không có phần tử chặn; bản list có thể có lợi |
| n lớn, m lớn | Kiểm tra lợi ích giảm số lần so sánh |
| Nhiều sự kiện trùng | Kiểm tra tính đúng và mô hình dữ liệu lệch |
| Hầu hết sự kiện bị chặn | Thay đổi số phần tử kết quả và chi phí cấp phát |
| Hầu như không sự kiện nào bị chặn | Kiểm tra tình huống tìm kiếm không thành công, thường phải quét hết list |

Thực hành tốt là tạo **nhiều nhóm dữ liệu có hình dạng khác nhau**, bởi phân bố dữ liệu (ví dụ nhiều mã xuất hiện sớm hay muộn trong blocked) ảnh hưởng trực tiếp đến bản tìm tuyến tính. Không nên chỉ chọn một bộ dữ liệu khiến cách mới thắng rõ nhất.

## 5. Đo thời gian có kiểm soát

### 5.1. Chọn đồng hồ thích hợp

Trong Python, `time.perf_counter_ns()` đo **thời gian trôi qua thực tế** bằng đồng hồ độ phân giải cao, phù hợp để đo khoảng thời gian ngắn. Số đo có thể bao gồm cả thời gian tác vụ bị hệ điều hành ngắt hoặc chờ tài nguyên. `time.process_time_ns()` đo thời gian CPU của tiến trình, bỏ qua thời gian ngủ; sự chênh lệch giữa hai loại số đo có thể gợi ý phần thời gian không trực tiếp dùng CPU, nhưng chưa đủ để xác định nguyên nhân.

Không dùng thời gian lịch (giờ/phút/giây hiện tại) làm đồng hồ đo benchmark vi mô; nó có thể bị điều chỉnh đồng bộ giờ. Cũng không nên đo duy nhất một lần rồi kết luận.

### 5.2. Mã đo thời gian cho hai bản

Mã dưới đây dùng các hàm đã định nghĩa ở mục trước. Nó có bước chạy làm nóng nhẹ, **đổi thứ tự đo giữa hai phiên bản** để giảm thiên lệch, và báo trung vị/min/max. Kết quả là thời gian **tính bằng mili giây**; mã không in từng sự kiện ra màn hình trong khoảng đo.

~~~python
import statistics
import time


def benchmark_pair(events: list[str],
                   blocked: list[str],
                   rounds: int = 11) -> dict[str, list[float]]:
    methods = [
        ("linear", filter_linear),
        ("indexed", filter_indexed),
    ]
    samples = {"linear": [], "indexed": []}

    # Chay lam nong de giam mot so chi phi thiet lap ban dau.
    for _, method in methods:
        method(events, blocked)
        method(events, blocked)

    for round_index in range(rounds):
        order = methods if round_index % 2 == 0 else methods[::-1]
        for name, method in order:
            start_ns = time.perf_counter_ns()
            result = method(events, blocked)
            elapsed_ns = time.perf_counter_ns() - start_ns

            # Dung ket qua: tranh do nham mot ham khac hop dong.
            samples[name].append(elapsed_ns / 1_000_000)

    return samples


samples = benchmark_pair(events, blocked)

for name, values in samples.items():
    print(
        name,
        "median_ms =", round(statistics.median(values), 3),
        "min_ms =", round(min(values), 3),
        "max_ms =", round(max(values), 3),
    )

linear_median = statistics.median(samples["linear"])
indexed_median = statistics.median(samples["indexed"])

if indexed_median > 0:
    print("speedup =", round(linear_median / indexed_median, 2))
~~~

**Đọc kết quả đúng cách:**

- **Median** phản ánh lần chạy điển hình trong tập phép đo này; **min/max** gợi ý độ dao động. Với 11 lần đo, chưa nên gọi đây là đánh giá thống kê đầy đủ của hệ thống trong mọi điều kiện.
- **Speedup = thời gian cũ / thời gian mới**. Nếu bằng 2,0 thì trên phép đo được nêu, bản mới hoàn tất nhanh gấp 2 lần; nếu nhỏ hơn 1, bản mới chậm hơn.
- **Tỷ lệ giảm thời gian = (thời gian cũ − thời gian mới) / thời gian cũ × 100%**. Một bản nhanh gấp 2 tương đương thời gian giảm 50%, không phải giảm 100%.
- Phép đo này **đã bao gồm tạo set** trong `filter_indexed`. Nếu set được duy trì và dùng lại qua nhiều lượt gọi trong ứng dụng thật, cần đo riêng trường hợp tái sử dụng chỉ mục theo đúng vòng đời dữ liệu.
- Chạy riêng mỗi phiên bản trong một môi trường càng ổn định càng tốt: tránh tác vụ nền lớn, ghi rõ phiên bản Python, hệ điều hành, CPU, kích thước dữ liệu và điều kiện tải.

Trong môi trường tương tác, bộ thu gom rác (garbage collector), bộ lập lịch và mức xung CPU có thể gây dao động. Không nên tùy tiện tắt GC chỉ để lấy con số đẹp rồi áp dụng kết luận đó cho dịch vụ thực tế vẫn chạy với GC mặc định.

### 5.3. Cần đo khâu chuẩn bị và vận hành riêng khi nào?

Nếu hệ thống nhận một danh sách blocked **mới trong mỗi yêu cầu**, tổng thời gian phải gồm cả dựng set:

~~~text
Chi phi moi yeu cau = tao set(blocked) + loc events
~~~

Nếu danh sách blocked được cập nhật hiếm và dùng để lọc **hàng nghìn lô sự kiện**, có thể xây dựng set một lần và dùng lại:

~~~python
blocked_set = set(blocked)  # thuc hien khi du lieu blocked thay doi


def filter_with_reused_index(
    events: list[str],
    blocked_set: set[str],
) -> list[str]:
    return [user_id for user_id in events
            if user_id not in blocked_set]
~~~

Khi đánh giá cách tái sử dụng, **không được bỏ qua** chi phí đồng bộ khi danh sách chặn thay đổi. Nếu set đã cũ, hiệu năng tăng nhưng kết quả có thể sai. Vì vậy cần xác định rõ thời điểm tải lại và tính nhất quán của dữ liệu.

## 6. Dùng profiling để khoanh vùng nút thắt

**Benchmark** trả lời “chương trình hoặc thao tác mất bao lâu?”. **Profiling** giúp trả lời “thời gian được phân bổ ở những hàm nào?”. Không phải lúc nào hàm bị gọi nhiều nhất cũng là hàm tốn nhiều thời gian nhất.

Trong Python, `cProfile` cho phép ghi số lần gọi và thời gian tích lũy ở cấp hàm:

~~~python
import cProfile
import pstats

profiler = cProfile.Profile()
profiler.enable()

for _ in range(10):
    filter_linear(events, blocked)

profiler.disable()
pstats.Stats(profiler).sort_stats("cumtime").print_stats(15)
~~~

Khi đọc báo cáo, chú ý:

- **ncalls:** số lần gọi hàm.
- **tottime:** thời gian riêng trong hàm, chưa cộng thời gian của các lời gọi con theo cách tính của profiler.
- **cumtime:** thời gian tích lũy trong hàm và các lời gọi con, hữu ích để nhìn luồng xử lý tốn thời gian.
- Đoạn mã comprehension hoặc một phép toán được thực thi chủ yếu bên trong mã native có thể không tách ra thành chi phí từng phép so sánh trong báo cáo. **Một dòng số liệu profiling chưa tự chứng minh nguyên nhân**, cần đối chiếu với thuật toán và thử một thay đổi cụ thể.

**Không đồng nhất profiling với benchmark:** công cụ profiling cũng tạo thêm chi phí quan sát, nên không dùng số thời gian chạy **dưới profiler** làm thời gian sản xuất chuẩn để báo cáo speedup. Hãy xác định điểm nóng bằng profiling, rồi đo lại thời gian thực thi bình thường.

### Phân biệt nút thắt CPU, bộ nhớ, I/O và tài nguyên bên ngoài

| Dấu hiệu | Giả thuyết cần kiểm tra | Cách xác minh bổ sung |
|---|---|---|
| CPU bận nhiều, thời gian tăng theo n × m | Thuật toán lặp/tìm kiếm không phù hợp | Profiling CPU, phân tích Big-O, thay thử chỉ mục |
| Nhiều lần cấp phát, bộ nhớ đỉnh cao | Tạo bản sao dữ liệu hoặc cấu trúc phụ lớn | Theo dõi cấp phát, bộ nhớ đỉnh, xử lý theo lô |
| CPU ít hoạt động nhưng độ trễ dài | Đợi tệp, mạng, DB hoặc khóa | Đo thời gian từng I/O, log truy vấn, dấu vết phân tán |
| Truy vấn tăng theo số bản ghi trả về | Có thể xuất hiện mẫu truy vấn N+1 | Đếm truy vấn, xem kế hoạch thực thi DB |
| Chậm chỉ khi nhiều người dùng | Có thể có hàng đợi, tranh chấp khóa, giới hạn kết nối | Kiểm thử tải, đo độ trễ phân vị và thông lượng |
| Nhanh khi dữ liệu nhỏ, chậm đột ngột khi lớn | Bộ nhớ đệm, paging, thuật toán hoặc ngưỡng tài nguyên | Đo nhiều kích thước, kiểm tra bộ nhớ và tài nguyên hệ điều hành |

Một phép đo **đầu đến cuối** thường quan trọng hơn đo một hàm: nếu phần lớn thời gian dùng để chờ cơ sở dữ liệu, tối ưu vòng lặp Python có thể không cải thiện đáng kể độ trễ người dùng.

## 7. Đo bộ nhớ và chi phí đổi tài nguyên

Cải tiến bằng set thường nhanh hơn ở bài toán nhiều phép tra cứu, nhưng phải lưu **bảng băm bổ sung**. Kết quả được trả về cũng cần bộ nhớ, và không thể dùng Big-O thời gian để suy ra bộ nhớ tuyệt đối.

Python có `tracemalloc` để theo dõi nhiều loại cấp phát bộ nhớ do Python quản lý:

~~~python
import tracemalloc


def measure_peak_traced_bytes(method, events, blocked):
    tracemalloc.start()
    tracemalloc.reset_peak()

    result = method(events, blocked)
    _, peak_bytes = tracemalloc.get_traced_memory()

    tracemalloc.stop()
    return peak_bytes, result


for name, method in [
    ("linear", filter_linear),
    ("indexed", filter_indexed),
]:
    peak, output = measure_peak_traced_bytes(
        method, events, blocked
    )
    print(name, "peak_traced_bytes =", peak,
          "output_len =", len(output))
~~~

Đây là **bộ nhớ cấp phát được công cụ theo dõi trong khoảng đo**, không phải tổng **RSS** của tiến trình và cũng không bao quát mọi bộ nhớ do thư viện native hoặc hệ điều hành quản lý. Muốn so sánh RSS, có thể cần công cụ đo tiến trình khác ở môi trường chạy thực tế.

Khi đo, phải chạy trên cùng bộ dữ liệu và giữ đầu ra đủ lâu để kiểm tra đúng. Không nên vừa bật profiler hoặc tracemalloc vừa đưa số liệu thời gian đó vào bảng benchmark thông thường: việc theo dõi cấp phát có thể làm biến dạng tốc độ.

Đánh đổi điển hình:

| Phương án | Thời gian dự kiến | Bộ nhớ phụ cho tra cứu |
|---|---|---|
| Kiểm tra `id in blocked_list` | O(n × m) xấu nhất | Không cần chỉ mục riêng |
| Tạo set rồi kiểm tra | O(n + m) trung bình | O(m) |
| Tạo set và tái sử dụng qua nhiều lô | Một lần dựng O(m), mỗi lô O(n) trung bình | O(m) tồn tại giữa các lô |

Nếu bộ nhớ rất hạn chế và mỗi danh sách chỉ có vài phần tử, bản đơn giản có thể vẫn phù hợp. Quyết định dựa trên **khối lượng thao tác thực tế**, không dựa vào một dòng Big-O đơn lẻ.

## 8. Từ cải tiến cục bộ đến lợi ích toàn hệ thống

Một tối ưu chỉ có thể giúp phần thời gian mà nó tác động đến. **Định luật Amdahl** minh họa giới hạn này.

Giả sử một yêu cầu mất **200 ms**, gồm:

- 120 ms xử lý thuật toán lọc, chiếm **60%**.
- 80 ms còn lại cho đọc dữ liệu, truyền tải và công việc khác, chiếm **40%**.

Nếu ta khiến bước lọc **nhanh gấp ba** mà các phần khác không đổi:

~~~text
Thoi gian cu  = 120 + 80 = 200 ms
Thoi gian moi = 120 / 3 + 80 = 120 ms
Speedup       = 200 / 120 = 1,67 lan
Giam thoi gian = (200 - 120) / 200 = 40%
~~~

Công thức tổng quát khi một tỷ lệ `p` thời gian gốc nhanh lên `s` lần:

\[
S_{\text{toàn hệ thống}} = \frac{1}{(1-p) + p/s}.
\]

Ở đây `p = 0,6` và `s = 3`, nên `S = 1 / (0,4 + 0,6/3) ≈ 1,67`.

Đây là **mô hình giả định**, không phải số đo thực tế của chương trình mẫu. Nếu việc tạo set tăng bộ nhớ, thay đổi hoạt động GC hoặc làm phát sinh I/O thì các thành phần “không đổi” trong mô hình có thể không còn cố định.

**Hệ quả thực hành:** ưu tiên khâu vừa **chiếm nhiều thời gian** vừa **có cơ hội cải tiến**. Giảm một hàm từ 2 ms xuống 1 ms ít có ý nghĩa nếu truy vấn DB vẫn mất 800 ms.

## 9. Xác nhận lợi ích bằng phép so sánh trước/sau

Một báo cáo cải tiến chỉ đáng tin khi giải thích được sự khác biệt từ **cùng điều kiện đánh giá**. Hãy xác định số đo nền và quy trình đo, thực hiện đúng một thay đổi chính rồi đo lại.

Bảng sau chỉ là **ví dụ giả định minh họa cách tính**, không phải đầu ra của đoạn mã trong bài:

| Chỉ số giả định | Trước | Sau | Diễn giải |
|---|---:|---:|---|
| Trung vị xử lý một lô | 240 ms | 60 ms | Nhanh gấp 4 lần; thời gian giảm 75% |
| Bộ nhớ đỉnh được theo dõi | 1,2 MiB | 1,8 MiB | Tăng 0,6 MiB, tương đương 50% |
| Số sự kiện giữ lại | 28.000 | 28.000 | Kết quả khớp trên dữ liệu đo |
| Thời gian tổng yêu cầu | 310 ms | 130 ms | Nhanh khoảng 2,38 lần nếu các khâu khác không đổi |

Dù phép lọc nhanh gấp bốn, **tổng yêu cầu** không nhất thiết nhanh gấp bốn. Bảng đo chỉ có giá trị nếu 240 và 60 ms đều đo cùng đơn vị công việc, cùng quy tắc đầu ra và hoàn cảnh tải được mô tả.

### Mẫu biên bản kết quả nên có

~~~text
Muc tieu:
  Giam thoi gian loc su kien, giu nguyen thu tu va ket qua.

Moi truong:
  Python: [phien ban], CPU: [mau], OS: [phien ban]
  Tai nen: [muc tai], so lan do: [N]

Du lieu:
  n_events: [n], n_blocked: [m]
  Phan bo ma: [mo ta], seed: [neu sinh gia lap]

Thu tuc:
  Kiem tra ket qua truoc/sau bang nhau.
  Sinh du lieu ngoai khoang do.
  Lam nong; do luan phien; ghi moi lan.
  Do thoi gian khong bat profiler.
  Do bo nho o dot rieng.

Ket qua:
  Median truoc: [... ms]
  Median sau: [... ms]
  Speedup: [...]
  Bo nho truoc/sau: [...]
  Do dao dong va bat thuong: [...]

Ket luan:
  Co/khong dat muc tieu tren khoi luong da do.
  Gioi han: [cac kich thuoc/tai chua thu].
~~~

Nếu mức cải thiện chỉ vài phần trăm trong khi số đo dao động vài phần trăm hoặc nhiều hơn, bằng chứng còn yếu. Cần đo thêm trên môi trường ổn định, tăng số mẫu hoặc nâng độ dài tác vụ để giảm ảnh hưởng của sai số đo. Nếu hiệu năng liên quan đến yêu cầu người dùng, cần thử cả **độ trễ khi có tải đồng thời**, thay vì chỉ đo một hàm tuần tự trên máy cá nhân.

### Khi cải tiến có nguy cơ tạo hồi quy

Không được đo hiệu năng rồi bỏ qua những thay đổi khác:

- **Tính đúng:** thứ tự, phần tử lặp, dữ liệu rỗng, giá trị không hợp lệ.
- **Bộ nhớ:** bản nhanh hơn có thể làm tiến trình cạn bộ nhớ khi m rất lớn.
- **Tính nhất quán:** chỉ mục tái sử dụng có thể không cập nhật khi danh sách chặn thay đổi.
- **Độ bền khi tải:** tăng thông lượng một tác vụ có thể chuyển nút thắt sang DB hoặc hàng đợi khác.
- **Khả năng vận hành:** mã phức tạp hơn, khó theo dõi hoặc khó duy trì có thể không đáng cho lợi ích nhỏ.

## 10. Phân tích nguyên nhân ở ứng dụng thực tế

### 10.1. Nút thắt thuật toán

Dấu hiệu: cùng máy và dữ liệu tương tự, khi n hoặc m tăng, thời gian tăng nhanh hơn mong đợi. Cách xử lý: đếm số phép toán, xem có vòng lặp lồng nhau hay phép tìm tuyến tính lặp lại không, dùng profiling để định vị hàm và thử thay cấu trúc dữ liệu.

Trong ví dụ này, việc đổi từ danh sách sang set **giảm số phép so sánh dự kiến**. Sự thay đổi có lý do phân tích về độ phức tạp, nhưng hiệu quả thực tế vẫn phải đo.

### 10.2. Nút thắt cơ sở dữ liệu

Dấu hiệu: API gọi một truy vấn để lấy danh sách 100 đơn hàng, rồi gọi thêm một truy vấn riêng cho từng đơn hàng để lấy tên khách hàng. Tổng cộng có thể thành **101 truy vấn**, dù đoạn mã trong ứng dụng không nặng.

Các hướng kiểm tra: ghi thời gian và số truy vấn, dùng công cụ **EXPLAIN/EXPLAIN ANALYZE** phù hợp hệ quản trị, xem chỉ mục và số dòng được đọc, thử gom truy vấn hoặc tải trước dữ liệu liên quan. **Chỉ thêm chỉ mục** không bảo đảm nhanh hơn trong mọi trường hợp; chỉ mục cũng làm tăng chi phí ghi và bộ nhớ/lưu trữ.

### 10.3. Nút thắt mạng và I/O

Dấu hiệu: thời gian CPU thấp nhưng yêu cầu chậm; hồ sơ dấu vết có khoảng đợi dài ở một API hoặc đọc tệp. Cách xử lý: đo riêng độ trễ kết nối, truy vấn, đọc dữ liệu, giải mã, tính toán; phân biệt lượng dữ liệu truyền và số lượt gọi (round trips). Nếu mỗi yêu cầu gọi 20 API tuần tự, giảm số lượt gọi hoặc gom dữ liệu có thể quan trọng hơn tối ưu hàm xử lý kết quả.

### 10.4. Nút thắt do tải đồng thời

Dấu hiệu: một yêu cầu riêng lẻ nhanh, nhưng khi tăng số người dùng đồng thời thì p95 tăng cao. Kiểm tra hàng đợi, khóa tranh chấp, giới hạn kết nối DB, bộ nhớ và hoạt động GC. Khi thử tải phải xác định **mô hình đến của yêu cầu, số kết nối, thời gian chạy và tải giữ ổn định**. Đơn giản tăng đồng thời lên một con số lớn mà không kiểm tra thông lượng thực có thể tạo kết luận sai.

### 10.5. Cải tiến có thể dịch chuyển nút thắt

Sau khi giảm thời gian lọc từ 120 ms xuống 40 ms, một truy vấn DB 80 ms có thể trở thành bước chiếm thời gian lớn nhất. Điều này là bình thường: điểm nghẽn **không cố định** trong suốt quá trình tối ưu. Cần đo lại toàn bộ đường xử lý sau mỗi thay đổi quan trọng.

## 11. Những sai lầm thường gặp

| Sai lầm | Tại sao kết luận sai | Cách khắc phục |
|---|---|---|
| Chỉ nhìn mã và đoán điểm nghẽn | Hàm trông phức tạp có thể chiếm rất ít thời gian | Lấy số đo nền và profiling trước |
| So hai phiên bản trên dữ liệu khác nhau | Đầu vào có thể có độ khó khác nhau | Dùng cùng dữ liệu và xác minh kết quả |
| Tính cả sinh dữ liệu vào một bản nhưng không vào bản kia | Hai phép đo có phạm vi khác nhau | Xác định rõ ranh giới đo |
| Chỉ đo thời gian tra cứu của set, bỏ thời gian tạo set | Đánh giá quá cao lợi ích nếu mỗi yêu cầu đều dựng set | Tính chi phí chuẩn bị theo vòng đời thật |
| Đo đúng một lần | Nhiễu hệ điều hành/GC/cache tạo kết quả bất thường | Đo lặp, xem phân bố và ghi môi trường |
| Dùng số dưới profiler làm số benchmark | Công cụ đo có chi phí riêng | Profiling để tìm điểm nóng, benchmark riêng |
| Chỉ báo cáo hàm nhanh hơn | Người dùng nhận toàn bộ độ trễ hệ thống | Đo đầu đến cuối và dưới tải phù hợp |
| Lấy trung bình che mất các yêu cầu chậm | Một số ít yêu cầu rất chậm có thể bị bỏ qua | Theo dõi trung vị, các phân vị và trường hợp xấu |
| Đổi thuật toán nhưng không kiểm tra lại đầu ra | Kết quả có thể bị mất thứ tự, mất phần tử lặp hoặc bỏ trường hợp biên | Giữ kiểm thử chức năng độc lập |
| Xem độ phức tạp trung bình như bảo đảm tuyệt đối | Phân bố dữ liệu và bộ nhớ có thể thay đổi đáng kể | Phân tích giả định và đo trên nhiều cấu hình |

## 12. Bài tập tự luyện

### Bài 1 — Đọc số liệu cải tiến

Một hàm chạy 400 ms trước cải tiến và 250 ms sau cải tiến, cùng đầu vào. Tính:

1. Hệ số tăng tốc (speedup).
2. Phần trăm giảm thời gian.
3. Với ngân sách 200 ms, bản mới đã đạt mục tiêu chưa?

### Bài 2 — Amdahl và ưu tiên cải tiến

Một dịch vụ mất 500 ms, trong đó 300 ms dùng để chờ DB và 200 ms xử lý tại ứng dụng. Nếu tối ưu xử lý ứng dụng nhanh **gấp bốn**, tổng thời gian dự kiến là bao nhiêu khi phần DB không đổi? Hệ số tăng tốc toàn dịch vụ là bao nhiêu? Nên đo tiếp khâu nào?

### Bài 3 — Xác minh tính đúng sau khi đổi cấu trúc

Với dữ liệu:

~~~python
events = ["A", "B", "A", "C", "B", "D"]
blocked = ["B", "B", "E"]
~~~

Hãy viết đầu ra đúng. Giải thích vì sao chuyển **blocked** thành set không làm mất thông tin cần thiết, nhưng chuyển **events** thành set có thể làm sai yêu cầu.

### Bài 4 — Chọn đơn vị đo

Một API có trung vị 35 ms khi chạy đơn lẻ, nhưng p95 là 900 ms khi 300 người dùng cùng truy cập. Đề xuất **ít nhất ba phép đo hoặc số liệu** để phân biệt nút thắt ứng dụng, DB và chờ hàng đợi. Tại sao benchmark một hàm cục bộ trên máy phát triển không đủ?

### Bài 5 — Tìm lỗi trong benchmark

Một người viết:

~~~python
start = time.perf_counter()
events = generate_events()
result = filter_indexed(events, blocked)
print(result)
elapsed = time.perf_counter() - start
~~~

Rồi so sánh với thời gian của `filter_linear` đã được đo trên một danh sách events chuẩn bị sẵn, không in kết quả. Hãy chỉ ra ít nhất **ba yếu tố** khiến phép so sánh không công bằng và đề xuất cách sửa.

### Bài 6 — Bộ nhớ, thời gian và tính nhất quán

Danh sách blocked có hàng triệu ID, thay đổi liên tục và nhiều luồng công việc cùng lọc sự kiện. Hãy nêu ít nhất ba điều phải đánh giá trước khi dùng một set dùng chung. Nếu bộ nhớ không đủ để giữ toàn bộ set, quyết định tiếp theo nên dựa trên những số liệu nào?

## 13. Gợi ý đáp án và cách lập luận

**Bài 1.** Speedup = 400 / 250 = **1,6 lần**. Tỷ lệ giảm = (400 − 250) / 400 = **37,5%**. Bản mới 250 ms vẫn **chưa đạt** ngân sách 200 ms. Nhanh hơn bản cũ và đạt yêu cầu là hai kết luận khác nhau.

**Bài 2.** Thời gian xử lý ứng dụng mới = 200 / 4 = 50 ms. Tổng mới = 300 + 50 = **350 ms**. Speedup = 500 / 350 ≈ **1,43 lần**. Cần tiếp tục đo chi phí DB vì hiện nó chiếm 300/350 ≈ 85,7% tổng thời gian theo mô hình. Những con số này giả định các thành phần độc lập và không bị ảnh hưởng qua lại.

**Bài 3.** Kết quả là **`["A", "A", "C", "D"]`**. Blocked là điều kiện loại trừ theo tư cách thành viên nên mã B xuất hiện hai lần trong blocked không thay đổi quyết định loại B. Nếu chuyển events thành set, ta sẽ mất một lần A và không bảo đảm giữ thứ tự đầu vào.

**Bài 4.** Có thể lấy: (i) thời gian đầu đến cuối từng yêu cầu theo các phân vị, (ii) thời gian/số truy vấn DB, (iii) thời gian chờ lấy kết nối hoặc chờ khóa, (iv) thông lượng và độ dài hàng đợi, (v) CPU và bộ nhớ theo thời gian. Benchmark hàm đơn lẻ không mô phỏng tải đồng thời, chờ I/O và tranh chấp tài nguyên nên không giải thích được p95 900 ms.

**Bài 5.** Bản indexed bị cộng thêm thời gian **sinh dữ liệu**; bản indexed còn đo **in toàn bộ kết quả ra màn hình**; hai bản có thể sử dụng **dữ liệu khác nhau**; và chỉ một lần đo không phản ánh biến động. Khắc phục: sinh dữ liệu trước, xác minh hai kết quả bằng nhau, chỉ đo lời gọi lọc, không in trong khoảng đo, làm nóng và đo lặp theo cùng môi trường.

**Bài 6.** Cần đánh giá: (i) chi phí bộ nhớ set, (ii) tốc độ cập nhật và cơ chế nhất quán khi blocked thay đổi, (iii) tác động tranh chấp/đồng bộ nếu chia sẻ giữa luồng hoặc tiến trình, (iv) tổng thời gian tạo chỉ mục và tái sử dụng. Nếu bộ nhớ không đủ, phải đo **kích thước dữ liệu, tần suất tra cứu, tần suất cập nhật, độ trễ cho phép và giới hạn RAM** rồi xem xét phân lô, chỉ mục lưu trữ ngoài RAM hoặc giải pháp có đánh đổi rõ ràng. Không tự động chọn một cấu trúc có thể trả kết quả sai khi cập nhật.

## 14. Checklist cho một vòng tối ưu có bằng chứng

| Câu hỏi | Điều cần hoàn thành |
|---|---|
| Đã có yêu cầu hiệu năng chưa? | Nêu độ trễ, thông lượng hoặc tài nguyên mục tiêu trên đơn vị công việc cụ thể |
| Đầu ra đúng được định nghĩa rõ chưa? | Có hợp đồng, trường hợp biên và kiểm tra trước/sau |
| Đã xác định đường đo chưa? | Phân biệt thời gian hàm, thời gian chuẩn bị, thời gian đầu đến cuối |
| Đã ghi quy mô và hình dạng dữ liệu chưa? | n, m, phân bố dữ liệu, tỷ lệ trùng và tỷ lệ khớp |
| Đã có số đo nền đáng tin chưa? | Đo lặp, cùng môi trường, thời điểm/tải được ghi nhận |
| Đã định vị nút thắt chưa? | Profiling, đo I/O hoặc truy vấn, phân tích độ phức tạp |
| Giải pháp dựa vào giả định nào? | Chi phí tạo chỉ mục, khả năng băm, tính nhất quán, giới hạn bộ nhớ |
| Đã đo cả trước và sau đúng cách chưa? | Cùng dữ liệu, cùng chỉ số, không in hoặc sinh dữ liệu lệch phạm vi |
| Đã đánh giá lợi ích thực chưa? | Speedup, phần trăm giảm, độ dao động, bộ nhớ và tác động đầu đến cuối |
| Đã kiểm tra hồi quy và giới hạn chưa? | Ca biên, dữ liệu lớn/nhỏ, bộ nhớ, tải đồng thời, kết quả đúng |

**Nguyên tắc nên nhớ:** một cải tiến hiệu năng chỉ được xem là có cơ sở khi **kết quả vẫn đúng**, **vị trí nút thắt được xác định bằng chứng cứ**, và **lợi ích đo được trên một khối lượng công việc có ý nghĩa**. Hãy coi Big-O là công cụ tạo giả thuyết, profiling là công cụ tìm điểm nóng và benchmark là công cụ kiểm chứng giả thuyết ấy trong điều kiện cụ thể.
