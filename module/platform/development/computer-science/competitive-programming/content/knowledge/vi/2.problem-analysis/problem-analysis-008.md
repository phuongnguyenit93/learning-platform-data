# Lập kế hoạch từ mô hình đến thuật toán, chứng minh và cài đặt

Sau khi hiểu đề, bạn vẫn chưa nên chuyển ngay sang gõ mã. Cần một kế hoạch nối được bốn việc: **mô hình mô tả đúng yêu cầu, thuật toán khai thác đúng tính chất, chứng minh bảo đảm không mất đáp án, và cài đặt giữ nguyên các điều kiện ấy**.

Kế hoạch không nhất thiết dài. Trong thi đấu, vài dòng có ý nghĩa thường đủ để phát hiện một hướng chưa chắc chắn, một trạng thái bị thiếu hoặc một phép tính có thể tràn số. Mục tiêu là giảm việc phải viết lại cả chương trình sau khi đã đầu tư nhiều thời gian vào một ý tưởng chưa được kiểm chứng.

Bài học này hướng dẫn xây dựng kế hoạch bằng một ví dụ đầy đủ: chia dãy số không âm thành các đoạn liên tiếp để tối thiểu hóa tổng lớn nhất. Qua ví dụ, bạn sẽ thực hành chọn thuật toán từ ràng buộc, chứng minh hàm kiểm tra, xác định bất biến tìm kiếm, thiết kế hàm và tạo các ca kiểm thử có mục đích.

## 1. Một kế hoạch giải cần chốt những gì?

| Thành phần | Câu hỏi cần được trả lời trước khi cài đặt |
|---|---|
| Mô hình | Đầu vào gồm gì, ứng viên là gì, điều kiện hợp lệ và mục tiêu là gì? |
| Ràng buộc | Có bao nhiêu dữ liệu, giá trị trung gian lớn đến đâu, tài nguyên nào đáng chú ý? |
| Thuật toán | Các bước chính là gì, dữ liệu được xử lý theo thứ tự nào? |
| Chứng minh | Bước nào có thể bỏ mất đáp án và vì sao bước đó an toàn? |
| Độ phức tạp | Mỗi phần chạy bao nhiêu lần, tổng thời gian và bộ nhớ là bao nhiêu? |
| Cài đặt | Mỗi biến biểu diễn gì, hàm nhận và trả gì, quy ước chỉ số và biên là gì? |
| Kiểm thử | Ca nào phân biệt cách hiểu, kiểm tra bước khó và chạm giới hạn kiểu số? |

Một bản kế hoạch như “dùng tham lam kết hợp nhị phân” còn quá thiếu. Nó chưa nói tham lam chọn gì, điều kiện nào đơn điệu, khoảng tìm kiếm có chứa đáp án hay cách cập nhật biên ra sao.

Ngược lại, không cần mô tả từng dấu chấm phẩy. Hãy tập trung vào những quyết định mà nếu sai sẽ làm thay đổi tính đúng đắn hoặc độ phức tạp.

## 2. Bước đầu: chốt mô hình trước khi chọn kỹ thuật

### 2.1. Đề bài xuyên suốt

Cho dãy `n` số nguyên không âm `a₁, a₂, …, aₙ` và số nguyên `m`. Cần chia toàn bộ dãy, giữ nguyên thứ tự, thành **không quá m đoạn liên tiếp không rỗng**.

Mỗi phần tử thuộc đúng một đoạn. Chi phí của một đoạn là tổng các phần tử trong đoạn ấy. Chi phí của cách chia là tổng đoạn lớn nhất trong các đoạn được tạo.

Hãy in chi phí nhỏ nhất có thể đạt được.

Giới hạn:

- `1 ≤ n ≤ 200 000`.
- `1 ≤ m ≤ n`.
- `0 ≤ aᵢ ≤ 10⁹`.
- Có đúng một bộ dữ liệu.
- Đầu vào gồm `n m`, tiếp theo là `n` giá trị của dãy.
- Đầu ra chỉ gồm giá trị chi phí nhỏ nhất, không cần in vị trí cắt.

Ví dụ:

```text
Input
5 2
7 2 5 10 8

Output
18
```

Chia thành `[7,2,5]` và `[10,8]` tạo các tổng 14 và 18, nên chi phí của cách chia là 18.

### 2.2. Viết lại đối tượng và mục tiêu

Một cách chia có `k` đoạn, với `1 ≤ k ≤ m`, được mô tả bởi các mốc:

```text
0 = p0 < p1 < p2 < ... < pk = n
```

Đoạn thứ `j` chứa các vị trí từ `p(j-1)+1` đến `pj`. Dấu `<` bảo đảm mỗi đoạn không rỗng; mốc đầu và cuối bảo đảm mọi phần tử được dùng đúng một lần.

Nếu tổng đoạn thứ `j` là `sum(j)`, bài toán yêu cầu:

```text
Tối thiểu hóa max(sum(1), sum(2), ..., sum(k))
trên mọi cách chia với 1 ≤ k ≤ m.
```

Phải giữ riêng các ý sau:

- Chia theo thứ tự gốc, không sắp xếp lại.
- Không bỏ phần tử.
- Không chia một phần tử ra cho nhiều đoạn.
- Đoạn phải liên tiếp và không rỗng.
- Được dùng ít hơn `m` đoạn.
- Chỉ in giá trị tối ưu.

### 2.3. Kiểm tra các hướng hiểu nhầm bằng ca nhỏ

**Chia đều số phần tử chưa chắc tốt.** Với `[9,1,1,1]`, `m = 2`, chia thành hai đoạn cùng độ dài tạo tổng 10 và 2. Chia `[9]` và `[1,1,1]` có chi phí 9, tốt hơn.

**Sắp xếp lại làm đổi bài toán.** Với `[8,1,1,8]`, `m = 2`, có cách chia `[8,1]`, `[1,8]` đạt 9. Dãy đã sắp xếp `[1,1,8,8]` chỉ có thể đạt chi phí nhỏ nhất là 10 khi dùng không quá hai đoạn.

**Trung bình là một cận, không nhất thiết là đáp án.** Mẫu có tổng 32 và được dùng hai đoạn. Tuy nhiên, ngưỡng 16 chưa đủ: không thể cắt dãy thành hai đoạn cùng có tổng không quá 16.

Những ca này giúp loại các phương án dựa trên trực giác chưa đủ căn cứ trước khi viết mã dài.

## 3. Dùng ràng buộc để tìm quy mô thuật toán

### 3.1. Có lời giải trực tiếp nào làm mốc?

Giữa `n` phần tử có `n-1` vị trí có thể đặt dấu cắt. Nếu liệt kê mọi tập vị trí cắt, có `2^(n-1)` khả năng trước khi lọc giới hạn số đoạn.

Cách này diễn tả bài toán rõ và dùng được để đối chứng khi `n` rất nhỏ. Nó không phù hợp với `n = 200 000`.

Một quy hoạch động xét mọi vị trí cắt cho nhiều trạng thái cũng cần phân tích số trạng thái và số chuyển. Không nên chọn chỉ vì nhận ra bài có “chia đoạn”; một công thức đúng nhưng quá nhiều phép chuyển vẫn không đáp ứng giới hạn.

### 3.2. Tìm một câu hỏi dễ hơn bài tối ưu

Thay vì tìm ngay giá trị nhỏ nhất, giả sử đã có một ngưỡng `C` và hỏi:

> Có thể chia dãy thành không quá `m` đoạn sao cho tổng của mọi đoạn đều không vượt `C` hay không?

Gọi câu trả lời là `feasible(C)`. Nếu kiểm tra được câu hỏi này nhanh và nó có tính đơn điệu, có thể tìm ngưỡng nhỏ nhất cho câu trả lời đúng.

