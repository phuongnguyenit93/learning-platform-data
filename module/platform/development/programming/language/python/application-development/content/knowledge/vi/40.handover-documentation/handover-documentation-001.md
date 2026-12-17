# Viết README với yêu cầu môi trường và lệnh chạy tối thiểu

> **Trọng tâm bài học:** Viết README nối được môi trường đích, vị trí làm việc, lệnh chạy tối thiểu và kết quả dự kiến để người nhận không phải tự đoán. **Nguyên tắc cốt lõi:** Mọi chỉ dẫn phải khớp mã nguồn được bàn giao; phân biệt điều suy ra từ mã với điều đã có bằng chứng thực thi, không thêm bước cài đặt hoặc dịch vụ không tồn tại.

## Mục tiêu học tập

- Phân biệt yêu cầu môi trường, khả năng tương thích dự kiến và môi trường đã kiểm thử khi viết README.
- Mô tả trình thông dịch, shell, thư mục hiện hành và phụ thuộc đủ để đối chiếu điều kiện ban đầu.
- Soạn lệnh chạy tối thiểu có điểm vào, tham số bắt buộc và dữ liệu tổng hợp cụ thể cho từng nhánh shell.
- Suy ra stdout, stderr và mã thoát dự kiến của nhánh thành công và lỗi đầu vào từ mã tham chiếu.
- Rà soát README để phát hiện bước cài thừa, tên lệnh chưa được tạo và khẳng định kiểm thử thiếu bằng chứng.

Một người nhận bàn giao mở mã nguồn Python, thấy dòng “chạy `python app.py`”, nhưng không biết dùng Python nào, phải đứng ở đâu hay kết quả đúng trông như thế nào. Chương trình có thể rất nhỏ mà việc tiếp nhận vẫn bị đình trệ.

Bài học này tập trung vào phần đầu tiên của tài liệu bàn giao: mô tả đủ môi trường và cung cấp đường chạy ngắn nhất đến một kết quả có thể nhận biết. Trong phạm vi phát triển ứng dụng Python, kỹ năng này áp dụng từ CLI đến ứng dụng có cơ sở dữ liệu, API và tác vụ nền. Ví dụ xuyên suốt chỉ là một CLI tổng hợp số lượng giả lập, không có dịch vụ ngoài, để tách rõ thông tin thật sự cần cho lần chạy đầu.

> **Phạm vi minh họa:** Mọi mã nguồn, câu lệnh và đầu ra dưới đây đều là ví dụ tĩnh do bài học xây dựng. Không có thao tác cài đặt hay thực thi chương trình trong bài. Các đầu ra mang nhãn **dự kiến**, được suy ra từ mã; không phải nhật ký chạy hoặc bằng chứng đã kiểm thử. Chỉ sử dụng dữ liệu tổng hợp, không dùng dữ liệu hay tài khoản thật.

## 1. README cần giúp người nhận bàn giao quyết định điều gì?

README là điểm bắt đầu, không phải bản chép lại toàn bộ thiết kế. GitHub mô tả README là nơi giới thiệu dự án, cách bắt đầu sử dụng và nơi tìm trợ giúp. Với một ứng dụng Python, nên tổ chức thông tin theo thứ tự người đọc cần ra quyết định. [GitHub Docs: About the repository README file](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-readmes).

Một README mở đầu tốt trả lời được:

1. **Ứng dụng làm gì?** Đầu vào và kết quả chính là gì, có nằm trong nhu cầu của người đọc không?
2. **Máy của tôi đã đủ điều kiện chưa?** Phiên bản Python, hệ điều hành, shell, thư viện và dịch vụ nào bắt buộc?
3. **Tôi phải bắt đầu ở đâu?** Đã có mã nguồn chưa, thư mục làm việc là gì, có bước chuẩn bị nào thật sự cần thiết?
4. **Lệnh nhỏ nhất là gì?** Một trường hợp cụ thể, có đủ tham số, không cần đoán chỗ điền.
5. **Làm sao biết đúng?** Nội dung đầu ra, mã thoát và tác động phụ được dự kiến như thế nào?
6. **Nếu không đúng thì xem gì trước?** Phân biệt sai môi trường, sai vị trí và sai dữ liệu thay vì thử sửa ngẫu nhiên.

Đừng đặt lịch sử kiến trúc dài trước lệnh đầu tiên. Với dự án lớn, README nên dẫn sang tài liệu chi tiết đã tồn tại. Không thêm liên kết giả chỉ để mục lục trông đầy đủ.

### Tối thiểu không đồng nghĩa với thiếu điều kiện

“Lệnh chạy tối thiểu” là lệnh ứng dụng ngắn nhất **sau khi các điều kiện tiên quyết đã được nêu và đáp ứng**. Một lệnh cần bí mật chưa được cấp, gói chưa được cài hoặc dữ liệu chưa được tạo không phải đường chạy tự chứa.

Ngược lại, một CLI chỉ dùng thư viện chuẩn không cần được bọc trong quy trình Docker, cơ sở dữ liệu và cài gói chỉ vì các dự án khác có những bước ấy. README cần phản ánh đúng ứng dụng đang bàn giao.

### Sơ đồ rà soát đường chạy đầu tiên

Sơ đồ là quy trình biên tập tĩnh, không phải luồng tự động cài đặt hay thực thi. Nhánh lỗi phải được tài liệu hóa cùng nhánh thành công để người nhận biết mình đang ở tầng lỗi nào.

```mermaid
flowchart TD
    A["Đọc mã nguồn được bàn giao"] --> B["Liệt kê môi trường và phụ thuộc thực sự"]
    B --> C["Ghi thư mục bắt đầu và chọn nhánh shell"]
    C --> D["Soạn lệnh đủ tham số với dữ liệu tổng hợp"]
    D --> E{"Đầu vào hợp lệ theo mã?"}
    E -->|Có| F["Mô tả stdout và mã thoát dự kiến 0"]
    E -->|Không| G["Mô tả stderr và mã thoát dự kiến 2"]
    F --> H["Gắn nhãn dự kiến và đối chiếu README với mã"]
    G --> H
    H --> I["Bàn giao tài liệu cùng giới hạn chưa kiểm thử"]
```

