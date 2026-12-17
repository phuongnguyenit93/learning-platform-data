# Requirements, constraints và vai trò khác nhau trong việc cài đặt

> **Trọng tâm bài học:** Requirements xác định những gói môi trường cần cài; constraints chỉ giới hạn phiên bản của những gói thực sự được yêu cầu trực tiếp hoặc gián tiếp. **Nguyên tắc cốt lõi:** Bộ phiên bản được chọn phải thỏa đồng thời mọi điều kiện, không có cơ chế constraints ghi đè requirements và không thể suy ra tính tái lập chỉ từ tên file.

## Mục tiêu học tập

- Phân biệt tác dụng của `-r` và `-c`, kể cả khi hai file chứa cùng một dòng tên gói.
- Tính giao các khoảng phiên bản của requirements, metadata phụ thuộc và constraints để phát hiện xung đột.
- Thiết kế các đầu vào runtime và kiểm thử dùng chung chính sách phiên bản mà không kéo công cụ dev vào triển khai.
- Kiểm chứng một lần cài bằng môi trường sạch, `pip check`, kiểm thử hành vi và smoke test runtime.
- Phân biệt giới hạn phiên bản, snapshot môi trường và quy trình chốt bộ phụ thuộc cho phát hành.

Một ứng dụng Python có thể chạy tốt trên máy lập trình viên nhưng không cài được trong CI, hoặc được triển khai với một bộ thư viện khác. Nguyên nhân thường không nằm ở câu lệnh `pip install` mà ở việc dự án chưa phân biệt ba điều: **cần cài gì**, **được phép chọn những phiên bản nào** và **đã kiểm chứng chính xác môi trường nào**.

Requirements và constraints giải quyết hai điều đầu theo hai vai trò khác nhau. Phân biệt chúng giúp dự án tổ chức phụ thuộc cho công cụ dòng lệnh, dịch vụ web, tác vụ nền và các môi trường kiểm thử mà không biến mỗi thay đổi phiên bản thành một lần sửa hàng loạt danh sách cài đặt.

## 1. Mô hình tư duy: yêu cầu cài đặt và giới hạn lựa chọn

Trong bài này, “requirements” chủ yếu chỉ các đầu vào dạng requirements file mà `pip` đọc bằng `-r`; “constraints” chỉ constraints file được truyền bằng `-c`.

| Câu hỏi | Đầu vào phù hợp | Ý nghĩa |
|---|---|---|
| Ứng dụng hoặc môi trường cần cài gói nào? | Requirements | Đưa gói vào tập yêu cầu cần giải quyết |
| Nếu một gói xuất hiện trong quá trình giải phụ thuộc, phiên bản của nó bị giới hạn thế nào? | Constraints | Thu hẹp các phiên bản được phép chọn |
| Lần cài trước có những phiên bản nào? | Bản ghi môi trường, chẳng hạn đầu ra `pip freeze` | Ghi lại trạng thái đã cài, không tự giải thích lý do cần từng gói |
| Bộ phụ thuộc nào đã được chốt và kiểm thử để phát hành? | Bộ phiên bản đã giải cùng quy trình kiểm chứng | Cần được quản lý theo môi trường đích và quy trình của dự án |

Ví dụ:

```text
# requirements.txt
click>=8.1,<9
rich>=13,<14
```

```text
# constraints.txt
click<8.2
rich<13.10
```

Cài đặt bằng:

```bash
python -m pip install -r requirements.txt -c constraints.txt
```

Lệnh này yêu cầu cài `click`, `rich` và những phụ thuộc mà chúng cần. Đồng thời, phiên bản của hai gói phải thỏa mãn **cả** requirements lẫn constraints.

Các dải phiên bản trong bài chỉ minh họa cách diễn giải. Chúng không phải khuyến nghị chọn phiên bản mới nhất, an toàn nhất hoặc phù hợp với mọi dự án. Khi áp dụng, cần chọn bộ phiên bản đã được kiểm tra cho Python và hệ điều hành của ứng dụng.

### Quy tắc quan trọng nhất

> Một dòng trong constraints không tự tạo ra yêu cầu cài gói đó.

Nếu `constraints.txt` chứa thêm:

```text
pytest<9
```

nhưng ứng dụng không yêu cầu `pytest` và không có phụ thuộc nào kéo nó vào, `pytest` sẽ không được cài chỉ vì dòng này. Ngược lại, một dòng `pytest<9` trong requirements là yêu cầu cài `pytest` với giới hạn phiên bản tương ứng.

## 2. Requirements file diễn đạt những gì?

### 2.1. Tên file không quyết định vai trò

`requirements.txt` là tên thường dùng, không phải tên bắt buộc. Các file sau đều có thể là requirements file:

```text
requirements-runtime.txt
requirements-dev.txt
requirements-test.txt
requirements.in
```

Điều quyết định là cách gọi công cụ:

```bash
python -m pip install -r requirements-runtime.txt
```

Tương tự, `constraints.txt` chỉ là một tên quy ước. Một file tên `versions.txt` được truyền qua `-c` vẫn đóng vai trò constraints.

Đuôi `.in` thường được một số dự án dùng cho danh sách phụ thuộc đầu vào do con người quản lý. Bản thân `pip` không tự hiểu `.in` là “chưa khóa” và `.txt` là “đã khóa”. Hai file có cùng nội dung nhưng được truyền qua cùng `-r` có cùng vai trò đối với lệnh cài đó.

### 2.2. Dòng yêu cầu có thể chứa giới hạn phiên bản

```text
click
click>=8.1
click>=8.1,<9
click==8.1.7
click!=8.1.7
```

Các dòng này minh họa những lựa chọn khác nhau, không phải để cùng đặt vào một file:

