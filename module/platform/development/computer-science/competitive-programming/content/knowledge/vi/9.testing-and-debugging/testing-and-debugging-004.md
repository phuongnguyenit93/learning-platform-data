# Thực hiện stress test và dừng ở phản ví dụ đầu tiên

Stress test trong luyện lập trình thi đấu thường là một vòng kiểm thử tự động: sinh nhiều đầu vào hợp lệ, chạy lời giải cần kiểm tra, đối chiếu với một nguồn kết quả tin cậy và dừng ngay khi phát hiện sai khác. Mục đích là tìm một ca cụ thể làm lộ lỗi, thay vì chỉ tăng số lượt chạy hoặc chờ hệ thống chấm báo sai trên dữ liệu ẩn.

Một vòng stress test có giá trị phải giữ được đầu vào gây lỗi và biết chính xác điều kiện nào thất bại. Nếu chỉ in “wrong” rồi tiếp tục sinh dữ liệu, bạn có thể làm mất bằng chứng cần để tái hiện và sửa chương trình. Nếu chỉ so hai chuỗi bất kỳ mà không xét loại đáp án, bạn cũng có thể báo lỗi giả hoặc bỏ qua lỗi thật.

Bài học này hướng dẫn thiết kế vòng đối chiếu, giới hạn phạm vi, xử lý lỗi thực thi và lưu phản ví dụ đầu tiên. Ví dụ xuyên suốt dùng bài tổng lớn nhất của đoạn con không rỗng, với một lời giải chậm trên dữ liệu nhỏ và một chương trình cần kiểm tra chạy trong tiến trình riêng.

## 1. Xác định stress test đang kiểm tra điều gì

Trong ngữ cảnh bài này, ta dùng stress test để tìm sai khác về kết quả trên nhiều ca nhỏ. Đây là một dạng kiểm thử đối chiếu tự động, không đồng nhất với việc đẩy kích thước dữ liệu lên mức lớn nhất để đo thời gian hoặc bộ nhớ.

| Mục tiêu | Dữ liệu phù hợp | Điều quan sát |
| --- | --- | --- |
| Tìm lỗi logic | Nhiều ca nhỏ, có cấu trúc đa dạng | Kết quả lệch, phương án không hợp lệ |
| Kiểm tra giao diện chương trình | Ca đúng định dạng, bố trí khoảng trắng hợp lệ | Đọc đủ, in đúng số lượng, mã thoát |
| Tìm lỗi thực thi | Ca đi qua nhánh hoặc trạng thái đáng nghi | Ngoại lệ, lỗi chạy, thông báo công cụ |
| Kiểm tra hiệu năng | Dữ liệu lớn gây nhiều công việc | Thời gian, bộ nhớ, lượng đầu ra |

Một vòng sinh dãy dài từ `1` đến `12` không đánh giá khả năng chạy trên `200000` phần tử. Nó có thể tìm lỗi khởi tạo hoặc công thức rất tốt, nhưng không làm lộ tổng lớn, độ sâu lớn hoặc chi phí bậc hai ở cận dữ liệu thật.

Ngược lại, một tệp rất lớn không có đáp án tham chiếu chỉ chứng minh một số hành vi thực thi đã được quan sát. Nếu muốn khẳng định kết quả đúng, cần một tiêu chí kiểm tra đủ mạnh.

## 2. Bốn thành phần của vòng đối chiếu

Một thiết kế cơ bản gồm:

```text
Bộ sinh → đầu vào hợp lệ
             ├─ Nguồn tham chiếu → đáp án hoặc điều kiện đúng
             └─ Lời giải cần kiểm tra → đầu ra thực tế
                                      ↓
                                Bộ kiểm tra
                         đạt → chuyển sang ca tiếp
                       không đạt → lưu và dừng
```

### 2.1. Bộ sinh

Bộ sinh phải tôn trọng miền dữ liệu: kích thước, dấu, chỉ số, tính liên thông hoặc những quan hệ khác mà đề bảo đảm. Nếu đề yêu cầu cây, bộ sinh không được tạo đồ thị có chu trình rồi dùng thất bại đó để kết luận lời giải cây sai.

### 2.2. Nguồn tham chiếu

Nguồn tham chiếu có thể là tính tay cho một số ca, vét cạn, một thuật toán chậm nhưng dễ chứng minh hoặc bộ kiểm tra tính hợp lệ. Nó cần đúng trên toàn bộ miền nhỏ mà bộ sinh đang dùng.

### 2.3. Lời giải cần kiểm tra

Đây có thể là một hàm gọi trực tiếp hoặc chương trình hoàn chỉnh. Chạy chương trình riêng kiểm tra được thêm việc đọc dữ liệu, định dạng đầu ra, mã thoát và giới hạn chờ cục bộ.

### 2.4. Bộ kiểm tra

Bộ kiểm tra phải phản ánh yêu cầu của bài. Với một số nguyên duy nhất, có thể đọc một token nguyên rồi so giá trị. Với số thực, dùng điều kiện sai số. Với đường đi hoặc cấu hình có nhiều đáp án hợp lệ, kiểm tra tính chất của phương án thay vì chỉ so với một chuỗi mẫu.

