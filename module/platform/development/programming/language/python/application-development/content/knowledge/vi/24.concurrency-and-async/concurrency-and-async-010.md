# Khác biệt về tạo process, chia sẻ dữ liệu và tương thích hệ điều hành

> **Trọng tâm bài học:** Phân biệt cách tạo process với cách dữ liệu được trao đổi giữa các process trên từng hệ điều hành và phiên bản Python. **Nguyên tắc cốt lõi:** Thiết kế module import an toàn, đầu vào/đầu ra tường minh và chủ sở hữu tài nguyên rõ ràng thay vì dựa vào biến toàn cục được kế thừa.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt `spawn`, `fork`, `forkserver` và giải thích vì sao cùng một chương trình có thể khác hành vi theo hệ điều hành hoặc phiên bản Python.
- Thiết kế điểm khởi chạy an toàn khi module được import lại trong process con.
- Chọn truyền thông điệp, bộ nhớ dùng chung hoặc kho dữ liệu ngoài process theo nhu cầu nhất quán và vòng đời dữ liệu.
- Sử dụng context tường minh, đối tượng truyền được qua ranh giới process và quy trình thu hồi worker rõ ràng.
- Đặt process pool vào đúng vòng đời ứng dụng dòng lệnh, dịch vụ WSGI/ASGI hoặc tác vụ nền.

Một công cụ dòng lệnh tổng hợp dữ liệu có thể chạy tốt trên Linux nhưng lỗi khi đóng gói cho Windows. Một dịch vụ web có thể hoạt động trên máy phát triển macOS nhưng treo sau khi tạo worker trên máy chủ. Trong cả hai trường hợp, nguyên nhân có thể không nằm ở thuật toán mà ở giả định sai về cách process được tạo và dữ liệu đi qua ranh giới process.

Trong phát triển ứng dụng Python, quyết định dùng process ảnh hưởng đến cấu trúc module, khởi tạo kết nối cơ sở dữ liệu, tích hợp API, tác vụ nền, kiểm thử và phát hành. Bài này tập trung vào ba câu hỏi: process con bắt đầu với trạng thái nào, dữ liệu nào thực sự được chia sẻ, và thiết kế nào có thể chuyển giữa các hệ điều hành mà không dựa vào tình cờ.

Các ví dụ dùng thư viện chuẩn, dữ liệu số nhỏ có sẵn trong bộ nhớ, tối đa hai worker, không gọi mạng, không truy cập cơ sở dữ liệu và không ghi tệp dữ liệu. Chúng minh họa ngữ nghĩa, không phải phép đo hiệu năng. Các kết quả nêu trong bài là kết quả dự kiến để tự đối chiếu, không phải bản ghi chạy chương trình.

## 1. Process là ranh giới bộ nhớ, không chỉ là một cách chạy hàm

**Process** là một tiến trình của hệ điều hành với không gian địa chỉ và tài nguyên riêng. Hai process có thể cùng chạy mã nguồn Python nhưng không mặc nhiên dùng chung cùng một đối tượng Python.

| Mô hình | Đơn vị được lập lịch | Trạng thái Python thông thường | Điểm cần chú ý |
| --- | --- | --- | --- |
| Coroutine trong một event loop | Task hợp tác nhường quyền tại điểm chờ | Cùng nằm trong process của event loop | Hàm tính toán đồng bộ kéo dài có thể chặn event loop |
| Thread trong một process | Luồng hệ điều hành | Có thể truy cập cùng các đối tượng trong process | Phải kiểm soát truy cập đồng thời và trạng thái không an toàn với thread |
| Nhiều process | Nhiều tiến trình hệ điều hành | Mỗi process có heap riêng | Phải thiết kế truyền dữ liệu, khởi tạo và dọn tài nguyên |

Với CPython thông thường có GIL, process là một lựa chọn để phân tách công việc tính toán Python thuần trên nhiều lõi. Điều đó không có nghĩa mọi công việc đều nên chuyển sang process: khởi tạo worker, sao chép dữ liệu và nhận kết quả cũng tốn thời gian. Thư viện tính toán giải phóng GIL và các bản Python có cấu hình khác có thể làm thay đổi lựa chọn, nên cần đánh giá workload thực tế.

Một coroutine không tự tạo process. Một hàm được gửi vào executor chạy ở đâu phụ thuộc loại executor. Tương tự, tùy chọn “web worker” của máy chủ triển khai không đồng nghĩa với “worker” trong `multiprocessing`; chúng là những tầng quản lý riêng.

### Bản sao không phải bộ nhớ chia sẻ

Giả sử process cha có:

```python
settings = {"batch_size": 20}
```

Nếu process con nhận một bản sao của `settings` rồi đổi `batch_size` thành `40`, process cha vẫn có giá trị `20`. Việc hai phía có cùng tên biến hoặc cùng nội dung ban đầu không chứng minh rằng chúng đang sửa chung một vùng dữ liệu.

Ngay cả với `fork`, trạng thái ban đầu giống cha cũng không biến `dict` thành một cơ sở dữ liệu dùng chung. Cần tách rõ:

1. **Kế thừa trạng thái lúc khởi tạo**: process con bắt đầu từ trạng thái nào.
2. **Trao đổi sau khởi tạo**: thay đổi ở một process đến process khác bằng cơ chế nào.

## 2. Ba cách khởi tạo process

Một *start method* quy định cách `multiprocessing` dựng process con. Nó không quy định thuật toán phân chia công việc, cũng không tự cung cấp nhất quán dữ liệu cho ứng dụng.

### `spawn`: bắt đầu bằng một interpreter mới

Process con khởi động interpreter Python mới và nạp phần mã cần thiết. Vì vậy, đừng coi các biến toàn cục mà cha đã sửa lúc chạy là cấu hình đầu vào của con. Hãy truyền cấu hình cần thiết qua tham số hoặc khởi tạo trong worker.

Từ góc nhìn thiết kế ứng dụng, `spawn` buộc ranh giới phụ thuộc trở nên rõ: hàm cần import được, đối tượng cần truyền được, module không được tự khởi động công việc chỉ vì bị import. Chi phí khởi động thường dễ nhận thấy nếu ứng dụng import nhiều thư viện hoặc tạo process cho từng tác vụ rất nhỏ.

### `fork`: bắt đầu từ ảnh trạng thái của process gọi

