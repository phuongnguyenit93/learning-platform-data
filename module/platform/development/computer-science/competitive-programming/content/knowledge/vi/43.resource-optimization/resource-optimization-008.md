# Phân tích input xấu nhất cho thuật toán và cấu trúc dữ liệu

Trong lập trình thi đấu, lời giải phải đúng và chạy được với **mọi input hợp lệ**, không chỉ bộ mẫu hay dữ liệu ngẫu nhiên. Phân tích input xấu nhất là tìm cách sắp xếp dữ kiện khiến chương trình thực hiện nhiều công việc nhất, giữ nhiều bộ nhớ nhất, hoặc chạm tới một giới hạn dễ bị bỏ sót.

Bài học thuộc chương **Tối ưu tài nguyên**: đi từ ràng buộc của đề đến cận thời gian, bộ nhớ, rồi biến các cận đó thành ca kiểm thử có chủ đích. Mục tiêu không phải đoán dữ liệu bí mật của hệ thống chấm, mà là chứng minh lời giải chịu được toàn bộ miền dữ liệu mà đề cho phép.

## 1. Input lớn nhất chưa chắc là input xấu nhất

Với tập input hợp lệ có kích thước n, gọi chi phí của thuật toán A trên input I là C(A, I). Chi phí xấu nhất là:

```text
W_A(n) = max C(A, I)
         I hợp lệ, kích thước n
```

Chi phí có thể là số phép so sánh, số lần duyệt cạnh, số lần cấp phát hoặc lượng bộ nhớ đang tồn tại đồng thời. Trong một bài cụ thể thường cần xét nhiều tham số:

```text
W(n, m, q, S, ...) 
```

Trong đó n có thể là số đỉnh, m là số cạnh, q là số truy vấn và S là tổng độ dài các chuỗi.

Ba khái niệm cần tách biệt:

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Kích thước cực đại | Có bao nhiêu dữ kiện? | n bằng giới hạn lớn nhất |
| Cấu trúc gây tốn tài nguyên | Các dữ kiện được sắp xếp thế nào? | Dãy đã tăng với quicksort chọn phần tử cuối làm pivot |
| Ca dễ gây sai | Đường biên nào phá giả định của lời giải? | Số 0, phần tử trùng, đồ thị không liên thông |

Một ca có thể thuộc cả ba nhóm, nhưng không bắt buộc. Một đồ thị đường đi chỉ có n − 1 cạnh vẫn có thể làm DFS đệ quy đạt độ sâu n. Một ca rất nhỏ vẫn có thể làm chương trình sai vì truy cập ngoài mảng.

> Input xấu nhất luôn phải hợp lệ. Không dùng số âm để bác bỏ thuật toán nếu đề chỉ cho số không âm; không dùng n và m cực đại cùng lúc nếu đề cấm tổ hợp đó.

## 2. Đọc ràng buộc như một ngân sách

Trước khi chọn thuật toán, ghi rõ các đại lượng có thể làm tăng chi phí.

### 2.1. Ràng buộc cục bộ và ràng buộc tổng

Giả sử đề có:

```text
1 ≤ T ≤ 20
1 ≤ n_i ≤ 200000
Σ n_i ≤ 200000
```

Một lời giải O(n_i) cho mỗi test có tổng chi phí O(T + Σn_i), không phải mặc định là 20 × 200000 phần tử. Ngược lại, nếu chỉ có n_i ≤ 200000 mà không có ràng buộc tổng, phải tính khả năng mọi test đều lớn.

Ràng buộc tổng cũng không tự cứu một thuật toán bậc hai. Đặt N = Σn_i. Vì các n_i không âm:

```text
Σ n_i² ≤ (Σ n_i)² = N²
```

Nếu được phép dồn toàn bộ N phần tử vào một test thì một test lớn đạt cận N². Chạy nhiều test nhỏ và thấy nhanh không chứng minh được lời giải O(n²) sẽ qua.

### 2.2. Không thay các tham số bằng cùng một chữ n quá sớm

