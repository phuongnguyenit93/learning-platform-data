# Khai báo phụ thuộc, giới hạn phiên bản và environment marker

> **Trọng tâm bài học:** Biểu diễn đúng tên distribution, khoảng phiên bản, extras và điều kiện môi trường để cùng một ứng dụng có thể được cài đúng theo từng cấu hình hỗ trợ. **Nguyên tắc cốt lõi:** Khai báo phải khớp với API mà mã thực sự dùng; metadata mô tả điều được phép, còn kết quả khóa và kiểm thử xác nhận tổ hợp được phát hành.

## Mục tiêu học tập

- Phân biệt phụ thuộc trực tiếp, bắc cầu, runtime, build và phát triển để đặt chúng đúng nơi khai báo.
- Diễn giải phép giao các điều kiện phiên bản và chọn lower bound, upper bound, `~=` hoặc pin theo chính sách cụ thể.
- Viết environment marker hợp lệ và lập bảng áp dụng theo phiên bản Python, nền tảng và extra được chọn.
- Phân biệt metadata dự án, requirements, constraints và lock khi giải thích một lỗi resolver.
- Hoàn thiện cấu hình của ứng dụng CLI có API tùy chọn, đồng bộ marker với nhánh import và xác định các bước kiểm chứng trước phát hành.

Một ứng dụng Python không chỉ gồm mã do nhóm tự viết. Công cụ dòng lệnh có thể cần thư viện HTTP; dịch vụ web cần framework, máy chủ ASGI hoặc WSGI và trình điều khiển cơ sở dữ liệu; tác vụ nền cần thư viện hàng đợi. Khai báo phụ thuộc là cách biến các nhu cầu đó thành hợp đồng mà công cụ đóng gói có thể đọc, kiểm tra và giải quyết.

Hợp đồng này cần trả lời ba câu hỏi độc lập:

1. **Cần distribution nào?** Ví dụ `httpx`, không nhất thiết là tên được dùng trong câu lệnh `import`.
2. **Chấp nhận những phiên bản nào?** Ví dụ `>=0.27,<1`.
3. **Khi nào mới cần nó?** Ví dụ chỉ trên Windows, hoặc chỉ với Python cũ hơn một phiên bản nhất định.

Bài học tập trung vào cách biểu diễn ba thông tin đó, chọn giới hạn phiên bản có lý do và tránh những khai báo cài được trên máy cá nhân nhưng hỏng khi kiểm thử hoặc triển khai.

> Các phiên bản trong ví dụ là dữ liệu minh họa cú pháp và chính sách tương thích, không phải khuyến nghị dùng phiên bản mới nhất. Chỉ công bố một khoảng tương thích sau khi đã kiểm tra với ứng dụng thực tế.

## 1. Phụ thuộc trực tiếp, phụ thuộc bắc cầu và các loại môi trường

Giả sử ứng dụng `order-service` gọi một API ngoài bằng HTTPX và cung cấp một API bằng FastAPI. Nhóm chủ động lựa chọn hai thư viện này nên chúng là **phụ thuộc trực tiếp**. Nếu một thư viện cần thêm thư viện khác, nhu cầu đó tạo thành **phụ thuộc bắc cầu**.

```text
order-service
├── httpx                 phụ thuộc trực tiếp
│   └── các phụ thuộc     phụ thuộc bắc cầu
└── fastapi               phụ thuộc trực tiếp
    └── các phụ thuộc     phụ thuộc bắc cầu
```

Công cụ giải quyết phụ thuộc phải tìm một tập phiên bản thỏa mãn đồng thời tất cả yêu cầu trong đồ thị. Nếu ứng dụng yêu cầu `shared-lib>=2` nhưng một thành phần khác yêu cầu `shared-lib<2`, không tồn tại phiên bản thỏa mãn cả hai. Đổi thứ tự các dòng khai báo không giải quyết được mâu thuẫn này.

Một nguyên tắc quan trọng: **nếu mã ứng dụng trực tiếp import và sử dụng API của một thư viện bên ngoài, hãy khai báo thư viện đó như một phụ thuộc trực tiếp**. Đừng dựa vào việc hiện nay thư viện ấy tình cờ được cài qua một gói khác. Gói trung gian có thể ngừng sử dụng nó ở bản phát hành sau.

Cũng cần phân biệt nhu cầu theo giai đoạn:

| Loại | Dùng vào lúc nào? | Ví dụ | Nơi khai báo điển hình |
|---|---|---|---|
| Runtime | Chạy ứng dụng đã cài | HTTP client, framework web, DB driver | `[project].dependencies` |
| Runtime tùy chọn | Chạy một tính năng được chọn thêm | API web, một backend dữ liệu | `[project.optional-dependencies]` |
| Phát triển/kiểm thử | Làm việc với mã nguồn | Trình kiểm thử, lint, kiểm tra kiểu | Nhóm phát triển do công cụ quản lý hoặc tệp riêng |
| Build | Tạo wheel hoặc source distribution | Build backend | `[build-system].requires` |

Đưa một thư viện vào môi trường build không làm nó tự trở thành phụ thuộc runtime. Ngược lại, khai báo runtime cũng không bảo đảm thư viện có mặt trong môi trường build cô lập. Với ứng dụng triển khai thực tế, nên tránh đưa toàn bộ công cụ phát triển vào môi trường chạy chỉ vì chúng đang có trên máy lập trình viên.

## 2. Đọc một chuỗi yêu cầu phụ thuộc

Một yêu cầu thường có hình thức:

```text
package-name[extra-a,extra-b]>=1.4,<2; python_version >= "3.10"
```

Có thể tách thành các phần:

| Thành phần | Vai trò |
|---|---|
| `package-name` | Tên distribution được cài |
| `[extra-a,extra-b]` | Chọn thêm tập phụ thuộc tùy chọn mà distribution đó công bố |
| `>=1.4,<2` | Tập điều kiện phiên bản; tất cả phải cùng đúng |
| `;` | Bắt đầu điều kiện môi trường |
| `python_version >= "3.10"` | Chỉ áp dụng yêu cầu khi điều kiện đúng |

Ví dụ một chuỗi yêu cầu có thể đặt trong `pyproject.toml`:

```toml
dependencies = [
  "httpx>=0.27,<1",
  "colorama>=0.4.6,<1; sys_platform == 'win32'",
]
```

Các chuỗi tuân theo cú pháp requirement của Python packaging. TOML chỉ là lớp chứa bên ngoài: cặp dấu nháy kép bao chuỗi TOML; dấu nháy đơn bên trong bao giá trị marker. Đảo hai kiểu nháy cũng được nếu vẫn đúng cú pháp TOML và requirement.

### 2.1 Tên gói không nhất thiết trùng tên import

Ví dụ distribution `PyYAML` cung cấp module được import bằng `yaml`. Không suy ra tên khai báo bằng cách sao chép mọi tên đứng sau `import`.

Khi so sánh tên distribution, hệ sinh thái đóng gói chuẩn hóa chữ hoa/thường và các nhóm ký tự `-`, `_`, `.`. Tuy nhiên, nên giữ một cách viết nhất quán trong dự án thay vì trộn nhiều dạng tên. Chuẩn hóa tên không có nghĩa là hai dự án có tên gần giống nhau là cùng một dự án.

### 2.2 Yêu cầu có thể tham chiếu trực tiếp đến một artifact

Một dạng khác là:

```text
internal-client @ https://packages.example.invalid/internal-client-1.2.0-py3-none-any.whl
```

Dòng này minh họa cú pháp `name @ URL`; miền `.invalid` không phải địa chỉ tải thật. Tham chiếu trực tiếp có thể hữu ích với artifact nội bộ, nhưng làm tăng yêu cầu về quyền truy cập, khả năng tồn tại lâu dài và kiểm tra nguồn gốc. Không đưa token, mật khẩu hoặc URL chứa bí mật vào tệp được commit. Nếu dùng nguồn Git trong một workflow hỗ trợ nó, nhánh có thể thay đổi; cần một revision bất biến để tái lập chính xác.

