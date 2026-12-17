# Sử dụng mảng hiệu cho cập nhật hàng loạt trên đoạn

Nếu cần cộng một giá trị vào nhiều đoạn của một mảng, cách trực tiếp là đi qua mọi phần tử của từng đoạn. Khi số phần tử và số cập nhật đều lớn, tổng công việc có thể lên tới tích của hai đại lượng ấy.

Mảng hiệu thay một lần cộng trên cả đoạn bằng **hai thay đổi tại biên**: ghi nơi mức tăng bắt đầu và nơi nó kết thúc. Sau khi nhận hết cập nhật, một lần cộng dồn khôi phục giá trị của từng vị trí.

Phương pháp đặc biệt phù hợp khi các phép cộng có thể được thu lại rồi chỉ cần mảng cuối cùng. Nếu phải trả lời câu hỏi sau từng cập nhật, hoặc phép cập nhật là gán chứ không phải cộng, cần xem lại cấu trúc và mô hình thay vì dùng nguyên công thức hai biên.

Bài học dùng C++17, chỉ số từ 1 và đoạn đóng `[l,r]`. Bạn sẽ xây mảng hiệu từ dữ liệu ban đầu, chứng minh cập nhật, xử lý ô sau cuối, tính cận số học và đối chiếu với mô phỏng trực tiếp.

## 1. Bài toán nào tạo nhu cầu cho mảng hiệu?

### 1.1. Cộng trực tiếp từng đoạn

Có n phần tử và m thao tác. Mỗi thao tác `(l,r,x)` có nghĩa:

```text
Với mọi i thỏa l≤i≤r:
    a[i] = a[i] + x.
```

Nếu một thao tác chạm toàn bộ mảng, cần n lần cộng. Với m thao tác như vậy, thời gian là O(nm).

Tại n=m=200000, quy mô có thể tới 40 tỷ lần cập nhật phần tử. Viết gọn vòng lặp hoặc đọc dữ liệu nhanh hơn không làm mất số công việc ấy.

### 1.2. Chỉ cần trạng thái cuối thì có thể trì hoãn

Nếu đầu ra chỉ hỏi mảng sau toàn bộ thao tác, chưa cần tính ngay giá trị mọi vị trí sau mỗi lần cộng. Có thể giữ tác động theo một dạng khác, rồi khôi phục khi đã đủ thông tin.

Phép cộng có tính giao hoán và kết hợp: với số nguyên được biểu diễn chính xác, tổng lượng cộng tại một vị trí không phụ thuộc thứ tự các phép cộng ấy. Đây là điều cho phép gộp các đóng góp.

Không tự mở rộng nhận xét sang mọi loại thao tác. Gán rồi cộng và cộng rồi gán có thể khác nhau. Một bài có câu hỏi xen kẽ cũng cần đúng trạng thái tại thời điểm hỏi, không chỉ tổng đóng góp cuối.

## 2. Định nghĩa mảng hiệu

### 2.1. Hiệu giữa hai vị trí kề nhau

Đặt một giá trị đệm `a[0]=0`. Với `1≤i≤n`, định nghĩa:

```text
d[i] = a[i] − a[i−1].
```

Do đó:

```text
d[1] = a[1]
d[2] = a[2]−a[1]
...
d[n] = a[n]−a[n−1].
```

Mảng hiệu lưu mức thay đổi khi đi từ vị trí trước sang vị trí hiện tại, không lưu trực tiếp giá trị ở đó.

### 2.2. Tổng tiền tố khôi phục mảng gốc

Cộng d[1] tới d[i]:

```text
d[1]+d[2]+...+d[i]
= a[1]+(a[2]−a[1])+...+(a[i]−a[i−1])
= a[i].
```

Các hạng ở giữa triệt tiêu. Vì vậy:

```text
a[i] = Σ d[j], với j từ 1 tới i.
```

Tổng tiền tố và mảng hiệu là hai phép biến đổi liên hệ: lấy hiệu kề nhau để tạo d, rồi cộng dồn d để khôi phục a.

