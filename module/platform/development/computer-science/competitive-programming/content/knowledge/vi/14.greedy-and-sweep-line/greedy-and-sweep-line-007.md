# Phân tích các dạng tối ưu chi phí và phân bổ tài nguyên

Những đề bài có các từ “ít nhất”, “rẻ nhất”, “đủ dùng” hoặc “phân công” thường gợi ý tới tham lam. Tuy nhiên, chúng có thể tối ưu những đại lượng rất khác nhau: tổng tiền phải trả, số tài nguyên cần cấp, số yêu cầu được phục vụ hoặc mức sử dụng lớn nhất tại cùng một thời điểm.

Trước khi chọn thuật toán, cần xác định **điều gì bắt buộc phải thực hiện, điều gì được quyền lựa chọn và đại lượng nào phải tối ưu**. Sau đó mới tìm cấu trúc giúp một quyết định cục bộ trở nên an toàn.

Bài học phân tích hai dạng tiêu biểu:

- Tối thiểu tổng chi phí ghép các khối, trong đó một lựa chọn ảnh hưởng nhiều chi phí về sau.
- Tối thiểu số phòng phục vụ mọi cuộc họp, trong đó tài nguyên được tái sử dụng theo thời gian.

Hai bài đều dùng min-heap nhưng có mô hình, trạng thái và chứng minh khác nhau. Đây là cơ sở để nhận diện đúng dạng bài khi giải đề trong giới hạn thời gian và bộ nhớ.

## 1. Mô hình hóa trước khi chọn tiêu chí tham lam

Một bài phân bổ tài nguyên nên được mô tả qua bốn câu hỏi.

### 1.1. Đối tượng nào cần xử lý?

Đó có thể là các khối dữ liệu phải ghép, cuộc họp phải tổ chức, yêu cầu cần phục vụ, công việc cần chạy hoặc khách hàng cần được phân một nguồn lực phù hợp.

Cần biết đối tượng có chia nhỏ được không, có được bỏ qua không và mỗi đối tượng có thể được dùng bao nhiêu lần.

### 1.2. Tài nguyên bị tiêu thụ hay có thể tái sử dụng?

- Tiền chi ra thường không tự quay lại.
- Dung lượng ba lô là giới hạn dùng chung của những vật được giữ.
- Phòng họp được tái sử dụng sau khi cuộc họp kết thúc.
- Khối đã ghép trở thành một khối mới và có thể tham gia lần ghép tiếp theo.

Những cơ chế này tạo ra các trạng thái khác nhau. Chỉ cộng tổng nhu cầu có thể phù hợp với một ngân sách dùng một lần, nhưng không trực tiếp cho biết số phòng cần dùng đồng thời.

### 1.3. Ràng buộc nào phải luôn được giữ?

Ví dụ:

- Mỗi lần ghép đúng hai khối.
- Mỗi phòng chỉ phục vụ một cuộc họp tại một thời điểm.
- Một tài nguyên chỉ được giao cho một yêu cầu.
- Mọi cuộc họp đều phải được phục vụ.
- Một đơn hàng chỉ được mua nguyên gói, không được mua một phần.

Bỏ qua một ràng buộc có thể làm một quy tắc tham lam trông hợp lý nhưng giải nhầm bài.

### 1.4. Hàm mục tiêu chính xác là gì?

| Mục tiêu | Đại lượng cần tính | Một nhầm lẫn cần tránh |
|---|---|---|
| Tối thiểu chi phí cộng dồn | Tổng chi phí của mọi thao tác | Chọn thao tác rẻ nhất trước chưa tự bảo đảm tổng rẻ nhất |
| Tối thiểu số tài nguyên | Số phòng, máy hoặc thiết bị phải cấp | Không bằng số công việc nếu tài nguyên dùng lại được |
| Tối đa số yêu cầu được phục vụ | Số yêu cầu được nhận | Có thể khác bài bắt buộc phục vụ tất cả |
| Tối đa tổng lợi ích | Tổng trọng số hoặc tiền thưởng | Không thể thay bằng tối đa số lượng khi lợi ích khác nhau |
| Tối thiểu mức tải cao nhất | Giá trị lớn nhất trên các tài nguyên hoặc thời điểm | Tối ưu tổng tải không nhất thiết tối ưu tải cực đại |

Hãy viết rõ mục tiêu bằng một biểu thức hoặc một câu đo được. “Phân bổ hiệu quả” chưa đủ để chọn thuật toán.

## 2. Hai kiểu lập luận sẽ dùng

### Lập luận trao đổi và thu gọn bài toán

Nếu có thể biến một lời giải tối ưu thành lời giải tối ưu chứa lựa chọn tham lam, ta được phép cố định lựa chọn ấy. Sau đó cần chỉ ra bài toán còn lại có cùng cấu trúc.

