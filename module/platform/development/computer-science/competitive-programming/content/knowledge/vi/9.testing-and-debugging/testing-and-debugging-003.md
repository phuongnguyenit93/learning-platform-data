# Viết lời giải chậm đáng tin cậy để kiểm thử đối chiếu

Một lời giải tối ưu thường chứa những bước khó kiểm tra bằng mắt: sắp xếp lại dữ liệu, gộp nhiều trạng thái, bỏ qua một nhánh hoặc đếm nhiều đối tượng bằng một công thức. Để tìm lỗi, bạn có thể viết thêm một lời giải chậm, trực tiếp theo định nghĩa, rồi chạy cả hai trên cùng những đầu vào nhỏ.

Phương pháp này gọi là **kiểm thử đối chiếu**. Lời giải chậm đóng vai trò tính kết quả tham chiếu cho các ca mà nó xử lý được. Nó không tự đáng tin chỉ vì chậm hoặc ít dòng; cần một mô hình đúng, lập luận đủ rõ và những ca tính tay để xác nhận chính nó.

Bài học dùng bài đếm nghịch thế của dãy. Qua ví dụ, bạn sẽ xây bản duyệt mọi cặp, chứng minh phạm vi kiểm tra, nối nó với một lời giải nhanh và tổ chức quá trình lưu sai lệch. Mục tiêu là biến một kết quả “hai chương trình khác nhau” thành một đầu vào có thể giải thích và sửa lỗi.

## 1. Vai trò và giới hạn của lời giải đối chứng

### 1.1. Chậm nhưng phản ánh trực tiếp yêu cầu

Một bản đối chứng tốt thường chọn phương pháp đơn giản nhất có thể chứng minh:

- Duyệt mọi cặp thay vì dùng cấu trúc truy vấn.
- Liệt kê mọi tập con thay vì loại trạng thái bằng tham lam.
- Thử mọi vị trí cắt thay vì tìm ngưỡng bằng nhị phân.
- Mô phỏng từng thao tác thay vì dùng cập nhật lười.
- Cộng từng phần tử của đoạn thay vì dùng công thức tiền tố.

Nó chấp nhận độ phức tạp cao vì chỉ chạy trên dữ liệu nhỏ. Đổi lại, từng ứng viên và từng điều kiện dễ đối chiếu với phát biểu hơn.

Không cần biến lời giải chậm thành một bản đủ giới hạn để nộp. Nếu việc tối ưu nó làm xuất hiện cùng những quyết định khó kiểm tra như bản nhanh, bạn có thể mất nguồn đối chiếu độc lập đang cần.

### 1.2. Bản đối chứng cũng là một chương trình cần xác nhận

Những lỗi có thể nằm ở cả hai phía:

- Hiểu nhầm đoạn liên tiếp thành tập con.
- Dùng dấu không nghiêm ngặt thay cho nghiêm ngặt.
- Bỏ sót phần tử đầu hoặc cuối.
- Tính trùng một ứng viên.
- Tràn biến đếm hoặc tổng.
- Sử dụng lại dữ liệu đã bị chương trình kia sửa.
- Đọc hoặc xuất sai định dạng.

Vì vậy, khi hai kết quả lệch, chưa biết chắc bên nào sai. Cần kiểm tra định nghĩa và đầu vào cụ thể. Khi chúng bằng nhau, cũng chưa chứng minh cả hai đều đúng nếu có chung một hiểu nhầm.

### 1.3. Phạm vi kết luận phải được giữ rõ

Nếu đã so 1.000 ca nhỏ mà không lệch, kết luận trực tiếp là hai chương trình đồng ý trên 1.000 ca ấy. Không biến thành “thuật toán đúng với mọi đầu vào” hoặc “chắc chắn đạt giới hạn thời gian”.

Kiểm thử đối chiếu tìm phản ví dụ và lỗi cài đặt. Chứng minh tính đúng đắn, phân tích độ phức tạp và kiểm tra tài nguyên ở dữ liệu lớn vẫn có vai trò riêng.

Một bản đối chứng đúng nhưng chỉ chạy được n ≤ 25 không kiểm chứng trực tiếp được số vòng lặp, bộ nhớ hoặc kiểu số xuất hiện ở n = 200000.

