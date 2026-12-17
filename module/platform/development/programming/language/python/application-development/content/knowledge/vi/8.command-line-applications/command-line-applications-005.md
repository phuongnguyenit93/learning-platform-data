# Đọc stdin, ghi stdout, stderr và kết hợp với pipeline

> **Trọng tâm bài học:** Thiết kế CLI Python như một mắt xích có hợp đồng rõ ràng về dữ liệu vào, kết quả, chẩn đoán và mã thoát. **Nguyên tắc cốt lõi:** Giữ stdout chỉ chứa kết quả đã công bố, đưa chẩn đoán sang stderr và kiểm tra thất bại của cả pipeline thay vì chỉ nhìn thấy một tệp đầu ra.

## Mục tiêu học tập

- Phân biệt stdin, stdout, stderr và mã thoát khi chạy một lệnh riêng lẻ hoặc pipeline Bash.
- Xây dựng bộ lọc đọc đến EOF, giữ khoảng trắng có ý nghĩa và xử lý được dòng cuối thiếu dấu xuống dòng.
- Thiết kế hợp đồng kết quả văn bản hoặc JSON Lines mà không để log làm hỏng dữ liệu.
- Chẩn đoán độ trễ do buffering, sai mã hóa và tình huống người nhận đóng pipe sớm.
- Kiểm chứng riêng stdout, stderr, mã thoát và tính đầy đủ của kết quả trước khi dùng trong tự động hóa.

Một ứng dụng dòng lệnh hữu ích không nhất thiết phải biết chương trình nào sẽ gọi nó tiếp theo. Nó chỉ cần đọc dữ liệu từ một nguồn chuẩn, ghi kết quả theo một định dạng rõ ràng và báo lỗi ở một kênh riêng. Nhờ giao ước đó, một chương trình Python nhỏ có thể trở thành mắt xích trong tác vụ xử lý tệp, nhập dữ liệu vào cơ sở dữ liệu, chuẩn bị dữ liệu gọi API hoặc vận hành một dịch vụ web.

Bài này tập trung vào **luồng dữ liệu của ứng dụng CLI**: đọc đầu vào, tách kết quả khỏi chẩn đoán, nối nhiều tiến trình và giữ hành vi có thể dự đoán trong môi trường tự động hóa. Các ví dụ Python sử dụng thư viện chuẩn. Các lệnh chuyển hướng và pipeline bên dưới dùng cú pháp Bash; khi dùng shell khác, cần kiểm tra quy tắc tương ứng.

## Ba luồng chuẩn và hợp đồng của một lệnh

Khi một tiến trình được khởi động, môi trường thường cung cấp ba luồng chuẩn:

| Luồng | Đối tượng Python | Bộ mô tả tệp thông dụng | Mục đích |
| --- | --- | --- | --- |
| Standard input | `sys.stdin` | `0` | Dữ liệu đầu vào |
| Standard output | `sys.stdout` | `1` | Kết quả mà người dùng hoặc chương trình khác cần nhận |
| Standard error | `sys.stderr` | `2` | Lỗi, cảnh báo, thông tin tiến độ và chẩn đoán |

Tên “standard error” không có nghĩa là mọi nội dung trên luồng này đều làm lệnh thất bại. Một thống kê “đã xử lý 500 dòng” có thể nằm ở stderr trong khi tiến trình vẫn kết thúc thành công. Ngược lại, một chương trình có thể thất bại mà không ghi gì ra stderr. **Mã thoát**, chứ không phải sự có mặt của văn bản trên stderr, mới là tín hiệu chính để shell đánh giá thành công hay thất bại.

`stdin`, `stdout` và `stderr` không đồng nghĩa với bàn phím và màn hình. Chúng có thể được nối tới terminal, tệp, pipe hoặc thiết bị khác. Chương trình nên xử lý theo giao ước luồng thay vì giả định người dùng đang ngồi trước terminal.

```mermaid
flowchart LR
    A["Tệp hoặc lệnh sinh dữ liệu"] -->|"stdin: dữ liệu vào"| B["CLI đọc từng dòng"]
    B --> C{"Dòng khớp bộ lọc?"}
    C -->|"Có"| D["stdout: bản ghi kết quả"]
    C -->|"Không"| B
    D --> E["Lệnh tiếp theo hoặc tệp đích"]
    D -->|"Đọc tiếp"| B
    B -->|"Lỗi hoặc thống kê"| F["stderr: chẩn đoán"]
    B -->|"EOF hoặc lỗi"| G["Mã thoát theo hợp đồng"]
```

Sơ đồ minh họa bộ lọc của bài: nhánh stderr độc lập với đường dữ liệu và việc phát ra một phần kết quả không thay thế cho kiểm tra mã thoát.

Trong Python, những thao tác văn bản cơ bản là:

```python
import sys

for line in sys.stdin:
    sys.stdout.write(line.upper())

print("Đã xử lý xong", file=sys.stderr)
```

`print()` mặc định ghi vào stdout và thêm ký tự xuống dòng. `write()` không tự thêm ký tự đó. Vì `line` đọc được thường đã có ký tự xuống dòng, dùng `print(line)` có thể tạo thêm dòng trắng; hãy dùng `sys.stdout.write(line)` hoặc `print(line, end="")` khi cần giữ ranh giới dòng đã đọc.

## Đọc stdin: kết thúc bằng EOF, không phải dòng trống

### Đọc tuần tự theo dòng

Đây thường là cách phù hợp cho log, danh sách đường dẫn hoặc bản ghi văn bản có thể xử lý độc lập:

```python
import sys

count = 0
for line in sys.stdin:
    count += 1
    sys.stdout.write(f"{count}\t{line}")

print(f"Số dòng: {count}", file=sys.stderr)
```

Vòng lặp dừng khi gặp **EOF**, tức nguồn đầu vào đã kết thúc. Một dòng trống vẫn là dữ liệu: thông thường nó được đọc thành chuỗi `"\n"`, không phải chuỗi rỗng. Nếu đọc trực tiếp bằng `readline()`, chuỗi `""` mới báo EOF:

```python
line = sys.stdin.readline()
if line == "":
    # Không còn dữ liệu để đọc.
    pass
```

