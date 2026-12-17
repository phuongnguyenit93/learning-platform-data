# Lựa chọn mô hình DP từ ràng buộc thay vì chỉ nhận diện tên dạng bài

Nhận ra một đề giống ba lô, đường đi, chia đoạn hay tập con là bước gợi ý ban đầu. Nó chưa xác định trạng thái nào nên lưu, trục nào đủ nhỏ để làm chỉ số hoặc cách chuyển nào đáp ứng giới hạn.

Cùng một bài ba lô 0/1 có thể phù hợp với DP theo sức chứa, DP theo tổng giá trị hoặc một cách chia đôi không dùng bảng DP theo hai đại lượng đó. Khác biệt nằm ở **ràng buộc cụ thể và thông tin cần giữ để quyết định phần còn lại**.

Một mô hình tốt phải đồng thời thỏa ba điều:

- Trạng thái giữ đủ thông tin để công thức chuyển đúng.
- Những phương án bị gộp hoặc loại thật sự không cần phân biệt về sau.
- Số trạng thái, số chuyển và bộ nhớ nằm trong mức có thể xử lý của đề.

Bài học dùng ba bộ ràng buộc của cùng bài ba lô để phân tích việc đổi trục trạng thái, triển khai đầy đủ DP theo giá trị và xây dựng quy trình lựa chọn mô hình cho những bài mới.

## 1. Tách mô hình bài toán khỏi mô hình thuật toán

### Mô hình bài toán nói điều gì được phép làm

Ví dụ ba lô 0/1:

- Có `n` vật, mỗi vật có khối lượng và giá trị.
- Mỗi vật được lấy tối đa một lần.
- Tổng khối lượng không vượt `W`.
- Tối đa tổng giá trị.

Đây là các ràng buộc về phương án hợp lệ và mục tiêu. Chúng không bắt buộc thuật toán phải có một mảng chỉ số theo sức chứa.

### Mô hình thuật toán nói giữ lại thông tin gì

Các lựa chọn có thể là:

- Với mỗi sức chứa, giữ giá trị tốt nhất.
- Với mỗi tổng giá trị, giữ khối lượng nhỏ nhất.
- Với mỗi nửa tập vật, liệt kê các cặp khối lượng–giá trị rồi ghép hai phía.

Chúng giải cùng một bài toán nhưng khai thác các đại lượng nhỏ khác nhau.

Thói quen “thấy ba lô thì tạo `dp[W+1]`” bỏ qua việc `W` có thể là `10^12`. Tương tự, “thấy `n` nhỏ thì dùng mặt nạ” vẫn phải kiểm tra `2^n` và số thông tin lưu trên mỗi mặt nạ.

## 2. Đọc ràng buộc thành một danh sách tài nguyên

Trước khi chọn trạng thái, ghi các đại lượng có thể quyết định kích thước xử lý:

| Nhóm thông tin | Ví dụ câu hỏi cần trả lời |
|---|---|
| Số đối tượng | Có bao nhiêu phần tử, đỉnh, cạnh, truy vấn? |
| Miền số nguyên | Sức chứa, tổng giá trị, tổng độ dài có thể lớn tới đâu? |
| Cấu trúc thứ tự | Thứ tự vị trí có bắt buộc giữ không? Có DAG hoặc cây không? |
| Kiểu lựa chọn | Mỗi vật dùng một lần, nhiều lần hay có giới hạn? |
| Điều kiện đích | Không vượt ngân sách hay phải dùng đúng ngân sách? |
| Loại đáp án | Tồn tại, đếm cách, cực trị hay cần cả nghiệm làm chứng? |
| Nhiều test | Có chặn tổng kích thước giữa các test không? |

Không chỉ ghi `n`. Trong nhiều bài, số chữ số của một cận, số màu, số phần tử nhỏ ở một phía hoặc tổng giá trị mới là đại lượng nên làm trục trạng thái.

Cũng cần phân biệt giới hạn của từng phần tử với giới hạn của tổng. Nếu `n≤100` và mỗi giá trị `v_i≤1000`, tổng giá trị không vượt `100000`; đó là thông tin có thể thay đổi hoàn toàn hướng DP.

## 3. Trạng thái phải giữ đủ thông tin về tương lai

Một trạng thái đại diện nhiều cách chọn ở quá khứ. Ta chỉ được gộp chúng khi thông tin còn lại đủ để quyết định mọi phép chuyển tương lai.

Có hai lập luận thường dùng.

### Tương đương về phần còn lại

Hai lịch sử để lại cùng tập hành động hợp lệ và cùng quy tắc tính đóng góp tiếp theo. Khi đó có thể dùng chung một trạng thái, rồi kết hợp kết quả theo mục tiêu của bài.

Ví dụ, trong digit DP, hai tiền tố có cùng vị trí, phần dư và các thông tin cần thiết về giới hạn hoặc chữ số trước có thể có cùng bài toán đếm phần đuôi.

### Một phương án trội hơn phương án khác

Hai lịch sử chưa hoàn toàn tương đương, nhưng một phương án không kém về mục tiêu và không dùng nhiều tài nguyên hơn. Phương án kia có thể bị loại mà không mất đáp án tối ưu.