## 2. Chốt hợp đồng chung trước khi viết hai chương trình

Cả hai lời giải phải xử lý cùng một bài toán:

| Phần cần thống nhất | Câu hỏi |
|---|---|
| Miền đầu vào | Có cho số âm, số 0, phần tử trùng, dữ liệu rỗng không? |
| Ứng viên | Cặp chỉ số, cặp giá trị, đoạn hay tập con? |
| Điều kiện | Nghiêm ngặt hay có dấu bằng, có hướng hay vô hướng? |
| Mục tiêu | Đếm, tồn tại, tối ưu hay xuất một phương án? |
| Biểu diễn | Chỉ số từ đâu, số dòng và kiểu kết quả là gì? |
| Dữ liệu thay đổi | Có sửa đầu vào hay trạng thái giữa các lần gọi không? |

Không dùng việc hai chương trình có cùng tên hàm làm bằng chứng chúng cùng hợp đồng. Một bản đếm cặp giá trị phân biệt khác với bản đếm cặp vị trí, dù cả hai đều có thể được đặt tên `countPairs`.

Nếu tự giới hạn kích thước cho lời giải chậm, hãy ghi đó là giới hạn công cụ kiểm tra. Các thuộc tính còn lại vẫn phải giữ theo miền của đề gốc. Không bỏ phần tử trùng khỏi bộ sinh chỉ vì bản nhanh xử lý chúng chưa chắc chắn.

## 3. Ví dụ chính: đếm nghịch thế

### 3.1. Đề bài đầy đủ

Cho dãy n số nguyên. Một nghịch thế là một cặp chỉ số `(i,j)` thỏa:

```text
1 ≤ i < j ≤ n
và
a[i] > a[j].
```

Hãy đếm số nghịch thế.

Dữ kiện minh họa:

```text
1 ≤ n ≤ 200 000
−10⁹ ≤ a[i] ≤ 10⁹
Có đúng một bộ dữ liệu.
```

Đầu vào gồm n rồi n phần tử. Đầu ra là một số nguyên. Hai phần tử bằng nhau không tạo nghịch thế với nhau. Những lần xuất hiện ở vị trí khác nhau vẫn là các phần tử riêng.

Ca tự kiểm tra:

```text
Input
4
3 1 2 1

Output
4
```

Bốn cặp theo chỉ số từ 1 là:

```text
(1,2): 3 > 1
(1,3): 3 > 2
(1,4): 3 > 1
(3,4): 2 > 1
```

Cặp `(2,4)` có hai giá trị bằng 1, không được tính. Mục tiêu là số cặp vị trí, không phải số cặp giá trị phân biệt.

### 3.2. Những quyết định cần giữ nguyên

- Chỉ xét i < j để giữ thứ tự gốc và không tính mỗi cặp hai lần.
- Dùng `>` chứ không dùng `>=`.
- Không sắp xếp dãy trước khi bản đối chứng xét các cặp, vì thứ tự vị trí là một phần định nghĩa.
- Kết quả tối đa là `n(n−1)/2`, nên ở n = 200000 có thể đạt `19 999 900 000`.

Số đếm này vượt miền số nguyên có dấu 32 bit. Trong C++ trên môi trường thi thông dụng, long long phù hợp. Bản chậm chạy với n nhỏ vẫn nên dùng kiểu kết quả đúng để không tạo sự khác biệt giao diện ngoài ý muốn.

## 4. Viết bản chậm theo định nghĩa và chứng minh nó

### 4.1. Thuật toán

```text
answer = 0
Với i từ 1 đến n:
    Với j từ i+1 đến n:
        Nếu a[i] > a[j]:
            answer tăng 1
Trả answer.
```

Không có bước sắp xếp, nén tọa độ hoặc công thức đếm theo nhóm. Hai vòng lặp chỉ liệt kê các ứng viên của định nghĩa.

### 4.2. Tính đầy đủ và không đếm trùng

Với mỗi cặp chỉ số hợp lệ i < j, vòng ngoài có đúng một lượt i và vòng trong của lượt ấy có đúng một lượt j. Vì vậy cặp xuất hiện đúng một lần.