Bài ghép khối dùng cách này. Ta chứng minh hai khối nhỏ nhất có thể được ghép với nhau trong một lời giải tối ưu, rồi thay chúng bằng khối tổng.

### Cận dưới khớp với lời giải xây dựng được

Nếu mọi lời giải đều cần ít nhất `L` tài nguyên, và thuật toán xây dựng một phương án hợp lệ dùng đúng `L`, thì phương án tối ưu.

Bài phân phòng dùng số cuộc họp diễn ra đồng thời làm cận dưới. Mỗi lần thuật toán buộc phải mở một phòng mới, ta chỉ ra ngay một thời điểm chứng minh số phòng đó là cần thiết.

Không phải mọi thuật toán tham lam đều cần được chứng minh bằng cùng một khuôn trao đổi. Điều quan trọng là lập luận nối quyết định cục bộ với đúng đại lượng cần tối ưu.

## 3. Dạng A: tối thiểu tổng chi phí ghép khối

### Đề bài

Có `n` khối dữ liệu với kích thước `a_1,a_2,...,a_n`. Mỗi lần chọn hai khối có kích thước `x` và `y` để ghép:

- Chi phí của thao tác là `x + y`.
- Hai khối cũ biến mất.
- Xuất hiện một khối mới có kích thước `x + y`.

Tiếp tục cho tới khi còn đúng một khối. Hãy tìm tổng chi phí nhỏ nhất.

Giới hạn:

- `1 ≤ n ≤ 200000`.
- `0 ≤ a_i ≤ 10^6`.
- Mỗi thao tác chỉ được ghép đúng hai khối.
- Không có điều kiện buộc hai khối phải nằm cạnh nhau trong thứ tự đầu vào.

Điều kiện cuối đặc biệt quan trọng. Nếu chỉ được ghép hai đoạn kề nhau, đây là một bài toán khác và không được tự động áp dụng quy tắc dưới đây.

### Đầu vào và đầu ra

Dòng đầu chứa `n`. Dòng tiếp theo chứa `n` kích thước. In tổng chi phí nhỏ nhất.

```text
Input
4
4 3 2 6

Output
29
```

Một cách ghép:

| Thao tác | Hai khối ghép | Khối mới | Tổng chi phí đã trả |
|---:|---|---:|---:|
| 1 | 2 và 3 | 5 | 5 |
| 2 | 4 và 5 | 9 | 14 |
| 3 | 6 và 9 | 15 | 29 |

Mọi cách ghép cuối cùng đều tạo khối tổng kích thước `15`. Nhưng tổng chi phí trung gian không giống nhau.

Nếu ghép hai khối lớn nhất trước, ta có các chi phí `10`, `13`, `15`, tổng bằng `38`. Việc khối cuối có cùng kích thước không làm các trình tự ghép có cùng chi phí.

## 4. Vì sao phải nghĩ tới số lần mỗi khối bị tính phí?

Mỗi đơn vị dữ liệu bị tính phí mỗi khi khối đang chứa nó tham gia một lần ghép. Vì vậy, một khối gốc có thể đóng góp vào nhiều thao tác về sau.

Trong cách ghép đạt `29`:

- Khối kích thước `2` nằm trong các khối được ghép ở cả ba thao tác.
- Khối kích thước `3` cũng được tính ba lần.
- Khối kích thước `4` được tính hai lần.
- Khối kích thước `6` chỉ được tính ở thao tác cuối.

Tổng chi phí có thể viết:

\[
2\cdot3+3\cdot3+4\cdot2+6\cdot1=29.
\]

Đây là dấu hiệu quan trọng: kích thước lớn nên tránh bị tính lặp quá nhiều lần, còn kích thước nhỏ có thể nằm trong các nhánh ghép sâu hơn.

Quy tắc cần chứng minh là:

> Mỗi lần lấy hai khối có kích thước nhỏ nhất trong toàn bộ các khối hiện có, ghép chúng và đưa khối tổng trở lại tập ứng viên.

Cụm “hiện có” bao gồm cả những khối mới sinh ra. Sắp xếp kích thước ban đầu rồi ghép từng cặp liền nhau một lần không thực hiện cùng quy tắc.

Ví dụ với `2,3,4,6`, ghép riêng `2+3=5` và `4+6=10`, sau đó ghép `5+10=15` có tổng chi phí `30`, lớn hơn `29`.

## 5. Chứng minh quy tắc ghép hai khối nhỏ nhất

### 5.1. Biểu diễn một cách ghép bằng cây

Một cách ghép tạo thành cây nhị phân:

- Mỗi lá là một khối ban đầu.
- Mỗi nút trong là thao tác ghép hai khối con.
- Trọng số của nút trong bằng tổng kích thước các lá bên dưới nó.

Gọi `d_i` là số cạnh từ lá `i` tới gốc. Khối `a_i` tham gia đúng `d_i` thao tác ghép, nên tổng chi phí là:

\[
\sum_{i=1}^{n}a_i d_i.
\]

Tối ưu trình tự ghép tương đương với tối ưu tổng có trọng số theo độ sâu này.

### 5.2. Hai khối nhỏ nhất có thể nằm ở một cặp lá sâu nhất

Trong một cây ghép với ít nhất hai lá, lấy một lá có độ sâu lớn nhất `D`. Nút anh em của nó cũng phải là lá; nếu là nút trong thì bên dưới sẽ có lá sâu hơn `D`, mâu thuẫn với cách chọn.

Như vậy tồn tại hai lá anh em cùng ở độ sâu lớn nhất.

Gọi `x` và `y` là hai kích thước nhỏ nhất. Ta có thể đặt chúng vào hai vị trí lá anh em đó mà không tăng tổng chi phí.

Để thấy lý do, giả sử một giá trị nhỏ `x` đang ở độ sâu `d ≤ D`, còn vị trí sâu `D` chứa giá trị `z ≥ x`. Trước khi đổi, phần chi phí liên quan là:

\[
xd+zD.
\]

Sau khi đổi vị trí hai giá trị, chi phí là:

\[
xD+zd.
\]

Chi phí cũ trừ chi phí mới bằng:

\[
(z-x)(D-d)\ge0.
\]

Vì vậy, chuyển giá trị nhỏ tới vị trí sâu hơn không tăng chi phí. Đặt `x` vào một vị trí của cặp lá, rồi đặt `y` vào vị trí còn lại, giữ vị trí của `x` cố định, ta có một cây tối ưu trong đó `x` và `y` là anh em.

Hai lá anh em tương ứng với việc hai khối gốc đó được ghép trực tiếp với nhau.

### 5.3. Thu gọn cặp lá

Gộp cặp lá `x,y` thành một lá có kích thước `x+y`. Phần cây còn lại là một cách ghép hợp lệ cho tập khối mới.

So với bài toán thu gọn, bài toán ban đầu có thêm đúng chi phí `x+y` cho lần ghép hai lá này. Do đó:

\[
\operatorname{OPT}(S)
=(x+y)+\operatorname{OPT}\bigl((S\setminus\{x,y\})\cup\{x+y\}\bigr).
\]

Ở đây `S` là một đa tập: nếu nhiều khối có kích thước bằng nhau, chúng vẫn là các khối riêng biệt và chỉ xóa đúng hai bản ghi được chọn.

Nếu phần còn lại của cây chưa tối ưu cho bài toán thu gọn, thay bằng một cây tốt hơn sẽ giảm chi phí toàn bộ, trái với tính tối ưu ban đầu.

Vì thế có thể ghép hai khối nhỏ nhất, thay bằng tổng của chúng rồi lặp lại. Đây là cơ sở của thuật toán, vượt xa nhận xét “chi phí trước mắt nhỏ thì chắc tổng chi phí nhỏ”.

## 6. Cài đặt ghép khối bằng min-heap

```cpp
#include <functional>
#include <iostream>
#include <queue>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    cin >> n;

    priority_queue<long long,
                   vector<long long>,
                   greater<long long>> blocks;

    for (int i = 0; i < n; ++i) {
        long long size;
        cin >> size;
        blocks.push(size);
    }

    long long totalCost = 0;

    while (blocks.size() > 1) {
        long long x = blocks.top();
        blocks.pop();

        long long y = blocks.top();
        blocks.pop();

        long long merged = x + y;
        totalCost += merged;
        blocks.push(merged);
    }

    cout << totalCost << '\n';
    return 0;
}
```

Bất biến của heap là: **heap chứa đúng kích thước các khối hiện còn tồn tại**. Mỗi lượt xóa hai khối, tạo một khối mới, nên số khối giảm đúng `1`.

Có `n-1` thao tác ghép. Mỗi lượt có hai lần `pop` và một lần `push`, mỗi thao tác heap có chi phí `O(log n)`. Tổng thời gian là `O(n log n)`, bộ nhớ là `O(n)`.

Nếu `n = 1`, vòng lặp không chạy và kết quả bằng `0`: không cần trả chi phí để biến một khối thành chính nó.

### Giới hạn số

Gọi tổng kích thước ban đầu là `S`. Theo đề:

\[
S\le200000\cdot10^6=2\cdot10^{11}.
\]

Mỗi khối sinh ra có kích thước không vượt `S`, và có `n-1` lần ghép. Một cận đủ dùng cho tổng chi phí của bất kỳ cách ghép nào là:

\[
(n-1)S<4\cdot10^{16}.
\]

Cả kích thước khối trung gian và tổng chi phí đều cần kiểu số đủ lớn. `long long` đáp ứng giới hạn này; kiểu `int` 32 bit thì không.

## 7. Dạng B: tối thiểu số phòng cho mọi cuộc họp

### Đề bài

