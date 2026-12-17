# Giải Nim và các biến thể theo luật đề bài

Trong lập trình thi đấu, “có nhiều đống đá” chưa đủ để kết luận rằng đáp án là XOR kích thước các đống. Chỉ một thay đổi như “người lấy viên cuối thua” hoặc “mỗi lượt lấy tối đa k viên” cũng làm thay đổi cách đánh giá trạng thái.

Bài này tập trung vào việc đọc đúng luật, giải Nim chuẩn, xử lý Nim misère và nhận ra khi nào phải thay kích thước đống bằng giá trị Grundy. Mục tiêu là chọn được lời giải đúng với ràng buộc, cài đặt gọn và tự tạo ca kiểm thử trước khi nộp lên hệ thống chấm.

## 1. Chốt mô hình trước khi tính toán

Một trò chơi phù hợp với mô hình ở đây có hai người chơi luân phiên, không có yếu tố ngẫu nhiên, cả hai biết toàn bộ trạng thái và đều chơi tối ưu. Hai người có cùng tập nước đi hợp lệ tại một trạng thái. Mỗi nước đi làm tổng số đá giảm, nên ván chơi chắc chắn kết thúc.

Trước khi giải, hãy trả lời đủ các câu hỏi sau:

| Chi tiết cần đọc | Nim chuẩn | Thay đổi có thể làm công thức sai |
|---|---|---|
| Một lượt tác động lên đâu? | Đúng một đống | Hai đống cùng lúc, một đoạn liên tiếp |
| Được lấy bao nhiêu? | Số nguyên dương bất kỳ, không vượt số đá của đống | Tối đa k, chỉ lấy số thuộc tập S |
| Có thao tác nào khác? | Không | Chia một đống, nhập hai đống, thêm đá |
| Ai thắng? | Người không còn nước đi thua | Người lấy viên cuối thua |
| Các đống có độc lập không? | Có | Đụng đống này làm khóa đống khác |
| Trạng thái có thể lặp không? | Không | Được thêm lại đá, di chuyển hai chiều |

Gọi một trạng thái là:

- **Thắng**: người sắp đi có chiến lược buộc đối thủ thua.
- **Thua**: mọi nước đi hợp lệ đều đưa đối thủ đến một trạng thái thắng.

Trong luật chuẩn “không có nước đi thì thua”, trạng thái không còn đá là trạng thái thua. Một trạng thái thắng chỉ cần có **một** nước đi sang trạng thái thua; không cần mọi nước đi đều tốt.

Các kết luận luôn xét người **sắp đi**, không gắn cố định nhãn thắng với người chơi thứ nhất.

## 2. Nim chuẩn: XOR là bất biến quyết định thắng thua

### 2.1. Luật chính xác

Có n đống, đống i chứa a[i] viên đá, a[i] không âm. Một lượt:

1. Chọn đúng một đống không rỗng.
2. Bỏ đi ít nhất một viên và nhiều nhất toàn bộ đống đó.

Người không thực hiện được nước đi sẽ thua. Vì thế người lấy viên đá cuối cùng thắng.

Đặt:

```text
X = a[0] XOR a[1] XOR ... XOR a[n - 1]
```

Trong C++, phép XOR bit là toán tử `^`.

**Định lý Nim: người sắp đi thắng khi và chỉ khi X khác 0.**

Đây là XOR theo từng bit, không phải tổng số đá, số đống lẻ hay phép lũy thừa.

### 2.2. Vì sao X = 0 là trạng thái thua?

Giả sử một nước đi đổi đống có kích thước a thành b, với 0 <= b < a. XOR mới là:

```text
X' = X XOR a XOR b
```

Do X = 0, ta có X' = a XOR b. Vì a khác b nên X' khác 0.

Như vậy, từ trạng thái XOR bằng 0, mọi nước đi hợp lệ đều làm XOR khác 0. Người chơi không thể giữ XOR bằng 0 ngay sau lượt của mình.