Đây là một thay đổi mô hình có mục đích: biến bài tối ưu thành nhiều câu hỏi quyết định. Bản kế hoạch phải nêu được cách kiểm tra và cơ sở đơn điệu, không chỉ ghi tên tìm kiếm nhị phân.

## 4. Thiết kế hàm kiểm tra ngưỡng

### 4.1. Ý tưởng tham lam cho một C cố định

Duyệt từ trái sang phải. Giữ tổng đoạn hiện tại và thêm phần tử tiếp theo nếu tổng mới vẫn không vượt `C`. Nếu thêm vào sẽ vượt ngưỡng, kết thúc đoạn hiện tại và mở đoạn mới bằng phần tử đó.

Nếu có phần tử lớn hơn `C`, trả lời không thể ngay, vì phần tử ấy phải thuộc một đoạn và mọi giá trị khác đều không âm.

Hàm kiểm tra thực hiện:

```text
Bắt đầu với một đoạn, tổng bằng 0.
Với từng phần tử x:
    nếu x > C: trả về false
    nếu currentSum + x <= C:
        thêm x vào đoạn hiện tại
    ngược lại:
        mở đoạn mới chứa x
    nếu số đoạn đã vượt m: trả về false
Trả về true.
```

Khởi tạo một đoạn là hợp lý vì `n ≥ 1`. Với dãy toàn số 0 và `C = 0`, toàn dãy thuộc một đoạn không rỗng; không cần mở thêm đoạn.

### 4.2. Thử hàm trên mẫu

Với dãy `[7,2,5,10,8]`:

| Ngưỡng | Các đoạn mà tham lam tạo | Số đoạn | Không quá 2 đoạn? |
|---:|---|---:|---|
| 17 | `[7,2,5]`, `[10]`, `[8]` | 3 | Không |
| 18 | `[7,2,5]`, `[10,8]` | 2 | Có |
| 21 | `[7,2,5]`, `[10,8]` | 2 | Có |
| 32 | `[7,2,5,10,8]` | 1 | Có |

Bảng giúp hiểu thao tác, nhưng chưa chứng minh “tham lam cần ba đoạn” đồng nghĩa với “không có cách khác chỉ cần hai đoạn”. Đây là điểm cần giải quyết trước khi dùng hàm làm nền cho tìm kiếm.

## 5. Chứng minh phần có thể làm mất đáp án

### 5.1. Hàm tham lam tạo cách chia hợp lệ

Mỗi phần tử được đưa vào đúng một đoạn theo thứ tự gốc. Nếu một phần tử không vượt `C`, nó luôn có thể bắt đầu một đoạn mới. Mỗi lần thêm vào đoạn hiện tại đều kiểm tra tổng không vượt `C`.

Các đoạn không rỗng: một đoạn mới chỉ mở khi có một phần tử thật để đặt vào. Vì vậy, khi hàm kết thúc, cách chia được tạo là hợp lệ cho ngưỡng `C`.

Phần này chỉ chứng minh hợp lệ, chưa chứng minh dùng ít đoạn nhất.

### 5.2. Tham lam dùng số đoạn ít nhất

So sánh tham lam với một cách chia hợp lệ bất kỳ dưới cùng ngưỡng `C`. Gọi `g_t` là vị trí cuối đã được tham lam phủ sau `t` đoạn, còn `p_t` là vị trí cuối của cách chia kia sau `t` đoạn. Khi một cách đã phủ hết dãy, coi các mốc tiếp theo của nó vẫn là `n` để thuận tiện so sánh.

Ta chứng minh tham lam luôn phủ xa ít nhất bằng cách kia sau cùng số đoạn:

```text
g_t ≥ p_t
```

