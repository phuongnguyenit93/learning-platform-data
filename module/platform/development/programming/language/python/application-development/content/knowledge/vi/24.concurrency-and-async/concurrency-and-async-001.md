# Phân biệt công việc bị giới hạn bởi I/O và bởi CPU

> **Trọng tâm bài học:** Phân biệt phần việc bận tính toán với phần việc chủ yếu chờ, dựa trên thời gian từng pha và thời gian CPU. **Nguyên tắc cốt lõi:** Đo và xác định nguyên nhân giới hạn trước khi chọn luồng, tiến trình hay bất đồng bộ; sau mỗi thay đổi phải kiểm chứng kết quả và giới hạn tài nguyên.

## Mục tiêu học tập

- Phân biệt I/O-bound và CPU-bound theo từng pha thay vì gắn nhãn cố định cho ứng dụng.
- Tính tỷ số CPU/wall và chỉ ra ít nhất hai nguyên nhân khiến tỷ số thấp chưa chứng minh có chờ I/O.
- Thiết kế phép đo hữu hạn, tách ảnh hưởng của bộ đệm và CPU của tiến trình con.
- Chọn hướng tối ưu thuật toán, luồng, tiến trình hoặc `asyncio` từ bằng chứng và chi phí điều phối.
- Kiểm chứng độ trễ, thông lượng và tính đúng đắn sau khi thay đổi mức đồng thời.

Trong một ứng dụng Python, hai thao tác cùng mất một giây chưa chắc cần cùng một cách tối ưu. Một thao tác có thể dùng gần trọn giây đó để tính toán; thao tác kia chỉ dùng một phần nhỏ để tính rồi chờ dữ liệu. Thêm luồng, thêm tiến trình hay chuyển sang `async def` chỉ có ích khi phù hợp với nguyên nhân làm công việc chậm.

Bài này tập trung vào cách nhận diện **I/O-bound** và **CPU-bound**, cách kiểm tra nhận định bằng phép đo, và cách dùng kết quả đó để chọn hướng tổ chức công việc. Phạm vi áp dụng gồm công cụ dòng lệnh, tác vụ nền và quá trình xử lý yêu cầu trong ứng dụng web Python. Các ví dụ đều có kích thước hữu hạn, không cần dịch vụ mạng hay thư viện ngoài thư viện chuẩn.

## 1. Hai loại giới hạn nói lên điều gì?

### 1.1. I/O-bound: phần lớn thời gian nằm ở việc chờ

I/O là trao đổi dữ liệu với hệ thống bên ngoài phần tính toán của chương trình, chẳng hạn đọc tệp, ghi dữ liệu hoặc nhận phản hồi từ một dịch vụ. Công việc **bị giới hạn bởi I/O** khi thời gian chờ trao đổi dữ liệu chi phối thời gian hoàn thành trong điều kiện đang xét.

Ví dụ, một tác vụ nền đọc các tệp báo cáo từ thiết bị lưu trữ. Nếu bộ xử lý thường xuyên phải chờ dữ liệu tới, thay bộ xử lý nhanh hơn có thể chỉ cải thiện rất ít. Điều cần kiểm tra là độ trễ, băng thông và khả năng phục vụ đồng thời của đường I/O.

Không nên diễn giải I/O-bound thành “không dùng CPU”. Chương trình vẫn phải chuẩn bị yêu cầu, sao chép bộ đệm, giải mã dữ liệu hoặc định dạng kết quả. Điểm quyết định là **phần nào đang giới hạn tốc độ**, không phải có dùng CPU hay không.

### 1.2. CPU-bound: phần lớn thời gian nằm ở tính toán

Công việc **bị giới hạn bởi CPU** khi lượng tính toán cần thực hiện chi phối thời gian hoàn thành. Bộ xử lý bận thực hiện thuật toán, và dữ liệu cần thiết nhìn chung đã có sẵn để xử lý.

Ví dụ, một công cụ dòng lệnh duyệt nhiều tổ hợp bằng vòng lặp Python thuần có thể chạy lâu dù không đọc tệp hay kết nối mạng. Khi đó, giảm số phép tính hoặc đổi thuật toán thường có giá trị hơn việc thêm cơ chế chờ bất đồng bộ.

CPU-bound cũng không có nghĩa “chưa dùng hết mọi lõi nên không phải CPU-bound”. Một tác vụ chỉ tận dụng được một lõi vẫn có thể bị giới hạn bởi tốc độ tính toán trên lõi đó.

### 1.3. Đây là đặc điểm của một giai đoạn trong một điều kiện cụ thể

Đừng gắn nhãn cố định cho cả ứng dụng hoặc chỉ dựa vào tên hàm:

| Hoạt động | Phần có thể chờ I/O | Phần có thể dùng nhiều CPU |
|---|---|---|
| Nhập dữ liệu từ tệp | Đọc byte từ thiết bị lưu trữ | Phân tích cú pháp, kiểm tra, biến đổi dữ liệu |
| Xử lý yêu cầu web | Chờ truy vấn hoặc dịch vụ khác trả lời | Kiểm tra quy tắc, tổng hợp, tuần tự hóa kết quả |
| Xuất báo cáo | Ghi tệp hoặc gửi dữ liệu | Sắp xếp, tính chỉ số, dựng nội dung |
| Xử lý ảnh cục bộ | Đọc và ghi ảnh | Giải mã, biến đổi điểm ảnh, mã hóa |