Thuật toán chỉ tăng đáp án khi `a[i] > a[j]`, đúng điều kiện của nghịch thế. Do đó:

- Mọi nghịch thế đều được tính.
- Không cặp nào không phải nghịch thế được tính.
- Không nghịch thế nào bị tính lặp.

Hai chỉ số tăng trong các phạm vi hữu hạn nên quy trình kết thúc. Đây là một chứng minh ngắn cho bản đối chứng, không chỉ là nhận xét “vét cạn thì chắc đúng”.

### 4.3. Độ phức tạp và giới hạn sử dụng

Có `n(n−1)/2` cặp, nên thời gian là Θ(n²), bộ nhớ phụ ngoài dãy là O(1).

Đối với kiểm thử hàng nghìn ca, chọn n nhỏ, chẳng hạn từ 1 đến 25. Không chạy bản này ở n = 200000 rồi kết luận bộ đối chiếu quá chậm là bằng chứng lời giải nhanh không khả thi.

Nếu chỉ chạy một vài ca cỡ vài nghìn, cần ước lượng số cặp và thời gian cụ thể. Giới hạn n của công cụ đối chứng là quyết định thực dụng theo số ca và máy, không phải một ngưỡng cố định đúng cho mọi trường hợp.

### 4.4. Chương trình C++17 đối chứng độc lập

```cpp
#include <iostream>
#include <vector>
using namespace std;

long long inversionCountSlow(const vector<long long>& values) {
    long long answer = 0;
    const int n = static_cast<int>(values.size());

    for (int left = 0; left < n; ++left) {
        for (int right = left + 1; right < n; ++right) {
            if (values[left] > values[right]) {
                ++answer;
            }
        }
    }
    return answer;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    cin >> n;
    vector<long long> values(n);
    for (long long& value : values) {
        cin >> value;
    }

    cout << inversionCountSlow(values) << '\n';
    return 0;
}
```

Chương trình đọc một bộ giống đề gốc, nhưng nên được chạy trong miền nhỏ của kế hoạch đối chiếu. Không có log hay danh sách cặp trên stdout; nếu cần xem các cặp, dùng một cấu hình chẩn đoán riêng.

Hàm nhận tham chiếu hằng nên không sửa thứ tự dữ liệu của bên gọi. Các phép so sánh không cần trừ hai giá trị; điều này tránh việc tạo hiệu không cần thiết khi miền số của một bài khác lớn hơn.

## 5. Kiểm tra chính lời giải chậm bằng các ca biết trước

Các dòng dưới đây là các đầu vào độc lập:

| Dãy | Kết quả | Căn cứ |
|---|---:|---|
| `[5]` | 0 | Không có hai chỉ số khác nhau theo thứ tự |
| `[1,2,3]` | 0 | Không có phần tử trước lớn hơn phần tử sau |
| `[3,2,1]` | 3 | Mọi cặp đều là nghịch thế |
| `[2,2]` | 0 | Dấu bằng không được tính |
| `[2,2,1]` | 2 | Hai vị trí chứa 2 đều lớn hơn vị trí cuối |
| `[-1,-3,0]` | 1 | Chỉ cặp hai vị trí đầu thỏa |
| `[3,1,2,1]` | 4 | Danh sách đã liệt kê ở trên |
| `[1000000000,-1000000000]` | 1 | Biên giá trị và quan hệ so sánh |

Không dùng đáp án do một bản nhanh chưa được xác nhận tạo ra để điền bảng rồi gọi bản chậm đáng tin. Hãy tính bằng định nghĩa hoặc lập luận độc lập.

Các công thức bổ sung hữu ích:

- Dãy tăng không giảm có 0 nghịch thế.
- Dãy gồm các giá trị bằng nhau có 0 nghịch thế.
- Dãy giảm nghiêm ngặt có `n(n−1)/2` nghịch thế.

Với dãy có phần tử trùng, công thức của dãy giảm nghiêm ngặt không tự áp dụng. Phân biệt các tính chất trước khi dùng làm kiểm tra.