Với phụ thuộc công khai thông thường, tên gói và giới hạn phiên bản dễ phân phối hơn việc gắn trực tiếp URL tải. Khả năng chấp nhận direct URL khi xuất bản còn phụ thuộc chính sách của kho nhận gói.

## 3. Chọn nơi khai báo: metadata, requirements, constraints và lock

Các loại tệp có thể chứa những dòng trông giống nhau nhưng không có cùng mục đích.

### 3.1 `pyproject.toml`: nhu cầu của chính dự án

Đoạn sau là phần metadata minh họa, không phải toàn bộ cấu hình build của một dự án:

```toml
[project]
name = "order-service"
version = "0.1.0"
requires-python = ">=3.10"
dependencies = [
  "httpx>=0.27,<1",
  "tomli>=2,<3; python_version < '3.11'",
]

[project.optional-dependencies]
web = [
  "fastapi>=0.110,<1",
  "uvicorn>=0.29,<1",
]
database = [
  "SQLAlchemy>=2.0,<3",
]
```

`dependencies` mô tả những gì cần để sử dụng phần chức năng nền tảng. `optional-dependencies` công bố các extras do dự án cung cấp. Ví dụ trên cho phép người cài chọn thêm `web` hoặc `database`.

`requires-python` là một điều kiện trên **phiên bản trình thông dịch của toàn dự án**, không phải tên một package. Không viết `python>=3.10` vào `dependencies` với kỳ vọng công cụ sẽ cài hoặc nâng Python.

### 3.2 Requirements: chỉ dẫn cài đặt cho một môi trường

Tệp requirements của pip có thể chứa requirement và cả các chỉ dẫn riêng của pip:

```text
# requirements-dev.txt
-e .[web,database]
pytest>=8,<9
```

Nếu lưu đoạn này trong dự án đã có cấu hình build và mã nguồn phù hợp, lệnh cài là:

```bash
python -m pip install -r requirements-dev.txt
```

`-e` yêu cầu cài editable, phù hợp khi phát triển với backend hỗ trợ chế độ đó. Không chuyển nguyên dòng `-e .[web,database]` vào mảng `dependencies`: tùy chọn pip không phải chuỗi requirement hợp lệ trong metadata dự án.

Tương tự, các dòng `-r another-file.txt`, `-c constraints.txt` hoặc tùy chọn kho gói trong requirements không phải cú pháp của `[project].dependencies`.

### 3.3 Constraints: giới hạn, không phải yêu cầu cài

Ví dụ tệp `constraints.txt`:

```text
httpx<0.29
```

Với lệnh:

```bash
python -m pip install -c constraints.txt '.[web]'
```

pip chỉ áp dụng constraint nếu `httpx` xuất hiện trong đồ thị phụ thuộc cần cài. Constraint không tự yêu cầu cài `httpx`, không ghi đè điều kiện của dự án và không thể ép công cụ chấp nhận một tổ hợp không tương thích.

Nếu dự án yêu cầu `httpx>=0.27,<1`, constraint trên thu hẹp tập ứng viên thành `>=0.27,<0.29`. Nếu dự án yêu cầu `httpx>=0.29`, constraint `<0.29` tạo ra mâu thuẫn chứ không có quyền ưu tiên cao hơn metadata.

### 3.4 Lock: kết quả cụ thể được chọn để tái lập

Một khoảng như `httpx>=0.27,<1` biểu diễn những phiên bản được phép, không khẳng định phiên bản nào sẽ được chọn ở mọi lần cài. Một tệp lock do công cụ quản lý ghi lại lựa chọn cụ thể, thường kèm thông tin để tái lập artifact và các nhánh môi trường mà công cụ hỗ trợ.

Đối với ứng dụng, mô hình hữu ích là:

```mermaid
flowchart TD
    A["Mã sử dụng API và tính năng cụ thể"] --> B["Khai báo khoảng phiên bản và extras"]
    B --> C["Đánh giá marker cho môi trường đích"]
    C --> D["Resolver giao các ràng buộc và constraints"]
    D --> E{"Có tổ hợp phù hợp?"}
    E -->|Không| F["Tìm yêu cầu mâu thuẫn và sửa chính sách"]
    F --> B
    E -->|Có| G["Lưu kết quả khóa và cài môi trường sạch"]
    G --> H{"Kiểm thử ứng dụng đạt?"}
    H -->|Không| F
    H -->|Có| I["Phát hành tổ hợp đã kiểm chứng"]
```

Không mặc định một lock tạo trên máy cá nhân có thể dùng nguyên trạng cho mọi hệ điều hành, kiến trúc và phiên bản Python. Phải kiểm tra phạm vi đa nền tảng của định dạng và công cụ đang dùng. Một bản xuất `pip freeze` hữu ích để xem những gì đang cài, nhưng tự nó không phân biệt phụ thuộc trực tiếp với bắc cầu, không giải thích các marker cần cho môi trường khác và không chứng minh tính tái lập trên nhiều nền tảng.

## 4. Giới hạn phiên bản: đọc như phép giao các tập hợp

Các điều kiện cách nhau bằng dấu phẩy có nghĩa là **và**, không phải **hoặc**:

```text
sample-lib>=1.4,<2,!=1.7.2
```

Chỉ các phiên bản đồng thời thỏa cả ba điều kiện mới là ứng viên. Mỗi yêu cầu trong đồ thị tiếp tục thu hẹp tập ứng viên đó.

| Cú pháp | Ý nghĩa chính | Ví dụ |
|---|---|---|
| `>=` | Ít nhất bằng một phiên bản | `>=1.4` |
| `>` | Lớn hơn một phiên bản | `>1.4` |
| `<=` | Không lớn hơn một phiên bản | `<=1.9` |
| `<` | Nhỏ hơn một phiên bản | `<2` |
| `==` | Khớp phiên bản theo quy tắc chuẩn | `==1.4.2` |
| `!=` | Loại một phiên bản hoặc một tiền tố hợp lệ | `!=1.4.2`, `!=1.5.*` |
| `~=` | Khoảng tương thích dựa trên số thành phần được ghi | `~=1.4.2` |
| `==1.4.*` | Khớp tiền tố phần release | Nhận các bản phù hợp tiền tố `1.4` |

`==1.4.*` và `>=1.4,<1.5` gần nhau trong nhiều tình huống phiên bản final, nhưng không nên tự ý thay thế các biểu thức khi có pre-release hoặc post-release mà chưa kiểm tra quy tắc cụ thể. Mục đích là chọn cú pháp phản ánh chính sách muốn công bố, không chỉ một cách viết ngắn hơn.

### 4.1 Các điều kiện không hoạt động như so sánh chuỗi thông thường

Python packaging có quy tắc phiên bản riêng. Chẳng hạn `1.10` mới hơn `1.9`, không bị xếp trước `1.9` chỉ vì so sánh ký tự. Các dạng release có số 0 cuối cũng có quy tắc chuẩn hóa; `==1.4` không nên được hiểu như phép so sánh đúng từng ký tự của tên tệp.

Không dùng `^1.4`, `~1.4` hoặc `1.4 || 2.0` trong metadata chuẩn. Một công cụ có thể có cú pháp cấu hình riêng, nhưng điều đó không làm các biểu thức ấy hợp lệ trong chuỗi requirement chuẩn. Toán tử chuẩn là `~=`, không phải `~`.

Toán tử `===` dành cho trường hợp khớp phiên bản tùy ý rất đặc biệt, thường liên quan đến định danh phiên bản không theo quy tắc thông thường. Nó không phải cách viết “pin chặt hơn” nên dùng mặc định cho ứng dụng.

### 4.2 Lower bound phải có cơ sở trong mã

Giả sử ứng dụng bắt đầu dùng API chỉ có từ `sample-lib` phiên bản `1.6`. Khai báo:

```text
sample-lib>=1.0,<2
```

là một lời hứa sai: trình cài có quyền chọn `1.0` dù mã không chạy với bản ấy. Lower bound nên phản ánh phiên bản tối thiểu thực sự đủ tính năng và các yêu cầu tương thích cần thiết.