### 2.3. Vì sao X khác 0 luôn có nước đi làm X về 0?

Xét bit 1 cao nhất của X. Vì XOR tại bit này là 1, phải có ít nhất một đống a cũng có bit đó bằng 1.

Chọn đống ấy và đặt:

```text
b = a XOR X
```

Ở mọi bit cao hơn bit đang xét, a và b giống nhau. Tại bit đang xét, bit của a đổi từ 1 thành 0. Do đó b < a, nên việc giảm a xuống b là hợp lệ.

Khi ấy:

```text
X' = X XOR a XOR (a XOR X) = 0
```

Hai tính chất vừa chứng minh, cùng với việc mỗi lượt đều giảm số đá, xác định đầy đủ các trạng thái thắng và thua.

### 2.4. Tìm một nước đi thắng

Với X khác 0, duyệt từng đống và tìm một đống thỏa `(a[i] ^ X) < a[i]`:

```cpp
// Chỉ dùng cho Nim chuẩn, với X != 0.
for (int i = 0; i < n; ++i) {
    unsigned long long target = a[i] ^ X;
    if (target < a[i]) {
        // Giảm đống i xuống target, tức lấy a[i] - target viên.
        break;
    }
}
```

Ví dụ trạng thái [3, 4, 6]:

```text
X = 3 XOR 4 XOR 6 = 1
3 XOR X = 2 < 3
[3, 4, 6] -> [2, 4, 6]
2 XOR 4 XOR 6 = 0
```

Sau đó, bất cứ đối thủ thay đổi đống nào, XOR đều khác 0. Ta lại đưa nó về 0. Đối thủ cuối cùng phải bắt đầu lượt tại trạng thái không còn đá.

Chỉ cần xác định người thắng thì thuật toán tốn O(n) thời gian và O(1) bộ nhớ phụ. Nếu cần xuất nước đi sau khi đã đọc hết đầu vào, có thể lưu các đống trong O(n) bộ nhớ rồi duyệt thêm một lượt.

## 3. Nim misère: người lấy viên cuối cùng thua

Misère Nim giữ nguyên cách lấy đá của Nim chuẩn, nhưng đảo điều kiện kết thúc: **ai lấy viên đá cuối cùng sẽ thua**.

Không thể dùng nguyên công thức “X khác 0 thì thắng” cho mọi trạng thái.

### 3.1. Trường hợp mọi đống khác rỗng đều có một viên

Gọi c là số đống một viên. Các đống rỗng không ảnh hưởng đến trò chơi.

Mỗi lượt chỉ có thể bỏ đi đúng một đống một viên. Ván đấu còn đúng c lượt, và người thực hiện lượt cuối thua. Vì vậy:

- c lẻ: người sắp đi thua.
- c chẵn: người sắp đi thắng.

Ví dụ [1] thua, [1, 1] thắng, [1, 1, 1] thua.

XOR của c số 1 bằng 1 khi c lẻ, nên trong trường hợp này kết quả **ngược** với Nim chuẩn.

### 3.2. Trường hợp có đống lớn hơn một viên

Nếu tồn tại ít nhất một đống lớn hơn 1, người sắp đi thắng khi và chỉ khi X khác 0.

Công thức tổng hợp:

```text
Nếu mọi đống đều <= 1:
    thắng khi số đống một viên là chẵn
Ngược lại:
    thắng khi XOR tất cả kích thước đống khác 0
```

Để hiểu tại sao phần ngoại lệ chỉ nằm ở cuối ván, hãy xét cách đi thắng.

**Chỉ còn một đống lớn hơn 1:** gọi c là số đống một viên còn lại.

- Nếu c chẵn, giảm đống lớn xuống 1.
- Nếu c lẻ, lấy hết đống lớn, tức giảm nó xuống 0.

Cả hai cách đều để lại **số lẻ đống một viên** cho đối thủ. Đống lớn có ít nhất hai viên nên cả hai thao tác đều hợp lệ.

