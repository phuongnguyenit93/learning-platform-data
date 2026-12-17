# Tìm mẫu bằng prefix function và KMP

## 1. Từ tìm chuỗi con đến tái sử dụng phần đã khớp

Cho văn bản T và mẫu P. Cần tìm mọi vị trí bắt đầu mà các ký tự liên tiếp trong T bằng đúng P.

Ví dụ:

~~~text
T = abababac
P = ababac
~~~

Mẫu xuất hiện tại vị trí 2 nếu đánh số từ 0:

~~~text
T: a b a b a b a c
       a b a b a c
~~~

Bài toán thường gặp trong lập trình thi đấu dưới nhiều hình thức: tìm một từ trong chuỗi, đếm đoạn khớp, kiểm tra mẫu xuất hiện trong dữ liệu đọc liên tiếp, hoặc tìm một dãy số con bằng đúng dãy mẫu.

Cách trực tiếp thử mọi vị trí bắt đầu rồi so mẫu từ đầu. Với:

~~~text
T = aaaaaaaaaaaaa...
P = aaaaab
~~~

mỗi lần thử có thể so gần hết mẫu rồi mới thất bại. Nếu \(n=|T|\), \(m=|P|\), thời gian tệ nhất của cách này là \(O(nm)\).

KMP khắc phục việc so lặp bằng một câu hỏi:

> Khi đã khớp j ký tự nhưng ký tự tiếp theo không khớp, phần cuối nào của đoạn đã khớp vẫn có thể làm phần đầu của một lần khớp mới?

Prefix function tiền xử lý câu trả lời chỉ từ mẫu. KMP dùng các câu trả lời đó để quét văn bản theo thứ tự, không lùi con trỏ văn bản.

Mục tiêu của bài này là hiểu và cài được:

- Prefix function cùng ý nghĩa của từng giá trị.
- Chuỗi chuyển lui khi một lần so thất bại.
- KMP tìm mọi lần xuất hiện, kể cả các lần chồng lấn.
- Các trường hợp biên, cận thời gian và cách tự kiểm tra.

## 2. Quy ước và hợp đồng đầu vào

Trong bài:

- Chỉ số bắt đầu từ 0.
- \(S[0..i]\) là đoạn từ vị trí 0 đến i, gồm cả hai đầu.
- \(S[0..k-1]\) là tiền tố độ dài k.
- Tiền tố hoặc hậu tố **thực sự** không được bằng toàn bộ chuỗi đang xét.
- So sánh ký tự là so bằng chính xác; không tự bỏ khoảng trắng hoặc đổi hoa/thường.

Một lần xuất hiện của mẫu không rỗng bắt đầu tại s khi:

\[
0\le s,\qquad s+m\le n
\]

và:

\[
T[s+k]=P[k]\quad\text{với mọi }0\le k<m.
\]

Các lần xuất hiện được phép chồng lấn. Ví dụ P = `aaa` trong T = `aaaaa` có các vị trí 0, 1, 2.

### 2.1. Mẫu rỗng cần một quy ước riêng

Có đề bảo đảm mẫu không rỗng. Có đề không nói rõ. Không truy cập `P[0]` trước khi xử lý trường hợp này.

Trong chương trình của bài, mẫu rỗng được quy ước xuất hiện tại mọi ranh giới của văn bản:

\[
0,1,\ldots,n.
\]

Có \(n+1\) lần xuất hiện. Với văn bản rỗng, vẫn có một ranh giới là 0.

Nếu đề quy định mẫu rỗng theo cách khác hoặc cấm mẫu rỗng, điều chỉnh hợp đồng đầu vào cho đúng đề. Quy ước này phải được xác định trước khi viết mã, không để việc truy cập mảng quyết định kết quả.

### 2.2. Đơn vị của một ký tự

Mã C++ dùng `std::string` và so từng phần tử `char`. Do đó chỉ số đầu ra là chỉ số byte trong chuỗi được lưu.

Với ASCII, một ký tự tương ứng một byte. Với UTF-8, một ký tự hiển thị có thể gồm nhiều byte. Nếu đề yêu cầu vị trí theo mã Unicode, cần chuyển dữ liệu thành dãy mã trước khi áp dụng cùng thuật toán.

KMP chỉ cần một dãy phần tử có phép so bằng, nên ý tưởng không phụ thuộc bảng chữ cái. Tuy nhiên, cách biểu diễn và cách tính vị trí phải khớp yêu cầu đề.

## 3. Border: tiền tố đồng thời là hậu tố

Một **border** của S là một chuỗi vừa là tiền tố vừa là hậu tố của S. Khi nói border trong định nghĩa prefix function, ta chỉ xét border thực sự.

Ví dụ:

~~~text
S = ababa
~~~

Có các border không rỗng thực sự:

~~~text
a
aba
~~~

Cả hai nằm ở đầu và cuối S:

~~~text
ababa
a   a

ababa
aba
  aba
~~~

Toàn bộ `ababa` không được tính là border thực sự. Nếu cho phép lấy toàn bộ chuỗi, câu trả lời “border dài nhất” luôn là chính chuỗi và không giúp chuyển sang một ứng viên ngắn hơn.

Độ dài 0 biểu diễn border rỗng. Nó luôn có thể dùng khi không còn border không rỗng nào.

Các border có thể chồng lên nhau về vị trí. Với `aaaa`, các độ dài border thực sự là 1, 2, 3. Không có yêu cầu hai đoạn tiền tố và hậu tố phải rời nhau.

## 4. Định nghĩa prefix function

Với chuỗi S có độ dài q, prefix function \(\pi\) được định nghĩa:

\[
\pi[i]
=
\max\left\{
k:
0\le k<i+1,\ 
S[0..k-1]=S[i-k+1..i]
\right\}.
\]

Nói bằng lời:

> \(\pi[i]\) là độ dài border thực sự dài nhất của tiền tố \(S[0..i]\).

Các điều kiện cơ bản:

\[
\pi[0]=0,\qquad 0\le\pi[i]\le i.
\]

Ví dụ:

~~~text
S = ababcabab
~~~

| i | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|---|---|---|---|
| S[i] | a | b | a | b | c | a | b | a | b |
| pi[i] | 0 | 0 | 1 | 2 | 0 | 1 | 2 | 3 | 4 |

Giải thích vài ô:

- \(\pi[2]=1\): tiền tố `aba` có border dài nhất là `a`.
- \(\pi[3]=2\): tiền tố `abab` có border dài nhất là `ab`.
- \(\pi[4]=0\): `ababc` không có border không rỗng.
- \(\pi[8]=4\): `ababcabab` có border dài nhất là `abab`.

Đây là mảng độ dài, không phải mảng vị trí bắt đầu và cũng không phải số lần xuất hiện của tiền tố.

### 4.1. Prefix function không phải độ dài khớp tại một vị trí bắt đầu

\(\pi[i]\) xét một tiền tố kết thúc tại i rồi so **đầu với cuối** của tiền tố đó.

Không hiểu \(\pi[i]\) là “mẫu khớp được bao nhiêu ký tự nếu bắt đầu từ i”. Cách hiểu ấy dẫn tới nhầm với những mảng xử lý chuỗi có ý nghĩa khác.

Việc nắm đúng định nghĩa quan trọng hơn ghi nhớ hình dạng một đoạn mã ngắn.

## 5. Xây prefix function bằng các bước chuyển lui

Giả sử đã có \(\pi[i-1]\). Đặt:

\[
j=\pi[i-1].
\]

Ta đã biết:

\[
S[0..j-1]=S[i-j..i-1].
\]

Muốn mở rộng border thêm một ký tự, so:

\[
S[j]\quad\text{với}\quad S[i].
\]

Nếu bằng nhau, border tăng từ j lên \(j+1\).

Nếu khác nhau, không thể giữ độ dài j để mở rộng. Ta tìm border ngắn hơn của đoạn đã khớp.

### 5.1. Vì sao chuyển về pi[j-1]?

Đoạn đã khớp bằng tiền tố:

\[
S[0..j-1].
\]

Một ứng viên ngắn hơn vẫn phải vừa là tiền tố của S, vừa là hậu tố của đoạn này. Ứng viên dài nhất có độ dài:

\[
\pi[j-1].
\]

Vì vậy chuyển:

\[
j\leftarrow\pi[j-1].
\]

Sau đó thử so S[j] với S[i] lần nữa. Nếu vẫn sai, tiếp tục đi theo chuỗi border.

Không đặt \(j\leftarrow j-1\): độ dài giảm một đơn vị chưa chắc là border, nên chưa chắc phần đã “giữ lại” thật sự khớp.

Không đặt \(j\leftarrow\pi[j]\): chỉ số j không phải vị trí cuối của đoạn độ dài j, và bước ấy có thể không làm j giảm.

### 5.2. Mã tính prefix function

~~~cpp
#include <string>
#include <vector>

std::vector<int> prefixFunction(const std::string& s) {
    int n = static_cast<int>(s.size());
    std::vector<int> pi(n, 0);

    for (int i = 1; i < n; ++i) {
        int j = pi[i - 1];

        while (j > 0 && s[i] != s[j]) {
            j = pi[j - 1];
        }

        if (s[i] == s[j]) {
            ++j;
        }

        pi[i] = j;
    }

    return pi;
}
~~~

Đoạn mã này dùng `int` cho chỉ số, nên yêu cầu độ dài vừa miền giá trị của `int`. Phạm vi cụ thể của chương trình đầy đủ ở mục 10 thỏa điều kiện đó.

Với chuỗi rỗng, vòng lặp không chạy và kết quả là vector rỗng. Với chuỗi dài một, kết quả là \([0]\).

Khi thân vòng lặp đang chạy, \(i\ge1\) và \(0\le j\le i-1\). Vì thế `s[j]` là truy cập hợp lệ.

### 5.3. Ví dụ có chuyển lui rồi vẫn mở rộng được

Xét:

~~~text
S = aabaaab
~~~

| i | S[i] | j khởi đầu | Chuyển lui nếu có | pi[i] |
|---|---|---|---|---|
| 0 | a | — | — | 0 |
| 1 | a | 0 | — | 1 |
| 2 | b | 1 | 1 → 0 | 0 |
| 3 | a | 0 | — | 1 |
| 4 | a | 1 | — | 2 |
| 5 | a | 2 | 2 → 1 | 2 |
| 6 | b | 2 | — | 3 |

Tại i = 5:

1. j = 2 nghĩa là đang thử mở rộng tiền tố `aa`.
2. S[2] = `b` khác S[5] = `a`.
3. Chuyển j về \(\pi[1]=1\).
4. S[1] = `a` bằng S[5], nên tăng j thành 2.

Giá trị cuối vẫn là 2, nhưng phần khớp đang được tái căn theo một border ngắn hơn rồi mở rộng. Không được hiểu việc thất bại ở j = 2 là phải trả ngay 0.

## 6. Vì sao prefix function đúng và chạy tuyến tính?

### 6.1. Không bỏ sót border tốt hơn

Khi đang thử độ dài j mà không mở rộng được, mọi ứng viên ngắn hơn có thể mở rộng phải là border của tiền tố độ dài j.

Border dài nhất trong số đó có độ dài \(\pi[j-1]\). Nếu nó cũng thất bại, tiếp tục xét border dài nhất của chính nó.

Các border của một chuỗi tạo thành chuỗi độ dài:

\[
j,\ \pi[j-1],\ \pi[\pi[j-1]-1],\ldots,0.
\]

Ta xét các ứng viên theo thứ tự giảm dần. Ứng viên đầu tiên mở rộng được cho border dài nhất của tiền tố mới.

Nếu về j = 0 mà S[0] cũng khác S[i], không có border không rỗng và \(\pi[i]=0\).

### 6.2. Vòng while lồng trong for vẫn là O(q)

Nhìn riêng một lần i, j có thể giảm nhiều lần. Nhưng không thể có q lần giảm lớn như vậy cho mọi i.

Xét j như một độ cao:

- Mỗi bước i chỉ có thể tăng j nhiều nhất một lần.
- Mỗi lần lặp `while` làm j giảm ít nhất một đơn vị.
- j không âm.

Trên toàn bộ quá trình có \(O(q)\) lần tăng, nên cũng chỉ có \(O(q)\) lần giảm. Các so sánh ngoài `while` cũng có \(O(q)\) lần.

Do đó:

\[
\text{thời gian}=O(q),\qquad
\text{bộ nhớ mảng }\pi=O(q).
\]

Không kết luận một thuật toán là bậc hai chỉ vì thấy vòng lặp lồng nhau. Cần xét tổng số bước thật sự trên toàn quá trình.


## 7. KMP: dùng prefix function để quét văn bản

Tính trước \(\pi\) của **mẫu P**, không phải của văn bản.

Khi đọc T từ trái sang phải, giữ j là độ dài phần đầu của P đang khớp với phần cuối đã đọc của T.

Trước khi đọc ký tự mới, luôn giữ:

\[
0\le j<m
\]

với mẫu không rỗng. Những lần khớp đủ m ký tự đã được ghi nhận và chuyển về border để chuẩn bị cho ký tự tiếp theo.

Khi đọc T[i]:

1. Nếu T[i] khác P[j], chuyển j theo \(\pi[j-1]\) cho đến khi có thể khớp hoặc j = 0.
2. Nếu T[i] bằng P[j], tăng j.
3. Nếu j = m, vừa tìm thấy một lần xuất hiện kết thúc tại i.
4. Ghi vị trí bắt đầu \(i-m+1\).
5. Chuyển j về \(\pi[m-1]\) để tiếp tục tìm, kể cả chồng lấn.

Con trỏ i chỉ tăng. Việc chuyển lui xảy ra trong **mẫu**, không phải văn bản.

### 7.1. Bất biến của trạng thái j

Sau khi xử lý xong một ký tự và xử lý cả trường hợp tìm đủ mẫu:

> j là độ dài lớn nhất nhỏ hơn m sao cho tiền tố độ dài j của P là hậu tố của phần văn bản đã đọc.

Điều kiện “nhỏ hơn m” cần thiết vì một lần khớp đủ mẫu đã được báo ngay, rồi trạng thái được chuyển về border thực sự dài nhất.

Trong quá trình xử lý một ký tự, j có thể tạm bằng m. Đó chính là thời điểm ghi nhận lần xuất hiện. Không để j = m bước vào lần so `P[j]` tiếp theo.

### 7.2. Tại sao không cần lùi i?

Giả sử j ký tự của P đã khớp với đoạn văn bản vừa đọc. Khi ký tự tiếp theo thất bại, một lần khớp khác chưa bị loại phải bắt đầu bên trong đoạn đã khớp hoặc sau nó.

Phần đã đọc mà ứng viên mới giữ lại phải đồng thời là:

- Hậu tố của đoạn văn bản đã khớp.
- Tiền tố của P.

Đoạn văn bản ấy bằng P[0..j-1], nên các phần giữ lại chính là các border của tiền tố mẫu độ dài j. Mảng \(\pi\) cho phép nhảy trực tiếp tới chúng.

Các ký tự cũ không cần đọc lại vì ta đã biết chúng bằng tiền tố tương ứng. Chỉ ký tự T[i] đang xét cần được so với vị trí mới của mẫu.

### 7.3. Mã tìm mọi vị trí

~~~cpp
std::vector<int> findOccurrences(
    const std::string& text,
    const std::string& pattern
) {
    int n = static_cast<int>(text.size());
    int m = static_cast<int>(pattern.size());
    std::vector<int> positions;

    if (m == 0) {
        for (int pos = 0; pos <= n; ++pos) {
            positions.push_back(pos);
        }
        return positions;
    }

    std::vector<int> pi = prefixFunction(pattern);
    int j = 0;

    for (int i = 0; i < n; ++i) {
        while (j > 0 && text[i] != pattern[j]) {
            j = pi[j - 1];
        }

        if (text[i] == pattern[j]) {
            ++j;
        }

        if (j == m) {
            positions.push_back(i - m + 1);
            j = pi[j - 1];
        }
    }

    return positions;
}
~~~

Hàm sử dụng cùng giới hạn độ dài vừa `int` như hàm prefix function.

Các dòng chuyển lui trông giống khi tính \(\pi\), nhưng vai trò hai dãy khác nhau:

- Khi xây \(\pi\), cả ký tự mới và tiền tố đều thuộc mẫu.
- Khi quét KMP, ký tự mới thuộc văn bản, còn các bước chuyển lui vẫn lấy từ mẫu.

## 8. Theo dõi KMP trên một ví dụ

Cho:

~~~text
T = abababac
P = ababac
pi(P) = 0 0 1 2 3 0
~~~

| i | T[i] | j trước xử lý | Diễn biến | j sau khi so | Kết quả |
|---|---|---|---|---|---|
| 0 | a | 0 | So với P[0] | 1 | — |
| 1 | b | 1 | So với P[1] | 2 | — |
| 2 | a | 2 | So với P[2] | 3 | — |
| 3 | b | 3 | So với P[3] | 4 | — |
| 4 | a | 4 | So với P[4] | 5 | — |
| 5 | b | 5 | P[5] là c; chuyển 5 → pi[4] = 3; P[3] là b | 4 | — |
| 6 | a | 4 | So với P[4] | 5 | — |
| 7 | c | 5 | So với P[5] | 6 | Ghi vị trí 2, rồi j = pi[5] = 0 |

Ở i = 5, đoạn đã đọc trước ký tự b cuối là `ababa`. Nó có border `aba` dài 3.

Thay vì bỏ hết kết quả so cũ, KMP giữ ba ký tự cuối `aba` làm ba ký tự đầu của ứng viên mới. Ký tự b hiện tại mở rộng trạng thái thành `abab` dài 4.

Tại i = 7:

\[
i-m+1=7-6+1=2.
\]

Đây là vị trí bắt đầu, không phải vị trí kết thúc. Nếu đề đánh số từ 1, chỉ đổi khi in:

\[
\text{vị trí 1-based}=i-m+2.
\]

Không trộn hai cách đánh số trong mảng \(\pi\) hoặc trong quá trình chuyển lui.

## 9. Các lần xuất hiện chồng lấn

Xét:

~~~text
T = ababa
P = aba
pi(P) = 0 0 1
~~~

Sau khi đọc đến T[2], đã khớp `aba` và ghi vị trí 0.

Nếu đặt j = 0 ngay, ký tự `a` cuối của lần khớp vừa rồi bị bỏ khỏi trạng thái. Nhưng nó cũng là ký tự đầu của lần khớp bắt đầu tại 2.

Vì vậy phải đặt:

\[
j=\pi[m-1]=1.
\]

Sau đó:

- T[3] = b mở rộng j từ 1 lên 2.
- T[4] = a mở rộng j lên 3.
- Ghi thêm vị trí 2.

Đáp án:

~~~text
0 2
~~~

### 9.1. Chuỗi một ký tự lặp lại

Với P = `aaa`:

\[
\pi=[0,1,2].
\]

Mỗi lần tìm đủ mẫu, chuyển j về 2. Mỗi ký tự a tiếp theo lập tức tạo một lần xuất hiện mới.

T = `aaaaa` cho các vị trí:

~~~text
0 1 2
~~~

Đặt j = 0 sẽ bỏ sót các lần chồng lấn. Dừng ngay sau lần đầu cũng không đáp ứng đề yêu cầu tìm tất cả.

### 9.2. Nếu đề yêu cầu không chồng lấn

Đây là mục tiêu khác. Ví dụ, nếu cần đếm nhiều đoạn bằng mẫu nhất mà các đoạn được chọn không giao nhau, có thể quét theo thứ tự kết thúc và sau khi nhận một đoạn thì đặt j = 0 để bắt đầu đoạn kế tiếp sau nó.

Tuy nhiên, mã trong bài chủ đích liệt kê **mọi** lần xuất hiện, nên dùng j = \(\pi[m-1]\). Chỉ thay cách cập nhật sau khi đã xác định yêu cầu không chồng lấn của đề.

## 10. Chương trình C++17 hoàn chỉnh

### 10.1. Đề bài minh họa

Đọc đúng hai dòng:

1. Dòng thứ nhất là văn bản T.
2. Dòng thứ hai là mẫu P.

Mỗi dòng có thể rỗng. Dữ liệu là các ký tự ASCII in được, có thể có dấu cách. Ký tự xuống dòng phân cách hai chuỗi, không thuộc nội dung.

Giới hạn:

\[
0\le |T|,|P|\le2\,000\,000.
\]

In:

- Dòng đầu: số lần xuất hiện.
- Dòng thứ hai: các vị trí bắt đầu theo chỉ số 0, tăng dần, cách nhau bằng dấu cách.
- Nếu không có lần xuất hiện, dòng thứ hai rỗng.

Mẫu rỗng tuân theo quy ước \(n+1\) ranh giới ở mục 2.

### 10.2. Mã nguồn

~~~cpp
#include <iostream>
#include <string>
#include <vector>

using namespace std;

vector<int> prefixFunction(const string& s) {
    int n = static_cast<int>(s.size());
    vector<int> pi(n, 0);

    for (int i = 1; i < n; ++i) {
        int j = pi[i - 1];

        while (j > 0 && s[i] != s[j]) {
            j = pi[j - 1];
        }

        if (s[i] == s[j]) {
            ++j;
        }

        pi[i] = j;
    }

    return pi;
}

vector<int> findOccurrences(
    const string& text,
    const string& pattern
) {
    int n = static_cast<int>(text.size());
    int m = static_cast<int>(pattern.size());
    vector<int> positions;

    if (m == 0) {
        for (int pos = 0; pos <= n; ++pos) {
            positions.push_back(pos);
        }
        return positions;
    }

    vector<int> pi = prefixFunction(pattern);
    int j = 0;

    for (int i = 0; i < n; ++i) {
        while (j > 0 && text[i] != pattern[j]) {
            j = pi[j - 1];
        }

        if (text[i] == pattern[j]) {
            ++j;
        }

        if (j == m) {
            positions.push_back(i - m + 1);
            j = pi[j - 1];
        }
    }

    return positions;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    string text;
    string pattern;

    if (!getline(cin, text)) {
        return 0;
    }
    if (!getline(cin, pattern)) {
        return 0;
    }

    vector<int> positions = findOccurrences(text, pattern);

    cout << positions.size() << '\n';

    for (size_t i = 0; i < positions.size(); ++i) {
        if (i > 0) {
            cout << ' ';
        }
        cout << positions[i];
    }
    cout << '\n';

    return 0;
}
~~~

