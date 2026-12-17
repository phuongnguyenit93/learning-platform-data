# Khôi phục nghiệm từ bảng trạng thái hoặc thông tin truy vết

Một bảng quy hoạch động có thể cho biết giá trị tối ưu nhưng chưa cho biết phải chọn những phần tử nào, đi qua những vị trí nào hoặc thực hiện những thao tác nào để đạt giá trị đó.

**Khôi phục nghiệm** là quá trình đi ngược các chuyển trạng thái đã tạo ra đáp án, ghi lại quyết định tương ứng rồi đưa chúng về thứ tự đầu ra cần có.

Hai cách phổ biến là:

- Giữ bảng giá trị đủ để suy ra một chuyển tối ưu khi truy ngược.
- Lưu thông tin truy vết trong lúc cập nhật, chẳng hạn trạng thái trước, thao tác đã dùng hoặc cờ chọn một vật.

Điểm quan trọng là mỗi bước truy ngược phải thật sự thuộc một lời giải tối ưu của trạng thái hiện tại. Một dãy chỉ số trông hợp lệ chưa chắc đạt đáp án; một dãy đạt tổng giá trị đúng cũng có thể dùng cùng một vật hai lần.

Bài học dùng ba lô 0/1 làm ví dụ chính, đối chiếu cách lưu bảng với lưu quyết định, rồi mở rộng sang khôi phục dãy con chung dài nhất. Phần kiểm tra tập trung vào cả giá trị tối ưu lẫn nghiệm làm chứng.

## 1. Giá trị tối ưu và nghiệm làm chứng là hai kết quả khác nhau

Giả sử một bài ba lô có đáp án tối ưu bằng `7`. Con số đó chưa xác định:

- Những vật nào được chọn.
- Tổng khối lượng của chúng có vượt sức chứa không.
- Có vật nào được dùng nhiều lần không.
- Có nhiều cách chọn cùng giá trị `7` hay không.

Một nghiệm làm chứng là danh sách các chỉ số vật cụ thể. Từ danh sách đó, có thể tính lại tổng khối lượng và tổng giá trị để xác nhận nó thực hiện được đáp án.

Tương tự:

| Bài toán | Giá trị DP | Nghiệm cần khôi phục |
|---|---|---|
| Ba lô 0/1 | Tổng giá trị lớn nhất | Các chỉ số vật được chọn |
| Đường đi chi phí nhỏ nhất | Chi phí nhỏ nhất | Dãy đỉnh hoặc dãy bước |
| Dãy con chung dài nhất | Độ dài lớn nhất | Một dãy con chung có độ dài đó |
| Phân đoạn tối ưu | Số đoạn hoặc chi phí tốt nhất | Các điểm cắt |
| Biến đổi chuỗi | Số thao tác ít nhất | Dãy thao tác hợp lệ |

Trước khi thiết kế truy vết, đọc rõ đề yêu cầu **một nghiệm bất kỳ**, một nghiệm có điều kiện phá hòa riêng hay toàn bộ các nghiệm. Ba yêu cầu có thể cần những lượng thông tin rất khác nhau.

## 2. Nguyên tắc chung: đi theo một chuyển đạt giá trị hiện tại

Giả sử một trạng thái tối ưu có công thức:

\[
DP(s)=\max_{p\to s}\bigl(DP(p)+gain(p,s)\bigr).
\]

Muốn truy ngược từ `s`, chọn một trạng thái trước `p` thỏa:

\[
DP(s)=DP(p)+gain(p,s).
\]

Sau đó:

1. Ghi quyết định của chuyển `p -> s` nếu nó tạo ra một phần của nghiệm.
2. Đổi trạng thái hiện tại thành `p`.
3. Lặp tới trạng thái cơ sở.

Với bài lấy nhỏ nhất, thay `max` bằng `min`; điều kiện đạt giá trị vẫn tương tự.

Ba điều kiện phải được bảo đảm:

- Trạng thái trước là hợp lệ và có thể đạt được.
- Chuyển trạng thái đúng với mô hình đề bài.
- Có một đại lượng giảm hoặc tăng có giới hạn để quá trình truy vết kết thúc.

Nếu công thức DP lấy từ nhiều chiều, truy vết phải cập nhật đầy đủ các chiều ấy. Chỉ đổi sức chứa mà quên giảm số vật đã xét có thể biến một lời giải 0/1 thành lấy lặp vật.

### Không phải mọi bước truy ngược đều phát ra một phần tử

Một chuyển có thể biểu diễn việc bỏ một vật, bỏ một ký tự hoặc không thực hiện thao tác. Bước đó vẫn cần cập nhật trạng thái nhưng không nhất thiết thêm gì vào danh sách nghiệm.

Vì vậy, số bước truy vết và số phần tử đầu ra không phải lúc nào cũng bằng nhau.

## 3. Bài toán mẫu: ba lô 0/1 và danh sách vật được chọn

