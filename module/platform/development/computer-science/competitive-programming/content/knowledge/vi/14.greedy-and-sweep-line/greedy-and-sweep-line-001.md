# Nhận diện lựa chọn cục bộ có thể dẫn đến tối ưu toàn cục

Một thuật toán tham lam thường rất ngắn: sắp xếp dữ liệu, duyệt một lượt và chấp nhận những phần tử thỏa điều kiện. Phần khó nằm ở câu hỏi: **vì sao một quyết định tốt ngay lúc này vẫn có thể nằm trong một lời giải tốt nhất cho toàn bộ bài toán?**

Trong lập trình thi đấu, chọn được một tiêu chí có vẻ hợp lý chưa đủ. Bạn cần chỉ ra quyết định ấy không làm mất cơ hội đạt tối ưu, xác định giả thiết nào làm lập luận đúng, rồi mới chuyển thành mã đáp ứng giới hạn thời gian và bộ nhớ.

Bài học dùng bài toán chọn nhiều khoảng không giao nhau nhất làm ví dụ xuyên suốt. Từ đó, ta xây dựng cách nhận diện lựa chọn cục bộ an toàn và cách bác bỏ những lựa chọn chỉ đúng với một vài ví dụ.

## 1. Lựa chọn cục bộ và mục tiêu toàn cục

Giả sử bạn đang xây dựng lời giải từng bước. Ở mỗi bước có nhiều lựa chọn hợp lệ:

- Chọn công việc nào tiếp theo trong một lịch làm việc.
- Lấy vật nào vào phần dung lượng còn lại của ba lô.
- Dùng mệnh giá nào để giảm số tiền còn phải đổi.
- Ghép phần tử nào với phần tử hiện tại.

**Lựa chọn cục bộ** là quyết định dựa trên một tiêu chí ở trạng thái hiện tại, chẳng hạn thời điểm kết thúc nhỏ nhất hoặc tỉ lệ giá trị trên khối lượng lớn nhất.

**Tối ưu toàn cục** được xác định bằng mục tiêu của cả đề bài: nhiều công việc nhất, tổng giá trị lớn nhất, ít đồng xu nhất hoặc tổng chi phí nhỏ nhất.

Thuật toán tham lam cam kết một lựa chọn rồi tiếp tục giải phần còn lại. Nó không duy trì mọi khả năng như một phép vét cạn và thường không quay lại thay các lựa chọn trước đó. Vì vậy, nó chỉ đúng khi có thể giải thích tại sao cam kết ấy an toàn.

Một phát biểu cần hướng tới là:

> Tồn tại ít nhất một lời giải tối ưu phù hợp với lựa chọn tham lam đang xét.

Phát biểu này không yêu cầu mọi lời giải tối ưu đều có cùng lựa chọn. Một bài toán có thể có nhiều lịch tối ưu khác nhau; thuật toán chỉ cần tìm được một lịch trong số đó.

Cũng cần phân biệt hai câu hỏi:

1. Lựa chọn hiện tại có giữ cho lời giải hợp lệ không?
2. Lựa chọn hiện tại có giữ được khả năng đạt giá trị tối ưu không?

Kiểm tra một công việc không giao với các công việc đã chọn chỉ trả lời câu đầu. Nó chưa chứng minh lịch cuối cùng chứa nhiều công việc nhất.

## 2. Hai tính chất cần kiểm tra riêng

### 2.1. Tính chất lựa chọn tham lam

Tại mỗi trạng thái mà thuật toán có thể đi tới, ta phải chứng minh có thể thực hiện lựa chọn tham lam mà không làm giảm giá trị tối ưu đạt được từ trạng thái đó.

Một cách chứng minh thường dùng là **lập luận trao đổi**:

1. Lấy một lời giải tối ưu bất kỳ.
2. Nếu nó chưa theo lựa chọn tham lam, thay một phần của nó bằng lựa chọn ấy.
3. Chứng minh sau khi thay, lời giải vẫn hợp lệ và giá trị mục tiêu không giảm.

Khi đó, có một lời giải tối ưu chứa lựa chọn tham lam. Việc cam kết lựa chọn này là có cơ sở.

### 2.2. Cấu trúc con tối ưu

Sau khi cố định lựa chọn đầu tiên, phần còn lại của một lời giải tối ưu phải giải tối ưu bài toán còn lại tương ứng.

Lý do thường là: nếu phần còn lại chưa tối ưu, ta thay nó bằng một phần tốt hơn và thu được lời giải toàn cục tốt hơn, trái với giả thiết ban đầu.

