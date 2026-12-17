# Tìm mẫu và đếm lần xuất hiện bằng thứ tự hậu tố

Khi một văn bản cố định phải trả lời nhiều truy vấn mẫu, có thể xây suffix array một lần rồi tìm từng mẫu trong thứ tự hậu tố. Một lần xuất hiện của mẫu tại vị trí i tương ứng đúng một hậu tố bắt đầu tại i có mẫu làm tiền tố.

Những hậu tố cùng bắt đầu bằng một mẫu nằm liên tiếp trong suffix array. Vì vậy tìm mẫu không cần duyệt toàn văn bản cho mỗi truy vấn: tìm biên trái và biên phải của nhóm đó bằng tìm kiếm nhị phân, rồi lấy độ dài khoảng để đếm số lần.

Bài học dùng phép so tiền tố ba trạng thái, xử lý nhất quán hai biên trên đoạn nửa mở và xây chương trình C++17 cho nhiều mẫu trên một văn bản tĩnh. Các lần chồng lấn được tính đầy đủ, còn việc liệt kê vị trí theo thứ tự xuất hiện được phân biệt với việc chỉ đếm.

## 1. Một lần xuất hiện tương ứng một hậu tố

Cho văn bản T không rỗng, độ dài n, đánh chỉ số từ 0. Mẫu P không rỗng có độ dài m.

P xuất hiện tại vị trí i khi:

\[
0\le i\le n-m,
\qquad T[i,i+m)=P.
\]

Điều kiện này tương đương hậu tố T[i,n) bắt đầu bằng P. Hậu tố có thể dài hơn mẫu; không cần toàn bộ hậu tố bằng đúng mẫu.

Ví dụ T=`banana`, P=`ana`:

- Hậu tố tại 1 là `anana`, bắt đầu bằng `ana`.
- Hậu tố tại 3 là `ana`, cũng bắt đầu bằng `ana`.

Cả hai tạo một lần xuất hiện. Nếu chỉ tìm hậu tố bằng đúng P, chương trình sẽ nhận vị trí 3 nhưng bỏ vị trí 1.

### Các lần chồng lấn vẫn là các vị trí khác nhau

Hai lần `ana` ở 1 và 3 dùng chung kí tự tại vị trí 3. Chúng vẫn có hai vị trí bắt đầu khác nhau và tương ứng hai hậu tố khác nhau.

Một bài đếm mọi lần xuất hiện, cho phép chồng lấn, phải trả 2. Không loại một hậu tố vì đoạn khớp của nó giao với đoạn khớp ở hậu tố khác.

Nếu m>n, không hậu tố nào đủ dài để bắt đầu bằng P. Nếu m=n, chỉ có thể nhận vị trí 0 và chỉ khi nội dung bằng nhau. Nếu m=1, mỗi vị trí mang kí tự đó là một lần xuất hiện riêng.

## 2. Suffix array và chiều ánh xạ

Suffix array SA là một hoán vị của 0,1,...,n-1 sao cho các hậu tố T[SA[r],n) tăng theo thứ tự từ điển.

Với T=`banana`:

| Hạng r | SA[r] | Hậu tố |
|---:|---:|---|
| 0 | 5 | a |
| 1 | 3 | ana |
| 2 | 1 | anana |
| 3 | 0 | banana |
| 4 | 4 | na |
| 5 | 2 | nana |

SA=[5,3,1,0,4,2]. Trong bài tìm mẫu, tìm kiếm nhị phân chạy trên **hạng r**. Khi so với mẫu, dùng hậu tố bắt đầu tại SA[r], không phải tại r.

Sau khi tìm được khoảng hạng [left,right), các vị trí xuất hiện thật nằm trong:

\[
SA[left],SA[left+1],\ldots,SA[right-1].
\]

Độ dài khoảng là số lần xuất hiện:

\[
\operatorname{count}(P)=right-left.
\]

Không cần mảng rank nghịch đảo để thực hiện các truy vấn này. Rank hữu ích cho một số truy vấn hậu tố khác, nhưng tìm mẫu ở đây chỉ dùng SA đi từ hạng sang vị trí.

## 3. Vì sao các hậu tố có mẫu làm tiền tố nằm liên tiếp?

Giả sử hai chuỗi x,z đều bắt đầu bằng P và x<y<z theo thứ tự từ điển. Nếu y không bắt đầu bằng P, xét nơi y khác P đầu tiên:

- Nếu kí tự tại đó nhỏ hơn kí tự tương ứng của P, y nhỏ hơn cả x,z.
- Nếu lớn hơn, y lớn hơn cả x,z.
- Nếu y kết thúc trước khi đọc hết P và phần đã đọc bằng nhau, y là một tiền tố thực sự của P nên cũng nhỏ hơn cả x,z.

Cả ba khả năng đều trái với việc y nằm giữa. Do đó y phải bắt đầu bằng P.

Áp dụng cho các hậu tố trong SA, nhóm phù hợp là một khoảng liên tiếp, có thể rỗng. Đây là tính đơn điệu cần cho hai lần tìm kiếm nhị phân.

### Ví dụ khoảng kết quả

Với `banana`:

| P | Khoảng hạng [left,right) | Các vị trí theo thứ tự SA | Số lần |
|---|---|---|---:|
| `a` | [0,3) | 5,3,1 | 3 |
| `ana` | [1,3) | 3,1 | 2 |
| `na` | [4,6) | 4,2 | 2 |
| `bana` | [3,4) | 0 | 1 |
| `banana` | [3,4) | 0 | 1 |
| `ananas` | [3,3) | Rỗng | 0 |
| `x` | [6,6) | Rỗng | 0 |

Một khoảng rỗng không nhất thiết nằm ở 0. Với `x`, mọi hậu tố đều đứng trước mẫu nên cả hai biên bằng n. Với `ananas`, vị trí chèn nằm giữa nhóm bắt đầu bằng a và hậu tố bắt đầu bằng b.

## 4. Phép so ba trạng thái giữa hậu tố và mẫu

Ta không muốn so toàn bộ hậu tố với P rồi chỉ nhận trường hợp bằng nhau. Ta muốn phân loại một hậu tố thành ba vùng trong thứ tự SA:

- -1: hậu tố nằm trước vùng những chuỗi bắt đầu bằng P.
- 0: hậu tố bắt đầu bằng toàn bộ P.
- +1: hậu tố nằm sau vùng đó.

Cụ thể, so từ đầu hậu tố và mẫu:

1. Nếu gặp hai kí tự khác nhau, trả -1 hoặc +1 theo thứ tự kí tự.
2. Nếu hậu tố hết trước khi hết P và phần trước bằng nhau, trả -1.
3. Nếu đã đọc hết P, trả 0, dù hậu tố có còn kí tự phía sau.

### Ví dụ với P=`ana`

```text
hậu tố "a"       => -1, vì hết trước khi đủ mẫu
hậu tố "ana"     =>  0
hậu tố "anana"   =>  0, dù không bằng toàn bộ mẫu như hai string
hậu tố "banana"  => +1, vì b > a
```

Theo thứ tự suffix array, kết quả phép so có dạng:

```text
-1, -1, ... | 0, 0, ... | +1, +1, ...
```

Mỗi vùng có thể không có phần tử. Không xuất hiện một hậu tố không khớp chen giữa hai hậu tố khớp.

### Đây là phép so phục vụ nhóm tiền tố

Kết quả 0 ở đây có nghĩa “mẫu là tiền tố của hậu tố”, không có nghĩa hai chuỗi bằng nhau hoàn toàn. Vì vậy không dùng nó như một comparator < tùy ý để sắp một tập gồm cả các mẫu và hậu tố.

Suffix array đã được sắp bằng thứ tự từ điển thật. Phép so ba trạng thái chỉ được dùng để tìm hai biên của một nhóm liên tiếp trong mảng đã sắp đó.

### Hàm so không tạo substring

```cpp
int compareSuffixWithPattern(const string& text, int start,
                             const string& pattern) {
    int position = start;
    int n = static_cast<int>(text.size());

    for (unsigned char wanted : pattern) {
        if (position == n) {
            return -1;
        }
        unsigned char current =
            static_cast<unsigned char>(text[position]);
        if (current < wanted) {
            return -1;
        }
        if (current > wanted) {
            return 1;
        }
        ++position;
    }
    return 0;
}
```

Hàm đọc trực tiếp trên text. Một phép so mất O(m) trong cận trên, có thể dừng sớm nếu gặp kí tự khác hoặc hết hậu tố.

Chuyển byte sang unsigned char giúp phép so kí tự dùng cùng miền 0 tới 255 với cách mã hóa xây SA trong mã hoàn chỉnh. Với a-z, điều này cũng đúng với thứ tự chữ cái của bài.

Không lấy text.substr(start) trong mỗi bước nhị phân rồi bỏ qua chi phí sao chép cả hậu tố. Tìm kiếm chỉ cần đọc tới khi kết luận được quan hệ với mẫu.

## 5. Biên trái: hậu tố đầu tiên không đứng trước nhóm

Biên trái left là hạng nhỏ nhất có kết quả so >=0. Các hậu tố kết quả -1 nằm trước left; các hậu tố từ left trở đi có kết quả 0 hoặc +1.

Dùng đoạn tìm kiếm nửa mở với low=0,high=n:

```cpp
while (low < high) {
    int middle = low + (high - low) / 2;
    int relation = compareSuffixWithPattern(text, SA[middle], pattern);
    if (relation < 0) {
        low = middle + 1;
    } else {
        high = middle;
    }
}
left = low;
```

Bất biến là mọi hạng nhỏ hơn low đã được biết có quan hệ <0, mọi hạng từ high trở đi đã được biết có quan hệ >=0. Khoảng [low,high) còn chứa ranh giới chưa xác định.

Nếu middle thuộc vùng -1, biên phải nằm sau middle. Nếu middle thuộc vùng 0 hoặc +1, nó có thể chính là biên hoặc biên còn ở trước, nên giữ middle bằng high=middle.

Khi low=high, toàn bộ vùng chưa xác định hết và đó là biên trái, kể cả giá trị n nếu không có hậu tố nào đủ lớn.

## 6. Biên phải: hậu tố đầu tiên đứng sau nhóm

Biên phải right là hạng nhỏ nhất có kết quả so >0. Các hậu tố kết quả -1 hoặc 0 nằm trước right; các hậu tố từ right trở đi có kết quả +1.

```cpp
low = 0;
high = n;
while (low < high) {
    int middle = low + (high - low) / 2;
    int relation = compareSuffixWithPattern(text, SA[middle], pattern);
    if (relation <= 0) {
        low = middle + 1;
    } else {
        high = middle;
    }
}
right = low;
```

Khác biệt nằm ở dấu bằng: biên phải bỏ qua cả những hậu tố đã khớp mẫu, còn biên trái giữ khả năng chọn hậu tố khớp đầu tiên.

Khoảng [left,right) chứa đúng mọi quan hệ 0. Nếu không có hậu tố khớp, hai biên bằng nhau và số đếm bằng 0; không cần truy cập SA[left] để thử xác nhận khi left có thể bằng n.

### Vì sao không dùng cùng điều kiện ở cả hai vòng?

Nếu cả hai vòng đều tìm quan hệ >=0, chúng trả cùng một biên và mọi số đếm đều thành 0. Nếu cả hai đều tìm quan hệ >0 cũng vậy.

Một cách tổ chức khác có thể đúng, nhưng phải nêu rõ một vòng tìm phần tử đầu tiên thuộc nhóm và một vòng tìm phần tử đầu tiên sau nhóm. Chỉ tên biến lower,upper không đủ bảo đảm chúng đang có ý nghĩa đó.

### Không cần chế tạo một chuỗi “mẫu cộng một”

Có cách diễn đạt biên phải bằng một khóa lớn hơn mọi chuỗi bắt đầu bằng P. Tạo khóa đó bằng cách tùy tiện nối một kí tự hoặc tăng kí tự cuối dễ sai khi gặp kí tự lớn nhất, một miền byte tổng quát hoặc các quy tắc bảng chữ khác.