Một cách kiểm tra có giá trị là chạy bộ kiểm thử với các phiên bản thấp nhất được hỗ trợ, không chỉ với bản mới nhất đang cài trên máy. Nếu một nhóm không duy trì được kiểm tra ở mức tối thiểu đã công bố, nên thu hẹp chính sách thay vì giữ một khoảng rộng không có bằng chứng.

### 4.3 Upper bound là quyết định quản trị rủi ro

Ví dụ:

```text
sample-lib>=1.6,<2
```

cho phép cập nhật trong dòng `1.x`, loại dòng `2.x`. Đây có thể là lựa chọn hợp lý nếu nhóm đã kiểm thử dòng `1.x` và muốn chủ động nâng major. Nhưng không phải mọi dự án đều dùng semantic versioning nghiêm ngặt, và một bản minor cũng có thể đổi hành vi mà ứng dụng phụ thuộc.

Vì vậy:

- Đừng coi `<2` là bằng chứng rằng mọi bản dưới `2` đều an toàn.
- Đừng thêm upper bound tùy tiện chỉ vì một phiên bản chưa ra đời.
- Với ứng dụng, dùng lock và một quy trình cập nhật có kiểm thử để kiểm soát bản thực sự triển khai.
- Khi áp dụng giới hạn do lỗi đã biết, ghi rõ lý do và điều kiện gỡ giới hạn để tránh khóa cũ tồn tại mãi.

Một loại trừ như `!=1.7.2` có thể tránh một bản hồi quy riêng lẻ. Nếu có sẵn bản vá phù hợp, cập nhật và kiểm thử bản vá vẫn cần thiết; thêm `!=` không tự chứng minh ứng dụng đã hết rủi ro.

## 5. Phân biệt `~=`, wildcard và pin chính xác

### 5.1 Cùng là `~=`, số thành phần làm thay đổi khoảng

```text
sample-lib~=2.4
```

tương đương với hai điều kiện chuẩn:

```text
sample-lib>=2.4,==2.*
```

Nó giữ trong dòng major `2` nhưng vẫn cho phép `2.5`, `2.9` và các bản tương thích với điều kiện tiền tố đó.

Ngược lại:

```text
sample-lib~=2.4.1
```

tương đương:

```text
sample-lib>=2.4.1,==2.4.*
```

Nó không cho phép `2.5`. Ghi thêm một thành phần không phải thay đổi trang trí; nó thay đổi biên được nâng tự động.

| Khai báo | Các điều kiện tương đương | Có nhận bản final `2.5.0` không? |
|---|---|---|
| `~=2.4` | `>=2.4,==2.*` | Có |
| `~=2.4.1` | `>=2.4.1,==2.4.*` | Không |
| `==2.4.*` | Khớp tiền tố `2.4` | Không |
| `==2.4.1` | Khớp phiên bản cụ thể theo quy tắc chuẩn | Không |

`~=2` không phải một biểu thức compatible release hợp lệ: toán tử này cần ít nhất hai thành phần của release. Khi muốn từ `2` đến trước `3`, viết rõ `>=2,<3`.

### 5.2 Pin chính xác có mục đích riêng

```text
sample-lib==2.4.1
```

làm giảm số phiên bản có thể chọn của **gói đó**, nhưng không tự khóa toàn bộ đồ thị. Các phụ thuộc bắc cầu vẫn có thể thay đổi nếu chưa được khóa. Hơn nữa, một phiên bản có thể có nhiều artifact cho nền tảng khác nhau; pin tên và phiên bản chưa phải kiểm soát đầy đủ nguồn tải và hash.

Một ứng dụng có thể triển khai theo các phiên bản khóa chính xác trong khi metadata vẫn nêu khoảng tương thích có chủ đích. Hai việc không mâu thuẫn:

- Metadata nói ứng dụng **cho phép** dùng những bản nào.
- Kết quả khóa nói một lần phát hành **đã chọn và kiểm chứng** những bản nào.

Không tự động đưa hàng trăm dòng từ một môi trường phát triển đang dùng chung vào `dependencies`. Cách đó biến công cụ phụ và các thư viện cài thử thành hợp đồng runtime của ứng dụng.

## 6. Pre-release, post-release và local version

Nhìn một dãy phiên bản thường gặp:

```text
1.4.dev1 → 1.4a1 → 1.4b1 → 1.4rc1 → 1.4 → 1.4.post1
```

Đây là minh họa thứ tự của các dạng trong cùng một dòng release: bản phát triển, alpha, beta, release candidate, final và hậu phát hành. Một định danh như `1.4+company.1` là **local version**, thường dùng để nhận diện bản build riêng; nó không thay thế một chính sách phát hành công khai rõ ràng.

Có hai lớp cần phân biệt:

1. Phiên bản có phù hợp với các toán tử so sánh hay không.
2. Công cụ có xem pre-release là ứng viên trong lần giải quyết đó hay không.

Một khoảng như `>=1.4,<2` không nên được hiểu là luôn tự động lấy mọi bản beta trong khoảng. Với pip, pre-release thông thường bị loại khỏi lựa chọn mặc định. Khi cần dùng chúng, hãy yêu cầu một pre-release cụ thể hoặc cho phép qua tùy chọn phù hợp; không dựa vào giả định resolver luôn tự chuyển sang beta khi thiếu bản ổn định.

Khi chủ động thử một bản ứng viên, có thể khai báo rõ một pre-release:

```text
sample-lib==2.0rc1
```

Hoặc bật cho phép pre-release trong một môi trường kiểm thử riêng nếu đó là mục tiêu của lần cài. Không bật rộng cho toàn bộ môi trường production chỉ để vượt qua một lỗi giải quyết phụ thuộc mà chưa biết nguyên nhân.

Local version có quy tắc so khớp riêng. Chẳng hạn một pin public version `==1.4` có thể chấp nhận bản mang nhãn local tương ứng. Nếu cần đảm bảo đúng artifact nội bộ, cần kiểm soát nguồn và tính toàn vẹn của artifact, không chỉ nhìn dòng `==`.

## 7. Environment marker: điều kiện chọn phụ thuộc

Marker đứng sau dấu chấm phẩy và được công cụ cài đặt đánh giá theo môi trường liên quan. Nếu marker sai, requirement đó không được đưa vào tập yêu cầu áp dụng cho môi trường ấy.

```text
colorama>=0.4.6,<1; sys_platform == "win32"
```

Dòng này có nghĩa: cần `colorama` trong khoảng đã nêu **nếu** môi trường là Windows. Nó không có nghĩa là `colorama` không thể chạy ở nơi khác, cũng không cấm một phụ thuộc khác kéo `colorama` vào.

### 7.1 Những biến thường dùng

| Biến | Thông tin | Giá trị minh họa |
|---|---|---|
| `python_version` | Major và minor của Python | `"3.10"`, `"3.11"` |
| `python_full_version` | Phiên bản Python đầy đủ | `"3.11.9"` |
| `sys_platform` | Nền tảng theo `sys.platform` | `"win32"`, `"linux"`, `"darwin"` |
| `os_name` | Họ hệ điều hành theo `os.name` | `"nt"`, `"posix"` |
| `platform_system` | Tên hệ điều hành do `platform.system()` trả về | `"Windows"`, `"Linux"`, `"Darwin"` |
| `platform_machine` | Tên kiến trúc theo môi trường | `"x86_64"`, `"AMD64"`, `"aarch64"`, `"arm64"` |
| `implementation_name` | Tên implementation | `"cpython"`, `"pypy"` |
| `platform_python_implementation` | Tên implementation dạng hiển thị | `"CPython"`, `"PyPy"` |

Không hoán đổi các giá trị chỉ vì chúng nói về cùng một khái niệm. `sys_platform == 'Windows'` không phải cách kiểm tra Windows; dùng `sys_platform == 'win32'` hoặc đúng biến tương ứng. Tương tự, `os_name == 'posix'` không phân biệt Linux với macOS.

