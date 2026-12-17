# Đo thời gian, bộ nhớ trên trường hợp gây tải lớn

Một lời giải chạy nhanh trên ví dụ nhỏ chưa chắc đáp ứng giới hạn lớn nhất. Một chương trình có độ phức tạp phù hợp vẫn có thể tốn bộ nhớ vì giữ nhiều bản sao đầu vào, hoặc bị chậm bởi khởi tạo, định dạng và xuất kết quả. Đo hiệu năng giúp xác định phần chi phí thực tế, với điều kiện ca thử và cách đo được thiết kế đúng.

Trong lập trình thi đấu, cần kết hợp hai loại bằng chứng: phân tích tăng trưởng theo ràng buộc và số đo trên các ca hợp lệ có mục đích. Số đo không thay thế chứng minh độ phức tạp; công thức `O(...)` cũng không tự cho một số giây trên mọi máy.

Sau bài học, bạn cần có khả năng:

- Tạo ca tải lớn nhắm đúng cấu trúc gây nhiều công việc hoặc nhiều bộ nhớ.
- Phân biệt thời gian đầu cuối, thời gian CPU và thời gian của từng pha.
- Ghi bộ nhớ đỉnh thay vì chỉ nhìn bộ nhớ cuối chương trình.
- So các phiên bản trên cùng dữ liệu, công việc và điều kiện chạy.
- Dùng kết quả để chọn thay đổi phù hợp rồi kiểm tra lại tính đúng.

Các đoạn mã và bảng mô hình trong bài là hướng dẫn để tự đo. Không có số thời gian, bộ nhớ đo thực tế hoặc kết quả chấm nào được giả định là đã thu được.

## 1. Trường hợp lớn nhất chưa chắc là trường hợp gây tải nhất

Hai đầu vào có cùng `n` có thể khiến chương trình làm lượng công việc rất khác nhau.

| Thuật toán hoặc cấu trúc | Ca có thể gây tải đặc biệt |
|---|---|
| Cộng trực tiếp tổng từng đoạn | Nhiều truy vấn dài gần toàn mảng |
| Tìm kiếm có dừng sớm | Giá trị không tồn tại hoặc chỉ xuất hiện ở cuối |
| DFS đệ quy | Cây hình dây làm độ sâu lớn |
| Ngăn xếp đưa mọi con vào chờ | Cây hình sao có nhiều đỉnh chờ cùng lúc |
| Cấu trúc xử lý giá trị phân biệt | Nhiều giá trị khác nhau thay vì lặp một giá trị |
| Quy hoạch động nhiều chiều | Các chiều cùng gần giới hạn và nhiều trạng thái phải lưu |
| Nhiều bộ test | Chi phí khởi tạo hoặc reset lặp trên miền lớn |
| Nhập xuất | Nhiều token, số nhiều chữ số hoặc nhiều dòng kết quả |

Hãy phân tích nhánh và cấu trúc thật của thuật toán. Một mảng toàn số bằng nhau có thể gây tải ở cách cài đặt này nhưng làm cách khác dừng sớm.

Mọi ca tải vẫn phải thuộc miền hợp lệ: đúng số phần tử, giá trị, chỉ số, loại đồ thị và ràng buộc tổng của đề. Đồ thị dày hơn số cạnh được cho hoặc dữ liệu có số âm trong bài chỉ cho số dương không phải ca hợp lệ để kết luận về bài nộp đó.

## 2. Bắt đầu bằng mô hình công việc và bộ nhớ

Trước khi chạy, ước lượng:

1. Số trạng thái hoặc phần tử phải xử lý.
2. Số thao tác trên mỗi trạng thái.
3. Số cấu trúc đồng thời được giữ.
4. Khối lượng đầu vào và đầu ra.
5. Độ sâu lời gọi hoặc số phần tử đang chờ.

Ví dụ, với `q` truy vấn tổng đoạn trên mảng `n` phần tử:

- Cộng lại từng đoạn có thể cần `O(nq)`.
- Tổng tiền tố cần `O(n + q)`.

Nếu `n = q` tăng gấp đôi, số lượt cộng của cách trực tiếp trên các đoạn toàn mảng tăng theo bình phương; công việc của cách tiền tố tăng tuyến tính theo mô hình này.