Có `n` vật, đánh số từ `1`. Vật thứ `i` có khối lượng `w_i` và giá trị `v_i`.

Chọn mỗi vật tối đa một lần sao cho tổng khối lượng không vượt `W`, đồng thời tổng giá trị lớn nhất. In cả giá trị tối ưu và một danh sách chỉ số vật đạt được nó.

Giới hạn:

- `0 ≤ n ≤ 500`.
- `0 ≤ W ≤ 5000`.
- `1 ≤ w_i ≤ 10^9`.
- `0 ≤ v_i ≤ 10^9`.
- Được chọn tập rỗng, giá trị bằng `0`.
- Không bắt buộc lấp đầy đúng sức chứa.
- Nếu có nhiều nghiệm tối ưu, in một nghiệm bất kỳ.

### Đầu vào

Dòng đầu chứa `n W`. Mỗi dòng trong `n` dòng tiếp theo chứa `w_i v_i`.

### Đầu ra

- Dòng đầu: tổng giá trị lớn nhất.
- Dòng thứ hai: số vật được chọn.
- Dòng thứ ba: các chỉ số được chọn theo thứ tự tăng dần; nếu không chọn vật nào, in dòng trống.

### Ví dụ

```text
Input
4 5
2 3
3 4
4 5
1 1

Output
7
2
1 2
```

Hai vật `1` và `2` có tổng khối lượng `2+3=5`, tổng giá trị `3+4=7`.

Các vật vẫn phải được phân biệt theo chỉ số. Hai vật có cùng khối lượng và giá trị là hai bản ghi riêng, mỗi bản ghi được chọn tối đa một lần.

## 4. Bảng hai chiều cung cấp đủ thông tin lịch sử

Đặt:

\[
F_i(c)=\text{giá trị lớn nhất khi chỉ xét các vật 1..i và tổng khối lượng không vượt }c.
\]

Cơ sở:

\[
F_0(c)=0\quad\text{với mọi }0\le c\le W.
\]

Nếu không lấy vật `i`, kết quả là `F_{i-1}(c)`. Nếu lấy vật đó và nó vừa, kết quả là `F_{i-1}(c-w_i)+v_i`.

Do đó:

\[
F_i(c)=\max\left(F_{i-1}(c),F_{i-1}(c-w_i)+v_i\right)
\]

với nhánh lấy chỉ được xét khi `c≥w_i`.

Bảng lưu toàn bộ lớp `i`, nên khi truy vết có thể hỏi trực tiếp: đáp án hiện tại đã đạt được mà không dùng vật `i` chưa?

### Quy tắc truy vết

Bắt đầu ở `(i,c)=(n,W)`.

- Nếu `F_i(c)=F_{i-1}(c)`, bỏ vật `i`, chuyển sang `(i-1,c)`.
- Nếu hai giá trị khác nhau, nhánh bỏ không đạt đáp án. Chọn vật `i`, ghi chỉ số và chuyển sang `(i-1,c-w_i)`.

Trong trường hợp thứ hai, theo công thức DP chắc chắn có `c≥w_i` và:

\[
F_i(c)=F_{i-1}(c-w_i)+v_i.
\]

Mỗi bước đều giảm `i`, nên sau đúng `n` lần xét vật sẽ kết thúc. Không cần sức chứa phải về `0`, vì đề cho phép để trống ba lô.

Nếu sức chứa còn `2` khi đã về lớp `0`, điều đó có nghĩa nghiệm dùng ít hơn `W` khối lượng, không phải truy vết bị thiếu.

## 5. Lần theo bảng của ví dụ

Các cột là mức sức chứa `c=0..5`.

| Lớp đã xét | 0 | 1 | 2 | 3 | 4 | 5 |
|---|---:|---:|---:|---:|---:|---:|
| Không có vật | 0 | 0 | 0 | 0 | 0 | 0 |
| Vật 1: `(2,3)` | 0 | 0 | 3 | 3 | 3 | 3 |
| Thêm vật 2: `(3,4)` | 0 | 0 | 3 | 4 | 4 | 7 |
| Thêm vật 3: `(4,5)` | 0 | 0 | 3 | 4 | 5 | 7 |
| Thêm vật 4: `(1,1)` | 0 | 1 | 3 | 4 | 5 | 7 |

Truy ngược từ ô cuối:

| Trạng thái | So sánh | Quyết định | Trạng thái tiếp theo |
|---|---|---|---|
| `(4,5)` | `F_4(5)=F_3(5)=7` | Bỏ vật 4 | `(3,5)` |
| `(3,5)` | `F_3(5)=F_2(5)=7` | Bỏ vật 3 | `(2,5)` |
| `(2,5)` | `F_2(5)=7`, `F_1(5)=3` | Chọn vật 2 | `(1,2)` |
| `(1,2)` | `F_1(2)=3`, `F_0(2)=0` | Chọn vật 1 | `(0,0)` |