Có `n` cuộc họp. Cuộc họp thứ `i` dùng một phòng trong khoảng nửa mở `[s_i,f_i)`.

- Mọi cuộc họp đều phải được tổ chức đúng thời gian đã cho.
- Một phòng chỉ chứa được một cuộc họp tại một thời điểm.
- Các phòng giống nhau và không có thời gian chuẩn bị.
- Cuộc họp kết thúc lúc `t` có thể dùng chung phòng với cuộc họp khác bắt đầu lúc `t`.

Hãy tìm số phòng ít nhất cần có.

Giới hạn:

- `1 ≤ n ≤ 200000`.
- `0 ≤ s_i < f_i ≤ 10^9`.

### Đầu vào và đầu ra

Dòng đầu chứa `n`. Mỗi dòng tiếp theo chứa `s_i f_i`. In số phòng ít nhất.

```text
Input
5
0 4
1 2
2 5
4 6
5 7

Output
2
```

Có thể phân:

- Phòng 1: `[0,4)`, `[4,6)`.
- Phòng 2: `[1,2)`, `[2,5)`, `[5,7)`.

Bài này khác với chọn nhiều cuộc họp không giao nhau nhất trong một phòng. Ở đây không được bỏ cuộc họp nào để làm đáp án nhỏ hơn.

Chẳng hạn, ba khoảng `[0,10)`, `[1,9)`, `[2,8)` chỉ cho chọn tối đa một cuộc họp nếu có một phòng, nhưng để phục vụ tất cả thì phải có `3` phòng.

## 8. Sắp theo lúc bắt đầu và tái sử dụng phòng rảnh

Sắp các cuộc họp theo `s_i` tăng dần. Khi xét cuộc họp `[s,f)`, mọi cuộc họp đã xử lý đều bắt đầu không muộn hơn `s`.

Với mỗi phòng đã cấp, chỉ cần biết thời điểm kết thúc của cuộc họp cuối được phân vào phòng đó. Phòng có thể nhận cuộc họp mới khi thời điểm này không vượt `s`.

Ta dùng min-heap chứa **một thời điểm kết thúc gần nhất cho mỗi phòng đã cấp**.

- Nếu heap không rỗng và `heap.top() ≤ s`, có một phòng đã rảnh. Lấy bản ghi đó ra và đưa `f` vào để biểu diễn việc tái sử dụng phòng.
- Nếu heap rỗng hoặc `heap.top() > s`, mọi phòng đã cấp đều đang bận. Cấp thêm một phòng và đưa `f` vào heap.

Min-heap giúp trả lời nhanh câu hỏi “có phòng nào rảnh chưa?”. Nếu thời điểm kết thúc nhỏ nhất vẫn lớn hơn `s`, mọi thời điểm khác trong heap cũng lớn hơn `s`.

### Heap này không chỉ chứa các phòng đang bận

Một phòng đã rảnh nhưng chưa được tái sử dụng vẫn có bản ghi trong heap. Do đó:

\[
\text{heap.size()}=\text{số phòng đã cấp}.
\]

Số phần tử heap không giảm sau khi xử lý một cuộc họp:

- Tái sử dụng: xóa một, thêm một.
- Cấp mới: chỉ thêm một.

Mỗi cuộc họp mới chỉ cần một phòng, nên khi tái sử dụng chỉ lấy ra một bản ghi rảnh. Không xóa toàn bộ phòng rảnh khỏi cấu trúc này.

## 9. Chứng minh số phòng là tối ưu

Gọi `D` là số cuộc họp lớn nhất diễn ra đồng thời tại một thời điểm.

### 9.1. Cận dưới

Nếu tại một thời điểm có `D` cuộc họp cùng diễn ra, chúng phải ở `D` phòng khác nhau. Vì vậy mọi cách phân phòng đều cần ít nhất `D` phòng.

### 9.2. Thuật toán luôn tạo một cách phân hợp lệ

Nếu tái sử dụng phòng, cuộc họp cuối trong phòng đó kết thúc không muộn hơn lúc cuộc họp mới bắt đầu. Hai cuộc họp không giao nhau.

Nếu cấp phòng mới, phòng đó chưa có cuộc họp nào. Vì vậy bước phân công cũng hợp lệ.

Duyệt theo thời điểm bắt đầu đảm bảo mỗi cuộc họp mới được nối vào cuối lịch của phòng được chọn.

### 9.3. Mỗi lần tăng số phòng đều có lý do bắt buộc

Giả sử đang có `m` phòng và thuật toán phải cấp thêm phòng cho cuộc họp bắt đầu lúc `s`.

Khi đó mọi thời điểm kết thúc trong heap đều lớn hơn `s`. Với mỗi phòng cũ:

- Cuộc họp cuối của nó đã bắt đầu, vì ta đang duyệt theo thời điểm bắt đầu.
- Cuộc họp đó chưa kết thúc tại `s`.

