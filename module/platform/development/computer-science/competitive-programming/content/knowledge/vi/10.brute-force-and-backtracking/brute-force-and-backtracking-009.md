# Dùng vét cạn làm oracle cho kiểm thử thuật toán tối ưu

Khi đã có một thuật toán nhanh, bạn vẫn cần biết nó trả kết quả đúng hay sai trên các ca tự tạo. Với đầu vào nhỏ, một bản vét cạn có thể liệt kê toàn bộ nghiệm hợp lệ rồi tính đáp án trực tiếp. Bản đó đóng vai trò **oracle**, tức nguồn kết quả tham chiếu cho quá trình kiểm thử.

Một oracle tốt không cần chạy được ở giới hạn lớn nhất. Nó cần đơn giản, đúng theo đặc tả và đủ độc lập để không lặp lại lỗi của bản nhanh. Khi hai bản bất đồng, đầu vào cụ thể trở thành điểm xuất phát để xác định lỗi, thu nhỏ phản ví dụ và kiểm tra lại sau khi sửa.

Bài học dùng ba lô 0/1 làm ví dụ xuyên suốt, với một oracle duyệt mọi tập chỉ số và một bản quy hoạch động. Các đoạn mã là mẫu để người học tự chạy; bài không khẳng định đã thực hiện một chiến dịch kiểm thử hoặc có kết quả chấm cụ thể.

## 1. Oracle là một thành phần cần được lập luận đúng

Một bộ đối chiếu thường có:

```text
Bộ sinh hoặc tập ca cố định
        ↓
Đầu vào hợp lệ đã lưu
        ├── Oracle đơn giản → kết quả tham chiếu
        └── Thuật toán nhanh → kết quả ứng viên
                               ↓
                     Bộ so sánh theo đặc tả
```

Không chỉ thuật toán nhanh có thể sai. Bộ sinh có thể tạo dữ liệu ngoài miền, oracle có thể hiểu sai đề, bộ so sánh có thể từ chối một nghiệm hợp lệ khác, và chương trình điều phối có thể dùng nhầm tệp.

Vì vậy, một lần bất đồng là bằng chứng rằng toàn bộ các thành phần chưa thống nhất, chưa tự chỉ ra bản nào sai. Cần kiểm tra đặc tả và một nhân chứng cụ thể.

Một lần đồng ý cũng chỉ xác nhận trên các ca đã chạy, với mức tin cậy của oracle và phép kiểm tra đang dùng. Nó không thay thế chứng minh tổng quát cho mọi đầu vào hợp lệ.

## 2. Chọn miền nhỏ bằng chi phí của oracle

Vét cạn có thể có chi phí:

| Không gian nghiệm | Số cấu hình điển hình |
|---|---:|
| Tập con của `n` phần tử | `2ⁿ` |
| Hoán vị `n` đối tượng | `n!` |
| Chuỗi độ dài `n` trên bảng `k` ký hiệu | `kⁿ` |
| Mọi đoạn con không rỗng | `n(n + 1) / 2` |
| Gán mỗi đối tượng vào một trong `k` nhóm | `kⁿ` |

Một oracle `O(n·2ⁿ)` có thể phù hợp với `n` nhỏ, nhưng thời gian còn bị nhân với số ca. Không chỉ xem một lần chạy có xong hay không; hãy ước lượng toàn chiến dịch.

Ví dụ, `n = 12` có `4096` mặt nạ tập con, mỗi mặt nạ xét tối đa `12` phần tử. Với hàng trăm ca, đây là một miền thực hành có thể kiểm soát hơn rất nhiều so với mở ngay tới `n = 25` cho mọi ca.

Miền nhỏ nên giữ được những cấu trúc gây lỗi: phần tử quá nặng, giá trị âm nếu hợp lệ, giá trị trùng, sức chứa bằng không và cập nhật theo sai thứ tự. Nhỏ về số phần tử không bắt buộc mọi giá trị số cũng phải nhỏ.

## 3. Đặc tả bài ba lô dùng để đối chiếu

