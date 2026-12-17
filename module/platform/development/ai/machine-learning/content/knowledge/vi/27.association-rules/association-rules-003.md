# Frequent itemset mining với Apriori

## Mục tiêu học tập

Trong dữ liệu giao dịch, một giỏ hàng thường chứa nhiều mặt hàng. Ta muốn tìm những nhóm mặt hàng thường xuất hiện cùng nhau, chẳng hạn khách hàng mua cà phê thường mua thêm sữa. Bài toán này được gọi là khai phá tập mục phổ biến (frequent itemset mining). Thuật toán **Apriori** tìm các tập mục xuất hiện đủ thường xuyên bằng cách tận dụng một tính chất quan trọng: nếu một tập mục là phổ biến thì mọi tập con của nó cũng phải phổ biến.

Sau bài học, bạn có thể:

1. Biểu diễn dữ liệu giao dịch thành các tập mục và xác định support.
2. Phân biệt item, itemset, frequent itemset và association rule.
3. Giải thích tính chất Apriori (downward closure/anti-monotonicity).
4. Thực hiện candidate generation, pruning và đếm support theo từng mức.
5. Tính confidence, lift, leverage và conviction cho một luật kết hợp.
6. Phân biệt tập mục phổ biến với luật kết hợp có ý nghĩa.
7. Cài đặt Apriori cơ bản bằng Python và sử dụng thư viện mlxtend.
8. Chọn ngưỡng support/confidence hợp lý, đánh giá luật và tránh diễn giải tương quan thành quan hệ nhân quả.

Bài thuộc chương **Luật kết hợp** trong module **AI_MACHINE_LEARNING**. Khai phá luật kết hợp là một phương pháp học không giám sát, thường dùng để khám phá các mẫu đồng xuất hiện trong dữ liệu. Kết quả có thể hỗ trợ phân tích giỏ hàng, gợi ý sản phẩm, bố trí hàng hóa hoặc khám phá các sự kiện thường đi cùng nhau.

## 1. Bài toán frequent itemset mining

### 1.1. Giao dịch và tập mục

Giả sử cửa hàng ghi nhận mỗi giỏ hàng như một giao dịch. Một giao dịch là tập các mục (items), ví dụ:

\[
T_1=\{\text{Bread},\text{Milk}\}
\]

\[
T_2=\{\text{Bread},\text{Diaper},\text{Beer}\}.
\]

Một cơ sở dữ liệu giao dịch gồm N giao dịch:

\[
D=\{T_1,T_2,\ldots,T_N\}.
\]

Một **itemset** X là tập gồm một hoặc nhiều mục. Ví dụ:

- {Bread}: itemset một phần tử.
- {Bread, Milk}: itemset hai phần tử.
- {Bread, Milk, Diaper}: itemset ba phần tử.

Một itemset xuất hiện trong giao dịch T nếu mọi mục của nó đều thuộc T. Ký hiệu X ⊆ T.

### 1.2. Support count và support

**Support count** của itemset X là số giao dịch chứa tất cả các mục trong X:

\[
\boxed{
\operatorname{count}(X)=
|\{T\in D:X\subseteq T\}|.
}
\]

**Support** là tỷ lệ giao dịch chứa X:

\[
\boxed{
\operatorname{support}(X)=
\frac{\operatorname{count}(X)}{N}.
}
\]

Ví dụ, nếu 30 trong 100 giỏ hàng chứa cả Bread và Milk thì:

\[
\operatorname{support}(\{\text{Bread, Milk}\})
=\frac{30}{100}=0{,}30.
\]

Điều đó có nghĩa 30% giao dịch có cả hai mặt hàng. Support không đo xác suất mua Milk khi đã mua Bread; đó là confidence của một luật có hướng.

### 1.3. Frequent itemset

Một itemset được xem là **phổ biến (frequent)** nếu support của nó đạt ít nhất ngưỡng tối thiểu min_support:

\[
\boxed{
\operatorname{support}(X)\ge \text{min\_support}.
}
\]

Có thể dùng support dạng tỷ lệ hoặc support count. Nếu có N giao dịch và ngưỡng tỷ lệ s, số lần xuất hiện tối thiểu tương ứng là:

\[
\boxed{
\text{min\_count}=\lceil sN\rceil.
}
\]

Ví dụ, với N=250 và min_support=0,04, một itemset phải xuất hiện ít nhất 10 giao dịch.

Mục tiêu của Apriori là tìm tất cả frequent itemsets theo ngưỡng đã chọn. Sau đó, ta có thể sinh luật kết hợp từ những tập mục phổ biến có ít nhất hai phần tử.

## 2. Tính chất Apriori: tập con của tập phổ biến cũng phổ biến

Tính chất nền tảng của Apriori còn gọi là **downward closure** hoặc **anti-monotonicity của support**:

\[
\boxed{
A\subseteq B
\Rightarrow
\operatorname{support}(A)\ge
\operatorname{support}(B).
}
\]

Nói cách khác, thêm mục vào một itemset không thể làm số giao dịch chứa toàn bộ itemset tăng lên. Vì vậy:

- Nếu một itemset phổ biến thì tất cả tập con của nó cũng phổ biến.
- Nếu một itemset không phổ biến thì mọi tập cha chứa nó đều không phổ biến.

### 2.1. Ví dụ trực giác

Nếu chỉ 12% giao dịch chứa đồng thời Bread, Milk và Diaper, thì tỷ lệ giao dịch chứa cả Bread và Milk không thể thấp hơn 12%, vì mọi giao dịch có cả ba mục chắc chắn cũng có Bread và Milk.

