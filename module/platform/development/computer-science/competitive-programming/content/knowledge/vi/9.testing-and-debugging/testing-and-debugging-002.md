# Tạo dữ liệu ngẫu nhiên với tham số và seed tái lập

Kiểm thử ngẫu nhiên có ích khi không gian đầu vào quá lớn để liệt kê bằng tay. Nhưng một ca làm chương trình sai chỉ thực sự giúp gỡ lỗi nếu bạn giữ lại được nó. Thông báo “đã có lần chạy sai” không đủ khi lần chạy tiếp theo tạo một bộ dữ liệu khác.

Một bộ sinh tốt cần tạo dữ liệu hợp lệ, có các tham số điều khiển rõ ràng và cho phép tái tạo từng ca. Seed là một phần của khả năng tái lập, cùng với mã bộ sinh, tham số, môi trường và chính đầu vào đã lưu.

Sau bài học, bạn cần có khả năng:

- Thiết kế bộ sinh theo ràng buộc của bài thay vì chỉ gọi ngẫu nhiên mọi trường.
- Dùng đối tượng sinh số với seed tường minh.
- Gắn seed riêng cho từng ca để chạy lại độc lập.
- Lưu dữ liệu và metadata đủ để tái hiện một lần sai.
- Phối hợp các phân phối ngẫu nhiên với ca biên, đối chiếu và rút gọn phản ví dụ.

## 1. Seed điều khiển một chuỗi lựa chọn

Bộ sinh giả ngẫu nhiên duy trì một trạng thái nội bộ. Với cùng cách khởi tạo và cùng chuỗi thao tác, nó tạo lại cùng chuỗi kết quả trong phạm vi bảo đảm của cách triển khai đang dùng.

Có thể hình dung:

```text
seed → trạng thái đầu → lần lấy số 1 → lần lấy số 2 → ...
```

Seed không chỉ định trực tiếp một ca theo nghĩa độc lập với mã. Ca được tạo còn phụ thuộc:

- Thứ tự gọi bộ sinh.
- Hàm lấy số và miền lấy số.
- Những nhánh điều kiện đã đi qua.
- Thứ tự các tập ứng viên.
- Thuật toán và phiên bản của thư viện.

Thêm một lần lấy số ngẫu nhiên ở giữa có thể làm mọi lựa chọn phía sau thay đổi, dù seed vẫn giữ nguyên.

## 2. Dùng một đối tượng sinh số riêng

Trong Python:

```python
import random

rng = random.Random(20261215)
size = rng.randint(1, 30)
values = [rng.randint(-20, 20) for _ in range(size)]
```

`randint(low, high)` ở đây lấy cả hai đầu. Với `randrange(stop)`, miền là từ `0` đến trước `stop`. Nhầm hai hợp đồng có thể tạo chỉ số vượt biên hoặc bỏ mất đầu mút cần thử.

Dùng `rng` riêng giúp tách trạng thái bộ sinh dữ liệu khỏi các phần khác. Nếu lời giải đang kiểm tra cũng là một thuật toán ngẫu nhiên, không nên để nó lấy số từ cùng một đối tượng rồi làm thay đổi những ca tiếp theo.

Một đoạn C++ tương ứng về ý tưởng:

```cpp
#include <random>

std::mt19937 rng(20261215u);
std::uniform_int_distribution<int> size_dist(1, 30);
std::uniform_int_distribution<int> value_dist(-20, 20);

int n = size_dist(rng);
```

Tương ứng về ý tưởng không có nghĩa C++ và Python tạo cùng chuỗi số với cùng seed. Cách khởi tạo, lấy số trong một khoảng và cách triển khai có thể khác. Muốn hai lời giải đọc cùng dữ liệu, sinh một lần rồi lưu tệp cho cả hai.

### 2.1. Không khởi tạo lại seed ở mỗi lần lấy số

```python
def draw_value():
    rng = random.Random(123)
    return rng.randint(1, 100)
```

Mỗi lần gọi hàm đều bắt đầu từ cùng trạng thái, nên nó trả lại cùng lựa chọn đầu tiên trong môi trường đó. Đây không phải một chuỗi giá trị đa dạng như thường mong muốn.

Tạo `rng` một lần cho một ca hoặc một luồng sinh, rồi truyền nó vào những hàm cần dùng.

### 2.2. Không dùng thời gian hiện tại mà quên lưu seed