Ví dụ [1, 1, 4] cần đổi 4 thành 1, để lại [1, 1, 1]. Nếu máy móc đưa XOR về 0 bằng cách lấy hết đống 4, ta để lại [1, 1] và trao thế thắng cho đối thủ.

**Còn ít nhất hai đống lớn hơn 1 và X khác 0:** dùng nước đi Nim chuẩn để đưa XOR về 0. Một nước chỉ sửa được một đống, nên trạng thái đích vẫn còn đống lớn hơn 1; nó không rơi vào ngoại lệ “toàn một viên”.

**Còn đống lớn và X bằng 0:** thực tế phải có ít nhất hai đống lớn. Nếu chỉ có một, bit 1 cao nhất của nó không thể bị XOR của các số 0 và 1 triệt tiêu. Sau bất kỳ nước đi nào vẫn còn đống lớn và XOR khác 0, nên đối thủ có chiến lược thắng.

Các lập luận này cũng chứng minh công thức phân loại ở trên.

### 3.3. Cẩn thận với trạng thái rỗng

Trong cách mở rộng đệ quy của misère, trạng thái không còn đá được xem là thắng cho người sắp đi: người vừa lấy viên cuối đã thua. Vì thế c = 0 phù hợp với nhánh “c chẵn”.

Tuy nhiên, nhiều đề bảo đảm ban đầu còn ít nhất một viên hoặc không định nghĩa ván bắt đầu rỗng. Phải theo quy ước đề bài, không tự đoán cách in kết quả cho đầu vào nằm ngoài miền cho phép. Bài cài đặt dưới đây bảo đảm tổng số đá ban đầu dương.

## 4. Lời giải C++17 cho hai luật kết thúc

### 4.1. Bài toán mẫu

Cho T ván độc lập. Mỗi ván gồm:

- Chuỗi mode là `NORMAL` hoặc `MISERE`.
- Số đống n.
- n số a[i] là kích thước các đống.

Cách lấy đá luôn là chọn một đống rồi bỏ số viên dương bất kỳ. Với `NORMAL`, người lấy viên cuối thắng; với `MISERE`, người lấy viên cuối thua.

Hai người chơi tối ưu. In `FIRST` nếu người đi trước thắng, ngược lại in `SECOND`.

Ràng buộc:

- 1 <= T và tổng n trên mọi ván không quá 200000.
- 1 <= n <= 200000.
- 0 <= a[i] <= 10^18, mỗi ván có ít nhất một viên đá ban đầu.

Định dạng mỗi ván: một dòng chứa mode và n, tiếp theo là n kích thước đống. Các số có thể được ngăn bởi khoảng trắng hoặc xuống dòng.

### 4.2. Ví dụ

**Đầu vào**

```text
7
NORMAL 3
3 4 7
NORMAL 3
3 4 6
MISERE 3
1 1 1
MISERE 4
1 1 1 1
MISERE 3
1 1 4
MISERE 2
2 2
NORMAL 3
0 0 1
```

**Đầu ra**

```text
SECOND
FIRST
SECOND
FIRST
FIRST
SECOND
FIRST
```

Ở ván đầu, 3 XOR 4 XOR 7 bằng 0. Hai ván toàn đống một viên cho thấy ngoại lệ misère. Ván [2, 2] có XOR bằng 0 và còn đống lớn, nên người đi trước thua cả dưới luật misère.

### 4.3. Cài đặt

```cpp
#include <cstdint>
#include <iostream>
#include <string>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int T;
    cin >> T;

    while (T--) {
        string mode;
        int n;
        cin >> mode >> n;

        uint64_t nimSum = 0;
        int ones = 0;
        int bigPiles = 0;

        for (int i = 0; i < n; ++i) {
            uint64_t a;
            cin >> a;
            nimSum ^= a;
            if (a == 1) ++ones;
            if (a > 1) ++bigPiles;
        }

        bool firstWins = (nimSum != 0);
        if (mode == "MISERE" && bigPiles == 0) {
            firstWins = (ones % 2 == 0);
        }

        cout << (firstWins ? "FIRST" : "SECOND") << '\n';
    }

    return 0;
}
```

