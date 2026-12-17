# Phân tích trạng thái thắng và thua bằng quy hoạch động

Trong một bài lập trình thi đấu, việc thử mọi chuỗi nước đi thường tạo ra một cây tìm kiếm rất lớn. Tuy nhiên, nhiều nhánh có thể dẫn tới cùng một tình huống. Quy hoạch động giúp ta giải mỗi tình huống một lần, rồi dùng kết quả đó để xác định ai có thể ép thắng khi cả hai chơi tối ưu.

Bài này tập trung vào trò chơi hai người, luân phiên, không có yếu tố ngẫu nhiên và kết thúc sau hữu hạn nước đi. Ta sẽ xây dựng trạng thái thắng/thua, chứng minh công thức chuyển, cài đặt lời giải và thiết kế ca kiểm thử.

## 1. Chốt luật trước khi viết công thức

Xét trò chơi lấy sỏi:

- Ban đầu có $N$ viên sỏi trong một đống.
- Hai người luân phiên đi; người thứ nhất đi trước.
- Mỗi lượt được lấy đúng một số viên thuộc tập $A$, không được lấy quá số sỏi còn lại.
- Người không thực hiện được nước đi hợp lệ sẽ thua.
- Cả hai biết toàn bộ trạng thái và luôn chọn cách chơi tốt nhất cho mình.

Đây là quy ước **normal play**: không đi được thì thua. Nếu đống sỏi trở thành rỗng sau lượt của bạn, đối thủ không còn nước đi và bạn thắng. Nhưng nếu đống còn sỏi mà mọi lượng lấy trong $A$ đều lớn hơn số sỏi còn lại, người đến lượt vẫn thua.

Ví dụ, với $A=\{2,5\}$, trạng thái còn một viên cũng không có nước đi. Không được mặc định rằng chỉ trạng thái rỗng mới là trạng thái kết thúc.

### Điều kiện áp dụng trực tiếp

Mô hình thắng/thua dưới đây cần:

1. Hai người có lợi ích đối lập: một người thắng thì người kia thua.
2. Mỗi lượt đúng một người chọn một nước đi.
3. Không có thông tin bị che giấu hay kết quả ngẫu nhiên.
4. Mọi ván chơi kết thúc, không thể lặp vô hạn.
5. Không có kết quả hòa trong mô hình đang xét.

Điều kiện 4 thường được chứng minh bằng một đại lượng nguyên không âm giảm nghiêm ngặt sau mỗi lượt. Trong trò chơi lấy sỏi, số sỏi còn lại chính là đại lượng đó, miễn là mọi phần tử của $A$ đều dương.

## 2. Trạng thái phải chứa đủ thông tin cho tương lai

Một **trạng thái** là thông tin đủ để xác định:

- Các nước đi hợp lệ.
- Trạng thái sau mỗi nước đi.
- Điều kiện kết thúc và người thắng/thua.

Với trò chơi lấy sỏi ở trên, chỉ cần số sỏi còn lại $x$. Ta không cần lưu lịch sử lấy sỏi vì lịch sử không ảnh hưởng đến những nước đi tiếp theo.

Nếu luật đổi thành “không được lấy cùng số viên như lượt ngay trước”, chỉ lưu $x$ là thiếu. Khi đó phải lưu thêm lượng lấy ở lượt trước, chẳng hạn $(x,\text{last})$.

Nếu hai người có tập nước đi khác nhau, hoặc luật phụ thuộc vào danh tính người đang đi, có thể cần thêm biến chỉ lượt. Không thêm biến lượt một cách máy móc, nhưng cũng không được bỏ nó khi nó ảnh hưởng đến tương lai.

**Mẹo kiểm tra:** nếu hai tình huống được gộp vào cùng một trạng thái mà có nước đi hợp lệ khác nhau, định nghĩa trạng thái đang sai hoặc thiếu.

## 3. Thắng và thua luôn xét từ người đang đến lượt

Đặt:

- $win[s]=\text{true}$ nếu người **đang đến lượt tại trạng thái $s$** có chiến lược đảm bảo thắng.
- $win[s]=\text{false}$ nếu người đó không thể tránh thua trước một đối thủ chơi tối ưu.

Sau một nước đi $s\to t$, người đang đi tại $t$ là đối thủ của người vừa đi tại $s$.

Đây là điểm dễ nhầm nhất: $win[t]=\text{true}$ không có nghĩa người thứ nhất thắng ở $t$. Nó có nghĩa **người đến lượt ở $t$ thắng**.