Seed lấy tự động có thể hữu ích để khám phá các ca khác nhau, nhưng nếu không lưu lại thì lần sai khó tái hiện. Với gỡ lỗi, thường nên truyền một số nguyên rõ ràng qua tham số hoặc in và lưu chính seed đã chọn trước khi sinh.

Ngay cả khi đã lưu seed, vẫn lưu đầu vào cụ thể. Tệp ca lỗi là bằng chứng trực tiếp không phụ thuộc việc bạn còn giữ nguyên bộ sinh hay không.

## 3. Định nghĩa miền hợp lệ trước khi viết bộ sinh

Ví dụ trong bài là một bài truy vấn mảng tự chứa:

- Mảng có `n ≥ 1` phần tử, chỉ số từ `1`.
- Thao tác `1 k value` gán giá trị mới tại vị trí `k`.
- Thao tác `2 L R` hỏi tổng đoạn đóng `[L, R]`.
- Mỗi ca có `q ≥ 1` thao tác.
- Giá trị có thể âm, bằng không hoặc dương trong miền cấu hình.

Định dạng:

```text
n q
a1 a2 ... an
q dòng thao tác
```

Bộ sinh phải bảo đảm:

```text
1 ≤ k ≤ n
1 ≤ L ≤ R ≤ n
value_min ≤ ai, value ≤ value_max
```

Nếu bài đích có miền giá trị khác, chẳng hạn chỉ có số dương, hãy thay cấu hình cho đúng. Dữ liệu ngoài đặc tả không phải phản ví dụ hợp lệ cho bài đó.

### Tham số nên tách rõ

| Tham số | Vai trò |
|---|---|
| Seed gốc | Xác định nhóm ca có thể tái lập |
| Mã ca | Chọn một ca độc lập trong nhóm |
| Số ca | Lượng kiểm thử sẽ sinh |
| Cận `n`, `q` | Độ lớn cấu trúc và chuỗi thao tác |
| Cận giá trị | Số âm, số nhỏ, số sát giới hạn |
| Tỉ lệ cập nhật | Thành phần tương đối của chuỗi thao tác |
| Chế độ giá trị | Phân phối rộng, miền nhỏ hoặc mọi giá trị bằng nhau |
| Thư mục dữ liệu | Nơi giữ đầu vào và bản ghi cấu hình |

Cấu hình gỡ lỗi thường dùng kích thước nhỏ để đối chiếu với lời giải chậm. Cấu hình hiệu năng dùng kích thước lớn theo giới hạn, với cách xác nhận kết quả phù hợp khác.

## 4. Seed riêng từng ca giúp tái tạo độc lập

Nếu chỉ có một `rng` cho cả chiến dịch, muốn sinh lại ca thứ `500` có thể phải thực hiện đúng mọi lần lấy số của `499` ca trước. Sửa một ca trước làm thay đổi ca sau.

Một cách đơn giản là gắn seed cho từng mã ca:

```text
case_seed = (master_seed + case_id) mod 2³²
```

Sau đó tạo một `Random(case_seed)` riêng cho ca đó. Với các mã ca không lặp trong một đoạn có độ dài nhỏ hơn `2³²`, các seed theo công thức này cũng không lặp.

Đây là quy tắc ánh xạ để tái lập và điều phối. Nó không phải một chứng minh rằng các ca độc lập hoàn toàn về thống kê hoặc rằng mọi kiểu đầu vào đã được bao phủ.

Lợi ích thực hành:

- Chạy lại riêng một `case_id` mà không sinh các ca trước.
- Tăng số ca không làm thay đổi những ca đã có cùng mã và cùng cấu hình.
- Chia dải mã ca cho các lượt chạy khác nhau mà vẫn giữ danh tính rõ ràng.

Nếu bộ sinh chạy song song, không để các luồng tranh nhau lấy số từ cùng một đối tượng rồi coi thứ tự lên lịch là ổn định. Gắn mã và seed riêng theo một quy tắc xác định sẽ dễ kiểm soát hơn.

## 5. Một bộ sinh hoàn chỉnh có tham số và metadata

Mẫu Python dưới đây tạo đầu vào cho bài truy vấn đã định nghĩa. Nó chỉ sinh dữ liệu và bản ghi; lời giải cần kiểm tra và lời giải tham chiếu là các chương trình riêng.

Quy ước của mẫu:

- `case_id` bắt đầu từ `0`.
- Thao tác đầu luôn là truy vấn để mỗi ca có ít nhất một kết quả.
- `update_percent` là xác suất chọn cập nhật ở các thao tác còn lại, không phải cam kết đúng từng ấy phần trăm trong một ca ngắn.
- Mỗi ca được ghi thành một tệp độc lập, không thêm số lượng test vào định dạng bài.