Thời gian là O(tổng n), bộ nhớ phụ O(1). Không cần cộng tổng số đá; tổng ấy có thể vượt kiểu 64 bit dù mỗi đống riêng lẻ vẫn vừa kiểu dữ liệu. XOR của các giá trị trong miền đã cho vẫn biểu diễn được bằng `uint64_t`.

## 5. Khi bị giới hạn số viên lấy: không XOR trực tiếp kích thước đống

Giả sử luật **normal play** được giữ lại, nhưng mỗi lượt chỉ được lấy từ 1 đến k viên ở đúng một đống.

Phản ví dụ với k = 2: một đống [3] là trạng thái thua. Nếu lấy 1, đối thủ lấy 2 và thắng; nếu lấy 2, đối thủ lấy 1 và thắng. Dù 3 khác 0, XOR kích thước đống không cho đáp án đúng.

### 5.1. Giá trị Grundy thay thế kích thước đống

Với một trò chơi hữu hạn theo luật chuẩn, giá trị Grundy của trạng thái u là:

```text
g(u) = mex { g(v) | v đạt được bằng một nước đi từ u }
```

`mex` là số nguyên không âm nhỏ nhất chưa xuất hiện trong tập. Ví dụ:

```text
mex({})       = 0
mex({0, 2})   = 1
mex({1, 2})   = 0
mex({0, 1, 2}) = 3
```

Trạng thái không có nước đi có g = 0.

Khi một lượt chỉ thay đổi **một thành phần độc lập**, XOR các giá trị Grundy của các thành phần quyết định thắng thua:

```text
G = g(a[0]) XOR g(a[1]) XOR ... XOR g(a[n - 1])
G = 0: thua
G != 0: thắng
```

Nim chuẩn là trường hợp đặc biệt: từ đống a có thể đến mọi đống 0, 1, ..., a - 1, nên g(a) = a.

Đây là công cụ cho **normal play**, không phải công thức tự động áp dụng cho misère.

### 5.2. Được lấy từ 1 đến k viên

Với k là số nguyên dương cố định, ta có:

```text
g(a) = a mod (k + 1)
```

Giải thích bằng quy nạp:

- Với 0 <= a <= k, tập đích có Grundy 0 đến a - 1, nên g(a) = a.
- Với a >= k + 1, k trạng thái đích a - 1 đến a - k có đủ k phần dư khác với a mod (k + 1).
- Các phần dư đó nằm trong 0 đến k. Giá trị còn thiếu chính là a mod (k + 1), nên đó là mex.

Vì thế chỉ cần XOR các phần dư, không XOR kích thước gốc.

Ví dụ k = 2, các đống [2, 3]:

```text
g(2) = 2, g(3) = 0
G = 2 XOR 0 = 2
```

Người đi trước lấy hết hai viên ở đống đầu, để lại [0, 3], có G = 0.

Cách tìm nước đi cũng phải theo luật: với một đống có g, đặt h = g XOR G. Nếu h < g, lấy g - h viên sẽ giảm phần dư từ g xuống h. Số lấy nằm trong 1 đến k, nên đây là nước đi hợp lệ. Không đặt kích thước đống thành `a XOR G` như Nim chuẩn.

Nếu mỗi đống có giới hạn riêng k[i] cố định và không ảnh hưởng các đống khác, dùng g(a[i]) = a[i] mod (k[i] + 1). Nếu k thay đổi theo lượt, theo người chơi hoặc theo tổng số đá, không được dùng công thức này mà chưa phân tích lại trạng thái.

### 5.3. Chỉ được lấy số viên thuộc tập S

Nếu mỗi lượt được lấy s viên với s thuộc một tập S các số nguyên dương, và s <= a:

```text
g(0) = 0
g(a) = mex { g(a - s) | s thuộc S và s <= a }
```

