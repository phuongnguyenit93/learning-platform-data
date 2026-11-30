# Phân rã tác vụ và phân rã dữ liệu để thực hiện song song

Một chương trình có thể hoàn thành công việc nhanh hơn khi nhiều bộ xử lý cùng tham gia. Nhưng thêm lõi CPU không tự động làm chương trình nhanh lên. Trước hết, người thiết kế phải tìm ra phần việc nào có thể thực hiện đồng thời, chia phần việc đó thành các đơn vị phù hợp, phân phối cho các bộ xử lý, rồi phối hợp để tạo ra kết quả đúng.

**Phân rã (decomposition)** là bước chia một bài toán thành những phần nhỏ hơn có thể được xử lý bởi các đơn vị thực thi khác nhau. Hai cách tiếp cận nền tảng là:

- **Phân rã dữ liệu (data decomposition):** chia dữ liệu thành các phần; nhiều đơn vị thực thi áp dụng cùng một phép xử lý lên các phần khác nhau.
- **Phân rã tác vụ (task decomposition):** chia công việc thành các tác vụ có chức năng hoặc trách nhiệm khác nhau; các tác vụ có thể chạy độc lập hoặc phụ thuộc lẫn nhau.

Hai cách này thường được kết hợp. Ví dụ, hệ thống xử lý video có thể chia các khung hình thành nhiều nhóm (phân rã dữ liệu), đồng thời mỗi nhóm đi qua các bước giải mã, lọc và mã hóa (phân rã tác vụ). Chất lượng của cách phân rã quyết định mức song song khai thác được, chi phí giao tiếp, khả năng cân bằng tải và độ phức tạp đồng bộ.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt đồng thời với song song và giải thích vì sao cần phân rã trước khi tăng số bộ xử lý.
2. Nhận diện bài toán phù hợp với phân rã dữ liệu, phân rã tác vụ hoặc mô hình kết hợp.
3. Mô tả phụ thuộc dữ liệu và đồ thị tác vụ, xác định phần việc có thể chạy cùng lúc.
4. Chọn cách chia dữ liệu và kích thước tác vụ phù hợp với đặc điểm workload.
5. Giải thích ảnh hưởng của cân bằng tải, giao tiếp, đồng bộ và chi phí lập lịch.
6. Đánh giá speedup, efficiency và khả năng mở rộng, đồng thời nhận diện giới hạn theo Amdahl.
7. Đọc và vận dụng ví dụ phân chia dữ liệu thành các chunk để xử lý bằng nhiều tiến trình.

## 1. Từ bài toán tuần tự đến bài toán song song

### 1.1. Đồng thời và song song

**Đồng thời (concurrency)** là cách tổ chức nhiều công việc có tiến triển đan xen trong cùng một khoảng thời gian. Trên một lõi CPU, hệ điều hành có thể luân phiên cấp thời gian cho các luồng; tại mỗi thời điểm chỉ một luồng thực sự chạy trên lõi đó.

**Song song (parallelism)** là việc nhiều phần công việc thực sự được thực hiện cùng lúc, chẳng hạn trên nhiều lõi CPU hoặc nhiều máy. Song song cần tài nguyên thực thi đồng thời và công việc có thể tách thành những phần độc lập đủ mức.

~~~text
Một lõi CPU — đồng thời bằng luân phiên:

Thời gian ─────────────────────────────────────>
Lõi 0:   [Tác vụ A][Tác vụ B][Tác vụ A][Tác vụ C][Tác vụ B]


Nhiều lõi CPU — thực thi song song:

Thời gian ─────────────────────────────────────>
Lõi 0:   [──────── Tác vụ A ───────────────]
Lõi 1:   [────── Tác vụ B ─────────]
Lõi 2:   [────────── Tác vụ C ─────────────]
~~~

Một chương trình đa luồng có thể chạy đồng thời mà không chạy song song nếu chỉ có một lõi khả dụng. Ngược lại, chương trình có nhiều phần độc lập được phân phối trên nhiều lõi có thể tận dụng song song. Hai khái niệm liên quan nhưng không đồng nghĩa.

### 1.2. Vì sao không thể chia tùy ý?

Hãy xét phép tính:

\[
y = (a+b)\times(c+d)
\]

Hai phép cộng có thể được thực hiện đồng thời vì chúng không phụ thuộc kết quả của nhau. Phép nhân chỉ có thể bắt đầu sau khi hai phép cộng hoàn tất.

~~~mermaid
flowchart TD
    A["Tính a + b"] --> C["Nhân hai kết quả"]
    B["Tính c + d"] --> C
    C --> D["Kết quả y"]
~~~

Nếu chia phép nhân thành một tác vụ chạy trước khi có hai kết quả, chương trình phải chờ hoặc dùng dữ liệu chưa hợp lệ. Vì vậy, phân rã phải bảo toàn **quan hệ phụ thuộc** của bài toán.

Một cách chia tốt cần trả lời được:

- Có thể thực hiện những phần nào độc lập?
- Những phần nào cần kết quả của phần khác?
- Dữ liệu nào phải được truyền giữa các phần?
- Mỗi phần cần bao nhiêu công việc và tài nguyên?
- Chi phí chia, gửi, đồng bộ và ghép kết quả là bao nhiêu?

## 2. Phân rã dữ liệu (data decomposition)

### 2.1. Ý tưởng cốt lõi

Trong phân rã dữ liệu, bài toán có một tập dữ liệu đủ lớn. Ta chia tập đó thành các phần (partition/chunk), giao mỗi phần cho một worker thực hiện cùng một phép biến đổi hoặc phép tính. Cuối cùng, các kết quả cục bộ được ghép hoặc tổng hợp.

Ví dụ cần tính tổng một mảng gồm một triệu số:

\[
S = \sum_{i=0}^{n-1} x_i
\]