```python
import argparse
import hashlib
import json
import platform
import random
import sys
from pathlib import Path

GENERATOR_VERSION = "array-queries-v1"
SEED_SPACE = 1 << 32


def make_case(case_seed, args):
    rng = random.Random(case_seed)
    n = rng.randint(args.n_min, args.n_max)
    q = rng.randint(args.q_min, args.q_max)

    anchor = rng.randint(args.value_min, args.value_max)
    pool = sorted(
        {args.value_min, args.value_max}
        | {x for x in (-1, 0, 1)
           if args.value_min <= x <= args.value_max}
    )

    def draw_value():
        if args.mode == "equal":
            return anchor
        if args.mode == "small-pool":
            return rng.choice(pool)
        return rng.randint(args.value_min, args.value_max)

    initial = [draw_value() for _ in range(n)]
    lines = [f"{n} {q}", " ".join(map(str, initial))]
    query_count = 0

    for step in range(q):
        is_update = (
            step > 0 and rng.randrange(100) < args.update_percent
        )
        if is_update:
            position = rng.randint(1, n)
            value = draw_value()
            lines.append(f"1 {position} {value}")
        else:
            left = rng.randint(1, n)
            right = rng.randint(1, n)
            if left > right:
                left, right = right, left
            lines.append(f"2 {left} {right}")
            query_count += 1

    raw = ("\n".join(lines) + "\n").encode("ascii")
    return raw, n, q, query_count


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--start-case", type=int, default=0)
    parser.add_argument("--cases", type=int, default=100)
    parser.add_argument("--n-min", type=int, default=1)
    parser.add_argument("--n-max", type=int, default=30)
    parser.add_argument("--q-min", type=int, default=1)
    parser.add_argument("--q-max", type=int, default=60)
    parser.add_argument("--value-min", type=int, default=-20)
    parser.add_argument("--value-max", type=int, default=20)
    parser.add_argument("--update-percent", type=int, default=40)
    parser.add_argument(
        "--mode", choices=("uniform", "equal", "small-pool"),
        default="uniform",
    )
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    if not (0 <= args.seed < SEED_SPACE):
        parser.error("seed must be in [0, 2^32)")
    if not (1 <= args.cases <= 10000):
        parser.error("cases must be in [1, 10000] for this generator")
    if not (0 <= args.start_case < SEED_SPACE):
        parser.error("start-case must be in [0, 2^32)")
    if args.start_case + args.cases > SEED_SPACE:
        parser.error("case id range must stay below 2^32")
    if not (1 <= args.n_min <= args.n_max):
        parser.error("require 1 <= n-min <= n-max")
    if not (1 <= args.q_min <= args.q_max):
        parser.error("require 1 <= q-min <= q-max")
    if args.value_min > args.value_max:
        parser.error("value-min must not exceed value-max")
    if not (0 <= args.update_percent <= 100):
        parser.error("update-percent must be in [0, 100]")

    args.out.mkdir(parents=True, exist_ok=True)
    records = []

    for offset in range(args.cases):
        case_id = args.start_case + offset
        case_seed = (args.seed + case_id) % SEED_SPACE
        raw, n, q, query_count = make_case(case_seed, args)
        filename = f"case_{case_id:06d}.in"
        (args.out / filename).write_bytes(raw)
        records.append({
            "case_id": case_id,
            "case_seed": case_seed,
            "file": filename,
            "n": n,
            "q": q,
            "query_count": query_count,
            "sha256": hashlib.sha256(raw).hexdigest(),
        })

    configuration = vars(args).copy()
    configuration["out"] = str(configuration["out"])
    manifest = {
        "generator_version": GENERATOR_VERSION,
        "python_version": sys.version,
        "implementation": platform.python_implementation(),
        "command_arguments": sys.argv,
        "configuration": configuration,
        "cases": records,
    }
    (args.out / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
```

Đây là mã mẫu để tự lưu thành chương trình bộ sinh và chạy trong môi trường luyện tập; bài không khẳng định các tệp hoặc kết quả của mẫu đã được tạo sẵn.

### Lệnh dùng mẫu

```text
python generator.py --seed 20261215 --cases 100 --n-max 30 --q-max 60 --out work/random-cases
```