## 6. Tính độc lập giữa bản nhanh và bản chậm

### 6.1. Độc lập về quyết định khó kiểm tra

Một lời giải nhanh có thể dùng chia để trị và bước trộn:

- Đếm nghịch thế trong nửa trái.
- Đếm trong nửa phải.
- Đếm các cặp đi từ nửa trái sang nửa phải trong khi trộn hai nửa đã sắp xếp.

Nếu phần tử trái hiện tại không lớn hơn phần tử phải, lấy bên trái và không cộng cặp qua hai nửa. Nếu phần tử trái lớn hơn phần tử phải, mọi phần tử trái chưa lấy đều lớn hơn phần tử phải hiện tại, nên cộng số phần tử còn lại bên trái.

Bản nhanh dùng một lập luận đếm theo nhóm; bản chậm xét từng cặp trực tiếp. Sự khác nhau này giúp bộ đối chiếu phát hiện các lỗi ở công thức nhóm, giới hạn đoạn và cách xử lý bằng nhau.

Viết một bản “chậm” bằng cùng công thức nhóm nhưng dùng container kém hơn không tạo được cùng mức độc lập về ý tưởng.

### 6.2. Cùng sai vẫn có thể đồng ý

Nếu cả hai cùng hiểu nghịch thế là `a[i] >= a[j]`, chúng sẽ đồng ý nhưng sai trên `[2,2]`. Ca tính tay phân biệt dấu bằng cần có trước khi sinh nhiều ca.

Nếu cả hai cùng nhận một mảng đã bị sắp xếp ngoài ý muốn, chúng có thể cùng trả 0. Phải xác nhận dữ liệu thật sự được đưa tới từng hàm và giữ bản đầu vào gốc.

Độc lập không nhất thiết là dùng hai ngôn ngữ. Hai ngôn ngữ cùng sao chép một lỗi logic vẫn có thể đồng ý; hai thuật toán trong cùng ngôn ngữ với lập luận khác nhau có thể tạo đối chiếu rất hữu ích.

### 6.3. Giữ riêng quyền sửa dữ liệu

Một hàm đếm bằng trộn thường sắp xếp mảng. Nếu bạn gọi nó trước rồi đưa mảng đã đổi cho bản chậm, đang so hai đầu vào khác nhau.

Các cách quản lý hợp lệ:

- Hàm nhanh tự tạo bản sao cục bộ và công bố điều đó trong giao diện.
- Công cụ bọc đưa một bản sao riêng cho mỗi hàm có quyền sửa.
- Tính bản chậm trên dữ liệu gốc rồi vẫn giữ dữ liệu gốc độc lập cho việc lưu ca.

Không chỉ đổi thứ tự gọi rồi coi vòng đời đã rõ. Khi viết công cụ, hãy quyết định hàm nào được phép sửa và ghi lại đầu vào trước các lời gọi có thể thay đổi nó.

## 7. Bộ đối chiếu hàm hoàn chỉnh bằng Python

Đoạn dưới đây gồm bản chậm, bản đếm bằng trộn và công cụ duyệt miền nhỏ rồi sinh thêm dữ liệu. Nó phục vụ chạy cục bộ, không phải định dạng chương trình nộp của bài một bộ.