Một luồng xử lý có thể đi qua nhiều pha:

```mermaid
flowchart LR
    A["Đầu vào hữu hạn"] --> B["Đọc dữ liệu: có thể chờ I/O"]
    B --> C["Phân tích và tính toán: có thể bận CPU"]
    C --> D["Ghi kết quả: có thể chờ I/O"]
    D --> E["Đo thời gian từng pha và CPU"]
    E --> F["Xác định pha đang chi phối"]
    F --> G["Thay đổi một yếu tố rồi đo lại"]
```

Đổi kích thước dữ liệu, đổi thiết bị lưu trữ, bật bộ nhớ đệm hoặc tăng số tác vụ đồng thời đều có thể làm điểm nghẽn chuyển sang một pha khác. Tệp vừa đọc nằm trong bộ nhớ đệm của hệ điều hành có thể được đọc lại rất nhanh; lúc ấy phần phân tích nội dung mới chiếm phần lớn thời gian.

Cũng có những giới hạn không nên ép vào hai nhãn này: chờ khóa giữa các luồng, chờ đến lượt trong hàng đợi, thiếu bộ nhớ, bị giới hạn tốc độ hoặc bị hệ điều hành hạn chế tài nguyên. “CPU thấp nhưng chương trình chậm” mới là dấu hiệu cần điều tra, chưa phải kết luận I/O-bound.

## 2. Phân biệt thời gian trôi qua và thời gian CPU

### 2.1. Hai chiếc đồng hồ phục vụ hai câu hỏi khác nhau

- **Thời gian thực trôi qua**, thường gọi là *wall-clock time*: từ lúc bắt đầu tới lúc kết thúc mất bao lâu theo góc nhìn người dùng? Có thể đo khoảng thời gian bằng `time.perf_counter()`.
- **Thời gian CPU của tiến trình**: tiến trình đã tiêu thụ bao nhiêu thời gian xử lý? `time.process_time()` đo tổng thời gian CPU ở chế độ người dùng và hệ thống của tiến trình, không cộng thời gian chỉ ngủ/chờ mà không được chạy trên CPU.

Với một tác vụ tuần tự chạy chủ yếu trên một luồng, có thể hình dung:

```text
thời gian trôi qua ≈ thời gian thực sự tính toán + thời gian không được tính toán
```

Vế “không được tính toán” gồm cả chờ I/O, chờ khóa, chờ lịch chạy và các nguyên nhân khác. Vì vậy phép trừ hai đồng hồ **không phải** phép đo chính xác thời gian I/O.

Trong một thí nghiệm được cô lập, tỷ số sau hữu ích để định hướng:

```text
tỷ số CPU = thời gian CPU của tiến trình / thời gian trôi qua
```

| Kết quả quan sát | Nhận định ban đầu | Cần kiểm tra thêm |
|---|---|---|
| Tỷ số gần 1, một lõi bận | Tính toán có thể đang chi phối | Hàm nào tiêu tốn CPU, thuật toán có phù hợp không |
| Tỷ số nhỏ, tác vụ mất nhiều thời gian | Có khoảng chờ đáng kể | Đang chờ I/O, khóa, hạn mức hay lịch chạy |
| Tỷ số lớn hơn 1 | Tiến trình có thể dùng nhiều luồng tính toán song song | Thư viện native nào tạo luồng, tổng tài nguyên đang dùng |

Đây không phải các ngưỡng phân loại tuyệt đối. `process_time()` tính cho cả tiến trình: nếu một luồng khác cũng đang làm việc, số đo không còn chỉ thuộc về đoạn mã đang khảo sát. Nó cũng **không cộng thời gian CPU của các tiến trình con**. Do đó không dùng riêng tỷ số này để kết luận một chương trình dùng `ProcessPoolExecutor` là “ít dùng CPU”.

### 2.2. Vì sao nhìn một con số CPU có thể gây nhầm?

Một máy có nhiều lõi có thể hiển thị mức sử dụng CPU theo toàn máy hoặc theo từng lõi. Một luồng tính toán bão hòa một lõi không nhất thiết làm chỉ số tổng đạt 100%. Ngược lại, toàn máy bận chưa chắc tiến trình Python đang xét là nguyên nhân.

Khi đo tác vụ thật, cần ghép các bằng chứng:

1. Khoảng thời gian của từng pha xử lý.
2. Thời gian CPU của tiến trình hoặc nhóm tiến trình liên quan.
3. Mức sử dụng CPU theo lõi và theo tiến trình.
4. Dấu hiệu chờ dữ liệu, thời gian truy vấn, độ dài hàng đợi và mức sử dụng đường I/O tương ứng.

Không cần thu thập tất cả mọi chỉ số ngay từ đầu. Bắt đầu bằng một giả thuyết nhỏ, rồi thêm phép đo giúp phân biệt các nguyên nhân còn lại.

## 3. Sản phẩm mẫu: công cụ đo chờ và tính toán cục bộ

**Kịch bản đầu-cuối:** Người phát triển cần một công cụ dòng lệnh để đối chiếu dấu vết chờ và tính toán trước khi khảo sát tác vụ nền của ứng dụng. Đầu vào cố định là bốn khoảng chờ 0,05 giây và các số nguyên từ 0 đến 999.999. Sản phẩm là chương trình hoàn chỉnh bên dưới: thực hiện lần lượt hai công việc, in thời gian wall, CPU, tỷ số CPU/wall cho mỗi công việc và giá trị kiểm tra của phép tính. Không nhận dữ liệu ngoài, không gọi mạng và không tạo worker.

