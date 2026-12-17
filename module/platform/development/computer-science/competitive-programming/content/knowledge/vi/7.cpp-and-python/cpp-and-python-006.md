# Đo thời gian, bộ nhớ và kết quả trên cùng máy rồi giải thích chênh lệch với lần nộp thật

Một số đo chỉ có ý nghĩa khi bạn biết nó đo chương trình nào, trên dữ liệu nào và trong phạm vi nào. “C++ chạy nhanh hơn Python” hoặc “máy mình chạy dưới một giây” chưa đủ để quyết định một lời giải sẽ được chấp nhận. Hai bản có thể khác thuật toán, cách đọc, lượng đầu ra hoặc loại bộ nhớ được công cụ ghi nhận.

Bài học này hướng dẫn tạo một phép so sánh có thể tái hiện, kiểm tra tính đúng trước khi đo và diễn giải kết quả cục bộ trong giới hạn của nó. Tình huống `luyen-de-theo-ma` cung cấp các ca truy vấn tĩnh, truy vấn động và quy trình đối chiếu dùng chung cho C++ và Python. Những con số đầu ra của ca được tính từ dữ liệu đã cho; bài học không ghi nhận một lần chạy hay lần nộp nào chưa thực hiện.

## 1. Bắt đầu bằng câu hỏi mà phép đo cần trả lời

Các câu hỏi khác nhau cần phép đo khác nhau:

| Câu hỏi | Phạm vi đo phù hợp |
| --- | --- |
| Lời giải có đáp ứng giới hạn một lần chạy không? | Toàn tiến trình với đầy đủ đọc, xử lý và ghi |
| Hai cách lưu có làm giảm bộ nhớ đủ nhiều không? | Bộ nhớ đỉnh theo cùng một công cụ và cùng dữ liệu |
| Bộ đọc có phải điểm nghẽn không? | Các giai đoạn đọc, phân tích và xử lý có ranh giới rõ |
| Thuật toán mới có giảm công việc không? | Độ phức tạp và thời gian trên nhiều kích thước, cùng cách nhập xuất |
| Hai ngôn ngữ có cho cùng kết quả không? | Cùng đầu vào và tiêu chí chấm trước khi so hiệu năng |
| Vì sao lần nộp thật khác cục bộ? | Đối chiếu cấu hình, dữ liệu, cách đo và phản hồi thực tế |

Không cần đo mọi thứ cho mọi bài. Nếu phép đếm đã cho thấy hàng nghìn tỉ trạng thái, vấn đề chính là thuật toán. Nếu chương trình sai đáp án, thời gian nhanh chưa chứng minh nó hoàn thành đúng công việc.

Một giả thuyết có thể kiểm tra là: “Hai bản dùng cùng tổng tiền tố; bản Python giữ toàn bộ token nên bộ nhớ đỉnh lớn hơn bản đọc theo dòng.” Phép đo tiếp theo cần tập trung vào dữ liệu còn sống và bộ nhớ, thay vì chỉ ghi một số giây rồi suy nguyên nhân.

## 2. Ghi nhận cấu hình đủ để chạy lại

Mỗi lượt đo nên gắn với một bản mã cụ thể và các thông tin:

```text
Mã đề và loại phép thử.
Phiên bản mã nguồn hoặc dấu nhận diện bản đã lưu.
Ngôn ngữ, trình biên dịch hoặc trình thông dịch và phiên bản.
Lệnh biên dịch, lệnh chạy, tham số quan trọng.
Hệ điều hành, máy đo và chế độ nguồn nếu có ảnh hưởng đáng kể.
Tệp đầu vào, kích thước và quy tắc sinh.
Cách thu đầu ra và tiêu chí kiểm tra.
Công cụ đo bộ nhớ, tên đại lượng và đơn vị.
Số lượt, từng số đo và cách tổng hợp.
```

Không cần công bố thông tin nhận dạng riêng của máy. Một mô tả kỹ thuật vừa đủ để biết các phép so có cùng bối cảnh thường đã hữu ích.

Với C++, biên dịch thành công trước khi chạy và lưu cờ tối ưu. Không chạy tệp thực thi cũ sau một lần biên dịch thất bại. Với Python, ghi đúng trình thông dịch đang dùng; một máy có thể có nhiều phiên bản và nhiều cách triển khai.

Đo hai bản trên cùng máy giúp loại bớt sự khác nhau do thiết bị, nhưng chưa kiểm soát được mọi yếu tố. Tiến trình nền, chế độ nguồn, nhiệt độ và bộ nhớ đệm vẫn có thể gây dao động. Khi số đo bất thường, cần xem các yếu tố này trước khi kết luận thuật toán thay đổi hiệu năng một cách lớn.

## 3. Kiểm tra kết quả trước khi xếp hạng tốc độ