- Thuật toán O(nm) phải được đối chiếu với ràng buộc của cả n và m.
- Nếu đề có n × m ≤ 200000, duyệt mọi ô là tuyến tính theo số ô, dù n hoặc m riêng lẻ khá lớn.
- Với đồ thị vô hướng đơn, m ≤ n(n − 1)/2; nhưng đề có thể còn giới hạn m chặt hơn.
- Với chuỗi, số đối tượng và tổng số ký tự là hai ngân sách khác nhau. So sánh hai chuỗi dài không mặc nhiên là O(1).
- Với truy vấn, xét cả số truy vấn và số phần tử mà một truy vấn có thể buộc chương trình duyệt hoặc xuất.

### 2.3. Tách chi phí một test khỏi chi phí lặp lại

Một mảng phụ kích thước M được xóa bằng vòng lặp sau mỗi test tạo thêm O(TM), kể cả khi tổng n nhỏ. Tương tự, nếu trong mỗi truy vấn lại dựng mảng tiền tố O(n), tổng thời gian không còn là O(n + q).

Hãy viết tổng công việc trước khi rút gọn:

```text
Tổng = đọc dữ liệu
     + khởi tạo
     + tiền xử lý
     + Σ chi phí từng thao tác
     + xuất kết quả
     + dọn trạng thái cho test tiếp theo
```

## 3. Tìm nơi chương trình có thể lặp lại công việc

Cách xây input đối kháng hiệu quả là bắt đầu từ mã hoặc giả mã, không bắt đầu bằng việc sinh số ngẫu nhiên.

### 3.1. Vòng lặp lồng nhau và điều kiện dừng sớm

Xét đoạn mã đếm đoạn con có tổng không vượt K khi mọi a[i] ≥ 0:

```cpp
for (int l = 0; l < n; ++l) {
    long long sum = 0;
    for (int r = l; r < n; ++r) {
        sum += a[r];
        if (sum > K) break;
        ++answer;
    }
}
```

Nhận xét “vòng trong thường dừng sớm” chưa phải một cận thời gian. Để tìm input xấu nhất, hỏi: **có thể làm điều kiện `sum > K` không bao giờ đúng không?**

Có. Chọn toàn bộ a[i] = 0 và K = 0. Khi đó vòng trong đi đến cuối với mọi l:

```text
Số lượt vòng trong = n + (n − 1) + ... + 1
                    = n(n + 1)/2
```

Với n = 200000, con số là 20 000 100 000 lượt. Một input rất đơn điệu đã loại được lập luận dựa vào việc dừng sớm.

Quy tắc thực hành:

1. Tìm mọi `break`, `return`, nhánh bỏ qua hoặc điều kiện cắt tỉa.
2. Mô tả dữ liệu khiến nhánh đó không giúp giảm công việc.
3. Đếm số lượt còn lại bằng tổng cụ thể.
4. Kiểm tra dữ liệu vừa dựng có thỏa đề hay không.

### 3.2. Đừng kết luận O(n²) chỉ vì thấy hai vòng lặp

Xét hai con trỏ cùng chỉ tiến:

```cpp
int l = 0;
for (int r = 0; r < n; ++r) {
    while (need_shrink(l, r)) ++l;
}
```

Nếu có thể chứng minh `l` bắt đầu ở 0, không giảm và không vượt n, thì tổng số lần `++l` trong **toàn bộ** vòng ngoài không quá n. Hai vòng lặp lồng nhau vẫn có thể tốn O(n).

Điều kiện quan trọng là con trỏ không bị đặt lại sau mỗi r. Nếu mã có `int l = 0` nằm bên trong vòng ngoài, lập luận trên không còn áp dụng.

### 3.3. Cắt tỉa không có bảo đảm phải được phân tích riêng

Backtracking có thể chạy nhanh trên dữ liệu thường nhưng vẫn duyệt gần toàn bộ cây trạng thái khi mọi lựa chọn đều chưa bị loại. Khi dùng nhánh cận:

- Xác định số nhánh tối đa và độ sâu.
- Tìm dữ liệu khiến cận dưới yếu hoặc có quá nhiều trạng thái gần tương đương.
- Không suy ra cận đa thức chỉ từ việc bộ mẫu chạy nhanh.

Nếu lời giải dựa vào tính chất đặc biệt của input để giảm số trạng thái, tính chất đó phải xuất phát từ đề hoặc được chứng minh, không phải từ quan sát ngẫu nhiên.

## 4. Input xấu nhất phụ thuộc cấu trúc dữ liệu và cách cài đặt

Cùng một dãy thao tác có thể rẻ với cấu trúc này và rất đắt với cấu trúc khác.

