# Tạo, kích hoạt, tái tạo và loại bỏ môi trường ảo với venv

> **Trọng tâm bài học:** Quản lý trọn vòng đời `venv`, từ chọn Python nền đến kiểm chứng khả năng dựng lại và xóa đúng môi trường. **Nguyên tắc cốt lõi:** Chọn môi trường bằng trình thông dịch thực thi, không chỉ bằng dấu nhắc đã kích hoạt; giữ mã nguồn, cấu hình và dữ liệu có giá trị bên ngoài thư mục môi trường.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Chọn trình thông dịch trước khi tạo môi trường.
- Giải thích vì sao kích hoạt không phải điều kiện bắt buộc để dùng môi trường.
- Xác minh Python và pip đang thuộc cùng một môi trường.
- Ghi lại phụ thuộc, dựng lại môi trường và kiểm tra ứng dụng sau khi dựng.
- Loại bỏ môi trường mà không làm mất mã nguồn hoặc dữ liệu ứng dụng.

Một ứng dụng Python không chỉ gồm mã nguồn. Nó còn phụ thuộc vào phiên bản trình thông dịch, thư viện đã cài và cách tiến trình được khởi động. Nếu một công cụ dòng lệnh cần phiên bản thư viện khác với dịch vụ web đang chạy trên cùng máy, cài mọi thứ vào Python dùng chung sẽ khiến hai ứng dụng dễ ảnh hưởng lẫn nhau.

`venv` giải quyết phần cô lập các gói Python: mỗi dự án có một môi trường riêng, gắn với một trình thông dịch nền và một nơi cài thư viện riêng. Bài này đi qua trọn vòng đời môi trường: tạo đúng, sử dụng đúng, tái tạo từ dữ liệu đã lưu và loại bỏ khi không còn cần.

### Điều kiện thực hành

Các lệnh thực hành dùng Bash hoặc Zsh trên Linux/macOS. Giả sử `python3` đã có sẵn và hỗ trợ `venv`; máy cần truy cập nguồn phân phối gói khi cài thư viện. Nếu máy dùng một tên lệnh khác để gọi Python 3, hãy thay `python3` bằng lệnh đã được kiểm tra trên máy đó. Không mặc định rằng mọi lệnh mang tên `python` đều trỏ tới cùng một bản Python.

## 1. venv cô lập điều gì?

Khi chạy:

```bash
python3 -m venv .venv
```

Python đang được gọi sẽ tạo môi trường tại thư mục `.venv`. Tên `.venv` là quy ước phổ biến, không phải tên bắt buộc. Quan hệ quan trọng là:

```text
Trình thông dịch nền được chọn
            |
            | python3 -m venv .venv
            v
Dự án
├── app.py                  mã nguồn của ứng dụng
├── requirements.txt        dữ liệu để cài lại phụ thuộc
└── .venv/                  môi trường có thể bỏ và dựng lại
    ├── pyvenv.cfg          cấu hình liên hệ với Python nền
    ├── bin/               Python, pip và script kích hoạt
    └── lib/               nơi chứa các gói của môi trường
```

Đây là sơ đồ khái niệm; cấu trúc chi tiết có thể khác tùy nền tảng và bản Python. Tệp thực thi của môi trường có thể là bản sao hoặc liên kết tới trình thông dịch nền. Vì vậy, không nên xem `.venv` là một bản Python hoàn toàn độc lập với hệ thống.

Mặc định, môi trường không sử dụng các gói bên thứ ba trong `site-packages` của Python nền. Khi cài thư viện bằng Python của môi trường, thư viện được đặt vào môi trường đó, không phải nơi cài dùng chung của hệ thống.

| Thành phần | Môi trường ảo có tự cô lập không? | Hệ quả thực tế |
|---|---|---|
| Các gói Python được cài vào môi trường | Có, theo mặc định | Hai dự án có thể dùng hai phiên bản thư viện khác nhau |
| Mã nguồn trong thư mục dự án | Không | Xóa môi trường không được đồng nghĩa với xóa dự án |
| Cơ sở dữ liệu, biến môi trường, tệp bí mật | Không | Vẫn phải cấu hình, bảo vệ và sao lưu riêng |
| Thư viện hệ điều hành, trình biên dịch, dịch vụ bên ngoài | Không | Cài gói Python có thể vẫn cần thành phần của hệ thống |
| Quyền truy cập tệp, mạng, tiến trình | Không | `venv` không phải ranh giới an toàn cho mã không đáng tin |

Với ứng dụng web, môi trường có thể chứa framework, trình điều khiển cơ sở dữ liệu và máy chủ WSGI/ASGI. Với tác vụ nền, nó có thể chứa thư viện hàng đợi và xử lý dữ liệu. Cơ chế môi trường không thay đổi theo loại ứng dụng; điều quan trọng vẫn là khởi động từng tiến trình bằng đúng Python.

## 2. Chọn Python trước, tạo môi trường sau

### Kiểm tra trình thông dịch nền

Tại terminal, chạy:

```bash
python3 --version
python3 -c 'import sys; print(sys.executable)'
```

Lệnh đầu cho biết phiên bản; lệnh sau cho biết đường dẫn trình thông dịch thực sự được gọi. Đây là hai thông tin khác nhau: hai chương trình có thể cùng báo một phiên bản nhưng được cài ở hai vị trí khác nhau.

Nếu dự án yêu cầu một bản Python cụ thể, hãy dùng đúng chương trình đó để tạo môi trường. Ví dụ dưới đây chỉ áp dụng khi máy đã cài lệnh `python3.12` và dự án chọn Python 3.12:

```bash
python3.12 --version
python3.12 -m venv .venv
```

`venv` không tự tải Python 3.12 và cũng không biến Python 3.11 thành Python 3.12. Nó tạo môi trường dựa trên trình thông dịch đang thực thi `-m venv`.

Nếu đang đứng trong một môi trường khác, nên thoát môi trường đó trước khi tạo môi trường mới, hoặc chỉ rõ đường dẫn tuyệt đối tới Python nền mong muốn. Làm như vậy giúp tránh chọn nhầm trình thông dịch từ `PATH`.

### Tạo trong thư mục dự án

