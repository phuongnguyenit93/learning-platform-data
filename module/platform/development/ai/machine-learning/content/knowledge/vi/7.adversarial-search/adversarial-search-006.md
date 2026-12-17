# Expectimax khi môi trường có yếu tố ngẫu nhiên

## Mục tiêu học tập

Trong các bài toán tìm kiếm đối kháng, kết quả không chỉ phụ thuộc vào lựa chọn của tác nhân đang ra quyết định. Đối thủ có thể chọn nước đi bất lợi, còn môi trường có thể tạo ra kết quả **ngẫu nhiên** như mặt xúc xắc, lá bài được rút hoặc một sự kiện có xác suất xảy ra. **Expectimax** mở rộng ý tưởng duyệt cây quyết định bằng cách tính **giá trị kỳ vọng** tại các nút ngẫu nhiên.

Sau bài này, bạn có thể:

1. Phân biệt nút quyết định **MAX**, nút ngẫu nhiên **CHANCE**, và nút **MIN** khi có đối thủ đối kháng.
2. Viết công thức truy hồi expectimax, tính giá trị kỳ vọng và chọn hành động từ một cây hữu hạn.
3. Phân biệt expectimax, minimax và **expectiminimax** khi đối thủ và môi trường ngẫu nhiên cùng xuất hiện.
4. Cài đặt thuật toán bằng Python, kiểm tra xác suất chuyển trạng thái và truy vết lựa chọn của tác nhân.
5. Giải thích giả định về xác suất, hàm lợi ích, độ sâu tìm kiếm, chi phí tính toán và giới hạn của quyết định theo kỳ vọng.

Bài thuộc chương **Tìm kiếm đối kháng** của module **AI_MACHINE_LEARNING**. Việc mô hình hóa môi trường, phân phối xác suất và tiêu chí đánh giá kết nối trực tiếp với quá trình chuyển vấn đề thực tế thành bài toán tìm kiếm hoặc suy luận. Khi xác suất được học từ dữ liệu, ta còn cần kiểm tra sai số và khả năng khái quát hóa giống như trong các bài toán học máy cổ điển.

## 1. Khi nào tìm kiếm phải xét yếu tố ngẫu nhiên?

Xét trò chơi đơn giản: tác nhân chọn **Tấn công** hoặc **Phòng thủ**; sau đó xúc xắc quyết định mức thưởng hoặc phạt. Tác nhân biết xác suất các mặt xúc xắc nhưng **không biết trước** mặt nào sẽ xuất hiện. Nếu chỉ giả định kết quả xấu nhất ở mọi lần tung, tác nhân có thể quá thận trọng. Nếu chỉ chọn kết quả tốt nhất, tác nhân lại quá lạc quan.

Một bài toán như vậy thường cần các thành phần:

| Thành phần | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Trạng thái `s` | Thông tin đầy đủ có ảnh hưởng tới những bước sau | Điểm hiện tại, lượt chơi, tài nguyên còn lại |
| Hành động `a\in A(s)` | Quyết định tác nhân được phép thực hiện | Tấn công hoặc phòng thủ |
| Biến kết quả `o` | Sự kiện không do tác nhân trực tiếp kiểm soát | Mặt xúc xắc, lá bài được rút |
| Xác suất `P(o\mid s,a)` | Khả năng một kết quả khi thực hiện hành động | 60% thành công, 40% thất bại |
| Hàm chuyển `T(s,a,o)` | Trạng thái tiếp theo khi kết quả `o` xảy ra | Cập nhật điểm, lượt chơi, tài nguyên |
| Lợi ích `U(s)` | Mức tốt/xấu của trạng thái kết thúc theo góc nhìn tác nhân MAX | Điểm thắng hoặc điểm thưởng/phạt |

Điều kiện cơ bản của một phân phối kết quả:

\[
P(o\mid s,a)\ge0,\qquad
\sum_{o\in\Omega(s,a)}P(o\mid s,a)=1.
\]

Tại một trạng thái và hành động đã xác định, các kết quả trong `\Omega(s,a)` phải là các khả năng **loại trừ nhau và bao phủ đầy đủ** các trường hợp có thể xảy ra. Nếu liệt kê thiếu kết quả hoặc tổng xác suất không bằng 1, phép tính kỳ vọng trên cây sẽ sai.

### Ngẫu nhiên khác hành vi đối kháng

Một đối thủ **chủ động chọn** hành động có thể là nút MIN trong mô hình trò chơi tổng bằng 0 (zero-sum) với giả định đối thủ chơi tối ưu để giảm lợi ích của MAX. Một đồng xu, xúc xắc công bằng hoặc sự kiện thời tiết có phân phối đã được mô tả là nút CHANCE. Nếu ta có **mô hình xác suất về hành động của đối thủ**, các hành động đó cũng có thể được tính như những kết quả ngẫu nhiên của một chính sách dự đoán, nhưng giả định ấy khác với một đối thủ tối ưu luôn chọn nước bất lợi nhất.

