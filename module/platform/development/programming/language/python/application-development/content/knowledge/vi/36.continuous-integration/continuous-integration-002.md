# Ma trận kiểm thử theo phiên bản Python và hệ điều hành được hỗ trợ

> **Trọng tâm bài học:** Thiết kế ma trận từ hợp đồng hỗ trợ Python và hệ điều hành, rồi đối chiếu từng ô với hồ sơ kết quả tương ứng. **Nguyên tắc cốt lõi:** Chỉ chấp nhận toàn ma trận khi mọi ô bắt buộc có đủ bằng chứng hợp lệ; thất bại, bỏ qua và chưa hoàn tất phải được giữ đúng bản chất, không loại khỏi mẫu số để làm đẹp báo cáo.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt phiên bản Python còn được Python duy trì với môi trường mà ứng dụng cam kết hỗ trợ.
- Biểu diễn tích các chiều Python và hệ điều hành thành các ô kiểm thử có định danh ổn định.
- Phân biệt bỏ một ô khỏi phạm vi với bỏ qua một ca kiểm thử trong ô đó.
- Đọc đúng kết quả thành công, thất bại, bỏ qua, chưa hoàn tất và lỗi đã biết.
- Chỉ chấp nhận ma trận khi đủ bằng chứng cho mọi ô bắt buộc, đồng thời giữ rõ giới hạn của bằng chứng.

Một bộ kiểm thử đạt trên máy của người phát triển chỉ cung cấp bằng chứng cho môi trường đó. Khi ứng dụng Python được dùng qua dòng lệnh hoặc có các lớp xử lý phục vụ API, thay đổi phiên bản trình thông dịch, hệ điều hành hay phụ thuộc có thể làm lộ ra hành vi khác. Ma trận kiểm thử giúp nhóm biến lời hứa hỗ trợ thành danh sách môi trường phải được kiểm chứng, thay vì suy rộng từ một kết quả thuận lợi.

Bài này thuộc phần **Tích hợp liên tục** của nội dung phát triển ứng dụng Python. Trọng tâm là thiết kế ma trận, đọc hồ sơ kết quả và đặt điều kiện chấp nhận trung thực. Tất cả dự án, mã hồ sơ và số liệu bên dưới là dữ liệu học tập do nhóm giả định sở hữu. Các khối YAML chỉ là bản ghi để đọc ngoại tuyến, không phải cấu hình của một nền tảng CI. Không tạo workflow, không khởi động runner, không cài phụ thuộc, không chạy kiểm thử, không mở dịch vụ và không dùng thông tin xác thực trong bài.

## 1. Bắt đầu từ hợp đồng hỗ trợ, không bắt đầu từ danh sách máy

### Ba câu hỏi khác nhau

| Câu hỏi | Nguồn trả lời | Điều không được suy diễn |
| --- | --- | --- |
| Nhánh Python này còn được duy trì không? | Chính sách vòng đời của Python | Còn được duy trì không có nghĩa mọi ứng dụng đều hỗ trợ |
| Ứng dụng tuyên bố hỗ trợ môi trường nào? | Chính sách hỗ trợ của dự án, metadata và tài liệu phát hành | Một dòng mô tả không chứng minh đã kiểm thử |
| Lần đánh giá này kiểm chứng được gì? | Danh sách ô dự kiến và hồ sơ kết quả cùng phiên bản mã | Một ô đạt không thay thế cho các ô còn thiếu |

Python Developer's Guide công bố trạng thái từng nhánh và lịch vòng đời; các mốc dự kiến có thể điều chỉnh. Khi lập chính sách thật, đối chiếu bảng hiện hành thay vì cố định một danh sách “Python mới nhất” trong tài liệu lâu dài. Việc chọn 3.12 và 3.13 trong ví dụ dưới đây là **quyết định giả định của ứng dụng**, không phải tuyên bố chúng là hai nhánh mới nhất hay toàn bộ các nhánh còn được hỗ trợ. [Nguồn: trạng thái các phiên bản Python](https://devguide.python.org/versions/).

### Hợp đồng mẫu để tính ma trận

Giả sử nhóm sở hữu ứng dụng nội bộ **Sổ việc**, gồm phần xử lý dữ liệu thuần Python và giao diện dòng lệnh. Phần lõi cũng có thể được tái sử dụng trong lớp xử lý yêu cầu của một ứng dụng web. Chính sách mẫu `support-A` quy định:

| Chiều | Giá trị trong phạm vi cam kết mẫu |
| --- | --- |
| Trình thông dịch | CPython, không bao gồm các cách triển khai Python khác |
| Nhánh Python | 3.12 và 3.13 |
| Hồ sơ Linux | Ubuntu 24.04, x86-64 |
| Hồ sơ Windows | Windows 11, x86-64 |
| Hồ sơ macOS | macOS 14, x86-64 |
| Phạm vi chức năng | Lõi xử lý, hợp đồng đầu vào/đầu ra CLI và thao tác tệp mẫu thuộc dự án |
| Ngoài phạm vi | Kiến trúc khác, bản hệ điều hành khác, cơ sở dữ liệu thật, API từ xa, máy chủ WSGI/ASGI đang hoạt động |

Đây là hợp đồng tình huống, không phải khuyến nghị vòng đời cho các hệ điều hành đã nêu và cũng không xác nhận máy CI nào cung cấp các tổ hợp đó. Mỗi hồ sơ thật còn phải có phiên bản cập nhật hệ điều hành, kiến trúc, biến thể trình thông dịch và điều kiện phụ thuộc cụ thể. Tên “Linux” chung chung không đại diện cho mọi bản phân phối Linux; một máy macOS x86-64 không đại diện cho macOS ARM64.

Chính sách mẫu lựa chọn bản vá được nhóm phê duyệt cho từng nhánh ở mỗi đợt đánh giá. Điều đó **không** tuyên bố mọi bản vá lịch sử trong nhánh đều đã được kiểm thử. Bản kế hoạch có thể dùng `3.12`; hồ sơ thực tế phải ghi `3.12.<bản vá cụ thể>` đã quan sát. Không điền giả một số bản vá để làm hồ sơ có vẻ đầy đủ.

### Liên hệ với metadata đóng gói