Ngược lại, nếu {Bread, Beer} chỉ xuất hiện trong 2% giao dịch trong khi ngưỡng là 5%, thì không cần kiểm tra {Bread, Beer, Milk}, {Bread, Beer, Diaper} hay bất kỳ tập lớn hơn nào chứa cả Bread và Beer. Các tập cha đó chắc chắn cũng có support không quá 2%.

### 2.2. Vì sao tính chất này giúp tăng tốc?

Nếu không có tính chất Apriori, thuật toán có thể phải kiểm tra mọi tập con khác rỗng của tập mục. Với M mục, số tập con có thể lên tới:

\[
2^M-1.
\]

Apriori loại bỏ sớm những ứng viên chứa tập con không phổ biến. Điều này có thể giảm mạnh số itemset phải đếm support, đặc biệt khi ngưỡng support đủ chọn lọc.

Tuy vậy, số ứng viên vẫn có thể rất lớn khi dữ liệu dày đặc hoặc min_support quá thấp. Apriori không loại bỏ được độ phức tạp tổ hợp trong mọi trường hợp.

## 3. Quy trình Apriori theo từng mức

Apriori xây dựng frequent itemsets theo kích thước tăng dần:

- L1: tập các itemset phổ biến có một mục.
- L2: tập các itemset phổ biến có hai mục.
- L3: tập các itemset phổ biến có ba mục.
- ...

Ở mức k, thuật toán tạo ứng viên Ck từ L(k−1), loại ứng viên có tập con không phổ biến, rồi đếm support để giữ lại Lk.

### 3.1. Bước 1 — Tìm L1

Đếm số giao dịch chứa từng mục riêng lẻ. Mục nào có support đạt min_support được giữ lại trong L1.

### 3.2. Bước 2 — Sinh ứng viên Ck

Từ các frequent itemsets có k−1 mục, ghép các tập có thể tạo ra một ứng viên k mục. Đây là bước **join**.

Ví dụ, nếu:

\[
L_2=\{
\{A,B\},\{A,C\},\{B,C\}
\}
\]

thì ứng viên ba mục {A,B,C} có thể được tạo vì các cặp con tương ứng đều phổ biến.

Trong cài đặt, các mục thường được sắp theo một thứ tự cố định để ghép ứng viên có tính nhất quán. Hai tập (k−1) mục chỉ được ghép khi hợp của chúng có đúng k mục.

### 3.3. Bước 3 — Prune ứng viên

Với mỗi ứng viên C có k mục, kiểm tra mọi tập con có k−1 mục. Nếu có ít nhất một tập con không thuộc L(k−1), loại C ngay mà không cần quét cơ sở dữ liệu để đếm support.

Ví dụ, muốn giữ {A,B,C}, cả {A,B}, {A,C} và {B,C} phải phổ biến. Nếu {A,C} không phổ biến thì {A,B,C} chắc chắn không phổ biến.

### 3.4. Bước 4 — Đếm support và tạo Lk

Với mỗi ứng viên còn lại, đếm số giao dịch chứa toàn bộ mục của ứng viên. Giữ những ứng viên có support đạt ngưỡng:

\[
L_k=\{X\in C_k:
\operatorname{support}(X)\ge \text{min\_support}\}.
\]

### 3.5. Bước 5 — Dừng

Nếu Lk rỗng, không thể có tập phổ biến lớn hơn vì mọi tập lớn hơn đều chứa một tập con k mục không phổ biến. Thuật toán dừng.

Quy trình tổng quát:

1. Tìm L1.
2. Đặt k=2.
3. Sinh Ck từ L(k−1).
4. Prune ứng viên có tập con không phổ biến.
5. Đếm support và thu Lk.
6. Tăng k và lặp lại khi Lk còn phần tử.

## 4. Ví dụ tính Apriori từng bước

Xét năm giao dịch của một cửa hàng:

| Giao dịch | Các mặt hàng |
| --- | --- |
| T1 | Bread, Milk |
| T2 | Bread, Diaper, Beer, Eggs |
| T3 | Milk, Diaper, Beer, Cola |
| T4 | Bread, Milk, Diaper, Beer |
| T5 | Bread, Milk, Diaper, Cola |

Chọn min_support = 0,6. Vì có 5 giao dịch, min_count = ceil(0,6 × 5) = 3.

### 4.1. Tìm L1

Đếm từng mặt hàng:

| Item | Support count | Support | Frequent? |
| --- | ---: | ---: | --- |
| Bread | 4 | 0,80 | Có |
| Milk | 4 | 0,80 | Có |
| Diaper | 4 | 0,80 | Có |
| Beer | 3 | 0,60 | Có |
| Eggs | 1 | 0,20 | Không |
| Cola | 2 | 0,40 | Không |

Vậy:

\[
L_1=\{\text{Bread, Milk, Diaper, Beer}\}.
\]

Eggs và Cola bị loại. Các ứng viên ở mức tiếp theo chỉ được tạo từ các mục thuộc L1.

### 4.2. Sinh và đếm C2

Tạo mọi cặp từ bốn mục phổ biến:

| Ứng viên | Giao dịch chứa ứng viên | Count | Support | Kết quả |
| --- | --- | ---: | ---: | --- |
| {Bread, Milk} | T1, T4, T5 | 3 | 0,60 | Giữ |
| {Bread, Diaper} | T2, T4, T5 | 3 | 0,60 | Giữ |
| {Bread, Beer} | T2, T4 | 2 | 0,40 | Loại |
| {Milk, Diaper} | T3, T4, T5 | 3 | 0,60 | Giữ |
| {Milk, Beer} | T3, T4 | 2 | 0,40 | Loại |
| {Diaper, Beer} | T2, T3, T4 | 3 | 0,60 | Giữ |

