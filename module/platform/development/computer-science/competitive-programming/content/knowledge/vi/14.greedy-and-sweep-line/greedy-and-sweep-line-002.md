# Chứng minh tham lam bằng trao đổi và bất biến

Một thuật toán tham lam đưa ra lựa chọn hiện tại rồi cố định nó. Để tin rằng cách làm đạt tối ưu, bạn cần giải thích vì sao lựa chọn ấy không làm mất mọi phương án tối ưu và vì sao lập luận vẫn dùng được ở các bước tiếp theo.

Hai công cụ bổ sung cho nhau là **lập luận trao đổi** và **bất biến**. Trao đổi biến một phương án tối ưu thành một phương án tối ưu khác có lựa chọn tham lam. Bất biến ghi lại điều đã được bảo đảm sau mỗi bước, chẳng hạn còn tồn tại một tối ưu mở rộng được toàn bộ lựa chọn đã cố định. Nhờ đó, chứng minh không dừng ở một quyết định đầu tiên mà bao phủ toàn thuật toán.

Bài học dùng bài chọn ít điểm nhất để phủ các đoạn đóng làm ví dụ xuyên suốt. Bạn sẽ thấy cùng một chương trình có thể được kiểm tra qua tính hợp lệ, phép trao đổi, bất biến và một cận dưới độc lập. Các bài minh họa có đặc tả tự chứa, không giả định luật của một hệ thống chấm cụ thể.

## 1. Tách ba mệnh đề cần chứng minh

Một ý tưởng tham lam thường cần ba lớp:

| Lớp | Câu hỏi |
| --- | --- |
| Tính hợp lệ | Các lựa chọn đang giữ có thỏa những ràng buộc cần thiết không? |
| Tính an toàn | Có một phương án tối ưu tương thích với lựa chọn vừa cố định không? |
| Tính hoàn tất | Khi dừng, các lựa chọn đã bao phủ yêu cầu và đạt đúng giá trị tối ưu chưa? |

Một phương án hợp lệ chưa chắc tối ưu. Chọn nhiều điểm để mỗi đoạn đều chứa một điểm luôn có thể hợp lệ nhưng dùng thừa. Ngược lại, một số lượng có vẻ nhỏ chưa là lời giải nếu còn đoạn chưa được phủ.

Câu “lựa chọn này có lợi nhất cho tương lai” là một trực giác cần cụ thể hóa. Nó có lợi theo đại lượng nào? So với phần nào của một tối ưu? Ràng buộc nào vẫn được giữ sau khi đổi? Những câu hỏi đó dẫn tới phép trao đổi có thể kiểm tra.

## 2. Khung lập luận trao đổi

Giả sử tham lam chọn đối tượng hoặc hành động g. Lấy một phương án tối ưu O phù hợp phần đã cố định.

Nếu O đã đồng ý với g, không cần sửa nó. Nếu chưa, tìm một phần o trong O để thay bằng g và xây O'.

Cần chứng minh:

```text
O' vẫn hợp lệ.
Giá trị O' không xấu hơn O.
O' chứa lựa chọn g và vẫn giữ những lựa chọn tham lam trước đó.
```

Vì O tối ưu, một phương án hợp lệ không xấu hơn nó cũng tối ưu. Điều đạt được là **tồn tại** một tối ưu đồng ý với g. Không cần mọi phương án tối ưu đều có cùng lựa chọn ấy.

Với bài tối thiểu hóa, “không xấu hơn” là chi phí không tăng. Với tối đa hóa, là lợi ích không giảm. Nếu bài có thêm quy tắc hòa hoặc yêu cầu đếm mọi tối ưu, chỉ giữ giá trị mục tiêu chính có thể chưa đủ.

## 3. Khung bất biến cho nhiều bước tham lam

Một bất biến thường dùng:

> Sau mỗi bước, tồn tại một phương án tối ưu chứa toàn bộ các lựa chọn tham lam đã cố định.

Ba phần chứng minh:

1. **Khởi tạo:** chưa cố định gì, nên một tối ưu bất kỳ phù hợp.
2. **Duy trì:** phép trao đổi đưa lựa chọn tiếp theo vào tối ưu mà không phá phần cũ.
3. **Kết thúc:** các lựa chọn tham lam đã tạo một phương án đầy đủ; kết hợp việc chúng là một phần của tối ưu để suy ra giá trị bằng tối ưu.

Phần kết thúc không tự xuất hiện từ tên bất biến. Cần viết rõ bất đẳng thức giữa phương án tham lam đầy đủ với tối ưu, hoặc chứng minh tối ưu không còn phải thêm gì có thể làm thay đổi mục tiêu.

Có thể có thêm một bất biến về dữ liệu, chẳng hạn “mọi đoạn đã quét đều được phủ”. Bất biến cấu trúc và bất biến tối ưu có vai trò khác nhau; một cái không tự thay thế cái kia.

## 4. Bài toán xuyên suốt: phủ các đoạn bằng ít điểm nhất

### Đặc tả

Cho n đoạn đóng trên trục số. Đoạn i có hai đầu nguyên `[l[i], r[i]]`, với `l[i] ≤ r[i]`. Chọn một tập điểm có tọa độ nguyên sao cho mỗi đoạn chứa ít nhất một điểm đã chọn. Tối thiểu hóa số điểm.