```python
from itertools import product
from random import Random


def count_slow(values):
    answer = 0
    for left in range(len(values)):
        for right in range(left + 1, len(values)):
            if values[left] > values[right]:
                answer += 1
    return answer


def count_fast(values):
    data = list(values)  # Không sửa đầu vào của bên gọi.
    buffer = [0] * len(data)

    def count_range(begin, end):
        if end - begin <= 1:
            return 0

        middle = (begin + end) // 2
        answer = (count_range(begin, middle) +
                  count_range(middle, end))
        left = begin
        right = middle
        write = begin

        while left < middle and right < end:
            if data[left] <= data[right]:
                buffer[write] = data[left]
                left += 1
            else:
                buffer[write] = data[right]
                right += 1
                answer += middle - left
            write += 1

        while left < middle:
            buffer[write] = data[left]
            left += 1
            write += 1
        while right < end:
            buffer[write] = data[right]
            right += 1
            write += 1

        for index in range(begin, end):
            data[index] = buffer[index]
        return answer

    return count_range(0, len(data))


def check_one(values, label):
    original = tuple(values)
    expected = count_slow(original)
    actual = count_fast(original)
    if expected != actual:
        print("Mismatch:", label)
        print("Expected:", expected)
        print("Actual:", actual)
        print("Input:")
        print(len(original))
        print(*original)
        return False
    return True


def main():
    checked = 0

    # Mọi dãy độ dài 1..6 với phần tử thuộc {-1, 0, 1}.
    for n in range(1, 7):
        for values in product((-1, 0, 1), repeat=n):
            if not check_one(values, ("exhaustive", n, checked)):
                return
            checked += 1

    seed = 2026
    random_source = Random(seed)
    for case_index in range(1000):
        n = random_source.randint(1, 25)
        values = [random_source.randint(-5, 5) for _ in range(n)]
        if not check_one(values, ("random", seed, case_index)):
            return
        checked += 1

    print("No mismatch in", checked, "generated cases")


if __name__ == "__main__":
    main()
```

### 7.1. Các chi tiết bảo vệ chất lượng đối chiếu

- original là tuple để hai lời gọi không sửa trực tiếp nó bằng giao diện thông thường.
- Bản nhanh tạo một list riêng để trộn.
- Bản chậm không sắp xếp và không dùng công thức đếm theo nhóm.
- Duyệt có hệ thống chứa nhiều phần tử bằng nhau, số âm và số 0.
- Bộ sinh giả ngẫu nhiên có seed và chỉ số ca để hỗ trợ tái hiện.
- Nếu lệch, công cụ in đầu vào hoàn chỉnh, không chỉ thông báo số ca.

Thông báo cuối chỉ nói không tìm thấy sai lệch trên các ca đã tạo. Nó không in Accepted và không tuyên bố đã kiểm tra n tối đa.

### 7.2. Quy mô của miền duyệt hết

Số dãy độ dài 1 đến 6 trên ba giá trị là:

```text
3 + 9 + 27 + 81 + 243 + 729 = 1 092.
```

Cộng 1.000 ca giả ngẫu nhiên, công cụ dự kiến kiểm tra 2.092 ca nếu không dừng sớm. Con số này suy từ vòng lặp, không phải một kết quả chạy đã được thực hiện trong bài học.

Mỗi ca có kích thước nhỏ để lời giải Θ(n²) hoàn thành phù hợp. Chọn một miền nhỏ có cấu trúc thường hữu ích hơn sinh vài dãy rất dài mà không còn tính được đáp án đối chứng.

### 7.3. Cách phát hiện một lỗi dấu bằng cụ thể

Nếu sửa nhánh trộn từ `data[left] <= data[right]` thành `<`, khi hai giá trị bằng nhau, thuật toán rơi vào nhánh cộng nghịch thế qua hai nửa.

Với `[1,1]`, bản chậm trả 0. Bản trộn sai có thể tính thêm một cặp vì đối xử dấu bằng như lớn hơn. Đây là ca nhỏ giải thích đúng cơ chế, không cần đọc hàng trăm phần tử từ một ca ngẫu nhiên dài.

Một cách sửa phải giữ đúng điều kiện nghịch thế nghiêm ngặt trong mọi bước trộn. Không thêm trường hợp riêng cho dãy hai phần tử bằng nhau rồi bỏ qua quy tắc chung.

## 8. Đối chiếu qua hai chương trình độc lập

### 8.1. Cùng một đầu vào, không sinh hai lần riêng

Khi chạy hai tệp thực thi hoặc hai ngôn ngữ:

1. Bộ sinh tạo một đầu vào cụ thể.
2. Lưu chính dữ liệu ấy hoặc giữ nó trong công cụ bọc.
3. Cung cấp cùng nội dung cho cả hai chương trình.
4. Xác nhận cả hai được tạo và chạy thành công.
5. Thu kết quả theo hợp đồng.
6. So sánh kết quả và lưu bằng chứng nếu lệch.

