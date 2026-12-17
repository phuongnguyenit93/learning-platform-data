# Profiling CPU, bộ nhớ và điểm nghẽn I/O

> **Trọng tâm bài học:** Dùng bằng chứng từ số lần gọi, cấp phát bộ nhớ và ranh giới I/O để giải thích chi phí của một tác vụ Python nhỏ. **Nguyên tắc cốt lõi:** Giữ nguyên đầu vào và kết quả đúng, chỉ đổi một yếu tố rồi kiểm chứng trong cùng phạm vi; không đồng nhất số liệu profiler với tốc độ toàn ứng dụng hay đặc tính của thiết bị.

## Mục tiêu học tập

- Phân biệt wall time, CPU time, bộ nhớ hiện tại và bộ nhớ đỉnh trong một báo cáo có phạm vi xác định.
- Đọc `ncalls`, `tottime`, `cumtime` và quan hệ cha-con để nhận diện công việc phân tích dữ liệu bị lặp.
- Giải thích chênh lệch snapshot và peak mà không nhầm cấp phát tạm thời với dữ liệu bị giữ hay tổng RAM.
- Tính số lời gọi đọc, kể cả EOF, và phân biệt lời gọi I/O Python với thao tác đọc vật lý.
- Lập kết luận có giới hạn từ dữ liệu giả định, bảo toàn kết quả đúng và nêu rõ đánh đổi CPU, bộ nhớ, I/O.

## 1. Bắt đầu bằng câu hỏi cần trả lời

Trong chương **Hiệu năng ứng dụng** của mô-đun **PYTHON_APPLICATION_DEVELOPMENT**, profiling giúp giải thích ứng dụng Python đang dành tài nguyên cho việc gì. Kỹ năng này áp dụng cho một lệnh CLI xử lý dữ liệu, một tác vụ nền, hay phần xử lý bên trong dịch vụ web. Mục tiêu không phải tìm dòng mã trông có vẻ chậm, mà là nối một triệu chứng với bằng chứng, rồi kiểm chứng một thay đổi nhỏ.

Ba câu hỏi thường gặp cần ba góc nhìn khác nhau:

- **CPU:** Hàm nào thực hiện nhiều công việc tính toán? Có đang phân tích cùng dữ liệu nhiều lần không?
- **Bộ nhớ:** Có đỉnh cấp phát tạm thời lớn, hay dữ liệu vẫn bị giữ sau khi một đơn vị công việc kết thúc?
- **I/O:** Thời gian trôi qua nằm ở đọc dữ liệu, xử lý dữ liệu hay chờ đợi? Có quá nhiều thao tác nhỏ không?

Sau bài này, người học cần đọc được báo cáo `cProfile`/`pstats`, phân biệt bộ nhớ hiện tại với bộ nhớ đỉnh bằng `tracemalloc`, và đặt ranh giới đo thời gian cho I/O. Quan trọng hơn, phải nói được **số đo chứng minh điều gì và chưa chứng minh điều gì**.

### Phạm vi và phiên bản

Các ví dụ dùng thư viện chuẩn, với ngữ nghĩa API đối chiếu theo **CPython 3.13**. Khi dùng phiên bản hoặc bản dựng khác, cần ghi lại phiên bản thực tế và xem tài liệu tương ứng, không so sánh các kết quả như thể môi trường giống nhau.

Toàn bộ thực hành giới hạn ở phép tính nhỏ do người học sở hữu và tệp giả lập tự tạo: 256 bản ghi, các khối nhớ nhỏ và một tệp 4 KiB. Không cần kết nối mạng, cơ sở dữ liệu, máy chủ WSGI/ASGI hay dịch vụ đang hoạt động. Không gắn profiler vào tiến trình khác, không quét máy, không tăng tải và không tạo vòng lặp chạy vô hạn. Các đoạn mã dưới đây là tài liệu học tập; các bảng thời gian được ghi rõ là dữ liệu giả định, không phải kết quả chạy trên một hệ thống thật.

## 2. Chọn đúng đại lượng trước khi chọn công cụ

### 2.1. Thời gian trôi qua và thời gian CPU

**Wall time** là thời gian người dùng phải đợi trong một ranh giới đã chọn. **CPU time** là thời gian CPU dành cho công việc của tiến trình. Một thao tác có thể mất nhiều wall time nhưng ít CPU time vì đang chờ, ngủ hoặc chưa được hệ điều hành bố trí chạy.