Bắt đầu một dự án thực hành:

```bash
mkdir venv-lab
cd venv-lab
python3 -m venv .venv
```

Chỉ chạy chuỗi lệnh này khi bạn thực sự muốn tạo một thư mục dự án mới. Với dự án có sẵn, chuyển vào đúng thư mục của nó rồi chỉ chạy lệnh tạo môi trường. Không chạy lặp một cách máy móc trên một `.venv` đang dùng; nếu cần dựng lại sạch, thực hiện quy trình tái tạo ở phần sau.

Trong cách tạo mặc định thông thường, Python dùng `ensurepip` để khởi tạo pip bên trong môi trường. Một số bản phân phối hệ điều hành tách hỗ trợ `venv` hoặc `ensurepip` thành gói bổ sung. Nếu tạo thất bại vì thiếu thành phần này, cần bổ sung thành phần tương ứng với chính bản Python đang dùng theo cách quản lý phần mềm của hệ điều hành; không giải quyết bằng việc cài thư viện ứng dụng vào Python hệ thống.

Đừng giả định mọi bản Python đều cung cấp sẵn cùng tập công cụ đóng gói trong môi trường mới. Nếu ứng dụng cần một công cụ xây dựng cụ thể, hãy khai báo và cài nó rõ ràng.

## 3. Kích hoạt, xác minh và thoát môi trường

### Kích hoạt trong terminal hiện tại

Với Bash hoặc Zsh:

```bash
source .venv/bin/activate
```

Có thể dùng cú pháp dấu chấm tương đương trong shell phù hợp:

```bash
. .venv/bin/activate
```

Kích hoạt chủ yếu đưa thư mục chứa các lệnh của môi trường lên trước trong `PATH`, đặt một số biến shell và thường thay đổi dấu nhắc. Sau đó, lệnh `python` thông thường sẽ tìm thấy Python của `.venv` trước.

Việc này chỉ ảnh hưởng shell hiện tại và các tiến trình con nhận môi trường từ shell đó. Nó không đổi Python cho mọi terminal, không đổi thiết lập của IDE và không tự sửa cấu hình của một dịch vụ đang chạy.

`activate` phải được nạp vào shell hiện tại. Chạy nó như một script trong shell con không thiết lập lại shell cha cho các lệnh tiếp theo. Nếu dùng Fish hoặc một shell khác, cần chọn script kích hoạt tương ứng do `venv` tạo, thay vì sao chép nguyên lệnh của Bash.

### Không chỉ nhìn dấu nhắc

Dấu nhắc có thêm `(.venv)` là tín hiệu tiện lợi, chưa phải bằng chứng đủ. Kiểm tra bằng chính Python:

```bash
python -c 'import sys; print("executable:", sys.executable); print("prefix:", sys.prefix); print("base:", sys.base_prefix); print("in_venv:", sys.prefix != sys.base_prefix)'
python -m pip --version
```

Cần đối chiếu:

- `sys.executable` phải dẫn tới Python bên trong `.venv` của dự án này.
- Với môi trường tạo bằng `venv`, `sys.prefix` khác `sys.base_prefix` cho biết Python đang chạy trong môi trường ảo.
- Đường dẫn pip được in ra phải thuộc môi trường đang sử dụng.

Chỉ thấy `in_venv: True` vẫn chưa đủ để biết đó là môi trường của dự án nào. Hãy xem cả đường dẫn. Bạn có thể đang vô tình dùng `.venv` của một dự án khác.

Nếu shell có alias, hàm hoặc cấu hình ghi đè lệnh `python`, kích hoạt có thể không đưa tới chương trình bạn mong đợi. Khi đó, gọi trực tiếp đường dẫn Python của môi trường là cách xác định rõ nhất.

### Thoát môi trường

Khi đã kích hoạt và muốn quay lại trạng thái shell trước đó:

```bash
deactivate
```

`deactivate` khôi phục các thay đổi mà script kích hoạt quản lý. Nó không xóa `.venv`, không gỡ thư viện và không dừng ứng dụng đã được khởi chạy. Đóng terminal cũng không xóa môi trường trên đĩa.

Một terminal mới không tự dùng môi trường vừa kích hoạt ở terminal cũ, trừ khi có công cụ khác chủ động cấu hình điều đó.

## 4. Dùng môi trường mà không cần kích hoạt

Kích hoạt là một tiện ích tương tác, không phải thao tác “bật” môi trường trên toàn máy. Bạn có thể gọi Python của môi trường trực tiếp:

```bash
./.venv/bin/python --version
./.venv/bin/python -m pip --version
./.venv/bin/python app.py
```

Lệnh cuối giả định dự án đã có `app.py`. Dù terminal chưa kích hoạt môi trường, chương trình này vẫn chạy bằng Python của `.venv`.

Cách gọi trực tiếp đặc biệt hữu ích khi:

- Chạy kiểm thử trong hệ thống tích hợp liên tục.
- Khởi động dịch vụ web hoặc tiến trình xử lý tác vụ nền.
- Viết tác vụ định kỳ không có terminal tương tác.
- Cần tránh nhầm lẫn do `PATH`, alias hoặc nhiều môi trường đang tồn tại.

Trong cấu hình dịch vụ, ưu tiên đường dẫn tuyệt đối tới Python và đặt rõ thư mục làm việc. Ví dụ hình thức của một lệnh khởi chạy là:

```text
/duong-dan-du-an/.venv/bin/python -m ten_goi_ung_dung
```

Đây là mẫu cần thay bằng đường dẫn và tên gói thực, không phải lệnh có thể chạy nguyên văn. Nếu ứng dụng đọc cấu hình hoặc dữ liệu qua đường dẫn tương đối, việc chọn đúng Python không thay thế cho việc chọn đúng thư mục làm việc.

## 5. Cài phụ thuộc vào đúng nơi

Sau khi kích hoạt, nên dùng:

```bash
python -m pip install rich
```

`python -m pip` yêu cầu chính Python đang được chọn chạy mô-đun pip. Cách này làm mối liên hệ giữa trình thông dịch và nơi cài rõ ràng hơn so với một lệnh `pip` không biết đang thuộc bản Python nào.