Chuỗi kiến trúc có thể khác nhau giữa hệ điều hành và implementation. Không viết marker phụ thuộc `platform_machine` chỉ dựa trên một chuỗi thấy ở máy cá nhân rồi tuyên bố hỗ trợ toàn bộ ARM hoặc x86. Kiểm tra môi trường mục tiêu và khả năng phân phối wheel trước khi quyết định.

### 7.2 Phân biệt phiên bản Python rút gọn và đầy đủ

```text
tomli>=2,<3; python_version < "3.11"
```

Đây là lựa chọn có chủ đích: `tomllib` có trong thư viện chuẩn từ Python 3.11, còn Python 3.10 cần một nhánh thay thế nếu ứng dụng đọc TOML theo cách này.

Nếu cần tránh một phiên bản patch cụ thể vì vấn đề đã xác nhận, phải xét `python_full_version`, chẳng hạn một điều kiện có ngưỡng `"3.11.9"`. Dùng `python_version` sẽ mất phần patch và không thể phân biệt `3.11.8` với `3.11.9`.

Với các biến phiên bản, công cụ sử dụng ngữ nghĩa so sánh phiên bản phù hợp, không so sánh `"3.10"` với `"3.9"` theo thứ tự ký tự thông thường. Nhưng những biến như tên hệ điều hành vẫn là chuỗi có giá trị cụ thể, cần viết đúng.

### 7.3 Kết hợp `and`, `or` và dấu ngoặc

```text
sample-lib>=1,<2; python_version < "3.11" and sys_platform == "win32"
```

Chỉ áp dụng khi **cả hai** điều kiện đúng.

```text
sample-lib>=1,<2; sys_platform == "linux" or sys_platform == "darwin"
```

Áp dụng trên Linux **hoặc** macOS.

Khi trộn nhiều nhánh, đặt dấu ngoặc để thể hiện ý định:

```text
sample-lib>=1,<2; (sys_platform == "linux" or sys_platform == "darwin") and python_version >= "3.10"
```

Phần trước dấu `;` vẫn là một yêu cầu phiên bản cho một package. `or` ở marker không phải toán tử để ghép hai khoảng phiên bản ở phần specifier.

Các toán tử `in` và `not in` trong marker làm việc với quan hệ chứa chuỗi; chúng không biến một chuỗi thành danh sách JSON hay tập hợp. Để dễ đọc và tránh khớp chuỗi ngoài ý muốn, ưu tiên các phép `==` kết hợp `or` khi liệt kê vài hệ điều hành.

### 7.4 Marker không đọc cấu hình nghiệp vụ

Marker không phải câu lệnh Python tùy ý. Không có các biến tự tạo như `ENV`, `USE_POSTGRES`, `DEPLOY_REGION` hay `CI` chỉ vì chúng tồn tại trong biến môi trường hệ điều hành. Ví dụ sau không phải marker hợp lệ:

```text
psycopg>=3,<4; USE_POSTGRES == "1"
```

Nếu một tính năng tùy chọn cần driver PostgreSQL, hãy dùng extra hoặc một tập phụ thuộc triển khai được quản lý rõ ràng. Nếu ứng dụng chọn backend bằng cấu hình runtime, mã phải xử lý trường hợp dependency tương ứng chưa được cài và đưa ra thông báo có ích.

Marker cũng không kiểm tra được API bên ngoài còn hoạt động hay cơ sở dữ liệu đã sẵn sàng. Đó là trách nhiệm cấu hình, kiểm tra sức khỏe và vận hành của ứng dụng.

## 8. Extras và marker giải quyết hai câu hỏi khác nhau

**Extra** trả lời: người cài có chọn tính năng bổ sung này không? **Marker** trả lời: requirement này có phù hợp môi trường không? Hai cơ chế có thể cùng xuất hiện.

```toml
[project.optional-dependencies]
terminal = [
  "colorama>=0.4.6,<1; sys_platform == 'win32'",
]
web = [
  "fastapi>=0.110,<1",
  "uvicorn>=0.29,<1",
]
```

Trong cấu hình minh họa này:

- Cài dự án bình thường không yêu cầu các dependency của `terminal` hoặc `web` chỉ vì chúng được liệt kê.
- Chọn extra `terminal` trên Windows làm requirement `colorama` có hiệu lực.
- Chọn extra `terminal` trên Linux không làm requirement đó có hiệu lực.
- Chọn extra `web` bổ sung framework và máy chủ, vẫn giữ các dependency nền tảng.

Tại thư mục nguồn của dự án đã được cấu hình đầy đủ:

```bash
python -m pip install '.[web]'
python -m pip install '.[web,terminal]'
```

Các dấu nháy giúp shell không diễn giải ký tự đặc biệt như `[]`. Trên Windows, dùng cách trích dẫn phù hợp shell, ví dụ dấu nháy kép trong `cmd.exe`:

```bat
python -m pip install ".[web,terminal]"
```

Extras là cơ chế **cộng thêm**, không loại bỏ dependency đã có. Không thể dùng extra để nói “cài backend A và gỡ backend B” nếu B vốn đã nằm trong dependencies nền tảng.

Ngoài ra, `package[feature]` có nghĩa là chọn extra do **package đó** công bố. Viết `httpx[my-feature]` không tự định nghĩa được tính năng mới cho HTTPX. Muốn định nghĩa extra của ứng dụng, dùng một khóa tương ứng trong `[project.optional-dependencies]`.

Trong metadata đã được build, dependency tùy chọn có thể được biểu diễn bằng marker liên quan đến biến `extra`. Người viết `pyproject.toml` thông thường không cần thêm thủ công `extra == 'web'` vào từng dòng đã nằm dưới `optional-dependencies.web`; backend sẽ tạo metadata thích hợp. Biến này có ngữ cảnh sử dụng đặc biệt, không phải một biến môi trường hệ điều hành để tùy ý đặt.

Một extra tên `dev` có thể dùng cho công việc nội bộ, nhưng vẫn là extra được công bố trong metadata nếu đặt ở `optional-dependencies`. Các dependency group hoặc nhóm phát triển riêng của công cụ là cơ chế khác; đừng giả định tên nhóm phát triển nào cũng cài được bằng cú pháp `[dev]`.

## 9. Sản phẩm mẫu: một ứng dụng đọc TOML và có API tùy chọn

### 9.1 Chính sách của ứng dụng

Giả sử `order-service` có các yêu cầu sau:

- Hỗ trợ Python từ 3.10; ma trận kiểm thử xác định rõ các minor đang được cam kết hỗ trợ.
- Phần lõi gọi API qua HTTPX và đọc cấu hình TOML.
- Dùng `tomllib` khi chạy trên Python 3.11 trở lên, dùng `tomli` trên Python 3.10.
- API web là tính năng có thể chọn thêm; bản CLI không bắt buộc mang theo framework và máy chủ ASGI.

Khai báo tương ứng là phần metadata ở mục 3.1. Đường đọc cấu hình nằm trong tệp `src/order_service/config.py` với toàn bộ nội dung sau; mục 9.4 sẽ bổ sung các tệp còn lại để tạo ứng dụng cài được:

```python
import sys
from pathlib import Path

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib


def load_config(path: Path) -> dict:
    with path.open("rb") as stream:
        return tomllib.load(stream)
```

Mã và khai báo phải đồng ý với nhau:

```text
python_version < "3.11"  → cài tomli   → mã import tomli
python_version >= "3.11" → không cần  → mã import tomllib
```

Không khai báo `tomllib` như package bên ngoài: đây là module thư viện chuẩn trên các phiên bản Python tương ứng. Cũng không viết `import tomli` không điều kiện nếu marker đã nói rằng nó không cần được cài trên Python mới.

### 9.2 Tự lập bảng áp dụng trước khi cài

Giả sử chỉ xét các requirement trực tiếp trong cấu hình minh họa, chưa xét dependency bắc cầu:

| Môi trường | Extras được chọn | `httpx` | `tomli` | `fastapi`, `uvicorn` |
|---|---|---|---|---|
| Python 3.10, Linux | Không | Có | Có | Không |
| Python 3.11, Linux | Không | Có | Không | Không |
| Python 3.10, Windows | `web` | Có | Có | Có |
| Python 3.11, Windows | `web` | Có | Không | Có |