- `click`: yêu cầu cài gói nhưng không đặt thêm giới hạn phiên bản ở dòng này.
- `click>=8.1`: cần ít nhất phiên bản 8.1.
- `click>=8.1,<9`: cần phiên bản từ 8.1 trở lên và nhỏ hơn 9.
- `click==8.1.7`: yêu cầu đúng phiên bản nêu ra.
- `click!=8.1.7`: loại riêng một phiên bản khỏi tập được phép chọn.

Một requirement không giới hạn không có nghĩa là “bất kỳ bản nào cũng chạy được”. Nó chỉ có nghĩa là tác giả chưa diễn đạt giới hạn đó trong đầu vào này. Bộ giải vẫn phải xét Python, các phụ thuộc khác và những ứng viên có thể lấy được.

### 2.3. Phụ thuộc có điều kiện và extras

Một ứng dụng có thể cần gói hỗ trợ chỉ trên một số phiên bản Python:

```text
# requirements-runtime.txt
click>=8.1,<9
rich>=13,<14
tomli>=2; python_version < "3.11"
```

Ở đây `tomli` là một yêu cầu có điều kiện. Dòng này phù hợp khi mã ứng dụng thật sự dùng nó làm phương án thay thế cho chức năng đọc TOML trên Python cũ. Nó không khiến một ứng dụng vốn không hỗ trợ Python cũ tự nhiên trở nên tương thích.

Một gói cũng có thể cung cấp nhóm phụ thuộc tùy chọn, thường gọi là extras:

```text
package-name[feature]>=1,<2
```

Dòng trên chỉ minh họa cú pháp, không phải tên gói để sao chép cài đặt. Yêu cầu extra thuộc về requirements vì nó thể hiện tính năng cần cài. Constraints không phải nơi yêu cầu extras.

Requirements file của `pip` còn có thể chứa tham chiếu file khác, chỉ dẫn cài editable hoặc đường dẫn tới gói cục bộ. Không nên vì vậy xem toàn bộ nội dung một requirements file là tập metadata di động cho mọi công cụ đóng gói. Cú pháp điều khiển lệnh cài của `pip` và khai báo phụ thuộc trong metadata dự án có những mục đích khác nhau.

## 3. Constraints thu hẹp nghiệm, không ghi đè yêu cầu

Giả sử requirements có:

```text
click>=8.1,<9
```

Và constraints có:

```text
click<8.2
```

Điều kiện hiệu lực là:

```text
click>=8.1,<8.2
```

Sơ đồ dưới đây biểu diễn các điều kiện cần thỏa, không khẳng định thứ tự triển khai nội bộ của bộ giải:

```mermaid
flowchart TD
    A["Phiên bản ứng viên"] --> B{"Thỏa yêu cầu trực tiếp?"}
    B -- "Có" --> C{"Thỏa yêu cầu phụ thuộc gián tiếp?"}
    C -- "Có" --> D{"Thỏa constraints?"}
    D -- "Có" --> E{"Phù hợp Python, nền tảng và nguồn gói?"}
    E -- "Có" --> F["Có thể tham gia bộ phiên bản được chọn"]
    B -- "Không" --> G["Loại ứng viên hoặc xét tổ hợp khác"]
    C -- "Không" --> G
    D -- "Không" --> G
    E -- "Không" --> G
```

### 3.1. Hai giới hạn xung đột không tạo ra quyền ưu tiên

Nếu requirements là:

```text
click>=8.1,<9
```

nhưng constraints là:

```text
click<8
```

thì không có phiên bản nào thỏa cả hai. `pip` phải báo không giải được yêu cầu thay vì âm thầm chọn một phía.

Không có quy tắc “constraints thắng requirements”. Cũng không nên suy ra rằng file viết sau, dòng cuối hoặc gói cài sau sẽ là cách hợp lệ để giải xung đột. Khi nhiều điều kiện áp dụng cho cùng một gói trong một lần giải, chúng phải có nghiệm chung.

### 3.2. Constraints có thể tác động tới phụ thuộc gián tiếp

Xét một đồ thị giả định dùng riêng để phân tích:

```text
Ứng dụng
  └── web-client >= 4, < 5
        └── transport-core >= 2, < 4
```

Các tên và phiên bản trong đồ thị này là dữ liệu giả định, không phải các gói cần cài từ kho công khai.

Nếu constraints đặt:

```text
transport-core<3
```

thì phiên bản của `transport-core` phải nằm trong giao của hai điều kiện:

```text
>=2,<4  ∩  <3  =  >=2,<3
```

Ứng dụng không cần thêm `transport-core` vào requirements chỉ để giới hạn nó. Nó được cài vì `web-client` cần, còn constraints chỉ giới hạn phiên bản được chọn.

Nếu phiên bản `web-client` được chọn lại yêu cầu `transport-core>=3`, constraint `<3` làm tổ hợp đó không hợp lệ. Bộ giải có thể tìm phiên bản `web-client` khác thỏa các điều kiện, hoặc báo thất bại nếu không có bộ phù hợp. Constraint không thể buộc một thư viện chạy với phụ thuộc trái metadata của nó.

### 3.3. Constraints là tập con cú pháp, không phải requirements thứ hai

Các dạng phù hợp, dễ kiểm soát trong constraints là tên gói kèm giới hạn:

```text
click<8.2
rich>=13,<13.10
```

Không chuyển nguyên một requirements file phức tạp sang `-c` rồi kỳ vọng mọi dòng giữ nguyên ý nghĩa. Đặc biệt:

- Constraint phải xác định được tên gói bị giới hạn.
- Không đặt yêu cầu editable vào constraints.
- Không dùng extras trong constraints để yêu cầu cài tính năng.
- Không dùng constraints thay cho danh sách những gói phải có.

Nếu cần cài một gói cục bộ hoặc một extra, diễn đạt yêu cầu đó ở đầu vào cài đặt thích hợp. Dùng constraints cho chính sách phiên bản, không dùng nó để che giấu ý định cài đặt.

## 4. Tổ chức runtime, kiểm thử và chính sách phiên bản