Các vật được ghi theo thứ tự `2,1`, ngược với thứ tự tăng của chỉ số. Đảo danh sách một lần trước khi in để thu được `1,2`.

Không sắp xếp lại dữ liệu vật chỉ để in chỉ số. Nếu một thuật toán thật sự cần sắp vật trước DP, phải giữ mã gốc riêng để khôi phục đúng đối tượng đầu vào.

## 6. Chương trình C++17 đầy đủ

```cpp
#include <algorithm>
#include <iostream>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, capacity;
    cin >> n >> capacity;

    vector<int> weight(n + 1);
    vector<long long> value(n + 1);
    for (int i = 1; i <= n; ++i) {
        cin >> weight[i] >> value[i];
    }

    vector<vector<long long>> dp(
        n + 1, vector<long long>(capacity + 1, 0));

    for (int i = 1; i <= n; ++i) {
        for (int c = 0; c <= capacity; ++c) {
            dp[i][c] = dp[i - 1][c];
            if (weight[i] <= c) {
                dp[i][c] = max(dp[i][c],
                              dp[i - 1][c - weight[i]] + value[i]);
            }
        }
    }

    vector<int> chosen;
    int remainingCapacity = capacity;

    for (int i = n; i >= 1; --i) {
        if (dp[i][remainingCapacity]
            == dp[i - 1][remainingCapacity]) {
            continue;
        }

        chosen.push_back(i);
        remainingCapacity -= weight[i];
    }

    reverse(chosen.begin(), chosen.end());

    cout << dp[n][capacity] << '\n';
    cout << chosen.size() << '\n';
    for (int i = 0; i < static_cast<int>(chosen.size()); ++i) {
        if (i > 0) {
            cout << ' ';
        }
        cout << chosen[i];
    }
    cout << '\n';
    return 0;
}
```

Vật nặng hơn sức chứa không được dùng làm chỉ số trừ cho tới khi đã kiểm tra `weight[i]≤c`. Với `n=0` hoặc `W=0`, chương trình có thể chọn tập rỗng và vẫn in đủ ba dòng theo hợp đồng đầu ra.

Giá trị tối ưu không vượt tổng giá trị `n` vật, tối đa `5·10^11`, nên bảng dùng `long long`. Khối lượng trong giới hạn đề nằm trong kiểu `int`, và chỉ số sức chứa tối đa là `5000`.

### Độ phức tạp và bộ nhớ

- Điền bảng: `O(n(W+1))`.
- Truy vết: `O(n)`.
- Đảo và in danh sách: `O(n)` trong trường hợp xấu nhất.
- Bộ nhớ: `O((n+1)(W+1))` cho bảng, cộng `O(n)` dữ liệu và nghiệm.

Tại giới hạn lớn nhất, bảng có `501·5001=2505501` ô. Riêng dữ liệu số 64 bit của bảng dùng khoảng `20` triệu byte, chưa kể quản lý vector và các mảng khác. Cần đối chiếu với giới hạn bộ nhớ thật của đề; không ghi bộ nhớ `O(W)` khi vẫn giữ toàn bộ bảng hai chiều.

## 7. Vì sao nghiệm truy vết hợp lệ và tối ưu?

### Không dùng một vật hai lần

Mỗi bước giảm chỉ số lớp từ `i` xuống `i-1`. Vật `i` chỉ được quyết định ở một bước duy nhất, nên không thể xuất hiện lặp trong danh sách.

### Không vượt sức chứa

Chỉ có thể chọn vật trong nhánh có `c≥w_i`. Mỗi lần chọn trừ đúng khối lượng, nên sức chứa còn lại không âm.

Tổng khối lượng các vật đã chọn bằng `W` trừ sức chứa còn lại cuối cùng, do đó không vượt `W`.

### Tổng giá trị khớp đáp án

Mỗi bước bỏ giữ nguyên giá trị mục tiêu. Mỗi bước chọn thỏa:

\[
F_i(c)=F_{i-1}(c-w_i)+v_i.
\]

Thay liên tiếp theo các chuyển truy vết, `F_n(W)` bằng tổng giá trị các vật được ghi cộng với giá trị cơ sở `F_0(c_final)=0`.

Vì thế danh sách đạt đúng giá trị tối ưu của bảng. Đây là quan hệ cần kiểm tra, thay vì chỉ khẳng định “đi ngược bảng thì đúng”.

## 8. Có nhiều nghiệm tối ưu thì xử lý thế nào?

Nếu nhánh lấy và nhánh bỏ cùng đạt một giá trị, cả hai đều có thể dẫn tới nghiệm tối ưu theo mục tiêu tổng giá trị.

Mã chính chọn nhánh bỏ khi:

\[
F_i(c)=F_{i-1}(c).
\]

Điều này tạo một quy tắc rõ ràng và tránh phải ghi thêm quyết định ở những ô hòa. Nó không tự giải các mục tiêu phụ mà đề chưa yêu cầu.