Không nên thay đối thủ chiến lược bằng nút CHANCE chỉ vì khó dự đoán họ sẽ làm gì. Việc đó là **quyết định mô hình hóa** cần giải thích và kiểm chứng.

## 2. Cấu trúc cây expectimax

Trong dạng cơ bản, cây có hai loại nút nội bộ:

- **MAX:** tác nhân được quyền chọn hành động, nên lấy **giá trị lớn nhất** trong các nhánh con.
- **CHANCE:** môi trường chọn ngẫu nhiên kết quả theo xác suất đã biết hoặc ước lượng, nên lấy **trung bình có trọng số** giá trị của các nhánh con.

Các lá của cây là trạng thái kết thúc được gán lợi ích thực, hoặc trạng thái bị cắt bởi giới hạn độ sâu và được gán điểm bằng **hàm đánh giá**.

Cho `V(n)` là giá trị của nút `n`. Với cây hữu hạn và các nút lá đã có lợi ích trên cùng một thang đo:

\[
V(n)=
\begin{cases}
U(n), & n\text{ là nút kết thúc/lá đã đánh giá},\\[4pt]
\displaystyle\max_{c\in C(n)}V(c), & n\text{ là MAX},\\[8pt]
\displaystyle\sum_{c\in C(n)}P(c\mid n)V(c), & n\text{ là CHANCE}.
\end{cases}
\]

Trong đó `C(n)` là tập nút con có thể tới. Với CHANCE, các xác suất `P(c\mid n)` ở các nhánh phải cộng thành 1. Nếu nhiều kết quả ngẫu nhiên dẫn đến **cùng một trạng thái con**, có thể cộng xác suất của chúng trước khi tính kỳ vọng.

### Tính từ lá lên gốc

Expectimax thực hiện thao tác **back-up**: tính giá trị ở lá, sau đó truyền giá trị ngược lên các nút cha. Tại CHANCE, giá trị là kỳ vọng; tại MAX, giá trị là lựa chọn tốt nhất. Để chọn nước đi ở gốc MAX, ta đánh giá từng nhánh hành động và chọn hành động có giá trị lớn nhất.

```mermaid
flowchart TD
    A["MAX: chọn hành động"] -->|Tấn công| B["CHANCE: kết quả tấn công"]
    A -->|Phòng thủ| C["CHANCE: kết quả phòng thủ"]
    B -->|"0,6"| D["Lá: +10"]
    B -->|"0,4"| E["Lá: −5"]
    C -->|"1,0"| F["Lá: +3"]
```

Trong cây này, MAX được phép chọn hành động, còn MAX **không được chọn** mặt xúc xắc thuận lợi ở nút CHANCE. Chỉ môi trường xác định kết quả đó.

## 3. Ví dụ tính tay: chọn Tấn công hay Phòng thủ?

Giả sử trò chơi minh họa có kết quả ở cuối một lượt:

| Hành động của MAX | Kết quả có thể xảy ra | Xác suất | Lợi ích từ góc nhìn MAX |
| --- | --- | ---: | ---: |
| Tấn công | Thành công | 0,6 | +10 |
| Tấn công | Thất bại | 0,4 | −5 |
| Phòng thủ | Chắc chắn giữ điểm | 1,0 | +3 |

Các số liệu chỉ nhằm luyện cách tính, không lấy từ một trò chơi thực tế.

**Bước 1 – Giá trị tại CHANCE sau Tấn công:**

\[
\begin{aligned}
V(\text{Tấn công})
&=0{,}6\cdot10+0{,}4\cdot(-5)\\
&=6-2=\boxed{4}.
\end{aligned}
\]

**Bước 2 – Giá trị tại CHANCE sau Phòng thủ:**

\[
V(\text{Phòng thủ})=1{,}0\cdot3=\boxed{3}.
\]

**Bước 3 – Quyết định tại MAX:**

\[
V(\text{gốc})=\max(4,3)=\boxed{4}.
\]

Nếu mục tiêu là **tối đa hóa lợi ích kỳ vọng**, chọn **Tấn công** vì `4>3`. Kết quả thực tế của một lượt Tấn công vẫn có thể là **−5**, nên giá trị kỳ vọng 4 **không có nghĩa** lượt nào cũng nhận được 4 điểm hay xác suất thành công là 4.

### Thay đổi xác suất có làm đổi quyết định?

Đặt `p` là xác suất Tấn công thành công, còn thất bại có xác suất `1-p`. Khi đó:

\[
\begin{aligned}
V(\text{Tấn công})
&=10p+(-5)(1-p)\\
&=15p-5.
\end{aligned}
\]

Tấn công tốt hơn Phòng thủ theo kỳ vọng khi:

\[
15p-5>3
\quad\Longleftrightarrow\quad
\boxed{p>\frac{8}{15}\approx0{,}5333}.
\]

Tại `p=8/15`, hai hành động **bằng giá trị kỳ vọng**; cần quy tắc phá hòa nếu muốn chọn một hành động xác định. Với `p=0,5`, Tấn công có kỳ vọng `2,5`, nên Phòng thủ (3 điểm) tốt hơn. Đây là minh họa vì sao kết luận của expectimax phụ thuộc vào **độ chính xác của xác suất**.