Không nhầm d[i] với tổng tiền tố của a. Hai bảng có ý nghĩa và công thức sử dụng khác nhau.

### 2.3. Một ví dụ nhỏ

Với:

```text
a = [3,−1,4,0,2,5]
```

mảng hiệu trên các vị trí thật là:

```text
d = [3,−4,5,−4,2,3].
```

Cộng dồn cho:

```text
3, 3−4=−1, −1+5=4, 4−4=0, 0+2=2, 2+3=5.
```

Giá trị âm trong d hoàn toàn bình thường, ngay cả một số bài có mọi a[i] không âm. Một mức giảm giữa hai phần tử tạo hiệu âm.

## 3. Cộng x vào [l,r] chỉ đổi hai biên

### 3.1. Chứng minh từ định nghĩa hiệu

Sau khi cộng x vào mọi vị trí từ l tới r:

- Tại l, a[l] tăng x còn a[l−1] không tăng, nên d[l] tăng x.
- Với l<i≤r, cả a[i] và a[i−1] cùng tăng x, nên hiệu không đổi.
- Tại r+1 nếu còn xét biên ấy, a[r] tăng x còn a[r+1] không tăng, nên d[r+1] giảm x.
- Các vị trí khác không bị ảnh hưởng.

Công thức:

```text
d[l] += x
d[r+1] -= x.
```

Vế sau không phải “trừ x khỏi phần tử r+1 của mảng gốc”. Nó ghi một mức thay đổi trong mảng hiệu, làm lượng cộng không lan qua r khi khôi phục.

### 3.2. Chứng minh qua tác động cộng dồn

Xét riêng đóng góp của một thao tác vào tổng dồn tại vị trí i:

| Vị trí i | Các dấu mốc đã đi qua | Lượng cộng khi khôi phục |
|---|---|---:|
| i<l | Chưa qua mốc nào | 0 |
| l≤i≤r | Đã qua +x tại l, chưa qua −x | x |
| i>r | Đã qua cả +x và −x | 0 |

Đây chính xác là tác động mà phép cập nhật yêu cầu. Với nhiều thao tác, cộng tất cả các đóng góp vẫn đúng từng vị trí vì phép cộng được gộp chính xác.

Cách nhìn này thường thuận tiện hơn việc mô phỏng từng phần tử sau mỗi thao tác. Nó giải thích tại sao dấu kết thúc ở r+1, không ở r.

### 3.3. x âm không cần công thức khác

Nếu x=−5, công thức trở thành cộng −5 ở l và trừ −5, tức cộng 5, ở r+1. Khi khôi phục, mọi vị trí trong đoạn giảm 5, ngoài đoạn không đổi.

Không tách một nhánh “cập nhật giảm” chỉ để đảo dấu lại lần nữa. Giữ x là số có dấu và dùng cùng công thức theo định nghĩa.

## 4. Ô sau cuối và quy ước cấp phát

### 4.1. Khi r=n, vẫn cần nơi ghi r+1

Một thao tác chạm phần tử cuối tạo mốc kết thúc ở n+1. Nếu dùng vector với chỉ số từ 1, có thể tạo:

```cpp
std::vector<long long> difference(n + 2, 0);
```

Các chỉ số 0..n+1 đều tồn tại, nên d[r+1] hợp lệ với mọi r≤n. Chỉ khôi phục và in các phần tử 1..n.

Không cấp n+1 ô rồi đọc/ghi n+1: vector dài n+1 chỉ có chỉ số 0..n. Việc có một ô đệm theo tên gọi chưa đủ; phải tính đúng miền đã cấp phát.

### 4.2. Hai cách tổ chức biên đều có thể đúng

Có thể:

- Dành ô n+1 và luôn ghi mốc kết thúc.
- Chỉ ghi d[r+1] khi r<n, vì đầu ra không cần phần sau n.

