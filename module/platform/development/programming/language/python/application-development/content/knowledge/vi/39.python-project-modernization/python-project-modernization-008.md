# Bật và phân loại cảnh báo deprecation trong kiểm thử, sửa nguyên nhân và giới hạn ngoại lệ có thời hạn

> **Trọng tâm bài học:** Phân loại cảnh báo theo nguyên nhân và nơi nhóm có thể sửa, rồi đối chiếu hợp đồng hành vi trước khi đóng việc. **Nguyên tắc cốt lõi:** Sửa đường dùng giao diện cũ thay vì làm báo cáo im lặng; ngoại lệ chỉ dành cho fixture vô hại đã được đánh giá, có phạm vi hẹp và hạn loại bỏ rõ ràng.

## Mục tiêu học tập

- Phân biệt category cảnh báo, hành vi hiện tại và rủi ro khi giao diện cũ bị loại bỏ.
- Lập hồ sơ cảnh báo có vị trí quy thuộc, môi trường, chủ sở hữu và bằng chứng đóng việc.
- Phân tích tĩnh thứ tự ưu tiên và phạm vi khớp của cấu hình `filterwarnings` đã cho.
- Thiết kế thay đổi từ `compat_mode` sang `label_mode` mà không đổi hợp đồng xử lý nhãn.
- Đánh giá ngoại lệ bằng cả ca khớp, ca gần giống không khớp và thời hạn quản lý.

Hiện đại hóa ứng dụng Python cần một cách nhận biết sớm những giao diện đang bị loại bỏ dần. Nếu nhóm chỉ xử lý khi nâng phiên bản làm ứng dụng ngừng hoạt động, chi phí sửa thường bị dồn vào thời điểm phát hành. Cảnh báo deprecation giúp đưa phần việc đó về một thay đổi nhỏ, có người chịu trách nhiệm và có bằng chứng đối chiếu hành vi.

Bài học tập trung vào ba quyết định: làm cho cảnh báo xuất hiện trong kiểm thử, tìm đúng nguyên nhân để sửa, và chỉ chấp nhận ngoại lệ hẹp trong một khoảng thời gian xác định. Cách suy nghĩ này áp dụng cho mã dùng chung giữa công cụ dòng lệnh, dịch vụ web WSGI/ASGI và tác vụ nền. Những đường đi chưa được kiểm thử vẫn là khoảng trống quan sát, dù báo cáo hiện tại không có cảnh báo.

Các ví dụ dưới đây là **cấu hình tĩnh và kết quả dự kiến**, đối chiếu cú pháp với tài liệu Python 3.12 và pytest 8.4. Không có mã Python, bài kiểm thử hay quy trình CI nào được thực thi trong bài. Tình huống thực hành là fixture tổng hợp do nhóm sở hữu, chỉ biến đổi chuỗi nhãn trong bộ nhớ, không gọi mạng, không truy cập cơ sở dữ liệu và không xử lý dữ liệu thật.

## 1. Hiểu đúng tín hiệu cần xử lý

