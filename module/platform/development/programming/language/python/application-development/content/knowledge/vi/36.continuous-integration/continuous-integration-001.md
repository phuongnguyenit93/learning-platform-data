# Tạo pipeline kiểm tra mã, kiểu, kiểm thử và build

> **Trọng tâm bài học:** thiết kế và đọc bốn cổng chất lượng LINT, TYPE, UNIT và BUILD + ACCEPT cho ứng dụng CLI Python do nhóm sở hữu. **Nguyên tắc cốt lõi:** chỉ chấp nhận khi mọi bằng chứng đúng bản chụp, lượt đánh giá, phạm vi và hợp đồng đều đầy đủ; một dấu xanh hoặc build thành công riêng lẻ không thay thế các điều kiện còn lại.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt bằng chứng do lint, kiểm tra kiểu, kiểm thử và build cung cấp.
- Vẽ quan hệ phụ thuộc giữa các cổng, xác định đầu vào và tiêu chí chấp nhận.
- Đọc báo cáo tổng hợp mà không nhầm “không thấy lỗi” với “đã kiểm tra đầy đủ”.
- Phát hiện kết quả thiếu, sai bản mã hoặc sản phẩm build không đúng hợp đồng.
- Viết kết luận chấp nhận hoặc từ chối có thể kiểm tra lại từ các bản ghi.

Cần biết hàm Python, type hint, kiểm thử đơn vị, cấu trúc dự án và ý nghĩa cơ bản của gói wheel. Không cần tài khoản trên hệ thống CI.

Trong chương **Tích hợp liên tục**, một pipeline có giá trị khi nó trả lời được: “Với đúng bản mã này, các bằng chứng chất lượng nào đã có, bằng chứng nào chưa có, và gói ứng dụng có đủ điều kiện được chấp nhận không?”. Một dấu xanh chung chung không trả lời đủ câu hỏi đó.

Bài này thiết kế bốn cổng chất lượng cho một ứng dụng dòng lệnh Python nhỏ do nhóm sở hữu: kiểm tra mã, kiểm tra kiểu, kiểm thử đơn vị và kiểm tra sản phẩm build. Đây là phần nền để quản lý chất lượng ứng dụng Python trước bước phát hành; không bao gồm đưa ứng dụng lên máy chủ hay phát hành gói.

> **Phạm vi thực hành:** mọi mã nguồn, bảng kết quả và biên bản dưới đây là dữ liệu tổng hợp để đọc, phân tích ngoại tuyến. Các khối `text` không phải cú pháp của nền tảng CI. Không tạo runner, job, workflow, tài khoản, thông tin xác thực, kết nối dịch vụ hay tệp build thực tế; không chạy đoạn mã hoặc công cụ nào trong bài.

## 1. Từ tích hợp liên tục đến cổng chất lượng

Tích hợp liên tục, thường viết tắt là CI, tổ chức việc kiểm tra các thay đổi tích hợp một cách đều đặn và nhất quán. Pipeline là mô hình các bước cùng quan hệ phụ thuộc. **Cổng chất lượng** là điều kiện phải thỏa trước khi chấp nhận kết quả của một bước hoặc toàn bộ pipeline.

Có ba lớp cần tách riêng:

1. **Công cụ:** phát hiện vấn đề và tạo báo cáo, ví dụ linter.
2. **Chính sách:** quy định phạm vi, điều kiện đạt và bằng chứng bắt buộc.
3. **Quyết định:** đối chiếu báo cáo với chính sách trên đúng bản mã.

Một công cụ kết thúc bình thường chưa tự chứng minh nó đã kiểm tra đúng thư mục. Có tệp wheel cũng chưa tự chứng minh tệp đó chứa đủ mô-đun của ứng dụng. Vì vậy, bài này không chỉ đọc mã thoát; mỗi cổng còn đối chiếu danh tính đầu vào, phạm vi và nội dung báo cáo.

CI cũng khác phát hành. Kết luận “đạt kiểm tra trong phạm vi đã định” không phải quyết định công bố gói, triển khai dịch vụ hoặc bảo đảm ứng dụng không còn lỗi.

## 2. Hợp đồng ứng dụng mẫu

Ứng dụng giả định `loichao` chỉ tạo một lời chào từ tên người dùng. Nó không đọc mạng, không truy cập cơ sở dữ liệu và không phụ thuộc đồng hồ hệ thống.

Cấu trúc dưới đây chỉ là sơ đồ dữ liệu của dự án mẫu, không phải yêu cầu tạo tệp:

```text
loichao/
├── pyproject.toml
├── README.md
├── src/
│   └── loichao/
│       ├── __init__.py
│       ├── greeting.py
│       └── cli.py
└── tests/
    └── test_greeting.py
```

Hợp đồng chức năng C1:

- Hàm `render_name` nhận một `str` và trả về một `str`.
- Bỏ khoảng trắng ở hai đầu tên, giữ nguyên nội dung còn lại.
- Tên rỗng sau khi bỏ khoảng trắng được thay bằng `bạn`.
- Kết quả có dạng `Xin chào, <tên>!`.
- Lớp CLI có trách nhiệm hiển thị chuỗi đó. Bộ kiểm thử trong bài chỉ kiểm tra hàm thuần, chưa chứng minh hành vi phân tích tham số hay in ra màn hình của CLI.

Một bản mã minh họa đáp ứng C1, chỉ để đọc:

```python
def render_name(raw: str) -> str:
    name = raw.strip()
    if not name:
        name = "bạn"
    return f"Xin chào, {name}!"
```