Một chương trình bỏ bớt truy vấn, không in đáp án hoặc đọc thiếu dữ liệu có thể chạy rất nhanh. Vì vậy, hãy xác nhận:

- Mã thoát cho biết chương trình kết thúc bình thường.
- Số lượng kết quả đúng với số truy vấn cần trả lời.
- Nội dung đáp án đúng theo tiêu chí của bài.
- Không có log hoặc lời nhắc lẫn vào đầu ra.
- Cả hai bản xử lý đúng cùng một tập đầu vào.

Đối với số nguyên có đáp án duy nhất, có thể so các token theo đúng định dạng bài. Với số thực, dùng điều kiện sai số. Với bài cho nhiều phương án hợp lệ, cần bộ kiểm tra tính hợp lệ, không chỉ so chuỗi với một đáp án mẫu.

Kiểm tra đúng trên ca nhỏ và ca biên trước, rồi mới đo trên dữ liệu lớn. Nếu có lời giải trực tiếp chậm nhưng dễ hiểu, dùng nó làm đối chứng trên miền nhỏ. Một phản hồi được chấp nhận từ hệ thống chấm là bằng chứng quan trọng cho bản và dữ liệu được chấm, nhưng vẫn cần lưu đúng bản mã để biết mình đang đo cái gì.

## 4. Ca nền: truy vấn tổng tĩnh trong C++ và Python