## 2. Viết yêu cầu môi trường sao cho có thể đối chiếu

### 2.1. Phân biệt yêu cầu, dự kiến tương thích và đã kiểm thử

Ba cách diễn đạt này có ý nghĩa khác nhau:

| Loại thông tin | Ý nghĩa | Cách viết phù hợp |
|---|---|---|
| Yêu cầu của dự án | Điều kiện mà hướng dẫn đang dựa vào | “Ví dụ chọn CPython 3.12.x làm môi trường đích” |
| Dự kiến tương thích | Suy luận từ thiết kế, chưa có bằng chứng chạy | “Cú pháp lệnh được trình bày cho bash/zsh và PowerShell; chưa thực thi đối chiếu” |
| Môi trường đã kiểm thử | Có kết quả thực tế gắn với một bản mã nguồn | Chỉ ghi phiên bản cụ thể và tham chiếu bằng chứng khi đã có |

Không đổi “chưa kiểm thử” thành “hỗ trợ mọi nền tảng” chỉ vì mã không nhập thư viện riêng của hệ điều hành. Cũng không dùng kết quả của bản cũ để khẳng định bản mới đã chạy thành công.

`3.12.x` trong bài là cách ghi họ phiên bản, không phải chuỗi để gõ vào câu lệnh. Đây là lựa chọn môi trường cho tình huống học tập, không phải khẳng định mã chỉ có thể chạy trên Python 3.12 hoặc Python 3.12 là phiên bản mới nhất.

### 2.2. Bảng môi trường của CLI mẫu

CLI giả lập mang tên `batch-total-demo`, nhận một danh sách số nguyên không âm rồi in số phần tử và tổng số đơn vị. Bảng sau là đặc tả của ví dụ, không phải kết quả khảo sát máy đang dùng:

| Thành phần | Yêu cầu hoặc giả định của ví dụ | Vì sao cần ghi |
|---|---|---|
| Trình thông dịch | CPython 3.12.x đã có sẵn | Tránh dùng nhầm họ phiên bản khác |
| Linux/macOS | Terminal bash hoặc zsh, có lệnh `python3.12` trỏ tới bản đích | Tên lệnh này không mặc nhiên có trên mọi máy |
| Windows | PowerShell, có Python Launcher `py` và CPython 3.12 đã đăng ký | Lệnh mẫu dùng bộ chọn `-3.12` |
| Thư viện ngoài | Không có; mã chỉ nhập `argparse` từ thư viện chuẩn | Không cần `pip`, tệp requirements hay tải gói |
| Mã nguồn | `batch_total.py` và `README.md` trong cùng thư mục dự án | Xác định tệp được gọi và vị trí tương đối |
| Quyền | Được đọc mã nguồn và chạy Python bằng tài khoản thường | Không cần quyền quản trị hoặc quyền ghi dữ liệu ứng dụng |
| Cấu hình | Không có biến môi trường riêng, `.env` hay khóa truy cập | Người đọc không phải đi tìm cấu hình bí mật |
| Dịch vụ ngoài | Không có cơ sở dữ liệu, API, hàng đợi hoặc máy chủ web | Không cần khởi động thành phần nền |
| Dữ liệu mẫu | Ba số tổng hợp `2 3 5`, biểu diễn đơn vị đếm | Không cần tệp tải về hay dữ liệu thực |
| Vòng đời | Chạy một lần, in kết quả rồi thoát | Không có cổng lắng nghe hoặc tiến trình cần dừng sau đó |