Khi cần chạy lại riêng ca `37`, giữ nguyên seed gốc và các tham số miền dữ liệu, đặt `--start-case 37 --cases 1`, đồng thời chọn nơi lưu phù hợp. Mã ca và seed riêng cho phép tái tạo mà không cần chạy `37` ca trước.

Giới hạn `10000` ca trong mã là một lựa chọn của bộ sinh minh họa, không phải giới hạn chung của mọi bài thi.

## 6. Vì sao bộ sinh này tạo dữ liệu hợp lệ?

Có thể kiểm tra từ cách xây dựng:

- `n`, `q` được lấy trong các khoảng đã xác nhận không rỗng và dương.
- Mảng ban đầu có đúng `n` giá trị trong miền cấu hình.
- Vòng lặp tạo đúng `q` thao tác.
- Cập nhật lấy vị trí trong `1..n` và giá trị hợp lệ.
- Truy vấn lấy hai đầu trong `1..n`, rồi sắp chúng để có `L ≤ R`.
- Các token được ghi bằng số thập phân và khoảng trắng đúng định dạng.

Vì vậy, có thể lập luận về tính hợp lệ trước khi dùng dữ liệu để đánh giá lời giải.

Vẫn nên có một bộ kiểm tra đầu vào riêng khi phát triển bộ sinh. Nó đọc lại tệp và xác nhận số phần tử, số thao tác, miền giá trị, loại thao tác, các chỉ số và việc không có token thừa.

Bộ kiểm tra đọc lại giúp phát hiện lỗi khi mã bộ sinh được sửa về sau, hoặc khi bước ghi tệp không còn khớp cấu trúc mà hàm sinh đang tạo.

### Không sinh ngẫu nhiên rồi bỏ qua các ca không hợp lệ một cách mù quáng

Cách “thử đến khi đạt” có thể chậm hoặc không kết thúc nếu tham số không có nghiệm. Ví dụ, muốn lấy `n` số khác nhau từ một miền chỉ có ít hơn `n` giá trị là bất khả thi.

Với đồ thị đơn, số cạnh tối đa cũng bị chặn bởi số cặp đỉnh. Cần kiểm tra cấu hình trước, thay vì để một vòng lặp thêm cạnh ngẫu nhiên chờ mãi khi không còn cạnh mới hợp lệ.

## 7. Phân phối ngẫu nhiên cũng là một tham số thiết kế

Một bộ sinh hợp lệ chưa chắc tạo dữ liệu hữu ích cho lỗi đang tìm.

Trong mẫu, hai đầu đoạn được lấy độc lập rồi đổi chỗ nếu cần. Cách đó không tạo phân phối đều trên toàn bộ các đoạn hợp lệ.

Ví dụ `n = 3`, có `9` cặp đầu mút có thứ tự trước khi đổi chỗ:

- Đoạn một phần tử như `[1,1]` có một cặp tạo ra nó.
- Đoạn khác hai đầu như `[1,2]` có hai cặp: `(1,2)` và `(2,1)`.

Do đó xác suất của hai loại không giống nhau. Đây không phải lỗi nếu mục tiêu chỉ là một bộ sinh hợp lệ với phân phối được hiểu rõ. Nhưng không nên gọi nó là “đều trên mọi đoạn”.

Nếu muốn kiểm tra nhiều đoạn một phần tử, hãy chủ động tạo một nhóm `L = R`. Nếu muốn kiểm tra biên, tạo nhóm `[1,n]`, nhóm bắt đầu ở `1` hoặc kết thúc ở `n`.

### Ba chế độ giá trị trong mẫu

| Chế độ | Mục tiêu |
|---|---|
| `uniform` | Tạo giá trị trong toàn khoảng cấu hình |
| `equal` | Mọi giá trị khởi tạo và giá trị gán đều bằng cùng một giá trị của ca |
| `small-pool` | Tạo nhiều giá trị lặp từ hai biên và các giá trị nhỏ hợp lệ |

Các chế độ nhằm tấn công những lớp lỗi khác nhau. `equal` có thể làm lộ việc xử lý gán lặp hoặc giả thiết về giá trị phân biệt. `small-pool` tăng khả năng trùng giá trị và đụng các trường hợp `-1`, `0`, `1` khi chúng thuộc miền.

Thay mode có thể thay số lần lấy số từ `rng`, từ đó đổi cả các thao tác phía sau. Nếu thí nghiệm cần giữ nguyên chuỗi thao tác nhưng chỉ đổi giá trị, hãy dùng các luồng sinh riêng cho cấu trúc thao tác và cho giá trị, với quy tắc seed được ghi rõ.

