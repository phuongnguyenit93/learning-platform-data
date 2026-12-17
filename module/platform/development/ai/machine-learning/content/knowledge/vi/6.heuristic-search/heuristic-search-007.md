# Hill climbing, cực trị cục bộ và random restart

## Mục tiêu học tập

Trong nhiều bài toán AI, ta cần tìm **một cấu hình có chất lượng cao** thay vì phải biết toàn bộ đường đi từ trạng thái đầu tới đích. Ví dụ: phân công công việc để giảm thời gian chờ, bố trí lịch học tránh xung đột, lựa chọn tham số cho mô hình hoặc xếp các quân hậu để không tấn công nhau. Khi không thể thử hết mọi phương án, một chiến lược đơn giản là bắt đầu từ một cấu hình, xem xét các phương án **lân cận** rồi liên tục chuyển sang phương án tốt hơn. Đó là **hill climbing (leo đồi)**.

Sau bài học, bạn có thể:

1. Mô tả bài toán tối ưu tìm kiếm cục bộ bằng **trạng thái**, **hàm đánh giá** và **quan hệ lân cận**.
2. Mô phỏng và cài đặt hill climbing, giải thích điều kiện dừng cùng sự khác nhau giữa cực trị **cục bộ** và **toàn cục**.
3. Nhận diện **đỉnh cục bộ**, **vùng bằng phẳng (plateau)** và **sườn hẹp (ridge/shoulder)** gây khó cho tìm kiếm.
4. Giải thích cách **random restart** tăng cơ hội tìm nghiệm tốt và tính xác suất thành công khi có những giả định phù hợp.
5. Chọn biến thể, ngân sách chạy và phương pháp đánh giá phù hợp; hiểu giới hạn của hill climbing khi xử lý các bài toán AI và tối ưu học máy.

Bài nằm trong chương **Tìm kiếm heuristic** của module **AI_MACHINE_LEARNING**. Kiến thức này kết nối việc mô hình hóa yêu cầu thực tế thành bài toán tìm kiếm với việc chọn hàm mục tiêu, tối ưu, phân tích sai số và đánh giá khả năng khái quát hóa. Hill climbing là phương pháp **tìm kiếm/tối ưu**, không tự nó huấn luyện được mô hình từ dữ liệu nếu chưa định nghĩa tham số, phép đánh giá và mục tiêu cụ thể.

## 1. Bài toán tối ưu cục bộ gồm những thành phần nào?

Xét một bài toán phân công việc cho nhân viên. Một **trạng thái** có thể là bảng phân công hiện tại; một **hàng xóm** có thể thu được bằng cách chuyển một công việc sang người khác hoặc đổi chỗ hai công việc; **hàm đánh giá** đo chất lượng lịch. Thay vì liệt kê toàn bộ lịch khả dĩ, ta thử cải thiện lịch hiện tại từng bước.

Định nghĩa:

- `S`: tập trạng thái/cấu hình được phép xét.
- `s_0\in S`: trạng thái khởi đầu.
- `N(s)\subseteq S`: tập trạng thái lân cận có thể tới bằng một phép thay đổi nhỏ từ `s`.
- `f:S\to\mathbb R`: hàm đánh giá, với quy ước **giá trị lớn hơn là tốt hơn**.

Mục tiêu lý tưởng:

\[
s^\star \in \operatorname*{arg\,max}_{s\in S} f(s).
\]

Hill climbing chỉ quan sát những hàng xóm có thể tiếp cận từ trạng thái hiện tại. Một bước chuyển hợp lệ theo **strict improvement** là:

\[
s_{t+1}\in N(s_t),\qquad f(s_{t+1})>f(s_t).
\]

Nếu bài toán gốc là **tối thiểu hóa** chi phí `C(s)`, có thể đặt `f(s)=-C(s)` và chuyển về bài toán tối đa hóa. Cũng có thể giữ `C(s)` rồi chọn hàng xóm có chi phí **nhỏ hơn**; quan trọng là nhất quán về hướng so sánh.

| Thành phần | Ví dụ xếp lịch | Điều cần làm rõ |
| --- | --- | --- |
| Trạng thái `s` | Một lịch phân công hoàn chỉnh | Mỗi lịch cần có biểu diễn đủ để tính chi phí và kiểm tra hợp lệ |
| Hàng xóm `N(s)` | Đổi một ca, hoán đổi hai ca | Phép di chuyển có bảo toàn ràng buộc bắt buộc không? |
| Hàm `f(s)` | Âm tổng chi phí, hoặc điểm chất lượng | Điểm cao hơn có thực sự tốt hơn theo mục tiêu nghiệp vụ? |
| Điều kiện dừng | Không có hàng xóm cải thiện; hết ngân sách | Có cần đạt ngưỡng chấp nhận, giới hạn thời gian hoặc số bước? |
| Kết quả | Lịch tốt nhất đã gặp | Có phải nghiệm hợp lệ? Có chứng minh được tối ưu không? |

**Ràng buộc cứng** như “nhân viên không được làm hai ca trùng thời gian” cần được bảo đảm bằng cách chỉ sinh hàng xóm hợp lệ hoặc kiểm tra và loại hàng xóm không hợp lệ. Việc phạt vi phạm bằng một hệ số hữu hạn chỉ tạo **ràng buộc mềm** trong hàm điểm; nếu chọn hệ số không phù hợp, thuật toán có thể trả về cấu hình vi phạm quy định.