Một vòng sinh đúng và chạy đủ nhiều vẫn không có giá trị nếu bộ kiểm tra luôn trả “đạt” hoặc nguồn tham chiếu giải sai yêu cầu.

## 3. Chọn miền nhỏ để lời giải chậm còn đáng tin cậy và đủ nhanh

Stress test thường dựa vào sự khác nhau giữa:

- Một cách chậm, ngắn, dễ kiểm tra và chỉ dùng trên dữ liệu nhỏ.
- Một cách nhanh, phức tạp hơn hoặc mới được cài, dùng cho bài thật.

Ví dụ, thử mọi đoạn bằng hai vòng lặp là `O(n²)` nếu cập nhật tổng tăng dần. Với `n ≤ 12`, chi phí nhỏ. Nó không cần một mẹo cửa sổ hoặc trạng thái tối ưu giống lời giải nhanh, nên giảm nguy cơ cả hai cùng sai ở một công thức.

“Độc lập” không đòi hỏi hai chương trình không dùng chung bất kỳ thao tác cơ bản nào. Điều quan trọng là tránh sao chép cùng phần lập luận khó hoặc cùng lỗi sang cả hai phía.

Trước khi sinh hàng nghìn ca, kiểm tra nguồn tham chiếu bằng một số ca tính tay. Khi hai bản lệch, vẫn phải quay lại đặc tả; không mặc định tên “reference” đã chứng minh chương trình đó đúng.

## 4. Ví dụ xuyên suốt: tổng lớn nhất của đoạn không rỗng

### 4.1. Đặc tả

Cho dãy số nguyên `a` có ít nhất một phần tử. Tìm tổng lớn nhất của một đoạn con liên tiếp **không rỗng**.

Định dạng một đầu vào:

```text
n
a[0] a[1] ... a[n − 1]
```

Đầu ra là đúng một số nguyên: tổng tối ưu. Trong vòng stress test minh họa, ta chỉ sinh:

```text
1 ≤ n ≤ 12
−10 ≤ a[i] ≤ 10
```

Đây là miền nhỏ phục vụ đối chiếu, không phải khẳng định giới hạn đầy đủ của một đề chính thức nào.

### 4.2. Một lỗi cần tìm

Một lời giải có thể khởi tạo đáp án bằng `0`, vô tình cho phép đoạn rỗng. Với:

```text
1
-5
```

đáp án đúng là `-5`. Nếu chương trình in `0`, ta có một đầu vào hợp lệ bác bỏ tính đúng của chương trình trong phạm vi đã nêu.

Bộ sinh toàn số dương sẽ không làm lộ lỗi đó. Dù chạy một triệu ca dương, bạn vẫn chưa kiểm tra lớp dữ liệu mà giả định khởi tạo dễ sai nhất.

### 4.3. Lời giải chậm bằng cách liệt kê đoạn

```python
def reference(a):
    assert len(a) >= 1
    best = None

    for left in range(len(a)):
        total = 0
        for right in range(left, len(a)):
            total += a[right]
            if best is None or total > best:
                best = total

    return best
```

Mỗi đoạn được xác định bởi một cặp `left ≤ right`, được xét đúng một lần. Tổng được cộng thêm theo đầu phải, nên thời gian `O(n²)`, bộ nhớ phụ `O(1)` trong mô hình số nguyên nhỏ của phép thử.

`best = None` thể hiện chưa có ứng viên. Mọi giá trị dùng để cập nhật đều là tổng một đoạn không rỗng, nên không thêm `0` như một phương án giả.

Kiểm tra nguồn tham chiếu trước bằng:

```text
[-5]           → -5
[-4, -2, -8]   → -2
[1, 2, 3]      → 6
[2, -5, 4, 3]  → 7
[0, 0]         → 0
```

## 5. Kết hợp ca cố định với dữ liệu giả ngẫu nhiên

Ca cố định giúp bảo đảm những biên quan trọng luôn được kiểm tra. Dữ liệu giả ngẫu nhiên giúp khám phá nhiều tổ hợp mà bạn không viết tay hết.

Với bài minh họa, có thể dùng các kiểu sinh:

| Kiểu | Cách tạo | Nguy cơ nhắm tới |
| --- | --- | --- |
| Toàn âm | Mỗi giá trị trong `[-10, -1]` | Khởi tạo đáp án, đoạn rỗng |
| Toàn bằng nhau | Chọn một giá trị rồi lặp | Trùng giá trị, nhiều đáp án |
| Toàn không âm | Giá trị trong `[0, 10]` | Cộng đủ toàn dãy |
| Xen kẽ dấu | Luân phiên giá trị dương, âm | Chuyển trạng thái giữa giữ và bỏ đoạn |
| Tự do | Mỗi giá trị trong `[-10, 10]` | Kết hợp nhiều tình huống |

Không có một phân phối sinh duy nhất tốt cho mọi bài. Một mẫu đều ngẫu nhiên có thể hiếm khi tạo một dãy toàn `0`, đồ thị hình sao hoặc chuỗi giống nhau rất dài. Hãy chủ động tạo các họ dữ liệu gắn với giả thuyết lỗi.

Nếu đề có điều kiện giữa nhiều trường, sinh chúng theo một cách bảo đảm điều kiện. Ví dụ, để tạo truy vấn đoạn, có thể chọn đầu trái hợp lệ rồi chọn đầu phải không nhỏ hơn nó. Không sinh hai đầu tùy ý rồi quên sửa trường hợp đảo.