Danh mục sáu ca kiểm thử đơn vị của C1:

| Mã ca | Dữ liệu đầu vào | Kết quả mong đợi | Điều cần bảo vệ |
|---|---|---|---|
| U01 | `"Lan"` | `"Xin chào, Lan!"` | Tên thông thường |
| U02 | `"  Lan  "` | `"Xin chào, Lan!"` | Khoảng trắng hai đầu |
| U03 | `""` | `"Xin chào, bạn!"` | Tên rỗng |
| U04 | `"   "` | `"Xin chào, bạn!"` | Chỉ có khoảng trắng |
| U05 | `"Phương"` | `"Xin chào, Phương!"` | Giữ chữ có dấu |
| U06 | `"lan"` | `"Xin chào, lan!"` | Không tự đổi chữ hoa/thường |

Hợp đồng đóng gói P1:

- Tên distribution là `loichao`, phiên bản ví dụ là `0.1.0`.
- Có một wheel Python thuần và một source distribution, gọi tắt là sdist.
- Wheel có ba mô-đun trong gói `loichao`, các metadata bắt buộc và khai báo điểm vào CLI dự kiến `loichao.cli:main`.
- Sdist có `pyproject.toml`, `README.md` và ba mô-đun nguồn trong `src/loichao/`.

P1 là yêu cầu của dự án học tập, không phải danh sách áp dụng nguyên xi cho mọi gói Python.

## 3. Chốt đầu vào trước khi đọc kết quả

Báo cáo chỉ có ý nghĩa khi biết nó đang nói về đầu vào nào. Với mỗi lần đánh giá, cần một “phong bì” nhận diện gồm:

| Trường | Ý nghĩa |
|---|---|
| `snapshot_id` | Bản chụp mã nguồn đang được đánh giá |
| `attempt_id` | Lượt tạo bằng chứng cho bản chụp đó |
| `policy_id` | Bộ quy tắc chấp nhận được sử dụng |
| `environment_id` | Môi trường và bộ công cụ đã chốt |
| `scope` | Thư mục, mô-đun hoặc bộ ca thực sự được kiểm tra |
| `report_id` | Định danh báo cáo để truy ngược quyết định |

Trong các bảng tổng hợp của bài, `E1` là nhãn môi trường giả định cố định; `envelope_ok=yes` nghĩa là đề đã xác nhận các báo cáo thuộc cùng bản chụp, lượt đánh giá, chính sách và môi trường tương ứng. Không có manifest thật nào cần tìm hoặc tải xuống.

Khi chuyển thiết kế sang một dự án thực, chỉ một nhãn như `E1` là chưa đủ. Bản mô tả môi trường cần chứa phiên bản đầy đủ của Python, hệ điều hành, Ruff, mypy, pytest, build frontend, build backend và tập phụ thuộc đã chốt. Cần ghi cả cấu hình kiểm tra và phạm vi áp dụng. Không thay các giá trị cụ thể bằng từ `latest` rồi cho rằng kết quả sẽ giữ nguyên qua thời gian.

Bài không đề xuất một bộ phiên bản cài đặt. Tên công cụ bên dưới dùng để giải thích vai trò; chi tiết phụ thuộc phiên bản phải đối chiếu tài liệu chính thức của phiên bản mà dự án chọn.

**Ví dụ nhận diện sai:** lint và unit thuộc S17 nhưng báo cáo kiểu thuộc S16. Dù cả ba ghi `PASS`, S17 vẫn thiếu bằng chứng kiểm tra kiểu của chính nó. Không được ghép dấu xanh từ các bản mã khác nhau.

## 4. Tách bốn cổng và đặt quan hệ phụ thuộc

Thiết kế logic của chính sách Q1:

```text
Bản chụp + hợp đồng + môi trường đã chốt
                   |
          +--------+--------+
          |        |        |
        LINT      TYPE     UNIT
          |        |        |
          +--------+--------+
                   |
       Cả ba đạt và bằng chứng đầy đủ?
                   |
              BUILD + ACCEPT
                   |
       Kết luận chất lượng cho bản chụp
```

Sơ đồ là quan hệ logic, không phải lịch thực thi. Ba cổng đầu độc lập về bằng chứng nên có thể được xem xét song song. Trong Q1, chỉ xem xét sản phẩm build sau khi ba cổng này đạt. Đây là lựa chọn nhằm tránh đánh giá sản phẩm của bản mã đã bị từ chối ở bước cơ bản, không phải quy tắc bắt buộc của mọi hệ thống CI.

Sơ đồ Mermaid tương ứng dưới đây làm rõ cả nhánh chưa đủ điều kiện. Các nút chỉ mô tả việc đọc và đối chiếu bằng chứng tổng hợp, không yêu cầu tạo hay vận hành pipeline thật.

```mermaid
flowchart TD
    A["Bản chụp, hợp đồng và môi trường đã chốt"] --> B["Đọc bằng chứng LINT"]
    A --> C["Đọc bằng chứng TYPE"]
    A --> D["Đọc bằng chứng UNIT"]
    B --> E{"Cùng phong bì, đủ phạm vi và cả ba PASS?"}
    C --> E
    D --> E
    E -->|Có| F["Đọc biên bản build của đúng bản chụp"]
    E -->|Không| I["BUILD + ACCEPT bị BLOCKED; nêu lỗi hoặc bằng chứng thiếu"]
    F --> G{"Build hoàn tất và sản phẩm đủ P1?"}
    G -->|Có| H["Chấp nhận trong phạm vi Q1"]
    G -->|Không| J["Từ chối hoặc chưa đủ bằng chứng; ghi rõ lý do"]
```