Cách nào cũng cần được giải thích và dùng nhất quán. Trong bài này dùng ô n+1 để mỗi thao tác luôn có hai mốc, giảm nhánh điều kiện ở bước cập nhật.

Đối với mảng hiệu đầy đủ, có thể xem mảng gốc được kéo dài bằng `a[n+1]=0`, khi đó:

```text
d[n+1] = −a[n].
```

Tổng d[1..n+1] ban đầu bằng 0, và mỗi cập nhật thêm +x,−x vẫn giữ tổng đó. Ô n+1 chỉ đóng chuỗi hiệu ngoài miền cần in; không in nó như phần tử thứ n+1.

### 4.3. Nếu dùng đoạn nửa mở

Một hợp đồng khác có thể biểu diễn đoạn `[l,r)` với r không thuộc đoạn. Khi đó công thức mốc là:

```text
d[l] += x
d[r] -= x.
```

Không lấy r+1 từ đoạn đóng ghép vào một bài dùng đoạn nửa mở. Trước khi cài, ghi rõ cả hai đầu có được cập nhật hay không và chỉ số bắt đầu từ đâu.

## 5. Hai thiết kế hợp lệ: hiệu đầy đủ hoặc hiệu lượng cộng

### 5.1. Biến đổi cả mảng ban đầu thành hiệu

Tạo d từ a bằng hiệu kề nhau. Mỗi cập nhật sửa d. Khi xong, cộng dồn d để tạo trực tiếp mảng kết quả.

Ưu điểm là chỉ cần một vùng lưu chính cho trạng thái nếu đọc a theo thứ tự và tạo hiệu ngay. Không cần giữ cả a nếu sau đó không dùng lại các giá trị ban đầu.

Bất biến là d luôn là mảng hiệu của mảng hiện tại về mặt toán học, dù bạn chưa khôi phục mọi a[i] sau từng thao tác.

### 5.2. Giữ a và chỉ tạo hiệu các lượng tăng

Một cách khác:

```text
Giữ a ban đầu.
Tạo delta toàn 0.
Với mỗi cập nhật:
    delta[l] += x
    delta[r+1] -= x
Cuối cùng:
    running += delta[i]
    kết quả[i] = a[i] + running.
```

running là tổng lượng cộng còn hiệu lực tại i, không phải giá trị a[i] cuối cùng trước khi cộng phần ban đầu.

Cách này dễ dùng nếu a còn cần cho bước khác. Nhưng phải tính cả hai mảng trong bộ nhớ.

### 5.3. Không trộn hai cách để cộng phần ban đầu hai lần

Nếu d đã được tạo từ a, tổng dồn d đã chứa a[i]. Không cộng thêm a[i] lần nữa.

Nếu delta ban đầu toàn 0, tổng dồn chỉ chứa tác động cập nhật, nên cần cộng a[i]. Hai cách nhìn gần giống nhau ở bước cuối nhưng biến running có ý nghĩa khác.

Khi chương trình lệch ở mọi vị trí đúng bằng dữ liệu ban đầu, kiểm tra xem đã trộn hai mô hình này chưa.

## 6. Ví dụ đầy đủ: nhiều cập nhật có giao nhau

### 6.1. Đề bài minh họa

Cho mảng n phần tử và m phép cộng đoạn. Thực hiện mọi phép cộng rồi in mảng cuối cùng.

```text
1 ≤ n ≤ 200 000
0 ≤ m ≤ 200 000
−10⁹ ≤ a[i] ≤ 10⁹
−10⁹ ≤ x của mỗi cập nhật ≤ 10⁹
1 ≤ l ≤ r ≤ n
Có đúng một bộ dữ liệu.
```

Đầu vào gồm n, m; n phần tử ban đầu; rồi m dòng l, r, x. Đầu ra là n số cuối theo thứ tự vị trí, phân cách bằng dấu cách và kết thúc dòng.

Ca tự kiểm tra:

```text
Input
6 4
3 -1 4 0 2 5
1 3 2
3 6 -1
2 2 4
1 6 3
```