Không chỉ dùng “cùng seed” ở hai bộ sinh khác nhau rồi mặc định hai dữ liệu giống nhau. Thuật toán sinh, thứ tự gọi và cách chọn số có thể khác giữa các công cụ.

Tệp đầu vào đã lưu là bằng chứng tái hiện mạnh hơn một seed không có mô tả quy trình.

### 8.2. Kiểm tra lỗi chạy trước khi so sánh đáp án

Một chương trình có thể không tạo đầu ra vì biên dịch thất bại, gặp lỗi chạy hoặc bị công cụ dừng theo thời gian. Không chuyển một output rỗng thành số 0 rồi coi đó là kết quả thuật toán.

Bộ bọc cần phân biệt ít nhất:

```text
Không tạo được chương trình
Chạy không thành công hoặc không hoàn thành
Đầu ra sai cấu trúc
Đầu ra hợp lệ nhưng khác kết quả đối chứng.
```

Nếu một tệp thực thi cũ vẫn tồn tại sau lần biên dịch lỗi, đừng chạy nó như thể là mã mới. Kết quả đối chiếu chỉ có ý nghĩa khi xác nhận đúng bản đã được tạo.

### 8.3. Tách log khỏi kết quả

Bài nghịch thế chỉ cần một số nguyên. Các dòng ghi thời gian, seed hoặc cặp chỉ số để quan sát phải thuộc phần chẩn đoán cục bộ, không được trộn vào kết quả của tệp nộp.

Một công cụ so sánh token vẫn nên kiểm tra có đúng số lượng kết quả cần có. Đọc token đầu rồi bỏ mọi nội dung thừa có thể che lỗi output thật.

Việc công cụ terminal hiển thị chung stdout và stderr không chứng minh hai luồng đã trộn trong chương trình. Xem cấu hình thu luồng khi cần đối chiếu chính xác.

### 8.4. Đề chỉ đọc một bộ thì mỗi lần chạy phải đúng một bộ

Muốn thử nhiều ca độc lập, công cụ bọc có thể khởi chạy chương trình cho từng ca. Nếu tự tạo một giao diện hàm nhận nhiều ca trong cùng tiến trình để kiểm tra reset, phải nói rõ đó là công cụ cục bộ.

Không dán 100 đầu vào một bộ nối nhau rồi kết luận chương trình thiếu khả năng xử lý nhiều test. Nó chỉ phải thực hiện cấu trúc mà đề gốc yêu cầu.

## 9. So sánh đúng loại đáp án

### 9.1. Một số nguyên có kết quả duy nhất

Bài nghịch thế có một giá trị đếm duy nhất, nên có thể so sánh chính xác hai số sau khi kiểm tra định dạng. Dùng kiểu đủ rộng ở cả nơi sinh, hai lời giải và nơi phân tích kết quả.

Dấu phân cách hàng nghìn trong tài liệu không thuộc output. `19999900000` là một token số nguyên; một chuỗi có chèn dấu chấm không tự là cùng giá trị theo bộ đọc số nguyên.

### 9.2. Phương án có thể có nhiều biểu diễn đúng

Nếu bài yêu cầu một đường đi hoặc một tập tối ưu bất kỳ, hai đầu ra khác nhau có thể đều đúng. Khi ấy lời giải chậm có thể cung cấp giá trị tối ưu, còn một bộ xác minh kiểm tra phương án của bản nhanh:

- Cấu trúc và miền chỉ số đúng.
- Mọi điều kiện hợp lệ được đáp ứng.
- Giá trị phương án bằng giá trị tối ưu tham chiếu.
- Quy tắc hòa được đáp ứng nếu đề có nêu.

Không bác bỏ một phương án chỉ vì khác chuỗi tham chiếu. Cũng không chấp nhận một phương án chỉ vì giá trị mục tiêu đúng nếu các đối tượng bên trong vi phạm điều kiện.

### 9.3. Số thực và tiêu chí sai số

Nếu bài chấp nhận sai số, bộ so sánh cần phản ánh đúng công thức tuyệt đối hoặc tương đối được quy định. Không dùng một epsilon tùy ý cho mọi bài.