Do đó:

\[
L_2=
\{
\{Bread,Milk\},
\{Bread,Diaper\},
\{Milk,Diaper\},
\{Diaper,Beer\}
\}.
\]

### 4.3. Sinh ứng viên C3 và prune

Một ứng viên ba mục chỉ có thể được giữ nếu cả ba cặp con của nó đều thuộc L2.

Xét {Bread, Milk, Diaper}:

- {Bread, Milk} thuộc L2.
- {Bread, Diaper} thuộc L2.
- {Milk, Diaper} thuộc L2.

Ứng viên vượt qua bước prune. Đếm support: chỉ T4 và T5 chứa đồng thời cả ba mặt hàng, nên count=2, support=0,4. Ứng viên bị loại vì thấp hơn min_support=0,6.

Các ứng viên {Bread, Diaper, Beer} và {Milk, Diaper, Beer} bị prune ngay vì lần lượt chứa cặp {Bread, Beer} và {Milk, Beer}, vốn không thuộc L2.

Không còn frequent itemset ba mục:

\[
L_3=\varnothing.
\]

Thuật toán dừng. Tất cả frequent itemsets của ví dụ là L1 và L2.

Ví dụ minh họa hai loại loại bỏ khác nhau:

- **Prune trước khi đếm:** ứng viên có tập con không phổ biến.
- **Loại sau khi đếm:** ứng viên vượt qua prune nhưng support thực tế chưa đạt ngưỡng.

## 5. Từ frequent itemset đến association rule

Frequent itemset cho biết một nhóm mục thường xuất hiện cùng nhau. Luật kết hợp thêm hướng điều kiện:

\[
\boxed{A\rightarrow B}
\]

Trong đó A và B là hai tập mục không rỗng, không giao nhau. Luật diễn giải: trong các giao dịch chứa A, có bao nhiêu tỷ lệ cũng chứa B?

Một luật có thể được sinh từ itemset F bằng cách chia F thành hai phần:

\[
A\cup B=F,\qquad A\cap B=\varnothing.
\]

Ví dụ, từ frequent itemset {Diaper, Beer}, ta sinh:

- Diaper → Beer.
- Beer → Diaper.

Hai luật có cùng support của tập hợp nhưng confidence khác nhau vì mẫu số khác nhau.

### 5.1. Support của luật

Support của luật A → B là support của hợp A ∪ B:

\[
\boxed{
\operatorname{support}(A\rightarrow B)
=\operatorname{support}(A\cup B).
}
\]

Support đo mức phổ biến của toàn bộ tổ hợp trong cơ sở dữ liệu.

### 5.2. Confidence

Confidence là xác suất có điều kiện thực nghiệm:

\[
\boxed{
\operatorname{confidence}(A\rightarrow B)
=\frac{\operatorname{support}(A\cup B)}
{\operatorname{support}(A)}.
}
\]

Ví dụ, nếu 40% giao dịch có Diaper và 30% có cả Diaper lẫn Beer:

\[
\operatorname{confidence}(\text{Diaper}\rightarrow\text{Beer})
=\frac{0,30}{0,40}=0,75.
\]

Nghĩa là 75% giao dịch có Diaper cũng có Beer. Confidence không cho biết mối liên hệ mạnh hơn mức nền của Beer hay không; cần thêm lift.

### 5.3. Lift

Lift so sánh confidence với tỷ lệ xuất hiện nền của B:

\[
\boxed{
\operatorname{lift}(A\rightarrow B)
=\frac{\operatorname{confidence}(A\rightarrow B)}
{\operatorname{support}(B)}
=\frac{\operatorname{support}(A\cup B)}
{\operatorname{support}(A)\operatorname{support}(B)}.
}
\]

Diễn giải:

- Lift > 1: A và B đồng xuất hiện nhiều hơn mức kỳ vọng nếu chúng độc lập theo support biên.
- Lift = 1: mức đồng xuất hiện tương ứng với độc lập theo các xác suất biên thực nghiệm.
- Lift < 1: A và B đồng xuất hiện ít hơn mức kỳ vọng độc lập.

Lift không phải bằng chứng nhân quả và cũng không tự cho biết lợi ích kinh doanh. Cần xem support, cỡ mẫu, thời gian và bối cảnh.

### 5.4. Leverage

Leverage đo chênh lệch giữa support quan sát được và support kỳ vọng nếu A, B độc lập:

\[
\boxed{
\operatorname{leverage}(A\rightarrow B)
=\operatorname{support}(A\cup B)
-\operatorname{support}(A)\operatorname{support}(B).
}
\]

Leverage bằng 0 khi support kết hợp bằng tích support biên. Giá trị dương biểu thị mức đồng xuất hiện vượt kỳ vọng độc lập; giá trị âm biểu thị thấp hơn kỳ vọng.

Khác với lift, leverage được biểu diễn trên thang chênh lệch tỷ lệ nên phản ánh quy mô tuyệt đối của phần đồng xuất hiện vượt kỳ vọng.

### 5.5. Conviction

Conviction là một chỉ số khác xét mức độ A xuất hiện mà không có B so với kỳ vọng theo support của B:

\[
\boxed{
\operatorname{conviction}(A\rightarrow B)
=\frac{1-\operatorname{support}(B)}
{1-\operatorname{confidence}(A\rightarrow B)}.
}
\]

Conviction gần 1 thường tương ứng với mức độc lập theo công thức này; giá trị lớn hơn 1 biểu thị luật có ít trường hợp A xảy ra mà không có B hơn kỳ vọng. Nếu confidence bằng 1, conviction có thể được xem là vô hạn theo quy ước.

Các metric bổ sung góc nhìn cho nhau. Không nên chọn luật chỉ dựa trên một chỉ số.

## 6. Tính metric cho ví dụ cửa hàng

Trong dữ liệu năm giao dịch:

- Diaper xuất hiện ở T2, T3, T4, T5: support(Diaper)=4/5=0,8.
- Beer xuất hiện ở T2, T3, T4: support(Beer)=3/5=0,6.
- Cả Diaper và Beer xuất hiện ở T2, T3, T4: support(Diaper, Beer)=3/5=0,6.

Luật Diaper → Beer:

\[
\operatorname{confidence}
=\frac{0,6}{0,8}=0,75.
\]

\[
\operatorname{lift}
=\frac{0,75}{0,6}=1,25.
\]

\[
\operatorname{leverage}
=0,6-(0,8\times0,6)=0,12.
\]

\[
\operatorname{conviction}
=\frac{1-0,6}{1-0,75}=1,6.
\]

Luật Beer → Diaper:

\[
\operatorname{confidence}
=\frac{0,6}{0,6}=1.
\]

\[
\operatorname{lift}
=\frac{1}{0,8}=1,25.
\]

Hai luật có cùng support và lift nhưng confidence khác nhau. Điều này cho thấy luật kết hợp có hướng: Beer luôn đi cùng Diaper trong mẫu nhỏ này, nhưng không phải mọi giao dịch có Diaper đều có Beer.

Để đối chiếu, Bread và Milk có support kết hợp 3/5=0,6; support mỗi mặt hàng là 0,8:

\[
\operatorname{confidence}(\text{Bread}\rightarrow\text{Milk})
=\frac{0,6}{0,8}=0,75,
\qquad
\operatorname{lift}=\frac{0,75}{0,8}=0,9375.
\]

Luật Bread → Milk có support và confidence khá cao nhưng lift nhỏ hơn 1. Đây là ví dụ cho thấy confidence cao một phần có thể do mặt hàng ở vế phải vốn phổ biến; cần so sánh với support nền.

## 7. Sinh luật từ frequent itemsets

Với frequent itemset F có k mục, ta có thể tạo mọi cách chia thành A và B không rỗng:

\[
2^k-2
\]

luật có hướng tiềm năng, vì mỗi mục con khác rỗng và khác F có thể làm vế trái A; phần còn lại là B.

Sau đó tính confidence và giữ luật đạt min_confidence:

\[
\operatorname{confidence}(A\rightarrow B)
\ge \text{min\_confidence}.
\]

Support của luật đã được bảo đảm bởi frequent itemset F nếu F thuộc danh sách phổ biến. Confidence là bộ lọc bổ sung, không thay thế min_support.

### 7.1. Prune khi sinh luật

Apriori cũng có thể tận dụng tính chất đơn điệu của confidence theo kích thước vế phải khi giữ nguyên itemset F:

- Nếu luật A → H không đạt min_confidence, thì luật A' → H' với H' là tập lớn hơn chứa H và A' = F \ H' cũng không thể có confidence cao hơn.
- Vì support(F) cố định, mở rộng vế phải làm vế trái nhỏ đi; support của vế trái không giảm, nên confidence không tăng.

Do đó, các tập consequent thất bại có thể được dùng để prune những consequent lớn hơn. Đây là cách sinh luật theo mức để tránh liệt kê mọi luật trong itemset lớn.

## 8. Cài đặt Apriori cơ bản bằng Python

Đoạn mã sau minh họa candidate generation, pruning và đếm support. Dữ liệu giao dịch được biểu diễn bằng danh sách các tập hợp; mỗi giao dịch chỉ chứa một lần mỗi item.

### 8.1. Hàm Apriori

```python
from itertools import combinations
from math import ceil


def apriori(transactions, min_support):
    if not 0 < min_support <= 1:
        raise ValueError("min_support phải nằm trong (0, 1].")

    transactions = [set(row) for row in transactions]
    n_transactions = len(transactions)
    if n_transactions == 0:
        raise ValueError("Cần ít nhất một giao dịch.")

    # Trừ sai số rất nhỏ để tránh ceil nhầm do biểu diễn số thực.
    min_count = ceil(min_support * n_transactions - 1e-12)
    all_items = sorted(set().union(*transactions))

    current = {frozenset([item]) for item in all_items}
    support_data = {}
    frequent_levels = []

    # Tìm L1.
    level = set()
    for candidate in current:
        count = sum(candidate.issubset(t) for t in transactions)
        support_data[candidate] = count / n_transactions
        if count >= min_count:
            level.add(candidate)

    if not level:
        return frequent_levels, support_data

    frequent_levels.append(level)
    current = level
    k = 2

    while current:
        previous = sorted(
            current,
            key=lambda itemset: tuple(sorted(itemset)),
        )
        candidates = set()

        # Join: hợp của hai tập (k-1) mục phải có đúng k mục.
        for i in range(len(previous)):
            for j in range(i + 1, len(previous)):
                candidate = previous[i] | previous[j]
                if len(candidate) != k:
                    continue

                # Prune: mọi tập con (k-1) mục phải thuộc L(k-1).
                all_subsets_frequent = all(
                    frozenset(subset) in current
                    for subset in combinations(candidate, k - 1)
                )
                if all_subsets_frequent:
                    candidates.add(candidate)

        if not candidates:
            break

        next_level = set()
        for candidate in candidates:
            count = sum(
                candidate.issubset(t)
                for t in transactions
            )
            support_data[candidate] = count / n_transactions
            if count >= min_count:
                next_level.add(candidate)

        if not next_level:
            break

        frequent_levels.append(next_level)
        current = next_level
        k += 1

    return frequent_levels, support_data


transactions = [
    {"Bread", "Milk"},
    {"Bread", "Diaper", "Beer", "Eggs"},
    {"Milk", "Diaper", "Beer", "Cola"},
    {"Bread", "Milk", "Diaper", "Beer"},
    {"Bread", "Milk", "Diaper", "Cola"},
]

levels, supports = apriori(transactions, min_support=0.6)

for k, level in enumerate(levels, start=1):
    print(f"L{k}:")
    for itemset in sorted(level, key=lambda x: sorted(x)):
        print(
            sorted(itemset),
            "support =", round(supports[itemset], 3),
        )
```