Ví dụ, cùng đạt giá trị `v` bằng cùng tập vật đã xét, một cách có khối lượng `7` trội hơn cách có khối lượng `9` trong bài tổng khối lượng không vượt sức chứa. Mọi lựa chọn tương lai vừa sau khối lượng `9` cũng vừa sau khối lượng `7`.

Lập luận trội này sẽ cho phép ta chỉ lưu **khối lượng nhỏ nhất cho mỗi tổng giá trị**.

### Thiếu thông tin thì bảng nhỏ vẫn sai

Nếu bài yêu cầu chọn một đường qua các đỉnh, biết tập đỉnh đã đi qua thường chưa đủ; đỉnh cuối quyết định cạnh nào có thể đi tiếp.

Nếu bài yêu cầu dùng đúng `K` vật, chỉ giữ tổng giá trị hoặc khối lượng mà bỏ số lượng đã dùng có thể gộp những lịch sử có khả năng hoàn thành khác nhau.

Mục tiêu không phải làm trạng thái nhỏ bằng mọi cách. Phải chứng minh thông tin bị bỏ không còn cần thiết.

## 4. Ước lượng cả trạng thái, chuyển và byte lưu trữ

Một cận thời gian thường có dạng:

\[
T\approx\sum_{s\text{ được xử lý}}\text{chi phí xét các chuyển từ hoặc tới }s.
\]

Nếu mỗi trạng thái có cùng cận `C`, có thể dùng:

\[
T=O(\text{số trạng thái}\cdot C).
\]

Không dừng ở việc đếm ô bảng. `O(n²)` trạng thái nhưng mỗi ô thử `n` điểm chia là thời gian `O(n³)`.

Bộ nhớ cần tính theo những dữ liệu còn tồn tại đồng thời:

\[
\text{số ô}\times\text{byte mỗi ô},
\]

cộng các mảng đầu vào, cấu trúc hỗ trợ, thông tin truy vết và ngăn xếp nếu có.

Một số ví dụ định lượng:

| Thiết kế | Số lượng cần chú ý |
|---|---|
| `dp[W+1]` kiểu 64 bit, `W=100000` | `100001·8=800008` byte dữ liệu |
| Cùng mảng với `W=10^12` | Khoảng `8·10^12` byte, tức khoảng 8 TB theo đơn vị thập phân |
| `dp[mask][last]`, `n=20`, ô 64 bit | `20·2^20·8=167772160` byte, bằng 160 MiB |
| Bảng đoạn `400·400`, ô 64 bit | `1280000` byte dữ liệu |

Cùng số ô nhưng lưu thêm cha hoặc số cách có thể nhân bộ nhớ lên. Dùng `vector<vector<...>>` còn có phần quản lý từng vector; công thức dữ liệu số là điểm bắt đầu để ước lượng, không phải tổng byte chính xác của toàn tiến trình.

Không có một ngưỡng số thao tác cố định đúng cho mọi máy chấm. Những phép tính này dùng để loại các hướng rõ ràng quá lớn và so sánh các ứng viên; thời gian thực còn phụ thuộc thao tác, cách truy cập dữ liệu và môi trường.

## 5. Cùng bài ba lô, ba bộ ràng buộc

Xét bài ba lô 0/1 có khối lượng và giá trị nguyên không âm, khối lượng dương. Được chọn tập rỗng, không cần lấp đầy đúng `W`.

### Bộ A: sức chứa nhỏ

Giả sử:

```text
n <= 100
W <= 100000
Giá trị vật có thể lớn
```

DP theo sức chứa có `W+1` ô khi nén lớp. Mỗi vật cập nhật nhiều nhất `W` ô, khoảng `10^7` lượt theo cận `nW`.

Đặt `dp[c]` là giá trị tốt nhất với khối lượng không vượt `c`, khởi tạo bằng `0`, cập nhật sức chứa giảm để mỗi vật chỉ được dùng một lần.

Giá trị vật lớn không làm chỉ số bảng lớn vì nó được lưu trong nội dung ô, miễn kiểu số đủ chứa tổng.

### Bộ B: sức chứa lớn nhưng tổng giá trị nhỏ

Giả sử:

```text
n <= 100
W <= 10^12
0 <= v[i] <= 1000
```

Không thể tạo mảng theo `W`. Nhưng:

\[
V=\sum_i v_i\le100000.
\]

Có thể đổi vai trò: với mỗi tổng giá trị, giữ khối lượng nhỏ nhất. Số ô chuyển sang phụ thuộc `V`, không phải `W`.

Phần triển khai chính của bài sẽ giải bộ ràng buộc này.

### Bộ C: cả hai miền số đều lớn nhưng ít vật

Giả sử:

```text
n <= 40
Khối lượng, giá trị và W có thể lớn
Không có cận nhỏ cho tổng giá trị
```

Cả hai bảng theo sức chứa và theo giá trị đều có thể quá lớn. Nhưng chia các vật thành hai nửa, mỗi nửa khoảng `20` vật, chỉ có:

\[
2^{20}=1048576
\]

tập con mỗi phía.

Có thể liệt kê cặp khối lượng–giá trị của mỗi nửa, sắp xếp và loại thông tin bị trội, rồi ghép hai phía. Đây là hướng chia đôi tập, thường gọi là meet-in-the-middle.

Không cần ép một bảng DP theo một đại lượng quá lớn chỉ vì bài mang tên ba lô.

### Điều thay đổi giữa ba bộ

| Đại lượng nhỏ | Hướng có thể thử | Chi phí điển hình |
|---|---|---|
| W | DP theo sức chứa | `O(nW)` thời gian, `O(W)` bộ nhớ |
| Tổng giá trị V | DP theo giá trị | `O(nV)` thời gian, `O(V)` bộ nhớ |
| Số vật n | Chia đôi tập | Theo khoảng `2^{n/2}` phần tử và chi phí sắp xếp |

Bảng là kết quả của việc đối chiếu miền trạng thái với giới hạn, không phải ba lời giải có thể chọn tùy sở thích trên mọi dữ liệu.

## 6. Đổi trục: khối lượng nhỏ nhất để đạt một giá trị

Với bộ B, đặt:

\[
M_i(v)=\text{khối lượng nhỏ nhất để đạt tổng giá trị đúng bằng }v
\]

khi chỉ dùng các vật `1..i`, mỗi vật tối đa một lần.

Nếu không có cách đạt `v`, giá trị là `∞`.

### Cơ sở

\[
M_0(0)=0,
\qquad M_0(v)=\infty\text{ khi }v>0.
\]

Không có vật thì chỉ tạo được tổng giá trị `0` bằng tập rỗng.

### Công thức chuyển

Với vật `i` có khối lượng `w_i`, giá trị `v_i`:

- Không chọn: `M_{i-1}(v)`.
- Chọn, nếu `v≥v_i` và nguồn tới được: `M_{i-1}(v-v_i)+w_i`.

Vì vậy:

\[
M_i(v)=\min\left(M_{i-1}(v),M_{i-1}(v-v_i)+w_i\right)
\]

với nhánh chọn chỉ được xét khi hợp lệ.

Sau khi xử lý mọi vật, đáp án là:

\[
\max\{v\mid M_n(v)\le W\}.
\]

Trong trạng thái này, `v` là **giá trị đúng**, còn `W` chỉ xuất hiện khi kiểm tra khối lượng có vừa ba lô hay không. Không còn một vòng lặp chạy tới `W`.

## 7. Vì sao chỉ giữ khối lượng nhỏ nhất là đủ?

Giả sử hai phương án dùng các vật `1..i` cùng đạt giá trị `v`, có khối lượng `p≤q`.

Mọi tập vật tương lai đều chỉ dùng các chỉ số lớn hơn `i`. Nếu một tập tương lai có khối lượng `z` còn vừa sau phương án nặng:

\[
q+z\le W,
\]

thì:

\[
p+z\le q+z\le W.
\]

Hai phương án quá khứ có cùng giá trị, phần tương lai được chọn giống nhau, nên tổng giá trị cuối cũng giống nhau. Phương án nhẹ không mất một cách hoàn thành nào mà phương án nặng cho phép.

Vì vậy có thể bỏ mọi phương án nặng hơn tại cùng giá trị và cùng lớp vật đã xét. Đây là chứng minh gộp trạng thái của mô hình mới.

### Giả thiết không vượt sức chứa có vai trò thực sự

Nếu đề yêu cầu tổng khối lượng **đúng bằng `W`**, phương án nhẹ hơn không nhất thiết trội.

Có hai vật:

```text
Khối lượng 3, giá trị 4
Khối lượng 5, giá trị 4
```

Với yêu cầu đúng khối lượng `5`, chọn vật thứ hai đạt giá trị `4`. Nhưng khối lượng nhỏ nhất để đạt giá trị `4` là `3`.

Chỉ kiểm tra `M(v)==W` sẽ bỏ mất phương án khối lượng `5`, vì bảng đã chủ động loại nó. Muốn giải yêu cầu đúng khối lượng, phải chọn mô hình giữ đủ thông tin cho yêu cầu mới, không chỉ đổi dấu so sánh ở dòng lấy đáp án.

Đây là ví dụ vì sao điều kiện đích phải được đọc trước khi thiết kế trạng thái và phép loại trội.

## 8. Nén lớp và chọn hướng duyệt

Mỗi chuyển của vật `i` phải đọc lớp `i-1`. Dùng mảng một chiều `minWeight[v]`, ta duyệt tổng giá trị giảm dần:

```cpp
for (int score = totalValue; score >= itemValue; --score) {
    if (minWeight[score - itemValue] != INF) {
        minWeight[score] = min(minWeight[score],
                              minWeight[score - itemValue] + itemWeight);
    }
}
```

Với giá trị vật dương, chỉ số nguồn nhỏ hơn đích và chưa bị cập nhật trong lượt hiện tại, nên vật không được lấy lại.

