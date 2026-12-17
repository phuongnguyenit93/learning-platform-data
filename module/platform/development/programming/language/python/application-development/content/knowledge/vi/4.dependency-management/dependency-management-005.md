# Giải quyết xung đột phiên bản và đọc thông tin cây phụ thuộc

> **Trọng tâm bài học:** Đọc cây phụ thuộc theo cả chiều xuôi và chiều ngược để tìm các gói cha đang yêu cầu những phiên bản không tương thích. **Nguyên tắc cốt lõi:** Mọi yêu cầu đang có hiệu lực phải cùng chấp nhận một phiên bản của gói dùng chung; chỉ coi phương án sửa hoàn tất sau khi cài sạch, kiểm tra metadata và kiểm thử hành vi ứng dụng đều đạt.

## Mục tiêu học tập

- Phân biệt phụ thuộc trực tiếp, phụ thuộc bắc cầu và gói đang thực sự được cài.
- Đọc cây phụ thuộc theo chiều xuôi và truy ngược các gói đang yêu cầu một thư viện.
- Chứng minh một tập ràng buộc có hoặc không có nghiệm.
- Phân biệt lỗi giải phụ thuộc với lỗi môi trường, lỗi dựng gói và lỗi khi chạy ứng dụng.
- Xây dựng quy trình sửa, cài lại và kiểm thử để tránh chữa lỗi bằng cách ép cài tùy tiện.

Một ứng dụng Python có thể khởi đầu với vài thư viện, nhưng mỗi thư viện lại kéo theo những thư viện khác. Khi bổ sung API, kết nối cơ sở dữ liệu, bộ xuất báo cáo hay hệ thống tác vụ nền, hai nhánh phụ thuộc có thể yêu cầu hai dải phiên bản không giao nhau. Cài riêng từng gói đều thành công không có nghĩa là cài chúng cùng nhau sẽ thành công.

Trong chương **Quản lý phụ thuộc**, bài này tập trung vào việc tìm đường đi từ một phụ thuộc trực tiếp đến gói gây xung đột, đọc các giới hạn phiên bản và chọn thay đổi nhỏ nhất có thể kiểm chứng. Cách làm áp dụng cho cả công cụ dòng lệnh, dịch vụ web WSGI/ASGI và tiến trình chạy tác vụ nền.

## 1. Từ danh sách gói đến đồ thị phụ thuộc

### Phụ thuộc trực tiếp và phụ thuộc bắc cầu

**Phụ thuộc trực tiếp** là gói mà ứng dụng chủ động khai báo, chẳng hạn trình phục vụ ASGI hoặc thư viện truy cập cơ sở dữ liệu. **Phụ thuộc bắc cầu** là gói được yêu cầu bởi một phụ thuộc khác.

Ví dụ, một API có hai chức năng: tiếp nhận yêu cầu web và đưa công việc sang tiến trình nền. Sơ đồ khai báo có dạng:

```text
Ứng dụng
├── web-layer
│   ├── schema-kit
│   └── http-transport
└── task-layer
    └── schema-kit
```

Trong bài, `web-layer`, `task-layer`, `schema-kit` và `http-transport` là **tên gói giả định để học**, không phải đề xuất cài gói từ kho công khai. Những phiên bản và thông báo liên quan đến chúng cũng là dữ kiện mô phỏng.

Ứng dụng khai báo `web-layer` và `task-layer`, còn `schema-kit` xuất hiện qua hai nhánh. Khi bạn không dùng trực tiếp API của `schema-kit`, không nên vội thêm nó thành một phụ thuộc trực tiếp chỉ để làm mất thông báo lỗi. Trước hết cần tìm xem nhánh nào đặt ra yêu cầu không tương thích.

Nếu mã nguồn ứng dụng thực sự `import` và sử dụng API công khai của một thư viện bắc cầu, hãy xem xét khai báo thư viện đó là phụ thuộc trực tiếp. Việc một gói tình cờ được cài nhờ thư viện khác không bảo đảm nó sẽ tiếp tục có mặt sau lần nâng cấp tiếp theo.

### Cây hiển thị không phải lúc nào cũng là một cây thật

Quan hệ phụ thuộc là một **đồ thị có hướng**: cạnh đi từ gói yêu cầu đến gói được yêu cầu. Công cụ thường trải đồ thị thành dạng cây để dễ đọc. Vì thế cùng một gói có thể xuất hiện ở nhiều nhánh, nhưng trong một môi trường Python thông thường chỉ có một phiên bản được chọn cho cùng một tên distribution đã chuẩn hóa.

```mermaid
flowchart TD
    APP["Ứng dụng API và tác vụ nền"] --> WEB["web-layer 1.4"]
    APP --> TASK["task-layer 2.0"]
    WEB -->|">=1.8, <2.0"| SCHEMA["schema-kit: một phiên bản chung"]
    TASK -->|">=2.1, <3.0"| SCHEMA
    WEB -->|">=1.5, <2.0"| HTTP["http-transport"]
    SCHEMA --> COMPARE["Đối chiếu các dải yêu cầu"]
    COMPARE --> EMPTY["Giao rỗng: đổi gói cha trước khi cài lại"]
```

Hai nhánh hội tụ ở cùng node `SCHEMA`, thể hiện rằng không thể cấp một bản riêng cho từng gói cha trong cùng môi trường. Node `HTTP` là nhánh khác cần tiếp tục kiểm chứng sau khi đổi gói cha, không phải nguyên nhân xung đột đang xét.

Hai dòng `schema-kit` trong cây không có nghĩa là hai phiên bản độc lập sẽ được cài cho từng nhánh. Tất cả yêu cầu đang có hiệu lực phải chấp nhận cùng một phiên bản được chọn. Không nên cố đặt hai phiên bản của cùng một thư viện vào một `site-packages` để giải bài toán này.

**Tên distribution** dùng khi cài bằng pip cũng có thể khác **tên module** dùng khi `import`. Tên trong thông báo giải phụ thuộc cần được tra theo metadata của distribution, không chỉ tìm theo tên `import` trong mã nguồn.

### Ba lớp thông tin cần tách biệt

| Lớp | Câu hỏi nó trả lời | Ví dụ nguồn thông tin |
|---|---|---|
| Ý định của dự án | Ứng dụng muốn dùng những gói nào, với giới hạn nào? | `pyproject.toml`, tệp requirements đầu vào |
| Kết quả đã chốt | Lần giải được duyệt chọn những phiên bản và nguồn nào? | Tệp khóa do công cụ quản lý tạo, requirements đã khóa theo quy trình dự án |
| Trạng thái môi trường | Interpreter hiện tại đang nhìn thấy gói nào? | `pip list`, `pip show`, `pip inspect`, `pipdeptree` |

Cây của môi trường đang cài chỉ mô tả trạng thái hiện có. Nó không chứng minh trạng thái đó trùng với tệp khóa, cũng không phản ánh một lần giải mới chưa thành công.

## 2. Hiểu xung đột bằng giao của các ràng buộc

### Một ví dụ không có nghiệm

Giả sử ứng dụng khai báo:

```text
web-layer==1.4
task-layer==2.0
```

Metadata giả định của hai gói là:

| Gói | Yêu cầu đối với `schema-kit` |
|---|---|
| `web-layer==1.4` | `schema-kit>=1.8,<2.0` |
| `task-layer==2.0` | `schema-kit>=2.1,<3.0` |

Để cài cùng nhau, phiên bản `v` của `schema-kit` phải đồng thời thỏa mãn:

```text
1.8 <= v < 2.0
2.1 <= v < 3.0
```

Giao của hai khoảng là rỗng. Không có cách chọn `schema-kit` nào đáp ứng cả hai. Cài trước phiên bản 1.9 rồi cài phiên bản 2.4 chỉ thay phiên bản trong môi trường, không tạo ra nghiệm cho tập ràng buộc ban đầu.

Nếu một bản `web-layer==1.6` có metadata giả định mới là `schema-kit>=2.2,<3.0`, giao với yêu cầu của `task-layer==2.0` trở thành:

```text
[2.2, 3.0) ∩ [2.1, 3.0) = [2.2, 3.0)
```

Khi đó các phiên bản được phát hành trong khoảng giao có thể là ứng viên. Chúng vẫn phải thỏa mãn các điều kiện khác như phiên bản Python, nền tảng và tính sẵn có trên nguồn gói đang dùng. Một khoảng số không rỗng chưa bảo đảm có bản phân phối cài được.

### Đọc đúng ký hiệu phiên bản

Các ràng buộc trên cùng một dòng được kết hợp bằng phép **và**:

| Cú pháp | Ý nghĩa cần nhớ |
|---|---|
| `==2.4.1` | Chọn phiên bản khớp chính xác theo quy tắc so khớp phiên bản Python |
| `>=2.2,<3.0` | Từ 2.2 trở lên và nhỏ hơn 3.0 |
| `!=2.5.0` | Loại trừ phiên bản đó khỏi tập ứng viên |
| `~=2.4` | Tương đương giới hạn tương thích `>=2.4,==2.*` |
| `~=2.4.1` | Tương đương `>=2.4.1,==2.4.*` |

`~=2.4` và `~=2.4.1` không có cùng cận trên. Không suy ra rằng mọi gói đều tuân thủ nghiêm ngặt Semantic Versioning: ý nghĩa của một bản tăng major/minor còn phụ thuộc chính sách của nhà phát hành. Ràng buộc cho phép cài không thay thế việc đọc thay đổi API và chạy kiểm thử.

Các bản tiền phát hành, bản phát hành cục bộ hoặc phiên bản có epoch có quy tắc riêng. Với những trường hợp đó, giữ nguyên chuỗi phiên bản trong log và kiểm tra theo quy tắc phiên bản của hệ sinh thái Python, thay vì so sánh chuỗi hoặc tự chuyển sang số thập phân.

### Ràng buộc có điều kiện

Không phải mọi cạnh phụ thuộc đều có hiệu lực trong mọi môi trường:

```text
compat-helper>=1.0; python_version < "3.11"
color-helper>=0.4; sys_platform == "win32"
```

Một **environment marker** quyết định khi nào yêu cầu được áp dụng. Tương tự, một **extra** như `package[feature]` có thể kích hoạt thêm phụ thuộc tùy chọn. Cây trên máy Linux dùng Python 3.12 có thể khác cây trên Windows dùng Python 3.10, dù cùng tệp khai báo đầu vào.

Khi hai máy có kết quả khác nhau, hãy đối chiếu ít nhất: phiên bản Python, hệ điều hành, kiến trúc, extras được bật, nguồn cài gói và bộ phụ thuộc phát triển/kiểm thử đang được cài. Tránh kết luận ngay rằng công cụ giải phụ thuộc có lỗi.

## 3. Chụp đúng trạng thái trước khi sửa

Bắt đầu bằng interpreter đang chạy ứng dụng. Trong các lệnh sau, `python` phải là executable của môi trường dự án đã được kích hoạt hoặc đường dẫn đầy đủ đến executable đó:

```bash
python -c "import sys; print(sys.executable); print(sys.version)"
python -m pip --version
python -m pip list
python -m pip check
```

Dùng `python -m pip` giúp pip chạy gắn với interpreter bạn vừa kiểm tra. Lệnh `pip` độc lập có thể trỏ sang môi trường khác, đặc biệt khi máy có nhiều phiên bản Python hoặc nhiều virtual environment.

Trước khi đổi phụ thuộc, ghi nhận:

1. Lệnh cài đặt hoặc lệnh khởi động đã gây lỗi.
2. Gói và phiên bản ứng dụng đang muốn cài.
3. Toàn bộ đoạn nguyên nhân trong log, không chỉ dòng cuối.
4. Phiên bản Python, hệ điều hành và môi trường thực thi.
5. Tệp khai báo và tệp khóa tương ứng với lần triển khai.

Có thể xuất ảnh chụp danh sách gói:

```bash
python -m pip freeze > environment-before.txt
```

`pip freeze` phản ánh các distribution mà pip liệt kê trong môi trường hiện tại. Kết quả hữu ích để điều tra, nhưng không tự trở thành một tệp khóa đa nền tảng có đầy đủ chính sách nguồn, hash và nhóm phụ thuộc. Nó cũng không phân biệt rõ gói do ứng dụng chủ động chọn với gói được kéo vào bắc cầu. Nếu dự án đã dùng công cụ tạo lock, giữ công cụ đó làm nguồn quản lý chính.

Khi chia sẻ log hoặc tệp chụp môi trường, loại bỏ token, thông tin đăng nhập trong URL kho gói và đường dẫn nhạy cảm. Không sao chép nguyên cấu hình nguồn riêng tư lên nơi công khai.

### `pip check`: kiểm tra tính nhất quán của gói đã cài

```bash
python -m pip check
```

Lệnh này kiểm tra các phụ thuộc đã khai báo của distribution trong môi trường: có thiếu gói không, phiên bản đã cài có vi phạm yêu cầu không. Nó trả về mã thoát khác 0 khi phát hiện lỗi phụ thuộc.

Đầu ra mô phỏng:

```text
web-layer 1.4 has requirement schema-kit<2.0,>=1.8, but you have schema-kit 2.4.
```

Cách đọc:

- Bên đặt yêu cầu: `web-layer 1.4`.
- Thư viện bị ràng buộc: `schema-kit`.
- Dải mà bên đặt yêu cầu chấp nhận: `>=1.8,<2.0`.
- Phiên bản hiện có: `2.4`, nằm ngoài dải.

Nếu nhận `No broken requirements found.`, môi trường vượt qua kiểm tra metadata này. Ứng dụng vẫn có thể lỗi vì thay đổi API, cấu hình, thư viện hệ thống hoặc vấn đề cơ sở dữ liệu. `pip check` không import toàn bộ ứng dụng và không chạy kiểm thử hành vi.

### `pip show` và `pip inspect`: bổ sung bằng chứng

```bash
python -m pip show requests
python -m pip inspect > environment-inspect.json
```

`requests` là ví dụ với một gói thực; thay bằng tên distribution bạn đang điều tra. `pip show` cho biết phiên bản, vị trí cài và tên các phụ thuộc liên quan. Trường `Requires` thường chỉ cho danh sách tên, không đủ để đọc toàn bộ giới hạn phiên bản.