Hãy tự mô phỏng từng thao tác trên mảng trước khi xem bảng đối chiếu.

### 6.2. Đối chiếu bằng mô phỏng trực tiếp

| Thời điểm | Mảng hiện tại |
|---|---|
| Ban đầu | `3,−1,4,0,2,5` |
| Cộng 2 vào [1,3] | `5,1,6,0,2,5` |
| Cộng −1 vào [3,6] | `5,1,5,−1,1,4` |
| Cộng 4 vào [2,2] | `5,5,5,−1,1,4` |
| Cộng 3 vào [1,6] | `8,8,8,2,4,7` |

Đầu ra đúng:

```text
8 8 8 2 4 7
```

Mỗi thao tác thuộc cùng một chuỗi cập nhật nên tác động được cộng dồn. Các ca kiểm thử độc lập ở phần sau lại cần chạy riêng, không gộp các mảng khác nhau vào một lịch sử.

### 6.3. Theo dõi hai mốc trong mảng hiệu

Với cách kéo dài a[7]=0, d ban đầu là:

```text
Chỉ số: 1   2  3   4  5  6   7
Hiệu:   3  −4  5  −4  2  3  −5
```

Các cập nhật tạo:

| Cập nhật | Mốc bắt đầu | Mốc kết thúc |
|---|---|---|
| `[1,3]`, x=2 | d[1]+=2 | d[4]−=2 |
| `[3,6]`, x=−1 | d[3]−=1 | d[7]+=1 |
| `[2,2]`, x=4 | d[2]+=4 | d[3]−=4 |
| `[1,6]`, x=3 | d[1]+=3 | d[7]−=3 |

d cuối trên 1..7 là:

```text
8, 0, 0, −6, 2, 3, −7.
```

Cộng dồn tới vị trí 6 cho `8,8,8,2,4,7`. Nếu tiếp tục tới ô đệm 7, tổng trở về 0 theo cách kéo dài đã định nghĩa; số 0 ấy không thuộc đầu ra.

Ca có cả đoạn giao nhau, cập nhật âm, đoạn một phần tử và mốc sau phần tử cuối. Nó giúp đối chiếu nhiều chỗ dễ sai bằng một bảng nhỏ.

## 7. Cận số học của hiệu và giá trị khôi phục

### 7.1. Hiệu có thể lớn hơn từng phần tử

Với `|a[i]|≤10⁹`, hiệu ban đầu `a[i]−a[i−1]` có thể có độ lớn tới `2×10⁹`, còn d[1] và ô đệm có cận riêng nhỏ hơn hoặc bằng `10⁹`.

Trong mỗi ô d, tối đa m thao tác có thể đóng góp lượng độ lớn `10⁹`. Một cận an toàn cho độ lớn ô hiệu là:

```text
2×10⁹ + m×10⁹.
```

Giá trị cuối của một phần tử có độ lớn không vượt:

```text
10⁹ + m×10⁹.
```

Với m≤200000, các cận cỡ `2×10¹⁴`, không vừa số nguyên có dấu 32 bit. Long long đủ trên môi trường thi có miền 64 bit có dấu thông dụng.

### 7.2. Chọn kiểu trước phép trừ hoặc cộng

Nếu current và previous là int, hiệu có thể có miền khác với từng biến. Với các giới hạn hiện tại, một số hiệu gần biên int nhưng nên giữ các biến đọc và difference bằng long long để mọi phép cộng cập nhật và khôi phục có cùng miền an toàn.

Không chỉ khai báo answer cuối bằng kiểu rộng trong khi difference đã cộng tràn trước đó. Trong C++, tràn số nguyên có dấu là hành vi không xác định; không dựa vào một giá trị quay vòng cố định để sửa sau.

Nếu bài tăng số cập nhật hoặc độ lớn x, tính lại cận. Long long không phải kiểu không giới hạn; một công thức tương tự có thể cần kiểm tra số học khác.

