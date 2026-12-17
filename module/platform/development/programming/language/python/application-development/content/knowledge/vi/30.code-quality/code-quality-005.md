# Chọn một formatter sau khi đối chiếu Black và Ruff về diff, cú pháp đích, chiều dài dòng và cấu hình lint

> **Trọng tâm bài học:** Đối chiếu Black và Ruff trên cùng đầu vào để chọn một formatter phù hợp với hợp đồng Python, diff chấp nhận được và chính sách lint của ứng dụng. **Nguyên tắc cốt lõi:** Chỉ một công cụ sở hữu việc format; trạng thái đã format không chứng minh mã tương thích runtime hoặc đúng hành vi.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Đọc diff để phân biệt thay đổi trình bày với thay đổi hành vi hoặc sửa lỗi lint.
- Đặt phiên bản Python đích theo môi trường được hỗ trợ, không theo máy của người viết mã.
- Giải thích vì sao `line-length = 88` không có nghĩa mọi dòng sau format đều ngắn hơn hoặc bằng 88.
- Tách cấu hình formatter khỏi tập luật lint, tránh hai bên sửa qua sửa lại.
- Chọn **đúng một formatter** và ghi lại lý do cùng điều kiện xem xét lại.

## Đích đến: một quyết định có thể duy trì

Một nhóm phát triển ứng dụng Python không cần hai công cụ thay nhau quyết định dấu nháy và chỗ xuống dòng của cùng một tệp. Nhóm cần một quy ước có thể giải thích, một formatter chịu trách nhiệm thực hiện quy ước đó, và một phép kiểm tra nhất quán trước khi phát hành.

Trong phạm vi xây dựng và phát hành ứng dụng Python, mã CLI, lớp xử lý API, truy cập dữ liệu và tác vụ nền đều cần dễ đọc khi review. Formatter không biết câu truy vấn có đúng nghiệp vụ hay API có trả sai dữ liệu không. Nó chỉ là một lớp trong quy trình chất lượng, không thay thế kiểm thử, kiểm tra kiểu, quản lý phụ thuộc hay kiểm tra gói phát hành.

### Tình huống xuyên suốt

Nhóm sở hữu ứng dụng giả lập `note_demo`, hiện chỉ hỗ trợ Python 3.11. Nhóm đang chuẩn hóa mã trước khi thêm CLI và lớp API; chưa có lịch sử định dạng buộc phải giữ Black. Ruff đã được chọn làm linter. Chính sách mong muốn là thụt lề bằng dấu cách, nháy kép và chiều dài dòng mục tiêu 88.

Các đoạn mã dưới đây do bài học đặt ra, chỉ xử lý dữ liệu giả trong bộ nhớ. Chúng không truy cập mạng, cơ sở dữ liệu hay dịch vụ thật. Đây là **bài đối chiếu tĩnh**: đọc mã, cấu hình và kết quả dự kiến; không cần cài công cụ, chạy ứng dụng, mở máy chủ, hay thực thi bất kỳ lệnh minh họa nào để hoàn thành bài.