`pip inspect`, có trong pip từ 22.2, xuất báo cáo JSON về môi trường và metadata đã cài. Các mục `requires_dist` hữu ích khi cần xem biểu thức yêu cầu, extras và marker. Cần lọc marker đúng môi trường trước khi kết luận có cạnh đang hoạt động.

Nếu cần xem metadata bằng thư viện chuẩn mà không cài thêm công cụ, có thể dùng:

```python
from importlib.metadata import distribution

package = distribution("requests")  # Thay bằng distribution đang điều tra.
print(package.metadata["Name"], package.version)
for requirement in package.requires or []:
    print(requirement)
```

Đoạn mã này chỉ in yêu cầu đã khai báo. Nó không tự giải phiên bản, không tự đánh giá mọi marker và sẽ báo lỗi nếu distribution không có trong interpreter đang chạy nó.

## 4. Đọc cây phụ thuộc theo hai chiều

### Dùng `pipdeptree` để quan sát môi trường đã cài

`pipdeptree` là công cụ bổ sung, không phải lệnh có sẵn của pip. Với môi trường điều tra có thể thay đổi được:

```bash
python -m pip install pipdeptree
python -m pipdeptree
```

Chính việc cài công cụ có thể bổ sung hoặc thay đổi các gói hỗ trợ của nó. Nếu cần bảo toàn bằng chứng từ môi trường đang lỗi, hãy thu thập `pip inspect` trước và làm việc trên bản dựng tái hiện. Trong dự án thực tế, quản lý công cụ chẩn đoán trong bộ phụ thuộc phát triển, không thêm nó vào runtime sản xuất chỉ để xem cây. Công cụ phải quan sát đúng interpreter chứa ứng dụng.

Đầu ra mô phỏng sau minh họa một môi trường đã bị ép vào trạng thái không nhất quán:

```text
web-layer==1.4
├── schema-kit [required: >=1.8,<2.0, installed: 2.4]
└── http-transport [required: >=1.5,<2.0, installed: 1.8]
task-layer==2.0
└── schema-kit [required: >=2.1,<3.0, installed: 2.4]
```

Trên mỗi cạnh:

- Gói cha là bên đưa ra yêu cầu.
- `required` là giới hạn mà gói cha chấp nhận.
- `installed` là phiên bản thực tế trong môi trường.

Nhánh `task-layer` chấp nhận `schema-kit==2.4`, còn nhánh `web-layer` không chấp nhận. Không được chỉ nhìn con số `2.4` rồi kết luận cả hai nhánh đều đã được giải đúng.

Để chỉ xem các nhánh liên quan, dùng bộ lọc theo tên distribution:

```bash
python -m pipdeptree --packages requests
```

Các gói nằm ở gốc đầu ra mặc định không nhất thiết chính là tập phụ thuộc trực tiếp bạn đã khai báo trong dự án. Chẳng hạn một gói phát triển được cài thủ công cũng có thể xuất hiện ở đó. Xác định tập trực tiếp từ tệp khai báo của dự án.

### Cây ngược: ai đang giữ một thư viện ở phiên bản này?

Khi biết tên gói bị xung đột nhưng chưa biết các bên yêu cầu nó, xem chiều ngược:

```bash
python -m pipdeptree --reverse --packages requests
```

Thay `requests` bằng gói đích. Đầu ra sẽ giúp lần về các distribution phụ thuộc vào gói đó. Với tình huống giả định, sơ đồ ngược cần tìm tương đương:

```text
schema-kit==2.4
├── web-layer==1.4  [requires schema-kit>=1.8,<2.0]
└── task-layer==2.0 [requires schema-kit>=2.1,<3.0]
```

Đây là sơ đồ diễn giải, định dạng ký tự thực tế có thể khác. Hãy đọc nhãn `requires`, tên gói và phiên bản thay vì dựa vào thứ tự dòng.

Từ sơ đồ ngược, tiếp tục truy lên cho đến những gói ứng dụng trực tiếp kiểm soát. Thường đó là nơi hợp lý để đổi phiên bản. Sửa ngẫu nhiên gói lá mà không biết các gói cha sẽ dễ đưa môi trường trở lại xung đột trong lần cài tiếp theo.

Có thể yêu cầu công cụ báo thất bại khi phát hiện cảnh báo về đồ thị:

```bash
python -m pipdeptree --warn fail
```

Lệnh này hữu ích trong kiểm tra môi trường phát triển hoặc CI, nhưng không thay thế `pip check` và bộ kiểm thử ứng dụng. Khi kết hợp vào quy trình tự động, giữ mã thoát của lệnh để hệ thống thực sự dừng khi kiểm tra thất bại.

## 5. Đọc lỗi của bộ giải phụ thuộc

### Bộ giải đang tìm điều gì?

Bộ giải chọn các ứng viên sao cho các yêu cầu đang có hiệu lực được thỏa mãn đồng thời. Khi một ứng viên kéo theo xung đột ở nhánh sau, bộ giải có thể quay lui để thử ứng viên khác. Vì thế việc tải hoặc xem metadata của nhiều phiên bản không nhất thiết là cài đi cài lại hay lỗi mạng.

Không nên hiểu thông báo “đang xem nhiều phiên bản” là bằng chứng cần xóa cache. Trước hết hãy xem tập phiên bản bị chặn bởi giới hạn nào.

Đoạn lỗi mô phỏng:

```text
Cannot install web-layer==1.4 and task-layer==2.0 because these package versions
have conflicting dependencies.

The conflict is caused by:
    web-layer 1.4 depends on schema-kit<2.0 and >=1.8
    task-layer 2.0 depends on schema-kit<3.0 and >=2.1

ResolutionImpossible
```

Quy trình đọc:

1. Xác định các gói mà người dùng yêu cầu ở mức cao nhất.
2. Tìm tên thư viện xuất hiện trong nhiều nguyên nhân, ở đây là `schema-kit`.
3. Chép từng giới hạn ra riêng và tìm giao.
4. Kiểm tra xem yêu cầu chặt hơn có đến từ pin trực tiếp, constraint hoặc tệp khóa không.
5. Tìm gói cha nào có thể nâng, hạ hoặc thay thế để tạo ra giao hợp lệ.

Đừng chỉ gỡ pin đầu tiên xuất hiện trong log. Một pin có thể đang bảo vệ ứng dụng khỏi lỗi đã biết. Muốn nới pin phải hiểu lý do tồn tại và kiểm thử phần chức năng liên quan.

### Lỗi nào không phải xung đột hai dải phiên bản?

| Dấu hiệu | Hướng điều tra trước |
|---|---|
| Hai gói yêu cầu hai dải không giao nhau | Metadata, pin, constraint, extras, các phiên bản gói cha |
| `No matching distribution found` | Tên gói, nguồn gói, phiên bản Python, bản phát hành tồn tại, wheel cho nền tảng |
| Bỏ qua phiên bản vì `Requires-Python` | Interpreter mục tiêu và dải Python mà gói hỗ trợ |
| Thất bại khi build wheel | Log build, compiler, thư viện hệ thống, phụ thuộc dựng gói |
| `ModuleNotFoundError` dù vừa cài | Interpreter và virtual environment thực sự chạy ứng dụng, tên import |
| `ImportError` hoặc `AttributeError` sau khi nâng cấp | Thay đổi API, nhầm module cùng tên, tương thích hành vi |

