# Lựa chọn sorting, hashing hoặc tìm kiếm theo cấu trúc dữ liệu

Một bài có thao tác “tìm” chưa đủ để quyết định dùng tìm kiếm nhị phân hay bảng băm. Bạn cần biết đang tìm theo **quan hệ bằng nhau, thứ tự, khoảng giá trị hay vị trí**, dữ liệu có thay đổi không và phần tử trùng phải được giữ như thế nào.

Sắp xếp tạo thứ tự để tìm ranh giới và xử lý theo nhóm. Bảng băm tập trung vào tra khóa bằng nhau. Cấu trúc có thứ tự duy trì các thao tác theo khóa trong lúc thêm xóa. Mỗi hướng có chi phí tiền xử lý, cập nhật, bộ nhớ và mức bảo đảm khác nhau.

Bài học hướng dẫn chọn từ hợp đồng của bài, thay vì từ tên một container quen thuộc. Ví dụ đếm cặp có tổng S sẽ cho thấy cùng một yêu cầu có thể được giải bằng sắp xếp, bảng băm hoặc ánh xạ có thứ tự, đồng thời chỉ ra vì sao một tập khóa đơn thuần không đủ cho bài đếm.

## 1. Viết yêu cầu tìm kiếm thành thao tác cụ thể

### 1.1. Các câu hỏi dẫn tới những cấu trúc khác nhau

| Câu hỏi cần hỗ trợ | Thông tin chủ yếu |
|---|---|
| x có xuất hiện không? | Quan hệ bằng nhau |
| x xuất hiện bao nhiêu lần? | Khóa bằng nhau và tần suất |
| Phần tử nhỏ nhất không nhỏ hơn x là gì? | Thứ tự và hàng xóm theo giá trị |
| Có bao nhiêu phần tử trong [A,B]? | Ranh giới theo giá trị và số lượng |
| Phần tử thứ k là gì? | Thứ hạng có hoặc không tính phần tử trùng |
| Giá trị ở vị trí i là gì? | Chỉ số trong thứ tự dữ liệu |
| Sau thêm/xóa, các câu hỏi trên trả lời thế nào? | Trạng thái động và chi phí cập nhật |

Một bảng băm giúp tra đúng khóa không tự cung cấp phần tử gần x nhất. Một set có lower_bound không tự cung cấp số lượng phần tử đứng trước iterator ấy trong thời gian logarit.

Từ “tìm kiếm” bao trùm nhiều hợp đồng. Hãy xác định đầy đủ đầu ra trước khi so sánh thời gian.

### 1.2. Tĩnh, xử lý theo lô và trực tuyến

- **Dữ liệu tĩnh:** tập giá trị không đổi trong lúc trả lời truy vấn.
- **Biết trước toàn bộ dữ liệu hoặc thao tác:** có thể tiền xử lý, sắp xếp truy vấn hoặc nén tọa độ nếu vẫn giữ đúng ngữ nghĩa thứ tự.
- **Trực tuyến:** phải xử lý với thông tin hiện có theo yêu cầu; không giả sử biết các giá trị tương lai.

Một vector đã sắp rất phù hợp cho nhiều truy vấn tĩnh. Nếu thêm vào giữa sau mỗi truy vấn, phải tính việc dịch phần tử. Một cách nén tọa độ dựa trên mọi giá trị tương lai cũng không tự áp dụng cho luồng không biết trước.

Biết trước truy vấn không có nghĩa được thực hiện các cập nhật sai thứ tự. Nếu xử lý offline, cần một thuật toán chứng minh cách đổi thứ tự vẫn trả đúng kết quả ban đầu.

### 1.3. Giữ thông tin nào khi có giá trị trùng?

Dãy `[2,2,5]` có ba lần xuất hiện nhưng hai giá trị phân biệt. Nếu bài hỏi số cặp vị trí, cả hai số 2 phải được tính. Nếu bài chỉ hỏi tồn tại giá trị 2, giữ một khóa có thể đã đủ.

Cần phân biệt:

```text
Tập khóa phân biệt.
Ánh xạ khóa → tần suất hoặc dữ liệu đi kèm.
Danh sách mọi lần xuất hiện.
```

Không khử trùng trước khi xác định mục tiêu. Một phép unique hoặc đưa vào set có thể xóa chính số lượng mà bài cần.