```text
0 ≤ n ≤ 200000
−10^9 ≤ l[i] ≤ r[i] ≤ 10^9
```

Điểm bằng đầu mút được tính là nằm trong đoạn. Đoạn một điểm `[x,x]` hợp lệ và bắt buộc phải được phủ tại x.

Đầu vào gồm n, sau đó n cặp `l r`. Đầu ra là số điểm đã chọn và danh sách tọa độ. Nếu n = 0, in số lượng 0 và một dòng tọa độ rỗng. Bài cho phép bất kỳ tập điểm tối ưu, không yêu cầu tập nhỏ nhất từ điển.

Ví dụ:

```text
Đầu vào:
5
1 4
2 3
3 5
7 9
8 10

Một đầu ra hợp lệ:
2
3 9
```

Điểm 3 phủ ba đoạn đầu vì tất cả đều chứa 3. Điểm 9 phủ hai đoạn còn lại. Một điểm không thể đồng thời thuộc `[2,3]` và `[7,9]`, nên cần ít nhất hai điểm trong ví dụ này.

### Vì sao yêu cầu điểm nguyên không gây khó cho lựa chọn dự kiến?

Mỗi đoạn có đầu mút nguyên và ta sẽ chọn một đầu mút phải. Vì vậy, điểm được dựng luôn là số nguyên thuộc đoạn hiện tại. Không cần một phép làm tròn có thể đẩy điểm ra ngoài vùng.

## 5. Quy tắc tham lam và cách quét

Sắp các đoạn theo đầu mút phải tăng dần. Khi quét:

- Nếu đoạn hiện tại đã chứa một điểm được chọn, không thêm điểm.
- Nếu chưa được phủ, chọn chính đầu mút phải của nó.

Trực giác là một đoạn kết thúc sớm đặt ra một hạn chót: phải chọn một điểm không muộn hơn đầu mút ấy để phủ nó. Chọn xa nhất về bên phải trong đoạn có thể giúp phủ thêm những đoạn kết thúc sau.

Nhưng trực giác chưa chứng minh tối ưu. Phần trao đổi sẽ cho biết vì sao dời một điểm của tối ưu sang đầu mút phải không làm mất độ phủ cần thiết.

### Chỉ cần nhớ điểm mới nhất khi quét

Gọi last là điểm vừa chọn. Vì các đoạn đang được xử lý theo đầu phải tăng, mọi điểm đã chọn không vượt đầu phải đoạn hiện tại.

Nếu last nằm không nhỏ hơn đầu trái, nó nằm trong đoạn và phủ đoạn ấy. Nếu last nhỏ hơn đầu trái, mọi điểm được chọn trước còn nhỏ hơn hoặc bằng last, nên cũng không thuộc đoạn.

Do đó, chỉ cần kiểm tra:

```text
Chưa chọn điểm nào hoặc last < l[i] → cần chọn r[i].
Ngược lại → đoạn đã được phủ.
```

Điều kiện có dấu `<`, không phải `≤`: điểm đúng bằng đầu trái vẫn thuộc đoạn đóng.

## 6. Phép trao đổi cho lựa chọn đầu tiên

Gọi I là một đoạn có đầu phải nhỏ nhất, p là đầu phải của I. Một phương án tối ưu O phải có ít nhất một điểm q nằm trong I, vì I cần được phủ.

Ta có:

```text
q ≤ p.
```

Xét thay q bằng p. Với bất kỳ đoạn J được q phủ:

- `l[J] ≤ q`, vì q nằm trong J.
- `r[J] ≥ p`, vì p là đầu phải nhỏ nhất trong tập đoạn đang xét.

Suy ra:

```text
l[J] ≤ q ≤ p ≤ r[J].
```

Vậy p cũng nằm trong J. Mọi đoạn trước được q phủ vẫn được p phủ; những điểm khác giữ nguyên.

Phép thay không tăng số điểm. Nếu p đã có trong O, có thể chỉ bỏ q hoặc giữ tập hợp phù hợp; điều quan trọng là phương án mới không dùng nhiều hơn O mà vẫn phủ hết.

Vì O có số điểm tối thiểu, O' cũng là một tối ưu. Đã chứng minh tồn tại một tối ưu chứa điểm tham lam p.

### Vai trò của từng giả thiết

- Đầu phải nhỏ nhất cho `p ≤ r[J]`.
- q nằm trong đoạn I cho `q ≤ p`.
- Đoạn đóng cho phép p bằng một đầu mút.
- Mọi điểm có cùng chi phí một đơn vị nên thay một điểm bằng một điểm không làm tăng mục tiêu.

Nếu các điểm có chi phí khác nhau theo tọa độ, p có thể đắt hơn q. Phép giữ tính phủ vẫn đúng nhưng phần so mục tiêu không còn tự đúng. Nếu đoạn mở ở đầu phải, chọn p có thể không hợp lệ ngay từ đầu.

## 7. Trao đổi sau một tiền tố đã chọn

Giả sử đã có tập điểm tham lam G và còn tồn tại một tối ưu O chứa G. Mọi đoạn đã được G phủ không còn là yêu cầu chưa xử lý.

Chọn đoạn I có đầu phải nhỏ nhất trong các đoạn chưa được G phủ, đặt p = r[I]. Vì O phủ I, nó có một điểm q thuộc I. Điểm q không nằm trong G, bởi I đang chưa được G phủ.