“Không” ở đây có nghĩa là cấu hình này không yêu cầu trực tiếp package đó trong hàng đang xét. Nó không chứng minh package tuyệt đối vắng mặt nếu một thành phần khác yêu cầu cài.

### 9.3 Metadata không chứng minh khả năng hỗ trợ toàn bộ Python tương lai

`requires-python = ">=3.10"` không tự kiểm chứng ứng dụng trên mọi Python mới sẽ xuất hiện. Nó chỉ không đặt upper bound ở metadata. Nhóm vẫn phải ghi rõ phạm vi đã kiểm thử và mở rộng ma trận có chủ đích.

Ngược lại, chỉ dùng marker `python_version >= '3.10'` cho mọi dòng dependencies không ngăn ứng dụng được cài trên Python 3.9. Khi tất cả marker sai, người cài có thể nhận một dự án thiếu các thư viện cần thiết thay vì nhận một thông báo phiên bản Python không được hỗ trợ. Dùng `requires-python` cho giới hạn của cả ứng dụng.

### 9.4 Bộ tệp hoàn chỉnh và luồng chạy đầu-cuối

**Đầu vào cụ thể:** chạy từ thư mục dự án, dùng Python 3.10 hoặc 3.11 trong môi trường sạch; cấu hình có tên dịch vụ `orders` và mã đơn `7`. API đơn hàng được mô phỏng bằng `httpx.MockTransport`, không gọi dịch vụ thật và không cần thông tin đăng nhập. Đây là sản phẩm học tập để kiểm tra khai báo, không phải kết quả xác nhận một bộ phiên bản đã được chạy thử trên mọi nền tảng.

Tạo cấu trúc sau, trong đó `config.py` dùng nguyên nội dung đầy đủ ở mục 9.1:

```text
order-service/
├── pyproject.toml
├── config.toml
└── src/
    └── order_service/
        ├── __init__.py
        ├── config.py
        ├── app.py
        └── web.py
```

`pyproject.toml` có đủ metadata, build backend, cấu hình tìm package và entry point:

```toml
[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[project]
name = "order-service"
version = "0.1.0"
requires-python = ">=3.10"
dependencies = [
  "httpx>=0.27,<1",
  "tomli>=2,<3; python_version < '3.11'",
]

[project.optional-dependencies]
web = [
  "fastapi>=0.110,<1",
  "uvicorn>=0.29,<1",
]

[project.scripts]
order-service = "order_service.app:main"

[tool.setuptools.packages.find]
where = ["src"]
```

`config.toml` là đầu vào ngoài package, không phải một bí mật được nhúng trong wheel:

```toml
[service]
name = "orders"
order_id = 7
```

`src/order_service/__init__.py`:

```python
"""Ứng dụng minh họa khai báo phụ thuộc và marker."""
```

`src/order_service/app.py`:

```python
import argparse
import json
import sys
from pathlib import Path

import httpx

from .config import load_config


def get_order(config_path: Path) -> dict:
    data = load_config(config_path)
    service = data.get("service")
    if not isinstance(service, dict):
        raise ValueError("Thiếu bảng [service] hợp lệ")
    name = service.get("name")
    order_id = service.get("order_id")
    if not isinstance(name, str) or not name.strip():
        raise ValueError("service.name phải là chuỗi không rỗng")
    if type(order_id) is not int or order_id <= 0:
        raise ValueError("service.order_id phải là số nguyên dương")

    def fake_api(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"id": order_id, "state": "ready"})

    transport = httpx.MockTransport(fake_api)
    with httpx.Client(
        transport=transport,
        base_url="https://orders.example.invalid",
    ) as client:
        response = client.get(f"/orders/{order_id}")
        response.raise_for_status()
        return {"service": name.strip(), **response.json()}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, default=Path("config.toml"))
    args = parser.parse_args()
    try:
        result = get_order(args.config)
    except (OSError, ValueError) as exc:
        print(f"Lỗi cấu hình: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

`src/order_service/web.py` chỉ được import khi khởi chạy tính năng web:

```python
from pathlib import Path

from fastapi import FastAPI, HTTPException

from .app import get_order

app = FastAPI()


@app.get("/order")
def read_order() -> dict:
    try:
        return get_order(Path("config.toml"))
    except (OSError, ValueError) as exc:
        raise HTTPException(
            status_code=500,
            detail="Cấu hình dịch vụ không hợp lệ",
        ) from exc
```

Trong shell POSIX, đứng tại thư mục chứa `pyproject.toml` và `config.toml`:

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install .
python -m pip check
order-service --config config.toml
```

Đầu ra CLI mong đợi, mã thoát `0`:

```json
{"service": "orders", "id": 7, "state": "ready"}
```

Muốn bật API, cài lại dự án cùng extra rồi khởi chạy máy chủ từ cùng thư mục:

```bash
python -m pip install '.[web]'
python -m uvicorn order_service.web:app --host 127.0.0.1 --port 8000
```

Ở terminal khác, `curl http://127.0.0.1:8000/order` phải trả JSON với cùng ba trường và HTTP `200`. Không cần chọn `web` để CLI chạy. Khi thử trên Python 3.10 và 3.11, tạo môi trường riêng bằng từng trình thông dịch tương ứng; marker chỉ bỏ yêu cầu trực tiếp `tomli` trên 3.11, không bảo đảm gói ấy tuyệt đối vắng mặt trong một môi trường có thành phần khác.

### 9.5 Phân tích thiết kế và nhánh ngoại lệ

1. **Metadata là nguồn mô tả nhu cầu trực tiếp:** `httpx` được import ở mã lõi nên nằm trong `dependencies`, còn FastAPI và Uvicorn chỉ thuộc extra `web`. Build backend không bị nhầm thành thư viện chạy ứng dụng.
2. **Marker đi cùng nhánh mã:** `config.py` chọn `tomli` đúng nhánh Python 3.10 và `tomllib` ở 3.11 trở lên. Nhờ đó một cấu hình không yêu cầu `tomli` vẫn không cố import nó.
3. **Tách module theo tính năng:** CLI không import `web.py`, vì thế cài bản lõi không cần FastAPI. Chỉ thêm extras vào metadata mà vẫn import framework ở đầu module CLI sẽ phá vỡ sự tách biệt này.
4. **Tách thử nghiệm khai báo khỏi hạ tầng:** transport giả lập khiến đầu ra có thể đối chiếu mà không phụ thuộc mạng. Tên miền `.invalid` là dữ liệu minh họa có chủ đích, không phải nguồn tải hay endpoint hoạt động; bỏ transport giả lập không tạo ra dịch vụ thật.
5. **Không đánh đồng cài được với đã khóa:** các khoảng ở đây dùng để học cách khai báo. Trước phát hành thực tế, nhóm vẫn phải chọn, khóa và kiểm thử một tổ hợp cho từng môi trường cam kết hỗ trợ.

**Nhánh biên có thể tự kiểm tra:** đổi `order_id = 7` thành `order_id = 0` hoặc `order_id = true`. CLI phải ghi thông báo `service.order_id phải là số nguyên dương` ra stderr và thoát `2`, không tạo yêu cầu HTTP. Kiểm tra `type(order_id) is int` được dùng có chủ đích vì `bool` là lớp con của `int` trong Python nhưng không phải mã đơn hợp lệ. API với cùng cấu hình trả `500` và thông báo chung, không đưa đường dẫn tệp nội bộ cho người gọi.

Nếu tệp không tồn tại, `OSError` đi vào nhánh báo lỗi; nếu TOML sai cú pháp, `TOMLDecodeError` là một dạng `ValueError` và cũng được xử lý. Khi chạy ở thư mục khác, CLI cần `--config` trỏ tới tệp thực; ví dụ API cố định đường dẫn tương đối nên yêu cầu khởi chạy từ thư mục dự án. Đây là ràng buộc đầu vào của ví dụ, không phải điều mà environment marker có thể xử lý.

## Lỗi thường gặp và cách sửa

