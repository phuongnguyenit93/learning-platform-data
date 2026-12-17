# Sử dụng nguyên lý bao hàm loại trừ và nguyên lý ngăn kéo

Trong bài đếm, cộng số lượng từng nhóm có thể đếm một đối tượng nhiều lần nếu các nhóm giao nhau. Trong bài chứng minh tồn tại, đôi khi không cần đếm chính xác mọi cấu hình: chỉ cần chỉ ra số đối tượng lớn hơn sức chứa của các nhóm.

Hai công cụ tương ứng là **nguyên lý bao hàm–loại trừ** và **nguyên lý ngăn kéo**. Công cụ đầu sửa số lần đếm khi nhiều điều kiện có thể đồng thời xảy ra. Công cụ sau biến việc phân loại vào ít trạng thái thành một bảo đảm có trùng lặp hoặc có nhóm đủ lớn.

Bài học trình bày mô hình, chứng minh, hai chương trình C++17 và cách tự kiểm tra trong giới hạn thời gian, bộ nhớ. Ví dụ bao hàm–loại trừ đếm số chia hết cho ít nhất một số cho trước; ví dụ ngăn kéo tìm một đoạn liên tiếp có tổng chia hết cho n.

## 1. Xác định câu hỏi trước khi chọn nguyên lý

Ba câu hỏi sau khác nhau:

~~~text
Có bao nhiêu đối tượng thỏa ít nhất một điều kiện?
Có chắc tồn tại hai đối tượng cùng một loại không?
Hãy tìm ra một cặp hoặc một cấu hình được bảo đảm tồn tại.
~~~

Bao hàm–loại trừ thường trả lời câu đầu bằng một tổng các giao. Ngăn kéo thường trả lời câu thứ hai bằng cách chọn đối tượng và ngăn. Để giải câu thứ ba, còn cần lưu thông tin đủ để khôi phục một chứng cứ.

Ví dụ biết có hai tổng tiền tố cùng phần dư chưa tự in được chỉ số đoạn. Khi cài đặt, ta lưu chỉ số đầu tiên của mỗi phần dư để biến chứng minh thành thuật toán.

### 1.1. Tập vũ trụ và các tập điều kiện

Gọi U là tập mọi đối tượng đang xét, A_i là tập thỏa điều kiện thứ i.

~~~text
A_1 ∪ A_2: thỏa ít nhất một trong hai điều kiện
A_1 ∩ A_2: đồng thời thỏa cả hai
U \ (A_1 ∪ A_2): không thỏa điều kiện nào
~~~

Một phần tử của giao A_1∩A_2 là một đối tượng, không phải hai đối tượng. Sai sót thường xảy ra khi đếm số lần điều kiện đúng thay vì số đối tượng có ít nhất một điều kiện đúng.

Nếu đề hỏi đúng một điều kiện, không dùng ngay công thức đếm hợp. Đối tượng nằm trong nhiều tập vẫn thuộc hợp nhưng không thuộc tập “đúng một”.

### 1.2. Đếm và bảo đảm tồn tại không thay thế nhau

Nếu ngăn kéo cho biết có ít nhất hai phần tử cùng phần dư, ta chưa biết tổng số cặp cùng phần dư. Số cặp có thể rất khác nhau giữa các input.

Nếu bao hàm–loại trừ cho kết quả dương, điều đó chứng minh có đối tượng hợp lệ. Nhưng tính một tổng với 2^k số hạng có thể là công việc không cần thiết nếu mục tiêu chỉ là một chứng minh đơn giản.

Chọn công cụ theo đại lượng đề yêu cầu, không theo một từ khóa xuất hiện trong đề.

## 2. Bao hàm–loại trừ với hai và ba tập

### 2.1. Hai tập

Với hai tập hữu hạn A,B:

~~~text
|A∪B| = |A|+|B|-|A∩B|
~~~

Mỗi phần tử chỉ ở A hoặc chỉ ở B được tính một lần trong hai số hạng đầu. Mỗi phần tử trong giao bị tính hai lần; trừ giao một lần đưa số lần tính về một.

Ví dụ U là các số nguyên 1..30:

~~~text
A: chia hết cho 4, có 7 số
B: chia hết cho 6, có 5 số
A∩B: chia hết cho lcm(4,6)=12, có 2 số
~~~

Do đó:

~~~text
|A∪B|=7+5-2=10
~~~

Các số thỏa là:

~~~text
4,6,8,12,16,18,20,24,28,30
~~~

Không thay giao bằng “chia hết cho 4×6=24”: giao cần các bội của 12, gồm cả 12. Tích chỉ bằng LCM khi các số nguyên tố cùng nhau.

### 2.2. Ba tập

Với A,B,C:

~~~text
|A∪B∪C|
= |A|+|B|+|C|
  -|A∩B|-|A∩C|-|B∩C|
  +|A∩B∩C|
~~~

Một phần tử nằm trong cả ba tập có đóng góp:

~~~text
+3 từ ba tập riêng
-3 từ ba giao đôi
+1 từ giao ba
tổng = 1
~~~

Nếu chỉ cộng tập riêng rồi trừ giao đôi, phần tử này có đóng góp 0 và bị bỏ sót. Vì thế phải cộng lại giao ba.

Một phần tử chỉ nằm trong đúng hai tập có đóng góp 2−1=1, không xuất hiện trong giao ba.

### 2.3. Giao đôi bao gồm cả phần giao ba

A∩B có nghĩa đồng thời thuộc A và B, bất kể có thuộc C hay không. Không tự biến |A∩B| thành số phần tử “chỉ thuộc A và B, không thuộc C”.

Nếu dữ liệu cho “đúng hai nhóm” thay vì “giao hai nhóm”, cần chuyển về đúng đại lượng trước khi đưa vào công thức. Trộn hai cách hiểu làm việc cộng lại giao ba sai.

### 2.4. Ví dụ số chia hết

Đếm số trong 1..30 chia hết cho ít nhất một trong 2,3,5:

~~~text
tập riêng:
floor(30/2)+floor(30/3)+floor(30/5)
=15+10+6=31

giao đôi:
floor(30/6)+floor(30/10)+floor(30/15)
=5+3+2=10

giao ba:
floor(30/30)=1

đáp án=31-10+1=22
~~~

Có 30−22=8 số không chia hết cho cả ba số đã cho. Phần bù phải lấy trong cùng U=1..30.

Ở đây 2,3,5 là nguyên tố khác nhau nên LCM của mỗi tập con bằng tích. Điều này không đúng cho danh sách số dương tổng quát.

## 3. Công thức cho k tập và vì sao dấu luân phiên đúng

Với một tập chỉ số S không rỗng, đặt:

~~~text
I(S) = số phần tử thuộc tất cả A_i với i trong S
~~~

Khi đó:

~~~text
|A_1∪...∪A_k|
= Σ trên mọi S không rỗng của (-1)^(|S|+1) I(S)
~~~

Nói theo kích thước tập con:

~~~text
chọn 1 tập: cộng
chọn 2 tập: trừ
chọn 3 tập: cộng
chọn 4 tập: trừ
...
~~~