Nếu không kích hoạt:

```bash
./.venv/bin/python -m pip install rich
```

Hai lệnh là hai cách thay thế để cài vào cùng môi trường; không cần chạy cả hai. Việc cài gói cần nguồn gói phù hợp và có thể bị giới hạn bởi mạng, proxy hoặc chính sách của tổ chức.

Không dùng `sudo pip install` như một cách chữa lỗi quyền trong dự án. Trong một môi trường do bạn tạo ở vị trí có quyền ghi, việc cài gói ứng dụng không cần quyền quản trị. Cũng không thêm `--user` để né lỗi trong một `venv` thông thường: mục tiêu là cài vào môi trường dự án, không sang nơi cài gói của tài khoản người dùng.

Kiểm tra sau khi cài:

```bash
python -m pip show rich
python -m pip check
python -c 'import rich; print(rich.__file__)'
```

- `pip show` cho biết thông tin và nơi cài gói.
- `pip check` tìm các phụ thuộc đã khai báo bị thiếu hoặc không tương thích.
- `rich.__file__` cho thấy bản mô-đun thực sự được nhập.

`pip check` thành công không chứng minh ứng dụng hoạt động đúng. Kiểm thử vẫn phải kiểm tra hành vi thực tế. Ngoài ra, tệp trong dự án có tên trùng thư viện, chẳng hạn `rich.py`, có thể che khuất gói đã cài. Khi kết quả nhập mô-đun bất thường, xem đường dẫn thay vì cài lại liên tục.

## 6. Ví dụ hoàn chỉnh: ứng dụng dòng lệnh có thể dựng lại

**Bối cảnh và đầu vào:** Nhóm cần bàn giao công cụ chào người dùng cho một máy phát triển khác. Dự án thực hành `venv-lab` đã có `.venv` tạo bằng Python nền được kiểm tra ở mục 2; chưa có `app.py` hay `requirements.txt` cần bảo toàn. Công cụ nhận đối số `--name`, dùng `argparse` để đọc tham số và `rich` để hiển thị. Máy được phép truy cập nguồn gói, còn phiên bản cụ thể của các gói sẽ được lấy từ môi trường thực tế, không giả định sẵn.

**Sản phẩm đầu ra:** `app.py` chạy được, `requirements.txt` chứa bản chụp phụ thuộc và môi trường thử dựng lại chạy cùng mã nguồn. Kết quả chuẩn khi truyền `--name "An"` là `Xin chào, An`; khi không truyền tên là `Xin chào, bạn`. Mã nguồn và tệp yêu cầu nằm ngoài `.venv` để vẫn còn sau khi bỏ môi trường.

Tiếp tục trong thư mục `venv-lab` và môi trường vừa tạo. Nếu đã thoát môi trường, kích hoạt lại:

```bash
source .venv/bin/activate
python -m pip install rich
```

Tạo tệp `app.py` bằng trình soạn thảo, đặt nó ở thư mục dự án, không đặt trong `.venv`:

```python
import argparse

from rich.console import Console


def main() -> None:
    parser = argparse.ArgumentParser(description="Chào người dùng từ ứng dụng Python")
    parser.add_argument("--name", default="bạn")
    args = parser.parse_args()

    console = Console()
    console.print("Xin chào, ", style="green", end="")
    console.print(args.name, markup=False, highlight=False)


if __name__ == "__main__":
    main()
```

`argparse` thuộc thư viện chuẩn, còn `rich` là phụ thuộc bên ngoài cần được cài. Tham số tên được in như văn bản, không được diễn giải thành cú pháp đánh dấu của thư viện.

Chạy ứng dụng:

```bash
python app.py --name "An"
```

Kết quả cần có lời chào `Xin chào, An`; cách hiển thị màu phụ thuộc terminal. Sau đó gọi trực tiếp Python của môi trường để kiểm tra cách dùng không phụ thuộc kích hoạt:

```bash
deactivate
./.venv/bin/python app.py --name "An"
```

Ứng dụng vẫn phải chạy. Đây là bằng chứng rằng môi trường được chọn bằng trình thông dịch thực thi, không phải bằng sự tồn tại của dấu `(.venv)` trên terminal.

### Ghi lại trạng thái phụ thuộc

Với dự án thực hành mới chưa có tệp yêu cầu phụ thuộc, ghi lại các gói đã cài:

```bash
./.venv/bin/python -m pip freeze > requirements.txt
```

`>` ghi đè tệp đích. Trong dự án có sẵn, không ghi đè một `requirements.txt` đang được duy trì mà chưa xem và hiểu nội dung của nó.

Mở `requirements.txt`. Bạn sẽ thấy `rich` và có thể có các phụ thuộc gián tiếp của nó, thường kèm phiên bản cụ thể. Không chép một danh sách phiên bản từ ví dụ bất kỳ rồi giả định nó chính là kết quả trên máy mình.