Một công cụ dòng lệnh Python có thể dùng `click` để nhận tham số và `rich` để hiển thị kết quả. Bộ kiểm thử cần thêm `pytest`, nhưng máy chạy ứng dụng không nhất thiết cần công cụ này.

Một cấu trúc đơn giản:

```text
project/
├── requirements-runtime.txt
├── requirements-dev.txt
├── constraints.txt
├── src/
└── tests/
```

### 4.1. Danh sách cho lúc chạy

```text
# requirements-runtime.txt
click>=8.1,<9
rich>=13,<14
```

### 4.2. Danh sách cho phát triển và kiểm thử

```text
# requirements-dev.txt
-r requirements-runtime.txt
pytest>=8,<9
```

Dòng `-r` yêu cầu đọc thêm requirements file. Đặt các file như cấu trúc trên và chạy ví dụ từ thư mục gốc dự án để tránh nhầm vị trí file.

### 4.3. Giới hạn dùng chung

```text
# constraints.txt
# Các giới hạn minh họa cho một đợt kiểm thử tương thích.
click<8.2
rich<13.10
pytest<8.4
```

Cài môi trường chạy:

```bash
python -m pip install -r requirements-runtime.txt -c constraints.txt
```

Cài môi trường phát triển:

```bash
python -m pip install -r requirements-dev.txt -c constraints.txt
```

Kết quả quan trọng:

- Môi trường runtime yêu cầu `click` và `rich`, không yêu cầu `pytest`.
- Môi trường dev yêu cầu cả bộ runtime lẫn `pytest`.
- Giới hạn `pytest<8.4` không làm `pytest` xuất hiện trong môi trường runtime.
- Cả hai lần cài đều phải thỏa constraints đối với các gói thực sự tham gia.

Không cần đưa `-c constraints.txt` vào mọi requirements file nếu CI và các lệnh chuẩn của dự án đã truyền nó một cách rõ ràng. Ngược lại, nếu nhóm chọn nhúng `-c` trong requirements để giảm nguy cơ quên, cần thống nhất quy ước đó. Điều quan trọng là mọi đường cài được hỗ trợ phải áp dụng cùng chính sách mong muốn.

### 4.4. Một ranh giới cần giữ rõ

Nếu dự án đã khai báo phụ thuộc runtime trong `pyproject.toml`, tránh duy trì thêm một danh sách runtime độc lập bằng tay mà không có quy trình đồng bộ. Metadata dự án trả lời ứng dụng cần gì để chạy; requirements có thể là đầu vào triển khai hoặc kiểm thử của nhóm.

Ví dụ một lệnh cài dự án hiện tại có áp dụng constraints:

```bash
python -m pip install . -c constraints.txt
```

Lệnh trên giả định dự án có cấu hình đóng gói hợp lệ. Constraints được dùng cho lần cài đó, không tự trở thành chính sách mà mọi người dùng gói sau này đều phải tuân theo.

## 5. Constraints không phải lockfile

### 5.1. Chỉ giới hạn một phần thì vẫn còn nhiều lựa chọn

Với:

```text
click>=8.1,<9
```

và constraint:

```text
click<8.2
```

vẫn có thể tồn tại nhiều phiên bản phù hợp. Cài hôm nay và cài một thời điểm khác có thể cho hai kết quả khác nhau nếu tập ứng viên thay đổi.

Kể cả khi chốt đúng phiên bản các gói trực tiếp, phụ thuộc gián tiếp vẫn có thể thay đổi nếu chưa được chốt. Ngoài ra, cùng một phiên bản gói có thể được phân phối dưới nhiều artifact phù hợp các nền tảng khác nhau.

Vì thế, không thể kết luận “đã có constraints nên triển khai có tính tái lập”. Cần xem thực tế file đã giới hạn đến đâu và quy trình đã kiểm chứng điều gì.

### 5.2. `pip freeze` là bản ghi môi trường đã cài

Có thể ghi lại môi trường hiện tại:

```bash
python -m pip freeze > requirements.snapshot.txt
```

Và dùng file đó như đầu vào cài đặt:

```bash
python -m pip install -r requirements.snapshot.txt
```

Nhưng cần hiểu giới hạn:

- File có thể chứa cả công cụ phát triển, gói thử nghiệm hoặc gói thừa nếu môi trường gốc không sạch.
- Danh sách phiên bản không cho biết gói nào là phụ thuộc trực tiếp và vì sao nó xuất hiện.
- Một số mục có thể là tham chiếu editable hoặc nguồn cục bộ, không phải phiên bản lấy lại được từ mọi máy.
- Snapshot của một nền tảng không tự chứng minh rằng nền tảng khác có artifact tương thích.
- `pip freeze` không tự thêm checksum hay kiểm chứng chất lượng của các gói.

Đừng gọi mọi file chứa `==` là lockfile hoàn chỉnh. Trong quy trình cần tái lập chặt chẽ, hãy làm rõ công cụ tạo bộ phụ thuộc, môi trường đích, mức độ bao phủ phụ thuộc gián tiếp, nguồn artifact và cách kiểm tra tính toàn vẹn.

### 5.3. Phiên bản và hash giải quyết hai vấn đề khác nhau

Pin phiên bản trả lời “chọn bản phát hành nào”. Hash giúp xác minh “artifact nhận được có đúng nội dung dự kiến không”. `pip` có chế độ yêu cầu hash, nhưng một vài dòng đã pin hoặc một vài hash rời rạc không tạo thành bộ cài hoàn chỉnh cho chế độ này. Cần chuẩn bị đầy đủ các yêu cầu và artifact được chấp nhận theo quy trình của dự án.

Bài học thực hành ở đây là phân lớp trách nhiệm:

```text
Ý định phụ thuộc
    → giới hạn tương thích/chính sách
    → giải ra bộ phiên bản cho môi trường đích
    → kiểm thử và kiểm tra artifact
    → phát hành từ bộ đã được duyệt
```