- Với đoạn đầu, tham lam lấy tiền tố dài nhất còn có tổng không vượt `C`. Vì đoạn đầu của cách kia cũng hợp lệ, tham lam không thể dừng sớm hơn nó.
- Giả sử `g_(t-1) ≥ p_(t-1)`.
- Nếu tham lam đã phủ đến hoặc qua `p_t`, khẳng định cần chứng minh đã đúng.
- Nếu chưa, các phần tử từ `g_(t-1)+1` đến `p_t` là một đoạn nằm trong đoạn thứ `t` của cách kia. Do các phần tử không âm, tổng của phần còn lại này không lớn hơn tổng cả đoạn, nên vẫn không vượt `C`.
- Vì tham lam mở rộng đoạn tiếp theo xa nhất có thể, nó phải phủ được ít nhất tới `p_t`.

Suy ra nếu một cách chia khác phủ hết dãy bằng `k` đoạn, tham lam cũng đã phủ hết sau không quá `k` đoạn. Tham lam vì vậy dùng số đoạn nhỏ nhất cho ngưỡng `C`.

Điều kiện **không âm** xuất hiện trực tiếp trong bước so sánh tổng đoạn con với tổng đoạn lớn. Không được bỏ điều kiện này khỏi mô hình rồi giữ nguyên chứng minh.

### 5.3. Kết luận về hàm kiểm tra

- Nếu tham lam dùng không quá `m` đoạn, chính cách chia đó là một bằng chứng ngưỡng khả thi.
- Nếu tham lam cần nhiều hơn `m` đoạn, mọi cách chia hợp lệ cũng cần nhiều hơn `m` đoạn, nên ngưỡng không khả thi.

Như vậy `feasible(C)` trả lời đúng câu hỏi quyết định, cả khi kết quả là true và khi kết quả là false.

Việc dừng sớm khi đã mở quá `m` đoạn cũng an toàn. Các đoạn đã mở không bị gộp lại về sau trong quy trình này; xử lý thêm phần tử không thể làm số đoạn đã cần giảm xuống.

## 6. Từ tính đơn điệu đến tìm kiếm nhị phân

### 6.1. Chứng minh đơn điệu

Nếu có cách chia mà mỗi tổng đoạn không vượt `C`, thì cùng cách chia đó vẫn hợp lệ với mọi ngưỡng `C' ≥ C`.

Do đó dãy câu trả lời theo ngưỡng tăng dần có dạng:

```text
false false ... false true true ... true
                       ↑
              ngưỡng nhỏ nhất cần tìm
```

Lập luận này không phụ thuộc vào cách cài hàm tham lam. Nó đến từ định nghĩa ngưỡng khả thi. Hàm tham lam đã được chứng minh là cách kiểm tra đúng định nghĩa ấy.

### 6.2. Chọn khoảng tìm kiếm có căn cứ

Đặt:

```text
low  = giá trị phần tử lớn nhất
high = tổng toàn dãy
```

Mọi cách chia đều chứa phần tử lớn nhất trong một đoạn, nên không thể có chi phí nhỏ hơn `low`. Đây là một cận dưới, không nhất thiết là ngưỡng không khả thi.

Ngưỡng `high` luôn khả thi: đặt toàn bộ dãy trong một đoạn. Điều này hợp lệ vì đề cho phép không quá `m` đoạn và `m ≥ 1`.

Suy ra đáp án nằm trong đoạn nguyên đóng `[low, high]`. Nếu mọi phần tử bằng 0, hai cận đều bằng 0 và đáp án đã được xác định.

### 6.3. Bất biến và cập nhật biên

Bất biến của vòng tìm kiếm là:

> Đáp án nhỏ nhất vẫn nằm trong `[low, high]`, và `high` là một ngưỡng khả thi.

Tại mỗi lượt:

```text
mid = low + (high - low) / 2
```