Dùng `getline` vì một chuỗi có thể chứa khoảng trắng hoặc rỗng. Dùng `cin >> text >> pattern` sẽ bỏ qua khoảng trắng và không thể biểu diễn hai dòng rỗng theo hợp đồng này.

Chương trình không dùng ký tự phân cách nhân tạo và không xây chuỗi ghép giữa mẫu với văn bản.

### 10.3. Ví dụ đầu vào và đầu ra

Đầu vào:

~~~text
ababa
aba
~~~

Đầu ra:

~~~text
2
0 2
~~~

Ví dụ không có lần xuất hiện:

~~~text
abcde
fg
~~~

Đầu ra gồm dòng `0` và một dòng rỗng:

~~~text
0

~~~

Ví dụ mẫu chứa dấu cách:

~~~text
a b a b
a b
~~~

Đầu ra:

~~~text
2
0 4
~~~

Hai vị trí là chỉ số trong toàn bộ dòng, có tính các dấu cách.

Nếu dòng đầu là `abc` và dòng thứ hai rỗng, kết quả là:

~~~text
4
0 1 2 3
~~~

Cần thật sự cung cấp dòng thứ hai trong đầu vào. Một tệp chỉ có một dòng không tương đương đầu vào gồm hai dòng mà dòng sau rỗng theo cách đọc của chương trình.

## 11. Phân tích thời gian và bộ nhớ

### 11.1. Thời gian quét

Tiền xử lý mẫu mất \(O(m)\).

Trong khi quét văn bản:

- i tăng đúng n lần.
- Mỗi ký tự văn bản làm j tăng nhiều nhất một lần.
- Mỗi bước chuyển lui làm j giảm.
- Chuyển về border sau khi tìm đủ mẫu cũng chỉ làm j giảm.

Tổng số lần chuyển lui là \(O(n)\). Vì vậy KMP quét trong \(O(n)\), không phải \(O(nm)\).

Nếu có k vị trí đầu ra:

\[
\text{thời gian tổng}=O(n+m+k).
\]

Với quy ước trong bài, \(k\le n+1\), nên vẫn là \(O(n+m)\) khi tính theo số ký tự và số mục đầu ra. Nếu đo chính xác số byte phải in, còn có số chữ số dùng để biểu diễn từng vị trí.

### 11.2. Bộ nhớ phụ thuộc cách trả kết quả

Chương trình lưu:

- Văn bản: \(O(n)\).
- Mẫu và mảng \(\pi\): \(O(m)\).
- Danh sách vị trí: \(O(k)\).

Tổng bộ nhớ:

\[
O(n+m+k).
\]

Nếu chỉ đếm hoặc kiểm tra tồn tại, không cần vector vị trí:

- Đếm: tăng biến đếm mỗi khi j = m.
- Tồn tại: trả kết quả ngay khi gặp lần đầu.
- Tìm vị trí đầu tiên: trả \(i-m+1\) ở lần đầu, trả -1 nếu quét hết mà không có.

Ngoài dữ liệu văn bản đang lưu, trạng thái thuật toán và mảng tiền xử lý dùng \(O(m)\). Nếu đọc văn bản từng phần, có thể tránh lưu cả T; mục 14 giải thích cách giữ trạng thái qua các phần.

Không nói KMP luôn dùng \(O(1)\) bộ nhớ: mảng prefix của mẫu vẫn có kích thước tuyến tính theo m.


## 12. Cách nhìn khác: prefix function trên chuỗi ghép

Với mẫu không rỗng, có thể tạo:

\[
S=P+\# +T,
\]