Kết quả mong đợi:

- L1 gồm Bread, Milk, Diaper và Beer.
- L2 gồm {Bread, Milk}, {Bread, Diaper}, {Milk, Diaper} và {Diaper, Beer}.
- Không có L3 ở ngưỡng support 0,6.

Trong cài đặt này, support_data lưu support của cả ứng viên đã được đếm, kể cả ứng viên không phổ biến. frequent_levels chỉ chứa các itemset đạt ngưỡng. Với dữ liệu lớn, cách đếm bằng cách quét từng giao dịch cho từng ứng viên còn tốn kém; đây là bản minh họa nguyên lý, chưa phải triển khai tối ưu.

### 8.2. Sinh luật kết hợp

Ta sinh các vế trái không rỗng từ frequent itemsets có ít nhất hai mục, sau đó tính support, confidence và lift:

```python
def generate_rules(
    frequent_levels,
    support_data,
    min_confidence=0.7,
):
    rules = []

    for level in frequent_levels:
        for itemset in level:
            if len(itemset) < 2:
                continue

            ordered_items = sorted(itemset)
            for size in range(1, len(itemset)):
                for left_items in combinations(ordered_items, size):
                    antecedent = frozenset(left_items)
                    consequent = itemset - antecedent

                    support_itemset = support_data[itemset]
                    confidence = (
                        support_itemset / support_data[antecedent]
                    )
                    lift = confidence / support_data[consequent]

                    if confidence >= min_confidence:
                        rules.append({
                            "antecedent": sorted(antecedent),
                            "consequent": sorted(consequent),
                            "support": support_itemset,
                            "confidence": confidence,
                            "lift": lift,
                        })

    return sorted(
        rules,
        key=lambda rule: (
            -rule["lift"],
            -rule["confidence"],
            -rule["support"],
        ),
    )


rules = generate_rules(
    levels,
    supports,
    min_confidence=0.7,
)

for rule in rules:
    print(
        rule["antecedent"],
        "->",
        rule["consequent"],
        "support =", round(rule["support"], 3),
        "confidence =", round(rule["confidence"], 3),
        "lift =", round(rule["lift"], 3),
    )
```

Hàm này liệt kê mọi phân hoạch không rỗng của từng frequent itemset. Với itemset rất lớn, số luật có thể tăng nhanh; khi đó nên dùng chiến lược sinh luật theo mức và prune theo confidence thay vì tạo toàn bộ trước.

## 9. Dùng mlxtend để khai phá dữ liệu thực tế

Thư viện mlxtend cung cấp các hàm Apriori và sinh luật kết hợp. Quy trình thường gồm:

1. Chuẩn hóa giao dịch thành ma trận one-hot: mỗi dòng là một giao dịch, mỗi cột là một item.
2. Chạy Apriori để lấy frequent itemsets.
3. Dùng association_rules để sinh luật và tính metric.

### 9.1. Chuyển giao dịch sang one-hot

```python
import pandas as pd
from mlxtend.preprocessing import TransactionEncoder
from mlxtend.frequent_patterns import apriori, association_rules

transactions = [
    ["Bread", "Milk"],
    ["Bread", "Diaper", "Beer", "Eggs"],
    ["Milk", "Diaper", "Beer", "Cola"],
    ["Bread", "Milk", "Diaper", "Beer"],
    ["Bread", "Milk", "Diaper", "Cola"],
]

encoder = TransactionEncoder()
encoded = encoder.fit(transactions).transform(transactions)
basket = pd.DataFrame(
    encoded,
    columns=encoder.columns_,
)

frequent_itemsets = apriori(
    basket,
    min_support=0.6,
    use_colnames=True,
)

print(frequent_itemsets.sort_values("support", ascending=False))
```

Mỗi ô True nghĩa giao dịch chứa item tương ứng; False nghĩa không chứa. Trong ma trận lớn và thưa, cần cân nhắc kiểu dữ liệu sparse để tiết kiệm bộ nhớ.

### 9.2. Sinh và lọc luật

```python
rules = association_rules(
    frequent_itemsets,
    metric="confidence",
    min_threshold=0.7,
)

selected = rules[
    (rules["lift"] > 1.0)
    & (rules["support"] >= 0.2)
]

selected = selected.sort_values(
    ["lift", "confidence", "support"],
    ascending=False,
)

print(
    selected[
        [
            "antecedents",
            "consequents",
            "support",
            "confidence",
            "lift",
        ]
    ]
)
```