## 8. Đừng chờ ngẫu nhiên tự sinh mọi ca biên

Với miền lớn, một số cấu trúc quan trọng có xác suất thấp. Hãy có một bộ ca xác định song song với bộ ngẫu nhiên:

- `n = 1` và truy vấn vị trí duy nhất.
- Truy vấn toàn mảng.
- Gán cùng một giá trị hai lần vào cùng vị trí.
- Gán tại hai đầu mảng.
- Nhiều truy vấn liên tiếp không có cập nhật.
- Nhiều cập nhật rồi mới truy vấn.
- Tổng vượt giới hạn số nguyên 32 bit nếu miền bài cho phép.
- Giá trị ở đúng hai biên hợp lệ.

Một tỉ lệ cập nhật `40%` không bảo đảm trong một ca có đủ mọi kiểu tương tác. Các trường hợp đặc biệt cần được chủ động lên lịch.

Tương tự, với bài cây, một bộ sinh ngẫu nhiên có thể rất ít tạo cây hình dây. Nếu cần kiểm tra độ sâu đệ quy, hãy tạo hình dây trực tiếp; nếu cần nhiều đỉnh chờ, tạo hình sao.

## 9. Sinh dữ liệu có cấu trúc bằng cách xây dựng

Không phải mọi ràng buộc đều nên được kiểm tra bằng cách sinh rồi loại.

### Cây liên thông

Có thể tạo cây trên các đỉnh `1..n` bằng cách, với mỗi `v = 2..n`, chọn cha trong `1..v - 1` rồi thêm cạnh cha–con.

Mỗi đỉnh mới nối vào phần đã có, nên đồ thị liên thông. Có đúng `n - 1` cạnh và không tạo chu trình khi thêm đỉnh mới, nên là cây.

Cách này tạo một họ cây hợp lệ, không phải phân phối đều trên mọi cây có nhãn. Nếu hình dạng có vai trò, bổ sung các họ cây có chủ đích thay vì dựa vào một bộ sinh duy nhất.

### Các giá trị phân biệt

Nếu cần `n` phần tử phân biệt trong một miền hữu hạn, dùng một cơ chế chọn không hoàn lại phù hợp và kiểm tra miền có ít nhất `n` phần tử. Một vòng lặp thêm ngẫu nhiên vào tập hợp có thể chậm khi gần dùng hết miền.

### Chuỗi thuộc bảng chữ cái

Lấy từ danh sách ký hiệu đã xác định, không lấy tùy ý một mã số rồi hy vọng nó là ký tự hợp lệ. Ghi thứ tự danh sách nếu nó ảnh hưởng kết quả lấy ngẫu nhiên.

### Đồ thị có số thành phần chủ đích

Chia đỉnh thành các nhóm không rỗng, bảo đảm mỗi nhóm liên thông rồi chỉ thêm cạnh trong nhóm nếu muốn giữ đúng số thành phần. Cách xây dựng này kiểm soát được thuộc tính cần thử rõ hơn một đồ thị hoàn toàn tùy ý.

## 10. Lưu gì để một ca có thể tái lập?

Seed là đầu mối, còn đầu vào đã lưu là hiện vật trực tiếp. Một bản ghi ca lỗi nên gồm:

| Mục | Lý do |
|---|---|
| Tệp đầu vào thực tế | Có thể chạy lại dù bộ sinh đã đổi |
| Seed gốc, mã ca, seed riêng | Tìm lại trong chiến dịch sinh |
| Toàn bộ tham số | Biết miền kích thước, giá trị, mode, tỉ lệ |
| Phiên bản mã bộ sinh | Cùng seed nhưng mã khác có thể tạo dữ liệu khác |
| Môi trường và phiên bản runtime | Biết phạm vi bảo đảm tái lập |
| Lệnh đã chạy | Giữ tùy chọn thực tế |
| Dấu nhận diện nội dung nếu dùng | Kiểm tra các lời giải có đọc đúng cùng tệp không |
| Bản lời giải và cấu hình chạy | Gắn lỗi với đúng mã cần sửa |
| Kết quả mong đợi, thực nhận | Xác định bất đồng cụ thể |
| Trạng thái chạy và thông báo lỗi | Phân biệt sai đáp án với dừng, quá thời gian hoặc thiếu đầu ra |

Mẫu dùng SHA-256 như dấu nhận diện các byte của tệp. Nó giúp kiểm tra bạn đang nói về cùng nội dung; không thay thế việc lưu tệp hoặc chứng minh lời giải đúng.