- Nếu `feasible(mid)` đúng, đáp án không lớn hơn `mid`, nên đặt `high = mid`.
- Nếu `feasible(mid)` sai, mọi ngưỡng không lớn hơn `mid` cũng sai, nên đặt `low = mid + 1`.

Khi `low < high`, khoảng luôn ngắn đi. Khi `low == high`, bất biến bảo đảm giá trị duy nhất còn lại là đáp án.

Không trộn quy tắc của đoạn đóng này với một biến thể khác dùng một cận sai và một cận đúng ở khoảng nửa mở. Mỗi kiểu tìm kiếm cần bất biến và điều kiện dừng riêng.

### 6.4. Truy vết trên ví dụ

Với tổng 32, phần tử lớn nhất 10:

| `low` | `high` | `mid` | Khả thi? | Khoảng sau cập nhật |
|---:|---:|---:|---|---|
| 10 | 32 | 21 | Có | `[10,21]` |
| 10 | 21 | 15 | Không | `[16,21]` |
| 16 | 21 | 18 | Có | `[16,18]` |
| 16 | 18 | 17 | Không | `[18,18]` |

Kết quả là 18. Bảng này đồng thời kiểm tra cách chia đôi, dấu so sánh và việc tăng biên dưới, giúp phát hiện vòng lặp không tiến lên.

## 7. Chốt thời gian, bộ nhớ và kiểu số

### 7.1. Độ phức tạp tổng

Một lần kiểm tra ngưỡng duyệt nhiều nhất `n` phần tử, nên cần `O(n)` thời gian và `O(1)` bộ nhớ phụ.

Gọi `L` và `U` là hai cận ban đầu, `W = U-L+1` là số giá trị nguyên trong khoảng. Tìm kiếm cần nhiều nhất cỡ `log₂ W` lần kiểm tra, và không cần kiểm tra lần nào nếu `W = 1`.

Tính cả đọc dữ liệu và tính cận, tổng thời gian là:

```text
O(n × (1 + log W))
```

Dãy đầu vào được lưu để duyệt lại trong mỗi lần kiểm tra, nên tổng bộ nhớ là `O(n)`. Không cần lưu các cách chia trong hàm vì đầu ra chỉ yêu cầu giá trị tối ưu.

Với tổng không vượt `2 × 10¹⁴`, số lần chia đôi không quá khoảng 48. Tại `n = 200 000`, quy mô này tương ứng không quá khoảng 9,6 triệu lượt xét phần tử trong các lần kiểm tra đầy đủ. Đây là ước lượng số lượt xử lý, không phải cam kết thời gian chạy theo giây; vẫn cần đối chiếu giới hạn và môi trường thực tế.

### 7.2. Kiểu số từ ràng buộc

Tổng lớn nhất có thể là:

```text
200 000 × 10⁹ = 2 × 10¹⁴
```

Vì vậy, trong C++ trên môi trường thi thông dụng:

| Dữ liệu | Kiểu phù hợp trong cài đặt này |
|---|---|
| `n`, `m`, số đoạn | `int` |
| Giá trị phần tử | `long long` để thống nhất phép cộng |
| Tổng đoạn, tổng dãy | `long long` |
| `low`, `high`, `mid`, đáp án | `long long` |

Phép cộng trong hàm kiểm tra không vượt tổng của các phần tử đã đọc, nên nằm trong cận tổng đã phân tích. Công thức tính `mid` dùng hiệu hai cận giúp tránh thói quen cộng hai cận khi miền bài khác có thể lớn hơn.

Không chỉ đổi kiểu biến đáp án rồi để tổng trung gian ở `int`. Tràn số có thể làm sai cả cận tìm kiếm lẫn kết quả của hàm kiểm tra.

## 8. Viết bản kế hoạch cài đặt ngắn gọn

Sau khi đã có lập luận, có thể chốt kế hoạch như sau:

```text
Mô hình:
    Chia toàn dãy theo thứ tự thành 1..m đoạn không rỗng.
    Tối thiểu hóa tổng đoạn lớn nhất; chỉ in giá trị.

Hàm feasible(C):
    Không thay đổi dãy.
    Dồn phần tử vào đoạn hiện tại khi tổng mới <= C.
    Nếu cần mở quá m đoạn hoặc có phần tử > C, trả false.
    Tham lam dùng ít đoạn nhất nhờ các giá trị không âm.

Tìm kiếm:
    low = max(a), high = sum(a).
    Đáp án nằm trong đoạn đóng, high luôn khả thi.
    mid khả thi -> high = mid; ngược lại low = mid + 1.

Cài đặt:
    n,m dùng int; giá trị, tổng và biên dùng long long.
    groups = 1, currentSum = 0 cho mỗi lần kiểm tra.
    Khi mở đoạn mới: groups tăng 1, currentSum = x.
    Chỉ in low khi vòng tìm kiếm kết thúc.

Kiểm thử:
    Một phần tử; toàn 0; m=1; m=n; mẫu; đáp án vượt int.
    Kiểm tra ngưỡng ngay dưới và đúng bằng đáp án.
```

Bản này đủ cụ thể để mã nguồn chủ yếu là chuyển từng quyết định đã chốt sang câu lệnh. Nếu vẫn còn câu “chắc tham lam đúng” hoặc “nhị phân kiểu thường dùng”, đó là phần cần làm rõ trước khi cài.

## 9. Cài đặt C++17 hoàn chỉnh

```cpp
#include <algorithm>
#include <iostream>
#include <vector>
using namespace std;

bool feasible(const vector<long long>& a, int m,
              long long capacity) {
    int groups = 1;
    long long currentSum = 0;

    for (long long x : a) {
        if (x > capacity) {
            return false;
        }

        if (currentSum + x <= capacity) {
            currentSum += x;
        } else {
            ++groups;
            currentSum = x;
            if (groups > m) {
                return false;
            }
        }
    }
    return true;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m;
    if (!(cin >> n >> m)) {
        return 0;
    }

    vector<long long> a(n);
    long long low = 0;
    long long high = 0;

    for (long long& x : a) {
        cin >> x;
        low = max(low, x);
        high += x;
    }

    while (low < high) {
        long long mid = low + (high - low) / 2;
        if (feasible(a, m, mid)) {
            high = mid;
        } else {
            low = mid + 1;
        }
    }

    cout << low << '\n';
    return 0;
}
```

Các chi tiết cần đối chiếu với kế hoạch:

- Dãy truyền bằng tham chiếu hằng, không sao chép cả dãy ở mỗi lượt kiểm tra.
- Các biến của hàm kiểm tra được khởi tạo lại mỗi lần gọi.
- Khi mở đoạn mới, `currentSum` nhận `x`, không nhận 0 rồi quên phần tử vừa xét.
- Dấu `<=` cho phép tổng đúng bằng ngưỡng.
- `low = mid + 1` loại ngưỡng đã biết là không khả thi và bảo đảm vòng lặp tiến lên.
- Không lưu hoặc in vị trí cắt vì hợp đồng đầu ra không yêu cầu.

## 10. Kiểm thử theo từng phần của lập luận

### 10.1. Ca của bài toán hoàn chỉnh

Các dòng dưới đây là các bộ dữ liệu độc lập:

| Dãy | `m` | Đáp án | Mục đích |
|---|---:|---:|---|
| `[7]` | 1 | 7 | Một phần tử; cận dưới bằng cận trên |
| `[0,0,0]` | 2 | 0 | Ngưỡng 0 và không cần đủ m đoạn |
| `[1,2,3]` | 1 | 6 | Toàn dãy phải ở một đoạn |
| `[1,2,3]` | 3 | 3 | Có thể tách từng phần tử |
| `[7,2,5,10,8]` | 2 | 18 | Nhiều lượt kiểm tra và nhiều đoạn |
| `[9,1,1,1]` | 2 | 9 | Không chia đều số phần tử |
| `[8,1,1,8]` | 2 | 9 | Không được sắp xếp lại |
| `[0,5,0]` | 2 | 5 | Số 0 không buộc mở đoạn |
| `[1000000000,1000000000,1000000000,1000000000,1000000000]` | 2 | 3000000000 | Đáp án và tổng vượt số nguyên 32 bit |

