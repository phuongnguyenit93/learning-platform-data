# Quản lý đơn vị đóng gói, đơn vị cấp phát và hệ số quy đổi

> **Trọng tâm bài học:** Đặc tả quan hệ đơn vị có phiên bản để mọi dòng chứng từ quy về cùng một cơ sở sổ sách mà vẫn giải thích được lượng gốc. **Nguyên tắc cốt lõi:** Đóng băng quy tắc đã áp dụng khi ghi sổ; đổi danh mục, gửi lặp hoặc đổi cách hiển thị không được tự làm thay đổi số dư và trách nhiệm tài chính.

## Mục tiêu học tập

1. Phân biệt đơn vị trên chứng từ, đơn vị cơ sở và đơn vị tính tiền của cùng một dòng dữ liệu.
2. Biểu diễn rõ chiều quy đổi, kiểm tra quan hệ nhiều cấp và phát hiện cấu hình mâu thuẫn.
3. Xác định dữ liệu cần đóng băng khi ghi sổ, kể cả trường hợp phiên bản danh mục thay đổi.
4. Mô tả nhánh từ chối, chống ghi trùng và đảo bút toán mà không xóa dấu vết.
5. Kiểm chứng rằng đổi cách biểu diễn đơn vị không tự tạo thêm tồn, thêm khoản thu hoặc quyền hưởng bảo hiểm.

**Phạm vi bài học:** Phân tích danh mục đơn vị, quan hệ quy đổi và chứng từ kế toán kho trong vận hành cơ sở y tế. Mọi mã `ITEM-X`, `U-A`, `U-B`, `U-C` và số lượng dưới đây đều là dữ liệu sổ sách giả lập, không đại diện cho thuốc hay cách sử dụng thuốc. “Đóng gói” và “cấp phát” trong bài chỉ là vai trò của đơn vị trên dữ liệu nghiệp vụ. Bài không mô tả thao tác với hàng thực tế, không xác định liều, không hướng dẫn chẩn đoán hoặc điều trị.

## 1. Bài toán nghiệp vụ cần giải quyết

Trong phân hệ kho thuốc, cùng một mã danh mục có thể xuất hiện trên các chứng từ với những mã đơn vị khác nhau. Nếu một hệ thống ghi nhận `U-A`, hệ thống khác hạch toán bằng `U-B`, chỉ truyền con số mà bỏ đơn vị sẽ tạo ra sai lệch. Báo cáo có thể cộng nhầm những đại lượng không cùng cơ sở; giao dịch gửi lại có thể bị hạch toán hai lần; sửa hệ số hiện tại có thể làm màn hình hiển thị sai lịch sử.

Trọng tâm của BA là xác định **con số đang nói về mã gì, theo đơn vị nào, dùng phiên bản quy đổi nào và có tác động sổ sách nào**. Bài không nhắc lại cách viết yêu cầu BA tổng quát đã có ở BUSINESS_ANALYSIS.

## 2. Phân biệt các loại đơn vị và đối tượng liên quan

### 2.1. Vai trò của đơn vị trong dữ liệu

| Khái niệm | Ý nghĩa trong mô hình nghiệp vụ | Cần làm rõ với đơn vị vận hành |
|---|---|---|
| Đơn vị đóng gói trên danh mục | Vai trò phân loại một cấp biểu diễn của mã hàng, ví dụ `U-A` | Mã đơn vị thuộc danh mục nào, quan hệ nào đã được phê duyệt? |
| Đơn vị cấp phát trên chứng từ | Mã đơn vị mà dòng nghiệp vụ được phép ghi nhận, ví dụ `U-B` | Loại chứng từ nào chấp nhận mã này? Có bắt buộc xác nhận trước ghi sổ không? |
| Đơn vị cơ sở | Cơ sở thống nhất để tổng hợp số lượng sổ sách cho một mã hàng | Mã cơ sở có ổn định không? Các tài khoản tồn nào dùng chung cơ sở? |
| Đơn vị giao dịch | Đơn vị người dùng hoặc hệ thống nguồn gửi ở một dòng cụ thể | Có lưu nguyên giá trị và mã nguồn cùng với kết quả quy đổi không? |
| Đơn vị tính tiền | Cơ sở áp dụng đơn giá trong bảng giá hoặc hợp đồng giả lập | Có cùng cơ sở với số lượng ghi sổ không? Dòng tiền tham chiếu phiên bản nào? |
| Đơn vị hiển thị | Cách biểu diễn phục vụ xem báo cáo | Có chỉ để đọc hay được phép dùng làm đầu vào giao dịch? |

Một mã đơn vị có thể đảm nhận nhiều vai trò nếu được cấu hình cho phép. Tuy nhiên, hai nhãn giống nhau không chứng minh rằng hai mã có cùng nghĩa. Không dùng chuỗi hiển thị như “đơn vị mặc định” làm khóa liên kết.

**Nguyên tắc khóa:** quan hệ quy đổi gắn với `item_id`, phiên bản định nghĩa đơn vị, cặp mã đơn vị, phạm vi tổ chức và thời gian hiệu lực. Không suy ra một hệ số dùng chung cho mọi mã chỉ vì chúng cùng có nhãn `U-A` và `U-B`.

### 2.2. Không trộn danh mục kho với hồ sơ người bệnh

- **Hồ sơ người bệnh** xác định chủ thể; không chứa quy tắc quy đổi của danh mục kho.
- **Lịch hẹn** phản ánh thời gian dự kiến; không phải bằng chứng đã có giao dịch kho.
- **Lượt khám** là ngữ cảnh vận hành của một lần tiếp nhận; không quyết định hệ số đơn vị.
- **Chỉ định** là đối tượng nghiệp vụ riêng; không tự biến thành chứng từ ghi giảm sổ kho chỉ vì đã được tạo.
- **Kết quả** có vòng đời, phiên bản và quyền truy cập riêng; điều chỉnh kết quả không tự sửa chứng từ kho hay khoản thu.
- **Dòng giao dịch kho** tham chiếu mã hàng, số lượng, đơn vị và trạng thái ghi sổ. Nếu cần liên hệ lượt khám, dùng khóa tham chiếu được cấp quyền, không sao chép toàn bộ nội dung hồ sơ.

Ví dụ, lịch hẹn bị tạo trùng không được làm phát sinh hai bút toán kho. Hồ sơ trùng được gộp sau phê duyệt cũng không được làm nhân đôi giao dịch đã tồn tại. Việc hợp nhất định danh phải giữ khóa giao dịch gốc và dấu vết chuyển liên kết.

## 3. Biểu diễn hệ số quy đổi không nhập nhằng

### 3.1. Hợp đồng dữ liệu của một quan hệ