Tính chất này cũng xuất hiện trong nhiều bài quy hoạch động. **Có cấu trúc con tối ưu chưa đủ để kết luận rằng bài toán giải được bằng tham lam.** Bạn vẫn cần chứng minh có thể chọn ngay một nhánh mà không phải so sánh các nhánh còn lại.

Chẳng hạn, trong bài đổi tiền với mệnh giá bất kỳ, lời giải sau khi dùng một đồng xu vẫn có thể được mô tả bằng một bài đổi tiền nhỏ hơn. Điều đó không bảo đảm đồng xu lớn nhất luôn là lựa chọn đúng.

## 3. Những dấu hiệu đáng để thử một giả thuyết tham lam

Các dấu hiệu sau giúp nảy ra ý tưởng, nhưng mỗi dấu hiệu đều cần một lập luận tiếp theo.

| Dấu hiệu trong bài toán | Câu hỏi cần trả lời |
|---|---|
| Cần tối đa số phần tử được chọn | Các phần tử có đóng góp bằng nhau vào mục tiêu không? |
| Một lựa chọn tiêu tốn tài nguyên chung | Có lựa chọn nào luôn để lại ít hạn chế hơn cho phần sau không? |
| Có thể sắp xếp các đối tượng theo một đại lượng | Vì sao đối tượng đứng trước được quyền quyết định trước? |
| Các quyết định có thể đổi vị trí | Đổi hai quyết định có giữ tính hợp lệ và không tăng chi phí không? |
| Hai lời giải có thể so sánh sau từng bước | Lời giải tham lam có luôn ở trạng thái thuận lợi ít nhất bằng lời giải đối chiếu không? |
| Nhiều lựa chọn có cùng lợi ích trước mắt | Có thể chọn lựa chọn giữ lại nhiều khả năng hoàn thành nhất không? |

Đặc biệt, hãy tìm một quan hệ trội có thể phát biểu rõ ràng. Ví dụ: sau khi chọn khoảng kết thúc sớm hơn, mọi khoảng dùng được sau một lựa chọn kết thúc muộn hơn vẫn dùng được.

Quan hệ ấy mạnh hơn nhận xét mơ hồ rằng “kết thúc sớm có vẻ tốt”. Nó mô tả chính xác tập lựa chọn tương lai được giữ lại.

Giới hạn lớn như `n = 200000` khiến thuật toán sắp xếp rồi duyệt trở thành một ứng viên đáng thử. Tuy nhiên, giới hạn thời gian chỉ giúp chọn hướng tìm kiếm; nó không thay thế chứng minh tính đúng đắn.

## 4. Bài toán mẫu: chọn nhiều công việc không giao nhau nhất

Có `n` công việc. Công việc thứ `i` chiếm khoảng thời gian nửa mở:

\[
[s_i,f_i).
\]

Bạn chỉ thực hiện được một công việc tại một thời điểm. Hãy chọn nhiều công việc nhất sao cho chúng không giao nhau.

Quy ước và giới hạn:

- `1 ≤ n ≤ 200000`.
- `0 ≤ s_i < f_i ≤ 10^9`.
- Mỗi công việc chỉ được chọn tối đa một lần.
- Mỗi công việc được chọn đóng góp đúng `1` vào đáp án.
- Không có thời gian chuẩn bị hay chuyển tiếp giữa hai công việc.
- Công việc kết thúc lúc `t` và công việc bắt đầu lúc `t` có thể cùng được chọn.

Điều kiện nối công việc `j` sau công việc `i` là:

\[
s_j\ge f_i.
\]

### Đầu vào

Dòng đầu chứa `n`. Mỗi dòng trong `n` dòng tiếp theo chứa hai số nguyên `s_i` và `f_i`.

### Đầu ra

In số công việc tối đa có thể chọn.

### Ví dụ

```text
Input
6
0 4
1 2
2 3
3 5
4 6
5 7

Output
4
```

Một lịch có `4` công việc là:

\[
[1,2),\ [2,3),\ [3,5),\ [5,7).
\]

Hai công việc liên tiếp có thể chạm nhau ở đầu mút vì các khoảng là nửa mở.

## 5. Từ các tiêu chí thử đến lựa chọn kết thúc sớm nhất

Ở một bước của bài toán, giả sử các công việc đã chọn kết thúc tại thời điểm `T`. Công việc tiếp theo phải có `s_i ≥ T`.

Ta có thể nghĩ tới nhiều tiêu chí:

- Bắt đầu sớm nhất.
- Có thời lượng ngắn nhất.
- Kết thúc sớm nhất.

Tiêu chí đúng cho bài toán đang xét là: **trong các công việc có thể chọn tiếp, chọn công việc kết thúc sớm nhất**.