Cho `n` vật, vật `i` có trọng lượng nguyên dương `weight[i]` và giá trị nguyên `value[i]`. Mỗi vật được chọn nhiều nhất một lần. Cần tối đa hóa tổng giá trị, với tổng trọng lượng không vượt sức chứa nguyên `W ≥ 0`.

Được phép chọn tập rỗng, có trọng lượng `0` và giá trị `0`. Giá trị vật có thể âm; khi đó không bắt buộc chọn vật âm.

Một cấu hình cục bộ cho oracle:

```text
0 ≤ n ≤ 18
0 ≤ W ≤ 60
1 ≤ weight[i] ≤ 30
-1000000000 ≤ value[i] ≤ 1000000000
```

Các ca ngẫu nhiên thường dùng `n ≤ 12` và một miền giá trị nhỏ hơn để dễ đọc. Các ca kiểu số có thể dùng giá trị lớn mà vẫn giữ `n` nhỏ.

Nếu bài đích không cho vật âm hoặc không cho `n = 0`, các ca tương ứng chỉ là kiểm tra của hàm thư viện có hợp đồng rộng này, không được coi là phản ví dụ hợp lệ cho một đặc tả hẹp hơn mà chưa điều chỉnh.

### Những yêu cầu không được đánh tráo

- Không vượt sức chứa khác với đúng bằng sức chứa.
- Mỗi vật tối đa một lần khác với được dùng vô hạn.
- Được chọn tập rỗng khác với bắt buộc chọn ít nhất một vật.
- Hai vật bằng nhau về trọng lượng, giá trị vẫn có hai chỉ số riêng.

Oracle và bản nhanh phải giải cùng phiên bản trước khi so kết quả.

## 4. Oracle bằng mọi mặt nạ tập con

Với `n` vật, một mặt nạ có `n` bit. Bit `i` bằng `1` nghĩa là chọn vật `i`. Mỗi tập chỉ số có đúng một mặt nạ, từ `0` đến `2ⁿ - 1`.

Oracle tính tổng trọng lượng và giá trị của từng tập, loại tập quá sức chứa rồi giữ giá trị lớn nhất.

```python
def oracle_knapsack(weights, values, capacity):
    n = len(weights)
    best_value = 0
    best_mask = 0

    for mask in range(1 << n):
        total_weight = 0
        total_value = 0
        for index in range(n):
            if mask & (1 << index):
                total_weight += weights[index]
                total_value += values[index]

        if total_weight <= capacity and total_value > best_value:
            best_value = total_value
            best_mask = mask

    witness = [
        index for index in range(n)
        if best_mask & (1 << index)
    ]
    return best_value, witness
```

Chỉ số trong `witness` là không gốc, từ `0`. Đây là lựa chọn nội bộ của oracle; nếu định dạng bài yêu cầu một gốc, chuyển tại ranh giới xuất.

### 4.1. Chứng minh oracle đúng

Mỗi tập vật hợp lệ tương ứng đúng một mặt nạ mà vòng lặp xét. Tổng trọng lượng và giá trị được cộng đúng từ các bit bằng `1`.

Thuật toán bỏ các tập vượt sức chứa và lấy cực đại giá trị trên mọi tập còn lại. Do đó không bỏ sót một nghiệm hợp lệ nào có thể tốt hơn kết quả cuối.

Mặt nạ `0` biểu diễn tập rỗng, hợp lệ và có giá trị `0`, phù hợp khởi tạo. Khi có nhiều tập cùng tối ưu, oracle được phép giữ bất kỳ một tập vì giao diện chỉ cam kết giá trị tối ưu và một nhân chứng đạt giá trị đó.

### 4.2. Vì sao giữ oracle đơn giản?

Bản này không dùng công thức DP, không nén bộ nhớ và không cắt tỉa theo giá trị tối ưu đang có. Chi phí `O(n·2ⁿ)` là chấp nhận được trong miền nhỏ đã chọn.

Thêm một điều kiện cắt chưa chứng minh vào oracle có thể làm nó bỏ nghiệm giống bản nhanh. Khi đó hai bản đồng ý mà cùng sai, làm mất lợi ích của đối chiếu độc lập.

Có thể tối ưu oracle khi thật sự cần, nhưng phải giữ chứng minh và một lớp kiểm tra đơn giản hơn trên miền nhỏ hơn nếu thay đổi đáng kể.