Phép so ba trạng thái đã cho một biên phải rõ ràng mà không cần chế tạo khóa giới hạn. Điều kiện <=0 bỏ qua chính xác toàn bộ nhóm tiền tố.
## 7. Liệt kê vị trí và yêu cầu thứ tự đầu ra

Khi đã có [left,right), có thể lấy mọi vị trí xuất hiện bằng cách duyệt SA trong khoảng đó. Chi phí O(z), với z=right-left là số lần xuất hiện.

Nhưng các vị trí đang theo thứ tự **hậu tố**, không theo thứ tự văn bản. Với P=`ana` trong `banana`, khoảng chứa các vị trí 3 rồi 1. Nếu đề yêu cầu các vị trí tăng dần, phải đổi thành 1 rồi 3.

Một cách trực tiếp là sao chép z vị trí ra một vector rồi sort, thêm O(z log z) thời gian và O(z) bộ nhớ. Nếu chỉ cần đếm, không làm bước này: độ dài khoảng đã là đáp án.

Nếu đề chỉ cần một vị trí bất kỳ, lấy SA[left] khi left<right. Nếu cần vị trí xuất hiện sớm nhất, SA[left] không nhất thiết là vị trí nhỏ nhất. Có thể quét z phần tử để lấy min, hoặc tiền xử lý cấu trúc RMQ trên **giá trị SA** để lấy min của đoạn hạng nếu có rất nhiều truy vấn như vậy.

RMQ trên SA để lấy vị trí sớm nhất khác RMQ trên LCP để lấy độ dài tiền tố chung. Hai mảng có ý nghĩa và phép trả lời khác nhau, dù đều dùng một khoảng hạng.

### Số lần chồng lấn và số lần không chồng lấn

Khoảng kết quả đếm mọi vị trí, nên tự nhiên bao gồm chồng lấn. Ví dụ T=`aaaaa`,P=`aaa` cho ba vị trí 0,1,2, tức số đếm bằng 3.

Nếu cần chọn tối đa những lần không chồng lấn, chỉ số lượng 3 chưa đủ. Có thể lấy các vị trí, sắp tăng, rồi chọn tham lam vị trí sớm nhất cách vị trí vừa chọn ít nhất m. Với ví dụ trên, chỉ chọn được một lần.

Đây là công việc bổ sung sau tìm nhóm, có chi phí theo số kết quả. Không ghi ngay right-left làm đáp án cho một bài có điều kiện không chồng lấn.

## 8. Bài toán hoàn chỉnh

Cho văn bản T không rỗng chỉ gồm các chữ thường a-z và Q mẫu truy vấn không rỗng, cũng chỉ gồm a-z. Với mỗi mẫu, in số lần nó xuất hiện liên tiếp trong T. Cho phép các lần xuất hiện chồng lấn.

Ràng buộc:

\[
1\le n=|T|\le200000,
\qquad 1\le Q\le200000,
\]

\[
R=\sum_{j=1}^{Q}|P_j|\le10^6.
\]

Ngân sách bộ nhớ minh họa là 128 MiB. Văn bản cố định trong tất cả truy vấn. Mẫu có thể dài hơn văn bản hoặc trùng với một mẫu đã hỏi trước đó.

### Dữ liệu vào và ra

Dòng đầu chứa T. Dòng thứ hai chứa Q. Q dòng sau chứa từng mẫu. Không có khoảng trắng bên trong các chuỗi.

In Q dòng, dòng thứ j là số lần mẫu thứ j xuất hiện trong T.

Ví dụ vào:

```text
banana
7
a
ana
na
bana
banana
ananas
x
```

Ví dụ ra:

```text
3
2
2
1
1
0
0
```

Ví dụ vào khác:

```text
aaaaa
4
a
aa
aaa
aaaaaa
```

Ví dụ ra:

```text
5
4
3
0
```

Không bỏ qua m-1 kí tự sau mỗi lần khớp; các vị trí bắt đầu đều được đếm thông qua từng hậu tố.

## 9. Cài đặt C++17 đầy đủ

Phần dựng SA dùng doubling trên các vòng dịch của dãy có sentinel 0. Byte thật được mã hóa thành 1 tới 256, nên sentinel riêng và nhỏ nhất. Mỗi vòng sắp cặp hạng bằng counting sort ổn định, mất O(n), và có O(log n) vòng.

Sau khi sắp, bỏ vị trí sentinel để chỉ trả các hậu tố không rỗng của văn bản gốc. Các truy vấn sau không tiếp xúc với sentinel và không cần biết những mảng hạng nội bộ của phần dựng.