### Khác tìm kiếm đường đi thế nào?

DFS, BFS hay A* thường nhằm trả lời “Làm thế nào đi từ đầu tới đích?” hoặc “Đường đi nào có chi phí thấp nhất?”. Hill climbing thường trả lời “Cấu hình nào đủ tốt?” và có thể chỉ cần giữ **trạng thái hiện tại** cùng điểm số. Chuỗi bước đi có thể hữu ích để giải thích, nhưng không phải đầu ra bắt buộc.

Hill climbing thuộc nhóm **local search** vì nó ra quyết định bằng vùng lân cận, không duy trì toàn bộ cây tìm kiếm như các thuật toán đường đi.

## 2. Nguyên lý hill climbing

Hình dung mỗi cấu hình là một vị trí trên địa hình: độ cao của nó bằng `f(s)`. Từ vị trí hiện tại, thuật toán xem các vị trí xung quanh, chọn một vị trí tốt hơn rồi đi tiếp. Khi không còn bước nào **cải thiện nghiêm ngặt**, một lượt leo đồi kết thúc.

```mermaid
flowchart TD
    A["Chọn trạng thái khởi đầu s"] --> B["Đánh giá f(s) và các hàng xóm N(s)"]
    B --> C{"Có hàng xóm với điểm cao hơn?"}
    C -->|"Có"| D["Chọn hàng xóm cải thiện theo chiến lược"]
    D --> E["Cập nhật s rồi tiếp tục"]
    E --> B
    C -->|"Không"| F["Kết thúc lượt: trả về s"]
```

### Hai biến thể cơ bản

**Steepest-ascent hill climbing** (chọn bước tăng mạnh nhất): kiểm tra tất cả hàng xóm, chọn hàng xóm có `f` lớn nhất trong số các hàng xóm, và chỉ chuyển nếu điểm của nó vượt điểm hiện tại. Nếu có nhiều hàng xóm cùng điểm lớn nhất, cần quy định cách phá hòa (chẳng hạn theo thứ tự hoặc ngẫu nhiên). Biến thể này còn thường được gọi là *best-improvement*.

**First-choice hill climbing** (chọn cải thiện đầu tiên): xét hàng xóm theo một thứ tự, thường được xáo trộn/ngẫu nhiên hóa, gặp hàng xóm tốt hơn đầu tiên thì chuyển ngay. Phương pháp có thể tiết kiệm số lần đánh giá khi một trạng thái có rất nhiều hàng xóm nhưng mỗi bước chưa chắc có mức tăng tốt nhất.

Hai biến thể chỉ bảo đảm **cải thiện điểm của mỗi bước được chấp nhận**, không bảo đảm đi tới cực đại toàn cục.

### Mã giả cho phiên bản chọn tăng mạnh nhất

```text
HILL_CLIMB(start, neighbors, score):
    current = start
    lặp:
        best_neighbor = hàng xóm có điểm cao nhất trong neighbors(current)
        nếu không có hàng xóm:
            trả về current
        nếu score(best_neighbor) <= score(current):
            trả về current
        current = best_neighbor
```

Mã giả dùng phép so sánh **nghiêm ngặt**. Nhờ thế, với **số trạng thái hữu hạn** và `f` được đánh giá xác định/không đổi, thuật toán không thể đi mãi qua các trạng thái có điểm tăng nghiêm ngặt: mỗi lượt sẽ dừng sau hữu hạn bước. Nếu không gian liên tục, hàm đánh giá thay đổi do nhiễu hoặc quy tắc nhận bước khác đi, cần điều kiện dừng bổ sung.

## 3. Ví dụ bằng số: cực đại cục bộ khác cực đại toàn cục

Giả sử một tham số quyết định chỉ được chọn trong mười giá trị nguyên `x\in\{0,1,\dots,9\}`, với điểm chất lượng (giả định):

| `x` | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `f(x)` | 1 | 4 | 7 | 5 | 2 | 4 | 6 | **9** | 8 | 7 |

Hàng xóm của `x` là các giá trị `x-1` và `x+1` còn thuộc miền `[0,9]`. Đây là một bề mặt chất lượng giả định để minh họa thuật toán, không phải kết quả đo từ mô hình thật.

```text
Điểm
 9 |                       ●  (x=7: tốt nhất toàn cục)
 8 |                          ●
 7 |       ●                    ●
 6 |                    ●
 5 |          ●
 4 |    ●           ●
 3 |
 2 |             ●
 1 | ●
   +---------------------------------
     0  1  2  3  4  5  6  7  8  9   x
```

Lần leo đồi thứ nhất, bắt đầu `x=0`:

\[
0\ (f=1)\ \longrightarrow\ 1\ (f=4)\
\longrightarrow\ 2\ (f=7).
\]

Tại `x=2`, hai hàng xóm là `x=1` có điểm 4 và `x=3` có điểm 5: đều kém 7. Thuật toán **dừng ở `x=2`**, một **cực đại cục bộ**.

Lần leo đồi thứ hai, bắt đầu `x=6`:

\[
6\ (f=6)\longrightarrow 7\ (f=9).
\]