Như vậy có `m` cuộc họp cũ cùng diễn ra tại thời điểm `s`. Cuộc họp mới cũng diễn ra tại `s` do `s < f`, tạo ra `m+1` cuộc họp đồng thời.

Mọi phương án đều cần ít nhất `m+1` phòng. Vì vậy lần cấp thêm này không thể tránh bằng một cách phân phòng tốt hơn trước đó.

Kết hợp với tính hợp lệ, số phòng thuật toán cấp là nhỏ nhất. Nó cũng bằng `D`.

Ở đây không cần nói rằng chọn phòng rảnh sớm nhất tạo “lợi ích tức thời lớn nhất”. Min-heap là cách kiểm tra nhanh phòng rảnh; chứng minh tối ưu dựa vào cận dưới của số cuộc họp đồng thời.

## 10. Cài đặt phân phòng bằng C++17

Chương trình sau độc lập với chương trình ghép khối; mỗi chương trình giải một đề bài riêng.

```cpp
#include <algorithm>
#include <functional>
#include <iostream>
#include <queue>
#include <vector>
using namespace std;

struct Meeting {
    long long start;
    long long finish;
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    cin >> n;

    vector<Meeting> meetings(n);
    for (Meeting& meeting : meetings) {
        cin >> meeting.start >> meeting.finish;
    }

    sort(meetings.begin(), meetings.end(),
         [](const Meeting& a, const Meeting& b) {
             if (a.start != b.start) {
                 return a.start < b.start;
             }
             return a.finish < b.finish;
         });

    priority_queue<long long,
                   vector<long long>,
                   greater<long long>> roomEnds;

    for (const Meeting& meeting : meetings) {
        if (!roomEnds.empty() && roomEnds.top() <= meeting.start) {
            roomEnds.pop();
        }
        roomEnds.push(meeting.finish);
    }

    cout << roomEnds.size() << '\n';
    return 0;
}
```

Sắp xếp tốn `O(n log n)`. Mỗi cuộc họp gây một lần `push` và nhiều nhất một lần `pop`, nên tổng thời gian vẫn là `O(n log n)`. Bộ nhớ là `O(n)`.

Thời điểm được lưu bằng `long long`. Số phòng không vượt `n`. Thuật toán chỉ so sánh thời điểm, không cần cộng tổng thời lượng các cuộc họp.

Nếu cần in mã phòng của từng cuộc họp, có thể lưu cặp `(finish, roomId)` trong heap, lấy lại `roomId` khi tái sử dụng và lưu kết quả theo mã đầu vào. Bài mẫu chỉ yêu cầu số lượng nên không cần các thông tin đó.

### Lần theo ví dụ

Các giá trị trong cột heap được trình bày tăng dần để dễ đọc; không mô tả thứ tự lưu nội bộ của `priority_queue`.

| Cuộc họp | Heap trước khi xét | Quyết định | Heap sau khi xét | Số phòng |
|---|---|---|---|---:|
| `[0,4)` | Rỗng | Cấp phòng mới | `{4}` | 1 |
| `[1,2)` | `{4}` | Cấp phòng mới vì `4 > 1` | `{2,4}` | 2 |
| `[2,5)` | `{2,4}` | Tái sử dụng phòng kết thúc lúc 2 | `{4,5}` | 2 |
| `[4,6)` | `{4,5}` | Tái sử dụng phòng kết thúc lúc 4 | `{5,6}` | 2 |
| `[5,7)` | `{5,6}` | Tái sử dụng phòng kết thúc lúc 5 | `{6,7}` | 2 |

Điều kiện `<=` thể hiện đúng quy ước khoảng nửa mở. Dùng `<` sẽ cấp dư phòng khi hai cuộc họp chạm đầu mút.

## 11. Liên hệ với quét sự kiện

Vì số phòng nhỏ nhất bằng số cuộc họp đồng thời lớn nhất, có thể giải bài chỉ đếm số lượng bằng một lượt quét sự kiện:

- Tại mỗi `s_i`, có một sự kiện bắt đầu.
- Tại mỗi `f_i`, có một sự kiện kết thúc.
- Sắp sự kiện theo thời gian.
- Theo dõi số cuộc họp đang diễn ra và giá trị lớn nhất của nó.

Với các khoảng `[s_i,f_i)`, nếu cùng thời điểm có kết thúc và bắt đầu, xử lý kết thúc trước bắt đầu. Cuộc họp đã kết thúc không còn chiếm phòng khi cuộc họp mới đến.

Một lựa chọn khác là gom mọi sự kiện cùng thời điểm, cộng tổng thay đổi rồi đo số đang diễn ra sau nhóm sự kiện. Cần nhất quán với ý nghĩa khoảng nửa mở và không đo một trạng thái tăng tạm thời do xử lý bắt đầu trước kết thúc.

