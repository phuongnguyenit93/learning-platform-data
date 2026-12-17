# Nhận diện thuật toán giả đa thức và phụ thuộc miền giá trị

Một thuật toán có thời gian `O(nB)` có vẻ là đa thức vì biểu thức chỉ gồm tích của hai biến. Tuy nhiên, nếu `B` là **giá trị của một số được ghi trong đầu vào**, độ lớn của `B` có thể cao hơn rất nhiều so với số ký tự hoặc số bit dùng để ghi nó.

Đây là điểm cốt lõi để nhận diện thuật toán giả đa thức: chi phí có thể đa thức theo giá trị số nhưng không đa thức theo độ dài mã hóa nhị phân của đầu vào. Trong lập trình thi đấu, sự khác biệt này giúp giải thích vì sao cùng một bài có `n = 200`, quy hoạch động theo tổng có thể phù hợp khi tổng nhỏ nhưng không thể dùng nguyên trạng khi tổng đạt hàng tỷ.

Bài học tập trung vào việc nhận diện đúng tham số, ước lượng thời gian và bộ nhớ, rồi chọn thuật toán theo ràng buộc thực tế. “Giả đa thức” không phải một đánh giá rằng thuật toán tốt hay xấu trong mọi trường hợp.

## 1. Số phần tử khác với độ lớn của giá trị

Xét đầu vào gồm `n` số nguyên không âm `a₁, …, aₙ` và một số đích `B`.

Có ít nhất ba đại lượng cần phân biệt:

| Đại lượng | Ý nghĩa | Ví dụ |
|---|---|---|
| `n` | Số phần tử | Có 100 số |
| `A`, `B` | Độ lớn số học, chẳng hạn `A = max(aᵢ)` và giá trị đích | Một số có thể bằng `10¹²` |
| Độ dài mã hóa | Số bit hoặc ký tự cần để viết dữ liệu | `10¹²` chỉ cần 13 chữ số thập phân |

Một số không âm `v` có thể biểu diễn bằng số bit cỡ `log₂(v+1)`, với quy ước vẫn cần một số bit hằng cho giá trị 0. Vì vậy, số có độ dài `k` bit có thể có giá trị cỡ `2ᵏ`.

Ví dụ, số nguyên `2³⁰` có 31 bit trong biểu diễn nhị phân thông thường nhưng giá trị lớn hơn một tỷ. Một vòng lặp chạy từ 0 đến số đó cần hơn một tỷ lượt, dù việc đọc con số từ đầu vào rất ngắn.

Nếu đặt `A = max(aᵢ)`, một mô hình kích thước mã hóa có thể viết ở mức bậc tăng là:

```text
Số bit đầu vào ≈ phần mô tả n
              + Σ số_bit(aᵢ)
              + số_bit(B).
```

Không cần tính chính xác từng bit để nhận ra sự khác biệt. Điều quan trọng là giá trị `B` và số bit ghi `B` không thể thay thế cho nhau trong phân tích.

## 2. “Đa thức” đang được tính theo đại lượng nào?

### 2.1. Đa thức theo độ dài đầu vào

Trong ý nghĩa chuẩn của lý thuyết độ phức tạp, một thuật toán chạy thời gian đa thức khi thời gian bị chặn bởi một đa thức theo độ dài mã hóa của đầu vào.

Với bài nhận một dãy `n` số có giá trị vừa kiểu máy, mô tả `O(n log n)` thường đủ hữu ích trong thực hành. Tuy nhiên, nếu thuật toán tạo một bảng cho mọi giá trị từ 0 đến một số xuất hiện trong đầu vào, phải giữ tham số giá trị đó.

Ví dụ:

- `O(n log B)` phụ thuộc vào số bit cỡ logarit của `B`, trong mô hình thao tác đã xác định.
- `O(nB)` phụ thuộc trực tiếp vào giá trị của `B`.
- `O(B)` không thể đổi thành `O(log B)` chỉ vì đầu vào chỉ có một số `B`.

Các phép toán trên số nhiều bit cũng có chi phí theo độ dài. Khi dùng mô hình thao tác số nguyên hằng trong thi đấu, cần biết giả thiết đó đang được áp dụng ở đâu.

### 2.2. Thuật toán giả đa thức