Một lỗi build có thể xảy ra sau khi bước chọn phiên bản đã xong. Nó không tự chứng minh rằng hai thư viện đòi phiên bản mâu thuẫn. Ngược lại, thiếu wheel có thể khiến cài từ mã nguồn, rồi lộ lỗi build. Đọc từ nguyên nhân đầu tiên có ý nghĩa, không chỉ kết luận từ dòng thất bại cuối cùng.

## 6. Chọn cách sửa có chủ đích

### Ưu tiên thay đổi ở gói cha

Với ví dụ ban đầu, các hướng sửa có thể là:

| Hướng sửa | Khi có thể chọn | Điều cần chứng minh |
|---|---|---|
| Nâng `web-layer` | Có bản hỗ trợ thế hệ `schema-kit` mới | Mã web của ứng dụng đã thích ứng với thay đổi API |
| Hạ `task-layer` | Có bản cũ hỗ trợ thế hệ `schema-kit` đang dùng | Tính năng cần thiết, chính sách hỗ trợ và yêu cầu bảo mật vẫn đáp ứng |
| Bỏ extra không dùng | Xung đột do chức năng tùy chọn không cần thiết | Ứng dụng không gọi chức năng được extra đó cung cấp |
| Thay thư viện trực tiếp | Hai thư viện không còn lộ trình tương thích phù hợp | Chi phí chuyển đổi và kiểm thử được chấp nhận |
| Tách thành hai môi trường hoặc tiến trình | Hai thành phần có ranh giới vận hành rõ | Giao tiếp qua API/queue đủ ổn định, không còn đòi cùng môi trường |

Không nâng hoặc hạ đồng loạt mọi gói. Một thay đổi nhỏ ở đúng gói cha thường tạo ra ít biến số hơn và dễ xác định nguyên nhân nếu kiểm thử thất bại.

Với dịch vụ web và tác vụ nền, tách môi trường chỉ phù hợp khi hai tiến trình thật sự được dựng và chạy riêng. Hai entry point khác nhau nhưng cùng dùng một virtual environment vẫn chịu chung tập phụ thuộc. Khi tách, cần quản lý riêng tệp khóa, ảnh triển khai và kiểm thử hợp đồng dữ liệu giữa các thành phần.

### Constraint giới hạn ứng viên, không ghi đè yêu cầu của thư viện

Một tệp constraints có thể được dùng để thu hẹp tập ứng viên trong một lần cài:

```bash
python -m pip install -r requirements.txt -c constraints.txt
```

Dòng trong constraints **không tự yêu cầu cài** một gói nếu không có yêu cầu nào cần đến nó. Nó cũng không thể ép một phiên bản trái với metadata của gói cha thành hợp lệ.

Ví dụ, nếu constraints có `schema-kit==2.4`, nó vẫn mâu thuẫn với yêu cầu `schema-kit<2.0` của `web-layer==1.4`. Nếu constraints có `schema-kit<2.0`, nó lại mâu thuẫn với `task-layer==2.0`. Trong cả hai trường hợp, tập yêu cầu ban đầu vẫn vô nghiệm.

Sau khi đổi `web-layer` sang bản giả định 1.6 hỗ trợ `schema-kit>=2.2,<3.0`, một constraint chọn bản 2.4 mới có thể đồng thời thỏa mãn cả hai nhánh. Lúc đó constraint ghi lại quyết định lựa chọn, chứ không “vượt qua” xung đột.

### Những lối tắt không sửa được nguyên nhân

- **`--no-deps`:** bỏ qua việc cài phụ thuộc, có thể để lại môi trường thiếu hoặc sai phiên bản. Chỉ phù hợp trong quy trình đặc biệt đã quản lý phụ thuộc ở nơi khác, không dùng như cách giải lỗi thông thường.
- **Cài lần lượt để gói sau đè gói trước:** có thể khiến phiên bản cuối thỏa mãn nhánh mới nhưng phá nhánh cũ. Kiểm tra lại toàn môi trường sau mỗi thay đổi.
- **`--force-reinstall`:** cài lại gói không làm hai khoảng phiên bản rỗng giao nhau.
- **Xóa cache hoặc đổi mirror một cách ngẫu nhiên:** có thể chữa lỗi truyền tải hoặc nguồn gói, nhưng không đổi metadata ràng buộc đã phát hành.
- **Sửa trực tiếp metadata trong `site-packages`:** che thông tin lỗi, không làm mã của thư viện tương thích và không tái lập được trên CI.
- **Nâng tất cả lên bản mới nhất:** tăng phạm vi thay đổi, có thể đổi API, tăng phiên bản Python tối thiểu hoặc tạo xung đột khác.

## 7. Quy trình xử lý cho một dự án ứng dụng

### Bước 1: Tái hiện trong môi trường sạch

Tạo môi trường điều tra bằng đúng phiên bản Python mục tiêu. Ví dụ trên shell kiểu POSIX:

```bash
python3 -m venv .venv-debug
.venv-debug/bin/python -m pip --version
.venv-debug/bin/python -m pip install -r requirements.txt
```

Trên Windows, executable tương ứng thường ở `.venv-debug\Scripts\python.exe`. Đường dẫn và lệnh kích hoạt phụ thuộc shell. Có thể dùng trực tiếp executable như ví dụ để tránh nhầm interpreter.

Nếu môi trường sạch cài được nhưng môi trường cũ thất bại, hãy so sánh gói dư, phiên bản thực tế, nguồn cài và cách môi trường cũ được thay đổi. Nếu cả hai cùng thất bại, tập khai báo hoặc điều kiện nền tảng cần được xem xét trước.

### Bước 2: Thu hẹp nguyên nhân

- Đọc đoạn nguyên nhân từ bộ giải nếu lần cài chưa thành công.
- Dùng `pip check` và cây ngược nếu môi trường đã có gói nhưng không nhất quán.
- Lập bảng gói cha, phiên bản cha, thư viện chung, dải yêu cầu và marker đang hoạt động.
- So sánh bảng đó với pin trực tiếp và constraints của dự án.

### Bước 3: Chọn và ghi lại giả thuyết sửa

Một ghi chú tốt có thể là: “Nâng `web-layer` từ bản giả định 1.4 lên 1.6 để chuyển yêu cầu `schema-kit` sang `>=2.2,<3.0`; giữ `task-layer==2.0`; kiểm thử lại xác thực dữ liệu ở API và tác vụ nền.”

Ghi chú này chỉ ra cạnh được thay đổi và khu vực cần kiểm thử. “Nâng dependency để hết lỗi” không đủ giúp người sau đánh giá rủi ro.

### Bước 4: Kiểm tra phương án trước khi áp dụng

Với pip hỗ trợ các tùy chọn này, có thể xem trước kế hoạch cài đặt:

```bash
python -m pip install --dry-run --report install-plan.json -r requirements.txt
```