| Cấu trúc hoặc cách cài đặt | Dữ liệu cần nghĩ đến | Điều cần phân biệt |
|---|---|---|
| Cây tìm kiếm nhị phân tự viết, không cân bằng | Chèn khóa phân biệt theo thứ tự tăng | Cây thành đường đi; một thao tác có thể O(n), cả chuỗi chèn O(n²) |
| Cây tìm kiếm cân bằng | Khóa tăng, giảm, xen kẽ; nhiều xóa và chèn | Thứ tự tăng không làm mất cận O(log n) của thao tác được bảo đảm |
| Bảng băm | Nhiều khóa phân biệt cùng rơi vào ít bucket | O(1) trung bình không phải O(1) xấu nhất |
| Ngăn xếp đơn điệu | Dãy giảm dài rồi một phần tử rất lớn | Một lần thêm có thể pop nhiều; tổng push/pop vẫn tuyến tính |
| Heap nhị phân | Chuỗi thao tác khiến phần tử phải dịch qua nhiều tầng | Phân tích theo chiều cao heap và tổng số thao tác |
| Mảng động | Tăng kích thước qua các mốc capacity | Một lần thêm có thể phải chuyển nhiều phần tử; nhiều lần thêm được phân tích khấu hao |

### 4.1. Bảng băm: khóa trùng không đồng nghĩa với nhiều va chạm

Nếu một map chỉ giữ một bản ghi cho mỗi khóa, chèn cùng một khóa nhiều lần thường cập nhật hoặc tìm lại bản ghi đó; số khóa lưu không tăng. Đây không phải cách chung để tạo một bucket có rất nhiều phần tử.

Muốn phân tích suy giảm vì va chạm, cần nghĩ đến **nhiều khóa khác nhau** có giá trị băm hoặc bucket gây đụng độ. Việc dựng được ca cụ thể còn phụ thuộc hàm băm, số bucket, quá trình rehash và thư viện đang dùng.

`reserve` có thể giảm số lần rehash khi biết trước số khóa, nhưng không chứng minh được cận O(1) cho trường hợp va chạm xấu. Khi cần bảo đảm chắc chắn, cân nhắc cây cân bằng hoặc nén tọa độ và dùng mảng, nếu các thao tác và bài toán cho phép.

### 4.2. Ngăn xếp đơn điệu: thao tác xấu nhất khác cả chuỗi xấu nhất

Giả sử mỗi giá trị x được xử lý như sau:

```cpp
while (!st.empty() && st.back() < x) st.pop_back();
st.push_back(x);
```

Dãy giảm nghiêm ngặt làm ngăn xếp tích lũy nhiều phần tử nhất. Thêm một giá trị lớn hơn tất cả phần tử đang có có thể làm một lượt xử lý pop gần n phần tử.

Tuy nhiên, mỗi phần tử chỉ được push một lần và chỉ có thể bị pop một lần. Với n giá trị:

```text
Tổng push = n
Tổng pop ≤ n
Tổng công việc của các vòng while = O(n)
```

Do đó O(n) là cận cho cả chuỗi, dù một lần xử lý có thể là O(n). Đây là **phân tích khấu hao**, không phải giả định input được chọn ngẫu nhiên.

Dấu so sánh cũng quan trọng: với `<`, dãy toàn bằng nhau không bị pop và có thể làm ngăn xếp chứa n phần tử; đổi thành `<=` làm hành vi này thay đổi. Hãy dựng ca theo đúng mã đang chạy.

### 4.3. Thuật toán ngẫu nhiên: nêu rõ kỳ vọng lấy theo cái gì

Quicksort tự viết, luôn chọn phần tử cuối làm pivot và phân hoạch thông thường, có thể chia thành hai phần kích thước 0 và n − 1 trên dãy tăng gồm các khóa phân biệt. Khi đó:

```text
T(n) = T(n − 1) + O(n) = O(n²)
Độ sâu đệ quy có thể là O(n)
```

Chọn pivot ngẫu nhiên giúp đạt thời gian kỳ vọng O(n log n) theo các lựa chọn ngẫu nhiên của thuật toán trên một input cố định. Điều đó không biến mọi lần chạy thành cận xấu nhất O(n log n).

Không gán đặc điểm của một bản quicksort tự viết cho mọi hàm sắp xếp thư viện. Khi phân tích mã thi đấu, dùng bảo đảm của cấu trúc hoặc thuật toán thực sự được chọn, đồng thời tính cả chi phí của hàm so sánh.