```cpp
#include <algorithm>
#include <iostream>
#include <string>
#include <utility>
#include <vector>
using namespace std;

vector<int> buildSuffixArray(const string& text) {
    int n = static_cast<int>(text.size());
    if (n == 0) {
        return {};
    }
    int N = n + 1;
    constexpr int ALPHABET = 257;
    vector<int> symbols(N, 0);
    for (int i = 0; i < n; ++i) {
        symbols[i] = static_cast<unsigned char>(text[i]) + 1;
    }

    vector<int> order(N), classes(N), shifted(N), newClasses(N);
    vector<int> count(max(N, ALPHABET), 0);
    for (int symbol : symbols) {
        ++count[symbol];
    }
    for (int c = 1; c < ALPHABET; ++c) {
        count[c] += count[c - 1];
    }
    for (int i = N - 1; i >= 0; --i) {
        order[--count[symbols[i]]] = i;
    }

    int classCount = 1;
    classes[order[0]] = 0;
    for (int i = 1; i < N; ++i) {
        if (symbols[order[i]] != symbols[order[i - 1]]) {
            ++classCount;
        }
        classes[order[i]] = classCount - 1;
    }

    int length = 1;
    while (length < N && classCount < N) {
        for (int i = 0; i < N; ++i) {
            shifted[i] = order[i] - length;
            if (shifted[i] < 0) {
                shifted[i] += N;
            }
        }

        fill(count.begin(), count.begin() + classCount, 0);
        for (int position : shifted) {
            ++count[classes[position]];
        }
        for (int c = 1; c < classCount; ++c) {
            count[c] += count[c - 1];
        }
        for (int i = N - 1; i >= 0; --i) {
            int position = shifted[i];
            order[--count[classes[position]]] = position;
        }

        int newClassCount = 1;
        newClasses[order[0]] = 0;
        for (int i = 1; i < N; ++i) {
            int current = order[i];
            int previous = order[i - 1];
            int currentSecond = current + length;
            int previousSecond = previous + length;
            if (currentSecond >= N) {
                currentSecond -= N;
            }
            if (previousSecond >= N) {
                previousSecond -= N;
            }

            pair<int, int> currentKey = {
                classes[current], classes[currentSecond]
            };
            pair<int, int> previousKey = {
                classes[previous], classes[previousSecond]
            };
            if (currentKey != previousKey) {
                ++newClassCount;
            }
            newClasses[current] = newClassCount - 1;
        }
        classes.swap(newClasses);
        classCount = newClassCount;
        if (length >= N - length) {
            break;
        }
        length *= 2;
    }

    vector<int> suffixArray;
    suffixArray.reserve(n);
    for (int position : order) {
        if (position != n) {
            suffixArray.push_back(position);
        }
    }
    return suffixArray;
}

// -1: truoc nhom, 0: pattern la tien to, +1: sau nhom.
int compareSuffixWithPattern(const string& text, int start,
                             const string& pattern) {
    int position = start;
    int n = static_cast<int>(text.size());
    for (unsigned char wanted : pattern) {
        if (position == n) {
            return -1;
        }
        unsigned char current =
            static_cast<unsigned char>(text[position]);
        if (current < wanted) {
            return -1;
        }
        if (current > wanted) {
            return 1;
        }
        ++position;
    }
    return 0;
}

pair<int, int> findPatternRange(const string& text,
                                const vector<int>& suffixArray,
                                const string& pattern) {
    int n = static_cast<int>(suffixArray.size());
    auto compareAt = [&](int rank) {
        return compareSuffixWithPattern(text, suffixArray[rank], pattern);
    };

    int low = 0;
    int high = n;
    while (low < high) {
        int middle = low + (high - low) / 2;
        if (compareAt(middle) < 0) {
            low = middle + 1;
        } else {
            high = middle;
        }
    }
    int left = low;

    low = 0;
    high = n;
    while (low < high) {
        int middle = low + (high - low) / 2;
        if (compareAt(middle) <= 0) {
            low = middle + 1;
        } else {
            high = middle;
        }
    }
    return {left, low};
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    string text;
    if (!(cin >> text)) {
        return 0;
    }
    vector<int> suffixArray = buildSuffixArray(text);

    int queryCount;
    cin >> queryCount;
    for (int i = 0; i < queryCount; ++i) {
        string pattern;
        cin >> pattern;
        auto range = findPatternRange(text, suffixArray, pattern);
        cout << range.second - range.first << '\n';
    }
    return 0;
}
```

### Vì sao không dùng string::compare toàn hậu tố làm cả hai biên?

Thứ tự thật cho `ana`<`anana`, vì chuỗi ngắn là tiền tố của chuỗi dài. Nhưng truy vấn mẫu `ana` phải coi cả hai hậu tố đó thuộc nhóm khớp.

Một phép equal_range dựa trên bằng nhau của toàn string có thể chỉ tìm hậu tố đúng bằng mẫu. Muốn dùng một hàm thư viện cho nhóm tiền tố, phải thiết kế các comparator và khóa biên có hợp đồng tương ứng. Mã trên viết rõ hai vòng tìm kiếm nên điều kiện khớp không bị lẫn với bằng nhau toàn chuỗi.

### Cách dựng SA phù hợp với phép so truy vấn

Hàm dựng mã hóa byte theo thứ tự unsigned char cộng 1. Hàm so mẫu cũng so các byte như unsigned char. Nhờ đó thứ tự mà tìm kiếm dựa vào là cùng thứ tự đã dùng lúc sắp hậu tố.

Không xây SA theo một thứ tự kí tự rồi dùng một thứ tự khác ở truy vấn. Khi ấy dãy quan hệ -1,0,+1 có thể không còn đơn điệu, làm hai vòng nhị phân sai dù từng phép so riêng lẻ có vẻ hợp lý.

### Vòng đời bộ nhớ

Các mảng symbols,order,classes,shifted,newClasses,count chỉ dùng trong buildSuffixArray và được giải phóng khi hàm trả về. Sau đó giữ văn bản, SA và mẫu đang đọc.

Không lưu toàn bộ mẫu trong chương trình này, nên tổng độ dài R không phải lượng kí tự phải giữ cùng lúc. Nếu cần lưu các truy vấn để xử lý một cách khác, bộ nhớ đó phải được tính thêm.

Các chỉ số dùng int vì n và các mảng n+1 nằm trong cận đã cho. Mỗi số lần không vượt n, nên cũng vừa int. Nếu tiếp tục cộng tổng số lần của Q truy vấn, tổng có thể tới Q*n và nên dùng long long theo ràng buộc bài.

## 10. Chứng minh tính đúng của lời giải

### Suffix array được xây theo thứ tự hậu tố

Khởi tạo sắp các khối dài 1 theo mã kí tự. Khi biết hạng khối dài k, một khối dài 2k có khóa là cặp hạng hai nửa.

Dịch các vị trí trong order đi -k tạo thứ tự theo nửa sau. Counting sort ổn định theo nửa đầu sắp đúng toàn bộ cặp. Nén các cặp bằng nhau tạo đúng hạng cho vòng tiếp theo.

Khi đã xét đủ một vòng hoặc mọi lớp khác nhau, order là thứ tự các vòng dịch của dãy có sentinel. Sentinel riêng và nhỏ nhất bảo đảm thứ tự các vòng bắt đầu trong văn bản trùng thứ tự hậu tố gốc. Bỏ vị trí sentinel cho đúng SA của T.

### Phép so nhận đúng một lần xuất hiện

Hàm compare trả 0 đúng khi đọc hết mọi kí tự mẫu mà không gặp khác biệt và không hết hậu tố quá sớm. Đây chính là điều kiện T[start,start+m)=P.

Mỗi vị trí start hợp lệ tương ứng một hậu tố duy nhất trong SA, nên không bỏ hoặc nhân đôi lần xuất hiện. Những đoạn chồng lấn có start khác nhau vẫn là những hậu tố khác nhau.