Một cách hiểu thực dụng của **thời gian giả đa thức** là thời gian được chặn bởi một đa thức theo kích thước tổ hợp của dữ liệu và các giá trị số trong đầu vào, nhưng không bảo đảm là đa thức theo độ dài mã hóa nhị phân của các số ấy.

Quy hoạch động có thời gian `O(nB)` là ví dụ điển hình khi `B` là giá trị đích. Nếu `B = 2ᵏ`, biểu thức trở thành:

```text
O(n × 2ᵏ).
```

Do đó nó có thể tăng theo hàm mũ của số bit `k` dùng để mô tả giá trị đích. Việc biểu thức ban đầu trông như tích hai biến không đủ để gọi là đa thức theo độ dài đầu vào.

Nếu các giá trị số được mã hóa bằng cách viết một ký hiệu cho mỗi đơn vị, tức mã hóa đơn phân, độ dài biểu diễn của `B` đã là cỡ `B`. Khi đó vòng lặp theo `B` có ý nghĩa khác. Các đề thi thường ghi số bằng biểu diễn vị trí như thập phân; chuyển giữa độ dài thập phân và nhị phân chỉ khác hệ số hằng ở mức logarit, không làm giá trị lớn trở thành đầu vào dài tương ứng.

### 2.3. Một thuật toán giả đa thức vẫn có thể là lựa chọn đúng

Nếu đề bảo đảm `B ≤ 200 000` và `n ≤ 200`, thuật toán `O(nB)` có thể có triển vọng. Nếu giữ `n ≤ 200` nhưng đổi thành `B ≤ 10¹²`, cùng cách cài đặt không còn phù hợp.

Tên gọi cho biết **nguồn phụ thuộc của chi phí**. Ràng buộc của đề mới quyết định nguồn phụ thuộc ấy có chấp nhận được không.

Không nên loại một quy hoạch động chỉ vì nó giả đa thức, cũng không nên giữ nó chỉ vì đã thấy biểu thức “đa thức theo n và B”.

## 3. Ví dụ chính: tổng tập con, mỗi phần tử dùng tối đa một lần

### 3.1. Đề bài

Cho `n` số nguyên không âm và một số nguyên không âm `B`. Hỏi có thể chọn một tập các vị trí sao cho tổng các giá trị được chọn đúng bằng `B` hay không.

- Mỗi vị trí được chọn tối đa một lần.
- Hai phần tử bằng nhau ở hai vị trí vẫn là hai lựa chọn riêng.
- Được chọn tập rỗng; tổng của nó là 0.
- Không yêu cầu các vị trí liên tiếp.
- Đầu ra là `YES` hoặc `NO`, không cần in tập vị trí.

Ví dụ:

```text
Input
4 9
3 5 7 2

Output
YES
```

Có thể chọn 7 và 2. Cũng có thể chọn 3, 5 và 2 để được 10, nhưng đó không phải mục tiêu 9.

### 3.2. Mô hình trạng thái theo giá trị tổng

Đặt:

```text
dp[i][s] = có thể chọn từ i phần tử đầu tiên để được tổng đúng s hay không.
```

Vì mọi giá trị không âm, khi chỉ quan tâm tổng `B`, không cần giữ các tổng lớn hơn `B`: chọn thêm phần tử không thể giảm chúng trở lại `B`.

Khởi tạo:

```text
dp[0][0] = true
dp[0][s] = false với s > 0.
```

Với phần tử thứ `i` có giá trị `x`, trạng thái là:

```text
dp[i][s] = dp[i-1][s]
           hoặc
           (s ≥ x và dp[i-1][s-x]).
```

Hai nhánh tương ứng với không chọn hoặc chọn vị trí hiện tại. Mỗi trạng thái tính được bằng số thao tác hằng trong mô hình này.

### 3.3. Nguồn của thời gian O(nB)

Có `n+1` lớp và `B+1` giá trị tổng trong mỗi lớp. Nếu tính toàn bộ bảng, thời gian là `O(nB)` và bộ nhớ là `O(nB)`.

Dù đầu vào chỉ chứa `n` số cùng một số đích, thuật toán mở rộng không gian trạng thái sang **mọi giá trị tổng nguyên từ 0 đến B**. Đây chính là phụ thuộc miền giá trị cần nhận diện.