## 2. So sánh các hướng trên mô hình số nguyên đơn giản

Giả sử có n lần xuất hiện, d khóa phân biệt và các phép so sánh khóa số có chi phí hằng:

| Hướng lưu trữ | Chuẩn bị hoặc xây | Tra một khóa | Ranh giới theo giá trị | Thêm/xóa giữa quá trình |
|---|---|---|---|---|
| Vector chưa sắp | O(n) để đọc | O(n) bằng duyệt | Thường cần duyệt | Thêm cuối khấu hao hằng; vị trí khác cần xét |
| Vector đã sắp | O(n log n) | O(log n) | O(log n) trên iterator truy cập ngẫu nhiên | Có thể O(n) do dịch phần tử |
| Bảng tần suất miền nhỏ | O(M+n) nếu khởi tạo toàn miền M | O(1) theo chỉ số | Cần thêm tổng tiền tố hoặc cấu trúc phù hợp | Đổi một tần suất O(1), nhưng truy vấn khác cần xem lại |
| Bảng băm theo khóa | Xây trung bình gần O(n) với giả thiết phù hợp | Trung bình hằng; xấu nhất có thể tuyến tính | Không tự có thứ tự | Trung bình hằng theo khóa, với điều kiện phân tích tương ứng |
| Cây có thứ tự theo khóa | O(n log(d+1)) nếu chèn lần lượt | O(log(d+1)) | Hỗ trợ tìm ranh giới theo khóa | O(log(d+1)) theo thao tác phù hợp |

Bảng nêu hướng phân tích, không phải thời gian thực tế theo giây. Với chuỗi hoặc bản ghi lớn, băm, so sánh và sao chép nội dung cần được tính thêm.

Không bỏ chi phí đọc, xuất hoặc tiền xử lý khi so tổng chương trình. Một phương án có truy vấn nhanh nhưng chỉ có một truy vấn có thể không đáng xây cấu trúc phức tạp.

## 3. Sắp xếp rồi tìm kiếm: dùng lại thứ tự đã tạo

### 3.1. Khi dữ liệu tĩnh và cần quan hệ thứ tự

Sắp xếp một lần tạo điều kiện để:

- Tìm lower bound và upper bound.
- Đếm số lần xuất hiện bằng hiệu hai ranh giới.
- Đếm trong một khoảng giá trị.
- Gộp các giá trị bằng nhau.
- Dùng hai con trỏ khi đã có tính chất loại miền phù hợp.

Nếu có q truy vấn độc lập theo giá trị, thời gian thường có dạng:

```text
O(n log n + q log n),
```

với điều chỉnh ở miền nhỏ khi cần. Phải cộng bước sắp xếp; không chỉ ghi mỗi truy vấn logarit rồi bỏ thời gian chuẩn bị.

### 3.2. Sắp xếp phải giữ ý nghĩa bài toán

Một yêu cầu đếm số giá trị bằng x không phụ thuộc thứ tự đầu vào. Một bài tìm đoạn liên tiếp lại phụ thuộc quan hệ kề nhau; sắp xếp dãy gốc có thể đổi bài.

Nếu cần trả vị trí ban đầu, lưu bản ghi gồm giá trị và chỉ số gốc. Chỉ số tìm được trong vector đã sắp không tự là chỉ số của đầu vào.

Nếu cần một bản sao đã sắp đồng thời giữ dữ liệu gốc, tính cả hai vùng trong bộ nhớ. Sắp xếp không miễn phí về dữ liệu tồn tại cùng lúc.

### 3.3. Tìm vị trí chèn không làm chèn thành logarit

Lower bound tìm vị trí trên vector trong O(log n), nhưng insert vào giữa có thể dịch O(n) phần tử. Lặp nhiều lần có thể tạo thời gian bậc hai.