Với pipe, EOF chỉ tới khi mọi đầu ghi tương ứng đã đóng. Nếu chương trình đang chờ ở `readline()`, có thể nguồn chưa gửi dấu xuống dòng hoặc chưa đóng luồng, chứ không nhất thiết là chương trình bị treo.

Khi chạy tương tác trên nhiều terminal kiểu Unix, `Ctrl+D` ở đầu một dòng báo EOF. Trong một số môi trường Windows, cách nhập EOF thường là `Ctrl+Z` rồi Enter. Đây là hành vi của terminal và môi trường chạy, không phải một chuỗi ký tự ứng dụng nên tự tìm trong dữ liệu.

### Đọc toàn bộ đầu vào

```python
import sys

text = sys.stdin.read()
print(len(text))
```

`read()` không có kích thước sẽ chờ đến EOF và nạp toàn bộ dữ liệu vào bộ nhớ. Cách này đơn giản với đầu vào nhỏ, có giới hạn rõ ràng; không phù hợp chỉ vì “tệp có thể chưa lớn hôm nay”. Trong trường hợp trên, `len(text)` là số ký tự Python, không phải số byte UTF-8.

Đọc theo dòng thường chỉ cần bộ nhớ tương ứng với dòng đang xử lý và trạng thái của thuật toán. Tuy nhiên, một dòng duy nhất vẫn có thể rất dài. Nếu giao thức cho phép dữ liệu nhị phân hoặc đầu vào không có giới hạn độ dài dòng, hãy cân nhắc đọc theo khối và thiết kế giới hạn tài nguyên.

### Tránh vô tình thay đổi dữ liệu

- `line.strip()` loại bỏ cả khoảng trắng và tab ở hai đầu, không chỉ dấu xuống dòng.
- Nếu định dạng yêu cầu bỏ một dấu `\n` ở cuối, có thể dùng `line.removesuffix("\n")` trên phiên bản Python hỗ trợ phương thức này. Đừng coi đó là bộ xử lý mọi loại kết thúc dòng.
- Nếu chỉ cần lọc và chuyển tiếp dòng, ghi lại `line` nguyên trạng theo cách lớp văn bản đã trả về thường đơn giản hơn việc tách rồi ghép lại.
- Đừng dùng `input()` để xử lý luồng lớn nếu không cần cơ chế tương tác của nó. `input("Nhập dữ liệu: ")` in lời nhắc lên stdout, làm lẫn giao diện hỏi đáp vào dữ liệu của pipeline; hàm này cũng bỏ ký tự xuống dòng và phát sinh `EOFError` khi hết đầu vào.

## Giữ stdout sạch, đưa chẩn đoán sang stderr

Giả sử stdout được cam kết là JSON. Dòng thông báo thân thiện sau đây phá vỡ hợp đồng đó:

```python
# Không phù hợp với một lệnh cam kết trả JSON trên stdout.
print("Đang tính toán...")
print('{"total": 3}')
```

Thay vào đó:

```python
import json
import sys

print("Đang tính toán...", file=sys.stderr)
json.dump({"total": 3}, sys.stdout, ensure_ascii=False)
sys.stdout.write("\n")
```

Nguyên tắc thực tế là: **nếu người gọi chuyển stdout vào một tệp rồi đưa tệp đó cho bộ phân tích, tệp phải chỉ chứa định dạng đã công bố**. Thanh tiến độ, banner, dấu màu và thông báo debug không được xuất hiện ở đó một cách bất ngờ.

Nếu kết quả là nhiều bản ghi, hãy công bố rõ stdout là một tài liệu JSON hoàn chỉnh hay JSON Lines, trong đó mỗi dòng là một giá trị JSON độc lập. Nhiều lần gọi `json.dump()` liên tiếp không tự tạo ra một tài liệu JSON hợp lệ; thêm dấu xuống dòng giữa các bản ghi chỉ phù hợp khi người nhận hiểu giao thức JSON Lines.

Có thể dùng `logging` cho chẩn đoán. Với cấu hình `logging.basicConfig()` thông thường không chỉ định tệp hay stream khác, bộ ghi được thiết lập để ghi ra stderr. Dù dùng `print()` hay `logging`, vẫn phải kiểm tra cấu hình thực tế để tránh log lọt vào stdout.

## Shell nối các luồng như thế nào?

Lưu chương trình chuyển chữ hoa ở trên thành `viet_hoa.py`, rồi thử các cách gọi sau trong Bash:

```bash
# stdin lấy từ tệp; stdout ghi vào tệp khác.
python viet_hoa.py < dau_vao.txt > ket_qua.txt

# stdout của printf trở thành stdin của Python.
printf 'xin chào\npython\n' | python viet_hoa.py

# Kết quả và chẩn đoán được tách riêng.
python viet_hoa.py < dau_vao.txt > ket_qua.txt 2> chan_doan.log

# Nối thêm kết quả vào tệp đang có.
python viet_hoa.py < dau_vao.txt >> ket_qua_tich_luy.txt
```

`>` thường tạo tệp mới hoặc cắt ngắn tệp hiện có, còn `>>` nối thêm. Đừng chạy lệnh sau để “sửa tại chỗ”:

```bash
# SAI: shell có thể cắt ngắn du_lieu.txt trước khi Python đọc nó.
python viet_hoa.py < du_lieu.txt > du_lieu.txt
```

Hãy ghi ra tệp khác, kiểm tra mã thoát và kiểm tra nội dung trước khi thay thế bản gốc. Việc đổi tên tệp hay cập nhật nguyên tử là một bước riêng, cần xét quyền, hệ thống tệp và các tiến trình đang sử dụng tệp.

### Pipeline không tự mang theo stderr

```bash
python viet_hoa.py < dau_vao.txt | sort > da_sap_xep.txt
```

Trong pipeline thông thường, chỉ stdout của Python được nối tới stdin của `sort`. Chẩn đoán của Python vẫn đi theo stderr của nó. Nếu cần giữ cả log:

```bash
python viet_hoa.py < dau_vao.txt 2> python.log | sort > da_sap_xep.txt
```

Dùng `tee` khi muốn vừa lưu một bản kết quả trung gian, vừa chuyển kết quả đó sang chương trình tiếp theo:

```bash
python viet_hoa.py < dau_vao.txt | tee ket_qua_trung_gian.txt | sort
```

Đây là cách ghép công cụ xử lý văn bản của shell. Các môi trường như PowerShell có mô hình pipeline và quy tắc chuyển hướng khác, nhất là khi trộn lệnh nội tại với chương trình native; không nên mặc định mọi ví dụ Bash có cùng ý nghĩa ở đó.

### Thứ tự chuyển hướng có ý nghĩa

Trong Bash, chuyển hướng được xử lý từ trái sang phải:

```bash
# stdout tới tat_ca.log, rồi stderr cũng trỏ tới cùng đích đó.
python viet_hoa.py > tat_ca.log 2>&1

# stderr giữ đích stdout ban đầu; sau đó chỉ stdout chuyển tới tệp.
python viet_hoa.py 2>&1 > chi_ket_qua.txt
```

`2>&1` là sao chép đích của bộ mô tả `1` sang bộ mô tả `2` tại thời điểm đó. Nó không có nghĩa là “theo dõi mọi thay đổi sau này của stdout”.

Ghép stderr vào stdout hữu ích khi thu thập log cho con người đọc. Với pipeline dữ liệu có cấu trúc, việc ghép này có thể làm thông báo lỗi đi vào bộ phân tích như thể nó là một bản ghi hợp lệ. Tương tự, `2>/dev/null` trên hệ thống kiểu Unix có thể che mất chẩn đoán cần thiết; chỉ loại bỏ lỗi khi đã hiểu vì sao việc đó an toàn.

## Ví dụ hoàn chỉnh: bộ lọc dòng dùng được trong pipeline

Nhóm vận hành cần lấy các dòng lỗi từ luồng log để lưu hoặc chuyển tiếp cho `sort`. Dữ liệu nghiệm thu gồm ba dòng `INFO khởi động`, `ERROR hết chỗ trống`, `error thử lại`; yêu cầu là chọn hai dòng cuối khi tìm `error` không phân biệt hoa thường, đồng thời vẫn có thống kê mà không làm bẩn tệp kết quả. Môi trường ví dụ là Bash và Python có luồng chuẩn hỗ trợ tiếng Việt.

Ta xây dựng lệnh `loc_dong.py` với hợp đồng sau:

- Đọc một tệp văn bản theo đối số; nếu không có đối số hoặc đối số là `-`, đọc stdin.
- Chọn các dòng chứa chuỗi `--contains`; thêm `--ignore-case` để so khớp bằng `casefold()`.
- Chỉ ghi các dòng được chọn ra stdout, không tự thêm dấu xuống dòng.
- Chỉ in thống kê lên stderr khi có `--stats`.
- `--encoding` áp dụng cho tệp do chương trình mở, mặc định UTF-8. Nó không thay đổi cấu hình của stdin và stdout.
- Mã thoát `0` nghĩa là xử lý thành công, kể cả không có dòng nào khớp. Mã `1` dành cho lỗi đọc, ghi hoặc mã hóa; `argparse` dùng mã `2` cho lỗi đối số thông thường.

Dấu `-` là quy ước do ứng dụng chủ động cài đặt. Python và `open()` không tự hiểu `-` là stdin.

```python
# loc_dong.py
import argparse
from contextlib import contextmanager
import os
import sys


@contextmanager
def open_input(path, encoding):
    if path == "-":
        # Không đóng luồng do môi trường cung cấp.
        yield sys.stdin
    else:
        with open(path, "r", encoding=encoding) as source:
            yield source


def build_parser():
    parser = argparse.ArgumentParser(
        description="Chọn các dòng chứa một chuỗi văn bản."
    )
    parser.add_argument(
        "input", nargs="?", default="-",
        help="Tệp đầu vào; bỏ trống hoặc dùng - để đọc stdin."
    )
    parser.add_argument("--contains", required=True, help="Chuỗi cần tìm.")
    parser.add_argument("--ignore-case", action="store_true")
    parser.add_argument("--stats", action="store_true")
    parser.add_argument(
        "--encoding", default="utf-8",
        help="Mã hóa của tệp đầu vào, mặc định utf-8."
    )
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    needle = args.contains.casefold() if args.ignore_case else args.contains
    read_count = 0
    matched_count = 0

    try:
        with open_input(args.input, args.encoding) as source:
            for line in source:
                read_count += 1
                candidate = line.casefold() if args.ignore_case else line
                if needle in candidate:
                    sys.stdout.write(line)
                    matched_count += 1

        # Đẩy dữ liệu đang đệm để lỗi ghi xuất hiện trước khi báo thành công.
        sys.stdout.flush()
    except BrokenPipeError:
        # Để lớp khởi chạy xử lý riêng trường hợp người nhận đóng pipe.
        raise
    except (OSError, UnicodeError, LookupError) as exc:
        print(f"loc_dong: {exc}", file=sys.stderr)
        return 1

    if args.stats:
        print(
            f"Đã đọc {read_count} dòng; khớp {matched_count} dòng.",
            file=sys.stderr,
        )
    return 0


if __name__ == "__main__":
    try:
        exit_code = main()
    except BrokenPipeError:
        # Chính sách của lệnh này: người nhận dừng sớm không phải lỗi xử lý.
        # Chuyển stdout tới thiết bị rỗng để lần flush khi thoát không lỗi lại.
        with open(os.devnull, "w") as sink:
            os.dup2(sink.fileno(), sys.stdout.fileno())
        exit_code = 0
    raise SystemExit(exit_code)
```

Đoạn xử lý `BrokenPipeError` giả định chương trình chạy như một CLI thật với stdout có bộ mô tả tệp. Không mang nguyên đoạn `fileno()`/`dup2()` này vào môi trường đã thay stdout bằng `io.StringIO`, giao diện notebook hoặc một luồng tùy biến mà không đánh giá lại. Phần thuật toán vẫn có thể tách ra để nhận các luồng do người kiểm thử cung cấp.

### Chạy với dữ liệu có thể tự đối chiếu

```bash
printf 'INFO khởi động\nERROR hết chỗ trống\nerror thử lại\n' \
  | python loc_dong.py --contains error --ignore-case --stats \
  > ket_qua.txt 2> thong_ke.log
```