Phần `wait_demo()` dùng `sleep()` để **mô phỏng khoảng chờ**, không phải phép đo tốc độ ổ đĩa hay mạng. Phần `cpu_demo()` thực hiện một số lượng cố định các phép toán bằng Python thuần.

Đây là mã minh họa để đọc và có thể tự chạy trong môi trường học tập; không có kết quả thời gian cố định được giả định cho mọi máy.

```python
from time import perf_counter, process_time, sleep


def measure(label, operation):
    wall_start = perf_counter()
    cpu_start = process_time()

    result = operation()

    cpu_elapsed = process_time() - cpu_start
    wall_elapsed = perf_counter() - wall_start
    ratio = cpu_elapsed / wall_elapsed if wall_elapsed > 0 else None
    ratio_text = f"{ratio:.2f}" if ratio is not None else "không xác định"

    print(
        f"{label}: wall={wall_elapsed:.4f}s, "
        f"cpu={cpu_elapsed:.4f}s, cpu/wall={ratio_text}"
    )
    return result


def wait_demo():
    for _ in range(4):
        sleep(0.05)
    return 4


def cpu_demo():
    checksum = 0
    for number in range(1_000_000):
        checksum = (checksum + number * number) % 1_000_003
    return checksum


if __name__ == "__main__":
    measure("Mô phỏng chờ", wait_demo)
    value = measure("Tính toán Python thuần", cpu_demo)
    print("Giá trị kiểm tra:", value)
```

### Cách đọc, không suy diễn quá mức

- Bốn lần `sleep(0.05)` yêu cầu tổng cộng khoảng 0,2 giây ngủ. Thời gian trôi qua có thể dài hơn do lịch chạy; thời gian CPU thường nhỏ hơn nhiều vì tiến trình không phải tính toán trong khoảng ngủ.
- Vòng lặp tính toán không cố tình chờ dữ liệu. Trong môi trường ít tranh chấp, thời gian CPU thường gần thời gian trôi qua hơn so với ví dụ ngủ.
- Nếu máy đang bận, vòng lặp có thể bị ngắt để tiến trình khác chạy. Khi đó thời gian trôi qua tăng mà thời gian CPU của chính nó không tăng tương ứng.
- Hai công việc có số đo thời gian khác nhau không làm thí nghiệm mất ý nghĩa. Mục đích là phân biệt **cách thời gian được sử dụng**, không phải chứng minh hai hàm có cùng chi phí.

Không thay ví dụ này bằng vòng lặp vô hạn hoặc tự tăng dữ liệu cho tới khi máy hết tài nguyên. Khi cần phép đo rõ hơn, ưu tiên lặp lại số lần hữu hạn và ghi nhận mức biến động.

### Phân tích thiết kế và nhánh biên

1. **Đo hai đồng hồ trong cùng phạm vi:** Mỗi lần gọi `measure()` bao trọn một công việc, nên có thể đối chiếu thời gian người dùng chờ với CPU của tiến trình. Phần in báo cáo nằm sau phép đo để không trộn chi phí xuất kết quả vào công việc.
2. **Giữ đầu vào và kết quả hữu hạn:** Số lần ngủ và số vòng tính được cố định; giá trị kiểm tra giúp phát hiện việc vô tình bỏ phần tính toán khi sửa mã. Thời gian có thể thay đổi giữa các máy nhưng kết quả tính toán phải giữ nguyên với cùng thuật toán.
3. **Chạy tuần tự trước:** Không tạo luồng hay tiến trình trong mẫu cơ sở, tránh làm mờ ý nghĩa của `process_time()` bằng CPU của công việc khác hoặc bỏ sót CPU của worker con.

**Nhánh biên:** Nếu khoảng wall đo được bằng 0, chương trình in tỷ số “không xác định” thay vì chia cho 0 hoặc khẳng định không dùng CPU. Nếu máy bận khiến cả hai tỷ số thấp, chỉ ghi nhận kết quả chưa đủ để phân loại; khảo sát lịch chạy và lặp lại tối đa ba lượt trong môi trường ít tranh chấp, không kết luận mẫu tính toán đã trở thành I/O-bound.

### Một lớp đo không đủ cho ứng dụng dùng nhiều tiến trình

Hàm `measure()` phù hợp để minh họa công việc đồng bộ, được cô lập trong một tiến trình. Nếu công việc chỉ gửi nhiệm vụ cho tiến trình con rồi chờ kết quả, CPU của tiến trình cha có thể rất thấp trong khi các tiến trình con bận tính toán. Khi đó cần đo toàn bộ thời gian hoàn thành và theo dõi CPU của cả nhóm tiến trình, thay vì diễn giải CPU của tiến trình cha là chi phí tính toán tổng.

## 4. Đo một luồng xử lý thật theo từng pha

Giả sử công cụ dòng lệnh nhập một tệp văn bản và tính một số thống kê. Có thể tách thời gian đọc khỏi thời gian phân tích:

```python
from pathlib import Path
from time import perf_counter


def summarize(path):
    read_start = perf_counter()
    text = Path(path).read_text(encoding="utf-8")
    read_seconds = perf_counter() - read_start

    analyze_start = perf_counter()
    lines = text.splitlines()
    word_count = sum(len(line.split()) for line in lines)
    analyze_seconds = perf_counter() - analyze_start

    return {
        "line_count": len(lines),
        "word_count": word_count,
        "read_seconds": read_seconds,
        "analyze_seconds": analyze_seconds,
    }
```

Chỉ áp dụng minh họa này với tệp văn bản nhỏ, tin cậy, đã biết kích thước, chẳng hạn không quá 1 MiB. Hàm đọc toàn bộ tệp vào bộ nhớ và còn tạo thêm các đối tượng khi tách dòng; nó không phải thiết kế nhập tệp lớn cho sản phẩm thực tế.

Tên biến `read_seconds` biểu thị thời gian của lời gọi đọc **và giải mã UTF-8**, không phải chỉ thời gian thiết bị lưu trữ bận. Tương tự, `splitlines()` và `split()` tạo đối tượng trong bộ nhớ. Nếu cần tách nguyên nhân kỹ hơn, phải đo sâu hơn đúng pha đó.

Ví dụ một bộ số liệu **giả định** trên cùng dữ liệu và cùng máy:

| Trạng thái đo | Đọc và giải mã | Phân tích | Tổng hai pha |
|---|---:|---:|---:|
| Lượt dữ liệu chưa sẵn trong bộ đệm | 60 ms | 15 ms | 75 ms |
| Lượt đọc lại có bộ đệm | 3 ms | 15 ms | 18 ms |

Từ bảng này có thể nói pha đọc chi phối lượt đầu và pha phân tích chi phối lượt sau. Chưa thể kết luận mọi lần chạy đều I/O-bound hoặc mọi môi trường sẽ có các con số trên. Cũng không được gọi 60 ms là thời gian “chỉ chờ ổ đĩa”, bởi lời gọi còn giải mã và cấp phát bộ nhớ.

### Quy trình chẩn đoán tối thiểu

1. **Xác định điều cần cải thiện.** Là thời gian xử lý một tệp, thời gian đáp ứng một yêu cầu hay tổng số tác vụ hoàn thành trong một phút?
2. **Chọn đầu vào đại diện và có giới hạn.** Ghi nhận kích thước, số mục, trạng thái bộ đệm và mức đồng thời; giữ các yếu tố đó nhất quán khi so sánh.
3. **Đo bản tuần tự trước.** Tách các pha đọc/chờ, biến đổi, ghi và lấy một đường cơ sở dễ hiểu.
4. **Lặp lại hữu hạn.** Quan sát nhiều lượt, không chọn riêng lượt nhanh nhất. Tách trường hợp có bộ đệm và chưa có bộ đệm nếu chúng có ý nghĩa với ứng dụng.
5. **Kiểm tra giả thuyết bằng thay đổi nhỏ.** Ví dụ giữ nguyên dữ liệu trong bộ nhớ để xem phần tính toán còn mất bao lâu. Ghi rõ rằng thí nghiệm này loại bỏ một phần công việc, không phải phép đo đầu-cuối mới tương đương.
6. **Chỉ thay đổi một yếu tố chính mỗi lần.** Sau khi đổi cách thực hiện, đo lại cùng mục tiêu và kiểm tra kết quả vẫn đúng.

Một bộ phân tích CPU giúp tìm hàm tiêu thụ thời gian tính toán. Tuy nhiên, công cụ báo thời gian trôi qua có thể tính cả thời gian một lời gọi đang chờ; cần biết ý nghĩa đồng hồ của công cụ trước khi gọi một hàm đứng đầu bảng là “hàm ăn CPU”. Với dịch vụ web, nên có thêm dấu thời gian cho truy vấn, lời gọi phụ thuộc và thời gian đợi lấy kết nối.

## 5. Chọn cơ chế đồng thời theo nguyên nhân giới hạn

**Đồng thời** nghĩa là nhiều công việc cùng có tiến triển trong một khoảng thời gian, có thể bằng cách xen kẽ. **Song song** nghĩa là có các công việc thực sự được thực hiện cùng lúc, chẳng hạn trên nhiều lõi. Việc chờ được chồng lấp không đồng nghĩa các phép tính Python đang chạy song song.

| Bằng chứng chính | Hướng thường đáng xem xét | Điều kiện và giới hạn |
|---|---|---|
| Nhiều thao tác độc lập chủ yếu chờ I/O chặn | Nhóm luồng, ví dụ `ThreadPoolExecutor` | Cần giới hạn số luồng, bảo vệ trạng thái dùng chung và xét an toàn của thư viện |
| Nhiều thao tác chờ, thư viện có API bất đồng bộ thực sự | `asyncio` cùng API bất đồng bộ tương thích | Không được chặn vòng lặp sự kiện; vẫn cần giới hạn tác vụ và kết nối |
| Nhiều phần tính toán Python thuần độc lập | Tối ưu thuật toán, rồi cân nhắc nhóm tiến trình | Có chi phí tạo tiến trình, truyền dữ liệu và dùng thêm bộ nhớ |
| Tính toán chủ yếu trong thư viện native | Đo cách thư viện sử dụng CPU và luồng | Thư viện có thể tự song song hoặc giải phóng GIL; không suy từ tên hàm |
| Chờ khóa hoặc hàng đợi nội bộ | Xem lại phạm vi khóa, chia sẻ dữ liệu và sức chứa | Thêm tác vụ có thể chỉ làm hàng chờ dài hơn |