Python bisect cũng phân biệt bước tìm chỗ với việc chèn vào list: phần tìm logarit không xóa chi phí chèn tuyến tính. [Nguồn: Python — bisect](https://docs.python.org/3/library/bisect.html).

Nếu mọi giá trị có thể thu trước, đọc rồi sắp một lần thường đáng cân nhắc hơn giữ vector có thứ tự bằng chèn giữa liên tục. Nếu bắt buộc cập nhật và trả lời xen kẽ, cần cấu trúc phù hợp thao tác động hoặc cách xử lý khác có chứng minh.

## 4. Hashing: tra khóa bằng nhau và các giả thiết tài nguyên

### 4.1. Khóa đầy đủ, hash và quan hệ bằng nhau

Một hàm băm ánh xạ khóa tới một giá trị dùng tổ chức vùng lưu. Hai khóa khác nhau có thể có cùng hash. Một bảng băm đúng vẫn dùng quan hệ bằng nhau của khóa để phân biệt chúng.

Do đó, hash va chạm không tự khiến hai khóa khác nhau bị gộp thành một khóa trong container được dùng đúng. Nhưng nếu bạn chỉ giữ một số hash như danh tính tuyệt đối của dữ liệu, đã có khả năng mất thông tin do va chạm.

Với khóa tùy chỉnh, các khóa được xem bằng nhau phải có hash phù hợp cùng quan hệ đó. Không dùng một hàm băm theo một tập trường nhưng một phép bằng nhau theo ngữ nghĩa khác mà chưa bảo đảm hợp đồng.

### 4.2. Trung bình hằng không phải xấu nhất hằng

`std::unordered_map` lưu các cặp khóa-giá trị với khóa phân biệt, có thao tác tìm/chèn/xóa trung bình hằng và không duy trì thứ tự khóa. Dữ liệu được tổ chức theo bucket dựa trên hash và quan hệ bằng nhau. [Nguồn: cppreference — unordered_map](https://en.cppreference.com/w/cpp/container/unordered_map.html).

Trong trường hợp phân bố khóa bất lợi, một thao tác có thể tốn theo số phần tử. Vì vậy, một thuật toán n thao tác băm thường được mô tả trung bình hoặc kỳ vọng O(n) dưới giả thiết phù hợp, nhưng có thể có cận xấu nhất O(n²).

Không viết “hash chắc chắn O(1)” chỉ vì ví dụ chạy nhanh. Cần biết yêu cầu bài cần mức bảo đảm nào và dữ liệu, môi trường có thể ảnh hưởng thế nào tới cách lưu.

### 4.3. reserve giúp quản lý dung lượng, không chứng minh phân bố hash

Khi biết trước cỡ số khóa, chuẩn bị dung lượng có thể giảm các lần đổi tổ chức bảng. Nó có đánh đổi bộ nhớ và không loại bỏ mọi trường hợp khóa tập trung vào một vùng.

Không gọi reserve với một miền giá trị khổng lồ trong khi chỉ có ít khóa cần lưu. Số bucket, số mục và chi phí mỗi mục đều cần tính, không chỉ số byte của một giá trị.

Các thao tác làm rehash có thể làm iterator mất hiệu lực theo quy tắc container. Nếu giữ iterator qua một lần chèn, phải xác nhận cách dùng phù hợp; không dựa vào việc con trỏ hoặc iterator tình cờ còn dùng được ở một lần chạy.

### 4.4. operator[] có thể chèn khi chỉ muốn đọc

```cpp
std::unordered_map<long long, long long> frequency;
auto count = frequency[value];
```

Nếu value chưa có, phép truy cập có thể tạo khóa mới với giá trị số khởi tạo bằng 0. Điều này phù hợp cho cập nhật như `++frequency[value]`, nhưng một truy vấn chỉ đọc có thể vô tình làm bảng tăng.

Khi không muốn chèn:

```cpp
auto it = frequency.find(value);
long long count = (it == frequency.end() ? 0 : it->second);
```

Đây là quyết định về trạng thái và bộ nhớ, không chỉ một khác biệt cú pháp.

## 5. Cấu trúc có thứ tự và miền chỉ số nhỏ

### 5.1. map, set và các thao tác theo thứ tự

`std::map` duy trì các khóa theo comparator và hỗ trợ tìm, chèn, xóa theo khóa trong thời gian logarit. Quan hệ thứ tự cũng quyết định những khóa nào được coi tương đương trong container. [Nguồn: cppreference — map](https://en.cppreference.com/w/cpp/container/map.html).

Nếu chỉ cần tồn tại, set có thể đủ. Nếu mỗi khóa có tần suất hoặc một tổng, map thể hiện dữ liệu đi kèm. Nếu phải giữ các bản sao như phần tử riêng, cần multiset hoặc tần suất theo mô hình phù hợp.

Duy trì thứ tự hữu ích khi cần predecessor, successor hoặc lấy phần tử đầu theo khóa sau cập nhật. Đây là những thao tác bảng băm không tự cung cấp bằng một lần find.

### 5.2. Lower bound không tự cung cấp thứ hạng

Một set hoặc map có lower_bound theo khóa, nhưng không có sẵn phép trừ hai iterator để lấy số mục đứng giữa như vector. Dùng distance có thể cần duyệt nhiều phần tử.

Nếu bài hỏi số phần tử nhỏ hơn x trong một tập động, cây theo khóa thông thường chưa đủ để tự khẳng định O(log n) cho câu trả lời. Có thể cần cây lưu tổng, Fenwick sau nén tọa độ hoặc một thiết kế khác theo ràng buộc.

Nếu cần đếm mọi lần xuất hiện, đếm số khóa giữa hai iterator còn sai cả ngữ nghĩa khi có tần suất khác 1. Cần tính đúng đại lượng, rồi mới phân tích thời gian.

### 5.3. Mảng tần suất và nén tọa độ

Nếu khóa thuộc 0..M với M nhỏ, mảng có thể hỗ trợ tần suất trực tiếp, tránh chi phí quản lý theo nút hoặc bucket. Nhưng khởi tạo M+1 ô và giữ vùng ấy vẫn có giá.

Nếu miền rộng nhưng biết trước tập khóa cần lưu, nén tọa độ có thể đưa khóa về d chỉ số. Nó giữ thứ tự và bằng nhau, không giữ tổng hay khoảng cách của giá trị gốc.

Sau nén, có thể kết hợp mảng, tiền tố tĩnh hoặc cấu trúc cập nhật tổng theo hạng. Cần giữ ánh xạ ngược nếu đầu ra hỏi giá trị gốc và biết cách xử lý ngưỡng truy vấn không xuất hiện trong danh sách.

Không tạo một bảng theo toàn miền `10¹²` rồi kỳ vọng tốc độ truy cập O(1) sẽ bù được dung lượng không khả thi.

## 6. Ví dụ chính: đếm cặp vị trí có tổng S

### 6.1. Đề bài đầy đủ

Cho n số nguyên và một số đích S. Đếm số cặp chỉ số `(i,j)` thỏa:

```text
1 ≤ i < j ≤ n
và
a[i]+a[j] = S.
```

Dữ kiện minh họa:

```text
1 ≤ n ≤ 200 000
−10⁹ ≤ a[i] ≤ 10⁹
−2×10⁹ ≤ S ≤ 2×10⁹
Có đúng một bộ dữ liệu.
```

Đầu vào gồm n, S rồi n phần tử. Đầu ra chỉ là số cặp. Phần tử trùng tại các vị trí khác nhau được tính riêng; không được ghép một vị trí với chính nó.

Ca tự kiểm tra:

```text
Input
7 4
1 3 1 3 2 2 0

Output
5
```

Hai vị trí có giá trị 1 ghép với hai vị trí có giá trị 3 tạo bốn cặp. Hai vị trí có giá trị 2 tạo thêm một cặp. Giá trị 0 không có phần tử 4 để ghép.

### 6.2. Cận số học

S−a[i] có thể nằm trong khoảng ±`3×10⁹`, nên không tự dùng int 32 bit cho phần bù dù từng a[i] vừa kiểu đó.

Số cặp tối đa là:

```text
n(n−1)/2 = 19 999 900 000 khi n=200000.
```

Dùng long long cho giá trị, phần bù và đáp án trên môi trường thi có miền 64 bit có dấu thông dụng. Độ phức tạp tốt nhưng biến đếm không đủ vẫn trả sai.

## 7. Hướng sắp xếp và tìm khối phần bù

### 7.1. Đếm chỉ trong phần sau vị trí hiện tại

Sắp một bản dãy thành b. Với mỗi vị trí i:

1. Tính cần tìm `S−b[i]`.
2. Trong phần `[i+1,n)`, dùng lower và upper bound tìm khối bằng phần bù.
3. Cộng độ dài khối ấy.

Giới hạn tìm từ i+1 bảo đảm không dùng lại chính vị trí i và mỗi cặp chỉ được đếm theo một hướng.

Sắp xếp đổi vị trí nhưng giữ mọi lần xuất hiện. Có thể xem mỗi phần tử mang một danh tính vị trí gốc chưa cần in: mỗi cặp hai danh tính vẫn tương ứng với đúng một cặp thứ tự trong dãy đã sắp. Vì bài chỉ hỏi tổng và số lượng, số cặp hợp lệ không đổi.

Nếu bài hỏi cặp chỉ số gốc cụ thể theo một quy tắc hòa, cần lưu chỉ số và thiết kế thêm; mã chỉ đếm không đáp ứng tự động yêu cầu ấy.

### 7.2. Tính đúng

Với mỗi i, khối phần bù chứa đúng các vị trí j>i có `b[i]+b[j]=S`. Chúng đều tạo cặp hợp lệ.

Mỗi cặp hợp lệ của dãy đã sắp có duy nhất một cách viết `(i,j)` với `i<j`. Khi vòng ngoài ở chỉ số nhỏ hơn, cặp được tính đúng một lần; ở lượt sau, phần tìm chỉ nằm phía sau nên không tính ngược lại.

Phần tử bằng nhau vẫn có các vị trí riêng trong khối. Với `[2,2,2]`, S=4, các lượt cộng lần lượt 2, 1, 0 để được ba cặp.

### 7.3. Tài nguyên

Sắp xếp O(n log n), n lần tìm khối O(n log n), tổng O(n log n). Có thể khai thác thêm thứ tự bằng hai con trỏ và đếm nhóm trong O(n) sau sắp xếp, nhưng đó là một cách đếm cần chứng minh riêng.

Nếu hàm nhận dãy theo giá trị để sắp bản sao, bộ nhớ phải tính bản gốc và bản sao cùng tồn tại. Trong bài cho phép bỏ dãy gốc, có thể sắp trực tiếp để giảm một vùng lưu.

## 8. Hướng bảng băm: đếm theo tiền tố đã đọc

### 8.1. Tần suất trước vị trí hiện tại

Duyệt từ trái sang phải. Trước khi xử lý a[j], frequency[x] là số vị trí i<j có giá trị x.

```text
answer tăng thêm frequency[S−a[j]].
Sau đó tăng frequency[a[j]].
```

Tra trước rồi thêm là thứ tự quan trọng. Với một phần tử duy nhất 2 và S=4, bảng ban đầu rỗng nên không tạo cặp. Nếu tăng tần suất 2 trước, chương trình có thể ghép vị trí đang xét với chính nó.

Tần suất là cần thiết. Chỉ giữ một set tồn tại không cho biết có hai hay mười vị trí trước đó có cùng phần bù.

### 8.2. Tính đúng

Tại vị trí j, mỗi vị trí trước đó có giá trị S−a[j] tạo đúng một cặp với j. Tần suất cho đúng số vị trí ấy. Không vị trí nào khác tạo tổng S.

Mỗi cặp i<j được tính khi xử lý đúng j, không được tính ở thời điểm khác. Sau khi thêm a[j], bất biến tần suất đúng cho vị trí kế tiếp.

Lập luận không yêu cầu các số dương hoặc dãy có thứ tự. Nó cần các phép trừ, cộng tần suất và đếm được biểu diễn chính xác, cùng khóa bảng mô tả đúng giá trị.

### 8.3. Tài nguyên và phương án map

Có n lần tra và n lần cập nhật. Với chi phí trung bình hằng của bảng băm theo giả thiết phù hợp, tổng trung bình là O(n), bộ nhớ theo số khóa d cộng vùng bucket. Cận xấu nhất có thể là O(n²).

Nếu thay bằng map có thứ tự và vẫn giữ cùng bất biến, tổng là O(n log(d+1)) theo số khóa, có bảo đảm logarit cho các thao tác theo khóa phù hợp. Tính đúng của cách đếm không đổi; mức bảo đảm và hệ số thời gian, bộ nhớ thay đổi.

Không cần thứ tự của bảng trong thuật toán này. Chọn map có thể đến từ yêu cầu bảo đảm hoặc môi trường, không phải vì phép đếm đòi khóa tăng dần.

## 9. Cài đặt C++17 hai phương pháp với cùng hợp đồng

```cpp
#include <algorithm>
#include <iostream>
#include <unordered_map>
#include <vector>
using namespace std;

long long countBySorting(vector<long long> values, long long target) {
    sort(values.begin(), values.end());
    long long answer = 0;
    const int n = static_cast<int>(values.size());

    for (int index = 0; index < n; ++index) {
        long long needed = target - values[index];
        auto range = equal_range(values.begin() + index + 1,
                                 values.end(), needed);
        answer += range.second - range.first;
    }
    return answer;
}

long long countByHashing(const vector<long long>& values,
                         long long target) {
    unordered_map<long long, long long> frequency;
    frequency.reserve(values.size());
    long long answer = 0;

    for (long long value : values) {
        long long needed = target - value;
        auto it = frequency.find(needed);
        if (it != frequency.end()) {
            answer += it->second;
        }
        ++frequency[value];
    }
    return answer;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    long long target;
    cin >> n >> target;
    vector<long long> values(n);
    for (long long& value : values) {
        cin >> value;
    }

    // Bản này chọn phương pháp sắp xếp để tạo đúng một đáp án.
    cout << countBySorting(values, target) << '\n';
    return 0;
}
```

`equal_range` trả cặp ranh giới đầu và sau khối bằng khóa trên phạm vi đã sắp. Phạm vi sau index có thể rỗng ở vị trí cuối; hiệu hai ranh giới khi ấy bằng 0, không cần giải tham chiếu chúng.

Muốn chạy bản băm, thay đúng lời gọi cuối bằng countByHashing rồi giữ nguyên input/output. Không in cả hai số trong một tệp nộp chỉ yêu cầu một đáp án.

Bản sắp xếp sao chép vector có chủ đích để không sửa values của bên gọi, thuận tiện cho đối chiếu. Bản băm chỉ đọc values. Nếu đưa cả hai vào công cụ kiểm tra, chúng nhận cùng dữ liệu gốc; vẫn cần một đối chứng trực tiếp để tránh hai bên cùng sai mô hình.

Reserve chuẩn bị theo số phần tử tối đa đã có, không khẳng định bảng băm có xấu nhất hằng. Tìm phần bù bằng find tránh tạo khóa không tồn tại chỉ vì một lần tra.

Các mã trong bài là hướng dẫn, chưa có tuyên bố đã chạy, đo hiệu năng hoặc nhận verdict của hệ thống chấm.

## 10. Chọn giữa các phương án theo yêu cầu thật

### 10.1. Một bảng ra quyết định có căn cứ

| Bối cảnh | Hướng đáng cân nhắc | Điều vẫn phải kiểm tra |
|---|---|---|
| Dữ liệu tĩnh, cần đếm bằng hoặc trong khoảng | Vector đã sắp và tìm ranh giới | Có được đổi thứ tự không, cần giữ trùng hay chỉ số gốc không |
| Duyệt luồng, chỉ tra khóa bằng nhau | Bảng băm hoặc map tần suất | Bảo đảm trung bình/xấu nhất, bộ nhớ, phần bù có tràn không |
| Thêm/xóa và cần hàng xóm theo giá trị | Cấu trúc có thứ tự | Chi phí thao tác thật, phần tử trùng và xóa một hay tất cả |
| Khóa có miền nguyên nhỏ | Mảng tần suất | Chi phí khởi tạo toàn miền và tổng byte |
| Khóa lớn nhưng biết trước miền cần dùng | Nén tọa độ rồi cấu trúc theo hạng | Có giữ quan hệ bài cần không, giá trị mới có làm đổi hạng không |
| Nhiều truy vấn thứ hạng trên tập động | Cấu trúc lưu số lượng hoặc tổng theo hạng | Set/map thông thường chưa tự cung cấp thứ hạng nhanh |

Bảng không thay thế chứng minh thuật toán. Nó giúp loại một cấu trúc không có thao tác cần thiết hoặc có chi phí không phù hợp trước khi đầu tư mã.

### 10.2. Tính tổng chi phí theo số truy vấn

Nếu chỉ có một câu hỏi trên dãy, một lần duyệt O(n) có thể đơn giản hơn sắp xếp O(n log n). Nếu có q lớn, tiền xử lý có thể được dùng lại nhiều lần.

Nếu mỗi trong q lượt phải sắp lại toàn bộ dãy, tổng không còn là O(n log n+q log n). Nếu mỗi lần băm một chuỗi dài L, số lần tra hằng theo số mục chưa kể chi phí L.

Giữ mọi tham số quan trọng trong công thức. Không chọn theo một thao tác riêng rồi quên nó được lặp bao nhiêu lần và có chuẩn bị gì trước đó.

### 10.3. Bộ nhớ và hằng số có thể quyết định khi lớp tăng phù hợp

Vector số nguyên liên tục có cách dự toán vùng phần tử trực tiếp. Cây và bảng băm thường có chi phí tổ chức ngoài khóa, giá trị; số byte cụ thể phụ thuộc cài đặt và môi trường.

Một phương án trung bình tuyến tính có thể dùng bộ nhớ nhiều hơn một vector sắp xếp. Một phương án có thứ tự logarit có thể cung cấp thêm thao tác mà bảng băm cần tự bổ sung bằng công việc khác.

Khi các hướng đều đủ về quy mô, chọn cách đơn giản để chứng minh và cài đặt, rồi đo nếu còn sát giới hạn hoặc hệ số là điểm chưa xác nhận. Không tuyên bố một container luôn nhanh nhất từ một ca mẫu.

## 11. Kiểm thử để xác nhận lựa chọn giữ đúng thông tin

### 11.1. Ca độc lập cho bài đếm cặp

| Dãy | S | Đáp án | Điều được kiểm tra |
|---|---:|---:|---|
| `[2]` | 4 | 0 | Không dùng một vị trí hai lần |
| `[2,2]` | 4 | 1 | Hai vị trí bằng nhau là một cặp |
| `[2,2,2]` | 4 | 3 | Tần suất, không chỉ tồn tại |
| `[1,3,1,3,2,2,0]` | 4 | 5 | Nhiều nhóm phần bù và trùng |
| `[-1,5,0,4]` | 4 | 2 | Số âm và số 0 |
| `[1,2,3]` | 10 | 0 | Không có phần bù |
| `[-1000000000,1000000000]` | 0 | 1 | Giá trị biên và kiểu số |

Dãy 200000 phần tử đều bằng 2, S=4 có đáp án `19 999 900 000`. Ca lớn này có giá trị biết trước bằng công thức, kiểm tra kiểu đếm và quy mô cấu trúc mà không cần chạy vét cạn mọi cặp.

### 11.2. Dùng đối chứng trực tiếp ở n nhỏ

```python
def count_direct(values, target):
    answer = 0
    for left in range(len(values)):
        for right in range(left + 1, len(values)):
            if values[left] + values[right] == target:
                answer += 1
    return answer
```

Hai vòng lặp xét mỗi cặp chỉ số đúng một lần và chỉ cộng khi tổng bằng target. Thời gian O(n²), bộ nhớ phụ O(1), dùng cho ca nhỏ.

Nếu sắp xếp và băm lệch nhau, chưa tự biết bên nào sai. So cả hai với định nghĩa trên cùng dữ liệu nhỏ, lưu ca lệch đầu tiên và chỉ ra bước đếm thiếu hoặc thừa.

Hai bản cùng dùng một set làm mất tần suất có thể đồng ý và vẫn sai. Các ca tính tay có phần tử trùng cần xác nhận chính hợp đồng trước khi sinh nhiều ca.

### 11.3. Các quan hệ hỗ trợ kiểm tra

Trong bài đếm cặp không phụ thuộc thứ tự, hoán vị dãy giữ nguyên đáp án. Nếu đổi thứ tự làm kết quả thay đổi, có lỗi ở trạng thái hoặc cách đếm.

Cộng cùng một hằng c vào mọi phần tử và tăng S thêm 2c cũng giữ nguyên quan hệ tổng, miễn mọi dữ liệu mới vẫn nằm trong miền hợp lệ và phép tính biến đổi không tràn.

Các tính chất này chỉ là điều kiện cần. Một chương trình luôn trả 0 cũng có thể giữ nguyên kết quả qua nhiều hoán vị, nên vẫn cần ca có đáp án khác 0 và đối chứng độc lập.

## 12. Điều tra verdict theo thao tác đã chọn

Nếu Wrong Answer, kiểm tra đối tượng được giữ: phần tử trùng có bị gộp, chỉ số gốc có bị mất, khóa có đúng ngữ nghĩa, phép tra có dùng chính phần tử hiện tại không? Xem cả phần bù và biến đếm có đủ miền.

Nếu TLE, đếm thao tác ngoài bước tìm: chèn giữa vector, duyệt iterator để tính thứ hạng, băm chuỗi dài, sắp xếp lặp hoặc cấp phát nhiều. Trung bình hằng của một bảng băm không tự giải thích toàn bộ thời gian chương trình.

Nếu MLE, tính bản sao vector, số mục khóa mới do operator[], vùng bucket, nút cây và input/output đang giữ. Số giá trị phân biệt d có thể nhỏ hơn n, nhưng container cũng không chỉ chứa dữ liệu thuần của một khóa.

Nếu lỗi khi chạy sau thêm xóa, kiểm tra iterator hoặc tham chiếu có còn hợp lệ. Với bound, end là một ranh giới để so sánh, không phải phần tử để đọc.

Mỗi thay đổi cần có một lý do: giữ đủ số lượng, đổi cấu trúc để hỗ trợ đúng thao tác hoặc giảm nguồn chi phí đã xác nhận. Đổi container ngẫu nhiên rồi nộp lại không cho biết lỗi thuật toán đã được sửa hay chỉ biểu hiện đã thay đổi.

## 13. Bài tập tự đối chiếu

1. Một bài chỉ cần biết x tồn tại và một bài cần đếm số cặp có tổng S có thể dùng cùng một set khóa không? Thông tin nào có thể bị thiếu?
2. Vì sao vector đã sắp phù hợp cho nhiều truy vấn khoảng tĩnh nhưng có thể tốn khi chèn giữa liên tục?
3. Bảng băm có hash va chạm có nghĩa khóa khác nhau chắc chắn bị xem bằng nhau không?
4. Tại sao không nên mô tả tra bảng băm là xấu nhất O(1) không điều kiện?
5. Với cách đếm cặp bằng tần suất tiền tố, vì sao cần tra trước rồi mới thêm giá trị hiện tại?
6. Một map có lower_bound có tự trả số phần tử nhỏ hơn x trong O(log n) không?
7. Nếu đề yêu cầu xuất khóa tăng dần, dùng unordered_map cần thêm quyết định gì?
8. Tại sao S−a[i] cần xem cận riêng dù S và a[i] có vẻ vừa int trong nhiều ca nhỏ?
9. Khi chỉ có một truy vấn, việc tiền xử lý O(n log n) có luôn hợp lý hơn duyệt O(n) không?

### Gợi ý đối chiếu

1. Set có thể đủ cho tồn tại nhưng không giữ tần suất cần để đếm mọi cặp vị trí, nhất là phần tử trùng.
2. Tìm ranh giới dùng truy cập ngẫu nhiên logarit; chèn giữa phải dịch phần tử và có thể cấp phát lại, tạo chi phí tuyến tính mỗi lần.
3. Không nếu container giữ khóa đầy đủ và dùng quan hệ bằng nhau đúng. Chỉ lưu hash như danh tính tuyệt đối là một thiết kế khác có nguy cơ gộp sai.
4. Phân bố khóa có thể bất lợi và một thao tác có thể tuyến tính theo số mục; phải nêu trung bình hoặc giả thiết phù hợp.
5. Để bảng chỉ chứa vị trí trước đó, không ghép phần tử với chính nó. Dãy một phần tử 2 với S=4 phải có 0 cặp.
6. Không. Tìm iterator theo khóa khác với đếm số mục hoặc tần suất đứng trước nó; distance có thể tuyến tính và map không tự lưu tổng theo hạng.
7. Phải sắp các khóa ở cuối hoặc chọn cấu trúc có thứ tự, đồng thời tính thêm thời gian và bộ nhớ của bước ấy.
8. Hiệu có thể vượt miền của từng toán hạng; ở giới hạn ví dụ phần bù có thể tới ±3×10⁹.
9. Không. Cần so tổng chi phí và yêu cầu, một lần duyệt có thể đơn giản và rẻ hơn.

Chọn sorting, hashing hay một cấu trúc có thứ tự bằng thao tác và thông tin mà bài cần giữ. Sau đó nêu đúng mức bảo đảm, tính cả tiền xử lý và cập nhật, rồi kiểm tra phần tử trùng, thứ tự và miền số. Một lựa chọn có căn cứ sẽ làm lời giải vừa dễ chứng minh vừa dễ điều tra khi kết quả chấm không như dự kiến.