Với dãy năm giá trị `10⁹`, hai đoạn phải có ít nhất một đoạn chứa ba phần tử, nên chi phí ít nhất `3 × 10⁹`. Cắt thành ba phần tử và hai phần tử đạt cận đó.

### 10.2. Kiểm tra hàm quyết định riêng

Trên mẫu, nên kiểm tra:

```text
feasible(9)  = false
feasible(17) = false
feasible(18) = true
feasible(32) = true
```

Nếu hàm sai, sửa hàm trước khi xem vòng tìm kiếm. Nếu các kết quả kiểm tra đúng nhưng kết quả cuối sai, truy vết cận và bất biến của vòng tìm kiếm.

Có thể kiểm tra thêm tính đơn điệu trên một miền ngưỡng nhỏ: sau khi hàm đã trả true, không được trở lại false khi ngưỡng tăng. Vi phạm tính chất này chứng tỏ cài đặt có lỗi; không vi phạm vẫn chưa thay thế được chứng minh đúng.

### 10.3. Dùng vét cạn nhỏ làm đối chứng

Với `n ≤ 12`, có thể duyệt mọi tập dấu cắt trong `n-1` vị trí:

1. Tính số đoạn từ tập dấu cắt.
2. Bỏ cách chia nếu số đoạn vượt `m`.
3. Tính tổng từng đoạn và lấy tổng lớn nhất.
4. Lấy giá trị nhỏ nhất trên các cách chia còn lại.
5. So sánh với chương trình tìm kiếm nhị phân trên cùng đầu vào.

Có tối đa `2¹¹ = 2 048` tập dấu cắt khi `n = 12`. Mỗi tập có thể được kiểm tra bằng một lần duyệt dãy. Cách đối chứng chậm nhưng bám trực tiếp vào mô hình, độc lập với bước tham lam.

Nếu hai kết quả lệch, lưu đầu vào, đáp án đối chứng và kết quả thực tế. Thu nhỏ ca để làm rõ lỗi rồi kiểm tra lại cả hàm quyết định lẫn cập nhật biên.

## 11. Điều chỉnh kế hoạch khi phát hiện vấn đề

### 11.1. Nếu chưa chứng minh được một bước

Hãy viết rõ điều chưa biết, chẳng hạn: “Tham lam dùng ít đoạn nhất hay chỉ tạo một cách hợp lệ?”. Sau đó tìm phản ví dụ nhỏ hoặc thử lập luận đổi chỗ, quy nạp hay bất biến phù hợp.

Nếu có phản ví dụ, bỏ hoặc sửa bước đó. Không đầu tư thêm vào tối ưu I/O cho một thuật toán đã sai về mặt ý tưởng.

Nếu chưa có phản ví dụ nhưng cũng chưa có lập luận, đây vẫn là điểm chưa chốt. Có thể chuyển sang một thuật toán khác mà bạn chứng minh được và đối chiếu lại độ phức tạp, thay vì coi việc thử nhiều ca là bằng chứng hoàn chỉnh.

### 11.2. Nếu đúng nhưng quá chậm hoặc tốn bộ nhớ

Tách chi phí theo hàm và số lần gọi. Trong ví dụ, cần nhận ra một lần kiểm tra phải là `O(n)`, rồi nhân với số ngưỡng được xét.

Nếu hàm kiểm tra vô tình sao chép dãy hoặc khởi tạo một bảng lớn ở mỗi bước trong vòng duyệt, cài đặt có thể khác đáng kể với kế hoạch tài nguyên. Sửa chỗ làm tăng chi phí dựa trên đo lường hoặc phân tích cụ thể.