## 6. Quy trình cài đặt và xác minh cho ứng dụng

### Bước 1: Tạo môi trường riêng

```bash
python -m venv .venv
```

Kích hoạt trên shell kiểu POSIX:

```bash
. .venv/bin/activate
```

Hoặc trên PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Từ đây, các lệnh `python -m pip` sử dụng trình thông dịch `python` của môi trường đã kích hoạt. Cách gọi này giảm nhầm lẫn giữa nhiều bản Python và nhiều lệnh `pip` trên máy.

### Bước 2: Cài các đầu vào trong cùng một lần giải

```bash
python -m pip install -r requirements-dev.txt -c constraints.txt
```

Khi cần nhiều nhóm requirements, cũng có thể truyền nhiều `-r` trong cùng lệnh:

```bash
python -m pip install -r requirements-runtime.txt -r requirements-test.txt -c constraints.txt
```

Ví dụ thứ hai chỉ dùng khi dự án thực sự có `requirements-test.txt`. Không chạy nó nguyên xi với cây file ở mục trước.

Giải chung giúp công cụ nhìn thấy các yêu cầu cần phối hợp ngay từ đầu. Cài tuần tự từng nhóm vào một môi trường dùng lâu ngày dễ để lại trạng thái khó phân tích. Constraints cũng không phải một cơ chế giám sát thường trực: lệnh cài sau không tự nhớ mọi constraint đã truyền trong lệnh trước.

### Bước 3: Kiểm tra metadata của môi trường

```bash
python -m pip check
python -m pip list
python -m pip show click
```

- `pip check` kiểm tra các phụ thuộc đã cài có thỏa yêu cầu phiên bản trong metadata không.
- `pip list` cho biết những gói đang có trong môi trường.
- `pip show` hỗ trợ xem thông tin của gói cụ thể.

`pip check` thành công không chứng minh ứng dụng đúng chức năng, không tìm mọi lỗi API và không thay kiểm tra bảo mật.

### Bước 4: Chạy kiểm thử và một đường chạy thật

Trong môi trường dev có `pytest`:

```bash
python -m pytest
```

Sau đó chạy smoke test phù hợp với ứng dụng:

- Với CLI: gọi lệnh trợ giúp và một tác vụ mẫu không làm thay đổi dữ liệu thật.
- Với dịch vụ web: khởi động ứng dụng bằng máy chủ được dự án hỗ trợ, gọi endpoint kiểm tra và thử đường truy cập cơ sở dữ liệu cần thiết.
- Với tác vụ nền: kiểm tra nạp cấu hình, đăng ký tác vụ và thực thi một tác vụ thử trong môi trường cô lập.

Một bộ thư viện có thể thỏa metadata nhưng vẫn gây lỗi hành vi mà chỉ kiểm thử ứng dụng mới phát hiện.

### Bước 5: Kiểm thử riêng môi trường phát hành

Không dùng thành công của môi trường dev để khẳng định runtime đã đầy đủ. Tạo môi trường sạch chỉ với các đầu vào dành cho triển khai và chạy smoke test lại. Nếu ứng dụng vô tình import một công cụ chỉ nằm trong requirements dev, bước này sẽ phát hiện phụ thuộc bị khai báo thiếu.

Trong CI, nên ghi lại phiên bản Python, hệ điều hành, các file đầu vào và bộ phiên bản đã được chọn. Cache giúp tiết kiệm thời gian tải hoặc xây dựng, nhưng cache không thay thế quyết định phiên bản và không phải bằng chứng rằng lần cài mới tái tạo đúng bộ cũ.

## 7. Phân tích lỗi cài đặt theo thứ tự

Khi cài thất bại, đừng bắt đầu bằng việc bỏ toàn bộ constraints. Trước tiên xác định loại thất bại.

| Dấu hiệu | Khả năng cần kiểm tra | Hành động phù hợp |
|---|---|---|
| Hai giới hạn không có giao | Requirement hoặc constraint mâu thuẫn | Đối chiếu từng điều kiện, xác định điều kiện nào còn đúng |
| Không tìm thấy bản phù hợp | Phiên bản, Python, nền tảng hoặc nguồn gói | Kiểm tra môi trường đích và artifact có thể lấy được |
| Bản có tồn tại nhưng xây dựng thất bại | Phụ thuộc có mã native hoặc yêu cầu build | Kiểm tra log build và môi trường biên dịch, không kết luận ngay là lỗi resolver |
| Cài thành công nhưng `pip check` báo lỗi | Môi trường đã có trạng thái không nhất quán | Tái tạo môi trường sạch từ toàn bộ đầu vào |
| Cài và `pip check` đều thành công nhưng app lỗi | Tương thích hành vi chưa được metadata mô tả | Chạy kiểm thử, tìm thay đổi API hoặc cấu hình liên quan |

### Ví dụ đọc một xung đột

Giả sử một ứng dụng giả định yêu cầu:

```text
application-sdk>=5,<6
```

Bản SDK được xét yêu cầu:

```text
transport-core>=3,<4
```

Trong khi constraints là:

```text
transport-core<3
```

Lập luận:

1. `transport-core` được yêu cầu gián tiếp bởi SDK.
2. SDK yêu cầu tập `>=3,<4`.
3. Constraints cho phép tập `<3`.
4. Giao hai tập rỗng, nên tổ hợp này không cài hợp lệ được.
5. Cần xem có phiên bản SDK khác tương thích, có thể nâng giới hạn của `transport-core` sau kiểm thử, hoặc cần thay đổi yêu cầu của ứng dụng.

Không sửa bằng `--no-deps`: tùy chọn đó bỏ việc cài phụ thuộc chứ không làm thư viện tương thích. Cũng không coi việc ép cài một phiên bản rồi bỏ qua lỗi là giải quyết xong.

### Giới hạn tạm thời phải có lý do