## 4. Expectimax, minimax và expectiminimax

Ba kiểu nút có vai trò khác nhau:

| Loại nút | Ai quyết định? | Quy tắc giá trị | Giả định |
| --- | --- | --- | --- |
| MAX | Tác nhân ta đang tối ưu lợi ích | `\max V(\text{con})` | Chọn hành động tốt nhất cho MAX |
| MIN | Đối thủ trong trò chơi zero-sum | `\min V(\text{con})` | Đối thủ chọn hành động bất lợi nhất cho MAX |
| CHANCE | Cơ chế ngẫu nhiên hoặc mô hình hành vi xác suất | `\sum p_i V(\text{con}_i)` | Xác suất các nhánh có ý nghĩa và được xác định hợp lệ |

**Minimax** thường có các nút MAX và MIN, nhưng không có nút ngẫu nhiên tường minh. **Expectimax** theo cách sử dụng phổ biến cho tác nhân lựa chọn trong môi trường ngẫu nhiên dùng MAX và CHANCE. Khi trò chơi có **cả đối thủ ra quyết định đối kháng lẫn sự kiện ngẫu nhiên**, cây cần MAX, MIN và CHANCE; cách mở rộng đó thường gọi là **expectiminimax** (cũng có tài liệu dùng “expectimax” theo nghĩa rộng cho cây có chance và các nút trò chơi).

### 4.1. Ví dụ có cả đối thủ và xúc xắc

Xét một cây hai người chơi tổng bằng 0. MAX đi trước; **sau khi quan sát hành động của MAX**, đối thủ MIN chọn **Chặn** hoặc **Né**; sau đó mới có kết quả ngẫu nhiên. Mọi lợi ích đều tính từ góc nhìn MAX.

| Hành động MAX | Hành động MIN | Kết quả ngẫu nhiên | Giá trị kỳ vọng tại CHANCE |
| --- | --- | --- | ---: |
| Tấn công | Chặn | 0,5 nhận +8; 0,5 nhận −2 | `0,5(8)+0,5(-2)=3` |
| Tấn công | Né | 0,8 nhận +6; 0,2 nhận 0 | `0,8(6)+0,2(0)=4,8` |
| Phòng thủ | Chặn | 0,7 nhận +5; 0,3 nhận +1 | `0,7(5)+0,3(1)=3,8` |
| Phòng thủ | Né | 0,5 nhận +7; 0,5 nhận +3 | `0,5(7)+0,5(3)=5` |

**Bước 1:** Tính bốn kỳ vọng ở các nút CHANCE (đã ghi ở cột cuối).

**Bước 2:** Đối thủ MIN được giả định sẽ chọn phương án **bất lợi nhất** trong hai phản ứng:

\[
\begin{aligned}
V(\text{Tấn công})&=\min(3,4{,}8)=3,\\
V(\text{Phòng thủ})&=\min(3{,}8,5)=3{,}8.
\end{aligned}
\]

**Bước 3:** MAX chọn:

\[
V(\text{gốc})=\max(3,3{,}8)=3{,}8,
\]

nên chọn **Phòng thủ**. Kết luận này khác ví dụ mục 3 vì ta đã bổ sung một đối thủ chủ động phản ứng trước khi sự kiện ngẫu nhiên xảy ra.

### 4.2. Nếu đối thủ có chính sách xác suất thì sao?

Giả sử thay vì giả định MIN luôn chọn phản ứng xấu nhất, ta có mô hình `\pi_{\mathrm{opp}}(a_{\mathrm{opp}}\mid s)` mô tả xác suất đối thủ thực hiện mỗi nước đi trong trạng thái `s`. Khi đó có thể tính trung bình có trọng số theo các hành động đối thủ:

\[
V(s)=\sum_{a_{\mathrm{opp}}}
\pi_{\mathrm{opp}}(a_{\mathrm{opp}}\mid s)\,
V(T(s,a_{\mathrm{opp}})).
\]

Nếu chỉ xét riêng hai phản ứng sau **Tấn công** ở bảng trên và mô hình cho đối thủ chọn Chặn với xác suất 0,25, chọn Né với xác suất 0,75:

\[
V(\text{Tấn công}\mid\pi_{\mathrm{opp}})
=0{,}25(3)+0{,}75(4{,}8)=4{,}35.
\]

Con số 4,35 là kỳ vọng **theo chính sách đối thủ đã giả định**, không phải giá trị an toàn trước đối thủ tối ưu (giá trị minimax là 3). Khi đối thủ thích nghi để khai thác tác nhân, mô hình xác suất cố định có thể trở nên sai lệch. Quyết định dùng MIN hay phân phối `\pi_{\mathrm{opp}}` phải xuất phát từ mục tiêu và mức độ tin cậy vào mô hình đối thủ.

## 5. Truy hồi trên nhiều bước và giới hạn độ sâu

