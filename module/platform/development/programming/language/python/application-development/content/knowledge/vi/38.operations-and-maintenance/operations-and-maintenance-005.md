# Cập nhật phụ thuộc, vá lỗi và kiểm tra tương thích

> **Trọng tâm bài học:** Lập đề xuất vá phụ thuộc bằng cách nối advisory, danh mục runtime, giao ràng buộc và hồ sơ tương thích của ứng dụng Python. **Nguyên tắc cốt lõi:** Một ứng viên thỏa metadata chỉ đủ để duyệt hướng xử lý; quyết định phát hành phải giữ trạng thái chặn khi bằng chứng về artifact, hành vi hoặc vận hành còn thiếu.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt khai báo phụ thuộc, ràng buộc, bản khóa và danh mục thực tế của một bản phát hành.
- Đọc phạm vi phiên bản, xác định phụ thuộc trực tiếp và bắc cầu, tính giao các điều kiện tương thích.
- Chuyển thông báo vá lỗi thành đề xuất thay đổi có chủ sở hữu, phạm vi và bằng chứng cần bổ sung.
- Tách “thỏa metadata” khỏi “ứng dụng hoạt động đúng” và “đủ điều kiện phát hành”.
- Thiết kế hồ sơ xác nhận cho CLI, API, cơ sở dữ liệu, tác vụ nền và lớp phục vụ WSGI/ASGI mà không cần thực thi trong bài này.

## 1. Bối cảnh và phạm vi

Một ứng dụng Python có thể đồng thời cung cấp công cụ dòng lệnh, API web và tác vụ nền. Một thay đổi nhỏ trong thư viện dùng chung vì thế có thể ảnh hưởng nhiều đường đi nghiệp vụ. Mục tiêu bảo trì không phải là đưa mọi gói lên số phiên bản lớn nhất, mà là xử lý vấn đề đã xác định bằng một tập thay đổi có thể giải thích, kiểm chứng và quay lui có kiểm soát.

Bài học thuộc phạm vi xây dựng và phát hành ứng dụng Python: quản lý môi trường, phụ thuộc, tích hợp cơ sở dữ liệu, API, tác vụ nền và máy chủ WSGI hoặc ASGI. Trọng tâm là lập kế hoạch cập nhật phòng thủ và đánh giá bằng chứng tương thích.

> **Giới hạn thực hành:** Toàn bộ tên gói, advisory, phiên bản ứng dụng, bản ghi khóa và báo cáo tình huống bên dưới là dữ liệu hư cấu do nhóm đào tạo sở hữu. Chỉ đọc và đối chiếu văn bản tĩnh. Không tìm các gói này trên kho, không tải, cài, build, quét, khởi chạy ứng dụng hay thực thi kiểm thử. Không có mục tiêu, dịch vụ trực tiếp hoặc yêu cầu tái hiện lỗ hổng. Các kết quả “kỳ vọng” không phải kết quả công cụ đã chạy.

Kiến thức đầu vào: môi trường ảo, vai trò của tệp khai báo phụ thuộc, khái niệm phiên bản Python và kiểm thử hồi quy. Không cần kiến thức khai thác bảo mật.

## 2. Cập nhật điều gì và dựa vào hồ sơ nào?

### 2.1. Tách mục đích của thay đổi

**Cập nhật phụ thuộc** là thay đổi phiên bản của một hay nhiều thành phần. **Vá lỗi** nhắm tới một lỗi đã biết, có thể là lỗi chức năng hoặc vấn đề an toàn. **Di chuyển phiên bản lớn** thường còn bao gồm thay đổi API, cấu hình hoặc cách tích hợp. Ba công việc này có thể liên quan nhưng không nên mặc định gộp thành một đợt.

Một đề xuất tốt trả lời được: vấn đề nào cần giải quyết, vì sao thành phần đó có mặt, phiên bản nào đáp ứng mục tiêu và những thành phần nào thực sự phải đổi cùng nó. Nếu bản vá cùng nhánh đã đáp ứng yêu cầu, việc thay cả framework và Python trong cùng đề xuất sẽ làm khó việc phân biệt nguyên nhân khi có hồi quy.

Không suy ra mức rủi ro chỉ từ chữ “patch”, “minor” hay “major”. Đọc chính sách phiên bản và ghi chú phát hành của từng dự án. Số phiên bản không tự chứng minh rằng hành vi, hiệu năng hoặc tích hợp của ứng dụng được giữ nguyên.

### 2.2. Bốn hồ sơ không thay thế cho nhau

| Hồ sơ | Câu hỏi nó trả lời | Giới hạn |
|---|---|---|
| Khai báo phụ thuộc | Ứng dụng cần gói nào, cho phép khoảng nào, chọn extra nào? | Một khoảng cho phép không xác định duy nhất bản phát hành |
| Ràng buộc bổ sung | Trong ngữ cảnh này, phiên bản nào được phép lựa chọn? | Không phải danh sách thành phần chắc chắn có mặt |
| Bản khóa theo công cụ | Tập phiên bản và artifact nào đã được chọn cho các môi trường được mô tả? | Phải biết định dạng, công cụ và phạm vi nền tảng mà bản khóa bao phủ |
| Danh mục bản phát hành | Artifact đang được xét thực sự chứa những thành phần nào? | Không tự nói rằng các thành phần đó hợp với nghiệp vụ |