`ket_qua.txt` chứa:

```text
ERROR hết chỗ trống
error thử lại
```

`thong_ke.log` chứa:

```text
Đã đọc 3 dòng; khớp 2 dòng.
```

Mã thoát của lần chạy thành công này là `0`. Bốn điểm thiết kế cần đối chiếu với sản phẩm đầu ra:

1. **Xử lý tuần tự:** vòng lặp không gom toàn bộ log vào danh sách; chỉ cần giữ dòng hiện tại cùng hai bộ đếm. Cách này phù hợp với log lớn, nhưng vẫn phải xét giới hạn độ dài một dòng.
2. **Tách hợp đồng dữ liệu và quan sát:** `write(line)` giữ nội dung dòng, còn `--stats` chỉ ghi stderr. Vì vậy `ket_qua.txt` dùng được làm đầu vào cho lệnh tiếp theo mà không cần lọc bỏ thông báo tiến độ.
3. **Sở hữu luồng rõ ràng:** chỉ đóng tệp mà chương trình tự mở; không đóng `sys.stdin` do môi trường cung cấp. `--encoding` vì thế cũng được giới hạn đúng cho tệp tự mở, không hứa sửa mã hóa của mọi luồng.
4. **Thất bại có thể nhận biết:** lỗi đọc hoặc mã hóa trả `1`, lỗi đối số trả `2`, còn không có dòng khớp vẫn trả `0`. Việc flush stdout trước khi trả thành công giúp phát hiện lỗi ghi đang bị trì hoãn trong bộ đệm.

Nhánh biên cần nghiệm thu: với stdin rỗng và `--stats`, stdout phải rỗng, stderr báo đã đọc `0`, khớp `0` và mã thoát là `0`. Với tệp không tồn tại, stderr có chẩn đoán, stdout chưa có bản ghi và mã là `1`; nếu lỗi xảy ra sau khi đã đọc một phần tệp thì không được suy diễn rằng stdout cũng sẽ rỗng.

Một số cách ghép khác:

```bash
# Đọc trực tiếp một tệp bằng UTF-8.
python loc_dong.py --contains ERROR ung_dung.log

# Nêu tường minh rằng đầu vào là stdin.
python loc_dong.py --contains ERROR - < ung_dung.log

# Lọc, sắp xếp, loại bỏ các dòng trùng nhau.
python loc_dong.py --contains ERROR ung_dung.log | sort | uniq
```

Ứng dụng không gọi `strip()` nên giữ khoảng trắng có ý nghĩa trong dòng. Nếu dòng cuối không có dấu xuống dòng, chương trình không tự thêm dấu đó. Tuy nhiên, đây vẫn là xử lý **văn bản**, không phải cam kết bảo toàn từng byte: lớp nhập/xuất văn bản có thể chuẩn hóa hoặc chuyển đổi ký tự kết thúc dòng tùy cấu hình và nền tảng.

`casefold()` phù hợp cho nhiều tình huống so khớp Unicode không phân biệt hoa thường, nhưng không đồng nghĩa với tìm kiếm bỏ dấu, cũng không tự giải quyết mọi khác biệt chuẩn hóa Unicode. Chuỗi tìm kiếm rỗng khớp mọi dòng trong thiết kế này vì quy tắc `"" in line` của Python; nếu sản phẩm không muốn hành vi đó, cần xác thực đối số và công bố quy tắc khác.

## Mã thoát trong cả pipeline

Sau một lệnh riêng lẻ trong Bash, đọc mã thoát ngay khi lệnh vừa kết thúc:

```bash
python loc_dong.py --contains ERROR tep_khong_ton_tai.txt
code=$?
printf 'Mã thoát: %s\n' "$code"
```

Biến `$?` bị thay đổi bởi lệnh tiếp theo. Đừng chạy một lệnh in thông báo rồi mới đọc mã của lệnh Python trước đó.

Với pipeline, Bash mặc định trả trạng thái của lệnh cuối. Ví dụ, `sort` có thể kết thúc thành công dù chương trình Python đứng trước đã lỗi:

```bash
python loc_dong.py --contains ERROR tep_khong_ton_tai.txt | sort
```

Trong script Bash, có thể bật `pipefail`:

```bash
set -o pipefail
python loc_dong.py --contains ERROR tep_khong_ton_tai.txt | sort
code=$?
printf 'Trạng thái pipeline: %s\n' "$code"
```

Khi bật `pipefail`, trạng thái pipeline là trạng thái khác `0` của lệnh thất bại nằm ngoài cùng bên phải, hoặc `0` nếu tất cả thành công. Đây không phải cơ chế hoàn tác dữ liệu. Một chương trình có thể đã ghi nhiều dòng trước khi thất bại; tệp đầu ra vẫn có thể tồn tại và chứa kết quả chưa đầy đủ.

Không có một quy ước mã thoát duy nhất cho mọi công cụ. Ví dụ, một công cụ tìm kiếm có thể dùng mã khác `0` cho trường hợp “không tìm thấy”, còn `loc_dong.py` ở đây coi đó là một lần xử lý hợp lệ. Hãy đọc hợp đồng của từng lệnh trước khi ghép chúng vào một script có cơ chế dừng khi lỗi.

## Buffering, độ trễ và người nhận dừng sớm

### Dữ liệu chưa xuất hiện không đồng nghĩa với chưa được xử lý

Để giảm chi phí ghi, Python thường đệm dữ liệu đầu ra. Với cấu hình chuẩn thông thường, stdout tương tác được đệm theo dòng, còn stdout không tương tác có thể đệm theo khối. Môi trường nhúng hoặc mã thay thế luồng có thể có hành vi khác.

Trong một pipeline theo dõi sự kiện, kết quả có thể tới theo từng đợt dù chương trình đã gọi `print()`. Các lựa chọn phổ biến là:

```python
print("một bản ghi", flush=True)
```

hoặc chủ động `sys.stdout.flush()` sau một nhóm bản ghi. Khi cần điều chỉnh ở cách khởi chạy:

```bash
python -u loc_dong.py --contains ERROR < ung_dung.log
```