Nếu duyệt tăng, một trạng thái vừa dùng vật hiện tại có thể tiếp tục làm nguồn để dùng lại nó, biến bài 0/1 thành không giới hạn.

### Vật có giá trị 0

Bài cho `v_i=0` và `w_i>0`. Lúc đó nguồn và đích cùng một chỉ số, nhưng ứng viên là khối lượng hiện tại cộng một số dương, không thể cải thiện phép lấy nhỏ nhất.

Do đó mã vẫn giữ kết quả đúng. Có thể bỏ qua các vật giá trị `0` trong bài cực đại này, vì chúng chỉ tăng khối lượng mà không tăng giá trị.

Vòng lặp dùng biến chỉ số có dấu để sau `score=0` có thể kết thúc. Nếu thay bằng kiểu không dấu và giữ điều kiện `score>=0`, vòng lặp sẽ không có cùng hành vi kết thúc.

## 9. Bài toán mẫu hoàn chỉnh cho bộ B

Cho `n` vật, mỗi vật được lấy tối đa một lần. Tìm tổng giá trị lớn nhất khi tổng khối lượng không vượt `W`.

Giới hạn:

- `0 ≤ n ≤ 100`.
- `0 ≤ W ≤ 10^12`.
- `1 ≤ w_i ≤ 10^12`.
- `0 ≤ v_i ≤ 1000`.
- Được chọn tập rỗng.
- Không cần in danh sách vật.

### Đầu vào và đầu ra

Dòng đầu chứa `n W`. Mỗi dòng trong `n` dòng tiếp theo chứa `w_i v_i`. In tổng giá trị lớn nhất.

```text
Input
4 1000000000000
600000000000 7
400000000000 6
500000000000 5
100000000000 2

Output
13
```

Hai cách cùng đạt giá trị `13`:

- Chọn vật `1,2`, tổng khối lượng `10^12`.
- Chọn vật `2,3,4`, tổng khối lượng `10^12`.

Ví dụ chỉ có tổng giá trị bằng `20`, dù sức chứa lên tới `10^12`. Miền giá trị là trục nhỏ phù hợp để làm bảng.

## 10. Cài đặt C++17 theo tổng giá trị

```cpp
#include <algorithm>
#include <iostream>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    long long capacity;
    cin >> n >> capacity;

    vector<long long> weight(n);
    vector<int> value(n);
    int totalValue = 0;

    for (int i = 0; i < n; ++i) {
        cin >> weight[i] >> value[i];
        totalValue += value[i];
    }

    const long long INF = 4000000000000000000LL;
    vector<long long> minWeight(totalValue + 1, INF);
    minWeight[0] = 0;

    for (int i = 0; i < n; ++i) {
        for (int score = totalValue; score >= value[i]; --score) {
            if (minWeight[score - value[i]] == INF) {
                continue;
            }

            long long candidate = minWeight[score - value[i]] + weight[i];
            minWeight[score] = min(minWeight[score], candidate);
        }
    }

    int answer = 0;
    for (int score = totalValue; score >= 0; --score) {
        if (minWeight[score] <= capacity) {
            answer = score;
            break;
        }
    }

    cout << answer << '\n';
    return 0;
}
```

### Các miền số được đánh giá riêng

Tổng giá trị không vượt `100000`, nên chỉ số `score` và đáp án dùng `int` là đủ theo đề.

Tổng khối lượng của mọi vật không vượt:

\[
100\cdot10^{12}=10^{14}.
\]

Khối lượng ứng viên cần `long long`. `INF=4·10^18` nằm ngoài miền hợp lệ; kiểm tra nguồn trước khi cộng để không coi một trạng thái chưa tạo được là phương án thật.

Không lưu bảng khối lượng bằng `int` chỉ vì chỉ số giá trị nhỏ. Miền chỉ số và miền nội dung ô là hai yêu cầu khác nhau.

### Thời gian và bộ nhớ

Gọi `V=Σv_i`:

- Khởi tạo bảng: `O(V+1)`.
- Cập nhật: `O(n(V+1))` theo cận đơn giản.
- Tìm đáp án: `O(V+1)`.
- Bộ nhớ: `O(n+V+1)` cho dữ liệu và bảng.

Ở giới hạn lớn nhất, phần cập nhật có cận khoảng `10^7` lượt sức chứa giá trị. Bảng chính có `100001` số 64 bit, tức `800008` byte dữ liệu.

Đây là ước lượng số lần duyệt và dữ liệu lưu của mô hình, không phải một benchmark hoặc cam kết thời gian trên máy chấm cụ thể.

### Trường hợp n = 0

Có `V=0`, bảng chỉ gồm `minWeight[0]=0`. Không có lượt vật nào, đáp án là `0`, phù hợp tập rỗng.

Nếu `W=0`, không vật nào có khối lượng dương vừa ba lô; đáp án cũng bằng `0`.

## 11. Chứng minh toàn bộ mô hình theo giá trị

Quy nạp theo số vật đã xét.

Ở lớp `0`, chỉ tập rỗng tạo được giá trị `0`, có khối lượng `0`. Các giá trị dương chưa tạo được, nên cơ sở đúng.