Ví dụ S = {1, 3, 4}:

| a | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|---|
| g(a) | 0 | 1 | 0 | 1 | 2 | 3 | 2 | 0 |

Với a = 4, các đích có kích thước 3, 1, 0 và giá trị Grundy tương ứng 1, 1, 0. Tập giá trị là {0, 1}, nên g(4) = 2.

Nếu kích thước lớn nhất A vừa phải, có thể tính lần lượt g(0) đến g(A). Mỗi trạng thái có tối đa |S| nước đi, nên mex không vượt |S|. Dùng mảng đánh dấu phù hợp, thời gian tiền xử lý là O(A * |S|), bộ nhớ là O(A + |S|), rồi tính XOR cho mỗi ván trong O(n).

Nếu A lên đến 10^18, quy hoạch động đến A không khả thi. Phải tìm cấu trúc hoặc chứng minh công thức riêng. Một đoạn dãy có vẻ lặp không đủ để kết luận chu kỳ đúng đến mọi giá trị lớn.

## 6. Những thay đổi khiến mô hình Nim không còn trực tiếp áp dụng

### 6.1. Một lượt sửa nhiều đống

Nếu một lượt được phép sửa đồng thời hai đống, trò chơi không còn là tổng độc lập “mỗi lượt đi trong một thành phần”. Không được mặc định XOR các g của từng đống.

Ví dụ luật: mỗi lượt lấy đúng một viên từ **hai đống khác rỗng**, người không đi được thua. Trạng thái [1, 1] có XOR bằng 0 nhưng người đi trước thắng bằng cách lấy cả hai viên. Định lý Nim không áp dụng vì nước đi không đúng giả thiết.

### 6.2. Chia một đống thành nhiều đống

Nếu một nước đi chia một đống thành hai đống độc lập, giá trị của trạng thái đích là XOR giá trị hai đống mới. Có thể phải tính dạng:

```text
g(a) = mex { g(b) XOR g(c) | phép chia a thành b, c hợp lệ }
```

Tập phép chia phải được lấy đúng theo đề: hai phần có được bằng nhau không, có phải bỏ đá trước không, có được tạo đống rỗng không. Không được giữ nguyên g(a) = a chỉ vì đầu vào vẫn được mô tả bằng “đống đá”.

### 6.3. Luật kết thúc đảo ngược và giới hạn nước đi cùng xuất hiện

Ngoại lệ “toàn một viên” của misère Nim được chứng minh cho luật lấy số viên dương **bất kỳ** trong một đống. Nó không phải quy tắc tổng quát cho mọi trò lấy đá misère.

Nếu đề vừa giới hạn tập S, vừa quy định lấy viên cuối thua, hãy phân tích điều kiện kết thúc và chuyển trạng thái riêng. Không XOR các phần dư rồi thêm nhánh chẵn lẻ theo thói quen.

## 7. Tự tạo ca kiểm thử theo từng giả thiết

Đừng chỉ thử các ván có XOR khác 0. Các ca dưới đây phân biệt được những lỗi thường gặp:

| Trạng thái | Luật | Kết quả | Lỗi có thể phát hiện |
|---|---|---|---|
| [1] | Nim chuẩn | Thắng | Nhầm người lấy viên cuối |
| [1] | Misère Nim | Thua | Quên ngoại lệ cuối ván |
| [1, 1] | Misère Nim | Thắng | Đảo chẵn lẻ sai |
| [0, 0, 1] | Misère Nim | Thua | Đếm cả đống rỗng như đống một viên |
| [2, 2] | Nim chuẩn hoặc misère | Thua | Dùng tổng thay XOR |
| [1, 1, 4] | Misère Nim | Thắng, giảm 4 xuống 1 | Nước đi thắng khác Nim chuẩn |
| [3, 4, 7] | Nim chuẩn | Thua | Sai phép XOR hoặc đọc thiếu đống |
| [10^18, 10^18] | Nim chuẩn | Thua | Dùng kiểu 32 bit |
| [3] | Lấy 1 đến 2, normal play | Thua | XOR kích thước thay vì Grundy |
| [1, 1] | Mỗi lượt lấy một viên từ hai đống | Thắng | Áp dụng Nim sai mô hình |