`-u` yêu cầu stdout và stderr không đệm theo cách thông thường của Python; nó không khiến nguồn đầu vào sinh dữ liệu nhanh hơn. Flush từng bản ghi có thể giảm thông lượng, vì vậy nên chọn theo yêu cầu độ trễ của ứng dụng thay vì bật ở mọi nơi.

Khi chương trình phía sau đọc chậm, bộ đệm của pipe có thể đầy và thao tác ghi phía trước sẽ chờ. Hiện tượng tạo áp lực ngược này giúp giới hạn lượng dữ liệu đang nằm trong đường truyền. Không nên khắc phục bằng cách nạp vô hạn dữ liệu vào một danh sách trong bộ nhớ.

### `BrokenPipeError` thường là hệ quả của việc kết thúc sớm

```bash
python loc_dong.py --contains ERROR ung_dung.log | head -n 5
```

Sau khi lấy đủ dòng, `head` có thể đóng đầu đọc. Nếu Python tiếp tục ghi, nó có thể nhận `BrokenPipeError`. Với dữ liệu nhỏ, mọi ghi có thể đã hoàn tất trước khi đầu đọc đóng nên lỗi không nhất thiết xuất hiện trong mọi lần thử.

Đây không nhất thiết là lỗi dữ liệu. Lệnh mẫu chọn kết thúc yên lặng với mã `0` khi nhận tình huống đó. Một ứng dụng đồng bộ dữ liệu hoặc xuất báo cáo bắt buộc đủ bản ghi có thể chọn chính sách khác, chẳng hạn báo thất bại vì không giao đủ kết quả. Quyết định phải dựa trên ý nghĩa của sản phẩm và được kiểm tra cùng `pipefail`.

Đừng dùng `except Exception: pass` để loại bỏ mọi traceback. Nó che cả lỗi lập trình và dữ liệu hỏng. Hãy xử lý riêng tình huống dự kiến, đồng thời giữ mã thoát khác `0` cho thất bại thực sự. Cũng không nên hứa rằng stdout và stderr luôn xuất hiện đúng thứ tự tương đối; chúng là hai luồng riêng và có thể được đệm, thu thập khác nhau.

## Văn bản Unicode và dữ liệu nhị phân

### Mã hóa là một phần của giao thức

`sys.stdin` và `sys.stdout` là các luồng văn bản. Khi đọc, Python giải mã byte thành `str`; khi ghi, Python mã hóa `str` thành byte. Cấu hình mặc định phụ thuộc môi trường khởi chạy và chế độ Python, vì vậy không nên mặc định mọi terminal hoặc hệ thống CI đều dùng UTF-8.

Trong lệnh mẫu, `--encoding utf-8` chỉ điều khiển `open()` cho tệp đầu vào. Nếu đọc qua stdin, mã hóa được quyết định bởi cấu hình của `sys.stdin`. Nếu stdout không thể biểu diễn một ký tự tiếng Việt, thao tác ghi vẫn có thể lỗi dù tệp đầu vào đã đọc đúng.

Khi cần một hợp đồng UTF-8 rõ ràng cho luồng chuẩn của Python, có thể cấu hình môi trường khởi chạy. Ví dụ trên Bash:

```bash
PYTHONIOENCODING=utf-8 python loc_dong.py --contains ERROR < ung_dung.log
```

Cấu hình này không chuyển đổi một tệp đang dùng mã hóa khác thành UTF-8. Nguồn dữ liệu và phía nhận phải thống nhất cách diễn giải byte. Khi cần chẩn đoán trong môi trường thực tế, có thể xem `sys.stdin.encoding` và `sys.stdout.encoding` trên stderr, không in chúng vào stdout của lệnh đang xuất dữ liệu.

Đừng dùng `errors="ignore"` chỉ để làm lỗi mã hóa biến mất. Việc bỏ byte không hợp lệ có thể đổi tên, định danh hoặc nội dung quan trọng mà không để lại dấu vết. Nếu cho phép thay thế ký tự, cần xem đó là một chính sách mất dữ liệu có chủ đích và thông báo rõ.

### Luồng nhị phân không đi qua `str`

Với ảnh, tệp nén hoặc giao thức byte, dùng các bộ đệm nhị phân thay vì tự giải mã:

```python
import sys

while True:
    chunk = sys.stdin.buffer.read(64 * 1024)
    if not chunk:
        break
    sys.stdout.buffer.write(chunk)

sys.stdout.buffer.flush()
```

Đây là lõi minh họa sao chép theo khối, chưa bao gồm chính sách lỗi và mã thoát như lệnh hoàn chỉnh phía trên. `buffer` có ở các luồng chuẩn thông thường, nhưng không được đảm bảo trên mọi đối tượng thay thế stdout hoặc stdin.

Không trộn các lần ghi văn bản và nhị phân lên cùng stdout nếu không có thiết kế kiểm soát thứ tự và buffering. Một dòng debug văn bản lọt vào giữa dữ liệu nhị phân cũng đủ làm hỏng định dạng.

## Tương tác với terminal mà không phá tự động hóa

Có thể kiểm tra một luồng có gắn với terminal hay không bằng `isatty()`:

```python
import sys

if sys.stderr.isatty():
    print("Đang xử lý...", file=sys.stderr)
```

Thông tin này hữu ích để bật màu hoặc thanh tiến độ. Nó không cho biết chắc chắn stdin có dữ liệu hay không, cũng không chứng minh có người đang theo dõi. Khi quyết định đọc stdin, không nên dùng `isatty()` như phép kiểm tra “đầu vào rỗng”.