Giả sử các khối lượng nhỏ nhất của lớp trước đã đúng. Một tập con từ các vật `1..i` tạo giá trị `v` thuộc đúng một trong hai nhóm:

- Không dùng vật `i`: có khối lượng ít nhất `M_{i-1}(v)`.
- Dùng vật `i`: bỏ nó ra còn một tập thuộc lớp trước tạo `v-v_i`, nên khối lượng ít nhất `M_{i-1}(v-v_i)+w_i`.

Ngược lại, mỗi nguồn hợp lệ của hai nhóm tạo được một tập con đúng với chi phí khối lượng ứng viên. Lấy nhỏ nhất cho đúng `M_i(v)`.

Hướng duyệt giảm cài đúng sự phụ thuộc lớp trước, với trường hợp giá trị `0` không làm cải thiện như đã phân tích.

Cuối cùng, tồn tại tập con có giá trị `v` và vừa ba lô khi và chỉ khi khối lượng nhỏ nhất để tạo giá trị đó không vượt `W`. Chọn `v` lớn nhất thỏa điều kiện cho đúng mục tiêu ban đầu.

Chứng minh này gồm cả hai việc: bảng giữ đúng thông tin gì và tại sao thông tin đó đủ để trả lời bài toán. Tên “ba lô theo giá trị” không thay thế hai phần ấy.

## 12. Nếu tổng giá trị cũng lớn: chia đôi tập khai thác n nhỏ

Trong bộ C, không có một trục số nguyên nhỏ để cấp bảng. Khi `n≤40`, có thể khai thác số vật bằng cách chia hai nửa.

Một khung giải:

1. Liệt kê mọi tập con của nửa trái, lưu `(khối lượng, giá trị)`.
2. Làm tương tự với nửa phải.
3. Bỏ các tập con tự nó đã vượt `W` theo mô hình khối lượng dương.
4. Sắp các cặp nửa phải theo khối lượng tăng.
5. Xây giá trị lớn nhất trên tiền tố danh sách phải.
6. Với mỗi cặp trái, tìm nhị phân cặp phải có khối lượng không vượt phần sức chứa còn lại và lấy giá trị tốt nhất của tiền tố đó.

Có thể bỏ các cặp bị trội hoặc giữ mảng cực đại tiền tố; cả hai đều dựa trên việc với cùng giới hạn khối lượng, chỉ cần giá trị tốt nhất.

Hai nửa độc lập về vị trí vật, nên ghép một tập con trái và một tập con phải không dùng trùng vật. Mọi tập con toàn bộ có đúng một cách tách thành hai phần, nên không bỏ sót phương án.

Với mỗi nửa có `h` vật, số bản ghi là `2^h`; việc sinh có thể tổ chức theo một lượt cho mỗi tập con sau khi đã có quan hệ từ tập nhỏ hơn. Sắp xếp và tìm nhị phân tạo thêm hệ số logarit.

Một cận thông dụng của cách trên là:

\[
O\left(2^{n/2}\log(2^{n/2})\right)
\]

về thời gian khi hai nửa cân bằng, và bộ nhớ theo `O(2^{n/2})` bản ghi. Các cách liệt kê đơn giản hơn có thể thêm một hệ số do quét lại vật, nên phải phân tích đúng mã thật sự viết.

Nếu `n=100`, một nửa có khoảng `50` vật với `2^50` tập con; hướng này không còn khả thi chỉ vì số mũ đã giảm một nửa.

Bài học không chọn chia đôi để thay mọi DP. Nó minh họa rằng ràng buộc có thể gợi một thuật toán khác khi các miền bảng đều quá lớn.

## 13. Ràng buộc giúp chọn mô hình nhưng không chứng minh tham lam

Giả sử cả `W`, tổng giá trị và `n` đều vượt mức phù hợp của ba hướng vừa xét. Không được từ đó suy ra “vậy chắc chọn theo tỉ lệ giá trị/khối lượng là đúng”.

Với sức chứa `50`, ba vật `(khối lượng, giá trị)` là:

\[
(10,60),\ (20,100),\ (30,120).
\]

Chọn theo tỉ lệ giảm dần lấy hai vật đầu, giá trị `160`. Hai vật sau vừa sức chứa và cho `220`.

Giới hạn có thể cho biết một ứng viên quá chậm, nhưng không làm một quyết định chưa được chứng minh trở nên đúng. Nếu một hướng bị loại, hãy tìm cấu trúc bổ sung của đề: tính chia nhỏ, thứ tự, miền giá trị đặc biệt, số loại nhỏ, điều kiện trội hoặc một cách biến đổi khác.

Cũng không kết luận bài vô nghiệm về mặt thuật toán chỉ vì ba mẫu quen thuộc không phù hợp. Cần tiếp tục đọc các giả thiết mà mô hình hiện tại chưa khai thác.

## 14. Áp dụng cùng cách đọc ràng buộc cho các dạng DP khác

### DP trên đoạn

Có `O(n²)` đoạn, nhưng nếu mỗi đoạn thử mọi điểm chia thì thời gian là `O(n³)`.