Ví dụ dùng confidence làm tiêu chí lọc trước rồi lọc lift và support. Trong dự án, ngưỡng phải được chọn theo số giao dịch, mục tiêu nghiệp vụ và khả năng hành động. Một luật có lift cao nhưng chỉ xuất hiện vài lần có thể không đáng tin hoặc không hữu ích.

Tên API và yêu cầu phiên bản mlxtend có thể thay đổi. Hãy kiểm tra tài liệu của phiên bản được cài, đặc biệt khi dữ liệu có itemset lớn hoặc cần dùng sparse DataFrame.

## 10. Chọn ngưỡng support và confidence

### 10.1. Min_support quá cao

- Chỉ còn các mặt hàng rất phổ biến.
- Các tổ hợp hiếm nhưng có giá trị có thể bị bỏ qua.
- Kết quả ngắn, dễ đọc nhưng có thể thiếu cơ hội khám phá.

### 10.2. Min_support quá thấp

- Số frequent itemsets và candidate có thể tăng rất nhanh.
- Nhiều mẫu ngẫu nhiên hoặc hiếm xuất hiện trong kết quả.
- Chi phí bộ nhớ và thời gian tăng.
- Luật có thể dựa trên quá ít giao dịch, khó tin cậy.

### 10.3. Min_confidence quá cao

Confidence cao làm luật dễ thỏa điều kiện dự đoán B khi có A, nhưng có thể bỏ qua luật hữu ích có confidence vừa phải. Nếu B vốn phổ biến, confidence cao chưa chắc thể hiện mối liên hệ mạnh.

### 10.4. Chiến lược chọn ngưỡng

1. Bắt đầu bằng một ngưỡng support có ý nghĩa về số giao dịch tối thiểu.
2. Xem số frequent itemsets ở từng mức k và chi phí sinh ứng viên.
3. Kiểm tra phân phối support và confidence.
4. Lọc thêm bằng lift/leverage và số giao dịch hỗ trợ.
5. Kiểm tra các luật trên giai đoạn thời gian khác hoặc dữ liệu mới.
6. Trao đổi với chuyên gia nghiệp vụ để xác định một luật có hành động phù hợp hay không.

Với dữ liệu theo thời gian, nên xem support và confidence có ổn định giữa các giai đoạn hay không. Một luật có thể phản ánh chương trình khuyến mãi ngắn hạn hoặc mùa vụ.

## 11. Những lưu ý khi chuẩn bị dữ liệu

### 11.1. Xác định item đúng

Một item có thể là SKU, nhóm sản phẩm, danh mục, từ khóa, triệu chứng hoặc sự kiện. Mức chi tiết quá cao tạo nhiều item hiếm; mức quá rộng có thể làm mất thông tin hữu ích.

### 11.2. Chuẩn hóa giao dịch

- Mỗi giao dịch cần có ID rõ ràng.
- Loại bỏ dòng trùng nếu nghiệp vụ coi một sản phẩm xuất hiện nhiều lần trong cùng giỏ chỉ là một item.
- Chuẩn hóa tên, mã và nhóm sản phẩm.
- Xác định rõ cửa sổ thời gian tạo một giao dịch.
- Loại bỏ giao dịch lỗi hoặc giao dịch kiểm thử theo quy tắc nhất quán.

Apriori cơ bản xem giao dịch là tập hợp, nên không phân biệt một hay nhiều đơn vị cùng SKU trong một giỏ. Nếu số lượng mua quan trọng, cần chuyển thành item theo mức số lượng hoặc dùng phương pháp khai phá phù hợp hơn.

### 11.3. Dữ liệu số liên tục

Apriori truyền thống làm việc với item rời rạc. Nếu có giá trị liên tục như giá, tuổi hoặc thời gian giao hàng, cần rời rạc hóa thành khoảng có ý nghĩa trước khi đưa vào itemset, ví dụ price_low, price_medium, price_high. Cách chia khoảng có ảnh hưởng đến luật; cần ghi rõ ranh giới và tránh tạo quá nhiều item.

### 11.4. Giao dịch rất dài

Nếu mỗi giao dịch chứa nhiều mục, số tổ hợp ứng viên tăng nhanh. Có thể:

- Gộp sản phẩm thành danh mục nghiệp vụ.
- Giới hạn độ dài itemset tối đa khi phù hợp.
- Dùng cấu trúc dữ liệu thưa và thuật toán khai phá hiệu quả hơn.
- Chia phân tích theo thời gian, cửa hàng hoặc phân khúc nếu mục tiêu rõ ràng.

Không nên chia dữ liệu tùy tiện chỉ để giảm số luật; điều đó có thể làm thay đổi support và ý nghĩa của mẫu.

## 12. Hạn chế và biến thể liên quan

### 12.1. Candidate explosion

Apriori có thể phải sinh và đếm rất nhiều ứng viên. Trong trường hợp dữ liệu dày và min_support thấp, số itemset phổ biến tăng nhanh theo số mục.

Một lần đếm support thường cần kiểm tra nhiều ứng viên trên nhiều giao dịch. Nhiều triển khai dùng cấu trúc cây băm, transaction reduction, pruning hoặc biểu diễn bitset để tăng tốc.

### 12.2. FP-Growth