### 5.1. Luồng không biến mọi tính toán Python thành song song

Trong bản dựng CPython thông thường có **GIL** (*Global Interpreter Lock*), tại một thời điểm chỉ một luồng thực thi bytecode Python trong một tiến trình. Bởi vậy, chia một vòng lặp Python thuần thành nhiều luồng thường không làm phần tính toán đó chạy nhanh hơn trên nhiều lõi; chi phí điều phối có thể khiến nó chậm hơn.

Trong nhiều thao tác I/O chặn, CPython có thể nhả GIL khi chờ. Một luồng chờ dữ liệu không nhất thiết ngăn luồng khác tiếp tục, nên nhóm luồng có thể giúp chồng lấp các khoảng chờ độc lập.

Đây không phải khẳng định “luồng Python không bao giờ chạy song song”. Một số thư viện native giải phóng GIL khi tính toán; bản dựng hoặc cách triển khai Python khác cũng có thể có cơ chế khác. Khi triển khai thực tế, cần biết môi trường đang dùng. Ngoại lệ về GIL không loại bỏ yêu cầu đồng bộ dữ liệu dùng chung.

### 5.2. `async def` không tự làm một hàm bớt dùng CPU

Vòng lặp sự kiện của `asyncio` thường chạy các tác vụ trên một luồng. Nó chuyển sang tác vụ khác khi tác vụ hiện tại nhường quyền tại một điểm chờ phù hợp. Viết lại chữ ký hàm thành `async def` không tự chuyển thân hàm sang luồng khác, cũng không biến thư viện I/O đồng bộ thành bất đồng bộ.

- Gọi `time.sleep()` trực tiếp trong coroutine sẽ chặn luồng đang chạy vòng lặp sự kiện. `await asyncio.sleep()` mới là cách chờ nhường quyền trong ví dụ hẹn giờ của `asyncio`.
- Chạy một vòng lặp tính toán dài trong coroutine vẫn giữ bận luồng đó, làm các tác vụ khác chậm phản hồi.
- Thêm `await` trước một biểu thức không biến mọi phép tính thành công việc nền. Biểu thức phải hỗ trợ giao thức chờ, và cần hiểu thao tác bên dưới có thực sự nhường quyền hay không.
- Đọc tệp bằng `Path.read_text()` vẫn là lời gọi đồng bộ. Khi cần tích hợp vào luồng xử lý bất đồng bộ, có thể chuyển công việc I/O chặn phù hợp sang nhóm luồng, chẳng hạn qua `asyncio.to_thread()`; đó không phải I/O đĩa bất đồng bộ tự sinh ra bởi `async def`.

Với dịch vụ ASGI, chạy tính toán dài hoặc I/O đồng bộ ngay trên vòng lặp sự kiện có thể ảnh hưởng cả các yêu cầu khác. Với mô hình WSGI đồng bộ, yêu cầu đang chờ thường vẫn chiếm một worker xử lý. Hai mô hình có cách tổ chức khác nhau nhưng đều cần biết thời gian nằm ở đâu và giới hạn tài nguyên nào đang bị giữ.

### 5.3. Tiến trình có ích khi phần việc đủ lớn và chia được

Các tiến trình có bộ nhớ và bộ thông dịch riêng, nên có thể tận dụng nhiều lõi cho các phần tính toán độc lập mà không cùng chia sẻ một GIL của tiến trình cha. Tuy nhiên, việc gửi một nhiệm vụ sang tiến trình khác không miễn phí:

- Có chi phí khởi tạo và quản lý worker.
- Đối số và kết quả thường phải được tuần tự hóa, truyền đi rồi dựng lại.
- Dữ liệu có thể bị sao chép, làm tăng bộ nhớ sử dụng.
- Kết quả lỗi và vòng đời các worker cần được quản lý rõ ràng.

Không nên tạo một tiến trình cho mỗi phép tính rất nhỏ. Cũng không nên chuyển nguyên một tập dữ liệu lớn qua lại cho từng mục nếu chi phí truyền vượt chi phí tính. Trước hết hãy giảm công việc thừa, chọn thuật toán phù hợp và chia thành các lô độc lập đủ lớn. Khi dùng ví dụ đa tiến trình trong chương trình thật, còn cần tổ chức điểm vào và hàm worker phù hợp với cơ chế khởi động tiến trình của môi trường đích.

## 6. Vì sao thêm đồng thời không phải lúc nào cũng nhanh hơn?

### 6.1. Chồng lấp chờ chủ yếu giúp tổng lưu lượng

Giả sử một nhiệm vụ có 20 ms tính toán và 180 ms chờ, tổng cộng 200 ms. Nếu chỉ có một nhiệm vụ, cho phép mười nhiệm vụ đồng thời không tự rút ngắn khoảng chờ 180 ms của chính nhiệm vụ đó.

Nếu có nhiều nhiệm vụ độc lập, hệ thống có thể xử lý công việc khác trong lúc nhiệm vụ này chờ. Khi tài nguyên bên ngoài còn khả năng phục vụ, **thông lượng** có thể tăng, dù **độ trễ** của từng nhiệm vụ không giảm tương ứng.

Hai mục tiêu cần tách biệt:

- **Độ trễ:** một nhiệm vụ mất bao lâu từ lúc được nhận tới lúc hoàn thành?
- **Thông lượng:** trong một đơn vị thời gian hoàn thành được bao nhiêu nhiệm vụ?

Khi hệ thống bị quá tải, hàng đợi dài hơn có thể làm độ trễ tăng dù chương trình vẫn hoàn thành nhiều việc mỗi giây.

### 6.2. Mỗi đường I/O đều có sức chứa hữu hạn

Nhiều luồng đọc cùng một thiết bị lưu trữ không tạo ra băng thông vô hạn. Nếu thiết bị đã bão hòa, thêm luồng có thể làm tăng tranh chấp hoặc làm mẫu truy cập kém hiệu quả. Tương tự, tăng số yêu cầu truy vấn không tự tăng số kết nối hoặc năng lực xử lý của cơ sở dữ liệu.

Trong ứng dụng, nên giới hạn lượng công việc đang chạy, chẳng hạn bằng kích thước nhóm worker hoặc semaphore. Giới hạn này cần dựa trên phép đo, bộ nhớ, số kết nối và khả năng của thành phần phụ thuộc, không chỉ dựa trên số lõi CPU. Khi đầu vào đến nhanh hơn đầu ra, cần cơ chế làm chậm hoặc từ chối đầu vào có kiểm soát thay vì tích hàng đợi không giới hạn.

### 6.3. Phần không được cải thiện đặt trần cho lợi ích

Giả sử một tác vụ tuần tự mất 100 ms, gồm:

- 70 ms tính toán;
- 30 ms chờ I/O.

Ngay cả trong giả định lý tưởng loại bỏ được toàn bộ 30 ms chờ, tác vụ vẫn cần 70 ms tính toán. Tốc độ tăng tối đa theo giả định này là:

```text
100 / 70 ≈ 1,43 lần
```

Đây là cách suy nghĩ về giới hạn của tối ưu một phần công việc, không phải lời hứa rằng dùng `asyncio` sẽ xóa được mọi thời gian chờ. Nếu tối ưu I/O chỉ tiết kiệm được 10 ms thì tổng thời gian mới là 90 ms, không phải 70 ms.

Ngược lại, khi đã chồng lấp được nhiều khoảng chờ, CPU vốn chưa bận có thể trở thành điểm nghẽn mới. Cần đo lại sau mỗi thay đổi lớn thay vì giữ nguyên nhãn I/O-bound ban đầu.

## 7. Vận dụng vào quyết định phát triển ứng dụng

### Trường hợp A: công cụ nhập tệp chạy chậm

Một công cụ đọc các tệp văn bản rồi thực hiện nhiều phép biến đổi chuỗi. Chưa đo gì mà thay toàn bộ vòng lặp bằng `asyncio` là quyết định sớm.

Hướng làm hợp lý:

1. Đo riêng đọc dữ liệu và biến đổi nội dung trên bộ tệp nhỏ, cố định.
2. Ghi nhận bộ đệm ảnh hưởng kết quả như thế nào.
3. Nếu biến đổi chiếm phần lớn CPU, giảm số lần quét và số đối tượng trung gian trước khi cân nhắc chia tiến trình.
4. Nếu chờ đọc chi phối, thử mức đồng thời thấp, có giới hạn và so sánh với bản tuần tự. Không giả định nhiều luồng luôn nhanh hơn trên cùng một thiết bị.

### Trường hợp B: yêu cầu web chủ yếu chờ dữ liệu

Một yêu cầu có phần tính toán ngắn nhưng phải chờ nhiều thao tác đọc độc lập. Nếu các thư viện hỗ trợ bất đồng bộ và giới hạn kết nối cho phép, tổ chức chờ đồng thời có thể cải thiện khả năng phục vụ nhiều yêu cầu.

Tuy vậy, hai thao tác phụ thuộc kết quả của nhau không thể tùy tiện chạy cùng lúc. Nếu bước sau cần mã định danh do bước trước tạo ra, vẫn phải giữ quan hệ phụ thuộc. Đồng thời cũng không thay thế việc đặt thời hạn chờ và xử lý lỗi khi một thành phần phụ thuộc không phản hồi.

### Trường hợp C: tác vụ nền tính điểm bằng Python thuần

Các bản ghi đã ở trong bộ nhớ nhưng tính điểm vẫn bận một lõi trong phần lớn thời gian. Đó là bằng chứng hướng tới CPU-bound.