### Hai quy tắc cốt lõi

Gọi $Next(s)$ là tập trạng thái có thể đi tới từ $s$:

$$
win[s]=
\begin{cases}
\text{true}, & \text{nếu tồn tại }t\in Next(s)\text{ có }win[t]=\text{false},\\
\text{false}, & \text{nếu mọi }t\in Next(s)\text{ đều có }win[t]=\text{true}.
\end{cases}
$$

Diễn giải:

- **Trạng thái thắng:** có ít nhất một nước đi đẩy đối thủ vào trạng thái thua.
- **Trạng thái thua:** không có nước đi như vậy; mọi nước hợp lệ đều đưa đối thủ tới trạng thái thắng.

Với quy ước không đi được thì thua, trạng thái không có nước đi là trạng thái thua. Điều này cũng phù hợp với công thức: không tồn tại trạng thái con thua để chọn.

Có thể viết ngắn bằng phép OR:

$$
win[s]=\bigvee_{t\in Next(s)}\neg win[t].
$$

Chỉ cần **một** nước đi tốt để thắng, nhưng phải kiểm tra **toàn bộ** nước đi hợp lệ trước khi kết luận thua.

### Vì sao công thức đúng?

Quy nạp theo số bước tối đa còn lại của ván chơi:

- Ở trạng thái không có nước đi, người đang chơi thua theo luật.
- Giả sử đã biết đúng kết quả của mọi trạng thái đi tới được trong một nước.
- Nếu có trạng thái con thua, chọn nước đi tới đó. Đối thủ nhận một tình huống mà họ không thể tránh thua.
- Nếu mọi trạng thái con đều thắng, bất kể chọn nước nào, đối thủ cũng có chiến lược thắng từ tình huống họ nhận được.

Vì trò chơi kết thúc hữu hạn, lập luận đi từ các trạng thái kết thúc lên bao phủ toàn bộ trạng thái cần xét.

## 4. Ví dụ đầy đủ với tập lượng lấy $\{1,3,4\}$

Đặt $win[x]$ là kết quả khi còn $x$ viên và một người chuẩn bị đi.

Điều kiện đầu:

$$
win[0]=\text{false}.
$$

Với $x>0$:

$$
win[x]=\bigvee_{a\in A,\ a\le x}\neg win[x-a].
$$

Ta chỉ xét $a\le x$. Lấy nhiều hơn số sỏi đang có không phải là một nước đi.

Ký hiệu T là thắng, B là thua. Bảng dưới đây được tính từ trái sang phải theo số sỏi:

| $x$ | Các trạng thái kế tiếp | Kết quả | Một lượng lấy đảm bảo thắng |
|---:|---|:---:|---:|
| 0 | Không có | B | Không có |
| 1 | 0 (B) | T | 1 |
| 2 | 1 (T) | B | Không có |
| 3 | 2 (B), 0 (B) | T | 1 |
| 4 | 3 (T), 1 (T), 0 (B) | T | 4 |
| 5 | 4 (T), 2 (B), 1 (T) | T | 3 |
| 6 | 5 (T), 3 (T), 2 (B) | T | 4 |
| 7 | 6 (T), 4 (T), 3 (T) | B | Không có |
| 8 | 7 (B), 5 (T), 4 (T) | T | 1 |
| 9 | 8 (T), 6 (T), 5 (T) | B | Không có |
| 10 | 9 (B), 7 (B), 6 (T) | T | 1 |

Hai tình huống đáng chú ý:

- Còn 6 viên: lấy 4, để lại 2. Đối thủ chỉ lấy được 1, để lại 1; ta lấy viên cuối và thắng.
- Còn 7 viên: mọi nước đều chuyển sang trạng thái thắng cho đối thủ. Không có lựa chọn nào đảm bảo thắng nếu đối thủ chơi đúng.

Vì vậy, “lấy được nhiều nhất có thể” không phải một chiến lược tổng quát. Với 3 viên, lấy 1 hoặc lấy 3 đều thắng; với 8 viên, nước lấy 1 là nước thắng trong khi lấy 3 hoặc 4 đều đưa đối thủ tới trạng thái thắng.

## 5. Chọn thứ tự tính để không dùng kết quả chưa biết

### 5.1. Quy hoạch động từ dưới lên

Do $a>0$, mỗi phụ thuộc $x-a$ luôn nhỏ hơn $x$. Ta tính:

$$
0,1,2,\ldots,N.
$$

Mã giả:

```text
win[0..N] = false
choice[0..N] = không có

for x = 1..N:
    for mỗi a thuộc A:
        if a <= x and win[x - a] == false:
            win[x] = true
            choice[x] = a
            break
```

Ban đầu một trạng thái được đặt là thua. Chỉ đổi thành thắng khi tìm được một nước đi tới trạng thái thua. Không được đổi lại thành thua chỉ vì sau đó gặp một trạng thái con thắng.

Lệnh `break` là hợp lệ vì bài toán chỉ hỏi có tồn tại nước thắng hay không. Nó không có nghĩa nước đó thắng nhanh nhất, lấy nhiều nhất hay nhỏ nhất, trừ khi ta quy định thứ tự duyệt tương ứng.

### 5.2. Đệ quy có nhớ

Có thể tính từ trạng thái ban đầu và chỉ mở những trạng thái đạt tới được:

```text
solve(s):
    nếu đã lưu kết quả s:
        trả về kết quả đó

    result = false
    for mỗi t trong Next(s):
        nếu solve(t) == false:
            result = true
            dừng vòng lặp

    lưu result cho s
    trả về result
```

Cách này cần phân biệt **chưa tính**, **đã tính thua**, **đã tính thắng**. Không dùng giá trị false để đồng thời biểu diễn “chưa tính” và “đã tính thua”, vì như vậy các trạng thái thua có thể bị tính đi tính lại.

Đệ quy có nhớ phù hợp khi không gian lý thuyết lớn nhưng chỉ có ít trạng thái đạt tới được. Tuy nhiên, độ sâu đệ quy lớn có thể gây tràn ngăn xếp. Với trò chơi lấy sỏi và $N$ lớn, cách từ dưới lên thường đơn giản, an toàn hơn.

## 6. Lời giải C++17 hoàn chỉnh

### Đề bài minh họa

Cho $N$ và $K$, tiếp theo là $K$ lượng lấy hợp lệ $a_1,\ldots,a_K$. Hai người chơi trò lấy sỏi với luật ở phần 1.

Ràng buộc:

- $0\le N\le 200\,000$.
- $1\le K\le 50$.
- $1\le a_i\le 200\,000$.
- Các lượng lấy có thể trùng nhau.

In `First` nếu người đi trước có chiến lược thắng, ngược lại in `Second`.

**Đầu vào mẫu:**

```text
7 3
1 3 4
```

**Đầu ra mẫu:**

```text
Second
```

Từ 7 có thể chuyển tới 6, 4 hoặc 3; cả ba trạng thái đều thắng cho người tiếp theo.

### Cài đặt

```cpp
#include <algorithm>
#include <iostream>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int N, K;
    cin >> N >> K;

    vector<int> moves(K);
    for (int &a : moves) cin >> a;

    sort(moves.begin(), moves.end());
    moves.erase(unique(moves.begin(), moves.end()), moves.end());

    // win[x]: người đến lượt khi còn x viên có thể ép thắng.
    vector<unsigned char> win(N + 1, 0);
    vector<int> choice(N + 1, -1);

    // win[0] giữ nguyên là 0: không có nước đi thì thua.
    for (int x = 1; x <= N; ++x) {
        for (int a : moves) {
            if (a > x) break;  // moves đã được sắp tăng dần

            if (!win[x - a]) {
                win[x] = 1;
                choice[x] = a;
                break;
            }
        }
    }

    cout << (win[N] ? "First" : "Second") << '\n';
    return 0;
}
```

Mảng `choice` lưu một nước thắng để phục vụ giải thích hoặc mở rộng đề bài; đề minh họa chỉ yêu cầu in tên người thắng nên không in mảng này. Nếu không cần truy xuất chiến lược, có thể bỏ `choice`.

### Chiến lược lấy từ bảng DP

Nếu `win[x]` là đúng, chọn `choice[x]` rồi chuyển sang $x-choice[x]$. Trạng thái mới là thua cho đối thủ.

Sau lượt đối thủ, nếu ván chơi chưa kết thúc, họ phải đưa ta tới một trạng thái thắng. Ta tiếp tục chọn nước đi đã lưu tại trạng thái đó. Do số sỏi giảm nghiêm ngặt, quá trình kết thúc và chiến lược đảm bảo thắng.