Với `n=400`, cách thử điểm chia có thể có khoảng hơn mười triệu ứng viên theo công thức cụ thể của bài ghép đoạn. Với `n=200000`, chỉ bảng mọi đoạn đã quá lớn.

Cần hỏi bài có thật sự cần xét mọi điểm chia không, hay có công thức chỉ dùng vài trạng thái hai đầu, hoặc có tính chất cho phép tối ưu hơn. Tên “DP đoạn” chưa quyết định số chuyển trên một ô.

### DP tập con

`n=20` gợi ý `2^n` có thể được cân nhắc, nhưng còn phải hỏi:

- Một ô trên mỗi mặt nạ hay một ô trên mỗi cặp `(mask,last)`?
- Mỗi trạng thái thử số chuyển hằng số hay tới `n` phần tử?
- Có cần thêm số cách, cha hoặc một lớp tài nguyên không?

Một bảng `20·2^20` số 64 bit đã dùng 160 MiB cho dữ liệu số. Nếu giới hạn bộ nhớ thấp hơn, mô hình đó không phù hợp dù “20 thường đi với bitmask”.

### Digit DP

Cận số có thể rất lớn nhưng chỉ có vài chục chữ số. Trục nên là vị trí chữ số và thông tin tóm tắt tiền tố, không phải mọi số từ `0` tới cận.

Tuy nhiên, thêm nhiều chiều phần dư, mặt nạ chữ số và trạng thái mẫu sẽ nhân số ô. Độ dài nhỏ không bảo đảm mọi tổ hợp trạng thái đều vừa.

### DP trên DAG

Đồ thị tường minh có `n` đỉnh, `m` cạnh có thể xử lý theo thứ tự tô-pô trong `O(n+m)` nếu mỗi cạnh chuyển hằng số.

Nếu cạnh ngầm được định nghĩa bằng cách thử mọi cặp đối tượng, việc tạo hoặc kiểm tra cạnh có thể đã tốn `O(n²)`. Không ghi thời gian tuyến tính theo số đỉnh chỉ vì cuối cùng gọi cấu trúc đó là DAG.

### DP trên cây

Một trạng thái hằng số trên mỗi đỉnh có thể cho thuật toán tuyến tính. Nhưng nếu mỗi đỉnh giữ một bảng ngân sách và còn ghép các bảng con, chi phí không còn chỉ là số đỉnh.

Phải đếm các lần kết hợp trạng thái giữa các con, đặc biệt khi có nhiều phân phối tài nguyên cần thử.

## 15. Đổi trục, nén lớp và bỏ trạng thái trội là ba thao tác khác nhau

| Thao tác | Nó thay đổi điều gì? | Điều cần chứng minh |
|---|---|---|
| Đổi trục | Đại lượng làm chỉ số và đại lượng được tối ưu | Bảng mới vẫn đủ trả lời mục tiêu gốc |
| Nén lớp | Cách lưu các lớp đã tính | Mỗi phép đọc còn nhìn đúng phiên bản cần dùng |
| Loại trội | Những phương án cần giữ tại cùng khóa | Phương án bị bỏ không có cách hoàn thành tốt hơn |

Trong bài mẫu:

- Đổi từ sức chứa sang tổng giá trị làm miền chỉ số nhỏ.
- Giữ khối lượng nhỏ nhất là phép loại phương án bị trội tại mỗi giá trị.
- Duyệt giảm cho phép nén lớp số vật xuống một mảng.

Mỗi bước có một lý do riêng. Nếu bài đổi thành đúng khối lượng, lập luận trội có thể hỏng. Nếu chuyển thành không giới hạn, hướng nén lớp cần đổi. Nếu thêm yêu cầu truy vết, lượng thông tin phải lưu có thể tăng.

Không gom tất cả dưới nhận xét “tối ưu bộ nhớ” rồi bỏ qua việc mô hình trạng thái đã thay đổi.

## 16. Tổng nhiều test và truy vấn cũng là ràng buộc

Một lời giải có thời gian `O(nV)` trên một test có tổng chi phí:

\[
O\left(\sum_t n_tV_t\right)
\]

trên nhiều test, không phải chỉ xét một cặp cực đại rồi bỏ qua số lần chạy.

Nếu đề chặn tổng `n` hoặc tổng độ dài, hãy dùng đúng cận được cung cấp. Không tự suy rằng có chặn tổng chỉ vì số test lớn.

Tương tự, với nhiều truy vấn:

- Chạy một DP lớn cho mỗi truy vấn có thể quá chậm.
- Một lần tiền xử lý có thể phục vụ nhiều câu hỏi nếu trạng thái đã chứa thông tin cần thiết.
- Nếu truy vấn cập nhật dữ liệu, bảng cũ có thể mất hiệu lực.
- Nếu truy vấn sau phụ thuộc đáp án trước, một cách xử lý ngoại tuyến không mặc nhiên dùng được.

Ràng buộc về luồng dữ liệu là một phần của mô hình thuật toán, không chỉ là định dạng nhập xuất.

