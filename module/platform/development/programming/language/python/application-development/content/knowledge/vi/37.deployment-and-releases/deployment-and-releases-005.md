# Phối hợp phát hành mã, migration và thay đổi cấu hình

> **Trọng tâm bài học:** Phối hợp revision mã, schema và cấu hình bằng ma trận tương thích có điều kiện dữ liệu và tập tác nhân đọc/ghi rõ ràng. **Nguyên tắc cốt lõi:** Chỉ xét bước tiếp theo hoặc đích quay lui khi đã chứng minh trạng thái đích bảo toàn thông tin; quay lui mã không tự phục hồi dữ liệu đã thay đổi.

## Mục tiêu học tập

Một bản phát hành ứng dụng Python có thể làm thay đổi đồng thời mã xử lý, cách lưu dữ liệu và cách bật tính năng. Mã mới chạy được trên máy phát triển chưa chứng minh rằng mã cũ vẫn đọc được dữ liệu trong lúc chuyển tiếp, hoặc rằng có thể quay lại bản cũ sau khi đã có dữ liệu mới.

Sau bài này, bạn có thể:

- Mô tả bản phát hành bằng bộ phiên bản mã, schema, cấu hình và các điều kiện dữ liệu đi kèm.
- Lập ma trận tương thích cho cả trạng thái ổn định lẫn giai đoạn các tiến trình cũ và mới cùng tồn tại.
- Chia một thay đổi khó đảo ngược thành các bước mở rộng, chuyển tiếp và thu gọn có cổng kiểm tra.
- Phân biệt quay lui mã, đổi lại cấu hình, đảo migration và phục hồi dữ liệu.
- Viết kế hoạch phát hành có bằng chứng, người chịu trách nhiệm và tiêu chí dừng rõ ràng.

Toàn bộ ví dụ dùng ứng dụng danh mục sách Python **do nhóm phát triển sở hữu**, với ba bản ghi hư cấu. Đây là bài tập đọc bảng và lập tài liệu, không phải hướng dẫn thao tác hệ thống. Không có lệnh triển khai, mã migration, SQL thay đổi dữ liệu, thông tin đăng nhập hay địa chỉ dịch vụ. Các trạng thái bên dưới là trạng thái **đề xuất** để phân tích, không phải kết quả đã thực hiện.

## 1. Đơn vị phát hành lớn hơn một phiên bản mã

Với ứng dụng có cơ sở dữ liệu, nên mô tả một trạng thái bằng:

```text
Trạng thái = (R, S, K, D, P)
R: revision mã và gói phụ thuộc đi kèm
S: revision schema và lịch sử migration tương ứng
K: revision cấu hình có hiệu lực
D: các bất biến dữ liệu đang được bảo đảm
P: tập tiến trình hoặc tác nhân còn đọc, ghi dữ liệu
```

`R` không chỉ là mã web. Một lệnh CLI, worker tác vụ nền, tác vụ định kỳ hoặc công cụ xuất báo cáo cũng có thể dùng cùng model. Nếu web đã lên bản mới nhưng worker còn ghi theo định dạng cũ, quá trình chuyển tiếp chưa hoàn thành. Chạy bằng WSGI hay ASGI không làm mất yêu cầu tương thích này.

Cấu hình là một phần của hợp đồng vận hành. Đổi cờ đọc dữ liệu có thể làm thay đổi hành vi ngay cả khi artifact mã không đổi. Vì vậy, “đã phát hành R1” chưa đủ; cần biết R1 đang đọc schema nào và dùng K nào.

Một hồ sơ phát hành nên liên kết được:

| Thành phần | Nội dung cần ghi trong hồ sơ |
|---|---|
| Mã ứng dụng | Định danh bất biến của artifact, revision nguồn, phiên bản Python và phụ thuộc đã kiểm chứng |
| Migration | Định danh và quan hệ phụ thuộc của thay đổi schema, phân biệt thay đổi cấu trúc với chuyển dữ liệu |
| Cấu hình | Tên khóa, kiểu, giá trị công khai nếu có, revision và thời điểm có hiệu lực dự kiến |
| Dữ liệu | Nguồn dữ liệu có thẩm quyền, quy tắc chuyển đổi, điều kiện đầy đủ và nhất quán |
| Tác nhân | Web, worker, CLI, lịch tác vụ và thành phần đọc dữ liệu còn nằm trong phạm vi |
| Quyết định | Điều kiện cho đi tiếp, dừng hoặc chọn một trạng thái quay về đã chứng minh tương thích |

Không xây lại artifact khác dưới cùng định danh khi quay lui. Cần phân biệt được “quay về artifact cũ đã biết” với “biên dịch lại mã cũ nhưng nhận phụ thuộc mới”.

## 2. Tương thích phải có hướng và có điều kiện

Hai câu hỏi khác nhau thường bị gộp thành một:

1. **Mã cũ có chịu được schema mở rộng không?** Ví dụ, thêm một trường tùy chọn mà mã cũ không dùng.
2. **Mã mới có chạy được khi schema chưa mở rộng không?** Nếu mã mới truy cập trường chưa tồn tại, câu trả lời thường là không.

Một thay đổi “chỉ thêm cột” cũng chưa tự động an toàn: mã có thể phụ thuộc vào thứ tự cột, bộ phân tích dữ liệu có thể từ chối trường lạ, hoặc thao tác schema có thể vượt ngân sách khóa. Tương thích hành vi và tác động vận hành cần được xét riêng.

Ngoài chiều đọc, phải xét chiều ghi. Mã cũ có thể ghi dữ liệu mà mã mới không hiểu. Mã mới có thể ghi dữ liệu mà mã cũ đọc sai dù schema vẫn còn đủ các cột cũ. Tương tự, cấu hình mới có thể chứa một giá trị mà bộ phân tích cấu hình cũ không chấp nhận.

Do đó, mỗi ô “được phép” trong ma trận phải trả lời được:

- Những trường nào cần tồn tại? Trường nào được phép thiếu giá trị?
- Bên nào là nguồn dữ liệu có thẩm quyền tại giai đoạn này?
- Ai có thể ghi, và họ duy trì bất biến nào?
- Giá trị cấu hình nào được revision mã đó hiểu?
- Việc quay về revision trước có còn giữ nguyên nghĩa của dữ liệu không?

Khi chưa có bằng chứng, đánh dấu **chưa xác nhận**, không ngầm coi là tương thích.