Gọi công việc này là `g`. Với một công việc hợp lệ khác `x`, ta có:

\[
f_g\le f_x.
\]

Nếu một công việc `y` có thể nằm sau `x`, thì:

\[
s_y\ge f_x\ge f_g.
\]

Do đó, `y` cũng có thể nằm sau `g`.

Điều vừa chứng minh có hai phần cùng cần thiết:

1. Chọn `g` hay `x` đều tăng số công việc lên đúng `1`.
2. Chọn `g` để lại điều kiện bắt đầu cho phần sau không chặt hơn chọn `x`.

Với mục tiêu đếm số công việc, đây là lý do ta có thể ưu tiên `g`. Nếu mỗi công việc có một khoản thưởng khác nhau, phần thứ nhất không còn đúng và phải xem lại toàn bộ lập luận.

### Vì sao không cần tìm lại công việc nhỏ nhất ở mỗi bước?

Sắp xếp tất cả công việc theo thời điểm kết thúc tăng dần. Sau đó duyệt từ trái sang phải:

- Nếu công việc hiện tại bắt đầu trước khi lịch đã chọn kết thúc, bỏ qua.
- Nếu nó bắt đầu từ thời điểm lịch đã chọn kết thúc trở đi, chọn nó.

Công việc hợp lệ đầu tiên gặp trong phần chưa duyệt chính là công việc có thời điểm kết thúc nhỏ nhất trong các công việc còn có thể chọn.

Một công việc đã bị bỏ qua vì `s_i < T` sẽ không thể trở nên hợp lệ ở bước sau: thời điểm kết thúc của lịch chỉ tăng. Vì vậy, không cần quay lại các công việc đã xét.

## 6. Chứng minh lựa chọn tham lam bằng trao đổi

Ta chứng minh tại một trạng thái bất kỳ có thời điểm sẵn sàng `T`.

Chỉ xét những công việc có thể được thực hiện từ `T` trở đi. Nếu không có công việc nào, đáp án phần còn lại là `0`. Nếu có, gọi `g` là công việc kết thúc sớm nhất trong số đó.

Lấy một lịch tối ưu của phần còn lại:

\[
O=(o_1,o_2,\ldots,o_k),
\]

trong thứ tự thực hiện. Vì có ít nhất một công việc hợp lệ, lịch tối ưu có `k ≥ 1`.

Nếu `o_1 = g`, lịch tối ưu đã bắt đầu bằng lựa chọn tham lam.

Nếu `o_1 ≠ g`, thay `o_1` bằng `g`, giữ nguyên các công việc còn lại.

### 6.1. Công việc thay vào không vi phạm phần đã chọn

Cả `o_1` và `g` đều được xét trong tập công việc hợp lệ từ `T`, nên:

\[
s_g\ge T.
\]

Vì vậy, `g` không giao với lịch đã cố định trước trạng thái này.

### 6.2. Công việc thay vào không cản các công việc phía sau

Do `g` kết thúc sớm nhất:

\[
f_g\le f_{o_1}.
\]

Nếu `k ≥ 2`, lịch tối ưu ban đầu thỏa:

\[
s_{o_2}\ge f_{o_1}.
\]

Suy ra:

\[
s_{o_2}\ge f_g.
\]

Vì thế `o_2` vẫn có thể thực hiện sau `g`. Các quan hệ giữa `o_2,o_3,...,o_k` không bị thay đổi. Nếu `k = 1`, không có công việc phía sau cần kiểm tra.

### 6.3. Giá trị mục tiêu không giảm

Ta thay đúng một công việc bằng đúng một công việc. Lịch mới vẫn có `k` công việc, nên vẫn tối ưu.

Như vậy, luôn tồn tại một lịch tối ưu bắt đầu bằng `g`.

### 6.4. Giải tiếp phần còn lại

Sau khi chọn `g`, chỉ còn được chọn các công việc bắt đầu từ `f_g` trở đi. Đây là cùng dạng bài toán, với thời điểm sẵn sàng mới bằng `f_g`.

Phần sau của một lịch tối ưu bắt đầu bằng `g` phải là tối ưu cho bài toán còn lại. Nếu có một phần sau chứa nhiều công việc hơn, ghép nó sau `g` sẽ tạo lịch tốt hơn lịch tối ưu ban đầu, điều không thể xảy ra.

Ta tiếp tục chọn công việc kết thúc sớm nhất ở trạng thái mới. Áp dụng lập luận cho từng bước, hoặc quy nạp theo số công việc còn lại, suy ra toàn bộ thuật toán đạt số công việc lớn nhất.

### 6.5. Điểm cần nhớ khi viết chứng minh