### 7.3. Không nhân độ lớn các ô hiệu để suy sai cận chạy

Tổng khôi phục tại i bằng đúng giá trị a[i] sau cập nhật theo chứng minh. Cận của nó đến từ số cập nhật chứa i và giá trị ban đầu, không cần giả định mọi ô hiệu cực đại cùng dấu theo một cấu hình không tương thích.

Tuy nhiên, máy vẫn thực hiện từng phép cộng prefix theo thứ tự. Mỗi tổng trung gian ở một vị trí thật chính là một giá trị mảng cuối có cận đã nêu, nên được biểu diễn an toàn trong cài đặt dưới đây.

Cận số cần đi cùng ngữ nghĩa của biểu thức, không chỉ lấy một vài con số lớn trong mã rồi nhân tùy ý.

## 8. Cài đặt C++17 hiệu đầy đủ

```cpp
#include <iostream>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, updateCount;
    cin >> n >> updateCount;

    vector<long long> difference(n + 2, 0);
    long long previous = 0;
    for (int index = 1; index <= n; ++index) {
        long long current;
        cin >> current;
        difference[index] = current - previous;
        previous = current;
    }
    difference[n + 1] = -previous;

    for (int update = 0; update < updateCount; ++update) {
        int left, right;
        long long amount;
        cin >> left >> right >> amount;
        difference[left] += amount;
        difference[right + 1] -= amount;
    }

    long long currentValue = 0;
    for (int index = 1; index <= n; ++index) {
        currentValue += difference[index];
        if (index > 1) {
            cout << ' ';
        }
        cout << currentValue;
    }
    cout << '\n';
    return 0;
}
```

Dữ liệu gốc được đọc tuần tự để tạo hiệu, không giữ thêm một bản a. currentValue ở cuối là giá trị mảng được khôi phục, không phải chỉ lượng cập nhật.

right+1 không vượt n+1 và đã được cấp phát. Phần tử cuối thật vẫn được in đúng vì vòng khôi phục dừng ở n.

m=0 là hợp lệ theo đề: không có cập nhật, lấy tổng tiền tố của hiệu trả lại chính mảng ban đầu. Chương trình không coi số 0 trong dữ liệu là một giá trị kết thúc đọc.

### 8.1. Chứng minh tổng hợp

Ban đầu d là hiệu của mảng kéo dài có a[0]=a[n+1]=0. Mỗi thao tác sửa đúng hai biên theo chứng minh ở phần trước, nên sau mọi thao tác d là hiệu của mảng cuối cùng cùng cách kéo dài.

Vòng cuối giữ bất biến: sau khi cộng difference[index], currentValue bằng tổng d[1..index], tức phần tử cuối tại index. In theo index tăng tạo đúng n phần tử theo thứ tự.

Mọi vòng có số lượt hữu hạn theo n hoặc m. Không có thao tác nào cần duyệt chiều dài cập nhật.

### 8.2. Thời gian và bộ nhớ

- Tạo hiệu: O(n).
- Mỗi cập nhật: O(1), tổng O(m).
- Khôi phục và xuất: O(n).
- Tổng thời gian theo số phần tử và thao tác: O(n+m).
- Bộ nhớ theo dữ liệu: O(n).

Nếu long long 8 byte, difference tại n=200000 có 200002 ô, phần dữ liệu thuần khoảng 1,6 triệu byte, chưa tính môi trường và phần quản lý.

Mã và đáp án trong bài là hướng dẫn cùng tính toán tự đối chiếu, chưa phải báo cáo đã chạy benchmark hoặc nhận verdict của hệ thống chấm.

## 9. Nếu cần một bước xử lý sau mọi cập nhật

### 9.1. Tính tổng đoạn trên mảng cuối

Sau khi khôi phục, nếu còn nhiều truy vấn tổng tĩnh trên mảng cuối, có thể xây thêm tổng tiền tố của mảng kết quả. Cần phân biệt hai lần cộng dồn:

```text
Lần một: từ hiệu ra giá trị từng phần tử.
Lần hai: từ giá trị ra tổng các phần tử đầu.
```

Công thức truy vấn vẫn là hiệu hai tổng tiền tố tương ứng. Không dùng trực tiếp prefix của difference như thể đó là tổng đoạn của a; prefix ấy chỉ bằng một giá trị a[i].

Nếu tổng cả mảng cuối có thể lớn hơn từng a[i], phải tính lại cận. Với các giới hạn minh họa, n nhân độ lớn phần tử cuối có thể vượt 64 bit trong một số cấu hình; kiểu đủ cho từng phần tử không tự đủ cho một tổng đoạn mới.

### 9.2. Đếm vị trí đạt một điều kiện

Nếu chỉ cần số phần tử cuối ít nhất T, không cần lưu thêm mảng kết quả. Trong lúc khôi phục, kiểm tra currentValue với T và tăng biến đếm.

Nếu cần vị trí có giá trị lớn nhất, giữ giá trị tốt nhất và quy tắc hòa theo đề trong cùng lượt. Không khởi tạo max bằng 0 nếu mọi giá trị hợp lệ có thể âm.

Chỉ giữ dữ liệu thực sự cần cho đầu ra hoặc bước tiếp theo giúp bộ nhớ rõ và tránh bản sao không cần thiết.

### 9.3. Đổi sang nhiều chiều cần mô hình riêng

Với cộng trên hình chữ nhật của một lưới, có thể ghi các mốc góc theo một phép hiệu hai chiều rồi khôi phục bằng tổng tiền tố hai chiều. Số ô và công thức bao hàm-loại trừ phải được chứng minh riêng.

Không lấy hai phép ghi của đoạn một chiều áp nguyên vào bốn biên của lưới mà không kiểm tra tác động trong và ngoài hình. Nén hoặc thêm chiều cũng không tự làm bảng lớn trở nên khả thi.

Bài học hiện tại chỉ cần đoạn một chiều; giữ rõ phạm vi ấy khi tái sử dụng mẫu.

## 10. Khi mảng hiệu đơn thuần chưa đủ

### 10.1. Câu hỏi xen kẽ với cập nhật

Nếu sau mỗi thao tác cần ngay giá trị tại một vị trí, có thể lấy prefix của d nhưng làm trực tiếp tốn O(n) mỗi câu hỏi. Lợi thế O(1) chỉ có ở bước ghi cập nhật, không tự lan sang mọi truy vấn.

Có thể cân nhắc một cấu trúc hỗ trợ cộng tại hai điểm của d và hỏi tổng tiền tố, chẳng hạn Fenwick theo thiết kế phù hợp. Khi câu hỏi là tổng đoạn sau cập nhật đoạn, cần mô hình khác hoặc nhiều cấu trúc phối hợp có chứng minh.

Không nói “mảng hiệu giải mọi cập nhật đoạn trong O(1)” nếu còn bỏ phần trả lời sau mỗi lần cập nhật.

### 10.2. Phép gán trên đoạn

Gán a[l..r]=x không có tính gộp như cộng. Giá trị cần thay thế phụ thuộc trạng thái cũ, và một phép gán sau có thể che tác động trước.

Hai thao tác ghi d[l]+=x, d[r+1]−=x thực hiện phép cộng, không thực hiện phép gán. Không sửa một ký hiệu ngoài mã rồi dùng nguyên chứng minh của cộng.

Cần chọn thuật toán cho phép gán theo thứ tự và loại truy vấn của đề, có thể là một cấu trúc cập nhật đoạn hoặc một cách xử lý offline khác khi có điều kiện cụ thể.

### 10.3. Tích, min hoặc max trên đoạn

Một biểu diễn hiệu cộng không tự hỗ trợ việc gộp các phép lấy min, max hoặc nhân theo cùng công thức. Một số phép toán có cấu trúc biến đổi riêng, nhưng phải chứng minh được tính kết hợp, cách hủy tác động và miền số tương ứng.