## 5. Xấu nhất về bộ nhớ có thể là một input khác

Thời gian và bộ nhớ phải được phân tích độc lập. Dữ liệu làm nhiều phép tính nhất không nhất thiết làm nhiều đối tượng cùng tồn tại nhất.

### 5.1. Đồ thị: đường đi và hình sao

Với n đỉnh và n − 1 cạnh:

- **Đường đi**, DFS đệ quy từ một đầu: có thể giữ n lời gọi đang hoạt động. Đây là ca cần nghĩ đến khi lo tràn call stack.
- **Hình sao**, BFS bắt đầu ở tâm: sau khi xử lý tâm, hàng đợi có thể chứa n − 1 đỉnh lá.

Cả hai vẫn có thời gian O(n + m) nếu dùng danh sách kề và đánh dấu đúng. Nhưng đỉnh bộ nhớ phụ trợ xuất hiện ở hai hình dạng khác nhau.

Đổi DFS sang ngăn xếp tự quản lý có thể tránh giới hạn call stack, nhưng không làm bộ nhớ biến mất: vẫn phải dự trù ngăn xếp trên heap và tránh đẩy một đỉnh lặp lại ngoài ý muốn.

### 5.2. Đếm byte đang sống đồng thời

Với giả định kiểu `int` chiếm 4 byte và số nguyên 64 bit chiếm 8 byte:

```text
vector số nguyên 64 bit, n = 200000:
200000 × 8 = 1600000 byte ≈ 1,53 MiB

ma trận int 5000 × 5000:
5000 × 5000 × 4 = 100000000 byte ≈ 95,37 MiB
```

Đây là kích thước phần dữ liệu, chưa tính đối tượng quản lý, capacity dư, bộ cấp phát hoặc vùng nhớ khác. Một MiB bằng 2²⁰ byte, không phải một triệu byte.

Kiểm tra thêm:

- Có giữ đồng thời mảng gốc, bản sao sắp xếp và bảng truy vết không?
- Hàm có nhận vector theo giá trị, tạo bản sao tại mỗi lời gọi không?
- Đồ thị vô hướng có lưu mỗi cạnh ở hai danh sách kề không?
- Có mảng phụ nằm trong từng khung đệ quy không?
- Các test có được giải phóng hoặc tái sử dụng vùng nhớ không?
- Container đã `clear()` có còn giữ capacity và khiến đỉnh bộ nhớ thực tế khác dự tính không?

Không cộng tất cả vùng nhớ từng được cấp phát trong suốt chương trình nếu chúng không tồn tại đồng thời. Ngược lại, cũng không bỏ qua một bản sao tạm chỉ vì nó tồn tại rất ngắn: hệ thống chấm có thể giới hạn theo bộ nhớ đỉnh.

## 6. Ví dụ hoàn chỉnh: từ input đối kháng đến lời giải tuyến tính

### 6.1. Đề bài

Cho T test. Mỗi test chứa n, K và n số nguyên a[0], ..., a[n − 1]. Hãy đếm các đoạn con liên tiếp **không rỗng** có tổng không vượt K.

Ràng buộc:

```text
1 ≤ T ≤ 20
1 ≤ n ≤ 200000
Σ n qua mọi test ≤ 200000
0 ≤ a[i] ≤ 10^9
0 ≤ K ≤ 10^18
```

Định dạng input:

```text
T
n K
a[0] a[1] ... a[n-1]
...
```

Mỗi test in một số nguyên là đáp án.

Lời giải duyệt mọi đầu trái rồi mở rộng đầu phải với `break` khi tổng vượt K có thể phải duyệt n(n + 1)/2 đoạn. Ca toàn số 0, K = 0 đã chứng minh nó không phù hợp khi n lớn.

### 6.2. Tính chất cho phép tái sử dụng công việc

Vì a[i] không âm:

- Thêm phần tử bên phải không làm tổng giảm.
- Bỏ phần tử bên trái không làm tổng tăng.

Duy trì cửa sổ [l, r]. Sau khi thêm a[r], nếu tổng vượt K thì tăng l và bỏ các phần tử bên trái cho tới khi tổng không vượt K.