### Bỏ khi hòa không bảo đảm ít vật nhất

Ba vật:

```text
Vật 1: khối lượng 1, giá trị 1
Vật 2: khối lượng 1, giá trị 1
Vật 3: khối lượng 2, giá trị 2
Sức chứa: 2
```

Cả `{1,2}` và `{3}` đều có giá trị `2`. Ở lớp vật `3`, bỏ khi hòa dẫn tới `{1,2}`, có hai vật. Nếu mục tiêu phụ là ít vật nhất, `{3}` mới phù hợp.

Muốn tối đa giá trị rồi tối thiểu số vật, trạng thái phải so sánh các cặp như:

\[
(\text{giá trị lớn hơn},\ \text{số vật nhỏ hơn}).
\]

Công thức cập nhật và truy vết đều phải dùng cùng thứ tự ưu tiên này.

### Không tự suy thứ tự từ điển từ một dấu so sánh

Nếu đề yêu cầu danh sách chỉ số nhỏ nhất theo thứ tự từ điển hoặc dãy ký tự nhỏ nhất, chọn một hướng cố định khi hòa chưa đủ chứng minh yêu cầu ấy.

Có thể phải giữ thông tin bổ sung hoặc dùng một chiến lược khôi phục dựa trên việc kiểm tra khả năng hoàn thành. Hãy tách mục tiêu tối ưu chính và quy tắc chọn một nghiệm trong các nghiệm hòa.

### Một nghiệm và mọi nghiệm có chi phí khác nhau

Lưu một cha cho mỗi trạng thái chỉ chọn một đường truy vết. Nếu cần mọi nghiệm, phải giữ hoặc xét mọi chuyển tối ưu, và số nghiệm có thể tăng theo hàm mũ.

Không coi việc bảng DP có kích thước đa thức là bảo đảm có thể in tất cả nghiệm trong thời gian đa thức theo kích thước đầu vào.

## 9. Lưu quyết định thay cho giữ mọi giá trị DP

Trong ba lô 0/1, có thể dùng mảng giá trị một chiều `dp[c]`, đồng thời lưu cờ:

\[
take[i][c]=\text{có chọn vật i trong phương án đã chọn cho trạng thái }(i,c)\text{ hay không}.
\]

Khi cập nhật mỗi vật, duyệt sức chứa giảm để nguồn `dp[c-w_i]` còn thuộc lớp trước. Chỉ đánh dấu lấy khi nhánh lấy tốt hơn nhánh bỏ.

```cpp
vector<long long> dp(capacity + 1, 0);
vector<vector<unsigned char>> take(
    n + 1, vector<unsigned char>(capacity + 1, 0));

for (int i = 1; i <= n; ++i) {
    for (int c = capacity; c >= weight[i]; --c) {
        long long candidate = dp[c - weight[i]] + value[i];
        if (candidate > dp[c]) {
            dp[c] = candidate;
            take[i][c] = 1;
        }
    }
}

vector<int> chosen;
int c = capacity;
for (int i = n; i >= 1; --i) {
    if (take[i][c]) {
        chosen.push_back(i);
        c -= weight[i];
    }
}
reverse(chosen.begin(), chosen.end());
```

Đoạn mã dùng dữ liệu vật và các header như chương trình chính. Các ô `take` đều được khởi tạo bằng `0`; không cải thiện nghĩa là giữ quyết định bỏ, kể cả khi hòa.

### Vì sao cờ này đủ?

Nếu `take[i][c]=1`, trạng thái `(i,c)` được tạo bằng cách chọn vật `i` rồi dùng nghiệm của `(i-1,c-w_i)`. Cờ ở lớp `i-1` vẫn được lưu riêng và không bị các vật sau ghi đè.

Nếu `take[i][c]=0`, trạng thái giữ nghiệm từ `(i-1,c)`. Chuyển truy vết tương ứng vẫn xác định được dù giá trị số của lớp `i-1` không còn trong mảng một chiều.

### Bộ nhớ thực sự là bao nhiêu?

Mảng giá trị giảm còn `O(W)`, nhưng bảng quyết định vẫn có `O(nW)` ô. Dùng một byte thay cho một số 64 bit có thể giảm đáng kể lượng dữ liệu lưu, nhưng cận tổng không trở thành `O(W)`.

Có thể nén cờ theo bit để giảm thêm hệ số bộ nhớ nếu cần. Dù dùng cách lưu nào, phải giữ đúng thông tin theo cả lớp `i` và sức chứa `c`.

## 10. Vì sao lưu cha trực tiếp trên dp một chiều có thể sai?

Một cách dễ mắc lỗi là mỗi khi cải thiện `dp[c]`, ghi:

```text
parentCapacity[c] = c - weight[i]
parentItem[c] = i
```

Sau cùng đi theo `parentCapacity` từ `W`. Vấn đề là ô nguồn có thể bị cập nhật ở thời điểm khác. Con trỏ chỉ ghi sức chứa, không ghi **phiên bản lớp trạng thái** mà lời giải đã dùng.