Hãy nhận diện đúng phép toán trong đề trước khi áp dụng một mẫu hai mốc. Công thức ngắn có hiệu quả vì một quan hệ đại số cụ thể, không vì mọi cập nhật đoạn đều giống nhau.

## 11. Kiểm thử theo từng biên và tác động

### 11.1. Các ca độc lập

| Mảng đầu | Cập nhật | Mảng cuối | Điều cần kiểm tra |
|---|---|---|---|
| `[5]` | Không có | `[5]` | m=0, khôi phục đúng dữ liệu gốc |
| `[5]` | `[1,1]` cộng −2 | `[3]` | Một phần tử và ô n+1 |
| `[0,0,0]` | `[1,3]` cộng 4 | `[4,4,4]` | Toàn dãy |
| `[0,0,0]` | `[2,2]` cộng 7 | `[0,7,0]` | Mốc kết thúc phải ở r+1 |
| `[1,2,3]` | `[1,2]` cộng 5; rồi cộng −5 vào cùng đoạn | `[1,2,3]` | Hai cập nhật triệt tiêu |
| `[0,0,0,0]` | `[1,2]` cộng 3; `[3,4]` cộng 5 | `[3,3,5,5]` | Các đoạn kề nhau nhưng không giao |
| `[0,0,0]` | `[1,3]` cộng 2 ba lần | `[6,6,6]` | Không ghi đè mốc thay vì cộng dồn |

Với giá trị lớn, có thể dùng n nhỏ và nhiều cập nhật cùng chứa một vị trí để làm tổng vượt 32 bit. Nếu dùng toàn dãy, phần tử cuối biết trước bằng giá trị đầu cộng tổng các x, không cần bản chậm ở kích thước tối đa.

### 11.2. Bản đối chứng trực tiếp cho dữ liệu nhỏ

```python
def apply_direct(values, updates):
    result = list(values)
    for left, right, amount in updates:
        for index in range(left - 1, right):
            result[index] += amount
    return result
```

left và right nhận chỉ số từ 1, tính cả hai đầu. Vòng Python chuyển đúng sang các chỉ số left−1 tới right−1.

Tạo n nhỏ và các đoạn hợp lệ gồm một điểm, toàn mảng, trùng nhau, giao một phần và cập nhật âm. Cho bản nhanh và chậm nhận chính cùng dữ liệu; bản trực tiếp tạo bản sao để không thay mảng mà công cụ còn cần.

Nếu lệch, so vị trí đầu tiên khác và các mốc ngay trước hoặc sau vị trí ấy. Thường có thể thu ca xuống một cập nhật để tìm r hay r+1 bị ghi nhầm.

### 11.3. Các tính chất hỗ trợ kiểm tra

Với mục tiêu chỉ mảng cuối:

- Đổi thứ tự các phép cộng giữ nguyên kết quả nếu mọi phép tính nằm trong miền biểu diễn an toàn.
- Thêm một cập nhật cộng 0 không đổi kết quả.
- Thêm cộng x rồi cộng −x trên cùng đoạn không đổi kết quả cuối.
- Chia một cập nhật `[l,r]` tại t thành `[l,t]` và `[t+1,r]` cùng x giữ nguyên tác động, khi l≤t<r.

Các tính chất này chỉ là điều kiện cần. Một chương trình bỏ mọi cập nhật cũng có thể không đổi khi thêm 0, nên vẫn cần ca có kết quả cụ thể và đối chứng.

Nếu bài hỏi trạng thái ở thời điểm giữa chuỗi, hoán đổi thao tác có thể đổi các câu trả lời tại thời điểm ấy. Đừng áp tính chất của trạng thái cuối sang một hợp đồng truy vấn động khác.

## 12. Điều tra các lỗi thường gặp