Nếu mỗi lớp chỉ cần lớp trước, có thể nén bộ nhớ còn `O(B)`. Việc nén này không tự giảm thời gian từ `O(nB)` xuống `O(n)`.

### 3.4. Cập nhật giảm dần để không dùng lại một phần tử

Với mảng một chiều, cập nhật:

```text
Với từng phần tử x:
    với s giảm từ B xuống x:
        dp[s] = dp[s] hoặc dp[s-x].
```

Khi `s` giảm, trạng thái nguồn `dp[s-x]` chưa bị cập nhật bởi chính phần tử hiện tại nếu `x > 0`, nên phần tử chỉ được dùng tối đa một lần. Với `x = 0`, phép gán chỉ là `dp[s] hoặc dp[s]`, không thay đổi tính đạt được.

Nếu cập nhật tăng dần, một phần tử có thể bị dùng lại. Ví dụ `a = [3]`, `B = 6`:

- Khi xét tổng 3, chương trình đặt `dp[3] = true`.
- Khi xét tổng 6 trong cùng lượt, nó đọc giá trị `dp[3]` vừa tạo và đặt `dp[6] = true`.
- Kết quả báo có tổng 6 là sai vì chỉ có một vị trí mang giá trị 3.

Phân tích tài nguyên đúng không bù được công thức hay thứ tự cập nhật sai. Cần kiểm tra cả ý nghĩa trạng thái lẫn số lượng trạng thái.

## 4. Định lượng trước khi cấp phát

### 4.1. Khi đích nhỏ

Giả sử:

```text
n ≤ 200
B ≤ 200 000.
```

Quy mô cập nhật theo cận trên là khoảng:

```text
nB ≤ 40 000 000.
```

Đây là vài chục triệu lần cập nhật đơn giản, có thể có triển vọng tùy thời gian, ngôn ngữ và cách lưu. Vẫn phải kiểm tra trên môi trường phù hợp; biểu thức không tự tương đương một số giây cố định.

Nếu mỗi ô được lưu bằng một byte, mảng một chiều cần khoảng 200 nghìn byte. Bảng đầy đủ `(201) × (200001)` ô cần khoảng 40,2 triệu byte, chưa tính chi phí tổ chức các hàng hay môi trường chạy.

Nén bộ nhớ có thể quyết định việc phù hợp giới hạn, dù số lượt tính vẫn gần như cũ.

### 4.2. Khi đích lớn

Nếu `B = 10¹²`:

- Mảng một chiều một byte mỗi ô cần khoảng 1 TB theo hệ thập phân.
- Với `n = 200`, cận số cập nhật cỡ `2 × 10¹⁴`.

Không thể khắc phục quy mô này chỉ bằng giảm một vài phép toán trong vòng lặp. Cần khai thác ràng buộc khác hoặc chọn hướng khác.

Không thử cấp phát một bảng cực lớn rồi dùng kết quả lỗi làm cách đánh giá đầu tiên. Tính dung lượng bằng công thức trước khi cài đặt.

### 4.3. Dùng tổng đầu vào để loại một số trường hợp

Gọi `S = Σaᵢ`. Do các giá trị không âm:

- Nếu `B = 0`, đáp án luôn là `YES` vì được chọn tập rỗng.
- Nếu `B > S`, đáp án là `NO`.
- Các phần tử lớn hơn `B` không thể thuộc một tập có tổng đúng `B`, nên có thể bỏ qua trong quá trình DP.

Các kiểm tra này giúp giảm công việc ở nhiều ca. Tuy nhiên, chúng không biến phương pháp thành đa thức theo số bit trong trường hợp tổng quát. Vẫn có đầu vào với `B` và `S` đều rất lớn mà không gian trạng thái theo đích quá rộng.

## 5. Một cài đặt khi ràng buộc cho phép DP theo tổng

Đoạn C++17 hoàn chỉnh sau dành cho phiên bản:

```text
1 ≤ n ≤ 200
0 ≤ B ≤ 200 000
0 ≤ aᵢ ≤ 10⁹.
```

Chương trình đọc đúng một bộ dữ liệu và in `YES` hoặc `NO`.

