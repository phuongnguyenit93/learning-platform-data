# Tách bộ sinh, lời giải chậm và chương trình cần kiểm tra để chạy lại đúng seed gây lỗi

Một vòng kiểm thử đối chiếu đáng tin cậy phải cho biết dữ liệu nào đã được chạy, bản nào tạo đáp án tham chiếu và bản nào bị lệch. Khi bộ sinh, lời giải chậm và chương trình cần kiểm tra trộn chung, thay đổi ở một phần có thể làm thay đổi dữ liệu hoặc trạng thái của phần khác, khiến lỗi khó tái hiện.

Tách các thành phần giúp bạn dùng chính một đầu vào cho nhiều lời giải, lưu ca thất bại trước khi sửa và kiểm tra lại cùng ca sau này. **Seed là thông tin để tái tạo một quá trình sinh; tệp đầu vào đã lưu là bằng chứng trực tiếp của lần chạy.** Muốn chạy lại đúng lỗi, cần giữ cả cấu hình sinh lẫn bản dữ liệu thực sự đã dùng.

Bài học áp dụng nhánh truy vấn động của tình huống `luyen-de-theo-ma`: đối chiếu Fenwick với bản duyệt trực tiếp, dùng seed `17` để sinh `100` ca nhỏ, mỗi ca có từ `1` đến `30` phần tử và `60` thao tác. Các ca được biên soạn để kiểm tra cục bộ; trước khi nộp, đọc định dạng và giới hạn chuẩn của đề liên quan.

## 1. Chia trách nhiệm thành bốn thành phần

```text
Bộ sinh → các tệp .in và bản kê dữ liệu
                 ├─ Lời giải chậm → kết quả tham chiếu
                 └─ Chương trình cần kiểm tra → kết quả thực tế
                                             ↓
                                     Công cụ điều phối
                          kiểm tra → lưu thất bại đầu tiên → dừng
```

| Thành phần | Trách nhiệm | Điều cần tránh |
| --- | --- | --- |
| Bộ sinh | Tạo đầu vào hợp lệ, lưu dữ liệu và cấu hình | Dùng bản cần kiểm tra để quyết định dữ liệu hoặc đáp án |
| Lời giải chậm | Tính đúng trên miền nhỏ bằng cách dễ kiểm chứng | Sao chép phần logic Fenwick đang bị nghi ngờ |
| Chương trình cần kiểm tra | Đọc giao diện bài và tạo đáp án | Tự sinh dữ liệu hoặc đọc seed để đoán kết quả |
| Công cụ điều phối | Chạy cùng dữ liệu, kiểm tra, lưu và dừng | Trộn mọi lỗi thành một nhãn sai đáp án |

Hai lời giải chỉ đọc dữ liệu được cung cấp. Bộ sinh cũng không quyết định chương trình nào đúng khi có sai khác. Tách tệp không tự tạo độc lập về lập luận: nếu hai bản sao chép cùng công thức sai, chúng vẫn có thể khớp nhau. Cần một cách tham chiếu đơn giản và được kiểm tra bằng tay.

## 2. Ca nền cho truy vấn động