Khi cần đối chiếu thuật toán trên trạng thái nhỏ, có thể viết lời giải vét cạn độc lập:

- Với normal play, không có nước đi thì thua; có một nước sang thế thua thì thắng.
- Với misère, phải xử lý đúng nước lấy viên cuối khiến người vừa đi thua, hoặc dùng quy ước trạng thái rỗng là thắng cho người sắp đi.
- Liệt kê mọi nước **hợp lệ theo đề**, ghi nhớ kết quả theo trạng thái rồi so với công thức.

Đối chiếu trên miền nhỏ giúp tìm phản ví dụ nhưng không thay thế chứng minh.

Nếu nhận **Wrong Answer**, hãy kiểm tra luật thắng, điều kiện độc lập, nhánh toàn một viên, kiểu dữ liệu và yêu cầu xuất kết quả trước khi tối ưu tốc độ. Nếu **Time Limit Exceeded**, kiểm tra xem có đang mô phỏng từng viên đá hay tính DP đến kích thước quá lớn không; Nim chuẩn không cần mô phỏng ván đấu.

## 8. Bài tập tự kiểm tra

### Đề bài

1. Nim chuẩn với [1, 2, 3]: người đi trước có thắng không?
2. Nim chuẩn với [1, 2, 4]: tìm một nước đi thắng.
3. Misère Nim với [0, 1, 1, 1, 8]: nên xử lý đống 8 thế nào?
4. Misère Nim với [2, 3]: tìm một nước đi thắng.
5. Normal play, mỗi lượt lấy từ 1 đến 3 viên ở một đống, trạng thái [4, 5, 6]: ai thắng và đi thế nào?
6. Đề nói “mỗi lượt chọn hai đống khác rỗng rồi lấy một viên ở mỗi đống”. Vì sao không thể chỉ XOR kích thước?

### Tự đối chiếu

1. Thua, vì 1 XOR 2 XOR 3 = 0.
2. Thắng. Giảm 4 xuống 3, để lại [1, 2, 3] có XOR bằng 0.
3. Lấy hết đống 8, để lại ba đống một viên cho đối thủ. Ba là số lẻ nên đối thủ thua.
4. Giảm 3 xuống 2, để lại [2, 2], XOR bằng 0 và vẫn còn đống lớn.
5. Giá trị Grundy là [0, 1, 2], XOR bằng 3. Giảm 6 xuống 5 bằng cách lấy một viên, để lại các giá trị [0, 1, 1], XOR bằng 0.
6. Một nước thay đổi hai thành phần, vi phạm giả thiết của tổng trò chơi độc lập. Chính [1, 1] là phản ví dụ: XOR bằng 0 nhưng có nước thắng ngay.

## 9. Checklist trước khi nộp

- [ ] Đã xác định chính xác người lấy viên cuối thắng hay thua.
- [ ] Đã kiểm tra một lượt tác động lên một hay nhiều đống.
- [ ] Chỉ dùng XOR kích thước khi đó thực sự là Nim chuẩn.
- [ ] Với misère Nim, đếm số đống một viên, không đếm mọi đống.
- [ ] Với normal play biến thể, chỉ XOR Grundy khi các thành phần độc lập.
- [ ] Nước đi xuất ra lấy số viên dương và thỏa mọi giới hạn.
- [ ] Dùng kiểu dữ liệu đủ lớn; không tính tổng đá nếu không cần.
- [ ] Độ phức tạp phù hợp tổng kích thước đầu vào trên mọi test.

Điểm mấu chốt không phải ghi nhớ “Nim dùng XOR”, mà là xác định **đúng đối tượng để XOR và đúng điều kiện được phép dùng nó**.