FP-Growth nén cơ sở dữ liệu vào cấu trúc FP-tree và khai phá mẫu phổ biến bằng cách chia bài toán theo các mẫu điều kiện. Cách này tránh tạo toàn bộ candidate theo từng mức như Apriori và thường hiệu quả hơn khi có nhiều mẫu phổ biến.

Apriori vẫn có giá trị học tập vì cơ chế candidate generation và downward closure dễ giải thích, đồng thời phù hợp với dữ liệu nhỏ hoặc khi muốn kiểm soát rõ quá trình sinh ứng viên.

### 12.3. Eclat

Eclat dùng biểu diễn dọc: mỗi item gắn với tập ID giao dịch chứa nó. Support của một itemset được tính bằng giao các tập ID. Cách này có thể hiệu quả khi giao các tập ID nhanh, nhưng bộ nhớ có thể lớn nếu các tidset dày.

### 12.4. Closed và maximal frequent itemsets

- **Closed frequent itemset:** không có tập cha thực sự nào có cùng support. Tập closed giúp giảm dư thừa mà vẫn giữ thông tin support.
- **Maximal frequent itemset:** không có tập cha thực sự nào còn phổ biến. Tập maximal gọn hơn nhưng không giữ support của mọi tập con.

Nếu chỉ cần các tổ hợp lớn nhất để tóm tắt, maximal itemsets có thể hữu ích. Nếu cần sinh luật hoặc tra support chi tiết, cần cân nhắc việc mất thông tin khi chỉ lưu maximal sets.

## 13. Đánh giá luật và tránh diễn giải sai

Một luật có support và confidence cao vẫn có thể không hữu ích:

- Vế phải vốn đã rất phổ biến nên lift gần 1.
- Luật dựa trên một giai đoạn ngắn có khuyến mãi.
- Các mặt hàng cùng xuất hiện vì cùng được đặt trong một combo.
- Một biến thứ ba như mùa vụ, khu vực hoặc kênh bán giải thích sự đồng xuất hiện.
- Luật có vẻ mạnh nhưng số giao dịch hỗ trợ quá ít.

Nên kiểm tra:

1. Số giao dịch hỗ trợ thực tế.
2. Support, confidence, lift và leverage cùng lúc.
3. Độ ổn định theo thời gian, cửa hàng hoặc phân khúc.
4. Tác động của khuyến mãi, vị trí trưng bày và các yếu tố ngoại sinh.
5. Tính khả thi, lợi ích và chi phí khi hành động theo luật.

Luật kết hợp mô tả đồng xuất hiện, không chứng minh A gây ra B. Ví dụ, khách mua ô và áo mưa cùng lúc không có nghĩa mua ô làm khách mua áo mưa; cả hai có thể do trời mưa.

## 14. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Nhầm support với confidence | Diễn giải sai mẫu số và ý nghĩa | Support là tỷ lệ giao dịch chứa itemset; confidence là xác suất có điều kiện |
| Chỉ giữ luật confidence cao | Luật có thể do vế phải phổ biến | Xem lift và leverage |
| Coi lift cao là luật chắc chắn hữu ích | Có thể dựa trên rất ít giao dịch | Kiểm tra support count và ổn định theo thời gian |
| Bỏ qua downward closure | Không prune được ứng viên sớm | Loại mọi ứng viên có tập con không phổ biến |
| Sinh ứng viên nhưng không chuẩn hóa thứ tự item | Tạo ứng viên trùng lặp | Dùng itemset không thứ tự và thứ tự chuẩn khi join |
| Dùng ngưỡng support quá thấp | Candidate explosion và nhiều luật nhiễu | Chọn min_support theo số giao dịch và mục tiêu |
| Coi luật A → B giống B → A | Bỏ qua khác biệt mẫu số confidence | Tính hai hướng riêng |
| Coi luật kết hợp là quan hệ nhân quả | Đưa ra quyết định sai | Xem luật là đồng xuất hiện và kiểm tra yếu tố gây nhiễu |
| Không xác định cửa sổ giao dịch | Trộn các sự kiện không liên quan | Định nghĩa transaction ID và khoảng thời gian |
| Giữ số lượng item trùng trong giao dịch mà không chủ đích | Support có thể bị tính sai với biểu diễn set | Chuẩn hóa theo định nghĩa nghiệp vụ |
| Chỉ xem một giai đoạn dữ liệu | Luật có thể phụ thuộc mùa vụ/khuyến mãi | Kiểm tra theo thời gian và phân khúc |
| Chỉ lưu maximal itemsets khi cần sinh luật | Mất support của các tập con | Dùng frequent/closed itemsets phù hợp mục tiêu |

## 15. Bài tập thực hành và tự đối chiếu

### Bài 1 — Tính support

Có 8 giao dịch:

| ID | Items |
| --- | --- |
| T1 | A, B |
| T2 | A, C |
| T3 | A, B, C |
| T4 | B, C |
| T5 | A, B |
| T6 | A, C |
| T7 | A, B, C |
| T8 | B |

1. Tính support count và support của A, B, C.
2. Tính support của {A,B}, {A,C}, {B,C}.
3. Với min_support=0,5, xác định L1 và L2.

### Bài 2 — Áp dụng Apriori pruning

Giả sử L2 gồm {A,B}, {A,C}, {B,C}, {A,D}, nhưng {B,D} không phổ biến.

1. Ứng viên {A,B,C} có vượt qua bước prune không?
2. Ứng viên {A,B,D} có vượt qua bước prune không?
3. Vì sao không cần đếm support của ứng viên bị prune?

### Bài 3 — Tính confidence và lift