Thay q bằng p:

- Các đoạn đã được G phủ vẫn được phủ nhờ những điểm G giữ nguyên.
- Với các đoạn chưa được G phủ mà trước đó q phủ, đầu phải của chúng không nhỏ hơn p, vì I kết thúc sớm nhất trong tập còn lại.
- Cùng chuỗi bất đẳng thức `l[J] ≤ q ≤ p ≤ r[J]` chứng minh p giữ độ phủ của các đoạn ấy.
- Không tăng số điểm và không xóa điểm nào của G.

Vậy tồn tại một tối ưu chứa `G ∪ {p}`. Đây là bước duy trì của bất biến, không chỉ lặp lại câu “bước đầu đúng nên mọi bước đúng”.

Trong cách cài quét theo đầu phải, đoạn chưa phủ đang gặp đầu tiên chính là đoạn kết thúc sớm nhất còn cần phủ. Những đoạn đã quét đều được phủ; các đoạn về sau có đầu phải không nhỏ hơn nó.

## 8. Từ bất biến tới kết luận tối ưu

Duy trì hai mệnh đề:

```text
Mọi đoạn đã quét đều được tập G phủ.
Tồn tại một phương án tối ưu O chứa toàn bộ G.
```

Ban đầu không có đoạn đã quét và G rỗng, nên cả hai đúng.

Nếu đoạn đã được phủ, không đổi G, hai mệnh đề vẫn đúng. Nếu chưa phủ, thêm p thuộc đoạn ấy; trao đổi ở mục 7 giữ mệnh đề về tối ưu, còn mọi đoạn cũ vẫn được phủ vì không xóa điểm.

Khi quét hết, G là một phương án phủ toàn bộ. Do O tối ưu và chứa G:

```text
|G| ≤ |O| = OPT.
```

Mặt khác, G là phương án hợp lệ, nên theo định nghĩa số điểm tối thiểu:

```text
OPT ≤ |G|.
```

Hai phía cho `|G| = OPT`. Đây là bước nối tính hợp lệ với sự tồn tại một tối ưu mở rộng tiền tố.

Thuật toán quét hữu hạn n đoạn nên dừng. Việc mỗi lần chọn một điểm phủ thêm một đoạn chưa phủ cũng cho thấy không tạo lựa chọn vô ích không gắn với tiến độ.
## 9. Cài đặt C++17 theo đúng các bất biến

```cpp
#include <algorithm>
#include <cstdint>
#include <iostream>
#include <vector>

struct Interval {
    std::int64_t left;
    std::int64_t right;
};

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int n;
    if (!(std::cin >> n)) {
        return 0;
    }

    std::vector<Interval> intervals(n);
    for (auto& interval : intervals) {
        std::cin >> interval.left >> interval.right;
    }

    std::sort(intervals.begin(), intervals.end(),
              [](const Interval& a, const Interval& b) {
                  if (a.right != b.right) {
                      return a.right < b.right;
                  }
                  return a.left < b.left;
              });

    std::vector<std::int64_t> selected;
    for (const auto& interval : intervals) {
        if (selected.empty() || selected.back() < interval.left) {
            selected.push_back(interval.right);
        }
    }

    std::cout << selected.size() << '\n';
    for (std::size_t i = 0; i < selected.size(); ++i) {
        if (i > 0) {
            std::cout << ' ';
        }
        std::cout << selected[i];
    }
    std::cout << '\n';
    return 0;
}
```

### Mỗi chi tiết cần khớp điều gì?

| Chi tiết mã | Căn cứ |
| --- | --- |
| Sắp theo `right` tăng | Đoạn chưa phủ đầu tiên kết thúc sớm nhất |
| Khóa phụ `left` tăng | Tạo thứ tự rõ khi đầu phải bằng, không đổi tiêu chí chính |
| `selected.empty()` | Chưa có điểm thật; không dùng một tọa độ giả bằng 0 |
| `selected.back() < interval.left` | Điểm bằng đầu trái vẫn phủ đoạn đóng |
| Chọn `interval.right` | Điểm nguyên thuộc đoạn và hợp thức hóa bằng trao đổi |
| Không xóa điểm cũ | Giữ phần đã phủ và tiền tố đã được tối ưu chấp nhận |

Nếu hai đoạn có cùng đầu phải, p bằng đầu phải chung nằm trong cả hai khi chúng là các đoạn hợp lệ. Thứ tự phụ không tạo ảnh hưởng xấu tới tính tối ưu; chỉ cần đoạn chưa phủ có đầu phải nhỏ nhất.

Mã dùng dấu `<` nghiêm ngặt trong comparator. Dùng `<=` sẽ khiến một đối tượng được coi là đứng trước chính nó, không đáp ứng hợp đồng của công cụ sắp xếp.

### Tài nguyên

Sắp xếp tốn O(n log n), quét O(n), in tối đa n điểm. Tổng thời gian O(n log n), dữ liệu O(n). Bộ nhớ phụ của sắp cần phân biệt với vùng lưu các đoạn và các điểm đã chọn.

Tọa độ được so trực tiếp, không tính độ dài hoặc hiệu hai tọa độ trong comparator. Kiểu 64 bit dùng trong mã phù hợp cận của bài. Nếu mở rộng sang mục tiêu tổng chi phí hoặc diện tích, phải tính thêm cận biểu thức tương ứng.