## 3. Sản phẩm mẫu: đổi nơi lưu tiêu đề sách

Ứng dụng “Tủ sách nội bộ” đang lưu tiêu đề trong trường `display_name`. Nhóm muốn chuyển tên trường chuẩn thành `catalog_title` nhưng giữ nguyên ý nghĩa và nguyên văn tiêu đề. Không chuẩn hóa chữ hoa, không bỏ dấu, không cắt khoảng trắng và không đổi mã sách trong bài tập này.

### 3.1. Các revision schema dự kiến

| Schema | Trường và ràng buộc liên quan | Ý nghĩa trong kế hoạch |
|---|---|---|
| `S0` | `id`; `display_name` bắt buộc; chưa có `catalog_title` | Trạng thái ban đầu |
| `S1` | Giữ `id`; giữ `display_name` nhưng cho phép thiếu ở mức lưu trữ; thêm `catalog_title` cho phép thiếu | Schema cầu nối cho cả mã cũ và mã mới |
| `S2` | Giữ `id`; `catalog_title` bắt buộc; không còn `display_name` | Đích thu gọn chỉ được xem xét sau các cổng dữ liệu và tương thích |

Việc nới ràng buộc lưu trữ của `display_name` trong `S1` có chủ đích: bản mã mới chỉ ghi trường chuẩn cần có khả năng tạo bản ghi mà không cung cấp trường cũ. Tuy nhiên, **trong thời gian còn hỗ trợ mã cũ, mọi bản ghi vẫn phải có `display_name` hợp lệ**. Cơ sở dữ liệu cho phép thiếu không có nghĩa ứng dụng được phép tạo dữ liệu thiếu ở mọi giai đoạn.

`S2` là một đề xuất thay đổi hợp đồng. Bài học không cung cấp cách xóa trường hay thực hiện thay đổi đó. Nếu trường cũ còn chứa thông tin duy nhất cần lưu giữ, hoặc còn yêu cầu lưu trữ chưa được giải quyết, kế hoạch phải dừng trước `S2`.

### 3.2. Các revision mã dự kiến

| Revision | Quy tắc đọc | Quy tắc ghi và yêu cầu |
|---|---|---|
| `R0` cũ | Chỉ đọc `display_name` | Chỉ ghi `display_name`; yêu cầu tiêu đề hợp lệ; chỉ chấp nhận chế độ `legacy` |
| `R1` cầu nối | Chế độ `legacy` đọc trường cũ; chế độ `canonical` đọc trường mới, chỉ dùng trường cũ khi trường mới chưa có giá trị | Ghi hai trường bằng cùng một tiêu đề trong một giao dịch của ứng dụng; cần cả hai trường của `S1` |
| `R2` mới | Chỉ đọc `catalog_title` | Chỉ ghi `catalog_title`; không tham chiếu trường cũ; chỉ chấp nhận chế độ `canonical` hoặc thiếu khóa chọn nguồn với mặc định `canonical` |

Đây là hợp đồng được thiết kế riêng cho ví dụ, không phải hành vi mặc định của một framework Python. Khi nói `R1` ghi hai trường trong một giao dịch, ta đang đặt ra yêu cầu triển khai cần được chứng minh, không khẳng định một cờ cấu hình tự tạo ra giao dịch đó.

Cơ chế đọc dự phòng của `R1` chỉ hỗ trợ giai đoạn chuyển tiếp. Nó không phát hiện được một giá trị mới **đã có nhưng lỗi thời**. Nếu `R0` thay đổi trường cũ, một giá trị không rỗng trong trường mới vẫn có thể sai. Vì thế không bật chế độ `canonical` chỉ vì mọi ô mới đều đã có dữ liệu.

### 3.3. Các revision cấu hình công khai

| Revision cấu hình | Giá trị minh họa | Mục đích |
|---|---|---|
| `K0` | `CATALOG_TITLE_SOURCE=legacy`; `CATALOG_HEADING=Tủ sách` | Giữ hành vi cũ |
| `K1` | `CATALOG_TITLE_SOURCE=canonical`; giữ nguyên tiêu đề giao diện | Chuyển nguồn đọc sau khi dữ liệu đạt điều kiện |
| `K2` | Không còn khóa chọn nguồn; vẫn có `CATALOG_HEADING=Tủ sách` | Dọn cấu hình chuyển tiếp khi chỉ còn `R2` |