## 5. Bản nhanh và một lỗi mà oracle phát hiện được

Quy hoạch động dùng:

```text
dp[c] = giá trị tốt nhất với các vật đã xử lý,
        tổng trọng lượng không vượt c
```

Do mỗi vật chỉ được dùng một lần, sức chứa được cập nhật giảm dần:

```python
def fast_knapsack(weights, values, capacity):
    dp = [0] * (capacity + 1)
    for weight, value in zip(weights, values):
        for current_capacity in range(capacity, weight - 1, -1):
            dp[current_capacity] = max(
                dp[current_capacity],
                dp[current_capacity - weight] + value,
            )
    return dp[capacity]
```

Trước khi xử lý một vật, mảng chứa đáp án của các vật trước. Duyệt sức chứa từ lớn xuống đảm bảo `dp[c - weight]` chưa dùng vật hiện tại. Hai ứng viên tương ứng bỏ hoặc chọn vật đó, giữ đúng mô hình 0/1.

Thời gian là `O(n(W + 1))`, bộ nhớ `O(W + 1)`. Khởi tạo bằng `0` đúng vì mọi sức chứa đều cho phép tập rỗng, kể cả khi có giá trị âm.

### Lỗi duyệt tăng dần

Nếu thay bằng:

```python
for current_capacity in range(weight, capacity + 1):
    ...
```

một trạng thái vừa cập nhật có thể được dùng lại trong cùng lượt vật.

Ca nhỏ:

```text
Một vật: trọng lượng 2, giá trị 3
Sức chứa: 4
```

Oracle chỉ có hai tập:

- Tập rỗng, giá trị `0`.
- Chọn vật duy nhất một lần, giá trị `3`.

Đáp án đúng là `3`. Bản cập nhật tăng dần có thể đặt `dp[2] = 3`, rồi dùng nó để đặt `dp[4] = 6`, tương đương chọn cùng vật hai lần.

Phản ví dụ giải thích sai phạm trong ý nghĩa trạng thái, không chỉ cho biết hai con số khác nhau.

## 6. Các ca cố định trước khi chạy ngẫu nhiên

| Trọng lượng | Giá trị | `W` | Đáp án | Điều kiểm tra |
|---|---|---:|---:|---|
| `[]` | `[]` | 0 | 0 | Tập rỗng trong hợp đồng cục bộ |
| `[2]` | `[3]` | 4 | 3 | Không dùng lại một vật |
| `[5]` | `[10]` | 4 | 0 | Vật quá nặng |
| `[1]` | `[-7]` | 1 | 0 | Được bỏ mọi vật âm |
| `[2,2]` | `[3,3]` | 4 | 6 | Hai vật cùng dữ kiện vẫn là hai vật |
| `[2,3,4]` | `[4,5,7]` | 5 | 9 | Kết hợp hai vật tốt hơn một vật |
| `[2]` | `[7]` | 3 | 7 | Không vượt sức chứa, không cần dùng đúng `3` |
| `[1,1,1]` | `[10⁹,10⁹,10⁹]` | 3 | 3000000000 | Kiểu số của tổng |

Tính bằng tay hoặc dùng lập luận đơn giản cho các ca này giúp xác nhận chính oracle trước khi dùng nó làm thước đo cho hàng trăm ca khác.

Trong C++, giá trị và tổng nên dùng kiểu đủ rộng theo miền đã chọn. Cần kiểm tra kiểu ngay ở biểu thức cộng, không chỉ kiểu biến nhận kết quả. Trong Python, số nguyên không bị giới hạn như `int` 32 bit, nhưng vẫn cần phân tích chi phí và kích thước dữ liệu cho bản lớn.

## 7. Một chiến dịch đối chiếu trong cùng tiến trình

Mẫu sau tạo `500` ca với seed tường minh, so giá trị và lưu hiện vật khi có bất đồng. Nó gọi các hàm đã định nghĩa ở trên.