| Cổng | Câu hỏi chính | Bằng chứng tối thiểu trong bài |
|---|---|---|
| LINT | Mã có vi phạm bộ quy tắc đã chọn không? | Phạm vi, bộ quy tắc, số vi phạm, trạng thái công cụ |
| TYPE | Kiểu sử dụng có khớp khai báo trong phạm vi kiểm tra không? | Phạm vi, chính sách kiểu, số chẩn đoán, trạng thái công cụ |
| UNIT | Sáu hành vi của C1 có được kiểm tra và đạt không? | Danh sách ca, số thu thập, số đạt/trượt/bỏ qua/lỗi |
| BUILD + ACCEPT | Có tạo đúng sản phẩm P1 từ bản mã đã đạt không? | Kết quả build, danh sách sản phẩm, metadata, danh mục nội dung |

Không thay thế cổng này bằng cổng khác. Một hàm sai dấu câu có thể đúng kiểu; bộ kiểm thử nguồn có thể đạt trong khi wheel thiếu mô-đun; build thành công vẫn có thể đóng gói một lỗi logic.

## 5. Cổng LINT: quy tắc mã và phạm vi

Ruff là ví dụ về linter Python. Tài liệu chính thức mô tả bộ quy tắc lựa chọn bằng các mã; `F401` là một ví dụ về mã quy tắc. Với chế độ kiểm tra mặc định, mã thoát `0` biểu thị không còn vi phạm, `1` biểu thị có vi phạm và `2` biểu thị kết thúc bất thường. Cách đọc còn phụ thuộc chế độ sử dụng. [Tài liệu Ruff: linter và mã thoát](https://docs.astral.sh/ruff/linter/).

Trong Q1, LINT chỉ đánh giá, không tự sửa mã. Phạm vi yêu cầu là mã ứng dụng trong `src/loichao/` và kiểm thử trong `tests/`. Bộ quy tắc có tên `lint-policy-Q1`; nó được giữ cố định trong toàn bộ tập dữ liệu giả định.

Bản ghi tổng hợp, không phải log nguyên văn của Ruff:

```text
report_id: L17
snapshot_id: S17
attempt_id: A17
scope: src/loichao/ + tests/
policy: lint-policy-Q1
tool: Ruff
mode: check-only
exit_code: 1
violations: 1
finding: src/loichao/cli.py có một import không sử dụng
```

Kết luận: **LINT không đạt** vì có một vi phạm. Nếu công cụ không đọc được cấu hình thì đó là lỗi đánh giá, không phải kết luận rằng mã sạch.

Điều kiện đạt của Q1 gồm: đúng phong bì nhận diện, đủ phạm vi, đúng chính sách, công cụ hoàn tất bình thường, mã thoát thành công và số vi phạm bằng 0. Nếu chỉ kiểm tra `greeting.py`, kết quả không đủ cho phạm vi Q1 dù tệp đó sạch.

Định dạng mã là yêu cầu khác với kiểm tra kiểu hay hành vi. Nếu dự án cần một cổng định dạng riêng thì phải ghi rõ trong chính sách; không suy ra rằng LINT của bài đã kiểm tra mọi quy ước định dạng.

## 6. Cổng TYPE: kiểm tra hợp đồng kiểu

Mypy phân tích kiểu tĩnh của mã Python mà không chạy mã ứng dụng. Type hint làm rõ các hợp đồng đầu vào và đầu ra; theo mặc định, hàm không có chú thích kiểu có thể không được kiểm tra thân hàm như người mới thường kỳ vọng. Vì vậy, kết quả không có chẩn đoán cần được đọc cùng cấu hình và phạm vi. [Tài liệu mypy: Getting started](https://mypy.readthedocs.io/en/stable/getting_started.html).

Q1 yêu cầu các hàm ứng dụng trong phạm vi được khai báo kiểu đầu vào/đầu ra và được kiểm tra theo chính sách `type-policy-Q1`. Báo cáo phải xác nhận đủ `src/loichao/`; không coi việc kiểm tra một tệp rời là đủ cho cả gói.

Ví dụ về một biến thể sai, chỉ để phân tích:

```python
def render_name(raw: str) -> str:
    return len(raw.strip())
```

Khai báo nói rằng đầu ra là chuỗi nhưng biểu thức trả về số nguyên. TYPE phải từ chối biến thể này theo hợp đồng kiểu. Tuy nhiên, đổi thành một chuỗi sai như `"Chào!"` có thể vẫn đúng kiểu `str`; khi đó cần UNIT kiểm tra giá trị mong đợi của C1.

Một báo cáo kiểu hữu ích ghi được:

```text
report_id: T18
snapshot_id: S18
attempt_id: A18
scope: src/loichao/
policy: type-policy-Q1
tool: mypy
completed: yes
exit_success: no
diagnostics: 1
finding_summary: kiểu trả về không khớp khai báo
```

Đây là định dạng tóm tắt do bài học quy ước, không phải định dạng xuất chuẩn của mypy. Điều kiện đạt là công cụ hoàn tất thành công, phạm vi và chính sách đúng, không còn chẩn đoán thuộc chính sách Q1. Không có chẩn đoán kiểu chưa chứng minh lời chào đúng, gói cài được hoặc CLI hiển thị đúng.

## 7. Cổng UNIT: kiểm tra hành vi, kể cả việc thu thập ca

Với pytest 8.3.x, tài liệu quy định mã thoát `0` cho lượt kiểm thử thành công, `1` khi có ca trượt và `5` khi không thu thập được ca nào. Các mã `2`, `3`, `4` phản ánh gián đoạn, lỗi nội bộ hoặc lỗi cách dùng. Đây là các giá trị của nhánh tài liệu 8.3.x được dùng để giải thích bản ghi trong bài, không phải cam kết về mọi phiên bản tương lai. [Tài liệu pytest 8.3.x: Exit codes](https://docs.pytest.org/en/8.3.x/reference/exit-codes.html).

Chính sách UNIT của bài cố định danh mục U01 đến U06. Một bộ bằng chứng đạt có dạng:

```text
report_id: U19
snapshot_id: S19
attempt_id: A19
suite: C1-U01-U06
collected: 6
passed: 6
failed: 0
skipped: 0
errors: 0
exit_code: 0
```

Kiểm tra tính nhất quán của bảng đếm theo quy ước đơn giản trong bài:

```text
collected = passed + failed + skipped + errors
6 = 6 + 0 + 0 + 0
```

Đây là quy ước của bản ghi tổng hợp, không phải công thức bao trùm mọi loại sự kiện pytest. Q1 không có ca được phép bỏ qua, không có kết quả dự kiến trượt và không có plugin thay đổi cách diễn giải. Vì thế, ca bị bỏ qua không đáp ứng nghĩa vụ của sáu ca C1.

Trường hợp cần từ chối hoặc yêu cầu thêm bằng chứng:

- `collected=0`: chưa có bằng chứng hành vi, kể cả khi dòng tiêu đề báo cáo viết “không có ca trượt”.
- Chỉ U01 đạt: chưa kiểm tra khoảng trắng, tên rỗng, chữ có dấu và chữ thường.
- Sáu ca được thu thập nhưng một ca trượt: UNIT không đạt; ghi rõ mã ca và chênh lệch mong đợi/thực tế.
- Báo cáo kết thúc giữa chừng: chưa đủ kết quả, không suy đoán phần còn thiếu đều đạt.
- Sáu ca đạt nhưng không ghi được bản mã: không thể gán kết quả đó cho bản chụp đang xét.

Số sáu là hợp đồng của bộ ví dụ đã chốt, không phải ngưỡng chất lượng chung. Với ứng dụng khác, cần kiểm tra danh mục hành vi phù hợp thay vì chỉ nhắm đến một số lượng ca hoặc tỷ lệ bao phủ. UNIT ở đây không kiểm tra CLI đã đóng gói và cũng không kiểm tra tích hợp dịch vụ.

## 8. Cổng BUILD + ACCEPT: tạo được chưa đồng nghĩa chấp nhận được

Trong hệ sinh thái Python, `build` là một build frontend: nó đọc cấu hình dự án và gọi build backend để tạo distribution. Frontend và backend là hai thành phần khác nhau, nên bản mô tả môi trường phải nhận diện được cả hai. [Tài liệu chính thức của PyPA build](https://build.pypa.io/en/stable/).

Wheel là archive dạng ZIP có đuôi `.whl`. Đặc tả wheel quy định các tệp trong thư mục `.dist-info`, bao gồm `METADATA`, `WHEEL` và `RECORD`. Danh mục này khác các yêu cầu riêng như điểm vào CLI của dự án mẫu. [Đặc tả wheel của PyPA](https://packaging.python.org/en/latest/specifications/binary-distribution-format/).

Cổng cuối của Q1 có hai phần bắt buộc:

1. **Build hoàn tất:** bản ghi xác nhận frontend/backend tạo sản phẩm từ đúng bản chụp đã qua ba cổng trước.
2. **Chấp nhận artifact:** đối chiếu sản phẩm với P1. “Artifact” trong bài là sản phẩm build được ghi nhận để đánh giá, không phải tệp đã được phát hành.

Biên bản sản phẩm tổng hợp cho S19:

```text
report_id: B19
snapshot_id: S19
attempt_id: A19
build_completed: yes
build_exit_success: yes
outputs:
  - loichao-0.1.0-py3-none-any.whl
  - loichao-0.1.0.tar.gz
metadata_name: loichao
metadata_version: 0.1.0
wheel_required_entries_present:
  - loichao/__init__.py
  - loichao/greeting.py
  - loichao/cli.py
  - loichao-0.1.0.dist-info/METADATA
  - loichao-0.1.0.dist-info/WHEEL
  - loichao-0.1.0.dist-info/RECORD
  - loichao-0.1.0.dist-info/entry_points.txt
cli_entry_expected: loichao.cli:main
cli_entry_matches: yes
sdist_required_entries_present: yes
artifact_contract: P1
artifact_contract_pass: yes
```

Danh sách sdist trong bản ghi cuối là phần tóm tắt của các mục P1 đã nêu, không phải khẳng định mọi sdist đều có cùng danh sách. Trong bộ dữ liệu bài tập, biên bản đã cung cấp các quan sát cần thiết; người học không tải, giải nén hoặc cài gói.

Bảng kiểm chấp nhận:

| Quan sát | Đánh giá theo Q1/P1 |
|---|---|
| Có đúng một wheel và một sdist được yêu cầu | Đủ tập sản phẩm của bài |
| Tên, phiên bản trong metadata khớp P1 | Đúng danh tính gói dự kiến |
| Có đủ mô-đun, metadata và điểm vào CLI | Đáp ứng danh mục nội dung P1 |
| Bản ghi sản phẩm trỏ về S19/A19 và đầu vào đã đạt | Không trộn sản phẩm của lượt khác |
| Chỉ có `build_exit_success=yes`, thiếu danh mục | Chưa đủ bằng chứng chấp nhận |
| Wheel thiếu `loichao/greeting.py` | Không đạt P1 dù quá trình build kết thúc thành công |

Những quan sát này là một mức kiểm tra cấu trúc của ví dụ, không phải kiểm định đầy đủ mọi chi tiết đặc tả wheel. Chúng cũng chưa chứng minh gói cài được và CLI hoạt động trong môi trường độc lập. Cần phân biệt rõ giới hạn đó trong kết luận, thay vì gọi đây là kiểm thử cài đặt.

Tên wheel có đoạn `py3-none-any` cũng không thay thế bằng chứng kiểm thử trên mọi phiên bản Python hoặc mọi môi trường. Q1 chỉ chấp nhận trong phạm vi môi trường đã chốt của bộ dữ liệu.

## 9. Quy tắc tổng hợp và cách đọc trạng thái

Trạng thái cổng do Q1 quy ước:

| Trạng thái | Ý nghĩa | Có đủ để chấp nhận? |
|---|---|---|
| `PASS` | Bằng chứng hợp lệ và thỏa mọi điều kiện của cổng | Có, cho cổng đó |
| `FAIL` | Đã có bằng chứng về điều kiện chất lượng không đạt | Không |
| `ERROR` | Đánh giá không hoàn tất bình thường hoặc báo cáo mâu thuẫn | Không |
| `BLOCKED` | Chưa xét vì điều kiện tiền đề chưa đạt | Không |
| `MISSING` | Thiếu báo cáo bắt buộc của bản chụp/lượt đang xét | Không |

Ví dụ: UNIT trượt khiến BUILD + ACCEPT bị `BLOCKED` trong Q1. Điều này không nói rằng mã chắc chắn không thể build; nó nói cổng cuối chưa đủ điều kiện được xét theo chính sách.

Quyết định tổng thể:

```text
CHẤP NHẬN khi và chỉ khi:
  phong bì nhận diện và phạm vi của các báo cáo đều hợp lệ
  VÀ LINT = PASS
  VÀ TYPE = PASS
  VÀ UNIT = PASS
  VÀ BUILD + ACCEPT = PASS
```

Nếu có `FAIL`, ghi **từ chối** cùng nguyên nhân đã quan sát. Nếu chỉ có bằng chứng thiếu hoặc đánh giá lỗi, ghi **chưa đủ bằng chứng để chấp nhận**. Cả hai đều không được kết luận đạt. Không lấy trung bình số cổng đạt: ba trong bốn cổng không phải “đạt 75% nên chấp nhận”.

Khi mã được sửa, nó trở thành bản chụp mới. Phải đánh giá bằng chứng tương ứng với bản chụp mới; không dùng báo cáo cũ để khẳng định mã đã sửa đạt. Trong mô hình đơn giản của bài, mỗi quyết định dùng một bộ báo cáo cùng lượt, không tái sử dụng bằng chứng xuyên lượt.

## 10. Sản phẩm mẫu: đọc một chuỗi biên bản từ lỗi đến đạt

Bảng sau là các tình huống độc lập, không phải lịch sử của một pipeline đã chạy. Mọi `envelope_ok` đều bằng `yes`, trừ khi ghi khác.

| Bản chụp/lượt | LINT | TYPE | UNIT | BUILD + ACCEPT | Kết luận |
|---|---|---|---|---|---|
| S20/A20 | FAIL: 1 vi phạm | PASS | PASS: 6/6 | BLOCKED | Từ chối do LINT |
| S21/A21 | PASS | FAIL: sai kiểu trả về | FAIL: U01–U06 | BLOCKED | Từ chối, có lỗi kiểu và hành vi |
| S22/A22 | PASS | PASS | FAIL: U03, U04 | BLOCKED | Từ chối do xử lý tên rỗng |
| S23/A23 | PASS | PASS | PASS: 6/6 | FAIL: thiếu `greeting.py` trong wheel | Từ chối do P1 |
| S24/A24 | PASS | PASS | PASS: 6/6 | PASS | Chấp nhận trong phạm vi Q1 |

Với S22, một báo cáo có ích phải cho biết U03/U04 mong đợi `Xin chào, bạn!`, nhưng kết quả không dùng tên thay thế. “Hai test lỗi” khó giúp người đọc xác định trách nhiệm hơn một đối chiếu hành vi cụ thể.

Với S23, sửa kiểm thử hàm nguồn không giải quyết việc thiếu mô-đun trong gói. Vấn đề nằm ở hợp đồng đóng gói. Tách cổng giúp khoanh vùng đúng loại thay đổi cần xem xét mà không đồng nhất mọi lỗi với “CI hỏng”.

Mẫu kết luận cho bản ghi đạt:

> S24/A24 được chấp nhận theo Q1: LINT và TYPE đúng phạm vi, không có chẩn đoán; UNIT xác nhận đủ sáu ca C1 đều đạt; build hoàn tất và biên bản artifact đáp ứng P1. Kết luận chỉ áp dụng cho bản chụp, môi trường và bộ tiêu chí đã ghi. Chưa đánh giá cài đặt CLI trong môi trường độc lập hoặc phát hành ứng dụng.

### Hồ sơ đầu-cuối cho trường hợp đạt S24/A24

Bối cảnh: người rà soát cần quyết định có chấp nhận bản chụp `S24` của `loichao` trong phạm vi Q1 hay không. Đầu vào là hợp đồng C1/P1 và bộ biên bản tổng hợp của hàng S24/A24 ở trên, không phải mã hay tệp cần chạy. Bảng sau mở rộng hàng đó thành một bộ dữ kiện đọc được độc lập; các mã báo cáo chỉ là nhãn trong tình huống học tập.

| Báo cáo đầu vào | Phong bì và phạm vi | Quan sát để ra quyết định |
|---|---|---|
| L24 | S24/A24, Q1/E1; `src/loichao/` và `tests/` | Đúng `lint-policy-Q1`, check-only; hoàn tất bình thường, mã thoát 0, vi phạm 0 |
| T24 | S24/A24, Q1/E1; toàn bộ `src/loichao/` | Đúng `type-policy-Q1`, các hàm thuộc phạm vi có khai báo kiểu; hoàn tất thành công, chẩn đoán 0 |
| U24 | S24/A24, Q1/E1; đúng U01–U06 của C1 | Thu thập 6, đạt 6, trượt 0, bỏ qua 0, lỗi 0; mã thoát 0 |
| B24 | S24/A24, Q1/E1; sản phẩm từ đúng đầu vào đã đạt | Build hoàn tất thành công; có một wheel và một sdist phiên bản 0.1.0; tên, metadata, toàn bộ danh mục và điểm vào CLI khớp P1 |

Người đọc đối chiếu phong bì trước, đánh giá ba cổng đầu, rồi đọc B24 theo tiền đề Q1. **Sản phẩm đầu ra hoàn chỉnh** là biên bản quyết định sau, không phải cấu hình của một hệ thống CI:

```text
decision_record: QD-S24-A24
application: loichao
snapshot_id: S24
attempt_id: A24
policy_id: Q1
environment_id: E1
functional_contract: C1
artifact_contract: P1
envelope_ok: yes
gate_results:
  LINT: PASS, evidence L24, đủ phạm vi, vi phạm 0
  TYPE: PASS, evidence T24, đủ phạm vi, chẩn đoán 0
  UNIT: PASS, evidence U24, U01-U06 đạt đủ 6/6
  BUILD_ACCEPT: PASS, evidence B24, build hoàn tất và đủ P1
accepted_outputs:
  - loichao-0.1.0-py3-none-any.whl
  - loichao-0.1.0.tar.gz
overall_decision: CHẤP NHẬN TRONG PHẠM VI Q1
reason: Bốn cổng đều PASS với bằng chứng hợp lệ cùng S24/A24.
not_proven: Cài đặt độc lập, hành vi CLI đã đóng gói, phát hành ứng dụng.
```

Ba lựa chọn thiết kế có chủ đích:

1. **Gắn định danh vào từng bằng chứng và kết luận:** có thể truy ngược bốn nhãn L24/T24/U24/B24 về đúng S24/A24 thay vì ghép dấu xanh của bản chụp khác.
2. **Tách UNIT khỏi chấp nhận artifact:** sáu ca chỉ kiểm tra hàm thuần C1; B24 kiểm tra cấu trúc P1 nên không dùng kết quả UNIT để suy ra wheel đủ mô-đun.
3. **Ghi giới hạn ngay trong sản phẩm:** dòng `not_proven` ngăn việc hiểu “chấp nhận chất lượng theo Q1” thành “đã cài thử CLI” hoặc “đã phát hành”.

**Nhánh ngoại lệ độc lập:** nếu bộ hồ sơ S24/A24 không có T24 mà chỉ kèm báo cáo TYPE của S16/A16, bỏ kết luận đạt trên. TYPE của S24/A24 là `MISSING`, BUILD + ACCEPT là `BLOCKED` theo Q1; ngay cả khi có B24 thì chưa đủ điều kiện dùng nó để chấp nhận. Đầu ra thay thế phải ghi “chưa đủ bằng chứng để chấp nhận” và yêu cầu báo cáo TYPE đúng S24/A24, không đổi nhãn báo cáo cũ. Nhánh này chỉ thay một giả định của hồ sơ mẫu, không cộng kết quả với các tình huống S20–S23.

## Bài thực hành

Không chạy công cụ. Dùng C1, P1 và Q1 để ghi cho từng tình huống: trạng thái cổng liên quan, quyết định tổng thể, và bằng chứng hoặc nội dung cần bổ sung.

### Dữ liệu đề bài

Các báo cáo không được nêu là có vấn đề đều hợp lệ trong cùng bản chụp/lượt và đạt đầy đủ Q1. Mỗi tình huống là độc lập.

| Tình huống | Quan sát được cung cấp |
|---|---|
| 1 (A) | S30/A30 có LINT, TYPE đạt; UNIT có mã thoát 5, `collected=0`; cổng cuối chưa xét |
| 2 (B) | S31/A31 có LINT đạt; báo cáo TYPE được đính kèm ghi S29/A29; UNIT đạt 6/6; cổng cuối chưa xét |
| 3 (C) | S32/A32 có ba cổng đầu đạt; build hoàn tất nhưng chỉ ghi một wheel, không có sdist |
| 4 (D) | S33/A33 có ba cổng đầu đạt; build hoàn tất, hai sản phẩm đúng tên; metadata của wheel ghi phiên bản `0.0.9` |
| 5 (E) | S34/A34 có LINT, TYPE đạt; UNIT ghi `PASS`, mã thoát 0, `collected=6`, `passed=5`, `failed=1`, `skipped=0`, `errors=0` |
| 6 (F) | S35/A35 có đủ báo cáo cùng lượt, LINT/TYPE đạt; UNIT có đủ U01–U06 đạt, không bỏ qua; build hoàn tất, hai sản phẩm và toàn bộ nội dung/metadata khớp P1 |

Sáu bài đi từ đọc điều kiện cổng cơ bản (1–2), đối chiếu ngoại lệ đóng gói (3–4), đến xử lý mâu thuẫn và tổng hợp quyết định (5–6). Với mỗi bài, đầu ra là ba dòng: `cổng và trạng thái`, `quyết định tổng thể`, `lý do và bằng chứng cần bổ sung`. Riêng bài 6, viết thêm một câu giới hạn của kết luận, không suy ra kiểm thử cài đặt hay phát hành.

Câu hỏi mở rộng: Nếu đổi yêu cầu để tên rỗng là lỗi đầu vào thay vì dùng `bạn`, có thể giữ nguyên C1 và sáu ca kiểm thử rồi chỉ thay kết luận không? Giải thích.

<details>
<summary>Đáp án gợi ý cho sáu bài thực hành và câu hỏi mở rộng</summary>

- **1 (A):** UNIT là `ERROR` với lý do không thu thập được ca theo quy ước Q1, cổng cuối `BLOCKED`. Chưa đủ bằng chứng để chấp nhận. Cần kết quả của đúng sáu ca C1, không chỉ một tiêu đề “không có ca trượt”.
- **2 (B):** TYPE của S31/A31 là `MISSING`; báo cáo S29/A29 không đáp ứng nghĩa vụ đó. Cổng cuối `BLOCKED`. Cần báo cáo kiểu đúng S31/A31 và đúng phạm vi.
- **3 (C):** BUILD + ACCEPT là `FAIL` vì thiếu một sản phẩm bắt buộc của P1. Không kết luận đạt chỉ dựa vào việc build kết thúc thành công. Quyết định là từ chối; cần bổ sung bằng chứng một sdist đáp ứng P1 của đúng S32/A32, không mượn sdist từ lượt khác.
- **4 (D):** BUILD + ACCEPT là `FAIL` do metadata sai phiên bản. Tên tệp đúng không bù được nội dung metadata không khớp. Quyết định là từ chối; hồ sơ đánh giá tiếp theo phải chứng minh metadata đúng phiên bản 0.1.0 của P1 và giữ phong bì nhất quán.
- **5 (E):** Bản ghi UNIT tự mâu thuẫn giữa nhãn/mã thoát với số ca trượt. Đánh dấu `ERROR`, không tin nhãn `PASS`; đồng thời nêu rõ báo cáo có ghi một ca trượt cần làm rõ. Cần bằng chứng nhất quán trước khi ra quyết định chất lượng cuối cùng. Cổng cuối là `BLOCKED`; quyết định hiện tại là chưa đủ bằng chứng để chấp nhận, không tự sửa số liệu cho thành đạt.
- **6 (F):** Chấp nhận theo Q1/P1 vì bốn cổng đều đạt với bộ báo cáo cùng lượt và sản phẩm đúng hợp đồng; không thiếu bằng chứng nào trong phạm vi Q1 đã cho. Không nâng kết luận thành “CLI đã được cài thử” hay “đã phát hành”.

Với câu hỏi mở rộng, thay đổi hành vi phải được phản ánh trong hợp đồng và bộ ca tương ứng, có phiên bản chính sách rõ ràng. Kết quả theo C1 cũ không trả lời được yêu cầu mới. Đây là thay đổi sản phẩm cần được xác nhận, không phải thao tác đổi nhãn kết quả.

</details>

## Lỗi thường gặp và cách sửa

| Sai lầm | Vì sao làm mất ý nghĩa bằng chứng? | Cách diễn đạt đúng trong thiết kế |
|---|---|---|
| Một cổng chung tên “check” không phân loại | Không biết thất bại ở mã, kiểu hay hành vi | Tách báo cáo và tiêu chí cho từng cổng |
| Chỉ nhìn mã thoát | Có thể sai phạm vi hoặc thiếu nội dung kiểm tra | Đối chiếu cả phạm vi, danh tính và báo cáo |
| Coi không có test là đạt | Không có bằng chứng hành vi | Yêu cầu bộ ca C1 được thu thập đầy đủ |
| Chỉ kiểm tra có tên tệp wheel | Không biết gói chứa gì hoặc đúng phiên bản không | Đối chiếu cả danh mục và metadata P1 |
| Coi cổng bị chặn là đạt | Tiền đề chưa thỏa, chưa có kết quả cổng đó | Giữ trạng thái `BLOCKED` riêng |
| Ghép kết quả của hai bản chụp | Không còn một đầu vào duy nhất cho quyết định | Gắn mọi báo cáo và artifact với bản chụp/lượt |
| Dùng cùng tiêu chí cho mọi dự án | Không phản ánh hợp đồng sản phẩm cụ thể | Viết rõ phạm vi và giới hạn của chính sách |

Một bản thiết kế pipeline tốt phải cho người khác đọc lại và trả lời được bốn câu: **đã xét bản mã nào, đã kiểm tra điều gì, bằng chứng nào xác nhận kết quả, và điều gì còn nằm ngoài phạm vi**. Bốn cổng LINT, TYPE, UNIT và BUILD + ACCEPT chỉ phát huy tác dụng khi các câu trả lời này nhất quán.

## Câu hỏi tự kiểm tra

1. LINT không có vi phạm có chứng minh `render_name` trả về lời chào đúng C1 không? Vì sao?
2. TYPE khác UNIT ở loại sai sót có thể phát hiện như thế nào?
3. Vì sao nhãn môi trường `E1` trong dữ liệu bài học không thay thế bản mô tả môi trường của dự án thực?
4. `BLOCKED` khác `FAIL` ở thông tin mà người đọc được phép suy ra là gì?
5. Vì sao wheel có tên `py3-none-any` vẫn không chứng minh ứng dụng đã được kiểm thử trên mọi phiên bản Python?
6. Cổng BUILD + ACCEPT đạt có đồng nghĩa CLI đã chạy đúng sau khi cài đặt hoặc ứng dụng đã được phát hành không?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. **Không.** LINT đối chiếu mã với quy tắc và phạm vi đã chọn, không xác nhận giá trị lời chào. Sai dấu câu hoặc sai tên thay thế cần được phát hiện qua bộ ca C1 ở UNIT.
2. **TYPE kiểm tra hợp đồng kiểu tĩnh; UNIT kiểm tra hành vi của các ca cụ thể.** Trả về số nguyên trong hàm khai báo `str` là lỗi kiểu; trả về `"Chào!"` vẫn là chuỗi nhưng sai C1. Vì thế không thể bỏ một cổng vì cổng kia đạt.
3. **E1 chỉ là nhãn đã được đề quy ước là cố định.** Dự án thực cần phiên bản công cụ, phụ thuộc, cấu hình và môi trường cụ thể để biết kết quả phụ thuộc vào điều gì; một nhãn trống thông tin không giúp tái lập hay đối chiếu phạm vi.
4. **BLOCKED nói điều kiện tiền đề chưa thỏa; FAIL nói đã quan sát được một điều kiện chất lượng không đạt.** UNIT trượt khiến cổng cuối bị chặn trong Q1, nhưng chưa chứng minh bản mã không thể tạo distribution.
5. **Tên wheel biểu thị thông tin tương thích khai báo, không phải danh sách những môi trường đã kiểm thử.** Bằng chứng của Q1 chỉ bao phủ môi trường đã chốt; không mở rộng kết luận sang các phiên bản Python chưa có kết quả tương ứng.
6. **Không.** Cổng cuối của bài chỉ xác nhận build và cấu trúc P1 từ đúng đầu vào. Chưa có bằng chứng cài đặt độc lập, hành vi CLI đã đóng gói hay hành động phát hành, nên các nội dung đó phải nằm ngoài kết luận.

</details>

## Checklist trước khi xuất bản

Checklist dùng để nghiệm thu bản thiết kế và biên bản chất lượng ngoại tuyến, không phải yêu cầu xuất bản gói hay vận hành CI thật.

- [ ] Mỗi quyết định ghi được `snapshot_id`, `attempt_id`, `policy_id`, `environment_id` và nhãn báo cáo liên quan.
- [ ] Phong bì của cả bốn cổng khớp nhau; không dùng kết quả của bản chụp hay lượt khác.
- [ ] LINT bao phủ `src/loichao/` và `tests/`, đúng chính sách Q1, không tự sửa mã và không còn vi phạm.
- [ ] TYPE xác nhận đủ phạm vi ứng dụng, đúng chính sách kiểu, hoàn tất thành công và không còn chẩn đoán.
- [ ] UNIT liệt kê đủ U01–U06, xác nhận 6/6 đạt, không bỏ qua và bảng đếm nhất quán với trạng thái công cụ.
- [ ] Báo cáo lỗi, thiếu hoặc mâu thuẫn được giữ là ERROR/MISSING thích hợp, không đổi thành PASS vì không thấy thêm lỗi.
- [ ] Chỉ xem xét BUILD + ACCEPT khi ba cổng đầu đạt với bằng chứng hợp lệ theo Q1; nếu chưa đạt thì ghi BLOCKED.
- [ ] Biên bản sản phẩm xác nhận đúng một wheel, một sdist, tên và phiên bản metadata, mô-đun và điểm vào CLI theo P1.
- [ ] Các trường hợp biên tên rỗng, toàn khoảng trắng, chữ có dấu và giữ hoa/thường được gắn với đúng ca C1.
- [ ] Kết luận nêu nguyên nhân đạt/không đạt và ghi rõ chưa đánh giá cài đặt CLI độc lập hoặc phát hành ứng dụng.

## Tài liệu tham khảo

- [Ruff: The Ruff Linter](https://docs.astral.sh/ruff/linter/) — Tra cứu vai trò linter, lựa chọn quy tắc và cách diễn giải mã thoát theo chế độ sử dụng.
- [mypy: Getting started](https://mypy.readthedocs.io/en/stable/getting_started.html) — Tra cứu kiểm tra kiểu tĩnh và ảnh hưởng của chú thích kiểu đến phạm vi phân tích.
- [pytest 8.3.x: Exit codes](https://docs.pytest.org/en/8.3.x/reference/exit-codes.html) — Đối chiếu các mã kết thúc, đặc biệt trường hợp không thu thập được ca kiểm thử trong phiên bản tài liệu được bài sử dụng.
- [PyPA build: tài liệu chính thức](https://build.pypa.io/en/stable/) — Tra cứu vai trò build frontend và quan hệ với backend tạo distribution.
- [PyPA: Binary distribution format](https://packaging.python.org/en/latest/specifications/binary-distribution-format/) — Tra cứu cấu trúc wheel và các tệp metadata bắt buộc, phân biệt đặc tả chung với hợp đồng P1 riêng của dự án.