| Hiện tượng | Nguyên nhân thường gặp | Hướng xử lý |
|---|---|---|
| Chạy được trên máy cá nhân, cài mới thiếu module `yaml` | Dùng một dependency bắc cầu mà không khai báo trực tiếp; khi gói trung gian thay đổi, môi trường sạch mất thư viện | Sai: dựa vào gói khác kéo sẵn `PyYAML`. Đúng: thêm `PyYAML` vào `dependencies` với khoảng đã kiểm thử, rồi cài sạch và kiểm tra `import yaml` |
| Cài trên Linux vẫn kéo dependency dự định chỉ dùng trên Windows | Thiếu marker hoặc dùng sai tên/giá trị biến làm điều kiện không phản ánh ý định; gói cũng có thể được yêu cầu từ một nhánh khác | Sai: bỏ marker rồi kỳ vọng pip tự nhận ra mục đích. Đúng: dùng `colorama>=0.4.6,<1; sys_platform == 'win32'`; nếu vẫn có trên Linux, truy ngược requirement khác thay vì coi marker là lệnh cấm cài |
| Marker loại gói đúng nhưng ứng dụng lỗi import | Mã import không điều kiện nên vẫn đòi gói mà metadata không yêu cầu cài | Sai: luôn `import tomli`. Đúng: dùng nhánh `sys.version_info >= (3, 11)` để import `tomllib`, nhánh còn lại import `tomli as tomllib`, đồng bộ với marker `< '3.11'` |
| Resolver báo không thể thỏa mãn yêu cầu | Hai khoảng không giao nhau, có thể do constraints; đổi thứ tự khai báo không tạo thêm ứng viên | Sai: dự án yêu cầu `sample-lib>=2` nhưng constraint giữ `<2`. Đúng: xác định giới hạn có lý do nào cần thay đổi, kiểm thử chính sách mới rồi cập nhật metadata hoặc constraint; không dùng `--no-deps` để che xung đột |
| Bản mới nhất chạy tốt nhưng bản cũ trong khoảng bị lỗi | Lower bound thấp hơn API thực dùng nên trình cài được phép chọn bản thiếu API | Sai: ghi `sample-lib>=1.0` khi API chỉ có từ `1.6`. Đúng: nâng thành `>=1.6` cùng upper bound có lý do, và chạy kiểm thử với bản thấp nhất công bố |
| `~=1.2` cho phép lên `1.9` dù nhóm chỉ muốn `1.2.x` | Hiểu sai số thành phần trong compatible release làm phạm vi nâng rộng hơn chính sách | Sai: dùng `~=1.2` để giữ minor. Đúng: dùng `~=1.2.0` nếu API tối thiểu là `1.2.0`, hoặc `>=1.2,<1.3` khi phù hợp chính sách; kiểm tra riêng cách chọn pre-release |
| Thêm dependency vào build nhưng runtime vẫn thiếu | Nhầm `[build-system].requires` với runtime; môi trường build cô lập không phải môi trường chạy | Sai: chỉ liệt kê `httpx` trong build requirements dù `app.py` import nó. Đúng: khai báo `httpx` trong `[project].dependencies`, giữ build backend trong `[build-system]`, rồi kiểm tra wheel đã cài trong môi trường sạch |
| `pip check` thành công nhưng endpoint lỗi | Metadata nhất quán không đồng nghĩa API thư viện hoặc hành vi ứng dụng đúng | Sai: dùng kết quả `pip check` thay cho nghiệm thu. Đúng: giữ bước đó và thêm thử CLI, import module web, gọi `/order` với cấu hình hợp lệ và cấu hình sai; đối chiếu mã thoát hoặc HTTP status mong đợi |
| Marker đúng nhưng không có bản phân phối cài được | Thiếu wheel phù hợp, Python không được gói hỗ trợ hoặc build thất bại; marker đúng chỉ đưa requirement vào tập cần giải quyết | Sai: đổi marker cho thành sai để bỏ qua một dependency bắt buộc. Đúng: đọc lỗi chọn artifact/build, kiểm tra Python, kiến trúc và wheel được phát hành; chọn tổ hợp được hỗ trợ hoặc chuẩn bị build toolchain phù hợp rồi cài lại |

Không sửa lỗi resolver bằng cách vô hiệu hóa cài phụ thuộc rồi coi môi trường là hợp lệ. `--no-deps` bỏ qua việc cài dependency, không chứng minh chúng tương thích. Tương tự, sửa thủ công mã trong `site-packages` làm máy cá nhân khác với thứ có thể tái tạo từ khai báo dự án.

## 10. Kiểm chứng một thay đổi khai báo

Một thay đổi một dòng trong metadata có thể ảnh hưởng nhiều môi trường. Quy trình kiểm chứng nên bao gồm cả tính hợp lệ của yêu cầu lẫn hành vi ứng dụng.

1. **Nêu lý do thay đổi.** Ứng dụng dùng API mới, bỏ hỗ trợ một Python cũ, thêm extra hay tránh một bản hồi quy?
2. **Đọc phép giao phiên bản.** Kiểm tra lower bound, upper bound, các loại trừ và constraints đang được áp dụng.
3. **Lập bảng marker.** Liệt kê Python, hệ điều hành và extras thuộc phạm vi hỗ trợ; đánh dấu requirement nào phải có.
4. **Giải quyết và cài trong môi trường sạch.** Đừng dựa vào môi trường đã tích lũy dependency từ nhiều thử nghiệm trước.
5. **Kiểm tra metadata sau cài.** Ví dụ dùng lệnh dưới đây trong đúng môi trường ứng dụng.
6. **Chạy kiểm thử thực tế.** Kiểm tra import, CLI, endpoint web, kết nối dữ liệu hoặc tác vụ nền liên quan đến thay đổi.
7. **Cập nhật kết quả khóa theo workflow.** Đọc thay đổi của dependency bắc cầu, không chỉ tên gói vừa chỉnh.

```bash
python -m pip check
```

`pip check` kiểm tra các yêu cầu dependency của package đã cài có được thỏa mãn hay không. Nó không xác nhận ứng dụng an toàn, không kiểm tra đủ đường mã và không chứng minh khả năng chạy trên hệ điều hành khác.

Lệnh cài phải được chạy bằng Python của đúng virtual environment. Dùng `python -m pip` giúp gắn pip với trình thông dịch được gọi. Muốn kiểm chứng Python 3.10 và 3.11, phải có môi trường tương ứng; đổi marker trong một tệp không biến trình thông dịch hiện tại thành một bản Python khác.

Đối với ma trận nhiều nền tảng, kiểm thử trên nền tảng thật hoặc môi trường CI phù hợp là quan trọng. Không giả định rằng truyền một tùy chọn tải wheel cho nền tảng khác đã mô phỏng đầy đủ mọi marker, ABI, thư viện hệ thống và hành vi runtime của nền tảng đó.

## Bài thực hành

Các bài 1–3 là các ca độc lập, không cộng dồn cấu hình. Các tên bắt đầu bằng `sample-` là distribution giả định để luyện đọc yêu cầu, không phải chỉ dẫn cài một dự án có thật.

### Bài 1. Lọc phiên bản theo hợp đồng tối thiểu

**Đầu vào:** dự án khai báo `sample-lib>=1.4,<2,!=1.7.2`. Kho giả định chỉ có các bản final `1.3.9`, `1.4`, `1.7.2`, `1.9.1`, `2.0`. Sau đó nhóm xác nhận mã đã dùng một API chỉ có từ `1.6`.

**Đầu ra cần nộp:** liệt kê các ứng viên trước thay đổi; viết requirement mới phản ánh API tối thiểu, giữ nguyên chính sách tránh `1.7.2` và không nhận dòng `2`; liệt kê lại ứng viên và giải thích vì sao cần kiểm thử lower bound.

<details>
<summary>Đáp án gợi ý Bài 1</summary>