Tại `x=7`, cả hai hàng xóm `x=6` (6 điểm) và `x=8` (8 điểm) đều không tốt hơn. Lần này kết quả là **cực đại toàn cục** vì điểm 9 lớn nhất trong toàn bộ miền đã định nghĩa.

**Điều đáng chú ý:** cùng một hàm điểm, cùng một quy tắc lân cận và cùng một thuật toán, **trạng thái khởi đầu khác nhau dẫn tới nghiệm khác nhau**.

### Phân biệt chính xác các loại cực trị

Với bài toán **tối đa hóa**, `s` là **cực đại cục bộ theo lân cận `N`** khi:

\[
\forall u\in N(s),\quad f(s)\ge f(u).
\]

Nó là **cực đại toàn cục** khi:

\[
\forall u\in S,\quad f(s)\ge f(u).
\]

Mọi cực đại toàn cục đều là cực đại cục bộ theo bất kỳ lân cận hợp lệ nào; chiều ngược lại **không đúng**. Nếu tất cả hàng xóm đều có điểm **nhỏ hơn** thì gọi là cực đại cục bộ *nghiêm ngặt*; nếu một số hàng xóm **bằng điểm**, thuật toán strict-improvement vẫn có thể dừng nhưng chưa chắc ở đỉnh tách biệt.

Khái niệm cục bộ **phụ thuộc trực tiếp vào cách định nghĩa `N(s)`**. Nếu ta cho phép nhảy xa hơn một bước, vị trí vốn là cực đại cục bộ dưới lân cận `\pm1` có thể không còn là cực đại cục bộ theo lân cận mới.

## 4. Vì sao hill climbing có thể bị kẹt?

### 4.1. Local maximum / local minimum

Một đỉnh cục bộ có điểm cao hơn mọi hàng xóm gần kề nhưng vẫn thấp hơn đỉnh ở nơi khác. Trong ví dụ, `x=2` có `f=7` và không có bước tăng một đơn vị nào dẫn ra phía `x=7`: muốn tới đó phải chấp nhận bước xuống qua vùng có điểm thấp hơn.

Nếu mục tiêu là **tối thiểu hóa** `C(s)`, hiện tượng tương tự được gọi là **cực tiểu cục bộ (local minimum)**. Không được nhầm đỉnh/đáy khi đổi dấu hàm mục tiêu.

### 4.2. Plateau / vùng bằng phẳng

Nhiều hàng xóm có cùng giá trị `f`. Ví dụ:

```text
x:    0   1   2   3   4   5
f(x): 1   3   3   3   5   4
```

Nếu bắt đầu ở `x=1`, thuật toán **chỉ nhận bước tốt hơn nghiêm ngặt** sẽ dừng tại điểm 3, dù đi ngang qua `x=2`, `x=3` rồi tăng tới `x=4` có thể đạt điểm 5.

Một biến thể cho phép **sideways moves** (bước ngang bằng điểm) giúp băng qua plateau, nhưng nếu cho phép vô hạn, nó có thể đi vòng trong vùng bằng phẳng. Cần giới hạn số bước ngang, đánh dấu trạng thái trên hành trình hoặc quy định dừng phù hợp.

### 4.3. Ridge / sườn hẹp và cấu trúc lân cận khó đi

Trong không gian nhiều chiều, hướng cải thiện có thể nằm dọc một dải hẹp mà các phép di chuyển được phép lại đi lệch khỏi dải này. Nếu chỉ đổi từng biến một, thuật toán có thể tiến rất chậm, dao động khi có nhiễu hoặc không tìm được hướng cải thiện rõ ràng. Thay đổi **neighborhood** (cho phép hoán đổi hai biến, đổi cả một nhóm, dùng bước phối hợp) đôi khi hiệu quả hơn tăng số vòng lặp.

### 4.4. Nhiễu trong đánh giá và hàm mục tiêu sai

Trong tối ưu siêu tham số học máy, cùng một cấu hình có thể cho điểm khác nhau do phép chia dữ liệu, khởi tạo mô hình hoặc huấn luyện ngẫu nhiên. Nếu chọn bước dựa trên **một kết quả đo nhiễu**, thuật toán có thể nhận một cải thiện giả. Ngoài ra, một hàm điểm không phản ánh ràng buộc thực tế sẽ hướng thuật toán tới phương án sai dù quá trình leo đồi vận hành chính xác.

Các vấn đề này cần xử lý bằng thiết kế hàm mục tiêu và đánh giá ổn định, không thể được giải quyết hoàn toàn chỉ bằng cách tăng số lần khởi động.

## 5. Random restart: thử leo từ nhiều điểm xuất phát

**Random-restart hill climbing** thực hiện nhiều lượt leo đồi, mỗi lượt bắt đầu từ **một trạng thái khởi đầu mới được lấy mẫu ngẫu nhiên**. Thuật toán giữ nghiệm tốt nhất đã tìm được qua các lượt:

```mermaid
flowchart TD
    A["Đặt best = chưa có; số lượt r"] --> B["Lấy mẫu trạng thái khởi đầu mới"]
    B --> C["Chạy một lượt hill climbing"]
    C --> D["So sánh và lưu nghiệm tốt nhất"]
    D --> E{"Đã đủ r lượt hoặc đạt ngân sách?"}
    E -->|"Chưa"| B
    E -->|"Rồi"| F["Trả về nghiệm tốt nhất trong các lượt"]
```