### Hai biên bao trọn và chỉ chứa nhóm khớp

Tính liên tiếp của nhóm chung tiền tố làm dãy compare theo SA có các vùng -1,0,+1 theo thứ tự. Vòng thứ nhất tìm phần tử đầu không thuộc vùng -1; vòng thứ hai tìm phần tử đầu thuộc vùng +1.

Vì vậy mọi phần tử của [left,right) và chỉ những phần tử đó có quan hệ 0. Số phần tử right-left là đúng số lần mẫu xuất hiện. Nếu nhóm rỗng, cả hai vòng trả cùng ranh giới và đáp án là 0.

## 11. Phân tích thời gian và bộ nhớ

Gọi R là tổng độ dài mẫu. Dựng SA bằng counting-sort doubling mất O(n log(n+1)) thời gian, O(n) bộ nhớ với bảng mã byte cố định.

Mỗi truy vấn có hai lần nhị phân, mỗi lần O(log(n+1)) bước. Một phép so có thể đọc O(m) kí tự, nên cận đơn giản của truy vấn là:

\[
O\bigl(m\log(n+1)\bigr).
\]

Cộng các truy vấn cho tổng:

\[
O\bigl(n\log(n+1)+R\log(n+1)+Q\bigr).
\]

Vì mỗi mẫu không rỗng, Q<=R; có thể gộp phần Q vào cận theo R. Việc đọc mẫu dài hơn văn bản vẫn mất thời gian theo độ dài đầu vào, kể cả một phép so đã dừng sớm.

Không ghi truy vấn O(log n) nếu vẫn so kí tự trực tiếp từ đầu ở mỗi bước. Chỉ số giữa được tìm trong O(1), nhưng quan hệ giữa hậu tố và mẫu không có sẵn miễn phí.

Nếu phải liệt kê z kết quả, cộng ít nhất O(z) thời gian xuất. Nếu cần sắp vị trí theo văn bản bằng sort, còn cộng O(z log z). Bài hoàn chỉnh chỉ in số đếm nên tránh chi phí này.

Bộ nhớ đỉnh của phần dựng gồm sáu vùng int kích thước xấp xỉ n+1 và mảng SA đang được tạo. Với int 4 byte và n=200000, các vùng số nguyên đó xấp xỉ 5.6 MB, ngoài văn bản và chi phí cấp phát. Sau khi dựng, chỉ giữ SA, văn bản và mẫu hiện tại.

Bộ nhớ tổng theo mã là O(n+m_max), với m_max là độ dài mẫu lớn nhất đang đọc. Nếu ghi đơn giản O(n+R), đó là một cận trên nhưng không phản ánh việc chương trình không giữ đồng thời mọi mẫu.
## 12. Khi nào chọn tìm mẫu bằng suffix array?

Suffix array lập chỉ mục theo văn bản. Bộ chỉ mục không phụ thuộc những mẫu sẽ hỏi, nên có thể đọc các truy vấn lần lượt sau khi đã xây xong.

| Tình huống | Điều cần cân nhắc |
|---|---|
| Chỉ một mẫu và một văn bản | KMP hoặc Z function có thể giải chính xác trong O(n+m), không cần sắp mọi hậu tố |
| Nhiều mẫu lần lượt trên một văn bản cố định | Có thể dùng lại SA và trả từng truy vấn bằng khoảng hậu tố |
| Biết toàn bộ nhiều mẫu trước khi quét văn bản | Aho–Corasick là một hướng phù hợp để gộp mẫu và quét văn bản |
| Văn bản cố định, cần truy vấn số lần theo lớp đoạn con | Suffix automaton với số đếm endpos là một lựa chọn khác |
| Đã cần SA,LCP cho các truy vấn cấu trúc hậu tố khác | Dùng lại SA để tìm mẫu có thể tránh một bộ chỉ mục thứ hai |

Không có một cấu trúc tốt nhất chỉ từ việc “nhiều mẫu”. Cần xem dữ liệu nào cố định, tổng độ dài mẫu, yêu cầu trả ngay hay xử lý offline, các truy vấn khác trong bài và ngân sách bộ nhớ.

Chương trình của bài là một cách tìm chính xác theo thứ tự hậu tố. Nó không dùng hashing và không có sai số do va chạm hash. Điều đó không miễn việc kiểm tra bảng chữ, mã dựng SA và các bất biến tìm biên.

### LCP có thể giúp giảm việc đọc lại kí tự

Ở phiên bản cơ bản, hai bước nhị phân khác nhau có thể so lại một tiền tố dài của cùng mẫu từ đầu. Đó là nguồn của hệ số m trong O(m log n).

Những biến thể tìm kiếm có dùng thông tin LCP ở các biên hoặc giữa các hậu tố có thể tránh một phần công việc lặp lại. Nhưng phải giữ đúng thông tin đã biết giữa **mẫu và từng hậu tố liên quan**, rồi chứng minh vị trí được bỏ qua chắc chắn khớp.

Không được lấy độ khớp tại một middle cũ làm điểm bắt đầu chung cho mọi middle mới. Hai hậu tố khác nhau không tự có phần đầu bằng nhau ở độ dài đó. Nếu muốn tăng tốc bằng LCP hoặc RMQ, cần bổ sung một thuật toán cụ thể và tính lại tiền xử lý, thời gian, bộ nhớ.

Việc chỉ xây thêm mảng LCP rồi giữ nguyên hàm compare từ đầu như mã hiện tại không thay đổi cận truy vấn. Cận phải phản ánh những thao tác thật sự đang được thực hiện.

### Nhiều mẫu trùng nhau

Các truy vấn không sửa văn bản hoặc SA, nên cùng một mẫu luôn cho cùng khoảng và số đếm. Nếu có rất nhiều mẫu trùng, có thể cân nhắc lưu kết quả theo nội dung mẫu để dùng lại.

Bước lưu này dùng thêm bộ nhớ cho khóa và kết quả; nếu dùng bảng băm, vẫn cần phép bằng nhau thật của khóa chuỗi. Không biến mẫu thành một hash duy nhất rồi mặc nhiên coi mọi mẫu cùng hash là trùng nội dung.