- Trước thay đổi, `1.4` và `1.9.1` hợp lệ. `1.3.9` thấp hơn ngưỡng, `1.7.2` bị loại riêng, `2.0` không nhỏ hơn `2`.
- Requirement mới là `sample-lib>=1.6,<2,!=1.7.2`. Trong tập phiên bản đã cho chỉ còn `1.9.1`; không tự thêm một phiên bản `1.6` chưa có trong kho giả định.
- Lower bound `1.6` diễn tả yêu cầu API, còn kiểm thử với bản thấp nhất được hỗ trợ kiểm chứng lời hứa đó. Nếu kho thử nghiệm có `1.6`, cần dùng nó cho ca lower-bound; chỉ chạy `1.9.1` không chứng minh mã chạy được ở ngưỡng tối thiểu.

</details>

### Bài 2. Lập bảng marker và extras qua các môi trường

**Đầu vào:** cấu hình dưới đây là một mảnh metadata, không phải dự án dùng để cài. Chỉ xét requirement trực tiếp, không xét gói bắc cầu:

```toml
[project]
dependencies = [
  "tomli>=2,<3; python_version < '3.11'",
  "sample-bridge>=1,<2; (sys_platform == 'linux' or sys_platform == 'darwin') and python_version >= '3.11'",
]

[project.optional-dependencies]
terminal = [
  "colorama>=0.4.6,<1; sys_platform == 'win32'",
]
```

Xét bốn môi trường: (a) Python 3.10 Linux, không extra; (b) Python 3.11 Linux, chọn `terminal`; (c) Python 3.10 Windows, chọn `terminal`; (d) Python 3.11 macOS, không extra. Các giá trị `sys_platform` lần lượt là `linux`, `linux`, `win32`, `darwin`.

**Đầu ra cần nộp:** bảng bốn hàng, ba cột requirement có/không áp dụng cho `tomli`, `sample-bridge`, `colorama`; giải thích tại sao chọn `terminal` không làm `colorama` được yêu cầu ở mọi hệ điều hành. Viết thêm quy tắc import TOML tương ứng hai nhánh Python để tránh lỗi khi marker bỏ `tomli`.

<details>
<summary>Đáp án gợi ý Bài 2</summary>

| Môi trường | `tomli` | `sample-bridge` | `colorama` |
|---|---|---|---|
| (a) 3.10 Linux, không extra | Có | Không | Không |
| (b) 3.11 Linux, `terminal` | Không | Có | Không |
| (c) 3.10 Windows, `terminal` | Có | Không | Có |
| (d) 3.11 macOS, không extra | Không | Có | Không |

`sample-bridge` cần đồng thời đúng nhóm nền tảng và ngưỡng Python, nên chỉ có ở (b), (d). Với `colorama`, việc chọn extra mới đưa requirement tùy chọn ra xét; marker `win32` vẫn phải đúng. Do đó (b) không yêu cầu `colorama` dù đã chọn `terminal`. “Không” không cấm một package khác yêu cầu nó.

Quy tắc import là: Python từ 3.11 dùng `import tomllib`; Python 3.10 dùng `import tomli as tomllib`. Nếu luôn import `tomli`, (b) và (d) có thể lỗi dù metadata hoàn toàn đúng, vì mã không theo điều kiện cài.

</details>

### Bài 3. Chẩn đoán giao rỗng và chọn hướng sửa

**Đầu vào:** ứng dụng cần `sample-core>=2.2,<3` và `sample-adapter==1.0`. Adapter `1.0` yêu cầu `sample-core>=2,<2.4`. Tệp constraints lại đặt `sample-core>=2.4`. Kho giả định có các bản final của core `2.2`, `2.3`, `2.4`, `2.5`. Adapter `2.0` cũng có sẵn và công bố yêu cầu `sample-core>=2.2,<3`, nhưng ứng dụng chưa kiểm thử với adapter mới. Constraint hiện tại là chính sách nội bộ có thể xem xét lại, không phải ngưỡng vá bảo mật bắt buộc.

**Đầu ra cần nộp:** viết phép giao trước và sau khi áp dụng constraint, kết luận có thể cài hay không; nêu hai hướng sửa có điều kiện chấp nhận, các ứng viên của từng hướng và việc kiểm chứng cần làm. Giải thích kết quả nếu một môi trường sạch chỉ nhận constraint core nhưng không có requirement nào yêu cầu core.

<details>
<summary>Đáp án gợi ý Bài 3</summary>

- Không có constraint, giao là `>=2.2,<2.4`, nhận `2.2`, `2.3`. Thêm `>=2.4` làm giao rỗng, nên resolver phải từ chối; constraint không có quyền ghi đè upper bound của adapter.
- **Hướng A:** giữ adapter `1.0`, xét lại constraint thành `sample-core>=2.2` nếu lý do của chính sách cho phép. Khi đó vẫn nhận `2.2`, `2.3`. Nhóm cần ghi lại lý do nới chính sách và kiểm thử tổ hợp được chọn, gồm bản thấp nhất hỗ trợ. Nếu constraint là yêu cầu bảo mật bắt buộc thì không được chọn hướng này chỉ để cài thành công.
- **Hướng B:** cập nhật requirement adapter thành `sample-adapter==2.0`, giữ constraint `sample-core>=2.4`. Giao mới là `>=2.4,<3`, nhận `2.4`, `2.5`. Đây chỉ là tập ứng viên: phải chạy kiểm thử tích hợp với API adapter mới và cập nhật kết quả khóa trước phát hành, không suy ra tương thích hành vi chỉ từ metadata.
- Chỉ có constraint core mà không có requirement đòi core thì constraint không tự kéo core vào môi trường sạch. Nó giới hạn một nhu cầu có sẵn, không tạo ra nhu cầu đó.

</details>

### Bài 4. Thiết kế metadata cho CLI và các tính năng tùy chọn

**Đầu vào:**

Một ứng dụng CLI có API tùy chọn đang hỗ trợ Python 3.10 và 3.11. Nhóm xác nhận các dữ kiện học tập sau:

- Mã trực tiếp dùng `sample-client`; API cần thiết có từ `2.4.1` và nhóm chỉ chấp nhận các bản final trong dòng `2.4.x`.
- Ứng dụng đọc TOML: cần `tomli` trên Python 3.10, dùng `tomllib` trên Python 3.11.
- `colorama` chỉ cần cho tính năng terminal trên Windows. Nhóm muốn nó thuộc extra `terminal`, không bắt buộc ở phần lõi.
- API web thuộc extra `web`, cần `sample-web>=1.3,<2`.
- Các tên `sample-client`, `sample-web` chỉ là tên giả định để luyện cú pháp, không phải hướng dẫn cài gói có thật.

**Đầu ra cần nộp:**

1. Viết phần `[project]` và `[project.optional-dependencies]` phù hợp. Đối với `sample-client`, thể hiện khoảng tương thích; chính sách chỉ dùng final sẽ được kiểm soát khi chọn và khóa bản phát hành, không tự coi specifier là một cờ toàn cục loại mọi pre-release.
2. Cho biết `~=2.4` có đáp ứng ý muốn chỉ nhận dòng `2.4.x` không.
3. Xác định các dependency trực tiếp được yêu cầu khi cài trên Python 3.10 Linux với extra `web`, và trên Python 3.11 Windows với cả `web` và `terminal`.
4. Giải thích tại sao constraint `sample-client<2.4.1` làm cấu hình mâu thuẫn.

<details>
<summary>Đáp án gợi ý Bài 4</summary>

```toml
[project]
name = "dependency-marker-exercise"
version = "0.1.0"
requires-python = ">=3.10"
dependencies = [
  "sample-client~=2.4.1",
  "tomli>=2,<3; python_version < '3.11'",
]

[project.optional-dependencies]
terminal = [
  "colorama>=0.4.6,<1; sys_platform == 'win32'",
]
web = [
  "sample-web>=1.3,<2",
]
```