```python
import json
import random
import sys
from pathlib import Path


def validate_case(weights, values, capacity):
    if len(weights) != len(values):
        raise ValueError("weights and values have different lengths")
    if not (0 <= len(weights) <= 18 and 0 <= capacity <= 60):
        raise ValueError("case is outside the oracle domain")
    if any(not (1 <= weight <= 30) for weight in weights):
        raise ValueError("invalid weight")
    if any(not (-10**9 <= value <= 10**9) for value in values):
        raise ValueError("invalid value")


def check_one(weights, values, capacity, metadata):
    validate_case(weights, values, capacity)
    expected, witness = oracle_knapsack(weights, values, capacity)
    actual = fast_knapsack(weights, values, capacity)

    if actual != expected:
        record = {
            "weights": weights,
            "values": values,
            "capacity": capacity,
            "expected": expected,
            "actual": actual,
            "oracle_witness": witness,
            "metadata": metadata,
            "python_version": sys.version,
        }
        target = Path("work/oracle-failure.json")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            json.dumps(record, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        raise AssertionError(f"Mismatch; saved to {target}")


def campaign():
    master_seed = 20261215
    for case_id in range(500):
        case_seed = master_seed + case_id
        rng = random.Random(case_seed)
        n = rng.randint(0, 12)
        capacity = rng.randint(0, 30)
        weights = [rng.randint(1, 15) for _ in range(n)]
        values = [rng.randint(-5, 20) for _ in range(n)]
        check_one(weights, values, capacity, {
            "case_id": case_id,
            "master_seed": master_seed,
            "case_seed": case_seed,
        })
    print("Completed 500 random comparisons")
```

Hàm `campaign()` chỉ tạo thông báo cuối nếu mọi lần kiểm tra trong lượt đó hoàn tất mà không có bất đồng. Trước khi gọi, đưa các ca cố định qua `check_one` hoặc một lớp kiểm tra tương ứng.

Thông báo thành công nếu có không có nghĩa là toàn miền đã được chứng minh. Nó cho biết số ca và kiểu đối chiếu thực sự đã hoàn tất trong môi trường đó.

Mẫu chưa bao phần gọi hàm ứng viên bằng cơ chế giới hạn thời gian riêng. Nếu một hàm có thể lặp vô hạn, chạy nó trong cùng tiến trình có thể giữ cả bộ kiểm thử không kết thúc. Khi cần kiểm soát loại lỗi đó, dùng cách chạy tiến trình riêng và một giới hạn phù hợp.

## 8. Đối chiếu chương trình C++ và Python bằng tệp chung

Nếu hai lời giải ở hai ngôn ngữ hoặc là chương trình độc lập, tách bộ sinh khỏi chúng:

1. Sinh một ca và lưu thành tệp đúng định dạng.
2. Cho oracle và ứng viên đọc cùng tệp.
3. Lưu đầu ra, trạng thái hoàn tất, thời gian hoặc thông báo lỗi nếu cần.
4. Chỉ so kết quả khi đã xử lý đúng trạng thái chạy.

Một định dạng cục bộ cho ca ba lô có thể là:

```text
n W
weight[0] value[0]
...
weight[n - 1] value[n - 1]
```

Ví dụ phản ví dụ tăng dần:

```text
1 4
2 3
```

Đầu ra tham chiếu là:

```text
3
```

Không để C++ và Python tự sinh riêng bằng cùng một seed rồi mặc định chúng đọc cùng dữ liệu. Cùng seed không bảo đảm cùng chuỗi lựa chọn giữa các thư viện hoặc cách lấy số.

Tệp thực tế là căn cứ chung, còn seed, mã ca, phiên bản bộ sinh và tham số giúp truy nguồn. Khi bộ sinh được sửa, ca lỗi đã lưu vẫn phải chạy lại được độc lập.

### Cần ghi trạng thái ngoài đầu ra

Phân biệt:

- Hoàn tất với kết quả khác oracle.
- Dừng bất thường hoặc có ngoại lệ.
- Không hoàn tất trong giới hạn chạy.
- Thiếu, thừa hoặc sai định dạng kết quả.

Một chuỗi đầu ra rỗng sau khi ứng viên bị dừng không phải một giá trị số có thể đem so như bình thường. Tên nguyên nhân ban đầu cần được ghi đúng để khoanh vùng.