Mã hoàn chỉnh xử lý độc lập từng mẫu theo cận đã nêu, không cần một bộ nhớ cache để đúng hoặc để giữ mức độ phức tạp công bố.

## 13. Hợp đồng đầu vào và những biến thể chưa được giải

### Mẫu rỗng

Bài không nhận mẫu rỗng. Nếu quy ước mẫu rỗng xuất hiện tại mọi ranh giới, văn bản dài n có n+1 vị trí, kể cả ranh giới sau kí tự cuối.

SA hiện chỉ chứa n hậu tố không rỗng. Nếu đưa chuỗi mẫu rỗng vào hàm compare, nó trả 0 cho mọi hậu tố và khoảng có độ dài n, không phải n+1. Đây là hợp đồng khác cần xử lý riêng nếu đề cho phép.

Không cộng thêm 1 vào mọi số đếm để sửa mẫu rỗng: với mẫu không rỗng, mỗi hậu tố trong khoảng đã là đúng một lần xuất hiện và không thiếu một vị trí nguồn nào.

### Văn bản hoặc mẫu có khoảng trắng

Cin >> chỉ phù hợp định dạng các chuỗi không chứa khoảng trắng. Nếu văn bản là một dòng có dấu cách, cần đổi cách đọc, đồng thời chốt khoảng trắng có được coi là kí tự mẫu hay không.

Hàm dựng SA trong ví dụ mã hóa byte, nhưng cách main nhận dữ liệu là một phần của lời giải. Một hàm xử lý được byte không có nghĩa định dạng đọc đã tự nhận mọi loại văn bản.

### Thứ tự từ điển và Unicode

Cả xây SA và tìm biên dùng cùng thứ tự byte unsigned. Với a-z, thứ tự này chính là thứ tự kí tự cần dùng.

Với văn bản Unicode, chuỗi UTF-8 có nhiều byte cho một kí tự. Cần phân biệt chỉ số byte, mã kí tự và kí tự hiển thị; một truy vấn bắt đầu tại byte không tương ứng đầu một kí tự có thể không thuộc mô hình bài toán mong muốn.

Nếu đề cần thứ tự ngôn ngữ hoặc chuẩn hóa các cách viết khác nhau thành cùng một nội dung, phải xây biểu diễn phù hợp trước. Mã so byte không tự thực hiện chuẩn hóa hay so không phân biệt hoa–thường.

### Văn bản cập nhật sau khi xây

Sửa văn bản có thể đổi thứ tự nhiều hậu tố. Ngay cả nối thêm một kí tự cũng không bảo đảm các hậu tố cũ giữ thứ tự tương đối.

Ví dụ T=`aa` có SA=[1,0]. Nối b thành `aab` cho SA=[0,1,2]. Do đó không cập nhật một chỉ mục bằng cách chỉ chèn hậu tố mới rồi giữ nguyên thứ tự cũ mà không có một thuật toán thích hợp.

Mã của bài làm việc với văn bản tĩnh. Nếu đề có cập nhật, cần thiết kế theo ràng buộc mới hoặc dựng lại khi chi phí cho phép.

### Điều kiện vị trí và kiểu mẫu khác

Nếu chỉ đếm những lần có vị trí bắt đầu trong một khoảng nguồn [A,B], nhóm [left,right) trong SA vẫn xác định nội dung khớp nhưng chưa áp điều kiện vị trí. Cần đếm thêm những SA[r] nằm trong [A,B], không lấy ngay toàn bộ right-left.

Một truy vấn có kí tự đại diện, cho phép sai một số kí tự hoặc tìm dãy con không liên tiếp cũng không còn là nhóm tiền tố chính xác của một mẫu literal như bài này. Không thay một phép so kí tự rồi mặc nhiên giữ mọi chứng minh về một khoảng liên tiếp.

Tương tự, bài tìm cả từ có ranh giới từ cần kiểm tra thêm kí tự trước–sau hoặc dùng một mô hình token thích hợp. Một lần xuất hiện liên tiếp trong văn bản chưa chắc là một từ độc lập theo hợp đồng khác.

## 14. Các lỗi thường gặp khi tìm hai biên

| Lỗi | Hậu quả hoặc cách sửa |
|---|---|
| So hậu tố bắt đầu tại middle thay vì SA[middle] | Tìm trên thứ tự vị trí nguồn không đơn điệu thay vì thứ tự hậu tố |
| Chỉ nhận khi toàn hậu tố bằng mẫu | Bỏ các hậu tố dài hơn nhưng bắt đầu bằng mẫu |
| Trả 0 khi hậu tố hết sớm | Nhận một đoạn không đủ độ dài; hậu tố ngắn hơn mẫu phải trả -1 |
| Trả +1 ngay khi hết mẫu mà hậu tố còn kí tự | Đẩy các lần khớp dài hơn ra khỏi vùng 0 |
| Dùng relation<0 ở cả hai vòng | Hai biên bằng nhau ngay cả khi có nhiều lần khớp |
| Dùng relation<=0 ở cả hai vòng | Cũng tìm hai lần cùng một biên, không cho nhóm cần đếm |
| Không dùng middle+1 khi loại nửa trái | Có thể không thu hẹp khoảng và lặp vô hạn |
| Đọc SA[left] trước khi biết left<n | Có thể truy cập ngoài mảng khi mẫu lớn hơn mọi hậu tố |
| Lấy right-left+1 với khoảng [left,right) | Thừa một lần vì right là cận không lấy |
| Sắp SA theo một thứ tự byte và so mẫu theo thứ tự khác | Mất tính đơn điệu của phép so |
| Trả các SA trong khoảng như vị trí tăng dần | Chúng đang theo thứ tự từ điển của hậu tố |
| Dùng right-left cho bài không chồng lấn | Chưa áp điều kiện khoảng cách giữa các lần |
| Không loại vị trí sentinel khỏi SA | Mảng truy vấn không còn đúng n hậu tố của text gốc |
| Tạo cả string hậu tố ở mọi phép so | Có thể làm chi phí sao chép lớn hơn cận so mẫu đã tính |
| Ghi truy vấn O(log n) chỉ vì có binary search | Bỏ chi phí đọc tới m kí tự của mỗi phép so |