`DeprecationWarning` hướng đến lập trình viên đang dùng một giao diện cũ; `FutureWarning` hướng đến người dùng ứng dụng. `PendingDeprecationWarning` báo trước một tính năng sẽ bị deprecate. Đây không phải thang điểm nghiêm trọng. Trong Python thông thường, `DeprecationWarning` thường bị ẩn ngoài `__main__`; vì vậy việc mở ứng dụng mà không thấy cảnh báo chưa chứng minh rằng mã đã sẵn sàng nâng cấp. [PEP 565](https://peps.python.org/pep-0565/)

Cần tách ba câu hỏi:

- **Hiện tại có sai hành vi không?** Ví dụ đầu ra của CLI còn đúng nhưng đang dùng tên tùy chọn cũ.
- **Tương lai có gì thay đổi?** Lịch bỏ API phải đọc ở tài liệu của thành phần phát cảnh báo, không suy ra từ tên category.
- **Ai sửa được nguyên nhân?** Một cấu hình fixture cũ do nhóm sở hữu có cách xử lý khác với lời gọi nằm sâu trong phụ thuộc chưa có bản sửa phù hợp.

Trong chính sách kiểm thử, nhóm có thể chuyển cảnh báo thành ngoại lệ để chặn việc sử dụng giao diện cũ. Chính sách đó không có nghĩa mọi cảnh báo vốn là lỗi nghiệp vụ. Ngược lại, đầu ra còn đúng không phải lý do đủ để bỏ qua cảnh báo vô thời hạn.

Đối với ứng dụng có nhiều điểm khởi động, hãy lập danh sách các luồng cần quan sát: import mô-đun, đọc cấu hình CLI, khởi tạo ứng dụng web, xử lý yêu cầu và khởi tạo worker nền. Không cần chạy máy chủ thật để phân tích tình huống trong bài; mục đích là tránh nhầm “một nhóm kiểm thử sạch” với “mọi đường đi đều sạch”.

## 2. Lập danh mục theo nguyên nhân, không theo số dòng log

Mỗi nhóm cảnh báo nên có một hồ sơ ngắn đủ để người khác tìm lại nguyên nhân:

| Trường cần lưu | Nội dung cần trả lời |
| --- | --- |
| Category và message | Cảnh báo thuộc lớp nào, toàn văn là gì? |
| Vị trí được báo và chuỗi lời gọi | Ai gọi giao diện cũ, ai phát cảnh báo? |
| Môi trường | Phiên bản Python, pytest, plugin và phụ thuộc liên quan là gì? |
| Luồng ứng dụng | Cảnh báo xuất hiện khi import, khởi tạo hay xử lý một ca cụ thể? |
| Chủ sở hữu | Nhóm sửa ứng dụng, nhóm sửa fixture hay bên duy trì phụ thuộc? |
| Quyết định | Sửa ngay, điều tra thêm, hay đề nghị ngoại lệ có hạn? |
| Bằng chứng đóng việc | Thay đổi nào giữ đúng hành vi và loại bỏ nhu cầu dùng giao diện cũ? |

Không chép dữ liệu nhạy cảm từ thông điệp cảnh báo vào hồ sơ. Một thông điệp có thể chứa dữ liệu đầu vào; khi đó giữ mẫu đã làm sạch cùng cách tái hiện an toàn trong phạm vi được phép.

Đường dẫn hiển thị trong báo cáo chưa chắc là dòng gọi `warnings.warn()`: `stacklevel` có thể quy vị trí cảnh báo về phía người gọi. Bộ lọc phải dựa vào vị trí thực sự được quy cho cảnh báo, không chỉ tên package mà người đọc đoán là nguồn. [Python: `warnings.warn`](https://docs.python.org/3.12/library/warnings.html#warnings.warn)

Quy trình phân loại đề xuất:

1. Gộp những bản ghi thực sự cùng nguyên nhân; không gộp chỉ vì cùng category.
2. Xác định điểm nhóm kiểm soát được gần nguyên nhân nhất.
3. Đọc hướng dẫn chuyển đổi tương ứng với phiên bản đang sử dụng.
4. Chọn một thay đổi nhỏ để giữ nguyên hợp đồng đầu vào, đầu ra.
5. Ghi điều kiện đóng việc trước khi cân nhắc một bộ lọc ngoại lệ.

```mermaid
flowchart TD
    A["Ghi category, message và môi trường"] --> B["Xác định nguyên nhân và chủ sở hữu"]
    B --> C{"Có thể sửa nguyên nhân ngay?"}
    C -->|Có| D["Chuyển mẫu sang label_mode, bỏ tên cũ"]
    D --> E["Đối chiếu đầu ra và các mẫu còn hoạt động"]
    E --> I["Xóa ngoại lệ, giữ chính sách nghiêm"]
    C -->|Chưa| F{"Fixture sở hữu, vô hại và có hạn được chấp nhận?"}
    F -->|Có| G["Giới hạn bộ lọc, ghi người phụ trách và hạn"]
    G --> D
    F -->|Không| H["Tiếp tục điều tra, không mở bộ lọc rộng"]
    H --> B
```

Số cảnh báo giảm không phải tiêu chí thành công độc lập. Mười bản ghi biến mất do tắt toàn bộ category không có giá trị bằng việc một nguyên nhân được sửa và được đối chiếu hành vi rõ ràng.

## 3. Bật quan sát trước, đặt cổng chặn sau

pytest mặc định hiển thị `DeprecationWarning` và `PendingDeprecationWarning`. Nếu đã cấu hình cảnh báo ở mức interpreter bằng `-W` hoặc `PYTHONWARNINGS`, pytest không tự thêm các bộ lọc mặc định đó. Vì vậy phải ghi nhận cả môi trường khởi chạy, không chỉ một file cấu hình. [pytest: DeprecationWarning và PendingDeprecationWarning](https://docs.pytest.org/en/8.4.x/how-to/capture-warnings.html#deprecationwarning-and-pendingdeprecationwarning)

### Chính sách quan sát

Đây là phương án cấu hình trong `pyproject.toml` để thu thập danh mục ban đầu:

```toml
[tool.pytest.ini_options]
filterwarnings = [
    "default::DeprecationWarning",
    "default::PendingDeprecationWarning",
    "default::FutureWarning",
]
```

### Chính sách chặn cảnh báo deprecation ngoài dự kiến

Sau khi đã phân loại, thay danh sách ở trên bằng danh sách này:

```toml
[tool.pytest.ini_options]
filterwarnings = [
    "error::DeprecationWarning",
    "error::PendingDeprecationWarning",
    "error::FutureWarning",
]
```

Hai khối là **hai lựa chọn thay thế**, không phải hai bảng TOML được chép nối tiếp. Nếu dự án đã có `[tool.pytest.ini_options]`, chỉ hợp nhất phần thiết lập cần thiết vào bảng đang dùng. Không tạo thêm bản cấu hình mâu thuẫn rồi trông chờ pytest tự hiểu ý định của nhóm.

Trong cơ chế warnings, `default` báo lần đầu tại mỗi vị trí, `always` báo mọi lần, `error` chuyển cảnh báo thành ngoại lệ, còn `ignore` bỏ qua cảnh báo khớp. Không dùng số lần hiển thị dưới `default` để đếm số lần ứng dụng gọi API cũ. [Python: bộ lọc cảnh báo](https://docs.python.org/3.12/library/warnings.html#the-warnings-filter)

Chính sách chặn trên chỉ nhắm ba category được liệt kê. Nó không tuyên bố rằng mọi `UserWarning`, `ResourceWarning` hoặc cảnh báo khác đều trở thành lỗi. Nếu nhóm muốn chính sách nghiêm hơn cho các category khác, đó phải là quyết định riêng với phạm vi rõ ràng.

Một số điểm phải ghi vào hồ sơ môi trường khi kết quả không như mong đợi:

- Interpreter có thiết lập `PYTHONWARNINGS` hoặc tham số `-W` không?
- pytest đang lấy cấu hình nào, và danh sách bộ lọc có bị ghi đè ở nơi khác không?
- Có mark `filterwarnings` hoặc đoạn mã tự đổi bộ lọc không?
- Kiểm thử có chủ động bắt cảnh báo để kiểm tra hợp đồng API cũ không?

Ở mức interpreter, `-W default` hoặc `PYTHONWARNINGS=default` là cách bật các cảnh báo thường bị ẩn. Không sao chép nguyên regex từ cấu hình pytest sang các trường message/module của `-W`: cách diễn giải những trường đó khác nhau. [Python: tùy chọn `-W`](https://docs.python.org/3.12/using/cmdline.html#cmdoption-W)

## 4. Sản phẩm mẫu: sửa nguyên nhân trong fixture tổng hợp do nhóm sở hữu

### Dữ kiện của tình huống

Nhóm Demo có fixture `modern_demo.fixtures.legacy_labels`. Tất cả tên mô-đun, mã công việc và thiết lập của tình huống đều là giả lập, không phải API của một thư viện ngoài đời.

Fixture có hai cách đặt chế độ xử lý nhãn:

| Thiết lập giả lập | Hành vi được quy định trong tình huống |
| --- | --- |
| `compat_mode = "trim"` | Tên cũ; vẫn xử lý nhãn nhưng phát cảnh báo deprecation |
| `label_mode = "trim"` | Tên mới; cùng hành vi đầu ra, không phát cảnh báo đó |

Hợp đồng `trim` ở đây chỉ bỏ ký tự khoảng trắng U+0020 ở hai đầu chuỗi. Nó giữ nguyên khoảng trắng bên trong và không chuẩn hóa Unicode. Hai tên thiết lập cùng trỏ đến hợp đồng này. Nếu cả hai tên cùng có mặt, tình huống coi đó là cấu hình không hợp lệ; cách sửa không được giữ cả tên cũ lẫn tên mới.

Bản ghi cảnh báo giả lập có đủ các thuộc tính sau:

```text
category: DeprecationWarning
message: legacy label fixture uses compat_mode; use label_mode instead
attributed_module: modern_demo.fixtures.legacy_labels
attributed_line: 24
phase: fixture setup
owner: Nhóm Demo
```

Vị trí quy thuộc nêu trên là dữ kiện của tình huống, không phải kết quả đo từ một lần chạy. Cảnh báo chỉ phản ánh tên cấu hình cũ của fixture. Không có chứng cứ nào trong ca này về thay đổi giao dịch cơ sở dữ liệu, xác thực, phân quyền hoặc dữ liệu người dùng.

### Thay đổi cần làm

Cấu hình cũ của mẫu fixture:

```toml
# Mẫu giả lập trước khi chuyển đổi
[fixture.label_sample]
compat_mode = "trim"
```

Cấu hình sau khi sửa nguyên nhân:

```toml
# Mẫu giả lập sau khi chuyển đổi
[fixture.label_sample]
label_mode = "trim"
```

Thay đổi đúng là cập nhật nơi còn khai báo tên cũ, đồng thời loại bỏ khai báo cũ. Không sửa nơi phát cảnh báo để nó im lặng, không đổi category và không kéo dài vòng đời tên cũ chỉ để giữ một báo cáo đẹp.

Ba đầu ra cần đối chiếu theo hợp đồng đã cho:

| Đầu vào dạng chuỗi | Đầu ra kỳ vọng trước và sau chuyển đổi |
| --- | --- |
| `"  nhãn mẫu  "` | `"nhãn mẫu"` |
| `"Nhãn  Mẫu"` | `"Nhãn  Mẫu"` |
| `""` | `""` |

### Phân tích thiết kế và sản phẩm bàn giao

Ca đầu-cuối ở các mục 4–6 đi từ bản ghi fixture cũ đến cấu hình mới, chính sách cảnh báo và bảng kết quả dự kiến. Sản phẩm bàn giao là mẫu `[fixture.label_sample]` sau chuyển đổi ở trên, một lựa chọn cấu hình pytest phù hợp giai đoạn ở mục 3 hoặc 5, cùng hồ sơ đóng việc. Đây là gói cấu hình và tiêu chí chấp nhận để rà soát tĩnh, không phải kết quả của một lần thực thi.

1. **Đổi tên cấu hình ở nguồn dùng:** Chỉ giữ `label_mode` giúp loại bỏ đường dùng tên cũ; đổi nơi phát cảnh báo chỉ che tín hiệu mà không hiện đại hóa mẫu.
2. **Tách hai loại bằng chứng:** Bảng đầu vào/đầu ra bảo vệ hợp đồng `trim`; việc rà tất cả mẫu hoạt động bảo vệ tính đầy đủ của chuyển đổi. Một trong hai không thể thay thế phần còn lại.
3. **Tách đích cuối với giai đoạn chuyển tiếp:** Ba quy tắc `error` là chính sách đích; dòng `ignore` ở mục 5 chỉ phục vụ mẫu cũ đã được chấp nhận tạm thời. Nhờ đó hồ sơ có thao tác kết thúc cụ thể: xóa ngoại lệ, không chỉ đổi trạng thái công việc.

**Nhánh biên:** Nếu một mẫu có cả `compat_mode` và `label_mode`, coi mẫu đó chưa hợp lệ theo hợp đồng đã cho; không tự chọn tên thắng. Bỏ khai báo cũ rồi rà lại hợp đồng, kể cả chuỗi rỗng và khoảng trắng bên trong. Nếu đầu ra dự kiến bị thay đổi, giữ việc mở để điều tra thay vì sửa kỳ vọng cho khớp cấu hình mới.

Bằng chứng đóng nguyên nhân gồm hai phần độc lập: thiết lập mới giữ ba đầu ra trên, và luồng fixture không còn sử dụng tên cũ nên không phát cảnh báo tương ứng. Chỉ đổi assertion cho chấp nhận một đầu ra khác chưa được chấp thuận sẽ che mất thay đổi hành vi.

Nếu tên cũ nằm trong wrapper của ứng dụng, ưu tiên sửa wrapper một lần thay vì rải ngoại lệ qua từng kiểm thử gọi wrapper. Với phụ thuộc bên ngoài, cần xác minh phiên bản đã sửa, các ràng buộc tương thích và đường nâng cấp phù hợp; đừng biến một hướng dẫn dành cho phiên bản khác thành thao tác thay thế máy móc. Cảnh báo của chính pytest cũng cần tra theo [hướng dẫn deprecations của pytest](https://docs.pytest.org/en/8.4.x/deprecations.html), không mặc định rằng mọi cảnh báo đều do mã ứng dụng.

## 5. Thiết kế ngoại lệ hẹp và có điểm kết thúc

Giả sử tại mốc giả lập **2026-12-17**, nhóm đã xác nhận bản ghi ở mục 4 là vô hại về hành vi, nhưng mẫu fixture cũ còn cần cho một đợt đối chiếu nội bộ. Nhóm sở hữu cả fixture lẫn mẫu dữ liệu và chấp nhận ngoại lệ đến **trước ngày 2026-12-31**. Khoảng thời gian 14 ngày là dữ kiện học tập, không phải khuyến nghị mặc định cho mọi dự án.

Ưu tiên vẫn là chuyển đổi ngay. Ngoại lệ chỉ hợp lý trong tình huống này khi có đủ hồ sơ:

| Mục | Giá trị giả lập |
| --- | --- |
| Mã công việc | `DEPR-LABEL-07` |
| Chủ sở hữu | Nhóm Demo |
| Lý do tạm hoãn | Kết thúc đối chiếu mẫu fixture cũ trong đợt chuyển đổi nội bộ |
| Phạm vi | Đúng message, category và mô-đun fixture đã nêu |
| Mở ngoại lệ | 2026-12-17 |
| Hạn loại bỏ | Trước 2026-12-31 |
| Việc phải làm | Đổi sang `label_mode`, bỏ tên cũ và xóa bộ lọc |
| Tiêu chí đóng | Đầu ra giữ hợp đồng; chính sách nghiêm không cần ngoại lệ này |

### Cấu hình ngoại lệ

Khối sau thay cho khối chính sách nghiêm ở mục 3 trong đúng giai đoạn chuyển tiếp của tình huống:

```toml
[tool.pytest.ini_options]
filterwarnings = [
    "error::DeprecationWarning",
    "error::PendingDeprecationWarning",
    "error::FutureWarning",
    # DEPR-LABEL-07 | owner: Nhom Demo
    # Opened: 2026-12-17 | Remove before: 2026-12-31
    # Replace compat_mode with label_mode, then delete this filter.
    'ignore:^legacy label fixture uses compat_mode; use label_mode instead$:DeprecationWarning:^modern_demo\.fixtures\.legacy_labels$:0',
]
```

Trong danh sách `filterwarnings` của pytest, quy tắc khớp nằm sau có ưu tiên cao hơn. Vì vậy ngoại lệ cụ thể đứng sau quy tắc chặn theo category. Mark trên kiểm thử có thể ưu tiên hơn cấu hình này, nên phải tính cả mark khi đánh giá chính sách thực tế. [pytest: điều khiển và ưu tiên bộ lọc](https://docs.pytest.org/en/8.4.x/how-to/capture-warnings.html#controlling-warnings)

Cách đọc quy tắc ngoại lệ theo năm trường phân cách bằng dấu `:`:

| Trường | Ý nghĩa trong cấu hình mẫu |
| --- | --- |
| `ignore` | Chỉ bỏ qua bản ghi khớp các điều kiện tiếp theo |
| Message có `^` và `$` | Giới hạn toàn thông điệp mẫu, không phân biệt hoa/thường |
| `DeprecationWarning` | Giới hạn category này và các lớp con của nó |
| Module có `^`, `$`, `\.` | Giới hạn đúng tên mô-đun quy thuộc; có phân biệt hoa/thường |
| `0` | Không khóa vào số dòng, tránh phụ thuộc vào việc thêm chú thích trong fixture |

Cấu hình dùng chuỗi TOML nháy đơn để giữ nguyên dấu gạch chéo ngược của regex. Không đổi `\.` thành `.`: dấu chấm chưa escape làm phạm vi khớp rộng hơn tên mô-đun mong muốn. Các trường message/module của bộ lọc warnings có quy tắc khớp riêng; category cũng không phải phép so sánh tên chuỗi đơn thuần. [Python: cấu trúc bộ lọc](https://docs.python.org/3.12/library/warnings.html#the-warnings-filter)

Ngoại lệ này không khóa một dòng duy nhất, nhưng bị ràng buộc bởi mô-đun fixture do nhóm sở hữu, message cụ thể, category và thời hạn quản lý. Không mở thành toàn bộ tiền tố package để làm một cảnh báo mới biến mất. Không thay `stacklevel` chỉ để cảnh báo rơi vào mô-đun đang được bỏ qua.

**Ngày trong comment không tự hết hạn.** pytest không đọc ý nghĩa của `Remove before`. Quy trình dự án phải có người kiểm tra và điều kiện không chấp nhận ngoại lệ đã đến hạn; nếu sau này tự động hóa, cần cơ chế kiểm tra ngày riêng. Bài học chỉ mô tả yêu cầu đó, không tạo hay chạy tác vụ CI.

Tại ngày hết hạn, hai lựa chọn quản lý là hoàn thành chuyển đổi và xóa ngoại lệ, hoặc đánh giá lại rủi ro bằng một quyết định mới có bằng chứng. Không tự sửa ngày trong comment để biến công việc quá hạn thành đúng hạn.

## 6. Đối chiếu kết quả dự kiến, kể cả trường hợp không được bỏ qua

Một bộ lọc hẹp cần được xem xét với cả bản ghi được phép và các bản ghi gần giống nhưng ngoài phạm vi. Các dòng dưới đây là **những ca độc lập để suy luận**, không phải một log của bộ kiểm thử đã chạy.

Giả định chính sách mục 5 đang có hiệu lực, không có bộ lọc ưu tiên cao hơn và không có đoạn mã chủ động bắt cảnh báo:

| Ca | Dữ kiện | Kết quả dự kiến |
| --- | --- | --- |
| A | Đúng message, `DeprecationWarning`, đúng mô-đun fixture | Khớp ngoại lệ; cảnh báo này không chặn ca |
| B | Cùng category và mô-đun nhưng message thêm `; changed behavior` | Không khớp toàn message; chuyển thành ngoại lệ |
| C | Đúng message và category nhưng module là `modern_demo.application.labels` | Không khớp mô-đun; chuyển thành ngoại lệ |
| D | Đúng message và mô-đun nhưng category là `FutureWarning` | Không thuộc ngoại lệ deprecation này; chuyển thành ngoại lệ theo quy tắc riêng |
| E | Dùng `label_mode`, không phát cảnh báo, đầu ra đúng hợp đồng | Không cần ngoại lệ; đủ cơ sở xem xét xóa bộ lọc sau khi mọi mẫu cũ đã được thay |

“Không chặn ca” ở A chỉ mô tả tác động của cảnh báo đó; kiểm thử vẫn có thể thất bại vì assertion hoặc lỗi khác. Cảnh báo ở giai đoạn thiết lập fixture có thể được báo là lỗi setup; không nên hứa một dòng tổng kết `failed` cố định cho mọi vị trí phát cảnh báo.

Ở B, hành động đúng là điều tra thông điệp mới. Việc thêm `.*` ở cuối regex chỉ để ca tiếp tục đi qua sẽ làm mất mục đích giới hạn ngoại lệ. Ở C, không mở rộng module sang toàn bộ `modern_demo` khi chưa có đánh giá riêng. Ở D, không thêm ngoại lệ cho cả `FutureWarning` chỉ vì message trông quen.

Sau khi hoàn thành chuyển đổi, chính sách đích quay về ba quy tắc `error` ở mục 3 và không còn dòng `ignore` cho `DEPR-LABEL-07`. Hồ sơ chỉ được đóng sau khi các mẫu còn hoạt động đều dùng tên mới; một mẫu không được sử dụng trong lần đối chiếu chưa phải bằng chứng rằng tên cũ đã hết đường đi.

### Khi cảnh báo là hợp đồng cần kiểm tra

Một thư viện hoặc lớp tương thích có thể cố ý giữ API cũ trong thời gian hỗ trợ. Khi đó cần kiểm tra hợp đồng cảnh báo, không dùng một bộ lọc im lặng làm bằng chứng. `pytest.warns` kiểm tra có cảnh báo thuộc category kỳ vọng; tham số `match` giới hạn message. `pytest.deprecated_call` dành cho lời gọi cần phát cảnh báo deprecation. [pytest: API kiểm tra cảnh báo](https://docs.pytest.org/en/8.4.x/reference/reference.html#pytest.warns)

Đây là mục tiêu khác với fixture cần chuyển đổi trong bài. Với API cũ còn được hỗ trợ, tiêu chí có thể gồm đầu ra đúng và cảnh báo đúng. Với đường đi mới, tiêu chí là đầu ra đúng mà không phải dùng API cũ. Không suy ra “không có cảnh báo nào xảy ra” chỉ vì phần tổng kết không hiện cảnh báo đã được chủ động bắt.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Dùng `ignore::DeprecationWarning` cho cả dự án | Chỉ lọc theo category nên có thể che nguyên nhân mới ngoài fixture đã đánh giá | Thay bằng ba quy tắc `error`; nếu ngoại lệ còn hợp lệ, chỉ thêm dòng khớp message, category và module ở mục 5 |
| Đặt dòng `ignore` hẹp trước dòng `error` cùng category | Trong danh sách pytest, quy tắc khớp nằm sau thắng; cảnh báo dự kiến được miễn vẫn bị chặn | Đặt ba quy tắc nghiêm trước và ngoại lệ cụ thể sau; đồng thời rà mark có ưu tiên cao hơn |
| Viết regex module `modern_demo.fixtures.legacy_labels` không escape dấu chấm | Dấu `.` khớp ký tự bất kỳ, khiến phạm vi khác tên module thật | Dùng `^modern_demo\.fixtures\.legacy_labels$` trong chuỗi TOML nháy đơn như cấu hình mẫu |
| Thêm `label_mode` nhưng giữ nguyên `compat_mode` | Hai tên cùng tồn tại vi phạm hợp đồng cấu hình, chưa phải chuyển đổi hoàn tất | Thay khai báo cũ bằng khai báo mới, không chép thêm; rà mọi mẫu còn hoạt động |
| Coi comment `Remove before` là cơ chế tự hết hạn | pytest không xử lý ngày trong comment nên ngoại lệ vẫn có thể che cảnh báo quá hạn | Giao Nhóm Demo rà hạn trước 2026-12-31, hoàn tất chuyển đổi và xóa bộ lọc; nếu cần hoãn phải có quyết định mới |
| Đóng việc chỉ vì tổng số warning giảm | `default`, lọc rộng hoặc ít luồng được quan sát đều có thể làm số báo cáo giảm mà nguyên nhân còn nguyên | Đối chiếu hợp đồng đầu ra, các mẫu đang dùng và việc xóa bộ lọc; ghi riêng các đường đi chưa được quan sát |

## Bài thực hành

Chỉ lập bảng, sửa cấu hình trên giấy hoặc viết quyết định bằng văn bản. Không chạy Python, pytest, máy chủ hay CI cho bất kỳ bài nào dưới đây. Bốn bài độc lập, cùng dùng các dữ kiện giả lập đã định nghĩa và tăng dần từ nhận diện đến tổng hợp.

### Bài 1. Phân loại để giao đúng người

Đầu vào là hai bản ghi giả lập: R1 có toàn bộ thuộc tính ở mục 4; R2 cùng category `DeprecationWarning` nhưng message là `application wrapper still uses compat_mode`, module quy thuộc `modern_demo.application.labels` và chủ sở hữu là nhóm ứng dụng. Không có dữ kiện R2 đã được xác nhận vô hại.

Đầu ra: lập hai hàng hồ sơ gồm nguyên nhân cần kiểm tra, chủ sở hữu, quyết định ban đầu và bằng chứng cần bổ sung. Kết luận có được gộp R2 vào ngoại lệ `DEPR-LABEL-07` không.

### Bài 2. Đối chiếu phạm vi khớp

Đầu vào là bốn ca A–D ở mục 6 và chính sách mục 5, không có mark hay bộ lọc ưu tiên cao hơn. Ca B giữ nguyên phần message nối thêm `; changed behavior`; các ca là độc lập.

Đầu ra: lập bảng bốn hàng gồm trường quyết định khớp/không khớp, tác động dự kiến của bộ lọc và hành động tiếp theo. Không mở rộng regex để làm các ca B–D được miễn.

### Bài 3. Sửa cấu hình và xử lý biên

Đầu vào là một mẫu `[fixture.label_sample]` có đồng thời `compat_mode = "trim"` và `label_mode = "trim"`. Ba chuỗi cần đối chiếu là `"  nhãn mẫu  "`, `"Nhãn  Mẫu"` và `""`.

Đầu ra: viết lại toàn bộ bảng TOML của mẫu sao cho hợp lệ; lập ba cặp đầu vào/đầu ra dự kiến; nêu vì sao chưa được đóng việc chỉ với một mẫu này. Không viết hoặc chạy mã xử lý chuỗi.

### Bài 4. Tổng hợp quyết định và thời hạn

Giữ nguyên dữ kiện fixture và thời hạn ở mục 5. Tại buổi rà soát giả lập ngày **2026-12-30**, có bốn đề xuất:

1. Giữ bộ lọc hẹp thêm một ngày mà không cập nhật mẫu cấu hình, vì ba đầu ra vẫn đúng.
2. Đổi `compat_mode` thành `label_mode`, bỏ tên cũ, đối chiếu ba đầu ra và loại bỏ bộ lọc khi không còn mẫu cũ hoạt động.
3. Đổi chính sách thành `ignore::DeprecationWarning` để phụ thuộc và fixture không làm gián đoạn đợt nâng cấp tiếp theo.
4. Giữ mẫu cũ đến 2027-01-15 bằng cách sửa comment về hạn, không lập lại đánh giá.

Hãy trả lời bằng văn bản:

- Đề xuất nào giải quyết nguyên nhân? Những bằng chứng nào còn cần trước khi đóng việc?
- Tại thời điểm bắt đầu ngày 2026-12-31, ngoại lệ cũ còn đáp ứng chính sách đã thống nhất không?
- Nếu bản ghi ở ca C xuất hiện, trường nào làm nó nằm ngoài ngoại lệ?
- Vì sao chỉ đối chiếu số lượng warning trước và sau là chưa đủ?

### Đáp án gợi ý bài thực hành

<details>
<summary>Xem đáp án Bài 1–4</summary>

#### Đáp án Bài 1

| Bản ghi | Nguyên nhân cần kiểm tra | Chủ sở hữu | Quyết định và bằng chứng |
| --- | --- | --- | --- |
| R1 | Mẫu fixture dùng tên cũ `compat_mode` | Nhóm Demo | Ưu tiên đổi tên; chỉ dùng ngoại lệ trong phạm vi và hạn đã cho. Cần mẫu dùng tên mới, đầu ra đúng hợp đồng và rà mọi mẫu hoạt động trước khi đóng |
| R2 | Wrapper ứng dụng còn dùng tên cũ, cần xác định điểm gọi thực tế | Nhóm ứng dụng | Điều tra wrapper và đường gọi, chưa chấp nhận ngoại lệ. Cần bằng chứng hành vi và hướng sửa thuộc phạm vi ứng dụng |

Không gộp R2 vào `DEPR-LABEL-07`: cùng category không đồng nghĩa cùng nguyên nhân, message và module đều khác, còn đánh giá vô hại của R1 không áp dụng cho R2.

#### Đáp án Bài 2

| Ca | Trường quyết định | Tác động dự kiến | Hành động |
| --- | --- | --- | --- |
| A | Cả message, category, module đều khớp | Bỏ qua riêng cảnh báo này | Theo dõi hạn và hoàn thành đổi tên; không coi đây là bằng chứng cả ca thành công |
| B | Message có phần nối thêm nên không khớp dấu `$` | Chuyển cảnh báo thành ngoại lệ | Điều tra thông điệp mới vì nội dung ngoài phạm vi đã duyệt |
| C | Module ứng dụng khác module fixture | Chuyển cảnh báo thành ngoại lệ | Giao chủ sở hữu ứng dụng điều tra; không mở bộ lọc sang toàn package |
| D | `FutureWarning` khác category được miễn | Chuyển cảnh báo thành ngoại lệ theo quy tắc `error` riêng | Phân loại cảnh báo này riêng, không suy ra được miễn từ message giống nhau |

Bảng dùng quy tắc khớp đã cho, không dự báo một chuỗi tổng kết `failed` cố định vì kết quả báo cáo còn phụ thuộc giai đoạn phát cảnh báo.

#### Đáp án Bài 3

```toml
[fixture.label_sample]
label_mode = "trim"
```

Ba cặp dự kiến là `"  nhãn mẫu  "` → `"nhãn mẫu"`, `"Nhãn  Mẫu"` → `"Nhãn  Mẫu"` và `""` → `""`. Chỉ tên cấu hình thay đổi, không được nén khoảng trắng bên trong hoặc đổi hợp đồng chuỗi rỗng. Phải bỏ tên cũ vì giữ cả hai bị coi là cấu hình không hợp lệ. Một mẫu đúng chưa chứng minh các mẫu còn hoạt động đều đã đổi hoặc bộ lọc đã được gỡ; vì thế hồ sơ vẫn cần các bằng chứng đó.

#### Đáp án Bài 4: Tự đối chiếu

- **Đề xuất 2** sửa tên thiết lập cũ. Cần xác nhận các mẫu hoạt động đều đã chuyển, các đầu ra giữ hợp đồng và dòng `ignore` đã được xóa khỏi chính sách đích. Cấu hình mới riêng lẻ chưa chứng minh toàn bộ mẫu đã được cập nhật.
- **Đề xuất 1** chưa sửa nguyên nhân và thời hạn vẫn đến gần. Đầu ra đúng là một phần bằng chứng về hành vi hiện tại, không phải quyền kéo dài ngoại lệ.
- Đến **2026-12-31**, ngoại lệ cũ đã chạm mốc phải loại bỏ. Comment vẫn có thể còn đó và pytest vẫn có thể áp dụng bộ lọc; trách nhiệm quản lý không tự biến mất theo trạng thái công cụ.
- **Đề xuất 3** bỏ giới hạn theo message và module. Nó có thể che cả cảnh báo mới, không liên quan tới fixture vô hại đã được đánh giá.
- **Đề xuất 4** không phải gia hạn được phê duyệt lại. Muốn hoãn tiếp phải có lý do mới, phạm vi, chủ sở hữu và quyết định chấp nhận rõ ràng, thay vì chỉ thay chữ trong comment.
- Ca C khác **mô-đun quy thuộc**, nên không được dùng ngoại lệ của fixture. Số lượng warning thấp hơn có thể do lọc rộng hơn, ít đường đi được quan sát hơn hoặc cảnh báo được chủ động bắt; hồ sơ phải giải thích thay đổi nào thật sự loại bỏ nguyên nhân.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không thể xếp mức độ nghiêm trọng chỉ từ ba tên `DeprecationWarning`, `PendingDeprecationWarning` và `FutureWarning`?
2. `default` khác `always` như thế nào, và khác biệt đó giới hạn cách đọc số bản ghi ra sao?
3. `stacklevel` liên quan thế nào đến việc chọn module cho bộ lọc?
4. Khi nào kiểm tra hợp đồng cảnh báo bằng `pytest.warns` phù hợp hơn bỏ qua cảnh báo?
5. Vì sao cấu hình mẫu chọn chuỗi TOML nháy đơn cho regex có `\.`?
6. Chuyển ba category trong bài sang `error` có biến mọi `UserWarning` thành lỗi không?

<details>
<summary>Xem đáp án câu hỏi tự kiểm tra 1–6</summary>

1. Category phân biệt đối tượng nhận cảnh báo hoặc giai đoạn thông báo, không phải thang nghiêm trọng. Cần đọc hành vi, hướng chuyển đổi và lịch loại bỏ của thành phần tương ứng để đánh giá rủi ro.
2. `default` chỉ báo lần đầu tại mỗi vị trí, còn `always` báo mọi lần. Vì vậy số dòng hiển thị dưới `default` không bằng số lần gọi giao diện cũ và không đo được độ đầy đủ của chuyển đổi.
3. `stacklevel` có thể quy vị trí cảnh báo về người gọi, nên module cần khớp là module thực sự được quy thuộc trong bản ghi. Đoán module chỉ từ tên thư viện phát cảnh báo có thể làm bộ lọc không khớp hoặc lọc nhầm.
4. Khi API cũ vẫn được hỗ trợ và cảnh báo là một phần hợp đồng, cần xác nhận category và message kỳ vọng thay vì che chúng. Fixture đang chuyển sang tên mới có mục tiêu khác: giữ đầu ra đúng và bỏ đường dùng tên cũ.
5. Chuỗi nháy đơn giữ nguyên dấu gạch chéo ngược để regex nhận `\.` là dấu chấm literal. Đổi cách biểu diễn mà không xử lý escape tương ứng có thể làm cấu hình sai cú pháp hoặc rộng phạm vi hơn dự định.
6. Không. Chính sách chỉ nêu `DeprecationWarning`, `PendingDeprecationWarning` và `FutureWarning`; `UserWarning` không thuộc ba nhóm đó. Muốn thay đổi cách xử lý category khác cần một quyết định riêng, không suy ra từ chữ “nghiêm”.

</details>

## Checklist trước khi xuất bản

- [ ] Hồ sơ cảnh báo có category, toàn message đã làm sạch, module quy thuộc, giai đoạn và chủ sở hữu.
- [ ] Phiên bản Python/pytest và các thiết lập `-W`, `PYTHONWARNINGS`, mark liên quan đã được ghi rõ khi áp dụng vào dự án.
- [ ] Chỉ chọn một phương án quan sát, chặn hoặc chuyển tiếp; không ghép các bảng TOML cùng tên thành cấu hình trùng.
- [ ] Mọi mẫu fixture còn hoạt động đã được rà; mẫu đã chuyển chỉ có `label_mode`, không giữ đồng thời tên cũ.
- [ ] Ba đầu ra của hợp đồng `trim`, gồm chuỗi rỗng và khoảng trắng bên trong, vẫn được giữ trong tiêu chí chấp nhận.
- [ ] Nếu còn ngoại lệ, message và module có neo, dấu chấm module được escape và category không bị mở rộng tùy tiện.
- [ ] Thứ tự quy tắc và mark không làm thay đổi phạm vi ngoại lệ ngoài ý định.
- [ ] Các ca gần giống B–D vẫn nằm ngoài ngoại lệ; không thêm `.*` hoặc lọc toàn package để che chúng.
- [ ] `DEPR-LABEL-07` có Nhóm Demo phụ trách, mốc rà hạn trước 2026-12-31 và thao tác xóa bộ lọc; không dựa vào comment tự hết hạn.
- [ ] Hồ sơ tách kết quả suy luận tĩnh khỏi kết quả thực thi; bài này không tuyên bố đã chạy Python, pytest hay CI.

## Tổng kết

Mục tiêu cuối cùng là một chính sách có thể giải thích: biết cảnh báo nào đang được chặn, ngoại lệ nào còn tồn tại, ai chịu trách nhiệm và khi nào ngoại lệ phải biến mất. Giữ đầu ra ứng dụng đúng và loại bỏ nguyên nhân dùng giao diện cũ mới là kết quả của hiện đại hóa.

## Tài liệu tham khảo

- [Python 3.12: `warnings`](https://docs.python.org/3.12/library/warnings.html): category, quy tắc khớp và vị trí quy thuộc cảnh báo.
- [PEP 565](https://peps.python.org/pep-0565/): lý do cần quan sát deprecation trong quá trình phát triển.
- [Python 3.12: tùy chọn `-W`](https://docs.python.org/3.12/using/cmdline.html#cmdoption-W): thiết lập cảnh báo ở mức interpreter.
- [pytest 8.4: capture warnings](https://docs.pytest.org/en/8.4.x/how-to/capture-warnings.html): cấu hình pytest và ưu tiên bộ lọc.
- [pytest 8.4: `pytest.warns`](https://docs.pytest.org/en/8.4.x/reference/reference.html#pytest.warns): kiểm tra hợp đồng cảnh báo.
- [pytest 8.4: deprecations và removals](https://docs.pytest.org/en/8.4.x/deprecations.html): tra hướng chuyển đổi khi nguyên nhân nằm ở API của pytest.