Khi đó các đoạn kết thúc tại r và bắt đầu ở l, l + 1, ..., r đều hợp lệ. Bỏ thêm phần tử không âm không thể làm tổng tăng trở lại. Có r − l + 1 đoạn như vậy.

Vì sao không bỏ sót đầu trái nhỏ hơn l? Một đầu trái đã bị loại có tổng vượt K tại thời điểm bị loại. Khi r tăng, việc thêm số không âm không thể làm đoạn đó hợp lệ trở lại. Những đầu trái bị loại ngay trong bước hiện tại cũng có tổng vượt K trước mỗi lần bỏ. Do đó không cần quay l về đầu.

Nếu không còn đoạn không rỗng hợp lệ, l = r + 1, cửa sổ rỗng có tổng 0 và đóng góp r − l + 1 = 0. Điều kiện K ≥ 0 bảo đảm việc thu hẹp sẽ dừng.

### 6.3. Cài đặt C++17

```cpp
#include <iostream>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int T;
    cin >> T;
    while (T--) {
        int n;
        long long K;
        cin >> n >> K;

        vector<long long> a(n);
        for (long long &x : a) cin >> x;

        int l = 0;
        long long sum = 0;
        long long answer = 0;

        for (int r = 0; r < n; ++r) {
            sum += a[r];
            while (l <= r && sum > K) {
                sum -= a[l];
                ++l;
            }
            answer += r - l + 1;
        }

        cout << answer << '\n';
    }
    return 0;
}
```

### 6.4. Phân tích tài nguyên và kiểu số

- r tăng đúng n lần.
- l không giảm, tổng cộng tăng không quá n lần.
- Mỗi phần tử được cộng vào tổng một lần và trừ ra nhiều nhất một lần.
- Thời gian mỗi test O(n); toàn bộ input O(T + Σn).
- Mảng dữ liệu dùng O(n) bộ nhớ; phần trạng thái hai con trỏ dùng O(1).

Tổng các phần tử không vượt 200000 × 10⁹ = 2 × 10¹⁴. Số đoạn con tối đa là 20 000 100 000. Cả `sum`, `K` và `answer` đều cần kiểu đủ rộng; số nguyên có dấu 64 bit đáp ứng các cận này. `int` 32 bit không đủ cho đáp án lớn nhất.

Nếu tự tính công thức số đoạn bằng C++, phải nhân ở kiểu rộng:

```cpp
long long maximum_answer = 1LL * n * (n + 1) / 2;
```

Chỉ gán kết quả vào `long long` sau một phép nhân đã tràn trong `int` thì không sửa được lỗi.

### 6.5. Tự đối chiếu bằng input nhỏ

Input:

```text
4
3 0
0 0 0
4 3
2 0 3 1
3 0
1 1 1
1 1000000000
1000000000
```

Output:

```text
6
6
0
1
```

Ở test thứ hai, số đoạn hợp lệ kết thúc tại từng vị trí là 1, 2, 2, 1. Tổng bằng 6.

Hai họ input lớn có mục tiêu khác nhau:

| Họ input | Tác dụng | Kết quả biết trước |
|---|---|---|
| n = 200000, toàn số 0, K = 0 | Phá lời giải bậc hai có dừng sớm; kiểm tra đáp án lớn | 20 000 100 000 |
| n = 200000, toàn số 1, K = 0 | Khiến vòng `while` của hai con trỏ chạy tổng cộng n lần | 0 |

Điểm đáng chú ý: ca đầu làm lời giải cũ rất chậm nhưng vòng `while` của lời giải mới không chạy lần nào. Ca thứ hai làm vòng `while` chạy nhiều nhất theo tổng số lần tăng l, nhưng lời giải mới vẫn tuyến tính.

**Giới hạn áp dụng:** nếu đề cho số âm, lập luận hai con trỏ trên không còn đúng. Chẳng hạn a = [4, −3], K = 2: loại đầu trái 0 khi r = 0 sẽ bỏ lỡ đoạn [4, −3] có tổng 1 ở bước sau. Không mang lời giải sang miền dữ liệu mới chỉ vì các mẫu nhỏ vẫn đúng.

## 7. Xây bộ kiểm thử theo giả thuyết

Mỗi ca kiểm thử nên trả lời một câu hỏi cụ thể. Một bộ chỉ gồm các số ngẫu nhiên thường không kiểm tra tốt những mẫu có cấu trúc.