Không chỉ viết “chọn công việc kết thúc sớm nhất để còn nhiều thời gian hơn”. Cần nối lập luận với đúng mục tiêu:

- Chỉ ra một lịch tối ưu dùng làm đối chiếu.
- Xác định chính xác công việc bị thay.
- Kiểm tra tính hợp lệ ở cả phía trước và phía sau vị trí thay.
- Chứng minh số công việc không giảm.
- Giải thích tại sao có thể lặp lại ở bài toán còn lại.

Trong bài này, ta thay **công việc đầu tiên của phần còn lại**. Thay tùy ý một công việc nằm giữa lịch mà không kiểm tra công việc trước nó là một lập luận thiếu điều kiện.

## 7. Cài đặt C++17

```cpp
#include <algorithm>
#include <iostream>
#include <vector>
using namespace std;

struct Job {
    long long start;
    long long finish;
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    cin >> n;

    vector<Job> jobs(n);
    for (Job& job : jobs) {
        cin >> job.start >> job.finish;
    }

    sort(jobs.begin(), jobs.end(), [](const Job& a, const Job& b) {
        if (a.finish != b.finish) {
            return a.finish < b.finish;
        }
        return a.start < b.start;
    });

    int answer = 0;
    long long lastFinish = 0;
    bool hasChosen = false;

    for (const Job& job : jobs) {
        if (!hasChosen || job.start >= lastFinish) {
            ++answer;
            lastFinish = job.finish;
            hasChosen = true;
        }
    }

    cout << answer << '\n';
    return 0;
}
```

Biến `lastFinish` lưu thời điểm kết thúc của công việc được chọn gần nhất. Biến `hasChosen` thể hiện rõ trường hợp chưa chọn công việc nào; khi đó công việc đầu tiên trong thứ tự sắp xếp được chấp nhận.

Theo giới hạn đã cho, `answer ≤ n`, nên kiểu `int` đủ chứa đáp án. Thời điểm được lưu bằng `long long`; thuật toán chỉ so sánh các thời điểm, không cần tính tổng thời lượng.

### Thứ tự khi các công việc có cùng thời điểm kết thúc

Có thể sắp các công việc cùng `finish` theo `start` tăng dần như trong mã. Việc này tạo một thứ tự rõ ràng, nhưng tính tối ưu không phụ thuộc lựa chọn công việc nào trong số các công việc **đều đang hợp lệ và có cùng thời điểm kết thúc nhỏ nhất**.

Nếu một công việc cùng `finish` chưa hợp lệ, vòng duyệt bỏ qua nó và vẫn có thể chọn một công việc hợp lệ khác có cùng `finish`.

Hàm so sánh phải dùng `<`, không dùng `<=`. Với hai bản ghi giống nhau, hàm so sánh phải trả về `false`. Đó là một yêu cầu của cách dùng `std::sort`, tách biệt với chứng minh tham lam.

### Độ phức tạp

- Đọc và lưu dữ liệu: `O(n)`.
- Sắp xếp công việc: `O(n log n)`.
- Duyệt để chọn công việc: `O(n)`.
- Tổng thời gian: `O(n log n)`.
- Bộ nhớ của chương trình: `O(n)` để lưu các công việc; phần duyệt chỉ dùng số lượng biến phụ không đổi.

Không nên ghi toàn bộ lời giải là `O(n)` chỉ vì vòng chọn công việc chạy một lượt. Chi phí sắp xếp vẫn thuộc thuật toán.

## 8. Lần theo ví dụ bằng tay

Sau khi sắp theo thời điểm kết thúc, ví dụ trở thành:

| Thứ tự xét | Công việc | Trạng thái trước khi xét | Quyết định | Số công việc đã chọn |
|---:|---|---|---|---:|
| 1 | `[1,2)` | Chưa chọn công việc | Chọn | 1 |
| 2 | `[2,3)` | `lastFinish = 2` | Chọn vì `2 ≥ 2` | 2 |
| 3 | `[0,4)` | `lastFinish = 3` | Bỏ vì `0 < 3` | 2 |
| 4 | `[3,5)` | `lastFinish = 3` | Chọn vì `3 ≥ 3` | 3 |
| 5 | `[4,6)` | `lastFinish = 5` | Bỏ vì `4 < 5` | 3 |
| 6 | `[5,7)` | `lastFinish = 5` | Chọn vì `5 ≥ 5` | 4 |

Một số điểm dễ nhầm:

- Bỏ `[0,4)` không làm mất tối ưu chỉ vì nó bắt đầu sớm; ta đã có một chuỗi phù hợp kết thúc sớm hơn.
- Khi bỏ một công việc, không cập nhật `lastFinish` theo công việc bị bỏ.
- Công việc chạm đầu mút được nhận nhờ điều kiện `>=`.
- Kết quả của phép chạy tay minh họa hoạt động của mã. Chứng minh trao đổi mới bảo đảm kết quả đúng trên mọi đầu vào thỏa giả thiết.