Ví dụ `[0,1)` và `[1,2)` chỉ cần một phòng. Xử lý bắt đầu tại `1` trước kết thúc tại `1` rồi cập nhật cực đại có thể tạo ra con số `2` không đúng với đề.

Hai cách heap và quét sự kiện dùng chung một cận dưới nhưng lưu thông tin khác nhau:

| Cách | Trạng thái chính | Phù hợp khi |
|---|---|---|
| Heap thời điểm kết thúc theo phòng | Một bản ghi cho mỗi phòng đã cấp | Muốn mở rộng để dựng cách phân phòng |
| Quét sự kiện | Số cuộc họp đang diễn ra | Chỉ cần số lượng đồng thời lớn nhất |

Nếu thời điểm lên tới `10^9`, không nên tự động tạo mảng đếm có `10^9` vị trí. Chỉ có `2n` sự kiện cần xử lý; sắp xếp chúng theo tọa độ là đủ.

## 12. Hai cách dùng heap dễ bị trộn lẫn

Có một biến thể khác cũng dùng min-heap theo thời điểm kết thúc:

```text
sắp cuộc họp theo thời điểm bắt đầu
với mỗi cuộc họp [s,f):
    xóa mọi thời điểm kết thúc <= s
    thêm f
    cập nhật đáp án lớn nhất bằng kích thước heap
```

Heap ở biến thể này chứa các cuộc họp đang diễn ra sau khi nhận cuộc họp mới. Nó xóa **mọi** cuộc họp đã kết thúc và phải ghi nhận **kích thước lớn nhất**, không phải kích thước cuối cùng.

So sánh hai bất biến:

| Biến thể | Xóa bao nhiêu phần tử rảnh? | Heap biểu diễn gì? | Đáp án |
|---|---|---|---|
| Phân phòng ở mã đầy đủ | Nhiều nhất một | Tất cả phòng đã cấp | Kích thước heap cuối |
| Theo dõi cuộc họp đang diễn ra | Tất cả | Các cuộc họp chưa kết thúc | Kích thước heap lớn nhất |

Chẳng hạn với `[0,10)`, `[1,2)`, `[11,12)`, cần `2` phòng vì hai cuộc họp đầu giao nhau. Heap chỉ giữ các cuộc họp đang diễn ra còn kích thước `1` sau cuộc họp cuối. Trả kích thước cuối của biến thể đó sẽ sai.

Trước khi chọn `if` hay `while`, hãy viết rõ heap đang lưu đối tượng gì. Không sửa vòng xóa theo thói quen mà không sửa cả bất biến và cách lấy đáp án.

## 13. Một tiêu chí rẻ trước mắt chưa đủ cho mọi bài chi phí

Xét một bài mua tài nguyên khác: cần mua ít nhất `10` đơn vị. Mỗi gói chỉ được mua một lần và không được chia nhỏ.

| Gói | Số đơn vị | Giá tiền | Giá trên một đơn vị |
|---|---:|---:|---:|
| A | 6 | 4 | `4/6` |
| B | 10 | 7 | `7/10` |

Gói A vừa có giá mua thấp hơn vừa có giá trên một đơn vị thấp hơn. Nếu ưu tiên A, bạn vẫn thiếu tài nguyên và phải mua thêm B, tổng tiền là `11`.

Chọn riêng B đã đủ nhu cầu với chi phí `7`.

Vì vậy, các quy tắc “mua món rẻ nhất trước” và “mua giá đơn vị thấp nhất trước” đều thất bại trên mô hình nguyên gói này.

Nếu cho phép mua một phần bất kỳ của mỗi gói với giá tỉ lệ thuận, bài toán lại thay đổi: mua hết A rồi mua `4` đơn vị từ B có chi phí `4 + 4·7/10 = 6,8`. Tính chia nhỏ là một giả thiết có ảnh hưởng trực tiếp đến khả năng trao đổi tài nguyên.

Bài ghép khối không đúng chỉ vì nó cũng chọn chi phí nhỏ. Nó đúng nhờ cấu trúc cây, quan hệ giữa trọng số và độ sâu, cùng phép thu gọn hai lá nhỏ nhất.

Tương tự, bài phân phòng không đúng chỉ vì nó dùng phòng rảnh sớm nhất. Nó đúng vì mỗi lần cần phòng mới đều có một thời điểm chứng minh từng ấy phòng là bắt buộc.

## 14. Cách chọn hướng khi gặp một bài phân bổ mới

### Bước 1: Chốt khả năng lựa chọn

Mọi đối tượng đều phải được xử lý hay có thể bỏ bớt? Nếu được bỏ, có giới hạn số lượng hoặc yêu cầu tối thiểu nào không?

Trong bài phòng họp, bỏ một cuộc họp để tiết kiệm phòng không phải phương án hợp lệ. Trong bài chọn lịch một phòng, bỏ cuộc họp lại là hành động bình thường.