Nếu bản đối chứng cũng dùng công thức số thực nhạy sai số giống bản nhanh, hai bên có thể cùng lệch. Có thể cần cách tính chính xác hơn, biến đổi ổn định hoặc một mô hình đối chứng khác phù hợp dữ liệu nhỏ.

Chậm không tự là chính xác hơn về số học. Phương pháp tham chiếu phải có căn cứ với loại số đang dùng.

## 10. Khi tìm được sai lệch, điều tra cả hai phía

### 10.1. Tạo một hồ sơ đủ nhỏ

Lưu:

```text
Đầu vào hoàn chỉnh:
Bản mã và cấu hình của hai lời giải:
Kết quả hai bên:
Kết quả tính tay hoặc danh sách ứng viên nếu có:
Seed và chỉ số ca nếu được sinh:
Thông báo chạy bất thường nếu có:
```

Sau đó kiểm tra tính hợp lệ của đầu vào và tính đúng của bản chậm trên chính ca đó. Không sửa bản nhanh ngay chỉ vì nhãn biến bên kia tên là expected.

Với nghịch thế, có thể liệt kê mọi cặp chỉ số được tính. So danh sách này với định nghĩa thường cho biết đang thiếu cặp qua hai nửa hay tính nhầm các giá trị bằng nhau.

### 10.2. Thu nhỏ mà vẫn giữ khác biệt

Thử bỏ một đoạn phần tử hoặc đơn giản hóa các giá trị. Sau mỗi thay đổi, chạy lại cả hai và chỉ giữ thay đổi nếu đầu vào còn hợp lệ, sai lệch còn tồn tại.

Đối với bài nghịch thế, nén các giá trị theo thứ hạng có thể giữ quan hệ lớn hơn và bằng nhau, nên có thể giúp đơn giản hóa một ca logic. Tuy nhiên, nếu lỗi đang phụ thuộc giá trị lớn hoặc chuyển kiểu, đổi các số thành thứ hạng nhỏ có thể làm mất lỗi cần giữ.

Không có một phép thu nhỏ đúng cho mọi nguyên nhân. Mỗi bước phải xác nhận lại sai lệch chứ không chỉ nhìn dữ liệu đã ngắn hơn.

### 10.3. Xác định lỗi mô hình, thuật toán hay cài đặt

- Nếu hai bên đang giải hai định nghĩa khác nhau, sửa hợp đồng.
- Nếu mã giả của bản nhanh đã trả sai, sửa ý tưởng hoặc chứng minh.
- Nếu ý tưởng đúng nhưng mã dùng sai dấu, chỉ số hoặc trạng thái, sửa cài đặt.
- Nếu bản chậm đếm trùng hoặc sai miền số, sửa đối chứng rồi chạy lại các ca đã dùng nó.
- Nếu công cụ cấp hai dữ liệu khác nhau hoặc chạy tệp cũ, sửa quy trình kiểm tra.

Một ca khác biệt chưa tự chọn một lớp trong số này. Đường thực thi và định nghĩa là bằng chứng cần dùng để kết luận.

### 10.4. Giữ ca hồi quy sau khi sửa

Khi xác nhận `[1,1]` làm lộ lỗi đếm dấu bằng, giữ nó cùng lời giải thích. Sau sửa, chạy lại ca này và các ca có trùng ở nhiều nửa trộn.

Nếu chỉ nhớ “đổi <= là hết” mà không giữ ngữ nghĩa, lần sửa tiếp theo có thể đảo dấu trở lại. Nhật ký cần ghi lý do: phần tử bằng nhau không tạo nghịch thế nên phải được lấy khỏi bên trái mà không cộng cặp lớn hơn.

Không vá riêng một đầu vào. Thay đổi phải là một quy tắc thống nhất có lập luận, rồi mới dùng kiểm thử để tìm các sai sót còn lại.

## 11. Đối chiếu nhỏ và kiểm tra lớn bổ sung cho nhau

Ca nhỏ cho phép xét mọi ứng viên. Ca lớn kiểm tra những vấn đề mà miền nhỏ không thể hiện:

- Đáp án vượt kiểu số nhỏ.
- Thời gian ở n tối đa.
- Độ sâu đệ quy và bộ nhớ đạt đỉnh.
- Chi phí input/output.
- Cấu trúc giữ quá nhiều bản sao hoặc trạng thái tạm.