## 9. Những lựa chọn có vẻ hợp lý nhưng thất bại

Để thử một quy tắc tham lam, đừng chỉ tạo các trường hợp thuận lợi cho nó. Hãy tạo một lựa chọn hấp dẫn theo tiêu chí cục bộ nhưng làm mất nhiều lợi ích ở phần sau.

### 9.1. Bắt đầu sớm nhất không tối đa hóa số công việc

Xét các khoảng:

\[
[0,10),\ [1,2),\ [2,3),\ [3,4).
\]

Nếu chọn công việc bắt đầu sớm nhất, ta lấy `[0,10)` và chỉ thực hiện được `1` công việc.

Lịch tối ưu chọn ba khoảng ngắn còn lại, đạt `3` công việc.

Bắt đầu sớm không bảo đảm giải phóng tài nguyên sớm. Tiêu chí này không cho ta bất đẳng thức cần thiết để giữ các công việc phía sau.

### 9.2. Thời lượng ngắn nhất cũng có thể sai

Xét:

\[
[0,3),\ [2,4),\ [3,6).
\]

Khoảng `[2,4)` có thời lượng `2`, ngắn hơn hai khoảng còn lại có thời lượng `3`. Nếu chọn nó trước, không thể chọn thêm khoảng nào trong ba khoảng này.

Trong khi đó, `[0,3)` và `[3,6)` tạo lịch hợp lệ có `2` công việc.

Đây cũng là phản ví dụ cho cách sắp theo thời lượng rồi lần lượt nhận công việc nếu không giao với các công việc đã nhận. Vị trí của khoảng trên trục thời gian quan trọng bên cạnh độ dài của nó.

### 9.3. Kết thúc sớm nhất không tự động giải được bài có trọng số

Đổi mục tiêu thành tối đa tổng tiền thưởng:

| Công việc | Khoảng | Tiền thưởng |
|---|---|---:|
| A | `[0,2)` | 2 |
| B | `[2,4)` | 2 |
| C | `[0,4)` | 100 |

Quy tắc kết thúc sớm nhất chọn A rồi B, tổng tiền thưởng là `4`. Chọn riêng C đạt `100`.

Lập luận “thay công việc đầu tiên bằng công việc kết thúc sớm nhất” vẫn có thể giữ tính không giao nhau, nhưng không còn giữ giá trị mục tiêu. Thay C bằng A làm mất phần thưởng.

Bài chọn khoảng có trọng số thường cần một hướng như quy hoạch động theo thời điểm kết thúc, với việc xác định công việc tương thích trước đó. Không được tái sử dụng chứng minh của bài đếm công việc khi mục tiêu đã thay đổi.

### 9.4. Đồng xu lớn nhất không luôn giảm số đồng xu nhiều nhất

Có các mệnh giá `1`, `3`, `4` và cần đổi số tiền `6`, với số lượng đồng xu mỗi loại không hạn chế.

Quy tắc lấy đồng xu lớn nhất không vượt số tiền còn lại cho:

\[
6=4+1+1,
\]

cần `3` đồng xu. Nhưng:

\[
6=3+3
\]

chỉ cần `2` đồng xu.

Một hệ mệnh giá quen thuộc có thể làm quy tắc này đúng, nhưng đề bài cho mệnh giá tùy ý thì cần chứng minh lại. Mỗi lần số tiền còn lại giảm không có nghĩa số đồng xu cuối cùng nhỏ nhất.

### 9.5. Tỉ lệ giá trị trên khối lượng phụ thuộc tính chia nhỏ

Ba lô có sức chứa `50`. Có ba vật, mỗi vật chỉ được dùng một lần:

| Vật | Khối lượng | Giá trị | Giá trị/khối lượng |
|---|---:|---:|---:|
| A | 10 | 60 | 6 |
| B | 20 | 100 | 5 |
| C | 30 | 120 | 4 |

Nếu vật phải lấy nguyên khối, chọn theo tỉ lệ giảm dần sẽ lấy A và B, tổng khối lượng `30`, tổng giá trị `160`. C không vừa phần sức chứa còn lại.

Chọn B và C có tổng khối lượng `50`, tổng giá trị `220`, tốt hơn.