`--dry-run` không cài các gói của kế hoạch vào môi trường đích, nhưng vẫn có thể truy cập mạng, tải dữ liệu và chạy bước chuẩn bị metadata/build từ nguồn. Chỉ dùng nguồn gói đáng tin cậy. Đầu ra phụ thuộc các gói đã có; dùng môi trường sạch khi muốn đánh giá một lần cài mới.

Báo cáo cài đặt không phải tệp khóa để đưa ngược vào pip làm đầu vào. Nếu dự án dùng công cụ khóa phụ thuộc khác, hãy tạo và cập nhật lock bằng chính quy trình đó, xem thay đổi của lock rồi cài từ kết quả được duyệt.

### Bước 5: Cài lại và kiểm chứng đủ ba tầng

```bash
python -m pip install -r requirements.txt
python -m pip check
python -m pytest
```

Lệnh cuối giả định bộ kiểm thử dự án dùng pytest và đã có bộ phụ thuộc kiểm thử. Thay bằng lệnh kiểm thử thực tế của dự án khi khác.

Ba tầng cần đạt:

1. **Cài đặt:** bộ giải chọn được tập phiên bản, tải/dựng/cài thành công.
2. **Metadata:** `pip check` không còn phụ thuộc thiếu hoặc sai phiên bản.
3. **Hành vi:** ứng dụng chạy đúng trên các luồng thực sự sử dụng thư viện vừa thay.

Với công cụ dòng lệnh, kiểm tra `--help`, mã thoát, đầu vào hợp lệ và đầu vào lỗi. Với API, kiểm tra khởi động WSGI/ASGI, xác thực dữ liệu, phản hồi lỗi và kết nối cơ sở dữ liệu thử nghiệm. Với tác vụ nền, kiểm tra nhận job, giải tuần tự dữ liệu, gọi mã nghiệp vụ và thử lại khi lỗi. Không chạy bài kiểm thử có ghi dữ liệu lên cơ sở dữ liệu sản xuất.

### Bước 6: Khép kín thay đổi trong CI và triển khai

Cập nhật tệp khai báo cùng tệp khóa theo công cụ của dự án. Kiểm tra diff để phát hiện các gói thay đổi ngoài dự kiến. CI nên dựng môi trường sạch từ đầu vào được quản lý, chạy kiểm tra metadata rồi chạy kiểm thử.

Đối với container hoặc nhiều môi trường triển khai, kiểm chứng trên nền tảng mục tiêu, không chỉ trên máy phát triển. Giữ lại bản triển khai trước để có thể quay lui nếu hành vi thực tế có vấn đề. Một bộ phụ thuộc cài được trên máy cá nhân chưa phải bằng chứng rằng image sản xuất đã dùng đúng bộ đó.

## 8. Sản phẩm mẫu: chẩn đoán và kiểm chứng một phương án sửa

### Bối cảnh, đầu vào và sản phẩm đầu ra

Nhóm phát triển API và tiến trình nền cần quyết định có nâng `web-layer` từ 1.4 lên 1.6 hay không, trong khi giữ `task-layer==2.0`. Dùng đúng các gói giả định đã phân tích: môi trường hiện có `schema-kit==2.4`, `http-transport==1.8`. Các bản phát hành khả dụng là:

| Gói | Ứng viên đã xác nhận cài được trên môi trường mục tiêu |
|---|---|
| `schema-kit` | 1.9, 2.1, 2.2, 2.4, 3.0 |
| `http-transport` | 1.5, 1.6, 1.8, 2.0 |

Metadata của `task-layer==2.0` trong tình huống này còn yêu cầu `http-transport>=1.6,<2.0`. Sản phẩm là tệp `diagnose_dependencies.py` chạy độc lập bằng thư viện chuẩn Python, in ra cạnh bị vi phạm, chứng minh tập cũ vô nghiệm và đưa ra một lựa chọn cho tập mới. **Không cài các tên gói giả định này từ kho công khai.**

### Mã hoàn chỉnh

Chương trình chỉ xử lý dữ kiện phiên bản hai thành phần `major.minor` và khoảng đóng trái, mở phải. Tuple `(2, 4)` ở đây biểu diễn bản 2.4, không phải số thập phân; đây không phải bộ giải PEP 440 tổng quát và không thay pip trong dự án thật.