Trong CPython 3.13, `perf_counter_ns()` đo khoảng thời gian trôi qua, gồm cả chờ; `process_time_ns()` đo CPU của **tiến trình hiện tại**, không gồm thời gian ngủ. Chỉ hiệu của hai lần gọi có ý nghĩa; hậu tố `_ns` là đơn vị trả về, không bảo đảm độ chính xác một nano giây. [Tài liệu đồng hồ Python 3.13](https://docs.python.org/3.13/library/time.html#time.perf_counter_ns).

Với một đoạn mã tuần tự, đơn luồng, đặt:

```text
W = wall_end - wall_start
C = cpu_end - cpu_start
R = C / W, với W > 0
```

`R` gần 1 là dấu hiệu công việc chủ yếu dùng CPU trong khoảng đo đó. `R` nhỏ gợi ý có nhiều thời gian không dùng CPU. Đây là phép phân loại ban đầu, không phải phép đo phần trăm sử dụng CPU toàn máy và cũng không phải bằng chứng riêng rằng ổ đĩa chậm.

Ví dụ **giả định**, đơn vị mili giây:

| Khoảng đo độc lập | Wall time | CPU time | Nhận định ban đầu |
|---|---:|---:|---|
| Tổng hợp dữ liệu | 40 | 37 | Ưu tiên xem cấu trúc tính toán và số lần gọi |
| Đọc fixture | 40 | 4 | Tìm các khoảng chờ và ranh giới I/O |
| Đọc rồi biến đổi | 40 | 18 | Cần tách thành các giai đoạn nhỏ hơn |

Không lấy `W - C` đặt tên ngay là “thời gian đĩa”: phần chênh còn có thể chứa chờ khóa hoặc thời gian không được lập lịch. Trong một tiến trình nhiều luồng, CPU time còn cộng công việc của các luồng trong tiến trình; tỷ số trên không còn mang cách diễn giải đơn luồng đơn giản. Bài này không cần tạo luồng để quan sát sự khác biệt ấy.

### 2.2. Bộ nhớ không chỉ có một con số

| Khái niệm | Câu hỏi thực tế |
|---|---|
| Bộ nhớ đang được theo dõi tại thời điểm đo | Sau khi tác vụ xong, còn giữ bao nhiêu cấp phát thuộc phạm vi quan sát? |
| Đỉnh bộ nhớ được theo dõi trong một khoảng | Có lúc nào phải giữ nhiều dữ liệu trung gian cùng lúc? |
| Chênh lệch giữa hai snapshot | Dòng cấp phát nào tăng hoặc giảm về dung lượng, số khối? |
| Bộ nhớ cư trú của tiến trình, thường gọi là RSS | Hệ điều hành đang giữ bao nhiêu trang nhớ của tiến trình trong RAM? |

Bài này đo ba dòng đầu trong chương trình của chính mình, không truy vấn RSS của tiến trình khác. Đừng dùng một kết quả `tracemalloc` để khẳng định tổng RAM của tiến trình. Python có cơ chế quản lý heap riêng; phần mở rộng có thể cấp phát ngoài bộ quản lý nhớ của Python. [Tài liệu quản lý bộ nhớ CPython](https://docs.python.org/3.13/c-api/memory.html#overview).

### 2.3. Ba vai trò khác nhau

- **Đo thời gian:** Xác nhận một thao tác mất bao lâu trong điều kiện đã mô tả.
- **Profiling:** Phân bổ chi phí cho các hàm hoặc nơi cấp phát để tìm hướng điều tra.
- **Kiểm thử đúng đắn:** Xác nhận phiên bản trước và sau vẫn trả kết quả đúng.

Một phiên bản nhanh hơn vì bỏ sót bản ghi không phải là tối ưu thành công. Một báo cáo profiling đẹp hơn nhưng thời gian không gắn profiler vẫn không đổi cũng chưa phải lợi ích cho người dùng.

## 3. Quy trình đo có thể giải thích được

Một vòng điều tra gọn gồm các bước sau:

1. **Chọn đơn vị công việc.** Ví dụ: tổng hợp chính xác 256 dòng, không phải “chạy ứng dụng một lúc”.
2. **Chọn ranh giới.** Có tính khởi tạo dữ liệu, mở tệp, phân tích và định dạng đầu ra không?
3. **Cố định dữ liệu và kết quả mong đợi.** Kích thước bằng nhau chưa chắc độ khó bằng nhau.
4. **Lấy đường cơ sở không bật profiler.** Giữ các lần đo riêng, không chỉ lưu một số đẹp nhất.
5. **Đặt một giả thuyết.** Chẳng hạn: “mỗi dòng đang bị phân tích hai lần”.
6. **Dùng đúng công cụ cho giả thuyết.** Đếm lời gọi bằng profiler CPU, so snapshot cho dữ liệu bị giữ, đo các giai đoạn cho I/O.
7. **Đổi một yếu tố, kiểm tra kết quả, đo lại không profiler.** Nếu chênh lệch nhỏ hơn độ dao động, báo chưa kết luận được.

Bản ghi đo nên có: tên thao tác; số bản ghi/byte; kết quả kiểm tra; phiên bản Python và bản dựng; hệ điều hành; phạm vi bao gồm/loại trừ; trạng thái cache đã biết; công cụ đang bật; số lần lặp; toàn bộ mẫu thời gian và đơn vị.

Dữ liệu dựng trước thời điểm bắt đầu đo thuộc **setup**, không thuộc chi phí hàm. Điều đó phù hợp khi nghiên cứu một hàm xử lý dữ liệu đã có sẵn. Ngược lại, nếu câu hỏi là thời gian khởi động CLI từ đầu, việc loại bỏ import và khởi tạo sẽ trả lời sai câu hỏi. Giữ hai loại phép đo thành hai báo cáo khác nhau.

Với fixture rất nhỏ, chi phí đồng hồ, lời gọi hàm và lịch chạy của máy có thể ngang với việc đang đo. Trong bài học này, có thể dựa vào số lần gọi và cấu trúc mã nếu thời gian chưa đủ phân giải; không tăng dữ liệu hoặc số lần lặp vô hạn để ép ra kết quả.

```mermaid
flowchart TD
    A["Cố định tác vụ, đầu vào và kết quả đúng"] --> B["Chọn ranh giới và đường cơ sở"]
    B --> C{"Bằng chứng cần tìm?"}
    C -->|"Lời gọi tính toán"| D["cProfile và pstats"]
    C -->|"Cấp phát hoặc dữ liệu bị giữ"| E["tracemalloc: peak và snapshot"]
    C -->|"Đọc và chờ"| F["Tách giai đoạn, đếm byte và lời gọi"]
    D --> G["Đổi một yếu tố trên fixture nhỏ"]
    E --> G
    F --> G
    G --> H{"Kết quả vẫn đúng?"}
    H -->|"Không"| I["Loại thay đổi, xem lại hợp đồng"]
    H -->|"Có"| J["Đối chiếu ngoài profiler và kết luận có giới hạn"]
    I --> G
```

Ba nhánh là các phiên quan sát riêng, không bật tất cả công cụ cùng lúc rồi so với đường cơ sở không công cụ. Khi số đo thời gian chưa phân biệt được hai bản, nhánh kết luận vẫn có thể ghi nhận việc giảm số lời gọi mà không hứa tăng tốc.

## 4. Sản phẩm mẫu: profiling CPU với một phép tính nhỏ

**Kịch bản đầu-cuối:** Một công cụ tổng hợp fixture nhận tuple 256 dòng hai trường, cần trả tổng lượng hàng và số dòng mang tên `item-03`. Sản phẩm là script học tập ghép nguyên khối mã ở mục 4.1, tiếp khối 4.2 và cuối cùng khối 4.4: tạo dữ liệu, xác nhận kết quả, quan sát số lời gọi, rồi có phần đo lại ngoài profiler. Không có tệp đầu vào bên ngoài hoặc dịch vụ sống; mục này chỉ cung cấp mã và kết quả logic để đọc, không yêu cầu thực thi bài học.

### 4.1. Dữ liệu và hai phiên bản cùng chức năng

Khối mã này tạo dữ liệu hoàn toàn trong bộ nhớ. Hợp đồng của ví dụ là nhận một tuple có thể duyệt lại; không khẳng định hai hàm tương đương với iterator chỉ đọc được một lần. Định dạng chỉ là fixture hai trường đơn giản, không phải trình đọc CSV tổng quát có xử lý dấu phẩy nằm trong dấu ngoặc kép.

```python
ROWS = tuple(
    f" ITEM-{i % 16:02d} , {i % 5 + 1}\n"
    for i in range(256)
)


def parse_line(line):
    name, quantity = line.split(",", 1)
    return name.strip().lower(), int(quantity)


def summarize_slow(rows):
    total = sum(parse_line(row)[1] for row in rows)
    selected = sum(
        1 for row in rows
        if parse_line(row)[0] == "item-03"
    )
    return total, selected


def summarize_once(rows):
    total = 0
    selected = 0
    for row in rows:
        name, quantity = parse_line(row)
        total += quantity
        selected += name == "item-03"
    return total, selected


assert summarize_slow(ROWS) == (766, 16)
assert summarize_once(ROWS) == (766, 16)
assert summarize_once(()) == summarize_slow(()) == (0, 0)
```

Vì có 51 chu kỳ đủ các lượng `1, 2, 3, 4, 5` và một lượng `1`, tổng là `51 × 15 + 1 = 766`. Mỗi tên trong 16 tên xuất hiện 16 lần. Hai giá trị này là kết quả logic có thể tự kiểm tra, không phải số đo hiệu năng.

Ở bản đầu, `parse_line` xuất hiện trong hai lượt duyệt. Với 256 dòng, giả thuyết cần kiểm tra là **512 lần gọi so với 256 lần gọi**. Bản thứ hai không dùng cache toàn cục và cũng không dựng danh sách đã phân tích để giữ lâu dài; nó chỉ tái sử dụng kết quả trong cùng một lượt xử lý dòng.

### 4.2. Khoanh vùng bằng `cProfile`

Thêm khối sau vào sau các định nghĩa ở trên trong cùng một script học tập:

```python
import cProfile
import pstats
from time import process_time

for fn in (summarize_slow, summarize_once):
    profiler = cProfile.Profile(timer=process_time)
    result = profiler.runcall(fn, ROWS)
    assert result == (766, 16)

    print("\nFUNCTION:", fn.__name__)
    stats = pstats.Stats(profiler).strip_dirs()
    stats.sort_stats(pstats.SortKey.CUMULATIVE).print_stats(10)
    stats.sort_stats(pstats.SortKey.TIME).print_stats(10)
    stats.print_callers("parse_line")
```

Ở đây mỗi hàm chỉ được profile một lần. Đồng hồ CPU được truyền tường minh bằng `timer=process_time`; báo cáo này dùng để xem phân bố tính toán, không dùng để giải thích thời gian chờ I/O. Không bật `tracemalloc` đồng thời trong phép đo này.

`cProfile` thu thập lời gọi theo kiểu deterministic; `pstats` trình bày kết quả. Profiler có chi phí quan sát nên không dùng thời gian của nó làm benchmark cuối cùng. [Tài liệu profiler Python 3.13](https://docs.python.org/3.13/library/profile.html#introduction-to-the-profilers).

### 4.3. Đọc báo cáo theo hai hướng

Các cột cần biết:

| Cột | Cách đọc ngắn gọn |
|---|---|
| `ncalls` | Số lần gọi; khi có đệ quy, dạng `tổng/số_lần_không_do_đệ_quy` |
| `tottime` | Thời gian trong thân hàm, loại phần gọi hàm con |
| `cumtime` | Thời gian hàm cùng các lời gọi con |
| `percall` thứ nhất | `tottime / ncalls` |
| `percall` thứ hai | `cumtime / số_lần_không_do_đệ_quy` |
| `filename:lineno(function)` | Nơi định nghĩa hàm để lần ngược về mã |

Sắp theo `CUMULATIVE` để tìm nhánh đắt; theo `TIME` để tìm thân hàm đắt; `print_callers` cho biết ai gọi hàm đó. [Ý nghĩa báo cáo `pstats`](https://docs.python.org/3.13/library/profile.html#instant-user-s-manual).

Trong fixture này, ưu tiên kiểm tra các điểm sau:

1. Dòng `parse_line` có đúng 512 hoặc 256 lần gọi không?
2. Hàm tổng hợp có `cumtime` lớn do tự làm việc, hay do gọi `parse_line`?
3. Có nhiều lời gọi `strip`, `lower`, `split` tương ứng với công việc lặp không? Không phải mọi phép toán, chẳng hạn tạo đối tượng qua `int`, đều có một dòng riêng trong báo cáo.

Không cộng `cumtime` của hàm cha và hàm con để suy ra thời gian tổng: cùng một khoảng đã nằm trong cả hai. Cũng không kết luận “không tốn thời gian” chỉ vì báo cáo in `0.000`; fixture nhỏ có thể bị làm tròn ở định dạng hiển thị.

**Phân biệt hotspot và nguyên nhân:** một hàm tiện ích đứng đầu có thể chỉ vì bị gọi quá nhiều. Thay nội dung tiện ích chưa chắc tốt bằng loại bỏ lượt gọi dư tại nơi sử dụng. Trong ví dụ này, bằng chứng về số lần phân tích có giá trị ngay cả khi chênh lệch thời gian còn nhiễu.

### 4.4. Đo lại ngoài profiler

Sau khi hiểu nguyên nhân, dùng phép đo nhỏ, giới hạn số lần gọi rõ ràng:

```python
import gc
from statistics import median
from timeit import Timer

for fn in (summarize_slow, summarize_once):
    assert fn(ROWS) == (766, 16)
    timer = Timer(lambda: fn(ROWS), setup=gc.enable)
    batches = timer.repeat(repeat=5, number=3)
    per_call_ms = [seconds * 1000 / 3 for seconds in batches]
    print(fn.__name__)
    print("samples_ms:", per_call_ms)
    print("median_ms:", median(per_call_ms))
```

`repeat=5, number=3` cho năm mẫu, mỗi mẫu đo ba lần gọi. Phải chia mỗi mẫu cho ba để ra thời gian trên một lần gọi. `timeit` mặc định tạm tắt bộ thu gom rác; `setup=gc.enable` ở đây chủ động giữ GC bật trong khoảng đo. Thời gian setup không nằm trong mẫu. [Tài liệu `timeit`](https://docs.python.org/3.13/library/timeit.html#python-interface).

Đây là so sánh vi mô, không phải bằng chứng về độ trễ toàn bộ CLI hay API. Khi kiểm tra lại, có thể đảo thứ tự hai phiên bản với cùng giới hạn lặp; nếu kết luận thay đổi theo thứ tự thì chưa có bằng chứng vững. Không đặt kiểm thử kiểu “hàm phải chạy dưới X micro giây” trên mọi máy dựa vào một lần đo ở đây.

### 4.5. Nghiệm thu sản phẩm và lý do thiết kế

Bản ghi đầu ra logic hoàn chỉnh dưới đây được suy ra từ fixture, **không phải kết quả chạy profiler**; các cột thời gian thực tế không được điền số giả làm số đo:

| Trường nghiệm thu | Trước thay đổi | Sau thay đổi |
|---|---|---|
| Đầu vào | Tuple 256 dòng tại mục 4.1 | Cùng tuple |
| Kết quả tổng hợp | `(766, 16)` | `(766, 16)` |
| Số lần gọi `parse_line` kỳ vọng cho một lần tổng hợp | 512 | 256 |
| Đầu vào rỗng | `(0, 0)` | `(0, 0)` |
| Kết luận chấp nhận | Có lượt phân tích lặp | Loại một lượt phân tích, chưa khẳng định hệ số tăng tốc |

Ba quyết định thiết kế cần giải thích được:

1. **Dùng tuple cố định:** bản hai lượt cần duyệt lại dữ liệu; giữ nguyên đối tượng đầu vào giúp so cùng lượng công việc thay vì vô tình đo iterator đã cạn.
2. **Tái sử dụng kết quả ngay trong vòng lặp:** giảm lời gọi mà không thêm cache sống lâu hoặc danh sách trung gian; thay đổi đủ nhỏ để nối nguyên nhân với bằng chứng.
3. **Tách xác nhận đúng, profiling và đo lại:** assertion bảo vệ kết quả, `cProfile` giải thích cấu trúc gọi, còn mẫu ngoài profiler mới phục vụ đánh giá thời gian; không trộn ba loại bằng chứng.

**Biên và ngoại lệ:** Tuple rỗng đã có assertion và phải trả `(0, 0)`. Dòng thiếu dấu phẩy hoặc lượng không chuyển được thành số nguyên khiến `parse_line` phát sinh `ValueError`; script này dừng thay vì âm thầm bỏ dòng để trông nhanh hơn. Iterator một lượt nằm ngoài hợp đồng so sánh, nên không thay tuple bằng generator rồi xem hai hàm là tương đương. Khi trung vị không phân biệt được hai bản, chỉ nghiệm thu việc loại lời gọi dư, không ghi nhận tăng tốc chưa được chứng minh.

## 5. Profiling bộ nhớ: đỉnh tạm thời hay dữ liệu bị giữ?

### 5.1. Những gì `tracemalloc` nhìn thấy

`tracemalloc` theo dõi các khối cấp phát của Python từ khi bắt đầu tracing. `get_traced_memory()` trả bộ nhớ hiện tại và đỉnh; snapshot cho phép nhóm theo dòng cấp phát. Tăng số frame giúp có ngữ cảnh gọi nhưng cũng tăng chi phí quan sát. [Tài liệu `tracemalloc`](https://docs.python.org/3.13/library/tracemalloc.html).

Chọn số đo theo triệu chứng:

- Tác vụ kết thúc nhẹ nhưng đôi khi thiếu bộ nhớ: xem **peak**, không chỉ snapshot cuối.
- Dữ liệu còn giữ sau tác vụ: so snapshot trước/sau tại cùng một điểm vòng đời.
- Một dòng tăng nhiều khối: đọc tiếp nơi giữ tham chiếu; dòng cấp phát chưa tự nói ai đang giữ nó.

Hai phép thử sau nên được xem riêng với phép đo CPU. Chạy trong script học tập riêng, không chèn thao tác `start`/`stop` vào một phiên đang được công cụ khác tracing.

### 5.2. Ví dụ đỉnh cấp phát do vật chất hóa danh sách

```python
import tracemalloc


def materialized():
    blocks = [bytearray(128) for _ in range(256)]
    return sum(len(block) for block in blocks)


def streamed():
    return sum(len(bytearray(128)) for _ in range(256))


def inspect_peak(fn):
    tracemalloc.start(5)
    try:
        baseline, _ = tracemalloc.get_traced_memory()
        tracemalloc.reset_peak()
        result = fn()
        current, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    return result, current - baseline, peak - baseline


for fn in (materialized, streamed):
    result, retained_delta, peak_delta = inspect_peak(fn)
    assert result == 32768
    print(fn.__name__, {
        "current_delta_bytes": retained_delta,
        "peak_above_baseline_bytes": peak_delta,
    })
```

Hai hàm đều tạo 256 khối, mỗi khối có 128 byte nội dung, tổng nội dung là `32768` byte, tức 32 KiB. Bản `materialized` giữ cả danh sách cho đến khi tính tổng xong; bản `streamed` không cần giữ đồng thời 256 khối. Do đó giả thuyết là đỉnh ở bản đầu cao hơn đáng kể, còn bộ nhớ hiện tại sau khi trả về có thể thấp ở cả hai.

Không mong đợi profiler báo đúng 32768 byte: còn có đối tượng `bytearray`, danh sách, bộ lặp và chi phí của mã đo. Hiệu với baseline chỉ là ước lượng trong ranh giới này, không phải “kích thước sâu chính xác” của mọi đối tượng do hàm tạo ra.

`reset_peak()` đặt lại mốc đỉnh về mức hiện tại, **không giải phóng dữ liệu**. Snapshot sau khi hàm đã trả về có thể bỏ lỡ danh sách tạm; đó là lý do cần đo peak trong khoảng tác vụ. [API bộ nhớ đỉnh](https://docs.python.org/3.13/library/tracemalloc.html#tracemalloc.reset_peak).

Đổi sang xử lý từng phần cũng có điều kiện: nếu bước sau cần truy cập ngẫu nhiên hoặc duyệt lại dữ liệu, bỏ danh sách có thể làm tăng tính toán hoặc thay đổi giao diện. Tối ưu bộ nhớ phải giữ đúng hợp đồng chức năng.

### 5.3. Ví dụ tăng trưởng do tham chiếu còn tồn tại

Khối mã độc lập sau chỉ giữ ba lô dữ liệu nhỏ. Nó mô phỏng việc một bộ chứa còn giữ kết quả, không tạo rò rỉ vô hạn:

```python
import tracemalloc


def make_batch():
    return [bytearray(128) for _ in range(64)]


tracemalloc.start(5)
try:
    before = tracemalloc.take_snapshot()
    retained_batches = [make_batch() for _ in range(3)]
    after = tracemalloc.take_snapshot()

    print("AFTER - BEFORE")
    for difference in after.compare_to(before, "lineno")[:5]:
        print(difference)

    retained_batches.clear()
    released = tracemalloc.take_snapshot()

    print("RELEASED - AFTER")
    for difference in released.compare_to(after, "lineno")[:5]:
        print(difference)
finally:
    tracemalloc.stop()
```

Nội dung các khối bị giữ là `3 × 64 × 128 = 24576` byte, tức 24 KiB, chưa gồm overhead. Ở lần so thứ nhất, tìm dòng tạo `bytearray` có chênh lệch tăng. Ở lần so thứ hai, tìm dấu giảm sau `clear()`. Kết quả cũng có thể chứa cấp phát từ chính việc đo; không yêu cầu mọi dòng giảm về đúng số không.

Snapshot mô tả nơi cấp phát, không giữ chính các đối tượng ứng dụng để làm chúng sống mãi. `after.compare_to(before, "lineno")` lấy chênh lệch theo chiều mới trừ cũ. Danh sách sắp theo độ lớn tuyệt đối của chênh lệch dung lượng nên dòng giảm lớn vẫn có thể đứng đầu. [API so sánh snapshot](https://docs.python.org/3.13/library/tracemalloc.html#tracemalloc.Snapshot.compare_to).

Một lần tăng bộ nhớ chưa đủ để gọi là rò rỉ. Cần phân biệt:

- **Giữ có chủ đích:** cache có giới hạn hoặc kết quả còn cần cho người gọi.
- **Giữ ngoài ý muốn:** bộ chứa sống lâu tích lũy dữ liệu dù đơn vị công việc đã xong.
- **Đỉnh tạm thời:** cấp phát tăng trong tác vụ nhưng không tồn tại ở điểm kết thúc tương đương.
- **Khác phạm vi quan sát:** dữ liệu ở thư viện native có thể không phản ánh đầy đủ trong tracing của Python.

Trong bài tập, lý do giữ dữ liệu nằm rõ ở `retained_batches`; không cần dò tham chiếu của chương trình khác. Việc xóa tham chiếu cũng không phải cam kết hệ điều hành lập tức thấy RAM giảm tương ứng. Tối ưu hợp lý có thể là giới hạn vòng đời kết quả hoặc xử lý theo lô nhỏ, thay vì gọi bộ thu gom rác lặp lại để che nguyên nhân.

## 6. Tìm điểm nghẽn I/O bằng ranh giới và số thao tác

### 6.1. Đo thao tác của ứng dụng, không suy diễn thiết bị

Một hàm đọc và xử lý dữ liệu thường chứa nhiều chi phí:

```text
mở tài nguyên → đọc byte → giải mã/phân tích → biến đổi → đóng tài nguyên
```

Nếu chỉ bọc đồng hồ quanh toàn hàm, ta biết thời gian tổng nhưng chưa biết phần nào chi phối. Với fixture nhỏ, số lần gọi API và số byte thường giải thích cấu trúc công việc rõ hơn một số MB/s nhiễu.

Binary I/O trả dữ liệu byte và có thể dùng buffering. Một lời gọi `read()` của mã Python không tương đương một lần đọc vật lý từ thiết bị. [Tài liệu I/O Python](https://docs.python.org/3.13/library/io.html#binary-i-o).

### 6.2. Fixture cục bộ 4 KiB

Ví dụ dưới đây chỉ tạo một tệp riêng trong thư mục tạm. Không nhận đường dẫn bên ngoài, không đọc cây thư mục và không truy cập mạng. `TemporaryDirectory` dọn thư mục khi rời context theo cơ chế thông thường; các handle được đóng trước đó bằng `with`. [Tài liệu thư mục tạm](https://docs.python.org/3.13/library/tempfile.html#tempfile.TemporaryDirectory).

```python
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter_ns, process_time_ns


def read_fixture(path, chunk_size):
    if chunk_size not in (64, 1024):
        raise ValueError("This fixture only uses 64 or 1024 bytes")

    count = 0
    checksum = 0
    read_calls = 0
    wall_start = perf_counter_ns()
    cpu_start = process_time_ns()
    with path.open("rb") as stream:
        while True:
            chunk = stream.read(chunk_size)
            read_calls += 1
            if not chunk:
                break
            count += len(chunk)
            checksum += sum(chunk)
    cpu_ns = process_time_ns() - cpu_start
    wall_ns = perf_counter_ns() - wall_start
    return (count, checksum), {
        "wall_ns": wall_ns,
        "cpu_ns": cpu_ns,
        "read_calls": read_calls,
    }


payload = b"0123456789abcdef" * 256  # Exactly 4096 bytes
expected = (len(payload), sum(payload))
records = {64: [], 1024: []}

with TemporaryDirectory(prefix="profiling-fixture-") as directory:
    path = Path(directory) / "fixture.bin"
    path.write_bytes(payload)  # Setup, outside the measured function

    for round_number in range(5):
        order = (64, 1024) if round_number % 2 == 0 else (1024, 64)
        for chunk_size in order:
            result, metrics = read_fixture(path, chunk_size)
            assert result == expected
            records[chunk_size].append(metrics)

for chunk_size, samples in records.items():
    print({
        "chunk_bytes": chunk_size,
        "python_read_calls": [sample["read_calls"] for sample in samples],
        "wall_ms": [sample["wall_ns"] / 1_000_000 for sample in samples],
        "median_wall_ms": median(
            sample["wall_ns"] / 1_000_000 for sample in samples
        ),
        "median_cpu_ms": median(
            sample["cpu_ns"] / 1_000_000 for sample in samples
        ),
    })
```

Phạm vi đo gồm mở tệp, đọc, tính checksum, đóng tệp và một phần chi phí đồng hồ. Không gồm tạo thư mục, ghi fixture và in kết quả. Mười lượt đọc tổng cộng chỉ xử lý 40 KiB nội dung. Vòng `while` kết thúc tại EOF của tệp cố định 4 KiB, không phải vòng lặp chờ một nguồn dữ liệu sống.

Có thể kiểm tra số thao tác mà không dự đoán thời gian máy:

| Kích thước chunk | Lượt đọc có dữ liệu | Lượt đọc EOF | Tổng lời gọi `read` ở tầng Python |
|---:|---:|---:|---:|
| 64 byte | 64 | 1 | 65 |
| 1024 byte | 4 | 1 | 5 |

Cả hai phải xử lý 4096 byte và cùng checksum. Khối lớn giảm số vòng lặp Python, nhưng kết quả không chứng minh giảm tương ứng số syscall hoặc tăng tốc ổ đĩa. Chi phí tính checksum là CPU và nằm trong khoảng đo; nếu muốn nghiên cứu riêng parsing thì phải đặt thêm ranh giới riêng, không đổi tên thời gian tổng thành thời gian đọc thuần túy.

Tệp vừa được ghi rồi đọc lặp có khả năng nằm trong cache. Không gọi đây là phép đo “cold disk”, không xóa cache hệ điều hành và không suy ra thông lượng cho tệp lớn. Đảo thứ tự chỉ giảm một nguồn thiên lệch; nó không biến fixture nhỏ thành benchmark thiết bị.

### 6.3. Lần theo khoảng chờ trong một đường xử lý

Giả sử một đường xử lý tuần tự có **số liệu giả định**:

| Giai đoạn không chồng lấp | Wall time giả định |
|---|---:|
| Phân tích dữ liệu | 8 ms |
| Chờ lấy dữ liệu từ nguồn giả lập | 30 ms |
| Định dạng kết quả | 2 ms |
| Tổng | 40 ms |

Nếu tăng tốc phân tích bốn lần, thời gian mới là `8 / 4 + 30 + 2 = 34 ms`, chỉ giảm 15%. Không thể hứa toàn đường xử lý nhanh gấp bốn. Nếu bỏ hoàn toàn chi phí phân tích thì vẫn còn 32 ms.

Với tỷ phần được cải thiện `f = 8 / 40 = 0,2` và hệ số cải thiện cục bộ `s = 4`:

```text
speedup_total = 1 / ((1 - f) + f / s)
              = 1 / (0,8 + 0,2 / 4)
              ≈ 1,176
```

Đây là mô hình tuần tự cho cùng lượng công việc, chưa tính chi phí mới. Nó giúp chọn ưu tiên, không thay thế phép đo sau khi đổi mã.

Trong ứng dụng thật, có thể nghĩ theo các ranh giới nghiệp vụ như nhận đầu vào, chờ nguồn dữ liệu, biến đổi và tạo phản hồi. Bài này chỉ phân tích bảng giả định, không gọi dịch vụ hay cơ sở dữ liệu thật để lấy số đo.

Với ASGI hoặc tác vụ bất đồng bộ, một khoảng `await` có thể cho phép tác vụ khác chạy trong cùng tiến trình. Thời gian CPU của tiến trình không tự thuộc riêng một request, và các khoảng xử lý có thể chồng lấp. Không cộng mọi span của các tác vụ đồng thời để suy ra wall time. Vì thế, một báo cáo hàm đơn lẻ không đủ để kết luận endpoint nào đang chờ lâu; trước hết cần xác định đúng ranh giới và tính chồng lấp của công việc.

## 7. Từ bằng chứng đến thay đổi phù hợp

| Bằng chứng đã có trong phạm vi đo | Giả thuyết hợp lý | Thay đổi nhỏ để kiểm chứng | Điều phải bảo toàn |
|---|---|---|---|
| `parse_line` bị gọi hai lần mỗi dòng | Công việc chuẩn hóa bị lặp | Phân tích một lần rồi dùng lại | Tổng và số bản ghi được chọn |
| Peak cao, current sau tác vụ thấp | Giữ danh sách trung gian cùng lúc | Tiêu thụ từng phần | Kết quả, thứ tự khi có yêu cầu |
| Snapshot cuối tăng ở cùng dòng cấp phát | Một bộ chứa còn giữ kết quả | Giới hạn vòng đời dữ liệu giả lập | Dữ liệu người gọi còn cần |
| Cùng số byte, nhiều lời gọi đọc nhỏ | Overhead thao tác ở tầng ứng dụng | Thử chunk lớn hơn trong fixture | Nội dung, checksum, đóng handle |
| Wall cao nhưng CPU thấp | Có thời gian chờ hoặc chưa được chạy | Chia ranh giới và đối chiếu timeline giả lập | Không gán nguyên nhân khi chưa có bằng chứng |

Không chọn giải pháp chỉ dựa vào một nhãn:

- “CPU-bound” chưa phải lý do tự động thêm tiến trình; còn chi phí truyền dữ liệu và vận hành.
- “I/O-bound” chưa phải lý do tự động chuyển mọi thứ sang bất đồng bộ; trước hết xem thao tác dư và phần chờ thực sự.
- Cache có thể giảm tính toán nhưng làm tăng dữ liệu bị giữ. Nếu dùng, phải có chính sách dung lượng và tính đúng khi dữ liệu thay đổi.
- Tăng chunk có thể giảm số lời gọi nhưng tăng bộ nhớ mỗi thao tác. Trong fixture này hai mức đều nhỏ; không ngoại suy mức tối ưu cho mọi ứng dụng.

Chọn một thay đổi đủ nhỏ để giải thích nguyên nhân. Sau đó kiểm tra lại trên cùng dữ liệu, cùng phạm vi và cùng chính sách công cụ. Một bản cải thiện CPU nhưng vượt ngân sách bộ nhớ vẫn có thể không phù hợp.

## Lỗi thường gặp và cách sửa

### Đo sai phạm vi

Đặt khởi tạo dữ liệu trong hàm A nhưng ngoài hàm B làm phép so sánh lệch. In từng dòng trong vòng lặp có thể khiến đầu ra chi phối phép đo. Chỉ tính thời gian hàm xử lý rồi quảng cáo là thời gian khởi động chương trình cũng sai phạm vi.

**Cách sửa:** Ghi bảng phần được tính/loại trừ cho cả hai bản, đưa setup về cùng phía ranh giới và chỉ in sau khi kết thúc đo. Sai: A gồm dựng `ROWS`, B không gồm; đúng: cả hai dùng cùng `ROWS` dựng sẵn khi câu hỏi là chi phí tổng hợp.

### Đo với công cụ rồi quên bỏ công cụ

Profiler, tracing bộ nhớ và logging đều có chi phí. Không so một phiên bản có tracing với phiên bản không tracing. Dùng profiling để định hướng, rồi dùng phép đo không profiler để xác nhận tác động cần báo cáo.

**Cách sửa:** Tách báo cáo có công cụ khỏi báo cáo thời gian không công cụ, và ghi công cụ đang bật trên từng mẫu. Với ví dụ CPU, chỉ so hai bản trong cùng điều kiện của mục 4.4, không lấy `cumtime` ở mục 4.2 làm mẫu thay thế.

### Đồng nhất hàm chậm với CPU cao

Hàm chờ có thể chiếm wall time lớn mà dùng ít CPU. Ngược lại, một hàm native có thể gói nhiều công việc vào một dòng báo cáo, không cho chi tiết bên trong bằng profiler hàm Python. Không coi thời gian của một khung gọi là mô tả đầy đủ tài nguyên bên dưới.

**Cách sửa:** Đối chiếu wall/CPU trong cùng phạm vi tuần tự và tách các giai đoạn như bảng mục 6.3. Sai: `W - C` là thời gian đĩa; đúng: đây chỉ là thời gian không dùng CPU trong phạm vi quan sát, cần bằng chứng riêng về phần chờ.

### Nhầm tăng bộ nhớ với rò rỉ

Một lần snapshot lớn hơn có thể là khởi tạo hoặc giữ kết quả đúng thiết kế. So ở cùng điểm vòng đời và giải thích dữ liệu nào còn sống. Cũng không ép gọi `gc.collect()` giữa hai phiên bản nếu chính sách đó không thuộc tác vụ cần nghiên cứu; khi cần nghiên cứu riêng GC thì ghi thành giả thuyết riêng.

**Cách sửa:** Tách peak trong tác vụ khỏi current sau tác vụ; với fixture ba lô, đọc cả chiều `after - before` và `released - after`, rồi chỉ rõ tham chiếu trong `retained_batches`. Không đổi tên một peak cao thành rò rỉ hay tổng RSS.

### Ngoại suy từ quá ít mẫu

Năm mẫu học tập không đủ để khẳng định p99 độ trễ dịch vụ. Trung vị che được một phần giá trị ngoại lai nhưng vẫn phải giữ mẫu gốc. Nếu chênh lệch nhỏ và các mẫu chồng lấp nhiều, kết luận phù hợp là “chưa phân biệt được ở fixture này”.

**Cách sửa:** Giữ cả năm mẫu cùng trung vị và giới hạn phát biểu ở fixture đã mô tả. Với hai trung vị cùng `0,21 ms`, báo chưa thấy khác biệt thay vì suy ra mức cải thiện cho endpoint; kiểm lại phạm vi và tính đúng trước, không tăng tải để ép kết luận.

### Dùng hiện vật profiling như dữ liệu vô hại

Báo cáo có thể chứa đường dẫn nguồn, tên hàm hoặc cấu trúc ứng dụng. Trong bài chỉ dùng fixture không có dữ liệu cá nhân, token hay bí mật. Trước khi chia sẻ kết quả từ một công việc khác, phải xem lại nội dung và quyền chia sẻ; không cần ghi payload thật để đo thời gian.

**Cách sửa:** Chỉ đưa fixture vô hại và các trường số liệu cần thiết vào bản chia sẻ; kiểm tra đường dẫn, tên và quyền xem trước khi gửi. `strip_dirs()` chỉ rút gọn đường dẫn trong `pstats`, không phải cơ chế ẩn mọi thông tin nhạy cảm.

## Bài thực hành

### Đề bài

Không cần chạy thêm chương trình hoặc tăng kích thước fixture để làm các bài sau.

**Bài 1: Lời gọi và quan hệ cha-con.** Một báo cáo giả định có `summarize` với `tottime = 2 ms`, `cumtime = 12 ms`; hàm con `parse` có `tottime = 10 ms`, `cumtime = 10 ms`. Có được kết luận tổng hai hàm là 22 ms không? Nếu `parse` được gọi 512 lần cho 256 dòng, giả thuyết sửa mã nào nên xem trước?

**Bài 2: Peak và retained.** Sau khi trừ cùng baseline, phiên bản A có current delta 1 KiB và peak delta 48 KiB; phiên bản B có current delta 1 KiB và peak delta 4 KiB. Các số này giả định. Kết luận nào được phép đưa ra? Có đủ bằng chứng gọi A là rò rỉ bộ nhớ không?

**Bài 3: Ranh giới I/O.** Tệp fixture có 4096 byte. Một cách đọc dùng chunk 64 byte, cách kia 1024 byte. Hãy tính số lần `read` kể cả EOF. Nếu cách thứ hai nhanh hơn trong một lượt đo, có thể kết luận ổ đĩa đọc vật lý nhanh hơn 13 lần không?

**Bài 4: Ưu tiên cải thiện.** Dùng bảng giả định 8 ms phân tích, 30 ms chờ, 2 ms định dạng. Nếu chỉ giảm phân tích từ 8 ms còn 2 ms, tổng giảm bao nhiêu phần trăm? Nếu mục tiêu là 20 ms, thay đổi này có đủ không?

**Bài 5: Chưa đủ bằng chứng.** Hai bản có năm mẫu thời gian giả định, đơn vị ms:

```text
A: 0,20; 0,22; 0,19; 0,30; 0,21
B: 0,20; 0,19; 0,23; 0,21; 0,29
```

Tính trung vị và viết một câu kết luận không phóng đại. Đề xuất một kiểm tra về phạm vi đo hoặc tính đúng thay vì tăng tải.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **Không cộng thành 22 ms.** Khoảng 10 ms của `parse` đã nằm trong 12 ms tích lũy của `summarize`. Kiểm tra việc phân tích hai lần mỗi dòng, rồi xác nhận lại kết quả đầu ra sau khi hợp nhất lượt xử lý.
2. **A có đỉnh quan sát cao hơn trong khoảng đo**, còn bộ nhớ tại điểm kết thúc tương đương B. Chưa có bằng chứng dữ liệu bị giữ tăng dần sau tác vụ, nên chưa gọi là rò rỉ. Cũng chưa biết tổng RSS từ bảng này.
3. Cần **65** và **5** lời gọi, tỷ lệ là 13 ở tầng API Python. Buffering và cache ngăn việc đồng nhất tỷ lệ này với lần đọc vật lý hoặc tốc độ thiết bị. Một lượt đo còn dễ bị nhiễu.
4. Tổng từ **40 ms xuống 34 ms**, giảm **6 / 40 = 15%**, chưa đạt 20 ms. Chỉ sửa phân tích thì ngay cả chi phí phân tích bằng không vẫn còn 32 ms.
5. Cả hai có trung vị **0,21 ms**. Có thể viết: “Ở fixture và năm mẫu này, chưa thấy bằng chứng B giảm thời gian điển hình so với A.” Trước hết kiểm tra hai bản có cùng dữ liệu, cùng kết quả, cùng phần setup bị loại trừ và cùng chính sách GC hay không.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao đơn vị nano giây của `perf_counter_ns()` không có nghĩa đồng hồ chính xác đến một nano giây?
2. `reset_peak()` có giải phóng các khối dữ liệu ứng dụng đang giữ không? Vì sao cần đọc current và peak riêng?
3. Khi nào xử lý từng phần không thay thế trực tiếp được danh sách trung gian?
4. Vì sao `timeit` cần ghi rõ chính sách GC và phần setup bị loại khỏi mẫu?
5. Một dòng cấp phát đứng đầu snapshot có tự chỉ ra đối tượng nào đang giữ tham chiếu không?
6. Vì sao không cộng mọi span của các tác vụ ASGI đồng thời để suy ra thời gian một request?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Đơn vị trả về khác độ phân giải và độ chính xác.** Hậu tố `_ns` chỉ biểu diễn hiệu thời gian bằng số nguyên nano giây; đồng hồ và chi phí đo vẫn giới hạn khả năng phân biệt các đoạn mã rất ngắn.
2. **Không.** `reset_peak()` đặt lại mốc đỉnh về mức đang được theo dõi, không xóa tham chiếu hay giải phóng dữ liệu. Current mô tả tại thời điểm đo, còn peak cho biết mức cao nhất kể từ mốc đặt lại nên có thể bắt được cấp phát tạm thời đã biến mất.
3. Khi bước sau cần **truy cập ngẫu nhiên hoặc duyệt lại** dữ liệu. Một bộ sinh tiêu thụ từng phần không bảo toàn tự động hai yêu cầu đó, nên phải xét hợp đồng chức năng trước lợi ích bộ nhớ.
4. Vì **setup không nằm trong thời gian mẫu** và `timeit` mặc định tạm tắt GC. Không ghi hai điều này có thể khiến so sánh khác ranh giới hoặc khác chính sách thu gom rác; ví dụ đã chủ động dùng `setup=gc.enable`.
5. **Không.** Snapshot chỉ nhóm vị trí cấp phát; nơi giữ tham chiếu có thể là bộ chứa ở chỗ khác. Trong fixture, cần nối dòng tạo `bytearray` với vòng đời của `retained_batches` thay vì gọi mọi tăng trưởng là rò rỉ.
6. Các span có thể **chồng lấp**, và CPU của tiến trình có thể gồm công việc của nhiều tác vụ. Tổng các khoảng chồng lấp đếm trùng thời gian, nên phải xác định ranh giới và quan hệ đồng thời trước khi diễn giải độ trễ request.

</details>

## 8. Ghi lại kết luận để người khác kiểm tra được

Một kết luận tốt gồm phạm vi, quan sát, giải thích có giới hạn và kết quả kiểm tra. Ví dụ không cần số đo thời gian:

> Với fixture 256 dòng cố định, hai phiên bản đều trả `(766, 16)`. Cấu trúc mã và số lần gọi kỳ vọng cho thấy bản một lượt giảm phân tích từ 512 xuống 256 lần. Điều này loại bỏ công việc lặp. Chưa có số đo đủ để khẳng định độ trễ của một CLI hoặc API hoàn chỉnh giảm theo cùng tỷ lệ.

Nếu có đo, ghi cả kết quả thuận và bất lợi: wall time, CPU time phù hợp với phạm vi, peak hoặc retained khi liên quan, các mẫu gốc và công cụ đang bật. Không trộn số từ phiên có profiler với số từ phiên không profiler trong cùng phép tính phần trăm.

Trước khi chấp nhận một thay đổi, tự hỏi:

- Có mô tả chính xác đơn vị công việc và ranh giới đo không?
- Đầu vào và đầu ra trước/sau có tương đương, kể cả trường hợp rỗng không?
- Bằng chứng chỉ ra số lần gọi dư, đỉnh cấp phát hay dữ liệu bị giữ?
- Có phân biệt wall time với CPU time, Python I/O với thiết bị vật lý không?
- Có đo lại ngoài profiler và ghi nhận dao động không?
- Có đánh đổi CPU, bộ nhớ hoặc độ phức tạp chưa được tính đến không?

Profiling hữu ích nhất khi nó làm nhỏ lại câu hỏi tiếp theo. Một điều tra thành công có thể kết thúc bằng việc loại bỏ đúng một lượt phân tích dư, hoặc bằng một kết luận trung thực rằng fixture hiện tại chưa đủ để phân biệt hai cách viết.

## Checklist nghiệm thu

- [ ] Nêu tác vụ, phiên bản Python, đầu vào cố định và ranh giới gồm/loại trừ trước khi so sánh.
- [ ] Xác nhận cả hai bản tổng hợp trả `(766, 16)` cho 256 dòng và `(0, 0)` cho tuple rỗng bằng đối chiếu mã và kết quả logic.
- [ ] Ghi đúng kỳ vọng 512/256 lời gọi `parse_line` cho một lần tổng hợp, không dùng tỷ lệ đó làm hệ số tăng tốc.
- [ ] Phân biệt `tottime` và `cumtime`, không cộng chồng thời gian hàm cha với hàm con.
- [ ] Giữ phép đo CPU, tracing bộ nhớ và đối chiếu ngoài profiler thành các phiên riêng, ghi rõ công cụ trên từng báo cáo.
- [ ] Tách current, peak và chênh snapshot; không gọi số liệu `tracemalloc` là tổng RSS hay tự kết luận rò rỉ.
- [ ] Đối chiếu fixture I/O có 4096 byte, cùng checksum, 65/5 lời gọi kể cả EOF; không suy ra số thao tác vật lý từ `read()`.
- [ ] Giữ mẫu gốc, đơn vị, số lần lặp và chính sách GC; ghi “chưa phân biệt được” nếu bằng chứng thời gian chưa đủ.
- [ ] Ghi rõ xử lý rỗng, `ValueError` của dòng sai và hợp đồng tuple có thể duyệt lại trước khi chấp nhận thay đổi.
- [ ] Giới hạn kết luận ở phép tính nhỏ, bảng giả định và fixture sở hữu cục bộ; không đo tiến trình khác, dịch vụ sống, mạng hoặc tăng tải.
- [ ] Kiểm tra hiện vật chia sẻ không có bí mật, dữ liệu cá nhân hay đường dẫn không được phép tiết lộ; chỉ giữ trường phục vụ kết luận.

## Tài liệu tham khảo

Các liên kết sau là tài liệu gốc cho CPython/Python 3.13, dùng để tra API và các giới hạn nêu trong bài:

- [The Python Profilers: `cProfile` và `pstats`](https://docs.python.org/3.13/library/profile.html) — Tra cách thu thập lời gọi, sắp báo cáo và diễn giải `tottime`, `cumtime`, `ncalls`.
- [`time`: đồng hồ wall time và CPU time](https://docs.python.org/3.13/library/time.html) — Tra phạm vi của `perf_counter_ns()` và `process_time_ns()`, đơn vị và đặc tính đồng hồ.
- [`timeit`: phép đo đoạn mã nhỏ, setup và GC](https://docs.python.org/3.13/library/timeit.html) — Tra `Timer.repeat`, số lần gọi trong mẫu và chính sách bộ thu gom rác.
- [`tracemalloc`: bộ nhớ hiện tại, đỉnh và snapshot](https://docs.python.org/3.13/library/tracemalloc.html) — Tra bắt đầu/dừng tracing, `reset_peak()` và chiều so sánh snapshot.
- [Memory Management: phạm vi quản lý bộ nhớ của CPython](https://docs.python.org/3.13/c-api/memory.html) — Tra phạm vi heap và lý do tracing Python không đồng nhất với toàn bộ RAM tiến trình.
- [`io`: binary I/O và buffering](https://docs.python.org/3.13/library/io.html) — Tra các lớp I/O để phân biệt lời gọi đọc của Python với hoạt động thiết bị.
- [`tempfile.TemporaryDirectory`: thư mục fixture có vòng đời giới hạn](https://docs.python.org/3.13/library/tempfile.html#tempfile.TemporaryDirectory) — Tra vòng đời thư mục tạm và cơ chế dọn fixture của ví dụ.