Không mặc định mọi Time Limit Exceeded đều cần một thuật toán hoàn toàn mới. Vòng lặp không tiến lên, gọi thừa hoặc thao tác tốn hơn dự kiến cũng có thể gây vượt giới hạn.

### 11.3. Nếu đề thay đổi một điều kiện

Một kế hoạch có căn cứ cho biết phần nào phải xem lại:

- Cho phép số âm: phải xem lại cận dưới, hàm tham lam và chứng minh đoạn con có tổng không lớn hơn đoạn lớn.
- Cho phép sắp xếp lại: mô hình ứng viên đã thay đổi; không tự dùng chứng minh cho thứ tự cố định.
- Yêu cầu in vị trí cắt: phải bổ sung dựng phương án và kiểm tra đầu ra, dù giá trị tối ưu có thể vẫn tìm bằng phương pháp hiện tại.
- Đổi thành đúng `m` đoạn: cần xem lại số đoạn. Riêng với các số không âm và `m ≤ n`, có thể tách thêm các đoạn không rỗng mà không tăng tổng lớn nhất, nhưng điều này phải được giải thích trước khi tận dụng.

Không sao chép nguyên lời giải của bài quen thuộc chỉ vì tên kỹ thuật trùng nhau. Mỗi giả thiết được dùng trong chứng minh là một điểm cần đối chiếu với đề mới.

## 12. Bài tập tự đối chiếu

1. Vì sao cận trên bằng tổng dãy luôn khả thi trong đề minh họa?
2. Nếu `low` là phần tử lớn nhất, có bắt buộc `feasible(low)` phải false không?
3. Với `[4,4,4]`, `m = 2`, hãy tìm đáp án và kiểm tra hai ngưỡng 7, 8.
4. Lỗi nào xảy ra nếu khi mở đoạn mới chỉ đặt `currentSum = 0`?
5. Vì sao chứng minh tính đơn điệu chưa đủ để kết luận toàn bộ chương trình đúng?
6. Nếu kết quả tìm kiếm sai, việc tách hàm `feasible` giúp thu hẹp lỗi như thế nào?

### Gợi ý đối chiếu

1. Một đoạn chứa toàn bộ dãy có tổng đúng bằng cận trên; một đoạn được phép vì `m ≥ 1`.
2. Không. Cận dưới chỉ cần không lớn hơn đáp án. Ví dụ `m = n`, ngưỡng đó luôn khả thi bằng cách tách từng phần tử; khi toàn số 0, hai cận còn bằng nhau.
3. Ngưỡng 7 cần ba đoạn riêng, không khả thi. Ngưỡng 8 chia `[4,4]` và `[4]`, khả thi. Đáp án là 8.
4. Phần tử khiến mở đoạn mới bị bỏ khỏi tổng. Các quyết định sau đó có thể gộp quá nhiều phần tử và báo khả thi sai.
5. Vẫn cần một hàm kiểm tra đúng định nghĩa, cận chứa đáp án, cập nhật giữ bất biến, điều kiện dừng đúng và cài đặt không sai kiểu số hoặc trạng thái.
6. Có thể kiểm tra các ngưỡng biết trước kết quả. Nếu hàm sai, tập trung vào tham lam và trạng thái; nếu hàm đúng trên ca gây lỗi, xem lại cận, cập nhật và kiểu số của tìm kiếm.

Một bản kế hoạch có giá trị khi mỗi quyết định quan trọng đều có lý do và một cách kiểm tra tương ứng. Khi mô hình, chứng minh và ý nghĩa biến đã khớp nhau, việc cài đặt và phân tích verdict trở nên cụ thể hơn: bạn biết mình đang xác nhận điều gì và cần sửa lớp nào khi kết quả không đúng.