## 9. Nhiều nghiệm tối ưu: so giá trị và kiểm tra nhân chứng

Oracle có thể chọn vật thứ nhất trong khi bản nhanh chọn vật thứ hai, nhưng cả hai có cùng giá trị tối ưu. Nếu bài cho phép bất kỳ nghiệm tối ưu nào, không được so danh sách chỉ số với nhân chứng oracle như một đáp án duy nhất.

Với một danh sách chỉ số ứng viên, kiểm tra:

1. Mỗi chỉ số nằm trong miền.
2. Không chỉ số nào lặp.
3. Tổng trọng lượng không vượt `W`.
4. Tổng giá trị bằng giá trị ứng viên tuyên bố, nếu có trường đó.
5. Tổng giá trị bằng giá trị tối ưu do oracle tính.

Ví dụ:

```text
weights = [2,2]
values = [5,5]
W = 2
```

Chọn chỉ số `0` hoặc chỉ số `1` đều tối ưu với giá trị `5`. Hai danh sách khác nhau không phải lỗi.

Một mẫu validator:

```python
def check_witness(weights, values, capacity, indices, optimal_value):
    n = len(weights)
    if any(type(index) is not int for index in indices):
        return False
    if any(index < 0 or index >= n for index in indices):
        return False
    if len(set(indices)) != len(indices):
        return False

    total_weight = sum(weights[index] for index in indices)
    total_value = sum(values[index] for index in indices)
    return total_weight <= capacity and total_value == optimal_value
```

Đoạn này kiểm tra danh sách không gốc đã được phân tích vào giao diện cục bộ. Bộ đọc đầu ra của chương trình độc lập còn phải kiểm tra định dạng và số lượng trường theo hợp đồng.

Nếu bài yêu cầu thêm quy tắc hòa, chẳng hạn danh sách chỉ số nhỏ nhất theo thứ tự từ điển, oracle và validator phải xử lý cả quy tắc đó. Chỉ đạt giá trị tối ưu chưa hoàn tất yêu cầu mới.

## 10. Làm sao tăng độ tin cậy của oracle?

### 10.1. Chứng minh cách liệt kê bao phủ toàn bộ nghiệm

Với mặt nạ, mỗi tập có một biểu diễn. Với hoán vị, cần xử lý đúng danh tính và giá trị trùng. Với phân nhóm, phải biết nhóm có nhãn hay không. Không suy ra “đã dùng vét cạn” đồng nghĩa “đã đếm đúng miền”.

### 10.2. Đối chiếu các ca tính bằng tay

Các trường hợp rỗng nếu hợp lệ, một phần tử, mọi vật quá nặng hoặc một tổng có cấu trúc rõ ràng giúp phát hiện sai cơ sở của oracle.

### 10.3. Giữ mô hình khác bản nhanh

Oracle duyệt tập và kiểm tra trực tiếp, bản nhanh dùng DP. Nếu oracle cũng dùng đúng công thức và cách nén của bản nhanh, hai bản có thể cùng nhầm thứ tự cập nhật.

Không cần hai bản khác ngôn ngữ mới gọi là độc lập. Khác về mô hình tính và giả thiết thường quan trọng hơn khác cú pháp.

### 10.4. Kiểm tra nhân chứng của oracle

Tổng trọng lượng và giá trị của `witness` phải hợp lệ và đạt `best_value`. Điều này chưa tự chứng minh tối ưu, nhưng giúp phát hiện một lỗi tách biệt trong phần lưu nghiệm hoặc tính tổng.

### 10.5. Khi cần, có một bản tham chiếu thứ ba trên miền rất nhỏ

Một phép liệt kê khác hoặc một công thức đúng cho họ ca đặc biệt có thể giúp phân xử bất đồng. Không cần tạo nhiều bản cùng cấu trúc nếu chúng chỉ lặp cùng giả thiết sai.

## 11. Kiểm thử toàn bộ một miền hữu hạn rất nhỏ

Ngoài lấy mẫu, có thể duyệt mọi đầu vào trong một miền nhỏ. Ví dụ:

```text
0 ≤ n ≤ 5
weight[i] thuộc {1,2}
value[i] thuộc {-1,0,1}
W thuộc {0,1,2,3,4,5}
```

Mỗi vật có `2·3 = 6` cặp trọng lượng, giá trị. Số ca trong miền này là:

```text
6 × (6⁰ + 6¹ + 6² + 6³ + 6⁴ + 6⁵)
= 55986
```

Một vòng ngoài có thể tạo mọi dãy các cặp rồi đối chiếu với oracle trên từng sức chứa. Cần ước lượng tổng công việc trước khi chọn phạm vi và ghi nhận nó đã thực sự hoàn tất hay chưa.

Nếu duyệt đủ và cả oracle lẫn bộ so sánh đúng, kết quả xác nhận trên toàn miền nhỏ đã phát biểu. Nó không tự mở rộng sang số vật hoặc giá trị lớn hơn.

Đặc biệt, miền giá trị `{-1,0,1}` không kiểm tra tràn tổng ở `3·10⁹`. Ca kiểu số cần được bổ sung riêng ngay cả khi miền nhỏ đã được duyệt hết.

## 12. Từ bất đồng tới phản ví dụ tối giản

Khi có một ca sai, giữ bản gốc trước. Sau đó thử:

- Bỏ một vật và giữ lỗi nếu còn trong miền.
- Giảm sức chứa.
- Giảm trọng lượng hoặc giá trị về các số đơn giản hơn nhưng vẫn hợp lệ.
- Loại bớt những vật không liên quan đến khác biệt.

Sau mỗi phép giảm, chạy lại cả oracle và ứng viên. Một thay đổi làm mất bất đồng không được giữ nếu mục tiêu hiện tại là bảo toàn phản ví dụ.

Với lỗi dùng một vật nhiều lần, có thể rút về đúng một vật trọng lượng `2`, giá trị `3`, sức chứa `4`. Với lỗi giá trị âm và tập rỗng, một vật âm có thể đã đủ.

### Cần giữ nguyên loại lỗi nếu có thể

Nếu một ca ban đầu là sai đáp án nhưng sau rút gọn ứng viên bị crash do dữ liệu không hợp lệ, bạn chưa tạo được lời giải thích cho lỗi cũ. Kiểm tra miền và điều kiện thất bại rõ ràng.

Lưu hai hiện vật:

```text
Ca sinh gốc: dùng để tái hiện đầy đủ và truy nguồn
Ca rút gọn: dùng để hiểu nguyên nhân và kiểm thử hồi quy
```

Ca rút gọn có thể không còn là đầu ra trực tiếp của bộ sinh với seed ban đầu. Đừng thay tệp gốc rồi cho rằng seed vẫn tái tạo đúng bản đã chỉnh thủ công.

## 13. Oracle có giới hạn thời gian và phạm vi

Một oracle quá chậm có thể làm chiến dịch bị kẹt, khiến bạn ít kiểm tra được cấu trúc quan trọng. Chọn kích thước theo cả chi phí một ca lẫn số ca.

Không dùng oracle mũ ở kích thước lớn chỉ để đo bản nhanh. Với dữ liệu lớn, có thể xác nhận bằng:

- Họ dữ liệu có đáp án biết trước.
- Thuộc tính hoặc quan hệ giữa các ca đã được chứng minh.
- Một bản tham chiếu khác phù hợp giới hạn nếu có.
- Kiểm tra nhân chứng cùng các cận về mục tiêu.

Ví dụ ba lô: nếu mọi vật đều nhẹ và sức chứa đủ chứa tất cả, đáp án bằng tổng các giá trị dương theo hợp đồng được chọn tập rỗng. Đó là một họ ca có công thức, không cần duyệt mọi tập.

Khi đo tài nguyên của bản nhanh, không tính lẫn thời gian oracle hoặc bộ sinh rồi gọi tổng đó là thời gian thuật toán nhanh. Ghi riêng các pha hoặc đo tiến trình ứng viên độc lập trên cùng tệp.

## 14. Những lỗi làm đối chiếu mất ý nghĩa

