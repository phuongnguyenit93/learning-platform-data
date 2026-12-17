# Hiểu checker, sai số cho phép và nhiều đáp án hợp lệ

Một bài nộp không nhất thiết phải in giống hệt phần ví dụ để được chấp nhận. Bài tìm một đường đi có thể có nhiều đường hợp lệ. Bài số thực có thể chấp nhận các giá trị gần đáp án theo một công thức sai số. Ngược lại, chỉ in một giá trị trông gần đúng hoặc một cấu hình có vẻ hợp lý chưa đủ nếu nó vi phạm định dạng, ràng buộc hoặc tính tối ưu.

**Checker** là thành phần kiểm tra đầu ra của chương trình theo quy tắc của bài. Hiểu quy tắc này giúp bạn diễn giải kết quả chấm, viết bộ đối chiếu cục bộ đúng và tránh sửa một nghiệm hợp lệ chỉ vì nó khác đáp án mẫu.

Sau bài học, bạn cần có khả năng:

- Phân biệt so sánh văn bản, so sánh token và kiểm tra theo tính chất.
- Đọc đúng công thức sai số tuyệt đối, sai số tương đối và cách kết hợp chúng.
- Tách tính hợp lệ của nghiệm khỏi điều kiện tối ưu.
- Thiết kế bộ kiểm tra chấp nhận các đáp án khác nhau nhưng đúng.
- Kiểm thử chính bộ checker bằng cả nghiệm đúng và đầu ra cố ý sai.

## 1. Checker đang kiểm tra điều gì?

Có thể xem đầu vào bài toán là `I`, đầu ra của chương trình là `O`. Quy tắc chấm xác định một mệnh đề:

```text
Accept(I, O) = đúng hoặc sai
```

Trong một số bài, checker còn dùng đáp án tham chiếu để biết giá trị tối ưu hoặc giá trị số cần so. Trong bài khác, nó có thể kiểm tra trực tiếp các tính chất của `O` từ `I`.

Đầu ra thường phải đi qua ba lớp:

1. **Đọc được theo định dạng:** đủ trường, đúng kiểu, không có nội dung thừa bị cấm.
2. **Thỏa ràng buộc:** các chỉ số, ký hiệu và cấu trúc nghiệm hợp lệ.
3. **Đạt mục tiêu:** đúng giá trị, nằm trong sai số, tối ưu hoặc thỏa tính chất mà đề yêu cầu.

Đầu ra sai ngay ở lớp đầu không trở thành đúng chỉ vì một số ở giữa trùng đáp án.

## 2. Các kiểu kiểm tra thường gặp

| Kiểu kiểm tra | Điều được so hoặc xác nhận | Điều người làm cần lưu ý |
|---|---|---|
| Văn bản chính xác | Ký tự, dòng và nội dung theo quy tắc cụ thể | Khoảng trắng có thể có ý nghĩa |
| Token chuỗi | Dãy token sau khi tách theo quy tắc | Đổi `YES` thành `Yes` chưa chắc được chấp nhận |
| Giá trị số nguyên | Các trường được phân tích thành số nguyên | Không tự xuất số thực khi đề cần số nguyên |
| Giá trị số thực có sai số | Khoảng cách số học với giá trị tham chiếu | Đọc đúng công thức và ngưỡng |
| Nghiệm dựng hoặc nhiều đáp án | Tính hợp lệ và có thể cả mục tiêu tối ưu | Không so duy nhất với một chuỗi mẫu |

Ngay cả “so token” cũng cần nói rõ: checker có thể so chuỗi token, hoặc đọc token thành số rồi so giá trị. Hai cách không hoàn toàn giống nhau về các biểu diễn có thể chấp nhận.

Không giả định mọi hệ thống đều bỏ qua mọi khoảng trắng, phân biệt hoa thường theo cùng cách hoặc cho phép ký hiệu khoa học. Hợp đồng của đề và checker thực tế mới quyết định điều đó.

### Ví dụ định dạng