## 17. Quy trình chọn mô hình trước khi viết mã

### Bước 1: Phát biểu chính xác phương án hợp lệ

Ghi rõ dùng vật bao nhiêu lần, có được bỏ phần tử không, có phải liên tiếp không, ngân sách là không vượt hay đúng bằng, và có cho phép phương án rỗng không.

### Bước 2: Liệt kê các đại lượng nhỏ

Đếm số phần tử, tổng trọng số nhỏ, số chữ số, số màu, chiều rộng lưới hoặc số nhóm đặc biệt. Đừng chỉ nhìn số lớn nhất trong đầu vào.

### Bước 3: Đề xuất vài định nghĩa trạng thái

Ví dụ với ba lô, viết cả “giá trị lớn nhất theo sức chứa” và “khối lượng nhỏ nhất theo giá trị”. Với bài đường đi, hỏi có cần đỉnh cuối hoặc lớp thời gian không.

### Bước 4: Chứng minh khả năng gộp lịch sử

Hai cách quá khứ cùng khóa có tương đương không? Nếu chỉ giữ một cách tốt nhất, tại sao nó trội hơn những cách còn lại đối với mọi lựa chọn tương lai?

### Bước 5: Xác định cơ sở, chuyển và thứ tự

Chỉ ra trạng thái bất khả thi, hướng phụ thuộc và điều kiện kết thúc. Khi nén lớp, xác định mỗi nguồn phải ở lớp cũ hay mới.

### Bước 6: Tính số trạng thái và chuyển

Viết cận bằng các đại lượng của đề, rồi thay các giá trị giới hạn. Một kích thước ngầm như tổng giá trị hoặc số tập con cần được chặn rõ.

### Bước 7: Tính bộ nhớ và kiểu số

Tính cả bảng hỗ trợ, cha truy vết và dữ liệu gốc. Miền số của chỉ số, đáp án và sentinel có thể khác nhau.

### Bước 8: Thiết kế ca phân biệt các mô hình gần nhau

Một vật với sức chứa đủ cho hai bản sao kiểm tra 0/1 hay không giới hạn. Một vật không lấp đầy đúng sức chứa kiểm tra ý nghĩa đích. Một đáp án vượt 32 bit kiểm tra kiểu lưu.

### Bước 9: Đối chiếu nhỏ rồi kiểm tra giới hạn

Vét cạn nhỏ giúp kiểm tra tính đúng. Dữ liệu lớn giúp kiểm tra lượng công việc và bộ nhớ. Một nhóm không thay thế nhóm còn lại.

Quy trình này tạo một bản thiết kế có thể kiểm tra trước khi tốn công cài một bảng quá lớn hoặc một trạng thái thiếu thông tin.

## 18. Ca kiểm tra cho chương trình theo giá trị

Mỗi hàng là một trường hợp độc lập. Vật được ghi `(khối lượng, giá trị)`.

| Các vật | W | Đáp án | Điều cần kiểm tra |
|---|---:|---:|---|
| Không có vật | 10 | 0 | Cơ sở tập rỗng |
| `(1,5)` | 0 | 0 | Sức chứa bằng 0 |
| `(2,3)` | 4 | 3 | Không lấy cùng vật hai lần |
| `(5,0)` | 5 | 0 | Giá trị bằng 0 |
| `(11,7)` | 10 | 0 | Vật không vừa |
| `(2,3)`, `(2,3)` | 4 | 6 | Hai bản ghi độc lập dù cùng thuộc tính |
| `(3,4)`, `(5,4)` | 5 | 4 | Cùng giá trị, giữ khối lượng nhỏ hơn |
| `(600000000000,7)`, `(400000000000,6)`, `(500000000000,5)`, `(100000000000,2)` | 1000000000000 | 13 | Ví dụ đầy đủ |
| Hai vật đều `(1000000000000,1000)` | 1000000000000 | 1000 | Không tràn khi tổng khối lượng vượt sức chứa |
| `(4,2)`, `(6,3)`, `(3,4)` | 7 | 6 | Chọn vật 1 và 3 |

Ca `(3,4),(5,4)` có đáp án `4` cho bài không vượt sức chứa. Như đã phân tích, nó còn là phản ví dụ nếu cố dùng bảng khối lượng nhỏ nhất để quyết định bài phải đúng khối lượng chỉ bằng dấu bằng.

### Bộ đối chiếu nhỏ

Với `n` nhỏ, chẳng hạn `n≤18`, có thể liệt kê mọi tập con vị trí:

1. Cộng khối lượng và giá trị của tập con.
2. Nếu khối lượng không vượt `W`, dùng giá trị để cập nhật đáp án.
3. So kết quả với DP theo giá trị.

Cách đơn giản quét mọi vật của từng tập con có thời gian `O(n·2^n)`, chỉ dùng cho dữ liệu nhỏ.

Khi cả `W` và tổng giá trị đều nhỏ, còn có thể viết thêm DP theo sức chứa để đối chiếu. Hai mô hình có ý nghĩa trạng thái khác nhau nhưng phải cho cùng đáp án trên cùng bài 0/1 không vượt ngân sách.