Một lệnh phục vụ pipeline nên tránh hỏi lại giữa lúc đọc dữ liệu. Nếu cần chế độ tương tác, tách chế độ đó bằng tùy chọn rõ ràng; khi không tương tác, trả lỗi dễ hiểu thay vì chờ một câu trả lời không bao giờ tới. Không đưa dữ liệu nhạy cảm vào log chỉ để dễ debug, vì stderr thường được hệ thống CI hoặc hệ thống vận hành lưu lại lâu hơn người viết CLI dự kiến.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| In banner bằng `print("Đang xử lý")` trước các bản ghi JSON | `print()` mặc định ghi stdout, khiến bộ phân tích nhận dữ liệu không đúng định dạng | Sai: `print("Đang xử lý")` → Đúng: `print("Đang xử lý", file=sys.stderr)`; thử phân tích riêng tệp stdout |
| Dừng khi `line.strip() == ""` | Đồng nhất dòng trắng với EOF, làm mất mọi dữ liệu sau dòng trắng | Lặp `for line in sys.stdin`; nếu dùng `readline()`, chỉ coi `line == ""` là EOF |
| Dùng `strip()` rồi `print()` để chuyển tiếp dòng | Xóa khoảng trắng có ý nghĩa và tự thêm dấu xuống dòng cho dòng cuối | Dùng `sys.stdout.write(line)`; chỉ bỏ đúng ký tự đã công bố nếu định dạng yêu cầu |
| Ghi `> du_lieu.txt` đồng thời đọc `< du_lieu.txt` | Shell có thể cắt ngắn tệp trước khi Python đọc, gây mất dữ liệu gốc | Ghi sang tệp tạm riêng; chỉ thay bản gốc sau khi lệnh thành công và kết quả đã đạt điều kiện nghiệm thu |
| Cho rằng pipeline thành công vì `sort` trả `0` | Bash mặc định dùng trạng thái lệnh cuối, có thể che lỗi bộ lọc phía trước | Bật `set -o pipefail`, lấy `$?` ngay hoặc dùng pipeline làm điều kiện `if`; không công bố tệp kết quả khi nhánh lỗi chạy |
| Dùng `--encoding utf-8` rồi cho rằng stdin cũng đổi mã hóa | Tùy chọn mẫu chỉ truyền cho `open()`; đầu vào qua pipe có thể vẫn giải mã sai | Kiểm tra `sys.stdin.encoding` trên stderr và cấu hình luồng chuẩn khi khởi chạy; thống nhất mã hóa với nguồn, không xóa lỗi bằng `errors="ignore"` |
| Dùng `except Exception: pass` để giấu `BrokenPipeError` | Che cả lỗi lập trình và lỗi dữ liệu, làm lệnh báo thành công sai | Bắt riêng `BrokenPipeError` với chính sách đã công bố; các lỗi đọc/ghi thật vẫn có chẩn đoán và mã khác `0` |
| Cho rằng `print()` xong là chương trình sau nhận ngay | stdout nối pipe có thể còn dữ liệu trong bộ đệm, làm tăng độ trễ | Dùng `flush=True`, flush theo lô hoặc khởi chạy `python -u` theo nhu cầu; đo độ trễ và thông lượng thay vì flush vô điều kiện |

## Bài thực hành

Mỗi bài dưới đây có thể làm độc lập. Bài 1 dùng một chương trình mới; bài 2 và 4 đều xuất phát từ bản `loc_dong.py` gốc, không cộng dồn thay đổi của nhau. Bài 3 dùng nguyên bộ lọc gốc để tập trung vào hợp đồng pipeline.

### Bài 1 — Đánh số dòng mà không thay đổi nội dung

Viết `danh_so.py` chỉ đọc stdin và thêm số thứ tự bắt đầu từ `1` cùng một tab trước mỗi dòng. Đầu vào có biểu diễn Python là `" An \n\nBình"`: dòng 1 có khoảng trắng ở hai đầu, dòng 2 rỗng, dòng 3 không có dấu xuống dòng. stdout phải có biểu diễn `"1\t An \n2\t\n3\tBình"`; stderr chỉ có `Số dòng: 3` kèm xuống dòng và mã thoát là `0`. Đầu vào rỗng phải cho stdout rỗng, thống kê `0`, không gặp lỗi biến chưa được gán.

### Bài 2 — Công bố và kiểm tra trường hợp chuỗi tìm kiếm rỗng

Thay đổi quy tắc của `loc_dong.py`: không chấp nhận `--contains ''` và trả mã `2` bằng cơ chế của `argparse`, trước khi đọc dữ liệu. Với đầu vào `"  ERROR A  \n\nOK\nERROR B"`, hãy nêu rõ stdout, số dòng đọc/khớp và mã thoát của hai lần gọi: `--contains '' --stats` và `--contains ERROR --stats`. Lần hợp lệ phải giữ khoảng trắng và không thêm xuống dòng cho `ERROR B`.

### Bài 3 — Không công bố báo cáo khi bộ lọc thất bại

Trong thư mục thử riêng, `bao_cao.txt` đang chứa `BAN CU` và xuống dòng; `khong_ton_tai.log` không tồn tại. Viết script Bash lọc `ERROR` từ tệp đó, nối qua `sort`, chỉ thay `bao_cao.txt` nếu cả pipeline thành công. Script phải giữ nguyên báo cáo cũ khi lỗi, trả mã khác `0`, không để lại tệp tạm của lần chạy và không trộn chẩn đoán vào báo cáo. Tên tệp tạm phải tránh va chạm giữa các lần chạy.

### Bài 4 — Xuất JSON Lines có thể kiểm chứng

Đổi bộ lọc gốc để mỗi dòng được chọn trở thành một đối tượng JSON với hai trường `line_number` và `text`. Quy tắc `text`: bỏ đúng một `\n` cuối dòng nếu có, không dùng `strip()`; số dòng tính cả dòng không khớp. Với stdin có biểu diễn `"  ERROR \"hết chỗ\"  \nINFO ổn\nerror cuối"`, gọi với `--contains error --ignore-case --stats`. stdout phải có hai bản ghi JSON độc lập cho dòng `1` và `3`, mỗi bản ghi kết thúc bằng xuống dòng; stderr báo đã đọc `3`, khớp `2`. Dùng bộ tuần tự hóa JSON để bảo toàn dấu nháy và tiếng Việt, đồng thời nêu cách phát hiện kết quả chưa đầy đủ nếu lỗi phát sinh giữa luồng.

### Bộ ca kiểm chứng chung

Hãy dùng `loc_dong.py` để kiểm tra các trường hợp sau. Mục tiêu là quan sát riêng ba thứ: nội dung stdout, nội dung stderr và mã thoát.

