# Kiểm kê phiên bản Python, framework, phụ thuộc và luồng nghiệp vụ cần giữ nguyên trong dự án hiện có

> **Trọng tâm bài học:** Lập đường cơ sở tĩnh nối phiên bản Python, framework và phụ thuộc với những hợp đồng nghiệp vụ phải giữ nguyên. **Nguyên tắc cốt lõi:** Mọi nhận định cần gắn đúng nguồn và phạm vi; không biến khai báo cấu hình thành bằng chứng triển khai, không sửa hệ thống khi đang kiểm kê.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt phiên bản được khai báo, phiên bản được chọn trong hồ sơ phụ thuộc và phiên bản đã được ghi nhận ở một môi trường cụ thể.
- Lập ma trận Python, framework, máy chủ ứng dụng và phụ thuộc cho từng loại tiến trình.
- Tách phụ thuộc chạy ứng dụng, xây dựng gói, phát triển và tính năng tùy chọn.
- Mô tả một luồng nghiệp vụ bằng đầu vào, điều kiện, đầu ra, thay đổi dữ liệu và tác dụng phụ.
- Ghi rõ điều phải giữ nguyên, điều được phép thay đổi và điều cần chủ nghiệp vụ xác nhận.

Hiện đại hóa một ứng dụng Python bắt đầu bằng việc mô tả đúng hiện trạng. Nếu chưa biết ứng dụng được đóng gói bằng gì, những tiến trình nào sử dụng nó và người dùng đang phụ thuộc vào hành vi nào, việc chọn phiên bản mới sẽ dựa trên giả định. Một thay đổi nhỏ trong cách phân trang, làm tròn hoặc ghi nhận tác vụ nền cũng có thể làm hỏng quy trình kinh doanh dù ứng dụng vẫn khởi động được.

Bài này hướng dẫn lập **đường cơ sở hiện trạng** cho một ứng dụng giả lập thuộc quyền sở hữu của nhóm phát triển. Đường cơ sở gồm kiểm kê kỹ thuật, bản đồ luồng nghiệp vụ, hợp đồng hành vi cần bảo toàn và danh sách điều chưa biết. Nó phục vụ các bước hiện đại hóa sau này của ứng dụng dòng lệnh, dịch vụ web, cơ sở dữ liệu, API và tác vụ nền; chưa phải kế hoạch nâng cấp hay bằng chứng ứng dụng đã tương thích.

## 1. Bối cảnh và giới hạn của cuộc kiểm kê

**Phạm vi thực hành chỉ là đọc các trích đoạn tĩnh và ghi hồ sơ trên giấy hoặc trong tài liệu.** Không quét hệ thống đang hoạt động, không tìm hay tái hiện lỗ hổng, không nhập thông tin đăng nhập, không đọc dữ liệu khách hàng thật, không truy cập dịch vụ. Không chạy ứng dụng, nhập module để dò phiên bản, thực thi `setup.py`, chạy kiểm thử, xây dựng gói, cài phụ thuộc, nâng cấp hay thay đổi cơ sở dữ liệu. Các tên gói và số phiên bản cũ trong ví dụ chỉ là dữ kiện lịch sử giả lập, không phải khuyến nghị triển khai.

### 1.1. Đơn vị kiểm kê là một bản phát hành có ranh giới

Trước khi liệt kê gói, xác định:

| Thuộc tính | Cần ghi gì? | Vì sao quan trọng? |
|---|---|---|
| Ứng dụng | Tên, mục đích, nhóm chịu trách nhiệm | Không trộn hai dịch vụ thành một hồ sơ |
| Mốc mã nguồn | Mã bản phát hành hoặc định danh bản chụp đã được cung cấp | Không ghép phụ thuộc của bản cũ với mã nguồn bản mới |
| Phạm vi tiến trình | Web, CLI, worker, lịch định kỳ | Mỗi tiến trình có thể dùng môi trường khác nhau |
| Phạm vi môi trường | Phát triển, CI, hồ sơ triển khai web, hồ sơ worker | Cấu hình CI không đại diện cho nơi triển khai |
| Nguồn bằng chứng | Tên tài liệu, vị trí trích đoạn, mốc của hồ sơ | Người sau có thể đối chiếu kết luận |
| Giới hạn | Những hồ sơ không được cung cấp | Tránh biến điều chưa biết thành kết luận |

Nếu một thư viện dùng chung được phát hành riêng, ghi nó như một thành phần có ranh giới riêng và liên kết đến các tiến trình sử dụng. Không coi mọi thư mục Python trong kho là cùng một ứng dụng.

## 2. Phân biệt bằng chứng với suy luận

Một dòng `Django>=4.2,<5` và một dòng `Django==4.2.11` trả lời những câu hỏi khác nhau. Cả hai đều chưa tự chứng minh tiến trình web hiện đang dùng Django 4.2.11.

### 2.1. Bốn lớp thông tin

| Lớp | Ví dụ nguồn tĩnh | Cho phép kết luận | Chưa cho phép kết luận |
|---|---|---|---|
| Khai báo | `pyproject.toml`, `setup.cfg`, cấu hình môi trường | Dự án nêu yêu cầu hoặc ý định gì | Các gói thực sự đã được cài |
| Chọn phụ thuộc | Lockfile hoặc báo cáo giải phụ thuộc đã lưu | Bộ phiên bản được chọn trong phạm vi được mô tả | Bộ đó đã được triển khai thành công |
| Ghi nhận môi trường | Bản kê gói đã lưu, có môi trường và thời điểm | Hồ sơ ghi nhận gì tại thời điểm ấy | Hồ sơ vẫn đúng với tiến trình hiện tại |
| Gắn với phát hành | Hồ sơ artifact và triển khai đã được cung cấp | Liên hệ giữa bản phát hành, artifact và môi trường | Hành vi nghiệp vụ hiện tại chắc chắn đúng |

Khi không có hồ sơ ở một lớp, ghi **chưa có bằng chứng**, không tự bổ sung bằng một thao tác truy cập hệ thống. Trong phạm vi bài này chỉ dùng tài liệu được cung cấp.