Với n = 0, không truy cập `back()` vì kiểm tra rỗng được đánh giá trước theo cơ chế ngắn mạch. Mã in 0 cùng dòng tọa độ rỗng đúng giao diện.

## 10. Một chứng minh khác: cận dưới từ các đoạn chứng kiến

Mỗi lần thuật toán phải chọn điểm mới p, ghi lại đoạn I khiến nó phải chọn. Gọi những đoạn ấy là các đoạn chứng kiến.

Giả sử điểm trước là `p_old`, bằng đầu phải của đoạn chứng kiến trước. Thuật toán chỉ chọn điểm mới khi:

```text
l[I_new] > p_old = r[I_old].
```

Vậy hai đoạn chứng kiến liên tiếp rời nhau, có một khoảng cách nghiêm ngặt theo thứ tự. Suy ra tất cả các đoạn chứng kiến đôi một không giao nhau.

Một điểm không thể đồng thời nằm trong hai đoạn rời nhau. Nếu thuật toán chọn g điểm, có g đoạn chứng kiến và mọi phương án phủ phải dùng ít nhất g điểm:

```text
OPT ≥ g.
```

Mặt khác, thuật toán đã dựng một phương án hợp lệ bằng g điểm, nên `OPT ≤ g`. Do đó `OPT = g`.

### Vì sao đây cũng liên quan tới bất biến?

Sau mỗi lần chọn mới:

```text
Số điểm đã chọn = số đoạn chứng kiến đã ghi.
Những đoạn chứng kiến đôi một rời nhau.
Mọi phương án đầy đủ cần ít nhất số điểm đó.
```

Bất biến cung cấp một cận dưới tăng cùng chi phí thuật toán. Khi hoàn tất, phương án đạt đúng cận dưới, nên tối ưu.

Không cần dùng cả hai chứng minh trong mọi lời giải nộp kèm. Trao đổi giải thích vì sao lựa chọn đầu mút phải an toàn; cận dưới chứng kiến giúp kiểm tra tối ưu từ một góc khác và có thể làm bằng chứng đối chiếu trong lúc học.

### Chú ý ở đoạn chạm nhau

Hai đoạn `[1,2]` và `[2,3]` không rời nhau, vì cùng chứa 2. Chúng có thể được phủ bằng một điểm. Bất đẳng thức tạo đoạn chứng kiến mới phải là `l_new > r_old`, không phải `≥`.

Dấu bằng trong cài đặt và chứng minh cùng đến từ quy ước đoạn đóng. Không thay một dấu ở mã mà giữ bất biến cũ không đổi.

## 11. Vì sao những quy tắc tham lam khác có thể sai?

### 11.1. Chọn đầu trái của đoạn kết thúc sớm nhất

Xét hai đoạn:

```text
[1,2]
[2,3]
```

Chọn đầu trái 1 của đoạn đầu buộc thêm một điểm cho đoạn thứ hai. Chọn đầu phải 2 chỉ cần một điểm cho cả hai.

Nếu muốn thay điểm 2 của tối ưu bằng 1, đoạn thứ hai không còn được phủ. Phép trao đổi giữ tính hợp lệ thất bại vì di chuyển về trái không giữ được điều kiện `l[J] ≤ p` cho mọi đoạn mà điểm cũ phủ.

### 11.2. Sắp đầu trái rồi chọn đầu phải

Xét:

```text
[1,100]
[2,3]
[4,5]
```

Một quy tắc đọc theo đầu trái và chọn đầu phải của đoạn chưa phủ có thể chọn 100, rồi 3, rồi 5, dùng ba điểm. Phương án 3 và 5 chỉ dùng hai điểm.

Cũng không được dùng nguyên kiểm tra `last < l` trong thứ tự này. Sau khi chọn 100, với đoạn `[2,3]`, điều kiện ấy sai nhưng 100 không thuộc đoạn. Bảo đảm `last ≤ r` của thứ tự đầu phải đã mất.

Đây là hai vấn đề khác nhau:

- Quy tắc tham lam mới có thể không tối ưu ngay cả khi kiểm tra phủ đầy đủ.
- Một cài đặt rút gọn vốn dựa vào bất biến của thứ tự cũ còn có thể sai cả tính hợp lệ.

Mỗi thay đổi thứ tự quét cần xem lại cả chứng minh tối ưu lẫn những kiểm tra được rút gọn nhờ thứ tự đó.

### 11.3. Chọn một điểm trông như phủ nhiều đoạn nhất

Đếm số đoạn chứa một điểm có thể tạo một quy tắc hấp dẫn, nhưng mục tiêu chọn ít điểm nhất còn phụ thuộc cách phần còn lại tương tác. Một điểm phủ nhiều ngay lúc đầu chưa tự chứng minh tồn tại tối ưu chứa nó.

Muốn dùng một quy tắc khác, phải xây phép trao đổi hoặc một chứng minh riêng. Không dùng chứng minh đầu mút phải cho một cách chọn theo số lượng khác đại lượng.

Không phải mọi quy tắc chưa được chứng minh đều đã được kết luận sai. Trước hết hãy coi nó là một hướng cần kiểm tra bằng lập luận và ca nhỏ, thay vì đưa vào mã như một định lý.

## 12. Thay đổi đặc tả có thể làm hỏng một phần chứng minh