| Lỗi | Vì sao nguy hiểm |
|---|---|
| Oracle dùng cùng công thức sai với ứng viên | Hai bản có thể đồng ý mà cùng sai |
| Bộ sinh tạo dữ liệu ngoài miền | Bất đồng không bác bỏ lời giải trong đặc tả |
| Dùng bản oracle đã timeout như đáp án | Không có kết quả tham chiếu hoàn tất |
| So một nghiệm tối ưu với đúng danh sách oracle | Từ chối các nghiệm hòa hợp lệ |
| Chỉ xem vài dòng đầu | Có thể bỏ lỗi sau đó hoặc thiếu phần kết quả |
| Chuyển số nguyên lớn sang số thực để so | Có thể mất tính chính xác của đáp án nguyên |
| Bỏ qua mã thoát hoặc ngoại lệ | Trộn lỗi chạy với bất đồng giá trị |
| Sinh lại dữ liệu khác khi chạy ứng viên | Không còn so cùng đầu vào |
| Reset không đầy đủ giữa nhiều ca | Lỗi có thể phụ thuộc lịch sử của bộ kiểm thử |

Đừng vá bộ so sánh để “cho qua” một bất đồng chưa hiểu. Xác định đầu ra đúng theo đặc tả trước, rồi sửa thành phần có nguyên nhân cụ thể.

## 15. Vòng lặp thực hành hoàn chỉnh

1. Viết đặc tả ngắn, gồm miền và quy tắc tính nghiệm.
2. Tạo oracle đơn giản, chứng minh liệt kê đúng và kiểm tra bằng tay.
3. Kiểm tra bản nhanh trên các ca cố định nhắm vào cơ sở và kiểu số.
4. Duyệt miền rất nhỏ hoặc sinh ngẫu nhiên có seed, lưu đầu vào.
5. Chạy hai bản, kiểm tra hoàn tất và so theo đúng loại đầu ra.
6. Khi lệch, lưu bằng chứng, kiểm tra oracle và rút gọn.
7. Sửa ý nghĩa trạng thái hoặc cài đặt theo nguyên nhân.
8. Giữ ca lỗi làm hồi quy và kiểm tra lại các nhóm liên quan.
9. Phân tích, đo tài nguyên của bản nhanh ở giới hạn lớn.
10. Nộp đúng phiên bản đã kiểm tra và ghi kết quả chấm thực tế nếu có.

Nếu hệ thống chấm trả Wrong Answer dù miền nhỏ đều qua, hãy tìm loại cấu trúc chưa được bao phủ: tổng lớn, nhiều test, giới hạn chỉ số, chuỗi thao tác dài hoặc điều kiện đặc biệt của đề. Không kết luận oracle vô dụng chỉ vì nó không chứng minh toàn miền; nó đã cung cấp bằng chứng trong phạm vi được thiết kế.

## 16. Bài tập tự luyện

### Bài 1 — Nhân chứng oracle

Với trọng lượng `[2,3,4]`, giá trị `[4,5,7]`, sức chứa `5`, liệt kê những tập có thể là ứng viên tốt nhất. Oracle phải trả giá trị nào và một nhân chứng không gốc có thể là gì?

### Bài 2 — Cùng một lỗi

Oracle và ứng viên đều dùng DP một chiều cập nhật sức chứa tăng dần. Chúng đồng ý trên nhiều ca. Vì sao mức độc lập này yếu? Đề xuất một mô hình oracle khác.

### Bài 3 — Đúng giá trị, khác chỉ số

Với hai vật có cùng trọng lượng `2`, cùng giá trị `5`, sức chứa `2`, oracle chọn vật đầu còn ứng viên chọn vật sau. Có nên báo lỗi không nếu đề chỉ yêu cầu một nghiệm tối ưu?

### Bài 4 — Giới hạn oracle

Oracle duyệt tập con mất `O(n·2ⁿ)`. Vì sao tăng `n` thêm `10` không chỉ làm thời gian tăng thêm một lượng nhỏ? Khi cần thử `n` lớn hơn rất nhiều, nên chuyển mục tiêu kiểm tra như thế nào?

### Bài 5 — Kiểu số ở miền nhỏ