Nếu đề cho phép lấy một phần bất kỳ của từng vật, với giá trị tỉ lệ thuận khối lượng và giá trị không âm, quy tắc theo tỉ lệ lại có thể được chứng minh bằng trao đổi. Một lượng khối lượng đang dành cho vật có tỉ lệ thấp có thể chuyển sang phần chưa lấy của vật có tỉ lệ cao hơn mà không giảm tổng giá trị.

Khả năng chuyển một lượng nhỏ ấy không tồn tại trong bài lấy nguyên vật. Một thay đổi ngắn trong đề bài có thể làm mất cơ sở của cùng một lựa chọn cục bộ.

## 10. Điều gì trong mô hình giúp chứng minh hoạt động?

Với bài chọn công việc ở trên, mỗi giả thiết đều có vai trò.

### Mỗi công việc mang lợi ích bằng nhau

Đổi một công việc lấy một công việc khác giữ nguyên số lượng. Đây là bước bảo toàn mục tiêu trong lập luận trao đổi.

Nếu lợi ích khác nhau, cần so sánh tổng lợi ích trước và sau khi thay. Chỉ so sánh thời điểm kết thúc không đủ.

### Chỉ có một tài nguyên thời gian

Một công việc được chọn chiếm cùng một tài nguyên duy nhất. Sau khi biết thời điểm kết thúc của công việc cuối, ta xác định được công việc nào có thể nối tiếp bằng điều kiện `start ≥ lastFinish`.

Nếu còn máy móc khác nhau, điều kiện tiên quyết, giới hạn số công việc theo loại hoặc thời gian chuyển tiếp phụ thuộc cặp công việc, trạng thái có thể cần nhiều thông tin hơn. Không thể mặc nhiên dùng lại biến `lastFinish` và chứng minh cũ.

### Các công việc đã chọn được sắp theo thời gian

Ta đang xây dựng một lịch từ trái sang phải. Lựa chọn mới đặt ở cuối phần lịch đã cố định, nên chỉ cần nối với công việc được chọn gần nhất.

Nếu chọn các khoảng theo thứ tự tùy ý, kiểm tra chúng với một khoảng duy nhất có thể bỏ sót giao nhau với khoảng khác đã nhận.

### Khoảng có độ dài dương và quy ước đầu mút rõ ràng

Đề đã quy định `s_i < f_i`, đồng thời cho phép công việc sau bắt đầu đúng lúc công việc trước kết thúc. Do đó mã dùng `>=`.

Nếu đề coi hai công việc chạm đầu mút là xung đột, điều kiện chấp nhận phải là `start > lastFinish`. Nếu đề cho khoảng độ dài bằng `0`, phải đọc lại ý nghĩa chiếm dụng tài nguyên và các quy tắc trùng thời điểm trước khi áp dụng mô hình.

Đừng tự suy ra quy ước đầu mút từ một hình vẽ hay một ví dụ duy nhất khi đề đã có mô tả chính xác.

## 11. Quy trình nhận diện và kiểm tra một ý tưởng tham lam

### Bước 1: Viết mục tiêu bằng một đại lượng đo được

Thay câu “xếp lịch hiệu quả” bằng “tối đa số công việc được chọn”. Phân biệt số lượng, tổng thời lượng và tổng tiền thưởng: ba mục tiêu này là ba bài toán khác nhau.

### Bước 2: Mô tả trạng thái sau các quyết định đã cam kết

Trong ví dụ, trạng thái quyết định khả năng nối tiếp là thời điểm `T` khi tài nguyên rảnh. Các công việc đã chọn đóng góp một số lượng cố định vào đáp án; phần cần tối ưu nằm sau `T`.

Nếu không mô tả được bài toán còn lại, có thể bạn đang bỏ sót một ràng buộc hoặc một sự phụ thuộc giữa các lựa chọn.

### Bước 3: Phát biểu quy tắc đủ cụ thể để cài đặt

“Chọn công việc tốt nhất” chưa phải một quy tắc. “Trong các công việc có `start ≥ T`, chọn công việc có `finish` nhỏ nhất” là một quy tắc rõ ràng.

Nếu có hòa, xác định việc phá hòa có ảnh hưởng chứng minh không. Trong bài đang xét, các ứng viên hợp lệ có cùng thời điểm kết thúc đều để lại cùng ranh giới thời gian cho phần sau.

### Bước 4: Tìm một phép trao đổi hoặc một bất đẳng thức bảo đảm

Hãy thử hoàn thành các câu:

- Lấy một lời giải tối ưu `O`.
- Nếu `O` chưa theo lựa chọn `g`, ta thay phần nào của `O`?
- Điều kiện nào bảo đảm lời giải sau thay vẫn hợp lệ?
- Đại lượng mục tiêu trước và sau liên hệ ra sao?
- Phần còn lại có cùng dạng bài toán không?