Nên tạo nhiều vật trùng giá trị, vật quá nặng, giá trị `0` và sức chứa đủ cho nhiều bản sao của một vật để kiểm tra hướng duyệt. Giữ một ca có số khối lượng vượt 32 bit, vì dữ liệu nhỏ về `n` không tự kiểm tra được lỗi kiểu số.

Các ca và phương pháp này là thiết kế tự đối chiếu bằng lập luận hoặc tự chạy khi luyện tập. Bài không khẳng định đã chạy chương trình, benchmark hay nhận một kết quả AC từ hệ thống chấm.

## 19. Đọc verdict để kiểm tra lại giả thiết nào?

| Biểu hiện | Điều cần kiểm tra |
|---|---|
| MLE khi mảng theo W rất lớn | Đã chọn sai trục so với giới hạn chưa? Có tổng giá trị nhỏ không? |
| TLE dù số trạng thái trông vừa | Mỗi trạng thái đang thử bao nhiêu chuyển? Có sao chép hoặc quét lại dữ liệu không? |
| WA trên một vật nhưng sức chứa lớn | Có vô tình cho phép dùng vật nhiều lần không? |
| WA khi đề yêu cầu đúng khối lượng | Phép loại trội và cơ sở có giữ đủ thông tin không? |
| WA trên các tổng lớn | Kiểu nội dung ô và phép cộng có đủ rộng không? |
| RE với đệ quy sâu | Chiều sâu phụ thuộc có thể lớn hơn giới hạn ngăn xếp không? |
| Giá trị đúng nhưng nghiệm sai | Có giữ đủ lịch sử và các chiều để truy vết không? |

Một verdict không xác định duy nhất nguyên nhân. Dùng ca nhỏ có chủ đích để kiểm tra nghi vấn trước khi thay toàn bộ thuật toán.

Nếu nguyên nhân là số trạng thái bậc `10^12`, đổi kiểu vòng lặp hoặc tăng tốc nhập xuất không sửa được mô hình. Nếu nguyên nhân là đọc sai lớp DP, tăng giới hạn thời gian cũng không sửa được tính đúng.

Mục tiêu khi gỡ lỗi là tìm giả thiết nào giữa mô hình, công thức, cách lưu và giới hạn không khớp với chương trình thực tế.

## 20. Câu hỏi tự kiểm tra

### Câu 1: Vì sao sức chứa 10^12 không tự làm bài ba lô không giải được bằng DP?

**Gợi ý giải:** Có thể một đại lượng khác nhỏ, như tổng giá trị. DP theo giá trị dùng đại lượng đó làm chỉ số và lưu khối lượng tối thiểu, không duyệt tới sức chứa.

### Câu 2: Cùng đạt giá trị v, vì sao được giữ chỉ phương án có khối lượng nhỏ nhất?

**Gợi ý giải:** Với cùng tập vật đã xét và yêu cầu không vượt ngân sách, phương án nhẹ cho phép mọi phần tương lai mà phương án nặng cho phép, và tổng giá trị sau khi thêm cùng phần tương lai bằng nhau.

### Câu 3: Lập luận trên có tự áp dụng cho đúng khối lượng không?

**Gợi ý giải:** Không. Một phương án nặng hơn có thể đúng mức cần đạt, còn phương án nhẹ hơn không có cách bù phần thiếu. Bảng nhỏ nhất đã bỏ thông tin khối lượng khác cần cho yêu cầu mới.

### Câu 4: Vì sao DP theo giá trị vẫn duyệt chỉ số giảm cho 0/1?

**Gợi ý giải:** Nguồn phải thuộc lớp chưa dùng vật hiện tại. Với giá trị dương, duyệt giảm giữ nguồn chỉ số nhỏ ở lớp cũ, ngăn cùng vật được lấy lại.

### Câu 5: Có O(n²) trạng thái thì có kết luận thời gian O(n²) không?

**Gợi ý giải:** Chưa đủ. Phải đếm chi phí chuyển trên mỗi trạng thái. Nếu mỗi ô thử `n` điểm chia, thời gian có thể là `O(n³)`.

### Câu 6: n = 20 có bảo đảm dp[mask][last] vừa bộ nhớ không?

**Gợi ý giải:** Không. Với ô 64 bit, riêng `20·2^20` ô đã bằng 160 MiB. Cần so với giới hạn và cộng các cấu trúc khác.

### Câu 7: Nếu các mô hình quen thuộc đều quá chậm, có thể chọn tham lam theo tỉ lệ mà không chứng minh không?

**Gợi ý giải:** Không. Ràng buộc loại một hướng không chứng minh một hướng khác. Cần tìm cấu trúc bổ sung hoặc thuật toán khác và chứng minh lựa chọn của nó.

### Câu 8: Vì sao cần đọc chặn tổng giữa nhiều test?

**Gợi ý giải:** Tổng thời gian là tổng chi phí của từng test. Giới hạn mỗi test không tự chặn số lần phải trả chi phí đó, và không được tự giả định có chặn tổng nếu đề không nêu.