### Đoạn mở hoặc nửa mở

Với `[l,r)`, điểm r không thuộc đoạn. Chọn r không còn tạo phương án hợp lệ. Nếu các điểm bắt buộc nguyên và đoạn không rỗng theo miền nguyên, có thể xem xét một tọa độ hợp lệ xa nhất về phải, nhưng phải chuyển mô hình và chứng minh theo điều kiện mới.

Một khoảng thực không rỗng chưa chắc chứa số nguyên nếu đề thay đổi cả loại tọa độ. Đọc rõ miền điểm trước khi sửa bằng cách trừ 1.

### Chi phí theo tọa độ

Giả sử chỉ được chọn các điểm 2 và 3, với chi phí lần lượt 1 và 10, cần phủ `[1,3]` và `[2,4]`. Cả hai điểm đều phủ cả hai đoạn, nhưng chọn đầu mút phải nhỏ nhất là 3 có chi phí cao hơn.

Phép trao đổi từ 2 sang 3 giữ độ phủ nhưng tăng chi phí. Chứng minh của bài tối thiểu số điểm không tự giải bài tối thiểu tổng chi phí.

### Giới hạn số lần một điểm được dùng

Nếu một điểm chỉ được phép phục vụ một số đoạn giới hạn, việc thay q bằng p còn phải giữ năng lực phục vụ hoặc phân công. Một lập luận chỉ kiểm tra vị trí nằm trong đoạn là chưa đủ.

### Quy tắc chọn trong các tối ưu

Thuật toán có thể trả một tập tối ưu nhưng chưa chắc nhỏ nhất từ điển hoặc có tổng tọa độ nhỏ nhất trong các tối ưu. Đề thêm tiêu chí ấy cần chứng minh mới cho phần hòa, không chỉ sắp các điểm của tập đã chọn trước khi in.

Phương pháp trao đổi giúp thấy chỗ nào thay đổi: tính hợp lệ, giá trị mục tiêu hay sự tương thích với phần đã cố định. Nhờ vậy, bạn không mở rộng quy tắc vượt quá những điều nó đã được chứng minh.

## 13. Bất biến phải đúng tại vị trí và theo trạng thái thật

Một số phát biểu hữu ích cho ví dụ:

```text
Trước xử lý đoạn kế tiếp:
    Mọi đoạn đã xử lý được phủ.
    Các điểm đã chọn tăng nghiêm ngặt.
    Điểm cuối, nếu có, không vượt đầu phải đoạn hiện tại.
    Tồn tại tối ưu chứa tập điểm đã chọn.
```

Các điểm tăng vì mỗi lần chọn mới có `l > last`, còn điểm mới r thỏa `r ≥ l > last`.

Bất biến thứ ba chỉ đúng nhờ thứ tự đầu phải. Không thể mang nó sang một thứ tự quét tùy ý. Bất biến cuối nói về một tối ưu toàn bộ, không nhất thiết phương án tham lam hiện tại đã phủ hết những đoạn chưa xét.

### Phát biểu quá mạnh

“Mọi đoạn, kể cả chưa quét, đều đã được phủ” không đúng ở giữa thuật toán. “Tập điểm hiện tại đã tối ưu cho toàn bài” cũng chưa đúng trước khi phủ đầy đủ, trừ khi ý nghĩa được định nghĩa khác rất rõ.

### Phát biểu quá yếu

“Tập điểm có số lượng không âm” hoặc “mọi điểm được chọn là một đầu mút” có thể đúng nhưng không đủ suy tối ưu. Cần quan hệ với độ phủ, một tối ưu đối chứng hoặc một cận dưới.

Một bất biến tốt không chỉ dễ đúng. Nó phải khởi tạo được, duy trì được và đủ mạnh để kéo theo kết luận cần thiết khi kết thúc.
## 14. Tạo lời giải chậm độc lập để đối chiếu

Với n nhỏ, có thể thử mọi tập con của các đầu mút phải phân biệt. Trước khi dùng làm tham chiếu, cần giải thích vì sao tập ứng viên hữu hạn ấy đủ.

Lấy một điểm q của một phương án phủ bất kỳ, giả sử nó đang phủ ít nhất một đoạn. Đặt p là đầu mút phải nhỏ nhất trong những đoạn q phủ. Khi đó:

```text
q ≤ p.
Với mọi đoạn J được q phủ: l[J] ≤ q ≤ p ≤ r[J].
```

Dời q sang p không làm mất những đoạn nó đang phủ. Điểm không phủ đoạn nào có thể bỏ. Thực hiện cho mọi điểm cho thấy tồn tại một tối ưu chỉ dùng các đầu mút phải của đầu vào, có thể gộp điểm trùng mà không tăng số lượng.

Vậy trên miền nhỏ, thử các tập con của các đầu mút phải là một nguồn tham chiếu có căn cứ.

### Python minh họa

```python
from itertools import combinations


def minimum_points_reference(intervals):
    candidates = sorted({right for left, right in intervals})

    for count in range(len(candidates) + 1):
        for points in combinations(candidates, count):
            covered = all(
                any(left <= point <= right for point in points)
                for left, right in intervals
            )
            if covered:
                return count

    raise RuntimeError("every valid interval has a right endpoint")
```