Nếu `win[N]` là sai, không có nước đi đảm bảo thắng trước đối thủ tối ưu. Điều này không cấm đối thủ mắc sai lầm; nó chỉ nói ta không thể buộc họ thua.

### Độ phức tạp và giới hạn

Gọi $K'$ là số lượng lấy khác nhau sau khi loại trùng:

- Sắp xếp và loại trùng: $O(K\log K)$ thời gian.
- Tính DP: $O(NK')$ thời gian trong trường hợp xấu nhất.
- Tổng thời gian: $O(K\log K+NK')$.
- Bộ nhớ: $O(N+K)$.

Với ràng buộc trên, phần DP xét không quá $200\,000\times50=10\,000\,000$ cặp $(x,a)$. Đây là cơ sở để đánh giá lời giải theo giới hạn thời gian của đề, thay vì chỉ nói “DP chắc sẽ đủ nhanh”.

`win` dùng khoảng 0,2 MB. Nếu `int` có kích thước 4 byte, `choice` dùng khoảng 0,8 MB; chưa tính các vùng nhớ nhỏ khác và chi phí của chương trình.

## 7. Mở rộng sang đồ thị trạng thái

Không phải trò chơi nào cũng dùng một số nguyên làm trạng thái. Hãy tưởng tượng mỗi trạng thái là một đỉnh, mỗi nước đi là một cạnh có hướng:

$$
s\to t\quad\Longleftrightarrow\quad\text{có một nước đi hợp lệ từ }s\text{ đến }t.
$$

Nếu đồ thị trạng thái không có chu trình, ta vẫn dùng đúng hai quy tắc thắng/thua.

### Ví dụ trạng thái hai chiều

Có hai đống gồm $i$ và $j$ viên. Mỗi lượt được:

- Bỏ 1 viên từ đống thứ nhất, nếu còn.
- Hoặc bỏ 1 viên từ đống thứ hai, nếu còn.
- Hoặc bỏ 1 viên từ mỗi đống, nếu cả hai đều còn.

Người không đi được thua. Đặt $win[i][j]$ theo góc nhìn người đang đi:

$$
win[i][j]=
(i>0\land\neg win[i-1][j])
\lor(j>0\land\neg win[i][j-1])
\lor(i>0\land j>0\land\neg win[i-1][j-1]).
$$

Trạng thái $(0,0)$ là thua. Tổng $i+j$ giảm sau mỗi lượt nên không có chu trình.

Có thể duyệt $i$ tăng dần, bên trong duyệt $j$ tăng dần. Những ô mà công thức phụ thuộc đều đã có kết quả. Với các đống ban đầu có kích thước $X,Y$, cách này tốn $O((X+1)(Y+1))$ thời gian và bộ nhớ.

### Đồ thị tổng quát không có chu trình

Với đồ thị cho sẵn:

1. Tìm một thứ tự topo.
2. Do cạnh $s\to t$ nghĩa là kết quả $s$ phụ thuộc vào $t$, tính DP theo **thứ tự topo đảo ngược**.
3. Đỉnh không có cạnh đi ra là thua theo luật normal play.
4. Đỉnh có ít nhất một cạnh tới đỉnh thua là thắng; các đỉnh còn lại là thua.

Nếu có $V$ trạng thái và $E$ nước đi, xét mỗi đỉnh và cạnh một số lần hằng số cho độ phức tạp $O(V+E)$. Bảng kết quả chiếm $O(V)$ bộ nhớ; nếu lưu cả đồ thị thì tổng bộ nhớ là $O(V+E)$.

Không gian trạng thái vẫn có thể rất lớn. Đúng công thức không đồng nghĩa đủ thời gian: một trạng thái gồm nhiều đống có thể khiến số tổ hợp kích thước đống tăng mạnh. Cần ước lượng số trạng thái thực tế trước khi chọn DP trực tiếp.

## 8. Những trường hợp không được áp dụng máy móc

### Có chu trình hoặc có thể hòa

Giả sử chỉ có hai trạng thái $A,B$, với hai nước đi bắt buộc $A\to B$ và $B\to A$. Không có trạng thái kết thúc; một ván chơi có thể lặp mãi.

Không được gán một đỉnh đang nằm trên ngăn xếp đệ quy thành “thua” để thoát vòng lặp. Điều đó tự ý thay luật trò chơi và có thể làm sai kết quả.

Khi có chu trình, phải đọc chính xác quy tắc xử lý lặp hoặc hòa. Bài toán có thể cần phân loại thắng/thua/hòa bằng phương pháp khác, không còn là DP đơn giản trên đồ thị không chu trình.

### Luật kết thúc thay đổi

Nếu đề nói “người lấy viên cuối cùng thua”, kết quả trạng thái kết thúc và cách mô hình hóa phải được xác định lại. Không chép nguyên `win[0] = false` từ trò chơi normal play.

Ví dụ với một đống và chỉ được lấy 1 viên, bắt đầu từ 1 viên:

- Không đi được thì thua: người đi trước thắng.
- Lấy viên cuối thì thua: người đi trước thua.

Chỉ thay một câu luật có thể đảo ngược kết quả.

### Có điểm số hoặc xác suất

Nếu mục tiêu là tối đa hóa chênh lệch điểm, chỉ lưu thắng/thua có thể mất thông tin cần thiết. Nếu nước đi có kết quả ngẫu nhiên, công thức “tồn tại trạng thái con thua” cũng không đủ để tính xác suất thắng.

Trong các trường hợp đó, cần chọn giá trị DP phù hợp với mục tiêu, thay vì ép mọi trò chơi vào một mảng boolean.

## 9. Các lỗi thường gặp và cách phát hiện

| Lỗi | Vì sao sai | Cách kiểm tra |
|---|---|---|
| Xét kết quả từ người thứ nhất ở mọi trạng thái nhưng dùng công thức đổi lượt | Ý nghĩa của bảng và phép chuyển không thống nhất | Viết rõ “người đến lượt” bên cạnh định nghĩa |
| Dùng `win[x-a]` thay vì `!win[x-a]` | Quên rằng đối thủ là người đi tiếp | Trạng thái 1 viên với lượng lấy 1 phải thắng |
| Kết luận thua sau khi gặp một trạng thái con thắng | Có thể vẫn còn nước khác tới trạng thái thua | Chỉ kết luận thua sau khi xét hết nước hợp lệ |
| Cho rằng còn sỏi thì luôn đi được | Tập lượng lấy có thể không chứa 1 | Thử $N=1,A=\{2,5\}$ |
| Dùng chỉ số $x-a<0$ | Đã xét nước đi bất hợp lệ | Kiểm tra $a\le x$ trước khi truy cập |
| Khởi tạo tất cả là thắng | Không có căn cứ cho trạng thái chưa xét | Khởi tạo thua và tìm chứng cứ để đổi sang thắng |
| Dùng `break` khi `a>x` nhưng chưa sắp xếp | Có thể bỏ qua lượng lấy nhỏ xuất hiện sau đó | Thử danh sách `4 1 3` với $N=1$ |
| Lưu nước đi cho trạng thái thua | Không tồn tại nước đảm bảo thắng | Giữ giá trị đánh dấu như -1 |
| Suy công thức chu kỳ từ vài dòng bảng | Mẫu ngắn chưa phải chứng minh | Chứng minh tính lặp hoặc tiếp tục dùng DP trong giới hạn |

Một lỗi khác là nghĩ “thua nghĩa là mọi cách chơi đều thua dù đối thủ chơi thế nào”. Định nghĩa đúng là: đối thủ có thể ép thắng nếu họ chơi tối ưu. Đối thủ vẫn có thể tự bỏ lỡ chiến thắng.

## 10. Tự tạo ca kiểm thử

Các ca sau đều theo luật không đi được thì thua:

| $N$ | Danh sách lượng lấy | Kết quả | Điều cần kiểm tra |
|---:|---|---|---|
| 0 | 1, 3, 4 | Second | Trạng thái rỗng |
| 1 | 2, 5 | Second | Còn sỏi nhưng không có nước |
| 1 | 4, 1, 3 | First | Danh sách chưa sắp xếp |
| 2 | 1, 3, 4 | Second | Phép đổi góc nhìn sau mỗi lượt |
| 2 | 2, 5 | First | Lấy hết số sỏi đúng một lượt |
| 4 | 2 | Second | Không suy kết quả chỉ từ chẵn/lẻ của $N$ |
| 7 | 1, 3, 4 | Second | Tất cả trạng thái con đều thắng |
| 8 | 1, 3, 4 | First | Chỉ một nước thắng: lấy 1 |
| 8 | 4, 1, 1, 3 | First | Lượng lấy trùng không đổi luật |

Ngoài đối chiếu đầu ra, có thể kiểm tra các bất biến của bảng:

- Nếu `win[x]` là đúng, `choice[x]` phải hợp lệ và `win[x-choice[x]]` phải sai.
- Nếu `win[x]` là sai, mọi nước hợp lệ phải đi tới trạng thái thắng.
- Trạng thái không có nước đi phải thua theo đúng luật đang dùng.

Để thử nghiệm với các giá trị nhỏ, có thể tự viết một bộ duyệt hết cây ván chơi, rồi so sánh với DP. Bộ kiểm tra phải sinh nước đi và xử lý điều kiện kết thúc đúng; hai chương trình cùng chép một lỗi luật sẽ không giúp phát hiện lỗi đó.

Khi nhận Wrong Answer từ hệ thống chấm, kiểm tra lại luật kết thúc, góc nhìn của trạng thái và tập nước hợp lệ trước. Khi nhận Time Limit Exceeded, ước lượng lại số trạng thái nhân với số nước đi, kiểm tra xem đệ quy có thực sự ghi nhớ cả trạng thái thua hay không.

## 11. Bài tập tự luyện

### Bài 1: Lấy 1 hoặc 2 viên

Theo luật normal play, hãy:

1. Lập bảng thắng/thua cho $0\le x\le9$.
2. Dự đoán dạng tổng quát của trạng thái thua.
3. Chứng minh dự đoán bằng hai quy tắc thắng/thua, không chỉ dựa vào bảng.

### Bài 2: Không có lượng lấy 1

Cho $A=\{2,5\}$. Xác định kết quả khi ban đầu có 7 và 9 viên. Nếu thắng, nêu một nước đi đảm bảo thắng.

### Bài 3: Hai đống nhỏ

Dùng trò chơi hai đống ở phần 7. Tính kết quả cho $(1,1)$, $(1,2)$ và $(2,2)$. Với mỗi trạng thái thắng, chỉ ra một nước đi tới trạng thái thua.

## 12. Đáp án đối chiếu

### Bài 1

Các trạng thái thua là $0,3,6,9$ trong đoạn đã cho. Tổng quát:

$$
win[x]=\text{false}\quad\Longleftrightarrow\quad x\equiv0\pmod3.
$$

Chứng minh bằng quy nạp:

- Từ một bội dương của 3, lấy 1 hoặc 2 đều để lại số không chia hết cho 3.
- Từ số dư 1, lấy 1 để về bội của 3.
- Từ số dư 2, lấy 2 để về bội của 3.
- Trạng thái 0 là thua theo luật.

Các nước được nêu đều hợp lệ trong trường hợp tương ứng. Vì vậy, số chia hết cho 3 là thua và các số còn lại là thắng.

### Bài 2

Với $A=\{2,5\}$:

| $x$ | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 |
|---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| Kết quả | B | B | T | T | B | T | T | B | B | T |

- 7 viên: thua, vì lấy 2 tới 5 và lấy 5 tới 2, đều thắng cho đối thủ.
- 9 viên: thắng; có thể lấy 2 để lại 7, hoặc lấy 5 để lại 4.

### Bài 3

- $(1,1)$ thắng: bỏ 1 viên từ mỗi đống để tới $(0,0)$ thua.
- $(1,2)$ thắng: bỏ 1 viên từ đống thứ nhất để tới $(0,2)$ thua. Từ $(0,2)$ chỉ có thể đi tới $(0,1)$ thắng.
- $(2,2)$ thua: ba trạng thái con $(1,2)$, $(2,1)$ và $(1,1)$ đều thắng. Kết quả của $(2,1)$ đối xứng với $(1,2)$.

## Tóm tắt cách làm trong phòng thi

1. Đọc kỹ người không đi được thắng hay thua, và có cho phép hòa hay không.
2. Định nghĩa trạng thái đủ thông tin, gắn kết quả với người đang đến lượt.
3. Liệt kê đúng các nước hợp lệ và chứng minh ván chơi kết thúc.
4. Đặt trạng thái kết thúc theo luật.
5. Dùng quy tắc: **tồn tại nước tới thua thì thắng; nếu không có thì thua**.
6. Chọn thứ tự tính bảo đảm mọi phụ thuộc đã có kết quả.
7. Ước lượng số trạng thái và số nước chuyển, lưu nước thắng nếu đề cần.
8. Thử trạng thái rỗng, không có nước đi, chỉ một nước đi và các trạng thái mọi nước đều trao lợi thế cho đối thủ.