```cpp
#include <iostream>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, target;
    cin >> n >> target;

    vector<long long> a(n);
    long long total = 0;
    for (long long& x : a) {
        cin >> x;
        total += x;
    }

    if (target == 0) {
        cout << "YES\n";
        return 0;
    }
    if (total < target) {
        cout << "NO\n";
        return 0;
    }

    vector<unsigned char> dp(target + 1, 0);
    dp[0] = 1;

    for (long long x : a) {
        if (x > target) {
            continue;
        }
        int value = static_cast<int>(x);
        for (int s = target; s >= value; --s) {
            if (dp[s - value]) {
                dp[s] = 1;
            }
        }
        if (dp[target]) {
            cout << "YES\n";
            return 0;
        }
    }

    cout << "NO\n";
    return 0;
}
```

Các điểm cần đối chiếu:

- `target` dùng được làm kích thước mảng vì đã có cận nhỏ cụ thể cho phiên bản này.
- Giá trị đầu vào và tổng dùng `long long`; tổng tối đa của phiên bản này là `2 × 10¹¹`, vượt số nguyên có dấu 32 bit.
- Chỉ đổi `x` sang `int` sau khi biết `0 ≤ x ≤ target`.
- Biến lặp `s` có kiểu có dấu. Nếu `value = 0`, sau lượt `s = 0`, nó giảm thành −1 và dừng; dùng biến không dấu theo cùng cách có thể gây vòng lặp không mong muốn.
- Dừng khi đã đạt tổng đích là an toàn cho câu hỏi tồn tại. Chương trình không cần đếm cách hay dựng phương án.

Cận xấu nhất vẫn là `O(nB)` thời gian, `O(n+B)` bộ nhớ tổng do còn lưu dãy, và `O(B)` cho bảng DP. Dừng sớm không thay đổi kết luận xấu nhất nếu có các ca không tìm được đích.

## 6. Các dấu hiệu khác của phụ thuộc miền giá trị

### 6.1. Bảng tần suất theo giá trị lớn nhất

Muốn đếm số lần xuất hiện của `n` số nguyên trong `[0,A]`, có thể tạo mảng `freq` độ dài `A+1`.

Nếu phải khởi tạo và duyệt toàn miền, chi phí thường là:

```text
Thời gian O(n+A)
Bộ nhớ O(A).
```

Với `n = 200 000`, `A = 10⁶`, phương án có thể hợp lý. Với `A = 10¹²`, chỉ có 200 nghìn phần tử nhưng bảng theo toàn miền quá lớn.

Không được viết thời gian `O(n)` rồi bỏ qua việc khởi tạo `A+1` ô hoặc duyệt các giá trị chưa xuất hiện.

### 6.2. Sắp xếp đếm

Sắp xếp bằng đếm trên miền số nguyên nhỏ có thể dùng `O(n+A)` thời gian. Khi miền giá trị nhỏ, nó có thể rất hữu ích. Khi giá trị được mã hóa ngắn nhưng miền rất lớn, chi phí theo `A` là điểm cần xem lại.

Điều này không mâu thuẫn với các cận dưới của sắp xếp dựa trên so sánh: phương pháp đang khai thác thêm cấu trúc của khóa số nguyên và đánh đổi theo miền giá trị, thay vì chỉ dùng phép so sánh giữa các phần tử.

### 6.3. Duyệt đến căn bậc hai của một số

Một cách thử ước của số nguyên `N` duyệt đến `√N`. Nếu N có khoảng k bit, `√N` có thể cỡ `2^(k/2)`.

Vì vậy, `O(√N)` không phải là đa thức theo số bit của N trong trường hợp tổng quát. Nó vẫn có thể phù hợp với N nhỏ của đề.

Cũng phải nhân thêm số lần kiểm tra nếu có nhiều giá trị đầu vào. Một phép thử đủ nhanh cho một số chưa chắc đủ nhanh cho hàng trăm nghìn số.

### 6.4. DP theo ngân sách, trọng lượng hoặc số tiền

Những tên trạng thái cần chú ý gồm:

- Tổng trọng lượng đến sức chứa W.
- Tổng số tiền đến B.
- Tổng giá trị đến V.
- Mọi tọa độ nguyên trong một đoạn lớn.
- Mọi mức năng lượng từ 0 đến giới hạn.

Hãy hỏi: trục này có bao nhiêu trạng thái, và số trạng thái là số phần tử đã đọc hay độ lớn của một con số được đọc?

Đây là cách nhận diện nhanh một phụ thuộc giá trị trước khi cài đặt bảng.