Hàm giả sử mọi đoạn hợp lệ, đóng và có đầu mút nguyên. Với đầu vào rỗng, tập điểm rỗng phủ đủ không đoạn nào, nên trả 0.

Có tối đa n tọa độ ứng viên phân biệt và có thể tới `2^n` tập con. Kiểm tra một tập cần xem các đoạn và điểm của nó. Một cận thô là O(n²2^n), phù hợp chỉ với n nhỏ, không phải lời giải cho n = 200000.

Bản tham chiếu thử số lượng tăng dần nên lần đầu tìm được một tập phủ là tối thiểu. Nó không dùng cùng phép quét một điểm mới nhất như bản tham lam, giúp phát hiện việc cài sai dấu hoặc sai thứ tự.

Nếu hai bản lệch, vẫn cần kiểm tra dữ liệu và tham chiếu bằng tính tay. Tên “reference” không tự chứng minh chương trình đúng.

## 15. Kiểm tra phương án không chỉ bằng số lượng

Một bản in đúng số điểm nhưng tọa độ không phủ đủ đoạn vẫn sai. Bộ kiểm tra cần xác nhận:

```text
Số tọa độ khớp số lượng được khai báo.
Các tọa độ nằm trong miền và kiểu dữ liệu được cho phép.
Mọi đoạn đầu vào chứa ít nhất một tọa độ đã chọn.
Số điểm bằng giá trị tối ưu theo nguồn tham chiếu hoặc chứng minh.
```

Nếu đề cho bất kỳ tối ưu, không ép danh sách tọa độ giống mẫu. Với một đoạn `[1,3]`, chọn 1, 2 hoặc 3 đều dùng một điểm và phủ đủ theo đặc tả. Thuật toán tham lam chọn 3, nhưng bộ kiểm tra không được tự biến điều đó thành yêu cầu đầu ra duy nhất.

### Bằng chứng tối ưu có thể kiểm tra riêng

Với ví dụ này, có thể lưu thêm các đoạn chứng kiến trong bản cục bộ:

- Có g điểm phủ đầy đủ mọi đoạn.
- Có g đoạn đầu vào đôi một rời nhau.

Phần đầu cho một phương án có g điểm; phần sau cho cận dưới g điểm. Hai bằng chứng kết hợp xác nhận giá trị tối ưu mà không cần liệt kê mọi tập con trên dữ liệu lớn.

Bộ kiểm tra phải xác nhận các đoạn chứng kiến thật sự thuộc đầu vào và đôi một rời nhau theo quy ước đóng. Chỉ in một con số g hoặc gọi một danh sách là “chứng kiến” không đủ.

Đây là công cụ học và kiểm thử, không phải một phần phải in trong bản nộp nếu giao diện chỉ yêu cầu các điểm. Giữ thông tin chẩn đoán ngoài luồng đáp án hoặc chỉ bật cục bộ.

## 16. Các ca biên xuất phát từ chứng minh

Mỗi hàng là một ca riêng:

| Các đoạn | Số điểm tối thiểu | Điều được kiểm tra |
| --- | --- | --- |
| Không có đoạn | 0 | Khởi tạo và tập rỗng |
| `[2,2]` | 1 | Đoạn một điểm, đầu mút được tính |
| `[1,2]`, `[2,3]` | 1 | Dấu bằng ở điểm chạm |
| `[1,2]`, `[3,4]` | 2 | Đoạn chứng kiến rời nhau |
| `[1,10]`, `[2,3]`, `[4,5]` | 2 | Đầu trái không phải thứ tự quét an toàn cho mã rút gọn |
| `[1,5]`, `[2,5]`, `[5,5]` | 1 | Nhiều đoạn cùng đầu phải |
| `[-5,-3]`, `[-4,-2]` | 1 | Không dùng tọa độ giả 0 như một điểm đã chọn |
| `[1,3]` lặp nhiều lần | 1 | Đoạn trùng không cần điểm mới riêng |
| `[0,0]`, `[1,1]`, `[2,2]` | 3 | Mỗi đoạn đơn điểm tạo một yêu cầu độc lập |

Với `[-5,-3]`, `[-4,-2]`, chọn -3 phủ cả hai. Một khởi tạo `last = 0` rồi chỉ kiểm tra last < l có thể sai ngay vì last không phải một điểm thật và cũng không nằm trước mọi tọa độ hợp lệ.

Với `[1,10]`, `[2,3]`, `[4,5]`, thứ tự đầu phải chọn 3 rồi 5. Nếu chương trình chọn 10 ngay đầu, xem lại khóa sắp; nếu nói 10 phủ `[2,3]`, xem lại bất biến kiểm tra điểm cuối.

### Các ca lớn cho tài nguyên

- Nhiều đoạn rời nhau: số điểm và đầu ra có thể đạt n.
- Nhiều đoạn cùng một đầu phải: phần quét không nên thêm điểm thừa.
- Nhiều đoạn lồng nhau và dữ liệu nhập theo thứ tự bất lợi: kiểm tra sắp đúng.
- Tọa độ gần hai cận: kiểm tra kiểu và không dùng hiệu tọa độ hẹp trong comparator.

Chạy xong dữ liệu lớn chưa tự chứng minh đúng. Giữ các ca tính tay và đối chiếu nhỏ, rồi dùng ca lớn để kiểm tra lượng công việc, bộ nhớ và đầu ra.