Theo tài liệu Python Launcher cho Windows, có thể chọn họ phiên bản bằng đối số dạng `-X.Y`. Vì vậy `py -3.12` trong bài là cách chọn runtime đã có, **không phải lệnh cài Python**. Nếu launcher không tồn tại, điều kiện của nhánh Windows chưa được đáp ứng. [Python 3.12: Python Launcher for Windows](https://docs.python.org/3.12/using/windows.html#python-launcher-for-windows).

### 2.3. Chọn một đường chính, ghi rõ đường thay thế

Đừng trộn `python`, `python3`, `py` và trình thông dịch trong `.venv` vào cùng một khối lệnh như thể chúng chắc chắn cùng trỏ tới một nơi. Ở ví dụ này:

- Đường POSIX chính dùng `python3.12`.
- Đường Windows chính dùng `py -3.12`.
- Nếu một tổ chức cung cấp Python bằng đường dẫn riêng, README thật phải thay tên lệnh bằng đường dẫn được xác nhận, không yêu cầu người đọc thử ngẫu nhiên.

Môi trường ảo không bắt buộc với CLI mẫu vì không có gói ngoài. Khi dự án khác đã có môi trường ảo được chuẩn bị đúng phiên bản, có thể gọi trực tiếp trình thông dịch của nó mà không cần kích hoạt. `.venv/bin/python` là đường dẫn thường gặp trên POSIX; trên Windows là `.venv\Scripts\python.exe`. Không bàn giao bằng cách sao chép nguyên thư mục `.venv` giữa các máy. [Python 3.12: venv](https://docs.python.org/3.12/library/venv.html#how-venvs-work).

## 3. Một lệnh chạy cần những mảnh thông tin nào?

Xét câu lệnh tĩnh dành cho POSIX:

```bash
python3.12 batch_total.py --units 2 3 5
```

| Mảnh thông tin | Trong ví dụ | Nếu không ghi rõ |
|---|---|---|
| Trình thông dịch | `python3.12` | Có thể gọi nhầm Python khác |
| Điểm vào | `batch_total.py` | Người đọc phải tìm tệp khởi động |
| Thư mục hiện hành | Thư mục chứa `batch_total.py` | Đường dẫn tương đối có thể không tìm thấy tệp |
| Tham số bắt buộc | `--units` | Lệnh không đủ đầu vào |
| Dữ liệu cụ thể | `2 3 5`, mỗi số là một đối số riêng | Không biết định dạng hay đơn vị |
| Tiêu chí thành công | Hai dòng kết quả và mã thoát `0` | Không biết “không có lỗi” có đủ hay không |

Ở đây dấu cách phân tách ba số. `--units "2 3 5"` lại truyền một chuỗi duy nhất, không phù hợp với bộ phân tích số nguyên của mã mẫu. Một ví dụ tốt giúp người đọc tránh khác biệt nhỏ nhưng quan trọng này.

Python hỗ trợ cả gọi tệp và `-m` để chạy mô-đun. Với `-m`, tên mô-đun không kèm đuôi `.py`; nếu gọi một package, package cần điểm vào thích hợp như `__main__.py`. CLI mẫu chỉ có một tệp, nên README dùng cách gọi tệp và không bịa thêm `python -m batch_total_demo`. [Python 3.12: Command line and environment](https://docs.python.org/3.12/using/cmdline.html#interface-options).

### Tách rõ lệnh với đầu ra

Không chép dấu nhắc `$` hay `PS>` vào khối lệnh cần sao chép. Không đặt dòng kết quả ngay trong cùng khối bash mà không phân biệt, vì người đọc có thể tưởng đó là lệnh kế tiếp.

Đặt đầu ra trong khối `text`, kèm nhãn “stdout dự kiến” hoặc “trích stderr dự kiến”. Nếu chỉ đưa một phần thông báo lỗi, hãy ghi đó là trích đoạn. Nếu chưa chạy, không ghi “kết quả đã xác nhận”.

## 4. Đặc tả và mã nguồn tham chiếu của tình huống

### 4.1. Cấu trúc giả định

Trong tình huống bàn giao, người nhận đã có bản mã nguồn do nhóm cung cấp. Không cần URL repository hay dịch vụ tải xuống để hiểu ví dụ.

```text
batch-total-demo/
├── README.md
└── batch_total.py
```

Cây thư mục trên mô tả dự án giả lập, không phải yêu cầu tạo thêm tệp trong kho tài liệu. `batch_total.py` có toàn bộ nội dung tham chiếu dưới đây; bài chỉ trình bày mã, không thực thi:

```python
import argparse


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="batch-total",
        description="Count entries and sum synthetic unit quantities.",
        allow_abbrev=False,
    )
    parser.add_argument(
        "--units",
        nargs="+",
        type=int,
        required=True,
        metavar="N",
        help="one or more non-negative integer quantities",
    )
    args = parser.parse_args()

    if any(value < 0 for value in args.units):
        parser.error("each value must be non-negative")

    print(f"entries={len(args.units)}")
    print(f"total_units={sum(args.units)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

### 4.2. Đọc hành vi trước khi mô tả nó

Từ mã tham chiếu có thể suy ra:

- `--units` bắt buộc và phải có ít nhất một giá trị do `required=True` và `nargs="+"`.
- `type=int` không chấp nhận số thập phân như `2.5` cho trường hợp mẫu.
- Giá trị `0` hợp lệ; số âm bị từ chối trước hai lệnh `print`.
- Với đầu vào `2 3 5`, số phần tử là `3`, tổng là `10` đơn vị, không phải `3` loại sản phẩm có tên hay `10` đơn hàng thật.
- Kết quả ứng dụng được in ra stdout. Mã không mở tệp dữ liệu, gửi yêu cầu mạng hoặc cập nhật cơ sở dữ liệu.
- `main()` trả `0` ở nhánh thành công. Lỗi đối số do parser xử lý dùng mã thoát `2`.

`argparse` tạo trợ giúp từ khai báo tham số; phương thức `parser.error()` ghi usage và thông báo lỗi ra stderr rồi kết thúc với mã `2`. Đây là cơ sở cho quy ước lỗi trong README mẫu. [Python 3.12: argparse](https://docs.python.org/3.12/library/argparse.html#exiting-methods).

Tên `batch-total` được gán cho `prog` để hiển thị trong trợ giúp và thông báo lỗi. Nó **không tạo** một chương trình cùng tên trong `PATH`. Vì ví dụ không đóng gói/cài đặt, lệnh được bàn giao vẫn là `python3.12 batch_total.py --units 2 3 5` hoặc nhánh Windows tương ứng.

## 5. Sản phẩm mẫu: README có thể đọc độc lập

Khối sau minh họa nội dung của `README.md` cho đúng dự án giả lập ở mục 4. Đây là một bản README hoàn chỉnh cho lần chạy đầu, không phải lệnh thực thi. Nhãn chưa kiểm thử được giữ ngay trong mẫu để khi tách khỏi bài học vẫn không gây hiểu lầm.

````markdown
# batch-total-demo

CLI học tập nhận các số nguyên không âm rồi in số phần tử và tổng số
đơn vị. Dữ liệu mẫu hoàn toàn tổng hợp; không kết nối hệ thống thật.

## Yêu cầu môi trường

- CPython 3.12.x đã có sẵn. Đây là môi trường đích của ví dụ.
- Linux/macOS: bash hoặc zsh, có lệnh `python3.12`.
- Windows: PowerShell, có Python Launcher `py` và CPython 3.12.
- Không có thư viện bên thứ ba. Không cần pip, Docker, cơ sở dữ liệu,
  máy chủ web, khóa API hay tệp `.env`.
- Tài khoản thường có quyền đọc mã nguồn và chạy Python.

Hai nhánh lệnh dưới đây là hướng dẫn minh họa, chưa được thực thi kiểm
thử trong tài liệu này. Đầu ra ghi là dự kiến, không phải log thực tế.

## Chuẩn bị

Bắt đầu khi đã nhận bản mã nguồn gồm `README.md` và `batch_total.py`
trong thư mục `batch-total-demo`. Mở terminal ngay tại thư mục này.
Không có bước cài gói, tạo dữ liệu hoặc cấu hình bổ sung.

Có thể đối chiếu phiên bản trước khi chạy bằng một trong hai lệnh
minh họa tương ứng với môi trường:

Linux/macOS:

```bash
python3.12 --version
```

Windows PowerShell:

```powershell
py -3.12 --version
```

Đầu ra phiên bản cần thuộc dạng `Python 3.12.<số bản vá>`.
`<số bản vá>` là ký hiệu mô tả, không phải chuỗi nguyên văn dự kiến.
Nếu không tìm thấy lệnh, chưa đáp ứng điều kiện của nhánh đang chọn.

## Chạy tối thiểu

Đứng ở thư mục chứa `batch_total.py`. Chọn đúng một nhánh:

Linux/macOS:

```bash
python3.12 batch_total.py --units 2 3 5
```

Windows PowerShell:

```powershell
py -3.12 batch_total.py --units 2 3 5
```

`--units` nhận ít nhất một số nguyên không âm. Mỗi số là một đối số
riêng, đơn vị là số lượng đếm. Không đặt cả danh sách trong một cặp
ngoặc kép.

Stdout dự kiến của cả hai nhánh:

```text
entries=3
total_units=10
```

Mã thoát dự kiến: `0`. Stderr dự kiến rỗng. Chương trình kết thúc ngay;
không có tiến trình nền cần dừng. Mã mẫu không ghi tệp dữ liệu hoặc
gửi dữ liệu ra mạng.

## Trợ giúp và lỗi đầu vào

Xem trợ giúp bằng một trong hai lệnh minh họa:

```bash
python3.12 batch_total.py --help
```

```powershell
py -3.12 batch_total.py --help
```

Dự kiến: stdout hiển thị usage và mô tả `--units`, mã thoát `0`.
Không dùng `python3.12 --help` thay thế vì đó là trợ giúp của Python.

Trường hợp lỗi minh họa, không thực thi:

```bash
python3.12 batch_total.py --units 2 -1 5
```

Trên Windows, thay phần `python3.12` bằng `py -3.12`.

Trích stderr dự kiến, không phải toàn bộ thông báo:

```text
batch-total: error: each value must be non-negative
```

Mã thoát dự kiến: `2`; stdout không có hai dòng kết quả.
Thiếu `--units`, thiếu giá trị hoặc truyền giá trị không phải số nguyên
cũng là lỗi sử dụng, nhưng có thông báo khác với trích đoạn trên.

## Khi không chạy được

- Không tìm thấy `python3.12` hoặc `py`: kiểm tra điều kiện môi trường
  tương ứng; không tự chuyển sang Python khác rồi coi là đã đúng.
- Python báo không mở được `batch_total.py`: kiểm tra thư mục hiện hành
  và tên tệp. Không cần nâng quyền quản trị để sửa sai đường dẫn.
- Mã thoát `2`: đọc stderr, sửa tham số theo trợ giúp; không cài thêm gói.
- Kết quả không như ví dụ: đối chiếu bản `batch_total.py` và ba đối số
  `2 3 5` trước khi thay đổi môi trường.

Nếu vẫn cần bàn giao lại cho người bảo trì, gửi hệ điều hành, shell,
phiên bản Python thực tế, bản mã nguồn đang dùng, lệnh đã nhập,
stdout/stderr và mã thoát. Ẩn tên tài khoản, đường dẫn riêng tư hay dữ
liệu nhạy cảm trước khi chia sẻ. Ví dụ này không cần bất kỳ bí mật nào.
````

### Vì sao mẫu không có bước cài đặt?

Trong tình huống này, yêu cầu là mã nguồn đã có và Python đã sẵn sàng. Thêm một lệnh cài đặt không cần thiết sẽ tạo thêm điều kiện mạng, quyền ghi và trạng thái máy mà không giúp hoàn thành nhiệm vụ. Ghi rõ “không có thư viện bên thứ ba” cũng là thông tin bàn giao có giá trị.

Ngược lại, nếu ứng dụng thật cần gói ngoài thì không được sao chép nguyên kết luận này. Cần mô tả quy trình chuẩn bị đúng với dự án đó và tách nó khỏi lệnh chạy ứng dụng.

### Giữ tiêu chí thành công đi cùng lệnh

Hai dòng kết quả trả lời hai câu hỏi khác nhau: đã nhận ba giá trị chưa, và tổng có đúng mười đơn vị chưa. Chỉ ghi “màn hình hiển thị kết quả” sẽ không phát hiện việc truyền thiếu một đối số. Chỉ ghi mã `0` cũng không giúp người tiếp nhận nhận ra ví dụ đầu vào đã bị sửa.

Mã thoát là thông tin riêng, không phải dòng ứng dụng tự in. Khi sau này có quyền thực thi xác minh, cách đọc mã phụ thuộc shell. Các cặp lệnh sau chỉ minh họa cú pháp; dòng thứ hai cần đặt ngay sau tiến trình Python, trước bất kỳ lệnh nào khác.

POSIX bash/zsh:

```bash
python3.12 batch_total.py --units 2 3 5
printf '%s\n' "$?"
```

Windows PowerShell:

```powershell
py -3.12 batch_total.py --units 2 3 5
$LASTEXITCODE
```

Dòng cuối dự kiến của mỗi đoạn là `0`, do shell hiển thị sau khi được hỏi. Không đưa dòng `0` ấy vào hợp đồng stdout của CLI. Hai biến `$?` và `$LASTEXITCODE` ở đây không phải hai cú pháp có thể hoán đổi giữa bash và PowerShell.
Định nghĩa tham số trạng thái được mô tả trong [Bash Reference Manual](https://www.gnu.org/software/bash//manual/bash.pdf#page=29), [zsh: Parameters Set By The Shell](https://zsh.sourceforge.io/Doc/Release/Parameters.html#Parameters-Set-By-The-Shell) và [Microsoft Learn: LASTEXITCODE](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_automatic_variables#lastexitcode).

### Phân tích thiết kế và nhánh biên của sản phẩm mẫu

Đầu vào bàn giao gồm hai tệp giả lập ở mục 4, CPython 3.12.x đã có sẵn và dữ liệu `2 3 5`. Sản phẩm đầu ra là toàn bộ README ở trên: từ mục đích, môi trường, chuẩn bị đến hai nhánh lệnh, kết quả dự kiến và cách chuyển thông tin cho người bảo trì. Không cần bổ sung tệp hoặc thao tác thực tế để đọc và đối chiếu sản phẩm này.

1. **Tách shell thay vì đoán tên Python:** bash/zsh dùng `python3.12`, PowerShell dùng `py -3.12`. Cách này giữ bộ chọn phiên bản và cách gọi đúng với giả định của từng nhánh, không khiến người đọc sao chép lẫn cú pháp.
2. **Công bố cả điều không cần:** không có gói ngoài, bí mật hay dịch vụ nền. Nhờ vậy “chuẩn bị” không biến thành việc cài công cụ thừa hoặc xin quyền không cần thiết; nguyên tắc này chỉ áp dụng cho đúng mã mẫu.
3. **Giữ hợp đồng quan sát gần lệnh:** stdout hai dòng, stderr rỗng và mã `0` cùng mô tả một nhánh thành công. Đặt chúng cạnh dữ liệu `2 3 5` giúp phát hiện sai tham số, thay vì chỉ nhìn thấy tiến trình không báo lỗi.
4. **Tách bằng chứng khỏi suy luận:** nhãn “dự kiến” đi cùng mẫu README để không bị mất khi sao chép riêng; chưa có vòng chạy nên không gán trạng thái đã kiểm thử cho bất kỳ nền tảng nào.

**Trường hợp biên:** với `--units 0`, mã vẫn nhận một phần tử, nên stdout dự kiến là `entries=1` và `total_units=0`, mã thoát `0`. Không được mô tả `0` như danh sách rỗng. **Ngoại lệ:** với `--units 2 -1 5`, bộ kiểm tra số âm từ chối trước khi in kết quả; README đã mô tả trích stderr dự kiến và mã `2`, không hướng dẫn cài lại Python để xử lý dữ liệu sai.

## Lỗi thường gặp và cách sửa

| Cách viết hoặc sắp xếp chưa đủ | Người nhận phải tự đoán | Nguyên nhân và hệ quả thực tế | Cách sửa trong phạm vi bài |
|---|---|---|---|
| “Cần Python 3” | Phiên bản nào là môi trường đích | Không chỉ rõ runtime nên người nhận có thể dùng bản khác với giả định của tài liệu | Nêu CPython 3.12.x và nhãn chưa kiểm thử |
| Một khối trộn `source`, `py` và cú pháp Windows | Đây là lệnh cho shell nào | Coi các shell là tương đương làm lệnh sao chép không dùng được ở nhánh đã chọn | Tách hai nhánh, mỗi nhánh có nhãn |
| “Chạy file chính” | Tệp nào, ở thư mục nào | Bỏ qua thư mục hiện hành khiến đường dẫn tương đối không tìm thấy tệp | Nêu `batch_total.py`, thư mục chứa tệp |
| Chỉ có `python3.12 batch_total.py` | Có tham số bắt buộc không | Không đối chiếu khai báo `required=True` nên parser dự kiến từ chối với mã `2` | Thêm `--units 2 3 5` đúng với mã |
| “Đã chạy thành công trên mọi máy” | Có bằng chứng nào không | Đánh đồng suy luận với thử nghiệm làm người nhận tin vào phạm vi hỗ trợ chưa được xác minh | Không khẳng định vượt quá dữ kiện hiện có; ghi môi trường đích và kết quả dự kiến |
| Đưa `entries=3` vào khối bash | Đây là lệnh hay kết quả | Trộn stdout với lệnh khiến người nhận sao chép sai và khó so sánh đầu ra | Tách khối `text`, gắn nhãn stdout dự kiến |
| Lệnh gọi `batch-total` vì help dùng tên đó | Tên này đã được cài vào PATH chưa | Nhầm `prog` với entry point nên shell có thể không tìm được chương trình | Dùng lệnh gọi tệp đúng với cách bàn giao |
| Yêu cầu cài `argparse` | Có thật cần tải gói ngoài không | Không nhận ra thư viện chuẩn tạo thêm tải gói, phụ thuộc mạng và trạng thái máy không cần thiết | Nêu thư viện chuẩn; không thêm bước cài |
| Đưa log lỗi có đường dẫn cá nhân | Thông tin riêng tư nào bị lộ | Chia sẻ nguyên log mà không rà soát có thể lộ tên tài khoản hoặc cấu trúc thư mục riêng | Dùng dữ liệu giả và che thông tin trước khi gửi |

Khi lỗi xuất hiện, nên đọc từ ngoài vào trong: shell có tìm thấy trình thông dịch không, Python có mở đúng tệp không, parser có chấp nhận đầu vào không, rồi mới xét kết quả nghiệp vụ. Cách phân tầng này tránh dùng biện pháp mạnh như cài lại môi trường hoặc nâng quyền cho một lỗi đường dẫn đơn giản.

Không tự sửa ứng dụng để khớp một README sai mà chưa xác định đâu là hành vi đã thống nhất. Khi đổi điểm vào, tham số hoặc tên đầu ra của ứng dụng, README cần được cập nhật cùng thay đổi ấy.

## 6. Giữ README nhất quán khi ứng dụng phát triển

Các lưu ý sau giúp áp dụng tư duy của ví dụ cho dự án thật, không biến bài này thành hướng dẫn triển khai một dịch vụ chưa được cung cấp.

### Khi thêm phụ thuộc và đóng gói

Với dự án đã đóng gói, cần đối chiếu README với metadata thật. PyPA mô tả `requires-python` cho ràng buộc phiên bản, `dependencies` cho phụ thuộc và `[project.scripts]` cho lệnh được tạo khi cài package. Một tên trong phần trợ giúp của parser không tương đương khai báo entry point. [PyPA: Writing your pyproject.toml](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/#dependencies-and-requirements).

Không viết README dựa vào danh sách gói tình cờ có trên máy một thành viên. Chọn một nguồn khai báo phụ thuộc chính thức của dự án và mô tả cách chuẩn bị tương ứng; tránh duy trì hai danh sách thủ công không có quy tắc đồng bộ. Tách nhu cầu để **chạy**, để **kiểm thử**, và để **đóng gói**. Người chỉ muốn chạy ví dụ không nên phải đoán có cần toàn bộ công cụ phát triển không.

Với CLI mẫu trong bài, không có `pyproject.toml`, requirements hay lệnh đã cài. Vì vậy không thêm hướng dẫn cài package từ tên dự án giả lập trên một kho công khai. Tên minh họa không chứng minh có một bản phát hành đáng tin cậy cùng tên.

### Khi thêm cấu hình hoặc dịch vụ ngoài

Nếu sau này ứng dụng có cơ sở dữ liệu, API, tác vụ nền, WSGI hoặc ASGI, phần yêu cầu môi trường phải chỉ rõ thành phần bắt buộc cho đường chạy được tài liệu hóa. Có thể dùng bảng thông tin sau làm khung thu thập, nhưng chỉ điền dữ kiện đã xác nhận:

| Nhóm thông tin | Điều cần công bố trong README thật |
|---|---|
| Cấu hình | Tên biến, bắt buộc hay tùy chọn, giá trị mặc định không nhạy cảm |
| Bí mật | Cách người có quyền nhận bí mật, không đưa giá trị thật vào tài liệu |
| Dịch vụ phụ thuộc | Vai trò, phiên bản đích và cách xác định đã sẵn sàng |
| Dữ liệu mẫu | Nguồn dữ liệu tổng hợp, cách tách khỏi dữ liệu thật |
| Điểm vào | CLI, tiến trình web hoặc worker nào thuộc lần chạy đầu |
| Kết quả | Đầu ra quan sát được và giới hạn của phép kiểm tra |
| Tác động phụ | Tạo/sửa dữ liệu ở đâu, có kết nối ngoài hay không |
| Vòng đời | Chạy xong tự thoát hay cần quy trình dừng có kiểm soát |

Một lần in đúng kết quả CLI không xác nhận kết nối cơ sở dữ liệu hay khả năng phục vụ HTTP. Tương tự, một lệnh khởi động cho phát triển không mặc nhiên là quy trình vận hành production. README nên nêu chính xác đường chạy nào đang được mô tả, thay vì làm người nhận suy rộng.

### Khi ghi nhận bằng chứng bàn giao

Nếu có một vòng chạy xác minh ở giai đoạn được phép thực thi, bằng chứng hữu ích cần gắn với bản mã nguồn cụ thể, môi trường thực tế, lệnh đã nhập và kết quả quan sát. Người viết có thể dựa vào đó để thay nhãn “dự kiến” bằng thông tin đã kiểm chứng cho đúng phạm vi. Bài học hiện tại không có vòng thực thi ấy nên không cung cấp ngày chạy giả, cấu hình máy giả hay tuyên bố PASS thời gian chạy.

## Bài thực hành

Tất cả bài thực hành dưới đây chỉ yêu cầu đọc mã và biên tập tài liệu tĩnh. Không cài gói, tạo môi trường hay chạy câu lệnh; mọi kết quả cần ghi rõ là dự kiến, suy ra từ mã tham chiếu ở mục 4.

### Bài 1. Ghi đủ điều kiện và một đường chạy

Đầu vào: người nhận dùng Linux, bash, đã có CPython 3.12 qua lệnh `python3.12`, đã nhận `batch_total.py` trong thư mục `batch-total-demo`; ứng dụng chỉ nhập `argparse`. Dữ liệu mẫu là `1 2`.

Đầu ra yêu cầu: một đoạn README có môi trường đích, phụ thuộc, thư mục bắt đầu, một lệnh chạy tối thiểu và stdout/mã thoát dự kiến. Không đưa lệnh cài đặt vào đoạn này.

### Bài 2. Phân loại kết quả và lỗi biên

Đầu vào: ba biến thể đối số độc lập `--units 0`, `--units 4 -2` và `--units 2.5`, cùng mã tham chiếu; chưa có bằng chứng thực thi.

Đầu ra yêu cầu: một bảng ba hàng nêu mỗi biến thể được chấp nhận hay bị từ chối, stdout ứng dụng dự kiến, vai trò của stderr, mã thoát dự kiến và nguyên nhân. Với thông báo lỗi chỉ cần mô tả loại lỗi, không bịa toàn bộ usage như log thật.

### Bài 3. Tách nhánh shell và sửa cách đọc mã thoát

Đầu vào: README nháp tuyên bố “dùng được trên mọi máy” và đưa cùng một khối cho cả bash lẫn PowerShell, gồm `python batch_total.py --units "1 2"` rồi `$?`. Thực tế tình huống chỉ quy định bash/zsh có `python3.12`, PowerShell có `py -3.12`, chưa thực thi nhánh nào.

Đầu ra yêu cầu: hai đoạn lệnh tĩnh có nhãn shell cho dữ liệu `1 2`, mỗi đoạn gồm lệnh ứng dụng và cách hỏi mã thoát đúng ngay sau đó. Viết riêng stdout dự kiến, phân biệt dòng mã thoát do shell hiển thị, và thay tuyên bố phạm vi bằng câu đúng với bằng chứng hiện có.

### Bài 4. Biên tập tổng hợp README bàn giao

Bạn nhận README nháp sau, cùng toàn bộ mã `batch_total.py` ở mục 4:

```text
# Batch Total
Cần Python. Cài thư viện rồi chạy batch-total.
Nhập vài số, màn hình sẽ hiện kết quả đúng.
```

Chỉ đọc và biên tập tài liệu, không cài gói, không tạo môi trường, không chạy lệnh. Hãy:

1. Chỉ ra ít nhất năm thông tin còn thiếu hoặc gây hiểu nhầm.
2. Viết lại đoạn yêu cầu môi trường và lệnh chạy tối thiểu cho **một** nhánh shell đã chọn.
3. Ghi đầu ra và mã thoát dự kiến với dữ liệu `0 4 6`. Giải thích vì sao `0` vẫn được tính là một phần tử.
4. Mô tả trường hợp `--units 4 -2` mà không dùng đầu ra lỗi như thể đã quan sát thật.
5. Nêu một khẳng định bạn không được đưa vào README do chưa có bằng chứng.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án cho Bài 1–4</summary>

**Bài 1.** Đoạn README có thể viết: “Môi trường đích: Linux, bash, CPython 3.12.x đã có sẵn qua `python3.12`. Mã chỉ dùng `argparse` thuộc thư viện chuẩn, không cần gói ngoài. Mở terminal tại `batch-total-demo`, nơi chứa `batch_total.py`. Lệnh minh họa chưa thực thi: `python3.12 batch_total.py --units 1 2`.” Stdout dự kiến là hai dòng `entries=2` và `total_units=3`; stderr dự kiến rỗng, mã thoát `0`. Hai số nguyên không âm đáp ứng parser nên nhánh in kết quả được chọn; không có cơ sở thêm bước cài gói.

**Bài 2.** Mỗi hàng là một trường hợp độc lập, không ghép thành một lần chạy:

| Đối số | Quyết định từ mã | Stdout ứng dụng dự kiến | Stderr dự kiến | Mã thoát dự kiến | Vì sao |
|---|---|---|---|---|---|
| `--units 0` | Chấp nhận | Hai dòng `entries=1`, `total_units=0` | Rỗng | `0` | `0` là số nguyên không âm và vẫn là một phần tử |
| `--units 4 -2` | Từ chối | Không có hai dòng kết quả | Usage và lỗi giá trị phải không âm | `2` | Điều kiện `any(value < 0 for value in args.units)` dẫn đến `parser.error()` trước hai lệnh in |
| `--units 2.5` | Từ chối | Không có hai dòng kết quả | Usage và lỗi chuyển đối số sang số nguyên | `2` | `type=int` không chấp nhận chuỗi thập phân này khi phân tích đối số |

Đây là suy luận tĩnh về hành vi, không phải log lỗi đã thu được.

**Bài 3.** Bỏ ngoặc kép quanh cả danh sách để truyền hai đối số riêng; chọn rõ trình thông dịch và cú pháp của từng shell. Các đoạn sau chỉ minh họa, chưa thực thi.

Bash/zsh, tại thư mục chứa mã:

```bash
python3.12 batch_total.py --units 1 2
printf '%s\n' "$?"
```

PowerShell, tại thư mục chứa mã:

```powershell
py -3.12 batch_total.py --units 1 2
$LASTEXITCODE
```

Stdout ứng dụng dự kiến là `entries=2` và `total_units=3` trên hai dòng. Mã thoát dự kiến là `0`; dòng `0` sau đó do shell hiển thị khi được hỏi, không thuộc stdout của ứng dụng. Dùng câu “Môi trường đích và cú pháp lệnh được mô tả cho hai nhánh trên; chưa thực thi đối chiếu”, vì việc có cú pháp minh họa không chứng minh tương thích trên mọi máy.

**Bài 4.** Gợi ý tự đối chiếu cho năm yêu cầu của đề tổng hợp:

Các vấn đề có thể tìm thấy gồm: thiếu phiên bản Python, không biết shell, thiếu thư mục hiện hành, bịa nhu cầu cài thư viện, nhầm `prog` với lệnh đã cài, không có tham số bắt buộc, không có dữ liệu cụ thể, không có tiêu chí thành công và không có nhãn chưa kiểm thử.

Ví dụ phần sửa dành cho bash/zsh:

```markdown
Môi trường đích: CPython 3.12.x đã có sẵn và được gọi bằng
`python3.12` trong bash/zsh. Không có thư viện bên thứ ba.
Mở terminal tại thư mục chứa `batch_total.py`. Lệnh minh họa chưa được
thực thi: `python3.12 batch_total.py --units 0 4 6`.
```

Stdout dự kiến, suy ra từ mã:

```text
entries=3
total_units=10
```

Mã thoát dự kiến là `0`. Danh sách vẫn chứa ba phần tử; giá trị `0` làm tổng tăng thêm không đơn vị nhưng không làm phần tử biến mất.

Với `--units 4 -2`, điều kiện có số âm đúng nên nhánh `parser.error()` được chọn trước hai lệnh in kết quả. Dự kiến mã thoát `2`, stderr có thông báo về giá trị không âm, stdout không có kết quả tổng. Không mô tả đây là một “lần chạy thất bại đã xác nhận”.

Một ví dụ về khẳng định không hợp lệ là “đã kiểm thử thành công trên Windows và macOS”. Trong tình huống này chỉ có mã và tài liệu tĩnh, chưa có bằng chứng thực thi trên hai hệ điều hành ấy.

</details>

## Câu hỏi tự kiểm tra

1. “Môi trường đích là CPython 3.12.x” có đồng nghĩa “đã kiểm thử trên mọi bản vá 3.12” không? Vì sao?
2. Vì sao đặt `prog="batch-total"` không đủ để README dùng lệnh `batch-total`?
3. Thư mục hiện hành ảnh hưởng gì khi lệnh gọi `batch_total.py` bằng đường dẫn tương đối?
4. Vì sao không dùng riêng mã thoát `0` thay toàn bộ tiêu chí thành công của ví dụ?
5. Nếu shell không tìm thấy `python3.12`, có nên bắt đầu bằng việc sửa đối số `--units` không?
6. Khi ứng dụng thật thêm một gói ngoài hoặc cơ sở dữ liệu, phần nào của README mẫu không được giữ nguyên mà không kiểm tra lại?

<details>
<summary>Mở đáp án câu hỏi tự kiểm tra 1–6</summary>

1. Không. Môi trường đích là điều kiện hướng dẫn dựa vào; kiểm thử cần bằng chứng thực thi gắn với bản mã nguồn và phiên bản cụ thể. Ký hiệu `x` không đại diện cho một tập kết quả thử nghiệm.
2. `prog` chỉ đổi tên hiển thị trong trợ giúp và lỗi của parser, không tạo lệnh trong `PATH`. Ví dụ không có bước đóng gói/cài entry point nên cần gọi đúng tệp bằng Python.
3. Python tìm tệp theo thư mục làm việc khi dùng đường dẫn tương đối. Đứng sai chỗ có thể gây lỗi không mở được tệp trước cả bước phân tích `--units`, vì vậy README phải nêu vị trí bắt đầu.
4. Mã `0` thể hiện nhánh kết thúc thành công, nhưng không đủ cho người đọc nhận ra đã truyền thiếu một số hoặc dùng khác dữ liệu mẫu. Đối chiếu thêm `entries=3` và `total_units=10` mới khớp trường hợp `2 3 5` được mô tả.
5. Không. Đây là lỗi ở tầng shell tìm trình thông dịch, nên mã ứng dụng chưa được gọi. Cần đối chiếu điều kiện runtime của nhánh POSIX trước, không sửa dữ liệu hay cài thư viện theo phỏng đoán.
6. Phải rà lại yêu cầu phụ thuộc, chuẩn bị, cấu hình, dịch vụ, tác động phụ và tiêu chí sẵn sàng của đường chạy. Các câu “không cần gói ngoài”, “không có dịch vụ” hoặc “không cần cấu hình” chỉ đúng với CLI mẫu; giữ chúng nguyên trạng sẽ giấu điều kiện bắt buộc của ứng dụng mới.

</details>

## Checklist trước khi xuất bản

- [ ] Mục đích README nêu rõ CLI nhận số nguyên không âm và chỉ dùng dữ liệu tổng hợp.
- [ ] Môi trường đích ghi CPython 3.12.x, shell và tên lệnh tương ứng; không gắn nhãn đã kiểm thử khi chưa có bằng chứng.
- [ ] Phần chuẩn bị nêu đã nhận `README.md`, `batch_total.py` và phải đứng tại thư mục chứa tệp.
- [ ] Phụ thuộc, cấu hình và dịch vụ ngoài phản ánh đúng mã; không thêm pip, Docker, quyền quản trị hoặc bí mật không cần thiết.
- [ ] Mỗi nhánh shell có lệnh đủ `--units` và bộ số mẫu cụ thể, không trộn cú pháp POSIX với PowerShell.
- [ ] Lệnh và stdout được tách thành khối khác nhau; không có dấu nhắc shell bị đưa vào lệnh sao chép.
- [ ] Stdout, stderr và mã thoát dự kiến đều được mô tả; dòng do shell hiển thị không bị tính vào stdout của CLI.
- [ ] Tài liệu giữ giá trị `0` là hợp lệ và mô tả số âm, thiếu tham số, sai kiểu dữ liệu như các lỗi đầu vào, không phải lỗi cài đặt.
- [ ] Tên hiển thị `batch-total` không bị nhầm với một entry point đã cài; lệnh chạy khớp tệp tham chiếu.
- [ ] Phần xử lý sự cố tách lỗi tìm Python, lỗi đường dẫn và lỗi parser, đồng thời yêu cầu che thông tin riêng tư khi chia sẻ.
- [ ] Mọi tuyên bố kết quả còn giữ nhãn dự kiến trong tình huống tĩnh; không thêm ngày chạy, log hoặc phạm vi hỗ trợ bịa đặt.

## 7. Điểm chốt của tài liệu bàn giao

Một README đủ dùng cho lần tiếp nhận đầu tiên cần nối được chuỗi: **mục đích → điều kiện môi trường → vị trí bắt đầu → lệnh cụ thể → kết quả nhận biết → hướng xử lý lỗi ban đầu**.

Với CLI mẫu, chuỗi ấy chỉ cần Python đúng họ phiên bản, đúng tệp, đúng thư mục và một bộ đối số tổng hợp. Không thêm bước cài đặt hoặc dịch vụ không tồn tại. Khi dự án lớn lên, bổ sung điều kiện thật vào cùng chuỗi, giữ ranh giới rõ giữa điều đã biết từ mã, điều dự kiến và điều đã được thực thi xác minh.

## Tài liệu tham khảo

- [GitHub Docs: About the repository README file](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-readmes) — Tra cứu vai trò của README, thông tin bắt đầu sử dụng và hướng tìm trợ giúp khi bàn giao repository.
- [Python 3.12: Command line and environment](https://docs.python.org/3.12/using/cmdline.html#interface-options) — Đối chiếu cách gọi tệp với `-m`, tránh mô tả sai điểm vào của ứng dụng.
- [Python 3.12: argparse](https://docs.python.org/3.12/library/argparse.html#exiting-methods) — Tra cứu hành vi lỗi, kênh stderr và mã thoát để viết tiêu chí dự kiến khớp parser.
- [Python 3.12: venv](https://docs.python.org/3.12/library/venv.html#how-venvs-work) — Tra cứu cách môi trường ảo hoạt động và giới hạn di chuyển môi trường khi viết yêu cầu chuẩn bị.
- [PyPA: Writing your pyproject.toml](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/#dependencies-and-requirements) — Tra cứu khai báo phiên bản Python, phụ thuộc và scripts khi mở rộng README cho dự án đã đóng gói; không áp thêm quy trình ấy cho CLI mẫu.