Nếu yêu cầu là một số nguyên, đầu ra `3000000000` phù hợp về dạng. Đầu ra `3000000000.0` có thể không đọc được bằng quy tắc số nguyên của checker. Thêm dòng `Answer is:` cũng có thể tạo token thừa.

Nếu yêu cầu là một đường đi bằng ký hiệu `U`, `D`, `L`, `R`, một khoảng trắng nằm giữa các bước có được phép hay không phụ thuộc định dạng. Đừng tự chia đường đi thành nhiều token nếu đề yêu cầu một chuỗi.

## 3. Nhiều đáp án hợp lệ không có nghĩa mọi đáp án đều được

Cần phân biệt:

- **Tìm một nghiệm bất kỳ:** chỉ cần thỏa toàn bộ ràng buộc.
- **Tìm một nghiệm tối ưu:** cần hợp lệ và có giá trị mục tiêu tốt nhất.
- **Tìm mọi nghiệm hoặc đếm nghiệm:** có yêu cầu khác, không thể chỉ đưa một cấu hình.

Ví dụ, một bài yêu cầu đường đi ngắn nhất từ `S` đến `T`. Có thể có nhiều đường cùng độ dài ngắn nhất. Checker phải chấp nhận mọi đường như vậy, nhưng phải từ chối một đường đi hợp lệ dài hơn.

Bảng đối chiếu:

| Bài toán | Tính hợp lệ | Mục tiêu bổ sung nếu đề yêu cầu |
|---|---|---|
| Đường đi trên lưới | Đúng bước, trong biên, không xuyên tường, đúng đích | Độ dài ngắn nhất |
| Thứ tự topo | Mỗi đỉnh xuất hiện đúng một lần, mọi cạnh đi đúng thứ tự | Có thể không có mục tiêu tối ưu |
| Nối các thành phần | Các cạnh có đầu mút hợp lệ, đồ thị sau đó liên thông | Số cạnh mới tối thiểu |
| Cây khung | Đúng số cạnh, không chu trình, phủ mọi đỉnh | Tổng trọng số nhỏ nhất |
| Phân công | Mỗi đối tượng thỏa điều kiện sử dụng và ghép cặp | Chi phí nhỏ nhất hoặc lợi ích lớn nhất |

So đúng giá trị mục tiêu mà không kiểm tra cấu trúc cũng chưa đủ. Một danh sách cạnh không tạo cây có thể có cùng tổng trọng số với cây tối ưu nhưng vẫn không phải đáp án hợp lệ.

## 4. Ví dụ tự chứa: hai đường ngắn nhất khác nhau

Xét lưới:

```text
S...
.##.
...T
```

Cho phép đi lên, xuống, trái, phải, mỗi bước có chi phí `1`; không ra ngoài lưới và không vào `#`. `S`, `T` nằm ở hai ô khác nhau. Cần in một đường ngắn nhất từ `S` đến `T`.

Trong ví dụ cục bộ, quy ước đầu ra là:

- `NO` nếu không tồn tại đường.
- Nếu có đường: `YES`, độ dài, rồi chuỗi bước đi; các trường được tách bằng khoảng trắng.

Hai đầu ra đều đúng:

```text
YES
5
RRRDD
```

```text
YES
5
DDRRR
```

Chúng đi quanh hai phía khác nhau của vùng tường. Từ ô đầu đến ô cuối cần tăng chỉ số hàng `2` và cột `3`, nên mọi đường cần ít nhất `5` bước. Hai đường trên đạt `5`, vì vậy đều ngắn nhất.

Một phép so văn bản chỉ dùng đầu ra đầu tiên làm đáp án cố định sẽ từ chối sai đầu ra thứ hai.

### Những đầu ra phải bị từ chối

| Đầu ra hoặc chuỗi bước | Vi phạm |
|---|---|
| `YES 5 RDDRR` | Bước thứ hai đi vào tường |
| `YES 5 URRDD` | Bước đầu ra ngoài lưới |
| `YES 4 RRRD` | Không tới `T` |
| `YES 4 RRRDD` | Độ dài khai báo khác số bước |
| `YES 7 RLRRRDD` | Đi được tới đích nhưng không ngắn nhất |
| `NO` | Lưới thực sự có đường |
| Một nghiệm đúng rồi thêm token gỡ lỗi | Thừa dữ liệu theo định dạng cục bộ |