Trong 200 giao dịch:

- 80 giao dịch chứa A.
- 60 giao dịch chứa B.
- 36 giao dịch chứa cả A và B.

Tính support của luật A → B, confidence và lift. Diễn giải lift theo mức đồng xuất hiện so với kỳ vọng độc lập.

### Bài 4 — So sánh hai hướng luật

Dùng số liệu Bài 3:

1. Tính confidence của B → A.
2. So sánh confidence của hai hướng.
3. Vì sao support và lift giống nhau nhưng confidence có thể khác?

### Bài 5 — Chọn ngưỡng

Một cửa hàng có một triệu giao dịch. Bạn muốn tìm luật về một nhóm sản phẩm chuyên biệt, chỉ chiếm tỷ lệ nhỏ.

1. Vì sao min_support quá cao có thể bỏ lỡ luật?
2. Vì sao min_support quá thấp làm tăng chi phí và nhiễu?
3. Đề xuất cách chọn ngưỡng theo support count, confidence, lift và kiểm tra thời gian.

### Bài 6 — Đánh giá luật nghiệp vụ

Một luật cho thấy khách mua cà phê thường mua sữa. Nhóm kinh doanh muốn đặt sữa cạnh cà phê và kết luận cà phê làm tăng nhu cầu sữa.

Hãy nêu các bằng chứng bổ sung cần có trước khi đưa ra quyết định. Phân biệt đồng xuất hiện, dự đoán và quan hệ nhân quả.

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1.** A xuất hiện ở T1,T2,T3,T5,T6,T7: count=6, support=0,75. B xuất hiện ở T1,T3,T4,T5,T7,T8: count=6, support=0,75. C xuất hiện ở T2,T3,T4,T6,T7: count=5, support=0,625. AB xuất hiện T1,T3,T5,T7: count=4, support=0,5. AC xuất hiện T2,T3,T6,T7: count=4, support=0,5. BC xuất hiện T3,T4,T7: count=3, support=0,375. Với min_support=0,5, L1={A,B,C}, L2={{A,B},{A,C}}.

**Bài 2.** {A,B,C} vượt qua prune vì cả AB, AC và BC đều thuộc L2. {A,B,D} bị prune vì BD không phổ biến. Theo downward closure, mọi tập cha chứa BD cũng không thể phổ biến nên không cần đếm.

**Bài 3.** Support luật A → B = support(AB)=36/200=0,18. Confidence=36/80=0,45. Support(B)=60/200=0,30; lift=0,45/0,30=1,5. Trong mẫu này, B xuất hiện trong giao dịch có A nhiều gấp 1,5 lần tỷ lệ nền của B.

**Bài 4.** Confidence(B → A)=36/60=0,60. Confidence khác vì mẫu số khác: support(A) và support(B). Support của hợp AB và lift là đối xứng theo A, B nên giống nhau ở hai hướng.

**Bài 5.** Ngưỡng support cao có thể loại nhóm sản phẩm hiếm trước khi sinh luật. Ngưỡng quá thấp tạo rất nhiều ứng viên và luật dựa trên ít giao dịch. Chọn support count tối thiểu đủ để có bằng chứng, thử một vài mức support, lọc confidence/lift/leverage, sau đó kiểm tra luật trên các giai đoạn thời gian và phân khúc khác.

**Bài 6.** Kiểm tra support count, confidence, lift, leverage; xem mùa vụ, chương trình khuyến mãi, vị trí trưng bày, khu vực và thời điểm mua; xác nhận luật ổn định trên giai đoạn khác. Thử nghiệm bố trí hàng hoặc khuyến nghị có nhóm đối chứng có thể đánh giá tác động. Luật kết hợp chỉ cho biết hai mặt hàng đồng xuất hiện, confidence mô tả khả năng mua sữa khi đã mua cà phê trong dữ liệu, còn quan hệ nhân quả cần thiết kế đánh giá phù hợp.

</details>

## Tổng kết

- Frequent itemset là nhóm mục có support đạt ngưỡng tối thiểu; support count là số giao dịch chứa toàn bộ itemset.
- Tính chất Apriori cho biết mọi tập con của tập phổ biến phải phổ biến. Nếu một tập con không phổ biến, mọi tập cha chứa nó đều có thể bị prune.
- Apriori lặp qua các mức L1, L2, L3..., dùng join để sinh candidate, prune bằng tập con rồi đếm support.
- Từ frequent itemset có thể sinh association rule A → B. Support đo độ phổ biến, confidence đo xác suất có điều kiện, lift so sánh với tỷ lệ nền, leverage đo chênh lệch so với độc lập và conviction bổ sung góc nhìn về ngoại lệ của luật.
- Hai hướng A → B và B → A có cùng support/lift nhưng confidence có thể khác.
- Min_support và min_confidence ảnh hưởng mạnh số lượng và chất lượng luật; cần cân bằng chi phí tính toán, số giao dịch hỗ trợ và mục tiêu nghiệp vụ.
- Luật kết hợp mô tả đồng xuất hiện, không chứng minh quan hệ nhân quả. Cần kiểm tra độ ổn định, yếu tố gây nhiễu và lợi ích trước khi hành động.

Apriori biến dữ liệu giao dịch thành các mẫu đồng xuất hiện có thể kiểm tra được. Giá trị của kết quả không chỉ nằm ở việc tìm được nhiều luật, mà ở việc chọn được những luật đủ phổ biến, có liên hệ vượt mức nền, ổn định và hữu ích cho quyết định thực tế.