## 11. Phạm vi bảo đảm tái lập cần nói chính xác

Tài liệu Python phân biệt bảo đảm của một số cơ chế tương thích với khả năng thay đổi thuật toán ở các phiên bản. Không nên suy rộng rằng mọi chuỗi kết quả từ `randint`, `shuffle` hoặc các hàm khác đều phải giữ nguyên qua mọi phiên bản chỉ vì seed giống nhau. [Ghi chú về tái lập của thư viện `random`](https://docs.python.org/3/library/random.html#notes-on-reproducibility).

Các nguồn thay đổi khác ngay trong cùng chương trình:

### Thứ tự ứng viên không ổn định

Nếu chuyển một tập hợp thành danh sách rồi lấy một vị trí ngẫu nhiên, cùng chỉ số có thể chỉ một ứng viên khác khi thứ tự tập thay đổi. Tương tự, không dựa vào thứ tự duyệt không được bảo đảm của một cấu trúc băm.

Nếu thứ tự không mang ý nghĩa riêng, sắp danh sách ứng viên trước khi dùng. Trong mã mẫu, `pool` được tạo từ tập rồi `sorted` để có thứ tự xác định.

### Thêm một lần lấy số trong ghi nhật ký

Dùng `rng` để chọn một màu hoặc nhãn gỡ lỗi cũng tiêu thụ trạng thái. Nếu bộ sinh dữ liệu dùng cùng đối tượng, những giá trị sau đó đổi. Giữ các lựa chọn không liên quan ra khỏi luồng sinh dữ liệu.

### Thay điều kiện nhánh hoặc quy trình loại mẫu

Một phiên bản gọi thêm nhiều lần để loại dữ liệu không hợp lệ sẽ tiêu thụ chuỗi khác. Tăng phiên bản bộ sinh khi thay quy tắc này và tiếp tục giữ các tệp cũ làm căn cứ.

### Chạy song song với trạng thái chung

Thứ tự lấy số có thể phụ thuộc lịch chạy. Gắn luồng sinh với mã ca thay vì với thứ tự hoàn tất sẽ dễ tái lập hơn.

Vì các lý do đó, nhật ký “seed bằng `20261215`” đứng một mình chưa đủ cho một báo cáo lỗi đáng tin.

## 12. Ghép bộ sinh với một lời giải tham chiếu độc lập

Với bài truy vấn mảng nhỏ, bản tham chiếu có thể cập nhật trực tiếp và cộng từng đoạn:

```python
def reference(initial, operations):
    current = initial[:]
    answers = []

    for kind, first, second in operations:
        if kind == 1:
            current[first - 1] = second
        else:
            left, right = first, second
            answers.append(sum(current[left - 1:right]))

    return answers
```

Đoạn này giả sử dữ liệu đã được phân tích đúng và thỏa miền. Phép gán thay giá trị cũ, không cộng thêm. Lát cắt dùng đầu phải loại trừ, nên `current[left - 1:right]` tương ứng đoạn một gốc, đóng hai đầu `[left,right]`.

Chi phí tuyến tính theo độ dài đoạn phù hợp với cấu hình nhỏ. Bản nhanh có thể dùng một cấu trúc tổng động; hai bản cần đọc chính cùng một tệp, áp cùng đặc tả và tạo cùng dãy đáp án.

Quy trình đối chiếu:

1. Sinh và lưu ca trước khi chạy lời giải.
2. Kiểm tra đầu vào hợp lệ.
3. Chạy bản tham chiếu và bản cần kiểm tra với giới hạn chạy phù hợp.
4. Kiểm tra trạng thái hoàn tất, rồi mới so đầu ra.
5. Nếu lệch, lưu ca và điểm bất đồng đầu tiên.

Nếu bản cần kiểm tra bị dừng, không chỉ so phần đầu ra còn sót lại rồi coi đó là một lỗi giá trị đơn thuần. Nếu bài có nhiều nghiệm hợp lệ, dùng bộ kiểm tra tính chất phù hợp thay vì so một chuỗi cố định.

## 13. Từ ca ngẫu nhiên tới phản ví dụ dễ hiểu

Một ca dài có thể phát hiện lỗi nhưng khó giải thích. Sau khi lưu bản gốc, hãy thử rút gọn:

- Bỏ các thao tác sau điểm sai đầu tiên.
- Bỏ những cập nhật không liên quan mà vẫn giữ lỗi.
- Giảm số phần tử nếu có thể cập nhật các chỉ số cho hợp lệ.
- Đưa giá trị về `0`, `1`, `-1` hoặc gần biên đơn giản hơn nếu miền cho phép.
- Giảm số thao tác và giữ lại chuỗi ngắn tái hiện lỗi.

Mỗi bước rút gọn phải chạy lại điều kiện gây lỗi. Không có bảo đảm rằng một ca nhỏ hơn vẫn giữ cùng lỗi chỉ từ việc hình thức trông giống.

Lưu cả hai:

```text
Ca gốc sinh từ seed và cấu hình
Ca rút gọn dùng để giải thích và kiểm thử hồi quy
```

Ca rút gọn thường không còn là đầu ra trực tiếp của bộ sinh với seed ban đầu. Metadata của nó nên ghi nguồn gốc từ ca nào, thay vì khẳng định chạy lại seed sẽ tạo đúng bản đã rút gọn.

Sau khi sửa, chạy lại ca rút gọn, ca gốc và những nhóm liên quan. Giữ chúng trong bộ hồi quy, đồng thời tiếp tục dùng các seed hoặc chế độ khác để tìm những lỗi chưa được phát hiện.

## 14. Đánh giá độ bao phủ theo nhóm, không chỉ theo số ca

Một chiến dịch `10000` ca có thể không thử lần nào một giá trị âm nếu cấu hình chỉ lấy số dương. Một triệu truy vấn ngẫu nhiên có thể thiếu một chuỗi gán lặp rất cụ thể.

Hãy thống kê những thuộc tính có ý nghĩa với thuật toán:

- Có bao nhiêu ca `n = 1`?
- Có truy vấn toàn mảng và một phần tử không?
- Có cập nhật hai đầu không?
- Có số âm, không và giá trị biên trong miền không?
- Có gán bằng giá trị hiện tại không?
- Có chuỗi nhiều test làm lộ dữ liệu cũ không?
- Với đồ thị, có hình dây, hình sao, nhiều thành phần hoặc chu trình nếu hợp lệ không?

Các thống kê không chứng minh lời giải đúng, nhưng giúp biết bộ sinh đang bỏ trống nhóm nào. Khi một nhóm quan trọng chưa xuất hiện, thêm ca có chủ đích thường hiệu quả hơn tăng số lượng một phân phối không phù hợp.

Kiểm thử ngẫu nhiên tìm phản ví dụ; chứng minh giải thích vì sao không có phản ví dụ trong toàn miền. Hai công việc hỗ trợ nhau nhưng không thay thế nhau.

## 15. Lỗi thường gặp trong chính bộ sinh

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Không lưu seed hoặc tệp | Không tái tạo được lần sai | Lưu trước khi chạy ứng viên |
| Tạo lại cùng seed trong mỗi lần lấy số | Nhiều giá trị hoặc ca lặp ngoài ý muốn | Tạo một đối tượng cho ca rồi dùng tiếp |
| Hai ngôn ngữ tự sinh với cùng seed | Có thể đang so trên dữ liệu khác nhau | Dùng chung tệp đã sinh |
| Tham số không có nghiệm | Vòng loại mẫu có thể không kết thúc | Kiểm tra cấu hình trước |
| Sinh chỉ số bằng cận sai | Tạo đầu vào không hợp lệ | Phát biểu và kiểm tra miền từng trường |
| Dùng thứ tự tập không ổn định | Cùng seed có thể chọn ứng viên khác | Tạo thứ tự xác định |
| Chỉ sinh số nhỏ | Bỏ qua lỗi kiểu số | Thêm nhóm sát giới hạn |
| Chỉ ghi tổng số ca đã qua | Không biết nhóm nào đã được thử | Ghi mode và thuộc tính quan trọng |
| Lưu đè ca lỗi rồi sửa bộ sinh | Mất bằng chứng gốc | Giữ riêng bản gốc và bản rút gọn |

## 16. Bài tập tự luyện

### Bài 1 — Tái lập một ca riêng

Dùng quy tắc seed từng ca của bài. Seed gốc là `20261215`, mã ca là `37`. Seed riêng là bao nhiêu? Muốn tái tạo đúng ca còn cần giữ những thông tin nào?

### Bài 2 — Đặt seed trong vòng lặp

Một vòng lặp tạo `Random(123)` mới rồi lấy một số mỗi lần. Vì sao các lần có thể giống nhau? Nên đặt đối tượng ở đâu nếu muốn một chuỗi tái lập nhưng đa dạng?

### Bài 3 — Tỉ lệ cập nhật

Trong mẫu, `update_percent = 40` và `q = 10`. Có bảo đảm đúng `4` cập nhật không? Thao tác đầu có nằm trong quy tắc chọn ngẫu nhiên cập nhật đó không?

### Bài 4 — Phân phối đoạn

Với `n = 3`, lấy hai đầu độc lập rồi sắp lại có tạo phân phối đều trên sáu đoạn hợp lệ không? So xác suất đoạn `[1,1]` và `[1,2]`.

### Bài 5 — Ràng buộc không thể thỏa

Bạn muốn tạo `8` số phân biệt trong miền `1..5` bằng cách lấy ngẫu nhiên rồi thêm vào tập cho đến khi đủ. Điều gì sai và cần kiểm tra gì trước khi sinh?

### Bài 6 — Ca đã rút gọn

Một ca lỗi được sinh từ seed xác định rồi bị xóa bớt một nửa thao tác mà vẫn sai. Vì sao chỉ lưu seed không tái tạo trực tiếp bản rút gọn? Nên giữ các hiện vật nào?

### Bài 7 — Chạy nhiều ca đều đúng

Bạn chạy một nghìn ca có giá trị trong `0..10`, không thấy lỗi. Có thể kết luận lời giải xử lý đúng tổng lớn hoặc số âm không? Hãy đề xuất cách bổ sung nhóm kiểm thử.

## 17. Gợi ý tự đối chiếu

**Bài 1.** Seed riêng là `20261252`, chưa cần quay vòng modulo. Còn cần mã và phiên bản bộ sinh, cấu hình miền, mode, tỉ lệ, môi trường và tệp thực tế để tái lập đáng tin cậy.

**Bài 2.** Mỗi đối tượng bắt đầu lại từ cùng trạng thái, nên lấy lại phần tử đầu của cùng chuỗi. Tạo đối tượng một lần cho ca hoặc bên ngoài vòng lấy số rồi dùng liên tiếp.

**Bài 3.** Không bảo đảm đúng `4` cập nhật. Đây là xác suất cho từng thao tác sau thao tác đầu; trong mẫu, thao tác đầu bị cố định là truy vấn. Với `q = 1`, ca chỉ có truy vấn dù tham số cập nhật bằng `100`.

**Bài 4.** Không đều. `[1,1]` có xác suất `1/9`; `[1,2]` được tạo từ hai cặp có thứ tự nên có xác suất `2/9`. Điều này khác phân phối đều `1/6` trên sáu đoạn.

**Bài 5.** Miền chỉ có `5` giá trị, không thể lấy `8` giá trị phân biệt. Cần kiểm tra lực lượng miền và dùng một cách chọn không hoàn lại phù hợp khi cấu hình có nghiệm.

**Bài 6.** Seed tái tạo ca gốc theo mã cũ, không ghi lại những bước rút gọn thủ công. Lưu ca gốc, bản rút gọn, metadata nguồn và điều kiện lỗi còn được giữ.

**Bài 7.** Không. Các đầu vào đó không bao phủ số âm và có thể không tạo tổng gần giới hạn kiểu số. Thêm nhóm âm nếu hợp lệ, nhóm giá trị biên và kích thước đủ tạo tổng lớn, cùng các ca xác định có đáp án biết trước.

## 18. Danh sách tự kiểm tra trước khi dùng bộ sinh

1. Miền hợp lệ của từng trường đã được phát biểu chưa?
2. Tham số có được kiểm tra là có nghiệm trước khi sinh không?
3. Seed và đối tượng sinh số có vòng đời rõ ràng không?
4. Mỗi mã ca có thể tái tạo độc lập không?
5. Thứ tự ứng viên và chuỗi gọi có phụ thuộc yếu tố không được ghi lại không?
6. Mọi lời giải có đọc cùng đầu vào đã lưu không?
7. Có ca biên và các họ cấu trúc chủ đích ngoài ngẫu nhiên không?
8. Khi thất bại, đầu vào, metadata và kết quả có được giữ trước khi sửa không?
9. Bản rút gọn có được lưu riêng và vẫn thuộc miền đề không?

Một bộ sinh hữu ích tạo ra được cả dữ liệu hợp lệ lẫn bằng chứng có thể lặp lại. Khi seed, tham số và tệp đầu vào được quản lý rõ ràng, một lần sai ngẫu nhiên trở thành một phản ví dụ cụ thể mà bạn có thể phân tích, sửa và giữ lại để ngăn lỗi quay lại.