### Phản ví dụ chỉ có một vật

Có một vật `(w=2,v=2)`, sức chứa `W=4`. DP 0/1 duyệt giảm:

1. Tại `c=4`, nguồn `dp[2]` của lớp cũ bằng `0`, nên tạo `dp[4]=2`, ghi cha `4 -> 2` bằng vật `1`.
2. Sau đó tới `c=2`, cập nhật `dp[2]=2`, ghi cha `2 -> 0` cũng bằng vật `1`.

Giá trị DP cuối `dp[4]=2` hoàn toàn đúng. Nhưng truy theo các cha hiện tại:

```text
4 --vat 1--> 2 --vat 1--> 0
```

lại chọn vật `1` hai lần, tạo tổng giá trị `4`, không khớp đáp án `2` và vi phạm 0/1.

Khi tạo `dp[4]`, nguồn là trạng thái `(0,2)`. Về sau ô `dp[2]` đã đại diện trạng thái `(1,2)`. Hai trạng thái có cùng chỉ số sức chứa nhưng khác lớp.

### Những cách giữ đúng lịch sử

Có thể lựa chọn một thiết kế phù hợp:

- Giữ đầy đủ bảng giá trị hai chiều và suy chuyển lúc truy vết.
- Giữ bảng quyết định theo cả lớp và sức chứa như mục trước.
- Giữ các nút lịch sử bất biến, mỗi cập nhật trỏ tới đúng nút nguồn tồn tại khi cập nhật; cần tính lại số nút có thể sinh.
- Tính lại các phần cần thiết hoặc dùng một cách chia để khôi phục có chứng minh riêng khi bộ nhớ hạn chế.

Không sửa lỗi bằng cách chỉ lưu thêm mã vật vào cùng ô cha một chiều: phản ví dụ đã lưu mã vật nhưng vẫn sai vì nguồn bị đổi phiên bản.

Đường cha trên DP một chiều có thể đúng ở những bài khác nếu đồ thị trạng thái và cách cập nhật bảo đảm cha không thay ý nghĩa. Cần chứng minh điều kiện ấy theo bài, không suy từ việc mảng giá trị đã cho đáp án đúng.

## 11. Trạng thái không tới được phải được xử lý trước truy vết

Bài mẫu cho tổng khối lượng không vượt sức chứa, nên tập rỗng làm mọi trạng thái `F_i(c)` có một phương án hợp lệ.

Nếu đổi thành khối lượng **đúng bằng** `c`, cần trạng thái:

\[
G_0(0)=0,\qquad G_0(c)=-\infty\text{ với }c>0.
\]

Chỉ chuyển từ nguồn hữu hạn, và trước khi truy vết từ `(n,W)` phải kiểm tra trạng thái đích có tới được không.

### Ví dụ không có nghiệm

Có một vật `(w=3,v=5)`, yêu cầu đúng khối lượng `4`. Không có cách chọn phù hợp.

Nếu cứ thấy:

\[
G_i(c)=G_{i-1}(c)=-\infty
\]

rồi bỏ vật tới hết và in tập rỗng, chương trình đã in một nghiệm không đạt khối lượng `4`.

Đẳng thức giữa hai trạng thái bất khả thi không phải bằng chứng tồn tại một đường hợp lệ. Chỉ bắt đầu truy vết khi giá trị đích có ý nghĩa là một nghiệm thực sự.

### Cha mặc định không phải cha hợp lệ

Nếu mảng `parent` khởi tạo bằng `0`, số `0` có thể là một chỉ số trạng thái có thật. Đừng đi theo nó từ một trạng thái chưa được cập nhật.

Có thể dùng cờ đã tới, giá trị sentinel ngoài miền chỉ số hoặc cấu trúc chứa thông tin hợp lệ rõ ràng. Điều kiện “có cha” phải gắn với việc trạng thái đã nhận một phương án, không chỉ với việc ô nhớ đang chứa một số.

Với memoization, các ô chưa được tính cũng không được đọc như giá trị đã hoàn chỉnh. Nếu suy chuyển bằng cách so bảng, phải bảo đảm các ô được dùng đã được tính hoặc gọi hàm giải tương ứng để lấy giá trị hợp lệ.

## 12. Mở rộng: khôi phục một dãy con chung dài nhất

Cho hai chuỗi `A`, `B`. Đặt:

\[
L(i,j)=\text{độ dài dãy con chung dài nhất của }A[0..i)\text{ và }B[0..j).
\]

Cơ sở:

\[
L(0,j)=L(i,0)=0.
\]

Nếu hai ký tự cuối bằng nhau:

\[
L(i,j)=L(i-1,j-1)+1.
\]

Nếu khác nhau:

\[
L(i,j)=\max(L(i-1,j),L(i,j-1)).
\]