Nếu chỉ viết được rằng `g` “nhỏ hơn”, “sớm hơn” hay “có vẻ tiết kiệm”, bạn chưa có đủ chứng minh.

### Bước 5: Chủ động tạo phản ví dụ nhỏ

Với tiêu chí bắt đầu sớm nhất, thử một khoảng dài bắt đầu trước nhiều khoảng ngắn liên tiếp. Với tiêu chí thời lượng nhỏ nhất, thử một khoảng ngắn nằm giữa và giao với hai khoảng có thể cùng được chọn.

Phản ví dụ chỉ cần một đầu vào hợp lệ làm quy tắc sai. Không cần đầu vào lớn hoặc gần giới hạn.

Ngược lại, không tìm thấy phản ví dụ sau vài lần thử chưa chứng minh được quy tắc đúng. Có thể trường hợp sai cần một cấu trúc bạn chưa nghĩ tới.

### Bước 6: Cài đặt đúng quy tắc đã chứng minh

Đối chiếu từng thành phần:

| Thành phần trong lập luận | Thành phần trong mã |
|---|---|
| Ưu tiên thời điểm kết thúc nhỏ nhất | `sort` theo `finish` tăng dần |
| Chỉ xét công việc nối được sau lịch đã chọn | `job.start >= lastFinish` |
| Mỗi lần chọn tăng lợi ích đúng 1 | `++answer` |
| Ranh giới mới là cuối công việc vừa chọn | `lastFinish = job.finish` |
| Không thay ranh giới khi bỏ công việc | Không cập nhật trong trường hợp bị bỏ |

Một chứng minh đúng không cứu được chương trình sắp theo `start` hoặc cập nhật `lastFinish` sau mọi lần duyệt.

### Bước 7: Kiểm tra tính đúng trước khi tối ưu chi tiết

Khi đối chiếu với hệ thống chấm:

- Nếu bị WA, kiểm tra mô hình, tiêu chí tham lam, xử lý hòa và dấu so sánh ở đầu mút.
- Nếu bị TLE, kiểm tra có đang tìm công việc nhỏ nhất bằng một lượt quét mới ở mỗi bước hay không.
- Nếu bị RE hoặc MLE, kiểm tra cách lưu dữ liệu và truy cập phần tử.

Kết quả WA không tự xác định lỗi nằm ở chứng minh hay mã. Hãy thu nhỏ ca sai để biết chính xác quyết định nào làm mất lời giải tốt hơn.

## 12. Ca kiểm tra có thể tự đối chiếu

Mỗi dòng sau là một trường hợp độc lập, không ghép các tập khoảng thành cùng một đầu vào.

| Các khoảng | Đáp án | Điều cần kiểm tra |
|---|---:|---|
| `[0,1)` | 1 | Một công việc |
| `[0,1)`, `[1,2)`, `[2,3)` | 3 | Chấp nhận hai khoảng chạm đầu mút |
| `[0,10)`, `[1,9)`, `[2,8)` | 1 | Các khoảng lồng nhau |
| Ba bản ghi đều là `[1,3)` | 1 | Công việc trùng nhau không thể cùng được nhận |
| `[0,2)`, `[1,2)`, `[2,3)` | 2 | Hòa thời điểm kết thúc |
| `[0,10)`, `[1,2)`, `[2,3)`, `[3,4)` | 3 | Bác bỏ chọn theo thời điểm bắt đầu |
| `[0,3)`, `[2,4)`, `[3,6)` | 2 | Bác bỏ chọn theo thời lượng |
| `[0,4)`, `[1,2)`, `[2,3)`, `[3,5)`, `[4,6)`, `[5,7)` | 4 | Ví dụ đầy đủ |

Với dữ liệu lớn, hai mẫu có đáp án dễ suy ra là:

- `n` khoảng `[i,i+1)` với `i = 0,1,...,n-1`: đáp án bằng `n`.
- `n` công việc cùng có khoảng `[0,1)`: đáp án bằng `1`.

Các mẫu lớn giúp kiểm tra giới hạn và hành vi cài đặt, nhưng không thay cho các ca nhỏ đánh vào tiêu chí lựa chọn.

### Đối chiếu với vét cạn khi tự luyện

Nếu muốn kiểm tra một ý tưởng mới, bạn có thể tự viết bộ đối chiếu cho `n` nhỏ, chẳng hạn `n ≤ 18`:

1. Liệt kê mọi tập con công việc.
2. Với mỗi tập con, sắp các khoảng được chọn theo thời gian và kiểm tra không giao nhau.
3. Lấy số lượng lớn nhất trong các tập hợp lệ.
4. So sánh với đáp án của thuật toán đang thử.