## 17. Kiểm tra từng bước bằng bất biến

Trong một bản cục bộ trên dữ liệu nhỏ, có thể sau mỗi đoạn đã xử lý kiểm tra trực tiếp:

```text
Mỗi đoạn đã quét chứa ít nhất một điểm selected.
Các điểm selected tăng nghiêm ngặt.
Mỗi đoạn chứng kiến mới bắt đầu sau điểm chứng kiến trước.
```

Những kiểm tra này có thể tốn hơn bản chính vì phải quét lại nhiều đoạn và điểm. Chỉ dùng để tìm lỗi, không dùng số đo của bản kiểm tra đắt làm thời gian đại diện cho bản nộp.

Bất biến “tồn tại tối ưu chứa selected” không dễ kiểm tra trực tiếp trên dữ liệu lớn. Trên n nhỏ, có thể dùng vét cạn để tìm số điểm bổ sung ít nhất hoặc duyệt những tối ưu có chứa phần đã cố định. Nhưng cốt lõi vẫn là chứng minh trao đổi tổng quát, không phải kiểm tra hữu hạn.

Nếu một kiểm tra thất bại, xác định nó thuộc lớp nào:

- Phủ sai: có thể do thứ tự, kiểm tra biên hoặc không thêm đúng điểm.
- Tập điểm không tăng: có thể đã đổi quy tắc hoặc trạng thái không khớp giả thiết.
- Đoạn chứng kiến giao nhau: xem dấu bằng hoặc lý do tạo điểm mới.
- Điểm bằng tham chiếu nhưng phương án sai: bộ kiểm tra trước đó có thể chỉ so số lượng.

Dừng tại ca đầu, lưu đầu vào và trạng thái trước, sau bước sai. Tìm chỗ đầu tiên làm mệnh đề không còn đúng sẽ hữu ích hơn việc chỉ nhìn số điểm cuối.

## 18. Cách viết một chứng minh ngắn nhưng đủ mắt xích

Có thể rút chứng minh ví dụ thành các đoạn:

> Xét đoạn chưa phủ có đầu phải p nhỏ nhất. Mọi phương án tối ưu mở rộng các điểm đã chọn phải có một điểm q trong đoạn này. Với mọi đoạn chưa phủ mà q phủ, đầu trái không vượt q và đầu phải không nhỏ hơn p, nên thay q bằng p vẫn phủ các đoạn đó. Những đoạn đã phủ vẫn được các điểm cũ giữ, và số điểm không tăng; vì vậy tồn tại một tối ưu chứa thêm p.

> Ban đầu tập chọn rỗng tương thích với một tối ưu. Mỗi lần thêm điểm, phép trao đổi duy trì sự tồn tại một tối ưu chứa toàn tập đã chọn; các đoạn đã quét luôn được phủ. Khi kết thúc, tập chọn phủ toàn bài và là tập con của một tối ưu, nên số điểm vừa không lớn hơn vừa không nhỏ hơn OPT. Do đó thuật toán tối ưu.

Phần còn lại nêu sắp theo đầu phải, kiểm tra điểm cuối và tài nguyên. Không cần kể cú pháp mọi câu lệnh trong chứng minh.

Những từ như “rõ ràng”, “luôn tốt nhất” hoặc “dành nhiều cơ hội” không thay chuỗi bất đẳng thức. Nếu bước đổi q sang p là chỗ cốt lõi, hãy giữ nó trong bản giải thích dù muốn viết ngắn.

## 19. Quy trình chứng minh tham lam ở bài mới

1. Ghi đúng mục tiêu và mọi điều kiện hợp lệ.
2. Nêu lựa chọn tham lam trong một tập ứng viên xác định.
3. Lấy một tối ưu tương thích phần đã cố định, không tự giả định nó giống tham lam.
4. Chọn phần sẽ thay và mô tả phương án sau đổi.
5. Kiểm tra riêng tính hợp lệ và giá trị mục tiêu.
6. Kiểm tra các lựa chọn cũ có được giữ không.
7. Đặt bất biến phù hợp, chứng minh khởi tạo, duy trì và kết thúc.
8. Tìm một cận dưới hoặc chứng minh độc lập nếu hữu ích.
9. Đối chiếu từng giả thiết với dòng đặc tả và từng bước mã.
10. Tạo ca biên cho dấu bằng, giá trị trùng và những điều kiện vừa được dùng.

Nếu không tìm được phép trao đổi, quy tắc có thể sai hoặc cần một phương pháp chứng minh khác. Thử các ca nhỏ và phản ví dụ là bước nghiên cứu hữu ích, không phải lý do để mặc định một heuristic đúng sau nhiều lần chạy khớp.

Nếu phép đổi làm hỏng tính hợp lệ, tìm ràng buộc đang xung đột. Nếu giữ hợp lệ nhưng tăng chi phí, xem lại đại lượng ưu tiên. Nếu chỉ làm được bước đầu, xem phần đã cố định có thật sự không bị tác động ở những bước sau không.

## 20. Bài tập tự kiểm tra

### Đề bài

**Bài 1 — Mục tiêu trao đổi.** Khi chọn một điểm p, cần chứng minh mọi tối ưu đều chứa p hay chỉ cần tồn tại một tối ưu chứa p? Vì sao mức kết luận thứ hai đủ cho việc cố định lựa chọn?