Trong pip, constraint giới hạn lựa chọn phiên bản nhưng việc nêu tên gói trong constraint không tự yêu cầu cài gói đó. Constraint cũng không phải cách phủ nhận yêu cầu phụ thuộc do gói khác khai báo. Xem [pip User Guide: Constraints Files](https://pip.pypa.io/en/stable/user_guide/#constraints-files).

Đối với ứng dụng, cần gắn bản khóa với mã nguồn, cấu hình, Python, hệ điều hành, kiến trúc và artifact phát hành. Một bản khóa được sinh cho ngữ cảnh khác không mặc nhiên là bằng chứng tái lập cho production. Đối với thư viện phân phối cho bên khác, khai báo khoảng tương thích và bản khóa môi trường phát triển có vai trò khác nhau; không bê nguyên quyết định khóa của ứng dụng thành cam kết cho mọi người dùng thư viện.

### 2.3. Tính toàn vẹn không đồng nghĩa đã vá

Bản ghi nguồn artifact và digest giúp đối chiếu đúng nội dung đã duyệt. Một artifact có digest đúng vẫn có thể chứa phiên bản nằm trong phạm vi advisory. Ngược lại, một số phiên bản đã sửa lỗi nhưng lấy từ nguồn chưa được duyệt cũng chưa đủ điều kiện tiếp nhận.

Tài liệu pip mô tả chế độ kiểm tra hash yêu cầu các dependency được khai báo đầy đủ và ghim phiên bản; không chỉ thêm hash cho một gói trực tiếp rồi coi cả đồ thị đã được bảo vệ. Đây là kiến thức về công cụ, không phải yêu cầu chạy cài đặt trong bài. Xem [pip: Secure installs](https://pip.pypa.io/en/stable/topics/secure-installs/).

Trong kế hoạch bảo trì, hãy tách ba câu hỏi:

1. Đúng thành phần và nội dung đã duyệt chưa?
2. Thành phần đó có đáp ứng mục tiêu khắc phục đã xác định không?
3. Toàn bộ ứng dụng có giữ được các hợp đồng cần thiết không?

## 3. Đọc điều kiện tương thích trước khi chọn ứng viên

### 3.1. Khoảng phiên bản là tập điều kiện

Trong cú pháp phiên bản Python, các mệnh đề cách nhau bằng dấu phẩy là quan hệ **và**. Với các phiên bản phát hành cuối thông thường trong bài: `>=1.8,<2` nhận các bản từ 1.8 đến trước 2; `~=1.8.4` tương ứng `>=1.8.4,==1.8.*`, còn `~=1.8` tương ứng `>=1.8,==1.*`. Không được bỏ qua khác biệt số thành phần của `~=`. Xem [PyPA: Version specifiers](https://packaging.python.org/en/latest/specifications/version-specifiers/#compatible-release).

Các ví dụ bên dưới chỉ dùng phiên bản cuối; không suy rộng bảng thành quy tắc đầy đủ cho pre-release, post-release hoặc local version.

| Điều kiện của tình huống | 1.8.2 | 1.8.5 | 1.9.2 | 2.0.0 |
|---|---|---|---|---|
| `>=1.8,<2` | Nhận | Nhận | Nhận | Loại |
| `>=1.8,<1.9` | Nhận | Nhận | Loại | Loại |
| `>=1.8.5,<2` | Loại | Nhận | Nhận | Loại |
| Đồng thời thỏa cả ba hàng | Loại | Nhận | Loại | Loại |

Nếu hai yêu cầu không có giao, cần thay đổi có chủ đích ở thành phần liên quan hoặc dừng đề xuất. Không xóa ràng buộc chỉ để báo cáo chuyển màu xanh.

pip giải quyết dependency bằng cách tìm tổ hợp phiên bản, có thể phải quay lại các lựa chọn trước đó; khả năng backtracking của resolver được đưa vào pip 20.3. Tổ hợp giải được chỉ là một tầng bằng chứng, không phải chứng nhận đúng nghiệp vụ. Xem [pip: Dependency Resolution](https://pip.pypa.io/en/stable/topics/dependency-resolution/).

### 3.2. Phiên bản Python và nền tảng là điều kiện riêng

`Requires-Python` mô tả những phiên bản Python mà distribution tuyên bố tương thích. Nó khác với điều kiện phiên bản của chính dependency. Một gói phù hợp khoảng phụ thuộc vẫn có thể không phù hợp Python của ứng dụng. Xem [PyPA: Requires-Python](https://packaging.python.org/en/latest/specifications/core-metadata/#requires-python).

Đừng dừng ở số Python. Wheel có các compatibility tag cho Python, ABI và nền tảng; có bản dành cho một môi trường không chứng minh có bản phù hợp môi trường khác. Xem [PyPA: Platform compatibility tags](https://packaging.python.org/en/latest/specifications/platform-compatibility-tags/).

Trong phiếu cập nhật nên có ít nhất:

- Phiên bản Python đầy đủ, implementation và tập phiên bản mà sản phẩm cam kết hỗ trợ.
- Hệ điều hành, kiến trúc, thư viện hệ thống liên quan và loại artifact được chấp nhận.
- Các extra, nhóm runtime, nhóm kiểm thử và nhóm công cụ tạo artifact.
- Các thành phần ngoài Python: phiên bản máy chủ dữ liệu, giao thức hàng đợi, cấu hình vận hành và hợp đồng API.

Bài này đối chiếu metadata ở mức CPython 3.11 và 3.12. Một hồ sơ phát hành thật còn cần bản vá Python cụ thể và chi tiết nền tảng; không xem dữ liệu rút gọn này là bản mô tả triển khai hoàn chỉnh.

### 3.3. Marker và extra làm thay đổi đồ thị

Environment marker quyết định khi nào một yêu cầu áp dụng; extra thêm các phụ thuộc tùy chọn vào phụ thuộc cơ sở. Vì vậy, cùng tên ứng dụng nhưng chọn extra khác hoặc nền tảng khác có thể cho đồ thị khác. Xem [PyPA: Dependency specifiers](https://packaging.python.org/en/latest/specifications/dependency-specifiers/#concepts).

Ví dụ khai báo hư cấu sau chỉ để đọc, không phải tệp cài đặt:

```text
hoc-cli-color>=0.4,<0.5 ; sys_platform == "win32"
hoc-web[metrics]>=2.4,<2.5
```

Dòng đầu chỉ áp dụng khi marker đúng. Dòng thứ hai có thể thêm dependency do extra `metrics` khai báo. Bỏ extra khỏi phép so sánh có thể che mất một thành phần bị ảnh hưởng. Ngược lại, không nên đưa một gói chỉ dành cho Windows vào kết luận danh mục runtime Linux nếu không có bằng chứng nó thực sự có mặt.

## 4. Từ advisory đến quyết định ưu tiên

Một advisory là đầu vào cần đối chiếu, không phải chỉ thị tự động sửa mọi môi trường. Với hồ sơ do tổ chức sở hữu hoặc thông báo từ nguồn chính thức, ghi lại:

- Tên distribution và hệ sinh thái; tránh nhầm tên import với tên gói.
- Phạm vi phiên bản được thông báo ảnh hưởng; phiên bản sửa trên nhánh được duy trì.
- Nguồn, thời điểm nhận, lần sửa thông tin và người chịu trách nhiệm xác nhận.
- Thành phần nằm ở runtime, công cụ tạo artifact, môi trường kiểm thử hay không xuất hiện trong bản phát hành đang xét.
- Chức năng liên quan có được ứng dụng sử dụng không, dựa trên hồ sơ thiết kế và cấu hình đã duyệt.
- Mức ưu tiên nội bộ, hạn xử lý và bằng chứng còn thiếu.

Không cần tái hiện vấn đề để lập phiếu vá. Không suy luận “an toàn” từ việc chưa có lỗi vận hành, chưa thấy đường gọi trong một báo cáo, hoặc một lần đối chiếu không phát hiện advisory. Khi thiếu dữ kiện về phạm vi sử dụng, trạng thái đúng là **chưa xác định**, không phải **không ảnh hưởng**.

Có thể phân loại hồ sơ như sau:

| Kết luận | Bằng chứng tối thiểu | Việc tiếp theo trong kế hoạch |
|---|---|---|
| Có thành phần thuộc phạm vi ảnh hưởng | Đúng danh tính gói, phiên bản và bản phát hành | Chọn ứng viên khắc phục, đánh giá tương thích |
| Không khớp phạm vi advisory đang xét | Đối chiếu có nguồn và môi trường rõ ràng | Ghi lý do; không diễn đạt thành “không có mọi rủi ro” |
| Chưa xác định | Thiếu inventory, metadata hoặc thông tin nhánh sửa | Có người bổ sung hồ sơ và hạn xem xét lại |
| Hoãn có kiểm soát | Lý do, người chấp thuận, biện pháp hạn chế và thời hạn | Theo dõi đến khi có phương án thay thế được duyệt |

Mức nghiêm trọng của thông báo, mức sử dụng của ứng dụng và khả năng triển khai bản sửa cùng đóng góp vào ưu tiên. Giảm tác động bằng cấu hình được duyệt có thể là biện pháp tạm thời, nhưng không được ghi thành “đã vá” nếu phiên bản bị ảnh hưởng vẫn còn.

### Luồng quyết định trên hồ sơ tĩnh

Sơ đồ mô tả cách lập phiếu, không yêu cầu chạy ứng dụng hoặc công cụ. Mỗi nhánh kết thúc ở một hồ sơ có điều đã biết, điều còn thiếu và người chịu trách nhiệm.

```mermaid
flowchart TD
    A["Advisory hư cấu và bản ghi R17"] --> B["Xác định thành phần và các cạnh dependency"]
    B --> C["Đối chiếu khoảng phiên bản và Python"]
    C --> D{"Có ứng viên thỏa mọi điều kiện?"}
    D -->|Không| E["Ghi trạng thái chặn và người bổ sung phương án"]
    D -->|Có| F["Lập đề xuất khóa với diff giải thích được"]
    F --> G["Liệt kê bằng chứng artifact và hợp đồng còn thiếu"]
    E --> H["Bàn giao quyết định cùng hạn xem lại"]
    G --> H
```

## 5. Sản phẩm mẫu: chọn bản vá cho ứng dụng Sổ Tay

### 5.1. Phạm vi dữ liệu

Nhóm đào tạo sở hữu ứng dụng hư cấu **Sổ Tay**, bản phát hành `R17`. Nó có CLI xuất báo cáo, API qua ASGI, tác vụ nền tổng hợp dữ liệu và lớp truy cập cơ sở dữ liệu. Nhóm cam kết hỗ trợ CPython 3.11 và 3.12 trên một nền tảng Linux x86_64 đã quy định nội bộ. Không có extra tùy chọn trong ca này.

Đồ thị nhỏ dưới đây có đúng bốn dependency runtime, không lược bỏ cạnh trong phạm vi mô hình. Công cụ phát triển và công cụ tạo artifact không thuộc bộ dữ liệu này. Trong một sản phẩm thật, chúng cần hồ sơ riêng.

```text
Sổ Tay R17
├── hoc-web 2.4.1 ──────┐
├── hoc-job 1.6.0 ──────┼── hoc-codec 1.8.2
└── hoc-db 3.2.0        │
                       └── dùng chung một phiên bản trong môi trường
```

Các tên `hoc-*` hoàn toàn hư cấu. Không coi chúng là thư viện cần tìm hoặc cài đặt.

### 5.2. Bản ghi khóa trước thay đổi

Đây là **định dạng hồ sơ đào tạo tự định nghĩa**, không phải `pylock.toml`, requirements hay đầu ra pip. `artifact_ref` chỉ là mã tham chiếu trong sổ đăng ký nội bộ giả định, không phải hash. Không có nội dung artifact hoặc bằng chứng mật mã trong bài.

```yaml
record_type: training-lock-snapshot
record_id: LOCK-R17
application_release: R17
python_lines: ["3.11", "3.12"]
platform_record: LINUX-X64-CLASSROOM
selected_extras: []
packages:
  - name: hoc-web
    version: "2.4.1"
    relationship: direct
    requires_python: ">=3.10,<3.13"
    requires: ["hoc-codec>=1.8,<2"]
    artifact_ref: ART-WEB-241
  - name: hoc-job
    version: "1.6.0"
    relationship: direct
    requires_python: ">=3.10,<3.13"
    requires: ["hoc-codec>=1.8,<1.9"]
    artifact_ref: ART-JOB-160
  - name: hoc-db
    version: "3.2.0"
    relationship: direct
    requires_python: ">=3.10,<3.13"
    requires: []
    artifact_ref: ART-DB-320
  - name: hoc-codec
    version: "1.8.2"
    relationship: transitive
    requires_python: ">=3.10,<3.13"
    requires: []
    artifact_ref: ART-CODEC-182
```

Nhận xét: `hoc-codec` không phải dependency trực tiếp của ứng dụng nhưng vẫn có mặt trong bản ghi runtime. Cả API và tác vụ nền cùng ràng buộc một phiên bản của nó; sửa một dòng khai báo của ứng dụng chưa đủ để biết cả hai cạnh đều hợp lệ.

### 5.3. Advisory và danh sách ứng viên được cung cấp

```yaml
record_type: fictional-advisory
advisory_id: TRAIN-ADV-017
source_record: TRAINING-SECURITY-BULLETIN-017
package: hoc-codec
affected_versions: ">=1.8,<1.8.5"
remediated_candidates_in_this_case: ["1.8.5", "1.9.2", "2.0.0"]
internal_priority: high
usage_record: USED-BY-CLI-API-WORKER
owner_role: application-maintainer
handling_target: "Trong 24 giờ kể từ lúc tiếp nhận T0 của tình huống"
```

Mức ưu tiên và mốc 24 giờ là chính sách giả định của ca học tập, không phải tiêu chuẩn áp dụng cho mọi advisory. Thông báo chỉ cung cấp metadata cần lập kế hoạch, không mô tả kỹ thuật gây lỗi.

| Ứng viên `hoc-codec` | `Requires-Python` trong dữ liệu | Ghi chú thay đổi giả định | Hồ sơ artifact |
|---|---|---|---|
| 1.8.5 | `>=3.10,<3.13` | Bản sửa cùng nhánh; không đổi định dạng báo cáo theo ghi chú | Có tham chiếu `ART-CODEC-185` cho cả hai dòng Python của ca |
| 1.9.2 | `>=3.10,<3.13` | Có thêm tính năng, đã sửa vấn đề trong advisory | Có tham chiếu `ART-CODEC-192` cho cả hai dòng Python của ca |
| 2.0.0 | `>=3.12,<3.14` | Thay đổi giao diện cấu hình | Chỉ có hồ sơ cho dòng Python 3.12 của ca |

Trong metadata ứng viên của ca, cả ba bản `hoc-codec` đều có danh sách dependency rỗng; metadata của ba gói cha giữ nguyên như `LOCK-R17`. Bảng chỉ nói các tham chiếu được cung cấp trong bài. Người học chưa xác minh artifact, chưa đọc nội dung gói và chưa có kết quả chạy ứng dụng.

### 5.4. Lập luận lựa chọn

Đối với `hoc-codec`, đồng thời cần:

```text
hoc-web yêu cầu:       [1.8,   2)
hoc-job yêu cầu:       [1.8,   1.9)
ra ngoài vùng ảnh hưởng đã nêu, trong nhánh hiện tại:
                      [1.8.5, 2)
giao của các khoảng:  [1.8.5, 1.9)
```

Trong **ba ứng viên được cấp**, chỉ `1.8.5` nằm trong giao này và hỗ trợ cả hai dòng Python đã cam kết. Vì vậy, đề xuất có phạm vi nhỏ nhất trong bộ dữ liệu là giữ nguyên `hoc-web`, `hoc-job`, `hoc-db` và chọn `hoc-codec 1.8.5`.

Không chọn `1.9.2` chỉ vì nó đã sửa lỗi: nó vi phạm `<1.9` của `hoc-job`. Không chọn `2.0.0` chỉ vì số lớn nhất: nó vi phạm cả hai khoảng dependency và bỏ Python 3.11 trong dữ liệu. Bỏ hỗ trợ Python 3.11 là thay đổi cam kết sản phẩm, không phải chỉnh sửa ngầm trong phiếu vá.

Kết luận này không khẳng định `1.8.5` tương thích hành vi. Nó là ứng viên hợp lệ về metadata để tiếp tục đánh giá. Cũng không suy ra mọi bản lớn hơn `1.8.5` đều thích hợp, hay ứng dụng đã hết mọi vấn đề an toàn.

### 5.5. Bản ghi thay đổi đề xuất

Phần còn lại của `LOCK-R17` giữ nguyên; phần thay đổi được biểu diễn bằng hồ sơ tĩnh sau, chưa phải bản khóa đã tạo bằng công cụ:

```yaml
record_type: training-lock-proposal
proposal_id: LOCK-R18-PROPOSED
based_on: LOCK-R17
changes:
  - name: hoc-codec
    from_version: "1.8.2"
    to_version: "1.8.5"
    from_artifact_ref: ART-CODEC-182
    to_artifact_ref: ART-CODEC-185
unchanged_packages:
  hoc-web: "2.4.1"
  hoc-job: "1.6.0"
  hoc-db: "3.2.0"
python_lines: ["3.11", "3.12"]
selected_extras: []
status: proposed-not-released
```

Một hồ sơ review cần giải thích được mọi thay đổi ngoài dự kiến: gói mới, gói biến mất, nguồn artifact đổi, extra đổi hoặc dòng Python thay đổi. Nếu đề xuất chỉ vá `hoc-codec` nhưng đồ thị lại đổi mười thành phần, chưa thể duyệt bằng lý do “công cụ tự chọn”.

### 5.6. Phân tích thiết kế và nhánh ngoại lệ

Sản phẩm đầu-cuối của ca là bộ hồ sơ liên kết `LOCK-R17 → TRAIN-ADV-017 → LOCK-R18-PROPOSED → expected-training-review → PATCH-TRAIN-017`. Đọc dữ kiện ở mục 5, nhận báo cáo kỳ vọng tại mục 6.2 và phiếu bàn giao đã điền tại mục 8.1 để thấy đầy đủ đầu vào, thay đổi, kết luận và quyết định. Đây là sản phẩm phân tích tĩnh hoàn chỉnh, không phải bản phát hành hay chương trình cần chạy.

Ba quyết định thiết kế cần bảo vệ khi review:

1. **Tính giao cả hai cạnh cha trước khi chọn bản sửa:** `hoc-job<1.9` loại `1.9.2` dù bản này nằm ngoài khoảng ảnh hưởng. Cách chọn theo toàn đồ thị tránh chỉ tối ưu một dependency và làm mâu thuẫn yêu cầu còn lại.
2. **Giữ nguyên phạm vi sản phẩm:** đề xuất chỉ đổi `hoc-codec`, giữ CPython 3.11/3.12, extra và ba gói trực tiếp. Diff hẹp giúp người phê duyệt xác định điều gì cần giải thích, không che một lần di chuyển nền tảng trong phiếu vá.
3. **Tách tham chiếu khỏi bằng chứng:** mã `ART-CODEC-185` nhận diện hồ sơ ứng viên, không xác minh nội dung hay hành vi. Vì thế báo cáo vẫn để `NOT_VERIFIED`, `NOT_EXECUTED` và quyết định `HOLD_PENDING_EVIDENCE`, thay vì tạo cảm giác đã kiểm thử.

**Nhánh biên độc lập:** nếu yêu cầu của `hoc-job` là `>=1.8,<1.8.5` trong khi mục tiêu vẫn cần ra khỏi khoảng `>=1.8,<1.8.5`, giao điều kiện là rỗng. Đầu ra phải là phiếu chặn, nêu cạnh gây xung đột và vai trò bảo trì cần cung cấp phương án được hỗ trợ; không tạo đề xuất khóa “đạt” bằng cách xóa giới hạn. Biến thể này không thay dữ kiện R17 của sản phẩm mẫu.

## 6. Đọc báo cáo: biết điều gì và chưa biết điều gì?

### 6.1. Giới hạn của báo cáo công cụ

Theo tài liệu pip, `pip check` kiểm tra sự tương thích dependency của các gói đã cài; ví dụ thành công có mã thoát 0, thiếu dependency hoặc sai phiên bản có mã thoát 1. Chức năng đó không thay cho kiểm thử hợp đồng CLI/API của ứng dụng. Bài này không gọi công cụ và không có môi trường cài đặt để kiểm tra. Xem [pip: pip check](https://pip.pypa.io/en/stable/cli/pip_check/).

Installation Report được bổ sung ở pip 22.2; từ pip 23.0 định dạng ổn định mang `version: "1"`. Nó ghi các thành phần đã hoặc sẽ được chọn và có `pip_version`, nhưng không phải định dạng lock file để đưa trở lại trình cài đặt. Xem [pip: Installation Report](https://pip.pypa.io/en/stable/reference/installation-report/).

Khi đọc hồ sơ công cụ được cung cấp trong một công việc thật, kiểm tra schema, phiên bản công cụ, môi trường, thời điểm và bản mã nguồn mà hồ sơ nói tới. Không dùng trường `is_direct` của Installation Report để suy ra “dependency trực tiếp của ứng dụng”: trường này nói về direct URL reference; `requested` mới biểu thị yêu cầu được người dùng nêu rõ trong ngữ cảnh báo cáo đó. Cả hai vẫn cần đối chiếu nguồn khai báo. Chi tiết nằm trong [đặc tả Installation Report](https://pip.pypa.io/en/stable/reference/installation-report/#specification).

### 6.2. Báo cáo kỳ vọng của phép đối chiếu trên giấy

Bản ghi dưới đây **do người soạn đặt ra làm đáp án**, không phải output pip và không phải kết quả quét hay kiểm thử:

```yaml
record_type: expected-training-review
proposal_id: LOCK-R18-PROPOSED
method: static-record-comparison-only
results:
  dependency_ranges: PASS_FOR_GIVEN_RECORDS
  python_lines: PASS_FOR_GIVEN_RECORDS
  TRAIN-ADV-017: OUTSIDE_STATED_AFFECTED_RANGE
  changed_runtime_packages: 1
  artifact_references: PRESENT_IN_TRAINING_DATA
  artifact_integrity: NOT_VERIFIED
  runtime_contracts: NOT_EXECUTED
  database_compatibility: NOT_EXECUTED
  operational_observation: NOT_AVAILABLE
release_decision: HOLD_PENDING_EVIDENCE
```

Điểm quan trọng là dòng cuối vẫn **HOLD**. Có thể duyệt hướng xử lý và phân công người bổ sung bằng chứng, nhưng chưa thể đánh dấu bản phát hành sẵn sàng. “Không còn khớp một khoảng advisory đã nêu” hẹp hơn rất nhiều so với “ứng dụng an toàn”.

## 7. Thiết kế hồ sơ tương thích cho ứng dụng Python

Tương thích có nhiều tầng. Với Sổ Tay, người học chỉ lập ma trận dưới đây và đối chiếu các hợp đồng đã cho; không thực hiện các phép thử. Trong công việc thật, mỗi kết quả cần gắn với artifact, môi trường, dữ liệu được phép sử dụng và người xác nhận.

| Tầng bằng chứng | Hợp đồng lành tính cần giữ trong tình huống | Nội dung báo cáo kỳ vọng | Trạng thái hiện có |
|---|---|---|---|
| Đồ thị dependency | Bốn gói, đúng các cạnh đã cấp, đúng hai dòng Python | Không cạnh nào vượt khoảng; chỉ một gói đổi | Có thể kết luận từ hồ sơ tĩnh |
| CLI | Bộ dữ liệu mẫu có 3 công việc hoàn tất | Báo cáo vẫn có `total=3`, `completed=3`; mã kết thúc kỳ vọng 0 | Chưa thực thi |
| API | Một bản ghi công việc mẫu có mã `TASK-001` | Tên trường, kiểu dữ liệu, mã trạng thái thành công giữ hợp đồng đã duyệt | Chưa thực thi |
| Cơ sở dữ liệu | Dữ liệu mẫu giữ được mã, trạng thái và thời gian có múi giờ | Không mất trường, không ghi trùng; ranh giới transaction không đổi | Chưa thực thi |
| Tác vụ nền | Cùng mã tác vụ mẫu có thể xuất hiện lặp trong hồ sơ đầu vào | Quy tắc idempotency vẫn cho đúng một kết quả nghiệp vụ | Chưa thực thi |
| Lớp ASGI | Vòng đời ứng dụng và quản lý tài nguyên theo thiết kế hiện có | Không đổi hợp đồng startup/shutdown, cấu hình tiến trình đã duyệt | Chưa thực thi |
| Phi chức năng | Giới hạn tài nguyên của ứng dụng được giữ | Có số liệu so sánh với baseline, không chỉ nhận xét “có vẻ ổn” | Chưa có số liệu |

Không cần lặp toàn bộ tích Descartes của mọi tham số, nhưng phải bao phủ mọi môi trường cam kết và những tương tác có rủi ro. Một dòng kết quả của Python 3.12 không đại diện cho Python 3.11. Kết quả CLI không thay cho worker, vì hai thành phần có vòng đời và cấu hình khác nhau.

Đối với ứng dụng dùng WSGI thay vì ASGI, thay hàng vòng đời bằng hợp đồng tương ứng của thiết kế đó. Không suy ra tương thích WSGI và ASGI chỉ vì cùng thư viện web; hồ sơ phải nói rõ server, adapter, chế độ đồng bộ/bất đồng bộ và cấu hình được dùng.

### Những thay đổi cần làm nổi bật trong review

- **API hoặc dữ liệu:** trường bị đổi kiểu, mặc định mới, định dạng thời gian hoặc serialization khác.
- **Cơ sở dữ liệu:** driver, transaction, pool kết nối, migration và khả năng tương thích với phiên bản ứng dụng cũ.
- **Tác vụ nền:** định dạng thông điệp, xử lý lặp, lịch tác vụ và hợp đồng giữa producer/consumer khác phiên bản.
- **Lớp phục vụ:** cấu hình worker, timeout, vòng đời tài nguyên và cách nạp cấu hình.
- **Đóng gói:** entry point CLI, tài nguyên đi kèm, dependency tùy chọn và artifact phù hợp nền tảng.

Đây là danh sách câu hỏi cho hồ sơ bảo trì, không phải kết luận rằng bản vá của ca làm thay đổi tất cả những phần này. Phạm vi kiểm chứng nên xuất phát từ release notes, đồ thị và cách ứng dụng sử dụng thành phần.

## 8. Viết kế hoạch vá có thể bàn giao

### 8.1. Mẫu phiếu đã điền cho Sổ Tay

| Trường | Nội dung đề xuất |
|---|---|
| Mã | `PATCH-TRAIN-017` |
| Mục tiêu | Đưa `hoc-codec` ra ngoài khoảng ảnh hưởng của `TRAIN-ADV-017` trong hồ sơ R17 |
| Phạm vi | Đề xuất `1.8.2 → 1.8.5`; không đổi Python, ba dependency trực tiếp, schema dữ liệu hoặc giao thức thông điệp |
| Lý do chọn | Là ứng viên duy nhất được cấp thỏa giao khoảng và hai dòng Python |
| Chủ sở hữu | Vai trò bảo trì ứng dụng chịu trách nhiệm; người review dependency và người phê duyệt phát hành là vai trò riêng |
| Mốc nội bộ | Xem xét trong 24 giờ kể từ T0; nếu thiếu bằng chứng phải báo trạng thái chặn, không tự cho là hoàn tất |
| Bằng chứng đã có | Hồ sơ khóa trước, metadata advisory, bảng ứng viên, phép đối chiếu tĩnh và đề xuất khóa sau |
| Bằng chứng còn thiếu | Artifact/digest đã xác minh; báo cáo hợp đồng theo ma trận; đánh giá vận hành và phương án phục hồi được duyệt |
| Điều kiện chấp nhận | Đúng mục tiêu vá; mọi thay đổi được giải thích; các hợp đồng bắt buộc có bằng chứng; có người chịu trách nhiệm quyết định |
| Quyết định hiện tại | Chấp nhận hướng đề xuất, chưa duyệt phát hành |

Cần phân biệt việc **duyệt kế hoạch** với **duyệt triển khai**. Người nhận phiếu phải biết công việc nào đã xong trên hồ sơ và công việc nào chưa được làm, không phải đoán từ một nhãn “PASS”.

### 8.2. Kế hoạch chuyển tiếp và quan sát, không thực hiện trong bài

Một kế hoạch phát hành có kiểm soát mô tả thứ tự xét duyệt, phạm vi tiếp nhận ban đầu và điểm dừng trước khi mở rộng. Gắn mọi giai đoạn với cùng artifact đã định danh; không dự kiến giải lại dependency một cách không kiểm soát ở từng môi trường.

Định nghĩa ngưỡng bằng số và nguồn số liệu, không viết “theo dõi nếu có bất thường”. Ví dụ chính sách hư cấu của Sổ Tay: báo cáo lỗi chức năng vượt 1% trong cửa sổ quan sát 15 phút hoặc xuất hiện sai lệch dữ liệu mẫu thì đề xuất dừng mở rộng và chuyển người phụ trách quyết định. Đây chỉ là điều kiện kế hoạch, chưa có số đo hay hoạt động quan sát nào được thực hiện. Mỗi sản phẩm cần ngưỡng riêng theo baseline, lưu lượng và hậu quả lỗi.

Báo cáo cần phân biệt không có lỗi với không có đủ quan sát. Một cửa sổ không có tác vụ nền nào không chứng minh worker tương thích.

### 8.3. Quay lui không chỉ là đổi số phiên bản

Phương án phục hồi cần nói tới artifact ứng dụng cũ, cấu hình, khả năng đọc dữ liệu và thông điệp mới. Khôi phục mã không tự khôi phục dữ liệu đã đổi. Nếu có thay đổi schema phá tương thích, quay lui ứng dụng có thể không còn là phương án hợp lệ; nên tách thay đổi đó khỏi phiếu vá này hoặc có kế hoạch được đánh giá riêng.

Trong ca học tập, quay về R17 đồng nghĩa đưa `hoc-codec 1.8.2` trở lại khoảng ảnh hưởng đã biết. Vì thế không coi “rollback thành công” là hoàn tất xử lý advisory. Kế hoạch phải nêu ai chấp thuận rủi ro tạm thời, có phương án tạm ngưng chức năng liên quan hay bản sửa thay thế nào được duyệt, và khi nào xem xét lại. Không tự động khôi phục bản có rủi ro chỉ vì đó là bản gần nhất.

### 8.4. Khi nào đóng phiếu?

Chỉ đề xuất đóng khi mục tiêu khắc phục đã được đối chiếu với **bản phát hành thực nhận**, bằng chứng tương thích gắn đúng artifact, thay đổi được phê duyệt, và trách nhiệm theo dõi sau thay đổi đã rõ. Nếu hoãn, giữ phiếu ở trạng thái có chủ sở hữu và hạn xem lại; “không làm gì thêm” không phải là trạng thái xử lý có kiểm soát.

Tách lịch cập nhật định kỳ khỏi các bản vá gấp. Các đợt nhỏ có diff rõ thường dễ review hơn đợt dồn nhiều tháng; tuy vậy, không cắt nhỏ một nhóm dependency mà tài liệu xác định phải thay đồng bộ. Duy trì hồ sơ lý do cho những giới hạn trên để người bảo trì sau biết vì sao chúng tồn tại.

## Lỗi thường gặp và cách sửa

| Kết luận vội | Vì sao chưa đúng | Cách sửa trong hồ sơ |
|---|---|---|
| “Là dependency bắc cầu nên ứng dụng không bị ảnh hưởng” | Thành phần vẫn có thể thuộc runtime | Đối chiếu đồ thị và danh mục bản phát hành |
| “Bản lớn nhất chắc tốt nhất” | Có thể vượt khoảng, đổi API hoặc bỏ Python đang hỗ trợ | So sánh từng ứng viên theo tất cả điều kiện |
| “Báo cáo dependency đạt là có thể phát hành” | Metadata không bao phủ hành vi, dữ liệu và vận hành | Giữ các cổng bằng chứng độc lập |
| “Có digest là đã an toàn” | Digest xác nhận nội dung, không xác nhận nội dung không có lỗi | Đối chiếu nguồn, phiên bản và advisory riêng |
| “Chỉ sửa khai báo là đủ” | Bản khóa hoặc artifact có thể vẫn giữ phiên bản cũ | Liên kết khai báo, khóa, artifact và inventory |
| “Ép ràng buộc mới là giải quyết xung đột” | Không làm mất yêu cầu của dependency cha | Báo giao rỗng và tìm nhóm phiên bản được hỗ trợ |
| “Tạm hoãn tức là không ảnh hưởng” | Hoãn là một quyết định rủi ro, không phải dữ kiện kỹ thuật | Ghi lý do, phê duyệt, thời hạn và biện pháp tạm thời |
| “Bảng kỳ vọng là bằng chứng đã kiểm thử” | Bảng mô tả điều muốn có, không chứng minh điều đã xảy ra | Ghi rõ `NOT_EXECUTED` và nguồn từng kết quả |

## Bài thực hành

Chỉ sử dụng dữ liệu trong bài. Không chạy công cụ hoặc tương tác hệ thống nào.

### Đề bài đối chiếu tĩnh

Các bài độc lập; dữ kiện thay thế chỉ có hiệu lực trong đúng bài được nêu. Độ khó đi từ nhận diện và so sánh điều kiện đến xử lý xung đột, đánh giá bằng chứng và bàn giao quyết định.

1. **Nhận diện đồ thị.** Dữ kiện: R17 khai báo trực tiếp `hoc-web 2.4.1`, `hoc-job 1.6.0`, `hoc-db 3.2.0`; hai gói đầu cùng yêu cầu `hoc-codec 1.8.2`. `hoc-codec` thuộc loại dependency nào? Vì sao đề xuất phải xét cả `hoc-web` lẫn `hoc-job`? Đầu ra: tên loại quan hệ và hai câu giải thích vì sao phải xét cả hai cạnh.
2. **Lập bảng ứng viên.** Dữ kiện độc lập: giữ hai yêu cầu đối với `hoc-codec` là `hoc-web: >=1.8,<2` và `hoc-job: >=1.8,<1.9`, hỗ trợ CPython 3.11/3.12; các bản đã sửa được cấp là `1.8.5`, `1.9.2` hỗ trợ `>=3.10,<3.13` và `2.0.0` hỗ trợ `>=3.12,<3.14`. Giữ nguyên R17, đánh giá lần lượt `1.8.5`, `1.9.2`, `2.0.0`. Nêu ít nhất một lý do nhận hoặc loại mỗi ứng viên. Đầu ra: bảng ba hàng có kết luận về khoảng dependency, Python và ứng viên được đưa sang đánh giá tiếp.
3. **Xử lý giao rỗng.** Trong một **biến thể độc lập**, thay duy nhất yêu cầu của `hoc-job` thành `hoc-codec>=1.8,<1.8.5`; `hoc-web` vẫn yêu cầu `>=1.8,<2`. Advisory vẫn giữ nguyên: khoảng ảnh hưởng `>=1.8,<1.8.5`, ba ứng viên đã sửa được cấp là `1.8.5`, `1.9.2`, `2.0.0`. Có ứng viên nào vừa đáp ứng mục tiêu vá vừa thỏa dependency không? Không cộng biến thể này vào dữ liệu R17 ban đầu. Đầu ra: phép giao, kết luận có/không, một câu ghi trạng thái phiếu và việc cần giao cho vai trò bảo trì.
4. **Rà soát thay đổi điều kiện.** Dữ kiện độc lập: người review nhận hai đề xuất điều kiện `~=1.8.4` và `~=1.8`, cùng ứng viên phát hành cuối `1.9.2`; chưa có báo cáo hành vi. Với các phiên bản cuối trong bảng, `~=1.8.4` có nhận `1.9.2` không? `~=1.8` thì sao? Kết quả đó có chứng minh tương thích hành vi không? Đầu ra: bảng hai hàng ghi khoảng tương đương, kết luận nhận/loại và nhận xét về điều còn thiếu nếu thay điều kiện khai báo.
5. **Đánh giá mức sẵn sàng.** Dữ kiện độc lập: khoảng dependency và Python được ghi `PASS_FOR_GIVEN_RECORDS`; artifact là `NOT_VERIFIED`, hợp đồng runtime/DB là `NOT_EXECUTED`, quan sát vận hành là `NOT_AVAILABLE`. Vì sao báo cáo kỳ vọng ghi `PASS_FOR_GIVEN_RECORDS` nhưng quyết định phát hành vẫn là `HOLD_PENDING_EVIDENCE`? Kể ba bằng chứng còn thiếu. Đầu ra: ba dòng “bằng chứng cần có → điều cần xác nhận”, cùng một câu phân biệt duyệt hướng xử lý và duyệt phát hành.
6. **Tổng hợp phiếu bàn giao.** Dữ kiện độc lập: `PATCH-TRAIN-017` đề xuất đổi riêng `hoc-codec 1.8.2 → 1.8.5`, giữ ba gói trực tiếp và CPython 3.11/3.12; đối chiếu metadata đạt nhưng artifact và hợp đồng thực thi chưa có bằng chứng; vai trò bảo trì nhận trách nhiệm xem lại trong 24 giờ kể từ T0. Viết một đoạn bàn giao ngắn cho người phê duyệt, gồm mục tiêu, phạm vi thay đổi, điều đã biết và điều đang chặn. Không viết rằng đã triển khai hoặc đã kiểm thử. Đầu ra: đoạn 4–6 câu có quyết định hiện tại, vai trò chịu trách nhiệm và hạn xem lại.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>


1. `hoc-codec` là dependency bắc cầu trong ca này. Hai dependency cha cùng yêu cầu một phiên bản dùng chung; phiên bản được chọn phải thỏa cả hai cạnh.
2. `1.8.5` thỏa metadata của bộ dữ liệu và mục tiêu advisory; `1.9.2` vi phạm `<1.9`; `2.0.0` vi phạm hai khoảng dependency và điều kiện Python 3.11. Chỉ nhận `1.8.5` để đánh giá tiếp, không nhận để phát hành ngay.

   | Ứng viên | Hai cạnh dependency | Python 3.11/3.12 | Kết luận |
   |---|---|---|---|
   | `1.8.5` | Thỏa cả hai | Thỏa cả hai | Đưa sang đánh giá tiếp |
   | `1.9.2` | Vi phạm `hoc-job<1.9` | Thỏa cả hai | Loại trong phạm vi giữ nguyên R17 |
   | `2.0.0` | Vi phạm cả hai cạnh | Không hỗ trợ 3.11 theo metadata | Loại trong phạm vi giữ nguyên R17 |

3. Giao giữa `<1.8.5` và điều kiện đã sửa từ `1.8.5` trở lên trong nhánh này là rỗng: `[1.8,1.8.5) ∩ [1.8.5,2) = ∅`. Không có ứng viên thỏa. Phiếu phải bị chặn để có phương án dependency cha được hỗ trợ hoặc bản sửa khác có bằng chứng; không xóa giới hạn để ép kết quả.
4. `~=1.8.4` không nhận `1.9.2`; `~=1.8` có nhận trong phạm vi phiên bản cuối đang xét. Cả hai đều không chứng minh giữ đúng hành vi ứng dụng.

   | Điều kiện | Khoảng tương đương | Đối với `1.9.2` |
   |---|---|---|
   | `~=1.8.4` | `>=1.8.4,==1.8.*` | Loại |
   | `~=1.8` | `>=1.8,==1.*` | Nhận |

   Đổi từ điều kiện đầu sang điều kiện sau mở rộng tập phiên bản; vẫn cần bằng chứng về hợp đồng runtime trước khi duyệt phát hành.

5. Chỉ phép so sánh hồ sơ đã hoàn thành. Chưa xác minh nội dung artifact, chưa có báo cáo hợp đồng runtime/DB và chưa có quan sát vận hành. Các tham chiếu được cung cấp không thay cho những bằng chứng đó.
   - Hồ sơ artifact/digest đã xác minh → xác nhận đúng nội dung được duyệt.
   - Báo cáo hợp đồng runtime/DB gắn với artifact → xác nhận hành vi và dữ liệu theo ma trận.
   - Báo cáo quan sát so với baseline → xác nhận phạm vi quan sát và tiêu chí vận hành.
   
   Vì vậy có thể duyệt hướng phân tích, chưa thể duyệt phát hành; việc cần có bằng chứng không có nghĩa là yêu cầu thực hiện các hoạt động đó trong bài.
6. Ví dụ: “Đề xuất cập nhật riêng `hoc-codec` từ 1.8.2 lên 1.8.5 để xử lý `TRAIN-ADV-017`, giữ nguyên ba gói trực tiếp và hai dòng Python. Phép đối chiếu metadata của dữ liệu được cấp đạt yêu cầu. Chưa có bằng chứng toàn vẹn artifact và tương thích thực thi; đề nghị duyệt hướng xử lý, chưa duyệt phát hành.” Bổ sung khi bàn giao: “Vai trò bảo trì ứng dụng chịu trách nhiệm bổ sung hồ sơ và xem lại trong 24 giờ kể từ T0.” Nêu vai trò và hạn giúp phiếu không bị bỏ quên ở trạng thái chặn; tách duyệt hướng xử lý khỏi duyệt phát hành để không biến kết quả tĩnh thành tuyên bố đã vận hành.

</details>

## Câu hỏi tự kiểm tra

1. Một tên gói xuất hiện trong constraints có chứng minh gói đó được yêu cầu cài hoặc có mặt trong bản phát hành không? Vì sao?
2. Digest trùng hồ sơ được duyệt trả lời câu hỏi nào và không trả lời câu hỏi nào về bản vá?
3. Vì sao hai hồ sơ cùng phiên bản Python nhưng khác extra hoặc kiến trúc vẫn cần đối chiếu riêng?
4. Trường `is_direct` và `requested` trong Installation Report khác nhau thế nào, và vì sao không thể chỉ nhìn một trường để dựng đồ thị ứng dụng?
5. Nếu cửa sổ quan sát không có tác vụ nền nào, có thể ghi worker “không lỗi” làm bằng chứng tương thích không?
6. Điều gì cần ghi vào quyết định phục hồi nếu quay về R17 cũng đưa dependency vào khoảng ảnh hưởng đã biết?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Không. Constraints chỉ giới hạn phiên bản khi gói được chọn; nó không tự tạo yêu cầu cài và không thay thế danh mục thành phần thực tế, nên phải đối chiếu cả khai báo và inventory của bản phát hành.
2. Digest trùng giúp xác nhận đúng nội dung được định danh trong hồ sơ. Nó không chứng minh phiên bản nằm ngoài advisory hoặc hành vi ứng dụng đúng, vì tính toàn vẹn và mục tiêu khắc phục là hai câu hỏi độc lập.
3. Extra có thể thêm dependency; kiến trúc khác có thể cần artifact và dependency theo marker khác. Vì vậy cùng số Python không chứng minh cùng đồ thị hay cùng artifact phù hợp.
4. `is_direct` nói về direct URL reference; `requested` nói yêu cầu được người dùng nêu rõ trong ngữ cảnh báo cáo. Không trường nào tự mô tả đầy đủ quan hệ cha–con của ứng dụng; phải đối chiếu nguồn khai báo và metadata dependency.
5. Không. Không có tác vụ nghĩa là chưa có quan sát đại diện cho hợp đồng worker; cần ghi thiếu bằng chứng thay vì coi không phát sinh lỗi là đã xác nhận tương thích.
6. Ghi rõ rủi ro quay lại, người có thẩm quyền chấp thuận, giới hạn tạm thời hoặc phương án thay thế đã duyệt và hạn xem lại. Vì R17 nằm trong phạm vi ảnh hưởng, phục hồi vận hành không đồng nghĩa đóng được phiếu vá.

</details>

## Checklist nghiệm thu

- [ ] Tên distribution, advisory và bản phát hành đích được liên kết bằng mã hồ sơ, không nhầm với tên import.
- [ ] Danh mục phân biệt trực tiếp/bắc cầu và runtime/công cụ; mọi cạnh trong phạm vi ca đều được tính.
- [ ] Bảng ứng viên nêu giao khoảng dependency, các dòng Python cam kết, extra và nền tảng được xét.
- [ ] Mọi ứng viên bị loại có lý do; trường hợp giao rỗng được ghi chặn thay vì xóa giới hạn.
- [ ] Đề xuất khóa liệt kê phiên bản và tham chiếu artifact trước/sau; mọi thay đổi ngoài mục tiêu đều có giải thích.
- [ ] Mã tham chiếu artifact không bị ghi nhầm là digest đã xác minh; dữ liệu đào tạo không bị gọi là output công cụ.
- [ ] Ma trận bao phủ CLI, API, dữ liệu, tác vụ nền và đúng lớp WSGI/ASGI của thiết kế; từng trạng thái chưa thực hiện vẫn được giữ rõ.
- [ ] Quyết định phân biệt kết quả metadata với mức sẵn sàng phát hành; ca này vẫn ghi `HOLD_PENDING_EVIDENCE`.
- [ ] Phiếu có vai trò chịu trách nhiệm, hạn xem lại và danh sách bằng chứng cần bổ sung, không tuyên bố đã triển khai.
- [ ] Kế hoạch chuyển tiếp nêu nguồn quan sát và điểm dừng; kế hoạch phục hồi nêu cả rủi ro dữ liệu lẫn việc trở lại phiên bản bị ảnh hưởng.
- [ ] Toàn bộ bài chỉ dùng hồ sơ hư cấu tĩnh; không có tải, cài, quét, chạy ứng dụng, tái hiện lỗ hổng hay tương tác mục tiêu trực tiếp.

## Kết luận

Một bản vá đáng tin cậy là chuỗi bằng chứng từ thông báo, danh mục thành phần và giao ràng buộc đến artifact, hợp đồng ứng dụng và quyết định vận hành. Với Sổ Tay, ta đã lập được đề xuất có phạm vi rõ: đổi duy nhất `hoc-codec` sang `1.8.5`. Điều đã hoàn thành là phân tích tĩnh và kế hoạch bàn giao; không có cài đặt, kiểm thử, quét hay triển khai nào được thực hiện. Giữ ranh giới đó rõ ràng chính là một phần của bảo trì an toàn.

## Tài liệu tham khảo

1. [pip User Guide: Constraints Files](https://pip.pypa.io/en/stable/user_guide/#constraints-files)  
   Tra vai trò của constraints và vì sao ràng buộc phiên bản không tự yêu cầu cài một gói.
2. [PyPA: Version specifiers](https://packaging.python.org/en/latest/specifications/version-specifiers/)  
   Tra phép kết hợp điều kiện và toán tử compatible release để giải thích khác biệt giữa `~=1.8.4` và `~=1.8`.
3. [PyPA: Core metadata — Requires-Python](https://packaging.python.org/en/latest/specifications/core-metadata/#requires-python)  
   Tra điều kiện phiên bản Python được distribution công bố, tách khỏi khoảng phiên bản dependency.
4. [PyPA: Platform compatibility tags](https://packaging.python.org/en/latest/specifications/platform-compatibility-tags/)  
   Tra ý nghĩa các tag Python, ABI và nền tảng khi đánh giá hồ sơ artifact.
5. [pip: Installation Report](https://pip.pypa.io/en/stable/reference/installation-report/)  
   Tra schema báo cáo, ý nghĩa `is_direct`/`requested` và giới hạn của báo cáo so với bản khóa.