trong đó \(\#\) là một ký hiệu không xuất hiện trong cả P lẫn T.

Sau đó tính prefix function của S.

Vì ký hiệu phân cách chỉ xuất hiện một lần, một border ở phần văn bản không thể vượt qua toàn bộ mẫu rồi tiếp tục qua dấu phân cách. Do đó, với vị trí i thuộc phần T:

\[
\pi_S[i]\le m.
\]

Nếu:

\[
\pi_S[i]=m,
\]

m ký tự kết thúc tại i bằng mẫu P. Đây là một lần xuất hiện.

### 12.1. Chuyển chỉ số từ chuỗi ghép

Phần văn bản bắt đầu tại chỉ số \(m+1\) trong S.

Vị trí kết thúc tương ứng trong T là:

\[
i-(m+1).
\]

Vị trí bắt đầu:

\[
i-(m+1)-m+1=i-2m.
\]

Vậy tại mọi \(i\ge m+1\) có \(\pi_S[i]=m\), ghi:

\[
\boxed{i-2m}.
\]

Ví dụ:

~~~text
P = aba
T = ababa
S = aba#ababa
~~~

| Chỉ số trong S | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|---|---|---|---|
| Ký tự | a | b | a | # | a | b | a | b | a |
| pi | 0 | 0 | 1 | 0 | 1 | 2 | 3 | 2 | 3 |

Ở i = 6 và i = 8, giá trị prefix bằng m = 3:

\[
6-2\cdot3=0,\qquad 8-2\cdot3=2.
\]

Kết quả trùng cách quét KMP trực tiếp.

### 12.2. Không mặc định dấu # là an toàn

Nếu bảng chữ cái chỉ gồm chữ thường, `#` có thể là lựa chọn phù hợp.

Nếu dữ liệu được phép chứa `#`, không dùng nó làm phân cách chỉ vì nhiều ví dụ vẫn dùng. Một dấu phân cách xuất hiện trong dữ liệu phá lập luận rằng prefix không thể vượt qua mẫu.

Có hai cách xử lý:

- Quét KMP trực tiếp như chương trình ở mục 10, không cần phân cách.
- Chuyển các byte thành số từ 1 đến 256, dùng số 0 làm phân cách và tính prefix function trên dãy số.

Ở cách thứ hai, phải đổi byte qua `unsigned char` trước khi chuyển thành số, tránh giá trị âm trên môi trường có `char` mang dấu.

Công thức chuỗi ghép trong mục này dành cho \(m>0\). Không áp nguyên điều kiện \(\pi_S[i]=m\) cho mẫu rỗng rồi kỳ vọng tự thu được \(n+1\) ranh giới.

### 12.3. Chọn cách cài nào?

| Cách cài | Đặc điểm |
|---|---|
| KMP trực tiếp với pi của mẫu | Không cần dấu phân cách; thuận tiện đọc văn bản từng phần; mảng pi dài m |
| Prefix trên P + phân cách + T | Thống nhất việc tính prefix trên một dãy; cần phân cách an toàn; mảng pi dài m + 1 + n |

Cả hai đều có thời gian tuyến tính. Chọn theo yêu cầu bộ nhớ và dạng đầu vào, rồi giữ nhất quán công thức chỉ số của cách đã chọn.

## 13. Các ứng dụng trực tiếp của prefix function

### 13.1. Liệt kê mọi border của một chuỗi

Với S không rỗng có độ dài q, border thực sự dài nhất có độ dài:

\[
k=\pi[q-1].
\]

Các border tiếp theo lần lượt có độ dài:

\[
k\leftarrow\pi[k-1]
\]

cho đến 0.

~~~cpp
vector<int> properBorderLengths(const string& s) {
    vector<int> pi = prefixFunction(s);
    vector<int> borders;

    if (s.empty()) {
        return borders;
    }

    int k = pi.back();

    while (k > 0) {
        borders.push_back(k);
        k = pi[k - 1];
    }

    return borders;
}
~~~

Hàm trả các độ dài theo thứ tự giảm dần. Nếu đề cần tăng dần, đảo kết quả.

Ví dụ:

~~~text
S = ababa
pi = 0 0 1 2 3
~~~

Chuỗi chuyển:

\[
3\to\pi[2]=1\to\pi[0]=0.
\]

Các border không rỗng thực sự là `aba` và `a`.

Nếu đề cũng tính toàn bộ S là một tiền tố đồng thời hậu tố, thêm q vào danh sách theo yêu cầu. Không thay đổi định nghĩa \(\pi\) để làm việc đó.

### 13.2. Chu kỳ ngắn nhất và lặp nguyên khối

Một số nguyên \(p\), \(1\le p\le q\), là độ dài chu kỳ của chuỗi S khi:

\[
S[i]=S[i-p]\quad\text{với mọi }p\le i<q.
\]

Với S không rỗng, độ dài chu kỳ nhỏ nhất là:

\[
p=q-\pi[q-1].
\]

Lý do:

- Border dài \(\pi[q-1]\) cho phép dịch chuỗi một đoạn p mà vùng chồng khớp.
- Nếu có chu kỳ ngắn hơn d, chuỗi sẽ có border dài \(q-d>\pi[q-1]\), trái định nghĩa border dài nhất.

Tuy nhiên, “có chu kỳ p” không đồng nghĩa S được ghép bởi một số nguyên bản sao của khối dài p.

Muốn S là các bản sao nguyên vẹn của một khối ngắn hơn, cần:

\[
q\bmod p=0
\]

và nếu yêu cầu ít nhất hai bản sao thì cần thêm \(p<q\).

Ví dụ:

| S | q | pi[q-1] | p | Kết luận |
|---|---:|---:|---:|---|
| ababab | 6 | 4 | 2 | Ba bản sao của ab |
| aaaa | 4 | 3 | 1 | Bốn bản sao của a |
| ababa | 5 | 3 | 2 | Có chu kỳ 2, nhưng không gồm các khối ab nguyên vẹn |
| abcd | 4 | 0 | 4 | Chỉ có một khối là chính chuỗi |

Công thức này xét chuỗi không rỗng. Trường hợp chuỗi rỗng cần quy ước riêng của đề, không truy cập `pi.back()`.

### 13.3. Đếm số lần xuất hiện của từng tiền tố trong chính chuỗi

Có bài yêu cầu: với mỗi độ dài \(\ell=1,\ldots,q\), tiền tố S[0..\(\ell-1\)] xuất hiện bao nhiêu lần trong S, kể cả chồng lấn?

Chỉ đếm số ô có \(\pi[i]=\ell\) là thiếu. Một tiền tố có border dài j cũng có các border ngắn hơn trong chuỗi chuyển lui của j.

Có thể cộng dồn:

~~~cpp
vector<long long> countPrefixOccurrences(const string& s) {
    int n = static_cast<int>(s.size());
    vector<int> pi = prefixFunction(s);
    vector<long long> count(n + 1, 0);

    for (int i = 0; i < n; ++i) {
        ++count[pi[i]];
    }

    for (int len = n; len >= 1; --len) {
        count[pi[len - 1]] += count[len];
    }

    for (int len = 1; len <= n; ++len) {
        ++count[len];
    }

    return count;
}
~~~

Chỉ các ô `count[1]` đến `count[n]` là kết quả được định nghĩa ở đây; bỏ qua `count[0]`.

Ý nghĩa ba bước:

1. Với mỗi vị trí kết thúc i, ghi nhận border thực sự dài nhất của S[0..i].
2. Truyền số lần từ một độ dài xuống border của nó, theo thứ tự độ dài giảm dần. Nhờ vậy các border ngắn hơn cũng nhận phần đóng góp.
3. Cộng một lần cho mỗi tiền tố xuất hiện ở chính đầu chuỗi; đây là lần khớp toàn bộ tiền tố tại vị trí 0, chưa được tính như border thực sự của nó.

Ví dụ S = `ababa`:

| Độ dài tiền tố | Tiền tố | Vị trí xuất hiện | Số lần |
|---|---|---|---:|
| 1 | a | 0, 2, 4 | 3 |
| 2 | ab | 0, 2 | 2 |
| 3 | aba | 0, 2 | 2 |
| 4 | abab | 0 | 1 |
| 5 | ababa | 0 | 1 |

Đây là ứng dụng của cùng cấu trúc border, không cần chạy KMP độc lập cho từng tiền tố. Chạy q lần tìm mẫu có thể dẫn tới thời gian bậc hai.

## 14. Xử lý văn bản theo từng khối

KMP không cần truy cập các ký tự văn bản đã đọc. Với mẫu cố định, có thể tiền xử lý mẫu một lần rồi đọc văn bản thành nhiều khối.

Giữ giữa hai khối:

- Mảng \(\pi\) của mẫu.
- Trạng thái j hiện tại.
- Tổng số ký tự đã đọc để tính vị trí tuyệt đối.

Ví dụ:

~~~text
P = abc
Khối 1 = xxab
Khối 2 = cxx
~~~

Sau khối 1, j = 2 vì hậu tố `ab` khớp tiền tố mẫu.

Khi đọc ký tự đầu `c` của khối 2, j tăng thành 3 và ghi một lần xuất hiện tại vị trí 2 của toàn bộ luồng.

Nếu đặt j = 0 ở đầu mỗi khối, lần xuất hiện đi qua ranh giới khối sẽ bị bỏ sót.

### 14.1. Ranh giới vật lý khác ký tự nội dung

Một khối có thể do bộ đệm đọc đầy, do tệp được chia phần hoặc do cách truyền dữ liệu. Ranh giới ấy không tự là một ký tự.

Ngược lại, nếu ký tự xuống dòng thật sự thuộc văn bản cần tìm, phải đưa nó qua bộ xử lý như mọi ký tự khác. Đọc bằng `getline` rồi bỏ ký tự xuống dòng có thể thay đổi dữ liệu.

Hợp đồng hai dòng ở mục 10 chủ đích xem xuống dòng là dấu phân cách đầu vào, nên chương trình đó không giải bài tìm mẫu trong một tệp nhiều dòng nguyên vẹn nếu chưa điều chỉnh cách đọc.

### 14.2. Vị trí và biến đếm cho luồng dài

Mẫu có thể vừa `int` nhưng tổng văn bản qua nhiều khối có thể dài hơn miền `int`. Khi đó dùng kiểu đủ lớn cho:

- Số ký tự đã đọc.
- Vị trí bắt đầu tuyệt đối.
- Tổng số lần xuất hiện.

Trạng thái j và chỉ số mẫu vẫn có thể dùng kiểu vừa độ dài mẫu. Cần tránh để một phép tính vị trí bị thực hiện bằng kiểu nhỏ rồi mới ép sang kiểu lớn.

Với mẫu rỗng, cần báo mỗi ranh giới đúng một lần. Nếu mỗi khối đều báo cả ranh giới đầu và cuối riêng, ranh giới chung giữa hai khối sẽ bị đếm hai lần. Có thể báo ranh giới 0 một lần, rồi báo thêm một ranh giới sau mỗi ký tự đọc được.

## 15. Phạm vi phù hợp của KMP

KMP giải tốt bài một mẫu cố định cần so khớp chính xác trên một dãy.

Nó có các đặc điểm:

- Bảo đảm thời gian tuyến tính, không phụ thuộc tính ngẫu nhiên của dữ liệu.
- Không cần phép băm nên không có va chạm băm.
- Cho phép tìm các lần chồng lấn.
- Giữ trạng thái nhỏ theo mẫu khi quét văn bản liên tiếp.
- Áp dụng được cho dãy số hoặc token nếu phép so bằng được xác định rõ.

KMP không tự xử lý các yêu cầu khác chỉ bằng cách đổi phép so ký tự:

- Mẫu có ký tự đại diện cần một lập luận và thuật toán phù hợp.
- So khớp cho phép sửa, thêm hoặc xóa ký tự là bài toán khác.
- Tìm đồng thời rất nhiều mẫu có thể cần cấu trúc xử lý nhiều mẫu.
- Truy vấn động khi văn bản hoặc mẫu thay đổi cần đánh giá lại chi phí tiền xử lý.

Đặc biệt, không thay phép so bằng bằng một quan hệ “tương thích” bất kỳ rồi mặc định chuỗi border vẫn đúng. Phép tái sử dụng dựa trên việc hai đoạn đã khớp bằng nhau theo quan hệ nhất quán; ký tự đại diện có thể phá suy luận đó nếu xử lý tùy tiện.


## 16. Những lỗi cài đặt thường gặp

### 16.1. Chuyển lui sai chỉ số

Dòng đúng khi j > 0:

~~~cpp
j = pi[j - 1];
~~~

j là **độ dài** của đoạn đã khớp. Vị trí cuối đoạn đó là j - 1.

Dùng `pi[j]` nhầm độ dài với chỉ số. Với mẫu lặp nhiều ký tự, nó còn có thể không làm trạng thái giảm và gây lặp vô hạn.

Dùng `--j` giữ một độ dài chưa chắc là border, làm bất biến khớp không còn đúng.

### 16.2. Chỉ chuyển lui một lần

Không thay `while` bằng `if`:

~~~cpp
while (j > 0 && text[i] != pattern[j]) {
    j = pi[j - 1];
}
~~~

Một ký tự có thể không khớp với nhiều border liên tiếp. Phải tiếp tục tìm đến ứng viên khớp được hoặc về 0.

Ví dụ khi trạng thái đang ở một tiền tố gồm nhiều ký tự a mà ký tự mới là b, có thể cần đi qua nhiều độ dài border trước khi về 0.

### 16.3. Quên tăng j sau khi đã chuyển lui

Sau vòng `while`, vẫn phải kiểm tra:

~~~cpp
if (text[i] == pattern[j]) {
    ++j;
}
~~~

Vòng chuyển lui chỉ tìm vị trí có thể so tiếp. Nó không tự tiêu thụ ký tự văn bản đang xét.

Nếu chuyển về j = 0, ký tự hiện tại vẫn có thể bằng P[0] và bắt đầu một lần khớp mới.

### 16.4. Truy cập pattern[m]

Khi j tăng thành m, đã khớp đủ mẫu. Ghi nhận kết quả rồi chuyển về border ngay.

Nếu giữ j = m tới lần lặp sau, phép so `pattern[j]` sẽ vượt phạm vi các ký tự của mẫu. Không dựa vào vùng nhớ gần cuối chuỗi để coi đó là một ký tự có thể so hợp lệ.

Tương tự, mẫu rỗng phải được xử lý trước khi truy cập P[0].

### 16.5. Xóa hết trạng thái sau một lần khớp

Đặt j = 0 sau mọi lần khớp bỏ sót chồng lấn.

Với yêu cầu tìm tất cả, dùng:

~~~cpp
j = pi[m - 1];
~~~

Trong mã đầy đủ, tại thời điểm j = m nên `pi[j - 1]` cho cùng giá trị.

### 16.6. Tính prefix của nhầm chuỗi

Trong KMP trực tiếp:

~~~text
pi = prefixFunction(pattern)
~~~

Các bước chuyển lui mô tả cấu trúc tự trùng của mẫu. Prefix function của văn bản không thay thế được nó.

Trong cách chuỗi ghép, cần tính prefix trên **toàn bộ chuỗi ghép** và dùng công thức chỉ số tương ứng. Không trộn mảng của cách này với công thức của cách kia.

### 16.7. Sai vị trí bắt đầu hoặc quy ước chỉ số

Nếu i là vị trí kết thúc trong T:

\[
\text{start}=i-m+1.
\]

Nếu i là vị trí trong \(P+\#+T\):

\[
\text{start}=i-2m.
\]

Hai công thức dùng hai hệ tọa độ khác nhau.

Nên giữ mọi chỉ số nội bộ bắt đầu từ 0. Chỉ cộng 1 ở bước xuất kết quả nếu đề yêu cầu đánh số từ 1.

### 16.8. Làm đổi dữ liệu khi đọc

Các thao tác sau chỉ đúng nếu đề cho phép:

- Bỏ dấu cách đầu hoặc cuối.
- Đọc bằng toán tử `>>` khi chuỗi có thể có dấu cách.
- Đổi tất cả chữ thành chữ thường.
- Bỏ mọi ký tự xuống dòng.
- Chuẩn hóa Unicode.

KMP so đúng dãy phần tử được đưa vào. Nếu dãy đó đã bị thay đổi sai yêu cầu, thuật toán vẫn có thể chạy đúng nhưng trả lời bài toán khác.

### 16.9. Làm mất cận tuyến tính khi so bằng substring

Không cần tạo chuỗi con mới mỗi lần chuyển lui để kiểm tra border.

Nếu trong vòng lặp lại gọi thao tác cắt chuỗi hoặc so cả đoạn dài, chi phí có thể tăng lên bậc hai dù các biến j vẫn cập nhật giống KMP.

Mã tuyến tính chỉ so các phần tử tại vị trí hiện tại và dùng mảng \(\pi\) để chuyển trạng thái.

## 17. Bộ ca kiểm thử tập trung

### 17.1. Kiểm thử riêng prefix function

| S | pi mong đợi | Mục đích |
|---|---|---|
| Chuỗi rỗng | Mảng rỗng | Không truy cập phần tử đầu/cuối |
| a | 0 | Trường hợp một ký tự |
| abcd | 0 0 0 0 | Không có border không rỗng |
| aaaa | 0 1 2 3 | Border dài và chồng lấn |
| ababac | 0 0 1 2 3 0 | Chuyển lui khi gặp ký tự khác |
| aabaaab | 0 1 0 1 2 2 3 | Chuyển lui rồi tiếp tục mở rộng |
| ababa | 0 0 1 2 3 | Chuỗi border nhiều mức |

Với từng vị trí i, có thể kiểm thêm:

\[
0\le\pi[i]\le i
\]

và:

\[
\pi[i]\le\pi[i-1]+1\quad(i>0).
\]

Đây là điều kiện cần, không đủ để chứng minh cả mảng đúng. Một mảng toàn số 0 vẫn thỏa chúng nhưng sai với chuỗi `aaaa`.

### 17.2. Kiểm thử tìm mẫu

Ký hiệu \(\varepsilon\) trong bảng là chuỗi rỗng, không phải một ký tự được nhập.

| T | P | Các vị trí mong đợi |
|---|---|---|
| \(\varepsilon\) | \(\varepsilon\) | 0 |
| abc | \(\varepsilon\) | 0, 1, 2, 3 |
| \(\varepsilon\) | a | Không có |
| abc | abc | 0 |
| abc | abcd | Không có |
| abc | z | Không có |
| aaaa | a | 0, 1, 2, 3 |
| aaaaa | aaa | 0, 1, 2 |
| ababa | aba | 0, 2 |
| banana | ana | 1, 3 |
| abababac | ababac | 2 |
| a b a b | a b | 0, 4 |

Nên thử thêm:

- Chỉ khớp ở cuối văn bản.
- Chữ hoa và chữ thường khác nhau, chẳng hạn `AaA` với mẫu `a`.
- Ký tự dùng làm phân cách trong một cách cài chuỗi ghép.
- Một văn bản dài toàn a và mẫu gồm nhiều a rồi đến b.
- Một văn bản và mẫu dài gần giới hạn để kiểm tra thời gian và bộ nhớ.

Ca “nhiều a rồi b” kiểm tra cả thời gian lẫn chuỗi chuyển lui. Ca ngẫu nhiên chỉ gồm nhiều ký tự khác nhau thường ít tạo được border dài, nên có thể bỏ lọt lỗi chuyển trạng thái.

### 17.3. Kiểm tra kết quả theo hai chiều

Với mỗi vị trí s được trả:

1. s phải thuộc miền hợp lệ.
2. Đoạn T[s..s+m-1] phải bằng P.
3. Không có vị trí bị in lặp.
4. Nếu yêu cầu tăng dần, danh sách phải tăng dần.

Các điều kiện này chưa phát hiện đầy đủ việc **bỏ sót**. Muốn kiểm tra tất cả lần xuất hiện, dùng đáp án độc lập trên dữ liệu nhỏ.

## 18. Đối chứng với cách trực tiếp trên dữ liệu nhỏ

Cách tìm trực tiếp chậm trên dữ liệu lớn nhưng rất rõ nghĩa, phù hợp làm đối chứng cho các chuỗi nhỏ.

~~~cpp
vector<int> naiveOccurrences(
    const string& text,
    const string& pattern
) {
    int n = static_cast<int>(text.size());
    int m = static_cast<int>(pattern.size());
    vector<int> positions;

    for (int start = 0; start + m <= n; ++start) {
        bool equal = true;

        for (int k = 0; k < m; ++k) {
            if (text[start + k] != pattern[k]) {
                equal = false;
                break;
            }
        }

        if (equal) {
            positions.push_back(start);
        }
    }

    return positions;
}
~~~

Đoạn đối chứng chỉ cần dùng cho độ dài nhỏ và tuân theo cùng quy ước mẫu rỗng: khi m = 0, vòng trong không chạy và mọi start từ 0 đến n được nhận.

Một quy trình tự kiểm tra:

1. Sinh T và P ngắn, ví dụ mỗi chuỗi dài từ 0 đến 12.
2. Dùng bảng chữ cái nhỏ như `a,b` để tạo nhiều đoạn lặp.
3. So toàn bộ vector vị trí của KMP với vector của cách trực tiếp.
4. Khi khác nhau, giữ lại T, P và hai danh sách để phân tích.
5. Thử bỏ bớt ký tự mà lỗi vẫn còn để thu được phản ví dụ ngắn.

Có thể kiểm riêng prefix function bằng cách thử mọi độ dài k thực sự của từng tiền tố rồi so trực tiếp đầu-cuối. Cách này chậm nhưng không dùng cùng bước chuyển lui, nên giúp phát hiện lỗi trong chính công thức cập nhật.

Không dùng một hàm “đối chứng” chỉ chép lại KMP với tên biến khác. Hai bản có cùng lỗi vẫn có thể luôn khớp nhau.

### 18.1. Các tính chất khi biến đổi dữ liệu

Một vài quan hệ hỗ trợ kiểm thử:

- Đổi tên các ký tự bằng một ánh xạ một-một không thay đổi vị trí xuất hiện hoặc mảng prefix.
- Thêm ký tự vào cuối văn bản không xóa các lần xuất hiện đã có; nó chỉ có thể tạo các lần mới kết thúc trong phần thêm.
- Với mẫu không rỗng, số lần xuất hiện không vượt \(\max(0,n-m+1)\).
- Chia văn bản thành các khối khác nhau không làm đổi đáp án nếu trạng thái KMP được giữ đúng.
- Với văn bản toàn a và mẫu gồm m ký tự a, nếu \(1\le m\le n\), số lần xuất hiện bằng \(n-m+1\).

Các quan hệ này có thể tìm lỗi mà không cần tính đáp án từ đầu cho mọi ca lớn.

## 19. Đọc phản hồi từ hệ thống chấm

### 19.1. Wrong Answer

Nếu chỉ sai trên chuỗi lặp, kiểm tra:

- Dùng `while` hay chỉ `if` khi chuyển lui?
- Có dùng đúng `pi[j - 1]` không?
- Sau khi khớp đủ mẫu có giữ border để tìm chồng lấn không?

Nếu vị trí luôn lệch 1, kiểm tra quy ước đánh số và công thức vị trí bắt đầu.

Nếu số lần đúng nhưng vị trí sai, kiểm tra có đang in vị trí kết thúc hoặc chỉ số trong chuỗi ghép thay vì chỉ số trong văn bản không.

Nếu sai khi có dấu cách hoặc dòng rỗng, kiểm tra cách đọc và hợp đồng đầu vào trước khi sửa thuật toán.

### 19.2. Runtime Error

Các điểm dễ vượt chỉ số:

- P rỗng nhưng vẫn đọc P[0].
- j = m nhưng vẫn so P[j] ở ký tự sau.
- j = 0 nhưng truy cập pi[j-1].
- Chuỗi rỗng nhưng vẫn gọi pi.back().
- Ép độ dài lớn vào kiểu chỉ số quá nhỏ.

Điều kiện `j > 0` phải nằm trước truy cập `pi[j - 1]` trong nhánh chuyển lui. Toán tử `&&` của C++ đánh giá từ trái sang phải và không đánh giá vế sau khi vế trước sai.

### 19.3. Time Limit Exceeded

Nếu đã dùng đúng KMP mà vẫn chậm, kiểm tra toàn bộ chương trình:

- Có tạo substring trong vòng quét không?
- Có tính lại prefix cho mỗi vị trí văn bản không?
- Có đọc/ghi theo cách tạo quá nhiều thao tác tốn kém không?
- Đề có yêu cầu tìm tất cả vị trí hay chỉ cần tồn tại?
- Số lần xuất hiện và lượng đầu ra có rất lớn không?

Với nhiều truy vấn cùng một mẫu, có thể tái sử dụng mảng \(\pi\). Với nhiều mẫu khác nhau, chạy một lần KMP cho mỗi mẫu có tổng chi phí phụ thuộc số mẫu; cận tuyến tính của một lần chạy không tự giải quyết toàn bộ số truy vấn.

### 19.4. Memory Limit Exceeded

Nếu không cần lưu toàn bộ đáp án, chuyển sang đếm hoặc xử lý từng lần xuất hiện.

Nếu văn bản rất lớn và chỉ cần quét một lượt, đọc theo khối và giữ trạng thái j.

Nếu đang dùng chuỗi ghép, cân nhắc KMP trực tiếp để chỉ lưu mảng prefix của mẫu. Việc thay đổi cách lưu cần giữ nguyên ý nghĩa vị trí và cách đọc dữ liệu.

## 20. Bài tập tự thực hành

### 20.1. Đề bài

**Bài 1 — Prefix và khớp chồng lấn.**

Cho P = `abab` và T = `abababab`.

1. Tính \(\pi(P)\).
2. Liệt kê mọi vị trí xuất hiện.
3. Sau mỗi lần khớp đủ mẫu, j chuyển về bao nhiêu?
4. Nếu đặt j = 0, những vị trí nào sẽ bị bỏ sót?

**Bài 2 — Border và chu kỳ.**

Cho S = `aabaaab`.

1. Tính prefix function.
2. Liệt kê mọi border không rỗng thực sự.
3. Tính chu kỳ ngắn nhất.
4. S có gồm ít nhất hai bản sao nguyên vẹn của một khối ngắn hơn không?

**Bài 3 — Chuyển lui nhưng giữ ký tự hiện tại.**

Cho T = `aaaaab` và P = `aaab`.

1. Tính \(\pi(P)\).
2. Tìm mọi vị trí xuất hiện.
3. Mô tả trạng thái khi đọc ký tự T[3].
4. Tại sao không được bỏ qua T[3] ngay khi lần so đầu thất bại?

**Bài 4 — Mẫu rỗng.**

Theo quy ước của bài, tìm kết quả trong ba trường hợp:

1. T rỗng, P rỗng.
2. T = `abc`, P rỗng.
3. T rỗng, P = `a`.

Nêu chỗ cần đặt nhánh xử lý mẫu rỗng để không truy cập vượt phạm vi.

**Bài 5 — Ranh giới khối.**

Mẫu P = `aba`. Văn bản được đưa lần lượt qua ba khối:

~~~text
Khối 1: ab
Khối 2: ab
Khối 3: a
~~~

Tìm mọi vị trí xuất hiện trong toàn văn bản và trạng thái j sau mỗi khối, sau khi đã xử lý các lần khớp đủ mẫu.

**Bài 6 — Số lần xuất hiện của các tiền tố.**

Cho S = `aaaa`.

1. Tính prefix function.
2. Đếm số lần xuất hiện của từng tiền tố, cho phép chồng lấn.
3. Tính khối lặp ngắn nhất và số bản sao.

### 20.2. Gợi ý

- Bài 1: phần cuối `ab` của một lần khớp có thể là phần đầu của lần tiếp theo.
- Bài 2: đi theo chuỗi \(\pi[q-1]\), rồi \(\pi[k-1]\); nhớ kiểm tra chia hết khi xét lặp nguyên khối.
- Bài 3: khi j giảm, i vẫn đứng tại cùng ký tự.
- Bài 4: mẫu rỗng xuất hiện tại các ranh giới, không phải chỉ tại các ký tự.
- Bài 5: không đặt lại j ở đầu khối mới.
- Bài 6: mỗi tiền tố toàn a có thể bắt đầu ở nhiều vị trí liên tiếp.

### 20.3. Lời giải đối chiếu

**Bài 1.**

\[
\pi(P)=[0,0,1,2].
\]

Các vị trí:

\[
0,2,4.
\]

Sau mỗi lần khớp, j về \(\pi[3]=2\). Hai ký tự cuối `ab` tiếp tục làm phần đầu cho ứng viên mới.

Nếu đặt j = 0 sau lần đầu, thuật toán đọc tiếp từ vị trí 4 và chỉ nhận thêm vị trí 4. Lần xuất hiện bắt đầu tại 2 bị bỏ sót.

**Bài 2.**

\[
\pi(S)=[0,1,0,1,2,2,3].
\]

Border dài nhất có độ dài 3, là `aab`. Chuyển tiếp:

\[
3\to\pi[2]=0.
\]

Vì vậy chỉ có một border không rỗng thực sự.

Chu kỳ ngắn nhất:

\[
p=7-3=4.
\]

Chuỗi không lặp nguyên khối ngắn hơn vì \(7\bmod4\ne0\).

**Bài 3.**

\[
\pi(P)=[0,1,2,0].
\]

Mẫu xuất hiện tại vị trí 2.

Trước khi đọc T[3], j = 3 vì đã khớp `aaa`. T[3] là a, nhưng P[3] là b:

\[
j=3\to\pi[2]=2.
\]

Sau đó so lại **cùng** T[3] với P[2] = a và tăng j lên 3.

Bỏ qua T[3] sẽ làm mất một ký tự có thể thuộc ứng viên mới. Chuyển lui chỉ thay vị trí trong mẫu, chưa tiêu thụ ký tự hiện tại.

**Bài 4.**

1. Một vị trí: 0.
2. Bốn vị trí: 0, 1, 2, 3.
3. Không có vị trí.

Nhánh m = 0 phải được xử lý trước vòng quét và trước mọi phép truy cập P[j].

**Bài 5.**

Văn bản ghép là `ababa`. Các vị trí là 0 và 2.

- Sau khối 1 `ab`: j = 2.
- Đọc a đầu khối 2: khớp đủ `aba` tại 0, chuyển j về 1. Đọc b còn lại: j = 2. Vậy sau khối 2, j = 2.
- Đọc a ở khối 3: khớp đủ tại 2, chuyển j về 1. Vậy sau khối 3, j = 1.

Mỗi lần xuất hiện đều đi qua ít nhất một ranh giới khối; đặt lại trạng thái sẽ bỏ sót.

**Bài 6.**

\[
\pi=[0,1,2,3].
\]

Số lần xuất hiện:

| Tiền tố | Số lần |
|---|---:|
| a | 4 |
| aa | 3 |
| aaa | 2 |
| aaaa | 1 |

Chu kỳ ngắn nhất là \(4-3=1\). Khối lặp ngắn nhất là `a`, có 4 bản sao.

## 21. Quy trình áp dụng trong một bài thi

1. Xác định dãy cần so: byte, ký tự đã giải mã, số hay token.
2. Chốt quy ước vị trí, mẫu rỗng và việc có cho phép chồng lấn không.
3. Tính prefix function của mẫu, hiểu mỗi ô là độ dài border.
4. Quét văn bản với trạng thái j; chỉ chuyển lui trong mẫu.
5. Khi j bằng độ dài mẫu, ghi đúng vị trí bắt đầu rồi giữ border cho lần tiếp theo.
6. Tính cả bộ nhớ lưu kết quả và chi phí xuất đáp án.
7. Thử các ca lặp dài, chồng lấn, rỗng và mẫu dài hơn văn bản.
8. Đối chiếu với cách trực tiếp trên dữ liệu nhỏ trước khi dựa vào kết quả trên ca lớn.

Hai cập nhật cốt lõi cần gắn với ý nghĩa của chúng:

\[
\boxed{j\leftarrow\pi[j-1]}
\]

giữ lại border dài nhất còn có thể dùng sau thất bại, còn:

\[
\boxed{\text{start}=i-m+1}
\]

chuyển vị trí kết thúc thành vị trí bắt đầu khi đã khớp đủ mẫu.

Nhờ tái sử dụng phần đã khớp, prefix function và KMP giải bài tìm một mẫu trong thời gian tuyến tính, đồng thời cung cấp cấu trúc border để xử lý các bài về chồng lấn, chu kỳ và số lần xuất hiện của tiền tố.