Nhánh thực hành liên quan [CSES 1648](https://cses.fi/problemset/task/1648), dùng chỉ số bắt đầu từ `1`, tính cả hai đầu đoạn:

```text
5 7
1000000000 1000000000 1000000000 7 2
2 1 3
1 2 4
2 1 3
1 2 4
2 2 2
1 5 10
2 4 5
```

Trong ca này:

```text
1 k u: gán phần tử tại vị trí k thành u.
2 l r: hỏi tổng đoạn đóng [l, r].
```

Đầu ra, không có dấu phân cách hàng nghìn:

```text
3000000000
2000000004
4
17
```

Đây là một ca độc lập, không có số lượng test `t` đứng trước. Nếu sinh 100 ca theo cùng giao diện, lưu 100 tệp riêng hoặc dùng bộ điều phối gọi 100 lần. Không nối chúng thành định dạng mới rồi đưa cho chương trình chỉ giải một ca.

Ca này kiểm tra tổng vượt 32 bit, truy vấn một phần tử, cập nhật cuối mảng và phép gán lặp cùng giá trị. Nếu Fenwick cung cấp thao tác cộng một lượng, phép gán cần:

```text
delta = giá trị mới − giá trị hiện tại
tree.add(k, delta)
a[k] = giá trị mới
```

Ở lần gán `4` thứ hai, `delta = 0`. Cộng trực tiếp `4` vào cây làm sai trạng thái. Trong C++, kiểm tra kiểu toán hạng của phép cộng, trừ trung gian, không chỉ kiểu biến nhận đáp án. Python có số nguyên tăng độ lớn theo giá trị trong giới hạn tài nguyên, nhưng vẫn phải giữ đúng ý nghĩa phép gán.

## 3. Tổ chức tệp và hợp đồng dữ liệu

Một cấu trúc cục bộ gợi ý:

```text
range-sum-practice/
  generate.py
  slow.py
  candidate.py
  check.py
  cases-seed17/
    manifest.json
    case-001.in
    ...
    case-100.in
  failure/
    case.in
    expected.out
    actual.out
    reference.stderr
    candidate.stderr
    metadata.json
```

`candidate.py` có thể được thay bằng bản C++ đã biên dịch. Công cụ phải chỉ đúng lệnh của bản muốn kiểm tra. Dữ liệu được tạo một lần và dùng lại; thư mục thất bại được tạo khi có lỗi và không bị ghi đè ở vòng tiếp theo.

Hợp đồng của bộ sinh minh họa:

- `1 ≤ n ≤ 30`, `q = 60`.
- Giá trị ban đầu và giá trị gán là số nguyên trong `[1, 10^9]`.
- Cập nhật dùng chỉ số trong `[1, n]`.
- Truy vấn thỏa `1 ≤ l ≤ r ≤ n`.
- Mỗi thao tác có đúng ba token.

Miền giá trị là lựa chọn cho bộ nhỏ, không thay thế giới hạn chính thức. Bộ sinh nên có gán lặp, hỏi một phần tử, hỏi toàn dãy và cập nhật hai đầu. Chỉ sinh tự do có thể hiếm gặp đúng trình tự gây lỗi.

Công cụ cần kiểm tra hợp đồng. Nếu dữ liệu sinh sai, hãy sửa bộ sinh trước khi quy lỗi cho lời giải. Tên tệp giống nhau không chứng minh nội dung giống nhau; bản kê có thể lưu dấu băm để nhận diện byte.

## 4. Vì sao seed chưa đủ?

Một nguồn ngẫu nhiên riêng như `random.Random(17)` giúp tránh phần khác của công cụ vô tình tiêu thụ cùng trạng thái. Tuy nhiên, kết quả còn phụ thuộc mã bộ sinh, thuật toán, miền giá trị, xác suất chọn thao tác và thứ tự gọi.

Nếu thêm một lần gọi để chọn tên tệp, chuỗi dữ liệu phía sau có thể đổi. Nếu chuyển từ một nguồn chung cho 100 ca sang nguồn riêng cho từng ca, cùng seed gốc không còn mô tả cùng quá trình.

Cần phân biệt:

| Mục tiêu | Cách làm |
| --- | --- |
| Chạy lại ca gây lỗi | Đọc chính `case.in` đã lưu và chạy lại hai bản |
| Tái tạo bộ từ seed | Dùng đúng mã, môi trường và cấu hình sinh, rồi so byte hoặc dấu băm |

Không cần sinh lại 100 ca chỉ để kiểm tra một ca đã có. Ngược lại, bộ mới không khớp byte không phải bằng chứng rằng lỗi cũ đã được sửa.

## 5. Bộ sinh lưu 100 ca và bản kê

Ví dụ `generate.py` dùng một nguồn chung theo thứ tự 100 ca. Vì vậy, ca 40 gắn với cả quá trình sinh 39 ca trước; không thể đặt lại seed rồi chỉ gọi sinh một lần để có ca 40.

Mỗi nhóm mười thao tác có một phép gán, một lần gán lặp, truy vấn toàn dãy và truy vấn tại vị trí vừa gán. Phần còn lại được sinh giả ngẫu nhiên. Bộ sinh không tính đáp án truy vấn.

```python
from pathlib import Path
import argparse
import hashlib
import json
import random
import sys


def choose_value(rng):
    if rng.randrange(3) == 0:
        return rng.choice((1, 2, 4, 7, 10, 1000000000))
    return rng.randint(1, 1000000000)


def make_case(rng):
    n = rng.randint(1, 30)
    initial = [choose_value(rng) for _ in range(n)]
    operations = []
    last_assignment = None

    for step in range(60):
        slot = step % 10
        if slot == 0:
            position = rng.choice((1, n, rng.randint(1, n)))
            last_assignment = (1, position, choose_value(rng))
            operation = last_assignment
        elif slot == 1:
            operation = last_assignment
        elif slot == 2:
            operation = (2, 1, n)
        elif slot == 3:
            position = last_assignment[1]
            operation = (2, position, position)
        elif rng.randrange(2) == 0:
            operation = (1, rng.randint(1, n), choose_value(rng))
        else:
            left = rng.randint(1, n)
            operation = (2, left, rng.randint(left, n))
        operations.append(operation)

    lines = [f"{n} 60", " ".join(map(str, initial))]
    lines.extend(" ".join(map(str, op)) for op in operations)
    return n, ("\n".join(lines) + "\n").encode("ascii")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=17)
    parser.add_argument("--out", type=Path, default=Path("cases-seed17"))
    args = parser.parse_args()

    destination = args.out.resolve()
    destination.mkdir(parents=True, exist_ok=False)
    rng = random.Random(args.seed)
    records = []
    for index in range(1, 101):
        n, data = make_case(rng)
        filename = f"case-{index:03d}.in"
        (destination / filename).write_bytes(data)
        records.append({
            "index": index, "file": filename, "n": n, "q": 60,
            "sha256": hashlib.sha256(data).hexdigest(),
        })

    manifest = {
        "seed": args.seed, "case_count": 100,
        "python_version": sys.version,
        "generator_sha256": hashlib.sha256(
            Path(__file__).read_bytes()
        ).hexdigest(),
        "cases": records,
    }
    (destination / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print("Generated:", destination)


if __name__ == "__main__":
    main()
```

Lệnh minh họa:

```text
python generate.py --seed 17 --out cases-seed17
```

Nếu thư mục đã tồn tại, công cụ không ghi đè. Chọn thư mục mới cho bộ khác và giữ bộ cũ đang dùng tái hiện. Dấu băm chỉ nhận diện nội dung, không chứng minh dữ liệu hợp lệ hoặc đáp án đúng.

Trong ca có slot `1`, thao tác lặp ngay phép gán ở slot `0`, nên không có thao tác khác xen vào. Điều đó bảo đảm lần gán thứ hai phải có độ chênh bằng `0`. Các nhóm mười thao tác được tạo tuần tự và vẫn có đúng `60` thao tác mỗi ca.

## 6. Lời giải chậm đọc dữ liệu, không gọi Fenwick

Ví dụ `slow.py` cho phép `0 ≤ q ≤ 60` để dùng được cho cả ca nền 7 thao tác, bộ sinh 60 thao tác và các ca rút gọn. Đây là giao diện cục bộ đã định nghĩa, không phải toàn bộ giới hạn bài chính thức.

```python
import sys


def main():
    tokens = list(map(int, sys.stdin.buffer.read().split()))
    if not tokens:
        return
    n, q = tokens[0], tokens[1]
    if not (1 <= n <= 30 and 0 <= q <= 60):
        raise ValueError("outside the small-test contract")
    if len(tokens) != 2 + n + 3 * q:
        raise ValueError("unexpected token count")

    a = tokens[2:2 + n]
    if any(not 1 <= value <= 1000000000 for value in a):
        raise ValueError("invalid initial value")

    position = 2 + n
    answers = []
    for _ in range(q):
        kind, first, second = tokens[position:position + 3]
        position += 3
        if kind == 1:
            if not (1 <= first <= n and 1 <= second <= 1000000000):
                raise ValueError("invalid assignment")
            a[first - 1] = second
        elif kind == 2:
            if not 1 <= first <= second <= n:
                raise ValueError("invalid range")
            total = 0
            for index in range(first - 1, second):
                total += a[index]
            answers.append(str(total))
        else:
            raise ValueError("unknown operation")

    if answers:
        sys.stdout.write("\n".join(answers) + "\n")


if __name__ == "__main__":
    main()
```

Gán thay trực tiếp phần tử, hỏi tổng duyệt trực tiếp đoạn. Bản này không có công thức cộng độ chênh, giảm nguy cơ sao chép cùng lỗi của cây. Thời gian `O(n + qn)` ở cận xấu; cách đọc và giữ đầu ra ở đây dùng `O(n + q)` bộ nhớ theo kích thước ca nhỏ.

Trước khi dùng làm nguồn đúng, kiểm tra ca nền bằng tay cùng ca một phần tử, gán lặp, gán hai đầu và hỏi toàn dãy. Tên `slow.py` không tự chứng minh nó đúng. Khi hai bản lệch, vẫn phải đối chiếu với đặc tả.
## 7. Giao diện của chương trình cần kiểm tra

`candidate.py`, hoặc bản C++ đã biên dịch, đọc cùng định dạng một ca. Nó không mở bản kê, không gọi bộ sinh và không dùng seed để quyết định đáp án.

Nếu dùng Fenwick, làm rõ:

```text
Cây dùng chỉ số từ đâu?
add nhận độ chênh hay giá trị mới?
Giá trị hiện tại của a[k] được giữ hoặc lấy lại ở đâu?
Tổng [l, r] được tạo từ những tổng tiền tố nào?
Mọi tổng, độ chênh và phép tính trung gian có kiểu đủ rộng không?
```

Một giao diện thông dụng:

```text
Gán k thành u:
    delta = u − a[k]
    add(k, delta)
    a[k] = u

Hỏi [l, r]:
    prefix_sum(r) − prefix_sum(l − 1)
```

Đây là mô tả để đối chiếu ý nghĩa, không thay thế chứng minh và cài đặt Fenwick. Phần cần học là bản nhanh được chạy độc lập trên dữ liệu đã lưu và được kiểm tra từ bên ngoài.

Nếu chạy C++, biên dịch thành công trước, ghi compiler, phiên bản và cờ. Không để công cụ dùng tệp thực thi cũ khi lần biên dịch mới thất bại. Chọn đúng bản trong lệnh chạy.

## 8. Bộ điều phối cần giữ vị trí sai theo hai cách

Với từng tệp:

1. Xác nhận dữ liệu khớp dấu nhận diện trong bản kê.
2. Chạy tham chiếu và kiểm tra nó kết thúc bình thường, tạo đủ đáp án.
3. Chạy bản cần kiểm tra trên cùng byte đầu vào.
4. Kiểm tra mã thoát, định dạng, số lượng và từng giá trị.
5. Lưu đầu vào, hai đầu ra, chẩn đoán và vị trí sai đầu tiên rồi dừng.

Một lỗi khởi động như sai đường dẫn là lỗi cấu hình. Nguồn tham chiếu thất bại thì chưa có đáp án đáng tin để kết luận bản nhanh sai. Không gom mọi ngoại lệ thành WA.

Trong 60 thao tác, cập nhật không in đáp án. Vì vậy cần lưu cả **số thứ tự đáp án** trong đầu ra và **số thứ tự thao tác** của truy vấn tổng tương ứng. Đáp án thứ hai có thể thuộc thao tác thứ ba vì thao tác thứ hai là phép gán. Chỉ ghi “sai ở dòng 2” dễ dẫn đến mở nhầm trạng thái.

## 9. Bộ điều phối lưu thất bại đầu tiên

Ví dụ `check.py` giả định các script cùng thư mục và bộ dữ liệu tên `cases-seed17`. Nó chỉ đọc dữ liệu đã lưu, không sinh lại giữa hai lời giải.

```python
from pathlib import Path
import hashlib
import json
import re
import subprocess
import sys

BASE = Path(__file__).resolve().parent
CASES = BASE / "cases-seed17"
FAILURE = BASE / "failure"
REFERENCE = [sys.executable, str(BASE / "slow.py")]
CANDIDATE = [sys.executable, str(BASE / "candidate.py")]
TIMEOUT = 2


def output_values(raw):
    tokens = raw.split()
    if any(re.fullmatch(rb"[+-]?[0-9]+", token) is None for token in tokens):
        raise ValueError("non-integer output token")
    return [int(token) for token in tokens]


def query_positions(data):
    tokens = list(map(int, data.split()))
    n, q = tokens[0], tokens[1]
    if len(tokens) != 2 + n + 3 * q:
        raise ValueError("invalid input token count")
    positions = []
    start = 2 + n
    for operation in range(1, q + 1):
        kind = tokens[start]
        start += 3
        if kind == 2:
            positions.append(operation)
    return positions


def execute(command, data):
    try:
        result = subprocess.run(
            command, input=data, capture_output=True,
            cwd=BASE, timeout=TIMEOUT, check=False,
        )
    except subprocess.TimeoutExpired as error:
        return {
            "status": "LOCAL_TIMEOUT", "returncode": None,
            "stdout": error.stdout or b"", "stderr": error.stderr or b"",
        }
    return {
        "status": "OK" if result.returncode == 0 else "NONZERO_EXIT",
        "returncode": result.returncode,
        "stdout": result.stdout, "stderr": result.stderr,
    }


def save_failure(record, manifest, data, reference, candidate,
                 reason, answer_index=None, operation_index=None):
    FAILURE.mkdir(exist_ok=False)
    (FAILURE / "case.in").write_bytes(data)
    (FAILURE / "expected.out").write_bytes(reference["stdout"])
    (FAILURE / "actual.out").write_bytes(candidate["stdout"])
    (FAILURE / "reference.stderr").write_bytes(reference["stderr"])
    (FAILURE / "candidate.stderr").write_bytes(candidate["stderr"])

    metadata = {
        "seed": manifest["seed"], "case": record,
        "reason": reason,
        "answer_index_1based": answer_index,
        "operation_index_1based": operation_index,
        "reference_command": REFERENCE,
        "candidate_command": CANDIDATE,
        "python_version": sys.version,
        "timeout_seconds": TIMEOUT,
        "reference_status": reference["status"],
        "candidate_status": candidate["status"],
        "reference_returncode": reference["returncode"],
        "candidate_returncode": candidate["returncode"],
        "generator_sha256": manifest["generator_sha256"],
        "reference_sha256": hashlib.sha256(
            (BASE / "slow.py").read_bytes()
        ).hexdigest(),
        "candidate_sha256": hashlib.sha256(
            (BASE / "candidate.py").read_bytes()
        ).hexdigest(),
    }
    (FAILURE / "metadata.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print("Stopped:", reason)
    print("Saved:", FAILURE)


def main():
    if FAILURE.exists():
        raise SystemExit("Preserve or rename failure before a new run")

    manifest = json.loads((CASES / "manifest.json").read_text(encoding="utf-8"))
    if manifest["seed"] != 17 or len(manifest["cases"]) != 100:
        raise SystemExit("Unexpected dataset configuration")

    for record in manifest["cases"]:
        data = (CASES / record["file"]).read_bytes()
        if hashlib.sha256(data).hexdigest() != record["sha256"]:
            raise SystemExit("Dataset changed: " + record["file"])

        positions = query_positions(data)
        reference = execute(REFERENCE, data)
        if reference["status"] != "OK":
            raise SystemExit("Reference failed on " + record["file"])
        try:
            expected = output_values(reference["stdout"])
        except ValueError:
            raise SystemExit("Reference output format failed")
        if len(expected) != len(positions):
            raise SystemExit("Reference output count failed")

        candidate = execute(CANDIDATE, data)
        if candidate["status"] != "OK":
            save_failure(record, manifest, data, reference, candidate,
                         candidate["status"])
            return 1

        try:
            actual = output_values(candidate["stdout"])
        except ValueError:
            save_failure(record, manifest, data, reference, candidate,
                         "OUTPUT_FORMAT")
            return 1

        length = max(len(expected), len(actual))
        for index in range(length):
            mismatch = (
                index >= len(expected) or index >= len(actual)
                or expected[index] != actual[index]
            )
            if mismatch:
                operation = positions[index] if index < len(positions) else None
                reason = "OUTPUT_COUNT" if len(expected) != len(actual) else "VALUE_MISMATCH"
                save_failure(record, manifest, data, reference, candidate,
                             reason, index + 1, operation)
                return 1

    print("All 100 stored cases passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

Lệnh minh họa:

```text
python check.py
```

Thông báo trong mã chỉ được tạo khi người học thật sự chạy công cụ. Tài liệu này không ghi nhận 100 ca đã đạt hoặc lỗi nào đã được tìm.

### Những giả định của công cụ

Bản kê do bộ sinh cục bộ tạo được dùng làm danh sách tệp. Công cụ không được thiết kế để nhận một bản kê tùy ý từ nguồn không được kiểm soát. `query_positions` chỉ ánh xạ đầu ra; bản chậm còn kiểm tra hợp đồng dữ liệu trước khi cho đáp án.

Nếu thay `CANDIDATE` bằng bản C++ thực thi, sửa phần nhận diện bản tương ứng trong `save_failure`: lưu dấu băm nguồn đã biên dịch, tệp thực thi nếu cần, phiên bản compiler và lệnh biên dịch. Trường `candidate.py` không nhận diện một bản C++.

Dấu băm giúp nhận diện nhưng không chứa mã. Để tái hiện lâu dài, giữ bản nguồn thật hoặc một phiên bản có thể khôi phục. Không sửa mã rồi chỉ còn một dấu băm của bản cũ.

## 10. Phân loại thất bại đúng phạm vi

| Quan sát | Điều được kết luận | Việc tiếp theo |
| --- | --- | --- |
| Dữ liệu khác dấu băm | Byte không còn khớp bộ đã ghi | Xác nhận dùng bản nào |
| Tham chiếu lỗi chạy | Chưa có đáp án tin cậy từ bản đó | Kiểm tra tham chiếu trước |
| Không khởi động được lời giải | Lệnh hoặc môi trường có vấn đề | Xem đường dẫn và biên dịch |
| Mã thoát lỗi | Bản cần kiểm tra chưa hoàn tất bình thường | Đọc chẩn đoán, tái hiện |
| Sai số lượng token | In thiếu, thừa hoặc hiểu sai thao tác | Đối chiếu số truy vấn tổng |
| Lệch giá trị | Hai bản tính khác trên cùng ca | Xác nhận đáp án rồi tìm trạng thái lệch đầu tiên |
| Timeout cục bộ | Không hoàn tất trong ngưỡng công cụ | Phân biệt chờ dữ liệu, vòng vô hạn và tính chậm |

Timeout hai giây là giới hạn cục bộ, chưa phải phản hồi TLE chính thức. Nó không đo riêng thời gian CPU. `capture_output` giữ đầu ra trong bộ nhớ; nếu mã lỗi in rất nhiều, cần cách thu có giới hạn hoặc ghi tới tệp với giám sát phù hợp. Ví dụ dành cho ca nhỏ, không phải môi trường giới hạn tài nguyên tổng quát.

Nếu bước lưu thất bại, không được coi bằng chứng đã đủ. Xác nhận những tệp đã ghi trước khi thay đổi nguồn hoặc đóng công cụ. Nếu nguồn tham chiếu thất bại, công cụ dừng vì chưa thể đối chiếu; hãy lưu ca và chẩn đoán ấy khi điều tra, thay vì ghi đó là phản ví dụ của bản nhanh.

## 11. Chạy lại ca trước khi tái tạo cả bộ

Khi đã có `failure/case.in`:

1. Giữ bản mã gây lỗi hoặc một bản có thể khôi phục.
2. Chạy tham chiếu và bản cần kiểm tra trên chính tệp ấy.
3. So kết quả, xác nhận sai khác còn tái hiện.
4. Ghi vị trí đáp án và thao tác đầu tiên bị lệch.
5. Chỉ sau đó mới rút gọn hoặc sửa.

Cú pháp chuyển hướng tùy shell. Có thể dùng lại API tiến trình để truyền tệp như byte và kết thúc đầu vào đúng cách. Không sửa dữ liệu trong lúc đang xác nhận lỗi cũ.

Tái tạo từ seed giúp kiểm tra quá trình sinh hoặc khôi phục cả bộ. Với nguồn chung:

```text
Khởi tạo RNG bằng 17.
Sinh ca 1, 2, ..., tới ca cần tìm bằng đúng mã cũ.
So byte hoặc dấu băm với dữ liệu đã lưu.
```

Nếu không khớp, chưa phải cùng ca. Kiểm tra phiên bản sinh và thứ tự gọi trước khi suy lỗi đã hết.

Một thiết kế khác có thể dùng seed riêng cho mỗi ca, suy ra từ seed gốc và số thứ tự bằng quy tắc xác định, rồi lưu seed riêng trong bản kê. Nó thuận tiện cho chạy lại riêng nhưng là một thiết kế khác. Không đổi giữa hai cách mà coi lịch sử dữ liệu giữ nguyên.

## 12. Dùng truy vấn sai đầu tiên để tìm trạng thái gây lỗi

Với thao tác động, đáp án phụ thuộc tiền tố thao tác trước đó. Khi biết truy vấn tổng đầu tiên lệch, xem cả những phép gán dẫn tới nó, không chỉ dòng hỏi.

Nếu trình tự là:

```text
Gán vị trí k thành 4.
Gán lại k thành 4.
Hỏi [k, k].
```

thì giá trị tham chiếu vẫn là `4`. Nếu bản nhanh tạo giá trị khác, xem `delta` và việc giữ giá trị hiện tại. Chỉ sửa công thức tổng đoạn có thể không đúng nguyên nhân.

Một bảng nhỏ giúp quan sát:

```text
Thao tác | a[k] trước | Giá trị mới | Delta dự kiến | Tổng sau cập nhật
```

Với Fenwick, có thể đối chiếu từng giá trị hoặc tổng tiền tố trên miền nhỏ, nhưng không đưa chính mã cây vào tham chiếu. Tìm bước đầu tiên trạng thái sai thường rõ hơn chỉ xem kết quả cuối.

Nếu cùng mã và dữ liệu lại không tái hiện ổn định, kiểm tra biến chưa khởi tạo, UB trong C++, ngẫu nhiên của lời giải và cấu hình. Thêm log làm lỗi biến mất không chứng minh nguyên nhân đã được sửa.
## 13. Rút gọn ca nhưng giữ bằng chứng gốc

Sau khi lỗi tái hiện, tạo một bản sao để rút gọn và giữ nguyên ca gốc. Mục tiêu là ít dữ liệu hơn nhưng vẫn hợp lệ và vẫn gây cùng sai khác.

Các bước có thể thử:

- Bỏ phần thao tác sau truy vấn sai đầu tiên.
- Bỏ một số thao tác trước đó, mỗi lần kiểm tra lỗi còn không.
- Giảm số phần tử nếu chuyển được mọi chỉ số tương ứng.
- Giảm độ lớn giá trị nhưng không làm mất cơ chế gây lỗi.
- Giữ cặp gán lặp nếu đó là điều kiện cần cho lỗi.

Mỗi lần đổi số thao tác, cập nhật `q`. Xóa phần tử có thể buộc chuyển mọi chỉ số cập nhật và truy vấn liên quan. Không xóa tùy ý một dòng rồi mặc định tệp vẫn đúng giao diện.

Bản tham chiếu ở bài cho phép tới 60 thao tác, nên có thể nhận ca đã cắt bớt. Tuy nhiên, ca rút gọn không còn là một trong 100 tệp có `q = 60` của bộ gốc. Giữ nó trong thư mục bằng chứng và ghi quan hệ với ca gốc, thay vì sửa trực tiếp bộ seed17 rồi tiếp tục tin bản kê cũ.

Nếu một ca được rút đến `q = 0`, hai bản có thể không có đáp án để so. Nó không còn tái hiện một sai khác giá trị nếu chưa có điều kiện thất bại khác. Hãy duy trì truy vấn làm lộ lỗi khi mục tiêu là WA.

Nếu lỗi cần tổng vượt 32 bit, giảm giá trị xuống quá nhỏ sẽ xóa lỗi. Nếu lỗi liên quan thời gian, giảm kích thước có thể làm chương trình hoàn tất. Rút gọn nhằm làm rõ nguyên nhân, không bắt buộc giảm mọi con số về `0` hoặc `1`.

## 14. Sửa theo nguyên nhân rồi kiểm tra cùng bộ dữ liệu

Khi đã xác nhận lỗi phép gán, sửa để dùng đúng độ chênh và cập nhật mảng giá trị hiện tại. Không chỉ thêm một nhánh đặc biệt để bỏ qua đúng dòng trong ca đang xem.

Sau đó:

1. Chạy lại ca gốc đã lưu.
2. Chạy ca rút gọn.
3. Kiểm tra các biên liên quan: gán cùng giá trị, hai đầu, truy vấn một phần tử.
4. Chạy lại 100 tệp đã lưu để so cùng bộ trước và sau sửa.
5. Nếu có lỗi mới, dùng thư mục bằng chứng mới, không ghi đè lỗi cũ.

Nếu vừa sửa mã vừa sinh bộ mới rồi chỉ thấy bộ mới đạt, chưa xác nhận lỗi cũ đã hết. Dữ liệu chung giúp phát hiện bản sửa làm hỏng ca nào từng đạt.

Một ghi chú ngắn:

```text
Bản lỗi và cấu hình:
Ca gốc, seed và vị trí sai đầu tiên:
Nguyên nhân đã xác nhận:
Thay đổi:
Kết quả chạy lại cùng ca:
Kết quả đối chiếu cùng bộ:
```

Nếu chưa chạy một bước, ghi chưa chạy. Việc đã viết mã hoặc tính tay đầu ra không phải kết quả thực nghiệm. Dấu băm giúp gắn kết quả với bản nguồn, nhưng bản nguồn thật vẫn cần được giữ.

## 15. Kiểm tra dữ liệu cũ qua nhiều lần giải

Công cụ minh họa mở tiến trình mới cho từng tệp. Cách này cách ly các ca và kiểm tra được giao diện chương trình đầy đủ. Nó không loại lỗi khi một hàm hoặc cấu trúc được dùng lại nhiều lần trong cùng tiến trình.

Theo tình huống thực hành, cần thêm phép kiểm tra chạy nhiều ca liên tiếp để phát hiện trạng thái cũ. Có thể dùng bộ điều phối gọi hàm giải hoặc dựng lại cấu trúc theo đúng giao diện thiết kế, rồi so với bản trực tiếp.

Cân nhắc các thứ tự:

```text
Ca lớn rồi ca nhỏ.
Ca có nhiều cập nhật rồi ca chỉ hỏi tổng.
Hai ca giống nhau liên tiếp.
Ca có tổng lớn rồi ca giá trị nhỏ.
```

Nếu đề chỉ nhận một ca, không thêm vòng `t` vào bản nộp tùy ý. Đây là giao diện kiểm thử riêng để quan sát vòng đời trạng thái, cần được ghi rõ.

Khi tái sử dụng Fenwick, kiểm tra mảng cây, mảng giá trị hiện tại, kích thước và mọi bộ đệm đã được khởi tạo đúng cho ca mới. Một dãy logic đã rỗng nhưng còn dung lượng là vấn đề bộ nhớ khác với việc các giá trị cũ vẫn được dùng trong phép tính.

## 16. Đối chiếu nhỏ và đo lớn là hai lượt khảo sát khác nhau

Bộ `n ≤ 30`, `q = 60` nhằm tìm lỗi. Nó không đánh giá trực tiếp giới hạn thời gian, bộ nhớ toàn bài. Khi chuyển sang dữ liệu lớn theo giới hạn chuẩn đã đọc, ghi:

```text
Phiên bản compiler hoặc interpreter.
Lệnh biên dịch và lệnh chạy.
Tệp dữ liệu chung cho hai ngôn ngữ.
Thời gian đọc, nêu rõ phần tách token và chuyển số nào được tính.
Thời gian xử lý theo ranh giới đã định.
Bộ nhớ tối đa, đại lượng và đơn vị công cụ thực sự đo.
```

Nếu chương trình vừa đọc vừa xử lý, không tự tạo ranh giới thời gian giả. Một bản khảo sát đọc hết rồi xử lý có thể giúp tách giai đoạn nhưng dùng bộ nhớ khác bản trực tuyến. Ghi sự khác biệt ấy và đo cả toàn chương trình khi đối chiếu giới hạn nộp.

Không cộng thời gian khởi động 100 ca nhỏ rồi gọi đó là thời gian một lần nộp lớn. Không lấy bộ nhớ công cụ cha đang giữ dữ liệu và đầu ra làm bộ nhớ của riêng lời giải con. Chọn đúng tiến trình và phạm vi cần đo.

Nhánh truy vấn tĩnh liên quan [CSES 1646](https://cses.fi/problemset/task/1646) có thể đối chiếu tổng tiền tố với cộng trực tiếp. Nhánh động bổ sung phép gán, nên không mang nguyên thời gian hoặc thiết kế lưu trữ của bài tĩnh sang mà bỏ phần cập nhật.

Mỗi lượt cần lưu mã đề, ca biên, phản hồi chấm thực tế nếu đã có, nguyên nhân lần sai đầu và quyết định thử lại. Nếu chưa nộp, ghi chưa nộp. Bài học không khẳng định những phép đo hay lần chấm này đã được thực hiện.

## 17. Giới hạn của kết quả khớp nhau

Nếu 100 ca đạt, kết luận đúng phạm vi là: hai bản khớp trên những tệp ấy theo bộ kiểm tra đã dùng. Chưa thể suy rằng:

- Thuật toán đã được chứng minh cho mọi đầu vào hợp lệ.
- Không có tràn số ở miền lớn hơn hoặc biểu thức khác.
- Bản nhanh đủ tài nguyên cho cận dữ liệu lớn.
- Tham chiếu không thể có cùng hiểu nhầm đề.
- Hệ thống chấm chắc chắn trả AC.

Nếu lệch, có một ca để điều tra. Trước khi gọi nó là phản ví dụ của bản nhanh, xác nhận dữ liệu hợp lệ và đáp án tham chiếu đúng. Lỗi cấu hình, bộ sinh, nguồn chậm, bộ kiểm tra và chương trình nhanh là các nguồn khác nhau.

Tách thành phần làm bằng chứng rõ hơn, không làm mọi thành phần tự nhiên đúng. Vẫn cần ca tính tay, lập luận thuật toán, kiểm tra kiểu số và tài nguyên.

## 18. Những thói quen làm mất khả năng tái hiện

| Thói quen | Hậu quả | Điều chỉnh |
| --- | --- | --- |
| Mỗi lời giải tự sinh dữ liệu | Có thể nhận hai đầu vào khác nhau | Sinh một lần và truyền cùng byte |
| Chỉ lưu seed | Bộ sinh đổi khiến ca cũ biến mất | Giữ tệp, cấu hình và phiên bản |
| Ghi đè đầu vào ở mọi vòng | Mất ca thất bại đầu tiên | Lưu rồi dừng ngay |
| Gọi mọi sai khác là lỗi Fenwick | Có thể sai ở nguồn tham chiếu hoặc giao diện | Phân loại và xác nhận đáp án |
| Chỉ ghi số thứ tự đáp án | Dễ mở nhầm thao tác | Lưu cả thứ tự đầu ra và đầu vào |
| Rút gọn trực tiếp ca gốc | Mất lịch sử và dấu nhận diện | Dùng bản sao, giữ ca gốc |
| Dùng hash thay bản nguồn | Có nhận diện nhưng không có nội dung khôi phục | Lưu mã thật hoặc phiên bản truy xuất được |
| Chỉ chạy bộ mới sau sửa | Chưa kiểm tra lỗi cũ đã hết | Chạy lại ca và bộ đã lưu |
| Ghép ca vào giao diện không hỗ trợ | Dữ liệu không còn đúng định dạng | Điều phối độc lập hoặc tạo giao diện kiểm thử riêng |

## 19. Bài tập tự kiểm tra

### Đề bài

**Bài 1 — Độc lập.** Bộ sinh dùng chính hàm Fenwick để viết đáp án, chương trình nhanh cũng dùng hàm ấy. Vì sao tách hai tệp chưa đủ tạo một nguồn đúng độc lập? Bản chậm nên thực hiện phép gán và truy vấn thế nào?

**Bài 2 — Seed chung.** Ca 48 bị lỗi khi bộ sinh dùng một `Random(17)` cho 100 ca. Đặt lại `Random(17)` rồi gọi `make_case` một lần có tạo ca 48 không? Nêu hai cách chạy lại đáng tin hơn.

**Bài 3 — Ca nền.** Sau lần thứ hai `1 2 4`, giá trị vị trí 2 và lượng cần cộng vào Fenwick là bao nhiêu? Bản trực tiếp giúp kiểm tra điều gì mà không sao chép logic độ chênh?

**Bài 4 — Vị trí lỗi.** Đáp án thứ hai thuộc thao tác thứ ba vì trước đó có cập nhật không in kết quả. Cần lưu những số thứ tự nào để tìm đúng tiền tố thao tác gây lỗi?

**Bài 5 — Dấu băm.** Tệp đã bị sửa nhưng vẫn tên `case-048.in`. Dấu băm giúp nhận ra điều gì? Nó có tự chứng minh dữ liệu mới hợp lệ hoặc đáp án đúng không?

**Bài 6 — Rút gọn.** Ca rút gọn còn 5 thao tác. Cần cập nhật trường nào trong đầu vào? Có nên ghi nó đè lên ca gốc trong bộ 60 thao tác rồi giữ bản kê cũ không?

**Bài 7 — Định dạng.** Có 100 tệp, mỗi tệp một ca `n q`. Có nên thêm `100` ở đầu rồi nối chúng cho chương trình chỉ đọc một ca không? Cách điều phối phù hợp là gì?

**Bài 8 — Trạng thái.** Mọi ca chạy trong tiến trình mới đều đạt. Có đủ để loại lỗi cấu trúc chưa được đặt lại qua hai lần gọi trong cùng tiến trình không? Cần thử thêm gì?

**Bài 9 — Trung thực.** Bạn đã sinh dữ liệu và viết mã nhưng chưa chạy đối chiếu hoặc nộp. Những trường kết quả, thời gian, bộ nhớ và phản hồi chấm nên ghi thế nào?

### Gợi ý tự đối chiếu

1. Cùng logic có thể cùng sai. Bản chậm nên thay phần tử trực tiếp và cộng từng giá trị trong đoạn, rồi được kiểm tra bằng ca tính tay.
2. Không; nguồn chung đã tiêu thụ trạng thái qua 47 ca trước. Dùng tệp ca 48 đã lưu hoặc chạy lại đúng bộ sinh từ đầu rồi đối chiếu byte, dấu băm.
3. Giá trị vẫn `4`, lượng cộng `0`. Bản chậm thực hiện phép gán trực tiếp nên có thể làm lộ việc bản nhanh cộng nhầm giá trị mới.
4. Lưu thứ tự đáp án trong đầu ra và thứ tự thao tác trong đầu vào, cùng ca và bản mã. Hai số không đồng nghĩa khi có cập nhật không in kết quả.
5. Nó cho biết byte không còn khớp bộ được ghi nhận. Nó không kiểm tra ràng buộc hoặc tính đúng của nguồn đáp án.
6. Đổi `q` cho đúng số thao tác thực còn lại, giữ mọi chỉ số hợp lệ. Lưu ca rút gọn riêng, giữ ca gốc và bản kê nguyên vẹn.
7. Không. Chạy từng tệp bằng tiến trình riêng hoặc bộ điều phối cục bộ có giao diện rõ, không đổi giao diện nộp tùy ý.
8. Chưa đủ. Gọi hàm hoặc tái sử dụng cấu trúc liên tiếp qua nhiều ca trong một tiến trình, đối chiếu và kiểm tra khởi tạo lại.
9. Ghi đã sinh hoặc đã viết; đối chiếu chưa chạy, tài nguyên chưa đo, hệ thống chưa chấm. AC là phản hồi thực tế của một lần chấm, không phải tên cho dự đoán.

Tách bộ sinh, tham chiếu và chương trình cần kiểm tra giúp biết mỗi kết quả xuất phát từ đâu. Lưu đầu vào nguyên vẹn cùng seed, cấu hình và bản mã; dừng ở thất bại đầu tiên; chạy lại chính ca ấy trước khi rút gọn hoặc sửa. Khả năng tái hiện rõ ràng biến một sai khác ngẫu nhiên thành bằng chứng có thể phân tích và kiểm tra lại.