### 7.1. Ma trận mục tiêu

| Nhóm | Dạng dữ liệu | Lỗi hoặc chi phí muốn phát hiện |
|---|---|---|
| Biên nhỏ | n = 1; cửa sổ rỗng nếu thuật toán cho phép | Sai chỉ số, quên khởi tạo, nhầm đoạn không rỗng |
| Giá trị biên | 0, giá trị lớn nhất, nhiều phần tử cực đại | Tràn số, điều kiện so sánh sai |
| Thứ tự | Tăng, giảm, xen kẽ cao thấp, gần sắp xếp | Phân hoạch lệch, thao tác cây, nhiều thay đổi trạng thái |
| Trùng lặp | Toàn bằng nhau; hai giá trị lặp nhiều lần | Xử lý bằng nhau, kích thước tập, nén tọa độ |
| Hình dạng đồ thị | Đường đi, sao, nhiều thành phần, đồ thị dày trong giới hạn | Call stack, hàng đợi, duyệt lặp cạnh |
| Chuỗi thao tác | Chèn hết rồi xóa; cập nhật và truy vấn xen kẽ | Đỉnh bộ nhớ, chi phí xây lại, trạng thái cũ |
| Nhiều test | Test lớn trước rồi test nhỏ; nhiều test nhỏ | Không reset dữ liệu, chi phí khởi tạo theo miền giá trị |

Không phải bài nào cũng cần mọi nhóm. Chọn nhóm liên quan đến đúng lập luận và cấu trúc dữ liệu của lời giải.

### 7.2. Tách kiểm tra đúng khỏi kiểm tra chịu tải

**Kiểm tra đúng:** dùng n nhỏ để có thể liệt kê hoặc viết lời giải vét cạn làm bộ đối chiếu. Với bài đếm đoạn con, lời giải O(n²) vẫn rất hữu ích khi n nhỏ. So sánh đáp án giữa hai lời giải trên các ca biên và ca sinh ngẫu nhiên nhỏ.

**Kiểm tra chịu tải:** dùng kích thước gần giới hạn và cấu trúc đối kháng. Không cần chạy lời giải vét cạn trên n cực đại. Ưu tiên họ input có đáp án đóng hoặc tính chất dễ kiểm tra, như toàn số 0 trong ví dụ.

Nếu kiểm thử ngẫu nhiên, ghi lại seed và input đầu tiên gây sai. Nếu kiểm thử một cấu trúc đối kháng, ghi lại quy tắc sinh và lý do nó gây nhiều công việc.

### 7.3. Đếm sự kiện trước khi tin vào đồng hồ

Có thể thêm bộ đếm trong bản thử nghiệm cho:

- Số lượt vòng lặp trong.
- Số lần so sánh hoặc số cạnh thực sự được duyệt.
- Số push/pop và kích thước lớn nhất của hàng đợi hoặc ngăn xếp.
- Số trạng thái được tạo và độ sâu đệ quy lớn nhất.

Với hai con trỏ, kiểm tra `left_moves <= n` là bằng chứng trực tiếp cho lập luận, hữu ích hơn việc chỉ thấy chương trình chạy nhanh trên một máy.

Đo thời gian vẫn cần thiết để nhận biết hằng số lớn, chi phí cấp phát và I/O, nhưng phải so sánh trong điều kiện nhất quán. Bộ đếm, log và công cụ kiểm tra lỗi có thể làm thời gian thay đổi; không lấy thời gian của bản chèn nhiều log làm kết luận về bản nộp.

## 8. Đọc kết quả chấm để sửa đúng tầng

| Kết quả | Điều nên kiểm tra trước |
|---|---|
| TLE | Sai cận độ phức tạp; vòng lặp không tiến; công việc bị lặp; I/O hoặc cấp phát quá nhiều |
| MLE | Mảng lớn; lưu trạng thái không cần thiết; bản sao tạm; dữ liệu không được bỏ giữa các test |
| Runtime Error | Truy cập ngoài vùng nhớ; chia cho 0; đệ quy quá sâu; trạng thái rỗng bị truy cập |
| Wrong Answer | Bất biến sai; thiếu trường hợp biên; xử lý phần tử bằng nhau; tràn số |

Kết quả chấm là tín hiệu, không phải chẩn đoán duy nhất. Tràn số có thể gây sai đáp án hoặc hành vi không xác định; đệ quy sâu có thể làm chương trình lỗi trước khi chạm giới hạn thời gian.