Ở mức khái niệm, process con bắt đầu từ ảnh bộ nhớ của process gọi tại thời điểm fork. Trên các hệ thống sử dụng copy-on-write, một số trang nhớ có thể chưa bị sao chép vật lý ngay; khi ghi, chúng có thể tách ra. Đây là cơ chế tối ưu bộ nhớ của hệ điều hành, không phải giao thức chia sẻ thay đổi giữa các process.

Một rủi ro khác là trạng thái thư viện, luồng và khóa đã tồn tại trước khi fork. Ví dụ, một luồng đang giữ khóa nội bộ nhưng luồng đó không tiếp tục tồn tại trong process con; không thể suy rằng mọi tài nguyên kế thừa đều sử dụng được an toàn. Không nên dùng `fork` như cách “mang nguyên” kết nối cơ sở dữ liệu hay HTTP client sang worker.

Python cảnh báo việc trộn nhiều thread với `os.fork()`; từ 3.12 có `DeprecationWarning` khi Python phát hiện process có nhiều thread. macOS còn có rủi ro với các API hệ thống cấp cao. Việc không thấy cảnh báo không chứng minh thiết kế an toàn. Xem [tài liệu chính thức về `os.fork()`](https://docs.python.org/3.14/library/os.html#os.fork).

### `forkserver`: nhờ một process trung gian tạo worker

Một process máy chủ chuyên trách nhận yêu cầu tạo worker bằng fork. Worker không được tạo trực tiếp từ toàn bộ trạng thái đang biến đổi của process ứng dụng gọi yêu cầu. Vì vậy, không nên trông đợi các thay đổi tùy ý trong biến toàn cục của ứng dụng sẽ xuất hiện trong worker.

Thiết kế này giảm một nhóm rủi ro liên quan đến fork trực tiếp từ ứng dụng nhiều thread. Nó không làm cho khóa hoặc tài nguyên bên ngoài trở nên an toàn một cách tự động, cũng không thay thế yêu cầu import và truyền dữ liệu rõ ràng. Bản thân server có thể bị ảnh hưởng bởi import có tác dụng phụ, chẳng hạn thư viện tạo thread khi được nạp.

| Khía cạnh | `spawn` | `fork` | `forkserver` |
| --- | --- | --- | --- |
| Nguồn trạng thái khởi đầu | Interpreter mới | Ảnh process gọi fork | Process server chuyên trách |
| Dựa vào global cha vừa sửa | Không nên | Có thể thấy ảnh tại lúc fork, nhưng không có đồng bộ về sau | Không nên |
| Chi phí nổi bật cần đo | Khởi động và import | Kế thừa trạng thái, bộ nhớ khi thay đổi | Khởi tạo server và tạo worker qua server |
| Giả định thiết kế dễ gây lỗi | Import module là vô hại | Mọi tài nguyên kế thừa đều an toàn | Worker là bản sao mới nhất của ứng dụng gọi |
| Mục tiêu thực tế | Ranh giới khởi tạo rõ | Chỉ dùng khi có lý do và kiểm chứng phù hợp | Tránh fork trực tiếp từ process ứng dụng phức tạp |

Không có bảng xếp hạng tốc độ đúng cho mọi ứng dụng. Khối lượng import, kích thước dữ liệu, số lần tạo worker và hành vi của thư viện native đều ảnh hưởng kết quả.

## 3. Mặc định phụ thuộc cả hệ điều hành lẫn phiên bản Python

Không dùng quy tắc “Linux luôn fork” trong thiết kế hoặc hướng dẫn triển khai. Cần ghi cả phiên bản Python, start method và loại môi trường chạy.

| Môi trường | Mặc định cần biết |
| --- | --- |
| Windows, Python 3.13 và 3.14 | `spawn` |
| macOS, Python 3.8–3.14 | `spawn` |
| Linux/POSIX ngoài macOS, Python 3.13 | `fork` |
| Linux/POSIX ngoài macOS có hỗ trợ `forkserver`, Python 3.14 | Chuyển sang `forkserver`, có ngoại lệ theo bản vá và môi trường nêu dưới đây |

Mốc trước 3.14 được mô tả trong [tài liệu `multiprocessing` Python 3.13](https://docs.python.org/3.13/library/multiprocessing.html#contexts-and-start-methods). Từ Python 3.14, `fork` không còn là mặc định trên nền tảng nào. Theo tài liệu 3.14 hiện hành, từ **3.14.9**, nơi lẽ ra dùng `forkserver` nhưng không có thư mục tạm ghi được sẽ mặc định sang `spawn`; trước bản vá này, tạo process trong điều kiện đó có thể thất bại. `forkserver` cần khả năng nền tảng tương ứng, không phải mọi môi trường mang nhãn POSIX đều giống nhau. Xem [quy định phiên bản và start method của Python 3.14](https://docs.python.org/3.14/library/multiprocessing.html#contexts-and-start-methods).

Các dòng trên nói về mặc định của thư viện khi chưa bị ứng dụng hoặc thư viện khác chọn lại. Bản phân phối, trình đóng gói và môi trường hạn chế vẫn cần được kiểm chứng. Windows không cung cấp `fork` qua `multiprocessing`; không thể sửa lỗi Windows bằng cách ép tên này.

Có thể đặt đoạn quan sát sau trong một chương trình dòng lệnh thông thường để ghi thông tin chẩn đoán, không tạo worker:

```python
import multiprocessing as mp
import sys


def show_process_environment():
    print("python:", sys.version.split()[0])
    print("platform:", sys.platform)
    print("available:", mp.get_all_start_methods())
    print("selected:", mp.get_start_method(allow_none=True))


if __name__ == "__main__":
    show_process_environment()
```

`selected` có thể là `None` nếu chưa chọn global start method. Đây không phải lỗi và cũng không phải tên một phương thức. Danh sách `available` cho biết các lựa chọn nền tảng hỗ trợ, không bảo đảm mọi lựa chọn đều phù hợp với các thư viện ứng dụng đang dùng.

## 4. Thiết kế module để import không khởi động ứng dụng lần nữa

### Tách định nghĩa và hành động

Một cấu trúc dễ chuyển nền tảng thường có:

- Hàm worker định nghĩa ở cấp module, có thể import theo tên.
- Đầu vào là dữ liệu và cấu hình rõ ràng, không phải trạng thái ẩn của giao diện hoặc request hiện tại.
- Hàm `main()` chịu trách nhiệm phân tích tham số, chọn context và quản lý vòng đời pool.
- Lời gọi `main()` được bảo vệ bằng `if __name__ == "__main__":`.

Không đặt việc tạo pool, mở kết nối, đăng ký job hay chạy server ở cấp module chỉ để tiện dùng biến toàn cục. Với cách nạp lại module trong process con, những tác dụng phụ đó có thể xảy ra ngoài ý muốn. Guard không làm mọi dòng trong module biến mất: các import và biểu thức cấp module bên ngoài guard vẫn được đánh giá.

Với gói dòng lệnh có `__main__.py`, nên đặt hàm worker trong một module có tên import ổn định, chẳng hạn `myapp.workers`, thay vì phụ thuộc vào định nghĩa chỉ có ở entry point. Cần cài gói và các phụ thuộc của worker trong chính môi trường Python dùng để chạy ứng dụng.

### Hàm và đối tượng cần truyền được

Khi dùng `spawn` hoặc `forkserver`, thiết kế theo hướng callable và dữ liệu có thể được tuần tự hóa, rồi dựng lại ở process con. Với `ProcessPoolExecutor`, yêu cầu đối với tác vụ và kết quả vẫn tồn tại ngay cả khi pool được tạo bằng `fork`, bởi công việc đi qua kênh giao tiếp của pool.

Phân biệt các loại dữ liệu:

| Thường phù hợp với ví dụ dùng thư viện chuẩn | Cần thay bằng mô tả hoặc khởi tạo tại worker |
| --- | --- |
| `int`, `str`, tuple/list/dict chứa dữ liệu đơn giản | Kết nối cơ sở dữ liệu đang mở |
| Mã công việc, giới hạn số lượng, tùy chọn tính toán | HTTP client hoặc socket đang hoạt động |
| Đường dẫn đã chuẩn hóa, cấu hình nhỏ | Request object, event loop, generator đang chạy |
| Hàm worker ở module import được | Lambda, hàm lồng phụ thuộc closure, đối tượng khóa không đúng loại/context |

Hàm Python thường được pickle theo tên đủ điều kiện, không phải bằng cách chuyển toàn bộ mã hàm và trạng thái xung quanh. Vì vậy, hàm tồn tại trong một phiên REPL không đồng nghĩa worker mới import được nó. Không xem việc pickle thành công một đối tượng là bằng chứng rằng tài nguyên bên ngoài mà nó đại diện có thể dùng chung an toàn.

`pickle` chỉ dành cho nguồn dữ liệu tin cậy; dữ liệu pickle không tin cậy có thể thực thi mã khi được nạp. Trong bài này, thông điệp được tạo nội bộ, không nhận pickle từ tệp tải về hay API. Tham khảo [quy tắc tuần tự hóa và cảnh báo của `pickle`](https://docs.python.org/3.14/library/pickle.html).

### Chọn context tại biên ứng dụng

`mp.get_context("spawn")` tạo context để ứng dụng dùng rõ ràng. Từ context đó, tạo `Process`, `Queue`, `Lock`, `Value` hoặc pool liên quan. Tránh tạo khóa bằng một context rồi đưa vào process của context khác.

`set_start_method()` thay đổi lựa chọn toàn cục, nên không phải thao tác một thư viện tiện ích được quyền tự làm khi import. Thư viện nên nhận context hoặc executor từ ứng dụng gọi. Việc một thư viện ép global method có thể làm hỏng giả định của thư viện khác.

`spawn` được chọn trong các ví dụ vì bài nhấn mạnh ranh giới rõ và khả năng dùng trên Windows, macOS, Linux thông thường. Đây không phải kết luận rằng mọi ứng dụng sản xuất phải thay mặc định thành `spawn`.

Sơ đồ sau mô tả vòng đời một tác vụ hữu hạn; nhánh lỗi tách khỏi nhánh công bố kết quả để không coi thiếu kết quả là thành công:

```mermaid
flowchart TD
    A["Entry point được bảo vệ"] --> B["Cha chọn context và dữ liệu nhỏ"]
    B --> C["Tạo worker; spawn import lại module"]
    C --> D["Worker tính phần kết quả riêng"]
    D --> E{"Cha nhận kết quả hợp lệ?"}
    E -->|Có| F["Tổng hợp theo định danh hoặc thứ tự đầu vào"]
    E -->|Lỗi hoặc quá hạn| G["Ghi nhận thất bại; áp dụng chính sách dừng"]
    F --> H["Thu hồi worker và đóng tài nguyên"]
    G --> H
    H --> I["Kết thúc với trạng thái rõ ràng"]
```

## 5. Chọn cách đưa dữ liệu qua ranh giới process

Trước khi chọn API, hãy trả lời: ai sở hữu dữ liệu gốc, ai được ghi, dữ liệu tồn tại bao lâu và điều gì xảy ra nếu worker chết giữa chừng?

| Cơ chế | Mô hình dữ liệu | Khi nên cân nhắc | Trách nhiệm ứng dụng |
| --- | --- | --- | --- |
| Tham số và kết quả của tác vụ | Dữ liệu vào/ra, không chia sẻ biến thông thường | Công việc độc lập, kết quả nhỏ | Giới hạn kích thước và số tác vụ đang chờ |
| `multiprocessing.Queue` hoặc `Pipe` | Trao đổi thông điệp | Điều phối producer/consumer trong một ứng dụng | Quy ước thông điệp, dừng, timeout và nhận kết quả |
| `Value`/`Array` | Giá trị hoặc mảng kiểu đơn giản dùng chung | Bộ đếm, vùng số liệu nhỏ | Khóa và quy tắc cập nhật |
| `SharedMemory` | Vùng byte dùng chung | Dữ liệu lớn có bố cục xác định | Bố cục, phân quyền ghi, đồng bộ và thu hồi |
| `Manager` với proxy | Truy cập đối tượng qua process quản lý | Trạng thái điều phối nhỏ, cần giao diện thuận tiện | Chi phí lời gọi và tính nguyên tử của thao tác nhiều bước |
| Cơ sở dữ liệu hoặc dịch vụ lưu trữ | Trạng thái ngoài vòng đời một process | Nhiều web worker, cần lưu bền hoặc nhiều máy | Giao dịch, định danh công việc, quyền truy cập và xử lý lỗi |

### Thông điệp là dữ liệu, không phải tham chiếu sống

Gửi một `dict` qua `multiprocessing.Queue` không trao cho bên nhận con trỏ tới `dict` của bên gửi. Mô hình phù hợp là gửi một thông điệp biểu diễn trạng thái cần biết. Sau khi gửi, không tiếp tục sửa đối tượng đang dùng làm thông điệp rồi kỳ vọng bên nhận sẽ thấy đúng một thời điểm cụ thể; hãy hoàn thành dữ liệu trước khi gửi và coi thông điệp là bất biến về mặt thiết kế.

Một mẫu dễ quản lý là để worker trả về phần kết quả riêng, còn process cha tổng hợp. Ví dụ, thay vì bốn worker cùng cập nhật một `dict` tổng doanh thu, mỗi worker trả về tổng phần của nó và cha cộng lại. Cách này loại bỏ cả nhu cầu khóa lẫn câu hỏi thứ tự cập nhật cho nhiều bài toán tổng hợp.

### Có khóa không có nghĩa mọi chuỗi thao tác đều nguyên tử

Với một `Value` có khóa mặc định, chuỗi đọc, cộng, ghi vẫn phải được bảo vệ như một đơn vị:

```python
# Đoạn minh họa bên trong worker; counter là Value được truyền từ cha.
with counter.get_lock():
    counter.value += 1
```

Tương tự, với proxy do `Manager` cung cấp, thao tác “đọc giá trị, tính giá trị mới, gán lại” gồm nhiều bước. Nhiều worker có thể chen vào giữa các bước đó. Chọn khóa hoặc một thao tác cập nhật được thiết kế nguyên tử; đừng chỉ nhìn vào tên `dict` hay `Value` để suy ra mức bảo đảm.

Không dùng `threading.Lock` để đồng bộ hai process độc lập. Khóa phải là cơ chế phù hợp với process, được tạo và truyền đúng context.

### Bộ nhớ chia sẻ cần hợp đồng vòng đời

`SharedMemory` tránh chuyển toàn bộ dữ liệu qua thông điệp ở mỗi lần sử dụng, nhưng không tự tạo giao dịch hay khóa. Cần quy định process nào tạo vùng nhớ, process nào chỉ đọc, ai được ghi và khi nào chắc chắn không còn bên nào sử dụng.

Mỗi bên cần đóng handle của mình bằng `close()`. Việc hủy vùng nhớ bằng `unlink()` cần chủ sở hữu rõ ràng và có khác biệt hệ điều hành: trên Windows, `unlink()` không có tác dụng tương tự POSIX và vùng nhớ được giải phóng khi mọi handle đã đóng. `track` được thêm từ Python 3.13; các process không cùng cây `multiprocessing` có thể có resource tracker khác nhau. Không sao chép cấu hình tracker giữa hai kiến trúc mà không kiểm tra vòng đời. Xem [tài liệu `multiprocessing.shared_memory`](https://docs.python.org/3.14/library/multiprocessing.shared_memory.html).

Không lưu `id()` của một đối tượng rồi gửi số đó sang process khác để tìm lại đối tượng. Một địa chỉ hoặc định danh trong không gian bộ nhớ này không phải giao thức truy cập đối tượng của không gian khác.

## 6. Ví dụ: một process con sửa bản sao và gửi kết quả về

Ví dụ dưới đây là một tệp nguồn độc lập, chẳng hạn `demo_process.py`. Worker tăng bộ đếm trong bản sao của một `dict`, rồi gửi một số nguyên về cha. Có đúng một process con, một thông điệp và các khoảng chờ được giới hạn để nhận diện lỗi. Không dán riêng hàm worker vào REPL rồi coi đó là cùng môi trường import.

```python
import multiprocessing as mp
from queue import Empty


def edit_copy(payload, output):
    payload["count"] += 5
    output.put(payload["count"])


def main():
    ctx = mp.get_context("spawn")
    parent_data = {"count": 7}
    output = ctx.Queue(maxsize=1)
    process = ctx.Process(
        target=edit_copy,
        args=(parent_data, output),
    )

    try:
        process.start()
        try:
            child_count = output.get(timeout=10)
        except Empty as exc:
            raise RuntimeError("Khong nhan duoc ket qua tu worker") from exc

        process.join(timeout=10)
        if process.is_alive():
            raise TimeoutError("Worker chua ket thuc")
        if process.exitcode != 0:
            raise RuntimeError(f"Worker loi: exitcode={process.exitcode}")

        print("cha:", parent_data["count"])
        print("con gui ve:", child_count)
    finally:
        if process.is_alive():
            process.terminate()
            process.join()
        process.close()
        output.close()
        output.join_thread()


if __name__ == "__main__":
    main()
```

Kết quả dự kiến khi hoàn thành bình thường:

```text
cha: 7
con gui ve: 12
```

Đọc ví dụ theo ranh giới trách nhiệm:

1. `ctx` bảo đảm queue và process cùng được tạo theo lựa chọn `spawn`.
2. `start()` tạo process con; gọi trực tiếp `edit_copy(...)` hoặc `process.run()` không có ý nghĩa tương đương.
3. `parent_data` là đầu vào dữ liệu. Worker sửa bản sao của nó; số `12` đến cha nhờ queue, không nhờ biến trong cha tự đổi.
4. Cha nhận thông điệp trước khi chờ process kết thúc. Trong mô hình queue, đây là thứ tự quan trọng để không giữ worker chờ đẩy dữ liệu trong khi cha chỉ chờ worker thoát.
5. `join(timeout=10)` chỉ giới hạn một lần chờ. Giá trị trả về của `join()` không báo thành công, nên kiểm tra `is_alive()` và `exitcode`.
6. Nhánh bình thường thu hồi process đã xong và đóng queue. Nhánh cưỡng bức dừng chỉ là lối thoát của ví dụ khi có lỗi; queue đó không được tiếp tục tái sử dụng.

`terminate()` có thể làm hỏng trạng thái queue hoặc khóa mà worker đang sử dụng. Với pipeline thực tế, ưu tiên giao thức dừng hợp tác, nhận đủ kết quả và chỉ cưỡng bức dừng khi đã có quyết định phục hồi tài nguyên. Timeout chờ thông điệp cũng không cho biết chắc worker đang tính toán, lỗi import hay đã chết; cần kết hợp log và trạng thái process.

Mốc mười giây ở đây là giới hạn chẩn đoán cho dữ liệu rất nhỏ, không phải cam kết thời gian khởi động trên mọi máy. Máy thiếu tài nguyên có thể chạm timeout dù thuật toán không sai.

## 7. Sản phẩm mẫu: process pool với đầu vào, đầu ra tường minh

Khi có nhiều tác vụ độc lập, không nhất thiết tự quản lý từng `Process`. Pool tái sử dụng worker qua nhiều tác vụ. Kịch bản là một CLI tổng hợp ba nhóm `(1, 2, 3)`, `(4, 5)`, `(6,)` thành danh sách tổng bình phương và tổng cuối, tối đa hai worker. Lưu toàn bộ đoạn mã sau thành một tệp nguồn độc lập như `batch_summary.py`; đầu vào nằm trong mã, đầu ra chỉ in ra màn hình. Đây vẫn là minh họa cấu trúc, không phải công việc đủ lớn để kỳ vọng tăng tốc.

```python
import multiprocessing as mp
from concurrent.futures import ProcessPoolExecutor


def sum_of_squares(values):
    return sum(value * value for value in values)


def summarize_batches(batches, *, mp_context):
    if not batches:
        return []
    with ProcessPoolExecutor(
        max_workers=2,
        mp_context=mp_context,
    ) as pool:
        return list(pool.map(sum_of_squares, batches))


def main():
    batches = [(1, 2, 3), (4, 5), (6,)]
    results = summarize_batches(
        batches,
        mp_context=mp.get_context("spawn"),
    )
    print(results)
    print(sum(results))


if __name__ == "__main__":
    main()
```

Kết quả dự kiến:

```text
[14, 41, 36]
91
```

Các điểm thiết kế đáng giữ khi mở rộng:

- Hàm tính toán không biết về queue, request web hoặc biến trạng thái của cha.
- Hàm tiện ích nhận context từ bên gọi, không chiếm quyền chọn cấu hình toàn cục.
- Đầu vào và đầu ra nhỏ, dễ đối chiếu; cha là nơi duy nhất tổng hợp kết quả cuối.
- `map()` trả kết quả theo thứ tự đầu vào; đó không phải thứ tự worker thực sự hoàn thành.
- `with` quản lý shutdown của executor. Nó chờ công việc đang quản lý kết thúc, không phải cơ chế tự cắt mọi tác vụ khi quá thời gian.

**Trường hợp biên:** Với `batches = []`, hàm trả `[]` trước khi tạo pool và tổng cuối là `0`; không có công việc thì không cần chi phí khởi tạo worker. Với một nhóm rỗng như `[()]`, vẫn có một tác vụ hợp lệ, kết quả là `[0]` và tổng là `0` theo quy ước của `sum()`. Nếu một nhóm chứa dữ liệu không hỗ trợ phép nhân, lỗi được chuyển về khi đọc kết quả `map()`; chương trình không in một tổng thiếu như thể đã hoàn thành, còn khối `with` vẫn thực hiện shutdown. Giao diện minh họa nhận list/tuple hữu hạn chứa các nhóm số, không nhận nguồn dữ liệu vô hạn hoặc pickle từ bên ngoài.

Không gọi phương thức executor/future của pool này từ chính callable đang chạy bên trong nó. Không dùng lambda hoặc hàm chỉ tồn tại trong REPL làm giao diện tác vụ. `mp_context` là nơi chọn cách tạo worker; khi bỏ qua nó, mặc định có thể thay đổi theo Python và nền tảng. Các ràng buộc này được mô tả trong [tài liệu `ProcessPoolExecutor`](https://docs.python.org/3.14/library/concurrent.futures.html#processpoolexecutor).

Nếu thay ba nhóm nhỏ bằng hàng triệu tác vụ, cần thêm giới hạn lượng việc đang chờ và cân nhắc gom nhóm. Không suy rộng một ví dụ hữu hạn thành thiết kế được phép đưa toàn bộ dữ liệu lớn vào bộ nhớ hoặc hàng đợi không giới hạn.

## 8. Tích hợp vào ứng dụng Python thực tế

### Công cụ dòng lệnh

Điểm vào CLI nên làm các bước điều phối: đọc cấu hình, xác thực phạm vi dữ liệu, chọn số worker, tạo pool, thu kết quả và trả mã thoát. Hàm worker nên xử lý một đơn vị công việc có giới hạn.

Nếu người dùng chọn chỉ một worker hoặc dữ liệu rất nhỏ, một nhánh tuần tự có thể dễ chẩn đoán và tiết kiệm tài nguyên hơn. Đầu vào nhỏ cũng giúp so sánh kết quả tuần tự với kết quả đa process mà không cần dựa vào thứ tự log.

Đối với tệp đầu vào, truyền một đường dẫn chuẩn hóa hoặc một phần dữ liệu đã đọc, không mặc định truyền đối tượng file đang mở. Đường dẫn tương đối phụ thuộc thư mục làm việc của tiến trình ứng dụng, không phải vị trí tệp mã nguồn.

### Dịch vụ WSGI hoặc ASGI

Không tạo pool mới trong từng request chỉ để gọi một hàm tính toán nhỏ. Cũng không tạo pool ở cấp module một cách vô điều kiện, vì module có thể được import bởi reloader, process giám sát hoặc web worker.

Nếu thực sự cần pool bên trong dịch vụ, đặt việc tạo và đóng vào vòng đời mà máy chủ hoặc framework hỗ trợ, sau khi hiểu cơ chế worker của triển khai. Không xem guard của một script CLI là giải pháp thay thế cho lifecycle của ứng dụng web.

Một ví dụ dự trù tài nguyên: nếu có bốn web worker và mỗi worker tạo pool hai process, riêng tầng tính toán có thể có tới tám process, ngoài bốn web worker và các process hỗ trợ. Không chọn “bằng số lõi” độc lập cho từng tầng rồi cho rằng tổng concurrency vẫn phù hợp.

Trong ASGI, gọi hàm tính toán đồng bộ lâu trực tiếp trong coroutine vẫn chặn event loop của web worker. Việc chờ một tác vụ process nên tích hợp với cơ chế bất đồng bộ phù hợp, nhưng không đưa event loop, request object hay HTTP client đang mở sang process tính toán. Đồng thời phải giới hạn số công việc được nhận để tránh dịch vụ nhận nhanh hơn khả năng xử lý.

### Cơ sở dữ liệu, API và tác vụ nền

Khi worker cần tài nguyên ngoài, truyền cấu hình nhỏ hoặc định danh công việc, rồi khởi tạo client/kết nối trong chính process sử dụng. Cần tuân thủ hướng dẫn đa process của driver hoặc thư viện cụ thể; không coi đối tượng connection kế thừa là kết nối độc lập.

Một kết quả đã tính xong trong RAM không đồng nghĩa đã lưu thành công vào cơ sở dữ liệu. Nếu công việc cần phục hồi sau khởi động lại hoặc cần tránh áp dụng lặp, thiết kế trạng thái lưu bền, mã công việc và giao dịch phù hợp. `multiprocessing.Queue` không tự trở thành hàng đợi tác vụ lưu bền hay dịch vụ xử lý nhiều máy.

Một nguyên tắc đơn giản cho bài toán tổng hợp: worker tính phần kết quả, process điều phối quyết định ghi kết quả. Khi nhiều worker phải ghi, hợp đồng nhất quán phải được đặt tại kho dữ liệu, không dựa vào một `Lock` chỉ có ý nghĩa trong một nhóm process của một máy.

## 9. Khả năng chuyển nền tảng và đóng gói

Khả năng tương thích không chỉ là sửa một tên start method. Cần rà soát cả môi trường nhập module, phụ thuộc native, tài nguyên và cách khởi động ứng dụng.

| Tình huống | Giả định cần loại bỏ | Hướng xử lý |
| --- | --- | --- |
| Chuyển Linux sang Windows | Có thể chọn `fork` ở mọi nơi | Dùng phương thức được hỗ trợ; giữ worker import được và đầu vào rõ |
| Chuyển Linux sang macOS | Mặc định đều là `fork` | Kiểm tra phiên bản, dùng thiết kế import-safe, không ép `fork` để né sửa mã |
| Nâng Python 3.13 lên 3.14 | Global cha sửa sẽ tiếp tục xuất hiện như trước | Truyền cấu hình tường minh; kiểm tra thay đổi mặc định |
| Chạy từ IDE, notebook hoặc REPL | Hàm tồn tại trong giao diện tương tác là worker import được | Tách worker ra module và kiểm chứng bằng entry point thật |
| Chạy trong container | Nhiều CPU thấy được nghĩa là có quyền dùng hết | Đặt ngân sách worker theo giới hạn CPU, RAM và cấu hình triển khai |
| Đóng gói executable | Mọi chương trình `.py` chạy được đều đóng gói giống nhau | Xem hỗ trợ của công cụ đóng gói, nền tảng và start method |

Với executable đóng gói, `freeze_support()` có vai trò trong các cấu hình được hỗ trợ, nhưng không phải nút sửa chung cho lỗi import hoặc lỗi đa nền tảng. Tài liệu Python nêu hạn chế của `spawn`/`forkserver` với executable “frozen” trên POSIX; cần kiểm thử đúng sản phẩm đóng gói, không chỉ chạy mã nguồn trên cùng máy.

Không dựa vào signal hoặc mã thoát âm như một giao thức giống hệt nhau giữa Windows và POSIX. Ở tầng ứng dụng, nên chuẩn hóa trạng thái thành các trường như mã công việc, thành công/thất bại, lỗi và kết quả; giữ thông tin hệ điều hành ở phần chẩn đoán.

Một lượt kiểm thử tính khả chuyển nên xác nhận ít nhất:

- Cùng dữ liệu nhỏ cho cùng kết quả tuần tự và đa process.
- Module worker import được từ môi trường cài đặt thực.
- Không tạo thêm pool hoặc đăng ký công việc chỉ do import.
- Lỗi worker được nhận diện, không bị xem như “không có dữ liệu”.
- Sau khi ứng dụng kết thúc bình thường, không còn worker do ứng dụng quên thu hồi.
- Số worker và tài nguyên ngoài không nhân lên ngoài ngân sách khi tăng web worker.

Trên Linux có thể chủ động thử `spawn` để phát hiện phụ thuộc vào trạng thái kế thừa. Tuy nhiên, vượt qua thử nghiệm đó không chứng minh chương trình đã tương thích Windows: API hệ điều hành, đường dẫn và phụ thuộc native vẫn có thể khác. Cần ma trận kiểm thử trên các hệ điều hành và phiên bản Python sản phẩm thực sự hỗ trợ.

## Lỗi thường gặp và cách sửa

| Dấu hiệu | Nguyên nhân cần kiểm tra trước | Cách sửa theo thiết kế |
| --- | --- | --- |
| Lỗi bootstrapping khi tạo worker | Điểm khởi chạy thực thi lại khi import | Tách định nghĩa khỏi hành động, bảo vệ entry point đúng chỗ |
| Không tìm thấy hàm worker | Hàm nằm trong REPL, hàm lồng hoặc module không import được | Đưa hàm về module có tên ổn định và cài đúng gói |
| Không pickle được đối tượng | Gửi tài nguyên sống, closure hoặc khóa không phù hợp | Truyền dữ liệu mô tả; khởi tạo tài nguyên trong worker |
| Cha không thấy `dict` được cập nhật | Nhầm bản sao với bộ nhớ chia sẻ | Trả kết quả hoặc chọn cơ chế chia sẻ rõ ràng |
| Treo khi dừng và nhận kết quả | Thứ tự chờ process và rút queue không phù hợp | Có giao thức nhận đủ thông điệp, rồi thu hồi worker |
| Chỉ treo trong dịch vụ nhiều thread | Trạng thái kế thừa qua fork hoặc thư viện không tương thích | Kiểm tra lifecycle và context, không chỉ tăng timeout |
| Sau nâng Python xuất hiện lỗi mới | Phụ thuộc mặc định hoặc trạng thái global | Đối chiếu phiên bản, ghi start method, làm rõ đầu vào |
| Process nhiều hơn dự tính | Pool trong từng request hoặc từng web worker | Đặt giới hạn ở toàn bộ cây process của dịch vụ |
| Có cảnh báo tài nguyên khi thoát | Worker chết, thiếu đóng/unlink hoặc thiết kế sở hữu không rõ | Xác định chủ tài nguyên và đường dọn cho cả thành công/lỗi |

Không dùng `Queue.empty()` hoặc `qsize()` làm bằng chứng chắc chắn rằng không còn việc hay đã nhận đủ kết quả; trạng thái có thể đổi ngay khi quan sát và mức hỗ trợ khác nhau theo nền tảng. Với bài toán hữu hạn, biết số kết quả cần nhận thường rõ hơn suy luận từ kích thước queue.

Không coi timeout là hủy tác vụ. Một lần `join(timeout=...)` hoặc một lần chờ future hết hạn chỉ nói phía chờ đã đợi đủ lâu; worker có thể vẫn đang chạy. Tương tự, rời khối `with` của executor có thể vẫn chờ công việc chưa xong. Muốn dừng phải có chính sách riêng, gồm hậu quả đối với dữ liệu và tài nguyên.

## 10. Cân bằng hiệu năng, bộ nhớ và độ đơn giản

Có thể dùng mô hình suy luận gần đúng:

```text
Thời gian tổng ≈ khởi tạo + đưa dữ liệu vào + nhánh xử lý chậm nhất
                 + nhận kết quả + thu hồi tài nguyên
```

Đây không phải công thức dự đoán chính xác. Nó nhắc rằng giảm thời gian tính toán chưa chắc giảm thời gian toàn chương trình. Với dữ liệu nhỏ trong hai ví dụ, chi phí điều phối có thể lớn hơn phép cộng và nhân.

Khi cân nhắc tối ưu, cần hỏi:

1. Công việc có thật sự nặng CPU hay chủ yếu đang chờ I/O?
2. Một tác vụ có đủ lớn so với chi phí gửi và nhận không?
3. Dữ liệu được gửi lại nhiều lần hay có thể chia thành các phần độc lập?
4. Mỗi worker import và giữ bao nhiêu dữ liệu hoặc client riêng?
5. Số worker có tính cả tầng máy chủ web, thư viện native tự tạo thread và job nền không?
6. Có đường xử lý tuần tự đơn giản để kiểm tra tính đúng không?

Copy-on-write không phải cam kết RAM sẽ cố định khi tăng worker. `spawn` cũng không có nghĩa mọi dữ liệu bắt buộc phải được gửi lại trong mỗi tác vụ; ứng dụng có thể khởi tạo dữ liệu chỉ đọc trong vòng đời worker nếu giao diện pool phù hợp. Các quyết định này cần đo trên môi trường triển khai, không suy ra chỉ từ tên phương thức.

Ưu tiên một thiết kế truyền dữ liệu nhỏ và có chủ sở hữu rõ trước khi bổ sung `Manager`, shared memory hoặc cơ chế tối ưu đặc thù nền tảng. Mỗi lớp chia sẻ thêm đều làm tăng số tình huống cần xử lý khi một process dừng không như dự kiến.

## Bài thực hành

Các bài độc lập dưới đây chỉ dùng dữ liệu trong bộ nhớ và thư viện chuẩn; thiết kế tối đa hai worker, không thêm mạng, cơ sở dữ liệu hay vòng lặp công việc vô hạn.

1. **Truyền dữ liệu cơ bản.** Đầu vào ở cha là `{"count": 4}`. Viết một script có worker cấp module nhận bản sao, tăng `count` thêm `3`, gửi số mới qua queue cùng context `spawn`. Đầu ra dự kiến phải nêu cả giá trị ở cha và kết quả nhận được; có giới hạn chờ nhận, kiểm tra trạng thái thoát và dọn tài nguyên.
2. **Biên dữ liệu rỗng.** Viết hàm tổng hợp tổng bình phương với ba bộ đầu vào độc lập: `[]`, `[()]` và `[(0, -2), (3,)]`. Trả danh sách kết quả theo thứ tự và tổng cuối cho từng bộ. Không tạo pool cho danh sách không có tác vụ; các bộ còn lại dùng tối đa hai worker với context do bên gọi cung cấp.
3. **Ngoại lệ có định danh.** Hai tác vụ là `("A", (2, 3))` và `("B", (1, "x"))`. Thiết kế worker kiểm tra từng giá trị bằng `type(value) is int`, trả bản ghi `job_id`, `ok`, `result`, `error`; khi sai kiểu, trả `result=None`, `error="INVALID_INT"`. Nêu đủ hai bản ghi và chính sách tổng hợp không biến lỗi thành kết quả `0`.
4. **Thiết kế chuyển nền tảng.** Một CLI cũ tạo pool ngay khi import, sửa global `factor = 2` thành `3` trong `main()`, rồi worker nhân đầu vào với global đó. Với đầu vào `(2, 4)`, hãy đề xuất cấu trúc `app.py`/`workers.py` dùng `spawn` và tối đa hai worker cho Windows, macOS và Linux. Đầu ra cần có giao diện worker mới, vị trí tạo/đóng pool, kết quả dự kiến và ba tiêu chí nghiệm thu cho import an toàn, cấu hình và vòng đời.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. Dùng cấu trúc đầy đủ của mục 6, đổi `parent_data` thành `{"count": 4}` và phép tăng trong `edit_copy` thành `+= 3`; giữ queue dung lượng `1`, `get(timeout=10)`, `join(timeout=10)`, kiểm tra `is_alive()`/`exitcode` cùng phần dọn trong `finally`. Cha vẫn in `4`, queue trả `7`, vì worker sửa bản sao chứ không sửa heap của cha. Đặt lời gọi `main()` dưới guard để import ở worker không tạo thêm process.
2. Dùng `sum_of_squares` và `summarize_batches` ở sản phẩm mẫu, truyền `mp.get_context("spawn")` từ entry point có guard cho từng bộ hữu hạn. Kết quả tương ứng là `([], 0)`, `([0], 0)` và `([4, 9], 13)`. Nhánh `if not batches: return []` tránh tạo pool ở bộ thứ nhất; nhóm rỗng ở bộ thứ hai vẫn là một đầu vào cần trả kết quả đúng vị trí. Cha tính `sum(results)` nên không cần bộ đếm dùng chung.
3. Worker cấp module giải nén `job_id, values`; nếu `any(type(value) is not int for value in values)` thì trả bản ghi lỗi theo đề, ngược lại trả `sum(value * value for value in values)` với `ok=True`, `error=None`. Hai bản ghi dự kiến:

   ```python
   [
       {"job_id": "A", "ok": True, "result": 13, "error": None},
       {"job_id": "B", "ok": False, "result": None, "error": "INVALID_INT"},
   ]
   ```

   Cha nhận đủ hai bản ghi bằng pool tối đa hai worker và chỉ công bố tổng đầy đủ khi mọi `ok` đều đúng. Ở đây báo tác vụ `B` thất bại, không công bố `13` như tổng của cả hai tác vụ; mã công việc giúp xác định phần thiếu mà không phụ thuộc thứ tự hoàn thành.
4. Đặt `def scale(value, factor): return value * factor` ở cấp module trong `workers.py`; `app.py` import hàm này và chỉ tạo `ProcessPoolExecutor(max_workers=2, mp_context=mp.get_context("spawn"))` bên trong `main()` dưới guard. Trong khối `with`, dùng `list(pool.map(scale, (2, 4), (3, 3)))` để truyền hệ số cho từng tác vụ; kết quả là `[6, 12]`. Ba tiêu chí: import hai module không tạo worker, worker luôn nhận `factor=3` từ tham số, và rời lifecycle có thu hồi pool kể cả khi nhận lỗi. Đầu vào tường minh loại bỏ phụ thuộc vào global mà `spawn` không kế thừa theo kỳ vọng cũ; vẫn cần kiểm thử trên từng hệ điều hành mục tiêu.

</details>

## Câu hỏi tự kiểm tra

**Câu 1.** Một ứng dụng Linux dùng Python 3.13, không chọn context. Cha sửa một biến cấu hình toàn cục sau khi import module. Nhóm phát triển nâng lên Python 3.14 rồi thấy worker không còn đọc giá trị như họ kỳ vọng. Có thể kết luận chỉ cần ép `fork` là giải pháp đúng không? Hãy đề xuất thay đổi giao diện worker.

**Câu 2.** Với `spawn`, cha truyền `values = [10, 20]` cho một worker. Worker thêm `30` vào danh sách của nó và gửi `sum(values)` về cha bằng queue. Sau khi nhận kết quả, cha in danh sách của mình và số vừa nhận. Hai giá trị dự kiến là gì? Cơ chế nào đưa kết quả về cha?

**Câu 3.** Một pool hai process nhận các nhóm `(2, 3)` và `(4,)`, mỗi worker tính tổng bình phương. Cần bộ nhớ dùng chung hoặc `Manager.dict()` để tính tổng cuối không? Nêu kết quả của từng nhóm và tổng cuối.

**Câu 4.** Một dịch vụ có ba web worker, mỗi worker sở hữu pool tối đa hai process. Chưa tính máy chủ giám sát và process hỗ trợ, riêng hai tầng này có thể có bao nhiêu process? Nếu mỗi request còn tự tạo pool khác, rủi ro mới là gì?

**Câu 5.** Một worker đã nhận yêu cầu ghi dữ liệu nhưng phía cha hết thời gian chờ. Có được tự động gửi lại cùng công việc ngay và kết luận lần đầu chưa thực hiện không? Nêu điều cần biết trước khi retry.

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. Không. Thay đổi mặc định là tín hiệu cho thấy ứng dụng đang dựa vào trạng thái ngầm; ép `fork` còn có rủi ro thread và không dùng được trên Windows. Nên truyền cấu hình cần thiết qua tham số hoặc khởi tạo worker rõ ràng, sau đó chọn context phù hợp với ứng dụng.
2. Danh sách ở cha vẫn là `[10, 20]`; số nhận được là `60`. Queue chuyển kết quả, việc sửa danh sách trong worker không đồng bộ ngược về cha.
3. Không cần nếu các nhóm độc lập. Kết quả là `13`, `16`; process cha cộng được `29`. Một kết quả trả về cho mỗi nhóm đủ giải quyết yêu cầu.
4. Tối đa sáu process tính toán cộng ba web worker, tức chín process cho hai tầng đã nêu. Pool theo từng request làm tổng số process phụ thuộc lượng request đồng thời, tăng chi phí khởi tạo và nguy cơ vượt CPU/RAM.
5. Không. Timeout phía chờ không chứng minh worker chưa ghi. Cần biết trạng thái công việc hoặc có thiết kế chống áp dụng lặp bằng mã công việc/giao dịch phù hợp; chỉ retry theo hợp đồng lỗi đã định nghĩa.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ phiên bản Python, hệ điều hành hỗ trợ và context được chọn; không giả định Linux luôn dùng `fork`.
- [ ] Rà entry point có guard hoặc lifecycle web phù hợp; import module không tự tạo pool, mở client hay đăng ký job.
- [ ] Đặt worker trong module import được và chỉ truyền dữ liệu tuần tự hóa được, không truyền connection, event loop hoặc request sống.
- [ ] Tạo process, queue và khóa bằng context tương thích; xác định cha tổng hợp hay vùng nhớ nào thực sự dùng chung.
- [ ] Đối chiếu kết quả chuẩn, đầu vào rỗng và nhóm rỗng với đường tính tuần tự; giữ đúng thứ tự hoặc định danh kết quả.
- [ ] Quy định cách nhận lỗi worker và xử lý quá hạn; không xem timeout là bằng chứng tác vụ chưa chạy hoặc đã bị hủy.
- [ ] Rà đường đóng queue, thu hồi worker và `close()`/`unlink()` nếu có shared memory cho cả nhánh thành công lẫn thất bại.
- [ ] Giới hạn số worker và tác vụ chờ trên toàn cây process; xác nhận sản phẩm đóng gói trên từng hệ điều hành đã công bố.

## Kết luận

Muốn ứng dụng Python chạy ổn qua các hệ điều hành, hãy thiết kế ranh giới process trước khi tối ưu số worker: module import an toàn, đầu vào/đầu ra rõ, context nhất quán và tài nguyên có chủ sở hữu. Đừng đồng nhất trạng thái được kế thừa với dữ liệu được chia sẻ. Cuối cùng, ghi nhận phiên bản Python và start method như một phần của cấu hình triển khai, vì mặc định không phải hợp đồng bất biến của ứng dụng.

## Tài liệu tham khảo

- [Python 3.14: multiprocessing, Contexts and start methods](https://docs.python.org/3.14/library/multiprocessing.html#contexts-and-start-methods): Tra cứu `spawn`, `fork`, `forkserver`, khác biệt nền tảng/phiên bản, context và hạn chế của executable đóng gói.
- [Python 3.14: ProcessPoolExecutor](https://docs.python.org/3.14/library/concurrent.futures.html#processpoolexecutor): Tra cứu yêu cầu import/pickle của tác vụ, `mp_context`, nhận ngoại lệ và vòng đời executor.
- [Python 3.14: pickle](https://docs.python.org/3.14/library/pickle.html): Tra cứu loại đối tượng truyền được qua tuần tự hóa, cách khôi phục hàm theo tên và cảnh báo không nạp dữ liệu pickle không tin cậy.