Một constraint để tránh hồi quy nên được chú thích rõ, chẳng hạn:

```text
# Giữ nhánh đã qua bộ kiểm thử CLI của dự án.
# Bỏ giới hạn này sau khi kiểm thử tương thích nhánh tiếp theo hoàn tất.
click<8.2
```

Trong dự án thật, bổ sung tham chiếu nội bộ tới lỗi hoặc quyết định kỹ thuật có thật. Đừng bịa số issue, ngày gỡ bỏ hoặc nguyên nhân bảo mật khi chưa xác minh. Constraint không có người phụ trách và điều kiện xem xét lại dễ trở thành một lệnh cấm nâng cấp vĩnh viễn.

## 8. Cập nhật phụ thuộc mà vẫn giữ được kiểm soát

Một lần nâng cấp có thể được tổ chức thành một thay đổi nhỏ, dễ đánh giá:

1. Xác định mục tiêu: hỗ trợ tính năng, sửa lỗi, mở rộng Python hỗ trợ hay xử lý vấn đề đã được xác minh.
2. Xác định requirement trực tiếp và constraint nào đang ngăn bộ phiên bản mới.
3. Thay đổi phạm vi cần thiết, giữ lại lý do cho các giới hạn còn tồn tại.
4. Giải lại trong môi trường sạch cho từng môi trường đích được hỗ trợ.
5. Xem chênh lệch phiên bản của cả phụ thuộc trực tiếp và gián tiếp.
6. Chạy `pip check`, kiểm thử ứng dụng và smoke test triển khai.
7. Lưu bộ đầu vào cùng kết quả kiểm chứng dùng cho phát hành.

Không phải lúc nào cũng nên pin mọi thứ bằng tay trong một requirements file lớn. Với một nhóm nhỏ, requirements trực tiếp kết hợp constraints có chủ đích có thể đủ cho phát triển. Với phát hành cần tái lập chặt, thường cần thêm quy trình tạo và duyệt bộ phiên bản đầy đủ. Chọn mức kiểm soát theo mục đích, không theo tên file.

Nếu triển khai gặp lỗi sau thay đổi phụ thuộc, việc khôi phục phải quay về bộ đã được kiểm chứng, không chỉ đổi lại một dòng trực tiếp rồi để bộ giải chọn lại các phụ thuộc gián tiếp theo tình trạng hiện tại.

## Sản phẩm mẫu: CLI cộng số với môi trường runtime và kiểm thử riêng

### Bối cảnh và bộ đầu vào hoàn chỉnh

Nhóm xây dựng CLI `sum_cli.py` trên CPython 3.11: nhận hai số nguyên trong khoảng đóng `[0, 1000]`, in tổng rồi kết thúc. Runtime cần `click` và `rich`; CI cần thêm `pytest`. Chính sách minh họa giữ `click` dưới 8.2, `rich` dưới 13.10 và `pytest` dưới 8.4. Đây là ví dụ học cách tổ chức đầu vào, không phải bộ phiên bản được chứng nhận cho sản xuất.

Tạo năm file dưới đây trong cùng một thư mục. Chạy các lệnh từ thư mục đó, không cần cấu hình đóng gói vì ví dụ chạy trực tiếp một script.

```text
# requirements-runtime.txt
click>=8.1,<9
rich>=13,<14
```

```text
# requirements-dev.txt
-r requirements-runtime.txt
pytest>=8,<9
```

```text
# constraints.txt
# Các giới hạn phục vụ ví dụ kiểm thử tương thích này.
click<8.2
rich<13.10
pytest<8.4
```

```python
# sum_cli.py
import click
from rich.console import Console


@click.command()
@click.argument("left", type=click.IntRange(0, 1000))
@click.argument("right", type=click.IntRange(0, 1000))
def main(left: int, right: int) -> None:
    """Cộng hai số nguyên không âm, mỗi số không quá 1000."""
    console = Console(markup=False, highlight=False)
    console.print(f"Tổng: {left + right}")


if __name__ == "__main__":
    main()
```

```python
# test_sum_cli.py
from click.testing import CliRunner

from sum_cli import main


def test_normal_input():
    result = CliRunner().invoke(main, ["2", "3"])
    assert result.exit_code == 0
    assert result.output.strip() == "Tổng: 5"


def test_upper_boundary():
    result = CliRunner().invoke(main, ["1000", "1000"])
    assert result.exit_code == 0
    assert result.output.strip() == "Tổng: 2000"


def test_negative_input_is_rejected():
    result = CliRunner().invoke(main, ["--", "-1", "3"])
    assert result.exit_code == 2
    assert "left" in result.output.lower()
```

### Cài, kiểm tra rồi thử đường chạy phát hành

Các lệnh sau dùng đường dẫn Python tường minh trên shell POSIX. Hai tên thư mục môi trường phải chưa tồn tại; nếu đã có, chọn tên mới để phép thử không kế thừa gói cũ. Cần có CPython 3.11 với `venv` và quyền truy cập nguồn gói đã được nhóm chấp thuận.

```bash
python3.11 -m venv .venv-case-dev
.venv-case-dev/bin/python -m pip install -r requirements-dev.txt -c constraints.txt
.venv-case-dev/bin/python -m pip check
.venv-case-dev/bin/python -m pytest -q test_sum_cli.py
.venv-case-dev/bin/python sum_cli.py 2 3

python3.11 -m venv .venv-case-runtime
.venv-case-runtime/bin/python -m pip install -r requirements-runtime.txt -c constraints.txt
.venv-case-runtime/bin/python -m pip check
.venv-case-runtime/bin/python sum_cli.py 2 3
.venv-case-runtime/bin/python -m pip list
```