### Dấu bằng quyết định nhóm khớp

Điểm khác nhau giữa hai vòng chỉ là `<0` và `<=0`, nhưng nó phản ánh hai mệnh đề khác nhau: “đã ở nhóm hoặc sau nhóm” và “đã đi qua cả nhóm”. Cần viết ý nghĩa đó trước rồi chọn điều kiện, thay vì nhớ máy móc hai đoạn mã gần giống nhau.

Một lỗi khó thấy là dùng phép so full string cho biên trái nhưng phép so tiền tố cho biên phải mà không kiểm tra tương thích. Có những cách kết hợp đúng, nhưng phải chứng minh cả hai biên cùng mô tả nhóm tiền tố cần đếm.

### Chỉ sửa một biến điều kiện chưa đủ nếu SA sai

Hai vòng nhị phân dựa vào mảng đã được sắp đúng. Nếu dựng SA sai, các giá trị compare có thể xen kẽ -1,0,+1 tùy vị trí; chỉnh dấu bằng có thể làm đúng một ví dụ nhưng không sửa căn nguyên.

Khi debug, tách kiểm tra bộ dựng SA, hàm so một hậu tố với mẫu và hai vòng tìm biên. Mỗi phần có một lời giải tham chiếu trực tiếp dễ viết trên dữ liệu nhỏ.

## 15. Tự tạo ca kiểm thử và đối chiếu

Các gợi ý dưới đây phục vụ quá trình luyện tập. Chúng chưa phải thông báo mã đã được biên dịch, đã chạy hay đã nhận Accepted.

### Các truy vấn nhỏ có thể tính bằng tay

| T | P | Vị trí đúng tăng dần | Số lần | Điều được kiểm tra |
|---|---|---|---:|---|
| `a` | `a` | 0 | 1 | Kích thước nhỏ nhất |
| `a` | `aa` | Rỗng | 0 | Hậu tố hết trước mẫu |
| `banana` | `ana` | 1,3 | 2 | Hậu tố dài hơn mẫu và chồng lấn |
| `banana` | `a` | 1,3,5 | 3 | Nhóm ở đầu SA |
| `banana` | `na` | 2,4 | 2 | Nhóm chạm cận phải n |
| `banana` | `banana` | 0 | 1 | Mẫu bằng toàn văn bản |
| `banana` | `ananas` | Rỗng | 0 | Mẫu gần giống một hậu tố rồi còn thừa kí tự |
| `banana` | `x` | Rỗng | 0 | Hai biên đều bằng n |
| `aaaaa` | `aaa` | 0,1,2 | 3 | Nhiều lần giao nhau |
| `abcabc` | `bc` | 1,4 | 2 | Một lần kết thúc đúng ở cuối văn bản |

Nên thêm mẫu nhỏ hơn mọi hậu tố, chẳng hạn T=`bbb`,P=`a`, để kiểm tra khoảng rỗng [0,0). Thử một mẫu không tồn tại nằm giữa hai nhóm trong thứ tự từ điển, không chỉ mẫu nằm ngoài toàn bộ mảng.

Hai trường hợp dễ bị trộn là “mẫu ngắn hơn một hậu tố và khớp hết mẫu” với “hậu tố ngắn hơn mẫu và khớp hết hậu tố”. Trường hợp thứ nhất là một lần xuất hiện, trường hợp thứ hai không phải.

### Lời giải tham chiếu tìm trực tiếp

Trên dữ liệu nhỏ, duyệt mọi start thỏa start+m<=n và so từng kí tự của P với T[start,start+m). Ghi tất cả các vị trí khớp, vẫn tăng start từng đơn vị để giữ các lần chồng lấn.

Số phần tử danh sách là số đếm tham chiếu. Nếu đã có khoảng [left,right), lấy mọi SA trong đó, sắp chúng tăng dần rồi đối chiếu với danh sách trực tiếp.

Đối chiếu cả danh sách, không chỉ số lượng. Hai tập vị trí sai có thể tình cờ có cùng số phần tử.

Để kiểm tra riêng bộ dựng, sắp các chỉ số hậu tố bằng phép so kí tự trực tiếp trên chuỗi nhỏ. Việc tham chiếu chậm không ảnh hưởng mục đích kiểm tra khi n nhỏ và giúp tránh dùng lại chính logic doubling cần xác minh.

### Kiểm tra hàm compare độc lập

Với mỗi hậu tố trên một ca nhỏ, tự xác định một trong ba kết quả:

- -1 nếu khác đầu theo hướng nhỏ hơn hoặc hết hậu tố trước mẫu.
- 0 nếu đọc hết mẫu mà không khác.
- +1 nếu gặp kí tự hậu tố lớn hơn trước khi đọc hết mẫu.

Thử sự khác nhau ngay ở kí tự đầu, ở gần cuối mẫu và sau một tiền tố chung rất dài. Không cần đọc phần đuôi hậu tố khi toàn bộ mẫu đã khớp.

Sau khi tính compare cho mọi hạng, dãy phải không giảm và chỉ có các vùng -1,0,+1 theo thứ tự. Nếu dãy không có tính chất ấy, cần kiểm tra SA hoặc sự nhất quán của thứ tự kí tự trước khi kiểm tra binary search.

### Bất biến của hai biên

Kết quả phải thỏa 0<=left<=right<=n. Với một mẫu cố định, có thể kiểm tra trên dữ liệu nhỏ:

- Mọi hạng trước left có compare<0.
- Mọi hạng trong [left,right) có compare=0.
- Mọi hạng từ right trở đi có compare>0.

Một kiểm tra cục bộ tương ứng là: nếu left>0, compare(left-1)<0; nếu left<n, compare(left)>=0; nếu right>0, compare(right-1)<=0; nếu right<n, compare(right)>0.

Các kiểm tra cục bộ dựa vào dãy đã đơn điệu. Trên ca nhỏ, kiểm tra toàn bộ các vùng giúp thấy rõ vị trí ranh giới và tránh tin vào tính đơn điệu khi SA đang sai.

### Các quan hệ giữa những truy vấn