## 6. Seed giúp tái hiện bộ sinh, tệp đầu vào giữ bằng chứng trực tiếp

Dùng một đối tượng sinh giả ngẫu nhiên riêng:

```python
rng = random.Random(1729)
```

giúp tránh phụ thuộc vào những lời gọi ngẫu nhiên không liên quan trong phần khác của công cụ. Seed `1729` ở đây chỉ là giá trị minh họa của bài.

Muốn tái tạo bằng seed, còn cần giữ:

```text
Thuật toán và mã bộ sinh.
Các miền giá trị, số vòng và cách chọn loại ca.
Phiên bản hoặc môi trường có liên quan.
Thứ tự các lời gọi bộ sinh.
```

Nếu thêm một lời gọi ngẫu nhiên ở đầu vòng, chuỗi dữ liệu phía sau có thể thay đổi. Hai bộ sinh khác thuật toán có cùng số seed không tự tạo cùng đầu vào.

Vì vậy, khi phát hiện thất bại, luôn lưu **chính đầu vào đã chạy**. Seed và chỉ số vòng là thông tin bổ sung, không thay cho tệp tái hiện.

Nếu kiểm tra hai ngôn ngữ, tạo ca một lần rồi đưa cùng byte đầu vào cho cả hai bản. Không yêu cầu mỗi lời giải tự sinh dữ liệu rồi cho rằng chúng giống nhau vì cùng seed.

## 7. Vì sao phải dừng ở thất bại đầu tiên?

Dừng ngay có những lợi ích thực tế:

- Không để ca gây lỗi bị ghi đè bởi ca tiếp theo.
- Giữ lại đầu ra, mã thoát và chẩn đoán gắn với đúng đầu vào.
- Tránh tạo hàng nghìn thông báo của cùng một nguyên nhân.
- Chuyển công việc từ sinh thêm dữ liệu sang hiểu và sửa một lỗi cụ thể.

“Đầu tiên” là đầu tiên theo thứ tự kiểm tra của lần chạy, không đồng nghĩa phản ví dụ nhỏ nhất hoặc nguyên nhân duy nhất. Nếu bạn đặt ca một phần tử trước, lỗi khởi tạo có thể được tìm rất sớm; nếu sinh hoàn toàn tự do, ca đầu bị lệch có thể dài hơn cần thiết.

Một lỗi tìm được đủ để bác bỏ tuyên bố chương trình đúng trên mọi đầu vào hợp lệ. Nhưng sửa xong lỗi đó chưa chứng minh chương trình không còn lỗi khác. Sau khi xác nhận bản sửa, chạy lại ca đã lưu rồi tiếp tục vòng đối chiếu có giới hạn.

Nếu mục tiêu đặc biệt là thu nhiều họ lỗi, có thể thiết kế một quy trình khác. Trong buổi luyện tìm và sửa lỗi, dừng ở ca đầu giúp giữ phản hồi rõ và tránh quá tải thông tin.

## 8. Chạy riêng chương trình để kiểm tra cả đầu vào và đầu ra

Gọi trực tiếp một hàm có chi phí điều phối thấp, phù hợp khi cần rất nhiều ca. Nhưng nếu hàm lặp không dừng, một vòng kiểm thử trong cùng tiến trình có thể bị mắc kẹt; nếu chỉ gọi hàm, bạn cũng chưa kiểm tra bộ đọc và định dạng nộp.

Chạy chương trình trong tiến trình riêng cho phép:

```text
Truyền đầu vào hoàn chỉnh.
Thu stdout và stderr riêng.
Kiểm tra mã thoát.
Đặt thời gian chờ cục bộ.
Khởi động lại trạng thái chương trình cho mỗi ca.
```

Chi phí khởi động khiến hàng nghìn ca rất nhỏ có thể tốn đáng kể thời gian, đặc biệt khi mỗi ca mở một môi trường chạy mới. Đó là chi phí của công cụ, không phải thời gian thuật toán của từng ca.

Ngoài ra, khởi động tiến trình mới cho từng ca không phát hiện lỗi trạng thái cũ qua nhiều test trong cùng tiến trình. Nếu bài thật có `t` bộ, cần thêm những đầu vào nhiều bộ đúng định dạng. Nếu chỉ có một bộ mỗi lần chạy, không tự thêm `t` vào dữ liệu nộp; muốn thử hàm nhiều lần phải dùng một bộ điều phối cục bộ riêng.

## 9. Một công cụ hoàn chỉnh: lưu thất bại rồi kết thúc

Ví dụ sau giả định lời giải cần kiểm tra là `solution.py`, nằm cùng thư mục với script. Mã dùng thư viện chuẩn Python, đọc mỗi ca trong một tiến trình mới và kiểm tra đúng một số nguyên đầu ra.

Công cụ tạo thư mục `stress_failure` để lưu ca thất bại. Chạy nó từ một thư mục luyện riêng. Nếu thư mục thất bại đã tồn tại, công cụ không bắt đầu một lượt mới để tránh ghi đè bằng chứng cũ; hãy chủ động lưu trữ hoặc đổi tên thư mục đó trước khi chạy lại.