Thay vì cố đi ra khỏi cực đại cục bộ bằng một chuỗi bước xuống điểm, ta **khởi đầu lại ở một vùng khác**. Đây là cơ chế **đa dạng hóa**. Nó không bảo đảm mọi lượt sẽ tới cùng nghiệm hoặc mỗi lượt đều cải thiện kết quả tốt nhất.

### 5.1. Mô phỏng random restart trên ví dụ 10 trạng thái

Xét lại bảng điểm ở mục 3, với quy tắc luôn chọn hàng xóm có điểm cao nhất và chỉ chuyển nếu cải thiện:

| Trạng thái khởi đầu | Đường leo điển hình | Trạng thái cuối | Điểm cuối |
| --- | --- | --- | ---: |
| 0 | `0→1→2` | 2 | 7 |
| 1 | `1→2` | 2 | 7 |
| 2 | `2` | 2 | 7 |
| 3 | `3→2` | 2 | 7 |
| 4 | `4→3→2` | 2 | 7 |
| 5 | `5→6→7` | 7 | **9** |
| 6 | `6→7` | 7 | **9** |
| 7 | `7` | 7 | **9** |
| 8 | `8→7` | 7 | **9** |
| 9 | `9→8→7` | 7 | **9** |

Với **khởi đầu được chọn đều** từ `0,\ldots,9`, đúng 5 trong 10 điểm xuất phát dẫn tới nghiệm toàn cục `x=7`. Xác suất một lượt thành công là `p=5/10=0{,}5`.

Ví dụ thực hiện ba lượt từ các điểm `0`, `4`, `6` thì kết quả tương ứng là `2` (điểm 7), `2` (điểm 7) và `7` (điểm 9). Kết quả tổng hợp là **`x=7, f=9`**, dù hai lượt đầu bị mắc ở cực đại cục bộ.

### 5.2. Xác suất thành công sau nhiều lần khởi động

Giả sử mỗi lượt:

1. Lấy mẫu **độc lập** với các lượt trước, từ **cùng một phân phối khởi đầu**.
2. Có xác suất `p` đi đến một nghiệm đạt tiêu chí thành công đã xác định.
3. Hoàn thành một lượt theo quy tắc như nhau; sự kiện thành công không thay đổi xác suất qua các lượt.

Khi đó xác suất **không** thành công trong một lượt là `1-p`, trong `r` lượt là `(1-p)^r`. Vì thế:

\[
\boxed{P(\text{ít nhất một lần thành công sau }r\text{ lượt})=1-(1-p)^r}.
\]

Với `p=0{,}5`:

| Số lượt độc lập `r` | Xác suất tìm thấy đỉnh toàn cục ít nhất một lần |
| ---: | ---: |
| 1 | 50% |
| 2 | 75% |
| 3 | 87,5% |
| 4 | 93,75% |
| 5 | 96,875% |

Nếu `0<p\le1` không đổi, **số lượt đến thành công đầu tiên** tuân theo phân phối hình học với kỳ vọng `E[R]=1/p`, khi cho phép lặp tới khi thành công. Đó là kỳ vọng số **lượt**, không phải kỳ vọng thời gian: mỗi lượt có thể tốn số bước và số phép đánh giá khác nhau.

**Không được lấy công thức này làm cam kết** cho bài toán thực tế nếu `p` chưa biết, các khởi đầu không độc lập, hoặc số bước mỗi lượt bị cắt bởi ngân sách. Nếu `p=0` (phân phối khởi đầu không bao giờ dẫn tới vùng nghiệm tốt), tăng `r` cũng không giúp. Nếu thời gian chỉ đủ cho vài lượt, xác suất tìm đúng nghiệm toàn cục vẫn có thể rất thấp.

## 6. Cài đặt hill climbing và random restart bằng Python

Đoạn mã dưới đây là ví dụ hoàn chỉnh cho bài toán một chiều ở mục 3. Dùng `random.Random(seed)` để có thể tái hiện chuỗi lấy mẫu khi muốn kiểm tra. Trạng thái là chỉ số nguyên, hàng xóm nằm ngay bên trái/phải và hàm điểm lấy từ danh sách cố định.

```python
import random


SCORES = [1, 4, 7, 5, 2, 4, 6, 9, 8, 7]


def hill_climb(scores: list[float], start: int) -> tuple[int, list[int]]:
    """Steepest-ascent; chỉ chấp nhận bước tăng điểm nghiêm ngặt."""
    if not scores:
        raise ValueError("Danh sách điểm không được rỗng")
    if not 0 <= start < len(scores):
        raise ValueError("Trạng thái bắt đầu nằm ngoài miền")

    current = start
    path = [current]

    while True:
        candidates = [
            i for i in (current - 1, current + 1)
            if 0 <= i < len(scores)
        ]
        if not candidates:
            return current, path

        # Khi bằng điểm, max chọn phần tử xuất hiện trước (bên trái).
        neighbor = max(candidates, key=lambda i: scores[i])
        if scores[neighbor] <= scores[current]:
            return current, path

        current = neighbor
        path.append(current)


def random_restart(
    scores: list[float],
    restarts: int,
    seed: int = 7,
) -> tuple[int, list[tuple[int, int, list[int]]]]:
    """Chạy nhiều lượt; trả nghiệm tốt nhất và lịch sử các lượt."""
    if not scores:
        raise ValueError("Danh sách điểm không được rỗng")
    if restarts <= 0:
        raise ValueError("Cần ít nhất một lượt")

    rng = random.Random(seed)
    best_state = None
    history = []

    for _ in range(restarts):
        start = rng.randrange(len(scores))
        end, path = hill_climb(scores, start)
        history.append((start, end, path))

        if best_state is None or scores[end] > scores[best_state]:
            best_state = end

    assert best_state is not None
    return best_state, history


# Những lượt xác định để quan sát cơ chế.
for start in [0, 4, 6]:
    end, path = hill_climb(SCORES, start)
    print(f"Start={start}: {path} -> end={end}, score={SCORES[end]}")

# Những lượt khởi đầu ngẫu nhiên (có seed để tái hiện).
best, trials = random_restart(SCORES, restarts=5, seed=7)
print("Các lượt:", trials)
print(f"Tốt nhất: x={best}, f(x)={SCORES[best]}")
```