Đường `RLRRRDD` được phép xét như một dãy bước có thể đi lại ô cũ; nó vẫn bị từ chối vì mục tiêu ngắn nhất. Nếu một đề còn cấm lặp ô một cách riêng biệt, checker phải kiểm tra thêm điều kiện đó.

## 5. Bộ kiểm tra đường đi phải làm đủ hai việc

### 5.1. Kiểm tra tính hợp lệ của dãy bước

Bắt đầu tại `S`, đọc từng ký hiệu:

1. Ký hiệu thuộc `U`, `D`, `L`, `R`.
2. Tính ô tiếp theo.
3. Kiểm tra biên trước khi truy cập lưới.
4. Kiểm tra ô không phải tường.
5. Sau toàn bộ chuỗi, xác nhận vị trí là `T`.

Đồng thời kiểm tra độ dài khai báo bằng số ký hiệu.

### 5.2. Kiểm tra ngắn nhất

Vì các bước đều có chi phí `1`, có thể dùng BFS để tính độ dài ngắn nhất độc lập với đường ứng viên. Nếu ứng viên hợp lệ nhưng dài hơn giá trị đó, từ chối.

Nếu ứng viên in `NO`, phải kiểm tra BFS thực sự không tới `T`. Không thể tin tuyên bố không có nghiệm chỉ vì đầu ra đúng một token.

Phần tìm giá trị tối ưu có thể dùng một thuật toán tham chiếu hoặc một giá trị tham chiếu đáng tin cậy. Phần mô phỏng vẫn cần kiểm tra chính đường mà thí sinh đưa ra.

## 6. Mẫu checker cục bộ cho ví dụ lưới

Đoạn Python dưới đây giả sử lưới đầu vào đã hợp lệ, có đúng một `S` và một `T` ở hai ô khác nhau. Nó kiểm tra hợp đồng đầu ra cục bộ đã nêu, không mô phỏng mọi quy tắc của một nền tảng cụ thể.

```python
from collections import deque


def check_shortest_path(grid, output):
    rows = len(grid)
    cols = len(grid[0])
    start = target = None

    for row in range(rows):
        for col in range(cols):
            if grid[row][col] == "S":
                start = (row, col)
            elif grid[row][col] == "T":
                target = (row, col)

    moves = {
        "U": (-1, 0),
        "D": (1, 0),
        "L": (0, -1),
        "R": (0, 1),
    }

    distance = [[-1] * cols for _ in range(rows)]
    distance[start[0]][start[1]] = 0
    pending = deque([start])

    while pending:
        row, col = pending.popleft()
        for dr, dc in moves.values():
            nr, nc = row + dr, col + dc
            if not (0 <= nr < rows and 0 <= nc < cols):
                continue
            if grid[nr][nc] == "#" or distance[nr][nc] != -1:
                continue
            distance[nr][nc] = distance[row][col] + 1
            pending.append((nr, nc))

    shortest = distance[target[0]][target[1]]
    tokens = output.split()
    if not tokens:
        return False, "Thieu ket qua"

    if tokens[0] == "NO":
        if len(tokens) != 1:
            return False, "Thua token sau NO"
        return shortest == -1, "Kiem tra kha nang toi dich"

    if tokens[0] != "YES" or len(tokens) != 3:
        return False, "Sai dinh dang YES"
    if shortest == -1:
        return False, "Tuyen bo co duong khi khong co"

    # Doc so thap phan khong am, khong tao so nguyen khong gioi han.
    declared = 0
    if not tokens[1]:
        return False, "Thieu do dai"
    for digit in tokens[1]:
        if not ("0" <= digit <= "9"):
            return False, "Do dai khong phai so thap phan khong am"
        declared = declared * 10 + ord(digit) - ord("0")
        if declared > rows * cols - 1:
            return False, "Do dai vuot can cua duong ngan nhat"

    path = tokens[2]
    if declared != len(path):
        return False, "Do dai khai bao khong khop"

    row, col = start
    for step in path:
        if step not in moves:
            return False, "Ky hieu buoc di khong hop le"
        dr, dc = moves[step]
        row += dr
        col += dc
        if not (0 <= row < rows and 0 <= col < cols):
            return False, "Di ra ngoai luoi"
        if grid[row][col] == "#":
            return False, "Di vao tuong"

    if (row, col) != target:
        return False, "Sai dich"
    if declared != shortest:
        return False, "Duong chua ngan nhat"
    return True, "Hop le va ngan nhat"
```