Trong bộ dữ liệu giả lập, quan hệ `CV-01` áp dụng cho `ITEM-X`, phiên bản `V1`:

```text
source_unit = U-A
source_quantity = 1
target_unit = U-B
target_quantity = 8
meaning = 1 U-A tương đương 8 U-B trên sổ sách
```

Với quy ước này:

```text
factor(U-A → U-B) = target_quantity / source_quantity = 8 / 1
quantity_base = quantity_original × factor(original_unit → base_unit)
```

Chiều ngược có hệ số `1/8`. Không lưu một trường đơn độc `factor = 8` rồi để từng hệ thống tự đoán chiều nhân hoặc chia.

**Điều kiện cấu hình trong bài:** hai lượng của quan hệ phải lớn hơn 0; hai mã đơn vị tồn tại và hoạt động; các đơn vị thuộc cùng ngữ nghĩa số lượng sổ sách của cùng mã hàng. Quan hệ giữa hai mã hàng khác nhau không được giả làm phép đổi đơn vị.

### 3.2. Quan hệ nhiều cấp

Giả lập thêm `1 U-C = 3 U-A`. Khi đó:

```text
1 U-C = 3 U-A = 24 U-B
factor(U-C → U-B) = 3 × 8 = 24
factor(U-B → U-C) = 1/24
```

Các con số trên chỉ là quy đổi giữa mã kế toán trừu tượng. Không ánh xạ chúng sang bất kỳ quy cách hàng thực hay đơn vị sử dụng nào.

```mermaid
flowchart LR
    C["U-C"] --> CA["Quan hệ V1: nhân 3"]
    CA --> A["U-A"]
    A --> AB["Quan hệ V1: nhân 8"]
    AB --> B["U-B: đơn vị cơ sở"]
    C -.->|"Nhân 24: đường suy ra"| B
```

Nếu người quản trị nhập thêm quan hệ trực tiếp `1 U-C = 25 U-B` trong cùng phạm vi và cùng kỳ hiệu lực, cấu hình bị mâu thuẫn. Hệ thống phải chặn phê duyệt, không âm thầm ưu tiên đường ngắn nhất. Có thể chọn thiết kế một cây quy đổi về đơn vị cơ sở để giảm số quan hệ cần quản trị; các quan hệ dẫn xuất khi ấy chỉ để tính, không phải bản ghi độc lập cho phép sửa.

Các bất biến cần kiểm tra:

- Quy đổi từ một đơn vị về chính nó có hệ số bằng 1.
- Quan hệ thuận nhân quan hệ nghịch bằng 1 trong biểu diễn chính xác.
- Mọi đường hợp lệ từ một mã đơn vị về cơ sở cho cùng kết quả.
- Không có hai cấu hình cùng hiệu lực nhưng cho kết quả khác nhau trên cùng khóa nghiệp vụ.
- Không tự tìm quan hệ xuyên mã hàng, xuyên tổ chức hoặc xuyên phiên bản chỉ để tính ra một kết quả.

### 3.3. Số lẻ và làm tròn

Số lượng sổ sách nên được biểu diễn bằng kiểu thập phân chính xác hoặc cặp số nguyên tử số/mẫu số phù hợp. Không dùng sai số của số thực nhị phân để quyết định giao dịch có hợp lệ hay không.

Trong ca giả lập, `U-B` chỉ chấp nhận số nguyên khi ghi sổ. Đổi `1 U-B` sang `U-A` cho mục đích hiển thị có thể biểu diễn chính xác là `1/8 U-A`; đây không phải quyền ghi nhận mọi số lẻ trên chứng từ `U-A`.

BA cần tách ba chính sách:

1. **Độ chính xác lưu trữ:** giữ được giá trị quy đổi chính xác và đủ dấu vết để tái tính.
2. **Bước số lượng hợp lệ:** cấu hình theo mã hàng, đơn vị và loại giao dịch; một kết quả không đúng bước phải bị từ chối hoặc đưa vào hàng chờ kiểm tra được phê duyệt trước.
3. **Làm tròn hiển thị và tiền:** quy tắc độc lập. Số rút gọn trên màn hình không được trở thành số ghi sổ khi người dùng mở rồi lưu lại.

Không tự làm tròn tăng hoặc giảm số lượng để “cho khớp”. Nếu có sai lệch dữ liệu cũ, xử lý bằng quy trình điều chỉnh có phê duyệt và chứng từ riêng, không giấu phần chênh trong hệ số.

## 4. Dữ liệu cần quản trị

### 4.1. Danh mục và phiên bản quy đổi

| Nhóm | Trường tối thiểu | Mục đích kiểm soát |
|---|---|---|
| Định danh | `item_id`, `organization_scope`, `unit_code`, `unit_system`, `unit_revision` | Không ghép nhầm đơn vị khác nghĩa hoặc khác tổ chức |
| Vai trò | `allowed_document_types`, `base_unit`, `quantity_step` | Giới hạn cách đơn vị được dùng trên chứng từ |
| Quan hệ | `conversion_id`, `from_unit`, `to_unit`, `numerator`, `denominator` | Nêu rõ cặp nguồn/đích và chiều hệ số |
| Phiên bản | `version`, `effective_from`, `effective_to`, `status` | Chọn đúng quy tắc tại thời điểm nghiệp vụ |
| Phê duyệt | người đề nghị, người duyệt, lý do, thời điểm, tài liệu xác nhận | Truy vết thay đổi và phân tách trách nhiệm |

Trong bài, `numerator/denominator` nghĩa là **số lượng đích trên một lượng nguồn**, theo hợp đồng đã nêu. Nếu tích hợp hệ thống có quy ước khác, phải lập bảng ánh xạ hai chiều và kiểm thử, không ghép các trường chỉ vì chúng trùng tên.

Khoảng hiệu lực dùng dạng `[effective_from, effective_to)`: có hiệu lực từ mốc đầu và hết hiệu lực ngay tại mốc cuối. Phải thống nhất múi giờ. Không cho hai phiên bản chồng lấn với cùng khóa nghiệp vụ.

`unit_system` của `U-A`, `U-B`, `U-C` là một hệ mã nội bộ giả lập. Không gắn những mã tự tạo này vào hệ mã tiêu chuẩn khi chúng không được hệ đó định nghĩa.

### 4.2. Dòng chứng từ sau khi ghi sổ

Một dòng đã ghi sổ cần giữ đủ thông tin để giải thích độc lập với danh mục hiện tại:

```text
transaction_id, source_event_id, idempotency_key
item_id, organization_scope, ledger_account
original_quantity, original_unit_code, original_unit_revision
base_quantity, base_unit_code
conversion_id, conversion_version, conversion_path
applied_numerator, applied_denominator
business_effective_at, received_at, posted_at
posting_status, actor_id, approval_reference
original_transaction_id (nếu là chứng từ đảo/điều chỉnh)
financial_line_id (nếu có liên kết tài chính được phép)
```

`base_quantity` giữ lượng đã chuẩn hóa; chiều tăng/giảm do loại bút toán và quy ước dấu xác định thống nhất. Không vừa dùng số âm vừa dùng loại “giảm” rồi vô tình đảo dấu hai lần.

Đối với đường quy đổi nhiều cấp, lưu các quan hệ và phiên bản cấu thành hoặc lưu tham chiếu bất biến tới một ảnh chụp đường quy đổi. Chỉ lưu tên “V1” mà không có phạm vi và định danh là chưa đủ.

Đây là mô hình nghiệp vụ minh họa, không phải bộ trường bắt buộc của một chuẩn trao đổi cụ thể.

## 5. Vòng đời cấu hình và giao dịch

### 5.1. Cấu hình quy đổi

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> PendingApproval: Gửi kèm lý do và phạm vi tác động
    PendingApproval --> Draft: Yêu cầu bổ sung
    PendingApproval --> Approved: Người có quyền phê duyệt
    Approved --> Active: Đến mốc hiệu lực
    Active --> Retired: Đến mốc kết thúc