Để kết quả thảo luận không trôi theo bản phát hành, mốc so sánh minh họa là **Black 25.1.0** và **Ruff 0.11.13**, đều tắt preview. Đây là hai phiên bản có thật dùng làm mốc học tập, không phải tuyên bố chúng là bản mới nhất hay khuyến nghị giữ mãi cho dự án mới. Xem [bản phát hành Black 25.1.0](https://github.com/psf/black/releases/tag/25.1.0) và [bản phát hành Ruff 0.11.13](https://github.com/astral-sh/ruff/releases/tag/0.11.13).

## 1. Tách ba câu hỏi thường bị gộp làm một

| Lớp kiểm tra | Câu hỏi chính | Ví dụ | Không thể kết luận thay cho lớp khác |
|---|---|---|---|
| Format | Mã được trình bày có nhất quán không? | Khoảng trắng, xuống dòng, dấu nháy | Không chứng minh kết quả tính toán đúng |
| Lint | Có mẫu mã đáng ngờ hoặc vi phạm luật đã bật không? | Import không dùng, tên chưa định nghĩa | Không thay thế chạy kiểm thử nghiệp vụ |
| Kiểm thử và kiểm tra tương thích | Ứng dụng có hoạt động theo hợp đồng không? | CLI trả đúng thông báo, API xử lý dữ liệu đúng | Không tự làm mã đạt quy ước format |

Trong Ruff, `ruff format` và `ruff check` là hai nhiệm vụ khác nhau. Bật luật lint không tự bật formatter; chạy formatter không có nghĩa mọi lỗi lint sẽ biến mất. Tập luật của linter được chọn bằng cấu hình như `lint.select`. Cần đọc rõ tên lệnh khi xem CI hoặc cấu hình trình soạn thảo. [Tài liệu Ruff linter](https://docs.astral.sh/ruff/linter/).

Một thay đổi import do luật lint tự sửa cũng không nên bị báo cáo thành “diff do formatter”. Nếu bật cả tự sắp xếp import và format ngay khi lưu tệp, người review có thể không biết công cụ nào tạo ra phần thay đổi. Khi đánh giá ứng viên, tách các tác nhân trước rồi mới ghép quy trình làm việc.

## 2. Khung đối chiếu Black và Ruff

| Trục quyết định | Black | Ruff formatter | Bằng chứng cần nhìn trong dự án |
|---|---|---|---|
| Diff | Có phong cách nhất quán, ít tùy chọn trình bày | Hướng đến tương thích gần với phong cách Black nhưng có khác biệt chủ ý | Diff trên cùng đầu vào, đặc biệt comment và dòng trống |
| Cú pháp đích | `target-version` là danh sách phiên bản | `target-version` biểu diễn phiên bản Python tối thiểu | Chính sách hỗ trợ Python và mã có cú pháp mới |
| Chiều dài dòng | Có `line-length`; có trường hợp không tách được dòng | Có `line-length`; cũng không phải trần tuyệt đối | Chuỗi dài, comment, kết quả lint E501 nếu bật |
| Cấu hình lint | Dùng cùng một linter riêng, chẳng hạn Ruff | Cùng gói Ruff nhưng vẫn tách phần `lint` và `format` | Luật có xung đột, cách sắp import, cấu hình CI/editor |

Black cố ý hạn chế lựa chọn phong cách; quy tắc như tách các phần tử và dấu phẩy cuối giúp diff dễ review. Độ dài dòng vẫn là mục tiêu có ngoại lệ, không phải cam kết cắt mọi văn bản. [Phong cách Black](https://black.readthedocs.io/en/stable/the_black_code_style/current_style.html).

Ruff hướng tới đầu ra gần Black, không đảm bảo giống từng byte. Tài liệu chính thức không khuyến khích dùng hai formatter thay thế qua lại liên tục. Vì vậy, “chạy Black rồi Ruff cho chắc” không phải chiến lược của bài này. [Thiết kế Ruff formatter](https://docs.astral.sh/ruff/formatter/).

Bảng này không chấm công cụ nào tốt tuyệt đối. Ví dụ, một kho mã đã ổn định với Black có thể không đáng chịu thêm diff chuyển đổi. Ngược lại, ứng dụng mới đã dùng Ruff lint có thể muốn giảm số công cụ phải cấu hình. Đó là đánh đổi của nhóm, không phải thuộc tính cú pháp Python.

### Luồng ra quyết định trên giấy

```mermaid
flowchart TD
    A["Chốt hợp đồng Python và tập fixture do nhóm sở hữu"] --> B["Đặt target, line-length và phiên bản cho hai ứng viên"]
    B --> C{"Mẫu có đúng hợp đồng Python không?"}
    C -->|Không| D["Loại mẫu hoặc sửa cú pháp phù hợp hợp đồng"]
    D --> B
    C -->|Có| E["Đọc hai diff từ cùng bản gốc"]
    E --> F["Phân loại dòng dài và chính sách E501"]
    F --> G{"Lint có tranh chấp với formatter không?"}
    G -->|Có| H["Chỉnh tập luật và quyền sở hữu quy tắc"]
    H --> G
    G -->|Không| I["Chọn đúng một formatter và ghi căn cứ"]
    I --> J["Thiết kế hai cổng CI: lint và kiểm tra format"]
```

Nhánh loại mẫu bảo vệ hợp đồng runtime trước khi so vẻ ngoài của mã; nhánh chỉnh lint tránh vòng lặp sửa qua sửa lại. Sơ đồ mô tả cách đọc các hiện vật tĩnh trong bài, không yêu cầu thực thi các công cụ.

## 3. So diff trên các mẫu kiểm soát

### Quy tắc so sánh công bằng

Hai ứng viên phải nhận **cùng bản gốc**, cùng phạm vi tệp, cùng mục tiêu Python, cùng chiều dài dòng và cùng trạng thái preview. Không lấy đầu ra Black làm đầu vào Ruff rồi gọi đó là phép so sánh từ đầu.

Với một dự án thật, kế hoạch đánh giá nên giữ hai bản sao độc lập từ cùng một mốc mã đã lưu. Trong bài học, các khối “trước” và “sau dự kiến” đóng vai trò hai bản đó. Không có số liệu benchmark hay nhật ký chạy công cụ nào được ngụ ý ở đây.

Khi đọc diff, phân loại từng thay đổi:

1. **Trình bày thông thường:** dấu cách, dấu nháy, cách trải dòng.
2. **Bố cục cần xem kỹ:** comment đổi vị trí, dòng trống bị bỏ, biểu thức phức tạp đổi hình dạng.
3. **Ngoài phép so formatter:** import bị xóa, biểu thức được nâng cấp cú pháp, giá trị hằng thay đổi.

Nhóm thứ ba là tín hiệu phải kiểm tra có linter tự sửa, thao tác thủ công hoặc công cụ khác cùng tham gia không. Không tự động kết luận cứ diff lớn là formatter sai; cũng không tự động bỏ qua vì tác giả ghi “format only”.

### Mẫu A: chuẩn hóa thông thường

Đầu vào độc lập `layout.py`:

```python
def make_payload(name:str,total:int)->dict[str,object]:
  return {'name':name,'total':total,'tags':['offline','demo']}
```

Đầu ra dự kiến của cả hai ứng viên với chính sách đã nêu:

```python
def make_payload(name: str, total: int) -> dict[str, object]:
    return {"name": name, "total": total, "tags": ["offline", "demo"]}
```

Diff nội dung rút gọn, không phải bản chép terminal:

```diff
-def make_payload(name:str,total:int)->dict[str,object]:
-  return {'name':name,'total':total,'tags':['offline','demo']}
+def make_payload(name: str, total: int) -> dict[str, object]:
+    return {"name": name, "total": total, "tags": ["offline", "demo"]}
```

Ở đây không có lý do chọn công cụ dựa trên vẻ ngoài của đầu ra: hai kết quả dự kiến giống nhau. Các khóa, giá trị, thứ tự phần tử và biểu thức trả về giữ nguyên. Ví dụ cho thấy một phần lớn nhu cầu thường ngày có thể không tạo khác biệt quyết định.

### Mẫu B: một dòng trống cũng là chi phí chuyển đổi

Đầu vào độc lập `block_gap.py`, có một dòng trống ngay sau `if ready:`:

```python
def status_label(ready: bool) -> str:
    if ready:

        return "ready"
    return "waiting"
```

Ở mốc so sánh của bài, Black giữ dòng trống này; Ruff bỏ nó. Kết quả Ruff dự kiến:

```python
def status_label(ready: bool) -> str:
    if ready:
        return "ready"
    return "waiting"
```

Phần khác biệt cục bộ của Ruff so với đầu vào:

```diff
     if ready:
-
         return "ready"
```

Quy tắc này được mô tả trong [tài liệu khác biệt tại Ruff 0.11.13](https://raw.githubusercontent.com/astral-sh/ruff/0.11.13/docs/formatter/black.md): Black từ dòng phiên bản 24 cho phép dòng trống đầu khối, còn Ruff bỏ chúng. Đây là kỳ vọng tĩnh dựa trên quy tắc đã công bố, không phải kết quả đo trong bài.

Với đúng mẫu B, số dòng mã bị thêm/xóa dự kiến do Black là 0 và do Ruff là 1 dòng bị xóa. Không tính dòng tiêu đề diff hoặc dòng ngữ cảnh vào con số này. Không suy rộng rằng Ruff luôn tạo diff lớn hơn Black trên toàn kho mã.

Cả hai bố cục vẫn biểu diễn cùng nhánh điều kiện. Nếu cả kho đã dùng Black và có hàng nghìn vị trí tương tự, việc chuyển đổi cần được cân nhắc như một thay đổi hàng loạt riêng. Nếu chưa có lịch sử format, một dòng trống không đủ để lấn át các tiêu chí còn lại.

### Không chỉ đếm dòng

Một comment giải thích điều kiện cần ở gần điều kiện tương ứng. Một diff mười dòng xuống còn ba dòng chưa chắc dễ hiểu hơn. Khi đánh giá mã có comment, hãy đọc quan hệ giữa comment và biểu thức, không chỉ nhìn tổng số dòng bị sửa. Ruff công bố cả khác biệt về xử lý comment cuối dòng và pragma trong [danh mục khác biệt với Black](https://docs.astral.sh/ruff/formatter/black/).

## 4. Cú pháp đích: ba phiên bản cần phân biệt

Đừng dùng một từ “phiên bản Python” cho ba việc khác nhau:

- **Python chạy công cụ:** môi trường chứa formatter/linter.
- **Python ứng dụng hỗ trợ:** hợp đồng của CLI, gói cài đặt và môi trường triển khai.
- **Target của công cụ:** thông tin để công cụ chọn quy tắc xử lý phù hợp.

Một lập trình viên dùng Python mới hơn trên máy cá nhân không tự động nâng phiên bản tối thiểu của ứng dụng. Ngược lại, cài được formatter không chứng minh nó hiểu mọi cú pháp mới nhất của Python.

### Cấu hình tương đương về ý định, không giống kiểu dữ liệu

Với ứng dụng chỉ hỗ trợ Python 3.11 trong tình huống này:

```toml
# Phương án Black
[tool.black]
target-version = ["py311"]
```

```toml
# Phương án Ruff
[tool.ruff]
target-version = "py311"
```

Black dùng danh sách; phải phản ánh các phiên bản mà đầu ra cần hỗ trợ. Target ảnh hưởng đến ngữ pháp phân tích và một số quyết định phong cách. Không đặt giá trị chuỗi đơn của Ruff vào cấu hình Black. [Black: target-version](https://black.readthedocs.io/en/stable/usage_and_configuration/the_basics.html#target-version).

Với Ruff, target là phiên bản tối thiểu. Giá trị này ảnh hưởng các đề xuất lint phụ thuộc phiên bản và một số quyết định format. Nếu khai báo tường minh, cần giữ nó đồng nhất với `project.requires-python`; đừng dựa vào suy luận ngầm khi đang so sánh ứng viên. [Ruff: target-version](https://docs.astral.sh/ruff/settings/#target-version).

### Mẫu C: formatter không phải trình chuyển mã ngược phiên bản

Đoạn mã sau không thuộc tập mã được chấp nhận cho ứng dụng Python 3.11 của tình huống:

```python
type Payload = dict[str, object]
```

Câu lệnh `type` theo cú pháp này được đưa vào Python 3.12. Nếu muốn khai báo bí danh đơn giản cho mã 3.11, một cách viết phù hợp là:

```python
Payload = dict[str, object]
```

Điểm cần nhận ra là khác biệt cú pháp, không phải yêu cầu formatter tự biến dòng thứ nhất thành dòng thứ hai. Nguồn: [Python 3.12, cú pháp tham số kiểu và câu lệnh type](https://docs.python.org/3/whatsnew/3.12.html#pep-695-type-parameter-syntax).

Đánh dấu mẫu C là **không đạt chính sách tương thích**, kể cả khi một công cụ vẫn phân tích hoặc định dạng được nó. Không hứa mọi formatter sẽ báo cùng thông điệp lỗi, cùng vị trí lỗi hoặc đều từ chối mọi cú pháp vượt target. Target không phải bằng chứng đầy đủ rằng toàn ứng dụng chạy được trên runtime đích.

Trong dự án thực, kiểm tra tương thích còn cần xét API thư viện chuẩn, phụ thuộc, kiểu chú thích được đọc lúc chạy, và môi trường kiểm thử đúng phiên bản. Ở bài đối chiếu tĩnh này, chỉ cần phát hiện mẫu C vi phạm hợp đồng và đề xuất cách sửa; không chạy ứng dụng để chứng minh điều đã thấy từ cú pháp.

## 5. Chiều dài dòng: một mục tiêu, hai trách nhiệm

### Mẫu D: chuỗi không được tự tiện cắt

Đầu vào `long_text.py`:

```python
NOTICE = "This offline fixture contains a deliberately long message that should remain a single value while the team reviews formatter and linter responsibilities."
```

Dòng này dài hơn 88 ký tự. Không được chèn ký tự xuống dòng vào giá trị chỉ để vượt qua kiểm tra trình bày, vì CLI hay phản hồi API có thể cần đúng chuỗi đó.

Kỳ vọng tĩnh ở đây là cả hai formatter giữ nguyên chuỗi đơn dài; đặt `line-length = 88` không buộc chúng chia nội dung thành nhiều chuỗi. Black cũng nêu rõ có trường hợp dòng đã format vẫn vượt mục tiêu. [Black: giới hạn chiều dài dòng](https://black.readthedocs.io/en/stable/the_black_code_style/current_style.html#line-length).

Nếu nhóm bật thêm luật Ruff `E501`, mẫu có câu dài chứa khoảng trắng này vẫn có thể bị báo quá dài sau format. Đó không phải mâu thuẫn về trạng thái “đã format”: formatter và luật độ dài đang kiểm hai hợp đồng khác nhau. `line-length` là mục tiêu format, còn chính sách lint có thể dùng `lint.pycodestyle.max-line-length` riêng. [Ruff: quan hệ giữa formatter và E501](https://docs.astral.sh/ruff/faq/).

Một cách sửa thủ công có kiểm soát là ghép các literal liền kề trong ngoặc:

```python
NOTICE = (
    "This offline fixture contains a deliberately long message that should "
    "remain a single value while the team reviews formatter and linter "
    "responsibilities."
)
```

Ba phần trên vẫn tạo cùng chuỗi: có dấu cách cuối phần thứ nhất, cuối phần thứ hai, và không có `\n` được thêm vào. Đừng làm mất dấu cách ở ranh giới khi sửa một thông báo. Trong kiểm thử dự án thật, giá trị này có thể cần được đối chiếu chính xác nếu thuộc hợp đồng đầu ra.

### Chọn chính sách rõ ràng

Nhóm phải chọn một trong hai cách, không để mỗi máy tự quyết:

- Dùng 88 làm mục tiêu format và không bật E501 ở giai đoạn ban đầu. Dòng khó đọc vẫn được review và sửa thủ công khi cần.
- Bật E501 như một quy định bổ sung, chấp nhận xử lý các trường hợp formatter không tự sửa. Ngoại lệ phải hẹp, có lý do; không tắt toàn bộ lint vì một thông báo dài.

Tình huống `note_demo` chọn cách thứ nhất. Đây không phải lời khuyên rằng mọi dự án đều nên bỏ E501. Nếu tổ chức có yêu cầu chiều rộng cứng, phải đánh giá cả ngoại lệ, văn bản tài liệu và cách viết thông báo, thay vì chỉ đổi con số trong cấu hình formatter.

## 6. Lint phải bổ trợ, không kéo ngược formatter

### Sắp xếp import không thuộc công việc format

Mẫu độc lập `imports.py`:

```python
import sys
import os


PLATFORM = os.name
```

Cần phân biệt ba nhận xét tĩnh:

- Bố cục đã khá đều, nhưng điều đó không làm `sys` trở thành import có sử dụng.
- Với luật `F401` được bật, `sys` là import không dùng.
- Với nhóm luật `I` được bật, thứ tự import cần được xem xét theo quy tắc sắp xếp import.

Không đưa một đầu ra đã xóa `sys` vào cột “Ruff format”. Ruff tổ chức sắp xếp import thông qua linter; formatter không tự đảm nhận việc đó. [Ruff formatter: sắp xếp import](https://docs.astral.sh/ruff/formatter/#sorting-imports).

### Ví dụ cấu hình kéo qua kéo lại

Đây là cấu hình **cố ý không dùng** để bạn nhận diện xung đột:

```toml
[tool.ruff.lint]
select = ["Q000", "COM812"]

[tool.ruff.lint.flake8-quotes]
inline-quotes = "single"

[tool.ruff.format]
quote-style = "double"
```

Linter yêu cầu nháy đơn cho chuỗi trong khi formatter chọn nháy kép. Một cơ chế tự sửa có thể đổi dấu nháy vừa được cơ chế kia chuẩn hóa. `COM812` cũng là luật mà tài liệu Ruff khuyến nghị tránh khi dùng formatter. Cần sửa quyền sở hữu quy tắc, không thêm một lượt format thứ hai. [Ruff: luật lint xung đột](https://docs.astral.sh/ruff/formatter/#conflicting-lint-rules).

Trong cấu hình của tình huống, nhóm chọn rõ các nhóm `E4`, `E7`, `E9`, `F`, `I`; không chọn `ALL`. Đây là tập luật do nhóm chủ động chọn, không phải tuyên bố về tập mặc định của một phiên bản Ruff bất kỳ. Khi thêm luật sau này, hãy thêm theo mục tiêu cụ thể và đọc ảnh hưởng của nó đến formatter.

## 7. Hai phương án cấu hình, chỉ một phương án được vận hành

Các đoạn dưới là cấu hình minh họa cho kho mã do nhóm sở hữu. Mốc phiên bản được ghi để tái lập phép so sánh, không phải lệnh cài đặt. Không ghi đồng thời cả hai phương án vào hệ thống rồi để editor tự chọn.

### Phương án A: Black format, Ruff lint

Phần chính sách công cụ trong `pyproject.toml`:

```toml
[tool.black]
required-version = "25.1.0"
target-version = ["py311"]
line-length = 88
preview = false

[tool.ruff]
required-version = "==0.11.13"
target-version = "py311"
line-length = 88
preview = false

[tool.ruff.lint]
select = ["E4", "E7", "E9", "F", "I"]
```

Nếu chọn phương án này, chỉ Black được đăng ký làm formatter. Ruff vẫn lint và có thể chịu trách nhiệm sắp import; **không** chạy `ruff format`. Việc trong kho có Ruff không đồng nghĩa đã chọn Ruff formatter.

### Phương án B: Ruff format và Ruff lint

Đây là phương án được chọn cho `note_demo`. Khối `[project]` cũng nêu hợp đồng Python của tình huống, không cấu hình máy chủ hay kết nối bên ngoài:

```toml
[project]
name = "note-demo"
version = "0.1.0"
requires-python = ">=3.11,<3.12"

[tool.ruff]
required-version = "==0.11.13"
target-version = "py311"
line-length = 88
preview = false

[tool.ruff.lint]
select = ["E4", "E7", "E9", "F", "I"]

[tool.ruff.format]
quote-style = "double"
indent-style = "space"
line-ending = "lf"
```

`lint` và `format` nằm trong hai bảng riêng; `target-version` và `line-length` là thiết lập chung ở `[tool.ruff]`. Các bảng trên dùng dạng cấu hình dành cho `pyproject.toml`. Đừng sao chép nguyên tiền tố `tool.ruff` sang tệp `ruff.toml`, vốn dùng cấu trúc tương ứng không có tiền tố đó. [Cấu hình Ruff](https://docs.astral.sh/ruff/configuration/).

`required-version` giúp phát hiện công cụ sai phiên bản, không tự cài đúng công cụ. Giá trị Ruff dùng đặc tả như `==0.11.13`; Black dùng chuỗi phiên bản theo giao diện riêng của Black. Cần khóa phiên bản cài đặt trong phụ thuộc phát triển/lockfile của dự án, rồi để CI và editor dùng cùng môi trường. [Ruff: required-version](https://docs.astral.sh/ruff/settings/#required-version), [Black: required-version](https://black.readthedocs.io/en/stable/usage_and_configuration/the_basics.html#required-version).

Trong phương án B, Black không còn là bước format của editor, hook hoặc CI. Gỡ bước gọi không đồng nghĩa xóa mọi dấu vết lịch sử của Black khỏi Git; chỉ cần tránh hai nguồn chính sách đang hoạt động.

## 8. Đọc lệnh kiểm tra mà không chạy bài

Dưới đây là **mẫu thiết kế quy trình**, không phải yêu cầu thực thi. Các đường dẫn `review_samples/` chỉ là tên tượng trưng cho những fixture đã trình bày.

Đối chiếu ứng viên trên cùng đầu vào chưa sửa:

```sh
# Ứng viên Black: xem diff và kiểm trạng thái, không ghi lại mã nguồn.
black --config pyproject.toml --check --diff review_samples/layout.py

# Ứng viên Ruff: xem diff, không ghi lại mã nguồn.
ruff format --config pyproject.toml --diff review_samples/layout.py
```

Hai lệnh phải được hiểu trong **hai phương án cấu hình tương ứng**, không chạy nối tiếp để sửa cùng một bản mã. Black có chế độ `--check` và `--diff`; Ruff cũng có các chế độ kiểm tra/xem diff thay cho ghi định dạng vào nguồn. [Black: chế độ kiểm tra](https://black.readthedocs.io/en/stable/usage_and_configuration/the_basics.html#check), [Ruff: CLI cấu hình và lệnh](https://docs.astral.sh/ruff/configuration/#command-line-interface).

Khi đã chọn Ruff, hợp đồng CI dự kiến cho mã ứng dụng và kiểm thử là:

```sh
ruff check --config pyproject.toml src/note_demo tests
ruff format --config pyproject.toml --check src/note_demo tests
```

Đây là hai cổng độc lập. CI không nên âm thầm sửa mã rồi báo thành công trên trạng thái mà người review chưa xem. Lượt tự sửa khi phát triển, nếu nhóm cho phép, cần được xem diff trước khi đưa vào thay đổi chính thức.

Bảng tự đối chiếu, không phải transcript chạy thử:

| Mẫu/trạng thái | Nhận xét dự kiến |
|---|---|
| A còn nguyên đầu vào | Cả hai ứng viên cần thay đổi format |
| A sau chuẩn hóa | Không còn khác biệt format theo ví dụ |
| B nguyên đầu vào | Black giữ dòng trống, Ruff có diff xóa một dòng |
| C có câu lệnh `type` | Không đạt hợp đồng Python 3.11, bất kể trạng thái format |
| D có chuỗi dài | Có thể đã format nhưng vẫn vượt 88; E501 là lựa chọn lint bổ sung |
| `imports.py` | Format không đủ để xử lý import không dùng và thứ tự import |

“Không còn diff sau lượt thứ hai với cùng công cụ, phiên bản và cấu hình” là tiêu chí ổn định cần xác nhận khi áp dụng thật. Nó không thay thế kiểm thử hành vi. Trong bài này, bạn đánh giá tiêu chí và kết quả tĩnh; không tuyên bố đã kiểm nghiệm tính ổn định bằng một lần chạy thực tế.

## 9. Sản phẩm mẫu: quyết định và bộ mã hoàn chỉnh của note_demo

Đầu vào của ca này là các fixture A–D, mẫu import, hợp đồng chỉ hỗ trợ Python 3.11 và chính sách dòng 88 đã nêu. Đầu ra là bộ ba hiện vật: bản ghi quyết định bên dưới, cấu hình **phương án B** ở mục 7 và tệp Python hoàn chỉnh sau đây. Cấu hình phương án A chỉ để đối chiếu, không nằm trong bộ được chọn.

### Tệp ứng dụng và kết quả dự kiến

Tệp độc lập `note_demo.py` ghép hai hàm đã chuẩn hóa trong mẫu A/B thành một luồng CLI đơn giản. Không cần tạo hay chạy tệp; phần kết quả là suy luận tĩnh từ dữ kiện giả trong mã.

```python
def make_payload(name: str, total: int) -> dict[str, object]:
    return {"name": name, "total": total, "tags": ["offline", "demo"]}


def status_label(ready: bool) -> str:
    if ready:
        return "ready"
    return "waiting"


def main() -> None:
    cases = [("draft", 3, True), ("empty", 0, False)]
    for name, total, ready in cases:
        payload = make_payload(name, total)
        label = status_label(ready)
        print(f"{payload['name']}: {payload['total']} ({label})")


if __name__ == "__main__":
    main()
```

Kết quả đầu ra dự kiến, không phải nhật ký thực thi:

```text
draft: 3 (ready)
empty: 0 (waiting)
```

**Biên cần giữ:** ca `empty` có `total = 0` và `ready = False`, nên vẫn xuất số 0 và nhãn `waiting`; không được bỏ nhánh này vì đang review format. **Nhánh từ chối:** nếu đề xuất thay bí danh trong bộ mã bằng mẫu C, giữ hợp đồng 3.11 và yêu cầu sửa cú pháp trước khi chấp nhận; không nâng target chỉ để hợp thức hóa đầu vào. Chuỗi dài của mẫu D được review riêng theo chính sách E501, không bị cắt bằng cách thêm `\n` vào dữ liệu.

### Bản ghi quyết định

**Chọn:** Ruff là formatter duy nhất của `note_demo`; Ruff tiếp tục làm linter bằng lệnh riêng.

**Căn cứ theo bốn trục:**

1. **Diff:** mẫu A không tạo lợi thế cho ứng viên nào; khác biệt dòng trống của mẫu B đã được giải thích và nhóm chấp nhận. Vì chưa có lịch sử Black phải bảo toàn, chi phí chuyển đổi hiện thấp.
2. **Cú pháp đích:** cả phương án cấu hình đều có thể biểu diễn mục tiêu 3.11. Nhóm giữ hợp đồng đó và loại mẫu C, không nâng target chỉ để công cụ thôi phàn nàn.
3. **Chiều dài dòng:** cùng chọn 88, không giả định formatter tự sửa chuỗi dài. Chưa bật E501; vẫn review những dòng khó đọc.
4. **Lint:** Ruff đã có mặt. Dùng một gói công cụ với hai nhiệm vụ tách biệt giảm số nơi cần đồng bộ phiên bản; tập luật đã chọn tránh tranh chấp dấu nháy/dấu phẩy với formatter.

**Không dùng để biện minh:** một tuyên bố tốc độ chưa đo, số lượng sao trên kho mã, hay khẳng định Ruff luôn tạo ít diff hơn. Những điều đó không phải bằng chứng của tình huống.

**Phạm vi:** mã Python do nhóm sở hữu trong phần ứng dụng và kiểm thử. Không tự mở rộng sang mã vendor, mã được sinh tự động hoặc toàn môi trường ảo. Nếu dự án có các loại tệp đó, phải định nghĩa tập tệp đánh giá riêng trước khi áp dụng.

**Điều kiện xem xét lại:** thay đổi dải Python hỗ trợ; nâng phiên bản formatter; bổ sung luật lint có ảnh hưởng trình bày; hoặc phát hiện diff mới làm comment khó hiểu. Không đổi formatter chỉ vì một thành viên thích dấu nháy khác.

### Nếu tình huống là kho mã Black lâu năm

Có thể giữ Black làm formatter duy nhất và dùng Ruff chỉ để lint. Lý do hợp lệ là tránh diff chuyển đổi lớn khi lợi ích chưa rõ, không phải vì Ruff không tương thích Python. Một quyết định tốt phải theo dữ kiện của kho mã, không sao chép kết luận `note_demo` sang mọi dự án.

Khi nâng cấp, cần đọc thay đổi phong cách và review riêng diff do nâng công cụ. Black có chính sách ổn định phong cách theo năm và ngoại lệ cho preview/unstable; Ruff mô tả thay đổi stable style trong chính sách versioning của mình. Khóa phiên bản giúp tách đợt nâng cấp khỏi thay đổi tính năng. [Chính sách Black](https://black.readthedocs.io/en/stable/the_black_code_style/index.html#stability-policy), [chính sách Ruff](https://docs.astral.sh/ruff/versioning/).

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Editor dùng Black nhưng CI đòi Ruff format, hoặc chạy cả hai nối tiếp | Hai nơi sở hữu bố cục; người viết có thể sửa qua sửa lại mà không hết diff | Chọn một formatter. Với ca mẫu, bỏ bước Black khỏi editor/hook/CI và giữ `ruff format` làm nguồn duy nhất |
| Lấy đầu ra Black làm đầu vào Ruff rồi đếm diff để chọn công cụ | Không còn cùng điểm xuất phát, nên số dòng thay đổi không đo cùng một việc | So hai bản độc lập của cùng fixture A/B, cùng target 3.11, dòng 88 và preview tắt |
| Đổi target thành `py312` chỉ vì máy cá nhân dùng 3.12 | Target lệch hợp đồng triển khai 3.11; cú pháp mới có thể lọt vào mã | Giữ `py311`, viết lại mẫu C bằng `Payload = dict[str, object]`; chỉ đổi hợp đồng khi có quyết định riêng |
| Chép `target-version = "py311"` vào `[tool.black]` | Nhầm kiểu cấu hình Ruff với Black; cấu hình không biểu diễn đúng giao diện công cụ | Black dùng `target-version = ["py311"]`; Ruff dùng chuỗi `target-version = "py311"` trong bảng tương ứng |
| Cho rằng format đã đạt thì không còn E501, hoặc thêm `\n` để cắt thông báo | Nhầm mục tiêu chiều rộng với luật lint; sửa dữ liệu đầu ra chỉ để làm đẹp mã | Chốt chính sách E501; nếu cần thì chia literal như mẫu D, giữ nguyên dấu cách và giá trị chuỗi |
| Gán việc xóa `sys` hoặc sắp import cho formatter | Trộn diff do lint với diff trình bày, khiến kết luận so sánh thiếu tin cậy | Ghi riêng F401/nhóm I do `ruff check` xử lý; không đưa thay đổi import vào kết quả riêng của `ruff format` |
| Bật Q000 nháy đơn và COM812 trong khi formatter dùng nháy kép | Luật trình bày có thể kéo ngược formatter; thêm một lượt format không giải quyết quyền sở hữu | Bỏ các luật xung đột khỏi tập đang chọn; giữ cấu hình minh họa `E4`, `E7`, `E9`, `F`, `I` và để formatter sở hữu dấu nháy/dấu phẩy |

## Bài thực hành

Mọi bài dưới đây đều là phân tích tĩnh trên mã do nhóm sở hữu. Chỉ nộp câu trả lời, diff dự kiến hoặc cấu hình; không cài đặt, thực thi mã hay chạy lệnh minh họa.

### Bài 1. Phân loại diff cơ bản

Đầu vào Python 3.11:

```python
def label(name:str)->str:
  return 'note: '+name
```

Với mục tiêu nháy kép, thụt bốn dấu cách và dòng 88, viết đoạn mã sau chuẩn hóa dự kiến. Liệt kê ba nhóm thay đổi trình bày và nêu liệu đoạn mã đó đủ để chọn Black hay Ruff chưa. Không đổi giá trị chuỗi hoặc biểu thức trả về.

### Bài 2. Xử lý biên tương thích

Một ứng dụng cam kết `requires-python = ">=3.11,<3.12"`, triển khai bằng 3.11; người sửa dùng 3.12 trên máy cá nhân. Đề xuất gồm `type Payload = dict[str, object]` và đổi Ruff target từ `py311` sang `py312`.

Viết nhận xét chấp nhận hoặc từ chối từng phần, đưa ra một bí danh thay thế phù hợp 3.11 và hai dòng target tương ứng cho Black và Ruff. Giải thích vì sao format thành công, nếu có, chưa đủ để duyệt thay đổi này.

### Bài 3. Gỡ xung đột lint và dòng dài

Đầu vào là chính sách nháy kép, dòng mục tiêu 88 và cấu hình sau trong `pyproject.toml`:

```toml
[tool.ruff]
target-version = "py311"
line-length = 88

[tool.ruff.lint]
select = ["E4", "E7", "E9", "F", "I", "E501", "Q000", "COM812"]

[tool.ruff.lint.flake8-quotes]
inline-quotes = "single"

[tool.ruff.format]
quote-style = "double"
```

Mã có mẫu D nguyên bản và mẫu `imports.py` ở mục 6; hai fixture này độc lập. Nhóm **yêu cầu giữ E501** như một cổng lint bổ sung. Nộp cấu hình đã gỡ luật tranh chấp, cách xử lý chuỗi D mà không đổi giá trị và bảng phân công ba việc: định dạng, phát hiện import không dùng, sắp import. Không tắt E501 hoặc toàn bộ lint để né đề bài.

### Bài 4. Thiết kế quyết định tổng hợp

Bạn review đề xuất chuẩn hóa `note_demo` với dữ kiện đã nêu: chỉ hỗ trợ Python 3.11, mục tiêu dòng 88, đã dùng Ruff lint, chưa có formatter bắt buộc. Không chạy lệnh. Nộp một bản ghi ngắn gồm:

1. Chọn **Black hoặc Ruff** làm formatter duy nhất.
2. Dùng A và B để giải thích diff nào là trình bày và diff nào có thể thành chi phí chuyển đổi.
3. Xử lý đề xuất đưa mẫu C vào ứng dụng, nêu rõ có đổi hợp đồng Python hay không.
4. Chọn chính sách E501 và nêu việc phải làm với mẫu D.
5. Đưa ra khối cấu hình công cụ tương ứng, chỉ rõ công cụ nào sở hữu format, lint và sắp import.
6. Nêu hai cổng kiểm tra dự kiến của CI cùng một điều kiện xem xét lại quyết định.

Sau đó xét riêng hai biến thể, không cộng gộp thành cùng một dự án:

- **Biến thể X:** kho mã đã có lịch sử Black ổn định, đợt phát hành gần nhất không có thời gian review diff hàng loạt. Kết luận có thể khác không?
- **Biến thể Y:** một lập trình viên dùng Python 3.12 trên máy riêng và muốn đổi target lên `py312` trong khi runtime triển khai vẫn là 3.11. Có chấp nhận không?

### Rubric cho bản ghi ở Bài 4

Đây là thang đánh giá lập luận, không phải bảng chấm điểm tốc độ của công cụ.

| Tiêu chí | Điểm tối đa | Bằng chứng để nhận đủ điểm |
|---|---:|---|
| Đọc và quy nguồn diff | 25 | So cùng đầu vào; giải thích A/B; không gộp sửa import vào format |
| Cú pháp đích | 25 | Phân biệt runtime và target; nhận ra C không dành cho 3.11; không coi formatter là bộ chuyển mã |
| Chiều dài dòng | 20 | Phân biệt mục tiêu format với E501; xử lý D mà không đổi giá trị chuỗi |
| Cấu hình lint/format | 20 | Có một formatter, cấu hình đúng bảng, luật không kéo ngược nhau, phiên bản được kiểm soát |
| Quyết định vận hành | 10 | Có lý do theo hoàn cảnh, cổng CI không tự sửa và điều kiện xem xét lại |

Ngưỡng tự đánh giá là 80/100, đồng thời không mắc ba lỗi loại trực tiếp: dùng cả hai formatter thường xuyên cho cùng nguồn; chấp nhận cú pháp chỉ chạy trên 3.12 khi vẫn cam kết 3.11; hoặc tuyên bố format thành công chứng minh ứng dụng đúng. Đạt điểm số mà mắc một trong ba lỗi đó vẫn cần sửa bản ghi.

### Đáp án gợi ý

<details>
<summary>Mở đáp án Bài 1–4 sau khi tự làm</summary>

**Bài 1.** Đầu ra dự kiến:

```python
def label(name: str) -> str:
    return "note: " + name
```

Ba nhóm thay đổi là khoảng trắng ở chữ ký/toán tử, thụt lề và chuẩn hóa nháy. Giá trị `"note: "` vẫn có dấu cách cuối, biểu thức vẫn nối với `name`. Mẫu đơn giản này không tạo căn cứ phân biệt hai ứng viên vì cả hai có thể cho bố cục dự kiến giống nhau.

**Bài 2.** Từ chối cả cú pháp `type` của 3.12 lẫn đề xuất nâng target trong khi hợp đồng vẫn là 3.11. Bí danh thay thế là `Payload = dict[str, object]`; Black dùng `target-version = ["py311"]` dưới `[tool.black]`, Ruff dùng `target-version = "py311"` dưới `[tool.ruff]`. Target của công cụ không tự đổi runtime triển khai; formatter cũng không chứng minh thư viện và hành vi tương thích 3.11.

**Bài 3.** Một cấu hình đáp ứng yêu cầu giữ E501 là:

```toml
[tool.ruff]
target-version = "py311"
line-length = 88

[tool.ruff.lint]
select = ["E4", "E7", "E9", "F", "I", "E501"]

[tool.ruff.format]
quote-style = "double"
```

Bỏ Q000/COM812 khỏi tập được chọn và bỏ bảng nháy đơn không còn dùng, vì formatter đang sở hữu trình bày. Với mẫu D, dùng ba literal liền kề trong ngoặc như mục 5, giữ dấu cách cuối hai phần đầu; không chèn ký tự xuống dòng vào giá trị. `ruff format` sở hữu bố cục, `ruff check` với F401 phát hiện `sys` không dùng, còn nhóm I của linter chịu trách nhiệm sắp import. E501 vẫn là trách nhiệm review/sửa những dòng còn dài, không phải lời hứa của formatter.

**Bài 4.** Bản ghi cần đáp ứng đủ sáu yêu cầu và xét riêng hai biến thể:

- **Lựa chọn mẫu:** Ruff cho dữ kiện ban đầu. Chọn Black vẫn có thể được chấp nhận nếu bạn đưa ra đánh đổi cụ thể, cấu hình tương ứng và giữ một formatter; không có điểm cho câu “công cụ này phổ biến hơn” đứng một mình.
- **A/B:** A chủ yếu chuẩn hóa khoảng trắng và nháy; B minh họa khác biệt phong cách đã công bố. Với đúng B, Ruff xóa một dòng trống, không đổi nhánh trả về. Không được bịa tổng số tệp thay đổi của toàn dự án.
- **C:** từ chối đề xuất cú pháp hiện tại hoặc viết lại phù hợp 3.11. Không âm thầm nâng target. Nếu thật sự muốn nâng runtime, đó là quyết định khác cần cập nhật hợp đồng và bằng chứng tương thích.
- **D:** chính sách mẫu chưa bật E501. Nếu bạn bật nó, phải nhận trách nhiệm sửa chuỗi/comment dài thủ công hoặc quản lý ngoại lệ hẹp. Cách chia literal phải giữ dấu cách và giá trị cuối cùng.
- **Import:** `sys` không dùng không được sửa chỉ bằng việc chuẩn hóa khoảng trắng; phần sắp import thuộc lint khi chọn Ruff.
- **Cấu hình và CI:** dùng nguyên khối phương án B ở mục 7 cho lựa chọn mẫu, với Ruff sở hữu format và linter sở hữu F/I. Hai cổng dự kiến là `ruff check --config pyproject.toml src/note_demo tests` và `ruff format --config pyproject.toml --check src/note_demo tests`; không thêm `--fix` vào cổng CI. Một điều kiện xem xét lại cụ thể là nâng phiên bản formatter, vì phải review riêng diff do đổi công cụ. Nếu chọn giữ Black, dùng phương án A và thay cổng kiểm tra format bằng Black, không giữ thêm Ruff format.
- **X:** giữ Black là hợp lý để tránh đổi trình bày hàng loạt trước phát hành. Không nhất thiết thay linter theo formatter.
- **Y:** không chấp nhận chỉ vì máy cá nhân chạy Python mới. Target phải phản ánh môi trường ứng dụng cam kết hỗ trợ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `ruff check` thành công không đồng nghĩa `ruff format --check` thành công?
2. Black và Ruff cho kết quả giống nhau ở mẫu A có chứng minh chúng tương đương trên mọi tệp không?
3. Target của công cụ khác Python chạy công cụ và Python ứng dụng hỗ trợ như thế nào?
4. Vì sao dòng vượt 88 ký tự chưa đủ để kết luận formatter lỗi? E501 bổ sung trách nhiệm gì?
5. Một diff xóa import không dùng nên được quy về bước nào khi đã chọn Ruff? Vì sao việc quy nguồn quan trọng?
6. Vì sao kho đã dùng Black ổn định có thể giữ Black, dù ca `note_demo` chọn Ruff? Khi nào nên xem xét lại quyết định?

<details>
<summary>Mở đáp án Câu hỏi 1–6</summary>

1. Hai lệnh kiểm hai hợp đồng khác nhau: linter xét các luật đã chọn, formatter xét bố cục. Một tệp có thể không vi phạm lint nhưng còn lệch dấu nháy hoặc khoảng trắng theo formatter.
2. Không. Mẫu A chỉ cung cấp bằng chứng cho chính đầu vào đó; mẫu B đã nêu khác biệt dòng trống. Cần đọc tập fixture đại diện, nhất là comment và các vị trí có chi phí chuyển đổi.
3. Python chạy công cụ là môi trường thực thi công cụ; Python ứng dụng hỗ trợ là hợp đồng phát hành; target hướng dẫn xử lý theo phiên bản. Cả ba cần được phân biệt vì máy phát triển mới hơn không tự thay đổi hợp đồng triển khai.
4. `line-length` là mục tiêu và có ngoại lệ như chuỗi dài ở mẫu D. Nếu bật E501, nhóm chấp nhận thêm một cổng lint và phải xử lý các dòng còn bị báo mà không làm đổi dữ liệu.
5. Quy về lint/sửa lint, chẳng hạn F401 trong `ruff check`, không về formatter. Quy nguồn giữ phép so sánh diff công bằng và giúp người review nhận ra thay đổi ngoài trình bày.
6. Lịch sử Black ổn định làm chi phí review diff chuyển đổi trở thành một dữ kiện thực. Có thể xem xét lại khi đổi dải Python hỗ trợ, nâng formatter, thêm luật ảnh hưởng trình bày hoặc gặp diff khiến comment khó hiểu; không đổi chỉ vì sở thích nhất thời.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ một formatter duy nhất trong bản quyết định và nhất quán ở editor, hook, CI dự kiến.
- [ ] Đối chiếu hai ứng viên từ cùng bản gốc, cùng tập fixture do nhóm sở hữu; không nối đầu ra công cụ này vào công cụ kia để chấm diff.
- [ ] Ghi Black 25.1.0/Ruff 0.11.13 là mốc minh họa, preview tắt; không gọi chúng là phiên bản mới nhất.
- [ ] Giữ target `py311` khớp hợp đồng `>=3.11,<3.12` của ca mẫu, đúng kiểu danh sách cho Black và chuỗi cho Ruff.
- [ ] Loại hoặc sửa mẫu C thay vì nâng target khi runtime vẫn là 3.11.
- [ ] Phân biệt `line-length = 88` với E501 và nêu rõ chính sách được chọn cho chuỗi D.
- [ ] Khi chia literal, kiểm tra dấu cách tại ranh giới và không thêm `\n` vào giá trị thông báo.
- [ ] Tách diff format khỏi thay đổi import; quy F401 và nhóm I về bước lint.
- [ ] Không chọn các luật lint tranh chấp đã minh họa; cấu hình dùng đúng bảng của `pyproject.toml`.
- [ ] Đối chiếu đầu ra tĩnh của ca `empty`: số 0 và nhãn `waiting` đều phải được giữ.
- [ ] Thiết kế hai cổng CI không tự sửa mã: lint và kiểm tra format; không coi hai cổng này là kiểm thử hành vi.
- [ ] Ghi điều kiện xem xét lại quyết định và chỉ báo cáo kết quả dự kiến, không tuyên bố đã chạy ví dụ trong bài.

## Kết luận

Chọn formatter là phân chia trách nhiệm, không phải thi xem công cụ nào sửa nhiều dòng hơn. Hãy so cùng đầu vào, đọc diff, giữ đúng Python đích, thống nhất ý nghĩa của giới hạn dòng và loại xung đột lint. Với `note_demo`, quyết định là **Ruff format duy nhất, Ruff lint riêng, target 3.11, mục tiêu 88 và phiên bản được khóa**. Quan trọng hơn tên công cụ là mọi thành viên và mọi cổng kiểm tra cùng thực hiện một quyết định đã được giải thích.

## Tài liệu tham khảo

- [Black: phong cách mã hiện hành](https://black.readthedocs.io/en/stable/the_black_code_style/current_style.html)
  Tra quy tắc bố cục, dấu phẩy và các ngoại lệ của mục tiêu chiều dài dòng.
- [Black: cách dùng và cấu hình](https://black.readthedocs.io/en/stable/usage_and_configuration/the_basics.html)
  Tra `target-version`, `required-version`, `--check` và `--diff` khi đọc phương án Black.
- [Ruff formatter](https://docs.astral.sh/ruff/formatter/)
  Tra trách nhiệm formatter, sắp import qua linter và các luật lint có thể xung đột.
- [Ruff: khác biệt với Black tại mốc 0.11.13](https://raw.githubusercontent.com/astral-sh/ruff/0.11.13/docs/formatter/black.md)
  Đối chiếu quy tắc dòng trống đầu khối dùng để suy luận mẫu B tại mốc minh họa.
- [Ruff: cấu hình](https://docs.astral.sh/ruff/configuration/)
  Tra cấu trúc `pyproject.toml`, cách chỉ định cấu hình và giao diện dòng lệnh.
- [Python 3.12: cú pháp tham số kiểu](https://docs.python.org/3/whatsnew/3.12.html#pep-695-type-parameter-syntax)
  Xác định thời điểm xuất hiện câu lệnh `type` để giải thích vì sao mẫu C vượt hợp đồng 3.11.