**Kết quả cần kiểm chứng:** cả hai môi trường chạy CLI cho dòng `Tổng: 5`; môi trường dev vượt qua ba kiểm thử và hai lần `pip check` đều không phát hiện phụ thuộc hỏng. Danh sách runtime không có `pytest` trong môi trường sạch này, dù constraints có dòng giới hạn nó. Phiên bản hiệu lực của `click` nằm trong `>=8.1,<8.2`, `rich` trong `>=13,<13.10`, còn `pytest` của dev trong `>=8,<8.4`; phiên bản cụ thể và các phụ thuộc gián tiếp do lần giải quyết định. Không diễn giải các kết quả kỳ vọng này thành một biên bản chạy thử đã có sẵn.

### Vì sao thiết kế như vậy?

1. **Requirements biểu đạt nhu cầu:** mã runtime import cả `click` và `rich`, nên cả hai được khai báo trực tiếp, không dựa vào việc một gói khác tình cờ kéo chúng vào. `pytest` chỉ được yêu cầu ở nhóm dev vì script không import nó.
2. **Một chính sách, hai tập cài:** dev tham chiếu runtime bằng `-r` để tránh chép tay hai danh sách. Cùng một `-c constraints.txt` giới hạn gói ở cả hai lần cài nhưng không biến công cụ kiểm thử thành phụ thuộc runtime.
3. **Kiểm chứng theo hai lớp:** `pip check` rà metadata, còn ba kiểm thử và smoke test đánh giá hành vi. Môi trường runtime riêng phát hiện lỗi import bị môi trường dev che giấu.
4. **Không đánh đồng khoảng phiên bản với khóa bộ cài:** các file còn khoảng lựa chọn nên chỉ thể hiện chính sách tương thích. Khi phát hành, phải lưu và duyệt bộ đã giải cùng Python, nền tảng và artifact theo mục 5, thay vì tuyên bố ví dụ này đã khóa toàn bộ cây.

### Nhánh ngoại lệ và giới hạn

- Đầu vào `1000 1000` hợp lệ và trả `Tổng: 2000`: giới hạn áp dụng cho từng số đầu vào, không áp dụng cho tổng. Với `-- -1 3`, dấu `--` kết thúc phần tùy chọn để số âm được xét như đối số; Click từ chối `left`, trả mã thoát 2 và không in kết quả tổng. Chuỗi không chuyển được thành số nguyên cũng bị từ chối trước khi hàm `main` chạy.
- Nếu ai đó đổi constraint của `click` thành `<8`, giao với requirement `>=8.1,<9` rỗng. Dừng quy trình ở lỗi cài đặt, không tiếp tục smoke test trên môi trường cài dở. Đối chiếu lý do của hai giới hạn, sửa điều kiện thực sự sai sau đánh giá tương thích rồi tạo môi trường sạch khác để kiểm tra lại; không dùng `--no-deps` hoặc bỏ qua lỗi resolver.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Đặt `pytest<9` chỉ trong constraints rồi kỳ vọng chạy được `python -m pytest`. | Constraint không tạo yêu cầu cài; môi trường sạch thiếu công cụ kiểm thử. | Thêm `pytest>=8,<9` vào requirements dev, cài `-r requirements-dev.txt -c constraints.txt`; giữ runtime không có yêu cầu này. |
| Cho rằng đặt `constraints.txt` ở gốc kho mã khiến mọi lệnh pip tự dùng nó. | Lần cài không tham chiếu file không tự kế thừa chính sách; một lệnh cài sau có thể chọn bản ngoài giới hạn mong muốn. | Chuẩn hóa lệnh `python -m pip install -r requirements-runtime.txt -c constraints.txt` trong CI và hướng dẫn nhóm, hoặc thống nhất tham chiếu `-c` trong đầu vào. Rà lại mọi đường cài được hỗ trợ. |
| Pin gói trực tiếp, chẳng hạn `click==8.1.7`, rồi gọi đó là đã khóa toàn bộ cây. | Phụ thuộc gián tiếp vẫn có thể còn khoảng chọn; cùng phiên bản có thể có nhiều artifact theo nền tảng. | Xem bộ phụ thuộc đã giải cho môi trường đích, chốt đầy đủ theo quy trình phát hành và kiểm tra artifact; không lấy riêng pin trực tiếp làm bằng chứng tái lập. |
| Chỉ cài và kiểm thử trên môi trường cũ có sẵn nhiều gói. | Gói sót che khai báo thiếu; máy mới có thể lỗi import dù máy lập trình viên chạy được. | Tạo venv mới, chỉ cài đầu vào runtime với constraints rồi chạy smoke test; khai báo thêm gói runtime thực sự import nếu bị thiếu. |
| Đặt phụ thuộc của package chỉ trong `requirements.txt` ở kho mã, không khai báo metadata. | Công cụ cài bản phân phối đọc metadata; file requirements không tự trở thành thông tin phụ thuộc của wheel. | Khai báo phụ thuộc runtime trong metadata dự án, chẳng hạn `project.dependencies` của cấu hình `pyproject.toml` phù hợp; dùng requirements cho triển khai/CI và có quy trình tránh hai nguồn bị lệch. |
| Cho rằng constraint runtime kiểm soát mọi phụ thuộc build cô lập. | Môi trường build có yêu cầu riêng; có thể dùng bộ công cụ build khác dù runtime đã bị giới hạn. | Tách phụ thuộc build khỏi runtime, đọc log build và dùng cơ chế kiểm soát build được phiên bản công cụ hỗ trợ. Không coi riêng `-c constraints.txt` là bảo đảm cho mọi môi trường con. |
| Đưa `click<8` xuống cuối constraints để “ghi đè” requirement `click>=8.1,<9`. | Hai tập phiên bản không có giao; thứ tự dòng không giải quyết mâu thuẫn và resolver vẫn thất bại. | Viết rõ phép giao, xác minh yêu cầu nào còn đúng rồi thay đổi giới hạn tương ứng sau kiểm thử. Không ép cài bằng `--no-deps`. |

## Bài thực hành