```

Trong thiết kế này, bản đã phê duyệt không bị sửa trực tiếp. Muốn thay đổi phải tạo phiên bản mới, kiểm tra các chứng từ đang chờ và các hệ thống liên quan. Bản hết hiệu lực vẫn phải truy vấn được để đọc lịch sử.

Nếu mã đơn vị thay đổi ý nghĩa, tạo phiên bản định nghĩa đơn vị hoặc mã mới phù hợp; không chỉ đổi một số trong danh mục rồi coi dữ liệu cũ có cùng nghĩa. Nếu hệ số cũ là lỗi, cần đánh giá và điều chỉnh các bút toán chịu ảnh hưởng theo thẩm quyền. Việc kích hoạt hệ số mới không tự sửa được sai lệch cũ.

### 5.2. Trình tự xử lý một chứng từ

1. **Nhận:** xác định hệ thống gửi, mã sự kiện, khóa chống lặp và quyền thao tác.
2. **Kiểm tra ngữ cảnh:** mã hàng, tài khoản sổ, tổ chức, đơn vị và loại chứng từ có tương thích không.
3. **Chọn quy tắc:** tìm đúng một đường quy đổi đã duyệt tại `business_effective_at` và đúng phiên bản định nghĩa đơn vị.
4. **Chuẩn hóa:** tính lượng cơ sở, kiểm tra bước số lượng và các giới hạn nghiệp vụ của giao dịch.
5. **Xác nhận:** lưu lượng gốc, lượng cơ sở và ảnh chụp quy tắc trong cùng lần ghi sổ; kiểm tra lại phiên bản/số dư cần khóa trước khi cam kết.
6. **Trả kết quả:** báo mã giao dịch, trạng thái và dữ liệu đã ghi nhận; các bên đối chiếu cùng định danh.

Trong ca học này, đối với sự kiện nguồn đã xác thực, thời điểm hiệu lực nghiệp vụ quyết định phiên bản; thời điểm máy chủ nhận chỉ phục vụ theo dõi độ trễ. Sự kiện đến muộn bị đưa vào chờ nếu kỳ đã khóa, thời điểm không đáng tin hoặc thiếu phiên bản cũ. Không cho người nhập tùy ý lùi ngày để vượt quy tắc hiện hành.

Nếu bản nháp được tính bằng một phiên bản nhưng khi ghi sổ phiên bản không còn phù hợp với ngữ cảnh đã xác nhận, trả về yêu cầu rà soát. Không tính lại ngầm rồi chấp nhận dưới số lượng người dùng chưa thấy.

**Tính toàn vẹn:** khi hai giao dịch đồng thời dùng cùng số dư, kiểm tra tính đủ điều kiện và cập nhật số dư phải nằm trong cơ chế cam kết nhất quán. Không dùng kết quả kiểm tra cũ để ghi giảm tiếp nếu trạng thái đã thay đổi. Đây là yêu cầu sổ sách, không phải hướng dẫn thao tác cấp phát thực tế.

### 5.3. Các trường hợp phải chặn hoặc đưa vào chờ

| Tình huống | Cách xử lý nghiệp vụ | Tác động sổ sách trước khi giải quyết |
|---|---|---|
| Thiếu mã đơn vị hoặc không rõ hệ mã | Yêu cầu bổ sung đúng mã; không mặc định là đơn vị cơ sở | Không ghi sổ |
| Hệ số bằng 0, âm hoặc mẫu số bằng 0 | Từ chối cấu hình | Không kích hoạt |
| Hai đường quy đổi khác kết quả | Chặn phê duyệt và giao dịch phụ thuộc | Không chọn đường tùy ý |
| Không có quy tắc đúng thời điểm | Chuyển chờ rà soát danh mục | Không dùng bản mới nhất thay thế |
| Kết quả không đúng bước số lượng | Từ chối dòng và nêu rõ quy tắc vi phạm | Không tự làm tròn |
| Cùng khóa chống lặp, cùng nội dung | Trả lại kết quả giao dịch đã nhận | Không tạo bút toán mới |
| Cùng khóa chống lặp, khác nội dung | Báo xung đột, yêu cầu xử lý nguồn | Không ghi đè bản cũ |
| Giao dịch cần số dư nhưng số dư không còn đáp ứng | Từ chối hoặc chờ theo chính sách đã duyệt | Không vượt kiểm soát do xử lý đồng thời |
| Kỳ kế toán đã khóa | Chuyển quy trình điều chỉnh được phép | Không ghi lùi âm thầm |

## 6. Sản phẩm mẫu: quy đổi, gửi lặp và đảo một phần

### 6.1. Dữ kiện tự chứa

Tất cả dữ liệu trong ca là giả lập và chỉ diễn tả sổ sách:

- Tổ chức: `ORG-01`; mã danh mục: `ITEM-X`.
- `U-B` là cơ sở; mọi dòng ghi sổ trong ca phải có lượng cơ sở nguyên.
- `V1` của quan hệ `CV-01`: `1 U-A@R1 = 8 U-B`; các giá trị `U-A` của ca trước `T2` đều thuộc định nghĩa `R1`.
- `V1` có hiệu lực từ mốc `T0` tới trước `T2`.
- Tại `T1`, với `T0 < T1 < T2`, số dư đầu tài khoản `LEDGER-01` là `40 U-B`.
- `TX-01` là bút toán giảm giả lập, lượng gốc `2 U-A`, hiệu lực tại `T1`; đã đủ xác nhận nghiệp vụ theo quy trình riêng.
- Tại `T2`, một phiên bản định nghĩa nguồn mới được phê duyệt cho dữ liệu mới: `U-A@R2`, quan hệ `V2` là `1 U-A@R2 = 10 U-B`. Đơn vị cơ sở không đổi. Không được tự thay `U-A@R1` trên chứng từ cũ bằng `U-A@R2`.
- Sau `T2`, có yêu cầu đảo một phần `TX-01` với lượng tham chiếu gốc là `1 U-A@R1`. Ca giả định bộ phận có thẩm quyền đã xác nhận đủ điều kiện đảo sổ; bài không hướng dẫn xử lý hàng thực tế.
- Khóa chống lặp là `K-TX-01` cho `TX-01` và `K-RV-01` cho `RV-01`, trong phạm vi tổ chức và hệ thống nguồn đã xác thực. Các kỳ liên quan còn mở; mọi phê duyệt bắt buộc đã có trước khi cam kết bút toán.

### 6.2. Kết quả kỳ vọng và điểm kiểm soát

| Sự kiện | Xử lý | Biến động `U-B` | Số dư `U-B` |
|---|---|---:|---:|
| Đầu kỳ | Không có biến động | 0 | 40 |
| Ghi `TX-01` | `2 × 8 = 16`; đóng băng `V1`, `U-A@R1` | -16 | 24 |
| Nguồn gửi lại `TX-01` với cùng khóa và nội dung | Trả lại kết quả cũ | 0 | 24 |
| Kích hoạt `V2` cho ngữ cảnh mới | Chỉ cập nhật hiệu lực danh mục | 0 | 24 |
| Ghi `RV-01` đảo một phần, tham chiếu `TX-01` | Dùng ảnh chụp gốc: `1 × 8 = 8` | +8 | 32 |

Đối chiếu: `40 - 16 + 8 = 32 U-B`. Nếu dùng `V2` để đảo sẽ ghi `+10 U-B` và làm sai sổ `2 U-B`. Nếu tính lại `TX-01` theo `V2`, cả lịch sử lẫn số dư đều mất cơ sở giải thích.

Lượng được phép đảo còn lại của `TX-01` sau `RV-01` là `8 U-B`. Phải kiểm soát tổng lượng đã đảo theo giao dịch gốc, kể cả khi có nhiều yêu cầu song song. Một yêu cầu đảo vượt lượng còn lại bị từ chối. Nếu `RV-01` gửi lại với cùng khóa và nội dung, kết quả trả về vẫn là chứng từ đã ghi, không tăng số dư lần nữa.

**Ba điểm phân tích thiết kế:**

1. **Giữ cơ sở sổ ổn định:** `U-B` là cơ sở của cả chuỗi, nên số dư trước và sau điều chỉnh so sánh được. Nếu chính đơn vị cơ sở đổi nghĩa, phải có kế hoạch chuyển đổi sổ riêng được phê duyệt; không cộng trực tiếp số dư thuộc hai cơ sở khác nghĩa.
2. **Chọn bản theo cả định nghĩa và hiệu lực:** `U-A@R2/V2` không thay thế `U-A@R1/V1` trong chứng từ cũ. Khóa đủ ngữ cảnh ngăn việc áp dụng hệ số mới cho dữ liệu mang nghĩa cũ, kể cả khi sự kiện đến muộn.
3. **Đảo theo ảnh chụp gốc và kiểm tra lượng còn lại:** `RV-01` tham chiếu `TX-01` thay vì đọc hệ số hiện hành. Như vậy lượng đảo không phụ thuộc màn hình đang dùng bản danh mục nào, đồng thời tổng các lần đảo không vượt lượng đã ghi giảm.

### 6.3. Liên kết tiền và trách nhiệm từng bên

Để tách rõ quy đổi kho với viện phí, ca có thêm dòng `FIN-01` đã được hệ thống tài chính xác nhận độc lập:

| Chỉ tiêu tiền giả lập | Trước điều chỉnh | Điều chỉnh được duyệt | Sau điều chỉnh |
|---|---:|---:|---:|
| Tổng phải thu | 120.000 đồng | -30.000 đồng | 90.000 đồng |
| Phần người bệnh chịu | 40.000 đồng | -10.000 đồng | 30.000 đồng |
| Phần bên bảo hiểm chịu | 80.000 đồng | -20.000 đồng | 60.000 đồng |

Các khoản tiền này là dữ kiện riêng của ca, không được suy ra từ số lượng `U-A`, `U-B` hay tỷ lệ đảo sổ. Chúng không phải giá thuốc hoặc quy tắc hưởng bảo hiểm thực tế.

Giả định người bệnh đã trả `40.000 đồng`, bên bảo hiểm chưa trả khoản nào. Khi chứng từ điều chỉnh và hoàn tiền được phê duyệt, phải hoàn người bệnh `10.000 đồng`; khoản phải thu bảo hiểm giảm còn `60.000 đồng`. Không báo đã hoàn `20.000 đồng` cho bảo hiểm vì số đó chưa từng được thu. Sau khi hoàn tiền thành công, tiền thu ròng từ người bệnh là `30.000 đồng`; cộng phải thu bảo hiểm `60.000 đồng` khớp tổng sau điều chỉnh `90.000 đồng`.

Trong trường hợp hủy dịch vụ đã thu tiền, luồng hủy dịch vụ, xác nhận điều kiện đảo kho và phê duyệt hoàn tiền là các luồng liên quan nhưng có trạng thái riêng. Không để một lần cập nhật đơn vị tự đánh dấu cả ba là hoàn tất. Nếu hoàn tiền đang chờ, giao diện phải hiển thị “đã duyệt điều chỉnh, hoàn tiền chờ xử lý”, không hiển thị “đã hoàn”.

### 6.4. Bộ đầu ra để bàn giao và nghiệm thu

Bản đặc tả bàn giao gồm bảng kết quả tại 6.2, dòng tài chính tại 6.3 và ảnh chụp hai bút toán dưới đây. Đây là dữ liệu nghiệp vụ nội bộ minh họa, không phải thông điệp FHIR hay chứng từ thực tế.

| Trường | `TX-01` | `RV-01` |
|---|---|---|
| Phạm vi và mã danh mục | `ORG-01 / LEDGER-01 / ITEM-X` | Cùng phạm vi với giao dịch gốc |
| Loại bút toán; trạng thái | Giảm; `POSTED` | Đảo một phần; `POSTED` |
| Lượng gốc; định nghĩa đơn vị | `2 U-A@R1` | `1 U-A@R1` theo tham chiếu gốc |
| Ảnh chụp áp dụng | `CV-01 / V1`; đích/nguồn `8/1` | Ảnh chụp `CV-01 / V1` của `TX-01` |
| Lượng cơ sở; biến động | `16 U-B`; `-16 U-B` | `8 U-B`; `+8 U-B` |
| Tham chiếu gốc; khóa chống lặp | Không có; `K-TX-01` | `TX-01`; `K-RV-01` |
| Mốc chọn quy tắc | Hiệu lực tại `T1` | Ghi sau `T2`, dùng ảnh chụp gốc cho lượng đảo |
| Xác nhận và truy vết | Người lập, người duyệt, thời điểm và tham chiếu phê duyệt | Cùng nhóm dữ liệu truy vết và lý do đảo |

Những trường nhận diện người thực hiện và thời điểm ghi nhận phải được lưu giá trị thật từ phiên làm việc đã xác thực khi triển khai; không dùng tên vai trò thay cho định danh người duyệt. Bảng này chỉ nêu yêu cầu dữ liệu, không cấp quyền ghi sổ.

| Mã | Given: điều kiện trước | When: sự kiện | Then: đầu ra phải kiểm chứng |
|---|---|---|---|
| AC-01 | Số dư `40 U-B`, đúng quyền, `V1` hợp lệ tại `T1` | Nhận `TX-01`, `2 U-A@R1` | Chỉ một bút toán giảm `16 U-B`; số dư `24 U-B`, lưu ảnh chụp `V1` |
| AC-02 | `TX-01` đã ghi | Nhận lại `K-TX-01` với cùng nội dung | Trả định danh và kết quả đã ghi; không tạo biến động mới |
| AC-03 | `K-TX-01` đã gắn với lượng `2 U-A@R1` | Nhận cùng khóa nhưng lượng khác | Báo xung đột; giữ nguyên bút toán, số dư và ảnh chụp cũ |
| AC-04 | `V2` được duyệt cho `U-A@R2` từ `T2` | Kích hoạt `V2` và mở lại `TX-01` | Số dư vẫn `24 U-B`; `TX-01` vẫn mang `U-A@R1/V1` |
| AC-05 | `TX-01` còn được đảo `16 U-B`, đã duyệt yêu cầu đảo `1 U-A@R1` | Ghi `RV-01` sau `T2` | Ghi tăng `8 U-B`; số dư `32 U-B`; lượng còn được đảo `8 U-B` |
| AC-06 | `RV-01` đã ghi | Gửi lại cùng khóa/nội dung hoặc gửi yêu cầu mới đảo vượt `8 U-B` | Lần gửi lại trả kết quả cũ; yêu cầu vượt bị từ chối; cả hai không tăng số dư |
| AC-07 | `FIN-01` đã duyệt điều chỉnh, chưa có xác nhận hoàn tiền | Đọc màn hình đối chiếu | Hiển thị phần người bệnh `30.000`, bảo hiểm `60.000` và hoàn `10.000 đồng` đang chờ; không báo đã hoàn |
| AC-08 | Đã xác nhận hoàn `10.000 đồng` cho người bệnh | Chốt đối chiếu ca | Thu ròng `30.000` cộng công nợ bảo hiểm `60.000` bằng `90.000 đồng`; không phát sinh bút toán lượng từ xác nhận hoàn tiền |

Nhánh AC-06 phải kiểm tra lượng còn được đảo trong cùng cơ chế cam kết nhất quán với ghi bút toán, không chỉ kiểm tra trên giao diện. Nếu phát hiện thiếu phiên bản lịch sử, thiếu quyền hoặc thiếu phê duyệt thì dừng trước ghi sổ, ghi nhận lý do để người có thẩm quyền rà soát; không tự lấy `V2` để hoàn tất ca.

## 7. Quyền truy cập và nhật ký thay đổi

| Vai trò trong mô hình | Được phép | Giới hạn cần kiểm soát |
|---|---|---|
| Quản trị danh mục | Tạo bản nháp đơn vị, đề nghị phiên bản quy đổi | Không tự duyệt thay đổi do mình đề nghị |
| Người phê duyệt danh mục | Xem đánh giá tác động, duyệt hoặc trả lại | Không sửa ngầm chứng từ đã ghi sổ |
| Người lập chứng từ | Chọn mã đã được phép, xem lượng gốc và cơ sở | Không nhập hệ số tùy ý để vượt danh mục |
| Người duyệt điều chỉnh | Kiểm tra tham chiếu gốc, lượng còn được đảo và lý do | Không xóa dấu vết giao dịch gốc |
| Kế toán | Xem và xử lý dòng tiền theo quyền | Không suy ra quyền hưởng từ phép đổi đơn vị |
| Kiểm toán | Đọc phiên bản và chuỗi chứng từ theo phạm vi được cấp | Không có quyền chỉnh sửa dữ liệu gốc |
| Tài khoản tích hợp | Gửi/đọc các giao dịch trong tổ chức được phép | Không tự cấp quyền hoặc dùng chung tài khoản cá nhân |

Nhật ký cần trả lời: ai thay đổi, thay đổi gì, trước/sau ra sao, lý do nào, người nào phê duyệt và bản nào có hiệu lực. Sửa lỗi phải tạo phiên bản hoặc chứng từ điều chỉnh theo vòng đời, không xóa sự kiện đã được dùng để đối chiếu.

Danh mục quy đổi thường không cần thông tin nhận dạng người bệnh. Báo cáo kho dùng khóa tham chiếu tối thiểu; muốn mở dữ liệu cá nhân phải kiểm tra quyền và mục đích truy cập riêng. Thay đổi liên kết sau gộp hồ sơ phải có phê duyệt, lịch sử định danh và cơ chế tránh ghi trùng. Thu hồi quyền người dùng không được làm mất nhật ký của các giao dịch họ từng thực hiện.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách sửa yêu cầu |
|---|---|---|
| Chỉ truyền `quantity = 2` | Bên nhận không biết đơn vị và cơ sở | Truyền mã đơn vị, hệ mã và phiên bản liên quan |
| Áp dụng một hệ số cho mọi mã hàng | Quy đổi sai nhưng vẫn vượt kiểm tra kiểu dữ liệu | Khóa quan hệ theo mã hàng và phạm vi |
| Đổi đơn vị hiển thị bằng cách cập nhật số ghi sổ | Tồn thay đổi dù không có sự kiện nghiệp vụ | Tách giá trị chuẩn hóa bất biến và cách trình bày |
| Đọc bản mới nhất khi xem giao dịch cũ | Lịch sử thay đổi theo danh mục hiện hành | Dùng ảnh chụp hoặc tham chiếu bất biến |
| Cho sửa hệ số ngay trên dòng đã ghi sổ | Không thể đối chiếu với chứng từ nguồn | Điều chỉnh có tham chiếu và phê duyệt |
| Xem mã đơn vị đổi nghĩa là cùng mã cũ | Trộn các thế hệ dữ liệu không tương thích | Quản trị phiên bản định nghĩa hoặc mã mới |
| Bỏ kiểm tra đường quy đổi | Hai màn hình đưa ra số dư khác nhau | Kiểm tra nhất quán trước kích hoạt |
| Coi ghi giảm kho là bằng chứng đã thu tiền | Báo cáo công nợ và hoàn tiền sai | Quản lý trạng thái kho và tài chính độc lập |
| Dùng thao tác gộp hồ sơ để tái tạo chứng từ | Nhân đôi số lượng và khoản thu | Giữ định danh giao dịch, chỉ đổi liên kết có lưu vết |

## Bài thực hành

Mỗi bài là một tập dữ liệu độc lập, không cộng số dư, khoản tiền hoặc sự kiện giữa các bài. Tất cả `ITEM` và `U` tiếp tục là mã sổ trừu tượng; không ánh xạ sang đơn vị hay hàng thực tế.

### Bài 1. Chuẩn hóa một dòng sổ

`ITEM-BASIC` thuộc `ORG-B`, dùng `U-B` làm cơ sở và có `CV-B/V1`: `1 U-A@R1 = 5 U-B`, đã duyệt và còn hiệu lực. Số dư đầu `50 U-B`; bút toán giảm `TX-B` hợp lệ có lượng `3 U-A@R1`, khóa `K-B`. Không có giao dịch khác; lượng cơ sở phải nguyên.

**Đầu ra:** tính lượng cơ sở và số dư sau ghi; lập dòng tóm tắt gồm mã danh mục, lượng gốc/định nghĩa đơn vị, lượng cơ sở, quan hệ/phiên bản, chiều biến động và khóa chống lặp. Nêu kết quả khi người dùng chỉ đổi nhãn hiển thị sau đó.

### Bài 2. Quy đổi nhiều cấp và xung đột

Dùng một ca riêng, không cộng với ca `TX-01` hoặc Bài 1:

- Mã `ITEM-Y` có cơ sở `U-B`.
- `V1`: `1 U-A = 6 U-B`; `1 U-C = 4 U-A`.
- Số dư đầu `96 U-B`.
- Bút toán giảm `TX-Y1` có lượng `2 U-C` và đã được duyệt đầy đủ.
- Nguồn gửi lại `TX-Y1` một lần với cùng khóa và nội dung.
- Sau đó có bút toán đảo được duyệt, tham chiếu lượng gốc `1 U-C` của `TX-Y1`.
- Một quản trị viên đề nghị thêm `1 U-C = 25 U-B` trong cùng phiên bản và cùng kỳ hiệu lực.

**Đầu ra:**

1. Tính lượng cơ sở của `TX-Y1`, số dư sau gửi lặp và số dư sau đảo.
2. Xác định có được phê duyệt quan hệ trực tiếp mới hay không; nêu bất biến bị vi phạm.
3. Liệt kê ít nhất năm dữ kiện phải giữ để kiểm toán chứng từ đảo.
4. Nêu cách xử lý nếu sự kiện gửi lặp có cùng khóa nhưng đổi lượng thành `3 U-C`.

### Bài 3. Biên hiệu lực và bước số lượng

`ITEM-TIME` của `ORG-T` có cơ sở `U-B`, yêu cầu lượng ghi sổ nguyên. Hai quan hệ đã duyệt thuộc cùng `CV-T`, không chồng lấn: `V1` áp dụng cho `U-A@R1`, hệ số đích/nguồn `7/1` trong `[T0,T2)`; `V2` áp dụng cho `U-A@R2`, hệ số `9/1` trong `[T2,T4)`. `T0 < T1 < T2 < T3 < T4`; thời điểm nghiệp vụ được nguồn xác thực, cùng múi giờ và các kỳ đều còn mở. Bốn yêu cầu dưới đây xét riêng, đều có đủ quyền, phê duyệt và số dư:

| Yêu cầu | Lượng gốc | Hiệu lực nghiệp vụ | Thời điểm nhận |
|---|---|---|---|
| A | `2 U-A@R1` | `T1` | `T3` |
| B | `2 U-A@R2` | Chính xác `T2` | `T3` |
| C | `2 U-A@R1` | Chính xác `T2` | `T3` |
| D | `0,5 U-A@R2` | `T3` | `T3` |

**Đầu ra:** lập bảng cho bốn yêu cầu với phiên bản được chọn, lượng cơ sở nếu tính được, quyết định ghi/chờ/từ chối và lý do. Nêu dữ liệu nào phải giữ khi đọc lại A sau `T2`; không làm tròn lượng để vượt kiểm tra.

### Bài 4. Thiết kế kiểm soát đảo đồng thời và tách tài chính

`ITEM-CON` có quan hệ duy nhất `CV-C/V1`: `1 U-A@R1 = 4 U-B`. Số dư đầu `20 U-B`. Bút toán giảm `TX-C` đã ghi `3 U-A@R1`; sau đó một bút toán đảo hợp lệ đã ghi `1 U-A@R1`. Hai yêu cầu đảo mới `RV-C1` và `RV-C2`, khác khóa, cùng tham chiếu `TX-C`, mỗi yêu cầu `2 U-A@R1`, đến đồng thời; cả hai đều có người duyệt hợp lệ. Không có giao dịch khác. Quy tắc không cho tổng lượng đảo vượt lượng gốc đã ghi giảm.

Độc lập với lượng sổ, dòng tài chính `FIN-C` sau điều chỉnh đã duyệt có tổng phải thu `70.000 đồng`: người bệnh chịu `20.000`, bên bảo hiểm chịu `50.000`. Người bệnh đã trả `30.000`, bảo hiểm chưa trả; khoản hoàn `10.000 đồng` còn chờ xác nhận. Tài khoản `AUD-C` chỉ có quyền kiểm toán đọc.

**Đầu ra:** (a) tính số dư và lượng còn được đảo trước/sau xử lý đồng thời; (b) viết ba tiêu chí Given–When–Then cho xử lý đồng thời, gửi lặp yêu cầu được chấp nhận và việc `AUD-C` thử sửa hệ số; (c) ghi trạng thái hoàn tiền, thu ròng kỳ vọng sau hoàn và công nợ từng bên, giải thích vì sao không suy ra chúng từ tỷ lệ đảo sổ.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở sau khi hoàn thành cả 4 bài thực hành</summary>

1. **Bài 1:** lượng cơ sở `3 × 5 = 15 U-B`; số dư `50 - 15 = 35 U-B`. Dòng tóm tắt: `ORG-B / ITEM-BASIC / TX-B`; lượng gốc `3 U-A@R1`; cơ sở `15 U-B`; ảnh chụp `CV-B/V1`, đích/nguồn `5/1`; loại giảm, biến động `-15 U-B`; khóa `K-B`. Đổi nhãn không tạo bút toán, số dư vẫn `35 U-B` vì chỉ thay cách trình bày, không thay sự kiện nghiệp vụ.

2. **Bài 2:**
   - `1 U-C = 4 × 6 = 24 U-B`. `TX-Y1` làm giảm `48 U-B`; số dư là `48 U-B`. Gửi lại cùng khóa và nội dung không tạo biến động. Đảo `1 U-C` theo giao dịch gốc làm tăng `24 U-B`; số dư cuối `72 U-B`.
   - Không phê duyệt `25 U-B`: đường gián tiếp cho `24 U-B`. Cùng ngữ cảnh có hai kết quả khác nhau, vi phạm tính nhất quán đường quy đổi.
   - Dữ kiện kiểm toán gồm: mã giao dịch gốc; lượng gốc và đơn vị kèm phiên bản; lượng cơ sở; quan hệ/phiên bản đã áp dụng; lượng đã đảo trước đó; người duyệt, thời điểm và lý do; khóa chống lặp. Chúng giúp giải thích lượng đảo và tránh vượt phần còn lại mà không phụ thuộc danh mục hiện hành.
   - Cùng khóa nhưng đổi thành `3 U-C`: báo xung đột khóa chống lặp, không ghi thêm hoặc sửa bản đã ghi. Muốn thay đổi phải qua luồng điều chỉnh được phép và mang định danh riêng có tham chiếu gốc, vì đây không còn là lần gửi lại cùng sự kiện.

3. **Bài 3:**

   | Yêu cầu | Bản và lượng cơ sở | Quyết định, lý do |
   |---|---|---|
   | A | `V1`, `14 U-B` | Ghi; tại `T1`, `U-A@R1/V1` còn hiệu lực, nhận muộn không đổi nghĩa nguồn |
   | B | `V2`, `18 U-B` | Ghi; `T2` thuộc khoảng mới `[T2,T4)` và định nghĩa là `R2` |
   | C | Không có bản phù hợp | Chờ rà soát; `V1` hết hiệu lực tại `T2`, còn `V2` dành cho `R2`, không được tự thay định nghĩa |
   | D | `V2`, tính được `4,5 U-B` | Từ chối dòng do sai bước nguyên; không làm tròn thành `4` hay `5 U-B` |

   Đọc lại A vẫn phải thấy lượng gốc `2 U-A@R1`, cơ sở `14 U-B`, ảnh chụp `CV-T/V1` với `7/1`, hiệu lực `T1` và nhận tại `T3`, cùng định danh, người thực hiện và phê duyệt. Đây là căn cứ lịch sử; không tái tính bằng `V2` khi mở màn hình.

4. **Bài 4:**
   - Sau `TX-C`: `20 - 12 = 8 U-B`. Sau lần đảo đầu: `8 + 4 = 12 U-B`; lượng còn được đảo là `12 - 4 = 8 U-B`. Mỗi yêu cầu mới đòi đảo `8 U-B`, nên chỉ một yêu cầu được chấp nhận. Số dư cuối `20 U-B`, tổng đã đảo `12 U-B`, lượng còn được đảo `0 U-B`; không có kết quả hợp lệ là `28 U-B`.
   - **GWT đồng thời:** Given còn được đảo `8 U-B`, When hai yêu cầu khác khóa cùng xin `8 U-B`, Then cam kết tối đa một yêu cầu, yêu cầu còn lại bị từ chối sau kiểm tra lại, không ghi bút toán thừa. Thứ tự thắng có thể khác nhau nhưng bất biến không đổi.
   - **GWT gửi lặp:** Given một yêu cầu đã ghi thành công, When gửi lại đúng khóa và nội dung, Then trả định danh/kết quả đã ghi, giữ số dư `20 U-B`. Kiểm tra chống lặp phải nhận diện bút toán cũ trước khi coi đây là một yêu cầu đảo mới.
   - **GWT quyền:** Given `AUD-C` chỉ đọc, When gửi thao tác sửa hệ số, Then từ chối thay đổi, giữ nguyên `CV-C/V1` và ghi sự kiện thử thao tác để kiểm toán; quyền đọc không suy ra quyền quản trị.
   - Trước xác nhận hoàn: hiển thị “hoàn `10.000 đồng` chờ xử lý”; tiền đã thu vẫn `30.000 đồng`, người bệnh không còn phải trả thêm và có khoản phải hoàn `10.000 đồng`; công nợ bảo hiểm `50.000 đồng`. Sau hoàn thành công, thu ròng người bệnh `20.000 đồng` cộng công nợ bảo hiểm `50.000 đồng` bằng `70.000 đồng`. Trách nhiệm tiền đến từ `FIN-C` được duyệt, không từ số `U-A/U-B`; hoàn tiền cũng không làm biến động lượng sổ.

</details>

## Câu hỏi tự kiểm tra

1. Hai màn hình hiển thị cùng nhãn đơn vị có đủ để cộng các số lượng không? Cần xác nhận những khóa nào?
2. Vì sao lưu mỗi `base_quantity` mà bỏ lượng gốc và phiên bản quy đổi khiến việc giải thích lịch sử khó tin cậy?
3. Quan hệ đổi đơn vị giữa hai mã danh mục khác nhau có hợp lệ trong mô hình này không? Vì sao?
4. Nếu giao diện hiển thị lượng rút gọn rồi lưu lại nguyên số đang hiển thị, bất biến nào có thể bị phá vỡ?
5. Hủy dịch vụ đã thu tiền và duyệt đảo sổ có đủ để ghi “đã hoàn tiền” không? Cần thêm bằng chứng gì?
6. Khi một kết quả được điều chỉnh hoặc hai hồ sơ được gộp, có nên tự tạo lại các bút toán liên quan không? Nêu cách giữ liên kết đúng mà không ghi trùng.

<details>
<summary>Đáp án 6 câu hỏi tự kiểm tra</summary>

1. Không. Phải đối chiếu mã danh mục, phạm vi tổ chức/tài khoản, hệ mã đơn vị, mã đơn vị/phiên bản định nghĩa và cơ sở quy đổi thích hợp. Nhãn là cách hiển thị, không chứng minh các đại lượng cùng nghĩa hoặc cùng quyền truy cập.
2. Lượng cơ sở chỉ cho biết kết quả chuẩn hóa, không chứng minh đầu vào có nghĩa gì và đã dùng hệ số nào. Giữ lượng gốc, đơn vị/định nghĩa, quan hệ/phiên bản và thời điểm hiệu lực cho phép tái kiểm chứng mà không dựa vào danh mục hiện tại.
3. Không. Hai mã danh mục là hai đối tượng khác nhau; quan hệ đó cần nghiệp vụ riêng và không được ngụy trang thành đổi cách biểu diễn số lượng của cùng một mã, vì sẽ làm sai căn cứ tổng hợp và đối chiếu.
4. Bất biến lượng ghi sổ không đổi theo cách hiển thị có thể bị phá vỡ do mất độ chính xác. Lưu giá trị chuẩn hóa chính xác riêng; thao tác chỉ xem/đổi nhãn không được gửi số rút gọn để cập nhật số lượng.
5. Không. Cần xác nhận hoàn tiền thành công từ luồng tài chính có định danh đối chiếu; phê duyệt hoàn mới chỉ cho phép xử lý. Dịch vụ, lượng sổ và tiền có trạng thái độc lập nên phải hiển thị phần còn chờ thay vì suy diễn hoàn tất.
6. Không tự tạo lại. Giữ nguyên định danh và ảnh chụp bút toán; cập nhật liên kết định danh qua quy trình có phê duyệt và dấu vết cũ/mới. Điều chỉnh kết quả có phiên bản riêng; chỉ phát sinh chứng từ điều chỉnh kho/tài chính nếu nghiệp vụ riêng xác nhận cần thiết và được duyệt.

</details>

## Checklist nghiệm thu

- [ ] Đối chiếu mỗi quan hệ với đúng mã danh mục, phạm vi tổ chức, định nghĩa đơn vị và loại chứng từ được phép.
- [ ] Kiểm chứng hợp đồng nêu rõ chiều nguồn/đích và hai lượng dương; cấu hình thiếu hệ mã hoặc mẫu số không hợp lệ bị chặn.
- [ ] Kiểm thử mọi đường về cơ sở cho kết quả bằng nhau; cấu hình `24` đối lập `25 U-B` không được kích hoạt.
- [ ] Kiểm thử ngay trước và đúng mốc hết hiệu lực; chọn bản bằng thời điểm nghiệp vụ đã xác thực cùng phiên bản định nghĩa, không lấy bản mới nhất tùy tiện.
- [ ] Đọc lại chứng từ cũ sau đổi danh mục và xác nhận lượng gốc, cơ sở, hệ số cùng phiên bản không đổi.
- [ ] Thử đổi nhãn và số rút gọn hiển thị; xác nhận không phát sinh bút toán, không làm tròn lượng ghi sổ để vượt bước hợp lệ.
- [ ] Gửi lặp cùng khóa/nội dung trả đúng kết quả cũ; cùng khóa/khác nội dung báo xung đột mà không ghi đè.
- [ ] Kiểm tra đảo một phần và đảo đồng thời giữ tham chiếu gốc, không vượt lượng còn được đảo; kỳ khóa hoặc thiếu phê duyệt không được ghi lùi ngầm.
- [ ] Thử tài khoản chỉ đọc và người tự duyệt đề nghị của mình; xác nhận bị chặn và còn dấu vết kiểm toán phù hợp.
- [ ] Đối chiếu riêng phần người bệnh, bảo hiểm, đã thu, phải thu và phải hoàn; trạng thái hoàn chỉ hoàn tất khi có xác nhận thành công.
- [ ] Xác nhận gộp hồ sơ, lịch hẹn trùng hoặc điều chỉnh kết quả không tự nhân đôi chứng từ; dữ liệu học chỉ gồm sổ trừu tượng, không có hướng dẫn thao tác thực tế hay lâm sàng.

## Tổng kết

- Dòng chứng từ luôn mang số lượng cùng mã đơn vị và ngữ cảnh đủ để chọn đúng quy tắc.
- Đường quy đổi hợp lệ cho một kết quả duy nhất; mâu thuẫn phải bị chặn trước khi dùng.
- Lượng gốc, lượng cơ sở và phiên bản áp dụng không biến đổi theo cách hiển thị hiện tại.
- Gửi lại sự kiện, đổi nhãn hiển thị và kích hoạt danh mục không tự làm biến động sổ.
- Đảo/điều chỉnh giữ tham chiếu gốc và kiểm soát tổng lượng có thể đảo.
- Quyền quản trị, phê duyệt, ghi sổ và tài chính tách biệt; chỉ truy cập dữ liệu người bệnh khi thực sự cần và được phép.
- Quy đổi đơn vị không xác lập quyền hưởng bảo hiểm, khoản hoàn tiền hoặc trạng thái hoàn tất của dịch vụ.

## Tài liệu tham khảo

1. [HL7 FHIR R5: InventoryItem, định nghĩa chi tiết](https://hl7.org/fhir/R5/inventoryitem-definitions.html). `baseUnit` mô tả đơn vị cơ sở; `association.quantity` dùng tỷ lệ và nêu rõ hướng lượng liên quan so với lượng của đối tượng hiện tại. Tài nguyên này ở mức Draft trong R5; dùng làm tham khảo mô hình, không coi là yêu cầu triển khai bắt buộc.
2. [HL7 FHIR R5: Quantity](https://hl7.org/fhir/R5/datatypes.html#Quantity). Tham khảo cách tách giá trị, nhãn đơn vị và định danh mã/hệ mã khi trao đổi số lượng.
3. [HL7 FHIR R5: Ratio](https://hl7.org/fhir/R5/datatypes.html#Ratio). Tham khảo biểu diễn quan hệ tử số/mẫu số giữa hai Quantity. Khi ánh xạ phải kiểm tra ngữ nghĩa của trường đích, không mặc định mọi tỷ lệ đều có cùng chiều.
4. [HL7 FHIR R5: Provenance](https://hl7.org/fhir/R5/provenance.html). Tra cứu liên kết dữ liệu nguồn, hoạt động, người tham gia và phiên bản đích để giải thích lịch sử; phần Scope and Usage cũng phân biệt Provenance với AuditEvent. Đây là tham khảo truy vết, không phải cơ chế tự cấp quyền hoặc tự phê duyệt giao dịch.

Các quy tắc hiệu lực, khóa chống lặp, phân quyền, phê duyệt và số tiền trong bài là thiết kế nghiệp vụ minh họa của ca giả lập. Các tài liệu tham khảo không xác nhận hệ số `U-A/U-B`, quyền lợi bảo hiểm hoặc một quy trình vận hành cụ thể của cơ sở y tế.