Có 2^k−1 tập con không rỗng. Công thức và lập luận theo số lần xuất hiện của một phần tử được trình bày trong [CP-Algorithms — The Inclusion-Exclusion Principle](https://cp-algorithms.com/combinatorics/inclusion-exclusion.html).

### 3.1. Kiểm tra đóng góp của một phần tử

Giả sử một phần tử x thuộc đúng t tập trong k tập.

- Chọn một trong t tập chứa x: có t số hạng cộng x.
- Chọn hai trong t tập đó: có C(t,2) số hạng trừ x.
- Chọn ba: có C(t,3) số hạng cộng x.
- Tiếp tục tới khi chọn cả t tập.

Tổng hệ số của x:

~~~text
C(t,1)-C(t,2)+C(t,3)-...+(-1)^(t+1)C(t,t)
~~~

Khai triển (1−1)^t=0 khi t>=1 cho thấy tổng này bằng 1. Nếu x không thuộc tập nào, không có số hạng không rỗng nào chứa x, đóng góp bằng 0.

Vì vậy công thức giữ đúng mỗi phần tử của hợp một lần.

C(t,j) ở đây chỉ là số cách chọn j tập trong t tập. Khi cài đặt duyệt từng tập con, không nhất thiết cần tính các hệ số C(t,j) riêng.

### 3.2. Đếm không thuộc tập nào

Nếu cần đối tượng không thỏa bất kỳ điều kiện nào:

~~~text
good = |U|-|A_1∪...∪A_k|
~~~

Có thể viết gộp:

~~~text
good = |U|
       - tổng các tập riêng
       + tổng các giao đôi
       - tổng các giao ba
       + ...
~~~

Cách nhìn khác là cho cả tập con rỗng vào tổng, với giao của 0 điều kiện được hiểu là U. Dấu của tập con rỗng là dấu cộng.

Phải giữ nhất quán đang tính hợp các tập “xấu” hay số đối tượng tránh mọi tập xấu. Hai biểu thức có dấu đầu khác nhau.

### 3.3. Không áp công thức khi không biết giao

Chỉ biết |A_1|,...,|A_k| thường không đủ xác định số phần tử của hợp. Các tập có thể rời nhau, trùng nhau hoặc chồng lấp ở nhiều mức.

Bao hàm–loại trừ có ích khi giao của một tập con điều kiện **dễ đếm**. Ví dụ số chia hết biến giao thành LCM; một số bài chuỗi biến giao thành việc cấm một nhóm ký tự.

Nếu tính mỗi giao vẫn cần duyệt mọi đối tượng trong U, công thức chưa chắc làm bài nhanh hơn.

### 3.4. Số điều kiện mới là chiều gây tăng theo hàm mũ

N có thể tới 10^18 nhưng k=20 vẫn có khoảng một triệu tập con. Ngược lại, k=60 làm duyệt 2^k không khả thi, dù N nhỏ hơn nhiều.

Nếu mỗi tập con cần duyệt cả k điều kiện, thời gian thường O(k2^k), chưa tính chi phí đếm giao. Có thể tái sử dụng dữ liệu hoặc duyệt DFS để giảm công việc lặp.

Một công thức toán học đúng không tự bảo đảm cài đặt phù hợp giới hạn thời gian.

## 4. Bài mẫu bao hàm–loại trừ: chia hết cho ít nhất một số

### 4.1. Đề mẫu

Input:

~~~text
N k
a1 a2 ... ak
~~~

với:

~~~text
0<=N<=10^18
0<=k<=20
1<=ai<=10^18
~~~

Đếm số nguyên x trong 1..N chia hết cho ít nhất một ai. Các ai không bắt buộc nguyên tố, khác nhau hoặc nhỏ hơn N.

Với N=0, khoảng rỗng. Với k=0, không có điều kiện nào để thỏa, nên đáp án bằng 0.

### 4.2. Chuyển giao thành LCM

Đặt:

~~~text
A_i={x trong 1..N: ai chia x}
~~~

Với một tập con S:

~~~text
x thuộc mọi A_i, i trong S
<=> x chia hết cho L=lcm(ai với i trong S)
~~~

Số lượng:

~~~text
I(S)=floor(N/L)
~~~

Nếu L>N, giao rỗng trong khoảng 1..N nên đóng góp bằng 0. Không cần tính chính xác một L khổng lồ chỉ để biết nó vượt N.

### 4.3. Chặn trước phép nhân LCM

Cập nhật L với a:

~~~text
g=gcd(L,a)
factor=a/g
newLcm=L×factor
~~~

Ngay cả biểu thức L/g×a có giảm một thừa số trước vẫn có thể tràn. Trong miền mẫu, chỉ giữ newLcm khi không vượt N.

Kiểm tra bằng chia trước:

~~~text
nếu L>N/factor:
    newLcm>N, bỏ nhánh
ngược lại:
    newLcm=L×factor, chắc chắn <=N
~~~

factor>=1 vì ai dương, nên không chia cho 0.

Nếu LCM của một tập đã vượt N, thêm điều kiện chia hết khác không thể làm LCM giảm. Do đó có thể bỏ cả nhánh tập con mở rộng từ tập ấy.

Không dựng newLcm bằng một phép nhân có thể tràn rồi mới so với N; khi so sánh, giá trị đã sai.

### 4.4. Duyệt chỉ số tăng dần

DFS giữ:

~~~text
start: chỉ được chọn chỉ số từ start trở đi
L: LCM của các số đã chọn
add: dấu của số hạng khi chọn thêm một số
~~~

Bắt đầu với L=1, add=true. Chọn chỉ số i, tính LCM mới, cộng hoặc trừ floor(N/newLcm), rồi mở rộng bằng các chỉ số >i với dấu đảo.

Mỗi tập con được tạo đúng một lần theo thứ tự chỉ số tăng. Không tạo thêm các hoán vị như {a,b} và {b,a}.

Với danh sách lặp giá trị, tập con chỉ số vẫn khác nhau; công thức bao hàm–loại trừ còn đúng ngay cả khi các tập điều kiện trùng nhau. Có thể bỏ lặp để giảm số nhánh, nhưng không bắt buộc cho tính đúng.

### 4.5. Kiểu của tổng trung gian

Đáp án cuối thuộc [0,N], vừa int64_t trong miền mẫu. Nhưng không nên suy rằng mọi tổng cộng/trừ từng số hạng đều thuộc khoảng này.

Có nhiều nhất 2^20−1 số hạng, mỗi số hạng không vượt 10^18. Tổng độ lớn các số hạng nhỏ hơn:

~~~text
2^20×10^18 < 1.1×10^24
~~~

Mã dùng __int128 có dấu cho biến tích lũy, đủ rộng cho chặn này. Chỉ ép về int64_t khi công thức đã hoàn tất và đáp án được bảo đảm <=N.

__int128 là kiểu mở rộng được hỗ trợ trong một số môi trường GNU C++, không phải kiểu bắt buộc của chuẩn C++17. Nếu môi trường không hỗ trợ, cần một phương án tích lũy khác với chặn đã chứng minh; không tự thay bằng kiểu hẹp hơn.


## 5. C++17: đếm hợp các tập chia hết

### 5.1. Mã nguồn

Chương trình dùng định dạng và miền input ở mục 4.1, cần môi trường có __int128.

~~~cpp
#include <cstdint>
#include <functional>
#include <iostream>
#include <numeric>
#include <vector>
using namespace std;

using i64 = int64_t;
using i128 = __int128;

i64 countMultiples(i64 n, const vector<i64>& divisors) {
    const int k = static_cast<int>(divisors.size());
    i128 answer = 0;

    function<void(int, i64, bool)> dfs =
        [&](int start, i64 currentLcm, bool add) {
            for (int i = start; i < k; ++i) {
                i64 g = gcd(currentLcm, divisors[i]);
                i64 factor = divisors[i] / g;

                // factor>=1. Khong nhan neu LCM moi vuot n.
                if (currentLcm > n / factor) {
                    continue;
                }

                i64 nextLcm = currentLcm * factor;
                i128 term = n / nextLcm;

                if (add) {
                    answer += term;
                } else {
                    answer -= term;
                }

                dfs(i + 1, nextLcm, !add);
            }
        };

    dfs(0, 1, true);
    return static_cast<i64>(answer);
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    i64 n;
    int k;
    if (!(cin >> n >> k)) {
        return 0;
    }

    vector<i64> divisors(k);
    for (i64& value : divisors) {
        cin >> value;
    }

    cout << countMultiples(n, divisors) << '\n';
}
~~~

Input:

~~~text
30 3
2 3 5
~~~

Output kỳ vọng:

~~~text
22
~~~

Input khác:

~~~text
30 2
4 6
~~~

Output kỳ vọng:

~~~text
10
~~~

Mã không giả định các ai nguyên tố. Nó dùng LCM nên giữ đúng giao cả khi ai có thừa số chung.

### 5.2. Dấu trong DFS

Lời gọi đầu mang add=true:

~~~text
chọn phần tử đầu của tập con: cộng
chọn thêm phần tử thứ hai: trừ
chọn thêm phần tử thứ ba: cộng
~~~

dfs(i+1,...) chỉ mở rộng sau i, nên tập con có thứ tự chỉ số duy nhất. Bắt đầu bằng dấu trừ sẽ tính âm của hợp, không phải phần bù; phần bù còn cần cộng |U|.

Khi một lựa chọn làm LCM>N, continue bỏ các tập con chứa toàn bộ tiền tố hiện tại cộng với lựa chọn ấy. Những tập con cùng tiền tố nhưng chọn một chỉ số khác vẫn được xét ở vòng for.

### 5.3. Độ phức tạp

Không cắt nhánh, số tập con không rỗng là 2^k−1. Mỗi tập con được tạo từ một tập cha và thực hiện một gcd cùng vài phép số học.

Với A là một chặn cho N và ai, có thể viết:

~~~text
thời gian O(2^k log A) theo chặn Euclid cho gcd
bộ nhớ phụ O(k) cho ngăn xếp đệ quy
~~~

Danh sách input cũng chiếm O(k). Không cấp mảng tới N.

Cắt nhánh có thể giảm thời gian trên nhiều dữ liệu nhưng chặn xấu nhất vẫn theo 2^k. Nếu k tăng tới 40 hoặc 60, không thể giữ nguyên cách này chỉ bằng tối ưu vài phép tính.

Các output trong bài là kết quả kỳ vọng để tự kiểm; bài không tuyên bố đã biên dịch hoặc chạy chương trình.

### 5.4. Bỏ điều kiện thừa để giảm số tập

Với bài đếm “chia hết cho ít nhất một số”:

- Hai ai bằng nhau tạo cùng một tập, có thể bỏ bản lặp.
- Nếu b chia hết cho a đã giữ, mọi bội của b đều là bội của a; điều kiện b có thể bỏ.
- Nếu có ai=1, mọi số trong 1..N đều thỏa, có thể trả N.
- Nếu ai>N, tập tương ứng rỗng, có thể bỏ.

Ví dụ {2,3,6,12} có thể rút còn {2,3} vì các bội của 6 và 12 đã thuộc tập bội của 2.

Đây là tối ưu cho hợp các tập chia hết. Nếu đề hỏi “chia hết cho đúng hai giá trị trong danh sách”, việc bỏ lặp hoặc bỏ điều kiện bị chứa có thể đổi ý nghĩa đếm. Không áp tiền xử lý ngoài đúng phạm vi đã chứng minh.

Mã mẫu giữ nguyên danh sách để thể hiện bao hàm–loại trừ tổng quát; các điều kiện trùng hoặc bị chứa vẫn được xử lý đúng.

## 6. Một ứng dụng khác: phải có đủ các ký tự

Đếm chuỗi dài n trên {A,B,C}, mỗi ký tự xuất hiện ít nhất một lần. Cho phép lặp, n>=1.

Tập vũ trụ có 3^n chuỗi. Đặt các tập xấu:

~~~text
X_A: không có A
X_B: không có B
X_C: không có C
~~~

Mỗi tập riêng dùng hai ký tự, có 2^n chuỗi. Mỗi giao đôi chỉ còn một ký tự, có 1 chuỗi. Giao cả ba không có chuỗi nào khi n>=1.

Vậy số chuỗi có đủ A,B,C:

~~~text
3^n - (3×2^n-3)
= 3^n-3×2^n+3
~~~

Ví dụ:

~~~text
n=1: 3-6+3=0
n=2: 9-12+3=0
n=3: 27-24+3=6
n=4: 81-48+3=36
~~~

Với n=3, sáu chuỗi là các hoán vị của A,B,C, là một đối chiếu đơn giản.

n=0 cần xử lý riêng: chỉ có chuỗi rỗng và nó không chứa đủ ba ký tự, nên đáp án là 0. Nếu áp công thức rút gọn cho n=0 sẽ ra 1, vì lúc đó giao cả ba tập xấu có một chuỗi rỗng, không còn bằng 0.

Trường hợp biên này cho thấy không được bỏ một số hạng giao dựa trên một giả định rồi quên miền giả định.

Khi tính modulo, dùng lũy thừa modulo và chuẩn hóa phép trừ nhiều hạng. Biểu thức a−b+c có thể cần chuẩn hóa sau từng bước; số lần cộng modulus phải đủ theo chặn, không chỉ nhìn phần dư cuối.

## 7. Nguyên lý ngăn kéo: chọn đối tượng và ngăn

### 7.1. Dạng cơ bản

Nếu có N đối tượng được đặt vào k ngăn, mỗi đối tượng thuộc đúng một ngăn, và:

~~~text
N>k
~~~

thì có ít nhất một ngăn chứa ít nhất hai đối tượng.

Chứng minh phản chứng: nếu mỗi ngăn có nhiều nhất một đối tượng, tổng có nhiều nhất k đối tượng, trái với N>k.

Đối tượng và ngăn không cần là vật chứa thực. Ngăn có thể là:

~~~text
phần dư modulo m
giá trị sau một phép biến đổi
màu hoặc loại
ô trong một phân hoạch hình học
trạng thái kết thúc của một tiền tố
~~~

Cách diễn đạt bằng ánh xạ là: một hàm từ tập hữu hạn lớn hơn sang tập nhỏ hơn không thể là đơn ánh. [UBC — Finite sets](https://personal.math.ubc.ca/~PLP/book/chap_cardinality-3.html) trình bày nguyên lý dưới cách nhìn này.

### 7.2. Bốn thành phần của một lời giải

Một chứng minh ngăn kéo cần nêu rõ:

1. Đối tượng là gì?
2. Có bao nhiêu đối tượng?
3. Ngăn là gì và có bao nhiêu ngăn?
4. Hai đối tượng cùng ngăn đem lại tính chất cần tìm như thế nào?

Chỉ viết “theo nguyên lý ngăn kéo, có hai phần tử bằng nhau” là chưa đủ nếu chưa chỉ ra đang phân loại theo thuộc tính nào.

Một cặp có cùng phần dư không nhất thiết bằng giá trị; điều suy ra là hiệu của chúng chia hết cho modulus. Bước dịch từ cùng ngăn sang mục tiêu toán học là phần không thể bỏ.

### 7.3. Bất đẳng thức phải là nghiêm

N=k chưa bảo đảm có hai đối tượng cùng ngăn. Có thể mỗi ngăn chứa đúng một đối tượng.

Ví dụ có m số nguyên thì m phần dư modulo m có thể đều khác nhau. Thêm số thứ m+1 mới buộc trùng phần dư.

Nếu input cụ thể có cấu trúc thêm, có thể vẫn bảo đảm trùng với ít đối tượng hơn; nhưng phải dùng cấu trúc đó, không phải chỉ nguyên lý dạng N>k.

### 7.4. Ngăn phải phủ được các đối tượng

Mỗi đối tượng cần được gán vào một ngăn hợp lệ. Nếu có đối tượng nằm ngoài mọi ngăn, số lượng N không thể dùng nguyên xi.

Nếu các nhóm chồng nhau, có thể quy định một cách gán duy nhất, nhưng phải giữ tính chất “cùng ngăn” cần dùng. Trong bài hình học, quy ước biên của các ô giúp tránh gán không rõ ràng.

Không cần mọi ngăn đều được dùng. Có ngăn rỗng chỉ làm việc có ngăn đông dễ xảy ra hơn.

## 8. Dạng tổng quát và ngưỡng bảo đảm

### 8.1. Có ngăn chứa ít nhất ceil(N/k) đối tượng

Với N>=0, k>=1:

~~~text
tồn tại ngăn chứa ít nhất ceil(N/k) đối tượng
~~~

Nếu mọi ngăn đều chứa ít hơn ceil(N/k), tổng số đối tượng sẽ nhỏ hơn N. Đây là phiên bản định lượng của việc một nhóm ít nhất lớn bằng trung bình.

Ví dụ 25 người được phân theo 12 tháng sinh:

~~~text
ceil(25/12)=3
~~~

Có ít nhất một tháng với ít nhất 3 người. Điều này không nói mọi tháng có 3 người, cũng không nói có một tháng với đúng 3 người.

Khi tính trần bằng số nguyên không âm, có thể dùng:

~~~text
N/k + (N%k != 0)
~~~

Cách này tránh cộng N+k−1 có thể tràn khi N,k gần giới hạn kiểu. k=0 không thuộc điều kiện.

### 8.2. Muốn bảo đảm có t đối tượng cùng ngăn

Với k>=1, t>=1, nếu:

~~~text
N>k(t-1)
~~~

thì có một ngăn chứa ít nhất t đối tượng.

Số lượng nhỏ nhất theo mô hình k ngăn không có ràng buộc thêm là:

~~~text
k(t-1)+1
~~~

Vì với k(t−1) đối tượng vẫn có thể đặt đúng t−1 vào mỗi ngăn, chưa có ngăn nào đạt t. Thêm một đối tượng buộc vượt ngưỡng ở một ngăn.

Ví dụ cần bảo đảm 3 người cùng tháng sinh:

~~~text
12×(3-1)+1=25
~~~

24 người có thể phân hai người mỗi tháng nên chưa đủ bảo đảm.

Khi đề hỏi số nhỏ nhất, lời giải cần cả hai phần:

~~~text
mức đề xuất đủ để bảo đảm
mức ít hơn chưa đủ, bằng một cấu hình đối chứng
~~~

Chỉ chứng minh mức đề xuất đủ chưa chứng minh nó nhỏ nhất.

### 8.3. Sức chứa các ngăn khác nhau

Nếu ngăn i được phép có nhiều nhất c_i đối tượng để tránh điều cần tìm, thì tránh được chỉ khi:

~~~text
N<=c_1+c_2+...+c_k
~~~

Do đó:

~~~text
N>Σc_i
~~~

buộc có ít nhất một ngăn vượt sức chứa c_i của chính nó.

Ví dụ ba loại có các ngưỡng cần đạt lần lượt là 3,4,2. Để chưa đạt bất kỳ ngưỡng nào, nhiều nhất có:

~~~text
2+3+1=6 đối tượng
~~~

7 đối tượng buộc một loại đạt ngưỡng tương ứng, nếu mỗi đối tượng luôn thuộc một trong ba loại.

Không thay các sức chứa khác nhau bằng một trung bình rồi kết luận ngưỡng của từng loại đã được đạt. Lập luận tổng sức chứa giữ đúng từng giới hạn.

### 8.4. Ngăn kéo cho bảo đảm, không cho xác suất

“Trong N đối tượng có ít nhất một cặp cùng loại” là phát biểu đúng với mọi cách phân bố thỏa mô hình. Nó khác với xác suất có cặp cùng loại khi các loại được chọn ngẫu nhiên.

Một cặp trùng có thể xuất hiện trước ngưỡng bảo đảm. Ngưỡng bảo đảm không phải số lượng nhỏ nhất mà việc trùng có thể xảy ra, cũng không phải kỳ vọng của lần trùng đầu tiên.


## 9. Từ phần dư tới đoạn có tổng chia hết

### 9.1. Bài toán tồn tại

Cho n số nguyên a_1,...,a_n với n>=1. Chứng minh tồn tại một đoạn liên tiếp không rỗng có tổng chia hết cho n.

Các số có thể âm, bằng 0 hoặc dương. Không cần mọi phần tử đều dương.

Đặt tổng tiền tố:

~~~text
P_0=0
P_i=a_1+...+a_i, với 1<=i<=n
~~~

Tổng đoạn từ l tới r:

~~~text
a_l+...+a_r=P_r-P_(l-1)
~~~

Xét n+1 đối tượng là các tiền tố P_0,...,P_n. Ngăn là n phần dư 0,1,...,n−1 modulo n.

Theo ngăn kéo, có hai chỉ số j<i cùng phần dư:

~~~text
P_i≡P_j (mod n)
=> P_i-P_j≡0 (mod n)
~~~

Đoạn j+1..i có tổng chia hết cho n. Vì j<i nên đoạn không rỗng.

### 9.2. Tiền tố rỗng là một đối tượng cần thiết

Nếu chỉ xét P_1,...,P_n, ta có n đối tượng vào n ngăn và chưa thể áp dụng N>k.

P_0=0 còn giúp tìm đoạn bắt đầu ở vị trí 1: nếu P_i chia hết n, nó cùng phần dư với P_0.

Ví dụ n=4, dãy 1,1,1,1. Các phần dư của P_1..P_4 là 1,2,3,0, không có cặp trùng giữa bốn tiền tố ấy. Thêm P_0 phần dư 0 cho đoạn 1..4.

Một cách chứng minh tương đương là: nếu có tiền tố chia hết n thì xong; nếu không, n tiền tố P_1..P_n chỉ rơi vào n−1 phần dư khác 0 nên có hai tiền tố trùng. Dùng P_0 làm chứng minh và cài đặt thống nhất hơn.

### 9.3. Khôi phục đoạn bằng chỉ số đã gặp

Lưu:

~~~text
first[r] = chỉ số tiền tố đầu tiên có phần dư r
~~~

Khởi tạo:

~~~text
first[0]=0
các phần dư còn lại chưa gặp
~~~

Khi xử lý tiền tố P_i có phần dư r:

~~~text
nếu first[r] đã có:
    đoạn first[r]+1 .. i là đáp án
ngược lại:
    first[r]=i
~~~

Duyệt chỉ số tăng bảo đảm chỉ số đã lưu nhỏ hơn i. Không so tiền tố với chính nó rồi tạo đoạn rỗng.

Lưu một chỉ số là đủ khi chỉ cần tìm một đoạn. Nếu đề yêu cầu đoạn ngắn nhất, dài nhất hoặc đếm mọi đoạn, thông tin cần giữ có thể khác.

### 9.4. Không cần cộng tổng tiền tố nguyên đầy đủ

Nếu |a_i|<=10^18 và n<=200 000, tổng tiền tố có thể vượt int64_t.

Chỉ cần giữ phần dư:

~~~text
contribution = a_i mod n, chuẩn hóa về [0,n-1]
residue = (residue+contribution) mod n
~~~

Hai số hạng trong phép cộng đều <n, nên tổng <2n. Điều này tránh việc dựng P_i có thể quá lớn.

Trong C++, phần dư của số âm có thể âm. Chuẩn hóa:

~~~cpp
i64 contribution = value % n;
if (contribution < 0) {
    contribution += n;
}
~~~

Sau đó mới dùng làm chỉ số mảng. Không dùng một phần dư âm để truy cập vector.

## 10. C++17: tìm một đoạn được bảo đảm tồn tại

### 10.1. Đề mẫu

Input:

~~~text
n
a1 a2 ... an
~~~

với:

~~~text
1<=n<=200 000
-10^18<=ai<=10^18
~~~

In hai chỉ số l,r, đánh số từ 1, sao cho:

~~~text
1<=l<=r<=n
tổng a_l..a_r chia hết cho n
~~~

Chỉ cần in một đáp án. Theo chứng minh ngăn kéo, input hợp lệ luôn có ít nhất một đoạn như vậy.

### 10.2. Mã nguồn

~~~cpp
#include <cstdint>
#include <iostream>
#include <utility>
#include <vector>
using namespace std;

using i64 = int64_t;

pair<int, int> findDivisibleSegment(
    const vector<i64>& values
) {
    const int n = static_cast<int>(values.size());
    // Tien dieu kien: n>=1.

    vector<int> first(n, -1);
    first[0] = 0;
    i64 residue = 0;

    for (int i = 1; i <= n; ++i) {
        i64 contribution = values[i - 1] % n;
        if (contribution < 0) {
            contribution += n;
        }

        residue = (residue + contribution) % n;
        int r = static_cast<int>(residue);

        if (first[r] != -1) {
            return {first[r] + 1, i};
        }

        first[r] = i;
    }

    // Khong xay ra voi input thoa tien dieu kien.
    return {-1, -1};
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    if (!(cin >> n)) {
        return 0;
    }

    vector<i64> values(n);
    for (i64& value : values) {
        cin >> value;
    }

    auto [left, right] = findDivisibleSegment(values);
    cout << left << ' ' << right << '\n';
}
~~~

Input:

~~~text
5
3 1 2 7 4
~~~

Một output kỳ vọng của chương trình:

~~~text
2 4
~~~

Đoạn đó có tổng 1+2+7=10, chia hết cho 5. Các phần dư tiền tố lần lượt là:

~~~text
chỉ số:  0 1 2 3 4 5
phần dư: 0 3 4 1 3 2
~~~

Lần lặp đầu tiên gặp lại phần dư là ở chỉ số 4; trước đó phần dư 3 được lưu tại chỉ số 1. Vì vậy chương trình trả đoạn 2..4.

Input khác:

~~~text
4
-2 1 1 6
~~~

Output kỳ vọng:

~~~text
1 3
~~~

Tổng đoạn bằng 0, và 0 chia hết cho 4. Chuẩn hóa phần dư giúp giá trị âm được xử lý cùng mô hình.

### 10.3. Tính đúng và giới hạn

Mỗi residue luôn bằng P_i modulo n dù không giữ P_i nguyên đầy đủ. first chỉ lưu các chỉ số đã đi qua. Nếu trả l,r, hai tiền tố tương ứng cùng phần dư, nên hiệu chia hết n và l<=r.

Sau khi xét đủ n phần tử, có n+1 tiền tố vào n ngăn. Vì vậy phải có lần gặp lại; nhánh {-1,-1} không xảy ra với input thỏa tiền điều kiện.

Thời gian O(n), bộ nhớ O(n) cho mảng first và input. Phần dư <n, contribution<n, nên phép cộng trước %n nhỏ hơn 2n và vừa int64_t. Mỗi ai đã nằm trong miền int64_t.

Các output là kết quả kỳ vọng để tự đối chiếu. Bài không tuyên bố đã chạy chương trình.

### 10.4. Khi modulus không bằng số phần tử

Với L phần tử và modulus m>=1, vẫn có thể tìm đoạn bằng phần dư các tiền tố modulo m.

Ngăn kéo bảo đảm có đoạn khi:

~~~text
L+1>m
<=> L>=m
~~~

Nếu L<m, có thể có đoạn hoặc không; không được bảo đảm chỉ bằng số lượng tiền tố.

Ví dụ L=m−1 và mọi phần tử bằng 1: mọi đoạn không rỗng có tổng trong 1..m−1, không chia hết cho m. Đây là cấu hình cho thấy ngưỡng L>=m là cần thiết để bảo đảm trên mọi dãy trong mô hình tổng quát.

Nếu m rất lớn, cấp vector kích thước m có thể không phù hợp; có thể dùng bảng băm hoặc cấu trúc lưu các phần dư đã xuất hiện. Phải xét lại chặn bộ nhớ và thời gian theo m,L của đề.

## 11. Từ bảo đảm tồn tại tới đếm mọi đoạn

Ngăn kéo cho biết có ít nhất một cặp tiền tố trùng phần dư, nhưng để đếm mọi đoạn cần biết tần suất từng phần dư.

Nếu phần dư r xuất hiện f_r lần trong các tiền tố P_0,...,P_n, mọi cặp hai chỉ số khác nhau cùng phần dư tạo đúng một đoạn, sau khi lấy chỉ số nhỏ hơn làm đầu tiền tố.

Số đoạn:

~~~text
Σ trên r của f_r(f_r-1)/2
~~~

Có thể đếm trực tuyến: khi gặp phần dư r, có freq[r] tiền tố trước đó cùng phần dư. Mỗi tiền tố trước tạo một đoạn mới kết thúc tại vị trí hiện tại.

~~~cpp
i64 countDivisibleSegments(const vector<i64>& values) {
    const int n = static_cast<int>(values.size());
    // Tien dieu kien: 1<=n<=200000, |values[i]|<=10^18.
    vector<i64> freq(n, 0);
    freq[0] = 1;

    i64 residue = 0;
    i64 answer = 0;

    for (i64 value : values) {
        i64 contribution = value % n;
        if (contribution < 0) {
            contribution += n;
        }

        residue = (residue + contribution) % n;
        answer += freq[residue];
        ++freq[residue];
    }

    return answer;
}
~~~

Hàm dùng các include và kiểu i64 của chương trình mục 10. Cộng freq trước khi tăng giúp không ghép một tiền tố với chính nó.

Số đoạn tối đa là n(n+1)/2. Với n=200 000, giá trị là 20 000 100 000, vượt kiểu có dấu 32 bit và vừa int64_t. Vì thế freq và answer trong hàm dùng i64.

Đây là bước đếm bổ sung trên cấu trúc đã được ngăn kéo chỉ ra. Không được kết luận “có n+1 tiền tố, n ngăn nên có đúng một đoạn”; có thể có rất nhiều đoạn.

Ví dụ toàn bộ a_i=0 thì mọi tiền tố có phần dư 0, mọi đoạn đều thỏa.

## 12. Một số cách chọn ngăn thường gặp

### 12.1. Phần dư của các số nguyên

Trong m+1 số nguyên, có hai số cùng phần dư modulo m. Hiệu của chúng chia hết cho m.

Đối tượng là các vị trí hoặc các số được chọn; ngăn là m phần dư. Các số có thể lặp giá trị, điều này không phá chứng minh. Nếu đề đòi hai giá trị khác nhau, cần một giả định hoặc lập luận thêm; ngăn kéo chỉ cho hai đối tượng khác nhau.

### 12.2. Chẵn lẻ tọa độ

Có 5 điểm có tọa độ nguyên trong mặt phẳng. Gán mỗi điểm vào ngăn:

~~~text
(x mod2,y mod2)
~~~

Có bốn ngăn:

~~~text
(0,0),(0,1),(1,0),(1,1)
~~~

Hai điểm cùng ngăn có cả hai tọa độ cùng tính chẵn lẻ. Tổng từng tọa độ chẵn, nên trung điểm của chúng cũng có tọa độ nguyên.

Cần dùng cặp chẵn lẻ, không chỉ tổng x+y chẵn hay lẻ. Chỉ cùng chẵn lẻ của x+y chưa bảo đảm từng tọa độ có tổng chẵn.

### 12.3. Chia hình thành các ô nhỏ

Có 5 điểm trong hình vuông đơn vị [0,1]×[0,1]. Chia thành bốn ô có cạnh 1/2. Gán điểm trên biên theo một quy ước nhất quán để mỗi điểm thuộc đúng một ô.

Có hai điểm cùng ô. Khoảng cách giữa chúng không vượt đường chéo ô:

~~~text
sqrt((1/2)^2+(1/2)^2)=sqrt(2)/2
~~~

Có thể chọn:

~~~text
trái: 0<=x<1/2; phải: 1/2<=x<=1
dưới: 0<=y<1/2; trên: 1/2<=y<=1
~~~

Quy ước ấy vừa phủ hết hình vừa không gán một điểm vào hai ngăn. Mục tiêu chọn ô là khiến “cùng ô” suy ra một chặn khoảng cách.

### 12.4. Trạng thái hữu hạn và sự lặp

Một quá trình xác định có m trạng thái khả dĩ. Quan sát m+1 trạng thái liên tiếp thì có hai lần quan sát cùng trạng thái.

Nếu bước chuyển chỉ phụ thuộc trạng thái hiện tại, hai lần cùng trạng thái có cùng diễn biến tương lai, nên có cấu trúc chu trình. Nếu bước chuyển còn phụ thuộc thời gian hoặc dữ liệu chưa có trong trạng thái, phải đưa phần thông tin cần thiết đó vào trạng thái trước.

Ngăn kéo chứng minh sự lặp; cách tìm chu trình có thể dùng bảng vị trí hoặc một thuật toán khác tùy giới hạn bộ nhớ.

## 13. Chọn nguyên lý theo bài toán

| Dấu hiệu | Hướng suy nghĩ |
|---|---|
| Đếm thỏa ít nhất một trong ít điều kiện | Mô hình các tập, xem giao có dễ tính không |
| Đếm tránh mọi điều kiện xấu | Lấy toàn bộ trừ hợp tập xấu |
| k nhỏ nhưng vũ trụ rất lớn | Có thể duyệt 2^k giao thay vì duyệt vũ trụ |
| Phải chứng minh có cặp cùng loại | Chọn ngăn và so số lượng |
| Cần ngưỡng đủ để một nhóm có t phần tử | Chặn sức chứa mỗi ngăn trước khi đạt t |
| Cần tìm đoạn có tính chia hết | Xem tổng tiền tố và phần dư |
| Cần in chứng cứ tồn tại | Lưu chỉ số/đại diện trong ngăn |
| Cần đếm mọi cặp cùng trạng thái | Lưu tần suất, không chỉ một đại diện |

Một bài có thể dùng cả hai cách ở các phần khác nhau. Không cần ép mọi điều kiện thành giao tập nếu cách chọn ngăn đã cho cấu trúc mạnh hơn.

Điểm chung là phải mô tả quan hệ giữa đối tượng và nhóm. Bao hàm–loại trừ cho phép một đối tượng thuộc nhiều tập và sửa số lần đếm; trong ngăn kéo, ta gán mỗi đối tượng vào một ngăn để suy ra có ngăn đủ đông.


## 14. Thiết kế ca kiểm thử

### 14.1. Đếm số chia hết

| N | Danh sách a | Đáp án kỳ vọng | Mục đích |
|---:|---|---:|---|
| 0 | 2,3 | 0 | Khoảng rỗng |
| 10 | Không có số nào | 0 | Không có điều kiện |
| 10 | 1,2,5 | 10 | Có điều kiện luôn đúng |
| 5 | 7 | 0 | ai>N |
| 10 | 2,2,4 | 5 | Tập trùng và tập bị chứa |
| 12 | 4,6 | 4 | Phải dùng LCM, không dùng tích |
| 30 | 2,3,5 | 22 | Cần cộng lại giao ba |
| 30 | 4,6 | 10 | Hai số có gcd>1 |
| 10^18 | 999999999999999999, 1000000000000000000 | 2 | LCM vượt N, không được nhân tràn |

Ở dòng cuối, mỗi số chia có đúng một bội trong khoảng và hai bội khác nhau, nên đáp án là 2. Không cần biết hai số đó nguyên tố hay không.

Một bộ đối chiếu nhỏ có thể duyệt x=1..N, với N<=200, k<=8:

~~~text
count=0
với mỗi x:
    found=false
    với mỗi a:
        nếu x%a==0:
            found=true
    nếu found:
        count+=1
~~~

Chỉ tăng count một lần cho mỗi x. Nếu tăng mỗi khi gặp một a chia x, bộ kiểm tra lại mắc đúng lỗi đếm số điều kiện thay vì số đối tượng.

Các tính chất giúp kiểm thêm:

~~~text
0<=answer<=N
đổi thứ tự a không đổi đáp án
thêm một a không làm đáp án giảm
thêm bản lặp của a không đổi đáp án
thêm bội của một a đã có không đổi đáp án
tăng N lên 1 làm đáp án tăng 0 hoặc 1
~~~

Những tính chất này không thay thế oracle nhỏ, nhưng giúp khoanh lỗi dấu, bỏ nhánh và chuẩn hóa điều kiện.

### 14.2. Tìm và đếm đoạn chia hết

| Dãy | n | Một đoạn kỳ vọng của mã tìm đoạn | Số đoạn chia hết n |
|---|---:|---|---:|
| [7] | 1 | 1..1 | 1 |
| [1,1,1,1] | 4 | 1..4 | 1 |
| [0,0,0] | 3 | 1..1 | 6 |
| [-1,1] | 2 | 1..2 | 1 |
| [-2,1,1,6] | 4 | 1..3 | 2 |
| [3,1,2,7,4] | 5 | 2..4 | 1 |

Ca toàn 0 phân biệt “tìm một” với “đếm mọi”: chỉ một đoạn được in khi tìm, nhưng mọi n(n+1)/2 đoạn đều thỏa khi đếm.

Với hàm trả một đoạn, không chỉ so chuỗi output với một cặp l,r duy nhất. Một thuật toán khác có thể in đoạn khác vẫn đúng. Bộ kiểm tra cần xác minh:

~~~text
1<=l<=r<=n
tổng đoạn modulo n bằng 0
~~~

Với n nhỏ, có thể duyệt mọi l,r để đếm thật và đối chiếu hàm đếm. Nếu ai nhỏ, tổng nguyên dễ kiểm; nếu ai lớn, bộ kiểm tra cũng cần tránh tràn tổng bằng cách dùng số học đủ rộng hoặc tích lũy phần dư.

### 14.3. Ca sát ngưỡng ngăn kéo

Để kiểm tra một kết luận “luôn có”, hãy tìm cấu hình ngay dưới ngưỡng.

Ví dụ bảo đảm có 3 đối tượng cùng một trong 12 loại:

~~~text
24 đối tượng: đặt 2 vào mỗi loại, chưa có 3
25 đối tượng: không thể tránh có một loại đạt 3
~~~

Nếu một lời giải nói 24 đã đủ, cấu hình đầu là phản ví dụ.

Với đoạn tổng chia hết m:

~~~text
m-1 số 1: không có đoạn tổng chia hết m
m số 1: cả đoạn dài m là một đáp án
~~~

Ngưỡng đúng thường được hiểu rõ hơn khi có cả chứng minh và cấu hình cho thấy không thể hạ thêm trong mô hình chung.

Các bộ kiểm và ca ở đây là đề xuất cho người học tự thực hành, không phải kết quả thực thi đã được báo cáo.

## 15. Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Cộng số lượng từng tập rồi dừng | Đếm trùng phần giao | Dùng các giao với dấu luân phiên |
| Với ba tập chỉ trừ giao đôi | Bỏ mất phần giao ba | Cộng lại giao ba |
| Giao đôi được hiểu là “chỉ hai tập” | Dữ liệu không khớp công thức | Phân biệt giao và số điều kiện đúng |
| Đếm hợp nhưng dùng dấu của phần bù | Sai dấu toàn bộ mô hình | Viết rõ đang đếm tập nào |
| Duyệt cả tập con rỗng khi tính hợp mà không quy ước | Thêm nhầm | Với hợp chỉ duyệt tập con không rỗng |
| Dùng tích thay LCM cho số chia tổng quát | Bỏ nhiều số trong giao | Cập nhật LCM bằng gcd |
| Nhân rồi mới so với N | Tràn trước khi kiểm tra | Dùng phép chia để chặn trước |
| Tích lũy trong kiểu hẹp vì đáp án cuối <=N | Trung gian có thể không an toàn | Chặn tổng độ lớn hoặc dùng kiểu rộng |
| Bỏ điều kiện trùng trong bài “đúng r điều kiện” | Đổi ý nghĩa đếm | Chỉ tối ưu theo mô hình đã chứng minh |
| Dùng 2^k mà không xét k | Vượt thời gian | Tính số tập con theo ràng buộc |
| Chỉ nói “theo ngăn kéo” | Thiếu ánh xạ cần chứng minh | Nêu đối tượng, ngăn, số lượng, hệ quả |
| Dùng N=k để buộc trùng | Khẳng định quá mạnh | Cần N>k hoặc thông tin thêm |
| Kết luận mọi ngăn đều đông | Nhầm lượng từ | Nguyên lý chỉ bảo đảm ít nhất một ngăn |
| Chứng minh một ngưỡng đủ rồi gọi là nhỏ nhất | Thiếu cận dưới | Cho cấu hình ngay dưới ngưỡng |
| Quên P_0 trong tổng tiền tố | Không bảo đảm tìm đoạn từ đầu | Lưu first[0]=0 |
| Dùng phần dư âm làm chỉ số | Truy cập sai vector | Chuẩn hóa về [0,m−1] |
| Tăng tần suất trước khi cộng số cặp | Có thể tính đoạn rỗng | Chỉ ghép tiền tố hiện tại với tiền tố trước |
| Dùng tổng tiền tố nguyên trong kiểu không đủ rộng | Sai khi ai lớn | Tích lũy phần dư hoặc dùng kiểu đủ rộng |

Nếu hệ thống chấm báo Wrong Answer ở bài chia hết, hãy kiểm tra LCM, dấu và trường hợp ai trùng trước. Nếu Time Limit Exceeded, tính lại số tập con, chi phí mỗi giao và khả năng loại điều kiện thừa.

Với bài đoạn chia hết, lỗi ở đoạn từ đầu thường liên quan P_0; lỗi chỉ với số âm thường liên quan chuẩn hóa modulo. Kết quả đếm lớn bất thường có thể do ghép tiền tố với chính nó hoặc dùng tần suất sai thời điểm.

## 16. Bài tập tự luyện

Các bài độc lập. Hãy nêu mô hình và chứng minh trước khi đọc phần tự đối chiếu.

### Bài 1 — Ba tập có giao

Một tập vũ trụ U có 40 phần tử. Biết:

~~~text
|A|=18, |B|=15, |C|=12
|A∩B|=6, |A∩C|=5, |B∩C|=4
|A∩B∩C|=2
~~~

Tính số phần tử thuộc ít nhất một tập và số phần tử không thuộc tập nào. Các giao đôi bao gồm phần tử trong giao ba.

### Bài 2 — LCM không bằng tích

Đếm số trong 1..100 chia hết cho ít nhất một trong 6,10,15. Viết đầy đủ các giao đôi và giao ba bằng LCM.

Giải thích vì sao thay mọi LCM bằng tích làm sai.

### Bài 3 — Chuỗi có đủ ký tự

Tính số chuỗi dài 4 trên {A,B,C} có đủ cả ba ký tự. Sau đó giải thích riêng n=0, n=1 và n=2.

### Bài 4 — Điều kiện bị chứa

Với N=100 và danh sách {2,3,6,12,3}, hãy rút gọn danh sách cho bài đếm “chia hết cho ít nhất một số”. Tính đáp án.

Nếu đề hỏi chia hết cho đúng hai **vị trí trong danh sách gốc**, có được giữ nguyên phép rút gọn không?

### Bài 5 — Ngưỡng ngăn kéo

Có 8 loại. Cần ít nhất bao nhiêu đối tượng để bảo đảm một loại có ít nhất 5 đối tượng? Chứng minh đủ và đưa cấu hình cho thấy ít hơn một chưa đủ.

### Bài 6 — Chọn ngăn phù hợp

Chứng minh trong 5 điểm tọa độ nguyên có hai điểm có trung điểm tọa độ nguyên. Nêu rõ bốn ngăn và điều kiện trên tọa độ của hai điểm cùng ngăn.

Có đủ nếu chỉ chia ngăn theo chẵn lẻ của x+y không?

### Bài 7 — Tìm đoạn

Với dãy:

~~~text
[3,1,2,7,4]
~~~

Tính các phần dư tổng tiền tố modulo 5, kể cả tiền tố rỗng. Dùng một cặp trùng để tìm đoạn.

Giải thích vì sao cùng phần dư cho một đoạn liên tiếp chứ không chỉ một tập con bất kỳ.

### Bài 8 — Tìm một và đếm tất cả

Với n=4 và dãy toàn 0, một chương trình cần tìm một đoạn có thể dừng ở đâu? Một chương trình đếm mọi đoạn phải trả bao nhiêu?

Nêu thông tin cần lưu trong hai phiên bản.

### Bài 9 — Kiểm tra chặn LCM

Trong DFS đang có L=600 000 000 000 000 000, N=10^18 và số tiếp theo là 7. Hãy dùng gcd và phép chia để quyết định có cần dựng LCM mới hay không.

Không nhân L×7 trong kiểu hẹp rồi mới quyết định.

### Bài 10 — Tự xây bộ đối chiếu

Thiết kế hai bộ kiểm tra nhỏ:

1. Đếm số chia hết với N<=200, k<=8, ai dương có thể trùng.
2. Đếm đoạn tổng chia hết n với n<=12, ai trong [-10,10].

Bộ đầu duyệt từng số và kiểm điều kiện tồn tại. Bộ sau duyệt từng cặp l,r. Nêu các ca đặc biệt không được bỏ qua.

## 17. Tự đối chiếu

**Bài 1.**

~~~text
hợp = 18+15+12-6-5-4+2=32
không thuộc tập nào = 40-32=8
~~~

Giao ba có hệ số +1 cuối công thức để sửa việc bị trừ trong ba giao đôi.

**Bài 2.**

~~~text
tập riêng: floor(100/6)+floor(100/10)+floor(100/15)
          =16+10+6=32

ba giao đôi đều có LCM=30:
tổng giao đôi = 3×floor(100/30)=9

giao ba có LCM=30:
số lượng = 3

đáp án=32-9+3=26
~~~

Chẳng hạn lcm(6,10)=30, không phải 60. Số 30 thuộc cả hai tập nhưng không chia hết 60; dùng tích sẽ bỏ số đó khỏi phần giao.

**Bài 3.**

~~~text
n=4: 3^4-3×2^4+3=81-48+3=36
~~~

Với n=1,2 không đủ vị trí cho ba ký tự nên kết quả 0. Với n=0, chuỗi rỗng không chứa đủ ký tự, kết quả cũng 0; phải xét lại giao cả ba tập xấu nếu viết bao hàm–loại trừ trực tiếp.

**Bài 4.**

Giữ {2,3}: bỏ bản 3 lặp, bỏ 6 và 12 vì bội của chúng đã thuộc tập bội của 2.

~~~text
floor(100/2)+floor(100/3)-floor(100/6)
=50+33-16=67
~~~

Nếu đếm số điều kiện đúng theo vị trí danh sách gốc, bản lặp và các điều kiện bị chứa có ảnh hưởng, nên không được rút gọn như vậy.

**Bài 5.**

~~~text
8×(5-1)+1=33
~~~

33 đối tượng vượt tổng sức chứa 4 mỗi loại, nên có một loại đạt ít nhất 5. Với 32 đối tượng, phân 4 mỗi loại là cấu hình chưa đạt 5.

**Bài 6.**

Bốn ngăn là (x mod2,y mod2). Hai điểm cùng ngăn có tổng từng tọa độ chẵn nên chia 2 được tọa độ nguyên.

Chỉ cùng chẵn lẻ của x+y chưa đủ cho hệ quả ấy: (0,0) và (1,1) cùng có x+y chẵn, nhưng trung điểm (1/2,1/2) không có tọa độ nguyên. Cần ngăn giữ đủ hai thành phần.

**Bài 7.**

~~~text
chỉ số:  0 1 2 3 4 5
phần dư: 0 3 4 1 3 2
~~~

Hai tiền tố ở chỉ số 1 và 4 cùng dư 3, nên đoạn 2..4 có tổng 10 chia hết 5. Hiệu hai tổng tiền tố triệt tiêu đúng phần đầu chung và giữ một đoạn liên tiếp.

**Bài 8.**

Có thể trả ngay đoạn 1..1 vì tổng 0. Nếu đếm mọi đoạn:

~~~text
4×5/2=10
~~~

Tìm một chỉ cần chỉ số đại diện phần dư; đếm mọi cần tần suất các tiền tố trước. Có năm tiền tố cùng phần dư 0.

**Bài 9.**

L không chia hết cho 7: L=6×10^17 và 7 không chia 6 hoặc 10. Do đó gcd(L,7)=1, factor=7.

~~~text
floor(10^18/7)=142 857 142 857 142 857
L lớn hơn giá trị này
~~~

Vậy LCM mới>N, bỏ nhánh trước phép nhân. Không cần biểu diễn LCM để tính một đóng góp bằng 0.

**Bài 10.**

Bộ chia hết cần có N=0, k=0, ai=1, ai>N, bản lặp, số chia có thừa số chung và giao ba không rỗng. Mỗi x được tăng đáp án nhiều nhất một lần.

Bộ đoạn cần có n=1, toàn 0, toàn 1, số âm, đoạn đáp án bắt đầu ở 1 và nhiều tiền tố cùng phần dư. Mỗi cặp l,r với l<=r là một đoạn khác nhau; dùng tổng nguyên an toàn trong miền nhỏ để đối chiếu độc lập.

## 18. Tài liệu và bài luyện có hệ thống chấm

- [CP-Algorithms — The Inclusion-Exclusion Principle](https://cp-algorithms.com/combinatorics/inclusion-exclusion.html): công thức và các dạng ứng dụng khi có thể đếm giao của tập điều kiện.
- [UBC — Finite sets](https://personal.math.ubc.ca/~PLP/book/chap_cardinality-3.html): nguyên lý ngăn kéo qua ánh xạ giữa các tập hữu hạn và dạng định lượng.
- [LibreTexts — The Pigeonhole Principle](https://math.libretexts.org/Bookshelves/Combinatorics_and_Discrete_Mathematics/Combinatorics_and_Graph_Theory_(Guichard)/01:_Fundamentals/1.07:_The_Pigeonhole_Principle): các ví dụ chọn ngăn, gồm ứng dụng liên quan tổng liên tiếp.
- [CSES — Prime Multiples](https://cses.fi/problemset/task/2185/): đếm số chia hết cho ít nhất một trong tối đa 20 nguyên tố khác nhau, với N tới 10^18. Mã mẫu LCM xử lý miền số chia tổng quát hơn.
- [CSES — Subarray Divisibility](https://cses.fi/problemset/task/1662/): yêu cầu đếm mọi đoạn có tổng chia hết cho n, nên dùng tần suất phần dư; chỉ in một đoạn như chương trình mục 10 chưa đáp ứng yêu cầu của đề.
- [GCC — 128-bit integers](https://gcc.gnu.org/onlinedocs/gcc/_005f_005fint128.html): kiểm tra việc hỗ trợ kiểu mở rộng dùng cho biến tích lũy của mã bao hàm–loại trừ.

Khi áp dụng bao hàm–loại trừ, hãy viết tập điều kiện, giao của một tập con, dấu và chi phí duyệt trước khi cài đặt. Khi áp dụng ngăn kéo, hãy viết đối tượng, ngăn, bất đẳng thức số lượng và hệ quả của việc cùng ngăn.

Hai nguyên lý đều ngắn về phát biểu. Lời giải đáng tin nằm ở mô hình đúng, ràng buộc số học rõ và cách chuyển từ chứng minh sang chương trình giữ đủ thông tin.