### Bước 2: Xác định thông tin của quá khứ còn ảnh hưởng tương lai

- Với ghép khối: toàn bộ kích thước các khối đang tồn tại.
- Với phòng họp: thời điểm kết thúc gần nhất của mỗi phòng.

Nếu còn ràng buộc về loại phòng, sức chứa, địa điểm hoặc độ ưu tiên khách hàng, một thời điểm kết thúc có thể chưa đủ mô tả trạng thái.

### Bước 3: Đề xuất lựa chọn và tìm lý do bảo đảm

Thử tìm một trong các cấu trúc:

- Có thể đổi vị trí hai lựa chọn mà không làm tăng chi phí.
- Có thể biến một lời giải tối ưu thành lời giải chứa lựa chọn tham lam.
- Khi buộc phải dùng thêm tài nguyên, có một cận dưới chứng minh tài nguyên đó là cần thiết.
- Một lựa chọn giữ lại mọi cách hoàn thành mà lựa chọn khác cho phép.

Nếu không có lập luận đủ mạnh, hãy chủ động tạo phản ví dụ nhỏ. Đừng coi việc sắp xếp được dữ liệu là bằng chứng cho tham lam.

### Bước 4: Chọn cấu trúc dữ liệu theo thao tác

| Thao tác cần hỗ trợ | Cấu trúc có thể cân nhắc |
|---|---|
| Lấy nhỏ nhất, xóa nó và thêm giá trị mới | Min-heap |
| Duyệt các mốc thời gian có thay đổi trạng thái | Danh sách sự kiện đã sắp xếp |
| Đếm hoặc cộng nhu cầu trên các đoạn tọa độ lớn | Quét sự kiện hoặc cấu trúc theo tọa độ nén, tùy truy vấn |
| Cần giữ nhiều trạng thái ngân sách khác nhau | Có thể cần quy hoạch động thay vì một lựa chọn duy nhất |
| Có ràng buộc ghép cặp tùy ý và chi phí riêng cho từng cặp | Có thể cần thuật toán ghép cặp hoặc luồng chi phí, tùy mô hình |

Bảng này chỉ gợi hướng theo thao tác và ràng buộc. Cần tiếp tục kiểm tra giới hạn để chọn cách cài đặt cụ thể.

### Bước 5: Tính chi phí toàn bộ thuật toán

Tính cả sắp xếp, mọi thao tác thêm/xóa và bộ nhớ lưu dữ liệu. Một vòng duyệt ngoài chạy `n` lần không làm toàn bộ chương trình thành `O(n)` nếu mỗi lần còn thao tác heap hoặc trước đó phải sắp xếp.

### Bước 6: Tách lỗi mô hình với lỗi cài đặt

Khi gặp WA, hỏi lại:

- Có giải đúng mục tiêu không?
- Có tự cho phép bỏ đối tượng bắt buộc không?
- Có làm mất bản ghi trùng giá trị không?
- Có xử lý đúng khoảng chạm đầu mút không?
- Bản ghi heap là tài nguyên, công việc đang hoạt động hay ứng viên chưa chọn?
- Có dùng đúng kiểu số cho tổng chi phí không?

Nếu gặp TLE, kiểm tra có quét lại toàn bộ ứng viên hoặc sắp xếp lại sau mỗi thao tác không. Nếu gặp RE, kiểm tra điều kiện heap có đủ phần tử trước khi lấy `top()` và `pop()`.

## 15. Ca kiểm tra và cách đối chiếu

### Với bài ghép khối

Mỗi hàng là một trường hợp độc lập.

| Kích thước ban đầu | Chi phí nhỏ nhất | Ý nghĩa |
|---|---:|---|
| `[7]` | 0 | Không có thao tác ghép |
| `[2,5]` | 7 | Chỉ có một lần ghép |
| `[1,1,1]` | 5 | Giá trị trùng nhau là các khối riêng |
| `[0,0,5]` | 5 | Khối kích thước bằng 0 |
| `[4,3,2,6]` | 29 | Phải đưa khối mới trở lại tập ứng viên |
| `[1,2,100]` | 106 | Tránh để khối lớn chịu nhiều lần tính phí |

Ví dụ cuối ghép `1+2=3`, rồi `3+100=103`, tổng bằng `106`.

Với `n` nhỏ, có thể tự viết cách đối chiếu bằng cách thử mọi cặp khối hiện có, đệ quy trên tập khối sau khi ghép và lấy tổng nhỏ nhất. Không chỉ thử mọi thứ tự của các khối ban đầu, vì mỗi bước còn sinh ra khối mới.

### Với bài phân phòng

