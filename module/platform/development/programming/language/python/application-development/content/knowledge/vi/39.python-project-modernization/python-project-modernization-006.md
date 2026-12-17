# Cập nhật phụ thuộc theo từng nhóm, tái tạo môi trường và xử lý xung đột trong tệp khóa

> **Trọng tâm bài học:** Xác định nhóm cập nhật từ các cạnh tương thích, rồi đối chiếu khai báo, ảnh khóa và môi trường dự kiến như ba lớp riêng biệt. **Nguyên tắc cốt lõi:** Có nghiệm là điều kiện cần; chỉ chấp nhận thay đổi khi khóa khớp đầu vào và có bằng chứng tái tạo cùng hành vi, không suy ra các điều đó từ một máy đang chạy được.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt khai báo phụ thuộc, tệp khóa và môi trường đã hiện thực hóa.
- Xác định những phụ thuộc phải đổi cùng nhau và những cập nhật nên tách riêng.
- Đọc chuỗi ràng buộc để giải thích vì sao không có nghiệm.
- Lập kế hoạch tái tạo môi trường theo cùng hợp đồng Python, nền tảng và nhóm sử dụng.
- Phân biệt xung đột văn bản khi hợp nhất tệp khóa với xung đột phiên bản trong đồ thị.
- Đặt tiêu chí chấp nhận và điều kiện dừng cho một đợt cập nhật.

## 1. Bối cảnh và giới hạn bài học

Một ứng dụng Python có thể chạy đúng trên máy người sửa nhưng không tái tạo được trên máy khác. Nguyên nhân thường nằm ở khoảng cách giữa điều dự án khai báo, nghiệm mà bộ giải phụ thuộc đã chọn và những gì đang có trong môi trường. Nâng một thư viện mà bỏ qua hai lớp còn lại khiến việc hiện đại hóa trở thành chuỗi sửa lỗi khó truy vết.

Trong bài này, ta lập kế hoạch cập nhật theo **nhóm tương thích**, chứng minh nghiệm trên một đồ thị nhỏ và thiết kế cách tái tạo môi trường. Nội dung áp dụng cho dự án có công cụ dòng lệnh, API web, lớp truy cập cơ sở dữ liệu, bộ kiểm thử và tác vụ nền. Đích đến là một thay đổi có thể giải thích, kiểm tra và hoàn nguyên, không phải số lượng phiên bản mới nhiều nhất.

Kiến thức cần có: môi trường ảo, phụ thuộc trực tiếp và bắc cầu, khái niệm commit, bài kiểm thử và ý nghĩa cơ bản của `pyproject.toml`.

**Phạm vi thực hành:** toàn bộ tên gói `minhhoa-*`, phiên bản, cạnh phụ thuộc và kết quả trong bài là dữ liệu giả do tác giả xây dựng và sở hữu để học trên giấy. Đây là một danh mục đóng, không lấy từ kho gói và không chứng minh tính tương thích của bất kỳ gói thật nào. Không tra cứu hay cài các tên này. Không chạy lệnh, tạo tệp khóa thật, thay môi trường, thao tác bộ nhớ đệm, gọi dịch vụ hoặc thực hiện phát hành trong bài học. Các khối cấu hình và bảng trạng thái chỉ là nội dung minh họa để đọc, tính và đối chiếu.

## 2. Ba lớp trạng thái phải nhất quán

### 2.1. Khai báo cho biết miền lựa chọn