Sau khi có bảng, bắt đầu từ `(i,j)=(|A|,|B|)`:

- Nếu hai ký tự cuối bằng nhau, ghi ký tự đó và giảm cả `i,j`.
- Nếu khác, đi lên khi `L(i-1,j)≥L(i,j-1)`; ngược lại đi sang trái.
- Dừng khi một chỉ số bằng `0`.
- Đảo dãy ký tự đã ghi vì đang dựng từ cuối về đầu.

```cpp
string restoreLcs(const string& a,
                  const string& b,
                  const vector<vector<int>>& dp) {
    int i = static_cast<int>(a.size());
    int j = static_cast<int>(b.size());
    string result;

    while (i > 0 && j > 0) {
        if (a[i - 1] == b[j - 1]) {
            result.push_back(a[i - 1]);
            --i;
            --j;
        } else if (dp[i - 1][j] >= dp[i][j - 1]) {
            --i;
        } else {
            --j;
        }
    }

    reverse(result.begin(), result.end());
    return result;
}
```

Đoạn mã cần `<string>`, `<vector>`, `<algorithm>` cùng cách dùng tên phù hợp. Nó giả định bảng đã được tính đúng theo công thức trên và có kích thước `(|A|+1)·(|B|+1)`.

Với `A="ab"`, `B="ba"`, độ dài tối ưu là `1`. Theo quy tắc hòa đi lên, hàm có thể khôi phục `"a"`; một lời giải khác `"b"` cũng đúng nếu đề chỉ cần một dãy con chung dài nhất.

Phải kiểm tra dãy khôi phục là dãy con của **cả hai chuỗi**, không chỉ kiểm tra độ dài bằng `dp[n][m]`.

Phần đi ngược tốn `O(|A|+|B|)` vì mỗi bước giảm ít nhất một chỉ số. Bảng vẫn tốn `O(|A||B|)` bộ nhớ. Nếu chỉ giữ hai hàng độ dài, các hàng cũ cần để đi ngược không còn tự có sẵn; cần thêm thiết kế lưu quyết định hoặc khôi phục khác.

## 13. Tránh các lỗi khiến truy vết không dừng hoặc sai thứ tự

### Cập nhật cha về chính trạng thái hiện tại

Nếu `parent[s]=s`, vòng lặp truy vết có thể không dừng. Với DP theo lớp, nên thấy rõ mỗi cha có lớp nhỏ hơn. Với một đồ thị trạng thái khác, cần một thứ tự kết thúc tương ứng.

### Chỉ giảm một chiều dù chuyển đã đổi nhiều chiều

Chọn vật `i` trong 0/1 phải giảm cả `i` và sức chứa. Khớp một cặp ký tự trong LCS phải giảm cả hai chỉ số chuỗi.

### Dừng khi giá trị DP bằng 0 mà chưa kiểm tra ý nghĩa

Trong bài mẫu chỉ cần một nghiệm bất kỳ, có thể chọn rỗng khi phần giá trị còn lại bằng `0`. Nhưng những bài cần đúng khối lượng, đúng số phần tử hoặc có giá trị âm không cho phép mặc nhiên dừng chỉ vì số mục tiêu bằng `0`.

Dừng theo trạng thái cơ sở và hợp đồng đã chứng minh, không theo một giá trị tình cờ.

### Quên đảo kết quả được ghi từ cuối về đầu

Danh sách vật trong cách đi ngược theo lớp được ghi giảm dần theo chỉ số. LCS được ghi từ ký tự cuối về đầu. Cần đảo nếu đầu ra yêu cầu thứ tự xuôi.

Tuy nhiên, không phải mọi cách dựng đều cần đảo. Nếu thuật toán thật sự ghi nghiệm từ đầu tới cuối, đảo thêm sẽ làm sai thứ tự. Hãy xác định ý nghĩa của một phần tử ngay khi thêm vào danh sách.

### Đổi giá trị DP lúc truy vết

Việc sửa một ô để đánh dấu đã dùng có thể phá các so sánh tiếp theo hoặc ảnh hưởng truy vấn sau. Với hai cách trong bài, chỉ cần các biến trạng thái và danh sách nghiệm; không cần làm hỏng bảng giá trị.

### Ghép nghiệm từ những ô tối ưu không cùng một đường

Không chọn độc lập mọi vật có vẻ từng cải thiện một ô nào đó. Các cải thiện có thể thuộc những sức chứa hoặc nhánh loại trừ nhau. Nghiệm phải đi theo một chuỗi trạng thái nhất quán từ đích về cơ sở.

## 14. Kiểm tra một nghiệm khôi phục như thế nào?

Với bài ba lô, giữ dữ liệu gốc và kiểm tra theo ba lớp.

### Lớp 1: hình thức và miền chỉ số

- Số lượng khai báo bằng số chỉ số thật sự in.
- Mỗi chỉ số nằm trong `1..n`.
- Không chỉ số nào xuất hiện hai lần.
- Thứ tự tăng dần nếu đề yêu cầu như bài mẫu.