Trong metadata Python, `requires-python` giới hạn phiên bản Python mà công cụ cài đặt xét; classifiers dùng để mô tả, tìm kiếm và phân loại, không thay thế ràng buộc cài đặt. Chẳng hạn, mảnh metadata minh họa `requires-python = ">=3.12"` có cận dưới 3.12 nhưng **không** có nghĩa “chỉ 3.12 và 3.13”. Không có kết quả cho nhánh khác thì phải ghi “chưa được kiểm chứng”, không tự nhận đã đạt. Cũng không nên tự thêm cận trên chỉ vì thiếu một ô kiểm thử; thay đổi phạm vi cài đặt là một quyết định tương thích riêng cần được xem xét. [Nguồn: hướng dẫn metadata dự án của PyPA](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/#requires-python).

Metadata, tuyên bố hỗ trợ và danh sách ô bắt buộc cần được đối chiếu định kỳ. Nếu chúng không khớp, ghi rõ chênh lệch và người chịu trách nhiệm giải quyết, thay vì âm thầm dùng một nguồn để che nguồn còn lại.

## 2. Từ hai chiều thành sáu ô bắt buộc

Đặt:

- `P = {3.12, 3.13}` là tập nhánh Python.
- `O = {linux-u24-x64, windows-11-x64, macos-14-x64}` là tập hồ sơ hệ điều hành.
- `M = P × O` là tích Descartes, tức mọi cặp có một phần tử từ mỗi tập.

Với hợp đồng mẫu, số ô bắt buộc là:

```text
|M| = |P| × |O| = 2 × 3 = 6
```

| ID ô | Python | Hồ sơ hệ điều hành | Vai trò |
| --- | --- | --- | --- |
| L312 | 3.12 | linux-u24-x64 | Bắt buộc |
| L313 | 3.13 | linux-u24-x64 | Bắt buộc |
| W312 | 3.12 | windows-11-x64 | Bắt buộc |
| W313 | 3.13 | windows-11-x64 | Bắt buộc |
| M312 | 3.12 | macos-14-x64 | Bắt buộc |
| M313 | 3.13 | macos-14-x64 | Bắt buộc |

Một ô là **một điều kiện môi trường**, không phải một ca kiểm thử. Trong một ô có thể có nhiều ca; cùng một ca được đánh giá trên nhiều ô sẽ tạo ra nhiều quan sát về khả năng tương thích.

Không nhầm ma trận này với việc tham số hóa dữ liệu kiểm thử. Bộ đầu vào gồm tên có dấu, chuỗi rỗng và tên chứa khoảng trắng là một chiều dữ liệu bên trong bộ ca. Nó không thay thế chiều hệ điều hành hay trình thông dịch.

### Sơ đồ đối chiếu phạm vi và quyết định

Sơ đồ mô tả cách đọc hồ sơ trên giấy, không kích hoạt bất kỳ tác vụ CI nào. Nhánh thiếu bằng chứng và nhánh có hành vi chưa đạt đều giữ nguyên tập ô đã cam kết.

```mermaid
flowchart TD
    A["Hợp đồng hỗ trợ"] --> B["Lập tích Python và hệ điều hành"]
    B --> C["Đối chiếu hồ sơ cùng phiên bản mã và bộ ca"]
    C --> D{"Đủ hồ sơ hợp lệ cho mọi ô bắt buộc?"}
    D -- "Không" --> E["Ghi rõ ô thiếu hoặc chưa hoàn tất"]
    D -- "Có" --> F{"Có ca bắt buộc chưa đạt hoặc ngoại lệ chưa hợp lệ?"}
    F -- "Có" --> G["Giữ thất bại và lý do chưa đạt"]
    F -- "Không" --> H["Chấp nhận trong phạm vi đã định"]
    E --> I["Báo toàn ma trận bị chặn"]
    G --> I
```

### Không được suy từ các đường biên ra toàn bộ bảng

Kiểm tra Python thấp nhất trên Windows và Python cao nhất trên Linux chỉ tạo hai cặp. Nó không chứng minh Python thấp nhất trên Linux, Python cao nhất trên Windows hoặc bất kỳ cặp macOS nào. Các lỗi do tương tác giữa phụ thuộc, nền tảng và phiên bản có thể chỉ xuất hiện ở một cặp bị bỏ sót.

Với một ma trận nhỏ chỉ có sáu ô, giữ đủ sáu ô thường dễ kiểm toán hơn thiết kế giảm tổ hợp. Với ma trận lớn, có thể chọn một tập phản hồi nhanh, nhưng phải gọi đúng tên là **tập con**, không gọi nó là toàn bộ phạm vi đã kiểm chứng.

## 3. Kế hoạch ngoại tuyến có thể đọc và kiểm toán

Khối dưới đây dùng lược đồ riêng của bài học. Các trường không có tác dụng điều khiển công cụ CI; không đưa nó vào vị trí cấu hình workflow. Nó chỉ giúp người đọc thấy đâu là cam kết, đâu là điều kiện chưa thu thập bằng chứng.

```yaml
document_kind: offline-matrix-plan
schema_version: "1"
project_id: so-viec-sample
policy_id: support-A
implementation: CPython
python_branches: ["3.12", "3.13"]
os_profiles:
  - id: linux-u24-x64
    family: Linux
    release: "Ubuntu 24.04"
    architecture: x86-64
  - id: windows-11-x64
    family: Windows
    release: "Windows 11"
    architecture: x86-64
  - id: macos-14-x64
    family: macOS
    release: "macOS 14"
    architecture: x86-64
required_product:
  dimensions: [python_branches, os_profiles]
  expected_cells: 6
  suite_id: core-plus-posix-v1
  dependency_profile_id: approved-set-A
  excluded_cells: []
per_cell_inventory:
  common_cases: 24
  posix_specific_cases: 1
permitted_not_applicable:
  - case_id: file-mode-posix
    os_profile: windows-11-x64
    reason: "Ca chỉ đánh giá hợp đồng quyền tệp POSIX, không áp dụng cho Windows"
    owner_role: runtime-maintainer
    review_point: next-support-policy-review
additional_observations:
  - cell_id: A313
    python_branch: "3.13"
    os_release: "macOS 14"
    architecture: arm64
    role: informational
```

### Những chi tiết cần chú ý

- Chuỗi phiên bản được đặt trong dấu nháy. `3.10` là nhãn phiên bản, không phải số thập phân để rút gọn thành `3.1`.
- `expected_cells: 6` là số ô bắt buộc, không tính quan sát bổ sung `A313`.
- `approved-set-A` là mã dữ liệu phụ thuộc giả định, không phải tên gói để cài đặt. Trong hồ sơ thật, mã này cần dẫn tới nội dung phụ thuộc đã được duyệt và có thể đối chiếu.
- Mỗi ô dùng cùng một hợp đồng bộ ca. Sự khác biệt theo khả năng nền tảng phải được mô tả, không được tùy tiện bỏ cả nhóm ca khi gặp lỗi.
- Ca `file-mode-posix` vẫn nằm trong danh mục 25 ca của mỗi ô. Trên Windows nó có thể được ghi không áp dụng theo quy tắc đã xác định, nên số ca bỏ qua không bị giấu khỏi thống kê.
- Quan sát ARM64 có thể phát hiện vấn đề mới nhưng chưa mở rộng cam kết x86-64. Ngược lại, kết quả tốt trên ARM64 không bù cho một ô x86-64 còn thiếu.

### Thêm và loại tổ hợp phải có ngữ nghĩa rõ

Trong bản kế hoạch này, quy ước là:

```text
tập đánh giá = (tích các chiều − các tổ hợp ngoài phạm vi đã duyệt)
              ∪ các quan sát bổ sung có định danh riêng
```

Đây là quy tắc tập hợp của bài học, không phải mô tả cú pháp `include` hoặc `exclude` của một nhà cung cấp. Khi chuyển thiết kế sang một công cụ cụ thể, cần đọc tài liệu của công cụ đó vì cách mở rộng ma trận có thể khác.

Nếu xóa W312 vì nó đang lỗi, bảng còn năm ô nhưng hợp đồng vẫn có sáu ô. Đó là **thiếu bằng chứng cho môi trường được hỗ trợ**, không phải một tối ưu hợp lệ. Loại một tổ hợp chỉ hợp lý khi tổ hợp đó thật sự ngoài phạm vi, có lý do được xem xét và chính sách hỗ trợ được cập nhật nhất quán. Không biến lỗi hồi quy thành lý do “không hỗ trợ” ngay trong bản tổng hợp kết quả.

## 4. Nội dung cần được kiểm chứng bên trong từng ô

Mục tiêu không phải lặp lại mọi việc trên mọi môi trường, mà là lặp lại những hợp đồng có thể thay đổi theo các chiều đã chọn.

| Nhóm ca trong ứng dụng Python | Đặc tính cần mô tả | Giới hạn cần ghi |
| --- | --- | --- |
| Lõi xử lý dữ liệu | Cùng đầu vào mẫu cho cùng đầu ra và cùng quy tắc lỗi | Không đại diện cho dữ liệu sản xuất chưa có trong bộ mẫu |
| Giao diện dòng lệnh | Hợp đồng tham số, nội dung đầu ra, mã kết thúc theo đặc tả ứng dụng | Không suy ra mọi terminal đều hiển thị giống nhau |
| Tệp và đường dẫn | Tên có dấu, khoảng trắng, đường dẫn tương đối, cấu trúc dữ liệu tệp | Không mặc định mọi hệ thống tệp có cùng khả năng |
| Đóng gói và phụ thuộc | Metadata nhất quán, tập phụ thuộc phù hợp với từng hồ sơ | Một lần import đạt không chứng minh mọi chức năng tương thích |
| Lớp xử lý yêu cầu hoặc tác vụ nền | Logic thuần, biến đổi dữ liệu, xử lý lỗi với dữ liệu mẫu trong bộ nhớ | Không chứng minh kết nối API, broker, cơ sở dữ liệu hoặc máy chủ thật |

Ở bài này chỉ thiết kế và đọc hồ sơ, không thực hiện các thao tác ở bảng. Nếu hệ thống ứng dụng thật có phần tích hợp cơ sở dữ liệu hay triển khai WSGI/ASGI, bằng chứng cho các phần đó thuộc phạm vi đánh giá riêng. Hồ sơ lõi ngoại tuyến không được dùng để quảng bá rằng tích hợp thật đã đạt.

### Khác biệt nền tảng phải gắn với hành vi ứng dụng

Đường dẫn là một ví dụ dễ gặp. Tài liệu `pathlib` của Python 3.13 phân biệt đường dẫn thuần tính toán với đường dẫn cụ thể có thao tác hệ thống tệp. `PureWindowsPath` hỗ trợ diễn giải đường dẫn Windows ngay cả khi không ở Windows, nhưng điều đó không cung cấp bằng chứng về thao tác tệp thực tế trên Windows. [Nguồn: tài liệu pathlib của Python 3.13](https://docs.python.org/3.13/library/pathlib.html).

Vì vậy, nên tách hai loại yêu cầu trong thiết kế:

1. **Quy tắc diễn giải**: ứng dụng tách tên tệp hoặc ghép thành phần đường dẫn đúng theo đặc tả.
2. **Hành vi môi trường**: ứng dụng xử lý thao tác tệp và lỗi hệ điều hành đúng trên từng hồ sơ cam kết.

Tương tự, không giả định phân biệt chữ hoa/thường, dấu xuống dòng, encoding mặc định hoặc khả năng quyền tệp chỉ từ tên hệ điều hành. Ghi điều kiện liên quan trong hồ sơ. Nếu sản phẩm cam kết UTF-8 thì ca mẫu cần đánh giá hợp đồng UTF-8, không dựa vào tình cờ máy người phát triển có mặc định phù hợp.

## 5. Giữ ổn định những chiều không chủ ý thay đổi

Nếu mục tiêu là so sánh Python và hệ điều hành mà mỗi ô lại dùng bộ ca, mã nguồn hoặc phụ thuộc khác nhau không có chủ đích, kết quả sẽ khó giải thích. Một sai khác có thể đến từ nhiều nguồn cùng lúc.

Mỗi hồ sơ đánh giá thật nên có ít nhất:

| Thông tin | Vì sao cần |
| --- | --- |
| Phiên bản chính sách và ID ô | Đối chiếu với đúng tập ô dự kiến |
| Phiên bản mã nguồn | Không ghép kết quả từ hai thay đổi khác nhau |
| Phiên bản bộ ca và tập đầu vào | Biết các ô có đánh giá cùng hợp đồng hay không |
| Cách triển khai Python, bản vá và biến thể cụ thể | Không chỉ biết nhãn nhánh chung |
| Hệ điều hành, bản cập nhật và kiến trúc | Phân biệt các máy có cùng tên hệ điều hành |
| Công cụ kiểm thử và các phần mở rộng liên quan | Giải thích khác biệt trong thu thập hoặc phân loại ca |
| Bộ phụ thuộc đã phân giải và nguồn dữ liệu được duyệt | Phân biệt lỗi ứng dụng với thay đổi phụ thuộc |
| Kết quả, lý do bỏ qua, lỗi thiết lập và liên kết hồ sơ | Cho phép người khác kiểm toán kết luận |

Không ép mọi hệ điều hành dùng một tệp khóa không có khả năng biểu diễn các phụ thuộc riêng theo nền tảng. Mục tiêu là chính sách phân giải có kiểm soát và nội dung được ghi lại, không phải tính giống hệt hình thức của tệp. Nếu thêm chiều phụ thuộc “tối thiểu” và “được phê duyệt hiện tại” cho cả sáu ô, số ô có thể tăng thành `2 × 3 × 2 = 12`. Khi đó cần định nghĩa lại tập bắt buộc, không âm thầm gộp hai cấu hình thành một kết quả.

Một cache, nếu có trong hệ thống thật, là cách tiết kiệm công việc chứ không phải bằng chứng tương thích. Không được xem nhãn cache hoặc một kết quả cũ là kết quả của phiên bản mã đang xét. Bài này không cấu hình hay sử dụng cache.

## 6. Chính sách trung thực với ca bỏ qua và thất bại

### Phân biệt dữ kiện của công cụ và quyết định của dự án

Công cụ kiểm thử báo điều gì đã xảy ra với các ca. Chính sách dự án quyết định bằng chứng đó có đủ cho hợp đồng hỗ trợ hay không. Hai lớp không được nhập làm một.

Với ngữ nghĩa pytest 8.3 được dùng để tham chiếu ở đây: `SKIP` là không thực hiện ca theo điều kiện; `XFAIL` là kết quả lỗi đã được dự kiến; `XPASS` là ca dự kiến lỗi nhưng lại đạt. Theo mặc định, XFAIL và XPASS không làm cả bộ thất bại; `strict=True` khiến XPASS làm bộ thất bại để buộc xem xét lại kỳ vọng. Không được đổi bất kỳ trạng thái nào trong ba loại này thành “đã đạt ca”. [Nguồn: skip và xfail trong pytest 8.3](https://docs.pytest.org/en/8.3.x/how-to/skipping.html).

Bài học áp dụng chính sách riêng sau, chặt hơn việc chỉ nhìn màu kết quả chung:

| Quan sát | Cách ghi trung thực | Quyết định với ô bắt buộc |
| --- | --- | --- |
| Mọi ca áp dụng đều đạt | Giữ số ca đạt và các ca không áp dụng nếu có | Chấp nhận nếu hồ sơ đầy đủ |
| Một ca thất bại ngoài dự kiến | Giữ ID ca, sai khác và môi trường | Từ chối, không đổi thành bỏ qua |
| Lỗi chuẩn bị hoặc lỗi thu thập ca | Ghi giai đoạn lỗi; không bịa kết quả ca | Chưa đủ bằng chứng, chặn chấp nhận |
| Ca không áp dụng đúng chính sách | Ghi rõ khả năng thiếu và quy tắc tương ứng | Có thể chấp nhận, nhưng vẫn công khai số ca bỏ qua |
| Ca bắt buộc bị bỏ qua do thiếu phụ thuộc | Ghi nguyên nhân thiếu điều kiện | Chưa đủ bằng chứng, không gọi là đạt |
| Lỗi đã biết ở hành vi vẫn thuộc cam kết | Giữ vấn đề mở và ảnh hưởng | Chặn tuyên bố hỗ trợ đầy đủ, dù được đánh dấu XFAIL |
| XPASS | Ghi kỳ vọng không còn khớp | Cần xem xét và cập nhật kỳ vọng trước khi chấp nhận |
| Ô bị hủy, chưa bắt đầu hoặc không có hồ sơ | Ghi trạng thái còn thiếu | Không được tính là ô đạt |

Quy tắc “không áp dụng” khác với “lỗi được tạm chấp nhận”. Ca quyền tệp POSIX trên Windows thuộc loại đầu vì nó không phải hành vi Windows đã cam kết. Một lỗi đọc tệp UTF-8 trên Windows thuộc loại sau nếu ứng dụng cam kết đọc UTF-8 trên Windows. Chỉ đổi tên hai loại này cũng có thể làm báo cáo sai lệch.

Mỗi ngoại lệ cần đủ: ID ca hoặc tổ hợp, lý do có thể kiểm tra, phạm vi chính xác, vai trò chịu trách nhiệm và mốc xem xét lại. Ngoại lệ mới xuất hiện phải được rà soát. Không tự mở rộng một ngoại lệ từ một ca trên một hồ sơ sang toàn bộ hệ điều hành.

### Mã kết thúc không đủ để chứng minh độ đầy đủ

pytest 8.3 phân biệt mã 0 cho kết quả thành công theo công cụ, 1 cho ca thất bại và 5 cho không thu thập được ca; các mã 2, 3, 4 biểu thị gián đoạn, lỗi nội bộ hoặc cách sử dụng không hợp lệ. Không đổi một mã lỗi thành thành công trong bản tổng hợp. [Nguồn: mã kết thúc của pytest 8.3](https://docs.pytest.org/en/8.3.x/reference/exit-codes.html).

Ngay cả khi công cụ báo thành công, người đọc vẫn cần biết bao nhiêu ca được áp dụng, bao nhiêu ca thực sự đạt và có ca bắt buộc nào bị bỏ qua không. Một ô chỉ thu thập được một phần bộ ca hoặc có toàn bộ ca bị bỏ qua không chứng minh tương thích. Với bộ ca mẫu cố định của bài, số lượng dự kiến còn giúp phát hiện thay đổi phạm vi, nhưng đếm đủ 25 tên ca cũng chưa chứng minh nội dung từng ca có chất lượng.

## 7. Sản phẩm mẫu: Đọc một hồ sơ mô phỏng hoàn chỉnh

Trong đợt mô phỏng `review-A`, mỗi ô có danh mục 25 ca: 24 ca chung và 1 ca POSIX. Các ID mã nguồn, phụ thuộc và bộ ca ở đây là nhãn dữ liệu học tập, không tham chiếu tới lần thực thi thật.

| Ô | Trạng thái hồ sơ mô phỏng | Đạt | Thất bại | Bỏ qua | Kết luận theo chính sách |
| --- | --- | ---: | ---: | ---: | --- |
| L312 | Đã hoàn tất dữ liệu | 25 | 0 | 0 | Chấp nhận |
| L313 | Đã hoàn tất dữ liệu | 24 | 1 | 0 | Từ chối |
| W312 | Đã hoàn tất dữ liệu | 24 | 0 | 1 | Chấp nhận, 1 ca POSIX không áp dụng |
| W313 | Đã hoàn tất dữ liệu | 24 | 0 | 1 | Chấp nhận, 1 ca POSIX không áp dụng |
| M312 | Đã hoàn tất dữ liệu | 25 | 0 | 0 | Chấp nhận |
| M313 | Bị hủy trước khi có kết quả | Chưa biết | Chưa biết | Chưa biết | Chưa đủ bằng chứng |

Kết quả tổng hợp đúng là:

- Sáu ô bắt buộc: bốn ô được chấp nhận, một ô bị từ chối, một ô chưa đủ bằng chứng.
- Trong năm ô có số liệu hoàn tất: 122 lượt ca đạt, 1 lượt ca thất bại, 2 lượt ca bỏ qua; tổng cộng 125 lượt ca được phân loại.
- Các số trên là **lượt quan sát trên nhiều môi trường**, không phải 125 ca nghiệp vụ khác nhau, không phải phần trăm bao phủ mã nguồn.
- Không gán ba số 0 cho M313. Chưa biết không đồng nghĩa không có lỗi.
- Kết luận toàn ma trận: **bị chặn**, chưa đủ cơ sở chấp nhận phạm vi hỗ trợ của phiên bản mã mẫu.

Không được viết “tất cả các ô đã hoàn tất đều xanh” vì L313 thất bại. Cũng không được bỏ L313 và M313 khỏi mẫu số rồi báo “4/4 đạt”. Mẫu số được quyết định từ kế hoạch trước khi xem kết quả.

### Bản ghi một ô có ca không áp dụng

Đây là một cách trình bày dữ liệu của W312. Giá trị `null` được cố ý giữ lại vì bài không thu thập môi trường thực tế; các số đếm là dữ liệu mô phỏng đã cho, không phải đầu ra công cụ.

```yaml
document_kind: simulated-cell-record
review_id: review-A
cell_id: W312
policy_id: support-A
source_revision: fixture-revision-A
suite_id: core-plus-posix-v1
dependency_profile_id: approved-set-A
planned_environment:
  implementation: CPython
  python_branch: "3.12"
  os_profile: windows-11-x64
observed_environment:
  python_patch: null
  os_build: null
  test_tool_version: null
execution_performed: false
fixture_counts:
  inventory: 25
  passed: 24
  failed: 0
  skipped: 1
  xfailed: 0
  xpassed: 0
skip_details:
  - case_id: file-mode-posix
    classification: not-applicable
    policy_reference: support-A/posix-capability
    reason: "Không áp dụng hợp đồng quyền tệp POSIX cho hồ sơ Windows"
fixture_policy_decision: accepted
production_evidence: false
```

`fixture_policy_decision: accepted` nghĩa là bản ghi **giả định** thỏa quy tắc của bài toán. Nó không phải chứng nhận ứng dụng thật hỗ trợ Windows. Trong hồ sơ thực tế, thông tin quan sát còn trống sẽ làm thiếu bằng chứng; nhãn mô phỏng không được xóa để biến dữ liệu mẫu thành kết quả CI.

### Tổng hợp theo tập ô, không theo danh sách trả về tình cờ

Có thể rà soát bằng thuật toán trên giấy sau:

```text
1. Lấy đúng tập sáu ID bắt buộc từ support-A.
2. Với mỗi ID, tìm hồ sơ cùng phiên bản mã, bộ ca và chính sách.
3. Nếu không có, trùng mâu thuẫn hoặc thiếu dữ kiện cần thiết: đánh dấu chưa đủ.
4. Nếu có thất bại, lỗi hoặc vi phạm chính sách ngoại lệ: đánh dấu không chấp nhận.
5. Nếu đủ dữ kiện và mọi hành vi áp dụng đều đạt: chấp nhận ô.
6. Chỉ chấp nhận toàn ma trận khi cả sáu ô được chấp nhận.
7. Báo riêng kết quả quan sát bổ sung, không dùng chúng để thay ô bắt buộc.
```

Trong một hồ sơ thật có đánh giá lại sau sửa lỗi, giữ cả kết quả trước và sau cùng với phiên bản mã tương ứng. Không lấy L313 của mã mới ghép với năm ô của mã cũ rồi gọi đó là một ma trận đầy đủ cho mã mới. Nếu chính sách cho phép tái sử dụng bằng chứng cũ trong một số tình huống, chính sách phải nói rõ căn cứ và giới hạn, không quyết định tùy hứng sau khi nhìn thấy lỗi.

### Sản phẩm quyết định đầu-cuối và phân tích thiết kế

Đầu vào của tình huống là kế hoạch `support-A` ở mục 3 và sáu dòng dữ liệu `review-A` ở trên. Sau khi đối chiếu ID ô, quy tắc không áp dụng và số đếm, người rà soát tạo bản ghi kết luận hoàn chỉnh dưới đây. Đây vẫn chỉ là dữ liệu học tập được soạn để đọc ngoại tuyến; không có lần thực thi nào diễn ra.

```yaml
document_kind: simulated-matrix-decision
review_id: review-A
policy_id: support-A
source_revision: fixture-revision-A
suite_id: core-plus-posix-v1
dependency_profile_id: approved-set-A
expected_cell_ids: [L312, L313, W312, W313, M312, M313]
fixture_cell_decisions:
  accepted: [L312, W312, W313, M312]
  rejected: [L313]
  incomplete: [M313]
known_fixture_counts:
  cells_with_classified_counts: 5
  passed: 122
  failed: 1
  skipped: 2
  classified_total: 125
unobserved_cell_ids: [M313]
fixture_matrix_decision: blocked
reason_codes: [unexpected-failure, cancelled-cell]
execution_performed: false
production_evidence: false
```

Ba quyết định thiết kế cần giữ khi đọc hoặc soạn hồ sơ:

1. **Phân hoạch theo tập dự kiến:** Ba nhóm chấp nhận, từ chối và chưa đủ bằng chứng bao phủ đúng sáu ID, không trùng nhau. Nhờ đó một dòng bị hủy không thể biến mất khỏi kết luận.
2. **Tổng hợp dữ kiện đã biết:** Chỉ năm ô có số đếm đóng góp vào `classified_total`. M313 ở `unobserved_cell_ids` chứ không đóng góp ba số 0; 125 không bị diễn giải thành số ca đã quan sát của cả sáu ô.
3. **Gắn kết luận với cùng nguồn:** Phiên bản mã, bộ ca, chính sách và hồ sơ phụ thuộc được ghi ngay trong kết luận. Điều này ngăn việc ghép một kết quả thuận lợi của mã khác để thay L313 đang lỗi.

**Nhánh biên:** Nếu nhận thêm một bản ghi M313 có số đếm nhưng không có cùng `source_revision`, không thay dòng chưa hoàn tất bằng bản ghi đó. Giữ M313 là chưa đủ bằng chứng cho `fixture-revision-A`, ghi rõ sai khác nguồn; kết luận vẫn bị chặn ngay cả khi bản ghi không khớp tuyên bố tất cả ca đều đạt. Nếu hai bản ghi cùng ID và cùng nguồn mâu thuẫn, cần làm rõ mâu thuẫn trước khi chấp nhận, không tùy chọn bản thuận lợi hơn.

## 8. Cân bằng phản hồi nhanh và độ bao phủ môi trường

Ma trận đầy đủ có chi phí. Tuy nhiên, cắt bớt ô không làm biến mất trách nhiệm kiểm chứng.

Một thiết kế hợp lý có thể phân biệt hai tầng trong kế hoạch:

| Tầng | Ví dụ tập ô | Cách mô tả kết quả |
| --- | --- | --- |
| Phản hồi sớm | L312, L313, W313 | Tín hiệu ban đầu của 3/6 ô |
| Đánh giá đầy đủ | Cả sáu ô của support-A | Bằng chứng cho phạm vi hỗ trợ, nếu mọi điều kiện đạt |

Nếu tầng phản hồi sớm đạt, chỉ nói tầng đó đạt. Trước khi chấp nhận thay đổi theo chính sách đầy đủ, vẫn cần kết quả những ô còn lại. Việc hoãn một ô sang tầng khác không được làm ô đó biến mất khỏi điều kiện chấp nhận cuối.

Hai quyết định thường bị nhầm:

- **Dừng các ô còn lại khi một ô lỗi** có thể tiết kiệm tài nguyên nhưng để lại bằng chứng chưa hoàn tất. Hồ sơ phải giữ rõ các ô bị hủy; không suy đoán chúng sẽ đạt hay cũng sẽ lỗi.
- **Cho một quan sát tham khảo không chặn quyết định** chỉ thay đổi vai trò của quan sát đó. Nó không biến thất bại thành thành công và không phù hợp với ô bắt buộc nếu chưa thay đổi hợp đồng hỗ trợ.

Để ước lượng chi phí trên giấy, giả sử mỗi ô cần 4 phút xử lý. Sáu ô tương ứng khoảng 24 phút-máy trong mô hình đơn giản. Nếu tối đa hai ô cùng lúc và thời lượng bằng nhau, phần xử lý lý tưởng có ba lượt, khoảng 12 phút thời gian chờ. Đây chỉ là phép tính giả định, chưa tính xếp hàng, chuẩn bị, khác biệt tốc độ hay đánh giá lại. Chạy song song giảm thời gian đợi, không tự giảm tổng công việc.

Việc tách các tác vụ phân tích tĩnh chỉ cần một môi trường có thể hữu ích, nhưng không được gỡ các kiểm tra hành vi theo nền tảng ra khỏi những ô đang dùng để chứng minh khả năng hỗ trợ. Với phụ thuộc có thành phần nhị phân, kiến trúc và khả năng cung cấp gói có thể là chiều quan trọng; khi thêm chiều đó cần tính lại cả số ô và phạm vi tuyên bố.

## 9. Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Chỉ giữ hai ô ở hai đầu phiên bản rồi gọi là đủ ma trận | Nhầm kiểm tra đường biên với tích các chiều; bỏ sót tương tác Python và hệ điều hành | Liệt kê tích `P × O` trước khi đọc kết quả; với `support-A` phải đối chiếu đủ sáu ID |
| Xóa L313 sau khi thấy một ca thất bại | Đổi mẫu số theo kết quả, làm mất bằng chứng về hồi quy | Giữ L313 trong nhóm từ chối cùng ID ca và ảnh hưởng; chỉ đổi phạm vi bằng quyết định chính sách riêng |
| Ghi mọi ca bỏ qua là không áp dụng | Không phân biệt thiếu khả năng ngoài cam kết với thiếu điều kiện cho hành vi bắt buộc | Đối chiếu ID ca, hồ sơ và quy tắc đã duyệt; ca chung thiếu phụ thuộc phải báo chưa đủ bằng chứng |
| Điền `0` cho số ca thất bại của ô bị hủy | Nhầm chưa quan sát với đã quan sát không có lỗi; tổng hợp tạo cảm giác hoàn tất giả | Giữ số đếm chưa biết và trạng thái chưa hoàn tất; chỉ cộng các số đã biết, luôn báo tập ô còn thiếu |
| Dùng kết quả của mã cũ hoặc ARM64 để bù ô x86-64 thiếu | Chỉ so tên ca hoặc nhánh Python mà bỏ qua định danh bằng chứng | Đối chiếu đồng thời mã nguồn, bộ ca, phụ thuộc và hồ sơ môi trường; tách quan sát bổ sung khỏi ô bắt buộc |
| Thấy mã kết thúc thành công rồi tuyên bố mọi ca bắt buộc đạt | Không rà danh mục, ca bỏ qua hoặc XFAIL; có thể chưa kiểm chứng được hành vi cam kết | Đối chiếu danh mục dự kiến với phân loại từng ca và chính sách ngoại lệ, không suy từ màu kết quả chung |
| Đổi bản ghi mô phỏng thành báo cáo CI thật | Bỏ nhãn nguồn dữ liệu và giới hạn phạm vi; người đọc tưởng có bằng chứng môi trường thực | Giữ `execution_performed: false`, `production_evidence: false` và các trường quan sát chưa biết; chỉ kết luận về bài toán mô phỏng |

## 10. Bài thực hành

Bốn bài dưới đây là bốn bộ dữ liệu giả định **độc lập**, không thay đổi hoặc cộng dồn với `review-A`. Chỉ tính và soạn câu trả lời trên giấy; không tạo workflow, cài gói, chạy lệnh hay mở dịch vụ.

### Bài 1. Lập tập ô từ hợp đồng

Chính sách `plan-B` của dự án mẫu B quy định CPython 3.12 và 3.13 trên hai hồ sơ `linux-x64` và `windows-x64`. Không loại tổ hợp; quan sát `A313` trên ARM64 chỉ để tham khảo. Quy ước ID ô là `L312`, `L313`, `W312`, `W313` theo nền tảng và nhánh.

**Đầu ra:** Viết tập ID bắt buộc, phép tính số ô và một câu giải thích vai trò của A313. Không điền kết quả đạt khi chưa có hồ sơ.

### Bài 2. Phân loại hai ca bỏ qua khác bản chất

Chính sách độc lập `plan-C` yêu cầu hai ô `W313` và `M313`, mỗi ô có sáu ca chung và một ca quyền tệp POSIX. Chỉ ca POSIX trên Windows được duyệt là không áp dụng. Dữ liệu mô phỏng cùng nguồn và đủ trường mô tả: W313 có sáu lượt đạt, một lượt bỏ qua đúng ca POSIX; M313 có sáu lượt đạt, một lượt bỏ qua ca chung `parse-utf8` vì thiếu dữ liệu đầu vào bắt buộc. Không có thất bại được ghi nhận.

**Đầu ra:** Lập bảng hai dòng gồm ô, loại bỏ qua, quyết định theo chính sách và lý do; kết luận toàn ma trận. Không đổi nguyên nhân thiếu dữ liệu thành không áp dụng.

### Bài 3. Đối chiếu nguồn trước khi cộng kết quả

Chính sách độc lập `plan-D` yêu cầu U312 và U313 trên Linux x86-64, mỗi ô có mười ca chung. Mục tiêu đánh giá là `revision-B`, bộ ca `suite-D`, phụ thuộc `deps-D`. Có ba bản ghi mô phỏng hoàn tất, cùng bộ ca và phụ thuộc: U312 thuộc `revision-B` đạt mười ca; U313 thuộc `revision-A` đạt mười ca; A313 thuộc `revision-B` đạt mười ca nhưng là quan sát ARM64 tham khảo. Không có hồ sơ U313 cho `revision-B`.

**Đầu ra:** Chỉ ra ô nào có bằng chứng phù hợp, ô nào còn thiếu, hai bản ghi nào không thể dùng thay thế; viết kết luận hai câu cho `revision-B`. Không trộn số đếm khác nguồn vào tổng của phiên bản đích.

### Bài 4. Soạn bản ghi quyết định có thất bại và hủy

Chính sách độc lập `plan-E` yêu cầu F312, F313 trên Linux x86-64 và G312, G313 trên Windows x86-64. Cả bốn ô dùng `revision-E`, `suite-E`, `deps-E`, danh mục tám ca gồm bảy ca chung và một ca POSIX; chỉ ca POSIX trên Windows được duyệt không áp dụng. Dữ liệu mô phỏng:

| Ô | Dữ liệu hồ sơ | Đạt | Thất bại | Bỏ qua |
| --- | --- | ---: | ---: | ---: |
| F312 | Hoàn tất | 8 | 0 | 0 |
| F313 | Hoàn tất, một ca chung thất bại | 7 | 1 | 0 |
| G312 | Hoàn tất, bỏ qua đúng ca POSIX | 7 | 0 | 1 |
| G313 | Bị hủy trước khi có số đếm | Chưa biết | Chưa biết | Chưa biết |

**Đầu ra:** Soạn một bản ghi YAML tĩnh gồm tập ô dự kiến; ba nhóm quyết định; tổng lượt đạt, thất bại, bỏ qua đã biết; ô chưa có số đếm; quyết định toàn ma trận; hai cờ xác nhận không thực thi và không phải bằng chứng sản xuất. Viết thêm một câu giải thích tại sao tổng chỉ đại diện cho ba ô.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. Tập bắt buộc là `{L312, L313, W312, W313}`, có `2 × 2 = 4` ô. A313 là quan sát ngoài tập bắt buộc nên không tăng mẫu số bốn hoặc thay một ô x86-64; cả bốn ô hiện chưa có kết quả để chấp nhận.
2. W313: bỏ qua không áp dụng đúng chính sách, có thể chấp nhận trong bài toán mô phỏng vì sáu ca áp dụng đều đạt. M313: bỏ qua ca bắt buộc do thiếu điều kiện, chưa đủ bằng chứng dù không ghi nhận ca thất bại. Toàn ma trận bị chặn vì M313 chưa kiểm chứng đủ hợp đồng, không được báo cả hai ô đều đạt.
3. Chỉ U312 có bằng chứng phù hợp cho `revision-B`. U313 của `revision-A` sai phiên bản mã; A313 đúng mã nhưng sai hồ sơ bắt buộc, nên cả hai không thay U313 đích. Kết luận mẫu: “Đối với revision-B, một trong hai ô bắt buộc có hồ sơ phù hợp và U313 còn thiếu. Ma trận bị chặn; các kết quả của revision-A và quan sát ARM64 không hoàn tất bằng chứng cho revision-B.”
4. Một bản ghi hợp lệ có thể là:

```yaml
document_kind: exercise-simulated-matrix-decision
policy_id: plan-E
source_revision: revision-E
suite_id: suite-E
dependency_profile_id: deps-E
expected_cell_ids: [F312, F313, G312, G313]
fixture_cell_decisions:
  accepted: [F312, G312]
  rejected: [F313]
  incomplete: [G313]
known_fixture_counts:
  cells_with_classified_counts: 3
  passed: 22
  failed: 1
  skipped: 1
  classified_total: 24
unobserved_cell_ids: [G313]
fixture_matrix_decision: blocked
execution_performed: false
production_evidence: false
```

   `8 + 7 + 7 = 22` lượt đạt, cộng một thất bại và một bỏ qua thành 24 lượt đã phân loại của ba ô. G313 chưa có số đếm nên không đóng góp số 0 giả định; F313 bị từ chối và G313 chưa đủ bằng chứng là hai lý do riêng khiến toàn ma trận bị chặn.

</details>

## 11. Câu hỏi tự kiểm tra

Dùng nguyên hợp đồng `support-A` và bảng mô phỏng `review-A`. Chỉ làm việc trên dữ liệu mô tả; không tạo cấu hình CI hoặc chạy bộ ca.

### Đề bài

1. Có bao nhiêu ô bắt buộc? Quan sát A313 có làm thay đổi số đó không?
2. Người lập báo cáo muốn xóa L313 vì lỗi của nó đã được biết đến. Kết luận có hợp lệ không? Cần ghi gì thay vào đó?
3. Hai ca bỏ qua ở W312 và W313 có làm toàn ma trận bị chặn thêm không? Điều kiện nào làm chúng được chấp nhận?
4. Nếu ca bỏ qua ở W313 đổi thành một ca chung bị bỏ qua vì thiếu phụ thuộc bắt buộc, trạng thái chính sách của W313 thay đổi ra sao?
5. Vì sao không được tính M313 là “0 lỗi”? Tính tổng ba loại kết quả đã biết của năm ô hoàn tất.
6. Soạn hai câu tổng hợp gửi cho người quyết định chấp nhận phiên bản mã mẫu, không che thất bại hoặc phạm vi còn thiếu.
7. Nếu mở rộng cả ba hồ sơ sang một nhánh Python thứ ba, còn giữ nguyên các chiều khác, số ô bắt buộc mới là bao nhiêu? Có thể chỉ thêm một ô Linux không?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Có sáu ô bắt buộc. A313 là quan sát tham khảo riêng, không thay đổi mẫu số sáu.
2. Không hợp lệ. Giữ L313 trong ma trận với một thất bại và vấn đề cần xử lý. Lỗi đã biết trong hành vi cam kết vẫn chặn tuyên bố hỗ trợ đầy đủ theo chính sách của bài.
3. Không tự tạo thêm lý do chặn nếu đúng ca `file-mode-posix`, đúng hồ sơ Windows và đúng ngoại lệ không áp dụng đã được định nghĩa. Vẫn phải ghi cả hai lượt bỏ qua.
4. W313 trở thành chưa đủ bằng chứng vì một hành vi bắt buộc chưa được kiểm chứng. Không đổi lý do đó thành “không áp dụng”.
5. M313 chưa có kết quả nên số lỗi là chưa biết. Năm ô có số liệu: `25 + 24 + 24 + 24 + 25 = 122` lượt đạt; 1 lượt thất bại; 2 lượt bỏ qua. Tổng `122 + 1 + 2 = 125`.
6. Ví dụ: “Trong sáu ô bắt buộc của support-A, bốn ô được chấp nhận, L313 có một ca thất bại và M313 chưa có kết quả. Ma trận hiện bị chặn; cần xử lý thất bại và có bằng chứng đầy đủ cho phiên bản mã cần chấp nhận.”
7. `3 × 3 = 9` ô. Chỉ thêm một ô Linux không hoàn thành tích đã cam kết cho cả ba hệ điều hành; phải thu hẹp tuyên bố một cách rõ ràng nếu thực sự không cam kết toàn bộ tích.

</details>

## 12. Checklist nghiệm thu

- [ ] Liệt kê rõ trình thông dịch, nhánh Python, hồ sơ hệ điều hành và kiến trúc theo chính sách đang xét.
- [ ] Tính tích các chiều và liệt kê đủ ID ô bắt buộc trước khi đọc kết quả; giải thích được mọi tổ hợp ngoài phạm vi.
- [ ] Tách quan sát tham khảo khỏi tập bắt buộc và không dùng chúng để bù ô thiếu.
- [ ] Đối chiếu mã nguồn, bộ ca, tập phụ thuộc và phiên bản chính sách của từng hồ sơ trước khi gộp.
- [ ] Đối chiếu danh mục ca với số ca đã phân loại; ghi thiếu bằng chứng nếu chỉ thu thập được một phần.
- [ ] Mỗi ca không áp dụng có ID, phạm vi nền tảng, lý do, vai trò chịu trách nhiệm và mốc xem xét.
- [ ] Giữ ca thất bại và lỗi đã biết trong kết luận; không đổi thành bỏ qua để chấp nhận ô bắt buộc.
- [ ] Báo riêng XFAIL, XPASS, lỗi thiết lập, ô bị hủy và ô chưa có hồ sơ theo chính sách của bài.
- [ ] Không điền số 0 cho số đếm chưa biết; công bố tổng đã biết cùng số ô đóng góp vào tổng.
- [ ] Chỉ chấp nhận toàn ma trận khi mọi ô bắt buộc hợp lệ; tập phản hồi sớm đạt không thay quyết định đầy đủ.
- [ ] Giữ nhãn mô phỏng và cờ không thực thi; không tuyên bố đã kiểm chứng dịch vụ, cơ sở dữ liệu hoặc môi trường thật từ hồ sơ tĩnh.

## 13. Ghi nhớ khi thiết kế ma trận

Ma trận đáng tin không phải bảng có nhiều màu xanh nhất. Nó là sự khớp nhau giữa **phạm vi đã hứa, tập ô dự kiến, điều kiện thực tế và kết quả được báo cáo**.

Trước khi kết luận một ứng dụng Python được hỗ trợ trên các phiên bản và hệ điều hành đã nêu, tự kiểm tra:

- Đã định nghĩa rõ trình thông dịch, nhánh, bản vá theo chính sách, phiên bản hệ điều hành và kiến trúc chưa?
- Tập ô có bao phủ đúng các tổ hợp cam kết, không âm thầm bỏ tổ hợp đang lỗi không?
- Các hồ sơ có cùng phiên bản mã, bộ ca và chính sách phụ thuộc để so sánh không?
- Ca không áp dụng có lý do cụ thể; ca bị bỏ qua do thiếu điều kiện có còn được báo thiếu bằng chứng không?
- Thất bại, lỗi thiết lập, XFAIL, XPASS, ô bị hủy và ô chưa có hồ sơ có được giữ đúng bản chất không?
- Tập phản hồi sớm và quan sát tham khảo có được tách khỏi điều kiện chấp nhận đầy đủ không?
- Báo cáo có tránh suy rộng từ lõi ngoại tuyến sang cơ sở dữ liệu, API hoặc máy chủ thật chưa được đánh giá không?

Từ đó, CI trở thành nơi cung cấp bằng chứng lặp lại được cho cam kết hỗ trợ, thay vì một cách làm bảng kết quả trông thuận lợi hơn thực tế.

## 14. Tài liệu tham khảo

- [Python Developer's Guide: Status of Python versions](https://devguide.python.org/versions/): Tra cứu vòng đời và trạng thái nhánh Python để phân biệt hỗ trợ của Python với cam kết riêng của ứng dụng.
- [PyPA: Writing your pyproject.toml, requires-python](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/#requires-python): Tra cứu ràng buộc phiên bản trong metadata khi đối chiếu với chính sách và tập ô đã kiểm chứng.
- [Python 3.13: pathlib](https://docs.python.org/3.13/library/pathlib.html): Tra cứu khác biệt giữa đường dẫn thuần tính toán và thao tác hệ thống tệp, tránh coi mô phỏng đường dẫn là bằng chứng trên hệ điều hành thật.
- [pytest 8.3: How to use skip and xfail](https://docs.pytest.org/en/8.3.x/how-to/skipping.html): Tra cứu SKIP, XFAIL, XPASS và chế độ strict khi thiết kế cách phân loại bằng chứng của từng ô.
- [pytest 8.3: Exit codes](https://docs.pytest.org/en/8.3.x/reference/exit-codes.html): Tra cứu mã kết thúc để không nhầm không thu thập được ca hoặc lỗi công cụ với kết quả kiểm thử đạt.