Nếu P xuất hiện m lần, một tiền tố không rỗng ngắn hơn của P phải xuất hiện ít nhất m lần. Mỗi vị trí khớp P cũng khớp tiền tố ấy tại cùng vị trí.

Số lần của mẫu dài m không vượt max(0,n-m+1). Với mẫu một kí tự, nó bằng tần suất kí tự đó trong văn bản. Với văn bản toàn a dài n, mẫu toàn a dài m có n-m+1 lần khi m<=n, ngược lại bằng 0.

Cùng một mẫu được hỏi lại phải có cùng kết quả. Đổi thứ tự các truy vấn chỉ được đổi thứ tự các dòng đáp án, vì chúng không cập nhật chỉ mục.

Nếu nối một kí tự vào cuối văn bản và dựng lại chỉ mục đúng, số lần của một mẫu không rỗng cố định không giảm và tăng nhiều nhất 1: mọi lần cũ vẫn còn, một lần mới nếu có phải kết thúc ở kí tự vừa nối. Tính chất này nói về số lần, không nói rằng thứ tự hậu tố cũ giữ nguyên.

### Đổi tên kí tự và các biến đổi khác

Đổi tên kí tự bằng một ánh xạ một-một, áp dụng chung cho văn bản và mẫu, giữ nguyên mọi vị trí khớp và số đếm. Nếu ánh xạ không giữ thứ tự chữ, SA có thể thay đổi; phải dựng lại theo văn bản mới, không so mảng cũ từng ô.

Đảo ngược cả văn bản và mẫu giữ số lần xuất hiện, nhưng vị trí bắt đầu và thứ tự SA khác đi. Đây là phép kiểm tra số đếm bổ sung, không thay cho việc đối chiếu các biên theo mảng mới.

Những quan hệ này giúp phát hiện lỗi nhưng chưa chứng minh chương trình đúng trên mọi đầu vào. Vẫn cần các ca trực tiếp bao phủ hậu tố ngắn, hậu tố dài, nhóm chạm hai đầu và khoảng rỗng.

### Kiểm tra hiệu năng và đọc phản hồi

Văn bản toàn a cùng các mẫu có nhiều a tạo nhiều phép so tiền tố dài. Những mẫu gần khớp rồi khác ở kí tự cuối giúp quan sát chi phí đọc lại ở mỗi bước nhị phân, kể cả khi số lần bằng 0.

Nhiều truy vấn một kí tự kiểm tra việc không quét toàn bộ nhóm chỉ để đếm. Chẳng hạn rất nhiều truy vấn `a` trên văn bản toàn a vẫn chỉ cần lấy độ dài khoảng; không được tạo danh sách n vị trí cho mỗi truy vấn nếu đề chỉ hỏi số lượng.

Nếu bị Time Limit Exceeded, kiểm tra có dựng lại SA cho từng mẫu, tạo substring hậu tố trong comparator hoặc liệt kê mọi kết quả dù chỉ cần đếm hay không. Đánh giá theo tổng độ dài mẫu, không chỉ Q.

Nếu bị Wrong Answer, giữ một mẫu sai và văn bản nhỏ rồi in dãy compare theo hạng để kiểm tra ba vùng. Sau đó đối chiếu hai biên với một vòng quét tìm vùng 0. Nếu bị lỗi thực thi, ưu tiên kiểm tra SA còn sentinel, truy cập khi left=n, và việc đọc kí tự khi hậu tố đã hết.

Nếu bị Memory Limit Exceeded, xem có giữ mọi hậu tố dưới dạng string, mọi tầng hạng doubling hoặc toàn bộ danh sách vị trí cho tất cả truy vấn. Những dữ liệu đó không cần trong lời giải chỉ đếm của bài này.

## 16. Câu hỏi tự kiểm tra

1. **Một lần xuất hiện của P tại i tương ứng điều gì trong SA?** Hậu tố bắt đầu tại i có P làm tiền tố.
2. **Hậu tố dài hơn mẫu có được nhận không?** Có, nếu mọi kí tự của mẫu đã khớp từ đầu hậu tố.
3. **Vì sao nhóm phù hợp nằm liên tiếp?** Mọi chuỗi nằm giữa hai chuỗi chung một tiền tố trong thứ tự từ điển cũng có tiền tố ấy.
4. **Middle là vị trí nào?** Hạng trong SA; vị trí nguồn để so là SA[middle].
5. **Compare trả 0 có nghĩa hai string bằng nhau hoàn toàn không?** Không. Nó có nghĩa đã đọc hết mẫu và mẫu là tiền tố của hậu tố.
6. **Hai biên tìm quan hệ nào?** Left là phần tử đầu compare>=0; right là phần tử đầu compare>0.
7. **Vì sao số lần là right-left?** Khoảng kết quả nửa mở chứa đúng các hậu tố có compare=0.
8. **Có cần loại chồng lấn khi chỉ đếm mọi lần không?** Không. Mỗi vị trí bắt đầu là một lần riêng dù các đoạn có thể giao nhau.
9. **SA[left] có luôn là vị trí xuất hiện sớm nhất không?** Không. Nó là hậu tố khớp đầu tiên theo thứ tự từ điển; muốn vị trí nhỏ nhất cần lấy min trong khoảng.
10. **Một truy vấn cơ bản có cận thời gian gì?** O(|P| log(n+1)) khi so kí tự trực tiếp tại mỗi bước.
11. **Mẫu rỗng theo quy ước n+1 ranh giới có được giải sẵn không?** Không. Bài chỉ nhận mẫu không rỗng và SA chỉ chứa n hậu tố không rỗng.
12. **Có thể tiếp tục dùng SA cũ sau khi sửa văn bản không?** Không mặc nhiên. Thứ tự nhiều hậu tố có thể thay đổi; cần một cách cập nhật hoặc dựng lại phù hợp.

Khi dùng thứ tự hậu tố để tìm mẫu, hãy chốt rõ phép so tiền tố, ý nghĩa hai biên và dạng kết quả cần xuất. Một khoảng hạng đúng cho phép đếm nhanh, còn yêu cầu vị trí, không chồng lấn hoặc điều kiện bổ sung phải được giải và tính chi phí riêng trong toàn bộ lời giải.