Đầu ra chắc chắn cho ba lượt chỉ định:

```text
Start=0: [0, 1, 2] -> end=2, score=7
Start=4: [4, 3, 2] -> end=2, score=7
Start=6: [6, 7] -> end=7, score=9
```

Phần random restart in ra cả **trạng thái khởi đầu**, **trạng thái kết thúc** và **đường leo** của từng lượt để kiểm tra được kết quả. `seed` phục vụ tái hiện thử nghiệm; nhiều lần chạy với **cùng seed** cho cùng dãy khởi đầu trong cùng môi trường thực thi. Khi đo hiệu quả thật, nên đánh giá trên **nhiều seed** khác nhau và báo cáo mức biến thiên, thay vì chọn một seed cho kết quả đẹp.

### Việc đánh dấu `visited` khác gì với tìm kiếm đồ thị?

Trong phiên bản strict-improvement và điểm xác định, thuật toán không thể quay lại một trạng thái có cùng điểm đã gặp vì mọi bước đều **tăng điểm**. Ta không nhất thiết cần tập `visited` để chặn chu trình trong một lượt. Tuy nhiên, nếu cho phép bước ngang hoặc bước giảm, cần cơ chế ngăn lặp trạng thái hoặc giới hạn bước. Tập đã thăm **toàn cục giữa các lượt restart** lại có thể vô tình cấm một khởi đầu tốt; thông thường mỗi lượt được chạy độc lập và chỉ chia sẻ **nghiệm tốt nhất**.

## 7. Thiết kế hill climbing cho một bài toán AI thực tế

### Ví dụ: giảm xung đột trong lịch phân công

Giả sử có `n` công việc và `m` nhân viên. Một trạng thái `s` mô tả ai được giao công việc nào. Mục tiêu là tạo lịch hợp lệ có tổng thời gian chờ thấp:

1. **Biểu diễn trạng thái:** mảng phân công có `n` vị trí; mỗi vị trí chứa chỉ số nhân viên (và ca nếu cần).
2. **Điều kiện hợp lệ:** một nhân viên không được nhận hai công việc trùng thời gian, phải đúng kỹ năng, không vượt năng lực. Lựa chọn sinh **chỉ các hàng xóm hợp lệ** giúp tránh phương án sai quy định.
3. **Hàm đánh giá:** `f(s)=-\text{tổng thời gian chờ}(s)`. Nếu còn các mục tiêu như cân bằng tải, cần định nghĩa rõ trọng số, đơn vị và mức độ ưu tiên.
4. **Hàng xóm:** chuyển một công việc sang người đủ điều kiện khác hoặc hoán đổi hai công việc nếu lịch mới hợp lệ.
5. **Khởi tạo:** tạo nhiều lịch hợp lệ đủ đa dạng, có thể từ thuật toán xây dựng ngẫu nhiên hoặc một quy tắc nghiệp vụ đơn giản.
6. **Tối ưu:** chạy hill climbing trên mỗi lịch khởi đầu, giới hạn số lần đánh giá/ thời gian; lưu lịch tốt nhất **đã được kiểm tra hợp lệ**.
7. **Đánh giá:** so sánh với lịch ban đầu, chiến lược tham lam đơn giản và (nếu khả thi trên bài nhỏ) nghiệm tối ưu tính bằng bộ giải chính xác.

Thay đổi cách định nghĩa **hàng xóm** có thể thay đổi mạnh kết quả: nếu chỉ chuyển một công việc thì nhiều lịch tốt có thể bị ngăn bởi những bước trung gian kém hơn; nếu cho phép hoán đổi hai công việc, một bước có thể cải thiện mà không vi phạm giới hạn.

### Ví dụ khác: bài toán tám quân hậu

Với bàn cờ 8×8, biểu diễn một trạng thái bằng **8 vị trí hàng**, mỗi cột có đúng một quân hậu. Một nước đi là chuyển một quân hậu sang hàng khác **trong cùng cột**. Đặt `h(s)` là **số cặp quân hậu tấn công nhau** (cùng hàng hoặc cùng đường chéo); ta cần **tối thiểu hóa `h(s)`**, tương đương tối đa hóa `f(s)=-h(s)`.