Cận `rows * cols - 1` dùng vì một đường ngắn nhất trong lưới hữu hạn với mỗi bước chi phí dương không cần lặp đỉnh. Checker chỉ chấp nhận nghiệm ngắn nhất nên một độ dài lớn hơn cận này không thể đúng. Các số có dấu hoặc ký hiệu khác bị loại theo hợp đồng số thập phân không âm của ví dụ.

BFS cần `O(rows · cols)` thời gian và bộ nhớ. Mô phỏng cần thêm thời gian theo số ký tự đầu ra được kiểm tra. Đây là bộ kiểm tra cục bộ cho việc học; trước khi áp dụng cho bài khác phải đổi đúng ký hiệu, định dạng, luật di chuyển và mục tiêu.

## 7. Sai số tuyệt đối và sai số tương đối

Gọi:

- `a` là giá trị tham chiếu.
- `b` là giá trị ứng viên in ra.
- `ε_abs` là ngưỡng sai số tuyệt đối.
- `ε_rel` là ngưỡng sai số tương đối.

### 7.1. Sai số tuyệt đối

```text
|b - a| ≤ ε_abs
```

Nó giới hạn độ lệch theo cùng đơn vị với kết quả. Gần `0`, tiêu chí này thường dễ dùng vì không chia cho một số rất nhỏ.

Ví dụ, với `a = 0`, `ε_abs = 10⁻⁶`, giá trị `b = 5 · 10⁻⁷` thỏa điều kiện.

### 7.2. Sai số tương đối

Một cách định nghĩa khi `a ≠ 0` là:

```text
|b - a| / |a| ≤ ε_rel
```

Tương đương:

```text
|b - a| ≤ ε_rel · |a|
```

Với `a = 10⁹`, `ε_rel = 10⁻⁶`, độ lệch cho phép theo riêng tiêu chí này là `1000`. Vì vậy một chênh lệch nhìn lớn về số học có thể vẫn nhỏ theo tỉ lệ của giá trị.

Không dùng trực tiếp phép chia cho `|a|` khi `a = 0` mà chưa có quy tắc riêng.

### 7.3. Một quy tắc kết hợp phổ biến, nhưng phải đọc đúng đề

Ví dụ, checker có thể chấp nhận nếu:

```text
|b - a| ≤ max(ε_abs, ε_rel · |a|)
```

Điều này tương đương thỏa ngưỡng tuyệt đối **hoặc** ngưỡng tương đối theo cách định nghĩa đó. Dùng `and` thay cho `or` sẽ tạo tiêu chí khác, thường chặt hơn.

Một checker khác có thể dùng tổng hai ngưỡng, một công thức đối xứng hoặc quy tắc riêng. Không tự thay `max` bằng `+`, đổi đại lượng làm mẫu số hoặc dùng một công thức quen thuộc từ bài khác.

Chính công thức trong đề hoặc quy tắc chấm được công bố quyết định kết quả, không phải một giá trị epsilon “chuẩn” áp dụng cho mọi bài.

## 8. Ví dụ tính sai số với cùng một công thức

Trong phần này, cố định quy tắc:

```text
ε_abs = ε_rel = 10⁻⁶
|b - a| ≤ max(10⁻⁶, 10⁻⁶ · |a|)
```