Khai báo phụ thuộc trả lời: ứng dụng chấp nhận những phiên bản nào, trên Python nào, với tính năng nào? Ví dụ `>=2.4,<3` có cận dưới bao gồm và cận trên không bao gồm. Một khoảng có thể chứa nhiều phiên bản; nó chưa phải lựa chọn cuối cùng. Đặc tả Python Packaging mô tả ràng buộc phiên bản, extras và điều kiện môi trường trong chuỗi phụ thuộc. [Đặc tả dependency specifiers](https://packaging.python.org/en/latest/specifications/dependency-specifiers/).

Với một ứng dụng, cần quản lý riêng:

- Phụ thuộc chạy ứng dụng: thư viện CLI, web, dữ liệu hoặc xử lý công việc.
- Công cụ phát triển: kiểm thử, phân tích mã, sinh tài liệu.
- Công cụ xây dựng gói: đầu vào cần cho quy trình tạo bản phân phối.
- Những thành phần ngoài Python: hệ điều hành, thư viện hệ thống, trình thông dịch, cấu hình dịch vụ.

Đừng thêm mọi gói bắc cầu vào khai báo trực tiếp chỉ để làm cho bản giải hiện tại chạy qua. Làm vậy có thể che khuất chủ sở hữu của ràng buộc. Nếu ứng dụng thực sự dùng trực tiếp API của một gói bắc cầu, khi đó mới có lý do khai báo nó trực tiếp.

### 2.2. Tệp khóa ghi lại một nghiệm đã chọn

Trong dự án dùng uv, `uv.lock` nằm cạnh `pyproject.toml`, do uv quản lý và không nên sửa tay. Khóa của uv có thể ghi các lựa chọn theo nhiều điều kiện Python hoặc nền tảng; không được mặc định mọi mục trong khóa đều cùng xuất hiện trong một môi trường. [uv: cấu trúc dự án và tệp khóa](https://docs.astral.sh/uv/concepts/projects/layout/#the-lockfile).

Bài học dùng thuật ngữ “ảnh khóa S0, S1” để chỉ **bảng phiên bản giả**, không phải cú pháp `uv.lock`. Chúng giúp kiểm tra quan hệ phiên bản mà không cần tạo hoặc cài bất kỳ gói nào.

### 2.3. Môi trường là một hiện thực cụ thể

Môi trường gắn với một trình thông dịch, hệ điều hành, kiến trúc và tập phụ thuộc được chọn. Một tệp khóa hợp lệ không tự chứng minh rằng thư viện hệ thống đã sẵn sàng, cấu hình ứng dụng đúng hay hành vi nghiệp vụ không đổi.

Theo tài liệu Python, môi trường ảo được xem là thứ có thể tạo lại, không nên đưa vào Git hoặc coi như thư mục có thể sao chép tùy ý giữa các vị trí. Mã nguồn dự án không nên nằm bên trong môi trường ảo. [Python 3.12: venv](https://docs.python.org/3.12/library/venv.html).

Có thể mô hình hóa ba lớp như sau:

```mermaid
flowchart TD
    M["Khai báo M và nhóm phụ thuộc"] --> R["Bài toán giải ràng buộc"]
    C["Danh mục phiên bản C"] --> R
    T["Hợp đồng Python và nền tảng T"] --> R
    R --> Q{"Có nghiệm thỏa mọi cạnh?"}
    Q -->|Không| D["Chọn lại phạm vi và đầu vào"]
    D --> M
    Q -->|Có| L["Nghiệm hoặc ảnh khóa L"]
    L --> V["Đối chiếu khóa với đầu vào"]
    V --> E["Kế hoạch môi trường sạch E theo từng nhóm"]
    E --> B["Bằng chứng hành vi dự kiến"]
    B --> A["Quyết định chấp nhận hoặc dừng"]
```

Các câu hỏi cần trả lời độc lập:

1. **Có nghiệm không?** Mỗi cạnh đang hoạt động có chấp nhận phiên bản được chọn không?
2. **Khóa còn khớp không?** Khóa có phản ánh khai báo hiện tại theo quy tắc của công cụ không?
3. **Có tái tạo được không?** Một môi trường sạch có thể được tạo theo hợp đồng đã ghi nhận không?
4. **Ứng dụng còn đúng không?** Những hành vi mà người dùng dựa vào có được bảo toàn không?

Qua câu hỏi đầu tiên chưa đủ để kết luận câu hỏi thứ tư.

## 3. “Theo từng nhóm” là nhóm nào?

Có hai khái niệm dễ bị trộn lẫn:

| Khái niệm | Mục đích | Ví dụ trong bài |
|---|---|---|
| Nhóm cập nhật tương thích | Phạm vi một đợt thay đổi, xác định từ đồ thị và hợp đồng API | Web, lớp dữ liệu và công cụ kiểm thử hợp đồng cùng chuyển thế hệ schema |
| Nhóm phụ thuộc trong cấu hình | Chọn tập công cụ cho một mục đích sử dụng | Nhóm `test` chứa công cụ kiểm thử hợp đồng |

Một nhóm cập nhật có thể đi qua cả phụ thuộc chạy ứng dụng lẫn nhóm `test`. Ngược lại, hai gói cùng nhóm `test` chưa chắc phải được nâng trong cùng một đợt.

Với uv, các dependency groups được giải cùng nhau khi tạo khóa và phải tương thích, trừ những quan hệ loại trừ được khai báo riêng theo cơ chế của công cụ. Trong ví dụ này không có quan hệ loại trừ. Vì vậy, không chọn cài nhóm `test` vào môi trường chạy ứng dụng cũng không làm mất ràng buộc của nó khỏi bài toán tạo khóa. [uv: dependency groups](https://docs.astral.sh/uv/concepts/projects/dependencies/#dependency-groups).

### Quy tắc chọn nhóm cập nhật

Bắt đầu từ mục tiêu cụ thể, chẳng hạn “chuyển web sang giao diện schema thế hệ 2”. Sau đó:

1. Tìm các gói trực tiếp mà mục tiêu bắt buộc phải đổi.
2. Theo các cạnh đến gói dùng chung để tìm những ràng buộc cản trở.
3. Mở rộng nhóm bằng các gói trực tiếp có thể giải quyết trở ngại đó.
4. Tách những cập nhật không cần cho mục tiêu, miễn việc tách vẫn có nghiệm.
5. Gắn một tập kiểm thử có thể giải thích được cho từng nhóm.

Không nhóm chỉ vì cùng nhà cung cấp hoặc cùng số phiên bản lớn. Cũng không bắt buộc tách mỗi gói thành một thay đổi nếu trạng thái trung gian vô nghiệm. Kích thước nhóm tốt là kích thước đủ để có một đơn vị thay đổi hợp lý và kiểm chứng được.

## 4. Bộ dữ liệu giả lập: ứng dụng Sổ Gọn

Sổ Gọn là ứng dụng học tập có CLI xử lý dữ liệu tĩnh, lớp API giả lập và lớp lưu trữ giả. Không có máy chủ, cơ sở dữ liệu hay mạng thật được sử dụng. Mọi kiểm thử được đề xuất đều đọc fixture hoặc đối tượng thay thế trong bộ nhớ.

### 4.1. Hợp đồng môi trường

- Phạm vi Python của dự án: `>=3.11,<3.13`.
- Ma trận đã chọn cho bài toán: CPython 3.11 và 3.12, Linux x86_64.
- Chỉ có một nhóm công cụ tên `test`; không có extra, marker hoặc workspace ẩn.
- Các gói giả đều là Python thuần và, theo giả định của bộ đề, chấp nhận cả hai nhánh Python trên.
- Danh mục ở bảng dưới là toàn bộ ứng viên. Không tự thêm phiên bản khác khi giải bài.

Những giả định trên chỉ làm bài toán nhỏ và xác định. Trong dự án thật, khả năng tạo bản phân phối cho từng đích phải có bằng chứng riêng; không suy ra từ nhãn “Python thuần” hoặc từ máy phát triển duy nhất.

### 4.2. Khai báo ban đầu M0

Đây là **trích đoạn cấu hình minh họa**, không phải một dự án để chạy hay phát hành. `requires-python` là yêu cầu phiên bản Python của dự án; `dependencies` nằm trong metadata của `[project]`. [Đặc tả pyproject.toml](https://packaging.python.org/en/latest/specifications/pyproject-toml/).

```toml
[project]
name = "so-gon-minh-hoa"
version = "0.1.0"
requires-python = ">=3.11,<3.13"
dependencies = [
    "minhhoa-web>=2.4,<3",
    "minhhoa-db>=4.1,<4.2",
    "minhhoa-cli>=1.3,<2",
]

[dependency-groups]
test = [
    "minhhoa-contract-test>=1,<2",
]
```

### 4.3. Danh mục phiên bản và toàn bộ cạnh phụ thuộc

Ở cột “yêu cầu”, dấu phẩy bên trong một khoảng biểu thị phải thỏa cả hai cận. Các dòng yêu cầu khác nhau trong cùng ô cũng đều phải thỏa. Dấu `—` nghĩa là không có cạnh phụ thuộc nào khác trong bộ đề.

| Gói giả | Phiên bản | Yêu cầu đối với gói giả khác |
|---|---|---|
| `minhhoa-web` | 2.4.0 | `minhhoa-schema>=1.6,<2`; `minhhoa-wire>=1.5,<2` |
| `minhhoa-web` | 3.0.0 | `minhhoa-schema>=2.1,<3`; `minhhoa-wire>=1.8,<2` |
| `minhhoa-db` | 4.1.0 | `minhhoa-schema>=1.7,<2` |
| `minhhoa-db` | 4.2.0 | `minhhoa-schema>=2.0,<3` |
| `minhhoa-cli` | 1.3.0 | `minhhoa-wire>=1.4,<2` |
| `minhhoa-cli` | 1.4.0 | `minhhoa-wire>=1.8,<2` |
| `minhhoa-contract-test` | 1.0.0 | `minhhoa-web>=2.4,<3`; `minhhoa-wire>=1.5,<2` |
| `minhhoa-contract-test` | 2.0.0 | `minhhoa-web>=3,<4`; `minhhoa-wire>=1.8,<2` |
| `minhhoa-schema` | 1.8.0 | — |
| `minhhoa-schema` | 2.2.0 | — |
| `minhhoa-wire` | 1.6.0 | — |
| `minhhoa-wire` | 1.8.0 | — |

Ảnh khóa ban đầu S0:

```text
S0, trạng thái giả để phân tích
minhhoa-web           2.4.0
minhhoa-db            4.1.0
minhhoa-cli           1.3.0
minhhoa-contract-test 1.0.0
minhhoa-schema        1.8.0
minhhoa-wire          1.6.0
```

S0 thỏa M0. Hai gói web và db cùng chấp nhận schema 1.8.0. Web, CLI và công cụ kiểm thử cùng chấp nhận wire 1.6.0. Công cụ kiểm thử 1.0.0 cũng chấp nhận web 2.4.0. Việc xác nhận đường cơ sở trước giúp phân biệt lỗi đã tồn tại với lỗi do đề xuất mới.

## 5. Tại sao nâng riêng web thất bại?

Mục tiêu đợt G1: chuyển `minhhoa-web` lên 3.0.0 để dùng giao diện schema mới. Nếu chỉ thay khai báo web thành `>=3,<4`, còn db và công cụ kiểm thử giữ M0, có **hai trở ngại độc lập**.

### 5.1. Hai miền schema không giao nhau

```text
web 3.0.0 yêu cầu schema >=2.1,<3
 db 4.1.0 yêu cầu schema >=1.7,<2

[2.1, 3) giao [1.7, 2) = rỗng
```

Không có một phiên bản schema nào đáp ứng đồng thời hai yêu cầu. Đây là xung đột ràng buộc, không phải lỗi định dạng của tệp khóa. Chọn lại nhiều lần hoặc tạo lại cùng môi trường cũng không làm giao rỗng thành khác rỗng.

### 5.2. Công cụ kiểm thử còn chặn web mới

```text
ứng dụng mới                 yêu cầu web >=3,<4
minhhoa-contract-test 1.0.0 yêu cầu web >=2.4,<3

[3, 4) giao [2.4, 3) = rỗng
```

Nâng db lên 4.2.0 giải quyết xung đột schema nhưng vẫn chưa giải quyết cạnh từ công cụ kiểm thử. Cần đọc toàn bộ chuỗi cản trở, không dừng ở gói đầu tiên xuất hiện trong thông báo lỗi.

### 5.3. Cách ghi nhận nguyên nhân

Một báo cáo tốt nêu rõ:

- Mục tiêu đã yêu cầu web 3.0.0.
- M0 giữ db dưới 4.2 và công cụ kiểm thử dưới 2.
- Db 4.1.0 chặn schema thế hệ 2.
- Công cụ kiểm thử 1.0.0 chặn web thế hệ 3.
- Danh mục cho phép db 4.2.0 và công cụ kiểm thử 2.0.0 gỡ đúng hai trở ngại này.

Không diễn đạt thành “bộ giải bị lỗi” khi ràng buộc đã đủ để chứng minh vô nghiệm. Cũng không xóa ràng buộc tương thích chỉ để đạt một kết quả cài đặt bề ngoài.

## 6. Xây dựng nhóm G1 và chứng minh nghiệm

### 6.1. Thay đổi khai báo có chủ đích

Nhóm trực tiếp G1 gồm:

- `minhhoa-web`: 2.4.0 → 3.0.0, mục tiêu ban đầu.
- `minhhoa-db`: 4.1.0 → 4.2.0, cần để chấp nhận schema mới.
- `minhhoa-contract-test`: 1.0.0 → 2.0.0, cần để chấp nhận web mới.

Đổi đồng thời ba ràng buộc trong bản đề xuất M1:

```diff
-    "minhhoa-web>=2.4,<3",
-    "minhhoa-db>=4.1,<4.2",
+    "minhhoa-web>=3,<4",
+    "minhhoa-db>=4.2,<5",
     "minhhoa-cli>=1.3,<2",

-    "minhhoa-contract-test>=1,<2",
+    "minhhoa-contract-test>=2,<3",
```

Đây là thay đổi chính sách tương thích của ứng dụng, cần được người sở hữu dự án xem xét. Không tự mở rộng `requires-python`, thay công cụ tạo khóa hoặc nâng hệ điều hành trong cùng G1 nếu chúng không thuộc mục tiêu đã thống nhất.

### 6.2. Nghiệm đề xuất S1

| Gói giả | S0 | S1 sau G1 | Lý do |
|---|---:|---:|---|
| `minhhoa-web` | 2.4.0 | 3.0.0 | Mục tiêu cập nhật |
| `minhhoa-db` | 4.1.0 | 4.2.0 | Chấp nhận schema thế hệ 2 |
| `minhhoa-contract-test` | 1.0.0 | 2.0.0 | Chấp nhận web thế hệ 3 |
| `minhhoa-schema` | 1.8.0 | 2.2.0 | Bắc cầu, bắt buộc bởi web và db |
| `minhhoa-wire` | 1.6.0 | 1.8.0 | Bắc cầu, bắt buộc bởi web và công cụ kiểm thử |
| `minhhoa-cli` | 1.3.0 | 1.3.0 | Vẫn chấp nhận wire mới; giữ ngoài G1 |

Kiểm tra từng điểm hội tụ:

```text
schema:
    web 3.0.0 -> >=2.1,<3
     db 4.2.0 -> >=2.0,<3
    giao      -> >=2.1,<3
    ứng viên trong danh mục: 2.2.0

wire:
    web 3.0.0           -> >=1.8,<2
    cli 1.3.0           -> >=1.4,<2
    contract-test 2.0.0 -> >=1.8,<2
    giao                -> >=1.8,<2
    ứng viên trong danh mục: 1.8.0

web:
    ứng dụng M1         -> >=3,<4
    contract-test 2.0.0 -> >=3,<4
    ứng viên trong danh mục: 3.0.0
```

Các gói trực tiếp được chọn đều thỏa M1; các cạnh bắc cầu đều có nghiệm; giả định Python của bộ đề vẫn được giữ. Có ba gói trực tiếp đổi phiên bản, hai gói bắc cầu đổi phiên bản và một gói giữ nguyên. **Năm phiên bản đổi trong ảnh khóa không có nghĩa phạm vi đề xuất đã vô cớ mở rộng thành năm mục tiêu độc lập.**

### 6.3. Vì sao CLI chưa cần đổi?

CLI 1.3.0 và 1.4.0 đều chấp nhận wire 1.8.0. Do đó CLI mới không cần để G1 có nghiệm. Có thể tách G2 nâng CLI lên 1.4.0, rồi kiểm tra hành vi dòng lệnh riêng.

Không phải mọi gói chung một phụ thuộc đều phải cùng nâng. Cần xem **phiên bản đang giữ có còn chấp nhận nghiệm mới không**. Tuy nhiên, CLI vẫn cần có kiểm thử hồi quy trong G1 vì thư viện wire mà nó dùng đã thay đổi.

S1 là nghiệm do bài học lựa chọn để giảm thay đổi. Chỉ từ tính thỏa mãn ràng buộc, không thể khẳng định đây là nghiệm duy nhất: CLI 1.4.0 cũng nằm trong khoảng M1. Chính sách giữ phiên bản ngoài mục tiêu là một tiêu chí lựa chọn thêm, không phải một cạnh tương thích mới.

## 7. Quy trình cập nhật: tách quyết định, tạo khóa và xác minh

### Bước 1: Chốt đường cơ sở

Ghi lại mã nguồn, khai báo, khóa và kết quả kiểm thử được chọn làm đường cơ sở. Kèm phiên bản công cụ quản lý phụ thuộc và hợp đồng Python/nền tảng. Không chỉ ghi “máy tôi đang chạy được”.

Trong bài, đường cơ sở là M0 + S0. Bằng chứng của bài chỉ là kiểm tra tĩnh các cạnh. Chưa có môi trường nào được tạo và chưa có bài kiểm thử nào được chạy.

### Bước 2: Viết phiếu nhóm cập nhật

Phiếu G1 cần trả lời bốn câu:

1. Đổi để đạt điều gì? Dùng web 3.0.0 và schema thế hệ 2.
2. Vì sao phải kèm db và công cụ kiểm thử? Vì hai giao ràng buộc ở mục 5 đều rỗng.
3. Những gì không đổi? Python, nền tảng, công cụ tạo khóa và mục tiêu nâng CLI.
4. Bằng chứng nào mới đủ để chấp nhận? Xem ma trận ở mục 9, ngoài chứng minh nghiệm tĩnh.

### Bước 3: Sửa đầu vào trước, rồi mới tạo lại nghiệm

Đề xuất M1 phải có đủ ba thay đổi liên quan. Sau đó mới lập kế hoạch dùng công cụ của dự án để tạo khóa tương ứng. Không sửa số phiên bản trong khóa để giả vờ nó là kết quả của khai báo mới.

Đọc chênh lệch theo hai tầng:

- **Đầu vào:** những khoảng nào đổi và vì sao?
- **Đầu ra:** phiên bản, cạnh phụ thuộc, điều kiện nền tảng hoặc nguồn phân phối nào đổi và có giải thích được không?

Nếu xuất hiện một gói không có đường nối đến mục tiêu, cần điều tra nguyên nhân trước khi nhận thay đổi. Với bộ đề đóng, một tên mới ngoài bảng danh mục là sai dữ liệu, không phải ứng viên ngầm định.

### Bước 4: Phân biệt kiểm tra với cập nhật trong uv

Bảng sau là tham chiếu ngữ nghĩa lệnh thật, **không thực thi trong bài**. `<gói>` là chỗ trống cú pháp, không phải tên để cài. [uv: tham chiếu lệnh](https://docs.astral.sh/uv/reference/cli/).

| Thẻ tham chiếu | Ý nghĩa cần phân biệt |
|---|---|
| `uv lock` | Tạo hoặc cập nhật khóa từ đầu vào dự án |
| `uv lock --upgrade-package <gói>` | Xét nâng gói được chỉ định trong phạm vi khai báo |
| `uv lock --check` | Báo lỗi nếu khóa thiếu hoặc cần cập nhật |
| `uv sync --locked --group test` | Đồng bộ môi trường có nhóm `test`, yêu cầu khóa không cần đổi |
| `uv sync --frozen --group test` | Dùng khóa nhưng bỏ kiểm tra nó còn khớp khai báo hay không |

Ở G1, các khoảng mới loại bỏ phiên bản cũ của web, db và công cụ kiểm thử. Ở G2, khoảng CLI có thể vẫn là `>=1.3,<2`, nên chỉ sửa môi trường hiện có không thể thay cho một quyết định nâng phiên bản có chủ đích.

Uv ưu tiên các phiên bản đã khóa khi còn phù hợp. Một phiên bản mới xuất hiện không tự làm khóa cũ trở thành lỗi thời. Đồng thời, thao tác như `uv run` có thể tự khóa và đồng bộ nếu không áp dụng chế độ thích hợp. Không dùng một lệnh chạy ứng dụng mặc định như thể nó chỉ đọc trạng thái. [uv: khóa và đồng bộ](https://docs.astral.sh/uv/concepts/projects/sync/).

Quy tắc thiết kế quy trình của bài là: **bước chuẩn bị được phép tạo đề xuất mới; bước xác minh phải phát hiện chênh lệch ngoài dự kiến thay vì âm thầm tạo nghiệm khác**. `--frozen` không cung cấp bằng chứng khóa còn khớp khai báo, nên không dùng thành công của riêng chế độ này để ký duyệt thay đổi.

### Bước 5: Lập kế hoạch môi trường sạch và kiểm thử

Không tiếp tục chồng cập nhật lên môi trường cá nhân rồi coi đó là bằng chứng tái tạo. Dành một môi trường mới, biệt lập cho từng ô ma trận và ghi rõ nhóm cần hiện diện. Kế hoạch này chỉ được mô tả trong bài; không tạo môi trường thật.

### Bước 6: Đóng gói bằng chứng theo cùng một thay đổi

Một thay đổi hoàn chỉnh gắn khai báo, khóa được công cụ sinh, mã thích nghi, kiểm thử và ghi chú quyết định với nhau. Chỉ trạng thái được kiểm chứng mới được đưa vào nhánh chuẩn. Đừng phát hành khóa trước rồi hy vọng mã nguồn hoặc bản dựng sẽ đuổi kịp.

## 8. Tái tạo môi trường phải tái tạo những gì?

### 8.1. Hồ sơ tái tạo

Tệp khóa chỉ là một phần hồ sơ. Một kế hoạch có thể dùng mẫu sau:

| Thành phần | Điều cần ghi nhận | Giá trị trong bài hoặc trạng thái |
|---|---|---|
| Mã nguồn | Định danh bản nguồn cần kiểm tra | Bản đề xuất G1, chưa có commit thật |
| Khai báo | Tập ràng buộc và tính năng | M1; không extra |
| Ảnh khóa | Nghiệm đi kèm đúng đầu vào | S1 giả lập |
| Công cụ | Tên, phiên bản, định dạng khóa | uv; dự án thật phải ghi phiên bản cụ thể trước khi tạo khóa |
| Python | Implementation, nhánh và bản vá cụ thể | Hai nhánh CPython 3.11/3.12; bản vá chưa chọn, cần chốt khi thực hiện thật |
| Đích | OS, kiến trúc và thư viện nền cần thiết | Linux x86_64 theo giả định bộ đề |
| Tập sử dụng | Runtime, test, extras, chế độ cài dự án | Runtime; runtime + `test` |
| Tạo bản phân phối | Backend và công cụ xây dựng | Ngoài danh mục giả; cần hồ sơ riêng khi kiểm tra bản phân phối thật |
| Cấu hình và dữ liệu | Fixture, cấu hình thay thế, không dùng bí mật thật | Fixture tĩnh; lưu trữ và vận chuyển giả |

Ghi “bản vá chưa chọn” không có nghĩa hồ sơ đã sẵn sàng để chạy. Nó chỉ ra công việc cần hoàn tất trước giai đoạn thực hiện. Không tự điền phiên bản công cụ hay Python “mới nhất” vì điều đó làm đầu vào thay đổi theo thời gian.

### 8.2. Môi trường chạy ứng dụng và môi trường kiểm thử

Dùng hai kiểu môi trường để tránh phụ thuộc tình cờ:

- **Runtime:** chỉ tập cần cho ứng dụng và bản phân phối đang đánh giá. Nó giúp phát hiện mã ứng dụng vô tình dựa vào công cụ kiểm thử.
- **Runtime + test:** cùng tập runtime, cộng công cụ kiểm thử đã chọn. Đây là nơi dự kiến đánh giá hợp đồng hành vi.

Một bài kiểm thử chạy trong môi trường có cả công cụ phát triển không chứng minh runtime tối thiểu đã đủ. Chiều ngược lại, runtime nhập được mô-đun cũng không chứng minh bộ kiểm thử còn dùng đúng API của web mới.

### 8.3. Những sai lệch mà tái tạo sạch giúp lộ ra

- Một gói được cài bằng tay nhưng không có trong khai báo.
- Một bản cũ còn sót khiến kiểm thử dùng nhầm API.
- Đường dẫn nhập mô-đun tình cờ lấy mã từ thư mục khác.
- Khác nhóm được chọn giữa máy phát triển và quy trình tự động.
- Khác Python hoặc nền tảng khiến nhánh phụ thuộc thay đổi.
- Chỉ kiểm tra mã nguồn tại chỗ mà chưa kiểm tra bản phân phối dự kiến phát hành.

Việc tạo lại môi trường không sửa được một đồ thị vô nghiệm, cũng không thay thế kiểm thử. Nó là cách loại bỏ trạng thái tồn dư khỏi bằng chứng.

### 8.4. Đừng nhầm ảnh môi trường với nghiệm phụ thuộc

`pip freeze` báo những gì đã cài; nó không tính một tệp khóa hoặc kết quả của bộ giải. Vì vậy, danh sách từ một máy cá nhân chỉ nên được dùng như bằng chứng về máy đó, không được coi là kết quả giải đầy đủ cho mọi đích. [pip: freeze](https://pip.pypa.io/en/stable/cli/pip_freeze/).

Nếu môi trường thật có pip, `python -m pip check` có thể kiểm tra sự tương thích của các phụ thuộc đã cài. Kết quả đó không đánh giá quy tắc nghiệp vụ của ứng dụng. Trong bài không chạy lệnh này và không có kết quả cài đặt nào để tuyên bố đã kiểm tra. [pip: check](https://pip.pypa.io/en/stable/cli/pip_check/).

## 9. Thiết kế bằng chứng chấp nhận cho G1

### 9.1. Ma trận tối thiểu của tình huống

| Ô | Python | Tập phụ thuộc dự kiến | Bằng chứng cần có khi thực hiện thật |
|---|---|---|---|
| A | CPython 3.11 | Runtime | Tạo được môi trường sạch; bản ứng dụng tối thiểu có đủ phụ thuộc |
| B | CPython 3.11 | Runtime + `test` | Kiểm thử schema, dữ liệu, API giả và CLI đạt |
| C | CPython 3.12 | Runtime | Cùng tiêu chí ô A trên nhánh Python còn lại |
| D | CPython 3.12 | Runtime + `test` | Cùng tiêu chí ô B trên nhánh Python còn lại |

Cả bốn ô dùng cùng bản khai báo và cùng khóa được xem xét, nhưng mỗi ô hiện thực hóa tập tương ứng với Python và nhóm của nó. Không chép nguyên thư mục môi trường từ ô này sang ô khác. Trong ví dụ không có marker nên bảng phiên bản runtime dự kiến giống nhau giữa hai nhánh Python theo giả định đã cho.

### 9.2. Kiểm thử bám theo cạnh thay đổi

| Phần bị ảnh hưởng | Dữ liệu tĩnh để thiết kế phép kiểm | Điều phải được bảo toàn |
|---|---|---|
| Schema | Bản ghi hợp lệ, thiếu trường bắt buộc, trường có giá trị rỗng | Dữ liệu hợp lệ được chấp nhận; lỗi đầu vào vẫn được phân loại đúng |
| Lớp dữ liệu | Kho trong bộ nhớ với bản ghi mẫu | Đọc/ghi ánh xạ đúng trường; không tự làm đổi ý nghĩa dữ liệu |
| API | Đối tượng yêu cầu/đáp ứng giả, không mở cổng | Cấu trúc phản hồi và cách biểu diễn lỗi vẫn theo hợp đồng |
| CLI | Chuỗi đầu vào và đầu ra mẫu | Mã kết thúc, định dạng kết quả và thông báo lỗi vẫn đúng |
| Công cụ kiểm thử | Cặp ví dụ đúng/sai đã biết | Công cụ mới phát hiện được ví dụ sai, không chỉ chạy mà bỏ lọt lỗi |
| Tác vụ nền nếu dùng cùng thư viện | Thông điệp fixture và bộ xử lý trong bộ nhớ | Đọc đúng schema và tạo kết quả dự kiến, không dùng hàng đợi thật |
| Đóng gói | Danh sách điểm vào và dữ liệu cần đi kèm | Bản phân phối dự kiến chứa đủ thành phần cho runtime |

Chuyển phiên bản được phép đòi hỏi mã thích nghi, nhưng thay đổi mong đợi phải được ghi lại. Không sửa kỳ vọng kiểm thử đơn thuần để xóa một lỗi mà chưa quyết định hợp đồng mới là gì.

### 9.3. Tiêu chí dừng và hoàn nguyên

Dừng tiếp nhận G1 nếu:

- Có cạnh vô nghiệm hoặc một đích được hỗ trợ chưa có bằng chứng tương thích.
- Chênh lệch khóa chứa thay đổi ngoài mục tiêu chưa giải thích được.
- Runtime chỉ chạy được khi thêm nhóm kiểm thử.
- Bằng chứng chỉ có từ môi trường cũ, thiếu kế hoạch kiểm tra sạch.
- Một hành vi đã cam kết thay đổi mà chưa có quyết định chấp nhận.

Kế hoạch hoàn nguyên phải đưa mã nguồn, khai báo, khóa và bản phân phối về **cùng đường cơ sở**. Trả riêng tệp khóa về S0 trong khi giữ mã đã chuyển sang API mới không phải một phương án hoàn nguyên nhất quán. Nếu dự án thật còn có biến đổi dữ liệu, cần đánh giá tính đảo ngược riêng; bài giả lập này không thay đổi schema cơ sở dữ liệu hay dữ liệu thật.

## 10. Hai loại xung đột trong tệp khóa

### 10.1. Xung đột ràng buộc: không tồn tại nghiệm

Đây là trường hợp web 3.0.0 đi cùng db 4.1.0 hoặc công cụ kiểm thử 1.0.0. Một tệp khóa không có dấu xung đột văn bản vẫn có thể không thỏa tập khai báo dự định.

Cách xử lý là thay đổi có lý do ở đầu vào: chọn nhóm phiên bản tương thích, giữ mục tiêu cũ hoặc hoãn phần chưa có phiên bản hỗ trợ. Sau đó mới dùng công cụ tạo lại nghiệm. Không làm sai metadata của gói khác để ép một lựa chọn.

### 10.2. Xung đột văn bản: hai nhánh cùng sửa đầu ra

Giả sử hai người cùng bắt đầu từ M0 + S0:

- Nhánh A thực hiện G1: web 3.0.0, db 4.2.0, công cụ kiểm thử 2.0.0, schema 2.2.0, wire 1.8.0; giữ CLI 1.3.0.
- Nhánh B chỉ đề xuất G2: nâng CLI lên 1.4.0. Wire phải lên 1.8.0 theo cạnh mới. Web, db, công cụ kiểm thử và schema vẫn ở S0.

Cả hai nhánh đều có nghiệm trong bộ đề. Tuy vậy, khi hợp nhất, cùng một vùng khóa có thể thay đổi theo hai cách.

```text
                     +-- A: G1, giữ CLI 1.3.0 --+
M0 + S0 -------------+                         +--> đầu vào hợp nhất --> nghiệm mới
                     +-- B: G2, giữ web cũ -----+
```

Không có quy tắc chung “lấy phiên bản lớn hơn ở mỗi dòng” hoặc “lấy toàn bộ phía A”. Quy tắc thứ nhất bỏ qua cạnh phụ thuộc; quy tắc thứ hai có thể làm mất cập nhật CLI của B mà không được nhận ra.

### 10.3. Kế hoạch hợp nhất đúng

1. **Làm rõ ý định của hai nhánh.** G1 và G2 có đều được giữ không? Nếu có, tập mục tiêu bao gồm cả web 3.0.0 lẫn CLI 1.4.0.
2. **Hợp nhất khai báo và mã thích nghi trước.** Giữ ba khoảng của M1 và thể hiện ý định CLI mới, chẳng hạn nâng cận dưới CLI thành `>=1.4,<2` trong bản đề xuất hợp nhất.
3. **Chọn đường cơ sở khóa đã biết.** Dùng một bản đầu vào hợp lệ theo quy trình của dự án, không dùng tệp còn dấu xung đột như thể nó là khóa được sinh hoàn chỉnh.
4. **Tạo lại khóa bằng cùng công cụ và cấu hình đã chốt.** Đây là bước dự kiến cho dự án thật; bài này chỉ tính nghiệm từ bảng.
5. **Đọc chênh lệch so với cả hai nhánh.** Đảm bảo không mất mục tiêu nào và không thêm thay đổi không có chủ đích.
6. **Lập lại kế hoạch kiểm tra sạch cho kết quả hợp nhất.** Kết quả kiểm thử của riêng A và B chưa đủ chứng minh trạng thái kết hợp.

Ảnh phiên bản hợp nhất S2 dự kiến:

```text
S2, chỉ là kết quả tính tĩnh của bài
minhhoa-web           3.0.0
minhhoa-db            4.2.0
minhhoa-cli           1.4.0
minhhoa-contract-test 2.0.0
minhhoa-schema        2.2.0
minhhoa-wire          1.8.0
```

S2 thỏa tất cả cạnh ở bảng danh mục. So với S1, chỉ CLI đổi từ 1.3.0 sang 1.4.0. Wire đã ở 1.8.0 nên không cần đổi tiếp. Đây là một lần hợp nhất có nghiệm; nó vẫn cần bằng chứng hành vi mới trước khi chấp nhận trong dự án thật.

Nếu hai nhánh yêu cầu các miền không thể giao nhau, hợp nhất văn bản không thể tự quyết định mục tiêu nào được giữ. Phải ghi lại xung đột quyết định và chọn lại phạm vi cập nhật.

## Sản phẩm mẫu: Hồ sơ quyết định G1 từ đầu vào đến cổng nghiệm thu

**Kịch bản đầu-cuối:** Người phụ trách Sổ Gọn nhận M0 + S0 ở mục 4 và yêu cầu web 3.0.0, không nâng CLI. Họ tìm hai giao rỗng ở mục 5, mở rộng nhóm trực tiếp sang db và công cụ kiểm thử, rồi đối chiếu S1 theo mục 6. Sản phẩm bàn giao là **bản ghi fixture quyết định** dưới đây, không phải tệp khóa, script hay nhật ký thực thi. Các trường `expected` là kết quả tính tĩnh hoặc yêu cầu dự kiến; chúng không khẳng định môi trường hay kiểm thử đã đạt.

```json
{
  "fixture_id": "so-gon-G1",
  "baseline": {"declaration": "M0", "snapshot": "S0"},
  "goal": {"minhhoa-web": "3.0.0"},
  "keep": {"minhhoa-cli": "1.3.0"},
  "proposed_declaration": {
    "requires-python": ">=3.11,<3.13",
    "dependencies": [
      "minhhoa-web>=3,<4",
      "minhhoa-db>=4.2,<5",
      "minhhoa-cli>=1.3,<2"
    ],
    "dependency-groups": {"test": ["minhhoa-contract-test>=2,<3"]}
  },
  "expected_snapshot_S1": {
    "minhhoa-web": "3.0.0",
    "minhhoa-db": "4.2.0",
    "minhhoa-cli": "1.3.0",
    "minhhoa-contract-test": "2.0.0",
    "minhhoa-schema": "2.2.0",
    "minhhoa-wire": "1.8.0"
  },
  "expected_intersections": {
    "minhhoa-schema": ">=2.1,<3",
    "minhhoa-wire": ">=1.8,<2",
    "minhhoa-web": ">=3,<4"
  },
  "recreation_plan": {
    "implementation": "CPython",
    "python_branches": ["3.11", "3.12"],
    "platform": "Linux x86_64",
    "selections": ["runtime", "runtime+test"],
    "exact_python_patches": null,
    "uv_version": null,
    "clean_environments_created": false
  },
  "evidence": {
    "static_edges": "satisfied_in_closed_catalog",
    "real_lock_checked": false,
    "behavior_matrix": "not_run",
    "distribution_checked": false
  },
  "decision": "static_plan_ready_not_approved_for_release",
  "rollback_baseline": "source+M0+S0+matching_distribution"
}
```

**Cách đọc đầu ra:** Mọi gói trực tiếp thỏa khai báo đề xuất và mọi cạnh hội tụ có ứng viên trong danh mục đóng. Tuy nhiên, hai trường `null` là thông tin còn thiếu, không phải cho phép tự chọn bản mới nhất. Bốn ô A–D ở mục 9 là yêu cầu cho giai đoạn thực hiện thật; trong bài chỉ bàn giao kế hoạch và kết quả tĩnh. Vì thế quyết định cuối là “sẵn sàng về phân tích tĩnh, chưa duyệt phát hành”, không phải “đã cập nhật ứng dụng”.

Ba lựa chọn thiết kế đáng chú ý:

1. **Tách đầu vào và nghiệm dự kiến:** `proposed_declaration` mô tả miền chấp nhận, còn `expected_snapshot_S1` ghi lựa chọn cụ thể. Người rà soát có thể phát hiện khai báo đúng nhưng bảng phiên bản sai, thay vì đánh đồng hai loại bằng chứng.
2. **Giữ CLI nhưng không miễn kiểm tra:** `keep` làm rõ phạm vi tối thiểu; ma trận hành vi vẫn phải bao phủ CLI vì wire đổi. Không nâng phiên bản không đồng nghĩa không bị ảnh hưởng.
3. **Biểu diễn bằng chứng thiếu một cách tường minh:** Các trường `false`, `null` và `not_run` ngăn hồ sơ bị đọc nhầm thành báo cáo thực thi. Việc hoàn tất chúng thuộc một công việc được phép riêng, không thực hiện trong bài.

**Nhánh ngoại lệ:** Nếu yêu cầu mới bắt buộc giữ db 4.1.0 trong khi web phải là 3.0.0, fixture không còn nghiệm: schema phải vừa `<2` vừa `>=2.1`. Đầu ra khi ấy phải ghi `decision = blocked_incompatible_constraints`, không điền S1 như một nghiệm hợp lệ; quyết định tiếp theo là hoãn web mới hoặc xin đổi phạm vi db. Nếu có thêm nhánh G2, không tái dùng hồ sơ G1 như kết quả hợp nhất: chuyển đầu vào sang mục tiêu kết hợp, đối chiếu S2 ở mục 10 và giữ bằng chứng hành vi ở trạng thái chưa thực hiện.

## Lỗi thường gặp và cách sửa

### Bảng chẩn đoán nhanh

| Biểu hiện / cách làm sai | Câu hỏi đầu tiên | Nguyên nhân / hệ quả thực tế | Cách sửa trong kế hoạch |
|---|---|---|---|
| Không chọn được phiên bản nhưng chỉ thử lại hoặc dựng lại môi trường | Những cạnh nào tạo giao rỗng? | Cận schema của web mới và db cũ không giao nhau; môi trường mới vẫn vô nghiệm | Viết lại chuỗi ràng buộc; tìm gói trực tiếp sở hữu cận cản trở. Với G1 phải xét cả db và công cụ kiểm thử |
| Khóa không đổi nhưng coi việc có bản mới là lỗi | Phiên bản cũ còn nằm trong khoảng không? | CLI 1.3.0 vẫn hợp lệ; công cụ có thể ưu tiên lựa chọn đã khóa nên không thể suy ra ý định nâng | Ghi rõ ý định nâng; dùng cơ chế nâng có chủ đích của công cụ. Tách G2 nếu không cần CLI mới cho G1 |
| Kiểm tra khóa báo không khớp nhưng bỏ qua bằng chế độ `--frozen` | Khai báo hay cấu hình giải đã đổi chưa? | M1 không đi cùng S0; bỏ kiểm tra không sửa bất nhất mà chỉ che mất cổng phát hiện | So đầu vào với đường cơ sở; tạo đề xuất khóa mới ở bước chuẩn bị, rồi yêu cầu kiểm tra độ khớp ở bước xác minh |
| Máy cũ chạy, môi trường sạch không chạy nhưng chỉ sao chép môi trường cũ | Có gói hoặc đường dẫn không được khai báo? | Gói cài tay hoặc đường dẫn ngầm làm ứng dụng phụ thuộc trạng thái máy; bản phân phối thiếu đầu vào | Đối chiếu runtime thực cần với hợp đồng tái tạo; bổ sung khai báo nếu ứng dụng dùng trực tiếp và giữ kế hoạch runtime tối thiểu riêng |
| Một nhánh Python thất bại nhưng bỏ nhánh đó khỏi báo cáo | Mục tiêu có hỗ trợ đầy đủ miền Python đã cam kết? | Bằng chứng một nhánh không đại diện cho `>=3.11,<3.13`; có thể vi phạm hợp đồng hỗ trợ | Xác minh metadata và bản phân phối cho nhánh đó; không âm thầm bỏ hỗ trợ, dừng chấp nhận cho tới khi có quyết định rõ |
| Gói cài đủ nhưng hành vi sai, chỉ sửa kỳ vọng để kiểm thử có vẻ đạt | API, mặc định hoặc định dạng dữ liệu nào đổi? | Đồ thị có nghiệm không bảo toàn ý nghĩa dữ liệu; sửa kỳ vọng tùy tiện hợp thức hóa lỗi | Dùng fixture tái hiện và mã thích nghi có giải thích; chỉ đổi hợp đồng đầu ra khi có quyết định riêng |
| Tệp khóa có dấu xung đột, lấy toàn bộ phía A mà không xét B | Hai nhánh đã thống nhất đầu vào chưa? | Đầu ra có thể trông sạch nhưng mất mục tiêu CLI 1.4.0 của B | Hợp nhất ý định và đầu vào, rồi tạo lại đầu ra bằng công cụ; đối chiếu cả hai nhánh và lập lại kế hoạch cho S2 |
| Chênh lệch khóa rất lớn nhưng chấp nhận vì “đều mới hơn” | Có nâng toàn bộ hoặc đổi công cụ ngoài phạm vi? | Nâng toàn bộ hay đổi công cụ trộn nhiều nguyên nhân, làm khó kiểm chứng và hoàn nguyên | Tách thay đổi không liên quan; chỉ nhận phần có lý do và bằng chứng, truy đường nguyên nhân cho từng thay đổi bắc cầu |

## Bài thực hành

Chỉ sử dụng danh mục đóng ở mục 4. Viết câu trả lời dưới dạng bảng hoặc lập luận; không tạo dự án, cài gói hay tạo tệp khóa.

### Bài 1: Nhóm tối thiểu

Bạn đổi web lên 3.0.0 nhưng giữ CLI 1.3.0. Hãy liệt kê những gói trực tiếp khác phải đổi để có nghiệm, hai giao ràng buộc ban đầu gây lỗi và các gói bắc cầu phải đổi. Vì sao CLI được giữ nguyên nhưng vẫn cần kiểm thử hồi quy?

### Bài 2: Cập nhật CLI độc lập

Từ S0, chỉ nâng CLI lên 1.4.0. Hãy điền ảnh phiên bản S-B cho đủ sáu gói. Có cần nâng schema hay công cụ kiểm thử không? Giải thích bằng các khoảng thay vì số phiên bản mới hơn.

### Bài 3: Hồ sơ tái tạo còn thiếu

Một đề xuất chỉ ghi “đã thử trên Python 3.12, dùng khóa mới, mọi thứ đều ổn”. Hãy chỉ ra ít nhất năm thông tin hoặc bằng chứng còn thiếu trước khi coi đề xuất đã sẵn sàng chấp nhận. Phân biệt thứ chưa ghi nhận với thứ chưa được kiểm tra.

### Bài 4: Ranh giới của `--frozen`

Một người thay khai báo sang M1 nhưng vẫn giữ khóa S0. Họ cho rằng chế độ `--frozen` là đủ để chứng minh khai báo và khóa khớp nhau. Sai ở đâu? Đề xuất một cổng xác minh đúng mục đích và giải thích vì sao vẫn phải kiểm tra hành vi.

### Bài 5: Hợp nhất hai nhánh

A thực hiện G1, B thực hiện G2 từ S0. Người hợp nhất lấy toàn bộ khóa của A rồi đóng đề xuất của B là đã hoàn tất. Hãy xác định ý định nào bị mất và mô tả thứ tự xử lý đầu vào, khóa, môi trường, kiểm thử.

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–5</summary>

### Bài 1

Db phải lên 4.2.0 và công cụ kiểm thử phải lên 2.0.0. Web mới đòi schema `>=2.1,<3`, trái với db cũ đòi `<2`. Công cụ kiểm thử cũ đòi web `<3`, trái với mục tiêu web `>=3`. Sau khi đổi cả nhóm, schema là 2.2.0 và wire là 1.8.0. CLI 1.3.0 chấp nhận wire `>=1.4,<2`, nên không chặn nghiệm. Nó vẫn cần kiểm thử vì cùng sử dụng wire vừa đổi.

### Bài 2

| Gói | Phiên bản S-B |
|---|---:|
| `minhhoa-web` | 2.4.0 |
| `minhhoa-db` | 4.1.0 |
| `minhhoa-cli` | 1.4.0 |
| `minhhoa-contract-test` | 1.0.0 |
| `minhhoa-schema` | 1.8.0 |
| `minhhoa-wire` | 1.8.0 |

Wire 1.8.0 thỏa yêu cầu mới của CLI và vẫn nằm trong các khoảng của web cũ, công cụ kiểm thử cũ. Không có cạnh nào của CLI đến schema. Vì thế schema và công cụ kiểm thử không bắt buộc phải đổi. Giữ chúng tại S0 làm nhóm nhỏ hơn mà vẫn có nghiệm.

### Bài 3

Cần biết bản mã nguồn, khai báo/khóa được dùng, phiên bản công cụ, Python đầy đủ, OS/kiến trúc, nhóm được chọn, cách tạo môi trường sạch và kiểm thử nào đã đạt. Cũng cần bằng chứng cho nhánh Python 3.11 trong hợp đồng. Không được tự diễn giải “mọi thứ ổn” thành đã chạy đủ ma trận. Ghi lại kết quả cũ là bổ sung hồ sơ; đánh giá một ô chưa từng được thực hiện là công việc kiểm chứng mới.

### Bài 4

`--frozen` bỏ kiểm tra độ khớp với khai báo, nên không làm cổng này thay cho kiểm tra khóa. Có thể lập kế hoạch dùng `uv lock --check`, rồi chỉ hiện thực hóa môi trường theo khóa đã được chấp nhận bằng chế độ không tự đổi khóa. Nghiệm hợp lệ vẫn chưa nói được lỗi đầu vào, đầu ra CLI hay ánh xạ dữ liệu có đổi nghĩa không; cần bằng chứng hành vi riêng.

### Bài 5

Khóa của A còn CLI 1.3.0, nên ý định nâng CLI 1.4.0 của B đã bị bỏ mất. Trước hết thống nhất giữ cả hai mục tiêu và hợp nhất khai báo/mã thích nghi. Tiếp theo tạo lại khóa theo đầu vào hợp nhất, đối chiếu S2, lập môi trường sạch cho các ô và kiểm tra trạng thái kết hợp. Không suy ra trạng thái kết hợp đã đạt chỉ vì hai nhánh riêng đã được đánh giá.

</details>

## Câu hỏi tự kiểm tra

1. Một khoảng phiên bản trong khai báo khác lựa chọn trong ảnh khóa ở điểm nào?
2. Vì sao “nhóm cập nhật” có thể chứa cả phụ thuộc runtime và công cụ thuộc nhóm `test`?
3. Tại sao danh sách từ `pip freeze` không đủ làm hồ sơ tái tạo ứng dụng cho mọi đích?
4. Hai nhánh đều có nghiệm riêng có bảo đảm trạng thái hợp nhất cũng có nghiệm và đúng hành vi không?
5. Nếu bản cập nhật thỏa mọi cạnh nhưng làm thay đổi định dạng đầu ra CLI đã cam kết, có thể duyệt chỉ dựa vào đồ thị không?
6. Hoàn nguyên riêng khóa, giữ nguyên mã đã chuyển sang API mới có tạo đường cơ sở nhất quán không?

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. Khoảng là miền được chấp nhận, còn ảnh khóa chọn một phiên bản cụ thể cho bài toán tương ứng. Nhiều lựa chọn có thể cùng thỏa khoảng, nên thay đổi ý định nâng cần được nêu riêng.
2. Nhóm cập nhật được xác định bởi quan hệ tương thích, không bởi nơi đặt khai báo. Công cụ `test` cũ có thể chặn web mới dù không được chọn vào môi trường runtime, vì trong tình huống này các nhóm cùng tham gia giải khóa.
3. `pip freeze` mô tả các gói đã cài ở một môi trường, không chứng minh đó là nghiệm tái tạo từ khai báo và không ghi đủ Python, nền tảng, công cụ, nhóm sử dụng hay bằng chứng hành vi. Trạng thái cục bộ còn có thể chứa gói cài tay không cần thiết.
4. Không. Hợp nhất có thể tạo miền ràng buộc mới vô nghiệm; kể cả khi có nghiệm như S2, tương tác kết hợp vẫn chưa được kiểm tra bởi kết quả riêng của A và B.
5. Không. Tính tương thích phiên bản chỉ là một cổng; thay đổi hợp đồng CLI cần mã thích nghi hoặc quyết định chấp nhận hành vi mới. Không sửa kỳ vọng chỉ để bỏ qua sai lệch.
6. Không. Mã mới có thể gọi API không tồn tại ở thư viện cũ. Cần đưa mã nguồn, khai báo, khóa và bản phân phối về cùng đường cơ sở, đồng thời xét tính đảo ngược dữ liệu nếu có thay đổi dữ liệu thật.

</details>

## Checklist nghiệm thu

- [ ] Mục tiêu đủ cụ thể để giải thích vì sao nhóm này tồn tại.
- [ ] Các gói trực tiếp phải đổi cùng nhau được tìm từ cạnh phụ thuộc, không từ cảm tính.
- [ ] Mỗi thay đổi bắc cầu trong khóa có đường nguyên nhân rõ ràng.
- [ ] Python, nền tảng, nhóm phụ thuộc và công cụ được ghi nhận; ô chưa kiểm tra được đánh dấu đúng.
- [ ] Khai báo và khóa đi cùng một bản nguồn, không sửa tay đầu ra do công cụ quản lý.
- [ ] Phân biệt kiểm tra khóa với thao tác có thể tạo khóa mới hoặc đồng bộ môi trường.
- [ ] Có kế hoạch kiểm tra môi trường sạch, runtime tối thiểu và bản phân phối dự kiến.
- [ ] Kiểm thử bám theo hành vi bị ảnh hưởng, kể cả gói không đổi phiên bản nhưng dùng phụ thuộc bắc cầu mới.
- [ ] Khi hợp nhất, ý định của cả hai nhánh được bảo toàn và kết quả kết hợp được kiểm tra lại.
- [ ] Có điều kiện dừng và đường hoàn nguyên nhất quán cho mã nguồn, khai báo, khóa và bản phân phối.

## Tổng kết

Điểm cốt lõi của hiện đại hóa phụ thuộc là quản lý một chuỗi bằng chứng: **mục tiêu rõ → nhóm có lý do → ràng buộc có nghiệm → khóa khớp đầu vào → môi trường tái tạo được → hành vi được bảo toàn**. Bài này hoàn thành phần phân tích tĩnh và thiết kế kế hoạch; không có cài đặt, thực thi hay phát hành thật nào được thực hiện.

## Tài liệu tham khảo

- [Python Packaging: Dependency specifiers](https://packaging.python.org/en/latest/specifications/dependency-specifiers/)  
  Tra cứu cách viết cận phiên bản, extras và marker khi đọc các cạnh tương thích.
- [uv: Locking and syncing](https://docs.astral.sh/uv/concepts/projects/sync/)  
  Tra cứu vòng đời khóa, đồng bộ môi trường và sự khác nhau giữa kiểm tra khóa với bỏ kiểm tra độ khớp.
- [uv: Managing dependencies, dependency groups](https://docs.astral.sh/uv/concepts/projects/dependencies/#dependency-groups)  
  Tra cứu cách các nhóm phụ thuộc tham gia giải khóa; phân biệt nhóm cấu hình với nhóm cập nhật của bài.
- [Python 3.12: venv](https://docs.python.org/3.12/library/venv.html)  
  Tra cứu tính biệt lập và khả năng tạo lại môi trường ảo thay vì sao chép nó như mã nguồn.
- [uv: Tham chiếu dòng lệnh](https://docs.astral.sh/uv/reference/cli/)  
  Tra cứu ngữ nghĩa `lock`, `sync`, `--check`, `--locked`, `--frozen` và nâng có chỉ định; trong bài chỉ đọc tham chiếu, không chạy lệnh.