Một lượt hill climbing thường chuyển quân hậu để giảm số cặp tấn công. Nếu đạt `h(s)=0`, ta tìm được một cấu hình thỏa yêu cầu. Tuy nhiên, một vị trí có `h(s)>0` vẫn có thể là cực tiểu cục bộ, nên khởi động lại từ cấu hình ngẫu nhiên mới là chiến lược hợp lý. Các trạng thái với 8 quân hậu, mỗi cột đúng một quân, tạo thành không gian hữu hạn `8^8` cấu hình theo biểu diễn này; hill climbing không phải thử hết chúng trong mỗi lượt.

### Có nên dùng hill climbing để tối ưu mô hình học máy?

Có thể dùng local search để thử các lựa chọn rời rạc như số lá của cây, tập đặc trưng hoặc cấu hình thuật toán. Khi đó:

- **Trạng thái** là một cấu hình mô hình hoặc tập đặc trưng.
- **Hàm điểm** là chất lượng trên **tập validation** phù hợp, không phải điểm trên tập test cuối.
- **Hàng xóm** là cấu hình sau một điều chỉnh nhỏ (thêm/bớt đặc trưng, tăng/giảm một tham số rời rạc).
- **Restart** là thử các cấu hình khởi đầu khác nhau để giảm phụ thuộc vào một vùng tìm kiếm.

Với bài toán dự đoán trong thời gian, chia validation theo thời gian khi phù hợp và tránh rò rỉ thông tin tương lai. Tối ưu quá nhiều cấu hình trên cùng một validation set có thể dẫn đến **overfit vào validation**; cần tập test độc lập chỉ dùng để đánh giá cuối. Nếu việc đánh giá tốn nhiều thời gian, cân nhắc giới hạn tổng số lần huấn luyện hoặc sử dụng chiến lược tối ưu phù hợp ngân sách.

## 8. Đánh đổi giữa chất lượng nghiệm và ngân sách tính toán

Gọi:

- `b`: số hàng xóm cần xem xét ở mỗi bước (hoặc cận trên của nó).
- `h`: số bước cải thiện trong một lượt leo đồi.
- `C_f`: chi phí đánh giá hàm `f` cho một trạng thái.
- `r`: số lượt restart.

Với **steepest-ascent**, nếu cần đánh giá tất cả `b` hàng xóm mỗi bước và chi phí sinh hàng xóm là không đáng kể so với đánh giá:

\[
T_{\text{một lượt}} = O(h\,b\,C_f)
\quad\text{và}\quad
T_{\text{r lượt}} = O(r\,h\,b\,C_f)
\]

khi `h`, `b`, `C_f` là các cận/giá trị đại diện cho từng lượt. Nếu các lượt có số bước khác nhau, tổng chi phí chính xác hơn tỉ lệ với `\sum_{j=1}^r h_j b_j C_{f,j}`. Việc sinh hàng xóm, kiểm tra hợp lệ và lưu nghiệm cũng tốn chi phí, phải tính thêm nếu chúng không nhỏ.

Trong triển khai chỉ giữ trạng thái hiện tại, hàng xóm tốt nhất và điểm tương ứng, có thể dùng **bộ nhớ ít** hơn các thuật toán duyệt toàn bộ frontier. Nếu tạo và lưu cùng lúc **mọi** hàng xóm, bộ nhớ phụ trợ có thể tỉ lệ với `b` nhân kích thước mỗi trạng thái. Đoạn mã mục 6 còn lưu lịch sử của đường leo và các lượt, nên dùng bộ nhớ nhiều hơn một triển khai chỉ giữ nghiệm tốt nhất.

### Nên tăng số bước hay tăng số lượt restart?

Không có một đáp án chung. Nếu mỗi lượt thường nhanh chóng gặp cực đại cục bộ, nhiều restart có thể tăng cơ hội khám phá các vùng khác. Nếu hàm điểm có vùng bằng phẳng lớn hoặc một bước tốt cần nhiều đánh giá, thay đổi lân cận hay cho phép một số bước ngang có thể hữu ích hơn chỉ khởi động lại. Nếu tạo trạng thái khởi đầu hợp lệ rất đắt, chạy quá nhiều restart có thể lãng phí.

Một quy trình thực tế:

1. Ấn định **ngân sách công bằng** như số lần đánh giá hàm `f` hoặc tổng thời gian.
2. So sánh cùng ngân sách giữa một lượt dài, nhiều lượt ngắn và các biến thể khác.
3. Lặp lại trên nhiều khởi đầu ngẫu nhiên; báo cáo **điểm tốt nhất**, **trung vị**, độ phân tán và **tỷ lệ đạt ngưỡng**.
4. Nếu biết nghiệm tối ưu trên các bài nhỏ, đo **khoảng cách tới tối ưu**; với bài lớn, so sánh với baseline và cận dưới/cận trên có cơ sở.
5. Phân tích trường hợp thất bại: plateau, hàm điểm nhiễu, lân cận nghèo nàn, khởi tạo kém hoặc hết ngân sách.

Không nên kết luận một phương pháp tốt hơn chỉ từ **một lần chạy** hoặc khi cho một phương pháp nhiều lượt đánh giá hơn.

## 9. So sánh hill climbing với các phương pháp tìm kiếm liên quan