| Biểu hiện | Giả thuyết cần kiểm tra |
|---|---|
| Phần tử r không nhận đủ lượng cộng | Ghi −x tại r thay vì r+1 |
| Sau r vẫn bị cộng tiếp | Quên mốc kết thúc hoặc đảo dấu sai |
| Chỉ cập nhật cuối mảng gây lỗi chạy | Không cấp phát ô n+1 |
| Mỗi kết quả bị cộng thêm đúng a ban đầu | Trộn hiệu đầy đủ với hiệu lượng cộng |
| Cập nhật sau làm mất cập nhật trước | Gán mốc thay vì dùng += hoặc −= |
| Chỉ sai với nhiều lần hoặc số lớn | Kiểu hiệu, tổng hoặc x không đủ miền |
| Bộ sau chịu tác động cũ | Vùng hiệu chưa đặt lại theo bộ hoặc phạm vi hiệu lực sai |
| TLE dù mỗi cập nhật ghi hai ô | Khôi phục lại toàn mảng sau từng cập nhật hoặc thao tác khác bị lặp |

Verdict không tự chọn một nguyên nhân trong bảng. Dùng ca hợp lệ nhỏ, đáp án trực tiếp và giá trị d tại hai mốc để xác nhận. Khi đã sửa, chạy lại ca gây lỗi và các biên liên quan, không vá riêng một đoạn cụ thể.

## 13. Bài tập tự đối chiếu

1. Với a=`[2,5,1]`, d[1..3] là gì? Tổng tiền tố d tại vị trí 2 cho giá trị hay tổng hai phần tử?
2. Vì sao cộng x vào [l,r] không làm đổi d[i] với l<i≤r?
3. Cộng 7 vào đúng vị trí 2 của mảng ba số 0 cần sửa hai ô hiệu nào?
4. Khi r=n, một vector dài n+1 đánh số từ 0 có đọc/ghi được chỉ số n+1 không?
5. Nếu delta bắt đầu toàn 0, khi khôi phục có cần cộng giá trị a ban đầu không? Nếu d đã là hiệu đầy đủ thì sao?
6. Vì sao x âm vẫn dùng cùng hai công thức cập nhật?
7. Nếu chỉ cần mảng cuối, có phải khôi phục toàn mảng sau từng thao tác không?
8. Mảng hiệu cộng đơn thuần có thực hiện đúng phép gán đoạn bằng cùng công thức không?
9. Nếu sau khôi phục cần tổng cả mảng cuối, kiểu đủ cho từng phần tử có luôn đủ cho tổng mới không?

### Gợi ý đối chiếu

1. d là `[2,3,−4]`; prefix d ở vị trí 2 bằng a[2]=5, không phải tổng a[1]+a[2]=7.
2. Hai phần tử a[i] và a[i−1] đều tăng x nên hiệu không đổi.
3. d[2]+=7, d[3]−=7.
4. Không. Các chỉ số thật của vector ấy là 0..n; cần n+2 ô hoặc một nhánh chỉ ghi khi r<n.
5. Delta chỉ giữ lượng cộng nên cần cộng a[i]. Hiệu đầy đủ đã chứa a qua tổng dồn nên không cộng lại.
6. Dấu của x tự biểu diễn tăng hoặc giảm; mốc −x hủy đúng tác động sau r.
7. Không. Trì hoãn tới cuối là nguồn giảm thời gian từ theo tổng chiều dài đoạn về O(n+m).
8. Không. Gán phụ thuộc trạng thái và thứ tự, không gộp như cộng bằng hai mốc cố định ấy.
9. Không. Tổng thêm một tầng có thể lớn hơn n lần độ lớn phần tử; phải tính lại cận và kiểu trung gian.

Mảng hiệu hiệu quả khi bạn ghi đúng nơi tác động bắt đầu và kết thúc, rồi khôi phục một lần theo nhu cầu đầu ra. Hãy giữ rõ ý nghĩa d, quy ước hai đầu đoạn và ô sau cuối; từ đó kiểm tra số học và các ca biên để cài đặt bảo toàn đúng phép cộng hàng loạt.