| `a` | `b` | Độ lệch | Ngưỡng | Kết luận theo quy tắc đã chọn |
|---:|---:|---:|---:|---|
| 0 | 0.0000005 | 0.0000005 | 0.000001 | Chấp nhận |
| 0 | 0.000002 | 0.000002 | 0.000001 | Từ chối |
| 1000000000 | 1000000500 | 500 | 1000 | Chấp nhận |
| 1000000000 | 1000002000 | 2000 | 1000 | Từ chối |
| -1000000000 | -999999500 | 500 | 1000 | Chấp nhận |

Dấu âm của giá trị tham chiếu không làm ngưỡng tương đối âm, vì công thức dùng `|a|`.

Các ví dụ tránh sát đường biên để tập trung vào quy tắc toán học. Khi viết checker thực tế bằng số thực máy, còn phải tính đến biểu diễn và phép toán của chính checker, nhất là ở những đầu vào gần ngưỡng.

## 9. Một hàm so số thực cần kiểm soát giá trị đặc biệt

Ví dụ cục bộ dưới đây chỉ cho phép kết quả hữu hạn và dùng đúng công thức của phần trước:

```python
import math


def acceptable_real(candidate, reference):
    if not math.isfinite(candidate) or not math.isfinite(reference):
        return False

    absolute_tolerance = 1e-6
    relative_tolerance = 1e-6
    limit = max(
        absolute_tolerance,
        relative_tolerance * abs(reference),
    )
    return abs(candidate - reference) <= limit
```

Việc đọc được một token thành số thực chưa có nghĩa nó là một đáp án hữu hạn hợp lệ. Nếu bài cho phép ký hiệu vô cực hoặc một giá trị đặc biệt, phải bổ sung quy tắc riêng theo đề, không dùng mặc định của ví dụ này.

### Vì sao phải chú ý `NaN`?

Một checker viết theo hướng:

```text
nếu abs(candidate - reference) > limit:
    từ chối
ngược lại:
    chấp nhận
```

có thể xử lý sai nếu một toán hạng là `NaN`, vì so sánh có thứ tự với `NaN` không hoạt động như so một số thực hữu hạn thông thường. Cần kiểm tra miền số hợp lệ trước khi dùng công thức.

Mục đích là làm checker đúng với đặc tả và bảo đảm bộ thử cục bộ không chấp nhận dữ liệu vô nghĩa. Người giải vẫn phải xuất một kết quả hợp lệ và đúng yêu cầu của bài.

## 10. In đủ chữ số nhưng không nhầm với bảo đảm tính đúng

Với một bài yêu cầu số thực, có thể dùng trong C++:

```cpp
#include <iomanip>
cout << fixed << setprecision(10) << answer << '\n';
```

Hoặc Python:

```python
print(f"{answer:.10f}")
```

Đây là ví dụ in `10` chữ số sau dấu thập phân, không phải số chữ số cần dùng cho mọi bài.

Cần phân biệt:

- Sai số của thuật toán hoặc công thức tính.
- Sai số do biểu diễn và phép toán số thực.
- Sai số thêm vào khi làm tròn để xuất.

In thêm chữ số chỉ giảm phần mất thông tin ở bước cuối; không khôi phục một kết quả đã sai do công thức hoặc tính toán không ổn định.

### 10.1. `setprecision` có ý nghĩa khác khi có `fixed`

Với `fixed`, độ chính xác được dùng để chỉ số chữ số sau dấu thập phân. Không có `fixed`, cách định dạng mặc định dùng số chữ số có nghĩa theo chế độ đó. Hai cách có thể tạo các chuỗi khác nhau.

Nếu đề yêu cầu một dạng cố định, tuân thủ dạng đó. Nếu checker đọc số và cho phép nhiều biểu diễn, vẫn nên chọn cách rõ ràng đáp ứng ngưỡng sai số.

### 10.2. Chú ý phép chia trước khi xuất

Trong C++, nếu `sum` và `count` đều là số nguyên:

```cpp
double average = sum / count;
```