Các tên gói ở bài 1, 2 và 4 là dữ liệu giả định để phân tích, không phải tên cần cài từ kho công khai. Mỗi bài độc lập và không cần sản phẩm của bài trước.

### Bài 1. Đọc đúng ý nghĩa của hai đầu vào

Requirements chứa `report-cli>=2.4,<3`; constraints chứa `report-cli<2.7` và `chart-core==1.8`. Giả sử không gói nào trong đồ thị yêu cầu `chart-core`. Viết khoảng phiên bản hiệu lực của `report-cli`, quyết định `chart-core` có được yêu cầu cài không và viết một lệnh pip đọc hai file `requirements-runtime.txt`, `constraints.txt` đúng vai trò. Đầu ra gồm khoảng phiên bản, kết luận có lý do và câu lệnh.

### Bài 2. Chẩn đoán xung đột gián tiếp

Ứng dụng yêu cầu `sync-client>=5,<6`. Mọi phiên bản client trong dải này đều yêu cầu `transport-core>=3.2,<4`, trong khi constraints giữ `transport-core<3`. Viết phép giao, kết luận có bộ phiên bản hợp lệ hay không và đề xuất hai hướng xử lý có điều kiện kiểm chứng. Giải thích vì sao đảo thứ tự dòng hoặc dùng `--no-deps` không phải đáp án.

### Bài 3. Thiết kế đầu vào cho hai môi trường

Một CLI CPython 3.11 import `click` và `rich`; bộ kiểm thử dùng `pytest`. Nhu cầu phiên bản lần lượt là `click>=8.1,<9`, `rich>=13,<14`, `pytest>=8,<9`; chính sách chung giới hạn tương ứng `<8.2`, `<13.10`, `<8.4`. Hãy viết đầy đủ nội dung ba file runtime, dev và constraints, hai lệnh cài tương ứng, cùng điều kiện kiểm tra chứng minh runtime không vô tình cần `pytest`. Không chép danh sách runtime sang dev bằng tay.

### Bài 4. Lập kế hoạch nâng cấp và khôi phục

Ứng dụng dùng `api-kit>=1,<2` và `http-core>=2,<4`. Bản `api-kit==1.5` đã được duyệt dùng `http-core>=2.5,<3`; constraint hiện tại là `http-core<3`. Mục tiêu là thử `api-kit==1.6`, bản này đòi `http-core>=3.1,<4`. Nhóm đã lưu bộ phát hành trước gồm đầy đủ phiên bản trực tiếp/gián tiếp và artifact cho đúng môi trường đích. Viết: phép giao trước khi sửa constraint, thay đổi đầu vào tối thiểu cho nhánh thử, các cổng kiểm chứng trước phát hành và cách quay lại bộ cũ nếu smoke test thất bại. Không được đề xuất chỉ sửa lại một pin rồi giải tự do.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** `report-cli>=2.4,<2.7` là giao của hai giới hạn; còn phải có ứng viên thực tế phù hợp môi trường thì mới cài được. `chart-core` không được yêu cầu cài vì chỉ xuất hiện trong constraints và không có yêu cầu gián tiếp. Lệnh đúng là:

```bash
python -m pip install -r requirements-runtime.txt -c constraints.txt
```

Đổi `-c` thành `-r` cho file thứ hai sẽ đổi vai trò của dòng `chart-core`, nên hai cách gọi không tương đương.

**Bài 2.** `>=3.2,<4 ∩ <3 = ∅`; không phiên bản client nào trong dải đã cho có bộ phụ thuộc hợp lệ. Hướng thứ nhất: kiểm tra khả năng bỏ/nâng constraint `<3` sau khi xác minh lý do ban đầu và kiểm thử nhánh core mới. Hướng thứ hai: nếu phải giữ core cũ, đánh giá một nhánh client ngoài `>=5,<6` hoặc giải pháp khác, chỉ đổi requirement khi API/chức năng của ứng dụng tương thích. Với dữ kiện hiện tại, không được tự khẳng định có sẵn một client thay thế. Đảo thứ tự không đổi phép giao; `--no-deps` chỉ bỏ cài phụ thuộc, không sửa metadata hay làm mã tương thích.

**Bài 3.** Ba file có thể viết như sau:

```text
# requirements-runtime.txt
click>=8.1,<9
rich>=13,<14
```

```text
# requirements-dev.txt
-r requirements-runtime.txt
pytest>=8,<9
```

```text
# constraints.txt
click<8.2
rich<13.10
pytest<8.4
```

Cài vào hai môi trường sạch khác nhau, dùng Python của mỗi môi trường:

```bash
python -m pip install -r requirements-runtime.txt -c constraints.txt
python -m pip install -r requirements-dev.txt -c constraints.txt
```

Không chạy liên tiếp hai lệnh vào cùng venv rồi gọi đó là phép thử runtime. Với runtime, kiểm tra danh sách gói không có `pytest`, chạy `pip check` và một tác vụ CLI thực sự; dev cần chạy thêm bộ kiểm thử. Đây là bằng chứng tốt hơn chỉ nhìn file vì import nhầm `pytest` trong mã ứng dụng sẽ lộ ra ở runtime sạch.

**Bài 4.** Trước thay đổi, yêu cầu của bản đích cho core là `>=3.1,<4 ∩ <3 = ∅`. Trên nhánh thử, chọn rõ `api-kit==1.6` để đánh giá đúng bản đích; có thể giữ requirement trực tiếp `http-core>=2,<4` và đổi constraint thành `http-core>=3.1,<4`. Giao lúc này là `>=3.1,<4`, chưa chứng minh mọi gói còn lại tương thích. Giải toàn bộ đầu vào trong venv sạch cho môi trường đích, xem thay đổi cả phụ thuộc gián tiếp, chạy `pip check`, kiểm thử API ứng dụng và smoke test runtime riêng. Chỉ duyệt bộ phát hành mới sau khi các cổng này đạt và lưu được bộ cùng artifact. Nếu thất bại, triển khai lại nguyên bộ cũ đã duyệt trong môi trường sạch từ artifact đã lưu; không trộn môi trường cũ với các gói nâng cấp và không giải lại tự do vì có thể nhận phụ thuộc gián tiếp khác.