Tài liệu pip xác định `pip freeze` là bản liệt kê gói đã cài theo định dạng requirements, không phải kết quả giải phụ thuộc hay công cụ tạo lockfile. Vì vậy, một bản xuất đã lưu có thể là bằng chứng về một môi trường tại một mốc, nhưng không được đổi nhãn thành lockfile chỉ vì chứa các dòng `==`. Bài học không yêu cầu chạy lệnh này. [Nguồn: pip freeze](https://pip.pypa.io/en/stable/cli/pip_freeze/).

### 2.2. Ghi trạng thái theo từng nhận định

Có thể dùng bốn nhãn:

- **Có bằng chứng tĩnh:** trích đoạn nói rõ giá trị và xác định được nguồn.
- **Suy luận:** kết luận hợp lý từ nguồn nhưng chưa được nguồn trực tiếp xác nhận.
- **Mâu thuẫn:** hai nguồn cùng ranh giới đưa ra thông tin không khớp.
- **Chưa biết:** chưa có nguồn phù hợp hoặc nguồn không đủ chi tiết.

Ví dụ, “Dockerfile web khai báo image Python 3.10.13” có bằng chứng tĩnh. “Web đang chạy Python 3.10.13” là nhận định chưa được xác nhận nếu chưa có hồ sơ triển khai tương ứng. Một Dockerfile cũ nằm trong kho thậm chí có thể không được dùng để tạo artifact của bản phát hành đang xem xét.

Mỗi dòng quan trọng nên có dạng:

```text
Mã nhận định: RT-WEB-01
Đối tượng: tiến trình web của bản chụp SD-1.6-A
Giá trị: Python 3.10.13 được khai báo trong Dockerfile.web
Nguồn: trích đoạn Dockerfile.web của SD-1.6-A
Trạng thái: có bằng chứng tĩnh về cấu hình
Giới hạn: chưa có hồ sơ artifact hay triển khai để xác nhận môi trường thực tế
Người đối chiếu tiếp: chủ sở hữu phát hành
```

Không dùng một nhãn “đã xác minh” chung cho toàn bộ hồ sơ nếu mới chỉ đọc được các cấu hình.

## 3. Kiểm kê Python theo từng môi trường và tiến trình

### 3.1. Những nguồn thường gặp

Các nguồn dưới đây là danh mục định hướng khi làm việc với hồ sơ được phép đọc, không phải yêu cầu mở tất cả file của một hệ thống thật.

| Nguồn | Thông tin hữu ích | Giới hạn khi diễn giải |
|---|---|---|
| `requires-python` trong metadata | Khoảng phiên bản Python được yêu cầu | Không chọn một trình thông dịch cụ thể |
| `.python-version` | Phiên bản được cấu hình cho công cụ quản lý môi trường của dự án | Không bảo đảm mọi máy hay tiến trình đều dùng cấu hình này |
| Cấu hình CI | Những nhánh Python được khai báo trong ma trận | Không chứng minh các lượt chạy đã hoàn tất hoặc thành công |
| Dockerfile, bản mô tả triển khai | Image nền dự kiến, loại tiến trình | Không chứng minh image đó đã được phát hành |
| Metadata gói hoặc bản kê môi trường đã lưu | Yêu cầu của gói, phiên bản ghi nhận | Phải gắn với đúng artifact và môi trường |
| Cấu hình công cụ kiểm tra mã | Phiên bản đích mà công cụ phân tích hướng đến | Không phải phiên bản runtime |
| Tài liệu vận hành đã duyệt | Các môi trường mà nhóm cho là đang dùng | Có thể lỗi thời so với cấu hình phát hành |

`requires-python` biểu diễn yêu cầu phiên bản Python của dự án; `dependencies` và `optional-dependencies` có vai trò khai báo phụ thuộc trong metadata. `[build-system]` mô tả yêu cầu phục vụ quá trình build, không nên nhập chung vào danh sách phụ thuộc chạy ứng dụng. [Nguồn: đặc tả pyproject.toml](https://packaging.python.org/en/latest/specifications/pyproject-toml/).

Classifiers chỉ mô tả và giúp tra cứu dự án; chúng không thay thế `requires-python` để giới hạn phiên bản Python khi cài đặt. Một classifier nhắc tới Python 3.11 không đủ làm bằng chứng ứng dụng đã hoạt động đúng với 3.11. [Nguồn: hướng dẫn viết pyproject.toml](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/).

### 3.2. Không chỉ ghi major.minor

Trong hồ sơ đầy đủ, dành chỗ cho:

- Implementation, chẳng hạn CPython hoặc PyPy, nếu bằng chứng có ghi.
- Phiên bản major, minor và patch; không tự suy patch từ giá trị `3.10`.
- Hệ điều hành, kiến trúc CPU và nền tảng image nếu có trong hồ sơ.
- Loại tiến trình và phạm vi môi trường.
- Định danh artifact hoặc image digest nếu đã được cung cấp; không tự đi tìm trên registry.
- Yêu cầu thư viện native hoặc thư viện hệ thống được ghi trong hồ sơ build.

Một tag image không thay thế định danh artifact bất biến. Nếu chỉ có tag, giữ nguyên tag và ghi thiếu digest hoặc liên kết artifact. Tương tự, cùng Python major.minor nhưng khác nền tảng có thể cần bộ gói nhị phân khác nhau; chưa có metadata tương ứng thì chưa kết luận khả năng tái lập.

### 3.3. Ba câu hỏi phải tách riêng

1. **Cấu hình có cho phép không?** Ví dụ, 3.11 nằm trong khoảng `>=3.9,<3.12`.
2. **Nhà duy trì có công bố hỗ trợ tổ hợp đó không?** Đối chiếu tài liệu đúng nhánh framework, đúng điều kiện patch nếu có.
3. **Ứng dụng này có giữ đúng hành vi trên tổ hợp đó không?** Đây là câu hỏi cần bằng chứng riêng ở giai đoạn sau, không được trả lời bằng metadata.

Ví dụ lịch sử: tài liệu Django 4.2 ghi Python 3.12 được bổ sung từ Django 4.2.8. Vì vậy, chỉ ghi “Django 4.2” sẽ làm mất một điều kiện patch quan trọng. Không suy ra rằng mọi bản 4.2 đều có cùng phạm vi hỗ trợ Python. [Nguồn: FAQ cài đặt Django 4.2](https://docs.djangoproject.com/en/4.2/faq/install/).

Trạng thái vòng đời còn là một trục khác với tương thích. Hồ sơ nên có đường dẫn và mốc đối chiếu chính sách hỗ trợ, thay vì ghi cố định “phiên bản mới nhất”. Có thể dùng [bảng trạng thái phiên bản của Python](https://devguide.python.org/versions/) làm nguồn chính thức cho phần vòng đời Python. Bài này không lựa chọn phiên bản đích.

## 4. Kiểm kê framework, máy chủ và điểm vào ứng dụng

Một ứng dụng có thể có một framework web nhưng nhiều cách khởi chạy. Kiểm kê framework mà bỏ qua máy chủ WSGI/ASGI hoặc worker sẽ tạo ra đường cơ sở thiếu thành phần.

### 4.1. Phân loại vai trò

| Nhóm | Điều cần ghi | Liên hệ cần giữ |
|---|---|---|
| Framework web | Tên distribution, khoảng yêu cầu, phiên bản trong hồ sơ | Routes, middleware, xác thực, serialization |
| Máy chủ ứng dụng | Tên, phiên bản được khai báo, giao diện, điểm vào | Web framework và cấu hình triển khai |
| CLI | Entry point, nhóm lệnh, đối tượng sử dụng | Tham số, mã thoát, stdout, stderr |
| Worker | Điểm vào, loại công việc, quy tắc nhận lại công việc | Trạng thái dữ liệu, tác dụng phụ |
| Bộ lập lịch | Tên lịch, múi giờ, đầu việc được gọi | Mốc chốt ngày, phạm vi thời gian |
| Tích hợp cơ sở dữ liệu | ORM hoặc driver, backend được nêu trong hồ sơ | Transaction, kiểu dữ liệu, migrations đã ghi nhận |
| API hoặc dịch vụ ngoài | Vai trò hợp đồng, adapter, phiên bản giao thức nếu có | Timeout, lỗi, trạng thái chờ theo tài liệu |

Chỉ ghi tên vai trò như “cổng thông báo giả lập”, không chép endpoint nội bộ, token, DSN hay nội dung dữ liệu thật. Mục tiêu là hiểu ranh giới phụ thuộc, không thu thập quyền truy cập.

Django có hai giao diện triển khai WSGI và ASGI. Đây là lý do phải ghi giao diện triển khai tách khỏi tên framework. Sự có mặt của cả `wsgi.py` lẫn `asgi.py` trong một bản chụp không cho biết tệp nào đang được cấu hình sử dụng. [Nguồn: triển khai Django 4.2](https://docs.djangoproject.com/en/4.2/howto/deployment/).

### 4.2. Đọc mã nguồn như văn bản, không khởi tạo ứng dụng

Khi có các trích đoạn mã đã được cung cấp, tìm quan hệ ở mức tĩnh:

```text
điểm vào web → định tuyến → xử lý yêu cầu → dịch vụ nghiệp vụ
điểm vào CLI → đọc tham số → dịch vụ nghiệp vụ
lịch định kỳ → đầu việc worker → dịch vụ nghiệp vụ
                                  ↓
                       adapter dữ liệu / thông báo
```

Ghi quan hệ nhìn thấy trong nguồn và đánh dấu chỗ chọn động qua cấu hình hoặc plugin. Không khẳng định đây là call graph đầy đủ. Một tên hàm, import hoặc đường dẫn có thể nằm trong nhánh không còn dùng; không thấy import cũng không chứng minh một phụ thuộc đã thừa. Không import dự án để “xem thử”, vì mã khởi tạo có thể tạo kết nối hoặc phát sinh tác dụng phụ.

## 5. Kiểm kê phụ thuộc mà không làm phẳng mọi thông tin

### 5.1. Phân loại theo hai chiều

Một gói cần được mô tả đồng thời theo **quan hệ phụ thuộc** và **mục đích sử dụng**:

- Trực tiếp: ứng dụng khai báo hoặc sử dụng trực tiếp theo nguồn đã có.
- Bắc cầu: được đưa vào qua một phụ thuộc khác, khi hồ sơ quan hệ đã xác nhận điều đó.
- Runtime: phục vụ hoạt động của web, CLI, worker hoặc tác vụ lịch.
- Build: phục vụ tạo gói hay artifact.
- Phát triển: phục vụ định dạng, kiểm tra mã, viết hoặc chạy kiểm thử ở giai đoạn khác.
- Tùy chọn: chỉ cần cho một tính năng hoặc cấu hình được lựa chọn.

Đây không phải các nhóm loại trừ nhau. Một driver cơ sở dữ liệu có thể vừa là phụ thuộc trực tiếp, vừa là runtime và nằm trong một extra tùy chọn. Một gói có thể vừa là phụ thuộc trực tiếp của ứng dụng, vừa được gói khác yêu cầu. Nếu chưa có hồ sơ quan hệ, ghi “chưa xác định trực tiếp/bắc cầu”, không đoán từ tên.

Tên distribution dùng trong metadata không nhất thiết giống tên import trong mã Python. Bởi vậy, danh sách import chỉ là một nguồn đối chiếu, không phải danh mục cài đặt hoàn chỉnh. [Nguồn: distribution package và import package](https://packaging.python.org/en/latest/discussions/distribution-package-vs-import-package/).

### 5.2. Giữ nguyên điều kiện, extra và nguồn

Ví dụ tĩnh:

```text
tomli>=2; python_version < "3.11"
```

Dòng này có điều kiện theo phiên bản Python; không nên rút gọn hồ sơ thành “mọi môi trường đều cần tomli”. Tương tự, extra mở rộng phụ thuộc cho một tính năng được chọn, không có nghĩa mọi môi trường đều chọn tính năng đó. Khi kiểm kê, giữ cả biểu thức marker, tên extra và môi trường đang được mô tả. [Nguồn: đặc tả dependency specifiers](https://packaging.python.org/en/latest/specifications/dependency-specifiers/).

Một tệp requirements cũng có thể tham chiếu tệp khác hoặc tệp constraints. Không được coi đoạn trích là danh sách đầy đủ nếu chưa có các phần được tham chiếu trong bộ hồ sơ. [Nguồn: định dạng requirements của pip](https://pip.pypa.io/en/stable/reference/requirements-file-format/).

Constraints giới hạn phiên bản được chọn; riêng việc một tên gói xuất hiện trong constraints không yêu cầu cài gói đó. Ghi rõ vai trò của tệp để tránh đếm nó như một nguồn phụ thuộc trực tiếp độc lập. [Nguồn: constraints files của pip](https://pip.pypa.io/en/stable/user_guide/#constraints-files).

### 5.3. Mẫu sổ phụ thuộc

| Trường | Nội dung cần có |
|---|---|
| Tên và vai trò | Distribution và chức năng đối với ứng dụng |
| Quan hệ | Trực tiếp, bắc cầu có đường dẫn quan hệ, hoặc chưa rõ |
| Nhóm | Runtime, build, phát triển; extra hoặc tính năng liên quan |
| Yêu cầu | Nguyên văn khoảng phiên bản và marker |
| Phiên bản trong hồ sơ | Giá trị đã pin hoặc được lock; nêu loại nguồn |
| Phạm vi | Tiến trình, môi trường, nền tảng, bản chụp |
| Nguồn | Tệp, mục, định danh hồ sơ |
| Điểm cần đối chiếu | Xung đột, thiếu liên kết artifact, thiếu chủ sở hữu |

Với nguồn VCS, đường dẫn cục bộ hoặc kho gói nội bộ, chỉ ghi loại nguồn và định danh đã làm sạch được phép sử dụng. Không mở liên kết để tải thêm; không đưa thông tin đăng nhập hay đường dẫn nhạy cảm vào hồ sơ học tập. Với thư viện native, thêm “cần đối chiếu nền tảng/ABI” nếu hồ sơ chưa đủ, thay vì khẳng định chỉ cần cùng số phiên bản là tái lập được môi trường.

## 6. Tình huống xuyên suốt: ứng dụng giả lập Sổ Đơn

Nhóm sở hữu ứng dụng **Sổ Đơn**, bản chụp **SD-1.6-A**, dùng để ghi nhận đơn hàng giả lập. Ứng dụng có web, CLI xuất báo cáo và worker tổng hợp. Toàn bộ dữ kiện dưới đây là dữ liệu học tập được dựng sẵn; không tồn tại một hệ thống cần truy cập.

### 6.1. Bộ trích đoạn đầu vào

Trích `pyproject.toml`:

```toml
[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[project]
name = "so-don"
version = "1.6.0"
requires-python = ">=3.9,<3.12"
dependencies = [
  "Django>=4.2,<5",
  "click>=8.1,<9",
]

[project.optional-dependencies]
postgres = ["psycopg2-binary>=2.9,<3"]

[project.scripts]
so-don = "so_don.cli:main"
```

Trích `.python-version`:

```text
3.10.13
```

Trích các cấu hình môi trường được cung cấp:

```text
Dockerfile.web:    image nền khai báo python:3.10.13-slim
Dockerfile.worker: image nền khai báo python:3.9.18-slim
CI:               ma trận Python khai báo ["3.10", "3.11"]
```

Trích `requirements-prod.txt`:

```text
Django==4.2.11
click==8.1.7
psycopg2-binary==2.9.9
gunicorn==21.2.0
```

Đây chỉ là **trích đoạn**, không phải toàn bộ bộ phụ thuộc; không có lockfile hoặc báo cáo quan hệ phụ thuộc trong bộ đề. Không coi nó là đầy đủ hay đã được giải thành công.

Trích bản mô tả tiến trình của SD-1.6-A:

```text
WEB-01: giao diện WSGI, điểm vào config.wsgi:application;
        mô tả sử dụng Gunicorn và backend PostgreSQL.
CLI-01: điểm vào so_don.cli:main; chức năng xuất CSV báo cáo ngày.
JOB-01: worker tổng hợp ngày; thư viện điều phối chưa được nêu.
Không có hồ sơ artifact, bản kê gói đã cài hay xác nhận triển khai.
```

Các số phiên bản này được cố ý giữ như một ví dụ cũ. Không dùng chúng để tạo môi trường mới hoặc triển khai. Việc xác định bản đích và xử lý vòng đời hỗ trợ thuộc quyết định sau cuộc kiểm kê.

### 6.2. Ma trận hiện trạng suy ra được

| Đối tượng | Bằng chứng | Ghi nhận đúng | Còn thiếu |
|---|---|---|---|
| Metadata dự án | `requires-python` | Khai báo Python `>=3.9,<3.12` | Không chỉ định runtime thực tế |
| Môi trường theo tệp phiên bản | `.python-version` | Cấu hình 3.10.13 | Implementation và việc công cụ có sử dụng tệp không |
| Web | Dockerfile web, mô tả WEB-01 | Image khai báo 3.10.13-slim, WSGI | Digest, liên kết artifact, phiên bản đã cài |
| Worker | Dockerfile worker, JOB-01 | Image khai báo 3.9.18-slim | Thư viện điều phối, hồ sơ phụ thuộc riêng |
| CI | Ma trận được cung cấp | Khai báo nhánh 3.10 và 3.11 | Patch và kết quả các lượt chạy |
| CLI | Entry point và CLI-01 | Có đường vào xuất CSV | Môi trường phát hành CLI |

Web và worker khác phiên bản Python trong cấu hình. Đây là **độ lệch cần ghi nhận**, chưa đủ để kết luận lỗi: hai giá trị đều nằm trong khoảng khai báo của dự án. Tuy nhiên, cũng không thể kết luận các thư viện và quy tắc nghiệp vụ sẽ hoạt động giống nhau trên hai môi trường.

CI không nêu 3.9 trong ma trận đã cho. Kết luận đúng là “chưa có nhánh 3.9 trong trích đoạn CI”, không phải “worker đã thất bại trên 3.9” hay “3.9 chắc chắn không được kiểm tra ở đâu khác”.

### 6.3. Sổ phụ thuộc ban đầu

| Thành phần | Phân loại từ hồ sơ | Khai báo | Giá trị pin trong trích đoạn | Nhận xét |
|---|---|---|---|---|
| Django | Trực tiếp, runtime web | `>=4.2,<5` | 4.2.11 | Pin nằm trong khoảng; chưa biết bản đã cài |
| click | Trực tiếp, runtime CLI | `>=8.1,<9` | 8.1.7 | Chưa biết gói CLI được phát hành ra sao |
| psycopg2-binary | Trực tiếp theo extra, runtime dữ liệu | `>=2.9,<3`, extra `postgres` | 2.9.9 | Mô tả nêu PostgreSQL, nhưng chưa có hồ sơ cho biết cách chọn extra khi tạo artifact |
| gunicorn | Có trong requirements và mô tả web | Không có trong `project.dependencies` | 21.2.0 | Có thể là phụ thuộc triển khai riêng; chưa kết luận khai báo bị thiếu |
| setuptools | Build | `>=68` | Chưa có | Không suy thành phụ thuộc runtime |
| Các gói bắc cầu | Chưa đủ dữ liệu | Chưa có | Chưa có | Không suy danh mục từ bốn dòng trích |

Hai thao tác không được làm ở bước này là thêm Gunicorn vào metadata và sửa worker cho giống web. Chúng thay đổi hệ thống trước khi xác định chủ đích đóng gói. Kết quả cần có là hai câu hỏi có chủ sở hữu: ai chịu trách nhiệm môi trường web, và ai xác nhận mô hình phụ thuộc của worker?

## 7. Kiểm kê luồng nghiệp vụ và hợp đồng cần bảo toàn

Danh sách phiên bản cho biết thành phần kỹ thuật. Nó chưa cho biết **thế nào là giữ nguyên ứng dụng**. Hợp đồng hành vi mô tả điều người dùng hoặc hệ thống phụ thuộc có thể quan sát, kể cả lỗi và tác dụng phụ.

### 7.1. Đọc luồng theo ranh giới nghiệp vụ

Với mỗi luồng, ghi:

1. Tác nhân và mục tiêu: ai làm gì, nhằm kết quả nào?
2. Điểm vào: API, màn hình, CLI, lịch hay công việc nền?
3. Điều kiện đầu: quyền, trạng thái đơn, dữ liệu bắt buộc.
4. Quy tắc biến đổi: kiểm tra, tính toán, làm tròn, chuyển trạng thái.
5. Thay đổi dữ liệu: bản ghi nào được tạo hoặc cập nhật, ranh giới nguyên tử mong muốn.
6. Tác dụng phụ: tạo công việc, tệp xuất, thông báo, dấu vết nghiệp vụ.
7. Kết quả quan sát: mã HTTP, trường JSON, cột CSV, mã thoát CLI.
8. Nhánh bất thường: đầu vào sai, gọi lặp, lỗi phụ thuộc, xử lý dở dang.
9. Chủ hợp đồng và nguồn: yêu cầu đã duyệt, ví dụ giả lập, hoặc nhận định còn cần xác nhận.

Không cần chép toàn bộ mã nguồn. Một bản đồ vài luồng quan trọng có truy xuất đến nguồn hữu ích hơn hàng trăm tên hàm không gắn với mục tiêu kinh doanh.

### 7.2. Dữ kiện nghiệp vụ giả lập của Sổ Đơn

Bộ đề quy định các hợp đồng sau cho SD-1.6-A. Đây là yêu cầu giả lập đã cho, không phải các kết quả được đo từ một hệ thống đang chạy.

| Mã | Luồng | Hợp đồng cần giữ |
|---|---|---|
| BC-01 | Tạo đơn hợp lệ | `POST /orders` với dữ liệu hợp lệ tạo một đơn ở trạng thái `pending`, trả HTTP 201 và các trường `id`, `status`, `total_vnd` |
| BC-02 | Dữ liệu sai | Số lượng phải là số nguyên dương; nếu có dòng không hợp lệ, trả HTTP 400 với mã `INVALID_QUANTITY`, không tạo đơn hoặc dòng hàng |
| BC-03 | Tính tổng | Đơn giá là số nguyên VND; thành tiền dòng bằng đơn giá nhân số lượng; tổng là tổng các dòng, chưa có thuế hoặc giảm giá |
| BC-04 | Gửi lại yêu cầu | Cùng mã yêu cầu và cùng nội dung sau một lần tạo thành công: trả HTTP 200 với cùng `id`, không tạo thêm đơn hoặc đầu việc thông báo |
| BC-05 | Xung đột mã yêu cầu | Cùng mã yêu cầu nhưng nội dung khác: trả HTTP 409 với mã `REQUEST_CONFLICT`, không thay đổi đơn trước |
| BC-06 | Xuất báo cáo | CLI xuất UTF-8 với BOM; thứ tự cột `order_id,total_vnd,status`; sắp tăng theo `order_id`; thành công có mã thoát 0 |
| BC-07 | Chốt ngày | Ngày báo cáo theo `Asia/Ho_Chi_Minh`, khoảng từ đầu ngày bao gồm đến đầu ngày kế tiếp không bao gồm |
| BC-08 | Thông báo nền | Một đầu việc thông báo được ghi cùng giao dịch tạo đơn; lỗi gửi ở worker không đổi đơn sang thất bại; đầu việc còn chờ theo quy tắc xử lý lại |

Các chuỗi và mã trên là một phần của hợp đồng ví dụ. Việc đổi một tên trường cho “đẹp hơn” có thể phá người dùng API hoặc bảng tính nhập CSV. Ngược lại, đổi tên biến cục bộ thường không phải thay đổi hợp đồng nếu kết quả quan sát không đổi.

**Ví dụ tính tay:** một yêu cầu có hai dòng, lần lượt 120.000 VND × 2 và 35.000 VND × 1. Theo BC-03:

```text
Dòng 1: 120.000 × 2 = 240.000 VND
Dòng 2:  35.000 × 1 =  35.000 VND
Tổng:                  275.000 VND
Giá trị total_vnd: 275000
```

Dấu chấm trong phần diễn giải là dấu phân cách hàng nghìn, không phải dấu thập phân. Không suy thêm công thức thuế, phí hay giảm giá. Nếu thêm dòng có số lượng 0, BC-02 quy định toàn bộ yêu cầu không tạo dữ liệu; không được giữ hai dòng hợp lệ và bỏ dòng sai.

### 7.3. Sơ đồ tác dụng phụ cần giữ

```text
Yêu cầu tạo đơn
  ├─ số lượng sai → 400 → không ghi dữ liệu
  ├─ mã đã dùng, nội dung khác → 409 → không đổi đơn
  ├─ mã đã dùng, nội dung giống → 200 → trả đơn cũ, không tạo đầu việc mới
  └─ yêu cầu mới hợp lệ
       → cùng một giao dịch: đơn + dòng hàng + đầu việc thông báo
       → 201
       → worker xử lý đầu việc sau đó
            ├─ gửi được: ghi nhận hoàn tất theo hợp đồng đã duyệt
            └─ chưa gửi được: đơn vẫn tồn tại, đầu việc còn chờ
```

Sơ đồ ghi ranh giới nghiệp vụ, không khẳng định một công nghệ cụ thể đã hiện thực hóa nó. Bộ đề chưa cung cấp số lần thử lại, khoảng đợi, thời hạn lưu mã yêu cầu hoặc quy tắc hai yêu cầu đồng thời. Ghi chúng là câu hỏi mở; không bịa một cam kết “đúng một lần” cho cả hệ thống.

Sơ đồ Mermaid sau biểu diễn cùng hợp đồng để đối chiếu các nhánh, không yêu cầu chạy ứng dụng:

```mermaid
flowchart TD
    A["Đọc yêu cầu giả lập"] --> B{"Số lượng hợp lệ?"}
    B -->|Không| C["BC-02: HTTP 400, không ghi dữ liệu"]
    B -->|Có| D{"Mã yêu cầu đã tạo thành công?"}
    D -->|Chưa| E["Ghi nguyên tử đơn, dòng hàng và đầu việc"]
    E --> F["BC-01: HTTP 201"]
    E --> G["Worker nhận đầu việc thông báo"]
    D -->|Rồi| H{"Nội dung giống lần trước?"}
    H -->|Có| I["BC-04: HTTP 200, cùng id, không thêm đầu việc"]
    H -->|Không| J["BC-05: HTTP 409, không đổi đơn"]
    G --> K{"Gửi được thông báo?"}
    K -->|Có| L["Ghi nhận hoàn tất theo hợp đồng"]
    K -->|Không| M["BC-08: đơn vẫn tồn tại, đầu việc còn chờ"]
```

Thứ tự kiểm tra trong sơ đồ là cách đọc minh họa cho các tình huống có hợp đồng rõ. Bộ đề chưa quy định ưu tiên lỗi khi một yêu cầu vừa sai số lượng vừa xung đột mã; trường hợp giao nhau ấy phải được ghi là chưa biết, không lấy thứ tự vẽ làm quy tắc mới.

### 7.4. Hợp đồng cần giữ không đồng nghĩa mọi hành vi cũ đều đúng

Nếu đọc thấy mã nguồn trái yêu cầu đã duyệt, ghi hai cột riêng: “hành vi thể hiện trong nguồn” và “hành vi nghiệp vụ mong muốn”. Không lặng lẽ chọn một bên. Một lỗi cũ chỉ được đưa vào danh sách cần giữ tạm thời khi chủ hợp đồng xác nhận có bên đang phụ thuộc vào nó và quyết định đó được ghi rõ.

Đối với dữ liệu, chỉ cần hồ sơ schema giả lập và mô tả quy tắc: tính duy nhất của mã yêu cầu, trạng thái hợp lệ, đơn vị tiền, khả năng rỗng, ranh giới transaction. Không cần lấy hàng dữ liệu thật để viết hợp đồng.

## 8. Chuyển kiểm kê thành hồ sơ có thể bàn giao

### 8.1. Liên kết công nghệ với hợp đồng

Không chỉ ghi “Django quan trọng”. Hãy chỉ ra phần nghiệp vụ nào bị ảnh hưởng nếu lớp đó thay đổi.

| Thành phần hoặc ranh giới | Hợp đồng liên quan | Điều cần được đối chiếu ở giai đoạn sau |
|---|---|---|
| Xử lý HTTP, định tuyến, serialization | BC-01, BC-02, BC-04, BC-05 | Mã phản hồi, cấu trúc JSON, xử lý lỗi |
| ORM, driver, transaction | BC-02, BC-04, BC-05, BC-08 | Không ghi dở dang, không tạo trùng, tính nguyên tử |
| CLI và xuất tệp | BC-06 | Tên lệnh, cột, encoding, BOM, thứ tự, mã thoát |
| Xử lý ngày và lịch | BC-07 | Múi giờ và hai đầu khoảng thời gian |
| Worker và ghi nhận đầu việc | BC-08 | Trạng thái chờ, lỗi thông báo không làm mất đơn |
| Mô hình số và tính tiền | BC-03 | Đơn vị VND, giá trị nguyên, không tự thêm làm tròn |

Cột cuối là tiêu chí cho công việc tiếp theo, không phải báo cáo rằng đã chạy kiểm thử. Những ví dụ tính tay hoặc đọc hợp đồng trong bài cũng không thay thế bằng chứng thực thi.

### 8.2. Sổ vấn đề mở cho SD-1.6-A

| Mã | Vấn đề | Ảnh hưởng tới quyết định | Người hoặc vai trò cần xác nhận | Trạng thái |
|---|---|---|---|---|
| Q-01 | Không có liên kết cấu hình với artifact | Chưa xác nhận runtime của bản phát hành | Chủ phát hành | Chưa có bằng chứng |
| Q-02 | Web và worker khai báo Python khác nhau | Chưa có một đường cơ sở chung cho mọi tiến trình | Chủ web và worker | Đã ghi nhận độ lệch |
| Q-03 | Chỉ có trích đoạn requirements | Chưa có danh mục bắc cầu đầy đủ | Người quản lý phụ thuộc | Thiếu hồ sơ |
| Q-04 | Gunicorn không nằm trong metadata dự án | Chưa rõ phụ thuộc triển khai được quản lý riêng hay bỏ sót | Chủ đóng gói web | Chưa quyết định |
| Q-05 | Không rõ môi trường CLI | Chưa xác định phạm vi tương thích cần duy trì | Chủ công cụ báo cáo | Chưa có bằng chứng |
| Q-06 | Chưa có quy tắc xử lý đồng thời và thời hạn mã yêu cầu | Chưa mô tả hết hợp đồng chống tạo trùng | Chủ nghiệp vụ | Cần làm rõ |
| Q-07 | Chưa rõ cơ chế điều phối worker | Chưa nối đủ BC-08 với thành phần triển khai | Chủ worker | Thiếu mô tả |

Đây là danh sách câu hỏi cần đưa vào bàn giao, không phải chỉ thị liên hệ ai hoặc truy cập dịch vụ trong bài thực hành.

### 8.3. Tiêu chí hoàn tất cuộc kiểm kê

Một hồ sơ có thể bàn giao khi:

- Có bản chụp nguồn và ranh giới ứng dụng rõ ràng.
- Mọi tiến trình đã biết đều có một dòng, kể cả khi nhiều ô là “chưa biết”.
- Khoảng yêu cầu, giá trị pin và bằng chứng môi trường không bị nhập làm một.
- Extra, marker, build và phụ thuộc triển khai được ghi đúng phạm vi.
- Những mâu thuẫn và nguồn thiếu có mã, ảnh hưởng, người chịu trách nhiệm đối chiếu.
- Các luồng quan trọng có hợp đồng về đầu vào, đầu ra, dữ liệu và tác dụng phụ.
- Có liên kết từ thành phần kỹ thuật tới hợp đồng có thể bị ảnh hưởng.
- Không có thông tin đăng nhập, dữ liệu thật hay tuyên bố đã xác nhận hệ thống khi chỉ đọc tài liệu.

“Đủ để bàn giao” không có nghĩa mọi câu hỏi đã được giải đáp. Nó có nghĩa người nhận nhìn thấy được đâu là dữ kiện, đâu là giới hạn và điều gì đang chặn việc chọn cách hiện đại hóa.

## 9. Sản phẩm mẫu: hồ sơ bàn giao SD-1.6-A

**Kịch bản đầu-cuối:** Nhóm nhận đúng các trích đoạn tại mục 6 và hợp đồng BC-01 đến BC-08 tại mục 7, cần bàn giao hiện trạng trước khi thảo luận nâng cấp. Đầu ra là một phiếu đường cơ sở có thể đọc độc lập, không phải mã chạy ứng dụng hay báo cáo đã kiểm thử. Các bảng ở mục 6.2, 6.3 và 8.2 là phụ lục chi tiết; phiếu dưới đây nối chúng với hợp đồng và quyết định còn chặn.

### 9.1. Phiếu đường cơ sở hoàn chỉnh

```yaml
baseline_id: SD-1.6-A-BASELINE
application: Sổ Đơn
snapshot: SD-1.6-A
scope: hồ sơ tĩnh được cung cấp trong bài
evidence_state: chưa xác nhận môi trường triển khai
source_keys:
  META: mục 6.1, trích pyproject.toml
  PYVER: mục 6.1, trích .python-version
  ENV: mục 6.1, trích Dockerfile.web, Dockerfile.worker và CI
  REQ: mục 6.1, trích requirements-prod.txt
  PROC: mục 6.1, mô tả WEB-01, CLI-01, JOB-01
  RULE: mục 7.2, hợp đồng BC-01 đến BC-08
python_requirement:
  value: ">=3.9,<3.12"
  source: META
  limit: không xác định runtime đã cài
processes:
  - id: WEB-01
    role: web WSGI
    entrypoint: config.wsgi:application
    declared_image: python:3.10.13-slim
    sources: [ENV, PROC]
    installed_runtime: chưa biết
    artifact: chưa có bằng chứng
  - id: CLI-01
    role: xuất CSV ngày
    entrypoint: so_don.cli:main
    sources: [META, PROC]
    installed_runtime: chưa biết
    artifact: chưa có bằng chứng
  - id: JOB-01
    role: worker tổng hợp ngày
    declared_image: python:3.9.18-slim
    sources: [ENV, PROC]
    orchestrator: chưa biết
    installed_runtime: chưa biết
    artifact: chưa có bằng chứng
other_configuration:
  project_python_file: {value: "3.10.13", source: PYVER}
  ci_declared_branches: {value: ["3.10", "3.11"], source: ENV}
  ci_results: chưa được cung cấp
dependencies:
  - {name: Django, role: runtime web trực tiếp, requirement: ">=4.2,<5", excerpt_pin: "4.2.11", sources: [META, REQ]}
  - {name: click, role: runtime CLI trực tiếp, requirement: ">=8.1,<9", excerpt_pin: "8.1.7", sources: [META, REQ]}
  - {name: psycopg2-binary, role: runtime trực tiếp theo extra postgres, requirement: ">=2.9,<3", excerpt_pin: "2.9.9", sources: [META, REQ]}
  - {name: gunicorn, role: máy chủ web theo hồ sơ, excerpt_pin: "21.2.0", sources: [REQ, PROC], packaging_owner_decision: Q-04}
  - {name: setuptools, role: build, requirement: ">=68", sources: [META]}
dependency_limits:
  excerpt_is_complete: false
  transitive_graph: chưa được cung cấp
  extra_selection_in_artifact: chưa được xác nhận
  installed_versions: chưa biết
contract_source: RULE
contract_links:
  HTTP: [BC-01, BC-02, BC-04, BC-05]
  data_and_transaction: [BC-02, BC-04, BC-05, BC-08]
  money: [BC-03]
  CSV: [BC-06]
  report_day: [BC-07]
  background_notification: [BC-08]
open_questions:
  Q-01: chủ phát hành đối chiếu liên kết artifact và môi trường
  Q-02: chủ web và worker xác nhận chủ đích lệch Python
  Q-03: người quản lý phụ thuộc xác nhận phần hồ sơ còn thiếu
  Q-04: chủ đóng gói web xác nhận cách quản lý Gunicorn
  Q-05: chủ công cụ báo cáo xác nhận môi trường CLI
  Q-06: chủ nghiệp vụ làm rõ đồng thời và thời hạn mã yêu cầu
  Q-07: chủ worker làm rõ điều phối công việc
handoff:
  inventory: đủ để bàn giao giới hạn và câu hỏi mở
  upgrade_target: chưa chọn
  application_execution: không thực hiện
  test_execution: không thực hiện
```

Tên khóa nguồn trỏ về mục trong bài để truy xuất ngay trên giấy. `excerpt_pin` chỉ là giá trị trong trích đoạn, không đại diện cho toàn bộ bộ giải phụ thuộc. Các vai trò trong `open_questions` là đầu mối ghi trên phiếu, không phải yêu cầu liên hệ hay xác nhận đã nhận phản hồi.

### 9.2. Hợp đồng quan sát kèm phiếu

Bảng Given–When–Then là đầu ra mô tả yêu cầu giả lập. Mọi kết quả dưới đây là **kỳ vọng tính tay**, không phải kết quả từ ứng dụng đã chạy. Với các dòng tạo đơn, giả định đầu vào mới hợp lệ trừ điều kiện được nêu riêng.

| Mã | Given: dữ kiện | When: tình huống cần giữ | Then: kết quả và tác dụng phụ kỳ vọng |
|---|---|---|---|
| AC-01 | Mã mới, hai dòng 120000 × 2 và 35000 × 1 VND | Tạo đơn | BC-01, BC-03, BC-08: HTTP 201; có `id`, `status=pending`, `total_vnd=275000`; thêm 1 đơn, 2 dòng và 1 đầu việc trong cùng giao dịch |
| AC-02 | Mã mới, ba dòng có một số lượng bằng 0 | Tạo đơn | BC-02: HTTP 400, `INVALID_QUANTITY`; thêm 0 đơn, 0 dòng, 0 đầu việc tạo đơn |
| AC-03 | AC-01 đã thành công, giữ nguyên mã và nội dung | Gửi lại | BC-04: HTTP 200, cùng `id`; thêm 0 đơn và 0 đầu việc |
| AC-04 | Mã AC-01 đã dùng, đổi số lượng hợp lệ từ 2 thành 3 | Gửi lại | BC-05: HTTP 409, `REQUEST_CONFLICT`; không đổi đơn trước |
| AC-05 | Hai đơn giả lập có id 12 và 7 | Xuất CSV ngày chứa cả hai | BC-06: UTF-8 có BOM, cột `order_id,total_vnd,status`, dòng id 7 trước 12, mã thoát thành công 0 |
| AC-06 | Mốc giả lập đúng đầu ngày kế tiếp theo Asia/Ho_Chi_Minh | Xác định báo cáo của ngày trước | BC-07: không đưa mốc này vào ngày trước vì khoảng có đầu trái đóng, đầu phải mở |
| AC-07 | Đơn đã tạo và đầu việc đã ghi; worker chưa gửi được | Ghi nhận trạng thái nghiệp vụ | BC-08: đơn vẫn tồn tại, đầu việc còn chờ; không tự thêm số lần thử lại hoặc thời hạn |

**Ba lựa chọn thiết kế:**

1. **Tách cấu hình khỏi môi trường đã cài:** Giữ `declared_image` bên cạnh `installed_runtime: chưa biết`, tránh trình bày Python 3.10.13 như runtime đã xác minh. Cùng cách tách này áp dụng cho pin phụ thuộc và kết quả CI.
2. **Liên kết qua mã nguồn và mã hợp đồng:** Dùng META/ENV/REQ để biết kết luận từ đâu, dùng BC để nối thành phần kỹ thuật với đầu ra quan sát được. Nhờ vậy người nhận có thể lần từ một dự định thay driver tới quy tắc nguyên tử BC-02/BC-08 mà không suy từ tên gói.
3. **Đưa giới hạn vào sản phẩm bàn giao:** Hồ sơ vẫn hoàn chỉnh ở mức kiểm kê khi nêu rõ đồ thị bắc cầu, artifact, môi trường CLI và điều phối worker chưa biết. Không điền giả để tạo cảm giác đủ dữ liệu, cũng không đồng nhất hoàn tất kiểm kê với sẵn sàng nâng cấp.

**Nhánh ngoại lệ và biên:** AC-02 buộc kiểm tra cả tác dụng phụ rỗng, không chỉ mã HTTP; AC-03 và AC-04 tách gửi lại giống nội dung khỏi xung đột mã. Hai yêu cầu đồng thời hoặc yêu cầu vừa sai số lượng vừa xung đột chưa có quy tắc ưu tiên; thêm câu hỏi dưới Q-06 thay vì tự quyết định nhánh trả lời. Không mở dịch vụ để tìm đáp án.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Ghi “web đang chạy Python 3.10.13” từ Dockerfile | Nhầm cấu hình với môi trường; chọn hướng nâng cấp dựa trên runtime chưa xác nhận | Sai: runtime đã xác minh → Đúng: image khai báo `python:3.10.13-slim`, thiếu artifact và bản kê môi trường, gắn Q-01 |
| Gọi bốn dòng requirements là lockfile đầy đủ | Thấy `==` rồi suy ra đã giải toàn bộ phụ thuộc; bỏ sót gói bắc cầu | Ghi “trích đoạn pin, chưa có đồ thị”, giữ nguồn REQ và Q-03; không bổ sung tên gói theo trí nhớ |
| Gom `setuptools` vào runtime và bỏ extra `postgres` | Làm phẳng mục đích sử dụng; mô tả sai điều kiện có driver dữ liệu | Tách build khỏi runtime; giữ extra trong dòng `psycopg2-binary` và ghi chưa biết cách chọn extra trong artifact |
| Sửa worker cho giống web ngay trong kiểm kê | Coi độ lệch là lỗi đã được xác minh; làm thay đổi hiện trạng đang ghi | Giữ cả hai image khai báo, đánh dấu Q-02 và vai trò chủ sở hữu; không sửa cấu hình hay cài gói |
| Chỉ giữ tổng tiền, bỏ BOM hoặc đổi HTTP 400 thành 422 | Chỉ xét kết quả “có vẻ tương đương”; làm hỏng bên gọi hoặc công cụ nhập CSV | Ghi đủ BC-02 và BC-06, đối chiếu mã HTTP, mã lỗi, encoding, cột, thứ tự và mã thoát |
| Chỉ đếm đơn, không đếm đầu việc khi gửi lại yêu cầu | Bỏ qua tác dụng phụ; vẫn có thể gửi thông báo trùng dù không tạo đơn trùng | Bổ sung kỳ vọng BC-04: cùng `id`, HTTP 200, không thêm đơn và không thêm đầu việc; giữ quy tắc đồng thời là câu hỏi mở |
| Import ứng dụng để dò phiên bản hoặc chép DSN vào phiếu | Vượt phạm vi đọc tĩnh, có thể phát sinh kết nối và lộ dữ liệu | Chỉ đọc trích đoạn được cung cấp; thiếu thì ghi “chưa biết”; dùng vai trò backend PostgreSQL thay endpoint, mật khẩu hay chuỗi kết nối |

## Bài thực hành

Chỉ làm trên giấy hoặc tài liệu với dữ kiện giả lập, không chạy ứng dụng, công cụ dò phiên bản, kiểm thử hay lệnh cài đặt. Bốn bài độc lập, tăng dần từ phân loại bằng chứng đến tổng hợp bàn giao.

1. **Phân loại nguồn:** Cho ba trích đoạn cùng bản chụp: metadata `requires-python=">=3.9,<3.12"`, Dockerfile web `python:3.10.13-slim`, ma trận CI `["3.10","3.11"]`; không có hồ sơ khác. Lập bảng ba dòng với cột nguồn, giá trị được phép ghi, lớp bằng chứng và một điều chưa được phép kết luận cho mỗi dòng.
2. **Giữ điều kiện phụ thuộc:** Cho metadata giả lập có build `setuptools>=68`, runtime `click>=8.1,<9`, extra `postgres` chứa `psycopg2-binary>=2.9,<3`; trích requirements có `click==8.1.7` và `gunicorn==21.2.0`; không có bản kê môi trường. Lập sổ bốn thành phần, nêu vai trò, khai báo/pin, giới hạn và một câu hỏi về Gunicorn. Không tự coi extra đã được chọn hoặc pin đã cài.
3. **Nhánh biên nghiệp vụ:** Dùng riêng BC-01 đến BC-05 và BC-08. Ca A có mã mới, dòng 120000 VND × 2 và 35000 VND × 1; A thành công trước các ca sau. Ca B gửi lại nguyên mã/nội dung A. Ca C gửi lại mã A nhưng đổi số lượng đầu thành 3. Ca D dùng mã mới với dòng thứ ba số lượng 0. Lập bảng A–D: HTTP, `total_vnd` khi hợp đồng cho phép suy ra, số đơn/đầu việc tăng thêm và mã BC. Không đoán cấu trúc lỗi ngoài hợp đồng.
4. **Tổng hợp phạm vi thiếu:** Cho bản chụp giả lập TK-1 chỉ có mô tả web WSGI và CLI, web khai báo Python 3.10.13, không có môi trường CLI hay artifact. Metadata yêu cầu `>=3.9,<3.12`; có hợp đồng CSV UTF-8 BOM, ba cột `order_id,total_vnd,status`, tăng theo id; không có dữ liệu khác. Viết phiếu bàn giao tối đa 12 dòng gồm phạm vi, hai tiến trình, yêu cầu Python, hợp đồng CSV, ít nhất ba câu hỏi có vai trò đối chiếu và kết luận có thể/chưa thể xác nhận. Không đưa worker của SD-1.6-A sang TK-1.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Phân loại nguồn:**

   | Nguồn | Giá trị đúng | Lớp | Chưa được kết luận |
   |---|---|---|---|
   | Metadata | Yêu cầu `>=3.9,<3.12` | Khai báo | Runtime cụ thể hoặc ứng dụng chạy đúng trên mọi phiên bản trong khoảng |
   | Dockerfile web | Image khai báo `python:3.10.13-slim` | Khai báo cấu hình web | Tiến trình đã triển khai đang dùng image đó |
   | CI | Khai báo nhánh 3.10 và 3.11 | Khai báo cấu hình CI | Các lượt chạy đã thành công hoặc patch cụ thể |

   Cả ba đều là khai báo, chưa có lớp chọn toàn bộ phụ thuộc, ghi nhận môi trường hoặc gắn artifact; phân loại theo nội dung bằng chứng chứ không theo độ chi tiết số phiên bản.

2. **Giữ điều kiện phụ thuộc:** `setuptools>=68` thuộc build, chưa có pin; `click>=8.1,<9` thuộc runtime trực tiếp, trích đoạn pin 8.1.7; `psycopg2-binary>=2.9,<3` thuộc runtime trực tiếp theo extra `postgres`, chưa có pin và chưa biết lựa chọn extra; `gunicorn` có pin 21.2.0 trong requirements, chưa có khai báo metadata hoặc hồ sơ vai trò triển khai trong bộ dữ kiện riêng này. Câu hỏi: “Chủ đóng gói xác nhận Gunicorn được quản lý tại lớp nào và dùng cho tiến trình nào?” Không suy từ tên gói rằng đã được triển khai; mọi phiên bản đã cài đều chưa biết vì không có bản kê môi trường.

3. **Nhánh biên nghiệp vụ:**

   | Ca | HTTP | Tổng có thể ghi | Tăng đơn | Tăng đầu việc | Căn cứ |
   |---|---|---|---|---|---|
   | A | 201 | 275000 VND | 1 | 1 | BC-01, BC-03, BC-08 |
   | B | 200 | Đơn cũ vẫn có tổng 275000 VND | 0 | 0 | BC-04 |
   | C | 409, `REQUEST_CONFLICT` | Không đổi tổng đơn cũ; không quy định trường tổng trong lỗi | 0 | 0 | BC-05 |
   | D | 400, `INVALID_QUANTITY` | Không có đơn mới để ghi tổng | 0 | 0 | BC-02, BC-08 |

   Ca B không cho phép tự khẳng định mọi trường JSON đều được trả lại như A vì BC-04 chỉ yêu cầu mã HTTP và cùng `id`. Ca D bị từ chối toàn bộ, không giữ các dòng hợp lệ; BC-08 chỉ tạo đầu việc cùng giao dịch tạo đơn.

4. **Tổng hợp phạm vi thiếu:** Một phiếu 11 dòng phù hợp là:

   ```text
   Phạm vi: TK-1, chỉ hồ sơ tĩnh được cung cấp.
   Python metadata: yêu cầu >=3.9,<3.12; chưa xác nhận runtime.
   Web: WSGI; cấu hình khai báo Python 3.10.13; entry point chưa biết.
   CLI: có trong mô tả; môi trường và phiên bản đã cài chưa biết.
   CSV: UTF-8 BOM; cột order_id,total_vnd,status; tăng theo id.
   Tác dụng phụ và mã thoát CLI: chưa được cung cấp trong TK-1.
   Q1: chủ phát hành đối chiếu artifact nào liên kết cấu hình với bản chụp.
   Q2: chủ CLI đối chiếu runtime và cách phát hành công cụ báo cáo.
   Q3: chủ đóng gói đối chiếu danh mục framework, phụ thuộc và nguồn chọn phiên bản.
   Q4: chủ hợp đồng báo cáo làm rõ mã thoát và tác dụng phụ còn thiếu.
   Kết luận: đủ ghi hiện trạng có giới hạn; chưa xác nhận triển khai hoặc tương thích.
   ```

   Không thêm worker, pin Django hoặc quy tắc CSV mã thoát 0 của SD-1.6-A vì TK-1 là ca độc lập; phân biệt ca tránh làm giàu hồ sơ bằng dữ kiện không có nguồn.

</details>

## Câu hỏi tự kiểm tra

### Đề bài

Chỉ sử dụng dữ kiện SD-1.6-A trong bài, không chạy bất kỳ mã hay công cụ nào.

1. Viết một câu về runtime web mà bằng chứng hiện có cho phép, và một câu chưa được phép khẳng định.
2. Có thể kết luận ứng dụng không hỗ trợ Python 3.9 vì CI chỉ có 3.10 và 3.11 không? Giải thích ranh giới của kết luận.
3. Phân loại `setuptools`, `psycopg2-binary` và `gunicorn`. Chỉ rõ chỗ nào còn chưa biết.
4. Người sửa ứng dụng đề nghị đổi HTTP 400 thành 422 cho số lượng bằng 0, giữ nguyên mã lỗi. Theo bộ đề, đây có phải thay đổi hợp đồng không?
5. Với yêu cầu mới có ba dòng, trong đó một dòng có số lượng 0, hồ sơ quy định tạo bao nhiêu đơn và bao nhiêu dòng hàng?
6. Khi gửi lại cùng mã và cùng nội dung sau một lần tạo thành công, phản hồi và tác dụng phụ phải ra sao?
7. Một báo cáo ngày đã có đúng tổng tiền nhưng tệp xuất bỏ BOM và đổi thứ tự cột. Có đủ căn cứ nói giữ nguyên hành vi không?
8. Liệt kê ba thiếu hụt ngăn việc tuyên bố đã có đường cơ sở triển khai đầy đủ.

<details>
<summary>Đáp án gợi ý cho 8 câu hỏi tự kiểm tra</summary>

1. Đúng: “Dockerfile web được cung cấp khai báo image nền `python:3.10.13-slim`.” Chưa đủ căn cứ: “Tiến trình web đang chạy CPython 3.10.13.” Bộ đề thiếu bằng chứng triển khai và không xác nhận implementation của tiến trình.
2. Không. `requires-python` cho phép nhánh 3.9; trích đoạn CI không nêu nhánh đó. Cả hai đều chưa chứng minh ứng dụng chạy đúng hoặc sai trên 3.9.
3. `setuptools` là yêu cầu build được khai báo. `psycopg2-binary` là yêu cầu runtime trực tiếp trong extra `postgres`, nhưng chưa có hồ sơ cách chọn extra. `gunicorn` có trong trích đoạn requirements và mô tả web; có thể được quản lý riêng ở lớp triển khai, chưa được phép tự sửa metadata.
4. Có. BC-02 quy định HTTP 400. Đổi mã HTTP là thay đổi bên gọi quan sát được, cần quyết định thay đổi hợp đồng riêng.
5. Không tạo đơn và không tạo dòng hàng theo BC-02. Không xử lý một phần yêu cầu như thể chỉ có các dòng hợp lệ. Vì BC-02 quy định từ chối toàn bộ yêu cầu khi có bất kỳ dòng nào sai, các dòng hợp lệ không được ghi riêng.
6. HTTP 200, cùng `id`; không thêm đơn và không thêm đầu việc thông báo theo BC-04. Đây là cách bảo toàn kết quả lần tạo thành công trước đó khi bên gọi gửi lại, thay vì biến một lần gửi lại thành giao dịch tạo mới.
7. Không. BC-06 quy định cả UTF-8 với BOM và thứ tự cột. Đúng giá trị tổng không đủ bảo toàn hợp đồng tệp.
8. Có thể chọn: thiếu hồ sơ artifact/triển khai, thiếu bản kê gói đã cài theo môi trường, thiếu toàn bộ bộ phụ thuộc và quan hệ bắc cầu, thiếu môi trường CLI, thiếu mô tả điều phối worker. Ghi đúng loại thiếu hụt thay vì tự điền giá trị.

</details>

## Checklist nghiệm thu

- [ ] Xác định tên ứng dụng, bản chụp nguồn và giới hạn hồ sơ, không ghép hai ca độc lập.
- [ ] Ghi riêng web, CLI, worker và CI nếu có trong dữ kiện; ô không có nguồn mang nhãn “chưa biết”.
- [ ] Phân biệt khoảng Python yêu cầu, image khai báo, giá trị pin và runtime đã ghi nhận; không tự suy patch hoặc implementation.
- [ ] Ghi framework, giao diện WSGI/ASGI và entry point đúng nguồn; thành phần điều phối chưa rõ được đưa vào câu hỏi mở.
- [ ] Tách runtime, build, phụ thuộc phát triển và tùy chọn; giữ nguyên marker và extra khi nguồn có nêu.
- [ ] Ghi rõ requirements là toàn bộ hay trích đoạn; không gọi pin là lockfile hoặc tự dựng danh sách bắc cầu.
- [ ] Nối mọi hợp đồng BC-01 đến BC-08 của SD-1.6-A với thành phần hoặc ranh giới chịu ảnh hưởng.
- [ ] Đối chiếu nhánh số lượng 0, gửi lại giống nội dung, xung đột mã và lỗi gửi thông báo, bao gồm cả số ghi dữ liệu và tác dụng phụ kỳ vọng.
- [ ] Ghi đầy đủ đơn vị VND nguyên, mã HTTP/mã lỗi, CSV BOM/thứ tự cột/thứ tự dòng/mã thoát và khoảng ngày Asia/Ho_Chi_Minh khi hợp đồng quy định.
- [ ] Mỗi thiếu hụt hoặc mâu thuẫn có mã, ảnh hưởng và vai trò đối chiếu; không đánh dấu đã được xác nhận khi chưa có nguồn.
- [ ] Hồ sơ không chứa bí mật, DSN, endpoint thật hay dữ liệu khách hàng; chỉ dùng tên vai trò và dữ kiện giả lập đã cho.
- [ ] Kết luận nêu rõ chưa chọn phiên bản đích, chưa chạy ứng dụng/kiểm thử/nâng cấp và chưa chứng nhận tương thích hay an toàn.

## Kết luận

Một cuộc kiểm kê tốt tạo ra hai bản đồ gắn với nhau: **ứng dụng được tạo thành từ những gì** và **những hành vi nào phải tiếp tục đúng**. Phiên bản Python, framework, phụ thuộc, máy chủ WSGI/ASGI, CLI và worker cần có nguồn, phạm vi và giới hạn bằng chứng. Các luồng nghiệp vụ cần được mô tả bằng hợp đồng đầu vào, đầu ra, dữ liệu và tác dụng phụ.

Kết quả của bài này là hồ sơ tĩnh có thể đối chiếu và bàn giao, không phải một môi trường đã được nâng cấp, kiểm thử hay chứng nhận an toàn. Giữ sự phân biệt đó giúp các quyết định hiện đại hóa tiếp theo có căn cứ và không vô tình thay đổi điều người dùng đang dựa vào.

## Tài liệu tham khảo

1. [Python Packaging User Guide: đặc tả pyproject.toml](https://packaging.python.org/en/latest/specifications/pyproject-toml/)  
   Tra cứu vai trò của `requires-python`, phụ thuộc dự án, extra và yêu cầu build để phân loại đúng nguồn kiểm kê.
2. [pip: tài liệu pip freeze](https://pip.pypa.io/en/stable/cli/pip_freeze/)  
   Tra cứu ý nghĩa bản liệt kê gói đã cài và giới hạn của nó; đọc tài liệu, không chạy lệnh trong bài này.
3. [Python Packaging User Guide: dependency specifiers](https://packaging.python.org/en/latest/specifications/dependency-specifiers/)  
   Tra cứu khoảng phiên bản, marker và extra để giữ đủ điều kiện khi ghi sổ phụ thuộc.
4. [Django 4.2: triển khai ứng dụng](https://docs.djangoproject.com/en/4.2/howto/deployment/)  
   Tra cứu ranh giới WSGI/ASGI của đúng nhánh framework trong ví dụ lịch sử; không suy thành cấu hình triển khai đã được xác nhận.
5. [Python Developer’s Guide: trạng thái các phiên bản](https://devguide.python.org/versions/)  
   Tra cứu nguồn chính thức cho vòng đời Python ở giai đoạn ra quyết định; tách thông tin vòng đời khỏi bằng chứng tương thích của ứng dụng.