phép chia có thể đã là chia nguyên trước khi gán sang `double`. Cần chuyển kiểu ở đúng phép tính nếu bài muốn giá trị thực, đồng thời bảo đảm `count` khác `0` theo đặc tả.

Trong Python, `/` và `//` cũng có ý nghĩa khác nhau. Đổi định dạng in không sửa được việc chọn sai phép chia.

### 10.3. Không chuyển bài số nguyên thành số thực theo thói quen

Nếu đề yêu cầu đáp án nguyên chính xác, dùng số thực có thể làm mất thông tin với số lớn hoặc tạo định dạng không được chấp nhận. Sai số cho phép chỉ tồn tại khi bài thực sự quy định nó.

## 11. Viết bộ đối chiếu cục bộ theo mục tiêu

### Đáp án duy nhất, chính xác

Tạo giá trị tham chiếu đáng tin rồi so đúng các trường theo hợp đồng. Nếu đầu ra là số nguyên, có thể đọc thành số nguyên và kiểm tra số lượng trường.

### Đáp án số thực

Dùng công thức được yêu cầu, kiểm tra miền hữu hạn hoặc giá trị đặc biệt, định dạng và số lượng giá trị. Không thay bằng so chuỗi thập phân hoặc một epsilon tự chọn.

### Nhiều nghiệm hợp lệ

Tách hai phần:

```text
validate(input, candidate): ứng viên có hợp lệ không?
evaluate(input, candidate): giá trị mục tiêu là bao nhiêu?
```

Nếu bài yêu cầu tối ưu, so giá trị đó với cận hoặc giá trị tối ưu đã biết. Nếu chỉ cần một nghiệm, không thêm tiêu chí tối ưu mà đề không có.

### Kiểm tra không có nghiệm

Một tuyên bố `NO`, `IMPOSSIBLE` hoặc ký hiệu tương tự cũng cần căn cứ. Tùy bài, bộ tham chiếu có thể xác nhận không tồn tại nghiệm, hoặc so với một kết quả tồn tại đã được tính đúng.

Không gộp mọi bài vào một phép “chạy hai chương trình rồi so văn bản”. Cách đó rất hữu ích với đáp án duy nhất nhưng có thể sai ngay về mô hình khi đáp án không duy nhất.

## 12. Kiểm thử chính checker

Checker cục bộ cũng là chương trình và có thể sai. Cần tạo cả các đầu ra phải chấp nhận và phải từ chối.

Với ví dụ lưới, hãy thử:

- Hai đường ngắn nhất `RRRDD` và `DDRRR`.
- Đường xuyên tường, vượt biên hoặc sai đích.
- Độ dài khai báo không khớp.
- Đường hợp lệ nhưng dài hơn ngắn nhất.
- Tuyên bố `NO` trên lưới có đường.
- Đầu ra thiếu trường, ký hiệu sai hoặc có token thừa.

Với số thực, hãy thử:

- Giá trị tham chiếu bằng `0`.
- Giá trị rất lớn hoặc rất nhỏ trong miền đề.
- Giá trị tham chiếu âm.
- Ứng viên nằm rõ bên trong và rõ bên ngoài ngưỡng.
- Dữ liệu không hữu hạn nếu nó bị cấm.
- Thiếu một giá trị hoặc có thêm dữ liệu không được phép.

Với một bài tối ưu, nên có một ứng viên hợp lệ nhưng kém tối ưu để bảo đảm checker không chỉ kiểm tra tính khả thi. Với một bài nhiều đáp án, nên có ít nhất hai nghiệm khác nhau cùng đúng để bảo đảm checker không bị ràng buộc vào một mẫu cố định.

## 13. Phân tích Wrong Answer khi nghi ngờ checker

Trước tiên hãy kiểm tra ứng viên theo từng lớp:

1. Đầu ra có đọc được đúng định dạng không?
2. Có đủ, thiếu hoặc thừa trường không?
3. Các chỉ số, ký hiệu và ràng buộc cấu trúc có hợp lệ không?
4. Nếu tối ưu, có thực sự đạt giá trị tốt nhất không?
5. Nếu số thực, có dùng đúng công thức sai số và in đủ thông tin không?
6. Bộ đối chiếu cục bộ có đang áp một quy tắc khác hệ thống chấm không?