Theo tài liệu [`pip freeze`](https://pip.pypa.io/en/stable/cli/pip_freeze/), đầu ra mặc định bỏ qua một số công cụ bootstrap tùy phiên bản Python; đây là danh sách gói đã cài được xuất ra, không phải kết quả tính toán tệp khóa. Vì vậy không coi tệp này là bản ghi đầy đủ mọi công cụ trong môi trường.

Một bản chụp từ `pip freeze` hữu ích cho bài thực hành và các dự án đơn giản, nhưng cần hiểu giới hạn:

- Nó phản ánh trạng thái đã cài trong môi trường, không giải thích vì sao từng gói được đưa vào.
- Môi trường có cả công cụ thử nghiệm sẽ làm bản chụp chứa thêm gói ứng dụng không thực sự cần.
- Nó không ghi lại bản Python, thư viện hệ điều hành hoặc toàn bộ cấu hình triển khai.
- Gói cài từ đường dẫn cục bộ, kho mã hoặc nguồn riêng có thể tạo yêu cầu không dùng được trên máy khác nếu thiếu cùng nguồn truy cập.
- Cùng tên và phiên bản gói chưa đảm bảo có bản phân phối tương thích với mọi hệ điều hành hoặc kiến trúc.
- Nó không mặc nhiên là tệp khóa đa nền tảng có xác minh toàn bộ nội dung tải về.

Với dự án lớn hơn, danh sách phụ thuộc trực tiếp trong cấu hình đóng gói và công cụ khóa phụ thuộc có vai trò riêng. Đừng nhầm việc có `.venv` với việc đã có chiến lược quản lý phụ thuộc đầy đủ.

### Kiểm chứng bàn giao và phân tích thiết kế

Sau bước `deactivate` ở trên, tại thư mục `venv-lab`, dùng đúng Python nền đã chọn và chỉ tiếp tục nếu `.venv-check` chưa tồn tại:

```bash
python3 -m venv .venv-check
./.venv-check/bin/python -m pip install -r requirements.txt
./.venv-check/bin/python -m pip check
./.venv-check/bin/python app.py --name "An"
./.venv-check/bin/python app.py
./.venv-check/bin/python app.py --name "[red]An[/red]"
```

Điểm nghiệm thu: `pip check` không báo phụ thuộc hỏng, ba lần chạy lần lượt in `Xin chào, An`, `Xin chào, bạn` và `Xin chào, [red]An[/red]`. Dấu đánh dấu trong tên phải được in nguyên dạng. Màu hiển thị không phải điều kiện đạt vì có terminal không hỗ trợ màu.

Các quyết định thiết kế:

1. **Gọi Python của môi trường trực tiếp ở bước nghiệm thu:** Người nhận không cần dựa vào trạng thái kích hoạt shell của người tạo. Cùng đường dẫn Python chạy cả `-m pip` lẫn ứng dụng, giảm nguy cơ cài và chạy ở hai môi trường khác nhau.
2. **Dựng thử song song thay vì xóa ngay `.venv`:** Nếu thiếu nguồn gói hoặc bản phân phối tương thích, môi trường cũ vẫn dùng được để đối chiếu. Đạt trên máy thử không được diễn giải thành bảo đảm tương thích mọi hệ điều hành.
3. **Lưu đầu vào, không bàn giao nguyên `.venv`:** Mã nguồn, dữ liệu phụ thuộc và yêu cầu Python nền mới là cơ sở dựng lại. Đường dẫn bên trong script môi trường có thể gắn với máy và vị trí tạo ban đầu.
4. **Tách thư viện chuẩn khỏi phụ thuộc ngoài, tắt diễn giải markup cho tên:** Không cần cài `argparse`; phải cài `rich`. Dữ liệu người dùng được hiển thị như văn bản, tránh tên chứa `[red]` bị diễn giải thành định dạng của `rich`.

**Nhánh ngoại lệ:** Nếu bỏ `--name`, giá trị mặc định `bạn` vẫn cho một kết quả hợp lệ. Nếu chạy `--name` mà thiếu giá trị, `argparse` báo lỗi và thoát với mã khác 0 thay vì chạy lời chào sai. Nếu bước cài ở `.venv-check` thất bại, dừng nghiệm thu, đọc lỗi nguồn gói/phiên bản rồi sửa đầu vào; không xóa `.venv` hoặc chuyển sang cài bằng quyền quản trị.

Sau khi kiểm chứng xong, không còn tiến trình dùng `.venv-check` và xác nhận đây đúng là thư mục môi trường thử, có thể bỏ nó:

```bash
pwd
ls -ld .venv-check
ls .venv-check/pyvenv.cfg
rm -r -- .venv-check
./.venv/bin/python app.py --name "An"
```

Ứng dụng trong môi trường chính vẫn phải chạy; `app.py` và `requirements.txt` vẫn còn. Việc dừng tiến trình và kiểm tra đường dẫn trước khi xóa được giải thích kỹ ở mục 7 và 9.

## 7. Tái tạo môi trường: dữ liệu giữ lại, môi trường làm lại

Mục tiêu tái tạo không phải sao chép nguyên thư mục `.venv`, mà là dùng đầu vào đã biết để dựng lại một môi trường hoạt động được:

```mermaid
flowchart TD
    A["Mã nguồn và dữ liệu phụ thuộc ngoài môi trường"] --> B["Chọn và kiểm tra Python nền"]
    B --> C["Tạo môi trường thử ở đường dẫn mới"]
    C --> D["Cài từ requirements.txt"]
    D --> E{"Cài gói và pip check thành công?"}
    E -->|Không| F["Giữ môi trường cũ, chẩn đoán lỗi nguồn gói hoặc phiên bản"]
    F --> B
    E -->|Có| G["Chạy ứng dụng và kiểm thử hành vi"]
    G --> H{"Kết quả đạt yêu cầu?"}
    H -->|Không| I["Bổ sung đầu vào hoặc sửa ứng dụng rồi thử lại"]
    I --> C
    H -->|Có| J["Dừng tiến trình, xác minh và dựng lại tại đường dẫn chuẩn"]
    J --> K["Kiểm chứng lại trước khi sử dụng"]
```

Nếu tạo lại môi trường thử sau một lần thất bại, trước hết kiểm tra và loại bỏ riêng môi trường thử không còn dùng theo mục 9; không tạo chồng vào thư mục chứa trạng thái cũ chưa được kiểm tra.

Trước khi bỏ môi trường cũ, cần có:

1. Mã nguồn nằm ngoài `.venv`.
2. Dữ liệu phụ thuộc đã lưu và đã xem lại.
3. Thông tin bản Python dùng cho dự án.
4. Cấu hình cần thiết để chạy ứng dụng, được quản lý riêng và không lẫn bí mật vào kho mã.
5. Bản sao an toàn của dữ liệu có giá trị nếu trước đây đã đặt nhầm vào môi trường.

Lệnh sau giúp quan sát thông tin Python, nhưng không tự ghi nó vào tệp yêu cầu phụ thuộc:

```bash
./.venv/bin/python --version
./.venv/bin/python -c 'import sys; print(sys.executable); print(sys.base_prefix)'
```

Trong dự án thật, nên ghi yêu cầu phiên bản Python cùng tài liệu thiết lập hoặc cấu hình dự án. Không dựa vào trí nhớ của người đã tạo môi trường.

### Cách ít rủi ro: dựng thử ở thư mục khác

Giả sử bạn chưa kích hoạt môi trường nào và thư mục `.venv-check` chưa tồn tại (ca ở mục 6 đã loại bỏ nó sau khi nghiệm thu). Nếu thư mục đang tồn tại, dừng để kiểm tra trước, không tạo chồng một cách máy móc. Dùng cùng trình thông dịch nền đã chọn lúc đầu:

```bash
python3 -m venv .venv-check
./.venv-check/bin/python -m pip install -r requirements.txt
./.venv-check/bin/python -m pip check
./.venv-check/bin/python app.py --name "An"
```

Cách này cho phép kiểm chứng dữ liệu phụ thuộc khi môi trường cũ vẫn còn. Nếu cài thất bại, bạn chưa mất môi trường đang dùng. Nếu ứng dụng chạy được trong `.venv` nhưng không chạy được trong `.venv-check`, đó là dấu hiệu có phụ thuộc hoặc cấu hình chưa được ghi nhận đầy đủ.

Đối với ứng dụng web, kiểm tra tương đương phải bao gồm khả năng nhập ứng dụng, chạy kiểm thử và khởi động bằng máy chủ thích hợp đã được khai báo. Với tác vụ nền, cần kiểm tra cấu hình kết nối và cách gọi tiến trình. Việc tạo `venv` thành công không chứng minh kết nối cơ sở dữ liệu hoặc hàng đợi đã đúng.

Không đổi tên `.venv-check` thành `.venv` để coi như hoàn tất. Các script bên trong môi trường có thể chứa đường dẫn tuyệt đối tới vị trí tạo ban đầu. Khi cần môi trường ở tên hoặc vị trí khác, hãy tạo mới ở đúng vị trí đó.

### Dựng lại tại đường dẫn chuẩn

Sau khi đã xác nhận các đầu vào đủ dùng, dừng những tiến trình đang dùng `.venv`. Nếu terminal hiện tại đã kích hoạt môi trường đó, chạy `deactivate`. Sau đó kiểm tra kỹ vị trí:

```bash
pwd
ls -ld .venv
ls .venv/pyvenv.cfg
```

Chỉ khi chắc chắn `.venv` là môi trường cần bỏ, không phải thư mục chứa dữ liệu cần giữ, mới thực hiện:

```bash
rm -r -- .venv
python3 -m venv .venv
./.venv/bin/python -m pip install -r requirements.txt
./.venv/bin/python -m pip check
./.venv/bin/python app.py --name "An"
```

Các lệnh xóa trong bài chỉ áp dụng cho đúng thư mục thực hành đã kiểm tra. Không thay đường dẫn bằng ký tự đại diện và không dùng biến rỗng hoặc chưa xác minh trong lệnh xóa.

Sau khi dựng lại, terminal hoặc IDE có thể còn giữ cấu hình cũ. Kiểm tra lại `sys.executable`, làm mới phiên làm việc cần thiết và chạy bộ kiểm thử của dự án.

## 8. Khi nào cần tái tạo, thay vì sửa chắp vá?

Những tình huống nên ưu tiên dựng môi trường mới:

- Đổi phiên bản Python mà ứng dụng sử dụng.
- Chuyển dự án sang máy, hệ điều hành hoặc kiến trúc khác.
- Di chuyển hoặc đổi tên thư mục dự án chứa môi trường.
- Môi trường chứa nhiều gói thử nghiệm không rõ nguồn gốc.
- Trình thông dịch nền bị gỡ, thay vị trí hoặc môi trường bị hỏng sau một thay đổi hệ thống.

`venv` có các tùy chọn hỗ trợ một số trường hợp nâng cấp hoặc làm sạch, nhưng không nên coi chúng là cách di chuyển tùy ý giữa các bản Python. Dựng mới bằng đúng Python đích rồi chạy kiểm thử thường giúp thấy rõ lỗi hơn việc giữ lại một môi trường có lịch sử thay đổi không được ghi chép.

Nếu cần nâng một phụ thuộc, thực hiện có chủ đích trong môi trường phù hợp, kiểm thử rồi cập nhật dữ liệu phụ thuộc theo quy trình của dự án. Tái tạo môi trường không đồng nghĩa với tự động nâng mọi gói lên bản mới nhất.

## 9. Loại bỏ môi trường khi không còn cần

Gỡ từng gói và xóa môi trường là hai việc khác nhau. Khi kết thúc một môi trường dùng riêng cho dự án, thường không cần chạy `pip uninstall` cho từng gói. Có thể bỏ cả thư mục sau khi kiểm tra dữ liệu.

Trình tự an toàn:

1. Đảm bảo mã nguồn, dữ liệu phụ thuộc, cấu hình và dữ liệu ứng dụng cần giữ đều ở nơi thích hợp.
2. Dừng dịch vụ web, tác vụ nền, notebook hoặc tiến trình khác đang dùng môi trường đó.
3. Nếu đã kích hoạt trong shell hiện tại, chạy `deactivate`.
4. Xác minh thư mục cần xóa bằng đường dẫn cụ thể.
5. Xóa đúng thư mục môi trường.
6. Cập nhật hoặc bỏ tham chiếu cũ trong IDE, cấu hình tác vụ và dịch vụ.

Với môi trường thử `.venv-check` đã tạo ở trên, sau khi xác nhận không còn cần:

```bash
pwd
ls -ld .venv-check
ls .venv-check/pyvenv.cfg
rm -r -- .venv-check
```

Xóa môi trường không xóa Python nền, không xóa gói của môi trường khác và không xóa bộ nhớ đệm tải gói dùng chung của pip. Ngược lại, nó sẽ xóa mọi tệp bạn đã đặt bên trong chính thư mục môi trường, kể cả tệp không phải thư viện. Đó là lý do tuyệt đối không dùng `.venv` làm nơi chứa mã nguồn, cơ sở dữ liệu hoặc bản sao lưu.

## Lỗi thường gặp và cách sửa

Mỗi dòng dưới đây nối biểu hiện với nguyên nhân hoặc hệ quả và thao tác sửa cụ thể. Kiểm tra đường dẫn trước khi thay đổi môi trường.

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| `python3` không tìm thấy | Python chưa cài hoặc tên lệnh không nằm trên `PATH`; chưa có trình thông dịch để tạo môi trường | Xác định Python có sẵn bằng công cụ quản lý của máy, kiểm tra phiên bản và đường dẫn rồi mới chạy `-m venv` bằng chương trình đó |
| Không có mô-đun `venv`, hoặc lỗi `ensurepip` | Bản phân phối thiếu thành phần tương ứng; lần tạo có thể chỉ để lại môi trường dang dở | Bổ sung hỗ trợ `venv`/`ensurepip` đúng bản Python theo hướng dẫn hệ điều hành, kiểm tra thư mục tạo dở rồi tạo lại sạch |
| Kích hoạt báo không có tệp | Đang đứng sai thư mục hoặc bước tạo đã thất bại; shell không tìm được script | Dùng `pwd` và `ls .venv/bin/activate`; chuyển vào đúng dự án hoặc sửa bước tạo, không tải một script kích hoạt không rõ nguồn |
| Dấu nhắc đã đổi nhưng dùng sai Python | Alias hoặc hàm shell ghi đè việc tìm lệnh theo `PATH`; ứng dụng vẫn chạy ở Python khác | In `sys.executable`, đối chiếu với dự án rồi gọi trực tiếp `./.venv/bin/python`; sửa alias/hàm nếu cần |
| `ModuleNotFoundError` dù vừa cài gói | `pip` cài cho Python khác với Python chạy ứng dụng; môi trường chạy không có gói đó | Sai: cài bằng `pip` không xác định rồi chạy Python khác. Đúng: dùng `./.venv/bin/python -m pip install rich` và `./.venv/bin/python app.py` |
| Gói được nhập từ tệp trong dự án | Tên như `rich.py`, `json.py` che khuất mô-đun thật; cài lại gói không thay đổi thứ tự tìm kiếm | Xem `rich.__file__`, đổi tên mã nguồn trùng và khởi động lại tiến trình nhập; không chỉ cài lại gói |
| Terminal chạy được, IDE không chạy được | IDE chọn Python riêng, không nhận lựa chọn từ terminal đã kích hoạt | In `sys.executable` trong chính phiên chạy IDE, chọn Python trong `.venv` của dự án và khởi động lại phiên chạy |
| Tác vụ định kỳ hoặc dịch vụ không tìm thấy gói | Dịch vụ không kế thừa lần kích hoạt thủ công hoặc chạy sai thư mục; thiếu gói/cấu hình khi khởi động | Đặt đường dẫn tuyệt đối tới Python môi trường, thư mục làm việc và cấu hình riêng trong tác vụ; kiểm tra bằng lệnh khởi chạy đó |
| `bad interpreter` sau khi di chuyển dự án | Script còn trỏ tới đường dẫn tuyệt đối cũ; sao chép `.venv` không sửa các tham chiếu này | Tạo lại môi trường ở vị trí mới bằng đúng Python, cài từ dữ liệu phụ thuộc rồi kiểm thử; không sửa thủ công hàng loạt script |
| Tạo được môi trường nhưng cài gói thất bại | Nguồn gói không truy cập được, bản Python không tương thích, thiếu wheel hoặc thành phần biên dịch; tạo `venv` không giải quyết các điều kiện này | Đọc lỗi cụ thể, kiểm tra nguồn gói/phiên bản hỗ trợ/công cụ biên dịch; xử lý đúng nguyên nhân rồi cài lại bằng Python của môi trường |
| Lỗi quyền khi cài hoặc thông báo môi trường được quản lý bên ngoài | Có thể đang gọi Python nền hoặc thư mục môi trường không có quyền ghi; dùng quyền quản trị có thể làm hỏng khu vực dùng chung | Kiểm tra `sys.executable` và `-m pip --version`; chọn môi trường do mình sở hữu ở nơi có quyền ghi, không vội dùng `sudo` hay bỏ cơ chế bảo vệ |

Một lệnh kiểm tra đường dẫn thường tiết kiệm hơn nhiều lần xóa và cài lại. Đừng mặc định rằng lỗi nhập mô-đun nào cũng là lỗi `venv`.

## 10. Giữ gì, không giữ gì trong kho mã?

Nên theo dõi mã nguồn, cấu hình đóng gói, dữ liệu phụ thuộc hoặc tệp khóa mà dự án chọn, kiểm thử và hướng dẫn chọn Python. Không đưa nguyên thư mục môi trường vào kho mã.

Ví dụ các dòng bỏ qua cho những môi trường của bài thực hành:

```gitignore
.venv/
.venv-check/
__pycache__/
*.pyc
```

Nếu dự án đã có `.gitignore`, bổ sung theo quy ước của dự án thay vì ghi đè toàn bộ. Tệp bí mật và dữ liệu cục bộ cần chính sách riêng, không được bảo vệ chỉ nhờ việc đã bỏ qua `.venv`.

Khi phát hành ứng dụng, người dùng hoặc máy triển khai sẽ cài sản phẩm đóng gói hay dựng môi trường từ các đầu vào được quản lý. Một thư mục `.venv` sao chép từ máy phát triển không phải vật phẩm phát hành đáng tin cậy cho mọi máy.

## Bài thực hành

Các bài độc lập, không yêu cầu lấy kết quả bài trước làm đầu vào. Với bài cần mã chào người dùng, dùng nguyên nội dung `app.py` ở mục 6 trong một thư mục thực hành riêng; tên thư mục không ảnh hưởng hành vi chương trình.

### Bài 1: Hai cách chạy cùng một ứng dụng

**Đầu vào:** Thư mục `lab-run` chứa `app.py` như mục 6 và `.venv` đã cài `rich`; chưa có shell nào kích hoạt môi trường khác. Tên cần chào là `Bình`.

**Yêu cầu đầu ra:** Chạy theo hai cách: kích hoạt rồi dùng `python`, và sau khi thoát thì gọi trực tiếp Python của `.venv`. Với mỗi cách, ghi lại `sys.executable` và lời chào. Hai lần phải dùng cùng môi trường trong `lab-run` và đều in `Xin chào, Bình`. Giải thích vì sao lần thứ hai không cần `source`.

### Bài 2: Tái tạo mà không dựa vào môi trường cũ

**Đầu vào:** Thư mục `lab-rebuild` có `app.py` như mục 6, `.venv` đang dùng và `requirements.txt` đã chụp từ môi trường sạch chỉ cài phụ thuộc của ứng dụng. Đã ghi nhận đường dẫn Python nền tạo ra `.venv`, nguồn gói truy cập được và chưa có `.venv-check`. Shell hiện tại chưa kích hoạt môi trường nào.

**Yêu cầu đầu ra:** Giữ `.venv`, tạo `.venv-check` bằng đúng Python nền đã ghi nhận, cài từ `requirements.txt` rồi chạy `pip check` và lời chào tên `Lan`. Không sao chép gói giữa hai môi trường. Báo đường dẫn Python thử, kết quả `Xin chào, Lan` và ít nhất hai thông tin riêng `requirements.txt` không bảo đảm ghi lại. Nếu cài lỗi, ghi điểm thất bại và cách giữ môi trường cũ để đối chiếu.

### Bài 3: Tìm sai môi trường trong IDE

**Đầu vào:** Terminal báo `pip --version` nằm ở `/opt/tools/lib/python3.12/site-packages/pip`, còn `sys.executable` trong IDE là `/home/learner/lab-ide/.venv/bin/python`. Sau `pip install rich` ở terminal, IDE vẫn báo `ModuleNotFoundError: No module named 'rich'`. Đây là đường dẫn tình huống, không giả định tồn tại trên máy người học.

**Yêu cầu đầu ra:** Lập ít nhất ba bước kiểm tra theo thứ tự, xác định nguyên nhân từ bằng chứng, đưa ra một cách sửa không dùng quyền quản trị và một phép thử xác nhận. Không cài lại hoặc xóa môi trường trước khi đối chiếu Python, pip và vị trí gói.

### Bài 4: Thiết kế thao tác bỏ môi trường không mất dữ liệu

**Đầu vào:** Tình huống giả định có `lab-clean/app.py`, `lab-clean/requirements.txt`, môi trường chính `lab-clean/.venv` và môi trường thử `lab-clean/.venv-check`. Một tiến trình đang dùng môi trường thử; cơ sở dữ liệu cần giữ lại bị đặt nhầm ở `lab-clean/.venv-check/data.sqlite`. Chưa có bản sao dữ liệu ở nơi khác.

**Yêu cầu đầu ra:** Viết kế hoạch có điểm dừng an toàn trước khi xóa, chỉ rõ nơi giữ dữ liệu ngoài môi trường, cách xác minh đường dẫn xóa và các kiểm tra sau thao tác. Chỉ bỏ riêng `.venv-check` sau khi đã dừng tiến trình và bảo toàn dữ liệu; `app.py`, `requirements.txt`, `.venv` và dữ liệu phải còn nguyên, ứng dụng chính vẫn chạy được. Không thực hiện lệnh xóa với các đường dẫn giả định này trên máy thật.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Tại thư mục `lab-run`, dùng:

```bash
source .venv/bin/activate
python -c 'import sys; print(sys.executable)'
python app.py --name "Bình"
deactivate
./.venv/bin/python -c 'import sys; print(sys.executable)'
./.venv/bin/python app.py --name "Bình"
```

Cả hai đường dẫn phải thuộc `.venv` trong `lab-run`, cả hai lời chào là `Xin chào, Bình`. `PATH` chỉ giúp rút gọn cách gọi; đường dẫn trực tiếp đã chọn trình thông dịch nên không cần thay shell.

**Bài 2.** Gọi đúng Python nền đã ghi nhận để chạy `-m venv .venv-check` tại `lab-rebuild` rồi:

```bash
./.venv-check/bin/python -m pip install -r requirements.txt
./.venv-check/bin/python -m pip check
./.venv-check/bin/python -c 'import sys; print(sys.executable)'
./.venv-check/bin/python app.py --name "Lan"
```

Đạt khi đường dẫn thuộc môi trường thử, kiểm tra phụ thuộc thành công và có `Xin chào, Lan`. Ngoài gói, còn phải quản lý bản Python, thành phần hệ điều hành, cấu hình và quyền truy cập nguồn gói. Nếu bước cài thất bại thì chưa đủ điều kiện nghiệm thu; giữ `.venv`, đọc lỗi và sửa đầu vào thay vì xóa môi trường đang dùng. Thành công trên máy thử không bảo đảm cho mọi nền tảng.

**Bài 3.** (1) In `sys.executable` trong chính phiên IDE. (2) Dùng đường dẫn Python đó chạy `-m pip --version` và `-m pip show rich`. (3) So sánh vị trí pip/gói với terminal: `/opt/tools` không phải môi trường `/home/learner/lab-ide/.venv`, nên cài vào terminal chưa chứng minh gói tồn tại trong môi trường IDE. Giữ IDE chọn môi trường dự án, cài bằng chính Python đó với `-m pip install rich`; sau đó chạy `-c 'import rich; print(rich.__file__)'` và chạy ứng dụng trong IDE. Đường dẫn gói thuộc môi trường dự án và lời chào chạy được mới xác nhận sửa đúng. Không cần quyền quản trị để che lỗi chọn sai Python.

**Bài 4.** Dừng tiến trình dùng môi trường thử theo công cụ quản lý tiến trình của dự án; xác nhận không còn tiến trình ghi dữ liệu. Tạo bản sao nhất quán của cơ sở dữ liệu sang nơi ngoài `.venv-check`, chẳng hạn `lab-clean/data/data.sqlite`, rồi kiểm tra có thể đọc dữ liệu đã sao lưu. Chọn cơ chế sao lưu theo tài liệu hệ quản trị; không mặc định chép một tệp đang bị ghi là đủ. Cập nhật cấu hình dùng vị trí mới. Nếu chưa xác minh được bản sao thì dừng, không xóa. Sau đó kiểm tra thư mục làm việc, đường dẫn cụ thể và `pyvenv.cfg`, thoát shell đã kích hoạt môi trường thử nếu có rồi mới bỏ riêng thư mục đó. Kiểm tra lại mã nguồn, yêu cầu phụ thuộc, `.venv`, dữ liệu đã giữ và chạy ứng dụng bằng Python của môi trường chính. Thoát môi trường không phải xóa; xóa thư mục môi trường sẽ xóa cả dữ liệu đặt nhầm bên trong nó.

</details>

## Câu hỏi tự kiểm tra

1. `venv` có ngăn ứng dụng đọc tệp bí mật hoặc truy cập mạng của máy không? Vì sao?
2. Vì sao chỉ thấy `sys.prefix != sys.base_prefix` chưa đủ để kết luận đang dùng đúng môi trường của dự án?
3. Vì sao kích hoạt một terminal không tự đổi Python trong IDE hoặc một dịch vụ đang chạy?
4. Điều gì có thể xảy ra nếu đổi tên thư mục chứa `.venv` rồi chạy một script đã cài trong môi trường?
5. `pip check` thành công có thay thế kiểm thử hành vi ứng dụng được không?
6. Vì sao không nên lấy kết quả `pip freeze` từ môi trường chứa nhiều gói thử nghiệm làm danh sách phụ thuộc tối thiểu của ứng dụng?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Không.** `venv` chủ yếu cô lập nơi cài gói Python, không cô lập quyền tệp, mạng hay tiến trình. Mã không đáng tin vẫn chạy với quyền của tiến trình gọi nó.
2. Điều kiện này cho biết đang chạy trong một môi trường ảo tạo bằng `venv`, nhưng đó có thể là môi trường của dự án khác. Cần đối chiếu thêm `sys.executable` và đường dẫn pip với đúng thư mục dự án.
3. Kích hoạt thay đổi môi trường shell hiện tại và các tiến trình con khởi chạy từ nó. IDE hoặc dịch vụ có lựa chọn trình thông dịch và môi trường khởi động riêng, không được thay đổi hồi tố bởi terminal đó.
4. Script có thể còn chứa đường dẫn tuyệt đối tới Python ở vị trí cũ, dẫn đến `bad interpreter` hoặc không khởi động được. Cách đáng tin cậy là tạo mới tại vị trí đích và cài lại từ đầu vào đã quản lý.
5. **Không.** `pip check` kiểm tra các phụ thuộc đã khai báo có đủ và tương thích, không kiểm tra logic lời chào, kết nối dịch vụ hay tính đúng đắn nghiệp vụ. Phải chạy ứng dụng và kiểm thử phù hợp.
6. `freeze` phản ánh gói đã cài chứ không suy ra tập phụ thuộc trực tiếp tối thiểu. Công cụ thử nghiệm có thể bị ghi vào tệp và làm người nhận cài thừa; cần rà soát dữ liệu phụ thuộc trong môi trường có phạm vi rõ ràng.

</details>

## Checklist nghiệm thu

- [ ] Kiểm tra và ghi nhận phiên bản cùng đường dẫn Python nền dùng để tạo môi trường.
- [ ] Xác minh `sys.executable` thuộc môi trường của đúng dự án, không chỉ nhìn dấu nhắc.
- [ ] Đối chiếu `sys.prefix` với `sys.base_prefix` và đường dẫn từ `python -m pip --version`.
- [ ] Cài gói bằng cùng Python sẽ dùng chạy ứng dụng; không dùng `sudo pip` hoặc `--user` để né lỗi.
- [ ] Đặt mã nguồn, cấu hình cần giữ và dữ liệu ứng dụng ngoài mọi thư mục môi trường.
- [ ] Xem lại tệp phụ thuộc trước khi dùng, không ghi đè tệp đang được duy trì bằng `pip freeze` tùy tiện.
- [ ] Dựng môi trường thử ở đường dẫn mới, cài từ dữ liệu phụ thuộc và chạy `pip check` thành công.
- [ ] Chạy ứng dụng cả khi không kích hoạt; kiểm tra tên mặc định, tên chứa dấu markup và tham số thiếu giá trị.
- [ ] Chọn lại đúng Python và thư mục làm việc cho IDE, tác vụ định kỳ hoặc dịch vụ liên quan.
- [ ] Trước khi xóa, dừng tiến trình, bảo toàn dữ liệu, kiểm tra đường dẫn cụ thể và `pyvenv.cfg`; dừng nếu chưa chắc chắn.
- [ ] Sau khi bỏ môi trường thử, kiểm tra mã nguồn, dữ liệu, phụ thuộc đã lưu và môi trường chính vẫn hoạt động.
- [ ] Kiểm tra `.gitignore` loại thư mục môi trường, đồng thời có cách quản lý bí mật riêng.

## Tóm tắt

Vòng đời đáng tin cậy của `venv` là: chọn đúng Python, tạo môi trường riêng, xác minh đường dẫn, cài gói bằng chính Python đó, lưu đầu vào để dựng lại, kiểm thử trên môi trường mới và chỉ xóa khi dữ liệu cần giữ đã an toàn.

Kích hoạt giúp gõ lệnh ngắn hơn. Khả năng tái tạo mới giúp một ứng dụng dòng lệnh, dịch vụ web hay tác vụ nền rời khỏi máy của người viết mà vẫn có thể được thiết lập và vận hành có kiểm soát.

## Tài liệu tham khảo

- [Python: venv — Creation of virtual environments](https://docs.python.org/3/library/venv.html)
  Tra cứu cách tạo, cơ chế kích hoạt, Python nền và giới hạn di chuyển môi trường; đối chiếu theo phiên bản Python dự án dùng.
- [Python: sys — System-specific parameters and functions](https://docs.python.org/3/library/sys.html)
  Tra cứu `sys.executable`, `sys.prefix` và `sys.base_prefix` để xác minh trình thông dịch và môi trường đang chạy.
- [pip: pip freeze](https://pip.pypa.io/en/stable/cli/pip_freeze/)
  Tra cứu định dạng chụp gói đã cài, các gói bị bỏ qua mặc định và lý do kết quả không phải tệp khóa được tính toán.
- [pip: pip check](https://pip.pypa.io/en/stable/cli/pip_check/)
  Tra cứu kiểm tra phụ thuộc đã cài, thông báo lỗi và mã thoát để phân biệt kiểm tra môi trường với kiểm thử ứng dụng.