Ưu tiên xem lại thuật toán, tránh tính lại và chọn cấu trúc dữ liệu phù hợp. Nếu các lô bản ghi độc lập và đủ lớn, có thể đánh giá nhóm tiến trình. Nhóm luồng không phải lựa chọn mặc định để tăng tốc bytecode Python trong CPython có GIL. Nếu đổi sang thư viện native, phải đo lại: thư viện có thể tự dùng nhiều lõi, và thêm một tầng song song bên ngoài có thể tạo quá nhiều luồng.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Kết luận “I/O-bound” ngay khi CPU/wall thấp | Chờ khóa, lịch chạy hoặc hàng đợi cũng làm CPU thấp; chọn nhầm cơ chế tối ưu | Đo từng pha và thời gian chờ khóa/kết nối để xác định đang chờ gì trước khi thử đồng thời |
| Xem thời gian đọc lại tệp là tốc độ đọc luôn có | Bộ đệm có thể loại phần chờ thiết bị; kết luận sai cho lượt đọc đầu | Ghi rõ trạng thái bộ đệm, tách số liệu lượt đầu và lượt đọc lại thay vì gộp trung bình |
| Đổi vòng lặp tính toán thành `async def` rồi mong các yêu cầu khác vẫn phản hồi | Vòng lặp không nhường quyền giữ bận luồng sự kiện | Tối ưu thuật toán; với CPU Python thuần đủ lớn, cân nhắc nhóm tiến trình có giới hạn thay vì chỉ đổi chữ ký hàm |
| Thêm nhiều luồng cho bytecode Python thuần trong CPython có GIL | Các luồng tranh GIL và tốn điều phối mà không khai thác nhiều lõi cho phần đó | Đo bản tuần tự, giảm công việc thừa rồi so sánh phương án chia lô cho tiến trình |
| Dùng CPU thấp của cha để khẳng định nhóm tiến trình ít tính toán | `process_time()` không cộng CPU của con; bỏ sót nơi thực sự tiêu thụ tài nguyên | Theo dõi CPU của nhóm cha/con và wall đầu-cuối, gồm chi phí truyền dữ liệu |
| Tăng đồng thời không giới hạn khi I/O chậm | Sức chứa thiết bị hoặc số kết nối hữu hạn; hàng đợi và độ trễ tăng | Đặt giới hạn worker, kết nối và hàng đợi; chỉ tăng từng mức nhỏ khi phép đo còn cho thấy lợi ích |

## Bài thực hành

Các số liệu sau là dữ kiện giả định để phân tích trên giấy; không cần tạo tải hoặc chạy bài đo trên hệ thống thật.

1. **Cơ bản, đọc hai đồng hồ:** Một pha đọc và giải mã có wall 80 ms, CPU 6 ms; pha biến đổi kế tiếp có wall 30 ms, CPU 29 ms. Hãy tính hai tỷ số CPU/wall, xác định giả thuyết cho từng pha và nêu một phép đo còn thiếu trước khi gọi pha đầu là I/O-bound.
2. **Trường hợp biên, CPU thấp:** Một tác vụ mất 2 giây, dùng 0,05 giây CPU. Dấu vết cho thấy 1,8 giây nằm trong lúc đợi lấy khóa dùng chung; không có đọc/ghi trong khoảng đó. Viết kết luận về điểm nghẽn, một sửa đổi thiết kế và một chỉ số phải đo lại. Không dùng “thêm luồng” làm câu trả lời mặc định.
3. **Thiết kế chờ có giới hạn:** Một công cụ kiểm tra dùng sáu công việc mô phỏng độc lập, mỗi công việc gọi `time.sleep(0.05)` trực tiếp trong coroutine. Yêu cầu giữ vòng lặp sự kiện phản hồi và cho tối đa hai công việc vào phần chờ. Viết phần chương trình `asyncio` hoàn chỉnh, chỉ dùng thư viện chuẩn và bộ hẹn giờ, in ra danh sách `[0, 1, 2, 3, 4, 5]` sau khi thu đủ kết quả; không khẳng định thời gian chạy chính xác.
4. **Tổng hợp, quyết định dùng tiến trình:** Bốn lô Python thuần độc lập có dữ liệu đã ở trong bộ nhớ, tổng CPU và wall tuần tự đều là 120 ms. Mô hình dự toán cho hai worker là `T_mới = 120 / 2 + 80` ms, trong đó 80 ms là tổng chi phí bổ sung giả định không chồng lấp. Tính dự toán, quyết định có chọn nhóm tiến trình ngay không, rồi nêu hai điều phải kiểm chứng nếu thử lại với lô lớn hơn. Mục tiêu là giảm thời gian hoàn thành toàn bộ bốn lô và giữ kết quả đúng.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. Pha đầu có tỷ số `6/80 = 0,075`; pha sau `29/30 ≈ 0,967`. Pha sau có dấu hiệu tính toán chi phối, còn pha đầu có khoảng không dùng CPU lớn. Cần đo dấu vết đọc/chờ thiết bị hoặc kiểm tra chờ khóa và lịch chạy; thời gian đọc còn bao gồm giải mã nên tỷ số chưa đủ để kết luận riêng về I/O.
2. Điểm nghẽn quan sát được là tranh chấp khóa, không phải bằng chứng chờ I/O. Có thể tính phần dữ liệu riêng ngoài khóa rồi chỉ giữ khóa khi cập nhật trạng thái chung, nhưng phải bảo toàn tính nhất quán. Đo lại thời gian đợi khóa và thời gian đầu-cuối trên cùng đầu vào vì rút ngắn vùng khóa chỉ hữu ích khi giảm được thời gian chờ thực tế.
3. Một chương trình đáp ứng yêu cầu:

```python
import asyncio


async def check_one(index, limit):
    async with limit:
        await asyncio.sleep(0.05)
        return index


async def main():
    limit = asyncio.Semaphore(2)
    results = await asyncio.gather(
        *(check_one(index, limit) for index in range(6))
    )
    print(results)


if __name__ == "__main__":
    asyncio.run(main())
```

`asyncio.sleep()` nhường quyền thay vì chặn luồng, semaphore giới hạn hai công việc trong vùng chờ. Chỉ tạo sáu coroutine và `gather()` trả kết quả theo thứ tự đối số, nên danh sách in ra đúng thứ tự dù lịch chạy có thể khác nhau. Đây là mô phỏng bộ hẹn giờ, không đo năng lực I/O thật.