| Trường hợp | Kết quả cần quan sát |
| --- | --- |
| stdin rỗng | stdout rỗng; nếu bật thống kê thì đã đọc `0`, khớp `0`; mã `0` |
| Có hai dòng, không dòng nào khớp | stdout rỗng; thống kê đúng hai dòng; mã `0` |
| Một dòng trống và một dòng khớp | Dòng trống vẫn được tính là một dòng đã đọc |
| Dòng cuối không có `\n` | Nội dung khớp được chuyển tiếp mà không tự thêm `\n` |
| Tệp không tồn tại | Chẩn đoán trên stderr; mã `1`; không có bản ghi kết quả |
| Thiếu `--contains` | `argparse` báo cách dùng trên stderr; mã `2` |
| Tệp có byte không hợp lệ theo mã hóa đã chọn | Báo lỗi và mã `1`; stdout có thể đã chứa phần kết quả trước lỗi |
| Nối sang một lệnh chỉ lấy vài dòng đầu | Không có traceback do pipe bị đóng trong môi trường CLI chuẩn; kết thúc theo chính sách đã công bố |

Để tự đối chiếu bài 4, kiểm tra rằng một bộ phân tích JSON có thể đọc độc lập từng dòng trên stdout, dấu nháy và ký tự tiếng Việt được mã hóa đúng, còn thông báo thống kê chỉ có ở stderr. Thử cả trường hợp lỗi xảy ra giữa luồng, vì một lần xử lý thất bại vẫn có thể để lại những bản ghi hợp lệ nhưng chưa đầy đủ.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Lõi chương trình dưới đây giữ nguyên mỗi dòng mà lớp văn bản trả về; biến đếm được khởi tạo trước vòng lặp để xử lý được stdin rỗng:

```python
import sys

count = 0
for line in sys.stdin:
    count += 1
    sys.stdout.write(f"{count}\t{line}")
sys.stdout.flush()
print(f"Số dòng: {count}", file=sys.stderr)
```

Không dùng `strip()` nên dòng 1 vẫn có hai khoảng trắng ở vị trí ban đầu; dòng trống vẫn được đánh số `2`. stdout cuối cùng là `"1\t An \n2\t\n3\tBình"`; stderr là `"Số dòng: 3\n"`, mã `0` khi đọc/ghi thành công. Đây là lõi cho bài tập; nếu đóng gói thành CLI tổng quát, cần bổ sung chính sách lỗi đọc/ghi như ví dụ hoàn chỉnh.

**Bài 2.** Thay dòng `args = build_parser().parse_args(argv)` ở đầu `main()` bằng:

```python
parser = build_parser()
args = parser.parse_args(argv)
if args.contains == "":
    parser.error("--contains không được rỗng")
```

Với chuỗi rỗng, `parser.error()` ghi cách dùng và lỗi trên stderr rồi kết thúc mã `2`; stdout rỗng, không đọc dòng nào và không in thống kê cuối luồng. Với `ERROR`, stdout có biểu diễn `"  ERROR A  \nERROR B"`; stderr là `"Đã đọc 4 dòng; khớp 2 dòng.\n"`, mã `0`. Kiểm tra trước vòng lặp tránh việc tiêu thụ stdin rồi mới phát hiện đối số sai; đây là thay đổi chính sách có chủ đích so với bản gốc cho phép chuỗi rỗng.

**Bài 3.** Một script dành cho thư mục thử:

```bash
#!/usr/bin/env bash
set -o pipefail
tmp=$(mktemp ./bao_cao.XXXXXX) || exit 1
trap 'rm -f -- "$tmp"' EXIT

if python loc_dong.py --contains ERROR khong_ton_tai.log | sort > "$tmp"; then
    mv -- "$tmp" bao_cao.txt || exit 1
else
    code=$?
    printf 'Không công bố báo cáo: pipeline lỗi, mã %s\n' "$code" >&2
    exit "$code"
fi
```

`mktemp` tạo tệp riêng trong cùng thư mục và `trap` dọn tệp đó khi script thoát bình thường. Trong tình huống đề bài, Python trả `1`, `sort` có thể trả `0` nhưng `pipefail` làm điều kiện thất bại; báo cáo cũ vẫn là `"BAN CU\n"`. Chỉ mã thành công mới mở đường thay báo cáo, thay vì coi tệp tạm rỗng là kết quả đúng. Nếu các lệnh phía sau cũng lỗi, mã pipeline tuân theo quy tắc lỗi ngoài cùng bên phải. Script không bảo đảm dọn tệp nếu bị cưỡng bức kết thúc bằng tín hiệu không thể bắt, cũng chưa thay thế kiểm tra chất lượng nội dung dành riêng cho sản phẩm.

**Bài 4.** Thêm `import json` ở đầu tệp. Trong nhánh `if needle in candidate:`, thay riêng dòng `sys.stdout.write(line)` bằng:

```python
json.dump(
    {"line_number": read_count, "text": line.removesuffix("\n")},
    sys.stdout,
    ensure_ascii=False,
)
sys.stdout.write("\n")
```

Giữ `matched_count += 1` sau đoạn xuất bản ghi như trong bản gốc. `read_count` tăng trước phép lọc nên số dòng không bị đánh lại từ đầu sau khi lọc. Với Python hỗ trợ `removesuffix()`, stdout là:

```json
{"line_number": 1, "text": "  ERROR \"hết chỗ\"  "}
{"line_number": 3, "text": "error cuối"}
```