Không dùng giá trị khối lượng hay giá trị vật thay cho mã vật. Các bản ghi trùng thuộc tính vẫn có mã riêng.

### Lớp 2: tính khả thi

Tính lại:

\[
usedWeight=\sum_{i\text{ được chọn}}w_i.
\]

Kiểm tra `usedWeight≤W`. Nếu là biến thể đúng khối lượng thì kiểm tra `usedWeight=W`.

### Lớp 3: đạt mục tiêu

Tính:

\[
actualValue=\sum_{i\text{ được chọn}}v_i.
\]

Kiểm tra `actualValue` bằng giá trị tối ưu đã in và bằng giá trị DP mục tiêu.

Nếu có mục tiêu phụ, còn phải kiểm tra mục tiêu đó hoặc so với bộ đối chiếu phù hợp. Một nghiệm đạt tổng giá trị lớn nhất chưa tự chứng minh nó có ít vật nhất trong số các nghiệm tối ưu.

### Đối chiếu tính tối ưu trên dữ liệu nhỏ

Với `n` nhỏ, có thể liệt kê mọi tập con vị trí, lọc các tập vừa sức chứa và lấy tổng giá trị lớn nhất. So sánh giá trị DP với kết quả đó, đồng thời kiểm tra danh sách khôi phục theo ba lớp trên.

Chỉ so hai giá trị tối ưu sẽ bỏ sót lỗi cha một chiều. Chỉ kiểm tra danh sách hợp lệ sẽ bỏ sót việc nó không đạt cực đại. Cần cả hai loại kiểm tra.

Nếu đề cho một nghiệm bất kỳ, không bắt buộc danh sách phải giống hệt danh sách của bộ đối chiếu. So khả thi và giá trị mục tiêu; hai danh sách tối ưu khác nhau vẫn có thể đều đúng.

## 15. Ca kiểm tra có chủ đích

Mỗi hàng là một trường hợp độc lập của bài ba lô mẫu. Một vật ghi `(khối lượng, giá trị)`; các chỉ số bắt đầu từ `1` theo thứ tự liệt kê.

| Các vật | W | Giá trị tối ưu | Một danh sách hợp lệ | Điều cần kiểm tra |
|---|---:|---:|---|---|
| Không có vật | 5 | 0 | Rỗng | Cơ sở `n=0` |
| `(1,5)` | 0 | 0 | Rỗng | Sức chứa bằng 0 |
| `(6,9)` | 5 | 0 | Rỗng | Không vật nào vừa |
| `(2,2)` | 4 | 2 | `1` | Phản ví dụ cha một chiều bị đổi lịch sử |
| `(2,3)`, `(3,4)`, `(4,5)`, `(1,1)` | 5 | 7 | `1,2` | Ví dụ đầy đủ |
| `(2,3)`, `(2,3)` | 2 | 3 | `1` hoặc `2` | Nhiều nghiệm và vật trùng thuộc tính |
| `(1,1)`, `(1,1)`, `(2,2)` | 2 | 2 | `1,2` hoặc `3` | Giá trị hòa, số vật khác nhau |
| `(3,7)` | 5 | 7 | `1` | Sức chứa còn dư sau truy vết |
| `(1,0)`, `(2,0)` | 3 | 0 | Rỗng | Giá trị 0 và quy tắc bỏ khi hòa |
| `(2,10)`, `(2,10)` | 4 | 20 | `1,2` | Hai vật cùng thuộc tính đều được chọn |
| `(1,1000000000)`, `(1,1000000000)`, `(1,1000000000)` | 3 | 3000000000 | `1,2,3` | Giá trị tổng vượt 32 bit |

Với mã chính, các ca hòa được xử lý bằng bỏ vật đang xét khi vẫn giữ được giá trị. Do đó ở ca hai vật giống nhau với sức chứa `2`, nó chọn chỉ số `1`; ở ca hai vật nhỏ so với một vật lớn cùng giá trị, nó chọn `1,2`.

Đó là hành vi cụ thể của mã, không làm các danh sách tối ưu khác trong bảng thành sai theo đề.

### Ca kiểm tra cho truy vết chuỗi

- Một chuỗi rỗng: LCS rỗng.
- Hai chuỗi không có ký tự chung: LCS rỗng.
- Hai chuỗi bằng nhau: khôi phục toàn bộ chuỗi.
- `"ab"` và `"ba"`: có nhiều đáp án độ dài `1`.
- Chuỗi có nhiều ký tự lặp: kiểm tra thứ tự chỉ số, không chỉ tần suất ký tự.

Với LCS, duyệt hai con trỏ để xác nhận chuỗi kết quả xuất hiện như một dãy con trong từng chuỗi đầu vào. Không được sắp xếp ký tự của nghiệm trước khi kiểm tra vì việc đó phá ý nghĩa thứ tự.