## 7. Chọn trục trạng thái theo ràng buộc nhỏ hơn

### 7.1. Theo trọng lượng hay theo tổng giá trị?

Xét bài ba lô 0/1: mỗi vật có trọng lượng `wᵢ`, giá trị `vᵢ`, sức chứa W; mỗi vật dùng tối đa một lần, cần tối đa tổng giá trị.

Hai mô hình có thể là:

| Mô hình | Ý nghĩa trạng thái | Chi phí điển hình |
|---|---|---|
| Theo trọng lượng | Giá trị tốt nhất ở mỗi mức trọng lượng | `O(nW)` thời gian, `O(W)` bộ nhớ sau nén |
| Theo tổng giá trị | Trọng lượng nhỏ nhất để đạt mỗi mức giá trị | `O(nV)` thời gian, `O(V)` bộ nhớ, với `V = Σvᵢ` |

Nếu W rất lớn nhưng tổng giá trị nhỏ, đổi trục sang V có thể tạo lời giải phù hợp. Nếu cả W và V đều lớn, hai hướng vẫn có thể không dùng được.

Không phải chỉ đổi tên biến. Mỗi mô hình cần công thức, giá trị khởi tạo, cách biểu diễn trạng thái không đạt và chứng minh riêng.

### 7.2. Rút gọn bằng ước chung khi có cơ sở

Trong bài tổng tập con, giả sử có ít nhất một phần tử dương và `g` là ước chung lớn nhất của mọi phần tử.

Mọi tổng tập con đều chia hết cho g. Do đó:

- Nếu B không chia hết cho g, đáp án là `NO`.
- Nếu B chia hết cho g, có thể chia mọi `aᵢ` và B cho g mà giữ nguyên câu trả lời.

Ví dụ `a = [600,1000,1400]`, `B = 1600`. Chia cho 200 thành `[3,5,7]`, đích 8; không gian DP nhỏ hơn nhiều.

Nếu mọi phần tử bằng 0, cần xử lý riêng: chỉ tổng 0 là đạt được. Không chia cho ước chung bằng 0.

Phép rút gọn này hữu ích nhưng không bảo đảm luôn giảm mạnh. Khi g = 1, miền đích không nhỏ đi.

## 8. Khi nào nén tọa độ có ích, khi nào không?

### 8.1. Nén theo thứ tự không giữ phép cộng

Với bài chỉ cần so sánh thứ tự hoặc truy vấn tần suất theo khoảng giá trị, có thể thay các giá trị khác nhau bằng thứ hạng để giảm miền lưu trữ.

Tuy nhiên, bài tổng tập con phụ thuộc vào giá trị cộng thực tế. Thay số bằng thứ hạng nói chung làm đổi câu trả lời.

Ví dụ:

```text
Giá trị gốc: [2, 5, 7]
Đích gốc: 7
```

Có tổng `2+5=7` và có thể chọn riêng 7. Nếu thay ba giá trị bằng thứ hạng `[1,2,3]` và đích 7 bằng thứ hạng 3, ta tạo một quan hệ cộng khác. Việc một số quan hệ tình cờ còn đúng trong ví dụ này không phải bảo đảm.

Một phản ví dụ rõ hơn là:

```text
Giá trị gốc: [2, 5]
Đích gốc: 6
```

Không có tập con nào có tổng 6. Nếu nén chung các số 2, 5, 6 thành thứ hạng 1, 2, 3, bài mới lại có `1+2=3`, trả lời sai cho bài gốc.

Nén tọa độ giữ thứ tự và quan hệ bằng nhau, không tự giữ tổng, hiệu, khoảng cách hay điều kiện chia hết.

### 8.2. Chỉ lưu các tổng đạt được

Thay vì mảng cho mọi tổng đến B, có thể giữ một tập các tổng đã đạt. Với mỗi phần tử, tạo các tổng mới từ tập cũ.

Phương án này có thể hữu ích nếu số tổng khác nhau thực tế nhỏ. Nhưng ở trường hợp xấu nhất, số tổng đạt được có thể rất lớn, tới quy mô `min(2ⁿ, S+1)` đối với các số nguyên không âm có tổng S.

Ngoài ra, cấu trúc tập còn có chi phí lưu, băm hoặc sắp xếp. Không thể tự kết luận phương án chỉ lưu trạng thái xuất hiện là đa thức theo n.