4. Dự toán là `60 + 80 = 140 ms`, chậm hơn mốc tuần tự 120 ms, nên chưa chọn nhóm tiến trình với lô này. Khi tăng kích thước lô có giới hạn, phải kiểm chứng chi phí khởi tạo/truyền dữ liệu và wall đầu-cuối thực đo, đồng thời đối chiếu kết quả từng lô với bản tuần tự. Mô hình đơn giản không thay thế phép đo và CPU của cha không đại diện CPU toàn nhóm.

</details>

## Câu hỏi tự kiểm tra

Hãy nêu bằng chứng còn thiếu trước khi chọn cơ chế thực hiện cho từng tình huống:

1. Một tác vụ mất 5 giây, tiến trình chỉ dùng 0,1 giây CPU. Có thể kết luận chắc chắn nó I/O-bound không?
2. Đọc lại cùng một tệp nhanh hơn nhiều, nhưng thời gian tính thống kê không đổi. Vì sao nhãn điểm nghẽn có thể thay đổi?
3. Một coroutine chạy vòng lặp tính toán dài, không có điểm nhường quyền. Các coroutine khác có tự tiếp tục chạy chỉ vì hàm được khai báo `async def` không?
4. Một phép biến đổi Python thuần độc lập theo từng lô. Tại sao cần so sánh chi phí truyền dữ liệu trước khi dùng nhiều tiến trình?
5. Một chương trình gửi tính toán cho bốn tiến trình con. Tiến trình cha dùng rất ít CPU. Điều đó có chứng minh toàn bộ công việc chủ yếu đang chờ I/O không?

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. Chưa. Cần xác định nó chờ I/O hay chờ khóa, lịch chạy, hàng đợi hoặc bộ hẹn giờ. CPU thấp chỉ cho biết tiến trình ít được dùng để tính trong khoảng đang đo.
2. Bộ nhớ đệm có thể làm pha đọc rẻ đi. Khi đó cùng một phần tính toán trở thành tỷ trọng lớn hơn của tổng thời gian.
3. Không. Trong một vòng lặp sự kiện trên một luồng, công việc tính toán đó giữ luồng bận cho tới khi nó nhường quyền hoặc kết thúc.
4. Tính toán được song song hóa có thể không bù nổi chi phí tạo worker, tuần tự hóa và sao chép dữ liệu. Lô quá nhỏ hoặc dữ liệu truyền quá lớn dễ làm lợi ích biến mất.
5. Không. Phải xét CPU và công việc của các tiến trình con; `process_time()` của cha không cộng CPU của chúng.

</details>

## Checklist trước khi xuất bản

- [ ] Đã xác định mục tiêu đo là độ trễ hay thông lượng và ghi rõ phạm vi tác vụ.
- [ ] Đầu vào, số lần lặp và mức đồng thời đều hữu hạn, có mốc tuần tự để đối chiếu.
- [ ] Đã tách pha đọc/chờ, tính toán và ghi thay vì gắn một nhãn cho toàn ứng dụng.
- [ ] Đã dùng đúng đồng hồ wall và CPU, xử lý trường hợp mẫu đo quá ngắn.
- [ ] Đã kiểm tra chờ khóa, lịch chạy và hàng đợi trước khi kết luận từ CPU thấp.
- [ ] Đã ghi trạng thái bộ đệm, điều kiện máy và mức biến động giữa các lượt đo.
- [ ] Khi có tiến trình con, đã xét CPU toàn nhóm và chi phí tạo worker, truyền dữ liệu.
- [ ] Khi dùng `asyncio`, không còn lời gọi chặn trực tiếp trong đường chạy cần phản hồi.
- [ ] Đã giới hạn worker, kết nối và lượng công việc chờ theo sức chứa tài nguyên.
- [ ] Đã đối chiếu kết quả đúng và đo lại đầu-cuối sau thay đổi, không chỉ báo một pha nhanh hơn.

## Tổng kết

Điểm cốt lõi là **đo phần bận tính toán, xác định phần đang chờ và chỉ sau đó chọn cơ chế đồng thời**. I/O-bound gợi ý khả năng tận dụng thời gian chờ; CPU-bound gợi ý giảm hoặc phân phối công việc tính toán. Cả hai đều cần giới hạn tài nguyên và đo lại trên mục tiêu thật của ứng dụng.

## Tài liệu tham khảo

- [Python: `time`](https://docs.python.org/3/library/time.html): Tra ý nghĩa của `perf_counter()`, `process_time()` và `sleep()` để phân biệt thời gian trôi qua với thời gian CPU.
- [Python: `concurrent.futures`](https://docs.python.org/3/library/concurrent.futures.html): Tra nhóm luồng, nhóm tiến trình và các ràng buộc của việc thực thi công việc qua executor.
- [Python: asyncio Tasks](https://docs.python.org/3/library/asyncio-task.html): Tra cơ chế lập lịch coroutine, `asyncio.sleep()`, `gather()` và `to_thread()` khi tích hợp công việc chờ.
- [Python: `threading`, GIL and performance considerations](https://docs.python.org/3/library/threading.html#gil-and-performance-considerations): Đối chiếu giới hạn GIL của CPython và lưu ý về các bản dựng free-threaded.