Có thể chia mảng thành bốn đoạn:

\[
S = S_0 + S_1 + S_2 + S_3
\]

trong đó mỗi worker tính tổng một đoạn. Bốn phép tính tổng cục bộ độc lập, sau đó một bước reduction cộng bốn kết quả.

~~~text
Dữ liệu đầu vào: [x0 x1 x2 x3 x4 x5 x6 x7 x8 x9 x10 x11]

Worker 0:         [x0 x1 x2]       -> S0
Worker 1:                     [x3 x4 x5]       -> S1
Worker 2:                                     [x6 x7 x8]       -> S2
Worker 3:                                                         [x9 x10 x11] -> S3

Kết hợp: S = S0 + S1 + S2 + S3
~~~

Mô hình thường gặp là **data parallelism**: nhiều worker chạy cùng một phép toán trên các phần dữ liệu khác nhau. Nó đặc biệt phù hợp khi:

- Các phần tử hoặc vùng dữ liệu có thể xử lý tương đối độc lập.
- Mỗi phần có phép tính tương tự nhau.
- Có thể xác định rõ cách tổng hợp kết quả.
- Chi phí giao dữ liệu và kết hợp kết quả không lấn át phần tính toán.

### 2.2. Các cách chia dữ liệu

Giả sử có \(N\) phần tử và \(P\) worker. Cách chia phụ thuộc việc dữ liệu được lưu ra sao, công việc mỗi phần tử có đều nhau không và có cần truy cập lân cận hay không.

| Cách chia | Cách thực hiện | Trường hợp phù hợp |
| --- | --- | --- |
| **Block partitioning** | Mỗi worker nhận một đoạn liên tiếp | Mảng, ảnh theo dải hàng, dữ liệu tuần tự |
| **Cyclic partitioning** | Phân phối lần lượt từng phần tử hoặc đơn vị theo vòng | Công việc từng phần tử không đồng đều; muốn trải đều phần tử nặng/nhẹ |
| **Block-cyclic partitioning** | Chia thành các block nhỏ rồi phân phối luân phiên | Ma trận lớn, workload có cấu trúc và cần cân bằng tải |
| **Domain decomposition** | Chia miền không gian thành các vùng; mỗi worker xử lý một vùng và trao đổi dữ liệu biên | Mô phỏng vật lý, lưới 2D/3D, ảnh |
| **Recursive partitioning** | Chia bài toán thành các bài toán con nhỏ hơn theo cấu trúc đệ quy | Divide-and-conquer, cây, tìm kiếm và sắp xếp |

**Block partitioning** đơn giản và thường tận dụng tính cục bộ bộ nhớ tốt. Tuy nhiên, nếu một số đoạn chứa nhiều công việc hơn các đoạn khác, worker nhận đoạn nặng sẽ trở thành nút thắt.

**Cyclic partitioning** phân phối các phần tử xen kẽ. Ví dụ worker 0 nhận chỉ số 0, 4, 8; worker 1 nhận 1, 5, 9; worker 2 nhận 2, 6, 10; worker 3 nhận 3, 7, 11. Cách này có thể cân bằng khi chi phí mỗi phần tử biến thiên theo vị trí, nhưng làm truy cập bộ nhớ kém tuần tự hơn trong một số workload.

**Block-cyclic partitioning** dùng block nhỏ hơn một phân đoạn lớn rồi phân phối các block theo vòng. Nó dung hòa tính cục bộ và khả năng phân phối công việc.

### 2.3. Ví dụ chia mảng theo block

Với \(N\) phần tử và \(P\) worker, một cách xác định đoạn thứ \(k\) là:

\[
start_k = \left\lfloor \frac{kN}{P} \right\rfloor,\qquad
end_k = \left\lfloor \frac{(k+1)N}{P} \right\rfloor
\]

Worker \(k\) xử lý các chỉ số từ start_k đến end_k - 1. Cách xác định này:

- Không bỏ sót phần tử.
- Không xử lý trùng phần tử.
- Cho độ dài các đoạn chênh lệch tối đa một phần tử.
- Vẫn hoạt động khi \(N\) không chia hết cho \(P\), hoặc \(P\) lớn hơn \(N\) (một số đoạn rỗng).

Ví dụ \(N=10\), \(P=3\):

| Worker | start | end (không bao gồm) | Số phần tử |
| --- | ---: | ---: | ---: |
| 0 | 0 | 3 | 3 |
| 1 | 3 | 6 | 3 |
| 2 | 6 | 10 | 4 |

Kết quả này chia thành các đoạn [0, 3), [3, 6), [6, 10). Dùng khoảng nửa mở giúp phép tính chỉ số dễ ghép và tránh lỗi lệch một phần tử (off-by-one).

### 2.4. Ví dụ thực hành Python: tính tổng theo chunk bằng nhiều tiến trình

Đoạn mã sau minh họa phân rã dữ liệu: cùng một hàm tính tổng được chạy trên các chunk khác nhau. Dùng process pool để tạo nhiều tiến trình thực thi; cách này phù hợp để minh họa CPU parallelism trong Python và tránh phụ thuộc vào việc nhiều thread Python thuần có thể bị giới hạn bởi GIL của một số implementation phổ biến.

Lưu thành data_decomposition.py:

~~~python
import os
from concurrent.futures import ProcessPoolExecutor


def sum_chunk(chunk):
    # Mọi worker thực hiện cùng một phép tính trên dữ liệu riêng.
    return sum(chunk)