Nếu nghiệm khác đáp án mẫu, sự khác biệt đó tự nó chưa chứng minh chương trình sai hoặc checker sai. Cần kiểm tra một chứng cứ cụ thể: bước đi nào vi phạm, ràng buộc nào thiếu, độ lệch bao nhiêu hoặc giá trị mục tiêu có tối ưu không.

Nếu có nghi vấn thực sự về quy tắc chấm, giữ đầu vào, đầu ra, cách tính và nội dung quy tắc liên quan để có thể tái hiện. Không dựa vào cảm giác “đáp án nhìn gần giống” hoặc “đường đi có vẻ tới đích”.

Accepted xác nhận bài nộp đã qua các kiểm tra được áp dụng, nhưng khi học vẫn cần lập luận thuật toán và cài đặt đúng theo đặc tả. Checker là cơ chế kiểm tra, không thay thế phần chứng minh của người giải.

## 14. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách sửa mô hình |
|---|---|---|
| So một đường đi với đường mẫu | Từ chối nghiệm đúng khác | Mô phỏng đường và kiểm tra mục tiêu |
| Chỉ kiểm tra đích cuối | Có thể bỏ qua đi xuyên tường hoặc vượt biên | Kiểm tra từng bước trước truy cập |
| Chỉ kiểm tra tính hợp lệ | Chấp nhận nghiệm chưa tối ưu | Xác nhận giá trị mục tiêu tối ưu |
| Chỉ kiểm tra giá trị mục tiêu | Chấp nhận cấu trúc nghiệm không hợp lệ | Kiểm tra cả cấu trúc và mục tiêu |
| Dùng một epsilon cho mọi bài | Lệch quy tắc chấm | Dùng đúng công thức từng bài |
| So chuỗi để chấm số thực | Từ chối biểu diễn số khác nhưng đủ chính xác | Phân tích số rồi kiểm tra sai số |
| In ít chữ số | Kết quả xuất mất độ chính xác cần thiết | Chọn định dạng theo miền và ngưỡng |
| Không xét dữ liệu đặc biệt | Công thức có thể được áp ngoài miền hợp lệ | Kiểm tra miền số trước phép so |
| Bỏ token thừa tùy ý | Che dữ liệu gỡ lỗi hoặc định dạng sai | Áp đúng hợp đồng số lượng trường |

## 15. Bài tập tự luyện

### Bài 1 — Hai đường cùng đúng

Với lưới trong bài, xác nhận từng bước của `RRRDD` và `DDRRR`. Vì sao chỉ so ứng viên với chuỗi `RRRDD` là một checker quá chặt?

### Bài 2 — Hợp lệ nhưng chưa tối ưu

Đường `RLRRRDD` có đi được đến `T` không? Vì sao vẫn bị từ chối khi bài yêu cầu ngắn nhất? Nếu đề chỉ yêu cầu một dãy bước hợp lệ và cho phép lặp ô, kết luận có thay đổi không?

### Bài 3 — Tính ngưỡng sai số

Dùng công thức `|b - a| ≤ max(10⁻⁶, 10⁻⁶|a|)`. Với `a = 10⁹`, xét hai ứng viên `a + 500` và `a + 2000`. Với `a = 0`, xét `b = 5 · 10⁻⁷`.

### Bài 4 — `or` và `and`

Vì sao kiểm tra sai số tuyệt đối hoặc tương đối khác với yêu cầu cả hai cùng thỏa? Hãy dùng một giá trị tham chiếu lớn trong ví dụ để minh họa.

### Bài 5 — Chỉ tăng số chữ số

Một chương trình tính trung bình bằng chia nguyên rồi in `15` chữ số sau dấu thập phân. Vì sao việc tăng chữ số không khôi phục đáp án thực đúng?

### Bài 6 — Bộ kiểm tra thiếu một lớp