Quy trình sửa nên là:

1. Xác định nhánh hoặc tài nguyên nghi ngờ.
2. Dựng input hợp lệ khiến hiện tượng xảy ra rõ nhất.
3. Đếm chi phí hoặc tìm một phản ví dụ nhỏ.
4. Sửa nguyên nhân và phân tích lại cận.
5. Chạy lại ca gây lỗi cùng các ca biên liên quan.

Nếu còn O(n²) với n = 200000, đổi `cin` sang bộ đọc nhanh không giải quyết được nguyên nhân. Nếu đã có cận phù hợp, lúc đó mới xét hằng số, cách lưu dữ liệu và cấp phát.

## 9. Bài tập tự phân tích

### Đề bài

1. Với hai test có tổng n bằng N, thuật toán tốn n₁² + n₂² lượt. Trong miền mỗi test không quá N và phải có ít nhất một phần tử, cách chia nào làm tổng này lớn nhất?
2. Với ngăn xếp dùng điều kiện `st.back() < x`, hãy cho một dãy 6 số làm ngăn xếp đạt kích thước 6. Sau đó chọn số thứ bảy khiến một lần xử lý pop cả 6 phần tử.
3. Một chương trình BFS đánh dấu đỉnh khi lấy ra khỏi hàng đợi thay vì khi đưa vào, và chưa loại các bản sao trong hàng đợi. Vì sao input có nhiều đường cùng dẫn tới một đỉnh là ca đáng kiểm tra?
4. Trong bài đếm đoạn con ở trên, chọn dữ liệu hợp lệ khiến đáp án lớn nhất. Chọn dữ liệu khác khiến mỗi bước đều phải tăng l. Hai dữ liệu đó kiểm tra hai điều gì khác nhau?

### Gợi ý tự đối chiếu

1. Chia N − 1 và 1 nếu N ≥ 2. Dồn nhiều phần tử vào một test làm tổng bình phương lớn hơn; giá trị là (N − 1)² + 1. Không được chọn test rỗng khi ràng buộc cấm.
2. Dãy 6, 5, 4, 3, 2, 1 giữ lại cả 6 phần tử; thêm 7 sẽ pop cả 6. Tổng số pop vẫn không vượt tổng số push.
3. Cùng một đỉnh có thể bị đưa vào nhiều lần trước lần xử lý đầu tiên. Bộ nhớ hàng đợi tăng; nếu vẫn mở rộng cả các bản sao đã xử lý, số lần duyệt cạnh còn có thể tăng mạnh. Đánh dấu khi đưa vào giúp mỗi đỉnh chỉ được xếp hàng một lần trong BFS thông thường.
4. Toàn số 0 với K = 0 cho đáp án cực đại n(n + 1)/2; toàn số 1 với K = 0 làm l tăng ở mọi bước. Ca thứ nhất kiểm tra số đoạn và tràn số, đồng thời phá lời giải vét cạn; ca thứ hai kiểm tra việc thu hẹp cửa sổ tới rỗng.

## 10. Checklist trước khi nộp

- [ ] Đã xét đúng miền input, kể cả ràng buộc tổng và các tổ hợp tham số hợp lệ.
- [ ] Mỗi điều kiện dừng sớm đều có một ca khiến nó ít giúp ích nhất.
- [ ] Đã phân biệt cận cho một thao tác, cả chuỗi thao tác và kỳ vọng ngẫu nhiên.
- [ ] Đã tính cả so sánh dữ liệu dài, sao chép, khởi tạo và dọn giữa các test.
- [ ] Đã tìm riêng ca gây đỉnh bộ nhớ và độ sâu đệ quy.
- [ ] Kiểu số chứa được tổng trung gian và đáp án cực đại.
- [ ] Ca biên nhỏ có đáp án biết trước; ca lớn có mục tiêu chịu tải rõ ràng.
- [ ] Tối ưu được hỗ trợ bởi một cận mới, không chỉ bởi một lần chạy nhanh.

**Kết luận:** hãy thiết kế input như người muốn làm thuật toán tốn công nhất, rồi chứng minh rằng ngay cả input đó cũng nằm trong ngân sách. Một lời giải đáng tin không cần input “đẹp” để chạy đúng và đủ nhanh.