def make_chunks(values, worker_count):
    n = len(values)
    return [
        values[(i * n) // worker_count:((i + 1) * n) // worker_count]
        for i in range(worker_count)
    ]


if __name__ == "__main__":
    values = list(range(1, 1_000_001))
    worker_count = min(os.cpu_count() or 1, 4)
    chunks = make_chunks(values, worker_count)

    with ProcessPoolExecutor(max_workers=worker_count) as pool:
        partial_sums = list(pool.map(sum_chunk, chunks))

    total = sum(partial_sums)
    print("Số worker:", worker_count)
    print("Tổng:", total)
~~~

Chạy bằng Python 3:

~~~sh
python data_decomposition.py
~~~

Kết quả tổng mong đợi:

~~~text
Tổng: 500000500000
~~~

Số worker hiển thị tùy máy. Giải thích:

1. make_chunks chia danh sách thành các khoảng liên tiếp, không chồng lấn và phủ toàn bộ dữ liệu.
2. pool.map gửi từng chunk cho worker thực hiện cùng hàm sum_chunk.
3. Mỗi worker trả về tổng cục bộ; tiến trình chính cộng các tổng cục bộ thành kết quả cuối.
4. if __name__ == "__main__": đặc biệt cần thiết trên môi trường khởi tạo tiến trình kiểu spawn, ví dụ Windows, để tránh chạy lại phần tạo pool khi module được import ở tiến trình con.

Đây là ví dụ sư phạm về cách chia việc. Nó **không bảo đảm nhanh hơn** cách tính tuần tự: tạo process pool, tuần tự hóa và truyền các chunk, khởi động worker và ghép kết quả đều có chi phí. Với phép tính tổng đơn giản, phần chi phí đó có thể lớn hơn thời gian tính. Khi dữ liệu lớn hơn và phép xử lý trên mỗi phần tốn nhiều CPU, lợi ích song song mới có cơ hội vượt chi phí điều phối. Trong hệ thống thực tế có thể dùng mảng số liên tục, shared memory hoặc thư viện tối ưu để tránh sao chép payload lớn giữa các tiến trình.

### 2.5. Ranh giới dữ liệu và dữ liệu lân cận

Không phải mọi phần tử đều độc lập. Trong mô phỏng nhiệt trên lưới, giá trị của một ô ở bước tiếp theo có thể phụ thuộc các ô lân cận. Khi chia lưới thành vùng, worker phải trao đổi **vùng biên (halo/ghost cells)** với worker kế bên.

~~~text
Miền dữ liệu 1D chia cho hai worker:

Worker A                           Worker B
┌─────────────────────┐           ┌─────────────────────┐
│ vùng sở hữu của A   │           │ vùng sở hữu của B   │
│ ... a-1 | a         │           │ a+1 | a+2 ...       │
└───────────────┬─────┘           └─────┬───────────────┘
                └──── trao đổi biên ────┘
~~~

Nếu mỗi vòng lặp cần dữ liệu từ vòng lặp trước, phải xác định rõ khi nào worker trao đổi biên và khi nào được cập nhật bước tiếp theo. Nếu cập nhật tại chỗ mà worker này đọc giá trị mới trong khi worker khác vẫn cần giá trị cũ, kết quả có thể phụ thuộc thứ tự chạy. Một chiến lược phổ biến là dùng hai buffer: đọc từ trạng thái cũ, ghi sang trạng thái mới, đồng bộ rồi hoán đổi hai buffer.

## 3. Phân rã tác vụ (task decomposition)

### 3.1. Ý tưởng cốt lõi

Trong phân rã tác vụ, ta chia bài toán thành những **tác vụ có trách nhiệm khác nhau**. Một tác vụ có thể là đọc dữ liệu, giải mã, tính toán, kiểm tra, ghi kết quả hoặc gửi yêu cầu đến dịch vụ khác. Các tác vụ không nhất thiết dùng cùng một hàm hoặc xử lý những phần dữ liệu giống nhau.

Ví dụ một pipeline xử lý ảnh:

1. Tác vụ A đọc ảnh từ thiết bị.
2. Tác vụ B giải mã ảnh.
3. Tác vụ C áp dụng bộ lọc.
4. Tác vụ D mã hóa và lưu ảnh.

Một ảnh riêng lẻ phải đi qua thứ tự các bước. Nhưng khi xử lý nhiều ảnh, các bước của những ảnh khác nhau có thể chồng lấp: trong khi ảnh 2 được giải mã, ảnh 1 có thể đang được lọc và ảnh 3 đang được đọc.

~~~mermaid
flowchart LR
    A["Đọc ảnh"] --> B["Giải mã"]
    B --> C["Lọc ảnh"]
    C --> D["Mã hóa và lưu"]
~~~

Sơ đồ trên mô tả phụ thuộc trong một ảnh. Nếu có nhiều ảnh, pipeline có thể hoạt động như sau:

~~~text
Thời gian ─────────────────────────────────────────────>

Đọc:       [Ảnh 1] [Ảnh 2] [Ảnh 3] [Ảnh 4]
Giải mã:          [Ảnh 1] [Ảnh 2] [Ảnh 3] [Ảnh 4]
Lọc:                     [Ảnh 1] [Ảnh 2] [Ảnh 3] [Ảnh 4]
Mã hóa:                          [Ảnh 1] [Ảnh 2] [Ảnh 3] [Ảnh 4]
~~~

Pipeline khai thác song song giữa các giai đoạn và giữa các dữ liệu đang được xử lý. Nó khác với việc chia một mảng thành nhiều đoạn rồi áp dụng cùng một hàm.

### 3.2. Đồ thị tác vụ và phụ thuộc

Một cách mô hình hóa phân rã tác vụ là dùng **đồ thị tác vụ (task graph)**. Mỗi đỉnh là một tác vụ; cạnh có hướng biểu thị quan hệ phụ thuộc. Nếu có cạnh A → B, B chỉ được bắt đầu khi điều kiện phụ thuộc từ A đã được thỏa mãn.

Ví dụ tạo báo cáo từ ba nguồn dữ liệu:

~~~mermaid
flowchart TD
    A["Đọc nguồn A"] --> D["Hợp nhất dữ liệu"]
    B["Đọc nguồn B"] --> D
    C["Đọc nguồn C"] --> D
    D --> E["Tính chỉ số"]
    E --> F["Sinh báo cáo"]
~~~

Ba tác vụ đọc nguồn A, B, C có thể chạy đồng thời. Tác vụ hợp nhất phải chờ cả ba. Sau đó tính chỉ số và sinh báo cáo phụ thuộc theo chuỗi.

Các tác vụ có thể có một số kiểu quan hệ:

- **Độc lập:** không cần dữ liệu hoặc trạng thái do tác vụ kia tạo ra; có thể chạy đồng thời nếu đủ tài nguyên.
- **Phụ thuộc dữ liệu:** tác vụ sau cần kết quả của tác vụ trước.
- **Phụ thuộc tài nguyên:** hai tác vụ có thể tính toán độc lập nhưng cùng cần một tài nguyên giới hạn như thiết bị ghi, kết nối hoặc khóa.
- **Phụ thuộc điều khiển:** tác vụ sau chỉ được thực hiện nếu điều kiện hoặc nhánh quyết định trước đó cho phép.

### 3.3. Đường găng (critical path)

Trong đồ thị tác vụ, **đường găng** là đường phụ thuộc có tổng thời gian dài nhất từ đầu đến cuối, theo mô hình thời gian của bài toán. Đường này tạo ra giới hạn dưới cho thời gian hoàn thành vì các tác vụ trên đường đó không thể tùy ý chạy song song với tác vụ tiền nhiệm của chính chúng.

Ví dụ:

| Tác vụ | Thời gian | Phụ thuộc |
| --- | ---: | --- |
| A: tải dữ liệu | 2 ms | Không |
| B: tải cấu hình | 3 ms | Không |
| C: phân tích dữ liệu | 5 ms | A |
| D: kiểm tra quyền | 1 ms | B |
| E: tạo kết quả | 2 ms | C và D |

A và B chạy đồng thời; C và D có thể chạy đồng thời sau tiền nhiệm tương ứng; E chờ cả C và D. Thời gian lý tưởng khi đủ tài nguyên là:

\[
\max(2+5,\ 3+1)+2 = 9\ ms
\]

Nếu chạy tuần tự toàn bộ A, B, C, D, E thì tổng thời gian là 13 ms. Tăng số worker vượt quá số tác vụ sẵn sàng tại từng thời điểm không làm đường găng biến mất. Muốn giảm thời gian tối thiểu, cần rút ngắn tác vụ trên đường găng hoặc thay đổi phụ thuộc của thuật toán nếu có thể.

### 3.4. Mẫu phân rã tác vụ phổ biến

| Mẫu | Mô tả | Ví dụ |
| --- | --- | --- |
| **Functional decomposition** | Chia theo chức năng hoặc trách nhiệm | Một worker nhận dữ liệu, một worker xác thực, một worker ghi |
| **Pipeline decomposition** | Chia thành các giai đoạn có thứ tự; nhiều dữ liệu đi qua các giai đoạn cùng lúc | Đọc → giải mã → lọc → mã hóa |
| **Divide-and-conquer** | Chia thành bài toán con cùng dạng, giải đệ quy rồi kết hợp | Merge sort, quicksort, tìm kiếm trên cây |
| **Task graph / DAG** | Tổ chức tác vụ theo các phụ thuộc tổng quát, có thể có nhiều nhánh | Build system, workflow phân tích dữ liệu |
| **Master-worker** | Một bộ điều phối giao các công việc cho worker và thu kết quả | Render các tile, xử lý batch |

Pipeline là một dạng tổ chức tác vụ; DAG có thể mô tả pipeline nhưng cũng mô tả các phụ thuộc phức tạp hơn. Master-worker là một mẫu điều phối, không phải một loại phép chia dữ liệu riêng.

## 4. So sánh phân rã dữ liệu và phân rã tác vụ

| Tiêu chí | Phân rã dữ liệu | Phân rã tác vụ |
| --- | --- | --- |
| Chia theo | Phần dữ liệu hoặc miền dữ liệu | Chức năng, bước xử lý hoặc đơn vị công việc |
| Worker thường làm gì? | Cùng một phép xử lý trên dữ liệu khác nhau | Các tác vụ khác nhau, có thể dùng dữ liệu chung hoặc khác nhau |
| Phụ thuộc điển hình | Trao đổi vùng biên, tổng hợp kết quả | Quan hệ trước/sau giữa các tác vụ |
| Cách cân bằng tải | Chia chunk, block-cyclic, lập lịch động | Phân phối tác vụ theo thời gian, DAG scheduler, work stealing |
| Điểm mạnh | Dễ mở rộng khi dữ liệu lớn và phần tử tương đối độc lập | Diễn đạt tự nhiên quy trình nhiều bước và công việc không đồng nhất |
| Thách thức | Dữ liệu không đều, locality, chi phí phân vùng/ghép kết quả | Đồ thị phụ thuộc, tác vụ sẵn sàng không đều, điều phối phức tạp |
| Ví dụ | Tính tổng các đoạn mảng, xử lý các tile ảnh | Pipeline giải mã–lọc–mã hóa, build các module |

Không phải bài toán nào cũng nằm hoàn toàn trong một cột. Ví dụ render ảnh có thể chia ảnh thành các tile (data decomposition); mỗi tile lại được xử lý theo các tác vụ hình học, chiếu sáng và tô màu (task decomposition).

## 5. Kết hợp hai cách phân rã

Nhiều hệ thống hiệu quả kết hợp phân rã dữ liệu và tác vụ theo nhiều tầng.

Ví dụ một hệ thống phân tích log:

1. Chia tệp log thành các đoạn hoặc chia theo partition (phân rã dữ liệu).
2. Mỗi worker phân tích cú pháp và lọc các dòng thuộc đoạn được giao.
3. Các worker tính số liệu cục bộ như số lỗi, số request theo endpoint.
4. Một bước reduce hợp nhất các kết quả.
5. Một tác vụ khác tạo báo cáo và gửi thông báo.

~~~mermaid
flowchart TD
    A["Tập log"] --> B["Chia partition"]
    B --> C1["Worker 1: parse + thống kê"]
    B --> C2["Worker 2: parse + thống kê"]
    B --> C3["Worker 3: parse + thống kê"]
    C1 --> D["Reduce / hợp nhất"]
    C2 --> D
    C3 --> D
    D --> E["Tạo báo cáo"]
    E --> F["Xuất kết quả"]
~~~

Cách kết hợp cho phép tận dụng nhiều worker cho dữ liệu lớn, đồng thời giữ cấu trúc pipeline hoặc DAG để thể hiện các bước xử lý. Tuy nhiên, thiết kế cần quản lý việc một partition thất bại, gửi lại, kết quả trùng, và bước reduce có thể trở thành điểm nghẽn.

## 6. Granularity: chia nhỏ đến mức nào?

**Granularity (độ hạt)** mô tả kích thước của đơn vị công việc được giao cho một worker. Tác vụ có thể rất nhỏ (một phần tử, một bản ghi) hoặc rất lớn (một file, một batch, một giai đoạn xử lý dài).

- **Fine-grained:** nhiều tác vụ nhỏ, linh hoạt trong phân phối và cân bằng tải, nhưng tăng chi phí lập lịch, giao tiếp và đồng bộ.
- **Coarse-grained:** ít tác vụ lớn, giảm overhead điều phối, nhưng dễ mất cân bằng nếu thời gian xử lý từng tác vụ chênh lệch hoặc có quá ít tác vụ để tận dụng các worker.

Có thể hình dung tổng thời gian:

\[
T_p \approx T_{\text{compute}} + T_{\text{communication}} +
T_{\text{synchronization}} + T_{\text{scheduling}} + T_{\text{imbalance}}
\]

Đây là mô hình khái quát để phân tích, không phải công thức chính xác cho mọi hệ thống; các thành phần có thể chồng lấp hoặc phụ thuộc lẫn nhau.

Một nguyên tắc hữu ích là **đơn vị công việc phải đủ lớn để chi phí điều phối không lấn át phần tính toán, nhưng đủ nhỏ để có thể phân phối và cân bằng tải**. Không có một kích thước chunk tối ưu chung; cần đo trên workload và nền tảng cụ thể.

### Ví dụ về granularity

Giả sử cần xử lý 10.000 ảnh:

- Giao mỗi ảnh thành một tác vụ có thể tạo hàng nghìn tác vụ nhỏ; điều này giúp phân phối linh hoạt nếu thời gian xử lý ảnh khác nhau, nhưng tạo overhead nếu mỗi ảnh chỉ mất vài microsecond.
- Gộp 1.000 ảnh thành một batch tạo 10 tác vụ lớn; overhead thấp hơn, nhưng nếu một batch chứa toàn ảnh phức tạp thì worker đó có thể chạy lâu hơn nhiều.
- Chia batch vừa phải hoặc dùng scheduler động có thể cân bằng giữa hai yếu tố.

## 7. Cân bằng tải (load balancing)

**Cân bằng tải** là phân phối công việc để các worker có khối lượng và thời gian hoàn thành tương đối hợp lý. Nếu một worker phải xử lý phần lớn dữ liệu trong khi các worker khác đã rảnh, thời gian hoàn thành toàn bộ bị quyết định bởi worker chậm nhất.

### 7.1. Chia tĩnh (static scheduling)

Bộ điều phối phân công trước, chẳng hạn worker 0 nhận đoạn đầu, worker 1 nhận đoạn tiếp theo. Cách này đơn giản, chi phí lập lịch thấp và có thể cải thiện tính cục bộ dữ liệu.

Phù hợp khi:

- Kích thước công việc đã biết.
- Chi phí mỗi phần gần như đồng đều.
- Dữ liệu và tài nguyên tương đối ổn định.

Nhược điểm là nếu thời gian xử lý không đều, một số worker rảnh sớm trong khi worker khác còn bận.

### 7.2. Chia động (dynamic scheduling)

Worker nhận thêm công việc khi hoàn thành tác vụ hiện tại. Cách này hữu ích khi thời gian xử lý từng phần khó dự đoán, nhưng cần hàng đợi, bộ điều phối hoặc giao thức cấp phát công việc.

### 7.3. Work stealing

Trong một số runtime, mỗi worker có hàng đợi tác vụ riêng. Khi worker hết việc, nó có thể lấy bớt tác vụ từ hàng đợi của worker khác. Cơ chế **work stealing** giúp tận dụng tài nguyên khi cấu trúc tác vụ không đều hoặc phát sinh động.

Đổi lại, work stealing cần đồng bộ hàng đợi, có thể tạo chi phí di chuyển dữ liệu và làm mất locality nếu tác vụ bị chuyển sang worker không gần dữ liệu.

### 7.4. Chọn cách nào?

| Đặc điểm workload | Chiến lược thường phù hợp |
| --- | --- |
| Mỗi phần tử có chi phí gần như nhau | Chia block tĩnh |
| Chi phí phần tử biến thiên theo vị trí | Cyclic hoặc block-cyclic |
| Tác vụ phát sinh động, thời gian khó dự đoán | Hàng đợi động hoặc work stealing |
| Tác vụ dài, dữ liệu gắn với worker | Chia tĩnh có locality, điều chỉnh số lượng tác vụ |
| Có DAG với nhánh phụ thuộc | Scheduler chọn tác vụ đã sẵn sàng, kết hợp cân bằng tải |

Cân bằng tải không chỉ là số lượng phần tử mỗi worker bằng nhau. Nếu một phần tử cần xử lý lâu gấp mười lần phần tử khác, chia đều số lượng vẫn có thể không đều về thời gian. Cần cân bằng theo **chi phí dự kiến**, hoặc để scheduler phân phối động khi chi phí không biết trước.

## 8. Giao tiếp và đồng bộ trong chương trình song song

### 8.1. Giao tiếp có thể trở thành nút thắt

Khi chia dữ liệu, worker có thể cần gửi vùng biên hoặc kết quả cục bộ. Khi chia tác vụ, tác vụ sau cần nhận đầu ra của tác vụ trước. Dữ liệu di chuyển qua bộ nhớ chung, cache, bus, mạng hoặc hàng đợi đều có chi phí.

Một cách đánh giá sơ bộ:

\[
T_{\text{total}} =
T_{\text{local compute}} +
T_{\text{data movement}} +
T_{\text{coordination}}
\]

Nếu mỗi worker chỉ thực hiện một phép cộng nhỏ nhưng phải gửi dữ liệu qua mạng và chờ barrier, việc dùng nhiều worker có thể chậm hơn chạy tuần tự.

### 8.2. Đồng bộ và barrier

**Barrier** là điểm đồng bộ: các worker phải đến điểm đó trước khi nhóm có thể tiếp tục. Ví dụ, sau mỗi bước mô phỏng, mọi worker cập nhật xong vùng của mình rồi mới bắt đầu bước tiếp theo.

Barrier dễ bảo đảm pha xử lý, nhưng worker nhanh phải chờ worker chậm. Nếu thời gian xử lý không đều, barrier thường khuếch đại vấn đề mất cân bằng tải.

Ngoài barrier, hệ thống còn có thể dùng:

- Mutex/lock để bảo vệ trạng thái dùng chung.
- Semaphore hoặc condition variable để phối hợp producer–consumer.
- Atomic operation để cập nhật biến/cờ theo quy tắc an toàn.
- Message passing hoặc future/promise để biểu diễn kết quả và phụ thuộc tác vụ.

Các cơ chế này có chi phí và nguy cơ deadlock/race nếu dùng sai. Tránh đồng bộ quá thường xuyên khi có thể gom nhiều đơn vị công việc vào một batch hoặc thiết kế dữ liệu ít cần chia sẻ.

### 8.3. Race condition và giảm tranh chấp

Nếu nhiều worker cùng ghi một biến tổng, kết quả có thể mất cập nhật. Một cách tốt hơn cho phép tính tổng là mỗi worker tính **partial sum riêng**, sau đó reduce các kết quả cục bộ. Cách này giảm số lần ghi vào một vị trí chung.

Với cấu trúc dữ liệu dùng chung, cần xác định quyền sở hữu. Nếu worker A sở hữu vùng dữ liệu A và worker B sở hữu vùng B, việc hạn chế ghi chéo có thể giảm lock và race. Trong một số workload, bố trí dữ liệu cũng cần tránh **false sharing**: hai worker sửa các biến khác nhau nhưng chúng nằm trên cùng cache line, khiến cache coherence tạo lưu lượng không cần thiết.

## 9. Hiệu năng: speedup, efficiency và giới hạn song song

### 9.1. Speedup

**Speedup** cho biết chương trình song song nhanh hơn bao nhiêu so với phiên bản tuần tự:

\[
S_p = \frac{T_1}{T_p}
\]

Trong đó:

- \(T_1\): thời gian chạy trên một bộ xử lý hoặc phiên bản tuần tự tham chiếu.
- \(T_p\): thời gian chạy với \(p\) bộ xử lý/worker.

Nếu chương trình tuần tự mất 100 giây và chương trình dùng 4 worker mất 30 giây:

\[
S_4 = \frac{100}{30} \approx 3{,}33
\]

Đây là speedup 3,33 lần, thấp hơn mức lý tưởng 4 lần.

### 9.2. Efficiency

**Hiệu suất sử dụng song song (parallel efficiency)** thường được định nghĩa:

\[
E_p = \frac{S_p}{p}
\]

Với ví dụ trên:

\[
E_4 = \frac{3{,}33}{4} \approx 0{,}833 = 83{,}3\%
\]

Efficiency giúp thấy mức tận dụng tài nguyên so với speedup lý tưởng. Tuy nhiên, chỉ số này không giải thích nguyên nhân overhead; cần đo thêm CPU, giao tiếp, thời gian chờ và tải từng worker.

### 9.3. Định luật Amdahl

Một phần chương trình luôn phải thực hiện tuần tự, hoặc không thể chia hiệu quả. Gọi \(s\) là tỷ lệ thời gian tuần tự, phần còn lại \(1-s\) có thể song song hóa lý tưởng trên \(p\) worker. Định luật Amdahl cho giới hạn speedup:

\[
S_p = \frac{1}{s + \frac{1-s}{p}}
\]

Ví dụ 10% công việc phải tuần tự (\(s=0{,}1\)):

| Số worker | Speedup tối đa theo Amdahl |
| ---: | ---: |
| 1 | 1,00 |
| 2 | 1,82 |
| 4 | 3,08 |
| 8 | 4,71 |
| 16 | 6,40 |
| Vô hạn | 10,00 |

Dù có vô hạn worker, phần tuần tự 10% vẫn giới hạn speedup ở 10 lần theo giả định của mô hình. Trong thực tế, giao tiếp và đồng bộ làm kết quả thấp hơn nữa.

### 9.4. Strong scaling và weak scaling

- **Strong scaling:** giữ nguyên tổng kích thước bài toán, tăng số worker và đo thời gian giảm được bao nhiêu.
- **Weak scaling:** tăng số worker đồng thời tăng kích thước bài toán tương ứng, giữ lượng việc trên mỗi worker gần như không đổi.

Strong scaling trả lời “cùng một bài toán có thể hoàn thành nhanh hơn đến đâu?”. Weak scaling trả lời “khi hệ thống lớn lên, có thể xử lý bài toán lớn hơn mà thời gian không tăng quá nhiều không?”.

Một hệ thống có thể strong scale kém vì phần tuần tự và giao tiếp chi phối, nhưng weak scale tốt nếu mỗi worker xử lý phần dữ liệu riêng với chi phí giao tiếp tương đối nhỏ.

## 10. Quy trình phân rã một bài toán

Một quy trình thực tế có thể đi theo các bước:

1. **Đo phiên bản tuần tự:** xác định thời gian, bộ nhớ, I/O và workload đại diện. Tránh tối ưu song song một phần không chiếm đáng kể thời gian.
2. **Xác định đơn vị công việc:** phần dữ liệu, tác vụ chức năng, batch hay vùng không gian.
3. **Lập bản đồ phụ thuộc:** ghi rõ tác vụ nào cần kết quả của tác vụ nào; xác định đường găng và các vùng chia sẻ.
4. **Ước lượng chi phí:** tính toán, giao tiếp, đồng bộ, tạo worker và ghép kết quả.
5. **Chọn granularity:** đủ lớn để amortize overhead, đủ nhỏ để cân bằng tải.
6. **Chọn cách lập lịch:** tĩnh khi workload đều, động khi workload biến thiên.
7. **Xác định quyền sở hữu dữ liệu:** tránh ghi đồng thời không cần thiết; quy định cách truyền và tổng hợp kết quả.
8. **Kiểm tra tính đúng:** so kết quả song song với phiên bản tuần tự trên dữ liệu nhỏ, biên và trường hợp lỗi.
9. **Đo và điều chỉnh:** đo speedup, efficiency, phân phối thời gian từng worker và độ trễ giao tiếp.

Không nên bắt đầu bằng cách tăng số worker tối đa. Nếu tác vụ quá nhỏ, dữ liệu phải sao chép nhiều hoặc một bước tuần tự chiếm phần lớn thời gian, thêm worker có thể làm hiệu năng giảm.

## 11. Ví dụ phân tích: nhân ma trận

Xét phép nhân ma trận \(C = A \times B\). Mỗi phần tử:

\[
C_{ij} = \sum_{k=0}^{n-1} A_{ik}B_{kj}
\]

Các phần tử của ma trận kết quả có thể được tính độc lập nếu dữ liệu đầu vào A và B không thay đổi.

**Phân rã dữ liệu:** chia các hàng của C cho nhiều worker. Worker 0 tính các hàng đầu, worker 1 tính nhóm hàng tiếp theo. Mỗi worker thực hiện cùng thuật toán cho các hàng được giao.

**Phân rã tác vụ:** trong một phép tính phần tử, có thể mô hình hóa các công đoạn lấy dữ liệu, nhân từng cặp phần tử, cộng dồn và ghi kết quả. Tuy nhiên, tạo tác vụ riêng cho từng phép nhân nhỏ có thể quá mịn; chi phí lập lịch lớn hơn phép tính.

**Phân rã theo tile:** chia A, B, C thành các block/tile. Worker tính một tile của C từ các tile tương ứng của A và B. Cách này có thể tăng tính cục bộ cache và giảm lượng dữ liệu di chuyển so với truy cập từng phần tử không có cấu trúc.

| Cách chia | Ưu điểm | Thách thức |
| --- | --- | --- |
| Chia hàng của C | Đơn giản, ít tranh chấp khi mỗi worker sở hữu hàng riêng | Mỗi worker cần truy cập các vùng của B; locality phụ thuộc layout |
| Chia tile | Tận dụng cache tốt, có thể phù hợp kiến trúc nhiều lõi/GPU | Cần quản lý tile và phụ thuộc khi tile kết quả cần nhiều tile đầu vào |
| Tác vụ cho từng phần tử | Dễ mô tả tính độc lập ở mức logic | Granularity quá nhỏ, overhead điều phối cao |

Đây là ví dụ cho thấy **đơn vị phân rã cần phù hợp với kiến trúc bộ nhớ và chi phí dữ liệu**, chứ không chỉ phù hợp với biểu thức toán học.

## 12. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Chia quá nhỏ | Overhead lập lịch/giao tiếp lấn át tính toán | Gộp công việc thành chunk hoặc batch lớn hơn |
| Chia quá lớn | Ít worker có việc, khó cân bằng tải | Chia nhỏ vừa phải hoặc lập lịch động |
| Bỏ qua phụ thuộc | Đọc dữ liệu chưa sẵn sàng, kết quả sai | Mô hình hóa DAG và đồng bộ đúng |
| Mọi worker ghi cùng một biến | Race condition, tranh chấp khóa | Kết quả cục bộ rồi reduce |
| Truyền dữ liệu quá nhiều | Tốn băng thông, tăng latency | Đưa tính toán đến gần dữ liệu, giảm payload |
| Barrier quá thường xuyên | Worker nhanh phải chờ worker chậm | Gom pha, giảm đồng bộ toàn cục |
| Chỉ đo một lần | Kết quả chịu ảnh hưởng nhiễu/tải nền | Lặp nhiều lần, dùng workload đại diện, báo phân vị |
| Chỉ đo tổng thời gian | Không biết worker nào hoặc pha nào là nút thắt | Đo riêng compute, communication, wait và scheduling |

## 13. Bài tập tự kiểm tra

### Bài 1: chọn kiểu phân rã

Một tập dữ liệu gồm 100 triệu bản ghi; mỗi bản ghi có thể được kiểm tra độc lập bằng cùng một quy tắc. Bạn nên bắt đầu với loại phân rã nào?

**Gợi ý:** Phân rã dữ liệu. Chia các bản ghi thành chunk và áp dụng cùng hàm kiểm tra. Nếu số bước kiểm tra hoặc kích thước bản ghi không đều, cần cân nhắc chia động hoặc chunk nhỏ hơn để cân bằng.

### Bài 2: xác định tác vụ song song

Một báo cáo cần tải dữ liệu từ ba API độc lập, sau đó hợp nhất và tính tổng. Những bước nào có thể chạy song song?

**Gợi ý:** Ba thao tác tải API có thể chạy đồng thời. Hợp nhất chờ cả ba kết quả; tính tổng phụ thuộc dữ liệu đã hợp nhất. Nếu các bước sau có thể tính riêng từng nguồn, có thể thay đổi đồ thị để giảm thời gian chờ, miễn là giữ đúng ý nghĩa nghiệp vụ.

### Bài 3: chia block khi N không chia hết P

Có 11 phần tử và 4 worker. Dùng công thức start/end ở mục 2.3 để xác định khoảng của mỗi worker.

**Gợi ý:**

- Worker 0: [0, 2)
- Worker 1: [2, 5)
- Worker 2: [5, 8)
- Worker 3: [8, 11)

Mỗi phần tử xuất hiện đúng một lần; độ dài các đoạn là 2, 3, 3, 3.

### Bài 4: đường găng

Một đồ thị có A (4 giây) và B (2 giây) chạy độc lập; C (3 giây) cần A; D (5 giây) cần B; E (1 giây) cần cả C và D. Với đủ worker và bỏ qua overhead, thời gian tối thiểu là bao nhiêu?

**Gợi ý:** Nhánh A → C mất 7 giây; nhánh B → D mất 7 giây; E cần cả hai rồi mất thêm 1 giây. Tổng thời gian lý tưởng là 8 giây.

### Bài 5: speedup và efficiency

Chương trình tuần tự mất 120 giây, chương trình dùng 6 worker mất 30 giây. Tính speedup và efficiency.

**Gợi ý:**

\[
S_6 = \frac{120}{30}=4,\qquad
E_6=\frac{4}{6}\approx 66{,}7\%
\]

Phần chênh so với lý tưởng có thể do tuần tự, giao tiếp, đồng bộ, mất cân bằng hoặc overhead khác.

### Bài 6: chọn granularity

Một hệ thống có 1 triệu tác vụ, mỗi tác vụ mất 2 microsecond nhưng cần 10 microsecond để đưa vào scheduler. Cần xem xét điều gì?

**Gợi ý:** Chi phí điều phối lớn hơn thời gian tính của từng tác vụ. Có thể gộp nhiều đơn vị nhỏ vào batch để giảm overhead trên mỗi đơn vị công việc. Sau khi gộp cần đo lại vì batch quá lớn có thể gây mất cân bằng tải.

### Bài 7: pipeline hay data parallelism?

Một hệ thống xử lý ảnh có các bước đọc, giải mã, lọc và mã hóa. Cách chia các bước cho worker là loại phân rã nào? Nếu chia tập ảnh thành các nhóm rồi mỗi worker chạy cả bốn bước thì sao?

**Gợi ý:** Chia theo các giai đoạn là phân rã tác vụ/pipeline. Chia tập ảnh thành nhóm và áp dụng cùng quy trình cho mỗi nhóm là phân rã dữ liệu. Hai cách có thể kết hợp.

## 14. Thuật ngữ cốt lõi

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Concurrency** | Nhiều công việc có tiến triển đan xen trong cùng khoảng thời gian |
| **Parallelism** | Nhiều phần công việc thực sự chạy đồng thời trên nhiều tài nguyên thực thi |
| **Decomposition** | Chia bài toán thành các phần có thể phân phối |
| **Data decomposition** | Chia dữ liệu để các worker áp dụng phép xử lý tương tự lên các phần khác nhau |
| **Task decomposition** | Chia công việc thành các tác vụ có chức năng/trách nhiệm khác nhau |
| **Partition / chunk** | Phần dữ liệu hoặc công việc được chia ra |
| **Task graph / DAG** | Đồ thị mô tả tác vụ và quan hệ phụ thuộc có hướng, không chu trình |
| **Critical path** | Chuỗi phụ thuộc dài nhất giới hạn thời gian hoàn thành lý tưởng |
| **Granularity** | Kích thước đơn vị công việc được giao |
| **Load balancing** | Phân phối công việc để hạn chế worker rảnh và worker quá tải |
| **Work stealing** | Worker rảnh lấy tác vụ từ hàng đợi của worker khác |
| **Barrier** | Điểm đồng bộ yêu cầu các worker đến trước khi tiếp tục |
| **Speedup / efficiency** | Mức tăng tốc / mức sử dụng tài nguyên so với lý tưởng |
| **Strong / weak scaling** | Đo khả năng tăng tốc bài toán cố định / tăng kích thước bài toán theo số worker |

Khi thiết kế một chương trình song song, hãy bắt đầu từ **cấu trúc bài toán và dữ liệu**: phần nào độc lập, phần nào phụ thuộc, và dữ liệu cần di chuyển bao xa. Phân rã dữ liệu phù hợp khi nhiều phần dữ liệu có thể xử lý tương tự; phân rã tác vụ phù hợp khi bài toán gồm các bước hoặc trách nhiệm khác nhau. Kết hợp hai cách, chọn granularity và lịch phân phối hợp lý, rồi đo cả tính đúng lẫn hiệu năng sẽ giúp tận dụng nhiều lõi mà vẫn giữ được kết quả tin cậy.