**Bài 2 — Bất đẳng thức.** I kết thúc sớm nhất tại p, tối ưu dùng q trong I. Với đoạn J được q phủ, hãy viết chuỗi bất đẳng thức chứng minh p cũng thuộc J. Mỗi phần đến từ giả thiết nào?

**Bài 3 — Phần đã cố định.** Sau một số bước có tập điểm G, vì sao điểm q được chọn để thay không nằm trong G nếu I đang chưa được G phủ? Vì sao những đoạn đã được G phủ không bị ảnh hưởng?

**Bài 4 — Kết thúc.** Giả sử G đã phủ toàn bộ và tồn tại một tối ưu O chứa G. Viết hai bất đẳng thức về số lượng để suy `|G| = OPT`. Chỉ biết G là tập con của O đã đủ nếu chưa phủ hết chưa?

**Bài 5 — Điểm chạm.** Với `[1,2]`, `[2,3]`, chọn mấy điểm là tối thiểu? Nếu mã thêm điểm khi `last <= left`, nó sai ở quy tắc nào?

**Bài 6 — Thứ tự quét.** Sau khi chọn 100 từ `[1,100]`, mã dùng `last < l` để kiểm tra `[2,3]` nói rằng đã phủ. Bất biến nào của thứ tự đầu phải đã bị mất? Kiểm tra đầy đủ điểm trong đoạn có làm quy tắc sắp đầu trái tự tối ưu không?

**Bài 7 — Cận dưới.** Mỗi lần tạo điểm mới, đoạn chứng kiến có đầu trái lớn hơn đầu phải đoạn chứng kiến trước. Vì sao g đoạn như vậy buộc mọi phương án dùng ít nhất g điểm?

**Bài 8 — Biến thể chi phí.** Nếu điểm 2 có chi phí 1, điểm 3 có chi phí 10, cả hai đều phủ những đoạn cần xét, phép thay 2 bằng 3 giữ tính phủ nhưng chưa chứng minh điều gì về mục tiêu mới?

**Bài 9 — Kiểm tra đầu ra.** Một chương trình in đúng số lượng 2 nhưng hai tọa độ không phủ đủ. Có thể chấp nhận chỉ vì trùng giá trị tham chiếu không? Ngược lại, một tập tối ưu khác mẫu có nhất thiết sai không?

**Bài 10 — Nguồn chậm.** Vì sao có thể thử các tập con của đầu mút phải trên miền nhỏ? Dời một điểm q sang đầu phải nhỏ nhất của những đoạn nó đang phủ giữ tính hợp lệ bằng lập luận nào?

### Gợi ý tự đối chiếu

1. Chỉ cần tồn tại một tối ưu chứa p. Phép trao đổi cho một tối ưu tương thích lựa chọn mới, để các bước tiếp theo vẫn có cơ hội hoàn tất ở giá trị tối ưu.
2. `l[J] ≤ q ≤ p ≤ r[J]`. q thuộc J cho bất đẳng thức đầu, q thuộc I cho q ≤ p, còn I có đầu phải nhỏ nhất cho p ≤ r[J].
3. Nếu q nằm trong G và trong I, I đã được phủ, mâu thuẫn. Các điểm G được giữ nguyên, nên độ phủ của những đoạn cũ không mất dù q được đổi.
4. Vì O chứa G, `|G| ≤ |O| = OPT`. Vì G là phương án đầy đủ hợp lệ, `OPT ≤ |G|`. Chưa phủ hết thì bất đẳng thức thứ hai không có cùng căn cứ.
5. Một điểm 2 phủ cả hai. Điểm bằng đầu trái vẫn thuộc đoạn đóng, nên chỉ cần thêm khi last < left, dưới bất biến last không vượt đầu phải.
6. Không còn biết last ≤ r hiện tại. Kiểm tra đầy đủ có thể sửa tính phủ nhưng không bảo đảm tối ưu của quy tắc mới; ca `[1,100]`, `[2,3]`, `[4,5]` vẫn có thể làm nó dùng thừa điểm.
7. Các đoạn đôi một rời nhau, một điểm không thể nằm trong hai đoạn. Mỗi đoạn cần một điểm riêng, tạo cận dưới g.
8. Chưa chứng minh chi phí không tăng. Trao đổi của bài đếm điểm giữ số lượng, không tự giữ tổng chi phí khác nhau theo tọa độ.
9. Không chấp nhận vì còn thiếu tính hợp lệ. Tập khác mẫu có thể đúng nếu phủ đủ và có số điểm tối thiểu, khi đề cho bất kỳ tối ưu.
10. Mọi đoạn q phủ có đầu trái ≤ q, còn đầu phải ≥ p và q ≤ p. Dời sang p giữ điểm trong mọi đoạn ấy và không tăng số lượng, nên tồn tại tối ưu trong tập ứng viên hữu hạn.

Trao đổi chỉ ra vì sao một lựa chọn cục bộ có thể thuộc một tối ưu; bất biến giữ kết luận ấy qua toàn bộ chuỗi lựa chọn. Hãy kiểm tra tính hợp lệ, mục tiêu và phần đã cố định riêng biệt, rồi nối trạng thái cuối với giá trị tối ưu. Một chứng minh cụ thể như vậy giúp chọn thuật toán, cài đúng các điều kiện biên và tạo test có mục tiêu trước khi nộp.