Nếu mỗi tập con được kiểm tra bằng một lần sắp xếp và duyệt, một cận đơn giản là `O(2^n · n log n)`. Cách này chỉ thích hợp cho dữ liệu nhỏ, không phải lời giải cho `n = 200000`.

Nên sinh nhiều cặp đầu mút bằng nhau, khoảng lồng nhau và khoảng dài phủ nhiều khoảng ngắn. Khi có khác biệt, lưu đầu vào nhỏ nhất bạn tìm được rồi lần theo quyết định của hai cách.

Bộ đối chiếu giúp tìm sai sót, còn chứng minh giải thích vì sao thuật toán đúng trên toàn bộ miền đầu vào. Các kết quả trong bài được trình bày để đối chiếu bằng lập luận; bài không cung cấp một lần chạy chương trình hay một kết quả AC từ hệ thống chấm.

## 13. Bài tập tự kiểm tra và gợi ý giải

### Câu 1

Một bạn nói: “Ở mỗi bước, chọn công việc hợp lệ bất kỳ; vì mọi công việc đều có giá trị 1 nên kết quả sẽ tối ưu.” Phần nào còn thiếu?

**Gợi ý giải:** Giá trị trước mắt bằng nhau chưa đủ. Các lựa chọn để lại khả năng hoàn thành khác nhau. Với `[0,10)`, `[1,2)`, `[2,3)`, `[3,4)`, chọn khoảng dài chỉ đạt `1`, còn lựa chọn khác đạt `3`. Cần chứng minh lựa chọn giữ lại một lời giải tối ưu cho phần sau.

### Câu 2

Hai công việc hợp lệ tại cùng trạng thái có cùng thời điểm kết thúc nhỏ nhất. Có cần chúng có cùng thời điểm bắt đầu không?

**Gợi ý giải:** Không. Cả hai đều nối được sau phần lịch đã chọn và đều đóng góp `1`. Chúng để lại cùng ranh giới thời gian cho các công việc tiếp theo. Điều quan trọng là cả hai đang hợp lệ, không phải chỉ có cùng `finish`.

### Câu 3

Nếu chưa chứng minh được một quy tắc tham lam, có thể kết luận chắc chắn quy tắc đó sai không?

**Gợi ý giải:** Không. Có thể quy tắc đúng nhưng lập luận chưa được tìm ra. Một phản ví dụ hợp lệ chứng minh quy tắc sai; việc chưa có chứng minh chỉ cho biết bạn chưa có cơ sở bảo đảm nó đúng.

### Câu 4

Tại sao công việc bị bỏ vì bắt đầu trước `lastFinish` không cần xét lại?

**Gợi ý giải:** Sau mỗi lần chọn, `lastFinish` tăng do công việc có độ dài dương và phải bắt đầu từ ranh giới cũ trở đi. Một thời điểm bắt đầu nhỏ hơn ranh giới cũ cũng nhỏ hơn mọi ranh giới sau này. Công việc bị bỏ không thể trở nên hợp lệ khi lịch tiếp tục kéo dài.

### Câu 5

Nếu mã sắp theo `finish` đúng nhưng dùng `job.start > lastFinish`, ca nào cho thấy lỗi theo mô hình của bài?

**Gợi ý giải:** Hai khoảng `[0,1)` và `[1,2)` phải cho đáp án `2`. Dùng `>` sẽ bỏ khoảng thứ hai và trả về `1`.

### Câu 6

Tại sao không thể chỉ lấy phần chứng minh “công việc kết thúc sớm hơn không cản phần sau” để giải bài tối đa tiền thưởng?

**Gợi ý giải:** Câu đó chỉ bảo đảm tính hợp lệ của phần sau. Khi thay một công việc bằng công việc kết thúc sớm hơn, tiền thưởng có thể giảm. Chứng minh tối ưu phải bảo toàn hoặc cải thiện cả giá trị mục tiêu, không chỉ bảo toàn khả năng xếp lịch.

### Câu 7

Hãy viết một đoạn chứng minh ngắn cho quy tắc kết thúc sớm nhất mà không dùng cụm “hiển nhiên là tối ưu”.

**Gợi ý giải:** Lấy một lịch tối ưu của phần còn lại, có công việc đầu là `o`. Gọi `g` là công việc hợp lệ kết thúc sớm nhất. Vì `f_g ≤ f_o`, thay `o` bằng `g` không làm cản công việc thứ hai; `g` cũng không giao với phần lịch đã cố định. Số công việc không đổi, nên có một lịch tối ưu bắt đầu bằng `g`. Sau đó áp dụng cùng lập luận cho các công việc bắt đầu từ `f_g` trở đi.