Các khóa và giá trị trên đều không bí mật. Theo nguyên tắc tách cấu hình khỏi mã của [The Twelve-Factor App](https://12factor.net/config), cấu hình có thể khác giữa các lần triển khai. Tách riêng chúng cũng giúp ghi rõ một thay đổi hành vi do cấu hình gây ra.

Trong ví dụ, ứng dụng kiểm tra giá trị cấu hình khi khởi tạo: `R0` không chấp nhận `canonical`; `R1` yêu cầu khóa chọn nguồn; `R2` không chấp nhận `legacy`. Không âm thầm chọn nguồn đọc khác khi gặp giá trị sai. Với hệ thống thật, nơi và thời điểm nạp cấu hình phải được ghi rõ; thay đổi cấu hình lưu bên ngoài không đồng nghĩa mọi tiến trình đã nhận giá trị mới.

### 3.4. Dữ liệu hư cấu để tự đối chiếu

Ký hiệu `∅` nghĩa là chưa có giá trị, không phải chuỗi ký tự được lưu.

| Mã sách | `display_name` ban đầu | `catalog_title` ngay sau mở rộng |
|---|---|---|
| `B001` | Python căn bản | ∅ |
| `B002` | API nhập môn | ∅ |
| `B003` | Kiểm thử ứng dụng | ∅ |

Sau bước điền dữ liệu đúng, tập mã vẫn là `{B001, B002, B003}` và hai trường của từng bản ghi phải bằng nhau nguyên văn. Đây là mốc `D1`. Trước đó, `D0` chỉ bảo đảm trường cũ đầy đủ và có thẩm quyền.

Sau khi có tác nhân `R2` chỉ ghi trường mới, ta bước sang `D2`: trường chuẩn đầy đủ và có thẩm quyền, nhưng trường cũ không còn được bảo đảm đồng bộ. Chẳng hạn, một sửa đổi hợp lệ có thể làm `B002.catalog_title` thành “API thực hành”, trong khi `B002.display_name` vẫn là “API nhập môn”. Số bản ghi vẫn là ba nhưng `R0` sẽ hiển thị sai. Ví dụ này cho thấy đếm đủ bản ghi không đủ để chứng minh quay lui an toàn.

### 3.5. Sản phẩm bàn giao: bảng quyết định đầu-cuối

Đầu vào của sản phẩm là ba bản ghi ở mục 3.4 cùng các hợp đồng `R0–R2`, `S0–S2`, `K0–K2` ở trên. Đầu ra là **bảng quyết định tĩnh đã điền** dưới đây để nhóm sở hữu ứng dụng rà soát, không phải kết quả triển khai hay quyền thực hiện thay đổi. Mỗi chuyển tiếp chỉ được xét khi đủ bằng chứng; cổng K2 độc lập với cổng S2. Các mục 4–9 giải thích chi tiết từng quyết định.

| Trạng thái xuất phát | Trạng thái dự kiến được xét | Tiêu chí chấp nhận trong hồ sơ | Ranh giới cần giữ |
|---|---|---|---|
| `R0/S0/K0/D0` | `R0/S1/K0/D0` | Giữ đúng ba mã và nguyên văn tiêu đề cũ; đặc tả tương thích mã cũ với schema mở rộng | Chưa chuyển nguồn đọc |
| `R0/S1/K0` | `R0/R1 + S1 + K0` | Mọi tác nhân còn đọc nguồn cũ; `R1` duy trì ghi kép theo hợp đồng | Chưa công nhận trường chuẩn là nguồn có thẩm quyền |
| Chỉ còn `R1/S1/K0` | `R1/S1/K0/D1` | Không còn nguồn ghi `R0`; đủ tập mã; ba cặp tiêu đề bằng nhau nguyên văn; có quy tắc xử lý cập nhật đồng thời | Dừng nếu thiếu, trùng mã hoặc lệch dù một cặp |
| `R1/S1/K0/D1` | `R1/S1/K1/D1` | Mọi ghi vẫn là ghi kép nhất quán; từng tác nhân đã nhận cấu hình được ghi nhận | Chỉ xét lại `K0` nếu bất biến hai trường vẫn đúng |
| `R1/S1/K1` | `R1/R2 + S1 + K1`, rồi chỉ `R2` | Không còn đường đọc `legacy`; trường chuẩn đầy đủ và có thẩm quyền | Từ lúc `R2` được phép ghi, chỉ xét đích cầu nối `R1/S1/K1` nếu dữ liệu chuẩn đúng, không dùng `R0/K0` |
| Chỉ `R2/S1/K1/D2` | Xét `R2/S2/K1/D2` | Hết phụ thuộc trường cũ, kể cả báo cáo; đủ dữ liệu chuẩn; đã giải quyết lưu giữ và kết thúc cửa sổ quay lui cũ | Không quay về `R1` trên `S2` |
| Chỉ `R2`, với `S1` hoặc `S2` | Xét `K2` độc lập với cổng schema | Không tác nhân nào còn cần khóa chọn nguồn; mặc định của `R2` là `canonical` | Đạt cổng cấu hình không thay thế cổng bảo toàn dữ liệu |

Ba quyết định thiết kế chính:

- **Giữ schema cầu nối:** `S1` cho phép nhiều revision cùng tồn tại; vì `R1` ghi kép nên vẫn cần cả hai trường, dù đang đọc nguồn nào.
- **Tách đổi nguồn đọc khỏi đổi artifact:** bước `K0 → K1` giữ `R1` để kiểm tra hành vi đọc riêng, tránh quy kết nhầm lỗi dữ liệu thành lỗi gói mã.
- **Gắn đích quay lui với nguồn có thẩm quyền:** sau ghi kiểu `R2`, nguồn cũ có thể lỗi thời; đích chỉ có đủ cột chưa đủ điều kiện đọc đúng.

**Nhánh ngoại lệ:** nếu worker `R0` còn sửa tiêu đề cũ sau lượt điền, hàng xét `K1` phải kết luận **DỪNG**, kể cả mọi ô `catalog_title` đều không rỗng. Hồ sơ cần xác định hết nguồn ghi cũ và bằng chứng đối chiếu lại; không dùng đọc dự phòng để hợp thức hóa một giá trị chuẩn đã lỗi thời.

## 4. Ma trận mã, schema và cấu hình

### 4.1. Hình dạng schema có đáp ứng mã không?

| Mã \ Schema | `S0` | `S1` | `S2` |
|---|---|---|---|
| `R0` | Có, với `K0` | Có điều kiện: trường cũ đầy đủ và còn có thẩm quyền | Không: thiếu trường cũ |
| `R1` | Không: thiếu trường mới mà mã ghi | Có, còn phải kiểm tra cấu hình và trạng thái dữ liệu | Không: mã ghi kép vẫn cần trường cũ |
| `R2` | Không: thiếu trường chuẩn | Có điều kiện: trường chuẩn đã đầy đủ, có thẩm quyền | Có, với dữ liệu và cấu hình hợp lệ |

### 4.2. Mã có hiểu cấu hình không?

| Mã \ Cấu hình | `K0` | `K1` | `K2` |
|---|---|---|---|
| `R0` | Có | Không | Không |
| `R1` | Có | Có | Không |
| `R2` | Không | Có | Có |

Một ô “Có” ở bảng cấu hình không thể sửa một ô “Không” ở bảng schema. `R1 + S0 + K0` vẫn bị cấm dù chế độ đọc là `legacy`, bởi mã ghi kép còn cần trường mới. Ngược lại, `R0 + S1 + K0` có thể có đủ cột nhưng sai về nghĩa sau khi đã có ghi mới kiểu `R2`.

### 4.3. Những tổ hợp chuyển tiếp cần xét riêng

| Tổ hợp dự kiến | Quyết định | Căn cứ |
|---|---|---|
| `R0 + S0 + K0 + D0` | Hợp lệ ban đầu | Mã đọc và ghi nguồn cũ |
| `R0/R1 + S1 + K0` | Có điều kiện | Mọi tác nhân duy trì trường cũ; không đọc trường chuẩn làm nguồn chính |
| Chỉ `R1 + S1 + K0 + D1` | Hợp lệ trước chuyển nguồn | Đã hết tác nhân chỉ ghi trường cũ, đã đối chiếu dữ liệu |
| `R1 + S1 + K0/K1 + D1` | Có điều kiện | Các tiến trình có thể khác cấu hình tạm thời nhưng hai nguồn đọc bằng nhau và mọi ghi còn là ghi kép |
| `R1/R2 + S1 + K1` | Có điều kiện | Mọi đọc đều ưu tiên trường chuẩn đã đầy đủ; không còn đường đọc `legacy` |
| `R0 + S1 + K0 + D2` | Không được dùng làm đích quay về | Trường cũ có thể lỗi thời hoặc thiếu, dù cột vẫn tồn tại |
| `R2 + S2 + K1/K2` | Đích dự kiến sau thu gọn | Không còn phụ thuộc vào trường hoặc khóa cấu hình cũ |

Các bảng này là hợp đồng của ví dụ. Chúng chưa phải bằng chứng một cơ sở dữ liệu hoặc một gói ứng dụng cụ thể đã đáp ứng hợp đồng đó.

## 5. Expand/contract: mở rộng trước, thu gọn sau khi hết phụ thuộc

Mẫu expand/contract tách việc thêm khả năng mới khỏi việc bỏ khả năng cũ. Hướng dẫn [expand-and-contract của Prisma](https://www.prisma.io/docs/guides/database/data-migration) cũng mô tả việc thêm trường mới trước và chỉ loại trường cũ khi không còn nơi đọc nó. Bài học vận dụng ý tưởng này ở mức kế hoạch, không dùng công cụ hay mã của Prisma.

Với tình huống mẫu, đường đi dự kiến là:

```text
(R0, S0, K0)
    -> (R0, S1, K0)
    -> (R0/R1, S1, K0)
    -> (R1, S1, K0, D1)
    -> (R1, S1, K1)
    -> (R1/R2, S1, K1)
    -> (R2, S1, K1)
    -> xem xét (R2, S2, K1)
    -> xem xét (R2, S2, K2)
```

Mũi tên chỉ quan hệ phụ thuộc, không phải lệnh để thực hiện. Mỗi mũi tên có cổng kiểm tra và có thể dừng lâu ở trạng thái cầu nối.

Sơ đồ sau bổ sung các nhánh dừng khi rà soát tài liệu; không biểu diễn thao tác trên hệ thống:

```mermaid
flowchart TD
    A["Chốt hợp đồng R, S, K, D, P"] --> B{"Đủ bằng chứng bảo toàn dữ liệu?"}
    B -->|Chưa| X["Dừng và bổ sung hồ sơ"]
    B -->|Đủ| C["Xét S1, giữ R0 và K0"]
    C --> D["Xét R0/R1 cùng tồn tại, chỉ đọc nguồn cũ"]
    D --> E{"Hết R0 và dữ liệu đạt D1?"}
    E -->|Chưa| X
    E -->|Đạt| F["Xét R1 và K1, vẫn ghi kép"]
    F --> G{"Hết đường đọc legacy?"}
    G -->|Chưa| X
    G -->|Đã hết| H["Xét R2 và D2, khóa đích quay về R0"]
    H --> I{"Hết phụ thuộc cũ và đã giải quyết lưu giữ?"}
    I -->|Chưa| X
    I -->|Đạt| J["Xét S2, kết thúc đích quay về R1"]
    H --> K{"Chỉ còn mã không cần khóa chọn nguồn?"}
    K -->|Chưa| X
    K -->|Đúng| L["Xét K2 độc lập với cổng S2"]
```

### Giai đoạn A: chốt hợp đồng trước thay đổi

Hồ sơ cần nêu rõ `R0`, `R1`, `R2` làm gì, tập tác nhân đọc/ghi nào thuộc phạm vi và ai phê duyệt đi tiếp. Phải có kế hoạch bảo toàn dữ liệu và bằng chứng khả năng phục hồi phù hợp với mục tiêu mất dữ liệu tối đa, thời gian gián đoạn tối đa của hệ thống. Chỉ biết “có bản sao lưu” chưa chứng minh rằng phục hồi sẽ dùng được.

Nếu không xác định được nguồn ghi, revision đang chạy hoặc điều kiện phục hồi, dừng ở bước chuẩn bị. Không dùng phát hành để khám phá các giả định nền tảng còn thiếu.

### Giai đoạn B: mở rộng schema đến `S1`

Đề xuất `S1` cần bảo toàn mọi mã sách và nguyên văn trường cũ. `R0` vẫn là bên đọc/ghi hợp lệ, `K0` không đổi. Người phụ trách cơ sở dữ liệu phải đánh giá riêng khóa, thời gian thao tác và hỗ trợ giao dịch của đúng backend, phiên bản cùng dữ liệu dự kiến; tương thích logic không bảo đảm thay đổi schema không gây gián đoạn.

Một tác nhân chuyên trách được chỉ định chịu trách nhiệm theo dõi migration. Không gắn việc tự thay đổi schema vào mọi lần khởi động web hoặc mọi worker. Khi kết quả một bước chưa rõ, cần xác minh trạng thái trước khi cân nhắc thử lại, thay vì suy đoán rằng chưa thành công nghĩa là chưa thay đổi gì.

### Giai đoạn C: đưa mã cầu nối `R1` vào khi vẫn giữ `K0`

Trong khoảng `R0/R1` cùng tồn tại, mọi nơi vẫn đọc trường cũ. `R1` duy trì ghi kép nhưng `R0` chưa làm vậy. Vì thế chưa có cơ sở khẳng định trường mới luôn đúng, kể cả nếu một lượt điền dữ liệu đã hoàn tất.

Điều kiện rời giai đoạn này là không còn bất kỳ tác nhân `R0` nào có thể ghi. Danh sách phải bao gồm worker lâu sống, lệnh CLI theo lịch và tác vụ đã xếp hàng có thể gọi lại logic cũ, không chỉ số lượng tiến trình web.

### Giai đoạn D: điền và đối chiếu dữ liệu đến `D1`

Sau khi mọi tác nhân ghi đều là `R1`, kế hoạch chuyển dữ liệu lấy trường cũ làm nguồn có thẩm quyền để điền hoặc đối chiếu trường mới. Quy tắc phải xử lý được ghi đồng thời, tạm dừng và tiếp tục mà không ghi đè một cập nhật mới hơn bằng bản đọc cũ.

Đây là yêu cầu của tài liệu thiết kế, không phải chỉ dẫn chạy một vòng cập nhật. Với ba bản ghi hư cấu, kết quả mong đợi là hai trường bằng nhau nguyên văn, không thiếu mã và không sinh bản ghi trùng. Với dữ liệu lớn, cần thêm thiết kế phạm vi lô, mốc tiến độ và kiểm tra độ mới; chưa xác định được những yếu tố này thì chưa đủ điều kiện thực hiện.

### Giai đoạn E: đổi nguồn đọc sang `K1` khi vẫn dùng `R1`

Chỉ xem xét `K1` sau khi `D1` đã được xác nhận và không còn tác nhân chỉ ghi trường cũ. Thay đổi cấu hình này được tách khỏi thay đổi artifact để dễ quy nguyên nhân nếu hành vi đọc sai.

Ở đây vẫn có thể đề xuất quay lại `K0` nếu mọi ghi kể từ `D1` đều là ghi kép nhất quán. Điều kiện đó phải được xác nhận lại tại thời điểm quyết định; không dùng kết luận cũ sau khi tập tác nhân đã thay đổi.

### Giai đoạn F: chuyển sang `R2`, khóa đường quay về nguồn cũ

`R1/K1` và `R2/K1` cùng đọc trường chuẩn. Chúng có thể cùng tồn tại trên `S1` nếu các hợp đồng trên được đáp ứng. Từ khi cho phép `R2` ghi, kế hoạch phải coi trường cũ không còn được bảo đảm đồng bộ. Không chờ tới lúc thấy lỗi mới thay đổi chính sách quay lui.

Đích quay lui gần nhất có thể còn hợp lệ là `R1 + S1 + K1`, không phải `R0 + K0`. Ngay cả đích này cũng chỉ phù hợp nếu dữ liệu chuẩn chưa bị lỗi; một lỗi mã đã ghi sai dữ liệu không được khắc phục chỉ bằng thay artifact.

### Giai đoạn G: xem xét thu gọn và dọn cấu hình

Đề xuất `S2` chỉ được xét khi mọi tác nhân đều dùng `R2`, không còn truy vấn, tác vụ, báo cáo hay lịch sử migration phụ thuộc cần giữ ở trường cũ, dữ liệu chuẩn đạt ràng buộc và cửa sổ quay lui về `R1` đã được chủ động kết thúc. Yêu cầu lưu giữ dữ liệu phải được giải quyết trước, không suy luận rằng “không đọc nữa” đồng nghĩa “được phép bỏ”.

`K2` chỉ được xét khi không còn `R0` hoặc `R1` cần khóa chọn nguồn. Khi đã chỉ có `R2`, việc dọn khóa và việc thu gọn schema có thể có quan hệ độc lập về kỹ thuật; vẫn nên ghi thành hai quyết định để dễ kiểm chứng. Không có quy tắc chung rằng mọi thay đổi cấu hình luôn phải đứng trước hoặc sau mọi migration.

## 6. Kế hoạch dữ liệu: giữ được thông tin mới là tiêu chí chính

### 6.1. Phân biệt thay đổi cấu trúc với thay đổi dữ liệu

Thêm một trường chưa đồng nghĩa dữ liệu cũ đã được chuyển đầy đủ. Lịch sử migration ghi nhận bước nào đã được đánh dấu áp dụng, nhưng không thay thế việc kiểm tra nội dung và nghĩa dữ liệu.

Đối với ví dụ, tài liệu chuyển dữ liệu cần ghi ít nhất:

| Câu hỏi | Câu trả lời của tình huống mẫu |
|---|---|
| Chuyển đổi có đổi nghĩa không? | Không; sao chép nguyên văn tiêu đề, giữ nguyên mã |
| Nguồn có thẩm quyền trước chuyển đọc? | `display_name` |
| Khi nào nguồn có thẩm quyền đổi? | Sau cổng `D1`, khi chỉ còn tác nhân ghi kép và quyết định `K1` được chấp nhận |
| Ai giữ hai trường đồng bộ? | `R1`; `R0` và `R2` không bảo đảm điều này |
| Điều kiện đầy đủ ở `D1`? | Đúng ba mã sách; trường chuẩn không thiếu; từng cặp tiêu đề bằng nhau |
| Khi nào phép so hai trường hết phù hợp? | Sau khi cho phép ghi kiểu `R2`; lúc đó cần kiểm tra trường chuẩn theo hợp đồng mới |
| Nếu phép chuyển đổi bị gián đoạn? | Hồ sơ phải nêu cách nhận diện phần đã hoàn tất và điều kiện tiếp tục an toàn; chưa rõ thì dừng |

### 6.2. Ghi kép không tự giải quyết mọi vấn đề

Hai lần ghi rời nhau có thể chỉ thành công một nửa. Một lượt điền dữ liệu có thể đọc tiêu đề cũ, rồi ghi đè lên tiêu đề mới vừa được tác nhân khác cập nhật. Retry có thể tạo bản ghi trùng nếu không có định danh và quy tắc lặp lại rõ ràng.

Tài liệu cần yêu cầu tính nhất quán của một thay đổi nghiệp vụ, cách phát hiện xung đột và cách đối chiếu lại. Với các hệ lưu trữ khác nhau, không được mặc định có một giao dịch chung. Trong bài này, hai trường cùng nằm trong một bản ghi và `R1` được yêu cầu ghi chúng trong một giao dịch ứng dụng; ta không mở rộng giả định đó sang dịch vụ khác.

### 6.3. Đảo được thao tác không có nghĩa khôi phục được thông tin

Nếu một biến đổi gộp nhiều giá trị thành một, phép đảo có thể không xác định. Nếu quay về bản sao cũ, những thay đổi hợp lệ phát sinh sau thời điểm sao lưu cần được xử lý theo kế hoạch riêng. Vì vậy, “có migration ngược” và “có bản sao lưu” đều không phải giấy bảo đảm không mất dữ liệu.

Trong ví dụ, không cần diễn tập bằng xóa trường. Có thể đánh giá kế hoạch trên bảng dữ liệu và liệt kê bằng chứng cần có trước khi người có thẩm quyền xem xét bất kỳ thay đổi thật nào.

## 7. Liên hệ với công cụ migration trong hệ sinh thái Python

Framework hỗ trợ quản lý lịch sử, nhưng không tự suy ra đầy đủ trình tự phát hành nhiều revision ứng dụng. Khi dùng công cụ khác nhau, cần đối chiếu tài liệu đúng phiên bản thay vì chuyển nguyên giả định từ công cụ này sang công cụ khác.

Với **Django 5.2**, một số điểm liên quan trực tiếp là:

- Thứ tự migration dựa trên quan hệ phụ thuộc; số thứ tự tên file không đủ để quyết định. [Tài liệu Django 5.2 về dependencies](https://docs.djangoproject.com/en/5.2/topics/migrations/#dependencies).
- Logic migration dữ liệu cần dùng model lịch sử, không nhập trực tiếp model hiện tại. [Tài liệu về historical models](https://docs.djangoproject.com/en/5.2/topics/migrations/#historical-models).
- `RunPython` không có `reverse_code` là thao tác không đảo ngược được theo cơ chế này. Có hàm đảo vẫn phải đánh giá việc bảo toàn thông tin. [Tham chiếu RunPython của Django 5.2](https://docs.djangoproject.com/en/5.2/ref/migration-operations/#runpython).

Những điểm trên được nêu để đọc và xét hồ sơ, không phải đề nghị tạo hoặc chạy migration. Trước một dự án thật, hồ sơ còn cần ghi backend, phiên bản, cách giao dịch được cấu hình và giới hạn vận hành đã kiểm chứng. Không lấy kết quả với một bộ dữ liệu nhỏ để suy ra tác động khóa hoặc thời gian trên tập dữ liệu khác.

Nếu dùng SQLAlchemy cùng Alembic hoặc một công cụ khác, vẫn cần trả lời các câu hỏi tương thích tương tự; bài này không khẳng định các công cụ có cùng API hoặc cùng cách xử lý giao dịch.

## 8. Phiếu quyết định, tiêu chí dừng và bằng chứng

Một kế hoạch hữu ích phải cho người đọc biết **khi nào không được đi tiếp**. Các ngưỡng sau dành cho bài tập tĩnh, không phải ngưỡng vận hành mặc định cho hệ thống thật.

| Cổng | Bằng chứng cần có trong hồ sơ | Điều kiện dừng |
|---|---|---|
| Trước mở rộng | Ma trận được thống nhất; đủ định danh artifact, schema, cấu hình; có người phụ trách và kế hoạch phục hồi | Không biết revision hiện có, chưa biết tác nhân ghi hoặc chưa xác nhận được bảo toàn dữ liệu |
| Sau đề xuất `S1` | Đặc tả giữ nguyên ba mã và trường cũ; kiểm tra tương thích `R0/S1/K0` được mô tả | Có thay đổi làm mất trường cũ, đổi mã hoặc làm mã cũ đọc sai |
| Trước `D1` | Danh mục không còn tác nhân `R0`; quy tắc xử lý ghi đồng thời và tiếp tục đã được xem xét | Còn tác nhân chỉ ghi trường cũ, hoặc chưa biết dữ liệu có thể lỗi thời như thế nào |
| Trước `K1` | Trong fixture: đủ ba mã, không thiếu tiêu đề chuẩn, không có cặp tiêu đề lệch; mọi tác nhân ghi kép | Thiếu dù một mã, thiếu dù một tiêu đề chuẩn hoặc lệch dù một cặp tại mốc này |
| Trước `R2` | Mọi tác nhân đọc nguồn chuẩn; đích quay lui chỉ dùng nguồn chuẩn được ghi rõ | Vẫn còn đường đọc `legacy`, hoặc kế hoạch còn mặc định quay về `R0` |
| Trước `S2` | Không còn phụ thuộc trường cũ; dữ liệu chuẩn đầy đủ; đã kết thúc cửa sổ quay lui cũ; yêu cầu lưu giữ được giải quyết | Chưa biết một tác nhân có còn dùng trường cũ không, hoặc trường cũ còn chứa thông tin duy nhất cần bảo toàn |
| Trước `K2` | Chỉ còn mã không cần khóa chọn nguồn | Còn tiến trình yêu cầu khóa đó |

Với hệ thống thực, phiếu còn cần ngưỡng sai lệch dữ liệu, lỗi nghiệp vụ, độ trễ và tác động cơ sở dữ liệu do nhóm xác định trước. Mỗi ngưỡng phải gắn với nơi lấy bằng chứng, người quyết định và hành động dừng đã được phê duyệt. Không chờ xảy ra bất thường mới chọn tiêu chuẩn để giải thích cho việc tiếp tục.

Một mẫu phiếu ghi nhận tối thiểu:

```text
Giai đoạn đang xét:
Trạng thái trước và trạng thái dự kiến sau:
Tác nhân đọc/ghi còn được phép tồn tại:
Nguồn dữ liệu có thẩm quyền:
Điều kiện dữ liệu phải giữ:
Bằng chứng tương thích đã có / còn thiếu:
Giới hạn quay lui hiện tại:
Người chịu trách nhiệm đánh giá và quyết định:
Kết luận: ĐỦ ĐIỀU KIỆN XEM XÉT / DỪNG VÌ THIẾU BẰNG CHỨNG
```

Mẫu này không phải quyền triển khai. Nó chỉ làm rõ căn cứ cho một quyết định về sau.

## 9. Khi có vấn đề: chọn đích tương thích thay vì mặc định quay về cũ nhất

| Vấn đề giả định | Phân tích trong kế hoạch |
|---|---|
| `R1` có lỗi khi vẫn ở `S1/K0`, chưa có `R2` ghi | Có thể xem xét đích `R0/S1/K0` nếu trường cũ vẫn đầy đủ, có thẩm quyền và dữ liệu chưa bị lỗi |
| Đọc bằng `K1` sai nhưng mọi tác nhân vẫn ghi kép đúng | Dừng chuyển tiếp; có thể xem xét lại `K0` sau khi xác nhận bất biến hai trường, không cần mặc định đảo schema |
| `R2` đã cập nhật tiêu đề chuẩn | Không dùng `R0/K0`; trường cũ có thể lỗi thời. Xét `R1/S1/K1` nếu đích này còn hợp lệ và dữ liệu chuẩn đúng |
| Đã ở `S2`, muốn quay về `R1` | Bị chặn theo ma trận vì thiếu trường cũ; cần một kế hoạch phục hồi tương thích riêng được xem xét, không chỉ đổi artifact |
| Kết quả migration không rõ | Dừng để xác minh schema, lịch sử và dữ liệu thực tế; không giả định chạy lại hoặc đảo bước sẽ an toàn |
| Dữ liệu chuẩn đã sai | Quay lui mã có thể chặn lỗi tiếp diễn nhưng không sửa dữ liệu đã ghi; cần đánh giá phạm vi và phương án phục hồi riêng |

Bốn hành động sau không tương đương:

- **Quay lui mã:** đổi artifact, giữ nguyên dữ liệu nếu không có quyết định khác.
- **Đổi lại cấu hình:** thay hành vi của mã đang có, chỉ có nghĩa khi mã còn hiểu giá trị đó.
- **Đảo migration:** thay đổi schema hoặc dữ liệu theo một đường ngược đã được công cụ hỗ trợ và nhóm đánh giá.
- **Phục hồi dữ liệu:** đưa dữ liệu về trạng thái được chọn, có thể ảnh hưởng các ghi hợp lệ phát sinh sau mốc đó.

Một phương án sửa tiến có thể phù hợp hơn quay lui khi hợp đồng dữ liệu đã thay đổi. Tuy nhiên, không chọn theo khẩu hiệu: phải so được trạng thái đích, dữ liệu bị ảnh hưởng và bằng chứng tương thích của từng phương án.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể trong hồ sơ |
|---|---|---|
| Cho `R1/S0/K0` qua vì chưa bật nguồn đọc mới | Chỉ xét chiều đọc; ghi kép vẫn chạm trường chưa có | Sai: chỉ kiểm tra `K0`. Đúng: đối chiếu cả hàng `R1` của ma trận schema và yêu cầu `S1` |
| Bật `K1` sau một lượt điền dù `R0` còn ghi | Trường mới không rỗng nhưng có thể lỗi thời; dự phòng khi thiếu không phát hiện được | Sai: lấy số ô có dữ liệu làm đủ. Đúng: xác nhận hết nguồn ghi cũ và đối chiếu lại từng cặp tại cổng `D1` |
| Coi hai lần ghi độc lập là ghi kép nhất quán | Một nửa thay đổi có thể thất bại, làm hai nguồn đọc khác nhau | Sai: chỉ ghi “có ghi kép”. Đúng: yêu cầu bằng chứng giao dịch cho một thay đổi nghiệp vụ và quy tắc phát hiện xung đột, tiếp tục an toàn |
| Quay về `R0/K0` sau khi `R2` đã ghi | Trường cũ có thể thiếu hoặc lỗi thời dù `S1` vẫn giữ cột | Sai: chọn bản cũ nhất còn khởi tạo được. Đúng: ghi ranh giới `D2`, chỉ xét `R1/S1/K1` nếu dữ liệu chuẩn đúng; dữ liệu sai cần đánh giá phục hồi riêng |
| Dọn khóa thành `K2` khi còn worker `R1` | `R1` yêu cầu khóa chọn nguồn nên không chấp nhận cấu hình thiếu | Sai: lấy revision của web đại diện toàn hệ thống. Đúng: kiểm kê cả worker, CLI, lịch tác vụ trước cổng `K2` |
| Dùng lịch sử migration hoặc sự tồn tại của bản sao lưu để tuyên bố dữ liệu đạt | Lịch sử không chứng minh nội dung đúng; bản sao cũ có thể thiếu các ghi hợp lệ về sau | Sai: đánh dấu hoàn tất theo công cụ. Đúng: kiểm tra tập mã, giá trị và nguồn có thẩm quyền; yêu cầu bằng chứng phục hồi và cách xử lý các ghi sau mốc sao lưu |

## Bài thực hành

**Bài tập lập kế hoạch trên dữ liệu tĩnh.** Các câu là những ca độc lập; không mang sửa đổi dữ liệu giả định của câu trước sang câu sau.

Không cần tạo cơ sở dữ liệu hay chạy ứng dụng. Dùng đúng ma trận, hợp đồng và ba bản ghi hư cấu trong bài để trả lời.

### Đề bài

1. Nhóm đề nghị đưa `R1` vào `S0` với `K0`, vì “chưa bật nguồn đọc mới”. Tổ hợp này có hợp lệ không? Chỉ rõ hợp đồng nào bị vi phạm.
2. Trên `S1`, một lượt điền đã làm hai trường bằng nhau. Sau đó một worker `R0` sửa `B002.display_name` thành “API thực hành”, còn trường chuẩn vẫn là “API nhập môn”. Có thể bật `K1` không? Cơ chế đọc dự phòng của `R1` có cứu được trường hợp này không?
3. Tất cả tác nhân đã là `R1/K0`. Hãy ghi bảng kết quả `D1` cho ba bản ghi ban đầu và nêu ba điều kiện bảo toàn dữ liệu cần kiểm tra.
4. `R2/K1` đã sửa tiêu đề chuẩn của `B002` thành “API thực hành”. Có thể coi `R0/S1/K0` là đích quay lui không? Đích cầu nối nào cần được xem xét thay thế nếu dữ liệu chuẩn vẫn đúng?
5. Web đã dùng `R2`, nhưng chưa xác định được revision của một tác vụ xuất báo cáo. Hồ sơ có đủ điều kiện xét `S2` không?
6. Khi chỉ còn `R2`, nhóm muốn bỏ khóa chọn nguồn và thu gọn schema trong cùng một quyết định. Hãy tách chúng thành hai cổng với điều kiện riêng.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành: tự đối chiếu</summary>

1. Không hợp lệ. `R1` ghi cả hai trường nên yêu cầu `S1`, kể cả khi đang đọc theo `legacy`.
2. Không bật `K1`. Trường chuẩn có giá trị nhưng đã lỗi thời. Cơ chế chỉ dự phòng khi thiếu giá trị không phát hiện được sai lệch này. Cần kết thúc sự hiện diện của mọi tác nhân chỉ ghi cũ và có bằng chứng đối chiếu lại trước chuyển nguồn.
3. Kết quả mong đợi:

   | Mã sách | `display_name` | `catalog_title` |
   |---|---|---|
   | `B001` | Python căn bản | Python căn bản |
   | `B002` | API nhập môn | API nhập môn |
   | `B003` | Kiểm thử ứng dụng | Kiểm thử ứng dụng |

   Ba điều kiện là giữ nguyên tập mã sách, không thiếu tiêu đề chuẩn và từng cặp tiêu đề bằng nhau nguyên văn. Bài này dùng lại dữ liệu ban đầu, độc lập với sửa đổi giả định trong câu 2.
4. Không. `R0` đọc tiêu đề cũ, có thể hiển thị sai. Có thể xem xét `R1/S1/K1` sau khi xác nhận các điều kiện tương thích; điều đó không tự sửa được dữ liệu nếu dữ liệu chuẩn đã bị lỗi.
5. Chưa đủ. Một phụ thuộc chưa xác định là lý do dừng, không phải bằng chứng rằng phụ thuộc đã hết.
6. Cổng thu gọn schema cần hết mọi phụ thuộc trường cũ, dữ liệu chuẩn đầy đủ, kết thúc cửa sổ quay lui cũ và giải quyết yêu cầu lưu giữ. Cổng dọn cấu hình cần mọi tác nhân không còn yêu cầu khóa chọn nguồn. Một cổng đạt không tự làm cổng kia đạt.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao bộ trạng thái phát hành cần thành phần `P`, không chỉ revision mã `R`?
2. Artifact không đổi có bảo đảm hành vi đọc dữ liệu không đổi không? Giải thích vai trò của `K`.
3. Trong `S1`, cơ sở dữ liệu cho phép thiếu `display_name`. Vì sao khi còn hỗ trợ `R0`, ứng dụng vẫn phải bảo đảm trường này hợp lệ?
4. Có hàm đảo migration hoặc có bản sao lưu có đủ để cam kết phục hồi không mất thông tin không?
5. Khi đọc hồ sơ migration dữ liệu Django, vì sao phải kiểm tra việc dùng model lịch sử thay vì model hiện tại?
6. Ma trận tương thích logic đã đạt thì có thể suy ra thao tác schema không gây khóa hay gián đoạn không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. `P` cho biết tác nhân nào còn đọc/ghi và duy trì bất biến nào. Một worker hoặc tác vụ lâu sống dùng logic cũ vẫn có thể làm sai điều kiện chuyển nguồn dù web đã ở revision mới.
2. Không. Cùng artifact `R1` nhưng `K0` đọc nguồn cũ và `K1` ưu tiên nguồn chuẩn, nên hồ sơ phải gắn hành vi với cấu hình có hiệu lực tại từng tác nhân.
3. Ràng buộc schema chỉ là mức cho phép của lưu trữ. Hợp đồng của giai đoạn còn `R0` mạnh hơn: mã cũ chỉ đọc trường cũ nên thiếu giá trị sẽ làm mất thông tin đối với nó.
4. Không. Phép đảo có thể không tái tạo được thông tin đã gộp hoặc mất; bản sao lưu có thể bỏ sót các ghi hợp lệ sau mốc sao lưu. Cần chứng minh trạng thái phục hồi và cách xử lý các ghi đó.
5. Model lịch sử phản ánh trạng thái mà migration cần tại vị trí của nó trong chuỗi phụ thuộc. Model hiện tại có thể đã đổi, khiến việc đánh giá hoặc tái hiện lịch sử không còn đúng hợp đồng ban đầu.
6. Không. Ma trận chứng minh hợp đồng đọc/ghi, còn tác động khóa, thời gian và giao dịch phụ thuộc backend, phiên bản và dữ liệu. Hồ sơ phải có đánh giá vận hành riêng trước khi xem xét một thay đổi thật.

</details>

## Checklist nghiệm thu

Dùng checklist để nghiệm thu **hồ sơ đề xuất**, không thay cho phê duyệt thực hiện:

- [ ] Ghi đủ định danh artifact bất biến, schema, cấu hình và trạng thái dữ liệu cho cả điểm đầu lẫn đích dự kiến.
- [ ] Liệt kê web, worker, CLI, lịch tác vụ và báo cáo; mọi tác nhân đều có revision và quy tắc đọc/ghi xác định.
- [ ] Đối chiếu riêng ma trận mã–schema và mã–cấu hình; không cho qua tổ hợp có ô “Không” hoặc “chưa xác nhận”.
- [ ] Tại cổng `D1`, có đúng `B001, B002, B003`, không trùng mã, không thiếu tiêu đề chuẩn và cả ba cặp tiêu đề bằng nhau nguyên văn.
- [ ] Ghi bằng chứng không còn nguồn ghi `R0` trước khi công nhận `D1` và xét `K1`; không chỉ kiểm kê tiến trình web.
- [ ] Mô tả tính nhất quán ghi kép, xung đột cập nhật đồng thời, nhận diện phần hoàn tất và điều kiện tiếp tục khi bị gián đoạn.
- [ ] Xác nhận không còn đường đọc `legacy` trước `R2`; từ lúc cho phép ghi kiểu `R2`, loại `R0/K0` khỏi đích quay lui.
- [ ] Trước `S2`, xác nhận hết phụ thuộc trường cũ, đủ dữ liệu chuẩn, giải quyết yêu cầu lưu giữ và kết thúc cửa sổ quay lui về `R1`.
- [ ] Tách cổng `K2` khỏi cổng `S2`; chỉ xét bỏ khóa khi mọi tác nhân đều không cần khóa chọn nguồn.
- [ ] Gắn mỗi cổng với người quyết định, bằng chứng, tiêu chí dừng; ghi giới hạn phục hồi và đánh giá backend riêng, không coi phiếu tĩnh là quyền triển khai.

## Kết luận

Trình tự phát hành đúng xuất phát từ quan hệ phụ thuộc và các bất biến dữ liệu, không từ một quy tắc cố định “mã trước” hay “migration trước”. Hãy giữ schema cầu nối trong khi còn nhiều revision, chuyển nguồn đọc sau khi chứng minh dữ liệu đúng, ghi rõ thời điểm trường cũ hết được đồng bộ và chỉ xét thu gọn sau khi mọi phụ thuộc đã kết thúc. Một trạng thái tạm thời tương thích, có thể giải thích và bảo toàn dữ liệu tốt hơn một kế hoạch ngắn nhưng không có điểm dừng an toàn.

## Tài liệu tham khảo

1. [Django 5.2 — Migrations](https://docs.djangoproject.com/en/5.2/topics/migrations/): Tra quan hệ phụ thuộc, model lịch sử và khác biệt hỗ trợ backend để đánh giá hồ sơ migration đúng phiên bản.
2. [Django 5.2 — Migration Operations: RunPython](https://docs.djangoproject.com/en/5.2/ref/migration-operations/#runpython): Tra hợp đồng thao tác dữ liệu, `reverse_code` và giới hạn giao dịch khi phân biệt đảo thao tác với phục hồi thông tin.
3. [The Twelve-Factor App — Config](https://12factor.net/config): Tra nguyên tắc tách cấu hình có thể thay đổi giữa các lần triển khai khỏi mã; dùng để rà soát revision cấu hình công khai trong kế hoạch.