```python
from pathlib import Path
import json
import random
import re
import subprocess
import sys

SEED = 1729
RANDOM_CASES = 1000
TIMEOUT_SECONDS = 2

BASE = Path(__file__).resolve().parent
COMMAND = [sys.executable, str(BASE / "solution.py")]
FAILURE_DIR = BASE / "stress_failure"


def reference(a):
    best = None
    for left in range(len(a)):
        total = 0
        for right in range(left, len(a)):
            total += a[right]
            if best is None or total > best:
                best = total
    return best


def generate_case(rng):
    n = rng.randint(1, 12)
    mode = rng.randrange(5)

    if mode == 0:
        return [rng.randint(-10, -1) for _ in range(n)]
    if mode == 1:
        value = rng.randint(-10, 10)
        return [value] * n
    if mode == 2:
        return [rng.randint(0, 10) for _ in range(n)]
    if mode == 3:
        return [
            rng.randint(1, 10) * (1 if i % 2 == 0 else -1)
            for i in range(n)
        ]
    return [rng.randint(-10, 10) for _ in range(n)]


def encode_case(a):
    text = str(len(a)) + "\n"
    text += " ".join(map(str, a)) + "\n"
    return text.encode("ascii")


def parse_one_integer(raw):
    tokens = raw.split()
    if len(tokens) != 1:
        raise ValueError("expected exactly one output token")
    if re.fullmatch(rb"[+-]?[0-9]+", tokens[0]) is None:
        raise ValueError("expected a decimal integer")
    return int(tokens[0])


def save_failure(index, source, reason, data, expected,
                 stdout=b"", stderr=b"", returncode=None):
    FAILURE_DIR.mkdir(exist_ok=False)
    (FAILURE_DIR / "case.in").write_bytes(data)
    (FAILURE_DIR / "expected.out").write_text(
        str(expected) + "\n", encoding="utf-8"
    )
    (FAILURE_DIR / "actual.out").write_bytes(stdout)
    (FAILURE_DIR / "stderr.txt").write_bytes(stderr)

    metadata = {
        "case_index": index,
        "source": source,
        "reason": reason,
        "seed": SEED,
        "command": COMMAND,
        "python_version": sys.version,
        "timeout_seconds": TIMEOUT_SECONDS,
        "returncode": returncode,
    }
    (FAILURE_DIR / "metadata.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print("Stopped:", reason)
    print("Saved:", FAILURE_DIR)


def check_case(index, source, a):
    if not (1 <= len(a) <= 12 and all(-10 <= x <= 10 for x in a)):
        raise ValueError("generator produced an invalid case")

    data = encode_case(a)
    expected = reference(a)

    try:
        result = subprocess.run(
            COMMAND,
            input=data,
            capture_output=True,
            cwd=BASE,
            timeout=TIMEOUT_SECONDS,
            check=False,
        )
    except subprocess.TimeoutExpired as error:
        save_failure(
            index, source, "LOCAL_TIMEOUT", data, expected,
            error.stdout or b"", error.stderr or b"",
        )
        return False

    if result.returncode != 0:
        save_failure(
            index, source, "NONZERO_EXIT", data, expected,
            result.stdout, result.stderr, result.returncode,
        )
        return False

    try:
        actual = parse_one_integer(result.stdout)
    except ValueError as error:
        save_failure(
            index, source, "OUTPUT_FORMAT: " + str(error), data, expected,
            result.stdout, result.stderr, result.returncode,
        )
        return False

    if actual != expected:
        save_failure(
            index, source, "VALUE_MISMATCH", data, expected,
            result.stdout, result.stderr, result.returncode,
        )
        return False

    return True


def main():
    if FAILURE_DIR.exists():
        raise SystemExit("Preserve or rename the existing stress_failure first")

    fixed_cases = [
        [-5],
        [-4, -2, -8],
        [1, 2, 3],
        [2, -5, 4, 3],
        [0, 0],
    ]

    index = 0
    for a in fixed_cases:
        index += 1
        if not check_case(index, "fixed", a):
            return 1

    rng = random.Random(SEED)
    for random_index in range(1, RANDOM_CASES + 1):
        index += 1
        a = generate_case(rng)
        if not check_case(index, f"random:{random_index}", a):
            return 1

    print("All tested cases passed:", index)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

### Cách đọc hành vi của công cụ

Các ca cố định được kiểm tra trước, rồi mới đến tối đa `1000` ca giả ngẫu nhiên. Mỗi trường hợp thất bại đã xử lý đều gọi `save_failure`, sau đó trả `False`; hàm `main` kết thúc ngay, không sinh ca tiếp theo.

Nếu `solution.py` trả `0` cho `[-5]`, ca đầu sẽ tạo `VALUE_MISMATCH`, đáp án tham chiếu `-5` và lưu đầu ra thực tế. Nếu mã bị lỗi chạy, công cụ giữ mã thoát và `stderr`; nó không cố diễn giải một đầu ra dở dang là đáp án hợp lệ.

Ví dụ không tự chạy lời giải hoặc tạo kết quả thực nghiệm trong tài liệu này. Các con số về số vòng và timeout là cấu hình minh họa. Bạn cần chọn chúng theo chi phí khởi động, mục tiêu kiểm tra và môi trường của buổi luyện.

## 10. Điều gì công cụ trên chưa bảo đảm?

Một công cụ có phạm vi rõ sẽ dễ sử dụng đúng hơn một mẫu mã được xem như lời giải cho mọi bài.

### 10.1. Không phải hệ thống giới hạn tài nguyên đầy đủ

`timeout` giới hạn khoảng chờ theo cơ chế của API, không đo riêng thời gian CPU và không tự áp dụng cùng chính sách như hệ thống chấm. Ngưỡng hai giây còn gồm chi phí khởi động, truyền dữ liệu và thu đầu ra ở mức công cụ.

`capture_output` giữ dữ liệu trong bộ nhớ. Nếu chương trình lỗi in vô hạn, công cụ có thể tích lũy nhiều dữ liệu trước khi hết thời gian. Với những trường hợp đó, cần một cách thu đầu ra có giới hạn hoặc giám sát phù hợp, chẳng hạn ghi tới tệp trong một quy trình kiểm thử riêng có kiểm soát dung lượng.

Ví dụ cũng không quản lý mọi cây tiến trình con hay áp giới hạn bộ nhớ toàn hệ điều hành. Nó phù hợp chương trình luyện đơn giản, không phải môi trường thực thi tổng quát.

### 10.2. Lỗi khởi động công cụ khác lỗi lời giải

Không tìm thấy trình thực thi, sai đường dẫn hoặc không có quyền chạy có thể khiến API báo lỗi trước khi lời giải thực sự bắt đầu. Đó là lỗi cấu hình của phép thử, chưa phải phản ví dụ về thuật toán.

Nếu đổi `COMMAND` để chạy C++, hãy biên dịch thành công trước, ghi phiên bản và cờ, rồi chỉ đúng tệp thực thi. Không chạy một tệp cũ còn lại sau lần biên dịch thất bại.

Nếu bước lưu tệp thất bại vì ổ đĩa đầy hoặc đường dẫn không dùng được, không được báo rằng bằng chứng đã lưu đầy đủ. Công cụ sẽ không có báo cáo thành công; cần xử lý lỗi lưu trước khi mất trạng thái đang có.

### 10.3. Miền số nhỏ không kiểm tra mọi rủi ro số học

Dãy tối đa `12` phần tử, mỗi phần tử từ `-10` đến `10`, không làm tổng vượt kiểu số nguyên 32 bit. Muốn kiểm tra kiểu tổng, cần bổ sung các ca có giá trị lớn theo ràng buộc thật, đồng thời sửa điều kiện xác thực miền test trong công cụ cho phù hợp.

Đừng bỏ kiểm tra tính hợp lệ của bộ sinh để nhận mọi dữ liệu tùy ý. Hãy thay miền một cách có chủ đích và ghi lại cấu hình mới.

## 11. Phân loại thất bại trước khi gọi nó là phản ví dụ

| Kết quả công cụ | Điều đã quan sát | Việc tiếp theo |
| --- | --- | --- |
| `VALUE_MISMATCH` | Hai giá trị khác nhau theo bộ kiểm tra | Xác nhận nguồn tham chiếu, đặc tả và ca hợp lệ |
| `OUTPUT_FORMAT` | Không đọc được đúng một số nguyên theo giao diện | Xem đầu ra thô, log, số lượng kết quả |
| `NONZERO_EXIT` | Tiến trình kết thúc với mã không thành công | Đọc chẩn đoán, tái hiện lỗi chạy |
| `LOCAL_TIMEOUT` | Không hoàn tất trong ngưỡng cục bộ | Xác định chờ dữ liệu, vòng vô hạn hay tính chậm |
| Bộ sinh bị từ chối | Đầu vào vi phạm miền công cụ đang kiểm tra | Sửa bộ sinh trước khi quy lỗi cho lời giải |
| Lỗi gọi chương trình | Phép thử chưa khởi động như dự kiến | Sửa đường dẫn, cấu hình hoặc biên dịch |

Một sai khác giá trị trên ca hợp lệ là ứng viên phản ví dụ. Sau khi xác nhận đáp án đúng, nó bác bỏ tính đúng của bản chương trình đó. Tuy nhiên, nó chưa chỉ ra lỗi nằm ở thuật toán, cài đặt hay đọc dữ liệu.

Một timeout cục bộ là một ca thất bại cần điều tra, nhưng chưa đủ để khẳng định thuật toán sai về đáp án. Nếu lời giải nhỏ bị timeout vì đọc đến EOF từ một nguồn chưa đóng, điều cần sửa khác với một vòng tính không tiến triển.

Tên trạng thái của công cụ cũng không phải phản hồi chính thức từ hệ thống chấm. Chỉ ghi WA, TLE hoặc AC của hệ thống khi đã có lần chấm thực tế tương ứng.

## 12. Xác nhận và thu nhỏ ca đầu tiên

Sau khi dừng, trước hết chạy lại **đúng đầu vào đã lưu** với đúng bản mã. Kiểm tra:

```text
Đầu vào có hợp lệ không?
Đáp án tham chiếu có đúng theo đề không?
Sai khác có tái hiện không?
Có chạy đúng bản vừa kiểm thử không?
```

Nếu kết quả thay đổi dù đầu vào và mã không đổi, xem trạng thái chưa khởi tạo, hành vi không xác định, nguồn ngẫu nhiên trong lời giải hoặc khác biệt cấu hình. Không kết luận lỗi đã tự biến mất.

### Thu nhỏ có mục tiêu

Với dãy, có thể thử bỏ một phần đầu, phần cuối hoặc một đoạn, rồi kiểm tra sai khác còn không. Sau đó thử giảm trị tuyệt đối các giá trị. Luôn giữ ít nhất một phần tử vì bài không cho dãy rỗng.

Không cần tìm phản ví dụ nhỏ nhất tuyệt đối. Một ca đủ ngắn để nhìn ra nguyên nhân đã có giá trị lớn. Nếu lỗi liên quan tràn, giảm giá trị quá nhiều có thể xóa cơ chế gây sai; nếu lỗi liên quan thời gian, giảm kích thước có thể làm nó hoàn tất.

Mỗi bước rút gọn cần kiểm tra lại bằng cùng tiêu chí thất bại. Không chỉ sửa tệp theo trực giác rồi ghi ca mới như thể nó vẫn gây lỗi.

Với bài có nhiều thao tác cập nhật, bỏ một thao tác có thể làm các thao tác sau mất tính hợp lệ hoặc thay đổi trạng thái. Bộ rút gọn phải bảo toàn định dạng và quan hệ cần thiết, không chỉ xóa ngẫu nhiên một dòng.

## 13. Từ phản ví dụ sang bản sửa có lý do

Nếu ca `[-5]` cho kết quả `0`, giả thuyết tự nhiên là biến đáp án đang cho phép một phương án rỗng. Hãy kiểm tra ý nghĩa các biến và cách khởi tạo, không chỉ thêm một nhánh đặc biệt trả `a[0]` khi `n = 1`.

Một bản vá chỉ dành cho ca ngắn có thể vẫn sai trên `[-4, -2, -8]`. Cách sửa theo nguyên nhân là giữ trạng thái tối ưu của đoạn không rỗng và khởi tạo từ một phần tử hợp lệ, theo đúng công thức thuật toán được chọn.

Sau bản sửa:

1. Chạy ca đã lưu để xác nhận nguyên nhân cũ đã được xử lý.
2. Chạy những ca cùng họ, như toàn âm, một phần tử và có `0`.
3. Chạy lại vòng đối chiếu với cấu hình đã ghi.
4. Nếu có phản ví dụ mới, lưu nó riêng và xử lý tiếp.
5. Khi cần giải toàn bộ giới hạn, kiểm tra kiểu số và hiệu năng trên các ca khác phù hợp.

Không xóa bằng chứng cũ ngay khi bản sửa chạy đúng. Giữ nó như một ca kiểm tra hồi quy, để những thay đổi sau không làm lỗi quay lại.

Nếu chưa hiểu vì sao sửa có tác dụng, phản hồi “đạt 1000 ca” vẫn chưa thay cho lập luận. Hãy viết một câu về quan hệ trước đây bị vi phạm và cách bản mới giữ được quan hệ đó.

## 14. Bộ kiểm tra phải thay đổi theo loại bài

### 14.1. Đầu ra có nhiều số nguyên

So đúng số lượng và thứ tự kết quả. Khi lệch, ghi chỉ số truy vấn hoặc token sai đầu tiên, cùng đầu ra đầy đủ trong giới hạn phù hợp. Đừng chỉ so tổng của mọi đáp án vì những sai khác có thể bù nhau.

### 14.2. Số thực

Dùng công thức sai số được đề quy định, kiểm tra trạng thái hữu hạn và miền giá trị. Hai giá trị in khác chuỗi chưa chắc là sai; hai giá trị cùng làm tròn đến vài chữ số cũng chưa chắc đủ tiêu chí tương đối.

Nguồn tham chiếu phải có độ tin cậy cao hơn hoặc một cận đủ chặt. So hai cách tính có cùng sai số chưa chắc làm lộ lỗi.

### 14.3. Bài có nhiều đáp án hợp lệ

Với đường đi, cần kiểm tra điểm đầu, từng bước, vật cản, điểm đích và tính tối ưu nếu yêu cầu. Với tập cạnh nối thành phần, kiểm tra nhãn, số cạnh và tính liên thông sau khi thêm.

Có thể dùng nguồn tham chiếu để biết giá trị tối ưu, rồi dùng bộ kiểm tra xác nhận phương án của lời giải đạt đúng giá trị đó. Không yêu cầu nó trùng một phương án duy nhất nếu đề không quy định.

### 14.4. Bài tương tác

Một tệp đầu vào cố định không mô phỏng đầy đủ phản hồi phụ thuộc câu hỏi. Cần chương trình đối thoại theo đúng giao thức, giới hạn số lượt và cách đẩy dữ liệu. Phải lưu cả lịch sử trao đổi có liên quan để tái hiện lỗi.

Khung sinh, chạy, kiểm tra, lưu, dừng vẫn hữu ích, nhưng thành phần chạy và bộ kiểm tra không thể giữ nguyên như bài một số nguyên.

## 15. Liệt kê toàn bộ miền nhỏ bổ sung cho sinh ngẫu nhiên

Nếu số cấu hình đủ nhỏ, có thể liệt kê tất cả thay vì chọn ngẫu nhiên. Ví dụ, mọi dãy dài từ `1` đến `5`, mỗi giá trị thuộc `{-1, 0, 1}`, có tổng:

```text
3 + 3² + 3³ + 3⁴ + 3⁵ = 363 dãy
```

Kiểm tra toàn bộ miền này cho biết không có sai khác trong chính 363 dãy đã định, nếu công cụ và tham chiếu đúng. Nó không mở rộng thành một chứng minh cho mọi giá trị và độ dài khác.

Liệt kê đầy đủ có thể bảo đảm một số tổ hợp mà sinh ngẫu nhiên chưa gặp. Sinh có cấu trúc lại giúp thử độ lớn hoặc hình dạng mà miền liệt kê không chứa. Hai cách bổ sung nhau.

Nếu chạy chương trình riêng cho mỗi dãy, 363 lần khởi động cũng là công việc của công cụ. Nếu gọi hàm trực tiếp, có thể nhanh hơn nhưng phải kiểm soát khả năng bị mắc trong lời giải và việc tái sử dụng trạng thái. Chọn cách theo câu hỏi đang kiểm tra.

Không tăng miền liệt kê theo cấp số nhân mà không tính số trường hợp. Một công cụ thử nghiệm cũng cần phân tích độ phức tạp và thời gian dừng.

## 16. Đặt ngân sách và báo cáo đúng phạm vi

Một lượt stress test nên có giới hạn rõ:

```text
Số ca cố định.
Số ca sinh tối đa hoặc ngân sách tổng.
Kích thước và miền giá trị.
Giới hạn chờ mỗi lần chạy.
Điều kiện kiểm tra và nơi lưu thất bại.
```

Giới hạn giúp bạn biết khi nào vòng kiểm thử kết thúc nếu không tìm được lỗi. Không cần một vòng `while True` chạy vô hạn để tạo cảm giác kiểm tra kỹ.

Nếu đạt hết, báo đúng phạm vi, chẳng hạn:

```text
Không tìm thấy sai khác trên 5 ca cố định và 1000 ca sinh,
seed 1729, n từ 1 đến 12, giá trị từ -10 đến 10,
so với lời giải liệt kê đoạn và kiểm tra một số nguyên đầu ra.
```

Đây là một mẫu câu báo cáo để điền sau khi thực sự chạy, không phải kết quả đã quan sát trong tài liệu. Không rút thành “đã chứng minh đúng” hoặc “chắc chắn AC”.

Nếu dừng, báo số ca đã tới, loại thất bại và đường dẫn bằng chứng. Không ghi đã chạy đủ toàn bộ ngân sách khi công cụ đã dừng sớm.

Một bản ghi lỗi ngắn có thể gồm:

```text
Bản lời giải và cấu hình:
Seed, chỉ số ca và loại sinh:
Đầu vào đã lưu:
Kết quả tham chiếu:
Đầu ra thực tế, mã thoát hoặc timeout:
Nguyên nhân sau khi xác nhận:
Thay đổi và kiểm tra lại:
```

Thông tin này giúp một lần thử trở thành kiến thức có thể dùng lại ở bài sau.

## 17. Những sai lầm làm stress test kém hữu ích

| Sai lầm | Hậu quả | Cách điều chỉnh |
| --- | --- | --- |
| Hai bản dùng cùng công thức khó sao chép từ nhau | Có thể cùng sai mà vẫn khớp | Dùng cách chậm độc lập hơn và kiểm tra bằng tay |
| Chỉ sinh dữ liệu tự do | Hiếm gặp cấu trúc đặc biệt | Thêm ca cố định và các họ dữ liệu có mục tiêu |
| Không xác thực đầu vào sinh | Báo lỗi trên dữ liệu ngoài đề | Kiểm tra ràng buộc và cấu trúc |
| Tiếp tục sau sai khác, ghi đè tệp | Mất ca đầu và chẩn đoán | Lưu rồi kết thúc ngay |
| Chỉ lưu seed | Khó tái hiện sau sửa bộ sinh | Lưu chính đầu vào cùng cấu hình |
| So mọi đáp án bằng chuỗi mẫu | Báo sai với nhiều đáp án đúng hoặc số thực | Dùng bộ kiểm tra theo đặc tả |
| Không kiểm tra mã thoát | Có thể nhận đầu ra dở dang là đạt | Phân loại thực thi trước khi so giá trị |
| Gọi timeout cục bộ là TLE chính thức | Kết luận vượt quá bằng chứng | Ghi phạm vi thời gian và tiếp tục tìm nguyên nhân |
| Chỉ dùng giá trị nhỏ rồi kết luận không tràn | Chưa thử cận số học | Thêm ca cực trị theo đề thật |
| Đạt nhiều ca rồi bỏ chứng minh | Không biết lớp dữ liệu chưa được bao phủ | Kết hợp kiểm thử với lập luận tính đúng |

## 18. Bài tập tự kiểm tra

### Đề bài

**Bài 1 — Nguồn tham chiếu.** Vì sao dùng cùng thuật toán nhanh ở cả hai phía, chỉ đổi tên biến, thường tạo ít bằng chứng hơn việc dùng một lời giải chậm dễ hiểu? Trước khi chạy nhiều ca, cần kiểm tra lời giải chậm bằng cách nào?

**Bài 2 — Bộ sinh.** Một bộ sinh cho bài tổng đoạn chỉ tạo số từ `1` đến `10`. Có khả năng tìm lỗi khởi tạo đáp án bằng `0` khi đề cho phép toàn âm không? Hãy bổ sung một họ dữ liệu có mục tiêu.

**Bài 3 — Dừng ở ca đầu.** Ca đầu bị lệch ở vòng 48, nhưng công cụ tiếp tục chạy và ghi `case.in` ở mọi vòng đến 1000. Vì sao tệp cuối không còn là bằng chứng của lỗi vòng 48? Cần thay đổi thứ tự lưu và điều khiển vòng thế nào?

**Bài 4 — Seed và tái hiện.** Cùng seed nhưng bạn đã thêm một lời gọi ngẫu nhiên trong bộ sinh. Có bảo đảm chỉ số ca cũ vẫn tạo đúng đầu vào cũ không? Thông tin nào nên được lưu để tái hiện trực tiếp?

**Bài 5 — Phân loại.** Chương trình vượt ngưỡng chờ hai giây trên dãy một phần tử. Có thể kết luận ngay độ phức tạp không phù hợp không? Nêu hai nguyên nhân khác cần kiểm tra và cách ghi kết quả quan sát.

**Bài 6 — Phản ví dụ nhỏ.** Với `[-5]`, nguồn tham chiếu trả `-5`, bản cần kiểm tra trả `0`. Nếu sửa bằng nhánh riêng cho `n = 1`, vì sao còn cần thử `[-4, -2, -8]`? Cách sửa theo nguyên nhân nên bám vào ý nghĩa trạng thái nào?

**Bài 7 — Phạm vi.** Không tìm thấy sai khác trên 1000 ca có `n ≤ 12`, `|a[i]| ≤ 10`. Có thể kết luận đáp án tổng không tràn ở bài có `200000` phần tử, mỗi phần tử đến `10^9` không? Cần thêm phép phân tích và loại ca nào?

**Bài 8 — Nhiều đáp án.** Nguồn tham chiếu và lời giải in hai đường ngắn nhất khác nhau. So chuỗi báo lệch có đủ để bác bỏ lời giải không? Bộ kiểm tra cần kiểm tra những gì?

**Bài 9 — Liệt kê.** Có bao nhiêu dãy dài từ `1` đến `5` trên bảng giá trị `{-1, 0, 1}`? Vượt qua toàn bộ miền này chứng minh điều gì và chưa chứng minh điều gì?

### Gợi ý tự đối chiếu

1. Hai bản giống nhau có thể cùng giữ một giả định sai. Kiểm tra bản chậm bằng ca tính tay, đọc lại chứng minh miền nhỏ và tránh dùng lại cùng phần chuyển trạng thái khó như phía cần kiểm tra.
2. Không kiểm tra được lớp toàn âm. Có thể luôn chạy `[-5]` trước, sau đó sinh thêm các dãy mọi phần tử thuộc `[-10, -1]`.
3. Tệp đã bị thay bằng ca khác. Khi phát hiện thất bại, lưu đúng đầu vào đang chạy, kết quả và chẩn đoán rồi thoát ngay, không tạo ca tiếp theo.
4. Không bảo đảm. Lưu chính byte đầu vào, đầu ra, seed, chỉ số vòng, mã bộ sinh và bản lời giải; tệp đầu vào là nguồn tái hiện trực tiếp nhất.
5. Có thể chờ dữ liệu do sai định dạng hoặc vòng lặp không tiến triển. Ghi timeout cục bộ theo cấu hình, chưa tự gọi đó là TLE chính thức hay xác nhận nguyên nhân.
6. Cùng lỗi cho phép đoạn rỗng có thể còn ở các dãy dài hơn. Cần trạng thái và khởi tạo luôn đại diện cho các đoạn không rỗng hợp lệ, không chỉ vá một kích thước.
7. Không. Phải tính cận tổng và kiểu phép toán trung gian; thêm ca có tổng vượt 32 bit cùng dữ liệu lớn cho hiệu năng. Miền nhỏ đã chạy không bao phủ các rủi ro ấy.
8. Chưa đủ. Kiểm tra từng bước hợp lệ, không vượt biên hoặc xuyên vật cản, đúng đích và đạt độ dài tối ưu theo yêu cầu. Hai phương án hợp lệ khác nhau không phải sai khác cần loại.
9. Có `363` dãy. Nếu công cụ và tham chiếu đúng, nó xác nhận không tìm thấy sai khác trong đúng miền hữu hạn ấy; không chứng minh mọi dãy dài hơn hoặc giá trị khác đều được xử lý đúng.

Stress test hữu ích khi mỗi vòng dùng đầu vào hợp lệ, một nguồn đối chiếu có căn cứ và một bộ kiểm tra đúng loại đáp án. Dừng ở thất bại đầu tiên để giữ bằng chứng, xác nhận rồi thu nhỏ ca, sửa theo nguyên nhân và chạy lại có mục tiêu. Số ca đạt cho biết phạm vi đã thử; phản ví dụ được hiểu rõ mới chỉ ra điều cần thay đổi trong lời giải.