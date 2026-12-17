# Cài artifact trong môi trường sạch và kiểm chứng CLI cùng phụ thuộc runtime

> **Trọng tâm bài học:** kiểm chứng đúng wheel được bàn giao bằng bản cài thông thường, trong môi trường không mượn checkout hay phụ thuộc phát triển. **Nguyên tắc cốt lõi:** chỉ kết luận đạt khi danh tính artifact, metadata, môi trường và hành vi runtime cùng có bằng chứng phù hợp; kết quả editable hoặc một thông báo phiên bản không thay thế được chuỗi bằng chứng đó.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt kiểm thử mã nguồn với kiểm chứng bản phân phối đã cài.
- Chỉ ra các đường rò khiến môi trường có vẻ sạch nhưng vẫn dùng mã hoặc thư viện từ máy phát triển.
- Lập kế hoạch cài wheel đã duyệt mà không dựa vào editable, checkout hay kho gói bên ngoài.
- Thiết kế smoke test có mã thoát, stdout, stderr và một đường đi qua phụ thuộc runtime.
- Đọc một bộ bằng chứng và kết luận đúng mức: đạt, không đạt hay chưa đủ dữ liệu.

Một ứng dụng chạy được trong môi trường phát triển chưa chắc chạy được từ gói đã đóng. Bản phát triển có thể nhìn thấy mã nguồn, tệp dữ liệu và thư viện mà người dùng cuối không có. Điểm cần kiểm chứng ở chương **Đóng gói và kiểm chứng** là: **chỉ từ artifact được bàn giao và các phụ thuộc runtime đã khai báo, ứng dụng có thực hiện được hành vi tối thiểu đã cam kết không?**

Bài này thuộc phạm vi xây dựng và phát hành ứng dụng Python, chọn nhánh **công cụ dòng lệnh (CLI)** để đi hết một luồng nhỏ: nhận wheel, xác định môi trường sạch, thiết kế cài đặt thông thường, đối chiếu metadata và kiểm tra một hành vi thực sự dùng phụ thuộc runtime. Đây không phải bài cấu hình máy chủ WSGI/ASGI hay triển khai dịch vụ web.

**Giới hạn thực hành:** mọi artifact, tên gói và kết quả của tình huống dưới đây đều là dữ liệu học tập giả định của một nhóm sở hữu ứng dụng. Chỉ dùng đầu vào offline đã được duyệt. Bài cung cấp đặc tả và kết quả kỳ vọng tĩnh, không có lệnh shell hay chương trình tự động cài/chạy. Không thực hiện cài đặt, tải gói, gọi mạng, dùng thông tin đăng nhập, mở máy chủ hoặc xuất bản artifact khi biên soạn bài. Đọc đặc tả không đồng nghĩa đã chạy kiểm chứng thành công.

## 1. Điều cần chứng minh khác với “test đang xanh”

**Artifact** trong bài là tệp wheel được chọn làm đối tượng kiểm chứng. **Smoke test** là phép kiểm tra nhỏ, kết thúc nhanh, nhằm phát hiện các lỗi chặn sử dụng cơ bản; nó không thay thế bộ kiểm thử đầy đủ.

Một mô hình hữu ích:

```text
Kho mã nguồn → quá trình build → wheel cụ thể
                                    ↓
                          môi trường kiểm chứng mới
                                    ↓
                     CLI đã cài + đầu vào được duyệt
                                    ↓
                   đối chiếu kết quả với hợp đồng tĩnh
```

Sơ đồ quyết định dưới đây bổ sung các cổng bằng chứng vào mô hình trên. Đây là thiết kế cho quy trình được cấp phép, không phải một quy trình đang được thực thi khi đọc bài.

```mermaid
flowchart TD
    A["Wheel và bảng kê đã duyệt"] --> B{"Đủ đầu vào và đúng định danh?"}
    B -->|Không| X["Chưa đủ điều kiện kiểm chứng"]
    B -->|Có| C["Chốt baseline và môi trường cách ly"]
    C --> D["Regular install từ wheelhouse offline"]
    D --> E{"Metadata và bản cài nhất quán?"}
    E -->|Không| F["Không đạt: lưu nguyên nhân"]
    E -->|Có| G["Đối chiếu các ca V, H, R, E"]
    G --> H{"Đủ bằng chứng hành vi và giới hạn?"}
    H -->|Thiếu| I["Chưa đủ bằng chứng"]
    H -->|Sai hợp đồng| F
    H -->|Đủ và đúng| J["Đạt trong phạm vi artifact và môi trường đã ghi"]
```

Nếu phép kiểm tra đi tắt từ kho mã nguồn đến CLI, kết quả không trả lời đầy đủ câu hỏi về wheel. Nếu cài một wheel khác cùng tên phiên bản, kết quả cũng không đủ để chứng nhận tệp được bàn giao.

### Vì sao editable có thể che giấu lỗi?