| `n = q` | Cách trực tiếp: `nq` lượt cộng theo mô hình | Tiền tố: `n + q` đơn vị xử lý cơ bản |
|---:|---:|---:|
| 1000 | 1000000 | 2000 |
| 2000 | 4000000 | 4000 |
| 4000 | 16000000 | 8000 |

Đây là số lượng theo mô hình thuật toán, không phải số mili giây, số lệnh máy hoặc kết quả benchmark. Nhập, định dạng và hằng số triển khai chưa được tính thành một thời gian cụ thể.

## 3. Một ca tải tự chứa có đáp án biết trước

Xét bài tổng đoạn tĩnh:

- `1 ≤ n, q ≤ 200000`.
- Mỗi phần tử bằng `1000000000` trong ca tải này.
- Mọi truy vấn là đoạn một gốc, đóng hai đầu `[1,n]`.

Ở giới hạn `n = q = 200000`:

```text
Mỗi đáp án = 200000 × 1000000000
           = 200000000000000
```

Bản cộng trực tiếp phải cộng `n` phần tử cho mỗi truy vấn, tổng `40000000000` lượt cộng theo mô hình. Tổng tiền tố chỉ xây một lần rồi lấy hiệu cho mỗi truy vấn.

Ca này có ba lợi ích:

- Buộc cách duyệt đoạn trực tiếp xử lý đoạn dài nhất.
- Tạo tổng vượt số nguyên có dấu 32 bit.
- Có đáp án xác định bằng công thức, không cần một bản vét cạn lớn để đối chiếu.

Nó không chứng minh lời giải đúng với mọi mảng và mọi truy vấn. Trước khi đo lớn, vẫn cần kiểm tra tính đúng trên các ca nhỏ đa dạng.

### 3.1. Bộ sinh tách khỏi lời giải

```python
def write_full_range_case(path, n, q):
    if not (1 <= n <= 200000 and 1 <= q <= 200000):
        raise ValueError("n and q are outside this experiment")

    value = 1000000000
    with open(path, "w", encoding="ascii", newline="\n") as target:
        target.write(f"{n} {q}\n")
        target.write(" ".join([str(value)] * n) + "\n")
        query = f"1 {n}\n"
        for _ in range(q):
            target.write(query)
```

Người học có thể dùng hàm để tạo tệp riêng trước khi đo. Không tính thời gian sinh dữ liệu vào thời gian của lời giải, trừ khi đang làm một thí nghiệm khác có chủ đích bao gồm cả hai.

Lưu tệp dùng chung cho mọi phiên bản. Đừng để mỗi chương trình tự sinh một đầu vào rồi gọi đó là so cùng dữ liệu.

### 3.2. Đầu ra cũng là một phần tải

Với `200000` dòng, mỗi dòng là `200000000000000` rồi `\n`, đầu ra có `16 × 200000 = 3200000` ký tự theo biểu diễn ASCII và kết thúc dòng đã nêu.

Nếu bỏ toàn bộ xuất để chỉ đo phần tính toán, bạn đang đo một phần lõi khác với bài nộp đầy đủ. Phép đo đó vẫn hữu ích, nhưng phải ghi đúng tên và không dùng nó làm thời gian đầu cuối.

Bộ kiểm tra kết quả của ca tải cần xác nhận có đúng `q` đáp án và mỗi đáp án bằng `n · 10⁹`. Chỉ xem dòng đầu và dòng cuối chưa loại được trường hợp mất hoặc sai một dòng ở giữa.

## 4. Tách kiểm tra tính đúng khỏi đo hiệu năng

Một quy trình hợp lý:

1. Kiểm tra ca nhỏ và ca biên với đáp án hoặc lời giải tham chiếu.
2. Chọn một bản đã đúng để đo trên ca tải.
3. Kiểm tra đầu ra và trạng thái kết thúc của lần đo.
4. Chỉ sau đó diễn giải thời gian và bộ nhớ.

Một chương trình kết thúc sớm vì lỗi không phải phiên bản nhanh hơn. Một bản bỏ qua phần truy vấn không phải bản tối ưu cùng yêu cầu.

Nếu dùng checksum để tránh in nhiều kết quả trong một phép đo phần lõi, phải bảo đảm checksum thực sự dùng các kết quả cần tính để trình biên dịch không loại phần công việc không có tác dụng. Đồng thời ghi rõ phép đo đã thay đường xuất đầy đủ bằng checksum.