| Phương pháp | Quy tắc chuyển | Điểm mạnh | Hạn chế chính |
| --- | --- | --- | --- |
| Hill climbing | Chỉ nhận trạng thái cải thiện điểm | Đơn giản, ít bộ nhớ, dễ giải thích | Dễ kẹt ở cực trị cục bộ/plateau |
| Hill climbing + random restart | Lặp hill climbing từ nhiều trạng thái khởi đầu | Tăng độ bao phủ các vùng trong không gian tìm kiếm | Cần thêm thời gian; không tự bảo đảm tối ưu toàn cục |
| Sideways-move hill climbing | Cho phép một số bước bằng điểm | Có thể vượt plateau | Nguy cơ vòng lặp; cần giới hạn bước |
| Simulated annealing | Có thể nhận bước kém hơn theo xác suất phụ thuộc mức giảm và nhiệt độ | Có cơ hội thoát đỉnh cục bộ mà không bắt đầu lại | Phụ thuộc lịch giảm nhiệt, ngân sách và tham số |
| Beam search | Giữ nhiều trạng thái ứng viên ở mỗi vòng | Khám phá nhiều phương án song song | Tốn thêm bộ nhớ; beam hữu hạn không đảm bảo tối ưu |
| Tìm kiếm chính xác / bộ giải tối ưu | Khai thác cấu trúc bài toán, đôi khi chứng minh tính tối ưu | Có thể bảo đảm nghiệm/giới hạn theo giả định | Khó mở rộng với nhiều bài toán tổ hợp lớn |

**Hill climbing không phải gradient ascent.** Gradient ascent dùng đạo hàm để xác định hướng tăng của hàm trơn trên miền liên tục; hill climbing thông thường chỉ cần **so sánh điểm của các trạng thái lân cận**, nên có thể áp dụng cho bài toán rời rạc, không có đạo hàm. Cả hai có thể gặp nghiệm cục bộ tùy đặc tính của hàm mục tiêu.

Với **hàm mục tiêu lõm** trên miền khả thi lồi và điều kiện tối ưu thích hợp, cực đại cục bộ cũng là cực đại toàn cục. Nhưng bài toán tổ hợp với quan hệ lân cận tùy chọn thường không có tính chất này; không được mặc định hill climbing tìm tối ưu toàn cục.

## 10. Các nhầm lẫn và lỗi triển khai thường gặp

**“Không còn hàng xóm tốt hơn nghĩa là đã tối ưu.”** Chỉ có thể kết luận **tối ưu cục bộ theo lân cận đã định nghĩa**. Cần chứng cứ thêm để xác nhận tối ưu toàn cục.

**“Random restart chắc chắn tìm nghiệm toàn cục nếu chạy vài lần.”** Sai. Một số khởi đầu có thể nằm trong vùng hút của nghiệm tốt; xác suất thành công phụ thuộc phân phối khởi tạo, cơ chế leo đồi và ngân sách. Công thức `1-(1-p)^r` cần giả định các lượt độc lập, cùng xác suất thành công.

**“Cho bước ngang luôn luôn tốt hơn.”** Nếu không có giới hạn hoặc cách ngăn quay lại trạng thái cũ, bước ngang có thể lặp vô hạn trên plateau.

**“Cứ tăng số restart mà không đổi cách sinh trạng thái.”** Nếu các trạng thái đều khởi đầu gần một nghiệm kém, đa dạng hóa thực tế rất thấp; cần xem lại bộ sinh khởi đầu.

**“Điểm số cao thì lịch chắc chắn hợp lệ.”** Nếu điều kiện hợp lệ chưa được bảo vệ, hàm điểm lớn vẫn có thể gắn với cấu hình vi phạm. Phải kiểm tra ràng buộc cứng riêng.

**“Tối ưu validation càng lâu càng cho mô hình tốt.”** Thử đi thử lại nhiều cấu hình trên cùng validation có thể làm kết quả lệch lạc. Giữ tập test độc lập; ghi lại ngân sách tìm kiếm, seed, cách chia và sai số trên dữ liệu chưa thấy.

**“Mọi trạng thái có cùng điểm là như nhau.”** Chúng có thể có lân cận hoàn toàn khác nhau; một trạng thái trên plateau dẫn được tới vùng tốt, trạng thái khác có thể không.

## 11. Bài tập thực hành và tự đối chiếu

### Bài 1 — Leo đồi từ hai điểm

Với `f(x)` ở mục 3 và lân cận `x\pm1`, chạy steepest-ascent từ `x=3` và `x=9`.

1. Ghi từng trạng thái, điểm số và điểm cuối.
2. Điểm cuối có phải cực đại toàn cục không?
3. Vì sao hai kết quả có thể khác nhau dù thuật toán và hàm điểm không đổi?

### Bài 2 — Plateau

Cho dãy `f(x)=[1,3,3,3,5,4]` tại `x=0,\ldots,5`, lân cận `\pm1`.

1. Chạy strict-improvement hill climbing bắt đầu ở `x=1`.
2. Nếu cho phép nhiều nhất **hai bước ngang liên tiếp** và chọn bước đi về bên phải khi bằng điểm, có thể tới điểm nào?
3. Cần quy tắc nào để tránh di chuyển mãi trên vùng bằng phẳng?

### Bài 3 — Xác suất random restart