Editable phục vụ vòng lặp sửa mã nhanh, không phải mô phỏng hoàn toàn bản cài thông thường. Tài liệu pip cảnh báo hai kiểu cài có thể khác hành vi; người nhận bản phân phối thấy hành vi của regular install. Vì vậy, kiểm chứng phát hành phải có phép kiểm tra bản cài thông thường, không chỉ editable. [Tài liệu pip: Local project installs](https://pip.pypa.io/en/stable/topics/local-project-installs/)

Ví dụ lỗi thường bị bỏ sót:

| Khi phát triển | Khi chỉ có bản cài wheel | Lỗi cần tìm |
|---|---|---|
| Mã đọc tệp ngay trong checkout | Tệp ấy không nằm trong bản cài | Thiếu package data hoặc định vị tệp sai |
| Môi trường đã có thư viện dùng cho test | Bản cài chỉ có phụ thuộc runtime | Quên khai báo thư viện dùng khi chạy |
| Chạy trực tiếp một tệp Python | Người dùng đi qua CLI đã cài | Thiếu hoặc sai entry point |
| Thư mục hiện tại chứa package | Thư mục làm việc không chứa mã nguồn | Import vô tình dựa vào checkout |
| CLI chỉ in phiên bản | Nhánh xử lý dữ liệu mới import thư viện | Smoke test quá nông |

Giữ editable cho phát triển là hợp lý. Sai lầm nằm ở việc dùng kết quả ấy thay thế bằng chứng của artifact.

## 2. Tách ba loại phụ thuộc trước khi nói đến “sạch”

Trong cấu hình đóng gói, phụ thuộc của hệ thống build phục vụ việc tạo gói; phụ thuộc dự án mô tả các yêu cầu của bản phân phối; phụ thuộc tùy chọn gắn với extra tương ứng. Không thể chuyển một thư viện dùng khi chạy sang nhóm phát triển rồi mong người cài bình thường tự có nó. [Đặc tả PyPA: pyproject.toml](https://packaging.python.org/en/latest/specifications/pyproject-toml/)

| Nhóm | Vai trò trong tình huống | Có cần trong môi trường kiểm chứng runtime? |
|---|---|---|
| Công cụ build | Tạo wheel ở công đoạn trước | Không thêm chỉ để cứu một wheel thiếu tệp |
| Công cụ test/lint | Kiểm tra mã nguồn trong công đoạn phát triển | Không cài vào môi trường tối thiểu của bài |
| Phụ thuộc runtime trực tiếp | Ứng dụng dùng khi xử lý đầu vào | Có, đúng metadata và danh sách được duyệt |
| Phụ thuộc runtime bắc cầu | Phụ thuộc của một phụ thuộc runtime | Có nếu điều kiện áp dụng |
| Extra | Tính năng được chọn thêm | Chỉ khi hồ sơ kiểm chứng chọn extra đó |
| Thành phần hệ điều hành | Ví dụ thư viện native ngoài Python | Phải khai báo riêng nếu ứng dụng cần |

“Không thêm công cụ build” không có nghĩa môi trường không thể có công cụ quản lý gói. Cần phân biệt **baseline của môi trường**, chẳng hạn Python và pip đã được chuẩn bị, với **các distribution ứng dụng được cài thêm**. So sánh mọi thứ với baseline đã ghi nhận, không giả định mọi môi trường mới đều có cùng danh sách gói.

Một tệp khóa hoặc danh sách môi trường phát triển có thể chứa rất nhiều gói. Cài cả danh sách ấy trước smoke test sẽ làm giảm khả năng phát hiện phụ thuộc runtime bị thiếu. Ngược lại, chỉ đọc danh sách phụ thuộc mà không chạy đường xử lý dùng chúng cũng chưa chứng minh tính tương thích hành vi.

## 3. Tình huống xuyên suốt: CLI kiểm đếm dữ liệu nội bộ

Nhóm giả định sở hữu hai distribution riêng, không phải tên để tìm hoặc tải trên kho gói công cộng:

| Thành phần | Giá trị của tình huống |
|---|---|
| Distribution ứng dụng | `bangdem-cli`, phiên bản `0.4.0` |
| Wheel ứng dụng | `bangdem_cli-0.4.0-py3-none-any.whl` |
| Import package của ứng dụng | `bangdem_cli` |
| Tên CLI được cài | `bangdem` |
| Entry point | Nhóm `console_scripts`, giá trị `bangdem_cli.cli:main` |
| Phụ thuộc runtime trực tiếp | `bangdem-core==1.2.0` |
| Wheel phụ thuộc | `bangdem_core-1.2.0-py3-none-any.whl` |
| Import package của phụ thuộc | `bangdem_core` |
| Phụ thuộc bắc cầu của core | Không có trong tình huống này |
| Dải Python do cả hai gói khai báo | `>=3.11,<3.14` |
| Nền tảng đối chiếu chính | CPython 3.13 trên một hệ điều hành được nhóm chọn |
| Extra được chọn | Không có |
| Tác dụng của CLI | Đọc CSV cục bộ, đếm bản ghi, cộng số lượng, in báo cáo |

Trong hợp đồng giả định, `bangdem_cli` xử lý giao diện CLI và đọc CSV bằng thư viện chuẩn. `bangdem_core` kiểm tra số lượng không âm và tính tổng. Nhãn báo cáo được đọc từ resource `bangdem_cli/data/report-label.txt`, có nội dung `Tong so luong`. Ứng dụng không có thao tác mạng, không lấy cấu hình từ tài khoản và không sửa tệp đầu vào.

### Bộ đầu vào được duyệt

Người quản lý tình huống đã chuẩn bị offline:

1. Hai wheel nêu trên, được kiểm tra nguồn gốc và chấp thuận trước.
2. Bảng kê kèm mã SHA-256 thực của từng wheel và định danh lần build.
3. Hai CSV mẫu và hợp đồng đầu ra bên dưới.
4. Baseline Python, công cụ cài đặt và chính sách cách ly đã được duyệt.

Bài không cung cấp wheel thật hoặc mã băm giả để sử dụng. Nếu chuyển đặc tả này thành một lần kiểm chứng thực tế, người thực hiện phải có đúng các đầu vào đã duyệt; không tự đi tìm gói trùng tên, không tạo bừa digest, không tự bổ sung nguồn gói. Thiếu đầu vào là trạng thái **chưa đủ điều kiện kiểm chứng**.

### Hợp đồng dữ liệu hợp lệ

CSV dùng UTF-8, tên cột và nội dung cố định:

```csv
item,quantity
but,2
vo,3
thuoc,4
```

Header không tính là bản ghi. Có ba dòng dữ liệu; tổng số lượng là `2 + 3 + 4 = 9`. CLI được thiết kế chỉ đọc tệp đã duyệt và in báo cáo, không tạo tệp mới.

### Hợp đồng dữ liệu không hợp lệ

```csv
item,quantity
but,2
vo,-1
```

“Data row 2” trong thông báo lỗi nghĩa là bản ghi dữ liệu thứ hai, không phải dòng vật lý thứ hai của tệp. Đây là quy ước của ứng dụng giả định, không phải quy định chung của Python hoặc CSV.

## 4. Môi trường sạch là một tập điều kiện quan sát được

Môi trường ảo mới là điểm bắt đầu, không phải lời bảo đảm tuyệt đối. Theo tài liệu CPython 3.13, `venv` mặc định cách ly các gói của môi trường khác; lựa chọn cho phép system site-packages thay đổi điều đó. Có thể dùng interpreter của môi trường trực tiếp, không bắt buộc kích hoạt bằng shell. [CPython 3.13: venv](https://docs.python.org/3.13/library/venv.html)

Đặc tả môi trường kiểm chứng cần trả lời đủ các câu hỏi:

| Điều kiện | Bằng chứng cần có | Điều kiện làm kết quả không đáng tin |
|---|---|---|
| Môi trường chưa dùng để phát triển | Định danh môi trường mới và baseline | Tái sử dụng môi trường đã cài dev/test |
| Đúng Python | Đường dẫn interpreter, phiên bản và implementation | Cài vào một Python nhưng chạy bằng Python khác |
| Không dùng gói hệ thống | Cấu hình không cho kế thừa system site-packages | Thư viện toàn cục vô tình bù phần còn thiếu |
| Không thấy checkout | CWD và đường dẫn import không trỏ vào mã nguồn | Chạy từ thư mục dự án hoặc gắn checkout vào đường dẫn |
| Không có đường dẫn tiêm thêm | Ghi nhận cấu hình import và biến môi trường liên quan | `PYTHONPATH`, cấu hình site hoặc liên kết editable còn sót |
| Chỉ nguồn gói đã duyệt | Tập wheel và chính sách nguồn rõ ràng | Tự lấy một bản khác từ cache hoặc mạng |
| Không có cấu hình cá nhân | Không dùng bí mật, plugin hay tệp cấu hình người dùng | Kết quả chỉ đúng trên tài khoản người phát triển |

CPython có chế độ isolated `-I`, bỏ qua biến môi trường `PYTHON*` và không đưa thư mục hiện tại hoặc user site-packages vào đường dẫn import theo hành vi được tài liệu mô tả. Đây là một công cụ giảm rò đường dẫn, **không phải sandbox hệ điều hành hoặc cơ chế chặn mạng**. Không suy ra wrapper CLI tự có chế độ ấy chỉ vì một phép kiểm tra interpreter dùng nó. [CPython 3.13: Command line and environment](https://docs.python.org/3.13/using/cmdline.html)

Trong kế hoạch của bài, wrapper CLI được xác định bằng vị trí thuộc môi trường kiểm chứng, không dựa riêng vào việc tên `bangdem` có được tìm thấy trên `PATH` hay không. Thư mục làm việc chỉ chứa dữ liệu mẫu và nơi ghi bằng chứng được cho phép, không chứa `bangdem_cli` hay `bangdem_core` dạng mã nguồn.

**Giới hạn cách ly:** venv chia tách môi trường Python nhưng vẫn dùng hệ điều hành bên dưới. Nó không làm một wheel không rõ nguồn gốc trở nên an toàn. Vì vậy bài chỉ xét các wheel nội bộ đã được duyệt, không khuyến khích thực thi artifact lạ.

## 5. Thiết kế cài đặt offline mà vẫn kiểm tra được dependency metadata

Đối tượng cài là **tệp wheel ứng dụng cụ thể** theo bảng kê, không phải thư mục dự án, không phải bản editable và cũng không phải yêu cầu chung chung chỉ gồm tên gói. Wheelhouse là thư mục chứa tập wheel đã được duyệt, bao gồm cả ứng dụng và phụ thuộc cần thiết.

Đặc tả công cụ cài đặt trong tình huống:

| Thuộc tính | Yêu cầu |
|---|---|
| Loại cài | Regular install từ wheel ứng dụng đã định danh |
| Nguồn dependency | Chỉ thư mục wheelhouse cục bộ đã duyệt |
| Tra package index | Không cho phép |
| Nguồn trực tiếp khác | Không có URL, VCS, đường dẫn ngoài bộ đầu vào hoặc nguồn bổ sung |
| Phân phối nguồn | Không dùng sdist hay build tại chỗ trong ca này |
| Resolver | Được phép xử lý phụ thuộc runtime đã khai báo |
| Baseline | Chưa có hai distribution của tình huống |
| Môi trường chạy | Chính môi trường nhận bản cài |

Về ngữ nghĩa pip, `--no-index` tắt việc tra index, `--find-links` cung cấp nơi tìm ứng viên và `--only-binary` có thể giới hạn dùng bản phân phối nhị phân; `--no-deps` lại bỏ qua cài phụ thuộc. Không dùng `--no-deps` làm cách chứng minh dependency metadata của bài là đầy đủ. [Tài liệu pip: pip install](https://pip.pypa.io/en/stable/cli/pip_install/)

Các tên tùy chọn trên chỉ giải thích cấu hình của kế hoạch, không phải lệnh để chạy. Một chính sách offline còn cần kiểm soát cấu hình kế thừa, nguồn trực tiếp trong metadata và kết nối của tiến trình. **Không tra index không đồng nghĩa tự động cấm mọi truy cập mạng.** Trong tình huống này, tập đầu vào và metadata đã được xét duyệt không có tham chiếu mạng; lớp kiểm chứng không được tự mở thêm nguồn.

### Vì sao không cài core trước bằng tay?

Giả sử wheel ứng dụng quên yêu cầu `bangdem-core`. Nếu cài core bằng tay trước rồi mới cài ứng dụng, mọi smoke test có thể vẫn đạt. Kết quả ấy chứng minh “hai gói cùng có mặt chạy được”, nhưng chưa chứng minh “cài ứng dụng tự kéo đủ các phụ thuộc đã cam kết từ bộ đầu vào”.

Ca chính vì thế bắt đầu từ baseline và để metadata ứng dụng dẫn đến việc chọn core trong wheelhouse. Bằng chứng cần cho thấy core có mặt **do yêu cầu của ứng dụng**, không phải di sản của môi trường. Việc kiểm tra metadata và đường xử lý runtime bổ trợ nhau, không thay thế nhau.

Nếu wheelhouse thiếu bản core phù hợp, kết luận đúng là bước cài đặt không đạt hoặc đầu vào chưa đủ theo nguyên nhân. Không sửa ca kiểm chứng bằng cách dùng lại môi trường phát triển, mở mạng, bỏ qua phụ thuộc hay cài một phiên bản chưa duyệt.

## 6. Đọc metadata đúng đối tượng

Tên distribution, tên import và tên CLI là ba khái niệm khác nhau. Trong tình huống này, chúng lần lượt là `bangdem-cli`, `bangdem_cli` và `bangdem`. Không suy ra một tên từ tên kia bằng quy tắc thay dấu. `importlib.metadata` cho phép đọc metadata, phiên bản và yêu cầu của distribution đã cài; quan hệ distribution với import package không nhất thiết một-một. [CPython 3.13: importlib.metadata](https://docs.python.org/3.13/library/importlib.metadata.html)

Trích thông tin kỳ vọng của **wheel ứng dụng** trong tình huống, không phải log đã quan sát:

```text
Name: bangdem-cli
Version: 0.4.0
Requires-Python: >=3.11,<3.14
Requires-Dist: bangdem-core==1.2.0
```

Với wheel core, kỳ vọng là tên `bangdem-core`, phiên bản `1.2.0`, cùng dải Python nêu trên và không có yêu cầu runtime bắc cầu. Bảng kê phiên bản cho ca này cố định để người học có thể đối chiếu dứt khoát; bài không khẳng định mọi thư viện đều phải ghim phiên bản chính xác trong metadata.

Entry point `console_scripts` cho phép installer tạo wrapper CLI trỏ đến đối tượng Python được khai báo. Có metadata entry point đúng vẫn cần kiểm tra wrapper đã cài và đường xử lý của nó. Chạy tệp `cli.py` trực tiếp không thay thế việc đi qua giao diện đã đóng gói. [Đặc tả PyPA: Entry points](https://packaging.python.org/en/latest/specifications/entry-points/)

### Ba lớp cần đối chiếu

1. **Artifact trước cài:** đúng tệp, digest, phiên bản, yêu cầu Python, dependency và entry point theo bảng kê.
2. **Bản cài sau cài:** đúng distribution, phiên bản, vị trí gói và wrapper; không còn liên hệ cần thiết với checkout.
3. **Hành vi runtime:** bản cài đọc được resource và đi qua core khi xử lý CSV.

Nếu chỉ nhìn tên wheel thì chưa đủ. Tag `py3-none-any` mô tả tính tương thích ở lớp Python/ABI/nền tảng của wheel; vẫn phải xét `Requires-Python` và hành vi ứng dụng. Tag không phải giấy chứng nhận mọi phiên bản Python đều chạy đúng. [Đặc tả PyPA: Platform compatibility tags](https://packaging.python.org/en/latest/specifications/platform-compatibility-tags/)

CPython 3.13 nằm trong dải của tình huống. Python 3.14 nằm ngoài dải đã khai báo, dù tên wheel vẫn có `py3-none-any`. Một lần đối chiếu trên CPython 3.13 cũng không tự chứng minh tất cả tổ hợp Python 3.11, 3.12 và mọi hệ điều hành khác. Nếu sản phẩm cam kết nhiều nền tảng, cần kế hoạch kiểm chứng riêng cho ma trận đó.

## 7. Smoke test phải chạm đến công việc thật

Phiên bản và trợ giúp hữu ích nhưng thường chỉ chạm phần khởi động. Trong hợp đồng này, chúng không đi qua phép tính của core hoặc đọc nhãn báo cáo. Bộ smoke test phải có thêm dữ liệu hợp lệ và không hợp lệ để kiểm tra chuỗi phụ thuộc tối thiểu.

Các “đối số” trong bảng là dữ liệu mô tả giao diện cần kiểm chứng, không phải lệnh shell. `VALID_CSV` và `INVALID_CSV` đại diện cho hai tệp đã duyệt ở mục 3; chỉ được ánh xạ đến các tệp ấy trong một lần thực hành được cấp phép.

| Ca | Đối số theo hợp đồng CLI | Mục đích | Mã thoát kỳ vọng |
|---|---|---|---:|
| V | `--version` | Đúng phiên bản và wrapper có thể khởi động | 0 |
| H | `--help` | Giao diện CLI có sẵn | 0 |
| R | `report`, `--input`, `VALID_CSV` | Đi qua đọc CSV, kiểm tra và cộng bằng core, đọc resource | 0 |
| E | `report`, `--input`, `INVALID_CSV` | Core từ chối số âm, CLI trình bày lỗi có kiểm soát | 2 |

### Kết quả tĩnh cho ca V

Stdout gồm đúng một dòng và ký tự xuống dòng cuối:

```text
bangdem 0.4.0
```

Stderr rỗng. Không chấp nhận “có chứa 0.4.0” nhưng kèm traceback hoặc thông báo lỗi.

### Kết quả tĩnh cho ca H

Trong tình huống này, chỉ kiểm tra các điều kiện giao diện đã cam kết: stdout có các token `bangdem`, `report`, `--input`, stderr rỗng và mã thoát bằng 0. Không so sánh toàn văn help vì hợp đồng không cố định khoảng trắng hoặc cách xuống dòng của nó. Đây là lựa chọn kiểm thử, không phải hạn chế của Python.

### Kết quả tĩnh cho ca R

Stdout cố định, theo thứ tự và có xuống dòng cuối:

```text
records=3
total_quantity=9
label=Tong so luong
```

Stderr rỗng. Không có tệp đầu ra và CSV không bị thay đổi. Việc báo cáo đúng tổng kiểm tra đường xử lý đi qua core theo thiết kế đã được duyệt; việc có đúng nhãn kiểm tra resource cần cho hành vi này.

Một lần smoke chỉ chứng minh hành vi đã quan sát trên đầu vào ấy. Nếu muốn khẳng định kiến trúc thật sự gọi core thay vì một bản sao thuật toán, cần đối chiếu thiết kế và bằng chứng liên quan từ mã đã được duyệt ở công đoạn trước. Không coi riêng con số 9 là bằng chứng nguồn gốc của mọi phép tính.

### Kết quả tĩnh cho ca E

Stdout rỗng. Stderr gồm đúng dòng sau và xuống dòng cuối:

```text
error: quantity must be a non-negative integer at data row 2
```

Mã thoát là 2, không phải 0. Không có traceback và không in báo cáo dở dang. Mã 2 ở đây do hợp đồng ứng dụng quy định; không suy ra mọi CLI Python đều phải dùng cùng mã.

### Quy tắc so sánh

- Thu riêng stdout, stderr và mã thoát; không gộp rồi tìm một chuỗi “thành công”.
- Với các đầu ra cố định, so sánh toàn bộ nội dung sau chuẩn hóa xuống dòng `CRLF` thành `LF` nếu kế hoạch hỗ trợ Windows. Không tự xóa mọi khoảng trắng hoặc mọi dòng lỗi.
- Không đưa thời gian hiện tại, đường dẫn tuyệt đối, định danh ngẫu nhiên hoặc dữ liệu tài khoản vào đầu ra kỳ vọng.
- Đặt giới hạn thời gian hữu hạn theo kế hoạch, chẳng hạn 5 giây cho mỗi ca nhỏ trong tình huống. Hết giới hạn là không đạt; không sửa kỳ vọng thành “chờ mãi”.
- Kết quả trong mục này là **oracle**, tức chuẩn đối chiếu được chuẩn bị trước. Chúng không phải kết quả đo được của một lần chạy thật.

## 8. Kiểm tra phụ thuộc: metadata nhất quán chưa đủ

Công cụ `pip check` đối chiếu tính tương thích của các phụ thuộc đã cài dựa trên metadata. Tài liệu pip minh họa mã thoát 0 khi không có yêu cầu hỏng và mã 1 khi thiếu hoặc sai phiên bản phụ thuộc. Kết quả tốt của công cụ này không phải phép thử hành vi của ứng dụng. [Tài liệu pip: pip check](https://pip.pypa.io/en/stable/cli/pip_check/)

Với tình huống, cần kết hợp bốn loại bằng chứng:

| Bằng chứng | Câu hỏi được trả lời | Không trả lời đầy đủ |
|---|---|---|
| Yêu cầu trong wheel ứng dụng | Ứng dụng đã khai báo core chưa? | Core có thực sự có trong môi trường không? |
| Danh sách bản cài và phiên bản | Có đúng core 1.2.0 không? | Đường xử lý có dùng được nó không? |
| Đối chiếu dependency metadata | Có thiếu/xung đột trong các yêu cầu đã khai báo không? | Có import bị quên khai báo không? |
| Smoke R và E | Hành vi runtime tối thiểu có đúng không? | Mọi nhánh, nền tảng và dữ liệu lớn có đúng không? |

Ví dụ quan trọng: nếu mã ứng dụng import core nhưng wheel **không khai báo** core, công cụ kiểm tra dependency metadata có thể không báo lỗi về yêu cầu chưa từng tồn tại. Ca R trong môi trường không có sẵn core mới có cơ hội phát hiện lỗi import ấy. Đó là lý do môi trường sạch và smoke hành vi phải đi cùng kiểm tra metadata.

### Đừng quên tệp không phải Python

Nhãn báo cáo là package resource. `importlib.resources` cung cấp cách truy cập resource gắn với package, thay vì giả định nó là đường dẫn tương đối với CWD hoặc checkout. Dù cơ chế đọc đúng, tệp vẫn phải được đưa vào artifact. [CPython 3.13: importlib.resources](https://docs.python.org/3.13/library/importlib.resources.html)

Nếu ca V đạt mà ca R lỗi thiếu `report-label.txt`, ưu tiên phân biệt hai khả năng: wheel bỏ quên tệp, hoặc mã tìm tệp theo vị trí không đúng sau cài. Chép resource thủ công vào CWD làm ca chạy được không phải là cách sửa đạt yêu cầu. Sau khi sửa đóng gói, đối tượng cần kiểm chứng là artifact mới với digest mới được ghi nhận.

## 9. Luồng quyết định và hồ sơ bằng chứng

Đây là trình tự khái niệm cho một lần kiểm chứng được phép trong tương lai, không phải thông báo đã thực hiện:

1. **Chấp nhận đầu vào:** xác định chủ sở hữu, bảng kê, digest, hai wheel và hai CSV đã duyệt. Thiếu dữ kiện thì dừng trước khi cài.
2. **Chốt đối tượng:** chọn đúng wheel ứng dụng, ghi định danh build và chính sách runtime. Không thay thế âm thầm bằng tệp cùng tên.
3. **Chốt môi trường:** ghi Python, công cụ cài, baseline, CWD, đường dẫn import và cách ly nguồn gói.
4. **Cài theo đặc tả offline:** ứng dụng nhận phụ thuộc từ wheelhouse; không cài dev/test, không editable, không mở nguồn ngoài.
5. **Đối chiếu bản cài:** kiểm tra phiên bản, metadata, nguồn import và wrapper thuộc môi trường được chọn.
6. **Đối chiếu phụ thuộc:** xem cả khai báo lẫn trạng thái đã cài; không dừng ở một thông báo xanh.
7. **Đối chiếu các ca V, H, R, E:** ghi mã thoát và hai luồng đầu ra từng ca, giới hạn thời gian và các tác dụng phụ ngoài hợp đồng nếu có.
8. **Kết luận có phạm vi:** chỉ xác nhận artifact và môi trường đã được kiểm tra; lưu bằng chứng cần thiết, không ghi bí mật hoặc dữ liệu ngoài mẫu.

Hồ sơ tối thiểu có thể biểu diễn bằng bảng, không cần một log dài toàn bộ môi trường cá nhân:

| Trường | Nội dung cần ghi |
|---|---|
| Đối tượng | Tên wheel, phiên bản, SHA-256 thực, định danh build |
| Chính sách cài | Regular, offline, wheelhouse được duyệt, không extra |
| Nền tảng | Implementation, phiên bản Python đầy đủ, OS và kiến trúc |
| Công cụ | Tên và phiên bản công cụ cài/đối chiếu thực dùng |
| Cách ly | Baseline, CWD, không checkout, nguồn import và wrapper |
| Phụ thuộc | Yêu cầu runtime, phiên bản đã cài, kết quả đối chiếu |
| Hành vi | Kỳ vọng và quan sát từng ca, mã thoát, stdout, stderr |
| Kết luận | Đạt/không đạt/chưa đủ bằng chứng, phạm vi và lý do |

Ba trạng thái cần phân biệt:

- **Đạt:** đủ bằng chứng cho toàn bộ điều kiện của ca trên đúng artifact và môi trường đã ghi.
- **Không đạt:** có quan sát vi phạm hợp đồng, ví dụ thiếu dependency hoặc đầu ra sai.
- **Chưa đủ bằng chứng:** chưa thực hiện, thiếu đầu vào được duyệt, thiếu digest hoặc không xác định được nguồn import. Không chuyển trạng thái này thành đạt vì “máy phát triển vẫn chạy”.

Trong phạm vi biên soạn bài này, trạng thái thực tế của việc cài/chạy là **chưa thực hiện**. Các bảng đầu ra chỉ phục vụ thiết kế phép kiểm chứng.

## Sản phẩm mẫu: bộ đọc hồ sơ kiểm chứng tĩnh

**Kịch bản đầu-cuối:** người rà soát nhận một hồ sơ mô phỏng cho đúng hai wheel ở mục 3, baseline CPython 3.13 và bốn ca V, H, R, E. Đầu vào CSV và oracle giữ nguyên ở mục 3 và 7. Sản phẩm cần bàn giao là bộ quy tắc phân loại hồ sơ: nhận dữ kiện định danh/cách ly/phụ thuộc, đối chiếu các kênh đầu ra, rồi trả một trong ba kết luận có phạm vi.

Ví dụ Python hoàn chỉnh dưới đây chỉ thao tác trên dictionary chứa **bản ghi tổng hợp offline**. Nó không đọc wheel, không cài gói, không khởi chạy CLI, không mở tệp và không gọi mạng. Các cờ `True` là dữ kiện giả định của bản ghi, không phải quan sát thực; đặc biệt `manifest_match` không thay cho SHA-256 thực trong một hồ sơ phát hành. Không có mã băm giả nào được dùng. Khi biên soạn bài, đoạn mã này không được thực thi.

```python
EXPECTED = {
    "V": (0, "bangdem 0.4.0\n", ""),
    "R": (0, "records=3\ntotal_quantity=9\nlabel=Tong so luong\n", ""),
    "E": (2, "", "error: quantity must be a non-negative integer at data row 2\n"),
}
REQUIRED = (
    "manifest_match", "clean_baseline", "regular_offline_install",
    "metadata_matches", "core_selected_by_metadata", "dependency_check_ok",
    "imports_and_wrapper_in_env", "resource_in_artifact", "within_time_limit",
    "input_unchanged_no_output_file",
)


def assess(record):
    gates = [record.get(name) for name in REQUIRED]
    if any(value is False for value in gates):
        return "KHONG_DAT: co dieu kien kiem chung bi vi pham"
    missing = not all(value is True for value in gates)
    cases = record.get("cases", {})
    for name, expected in EXPECTED.items():
        actual = cases.get(name)
        if actual is None:
            missing = True
        elif actual != expected:
            return "KHONG_DAT: sai hop dong ca " + name
    help_case = cases.get("H")
    if help_case is None:
        missing = True
    else:
        code, stdout, stderr = help_case
        tokens = ("bangdem", "report", "--input")
        if code != 0 or stderr != "" or not all(t in stdout for t in tokens):
            return "KHONG_DAT: sai hop dong ca H"
    if missing:
        return "CHUA_DU_BANG_CHUNG: thieu cong bang chung hoac ca smoke"
    return "DAT: chi trong pham vi ho so mo phong CPython 3.13"


record = {name: True for name in REQUIRED}
record["cases"] = {
    "V": (0, "bangdem 0.4.0\n", ""),
    "H": (0, "bangdem report --input\n", ""),
    "R": (0, "records=3\ntotal_quantity=9\nlabel=Tong so luong\n", ""),
    "E": (2, "", "error: quantity must be a non-negative integer at data row 2\n"),
}
print(assess(record))
```

Đầu ra **kỳ vọng tĩnh**, không phải log thực thi:

```text
DAT: chi trong pham vi ho so mo phong CPython 3.13
```

Ba quyết định thiết kế quan trọng:

1. **Cổng bằng chứng tách khỏi oracle:** đúng chữ ở stdout không bù được cổng định danh hoặc cách ly thất bại. Giá trị thiếu khác `True`, nên bộ đọc không âm thầm chứng nhận một hồ sơ thiếu trường.
2. **Metadata và hành vi là hai lớp riêng:** `core_selected_by_metadata` cùng `dependency_check_ok` vẫn phải đi kèm ca R và E. Điều này ngăn việc dùng thông báo dependency sạch thay cho đường xử lý runtime.
3. **So sánh đúng hợp đồng từng ca:** V, R và E so sánh cả bộ ba mã thoát/stdout/stderr; H chỉ đối chiếu token như hợp đồng cho phép. Bản ghi dùng xuống dòng LF và đã tách hai luồng, không tùy tiện xóa lỗi hoặc khoảng trắng.

**Nhánh ngoại lệ/biên:** nếu chỉ thiếu ca E, giữ nguyên mọi dữ kiện khác, kết quả kỳ vọng là `CHUA_DU_BANG_CHUNG: thieu cong bang chung hoac ca smoke`. Nếu ca R có đúng stdout nhưng mã thoát là 1, kết quả kỳ vọng là `KHONG_DAT: sai hop dong ca R`. Nếu `manifest_match` là `False`, không dùng tổng 9 để bỏ qua thất bại định danh. Đây là các ca độc lập, không cộng dồn.

Bộ đọc giả định các tuple có đúng ba phần tử và các chuỗi đã được thu đúng định dạng. Nó không xác thực nguồn gốc hồ sơ, không tự kiểm tra nội dung wheel và không phải test harness cho ứng dụng. Bản ghi mô phỏng đạt chỉ chứng minh quy tắc phân loại trên dữ liệu đã cho; trạng thái cài/chạy artifact thật trong bài vẫn là **chưa thực hiện**.

## Lỗi thường gặp và cách sửa

Phân loại lỗi thay vì làm môi trường bớt sạch. Mỗi hàng nêu biểu hiện, nguyên nhân cần phân biệt và thao tác sửa đúng phạm vi; các dấu hiệu đều là giả định để phân tích.

| Dấu hiệu giả định | Giả thuyết cần phân biệt | Hướng xử lý đúng trong quy trình |
|---|---|---|
| Không có ứng viên core phù hợp | Thiếu wheel đã duyệt, sai phiên bản, tag hoặc dải Python | Đối chiếu bảng kê và metadata, không đổi nguồn gói; yêu cầu đủ core 1.2.0 đã duyệt hoặc chọn baseline thuộc dải hỗ trợ trước lần kiểm chứng được phép |
| Không thấy wrapper | Entry point thiếu/sai hoặc nhìn nhầm môi trường | Đối chiếu entry point và vị trí bản cài; nếu khai báo sai, sửa `console_scripts` để `bangdem` trỏ tới `bangdem_cli.cli:main`, không thay bằng chạy trực tiếp tệp nguồn |
| Wrapper in phiên bản cũ | Đang dùng CLI khác trên PATH hoặc artifact cũ | Xác định chính xác executable và digest; đối chiếu wrapper thuộc môi trường nhận wheel 0.4.0, không kết luận chỉ từ tên tìm được trên PATH |
| Có metadata nhưng import lỗi | Đóng gói thiếu module, sai tên import hoặc thiếu dependency | Phân biệt lỗi nội dung wheel với yêu cầu runtime bằng danh sách tệp và `Requires-Dist`; đưa package thiếu vào artifact hoặc khai báo dependency thật sự bị bỏ quên, thay vì chép module thủ công |
| Chỉ chạy trong checkout | Đường import hoặc đường resource dựa vào mã nguồn | Sửa thiết kế/đóng gói, kiểm chứng lại artifact mới; với nhãn báo cáo, dùng truy cập resource theo package và bảo đảm tệp nằm trong wheel, không nối `src` vào đường tìm |
| Kiểm tra metadata đạt, ca R lỗi | Thiếu yêu cầu chưa khai báo hoặc lỗi hành vi/API | Xem đường xử lý cụ thể, không coi metadata là đủ; đối chiếu import với khai báo runtime, rồi sửa yêu cầu thiếu hoặc cách dùng API không tương thích theo nguyên nhân đã xác định |
| Ca R đạt nhưng ca E trả mã 0 | Hợp đồng lỗi CLI sai | Sửa việc truyền lỗi/mã thoát, không chỉ sửa chuỗi; nhánh số âm phải trả 2, stdout rỗng và stderr đúng thông báo đã cam kết |
| Chạy được sau khi cài cả bộ dev | Có phụ thuộc runtime ẩn | Sửa phân loại/khai báo phụ thuộc rồi tạo môi trường mới; chuyển thư viện thật sự cần khi xử lý dữ liệu sang yêu cầu runtime, không đưa toàn bộ bộ dev vào ca tối thiểu |

Không “chữa cháy” bằng cách nối `src` vào đường import, chép tệp từ checkout vào bản cài, cài hàng loạt gói hoặc đổi kỳ vọng cho khớp đầu ra sai. Những thay đổi ấy làm mất điều kiện ban đầu và che khuất lý do thất bại.

Nếu chỉ sửa test harness hoặc sửa một giả định môi trường sai, cần ghi rõ thay đổi rồi kiểm chứng lại theo điều kiện nhất quán. Nếu sửa ứng dụng hoặc nội dung wheel, phải phân biệt artifact trước và sau sửa; không gắn kết quả mới cho digest cũ.

## Bài thực hành

Không cần và không được cài hoặc chạy gì để giải các câu sau. Chỉ dùng hợp đồng và quan sát giả định đã cho.

### Bài 1 (A): chọn bằng chứng đủ

Ba báo cáo độc lập:

1. Môi trường phát triển cài editable, có core 1.2.0, ca R trả đúng tổng 9. Không ghi digest wheel.
2. Môi trường mới, đúng wheel theo digest, core 1.2.0 được chọn từ wheelhouse do metadata ứng dụng. Đối chiếu dependency đạt; V và H đạt; chưa có R và E.
3. Đủ điều kiện như báo cáo 2, nguồn import không trỏ về checkout, R và E có đủ mã thoát/stdout/stderr đúng hợp đồng và hoàn tất trong giới hạn.

Với từng báo cáo, hãy kết luận có đủ bằng chứng cho bộ smoke của bài không và nêu phần còn thiếu. Không cộng dồn dữ liệu từ các báo cáo độc lập.

### Bài 2 (B): tìm phụ thuộc bị che

Metadata wheel ứng dụng không có `Requires-Dist` cho core. Môi trường mới không có core. Đối chiếu dependency metadata không báo yêu cầu hỏng; ca V đạt; ca R báo không import được `bangdem_core`.

Hãy giải thích tại sao hai kết quả đầu không mâu thuẫn với kết quả cuối. Nêu vị trí cần sửa về mặt đóng gói và vì sao không nên cài core thủ công để kết luận bản phát hành đạt.

### Bài 3 (C): đánh giá đầu ra và phạm vi

Với CSV hợp lệ, một báo cáo ghi stdout đúng ba dòng đã quy định nhưng mã thoát là 1. Báo cáo khác có mã 0 và tổng là 6. Một báo cáo thứ ba đạt đầy đủ trên CPython 3.13 nhưng tuyên bố mọi phiên bản Python đều được hỗ trợ.

Mỗi báo cáo sai ở đâu? Trong tình huống, Python 3.14 có thuộc dải được khai báo không?

### Bài 4 (D): thiết kế quyết định nghiệm thu khi thiếu resource

Một hồ sơ độc lập ghi: đúng wheel và digest theo bảng kê; baseline sạch CPython 3.13; core 1.2.0 được chọn qua metadata; kiểm tra dependency đạt; V và H đạt. Ca R kết thúc trong giới hạn, mã thoát 1, stderr báo không tìm thấy `report-label.txt`, không có báo cáo hợp lệ; ca E đúng hợp đồng. Hồ sơ chưa có danh sách tệp resource trong wheel và chưa ghi cách mã định vị nhãn.

Hãy bàn giao một quyết định gồm: (1) kết luận đạt/không đạt/chưa đủ bằng chứng; (2) hai nguyên nhân cần phân biệt; (3) bằng chứng bổ sung để phân biệt chúng; (4) hai cách “sửa nhanh” phải loại bỏ; (5) đối tượng cần kiểm chứng lại nếu nội dung wheel thay đổi; (6) điều kiện chấp nhận sau sửa. Không đề xuất thao tác cài hoặc chạy trong lúc giải bài.

<details>
<summary>Đáp án gợi ý cho Bài 1–4 (A–D)</summary>

1. **Bài 1 (A):**
   - **A1:** Chưa đủ bằng chứng artifact; đang dùng editable và không định danh wheel. Kết quả chỉ nói về môi trường phát triển đó.
   - **A2:** Chưa đủ bộ smoke; còn thiếu xử lý dữ liệu hợp lệ, dữ liệu lỗi và resource. Không biến “chưa thử” thành “đã đạt”.
   - **A3:** Đủ bằng chứng cho bộ smoke đã mô tả trên artifact/môi trường được ghi, không tự trở thành chứng nhận toàn sản phẩm.
2. **Bài 2 (B):** Công cụ metadata không biết yêu cầu bị bỏ quên; ca phiên bản không cần core. Ca R mới chạm lỗi. Cần đưa yêu cầu runtime đúng vào metadata nguồn đóng gói, tạo artifact mới và kiểm chứng lại từ baseline.
3. **Bài 3 (C):** Mã thoát 1 vi phạm ca R dù chữ đúng. Tổng 6 sai vì bỏ mất một phần của `2 + 3 + 4 = 9`. Một ca trên 3.13 không chứng minh mọi Python; 3.14 bị loại bởi `<3.14`.
4. **Bài 4 (D):** (1) **Không đạt**, vì đã có quan sát ca R vi phạm hợp đồng, không chỉ thiếu log. (2) Wheel bỏ quên resource hoặc mã tìm resource theo CWD/checkout. (3) Cần danh sách nội dung wheel đúng digest và đối chiếu cách truy cập resource với thiết kế đã duyệt; chưa có chúng thì chưa kết luận nguyên nhân gốc. (4) Loại bỏ chép nhãn vào CWD và nối checkout vào đường tìm tệp, vì chúng che lỗi bản phân phối. (5) Nếu wheel đổi, cần artifact mới và digest mới, không gán kết quả mới cho digest cũ. (6) Hồ sơ sau sửa phải giữ các cổng định danh/cách ly/phụ thuộc đạt, có resource trong artifact và đủ V/H/R/E đúng mã thoát, stdout, stderr, thời hạn, tác dụng phụ; không chỉ kiểm lại ca phiên bản.

</details>

## Câu hỏi tự kiểm tra

1. Distribution, import package và tên CLI có bắt buộc giống nhau không? Trong tình huống này, đâu là tên dùng để tra metadata?
2. Vì sao venv mới không phải sandbox, và vì sao kiểm tra interpreter với `-I` không tự chứng minh wrapper CLI cũng được cách ly tương tự?
3. Nếu kế hoạch dùng `--no-index` thì đã đủ để khẳng định tiến trình không thể truy cập mạng chưa? Điều kiện nào còn phải kiểm soát?
4. Vì sao dùng `--no-deps` để bỏ qua một lỗi dependency không thể chứng minh metadata đầy đủ, ngay cả khi người kiểm chứng có sẵn mọi wheel?
5. Vì sao đọc resource qua `importlib.resources` vẫn chưa bảo đảm nhãn báo cáo có trong bản phân phối?
6. Vì sao hợp đồng cho phép kiểm token của help nhưng không cho phép xóa tùy ý khoảng trắng và stderr của ca báo cáo?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–6</summary>

1. **Không bắt buộc giống nhau.** Tra metadata bằng tên distribution `bangdem-cli`; `bangdem_cli` là package import còn `bangdem` là tên CLI. Nhầm chúng có thể khiến người rà soát tra sai đối tượng dù wrapper vẫn có mặt.
2. **Venv chỉ cách ly môi trường Python theo cấu hình**, vẫn dùng hệ điều hành và có thể bị ảnh hưởng bởi đường dẫn/cấu hình chưa kiểm soát. `-I` thuộc lần gọi interpreter cụ thể; wrapper cần bằng chứng riêng về executable, nguồn import và điều kiện chạy, không được kế thừa kết luận bằng suy đoán.
3. **Chưa đủ.** Tắt index chỉ chặn việc tra index; metadata có nguồn trực tiếp, cấu hình kế thừa hoặc chính tiến trình vẫn có thể gây truy cập khác. Cần giới hạn nguồn đầu vào đã duyệt và chính sách kết nối, không mở thêm nguồn để cứu ca lỗi.
4. **Nó bỏ qua xử lý phụ thuộc**, nên làm mất bằng chứng ứng dụng dẫn resolver đến đúng core. Có wheel trong thư mục không đồng nghĩa metadata yêu cầu wheel đó; ca chính phải phân biệt hiện diện ngẫu nhiên với cài đúng do khai báo.
5. **Cách truy cập và nội dung đóng gói là hai điều kiện riêng.** API đọc đúng nhưng wheel thiếu tệp thì vẫn thất bại. Cần đối chiếu resource trong artifact và hành vi ca R, không chép tệp ngoài vào để làm phép thử đạt.
6. **Độ chặt bám hợp đồng từng ca.** Help không cố định bố cục nên token là đủ trong ca H; ca R cam kết ba dòng và stderr rỗng nên sửa/xóa tùy ý đầu ra có thể che lỗi hoặc báo cáo dở dang. Chỉ chuẩn hóa CRLF thành LF nếu kế hoạch đã cho phép.

</details>

## Checklist nghiệm thu

- [ ] Đối chiếu tên wheel, phiên bản, định danh build và SHA-256 thực với bảng kê đã duyệt; không thay bằng tên tệp giống nhau.
- [ ] Xác nhận đủ wheel ứng dụng, core và CSV đã duyệt; ghi rõ extra không được chọn và không bổ sung nguồn ngoài.
- [ ] Ghi baseline, implementation, Python đầy đủ, OS và kiến trúc; Python thuộc dải `>=3.11,<3.14` của tình huống.
- [ ] Kiểm tra không kế thừa system site-packages, không editable, không checkout trong CWD/đường import và không cấu hình cá nhân bù phụ thuộc.
- [ ] Đối chiếu chính sách regular install từ wheel ứng dụng; dependency chỉ đến từ wheelhouse, không sdist/build tại chỗ hoặc nguồn trực tiếp ngoài phạm vi.
- [ ] Xác nhận core 1.2.0 xuất hiện do metadata ứng dụng, không do cài sẵn hoặc cài thủ công trước; ghi cả kết quả đối chiếu dependency.
- [ ] Đối chiếu distribution, phiên bản, entry point, wrapper và nguồn import thuộc cùng môi trường nhận bản cài.
- [ ] Xác nhận resource nhãn nằm trong artifact và ca R đọc được mà không mượn tệp từ checkout/CWD.
- [ ] Thu riêng mã thoát, stdout, stderr và thời hạn cho đủ V/H/R/E; ca lỗi E trả 2, không traceback hay báo cáo dở dang.
- [ ] Kiểm tra CSV không bị đổi và không có tệp đầu ra ngoài hợp đồng; chỉ chuẩn hóa xuống dòng theo chính sách đã ghi.
- [ ] Phân loại rõ đạt/không đạt/chưa đủ bằng chứng; gắn kết luận với đúng artifact và nền tảng, không suy rộng toàn ma trận hỗ trợ.
- [ ] Tách oracle mô phỏng khỏi quan sát thật; nếu thay wheel thì hồ sơ mới phải tham chiếu digest mới, không tái dùng kết quả cho artifact cũ.

## Kết luận

Đơn vị cần được tin cậy là **artifact cụ thể cùng tập phụ thuộc runtime cụ thể trong môi trường cụ thể**, không phải checkout đang hoạt động. Một phép kiểm chứng nhỏ nhưng có giá trị phải cài theo cách người nhận sử dụng, không lấy đường tắt qua editable, đi qua CLI đã cài và quan sát đủ kết quả lẫn lỗi.

Đối với tình huống này, ba bằng chứng không thể bỏ qua là: metadata dẫn đến đúng core từ bộ đầu vào offline, đường import không mượn checkout, và ca báo cáo thực sự hoạt động với dữ liệu cùng resource đã cam kết. Kết quả kiểm tra dependency bổ trợ smoke hành vi; không loại nào tự thay thế được loại còn lại.

## Tài liệu tham khảo

- [pip: Local project installs](https://pip.pypa.io/en/stable/topics/local-project-installs/): Tra sự khác nhau giữa editable install và regular install khi kiểm chứng bản phân phối.
- [CPython 3.13: venv](https://docs.python.org/3.13/library/venv.html): Tra cách ly site-packages, cấu hình môi trường ảo và việc dùng interpreter không cần kích hoạt shell.
- [pip: pip install](https://pip.pypa.io/en/stable/cli/pip_install/): Tra ngữ nghĩa nguồn cài, `--no-index`, `--find-links`, `--only-binary` và `--no-deps`.
- [CPython 3.13: importlib.metadata](https://docs.python.org/3.13/library/importlib.metadata.html): Tra metadata, phiên bản, yêu cầu và entry point của distribution đã cài.
- [CPython 3.13: importlib.resources](https://docs.python.org/3.13/library/importlib.resources.html): Tra cơ chế truy cập resource theo package thay cho giả định đường dẫn checkout hoặc CWD.
- [pip: pip check](https://pip.pypa.io/en/stable/cli/pip_check/): Tra phạm vi đối chiếu phụ thuộc đã khai báo và ý nghĩa mã thoát, không nhầm với smoke hành vi.