Các ca và phương pháp trong bài được trình bày để tự đối chiếu bằng lập luận hoặc tự chạy khi luyện tập. Bài không khẳng định đã chạy chương trình, benchmark hay nhận một kết quả AC từ hệ thống chấm.

## 16. Quy trình thiết kế truy vết khi giải đề

1. Viết rõ mỗi trạng thái có nghĩa gì, gồm tất cả các chiều.
2. Xác định chuyển nào tạo một phần tử hoặc thao tác của nghiệm.
3. Chọn giữ bảng giá trị hay lưu quyết định đủ phân biệt các lớp lịch sử.
4. Quy định cách xử lý khi nhiều chuyển cùng đạt giá trị tối ưu.
5. Kiểm tra trạng thái đích có nghiệm trước khi đi ngược nếu có trạng thái bất khả thi.
6. Mô tả đại lượng thay đổi đảm bảo truy vết kết thúc.
7. Xác định thứ tự ghi nghiệm và có cần đảo không.
8. Tính bộ nhớ của cả giá trị DP lẫn thông tin truy vết.
9. Kiểm tra nghiệm bằng dữ liệu gốc, không chỉ tin vào đường cha.

Nếu nhận WA trong một bài cần in nghiệm, tách việc gỡ lỗi thành hai câu hỏi: giá trị tối ưu có đúng không, và nghiệm đã in có thực hiện được giá trị đó không?

Nếu giá trị đúng nhưng nghiệm sai, những nơi đáng kiểm tra gồm mã gốc của phần tử, quy tắc hòa, việc cập nhật đủ chiều và lịch sử của ô nguồn. Nếu cả hai cùng sai, cần kiểm tra lại trạng thái và công thức chuyển trước khi sửa cách in.

## 17. Câu hỏi tự kiểm tra

### Câu 1: Vì sao F_i(c) bằng F_{i-1}(c) cho phép bỏ vật i?

**Gợi ý giải:** Chỉ dùng các vật trước đã đạt đúng giá trị tối ưu hiện tại. Vì đề chấp nhận một nghiệm bất kỳ, ta có thể đi theo phương án đó mà không mất giá trị mục tiêu.

### Câu 2: Có phải sức chứa còn lại phải về 0 sau truy vết không?

**Gợi ý giải:** Không trong bài không vượt sức chứa. Nó chỉ cần không âm; phần còn lại là chỗ trống. Bài phải đúng khối lượng mới có điều kiện kết thúc về lượng dùng khác.

### Câu 3: Vì sao DP một chiều đúng chưa bảo đảm cha một chiều đúng?

**Gợi ý giải:** Giá trị nguồn được dùng tại thời điểm cập nhật có thể thuộc một lớp cũ. Sau đó cùng ô nguồn được ghi lớp mới. Con trỏ chỉ theo sức chứa không giữ phiên bản lịch sử, có thể truy ra một đường chưa từng tạo ra giá trị đích.

### Câu 4: Lưu take[i][c] cùng dp một chiều có làm tổng bộ nhớ còn O(W) không?

**Gợi ý giải:** Không. Bảng cờ vẫn có số ô theo `nW`, dù mỗi ô nhỏ hơn một giá trị DP. Cần tính mọi dữ liệu còn giữ để khôi phục.

### Câu 5: Vì sao không truy vết từ một ô có giá trị âm vô cực?

**Gợi ý giải:** Ô đó không đại diện một nghiệm hợp lệ. Đẳng thức với một ô bất khả thi khác không tạo ra chuyển hợp lệ. Trước hết phải báo không có nghiệm theo đề.

### Câu 6: Bỏ khi hòa có luôn tối thiểu số vật không?

**Gợi ý giải:** Không. Hai vật `(1,1)` và một vật `(2,2)`, sức chứa `2`, cho hai nghiệm cùng giá trị nhưng số vật khác nhau. Quy tắc bỏ vật cuối có thể chọn hai vật đầu. Muốn ưu tiên ít vật phải đưa mục tiêu đó vào so sánh trạng thái.

### Câu 7: Nếu bộ đối chiếu chọn danh sách khác chương trình, có chắc chương trình sai không?

**Gợi ý giải:** Không nếu đề chấp nhận mọi nghiệm tối ưu. Cần kiểm tra miền chỉ số, không lặp, ràng buộc sức chứa và tổng giá trị. Chỉ so danh sách tuyệt đối khi đề thật sự quy định một nghiệm hoặc thứ tự ưu tiên duy nhất.

### Câu 8: Vì sao LCS khôi phục được độ dài đúng vẫn cần kiểm tra hai chuỗi gốc?

**Gợi ý giải:** Một dãy có độ dài tối ưu chưa chắc là dãy con chung. Cần xác nhận các ký tự xuất hiện theo thứ tự trong cả hai chuỗi. Đây là phần kiểm tra tính khả thi của nghiệm, độc lập với độ dài mục tiêu.