Đối với đầu ra nhiều nghiệm, không buộc hai phiên bản in cùng một cấu hình. Dùng bộ kiểm tra tính hợp lệ và mục tiêu; vẫn phải đo lượng công việc mà mỗi bản thật sự thực hiện.

## 5. Thời gian đầu cuối và thời gian CPU không giống nhau

**Thời gian trôi qua** đo khoảng từ lúc bắt đầu đến lúc kết thúc theo một đồng hồ phù hợp. Nó có thể bao gồm thời gian chờ nhập xuất và tác động của việc tiến trình chưa được chạy liên tục.

**Thời gian CPU** đo thời gian xử lý mà tiến trình được tính sử dụng. Nó không phản ánh mọi khoảng chờ giống cách đo thời gian trôi qua.

Trong Python, `perf_counter()` dùng để đo khoảng thời gian trôi qua; `process_time()` đo thời gian CPU của tiến trình. Tài liệu mô tả hai đại lượng khác nhau, nên cần ghi loại đồng hồ thay vì chỉ viết “time”. [Tài liệu các đồng hồ của Python](https://docs.python.org/3/library/time.html#time.perf_counter).

Ví dụ cục bộ:

```python
from time import perf_counter, process_time

wall_start = perf_counter()
cpu_start = process_time()

result = solve_loaded_data(data)

wall_seconds = perf_counter() - wall_start
cpu_seconds = process_time() - cpu_start
```

`solve_loaded_data` và `data` là phần cần thay bằng mã thực tế. Mẫu chỉ đo đoạn đã bao, không bao gồm quá trình khởi động trước đó hoặc việc đọc đã xảy ra trước mốc bắt đầu.

Không suy ra hệ thống chấm dùng đúng cùng đại lượng chỉ từ tên gọi của một công cụ cục bộ. Đọc quy định nếu nền tảng cung cấp thông tin đó.

## 6. Đặt mốc theo pha nhưng ghi đúng điều được đo

Một chương trình có thể có các pha:

```text
đọc byte và phân tích thành dữ liệu
xây cấu trúc tiền xử lý
xử lý truy vấn
định dạng và xuất kết quả
```

Trong một bản streaming, các pha có thể xen nhau. Nếu đang đọc số rồi cập nhật tiền tố ngay, đoạn đó bao gồm cả đọc và tiền xử lý; không gọi nó là thời gian nhập thuần túy.

Muốn chia pha rõ để khoanh vùng, có thể tạo một bản đo riêng lưu dữ liệu trước rồi xử lý sau. Nhưng bản đó có vòng đời bộ nhớ khác bản nộp streaming, nên phải ghi nhận sự khác biệt.

### Ví dụ Python chia ba pha

Định dạng của thí nghiệm đặt toàn bộ mảng trên một dòng và mỗi truy vấn trên một dòng:

```python
import sys
from time import perf_counter


def main():
    source = sys.stdin.buffer
    t0 = perf_counter()

    n, q = map(int, source.readline().split())
    values = list(map(int, source.readline().split()))
    queries = [
        tuple(map(int, source.readline().split()))
        for _ in range(q)
    ]
    t1 = perf_counter()

    prefix = [0] * (n + 1)
    for i, value in enumerate(values, 1):
        prefix[i] = prefix[i - 1] + value
    answers = [
        prefix[right] - prefix[left - 1]
        for left, right in queries
    ]
    t2 = perf_counter()

    text = "\n".join(map(str, answers)) + "\n"
    sys.stdout.write(text)
    sys.stdout.flush()
    t3 = perf_counter()

    print(f"read_and_parse={t1 - t0:.6f}", file=sys.stderr)
    print(f"preprocess_and_queries={t2 - t1:.6f}", file=sys.stderr)
    print(f"format_and_write={t3 - t2:.6f}", file=sys.stderr)


if __name__ == "__main__":
    main()
```

Mã dùng `q ≥ 1` như miền đã nêu. Các thông số thời gian chỉ xuất hiện khi người học chạy mã; chúng không phải số đo có sẵn trong tài liệu.

Bản đo này đồng thời giữ `values`, `queries`, `prefix`, `answers` và chuỗi `text` ở những thời điểm nhất định. Không lấy bộ nhớ đỉnh của nó để đại diện cho một bản xử lý từng truy vấn rồi xuất theo khối mà không lưu các cấu trúc đó.

Việc `flush` cuối pha xuất giúp không chỉ đo thao tác đưa ký tự vào bộ đệm mà bỏ phần chuyển dữ liệu còn chờ của luồng. Nó vẫn không đồng nghĩa bên nhận đã hoàn tất mọi công việc của nó.

### Mốc thời gian trong C++

Có thể dùng cùng ý tưởng với đồng hồ trôi qua:

```cpp
using Clock = std::chrono::steady_clock;
auto start = Clock::now();

// Doan cong viec muon do.

auto finish = Clock::now();
double seconds = std::chrono::duration<double>(finish - start).count();
```

Cần đưa header và phần công việc thực tế vào chương trình. Nếu đo xuất, hoàn tất phần xuất nằm trong phạm vi đo. Nếu đo riêng tính toán, không đưa một lượng gỡ lỗi lớn vào giữa rồi gọi đó là thời gian thuật toán.

## 7. Bộ nhớ đỉnh quan trọng hơn bộ nhớ cuối

Một chương trình có thể cấp phát nhiều vùng cùng lúc rồi giải phóng trước khi kết thúc. Đo lúc cuối sẽ không thấy nhu cầu lớn nhất đã xảy ra.

Ví dụ Python:

```python
new_values = [transform(x) for x in old_values]
old_values = new_values
```

Trong lúc tạo danh sách mới, danh sách cũ vẫn tồn tại. Tương tự, khi nối danh sách chuỗi thành một chuỗi lớn, các chuỗi nhỏ và chuỗi kết quả có thể cùng sống.

Ví dụ C++:

```cpp
vector<long long> copy = original;
```

tạo một vùng dữ liệu sao chép, không chỉ một tên mới cho cùng nội dung. Nếu không cần bản sao, việc này tăng bộ nhớ và thời gian.

Những nguồn tạo đỉnh thường gặp:

- Giữ cả dữ liệu thô và dữ liệu đã phân tích.
- Giữ mọi truy vấn dù có thể xử lý lần lượt.
- Danh sách token của toàn tệp.
- Nhiều hàng quy hoạch động cũ không còn cần.
- Vùng tạm khi sắp xếp, chuyển đổi hoặc dựng cấu trúc.
- Kết quả dạng số, dạng chuỗi từng phần và chuỗi nối cuối cùng.
- Khung gọi đệ quy và dữ liệu cục bộ của chúng.

Xem những vùng nào **cùng tồn tại** mới phản ánh đúng đỉnh, thay vì chỉ cộng kích thước một cấu trúc được chú ý nhất.

## 8. Mỗi công cụ bộ nhớ đo một phạm vi

Có thể gặp các đại lượng như:

- Bộ nhớ vật lý thường trú của tiến trình.
- Không gian địa chỉ ảo.
- Tổng dung lượng do một bộ cấp phát theo dõi.
- Bộ nhớ hiện tại hoặc đỉnh của các khối được một công cụ cụ thể ghi nhận.

Không đổi tên chúng thành cùng một số “RAM” mà không đọc định nghĩa. Một bộ đo lấy mẫu thưa cũng có thể bỏ qua một đỉnh ngắn giữa hai lần lấy mẫu.

Với Python, `tracemalloc` theo dõi các cấp phát trong phạm vi mà cơ chế của nó quan sát và cung cấp giá trị hiện tại, giá trị đỉnh. Nó không tự đồng nghĩa với toàn bộ bộ nhớ tiến trình mà hệ điều hành hoặc hệ thống chấm đo. Bản thân việc lưu dấu cũng tạo chi phí. [Tài liệu `tracemalloc`](https://docs.python.org/3/library/tracemalloc.html).

Ví dụ dùng để tìm nguồn cấp phát trong một phép thử riêng:

```python
import tracemalloc

tracemalloc.start()
result = solve_loaded_data(data)
current, peak = tracemalloc.get_traced_memory()
tracemalloc.stop()
```

Phần dữ liệu đã được cấp phát trước `start()` không tự được tính đầy đủ như thể công cụ đã theo dõi từ đầu. Phải ghi thời điểm bắt đầu và phạm vi đo.

Để so với giới hạn bộ nhớ của bài, ưu tiên một phép đo mức tiến trình có định nghĩa phù hợp, ghi đơn vị và công cụ thực tế. Không dùng kích thước nông của một list để đại diện cho cả danh sách con và các đối tượng nó tham chiếu.

Đơn vị cũng phải rõ: MB theo hệ thập phân và MiB theo hệ nhị phân khác nhau. Không chép một con số từ công cụ này sang bảng giới hạn bằng một đơn vị khác mà bỏ qua quy đổi.

## 9. Ước lượng bộ nhớ trước khi đo

Nếu một phần tử chiếm `s` byte và có `k` phần tử liên tiếp, phần nội dung cần xấp xỉ `k·s` byte. Sau đó phải tính phần quản lý, dung lượng dự trữ và các vùng khác.

Ví dụ, nếu mỗi `long long` trong môi trường đang dùng chiếm `8` byte:

```text
Bảng 5000 × 5000 phần tử
= 25000000 × 8
= 200000000 byte cho nội dung
```

Đây chưa phải bộ nhớ toàn tiến trình và chưa tính các bảng phụ hoặc cách tổ chức nhiều vùng.

Với đồ thị thưa, ma trận `n × n` có thể không phù hợp trong khi danh sách kề theo `n + m` phù hợp hơn. Với quy hoạch động, nếu một hàng chỉ phụ thuộc hàng trước, có thể giảm số hàng đang lưu, nhưng phải chứng minh thứ tự cập nhật không làm dùng nhầm trạng thái hiện tại.

Với Python, một list các số nguyên không mặc nhiên là một mảng số cố định `8` byte cho mỗi giá trị. Có danh sách tham chiếu, đối tượng số và khả năng chia sẻ đối tượng tùy dữ liệu. Cần đo biểu diễn thực tế, không nhân một kích thước quen thuộc từ C++ rồi dùng làm dự đoán chính xác.

### Chú ý phép tính kích thước

Số ô hoặc số byte có thể tràn ngay ở phép nhân trung gian nếu dùng kiểu quá hẹp. Đổi sang kiểu đủ rộng giúp tính đúng nhu cầu, nhưng không làm một nhu cầu thật sự quá lớn trở nên phù hợp.

## 10. Tăng dần kích thước để quan sát mô hình

Thay vì chạy ngay một ca lớn chưa hiểu, dùng một dãy kích thước hợp lệ và kiểm tra kết quả ở mỗi mức.

Khi kích thước chính tăng gấp đôi:

| Mô hình chi phí phần lõi | Tăng trưởng dự kiến theo mô hình |
|---|---|
| `O(n)` với cùng kiểu dữ liệu | Cỡ gấp đôi khi thành phần tuyến tính chi phối |
| `O(n log n)` | Lớn hơn gấp đôi một chút theo biểu thức lý thuyết |
| `O(n²)` | Cỡ gấp bốn khi thành phần bình phương chi phối |
| `O(nq)`, cả `n` và `q` tăng gấp đôi | Cỡ gấp bốn cho phần tích |
| Reset `O(TU)` | Phụ thuộc cả số test và miền bị xóa mỗi lần |

Số đo có thể không trùng tỉ lệ ở các mức nhỏ vì khởi động, nhập xuất, bộ nhớ đệm và các thành phần cố định còn chi phối. Hai điểm đo không đủ để chứng minh độ phức tạp, nhưng có thể giúp nhận ra một phần chi phí chưa được tính trong phân tích.

Khi tăng tới giới hạn, vẫn chọn hình dạng gây tải phù hợp. Tăng `q` nhưng chỉ hỏi đoạn một phần tử không tạo cùng công việc cho bản duyệt trực tiếp như tăng các truy vấn toàn mảng.

## 11. Nhiều test nhỏ cũng có thể là ca tải lớn

Đọc cả giới hạn mỗi test lẫn giới hạn tổng.

Nếu tổng `n` được chặn, không mặc định mọi test đều đồng thời có `n` lớn nhất. Ngược lại, một vòng reset có chi phí theo một miền cố định `U` có thể lặp lại `T` lần, dù tổng dữ liệu thật nhỏ.

Ví dụ, `T = 10000`, mỗi lần xóa `10⁶` ô, tạo cỡ `10¹⁰` lần gán. Nếu tổng số phần tử chỉ `200000`, phần reset có thể lớn hơn nhiều phần xử lý chính.

Một ca tải cần kiểm tra:

- Nhiều test với kích thước nhỏ nếu muốn làm lộ chi phí khởi tạo.
- Chuỗi lớn–nhỏ–lớn để xem vùng lưu và dữ liệu cũ.
- Test khiến cấu trúc chạm nhiều giá trị khác nhau nếu dùng danh sách ô đã dùng.

Có thể giảm reset bằng cấu trúc theo kích thước thật, danh sách chỉ số đã chạm hoặc dấu thời gian. Mỗi cách cần giữ đúng hợp đồng trạng thái; không được bỏ reset để có số đo đẹp nhưng đáp án bị ảnh hưởng test trước.

## 12. Giữ phép so sánh công bằng

Khi so hai phiên bản:

1. Dùng cùng tệp đầu vào đã lưu.
2. Xác nhận cùng yêu cầu và cùng kết quả hợp lệ.
3. Ghi phiên bản trình biên dịch hoặc trình thông dịch, tùy chọn tối ưu và lệnh chạy.
4. Giữ nơi nhận đầu ra và phạm vi đo tương đương.
5. Phân biệt bản có công cụ kiểm tra lỗi với bản dùng để đo hiệu năng.
6. Ghi các yếu tố môi trường có thể ảnh hưởng lần chạy.

Không so một bản C++ có sanitizer với một bản tối ưu thông thường rồi gán toàn bộ chênh lệch cho thuật toán. Không so thời gian phần lõi của bản này với thời gian cả tiến trình của bản kia.

Nếu chương trình được chạy trong một môi trường giữ dữ liệu hoặc trạng thái từ các lượt trước, bộ nhớ và chi phí khởi tạo có thể khác một tiến trình mới. Ghi rõ cách khởi chạy. Nếu runtime có cơ chế làm nóng hoặc biên dịch trong lúc chạy, những lần sau cũng có thể khác lần đầu; đừng bỏ qua chi phí đầu mà bài nộp thực tế vẫn phải trả.

### Nơi nhận đầu ra

In hàng trăm nghìn dòng lên terminal có thể bị chi phối bởi việc hiển thị. Ghi ra một nơi nhận khác có thể cho kết quả khác. Chọn cách phản ánh mục tiêu và dùng nhất quán.

Nếu bộ chạy giữ toàn bộ stdout trong bộ nhớ, đó là bộ nhớ của công cụ chạy ở bên ngoài hoặc của toàn nhóm tiến trình theo cách đo. Cần biết đang đo tiến trình lời giải hay cả bộ chạy, tránh quy bộ nhớ giữ đầu ra của công cụ cho thuật toán mà không giải thích.

## 13. Lặp phép đo và ghi biến thiên

Một lần chạy duy nhất có thể chịu ảnh hưởng của tác vụ nền hoặc trạng thái hệ thống. Khi cần so một thay đổi nhỏ, thực hiện một số lượt trong điều kiện tương đương và lưu các kết quả, không chỉ giữ lần nhanh nhất.

Có thể báo trung vị cùng khoảng dao động, hoặc một cách tổng hợp được nêu rõ. Nếu có lượt bất thường, giữ thông tin và tìm nguyên nhân thay vì loại tùy tiện để làm đẹp bảng.

Không nhất thiết đo lặp rộng khi sự khác biệt đã được giải thích rõ và các kiểm tra cần thiết đã hoàn tất. Mục tiêu là trả lời câu hỏi kỹ thuật, không tạo vô hạn số đo.

Giữ các khái niệm tách biệt:

- Một lần hoàn tất trong thời gian cục bộ là một quan sát.
- Một mô hình độ phức tạp giải thích tăng trưởng theo giới hạn.
- Một kết quả chấm trực tuyến là phản hồi thực tế của môi trường đó.

Không có một quy tắc phổ quát như “mọi máy đều xử lý được một số phép toán cố định mỗi giây” đủ để thay cả ba.

## 14. Từ số đo tới quyết định sửa

| Quan sát đã xác nhận | Hướng cần kiểm tra |
|---|---|
| Xử lý tăng gần theo tích `nq` | Đổi thuật toán hoặc cấu trúc truy vấn |
| Đọc và phân tích chiếm phần lớn | Cách tách token, số đối tượng tạm, đọc dòng hay đọc toàn bộ |
| Xuất chiếm phần lớn | Flush thừa, dữ liệu gỡ lỗi, số lần định dạng và bộ đệm |
| Bộ nhớ đỉnh ở lúc đọc | Giữ dữ liệu thô, token và số đã chuyển cùng lúc |
| Bộ nhớ đỉnh khi tạo kết quả | Danh sách đáp án và chuỗi nối lớn cùng tồn tại |
| Lỗi trên hình dây | Độ sâu lời gọi và dữ liệu cục bộ |
| Nhiều test nhỏ chậm bất ngờ | Reset miền lớn hoặc tiền xử lý lặp |
| Bộ nhớ tăng qua nhiều test | Vòng đời cấu trúc, vùng dữ liệu còn được giữ và trạng thái cũ |

Đây là hướng điều tra, không phải quan hệ nguyên nhân duy nhất. Một công cụ lấy mẫu hoặc một mốc thời gian đặt sai cũng có thể làm quan sát bị hiểu nhầm.

Chọn một thay đổi có căn cứ, kiểm tra lại tính đúng, rồi đo lại cùng ca liên quan. Nếu thay đổi làm giảm bộ nhớ nhưng tăng thời gian, đánh giá cả hai theo giới hạn bài. Không tối ưu một con số mà bỏ qua yêu cầu còn lại.

## 15. Nhật ký đo tối thiểu

| Trường | Nội dung cần lưu |
|---|---|
| Bài và phiên bản mã | Thuật toán, cấu trúc dữ liệu, bản nguồn cụ thể |
| Môi trường | Hệ điều hành, kiến trúc, compiler hoặc interpreter và phiên bản |
| Lệnh | Tùy chọn biên dịch, lệnh chạy, công cụ đo |
| Dữ liệu | Tệp đã lưu, kích thước, cấu trúc tải và seed nếu có |
| Giới hạn | Thời gian, bộ nhớ và các ràng buộc đầu vào cần đối chiếu |
| Phạm vi thời gian | Đầu cuối hay pha nào, wall hay CPU |
| Bộ nhớ | Đỉnh hay hiện tại, loại đại lượng, đơn vị, tiến trình nào |
| Kết quả | Đã kiểm tra đúng, dừng vì lỗi hay chưa hoàn tất |
| Các lượt | Số đo từng lượt và cách tổng hợp nếu có |
| Quyết định | Giữ, sửa phần nào, ca cần đo lại |
| Chấm trực tuyến | Kết quả thật nếu đã nộp, không suy ra từ số đo cục bộ |

Nếu chưa đo, ghi “chưa đo”. Nếu bị quá thời gian hoặc dừng giữa chừng, ghi đúng trạng thái, không coi khoảng thời gian tới khi thất bại là thời gian hoàn tất bài toán.

Các dự đoán từ mô hình nên ở cột riêng với số liệu thực nghiệm. Chẳng hạn, `O(n + q)` là một phân tích, còn một số giây cụ thể chỉ được ghi sau một lần chạy có điều kiện xác định.

## 16. Bài tập tự luyện

### Bài 1 — Đoạn truy vấn nào gây tải?

Một bản cộng trực tiếp từng đoạn được thử với `n = q = 200000`, nhưng mọi truy vấn chỉ có một phần tử. Vì sao ca đó chưa kiểm tra trường hợp `O(nq)`? Nên đổi truy vấn thế nào?

### Bài 2 — Mô hình và số đo

Tính số lượt cộng theo mô hình cho `n = q = 4000` với mọi truy vấn toàn mảng. Có thể từ con số đó kết luận chính xác chương trình chạy bao nhiêu giây không?

### Bài 3 — Phần xuất bị bỏ khỏi phép đo

Bạn đo đến lúc tạo xong danh sách đáp án rồi dừng đồng hồ trước khi nối chuỗi và ghi kết quả. Con số đó mô tả phần nào? Vì sao chưa phải thời gian đầu cuối?

### Bài 4 — Bộ nhớ đỉnh

Một chương trình giữ dữ liệu thô, danh sách token, mảng tiền tố và các dòng kết quả, rồi xóa gần hết trước khi kết thúc. Vì sao chỉ nhìn bộ nhớ lúc cuối có thể gây hiểu sai?

### Bài 5 — Công cụ đo khác phạm vi

Bạn dùng `tracemalloc` bắt đầu sau khi đã đọc hết đầu vào rồi lấy giá trị đỉnh. Vì sao không thể tự gọi đó là bộ nhớ tối đa của toàn chương trình theo hệ thống chấm?

### Bài 6 — Nhiều test nhỏ

Tổng dữ liệu chỉ `200000` phần tử, nhưng mỗi trong `10000` test đều xóa một mảng cỡ `10⁶`. Phần công việc nào bị bỏ sót nếu chỉ phân tích vòng duyệt các phần tử?

### Bài 7 — Phiên bản sai nhưng nhanh

Một bản mới chạy nhanh hơn vì dừng sau một nửa số truy vấn. Vì sao việc chỉ so thời gian và vài dòng đầu là không đủ? Cần xác nhận gì trước khi diễn giải cải thiện?

## 17. Gợi ý tự đối chiếu

**Bài 1.** Mỗi truy vấn chỉ cộng một phần tử nên chưa buộc duyệt dài `n`. Dùng nhiều truy vấn `[1,n]` hoặc các đoạn có độ dài cỡ `n` để làm lộ tích kích thước và số truy vấn.

**Bài 2.** Có `4000 × 4000 = 16000000` lượt cộng theo mô hình. Không suy ra chính xác giây vì còn triển khai, nhập xuất, phần cứng, biên dịch và điều kiện chạy.

**Bài 3.** Đó là thời gian các pha đã được bao, chưa tính định dạng, truyền kết quả và có thể cả khởi động hoặc đọc nếu nằm ngoài mốc. Phải đặt tên đúng và có phép đo đầu cuối nếu cần đánh giá bài nộp đầy đủ.

**Bài 4.** Các vùng có thể cùng sống ở một thời điểm tạo đỉnh cao hơn nhiều trạng thái cuối. Giới hạn bộ nhớ cần được đối chiếu với nhu cầu tối đa theo đại lượng phù hợp, không chỉ dữ liệu còn lại lúc kết thúc.

**Bài 5.** Công cụ theo dõi một phạm vi cấp phát và chỉ bắt đầu từ thời điểm đã chọn. Dữ liệu trước đó, các thành phần ngoài phạm vi và chi phí tiến trình khác không tự được tính như một số đo toàn tiến trình từ đầu.

**Bài 6.** Chi phí reset có cỡ `10000 × 10⁶ = 10¹⁰` lần gán. Cần tính khởi tạo và dọn trạng thái, rồi cân nhắc reset theo ô đã chạm, dấu thời gian hoặc cấu trúc theo kích thước thật nếu phù hợp.

**Bài 7.** Hai bản không hoàn tất cùng công việc. Phải kiểm tra trạng thái kết thúc, đủ số đáp án, nội dung đúng và cùng hợp đồng trước khi xem thời gian như một cải thiện hợp lệ.

## 18. Danh sách tự kiểm tra trước khi kết luận về hiệu năng

1. Ca tải có hợp lệ và nhắm đúng trường hợp gây nhiều công việc hoặc bộ nhớ không?
2. Đáp án và việc hoàn tất toàn bộ yêu cầu đã được xác nhận chưa?
3. Thời gian được đo là đầu cuối, CPU hay một pha cụ thể?
4. Chi phí đọc, xây cấu trúc, xử lý, định dạng và xuất có được gọi đúng tên không?
5. Đại lượng bộ nhớ là đỉnh hay hiện tại, đo phạm vi nào và bằng đơn vị gì?
6. Các vùng tạm, bản sao và bộ đệm cùng tồn tại đã được xem xét chưa?
7. Các phiên bản có cùng dữ liệu, cấu hình và nơi nhận đầu ra tương đương không?
8. Phân tích tăng trưởng có bao gồm reset và giới hạn tổng nhiều test không?
9. Bảng ghi nhận có tách dự đoán, số đo thật và kết quả chấm thực tế không?
10. Thay đổi tối ưu đã được kiểm tra lại tính đúng trên bản định nộp chưa?

Đo tải lớn hữu ích khi trả lời được một câu hỏi cụ thể về công việc và tài nguyên. Kết hợp mô hình, ca tải có đáp án kiểm tra được và số đo có phạm vi rõ ràng giúp bạn chọn cách sửa đúng, thay vì chỉ đổi vài dòng theo cảm giác rồi hy vọng hết quá thời gian hoặc quá bộ nhớ.