Khi tạo tổng mới cho bài 0/1, cần dựa trên tập trạng thái trước khi dùng phần tử hiện tại. Cập nhật không kiểm soát trên chính tập đang duyệt có thể dùng lại phần tử hoặc vi phạm cách duyệt của cấu trúc.

## 9. Khi số phần tử nhỏ nhưng giá trị lớn

### 9.1. Chia đôi tập phần tử

Nếu n chỉ khoảng 40 nhưng các giá trị và B rất lớn, có thể cân nhắc chia đôi tập:

1. Chia dãy thành hai nửa.
2. Liệt kê tổng mọi tập con của mỗi nửa.
3. Tìm một tổng x ở nửa đầu và tổng y ở nửa sau sao cho `x+y=B`.

Mỗi nửa có khoảng `2^(n/2)` tập con. Có thể sắp xếp một danh sách tổng rồi tìm phần bù, hoặc dùng hai danh sách đã sắp xếp.

Với n = 40, mỗi nửa có `2²⁰ = 1 048 576` tập con. Đây vẫn là quy mô cần tính bộ nhớ và thời gian, nhưng không phụ thuộc vào việc B bằng một triệu hay một nghìn tỷ qua kích thước bảng.

Nếu n = 200, quy mô `2¹⁰⁰` không phù hợp. Đổi sang thuật toán mũ theo n chỉ hữu ích khi n đủ nhỏ.

### 9.2. So sánh đúng các nguồn chi phí

| Ràng buộc nổi bật | Hướng cần cân nhắc |
|---|---|
| n vừa, B nhỏ | DP theo tổng |
| n nhỏ, giá trị rất lớn | Vét cạn hoặc chia đôi tập |
| Tổng trọng lượng lớn, tổng giá trị nhỏ trong ba lô | DP theo giá trị |
| Miền giá trị nhỏ, cần thống kê hoặc sắp xếp | Bảng tần suất hoặc sắp xếp đếm |
| Miền số lớn nhưng chỉ cần thứ tự | Nén tọa độ nếu giữ đúng quan hệ cần dùng |
| Không có tham số nhỏ phù hợp | Tìm cấu trúc khác, xem lại bảo đảm và các giới hạn của đề |

Bảng này là điểm khởi đầu cho phân tích, không phải chỉ cần nhìn ràng buộc là được bỏ qua mô hình và chứng minh.

## 10. Bitset giảm hằng số nhưng không xóa miền giá trị

Với bài tổng tập con, có thể biểu diễn các tổng đạt được bằng dãy bit. Nếu bit s bằng 1 nghĩa là tổng s đạt được, một bước có dạng:

```text
reachable = reachable OR (reachable dịch trái x bit).
```

Phần dịch tương ứng với việc cộng x vào các tổng cũ. Khi công cụ bitset xử lý nhiều bit trong một từ máy, một bước có thể thực hiện theo từng khối thay vì từng ô boolean.

Trong mô hình từ máy gồm w bit, quy mô phần xử lý thường được mô tả cỡ:

```text
O(n × ceil((B+1)/w)) thao tác theo từ,
O(B) bit lưu trữ,
```

với điều kiện cài đặt chỉ giữ phạm vi tổng cần thiết và thao tác bitset được thực hiện theo các khối như mô hình. Chi tiết còn phụ thuộc thư viện và kiểu biểu diễn.

Điều này có thể tăng tốc đáng kể và giảm bộ nhớ. Tuy nhiên, bảng bit vẫn rộng theo B. Nếu B cực lớn, phương pháp vẫn không tự trở thành đa thức theo log B; tối ưu bằng song song bit không xóa bản chất giả đa thức.

Không mặc định một ngôn ngữ hoặc thư viện có phép dịch bit luôn cung cấp đúng chi phí mong muốn. Cần hiểu kích thước dữ liệu được dịch, khả năng cắt phạm vi và bộ nhớ tạm.

## 11. Kiểm thử các giả thiết của thuật toán theo miền giá trị

Với bài tổng tập con đã nêu, các ca sau độc lập:

| Dãy | B | Kết quả | Điều được kiểm tra |
|---|---:|---|---|
| `[3]` | 6 | `NO` | Không dùng một vị trí hai lần |
| `[3,3]` | 6 | `YES` | Hai vị trí trùng giá trị vẫn dùng riêng được |
| `[0,0]` | 0 | `YES` | Tập rỗng và phần tử 0 |
| `[0,0]` | 1 | `NO` | Không tạo tổng dương từ 0 |
| `[2,5]` | 6 | `NO` | Không thay giá trị bằng thứ hạng |
| `[3,5,7,2]` | 9 | `YES` | Nhiều cách chọn, chỉ cần tồn tại |
| `[4,6]` | 5 | `NO` | Điều kiện chia hết bởi ước chung |
| `[1000000000]` | 2 | `NO` | Phần tử lớn hơn đích không được dùng làm chỉ số ngoài mảng |

Để kiểm tra DP, có thể liệt kê mọi tập con khi n nhỏ, tính tổng và so sánh câu trả lời. Đây là lời giải đối chứng theo định nghĩa, không cần dùng cùng công thức DP.

Để đánh giá tài nguyên, chọn cả n và B gần cận, lưu ý rằng một ca đạt đích sớm có thể chưa thể hiện toàn bộ công việc xấu nhất. Không dùng kết quả đo trên một B rất nhỏ để dự đoán chỉ dựa theo n khi B cũng có thể tăng mạnh.

## 12. Bài tập tự đối chiếu

1. Vì sao `O(nB)` không mặc nhiên là đa thức theo độ dài đầu vào nếu B được ghi bằng biểu diễn nhị phân hoặc thập phân?
2. Một số B có khoảng k bit có thể có độ lớn cỡ nào? Khi đó vòng lặp B lượt có quy mô gì theo k?
3. Nén DP tổng tập con từ hai chiều xuống một chiều thay đổi thời gian và bộ nhớ ra sao?
4. Tại sao không thể dùng thứ hạng để thay các trọng lượng trong một điều kiện tổng?
5. Cho n = 40, B rất lớn: phương pháp chia đôi tập phụ thuộc vào tham số nào và có khoảng bao nhiêu tập con ở mỗi nửa?
6. Tại sao chuyển từ boolean từng ô sang bitset không loại bỏ hoàn toàn phụ thuộc vào B?
7. Nếu bài có n = 100 nhưng mọi số và B đều bằng cỡ `10¹²`, chỉ biết n nhỏ có đủ để cấp phát bảng theo B không?
8. Điều kiện không âm được dùng ở đâu khi chỉ giữ các tổng từ 0 đến B?

### Gợi ý đối chiếu

1. Độ dài ghi B chỉ cỡ log B, trong khi chi phí phụ thuộc trực tiếp vào B; B có thể lớn theo hàm mũ của số bit.
2. Cỡ `2ᵏ`; một vòng B lượt có thể có quy mô mũ theo k.
3. Cận thời gian vẫn `O(nB)`, bảng từ `O(nB)` xuống `O(B)` nếu cập nhật đúng thứ tự. Bộ nhớ tổng còn cần tính dữ liệu được lưu khác.
4. Thứ hạng giữ thứ tự và bằng nhau nhưng không giữ phép cộng. Chẳng hạn `[2,5]`, đích 6 không có nghiệm, trong khi các thứ hạng 1, 2, 3 tạo quan hệ `1+2=3`.
5. Phụ thuộc mũ theo n; mỗi nửa có khoảng `2²⁰`, tức hơn một triệu tập con.
6. Nó xử lý nhiều tổng cùng lúc và giảm số thao tác theo từ, nhưng vẫn phải biểu diễn một miền bit rộng theo B.
7. Không. Một bảng một byte cho mỗi giá trị đến B đã cần khoảng một TB; phải dùng ràng buộc khác hoặc phương pháp khác.
8. Tổng vượt B không thể giảm về B bằng cách chọn thêm phần tử, nên bỏ các tổng đó là an toàn. Nếu có số âm, lập luận này không còn đúng và phải xây lại mô hình trạng thái.

Khi gặp một vòng lặp hoặc một chiều DP theo “số tiền”, “trọng lượng”, “tổng giá trị” hay “tọa độ”, hãy giữ tham số ấy trong công thức chi phí. So sánh nó với giới hạn thật và độ dài mã hóa giúp nhận ra cả sức mạnh lẫn giới hạn của các thuật toán giả đa thức.