Giả sử trong một bài toán độc lập khác, mỗi lượt khởi đầu ngẫu nhiên có xác suất `p=0{,}2` đạt ngưỡng chất lượng yêu cầu. Các lượt độc lập và có cùng `p`.

1. Tính xác suất tìm thấy ít nhất một nghiệm đạt yêu cầu sau 3 lượt.
2. Cần ít nhất bao nhiêu lượt để xác suất này **đạt hoặc vượt 90%**?
3. Kỳ vọng số lượt đến khi thành công đầu tiên là bao nhiêu nếu không giới hạn lượt?

### Bài 4 — Mô hình hóa và ràng buộc

Một doanh nghiệp muốn sắp lịch giao hàng với điều kiện mỗi nhân viên chỉ được làm một ca tại một thời điểm và tối thiểu tổng thời gian giao.

1. Đề xuất biểu diễn trạng thái, hàm điểm và hai loại thay đổi lân cận.
2. Ràng buộc nào phải bảo đảm tuyệt đối khi sinh hàng xóm?
3. Nêu cách đánh giá hill climbing + random restart công bằng với một baseline tham lam.

### Bài 5 — Phân tích code

Trong mã phần 6, trả lời:

1. Vì sao điều kiện dừng là `scores[neighbor] <= scores[current]`?
2. Nếu muốn tìm **cực tiểu** của một danh sách chi phí, bạn cần thay những phép so sánh nào?
3. Vì sao không nên dùng chung một tập `visited` để cấm tất cả trạng thái đã gặp qua mọi lượt restart?

<details>
<summary>Gợi ý đáp án tự đối chiếu</summary>

**Bài 1:** Bắt đầu `3→2`, dừng ở `x=2,f=7`: cực đại cục bộ. Bắt đầu `9→8→7`, dừng ở `x=7,f=9`: cực đại toàn cục. Kết quả khác nhau vì hai điểm đầu nằm ở hai vùng hút khác nhau của cơ chế đi lên.

**Bài 2:** (1) Dừng ở `x=1,f=3` vì không có hàng xóm điểm cao hơn. (2) Hai bước ngang `1→2→3` rồi một bước tăng `3→4`, đạt `f=5`. (3) Giới hạn số bước ngang, không cho lặp trạng thái trong một lượt và/hoặc đặt ngân sách tổng.

**Bài 3:** (1) `1-(1-0{,}2)^3=1-0{,}8^3=0{,}488`, tức **48,8%**. (2) Cần `r` để `1-0{,}8^r\ge0{,}9`, tức `0{,}8^r\le0{,}1`. Tính `r\ge\log(0{,}1)/\log(0{,}8)\approx10{,}32`, nên ít nhất **11 lượt**. (3) `E[R]=1/0{,}2=5` lượt. Các con số chỉ đúng theo giả định đã cho.

**Bài 4:** Trạng thái là lịch phân công; điểm có thể là âm tổng thời gian giao của các lịch hợp lệ. Hàng xóm: chuyển một đơn sang nhân viên khác đủ điều kiện hoặc hoán đổi hai đơn. Ràng buộc cứng: không trùng ca, đúng kỹ năng, không vượt công suất. So sánh ở cùng số lần đánh giá hoặc tổng thời gian; nhiều seed; báo cáo trung vị, nghiệm tốt nhất, tỷ lệ hợp lệ và thời gian chạy.

**Bài 5:** (1) Khi không có bước **tăng nghiêm ngặt**, lượt leo đồi phải dừng để tránh đi ngang/lặp. (2) Đổi `max` thành `min`, thay điều kiện chấp nhận bằng `cost[neighbor] < cost[current]` và cập nhật nghiệm tốt nhất khi chi phí **nhỏ hơn**. (3) Các lượt cần được phép bắt đầu độc lập ở nhiều vùng, trong đó có thể gồm trạng thái đã thấy ở lượt trước; mục tiêu là giữ nghiệm tốt nhất và khám phá thêm, không phải cấm toàn bộ trạng thái cũ.

</details>

## Tổng kết

- **Hill climbing** cải thiện dần một trạng thái theo hàm đánh giá và quan hệ lân cận; mỗi bước strict-improvement tăng điểm nhưng một lượt có thể dừng ở **cực đại cục bộ**.
- **Plateau, ridge, định nghĩa neighborhood và nhiễu đánh giá** quyết định mức độ dễ kẹt; cải tiến cơ chế sinh hàng xóm đôi khi quan trọng hơn số lần thử.
- **Random restart** chạy nhiều lượt từ các khởi đầu đa dạng rồi giữ nghiệm tốt nhất. Nếu xác suất một lượt thành công là `p` và các lượt độc lập, xác suất thành công ít nhất một lần sau `r` lượt là `1-(1-p)^r`.
- **Chất lượng kết quả** phải được đánh giá cùng ngân sách tính toán, ràng buộc hợp lệ và nhiều lượt khởi tạo; nếu dùng để tối ưu cấu hình học máy, cần bảo vệ tập kiểm tra cuối và kiểm soát overfit vào validation.

Khi chuyển yêu cầu thực tế thành bài toán tìm kiếm heuristic, hãy xác định đúng **trạng thái**, **hàng xóm**, **hàm mục tiêu** và **điều kiện dừng**. Những lựa chọn này quyết định thuật toán có thể khám phá vùng nghiệm tốt hay chỉ lặp lại một cực trị cục bộ.