</details>

## Câu hỏi tự kiểm tra

### Tình huống cho câu hỏi nhanh

Một ứng dụng CLI có hai file:

```text
# requirements-runtime.txt
click>=8.1,<9
rich>=13,<14
```

```text
# constraints.txt
click<8.2
rich<13.10
pytest<9
```

Trả lời các câu hỏi:

1. Khi cài `-r requirements-runtime.txt -c constraints.txt`, khoảng phiên bản hiệu lực của `click` là gì?
2. `pytest` có tự được cài không? Vì sao?
3. Nếu đổi constraint thành `click<8`, có thể giải bằng cách đưa dòng đó xuống cuối file không?
4. Nếu cần `pytest` cho CI nhưng không cần khi triển khai, nên tổ chức đầu vào thế nào?
5. Cài thành công và `pip check` thành công đã đủ kết luận ứng dụng chạy đúng chưa?
6. Nếu chỉ ghi `click==8.1.7` vào requirements, đã chốt mọi thư viện mà môi trường có thể cần chưa?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Khoảng hiệu lực là `click>=8.1,<8.2`, còn phải xét các yêu cầu và điều kiện môi trường khác nếu có.
2. Không. Constraint của `pytest` không phải yêu cầu cài nó.
3. Không. `>=8.1,<9` và `<8` không có giao; thứ tự dòng không sửa được xung đột.
4. Tạo đầu vào kiểm thử hoặc dev tham chiếu runtime và yêu cầu thêm `pytest`. Cài nhóm đó trong CI với constraints, còn triển khai chỉ dùng nhóm runtime.
5. Chưa. Cần kiểm thử hành vi và đường chạy thật phù hợp với ứng dụng.
6. Chưa. Một pin trực tiếp không chứng minh mọi phụ thuộc gián tiếp, artifact và môi trường đích đã được chốt hoặc kiểm chứng.

</details>

## Checklist trước khi xuất bản

- [ ] Mọi gói được mã runtime import trực tiếp đều được khai báo ở nguồn phụ thuộc runtime, không chỉ tồn tại tình cờ trong môi trường dev.
- [ ] Mỗi công cụ chỉ phục vụ kiểm thử được yêu cầu trong nhóm dev/test; runtime sạch không có `pytest` đối với CLI mẫu.
- [ ] Mọi lệnh cài chính thức áp dụng đúng requirements bằng `-r` và chính sách constraints bằng `-c` hoặc tham chiếu tương đương đã thống nhất.
- [ ] Đã đối chiếu giao của requirements, metadata phụ thuộc và constraints; không còn giới hạn rỗng được che bằng ép cài hoặc `--no-deps`.
- [ ] Constraints chỉ chứa cú pháp phù hợp, không yêu cầu extras hay editable; mỗi giới hạn tạm thời có lý do và điều kiện xem xét lại.
- [ ] Cài thành công trong venv mới cho từng Python/nền tảng đích được dự án hỗ trợ, không dựa vào gói còn sót ở máy cũ.
- [ ] `python -m pip check` đạt ở cả môi trường kiểm thử và runtime, và lỗi resolver/build được phân loại trước khi thay đổi giới hạn.
- [ ] Bộ kiểm thử hành vi đạt, gồm đầu vào thường, biên hợp lệ và nhánh lỗi; CLI mẫu kiểm tra `2 3`, `1000 1000` và số âm bị từ chối.
- [ ] Smoke test trong môi trường chỉ cài runtime đạt mà không import công cụ dev; kết quả không được suy từ lần chạy trên dev.
- [ ] Nếu phát hành cần tái lập, đã lưu bộ phiên bản trực tiếp/gián tiếp, môi trường đích và cách xác minh artifact; không gọi khoảng constraints là lockfile.
- [ ] Có thể khôi phục nguyên bộ phát hành đã duyệt từ đầu vào và artifact được lưu, thay vì chỉ đổi lại một phiên bản trực tiếp.

## Kết luận

Requirements trả lời **cần cài gì**. Constraints trả lời **khi phải cài gói đó thì được chọn những phiên bản nào**. Hai nguồn điều kiện kết hợp bằng giao, không bằng ghi đè.

Với ứng dụng Python, cách dùng hiệu quả là giữ rõ danh sách runtime và kiểm thử, áp dụng constraints có lý do, giải trong môi trường sạch và kiểm chứng bộ phụ thuộc bằng cả metadata lẫn kiểm thử ứng dụng. Khi cần phát hành có tính tái lập cao, bổ sung quy trình chốt và xác minh toàn bộ bộ phụ thuộc thay vì chỉ dựa vào tên `requirements.txt` hay `constraints.txt`.

## Tài liệu tham khảo

- [pip User Guide — Constraints Files](https://pip.pypa.io/en/stable/user_guide/#constraints-files): Tra cứu vai trò giới hạn phiên bản, việc constraint không tự yêu cầu cài gói và các giới hạn cú pháp của constraints.
- [pip — Requirements File Format](https://pip.pypa.io/en/stable/reference/requirements-file-format/): Tra cú pháp requirements, tham chiếu `-r`, `-c`, markers và các tùy chọn được hỗ trợ trong file.
- [pip — Dependency Resolution](https://pip.pypa.io/en/stable/topics/dependency-resolution/): Tra cơ chế tìm bộ phiên bản tương thích, backtracking và cách xử lý xung đột thay vì giả định có quyền ghi đè.
- [pip check](https://pip.pypa.io/en/stable/cli/pip_check/): Tra phạm vi kiểm tra tương thích phụ thuộc đã cài và mã thoát; dùng để phân biệt kiểm chứng metadata với kiểm thử hành vi ứng dụng.