Một bài yêu cầu thêm ít cạnh nhất để đồ thị liên thông. Checker chỉ kiểm tra đồ thị sau khi thêm có liên thông. Nó bỏ sót điều kiện nào? Checker chỉ kiểm tra số cạnh bằng giá trị tối ưu nhưng không thêm cạnh để kiểm tra lại thì bỏ sót điều kiện nào?

### Bài 7 — Kiểm tra không có nghiệm

Một ứng viên in `NO` đúng định dạng. Vì sao checker không thể chấp nhận chỉ dựa trên việc token đó hợp lệ về mặt cú pháp?

## 16. Gợi ý tự đối chiếu

**Bài 1.** Một đường đi trên hàng trên rồi xuống cột cuối; đường còn lại xuống cột đầu rồi đi hàng dưới. Cả hai tránh tường, tới đích và dài `5`. So một chuỗi cố định kiểm tra thêm một điều kiện không có trong yêu cầu: phải chọn đúng đường mẫu.

**Bài 2.** Nó đi sang phải rồi quay lại, sau đó đi theo đường trên để tới đích, tổng `7` bước. Có đường `5` bước nên nó không tối ưu. Nếu chỉ cần một dãy bước hợp lệ và cho phép lặp ô, phần tính hợp lệ đó có thể đủ; luôn theo đúng đề.

**Bài 3.** Với `a = 10⁹`, ngưỡng là `1000`; ứng viên lệch `500` được chấp nhận, lệch `2000` bị từ chối. Với `a = 0`, ngưỡng là `10⁻⁶`, nên `5 · 10⁻⁷` được chấp nhận.

**Bài 4.** Với `a = 10⁹`, độ lệch `500` không thỏa sai số tuyệt đối `10⁻⁶` nhưng thỏa sai số tương đối `10⁻⁶`. Quy tắc `or` chấp nhận, quy tắc `and` từ chối. Không được tự thay quy tắc kết hợp của đề.

**Bài 5.** Phần lẻ đã bị loại ở phép chia trước khi định dạng. Các chữ số in thêm chỉ mô tả giá trị đã bị tính sai theo mục tiêu, không lấy lại thông tin đã mất.

**Bài 6.** Kiểm tra liên thông đơn thuần bỏ điều kiện số cạnh tối thiểu. Kiểm tra riêng số cạnh bỏ điều kiện các cạnh cụ thể thực sự hợp lệ và nối được toàn bộ đồ thị. Cần cả tính hợp lệ lẫn tối ưu.

**Bài 7.** `NO` là một khẳng định không tồn tại nghiệm. Cú pháp chỉ cho biết đọc được khẳng định; checker còn phải xác nhận nội dung khẳng định đúng với đầu vào.

## 17. Danh sách tự kiểm tra trước khi nộp

1. Bài có đáp án duy nhất hay nhiều nghiệm được phép?
2. Checker so văn bản, token, giá trị hay tính chất của nghiệm?
3. Mọi trường và token có đúng định dạng, số lượng và quy tắc hoa thường không?
4. Nếu dựng nghiệm, đã kiểm tra mọi ràng buộc cấu trúc chưa?
5. Nếu tối ưu, đã xác nhận giá trị mục tiêu ngoài tính hợp lệ chưa?
6. Công thức sai số là tuyệt đối, tương đối hay một cách kết hợp cụ thể?
7. Kết quả số có hữu hạn và đủ chữ số theo yêu cầu không?
8. Bộ đối chiếu cục bộ có chấp nhận các nghiệm đúng khác nhau không?
9. Đã thử các đầu ra sai có chủ đích để kiểm tra chính checker chưa?

Hiểu checker giúp bạn biến yêu cầu đầu ra thành các điều kiện có thể xác nhận. Với số thực, điều kiện là một quan hệ sai số được phát biểu rõ; với nhiều đáp án, điều kiện là tính hợp lệ và mục tiêu của chính nghiệm đã xuất, không phải sự giống nhau với một mẫu tình cờ.