Khi một hành động dẫn đến trạng thái mới rồi mới phát sinh quyết định tiếp theo, lợi ích có thể đến từ nhiều lượt. Nếu gán thưởng ngay lập tức `r(s,a)`, chiết khấu `0\le\gamma\le1` và mô hình xác suất chuyển trạng thái `P(s'\mid s,a)`, một dạng truy hồi hữu hạn cho tác nhân đơn có thể viết:

\[
V_t(s)=
\max_{a\in A(s)}
\left[
r(s,a)+\gamma
\sum_{s'}P(s'\mid s,a)V_{t+1}(s')
\right].
\]

Trong đó `t` là số bước đã thực hiện; `V_{t+1}` mô tả phần lợi ích còn lại. Với mục tiêu chỉ tính thưởng cuối kỳ, có thể đặt các thưởng trung gian bằng 0 rồi dùng hàm lợi ích tại trạng thái kết thúc. Phải **thống nhất một cách hạch toán thưởng** để không cộng hai lần cùng một lợi ích.

Trong cây expectimax thông thường, có thể vẽ MAX rồi CHANCE thành hai tầng. Hai tầng ấy mô tả **một hành động và kết quả ngẫu nhiên của nó**, vì vậy thường chỉ chiết khấu **một lần cho mỗi bước thời gian thực**, không nhất thiết mỗi lần đi qua một nút trên sơ đồ.

### Khi nào dùng hàm đánh giá `E(s)`?

Nếu cây quá lớn, thuật toán cắt ở độ sâu `d`. Khi gặp một trạng thái chưa kết thúc tại giới hạn đó, thay vì lợi ích thật `U(s)`, ta dùng **heuristic/evaluation function** `E(s)` để ước lượng giá trị tương lai. Ví dụ trong trò chơi: điểm hiện tại, tài nguyên còn lại, độ an toàn của thế cờ hoặc khả năng thắng ước lượng.

**Hàm đánh giá không phải xác suất.** Một điểm số do mô hình học máy tạo ra có thể là lợi ích dự đoán; muốn coi nó là xác suất thì phải định nghĩa và kiểm tra hiệu chỉnh. Một hàm đánh giá thiên lệch có thể khiến expectimax chọn sai ngay cả khi mọi phép lấy trung bình có trọng số đều đúng.

Một quy trình thiết kế:

1. Xác định **đơn vị của một bước thời gian** và điều kiện kết thúc.
2. Chọn biểu diễn trạng thái đủ thông tin để dự đoán các kết quả tương lai; nếu dùng xác suất chuyển trạng thái chỉ phụ thuộc hiện tại, cần đảm bảo **giả định Markov** tương ứng.
3. Xác định hành động hợp lệ tại mỗi loại nút.
4. Mô hình hóa phân phối kết quả có điều kiện theo trạng thái và hành động; kiểm tra xác suất không âm, tổng bằng 1.
5. Định nghĩa lợi ích từ **cùng góc nhìn MAX** ở tất cả lá, bao gồm trường hợp thắng, thua hoặc hòa.
6. Ấn định độ sâu hoặc ngân sách tính toán và hàm đánh giá tại lá bị cắt.
7. Chạy tìm kiếm từ lá về gốc, ghi lại lựa chọn, giá trị và các giả định đi kèm.

## 6. Cài đặt Python cho MAX, CHANCE và MIN

Ví dụ sau dùng cây biểu diễn bằng các `dict` nhỏ, không cần thư viện ngoài chuẩn Python. Có bốn loại nút:

- `terminal`: có trường `utility`.
- `max` và `min`: chứa danh sách `options` gồm các cặp `(tên_hành_động, nút_con)`.
- `chance`: chứa danh sách `outcomes` gồm các cặp `(xác_suất, nút_con)`.

```python
import math


def evaluate(node: dict) -> float:
    kind = node["kind"]

    if kind == "terminal":
        return float(node["utility"])

    if kind in ("max", "min"):
        options = node["options"]
        if not options:
            raise ValueError("Nút quyết định cần ít nhất một hành động")
        values = [evaluate(child) for _, child in options]
        return max(values) if kind == "max" else min(values)

    if kind == "chance":
        outcomes = node["outcomes"]
        if not outcomes:
            raise ValueError("Nút CHANCE phải có kết quả")
        probabilities = [prob for prob, _ in outcomes]
        if any(
            not math.isfinite(prob) or not 0.0 <= prob <= 1.0
            for prob in probabilities
        ):
            raise ValueError("Xác suất phải hữu hạn và thuộc [0, 1]")
        if not math.isclose(sum(probabilities), 1.0, abs_tol=1e-9):
            raise ValueError("Tổng xác suất ở CHANCE phải bằng 1")
        return sum(prob * evaluate(child) for prob, child in outcomes)

    raise ValueError(f"Loại nút không hợp lệ: {kind}")


def terminal(utility: float) -> dict:
    return {"kind": "terminal", "utility": utility}


root = {
    "kind": "max",
    "options": [
        ("Tấn công", {
            "kind": "chance",
            "outcomes": [(0.6, terminal(10)), (0.4, terminal(-5))]
        }),
        ("Phòng thủ", {
            "kind": "chance",
            "outcomes": [(1.0, terminal(3))]
        }),
    ],
}

scores = [(action, evaluate(child)) for action, child in root["options"]]
best_action, best_value = max(scores, key=lambda item: item[1])
print("Giá trị từng hành động:", scores)
print("Lựa chọn:", best_action, "Kỳ vọng:", best_value)
print("Giá trị gốc:", evaluate(root))
```

Kết quả dự kiến:

```text
Giá trị từng hành động: [('Tấn công', 4.0), ('Phòng thủ', 3.0)]
Lựa chọn: Tấn công Kỳ vọng: 4.0
Giá trị gốc: 4.0
```

Phần `evaluate` thực hiện cả MAX, MIN và CHANCE, vì vậy có thể thêm một nút MIN ở giữa để mô phỏng expectiminimax. Đoạn mã kiểm tra xác suất của từng CHANCE **trước khi** nhân trọng số; nếu tổng sai, nó báo lỗi thay vì tự âm thầm chuẩn hóa dữ liệu.

**Giới hạn cài đặt:** chương trình giả định cây hữu hạn, không chứa chu trình, và mọi lá đều đã biết lợi ích. Với một đồ thị trạng thái có thể lặp lại hoặc một trò chơi có giới hạn thời gian, cần bổ sung kiểm tra trạng thái kết thúc, độ sâu, phát hiện chu trình/giới hạn lượt và bộ nhớ đệm khi thích hợp. Nó cũng chỉ kiểm tra phân phối xác suất, chưa xác minh tính chính xác của mô hình xác suất đối với dữ liệu thực.

### Mở rộng mã cho đối thủ MIN

Có thể biểu diễn hai phản ứng của đối thủ như:

```python
attack_with_opponent = {
    "kind": "min",
    "options": [
        ("Chặn", {
            "kind": "chance",
            "outcomes": [(0.5, terminal(8)), (0.5, terminal(-2))]
        }),
        ("Né", {
            "kind": "chance",
            "outcomes": [(0.8, terminal(6)), (0.2, terminal(0))]
        }),
    ],
}
print(evaluate(attack_with_opponent))  # 3.0
```

Để mô phỏng toàn bộ cây trong mục 4, tạo thêm nút MIN cho **Phòng thủ** và cho hai nút MIN đó thành hai hành động ở gốc MAX. Kết quả kỳ vọng tại gốc sẽ là **3,8** với lựa chọn **Phòng thủ** theo bảng đã tính.

## 7. Giả định về lợi ích và rủi ro: kỳ vọng không phải mọi thứ

Expectimax thường được mô tả như cách **tối đa hóa giá trị kỳ vọng**, nhưng ý nghĩa của từ “tốt nhất” phụ thuộc vào **hàm lợi ích** gán ở lá.

### 7.1. Tác nhân trung lập rủi ro

Nếu lợi ích ở lá bằng tiền hoặc điểm thô và tác nhân muốn tối đa **giá trị trung bình** của đại lượng đó, quyết định có tính chất **trung lập rủi ro**. Ví dụ:

- Hành động A chắc chắn nhận **5**.
- Hành động B có 50% nhận **12**, 50% nhận **−2**.

Ta có:

\[
\mathbb E[B]=0{,}5(12)+0{,}5(-2)=5=\mathbb E[A].
\]

Hai hành động bằng **kỳ vọng**, nhưng B có rủi ro biến động lớn hơn. Expectimax dùng trực tiếp điểm thô sẽ coi chúng ngang nhau; nó **không tự động** chọn A chỉ vì A an toàn hơn.

### 7.2. Mô hình hóa sở thích và điều kiện an toàn

Nếu rủi ro quan trọng, có thể:

- Gán **utility phi tuyến** phản ánh sở thích với tiền thưởng, tổn thất và mức rủi ro, rồi tối đa `\mathbb E[u(X)]` thay vì chỉ `\mathbb E[X]`.
- Thêm **ràng buộc cứng** vào hành động hợp lệ, ví dụ không được chọn hành động có nguy cơ vi phạm giới hạn an toàn đã xác định.
- Dùng tiêu chí rủi ro khác (ví dụ xác suất thua vượt ngưỡng, hoặc CVaR nếu bài toán yêu cầu), kèm cơ chế tối ưu thích hợp.

Nếu chọn utility `u(x)`, phải tính **`\mathbb E[u(X)]`**, không được thay bằng `u(\mathbb E[X])` trừ khi có điều kiện đặc biệt. Khi gặp bài toán tổn thất nghiêm trọng, việc dùng kỳ vọng điểm số đơn thuần có thể không phản ánh đúng yêu cầu quyết định.

### 7.3. Xác suất học từ dữ liệu có thể sai

Trong trò chơi có xúc xắc công bằng, xác suất đôi khi được quy định bởi luật chơi. Nhưng trong hệ thống thực tế, xác suất thành công của một hành động có thể được **ước lượng từ dữ liệu lịch sử** bằng thống kê hoặc học máy. Khi đó cần chú ý:

- Mô hình xác suất phải **được hiệu chỉnh (calibrated)** nếu ta định dùng giá trị đó để tính kỳ vọng: nhóm dự đoán 70% thành công cần có tần suất thành công thực tế gần 70% trong điều kiện đánh giá phù hợp.
- Tránh **rò rỉ thông tin**: đặc trưng đưa vào mô hình chỉ được là thông tin biết được khi ra quyết định.
- Đánh giá trên dữ liệu **chưa thấy** hoặc giai đoạn thời gian tương lai phù hợp, bằng log loss, Brier score hoặc kiểm tra độ hiệu chỉnh.
- Kiểm tra **thay đổi phân phối**: đối thủ có thể học cách phản ứng mới, thiết bị có thể hỏng theo thời gian hoặc điều kiện môi trường thay đổi.
- Phân biệt **xác suất quan sát** với tác động khi **chọn hành động**. Nếu dữ liệu chỉ ghi kết quả của một chính sách cũ, `P(\text{kết quả}\mid s,a)` ước lượng từ dữ liệu đó có thể bị thiên lệch chọn mẫu hoặc nhiễu nhân quả. Cần xem liệu dữ liệu có đủ đại diện cho các hành động tác nhân sẽ thử hay không.

Trong ví dụ mục 3, chỉ cần ước lượng xác suất thành công lệch qua ngưỡng `8/15` là hành động tốt nhất theo kỳ vọng có thể đảo chiều. Do đó **kiểm tra độ tin cậy của phân phối** quan trọng không kém cài đặt đúng phép tính expectimax.

## 8. Độ phức tạp, cắt tỉa và các hướng mở rộng

### 8.1. Chi phí duyệt cây

Giả sử giữa hai lượt quyết định của MAX có:

- Tối đa `b_A` hành động của tác nhân.
- Tối đa `b_C` kết quả ở mỗi nút CHANCE.
- `d` lượt quyết định của MAX cần xét.

Nếu mọi nút đều mở rộng hết và cây không hợp nhất các trạng thái trùng nhau, số lá trong trường hợp xấu nhất có bậc:

\[
\boxed{O\big((b_A b_C)^d\big)}.
\]

Nếu mỗi lượt còn có một tầng đối thủ MIN với tối đa `b_M` lựa chọn, một cận tương ứng là `O((b_A b_M b_C)^d)` khi **d** được hiểu là số chu kỳ đầy đủ MAX–MIN–CHANCE. Các biểu thức này phụ thuộc rõ vào cách đếm **độ sâu** và **thứ tự các tầng**, nên không có một cận duy nhất cho mọi dạng cây expectimax.

Duyệt đệ quy theo chiều sâu dùng bộ nhớ theo **độ cao cây** cho ngăn xếp lời gọi, ngoài phần dữ liệu cây và danh sách con mà chương trình đã xây dựng. Nếu dựng sẵn toàn bộ cây, bộ nhớ lưu cây vẫn có thể tăng theo số nút. **Bộ nhớ đệm (memoization/transposition table)** có thể tiết kiệm tính toán nếu các nhánh dẫn đến cùng trạng thái và cùng độ sâu còn lại; khóa phải gồm các thông tin ảnh hưởng tới lượt chơi, xác suất và giá trị tương lai.

### 8.2. Cắt tỉa như alpha–beta có dùng nguyên xi không?

Trong minimax, alpha–beta pruning có thể bỏ qua một số nhánh mà không đổi quyết định tối ưu khi đã có đủ cận trên/cận dưới. Với nút CHANCE, một nhánh chưa xét vẫn có thể đóng góp một lượng lớn hoặc nhỏ vào **tổng kỳ vọng**. Vì vậy **không thể áp dụng máy móc quy tắc alpha–beta của minimax** rồi coi kết quả expectimax là chính xác.

Có thể thiết kế **cắt tỉa có cận** nếu biết giới hạn hữu hạn của utility và trọng số xác suất, từ đó suy ra cận cho những phần kỳ vọng chưa tính. Khi không có cận hợp lệ, bỏ nhánh ngẫu nhiên có thể làm thay đổi lựa chọn tại MAX. Đây là lý do nên ưu tiên tính đúng kỳ vọng trước khi tối ưu hóa.

### 8.3. Không gian kết quả quá lớn

Khi một hành động có quá nhiều kết quả hoặc xác suất được cho bởi phân phối liên tục, liệt kê hết các nhánh CHANCE có thể không khả thi. Một lựa chọn là lấy mẫu Monte Carlo:

\[
\widehat V_{\mathrm{chance}}
=\frac1N\sum_{i=1}^{N}V(c_i),
\qquad c_i\sim P(\cdot\mid n).
\]

Nếu các mẫu độc lập từ đúng phân phối và có phương sai hữu hạn, sai số chuẩn của trung bình mẫu giảm theo cỡ `1/\sqrt N` (hệ số phụ thuộc độ lệch chuẩn của lợi ích). Đây là **ước lượng**, không phải phép tính expectimax chính xác và có sai số lấy mẫu. Khi tối ưu cả quyết định và kết quả ngẫu nhiên ở nhiều tầng, có thể cân nhắc những cách tìm kiếm theo mẫu như Monte Carlo Tree Search, nhưng phải xác định rõ cơ chế chọn/khai phá và cách đánh giá để tránh thiên lệch.

## 9. Lỗi thường gặp khi triển khai expectimax

| Nhầm lẫn hoặc lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng `max` cho CHANCE | Giả định tác nhân tự chọn kết quả may mắn | Tính `\sum p_i V_i` |
| Dùng `min` cho mọi bất định | Xem ngẫu nhiên thành đối thủ luôn gây kết quả tệ nhất | Phân biệt CHANCE với MIN; chọn mô hình theo mục tiêu |
| Xác suất ở CHANCE không cộng thành 1 | Giá trị kỳ vọng sai thang đo | Kiểm tra phân phối và mọi kết quả thiếu |
| Coi xác suất hành động đối thủ là luật chơi cố định | Đánh giá quá lạc quan khi đối thủ thay đổi | Nêu rõ mô hình hành vi và kiểm tra với đối thủ mới |
| Lá dùng điểm từ các góc nhìn khác nhau | MAX tối ưu một đại lượng không nhất quán | Quy đổi mọi utility về cùng phía và cùng thang đo |
| Cộng thưởng một bước hai lần | Giá trị nhánh bị tăng sai | Thống nhất thưởng tức thời, terminal và chiết khấu |
| Dùng heuristic quá ngắn hạn ở cutoff | Dễ chọn nhánh tốt trước mắt nhưng thua về sau | Kiểm tra các độ sâu và chất lượng hàm đánh giá |
| Bỏ qua giới hạn an toàn vì kỳ vọng cao | Chọn phương án có xác suất tổn thất không chấp nhận được | Mô hình utility/ràng buộc rủi ro rõ ràng |
| Tối ưu mô hình xác suất trên tập kiểm tra cuối | Đánh giá bị lạc quan, khó khái quát | Phân tách dữ liệu huấn luyện/validation/test |

**Kiểm tra tối thiểu** với một chương trình expectimax: nút CHANCE một kết quả xác suất 1 phải bằng giá trị nút con; hai kết quả bằng xác suất phải ra trung bình cộng; cây toàn MAX phải cho giá trị lớn nhất; cây toàn MIN phải cho giá trị nhỏ nhất; utility âm vẫn được tính chính xác; xác suất sai phải được phát hiện; thay xác suất qua ngưỡng cần làm quyết định đổi theo dự kiến.

## 10. Bài tập thực hành và tự đối chiếu

### Bài 1 — Tính giá trị tại CHANCE

Ở trạng thái hiện tại, MAX có hai hành động:

- A: với xác suất **0,7** nhận **+9**, với xác suất **0,3** nhận **−3**.
- B: chắc chắn nhận **+5**.

1. Tính `V(A)` và `V(B)`.
2. Nếu mục tiêu là tối đa hóa kỳ vọng thì chọn hành động nào?
3. Đặt `p` là xác suất A nhận +9; tìm ngưỡng để A tốt hơn B.

### Bài 2 — Cây có đối thủ MIN và xác suất

Sau mỗi hành động MAX, đối thủ MIN chọn một trong hai phản ứng; một nút CHANCE quyết định lợi ích cuối cùng:

| Hành động MAX | Phản ứng MIN | Kết quả |
| --- | --- | --- |
| X | M | 0,5 nhận +8; 0,5 nhận −2 |
| X | N | 0,25 nhận +16; 0,75 nhận 0 |
| Y | M | 0,75 nhận +5; 0,25 nhận +1 |
| Y | N | 0,5 nhận +6; 0,5 nhận +2 |

Hãy tính từ các nút CHANCE lên MIN rồi tới MAX. MAX sẽ chọn X hay Y nếu MIN chủ động chọn phản ứng bất lợi nhất?

### Bài 3 — Chọn MIN hay CHANCE

Trong một trò chơi, đối thủ có thể **tự chọn** một trong hai hành động. Từ dữ liệu của 1.000 lượt cũ, nhóm phát triển ước lượng đối thủ chọn nước A với xác suất 0,8, nước B với xác suất 0,2. Nêu hai cách mô hình hóa (MIN hoặc chính sách xác suất), mục tiêu tương ứng và rủi ro nếu đối thủ thay đổi chiến thuật.

### Bài 4 — Tìm lỗi trong phân phối

Một nút CHANCE có ba kết quả với xác suất lần lượt `0,2`, `0,5`, `0,4` và lợi ích `10`, `0`, `−5`. Có thể tính trực tiếp kỳ vọng như một nút xác suất hợp lệ không? Cần làm gì trước khi dùng trong cây?

### Bài 5 — Kỳ vọng và rủi ro

Xét hai hành động A chắc chắn nhận +5, B nhận +12 với xác suất 0,5 hoặc −2 với xác suất 0,5.

1. So sánh kỳ vọng của A và B.
2. Một tác nhân không chấp nhận khả năng nhận lợi ích âm có thể chọn B không? Vì sao?
3. Gợi ý cách thay đổi hàm mục tiêu hoặc điều kiện hợp lệ để mô hình phản ánh yêu cầu đó.

### Bài 6 — Mở rộng thuật toán

Sử dụng hàm Python ở mục 6:

1. Tạo một gốc MAX chứa hai nút MIN và các nút CHANCE tương ứng với Bài 2; kiểm tra giá trị trả về.
2. Thay xác suất thành công của Tấn công trong ví dụ mục 3 thành 0,5; thay thất bại thành 0,5. Hành động tốt nhất có thay đổi không?
3. Giải thích vì sao không nên tái sử dụng cache giữa hai trạng thái có cùng bàn cờ nhưng **khác lượt người chơi** hoặc khác số bước còn lại.

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1.** `V(A)=0{,}7(9)+0{,}3(-3)=5{,}4`; `V(B)=5`, nên chọn A theo kỳ vọng. Với xác suất thành công `p`, `V(A)=9p-3(1-p)=12p-3`. A tốt hơn B khi `12p-3>5`, tức `p>2/3`.

**Bài 2.** Kỳ vọng sau X–M là `0{,}5(8)+0{,}5(-2)=3`; X–N là `0{,}25(16)+0{,}75(0)=4`. MIN chọn `\min(3,4)=3`. Sau Y–M là `0{,}75(5)+0{,}25(1)=4`; Y–N là `0{,}5(6)+0{,}5(2)=4`. MIN chọn giá trị 4. MAX chọn `Y` với giá trị `\max(3,4)=4`.

**Bài 3.** Dùng MIN nếu cần chống lại đối thủ tối ưu trong trò chơi zero-sum; dùng CHANCE theo chính sách `(0,8;0,2)` nếu muốn tối ưu kỳ vọng trước mẫu hành vi đó và có bằng chứng phân phối phù hợp. Nếu đối thủ thay đổi chiến thuật, chính sách học từ lịch sử có thể dự đoán sai; một chiến lược tối ưu theo kỳ vọng lịch sử không nhất thiết chống chịu được đối thủ mới.

**Bài 4.** Tổng `0{,}2+0{,}5+0{,}4=1{,}1` nên đây **không phải phân phối hợp lệ**. Cần kiểm tra nguồn xác suất, xác định kết quả có trùng hoặc thiếu không, sửa dữ liệu/mô hình theo ý nghĩa xác suất rồi mới tính kỳ vọng. Không tự động chia cho 1,1 nếu chưa biết nguyên nhân sai.

**Bài 5.** Cả A và B có kỳ vọng bằng 5. Nếu luật chơi/yêu cầu nghiêm cấm lợi ích âm, B không hợp lệ vì có 50% nhận −2. Có thể loại B khỏi hành động hợp lệ hoặc định nghĩa utility/hàm rủi ro phù hợp; khi đó quyết định không chỉ dựa vào kỳ vọng điểm thô.

**Bài 6.** (1) Cây expectiminimax có giá trị gốc **4**, chọn Y. (2) Tấn công kỳ vọng `0{,}5(10)+0{,}5(-5)=2{,}5`, thấp hơn Phòng thủ 3, nên chuyển sang Phòng thủ. (3) Lượt người chơi và độ sâu còn lại quyết định hành động tiếp theo cũng như giá trị; cache theo bàn cờ đơn thuần có thể tái sử dụng sai kết quả của nút MAX/MIN hoặc của độ sâu khác nhau.

</details>

## Tổng kết

**Expectimax** đánh giá các quyết định trong môi trường ngẫu nhiên bằng cách **lấy cực đại ở nút MAX và lấy kỳ vọng có trọng số ở nút CHANCE**. Giá trị tại gốc thể hiện lợi ích kỳ vọng theo mô hình xác suất và thước đo lợi ích đã chọn. Nó không bảo đảm kết quả của **một lần chơi** sẽ bằng giá trị kỳ vọng.

Khi có đối thủ zero-sum tối ưu, cần thêm nút **MIN**, tạo thành **expectiminimax**. Nếu thay đối thủ bằng phân phối hành vi, ta đang giả định một chính sách xác suất cụ thể, cần được kiểm chứng và theo dõi khi môi trường thay đổi.

Để áp dụng vào bài toán thực tế, hãy xác định rõ **trạng thái**, **hành động**, **xác suất kết quả**, **hàm chuyển**, **utility** và **giới hạn tìm kiếm**. Kiểm tra chất lượng xác suất và hàm đánh giá trên dữ liệu phù hợp quan trọng không kém việc tính đúng công thức kỳ vọng; đó cũng là bước liên kết tìm kiếm đối kháng với học máy, phân tích sai số và khả năng khái quát hóa.