Đây là JSON Lines, không phải một tài liệu JSON duy nhất. Mỗi dòng có xuống dòng kể cả khi dòng đầu vào cuối không có, vì giao thức đầu ra đã đổi sang bản ghi JSON Lines. stderr là `"Đã đọc 3 dòng; khớp 2 dòng.\n"`, mã `0` khi thành công. `json.dump()` xử lý dấu nháy an toàn hơn ghép chuỗi; `ensure_ascii=False` giữ tiếng Việt nên stdout vẫn phải có mã hóa phù hợp. Khi đọc/ghi lỗi, mã `1` của bộ lọc và `pipefail` giúp phát hiện lần chạy thất bại; các dòng JSON đã ghi có thể hợp lệ nhưng chưa đầy đủ, thậm chí bản ghi đang ghi có thể bị cắt. Chỉ công bố tệp tạm sau khi kiểm tra thành công, không dùng riêng khả năng phân tích vài dòng JSON làm bằng chứng đủ dữ liệu.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao stderr có nội dung chưa đủ để kết luận lệnh thất bại? Tín hiệu nào cần kiểm tra thêm?
2. Khi đọc bằng `readline()`, `"\n"` và `""` có ý nghĩa khác nhau thế nào? Vì sao điều này ảnh hưởng tới bộ lọc log?
3. Hai lệnh `python tool.py > all.log 2>&1` và `python tool.py 2>&1 > result.txt` khác nhau ở đâu?
4. `pipefail` có khiến các dòng đã ghi được hoàn tác khi lệnh phía trước lỗi không? Vì sao?
5. Vì sao `--encoding utf-8` trong ví dụ không đủ để cam kết toàn bộ pipeline dùng UTF-8?
6. Khi nối sang `head`, vì sao không thể kết luận chương trình luôn gặp `BrokenPipeError`? Nếu gặp thì có bắt buộc trả `0` không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. stderr có thể chỉ chứa tiến độ hoặc thống kê của lần chạy thành công. Cần kiểm tra mã thoát theo hợp đồng của lệnh và điều kiện đầy đủ của kết quả, không suy từ sự có mặt của một dòng log.
2. `"\n"` là một dòng trống đã đọc được; `""` là EOF khi dùng `readline()`. Nếu dừng ở dòng trống, bộ lọc sẽ bỏ sót các bản ghi hợp lệ xuất hiện sau nó.
3. Lệnh thứ nhất chuyển stdout vào `all.log` rồi sao chép đích đó sang stderr, nên cả hai cùng vào tệp. Lệnh thứ hai sao chép đích stdout ban đầu sang stderr trước, rồi mới chuyển riêng stdout vào `result.txt`; thứ tự trái sang phải quyết định kết quả.
4. Không. `pipefail` chỉ thay cách Bash tính mã thoát pipeline; dữ liệu đã ghi không tự biến mất. Tệp tạm và điều kiện công bố thành công là cơ chế riêng để tránh thay một báo cáo tốt bằng dữ liệu dở dang.
5. Đối số ấy chỉ cấu hình tệp do `open()` mở, trong khi stdin và stdout có cấu hình mã hóa riêng. Cần thống nhất giao thức byte của nguồn, cấu hình luồng chuẩn và bên nhận, chứ không chỉ sửa một đối số đọc tệp.
6. Với đầu vào nhỏ, Python có thể ghi xong trước khi `head` đóng pipe. Nếu pipe bị đóng, mã kết thúc phải theo ý nghĩa sản phẩm: bộ lọc mẫu chấp nhận người nhận dừng sớm, còn một tác vụ bắt buộc giao đủ báo cáo có thể coi đó là thất bại.

</details>

## Checklist trước khi xuất bản

- [ ] Công bố rõ dữ liệu stdout là văn bản theo dòng, JSON Lines hay một tài liệu JSON, không trộn các định dạng.
- [ ] Chuyển riêng stdout và stderr vào hai tệp; xác nhận banner, log và thống kê không lọt vào tệp kết quả.
- [ ] Thử stdin rỗng và dòng trắng giữa các bản ghi; xác nhận chỉ EOF kết thúc luồng.
- [ ] Thử dòng có khoảng trắng đầu/cuối và dòng cuối thiếu `\n`; xác nhận đúng quy tắc giữ nội dung đã công bố.
- [ ] Thử không có dòng khớp, chuỗi tìm kiếm rỗng và thiếu đối số; đối chiếu từng mã thoát với hợp đồng của phiên bản CLI đang dùng.
- [ ] Thử tệp không tồn tại và dữ liệu sai mã hóa; xác nhận stderr có lỗi, mã khác `0` và không công bố kết quả dở dang.
- [ ] Kiểm tra cấu hình mã hóa của cả nguồn, stdin, tệp tự mở, stdout và bên nhận với dữ liệu tiếng Việt.
- [ ] Bật và kiểm tra `pipefail` trong script Bash; xác nhận lệnh cuối thành công không che lỗi lệnh trước.
- [ ] Ghi tệp tạm riêng, kiểm tra điều kiện thành công rồi mới thay tệp đích; không đọc và chuyển hướng ghi cùng một tệp.
- [ ] Thử người nhận dừng sớm và người nhận chậm; xác nhận chính sách `BrokenPipeError`, độ trễ flush và bộ nhớ phù hợp.
- [ ] Kiểm tra chương trình không đóng stdin được cấp sẵn và không ghi dữ liệu nhạy cảm vào log vận hành.

## Tổng kết

Thiết kế CLI tốt bắt đầu từ một hợp đồng nhỏ nhưng chặt chẽ: stdin mang dữ liệu đầu vào, stdout chỉ mang kết quả, stderr giải thích điều đang xảy ra và mã thoát cho biết lần thực thi có đáp ứng hợp đồng hay không. Khi giữ được ranh giới đó, chương trình Python có thể kết hợp đáng tin cậy với các công cụ khác mà không cần biết toàn bộ hệ thống phía sau.

## Tài liệu tham khảo

- [Python Standard Library — sys](https://docs.python.org/3/library/sys.html): Tra cứu `stdin`, `stdout`, `stderr`, cấu hình mã hóa, buffering và lưu ý khi thay thế luồng chuẩn.
- [Python Standard Library — io](https://docs.python.org/3/library/io.html): Tra cứu khác biệt giữa I/O văn bản và nhị phân, hành vi đọc/ghi, flush và các lớp luồng.
- [Python Standard Library — argparse](https://docs.python.org/3/library/argparse.html): Tra cứu phân tích đối số, thông báo lỗi, `ArgumentParser.error()` và hành vi kết thúc khi đối số không hợp lệ.
- [GNU Bash Reference Manual](https://www.gnu.org/software/bash/manual/bash.html): Tra cứu các mục Pipelines và Redirections để kiểm chứng `pipefail`, thứ tự chuyển hướng và mã trạng thái pipeline.
- [Python Standard Library — json](https://docs.python.org/3/library/json.html): Tra cứu `dump()`, `ensure_ascii` và lý do nhiều lần tuần tự hóa không tự tạo thành một tài liệu JSON có cấu trúc chung.