Dùng ca tự kiểm tra của tình huống `luyen-de-theo-ma`, liên quan đến [CSES 1646](https://cses.fi/problemset/task/1646). Trước khi nộp, đọc định dạng chuẩn và giới hạn trên trang đề; ca dưới đây không thay thế toàn bộ đặc tả chính thức.

```text
5 4
1000000000 1000000000 1000000000 7 2
1 1
5 5
1 3
2 5
```

Chỉ số bắt đầu từ `1`, hai đầu đoạn đều được tính. Đầu ra:

```text
1000000000
2
3000000000
2000000009
```

### 4.1. Hai thuật toán cần phân biệt khi so

**Cộng trực tiếp:** với mỗi truy vấn `[l, r]`, cộng mọi phần tử từ `l` đến `r`. Tổng công việc theo độ dài các đoạn truy vấn; trường hợp xấu có thể là `O(nq)`.

**Tổng tiền tố:** xây `prefix[0] = 0`, `prefix[i]` là tổng `i` phần tử đầu. Mỗi truy vấn trả:

```text
prefix[r] − prefix[l − 1]
```

Thời gian `O(n + q)`, dữ liệu bảng `O(n)`.

Nếu so bản C++ cộng trực tiếp với bản Python tổng tiền tố, bạn đang so cả thuật toán lẫn ngôn ngữ. Kết quả không thể được dùng để suy một hệ số nhanh chậm chung giữa hai ngôn ngữ.

Một thiết kế rõ hơn là giữ bốn bản có tên khác nhau:

```text
C++ trực tiếp; C++ tiền tố.
Python trực tiếp; Python tiền tố.
```

Trước tiên, dùng ca nhỏ để đối chiếu kết quả. Sau đó, trên các kích thước phù hợp, so thay đổi thuật toán trong cùng ngôn ngữ và so cùng thuật toán giữa hai ngôn ngữ. Không bắt bản trực tiếp chạy dữ liệu rất lớn vô ích nếu phân tích đã cho thấy nó không khả thi.

### 4.2. Kiểu số là điều kiện của phép đo đúng

Truy vấn `[1, 3]` cho `3000000000`, vượt phạm vi số nguyên có dấu 32 bit. Trong C++, cần kiểu đủ rộng cho tổng và phép cộng trung gian. Gán một biểu thức đã tràn sang kiểu rộng không sửa được kết quả.

Python `int` xử lý các giá trị này theo mô hình số nguyên của ngôn ngữ, nhưng bộ nhớ đối tượng và cách giữ danh sách vẫn cần tính. Một bản nhanh hơn vì dùng kiểu hẹp nhưng tạo sai đáp án không phải một lựa chọn hiệu năng hợp lệ.

## 5. Ca truy vấn động: giữ đúng ý nghĩa phép gán

Chuyển sang nhánh thực hành liên quan [CSES 1648](https://cses.fi/problemset/task/1648), dùng cùng mảng ban đầu:

```text
5 7
1000000000 1000000000 1000000000 7 2
2 1 3
1 2 4
2 1 3
1 2 4
2 2 2
1 5 10
2 4 5
```

Trong ca này, `1 k u` gán vị trí `k` thành `u`, còn `2 l r` hỏi tổng đoạn đóng. Bốn kết quả:

```text
3000000000
2000000004
4
17
```

Phép gán vị trí `2` thành `4` lần thứ hai không làm tổng thay đổi. Nếu Fenwick cung cấp thao tác cộng độ chênh, cập nhật cần:

```text
delta = u − a[k]
Fenwick.add(k, delta)
a[k] = u
```

Không cộng trực tiếp `u` mỗi lần gán.

### Đối chiếu trước rồi đo

Bản tham chiếu trực tiếp giữ mảng hiện tại, thực hiện phép gán và cộng từng phần tử ở truy vấn tổng. Bản Fenwick được đối chiếu với nó sau mỗi truy vấn tổng trên dữ liệu nhỏ.

Một bản Fenwick thường có `O(log n)` cho cập nhật và truy vấn, nhưng thời gian xây ban đầu phụ thuộc cách cài: thêm từng phần tử có thể `O(n log n)`, còn một cách xây chuyên biệt có thể đạt tuyến tính. Khi so hai bản, ghi đúng cách xây thực sự dùng, không gán cùng cận cho mọi mã mang tên Fenwick.

Số mảng được giữ cũng cần nhất quán khi giải thích bộ nhớ. Một bản giữ cả mảng giá trị hiện tại và cây, bản khác lấy giá trị cũ theo cách khác: đó là khác biệt thiết kế, không chỉ khác biệt ngôn ngữ.

## 6. Dùng đúng một bộ dữ liệu đã lưu cho cả hai bản

Theo tình huống thực hành:

- Tách bộ sinh khỏi hai lời giải.
- Dùng **seed 17** để sinh **100 ca nhỏ**.
- Mỗi ca có từ **1 đến 30 phần tử** và **60 thao tác**.
- Lưu chính đầu vào đã sinh để cả C++ và Python đọc cùng dữ liệu.
- Khi lệch, lưu chỉ số truy vấn sai đầu tiên rồi rút gọn ca trước khi sửa.

Seed chỉ giúp tái hiện khi thuật toán sinh, các miền giá trị và thứ tự gọi bộ sinh được giữ. Hai bộ sinh khác nhau có cùng seed không tự tạo cùng tệp. Tệp đã lưu là đối tượng so trực tiếp, có thể kèm dấu băm để nhận diện mà không phải dựa vào tên giống nhau.

Trong bài thực tế chỉ nhận một ca mỗi lần chạy, dùng 100 tệp độc lập hoặc một công cụ điều phối gọi từng lời giải. Không tự nối các ca bằng một định dạng mới rồi nộp như thể đề có biến `t`.

Ca nhỏ phục vụ tìm lỗi, không đại diện cho dữ liệu hiệu năng lớn. Sau khi hai bản đúng, tạo riêng dữ liệu lớn theo giới hạn chuẩn đã xác nhận. Lưu riêng các loại dữ liệu để không lẫn kết quả kiểm tra tính đúng với số đo hiệu năng.

## 7. Chọn dữ liệu lớn theo giả thuyết hiệu năng

Dữ liệu lớn không chỉ là một tệp dài bất kỳ. Cấu trúc của nó cần làm lộ chi phí đang xét.

| Muốn kiểm tra | Dữ liệu hoặc cách bố trí có ích |
| --- | --- |
| Cộng trực tiếp theo truy vấn | Nhiều truy vấn đoạn dài |
| Nhập xuất | Nhiều token, nhiều kết quả và các giá trị có số chữ số phù hợp ràng buộc |
| Phân nhánh cập nhật, truy vấn | Ghi rõ tỉ lệ hai loại thao tác |
| Bộ nhớ bảng và mảng | Kích thước dữ liệu gần cận lớn nhất |
| Bộ nhớ đầu vào | Cùng số token nhưng giữ cả tệp hoặc đọc từng phần |
| Trạng thái cũ qua nhiều ca | Chạy ca lớn rồi ca nhỏ có cấu trúc khác |
| Độ sâu duyệt | Cây dạng đường đi thay vì chỉ cây cân đối |

Với nhánh truy vấn động, nên có phép gán lặp cùng giá trị, truy vấn một phần tử, truy vấn toàn đoạn và cập nhật hai đầu mảng. Những ca này vừa giúp kiểm tra đúng, vừa tránh đo một bản vô tình bỏ qua một loại thao tác.

Không chạy một bản trên dữ liệu thuận lợi rồi bản khác trên dữ liệu khó hơn và coi đó là so cùng điều kiện. Cũng không sinh dữ liệu ngay trong phần thời gian của một bản nhưng dùng tệp có sẵn cho bản còn lại.

Khi đo tăng trưởng, thay đổi kích thước theo một chuỗi có lý do và giữ những đặc tính khác tương đối nhất quán. Xu hướng theo kích thước giúp kiểm tra liệu mã có thao tác bậc hai ẩn, nhưng không thay thế phân tích độ phức tạp.

## 8. Thời gian toàn tiến trình, thời gian CPU và thời gian một đoạn

### 8.1. Thời gian trôi qua

Đồng hồ đo từ lúc bắt đầu đến lúc kết thúc ghi cả thời gian chương trình chờ hệ điều hành, chờ dữ liệu hoặc bị nhường CPU. Đây thường là số dễ quan sát khi dùng trình chạy cục bộ.

Nếu bấm giờ quanh việc tạo tiến trình và chờ hoàn tất, số đo còn có khởi động chương trình, môi trường chạy và cách truyền dữ liệu của công cụ điều phối.

### 8.2. Thời gian CPU

Một số công cụ báo thời gian CPU ở chế độ người dùng và chế độ hệ thống. Nó không luôn bằng thời gian trôi qua. Chương trình chờ dữ liệu có thể có thời gian trôi qua cao trong khi ít dùng CPU.

Cách hệ thống chấm áp dụng giới hạn có thể khác cách công cụ cục bộ báo. Ghi tên đại lượng và xác nhận quy tắc của kỳ thi trước khi so trực tiếp.

### 8.3. Thời gian một đoạn mã

C++ có thể dùng `std::chrono::steady_clock`; Python có `time.perf_counter()` cho khoảng thời gian trôi qua. Đặt hai mốc quanh phần cần khảo sát và ghi rõ nó gồm những gì.

Một số đo chỉ quanh vòng xử lý không gồm đọc và xuất. Nó hữu ích để chẩn đoán, nhưng không nên được gọi là thời gian toàn chương trình hoặc dùng một mình để đối chiếu giới hạn nộp.

Không in chẩn đoán trong vùng đang đo nếu mục tiêu là riêng thuật toán. Việc in có thể trở thành phần lớn chi phí. Tuy nhiên, nếu mục tiêu là toàn chương trình, các đáp án bắt buộc vẫn phải được tạo và ghi.

## 9. Tách thời gian đọc và xử lý mà không diễn giải sai thiết kế

Nếu chương trình đọc toàn bộ dữ liệu trước rồi xử lý, có thể đặt các mốc:

```text
t0: bắt đầu đọc.
t1: đã đọc, tách token và tạo cấu trúc cần cho xử lý.
t2: tính xong các đáp án.
t3: tạo và ghi xong đầu ra.
```

Khi ấy:

```text
Đọc và chuẩn bị = t1 − t0.
Xử lý = t2 − t1.
Tạo và ghi kết quả = t3 − t2.
```

Nếu chỉ đo `read()` nhưng tách token và chuyển số trong vòng xử lý, không gọi `t1 - t0` là toàn bộ thời gian nhập dữ liệu. Chuyển văn bản thành số là công việc thực có thể chiếm đáng kể.

### Chương trình đọc và xử lý xen kẽ

Một bản tổng tiền tố có thể đọc một số, cộng ngay rồi bỏ số đó. Không có ranh giới tự nhiên giữa “đọc hết” và “xử lý hết”. Cố tách bằng cách giữ mọi số sẽ tạo một bản thiết kế khác, có bộ nhớ đỉnh khác.

Có thể dùng một bản khảo sát riêng để phân tích, nhưng phải ghi rõ kết luận thuộc bản nào. Số đo riêng giai đoạn không được ghép tùy ý thành thời gian của bản trực tuyến cuối nếu các chi phí chồng lấp hoặc cách tổ chức đã đổi.

Tình huống thực hành yêu cầu ghi riêng thời gian đọc, xử lý và bộ nhớ trên dữ liệu lớn. Nếu kiến trúc đang dùng không cho tách trực tiếp, hãy nêu cách khảo sát và giới hạn của nó thay vì điền số chính xác giả tạo.

## 10. Trình chạy minh họa để đo toàn tiến trình

Ví dụ Python sau chạy hai bản đã chuẩn bị trên cùng một tệp đầu vào. Giả sử các tệp nằm cùng thư mục với script, bản C++ đã được biên dịch thành công và bản Python tên `solution.py`.

Nó đo thời gian trôi qua gồm việc tạo tiến trình, truyền dữ liệu qua ống, chạy và thu đầu ra. Tệp đầu vào được đọc vào bộ nhớ công cụ điều phối trước vùng đo.

```python
from pathlib import Path
import os
import subprocess
import sys
import time
from statistics import median

base = Path(__file__).resolve().parent
cpp_name = "main_submit.exe" if os.name == "nt" else "main_submit"
commands = {
    "cpp": [str(base / cpp_name)],
    "python": [sys.executable, str(base / "solution.py")],
}

input_data = (base / "case.in").read_bytes()
expected = (base / "case.out").read_bytes().split()
measurements = {name: [] for name in commands}

for repeat in range(3):
    names = list(commands)
    if repeat % 2:
        names.reverse()

    for name in names:
        start = time.perf_counter()
        result = subprocess.run(
            commands[name],
            input=input_data,
            capture_output=True,
            cwd=base,
            timeout=30,
            check=False,
        )
        elapsed = time.perf_counter() - start

        if result.returncode != 0:
            raise RuntimeError(f"{name}: exit code {result.returncode}")
        if result.stdout.split() != expected:
            raise RuntimeError(f"{name}: output differs")

        measurements[name].append(elapsed)
        print(name, repeat + 1, f"{elapsed:.6f}")

for name, samples in measurements.items():
    print(name, "median", f"{median(samples):.6f}")
```

### Phạm vi của ví dụ

- Mỗi lượt tạo một tiến trình mới; không đo riêng một hàm đã chạy nhiều lần trong cùng tiến trình.
- Đảo thứ tự chạy giảm bớt thiên lệch cố định do luôn cho một bản chạy trước, nhưng không loại mọi dao động.
- Ba lượt và ngưỡng chờ 30 giây chỉ là lựa chọn minh họa, không phải quy định chung.
- Mã giả định đáp án token nguyên có một cách biểu diễn tương ứng; cần đổi bộ kiểm tra cho loại bài khác.
- Toàn bộ đầu ra được thu vào bộ nhớ của công cụ điều phối. Nó khác việc ghi trực tiếp ra một tệp, và chưa phải phép đo bộ nhớ của tiến trình con.
- Công cụ không tự đo bộ nhớ đỉnh; không điền thêm một số bộ nhớ từ thời gian hoặc độ dài đầu ra.

Nếu tiến trình vượt thời gian chờ, công cụ báo lỗi tương ứng. Điều đó không có nghĩa nó bị TLE theo chính giới hạn máy chấm. Nó chỉ nói phép thử cục bộ không hoàn tất trong điều kiện đã đặt.

## 11. Đo bộ nhớ: đặt đúng tên cho đại lượng

Những số thường được công cụ báo có thể gồm:

| Đại lượng | Ý nghĩa cần xác nhận |
| --- | --- |
| Bộ nhớ cư trú | Phần trang nhớ hiện được giữ trong bộ nhớ vật lý theo cách hệ điều hành báo |
| Đỉnh bộ nhớ cư trú | Mức cao nhất được công cụ hoặc hệ điều hành ghi nhận trong phạm vi theo dõi |
| Không gian địa chỉ ảo | Vùng địa chỉ được ánh xạ hoặc dự trữ; không đồng nhất với bộ nhớ cư trú |
| Vùng cấp phát do công cụ theo dõi | Chỉ những cấp phát nằm trong phạm vi mà công cụ quan sát |
| Dung lượng đối tượng | Kích thước một đối tượng hoặc đồ thị đối tượng theo phép đo cụ thể |

Không so `getsizeof` của một danh sách với đỉnh bộ nhớ toàn tiến trình C++ rồi kết luận bên nào tiết kiệm hơn. Hai phép đo không cùng phạm vi.

### 11.1. Dùng công cụ phù hợp hệ điều hành

Một công cụ có báo đỉnh bộ nhớ của tiến trình là lựa chọn phù hợp khi muốn biết chương trình có vượt giới hạn. Xác nhận nó theo dõi tiến trình nào, có gộp tiến trình con không, dùng đơn vị gì và có giữ được đỉnh hay chỉ lấy mẫu theo chu kỳ.

Nếu chỉ quan sát cửa sổ giám sát tại một thời điểm, bạn có thể bỏ lỡ đỉnh ngắn trong lúc đọc toàn bộ tệp, chuyển token hoặc cấp phát lại mảng. Lấy mẫu thưa có thể cho một cận quan sát thấp hơn đỉnh thực.

Trên các môi trường có công cụ `time` báo thống kê tài nguyên, phải phân biệt bản của shell và chương trình ngoài, cũng như những tùy chọn và đơn vị khác nhau giữa hệ điều hành. Không sao chép một số từ một trường có tên gần giống rồi coi đó là byte ở mọi máy.

### 11.2. Công cụ theo dõi đối tượng không luôn bao phủ toàn tiến trình

Trong Python, phép đo nông đối tượng hoặc công cụ theo dõi cấp phát có thể giúp tìm vùng tạo dữ liệu. Chúng không mặc định bằng số đo mà hệ điều hành và hệ thống chấm áp dụng.

Trong C++, công cụ phát hiện lỗi bộ nhớ có thể thêm vùng quản lý, làm cả thời gian và bộ nhớ tăng. Đo bản đó để tìm lỗi, rồi dùng cấu hình phù hợp để đánh giá tài nguyên bản nộp.

### 11.3. Cẩn thận với thống kê tích lũy qua nhiều lần chạy

Một số API báo mức cực đại cho tập tiến trình con đã hoàn tất hoặc cho toàn thời gian tồn tại của một tiến trình. Không được lấy hai số cực đại trừ nhau rồi gọi đó là đỉnh của lần chạy thứ hai.

Cách rõ hơn là dùng công cụ tạo và theo dõi từng tiến trình riêng, lưu kết quả gắn với đúng lần chạy. Cùng một tập dữ liệu, cùng một công cụ và cùng đại lượng mới tạo được một phép so có thể diễn giải.

## 12. Tổng hợp số đo mà vẫn giữ bằng chứng gốc

Một lượt có thể bị chậm do việc ngoài chương trình. Vì vậy, khi so hai phương án gần nhau, vài lượt lặp có thể hữu ích.

Ghi từng số đo trước, rồi chọn một cách tổng hợp phù hợp như trung vị và phạm vi dao động. Không chỉ chọn lần nhanh nhất của bản này rồi so với trung bình của bản khác.

Một bảng ghi kết quả thực tế có thể là:

| Bản | Tệp dữ liệu | Phạm vi thời gian | Các lượt | Tổng hợp | Bộ nhớ, đại lượng và đơn vị | Kết quả |
| --- | --- | --- | --- | --- | --- | --- |
| C++ tiền tố | Tệp đã lưu | Toàn tiến trình | Điền sau khi chạy | Điền cùng quy tắc | Điền từ công cụ | Đúng hoặc thông tin lỗi |
| Python tiền tố | Cùng tệp | Cùng phạm vi | Điền sau khi chạy | Cùng quy tắc | Cùng loại phép đo | Đúng hoặc thông tin lỗi |

Không có số đo thì ghi “chưa đo”. Không biến cận lý thuyết hoặc ước tính thành một kết quả chạy đã quan sát.

Nếu độ chênh nhỏ hơn mức dao động thường thấy, chưa đủ cơ sở khẳng định một bản nhanh hơn ổn định. Nếu chênh lệch lớn và lặp lại, dùng phân tích để tìm nguyên nhân: thuật toán, vòng lặp, cấu trúc dữ liệu, đọc, đối tượng hay đầu ra.

Khi câu hỏi đã có bằng chứng đủ rõ, không cần tiếp tục đo lặp vô hạn. Quay lại hoàn thiện lời giải và kiểm tra những rủi ro còn lại.

## 13. Vì sao cùng mã có kết quả khác khi nộp thật?

Có nhiều khác biệt có thể cùng xuất hiện:

- Máy chấm khác CPU, bộ nhớ, hệ điều hành và cách lập lịch.
- Phiên bản trình biên dịch, thư viện, trình thông dịch hoặc cách triển khai khác.
- Cờ tối ưu và cấu hình chạy khác.
- Dữ liệu ẩn có cấu trúc xấu hơn dữ liệu cục bộ.
- Cách đo thời gian, bộ nhớ và các phần được tính khác.
- Giới hạn hoặc hệ số dành cho ngôn ngữ khác với điều bạn đang giả định.
- Bản đã nộp không phải bản vừa đo, hoặc giao diện đầu vào, đầu ra khác.
- Hành vi không xác định hoặc giả định phụ thuộc ngôn ngữ làm lỗi biểu hiện khác.

Một số đo cục bộ rất sát giới hạn không phải bảo đảm an toàn. Cần xem bậc tăng trưởng, dữ liệu xấu và mức dự phòng; không có một tỉ lệ dự phòng cố định áp dụng cho mọi hệ thống.

Cũng không thể lấy “máy chấm chậm hơn máy tôi hai lần ở một bài” làm hệ số chung cho mọi thuật toán. Một bài chủ yếu cấp phát đối tượng và một bài chủ yếu cộng mảng có thể chịu khác biệt phần cứng, môi trường theo cách khác nhau.

## 14. Giải thích chênh lệch từ phản hồi thực tế

| Phản hồi hoặc khác biệt | Hướng kiểm tra có căn cứ |
| --- | --- |
| Cục bộ đúng, nộp WA | Cùng bản mã, dữ liệu biên, kiểu trung gian, chỉ số, trạng thái nhiều test, UB |
| Cục bộ nhanh, nộp TLE | Cấu trúc dữ liệu xấu, tổng kích thước, độ phức tạp, khác môi trường, cách đo |
| Cục bộ ít bộ nhớ, nộp MLE | Có đo đúng đỉnh tiến trình không; bản sao, token, dung lượng dự trữ và môi trường |
| Cục bộ biên dịch được, nộp CE | Phiên bản, header, thư viện, tên lớp hoặc hàm và tệp chọn |
| Hai lần nộp thời gian khác nhau | Cùng bản, cùng cấu hình, mức dao động; không suy nguyên nhân duy nhất từ một số |
| Python chậm riêng trên một loại dữ liệu | Vòng lặp mức ngôn ngữ, khóa dài, đối tượng hoặc thao tác ẩn theo cấu trúc |
| C++ thay mức tối ưu thì đổi đáp án | Tìm UB và giả định không hợp lệ, không coi tắt tối ưu là sửa lỗi |

Với mỗi lần nộp, lưu mã đề, bản nguồn, ngôn ngữ, phản hồi thật và các chỉ số hệ thống thực sự cung cấp. Nếu chưa nộp, ghi “chưa nộp”; không viết “AC dự kiến” như một kết quả chấm.

Khi có lần sai đầu tiên, ghi nguyên nhân sau khi đã xác nhận bằng bằng chứng. “Do máy chấm” không đủ nếu chưa loại được thiếu ca biên, sai kiểu hoặc một vòng lặp đắt mà dữ liệu ngẫu nhiên không làm lộ.

Một ghi chú tốt có dạng:

```text
Quan sát: bản cục bộ chỉ đo phần xử lý, lần nộp bị TLE.
Giả thuyết: đọc và chuyển toàn bộ token chưa được tính trong số cục bộ.
Kiểm tra tiếp: đo toàn tiến trình trên cùng tệp lớn, ghi riêng cách tách token.
Kết luận: chỉ điền sau khi phép kiểm tra tạo đủ bằng chứng.
```

## 15. Thử riêng độ sâu 100000 đỉnh

Tình huống thực hành còn yêu cầu thử một đường thẳng **100000 đỉnh** để so duyệt đệ quy với ngăn xếp tường minh. Đây là một phép thử độc lập, không cộng vào số liệu của các ca truy vấn.

Đường đi có thể tạo độ sâu duyệt tuyến tính theo số đỉnh. Một cây ngẫu nhiên hoặc cân đối có thể không làm lộ vấn đề tương tự.

Ghi cho từng bản:

```text
Ngôn ngữ và phiên bản.
Giới hạn đệ quy hoặc ngăn xếp liên quan đã biết.
Mã thoát, ngoại lệ hoặc kết quả hoàn tất.
Thời gian theo cùng phạm vi.
Bộ nhớ đỉnh theo cùng công cụ.
Cách đánh dấu và thời điểm đưa đỉnh vào cấu trúc.
```

Trong Python, tăng giới hạn đệ quy không tự bảo đảm ngăn xếp và tài nguyên đủ. Trong C++, không có một số đỉnh đệ quy an toàn chung cho mọi hàm và máy. Một lần chạy thành công chỉ là bằng chứng trong môi trường đó.

Dạng lặp cũng phải thực hiện cùng công việc. Nếu bài cần xử lý con trước cha, không thể chỉ đổi sang lấy đỉnh từ stack rồi cập nhật ngay mà bỏ thứ tự cần thiết. Trước khi so hiệu năng, xác nhận hai bản trả cùng kết quả theo yêu cầu phép thử.

Không chỉ đo độ sâu; hãy giải thích kết quả bằng bộ nhớ mỗi khung gọi, trạng thái tường minh và giới hạn môi trường. Nếu một bản không hoàn tất, ghi đúng biểu hiện thay vì gán một thời gian giả hoặc coi đó là “chậm hơn” đơn thuần.

## 16. Một quy trình thực hành hoàn chỉnh

1. Đọc định dạng và giới hạn chuẩn của mã đề trước khi nộp.
2. Lưu các ca tĩnh, động đã cho với đầu ra đúng theo chỉ số bắt đầu từ `1`.
3. Hoàn thiện bản trực tiếp và bản tối ưu trong từng ngôn ngữ.
4. Đối chiếu 100 ca nhỏ dùng seed `17`, từ `1` đến `30` phần tử và `60` thao tác mỗi ca.
5. Khi lệch, giữ đầu vào và truy vấn sai đầu tiên; thu nhỏ trước khi sửa.
6. Khi đã đúng, tạo dữ liệu lớn có mục tiêu, dùng chính cùng tệp cho hai bản.
7. Ghi phiên bản, lệnh, thời gian toàn tiến trình, cách khảo sát đọc và xử lý, cùng bộ nhớ tối đa theo đại lượng rõ.
8. Chạy nhiều ca liên tiếp trong công cụ phù hợp để kiểm tra dữ liệu cũ.
9. Nộp nếu buổi luyện có bước nộp, rồi ghi phản hồi thực tế và các chỉ số được cung cấp.
10. So cục bộ với lần nộp theo điều kiện thật, chọn một việc cần thử lại từ bằng chứng.

Mỗi bước phục vụ một câu hỏi. Không cần ghép các ca độc lập thành một con số hiệu năng duy nhất, vì điều đó che mất phạm vi và cấu trúc của từng phép đo.

## 17. Bài tập tự kiểm tra

### Đề bài

**Bài 1 — Phạm vi đo.** Bản A chỉ đo vòng xử lý sau khi đọc hết dữ liệu. Bản B đo từ lúc tạo tiến trình đến khi thu xong đầu ra. Có thể so trực tiếp để chọn bản nhanh hơn toàn chương trình không? Cần thống nhất điều gì?

**Bài 2 — Dữ liệu chung.** Hai bộ sinh dùng seed `17` nhưng một bản gọi số ngẫu nhiên thêm một lần để chọn tên tệp. Có còn bảo đảm hai lời giải nhận cùng đầu vào không? Tại sao lưu tệp giúp phép so rõ hơn?

**Bài 3 — Tính đúng trước hiệu năng.** Trong ca động, bản Fenwick cộng `4` mỗi lần gặp `1 2 4` và chạy nhanh hơn bản tham chiếu. Vì sao số đo chưa có giá trị để chọn lời giải? `delta` đúng ở lần gán thứ hai là bao nhiêu?

**Bài 4 — Bộ nhớ.** Một số đo là kích thước nông danh sách Python; số còn lại là đỉnh bộ nhớ cư trú của tiến trình C++. Vì sao không so trực tiếp hai số? Cần đưa về cùng loại quan sát nào?

**Bài 5 — Giải thích TLE.** Cục bộ chạy nhanh trên các truy vấn đoạn một phần tử, hệ thống chấm báo TLE cho lời giải cộng trực tiếp. Nêu một cấu trúc dữ liệu đầu vào có thể giải thích khác biệt mà không cần giả định máy chấm bị lỗi.

**Bài 6 — Dao động.** Ba lượt của một bản dao động đáng kể; bản khác chỉ có một lượt nhanh hơn một chút. Có đủ để khẳng định ngôn ngữ thứ hai luôn nhanh hơn không? Cần giữ những bằng chứng và điều kiện nào?

**Bài 7 — Độ sâu.** Bản đệ quy hoàn tất đường đi 100000 đỉnh trên máy cục bộ. Có thể kết luận nó an toàn trên mọi môi trường không? Cần lưu thêm những thông tin gì?

**Bài 8 — Báo cáo trung thực.** Bạn đã tính tay đúng các đầu ra và viết mã, nhưng chưa chạy hoặc nộp. Những trường thời gian, bộ nhớ và kết quả chấm nên ghi thế nào? Vì sao không dùng cận lý thuyết làm số đo thật?

### Gợi ý tự đối chiếu

1. Chưa đủ. Cần cùng phạm vi, gồm hoặc loại cùng các giai đoạn; riêng thuật toán và toàn chương trình là hai câu hỏi khác nhau.
2. Không bảo đảm cùng chuỗi dữ liệu nếu thứ tự gọi thay đổi. Dùng chính tệp đã lưu cho cả hai bản giúp kiểm tra đầu vào giống nhau độc lập với bộ sinh.
3. Bản sai không thực hiện đúng nhiệm vụ, nên nhanh hơn không làm nó hợp lệ. Lần thứ hai giá trị cũ đã là `4`, nên `delta = 0`.
4. Phạm vi khác nhau: một số bỏ các đối tượng được tham chiếu và môi trường, số kia bao phủ tiến trình theo công cụ. Dùng cùng loại bộ nhớ đỉnh tiến trình khi đánh giá giới hạn, rồi dùng đo cấu trúc để giải thích chi tiết.
5. Nhiều truy vấn phủ toàn bộ hoặc phần lớn dãy làm tổng số phần tử được cộng tiến tới `nq`, trong khi ca một phần tử chỉ làm rất ít việc mỗi truy vấn.
6. Không. Cần cùng dữ liệu, cấu hình, phạm vi, số lượt hợp lý, các số gốc và mức dao động. Kết luận chỉ thuộc các điều kiện được kiểm tra, không tự thành quy luật cho mọi bài.
7. Không. Lưu ngôn ngữ, phiên bản, cấu hình, giới hạn liên quan, lượng dữ liệu mỗi lời gọi, mã thoát và bộ nhớ thực đo. Máy chấm có thể có điều kiện khác.
8. Ghi “chưa chạy”, “chưa đo” hoặc “chưa nộp” đúng trường. Cận lý thuyết mô tả lượng công việc và dữ liệu, không cung cấp số giây hay số byte toàn tiến trình đã quan sát.

Một phép đo tốt giữ được mối liên hệ giữa mã, dữ liệu, kết quả và môi trường. Hãy dùng cùng đầu vào để kiểm tra tính đúng, thống nhất phạm vi thời gian và bộ nhớ, rồi giải thích chênh lệch bằng những giả thuyết có thể kiểm tra. Khi đối chiếu với lần nộp thật, giữ rõ điều đã quan sát và điều còn cần thử tiếp.