Với nghịch thế, dãy giảm nghiêm ngặt dài 200000 có đáp án `19 999 900 000`, biết được bằng công thức. Không cần chạy bản O(n²) để kiểm tra giá trị ấy.

Dãy toàn bằng nhau ở n lớn có đáp án 0. Dãy tăng nghiêm ngặt cũng có đáp án 0 nhưng tạo một dạng quan hệ khác; không nên dùng chỉ một dạng để kết luận hiệu năng ở mọi đầu vào.

Bản nhanh đếm bằng trộn có thời gian O(n log n), vùng đệm O(n) và độ sâu gọi O(log n) cho cách chia cân bằng. Kiểm tra cài đặt thật có tạo bản sao hoặc cấu trúc ngoài dự kiến không.

Khi báo cáo, phân biệt ba việc:

```text
Đã đối chiếu dữ liệu nhỏ
Đã kiểm tra giá trị hoặc tài nguyên trên dữ liệu lớn
Đã nhận verdict thực tế từ hệ thống chấm.
```

Bài học này cung cấp mã và quy trình hướng dẫn, chưa tuyên bố đã thực hiện các lần chạy, phép đo hay nộp bài ấy.

## 12. Bài tập tự đối chiếu

1. Vì sao hai vòng lặp xét i < j với điều kiện `a[i] > a[j]` đáng tin hơn một lời giải chậm không có chứng minh phạm vi?
2. Nếu cả hai chương trình dùng `>=`, ca nhỏ nào giúp xác nhận hiểu sai chung?
3. Một bản nhanh sắp xếp mảng tại chỗ trước khi bản chậm nhận dữ liệu. Vì sao kết quả so sánh không còn đúng thiết kế?
4. Dùng cùng seed trong hai bộ sinh khác ngôn ngữ có bảo đảm cùng đầu vào không?
5. Vì sao bản chậm bị dừng vì quá thời gian không nên được diễn giải thành đáp án 0?
6. Một bài cho phép in một đường đi tối ưu bất kỳ. Có nên so sánh nguyên văn với đường bản chậm tìm được không?
7. Vì sao nên có lời giải thích bằng tay cho ít nhất một vài ca trước khi chạy hàng nghìn ca sinh?
8. Không có sai lệch trên 2.092 ca có chứng minh bản nhanh đúng với mọi n tới 200000 không?

### Gợi ý đối chiếu

1. Có thể chỉ ra mỗi ứng viên được xét đúng một lần và chỉ cặp thỏa định nghĩa được cộng, nên biết cơ sở đầy đủ và không trùng.
2. `[1,1]` phải có 0 nghịch thế; hai giá trị bằng nhau không thỏa quan hệ lớn hơn.
3. Hai lời giải không nhận cùng dãy theo thứ tự gốc. Bản chậm có thể đếm trên mảng đã bị biến đổi, còn dữ liệu lỗi gốc cũng có thể bị mất.
4. Không. Cách sinh, thuật toán và thứ tự gọi có thể khác; nên lưu chính đầu vào rồi cho cả hai đọc cùng dữ liệu.
5. Nó chưa cung cấp kết quả thành công. Phải phân loại trạng thái chạy trước khi phân tích và so sánh đáp án.
6. Không. Cần xác minh tính hợp lệ và giá trị tối ưu, cùng quy tắc hòa nếu có.
7. Để xác nhận chính mô hình, bản đối chứng và bộ so sánh, tránh hai chương trình cùng chứa một lỗi không được nhận ra.
8. Không. Đó là bằng chứng trên miền đã kiểm tra, chưa thay thế chứng minh và kiểm tra giới hạn lớn.

Hãy xây lời giải chậm như một công cụ có hợp đồng và lập luận riêng. Khi cùng dữ liệu được đưa tới hai phương pháp khác nhau, kết quả chạy được phân loại đúng và ca lệch được lưu đầy đủ, kiểm thử đối chiếu sẽ giúp bạn tìm những lỗi cụ thể mà vẫn giữ rõ giới hạn của bằng chứng.