```python
import argparse


RULES = {
    "web-layer==1.4": {
        "schema-kit": ((1, 8), (2, 0)),
        "http-transport": ((1, 5), (2, 0)),
    },
    "web-layer==1.6": {
        "schema-kit": ((2, 2), (3, 0)),
        "http-transport": ((1, 7), (2, 0)),
    },
    "task-layer==2.0": {
        "schema-kit": ((2, 1), (3, 0)),
        "http-transport": ((1, 6), (2, 0)),
    },
}
AVAILABLE = {
    "schema-kit": [(1, 9), (2, 1), (2, 2), (2, 4), (3, 0)],
    "http-transport": [(1, 5), (1, 6), (1, 8), (2, 0)],
}
INSTALLED = {"schema-kit": (2, 4), "http-transport": (1, 8)}


def version_text(version):
    return ".".join(str(part) for part in version)


def choose_versions(parents, available):
    packages = sorted({name for parent in parents for name in RULES[parent]})
    result = {}
    for name in packages:
        bounds = [RULES[parent][name] for parent in parents if name in RULES[parent]]
        valid = [
            version for version in available.get(name, [])
            if all(lower <= version < upper for lower, upper in bounds)
        ]
        if not valid:
            raise ValueError(f"không có ứng viên hợp lệ cho {name}")
        result[name] = max(valid)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--empty-schema", action="store_true")
    args = parser.parse_args()
    available = {name: list(versions) for name, versions in AVAILABLE.items()}
    if args.empty_schema:
        available["schema-kit"] = []

    before = ["web-layer==1.4", "task-layer==2.0"]
    after = ["web-layer==1.6", "task-layer==2.0"]
    for parent in before:
        for name, (lower, upper) in RULES[parent].items():
            if not lower <= INSTALLED[name] < upper:
                print(f"Vi phạm: {parent} -> {name}=={version_text(INSTALLED[name])}")
    try:
        choose_versions(before, available)
    except ValueError as error:
        print(f"Trước sửa: {error}")
    try:
        plan = choose_versions(after, available)
    except ValueError as error:
        print(f"Sau sửa: {error}; chưa được phát hành")
        return 2
    print("Sau sửa: tập metadata có nghiệm trong danh sách ứng viên")
    for name, version in sorted(plan.items()):
        print(f"{name}=={version_text(version)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

Lưu mã vào tệp nêu trên và chạy trong môi trường học tập:

```bash
python diagnose_dependencies.py
```

Đầu ra dự kiến theo dữ kiện, không phải log của một lần cài gói thực:

```text
Vi phạm: web-layer==1.4 -> schema-kit==2.4
Trước sửa: không có ứng viên hợp lệ cho schema-kit
Sau sửa: tập metadata có nghiệm trong danh sách ứng viên
http-transport==1.8
schema-kit==2.4
```

Mã thoát dự kiến là 0. Phương án giữ `task-layer==2.0`, đổi đúng một phụ thuộc trực tiếp thành `web-layer==1.6`, chọn `schema-kit==2.4` và `http-transport==1.8`. Với dự án thật, ghi thay đổi vào khai báo, tạo lại lock bằng công cụ dự án rồi thực hiện đầy đủ các bước cài sạch, `pip check` và kiểm thử ở mục 7. Kết quả mô phỏng không chứng minh API hay job nền đã tương thích hành vi.

### Phân tích thiết kế và nhánh ngoại lệ

1. **Giữ cả hai gói cha khi lọc ứng viên:** hàm `all` kiểm tra đồng thời mọi khoảng có hiệu lực trên từng gói chung. Cách này tránh chọn bản chỉ làm hài lòng nhánh được cài sau.
2. **Đổi một gói trực tiếp, kiểm tra cả hai gói bắc cầu:** nâng `web-layer` tạo giao `[2.2,3.0)` cho `schema-kit`, còn `http-transport` phải nằm trong `[1.7,2.0)`. Giữ task-layer giúp giới hạn phạm vi thay đổi cần kiểm thử.
3. **Tách danh sách phát hành khỏi các khoảng:** một giao không rỗng vẫn có thể không chứa bản nào lấy được từ nguồn gói phù hợp nền tảng. `available` là dữ liệu đầu vào đã được xác nhận, không phải các phiên bản tự suy ra từ cận khoảng.
4. **Chọn `max` chỉ là quy tắc minh họa có công bố:** trong danh sách hữu hạn này, nó cho kết quả xác định để tự đối chiếu. Không suy rộng thành lời khuyên luôn chọn bản mới nhất; dự án thật còn phải xét hỗ trợ, bảo mật, thay đổi API và chính sách khóa phiên bản.

Nhánh ngoại lệ: giả lập nguồn không có ứng viên `schema-kit` bằng lệnh sau:

```bash
python diagnose_dependencies.py --empty-schema
```

Lúc này chương trình vẫn chỉ ra vi phạm của môi trường ban đầu, nhưng kết thúc với dòng `Sau sửa: không có ứng viên hợp lệ cho schema-kit; chưa được phát hành` và mã thoát 2. Nó không trả một kế hoạch một phần hay ghi đè tệp khai báo. Trong dự án thật, kiểm tra nguồn gói, `Requires-Python` và nền tảng; không ép cài bằng `--no-deps` để bỏ qua nhánh này.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Cài lần lượt `web-layer==1.4` rồi `task-layer==2.0`, thấy cả hai lệnh thành công nên kết luận hết lỗi | Phiên bản gói chung cuối cùng có thể phá yêu cầu của nhánh được cài trước | Sai: đánh giá từng lệnh riêng. Đúng: giải cả hai yêu cầu cùng lúc trong môi trường sạch và chạy `python -m pip check` sau cài. |
| Thêm `schema-kit==2.4` vào constraints để cố vượt yêu cầu `<2.0` | Constraint chỉ thu hẹp ứng viên; tập yêu cầu vẫn vô nghiệm | Đổi gói cha có metadata tương thích, chẳng hạn bản giả định `web-layer==1.6`, rồi tính lại giao trước khi tạo lock. |
| Chạy `pip list` ở môi trường A nhưng khởi động ứng dụng bằng Python của môi trường B | Cây được đọc không thuộc ứng dụng đang lỗi; bản sửa không tác động đúng chỗ | In `sys.executable`, dùng cùng executable với `-m pip` và với lệnh khởi động ứng dụng; không dựa riêng vào tên prompt shell. |
| Thấy `pip check` đạt thì bỏ kiểm thử API và tác vụ nền | Metadata hợp lệ không phát hiện API bị đổi, lỗi giải tuần tự hay sai logic nghiệp vụ | Chạy thêm kiểm thử dữ liệu hợp lệ/không hợp lệ ở API và một luồng chuyển dữ liệu sang job nền; không triển khai nếu kiểm thử thất bại. |
| Cố đọc cây đã cài để kết luận về một lần giải mới thất bại | Môi trường hiện tại không chứa đầy đủ trạng thái giả định mà bộ giải chưa cài được | Dùng đoạn `The conflict is caused by` của lần cài lỗi, đối chiếu khai báo/lock/constraints; dùng cây đã cài cho trạng thái thực tế, ghi rõ hai nguồn khác nhau. |
| Sao chép nguyên cây từ Linux sang Windows hoặc bỏ qua extras | Các marker và chức năng tùy chọn làm thay đổi cạnh có hiệu lực | Ghi Python, nền tảng và extras; đánh giá lại marker trên môi trường đích rồi giải và kiểm thử tại đó. |
| Xóa cache, dùng `--force-reinstall` hoặc sửa metadata để chữa giao rỗng | Các thao tác này không tạo phiên bản đáp ứng đồng thời hai khoảng; sửa metadata còn làm mất bằng chứng | Giữ log nguyên nhân, truy gói cha bằng cây ngược, đổi khai báo có kiểm soát rồi tái tạo môi trường; không sửa `site-packages` như một bản vá. |

## Bài thực hành

Các bài độc lập, tăng dần từ đọc cây đến xử lý biên và tổng hợp phương án sửa. Tên gói và metadata trong cả bốn bài đều là dữ liệu học tập giả định; không cần cài chúng từ Internet.

### Bài 1. Đọc hai chiều của đồ thị

Ứng dụng chỉ khai báo trực tiếp `api-front==3.0` và `audit-client==1.2`. Metadata và trạng thái cài như sau:

```text
api-front==3.0 -> net-kit>=1.4,<2.0
audit-client==1.2 -> net-kit>=1.6,<2.0
Đã cài: api-front==3.0, audit-client==1.2, net-kit==1.8
```

Đầu ra cần nộp: danh sách phụ thuộc trực tiếp/bắc cầu, hai đường đi xuôi đến `net-kit`, danh sách gói cha trong cây ngược và kết luận từng cạnh có vi phạm hay không kèm lý do. Không suy ra phụ thuộc trực tiếp từ hình thức đầu ra của công cụ.

### Bài 2. Tính ứng viên tại cận và bản bị loại

Hai gói cha cùng yêu cầu `render-core`. Gói thứ nhất đặt `>=2.4,<2.5`; gói thứ hai đặt `>=2.4.1,<3.0,!=2.4.2`. Những bản cài được là 2.4, 2.4.1, 2.4.2, 2.4.3 và 2.5.0. Chỉ xét các bản phát hành thường này, không có extras hoặc marker.

Đầu ra cần nộp: giao ràng buộc, danh sách bản còn hợp lệ và giải thích vì sao từng bản còn lại bị loại. Đánh giá thêm constraint `render-core==2.4.2` có cho nghiệm hay không; nếu không, đề xuất một constraint cụ thể không mâu thuẫn với cả hai gói cha.

### Bài 3. Marker có hiệu lực nhưng không có bản cài được

Môi trường đích là Linux, Python 3.12, không bật extra nào. Hai khai báo giả định:

```text
legacy-adapter==1.0 -> format-core>=1.0,<2.0; python_version < "3.11"
report-engine==4.0 -> format-core>=2.2,<3.0
```

Kho được phép chỉ có `format-core==2.1` hỗ trợ Python 3.12 và `format-core==2.4` với `Requires-Python: <3.12`. Không có bản nào khác, không dùng nguồn phụ và không thay Python mục tiêu.

Đầu ra cần nộp: bảng cạnh hoạt động/không hoạt động, giao ràng buộc hoạt động, ứng viên thực sự cài được và quyết định có thể phát hành hay chưa. Giải thích vì sao constraint `format-core==2.4` không khắc phục được vấn đề, đồng thời nêu thông tin cần cung cấp cho nhóm phụ trách phụ thuộc để tìm phương án sửa.

### Bài 4. Tổng hợp: truy nguyên rồi mới sửa

Một ứng dụng API và tiến trình nền dùng chung môi trường Python. Toàn bộ tên gói, phiên bản và metadata dưới đây là dữ liệu giả định, không cần tải chúng từ kho gói.

Phụ thuộc trực tiếp:

```text
web-layer==1.4
task-layer==2.0
```

Metadata khả dụng:

| Bản phát hành | Yêu cầu |
|---|---|
| `web-layer==1.4` | `schema-kit>=1.8,<2.0`; `http-transport>=1.5,<2.0` |
| `web-layer==1.6` | `schema-kit>=2.2,<3.0`; `http-transport>=1.7,<2.0` |
| `task-layer==2.0` | `schema-kit>=2.1,<3.0`; `http-transport>=1.6,<2.0` |

Các ứng viên của `schema-kit` là 1.9, 2.1, 2.2, 2.4 và 3.0. Các ứng viên của `http-transport` là 1.5, 1.6, 1.8 và 2.0. Giả sử tất cả các ứng viên này đều cài được trên Python và nền tảng mục tiêu, không có yêu cầu hay marker nào khác.

Môi trường hiện tại được cài thủ công với `schema-kit==2.4` và `http-transport==1.8`.

Hãy trả lời:

1. Vẽ cây xuôi và cây ngược quanh `schema-kit`.
2. Phụ thuộc nào của môi trường hiện tại bị vi phạm? Phụ thuộc nào vẫn thỏa mãn?
3. Có sửa được bằng cách chỉ đổi constraint của `schema-kit` mà giữ nguyên hai gói trực tiếp ban đầu không? Chứng minh bằng giao các khoảng.
4. Nếu chọn nâng `web-layer` lên 1.6, tập ứng viên hợp lệ của hai gói dùng chung là gì?
5. Nêu các lệnh cần dùng để xác nhận interpreter, tìm bên đặt yêu cầu và kiểm tra sau khi sửa.
6. Đề xuất hai kiểm thử hành vi quan trọng trước khi triển khai.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

#### Bài 1

Phụ thuộc trực tiếp là `api-front` và `audit-client`, vì đề bài nêu rõ ứng dụng khai báo chúng. `net-kit` là phụ thuộc bắc cầu. Hai đường xuôi là ứng dụng → `api-front` → `net-kit` và ứng dụng → `audit-client` → `net-kit`; cây ngược từ `net-kit==1.8` phải có cả `api-front==3.0` lẫn `audit-client==1.2`.

Không cạnh nào vi phạm: 1.8 thuộc cả `[1.4,2.0)` và `[1.6,2.0)`. Đây mới là kết luận về metadata trong dữ kiện, chưa khẳng định hành vi ứng dụng đúng.

#### Bài 2

Giao là `>=2.4.1,<2.5,!=2.4.2`, nên các bản hợp lệ là **2.4.1 và 2.4.3**. Bản 2.4 thấp hơn cận 2.4.1 của gói thứ hai; 2.4.2 bị loại đích danh; 2.5.0 chạm cận trên mở của gói thứ nhất nên không được nhận.

Constraint `==2.4.2` làm tập ứng viên rỗng do mâu thuẫn với `!=2.4.2`. Constraint `render-core==2.4.3` phù hợp trong danh sách đã cho vì thuộc cả hai dải và không bị loại. Vẫn cần kiểm thử trước khi đưa lựa chọn này vào lock thực tế.

#### Bài 3

Cạnh `legacy-adapter` → `format-core` không hoạt động vì `3.12 < 3.11` là sai theo marker phiên bản. Cạnh từ `report-engine` hoạt động, cho dải `[2.2,3.0)`. Không có xung đột giữa hai khoảng đang hoạt động; vấn đề là **không có ứng viên cài được**: 2.1 nằm ngoài dải, còn 2.4 không hỗ trợ Python 3.12.

Chưa được phát hành. Constraint `==2.4` không sửa `Requires-Python` của bản phát hành. Gửi nội bộ bảng marker, Python/nền tảng đích, nguồn được phép, metadata `Requires-Python` và log lỗi cho nhóm phụ trách; cần một bản `format-core` tương thích hoặc bản gói cha được hỗ trợ với dải khác, rồi giải lại. Không đề xuất hạ Python hay thêm kho ngoài vì đề bài đã cố định hai điều kiện này.

#### Bài 4

1. Cây xuôi có hai đường đến `schema-kit`: qua `web-layer` và qua `task-layer`. Cây ngược từ `schema-kit` chỉ ra cả hai bên yêu cầu, không chỉ nhánh đang thỏa mãn:

   ```text
   Xuôi:
   Ứng dụng
   ├── web-layer==1.4 -> schema-kit [required: >=1.8,<2.0, installed: 2.4]
   └── task-layer==2.0 -> schema-kit [required: >=2.1,<3.0, installed: 2.4]

   Ngược:
   schema-kit==2.4
   ├── web-layer==1.4 [requires: >=1.8,<2.0]
   └── task-layer==2.0 [requires: >=2.1,<3.0]
   ```

2. `schema-kit==2.4` vi phạm `web-layer==1.4`, nhưng thỏa mãn `task-layer==2.0`. `http-transport==1.8` thỏa mãn cả hai dải ban đầu.
3. Không. `[1.8,2.0)` và `[2.1,3.0)` có giao rỗng. Thêm constraint chỉ thu hẹp tập ứng viên, không tạo ứng viên mới.
4. Với `web-layer==1.6`, giao của `schema-kit` là `[2.2,3.0)`, nên chọn được 2.2 hoặc 2.4 từ danh sách đề bài. Giao của `http-transport` là `[1.7,2.0)`, nên chỉ 1.8 hợp lệ trong danh sách đã cho.
5. Trong môi trường tái hiện thực tế, xác nhận bằng `python -c "import sys; print(sys.executable); print(sys.version)"` và `python -m pip --version`. Dùng `python -m pip check`, `python -m pip inspect` và, nếu đã quản lý công cụ chẩn đoán, `python -m pipdeptree --reverse --packages schema-kit` để đọc gói cha. Sau thay đổi, cài lại từ khai báo/lock trong môi trường sạch, chạy `python -m pip check` và lệnh kiểm thử của dự án. Tên `schema-kit` chỉ dùng trong dữ kiện giả định; không cài nó từ kho công khai để thực hiện bài.
6. Hai ví dụ phù hợp: kiểm tra API nhận dữ liệu hợp lệ/không hợp lệ theo schema; kiểm tra một job nền nhận dữ liệu từ API và xử lý đúng. Nếu thay đổi chạm cả thư viện HTTP, bổ sung kiểm thử tích hợp với dịch vụ giả lập, gồm timeout và phản hồi lỗi.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng một tên gói xuất hiện ở hai nhánh cây không đồng nghĩa với việc có thể cài hai phiên bản riêng trong cùng môi trường?
2. Khi nào phải dùng log bộ giải thay vì chỉ dựa vào cây phụ thuộc đã cài để phân tích lỗi?
3. `pip check` thành công chứng minh điều gì và chưa chứng minh điều gì?
4. Vì sao `~=2.4` và `~=2.4.1` có thể tạo ra tập ứng viên khác nhau?
5. Tại sao tệp constraints không tự cài một gói và cũng không thể ghi đè metadata yêu cầu của gói cha?
6. Nếu ứng dụng dùng trực tiếp API của một thư viện bắc cầu, vì sao nên khai báo nó là phụ thuộc trực tiếp?
7. Tách API và worker thành hai lệnh khởi động nhưng vẫn dùng cùng virtual environment có giải quyết được hai dải vô nghiệm không? Khi nào việc tách mới có tác dụng?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Công cụ trải đồ thị thành cây nên một node chung được lặp ở nhiều nhánh. Trong môi trường thông thường, một distribution có một phiên bản được chọn; phiên bản đó phải thỏa mãn đồng thời yêu cầu từ mọi gói cha đang có hiệu lực.
2. Khi lần cài mới chưa giải được hoặc chưa hoàn tất, cây đã cài chỉ là trạng thái cũ. Log nguyên nhân của bộ giải mới mô tả các yêu cầu và ứng viên của lần thất bại; cần đối chiếu log với khai báo, lock và constraints.
3. Nó chứng minh các distribution đã cài không thiếu hoặc sai phiên bản phụ thuộc theo metadata mà lệnh kiểm tra. Nó không chứng minh tương thích API, tính đúng của nghiệp vụ hay việc kết nối cơ sở dữ liệu thành công, vì không chạy các luồng đó.
4. `~=2.4` tương ứng `>=2.4,==2.*`, còn `~=2.4.1` là `>=2.4.1,==2.4.*`. Số thành phần được giữ lại trong tiền tố tương thích khác nhau nên cận trên khác nhau; không được đọc chúng như hai cách viết của cùng một dải.
5. Constraints là bộ lọc trên các yêu cầu được đưa vào lần giải, không phải danh sách yêu cầu cài. Phiên bản đã lọc vẫn phải được mọi gói cha chấp nhận, nên thêm constraint chỉ thu hẹp chứ không nới metadata của các gói đó.
6. Nếu không khai báo, ứng dụng dựa vào việc một thư viện khác tình cờ kéo gói đó vào. Khi nhánh bắc cầu thay đổi, gói có thể biến mất hoặc đổi phiên bản ngoài dự kiến; khai báo trực tiếp làm nhu cầu thực của ứng dụng được bộ giải xét đến.
7. Không, hai lệnh vẫn dùng chung bộ distribution và phải tìm một phiên bản đáp ứng cả hai dải. Việc tách chỉ có tác dụng khi mỗi thành phần có môi trường, bộ phụ thuộc/lock và bản triển khai riêng, đồng thời giao tiếp qua ranh giới API/queue đã kiểm thử hợp đồng.

</details>

## Checklist trước khi xuất bản

Chỉ đánh dấu khi có bằng chứng từ đúng môi trường và đúng phiên bản khai báo dùng để triển khai:

- [ ] Đã ghi `sys.executable`, phiên bản Python và vị trí pip; lệnh cài, cây phụ thuộc và ứng dụng đều dùng đúng interpreter mục tiêu.
- [ ] Đã lưu lệnh lỗi và đoạn nguyên nhân đầy đủ; log chia sẻ không chứa token hoặc thông tin đăng nhập vào kho riêng.
- [ ] Đã phân biệt tập phụ thuộc trực tiếp trong khai báo với các gói bắc cầu và gói cài thủ công trong môi trường.
- [ ] Đã tìm đủ gói cha của thư viện chung bằng metadata/cây ngược và đánh giá đúng marker, extras, nhóm phụ thuộc liên quan.
- [ ] Đã ghi giao các ràng buộc cũ/mới, kiểm tra cả cận mở và bản bị loại; không chỉ ghi rằng lệnh cài đã thành công.
- [ ] Đã xác nhận có ứng viên thực tế từ nguồn được phép, hỗ trợ Python và nền tảng triển khai; xử lý rõ trường hợp giao không rỗng nhưng không có bản cài được.
- [ ] Đã sửa tệp khai báo và cập nhật lock bằng công cụ quản lý của dự án; diff không chứa gói hoặc nguồn thay đổi ngoài dự kiến chưa được giải thích.
- [ ] Đã tái tạo môi trường sạch trên nền tảng mục tiêu và cài thành công từ đầu vào được quản lý, không dựa vào gói còn sót từ lần cài cũ.
- [ ] `python -m pip check` đạt; không dùng `--no-deps`, cài đè tuần tự hoặc sửa metadata như biện pháp che xung đột.
- [ ] Kiểm thử hành vi liên quan đã đạt, gồm đầu vào lỗi/biên và luồng tích hợp API–job nếu có; không ghi dữ liệu lên cơ sở dữ liệu sản xuất để thử.
- [ ] CI dựng và kiểm tra đúng bộ phụ thuộc mới; đã ghi lại phạm vi thay đổi cùng bản triển khai trước có thể quay lui.

## 9. Tổng kết

Điểm cốt lõi là giữ riêng ba kết luận: **chọn được phiên bản**, **môi trường nhất quán theo metadata**, và **ứng dụng chạy đúng**. Đọc cây phụ thuộc giúp tìm nơi cần thay đổi; ràng buộc phiên bản giúp chứng minh phương án; môi trường sạch cùng kiểm thử giúp biến phương án thành một bản phát hành có thể tin cậy.

## Tài liệu tham khảo

- [pip: Dependency Resolution](https://pip.pypa.io/en/stable/topics/dependency-resolution/) — Tra cách bộ giải quay lui, nguyên nhân `ResolutionImpossible` và cách thu hẹp tập yêu cầu có xung đột.
- [pip: pip check](https://pip.pypa.io/en/stable/cli/pip_check/) — Tra phạm vi kiểm tra phụ thuộc của môi trường đã cài, đầu ra và mã thoát để dùng trong CI.
- [Python Packaging User Guide: Version specifiers](https://packaging.python.org/en/latest/specifications/version-specifiers/) — Tra quy tắc phiên bản và các toán tử như `~=`, `==`, `!=`, bao gồm các trường hợp không thể so sánh như số thập phân.
- [Python Packaging User Guide: Dependency specifiers](https://packaging.python.org/en/latest/specifications/dependency-specifiers/) — Tra cú pháp yêu cầu, extras và environment markers để xác định cạnh nào có hiệu lực.
- [pipdeptree: kho mã nguồn và hướng dẫn chính thức](https://github.com/tox-dev/pipdeptree) — Tra cách xem cây xuôi, `--reverse`, lọc `--packages` và chế độ cảnh báo thất bại.