| Các khoảng | Số phòng nhỏ nhất | Ý nghĩa |
|---|---:|---|
| `[0,1)` | 1 | Một cuộc họp |
| `[0,1)`, `[1,2)`, `[2,3)` | 1 | Phòng được dùng lại ngay ở đầu mút |
| `[0,10)`, `[1,9)`, `[2,8)` | 3 | Nhiều cuộc họp cùng diễn ra |
| Ba bản ghi đều là `[1,3)` | 3 | Không được gộp các cuộc họp trùng nhau |
| `[0,10)`, `[1,2)`, `[11,12)` | 2 | Phân biệt số phòng đã cấp với số đang bận cuối cùng |
| `[0,4)`, `[1,2)`, `[2,5)`, `[4,6)`, `[5,7)` | 2 | Ví dụ đầy đủ |

Với dữ liệu nhỏ, có thể đối chiếu số phòng bằng cách đếm số khoảng chứa từng thời điểm bắt đầu. Số cuộc họp đang diễn ra chỉ tăng khi có cuộc họp bắt đầu, nên có thể tìm cực đại tại các mốc bắt đầu, dùng điều kiện `s_i ≤ t < f_i`.

Nếu viết thêm thuật toán quét sự kiện để đối chiếu với heap, hãy kiểm tra riêng các mốc kết thúc trùng mốc bắt đầu. Hai cách có thể cùng mắc một lỗi đầu mút nếu chỉ được thử trên dữ liệu ngẫu nhiên không có giá trị bằng nhau.

Các kết quả trong bài được trình bày để tự đối chiếu bằng lập luận. Bài không khẳng định đã chạy hai chương trình, đo thời gian hay nhận một kết quả AC từ hệ thống chấm.

## 16. Câu hỏi tự kiểm tra

### Câu 1: Vì sao tổng kích thước các khối là bất biến nhưng tổng chi phí vẫn phụ thuộc cách ghép?

**Trả lời:** Tổng kích thước còn tồn tại luôn bằng tổng ban đầu, nhưng mỗi đơn vị dữ liệu có thể tham gia nhiều lần ghép. Chi phí phụ thuộc số lần từng khối gốc bị tính lại, tương ứng độ sâu của lá trong cây ghép.

### Câu 2: Nếu đề chỉ cho ghép hai khối kề nhau, có thể dùng nguyên thuật toán hai khối nhỏ nhất không?

**Trả lời:** Không. Hai khối nhỏ nhất có thể không kề nhau, nên quyết định có thể vi phạm tính hợp lệ. Phép đổi vị trí lá trong chứng minh cũng có thể phá ràng buộc thứ tự. Cần phân tích lại bài toán với điều kiện kề nhau.

### Câu 3: Sắp cuộc họp theo lúc kết thúc rồi lấy các cuộc không giao nhau có giải bài ít phòng nhất không?

**Trả lời:** Không. Cách đó chọn một tập cuộc họp cho một phòng, trong khi bài phân phòng bắt buộc tổ chức tất cả. Mục tiêu và tập phương án hợp lệ khác nhau.

### Câu 4: Tại sao khi roomEnds.top() lớn hơn lúc bắt đầu, mọi phòng đều bận?

**Trả lời:** Đỉnh min-heap là thời điểm kết thúc nhỏ nhất trong các phòng đã cấp. Nếu giá trị nhỏ nhất còn lớn hơn lúc bắt đầu thì mọi giá trị khác cũng lớn hơn. Do các cuộc họp đã xử lý đều bắt đầu không muộn hơn cuộc họp hiện tại, mỗi phòng đó đang có một cuộc họp diễn ra.

### Câu 5: Có thể thay if bằng while để xóa mọi phòng rảnh rồi vẫn trả heap.size() cuối cùng không?

**Trả lời:** Không. Khi xóa mọi bản ghi rảnh, heap chuyển sang biểu diễn các cuộc họp đang diễn ra, không còn biểu diễn số phòng đã cấp. Cần theo dõi kích thước lớn nhất nếu dùng biến thể đó.

### Câu 6: Vì sao chi phí nhỏ nhất ở bước hiện tại không phải một chứng minh chung?

**Trả lời:** Một lựa chọn có thể làm tăng mạnh chi phí hoặc hạn chế các lựa chọn về sau. Phản ví dụ mua gói `6` đơn vị giá `4` trước gói `10` đơn vị giá `7` cho thấy trả ít lúc đầu có thể dẫn tới tổng tiền lớn hơn. Muốn kết luận tối ưu, cần một quan hệ trao đổi, thu gọn hoặc cận dưới phù hợp với mô hình cụ thể.

### Câu 7: Hai bài đều dùng min-heap; bất biến khác nhau ở đâu?

**Trả lời:** Ở bài ghép khối, heap chứa các khối còn tồn tại và mỗi lượt giảm số phần tử một đơn vị. Ở bài phân phòng, heap chứa một bản ghi thời điểm kết thúc cho mỗi phòng đã cấp và số phần tử không giảm sau khi xử lý một cuộc họp. Ý nghĩa của bản ghi quyết định cách cập nhật và cách lấy đáp án.