- `~=2.4.1` tương đương `>=2.4.1,==2.4.*`; `~=2.4` rộng hơn và có thể nhận các bản `2.5`, `2.6` cùng dòng major `2`.
- Python 3.10 Linux với `web` yêu cầu trực tiếp `sample-client`, `tomli` và `sample-web`. Không chọn `terminal`, và hệ điều hành cũng không phải Windows.
- Python 3.11 Windows với cả hai extras yêu cầu trực tiếp `sample-client`, `sample-web` và `colorama`; không yêu cầu `tomli` theo marker của ứng dụng.
- Điều kiện `>=2.4.1` và constraint `<2.4.1` không có phiên bản chung. Constraints không ghi đè metadata nên resolver phải báo không tìm được tổ hợp phù hợp.
- Cấu hình `>=3.10` không chặn các minor tương lai. Phạm vi đã kiểm thử của bài vẫn chỉ là 3.10 và 3.11; mở rộng phạm vi triển khai cần kiểm thử và lựa chọn phiên bản phù hợp, không chỉ giữ nguyên dòng metadata.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không thể luôn lấy tên sau `import` để ghi vào `dependencies`? Khi mã trực tiếp dùng một thư viện đang được kéo vào qua gói khác, ai phải khai báo nhu cầu đó?
2. `requires-python` khác gì một marker `python_version` trên dependency? Có cơ chế nào trong hai cơ chế này tự cài hoặc nâng trình thông dịch Python không?
3. Chọn extra `web` có loại các dependency nền tảng hay bảo đảm không có package ngoài extra được cài không? Vì sao?
4. Pin chính xác tất cả dependency trực tiếp có đủ để tái lập toàn bộ môi trường không? Còn những yếu tố nào cần kiểm soát?
5. Khi xét một bản `2.0rc1`, vì sao phải phân biệt việc thỏa specifier với chính sách chọn pre-release của công cụ? Có nên bật pre-release cho toàn bộ production chỉ để hết lỗi resolver không?
6. `pip check` thành công chứng minh điều gì và không chứng minh điều gì về ứng dụng đã phát hành trên nhiều nền tảng?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Tên module import và tên distribution không bắt buộc trùng nhau, ví dụ `yaml` đến từ `PyYAML`. Ứng dụng phải khai báo trực tiếp distribution mà nó dùng API, dù hiện tại một gói trung gian cũng yêu cầu nó; nếu không, thay đổi gói trung gian có thể làm mất thư viện.
2. `requires-python` ràng buộc phiên bản Python cho cả dự án; marker chỉ quyết định áp dụng một requirement trong môi trường đang xét. Cả hai không cài Python. Dùng marker thay giới hạn dự án có thể khiến ứng dụng được cài trên Python không hỗ trợ với các dependency bị bỏ qua.
3. Không. Extra cộng thêm requirement vào tập nền tảng, không gỡ requirement đã có. Các dependency bắc cầu hoặc thành phần khác cũng có thể yêu cầu package ngoài nhóm đang nhìn, nên tên extra không phải danh sách độc quyền của toàn môi trường.
4. Không. Phụ thuộc bắc cầu vẫn có thể được giải quyết sang bản khác; cùng một phiên bản còn có các artifact và nền tảng khác nhau. Cần workflow khóa phù hợp phạm vi Python/nền tảng, kiểm soát nguồn và tính toàn vẹn artifact, cài sạch và kiểm thử tổ hợp thực tế.
5. Một phiên bản có thể thỏa phép so sánh nhưng chưa được công cụ đưa vào tập ứng viên mặc định vì là pre-release. Phải xem cả requirement và chính sách của lần giải quyết. Không bật rộng để che xung đột: cần chẩn đoán nguyên nhân; nếu chủ đích thử bản ứng viên, giới hạn trong môi trường kiểm thử và kiểm chứng rõ phiên bản đó.
6. Nó kiểm tra các requirement dependency của package đã cài có được thỏa mãn trong môi trường hiện tại. Nó không chạy luồng nghiệp vụ, kiểm tra an toàn hay mô phỏng hệ điều hành/Python khác. Vì vậy vẫn cần smoke test CLI/API, ca cấu hình sai và ma trận kiểm thử đúng các môi trường cam kết hỗ trợ.

</details>

## Checklist trước khi xuất bản

- [ ] Đối chiếu các import bên ngoài với tên distribution; mỗi API được mã dùng trực tiếp có requirement trực tiếp tương ứng, không dựa vào gói bắc cầu tình cờ.
- [ ] Phân loại runtime, build và phát triển đúng nơi; wheel cài sạch không cần công cụ phát triển chỉ để khởi động ứng dụng.
- [ ] Ghi `requires-python` phù hợp phạm vi hỗ trợ và có danh sách minor Python đã kiểm thử, không coi một lower bound là bằng chứng hỗ trợ mọi Python tương lai.
- [ ] Đối chiếu lower bound với API tối thiểu thực dùng; có ca kiểm thử bản thấp nhất và lý do cho upper bound hoặc bản bị loại.
- [ ] Kiểm tra cú pháp requirement chuẩn, ý nghĩa `~=` và phép giao với constraints; không có cặp ràng buộc giao rỗng chưa giải thích.
- [ ] Lập bảng marker cho Python, hệ điều hành và extras được hỗ trợ; dùng đúng `python_version`, `python_full_version`, `sys_platform` và giá trị tương ứng.
- [ ] Đồng bộ marker `tomli` với nhánh import `tomllib`/`tomli`; chạy đường đọc cấu hình trên cả Python 3.10 và 3.11 trong phạm vi ví dụ.
- [ ] Kiểm tra CLI chạy khi không chọn `web`, API chạy khi chọn `web`; module lõi không import framework tùy chọn vô điều kiện.
- [ ] Cài từ artifact trong môi trường sạch, chạy `python -m pip check` và kiểm tra khả năng nhận wheel hoặc build trên từng nền tảng cam kết.
- [ ] Đối chiếu JSON CLI, mã thoát và HTTP status của case study; thử tệp thiếu, TOML sai, `order_id = 0` và `order_id = true` để xác nhận nhánh lỗi.
- [ ] Rà thay đổi kết quả khóa, kể cả dependency bắc cầu, phạm vi đa nền tảng, nguồn tải và hash theo công cụ; không coi pin một gói là khóa toàn đồ thị.
- [ ] Loại token, mật khẩu và URL chứa bí mật khỏi khai báo; mỗi giới hạn tạm thời có lý do, người chịu trách nhiệm và điều kiện xem xét gỡ bỏ.

## Kết luận

Một khai báo phụ thuộc tốt không chỉ đủ để `pip install` thành công một lần. Nó phải phản ánh API thực sự được mã sử dụng, các phiên bản được chấp nhận và các môi trường cần áp dụng.

Hãy nhớ ba ranh giới: **specifier giới hạn phiên bản**, **marker chọn theo môi trường**, **extra bổ sung theo tính năng**. Sau đó dùng một quy trình khóa, cài sạch và kiểm thử để biến hợp đồng khai báo thành một ứng dụng CLI, dịch vụ web hoặc tác vụ nền có thể phát hành đáng tin cậy.

## Tài liệu tham khảo

1. [PyPA — Dependency specifiers](https://packaging.python.org/en/latest/specifications/dependency-specifiers/): Tra cứu ngữ pháp requirement, extras, environment marker, tên biến và ý nghĩa các phép kết hợp điều kiện.
2. [PyPA — Version specifiers](https://packaging.python.org/en/latest/specifications/version-specifiers/): Tra cứu cách so sánh phiên bản, compatible release `~=`, wildcard, pre-release, post-release và local version.
3. [PyPA — pyproject.toml specification](https://packaging.python.org/en/latest/specifications/pyproject-toml/): Đối chiếu các trường `requires-python`, `dependencies`, `optional-dependencies` và sự tách biệt với `[build-system]`.
4. [pip — Requirements File Format](https://pip.pypa.io/en/stable/reference/requirements-file-format/): Tra cứu các dạng dòng và tùy chọn pip trong requirements, tránh đưa chỉ dẫn cài đặt vào metadata dự án.
5. [pip — Constraints Files](https://pip.pypa.io/en/stable/user_guide/#constraints-files): Tra cứu vai trò giới hạn phiên bản của constraints và lý do constraint không tự yêu cầu cài package.