Vì sao `n = 3` vẫn có thể đủ để kiểm tra lỗi tổng tràn 32 bit? Hãy dùng một ca cụ thể.

### Bài 6 — Ca không hoàn tất

Ứng viên không in gì vì bị dừng bất thường. Oracle trả `0`. Tại sao không được coi hai bên tương đương chỉ vì đầu ra thiếu được bộ gọi tự thay bằng `0`?

### Bài 7 — Rút gọn và miền hợp lệ

Khi giảm một trọng lượng về `0` để giữ lỗi, bạn đã vi phạm giả thiết trọng lượng dương của bài. Vì sao đó không còn là một phản ví dụ hợp lệ theo hợp đồng đang dùng?

## 17. Gợi ý tự đối chiếu

**Bài 1.** Chọn hai vật đầu có trọng lượng `5`, giá trị `9`, tốt hơn chọn riêng vật thứ ba giá trị `7`. Oracle trả `9`, nhân chứng có thể là `[0,1]`.

**Bài 2.** Hai bản chia sẻ cùng công thức, cùng cách nén và cùng lỗi dùng lại vật. Oracle duyệt mọi mặt nạ rồi kiểm tra trọng lượng, giá trị trực tiếp có cấu trúc độc lập hơn.

**Bài 3.** Không. Cả hai chọn một vật hợp lệ, đạt cùng giá trị tối ưu `5`. Cần kiểm tra chỉ số, tính hợp lệ và mục tiêu, không buộc cùng nhân chứng.

**Bài 4.** Phần số tập tăng thêm hệ số `2¹⁰ = 1024`, ngoài thay đổi tuyến tính theo `n`. Với ca lớn, dùng họ có đáp án biết trước, thuộc tính, nhân chứng hoặc tham chiếu phù hợp khác; giữ oracle mũ ở miền nhỏ.

**Bài 5.** Ba vật trọng lượng `1`, giá trị `10⁹`, sức chứa `3` có tổng tối ưu `3000000000`, vượt số nguyên có dấu 32 bit. Nhỏ về số cấu hình không đồng nghĩa nhỏ về độ lớn số học.

**Bài 6.** Không có kết quả hoàn tất của ứng viên. Tự thay đầu ra thiếu bằng `0` che lỗi chạy và có thể tạo một sự đồng ý giả. Phải ghi trạng thái thất bại riêng.

**Bài 7.** Một bản chỉ cam kết đúng với trọng lượng dương không bị bác bỏ bởi một dữ liệu ngoài miền. Cần giữ ca rút gọn hợp lệ, hoặc phát biểu rõ bạn đang mở rộng hợp đồng và phải kiểm tra các phiên bản theo hợp đồng mới.

## 18. Danh sách tự kiểm tra trước khi tin kết quả đối chiếu

1. Oracle và ứng viên có cùng đặc tả, miền và quy tắc tính nghiệm không?
2. Oracle có một lập luận bao phủ mọi nghiệm và kiểm tra bằng tay chưa?
3. Hai bản có đủ khác nhau để giảm nguy cơ chia sẻ cùng lỗi không?
4. Kích thước và số ca có phù hợp chi phí oracle không?
5. Mọi bản có đọc chính cùng đầu vào đã lưu không?
6. Bộ so sánh có xử lý đúng đáp án nguyên, số thực hoặc nhiều nghiệm không?
7. Trạng thái hoàn tất, ngoại lệ và thiếu đầu ra có được phân biệt không?
8. Khi bất đồng, ca gốc và ca rút gọn hợp lệ có được giữ chưa?
9. Các ca kiểu số, đầu mút và nhiều bộ liên tiếp có nằm trong kế hoạch kiểm tra không?
10. Kết quả thực nghiệm có được báo đúng phạm vi thay vì coi là chứng minh toàn miền không?

Vét cạn là một công cụ mạnh cho gỡ lỗi khi được dùng trong miền nhỏ có kiểm soát. Một oracle đơn giản cùng ca đã lưu và phép so đúng đặc tả biến lỗi khó đoán thành phản ví dụ cụ thể, giúp bạn sửa bản nhanh theo nguyên nhân và giữ lại bằng chứng để kiểm tra những lần thay đổi sau.