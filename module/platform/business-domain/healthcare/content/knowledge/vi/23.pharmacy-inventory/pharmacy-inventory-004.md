# Phân biệt tồn thực tế, tồn khả dụng, tồn giữ chỗ và tồn bị khóa

> **Trọng tâm bài học:** Phân biệt tổng số dư ghi nhận, cam kết giữ chỗ, cờ khóa và phần khả dụng trên cùng một snapshot. **Nguyên tắc cốt lõi:** Khi giữ chỗ và khóa giao nhau, phải tính đúng phần giao để không trừ trùng; hủy cam kết không tự mở khóa và trạng thái thanh toán không thay thế bằng chứng thay đổi số dư.

> **Phạm vi bài học:** Phân tích bốn số dư trong hệ thống nghiệp vụ thuộc chương Kho thuốc, nhưng chỉ ở mức **kế toán trạng thái trừu tượng**. Các mã `SKU-SIM-*` không đại diện cho thuốc hay vật tư thật; `u` là đơn vị học tập phi lâm sàng, không quy đổi sang đơn vị sử dụng thực tế. Quyết định khóa hoặc mở khóa được coi là đầu vào đã có từ một hệ thống bên ngoài, không phân tích căn cứ hay cách tạo quyết định đó. Bài không hướng dẫn mua, bảo quản, sắp xếp, kiểm kê vật lý, cấp phát, chẩn đoán hoặc điều trị.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt `T`, `R`, `L`, `A` và xác định đủ phạm vi, đơn vị, phiên bản trước khi đối chiếu.
2. Tính phần khả dụng và bốn nhóm không giao nhau bằng công thức có phần giao `I`; phát hiện snapshot vi phạm bất biến.
3. Lập bảng biến động cho sự kiện giữ chỗ, hủy cam kết và tiếp nhận cờ trạng thái mà không thay đổi tổng `T`.
4. Đặc tả tiêu chí chấp nhận cho xung đột phiên bản, gửi lại sự kiện và trùng yêu cầu nghiệp vụ trên SKU giả lập.
5. Đối chiếu riêng tiến độ yêu cầu, số dư và phần tiền từng bên chịu, đồng thời giới hạn quyền truy cập và dữ liệu nhật ký.

## 1. Cùng một mã hàng, vì sao có nhiều con số tồn?

Một màn hình hiển thị “tồn 100” chưa đủ để trả lời liệu hệ thống có chấp nhận thêm yêu cầu giữ chỗ 70 hay không. Trong 100 đơn vị được ghi nhận, một phần có thể đã gắn với yêu cầu khác, một phần đang mang cờ khóa, và có phần vừa giữ chỗ vừa bị khóa.

Nếu chỉ lấy tổng trừ hai số còn lại mà không biết chúng có giao nhau không, người phân tích có thể tạo ra một số khả dụng sai. Ngược lại, nếu coi giữ chỗ hoặc khóa là đã làm giảm tổng số dư, báo cáo sẽ không còn giải thích được dữ liệu nguồn.

Trong bài này, người học cần làm được ba việc:

1. Nói rõ mỗi số dư tính trên phạm vi dữ liệu, thời điểm và phiên bản nào.
2. Giải thích số khả dụng khi giữ chỗ và khóa có phần giao nhau.
3. Theo dõi thay đổi số dư mà không nhầm với thay đổi hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định, kết quả hoặc nghĩa vụ thanh toán.

Đây là một **mô hình thiết kế minh họa**. Các hệ thống có thể sử dụng thuật ngữ hoặc cách biểu diễn khác. Khi áp dụng vào một dự án, phải xác nhận định nghĩa của chính hệ thống đó, không suy ra chỉ từ tên cột trên màn hình.

## 2. Chốt phạm vi tính trước khi so sánh số dư

Một bộ số dư chỉ có ý nghĩa khi các thành phần cùng thuộc một phạm vi. Bài sử dụng khóa tổng hợp:

```text
BalanceScope = (
  ledger_id,           // phân vùng sổ nghiệp vụ giả lập
  synthetic_sku_id,    // mã SKU giả lập
  unit_code            // cùng một đơn vị học tập
)
Snapshot = (BalanceScope, version, recorded_at)
```

`ledger_id` ở đây là phân vùng dữ liệu, không mô tả địa điểm hay cách quản lý vật lý. Không cộng số lượng từ hai `unit_code` khác nhau. Không lấy tổng ở phiên bản 12 rồi trừ giữ chỗ ở phiên bản 10 và khóa ở phiên bản 11.

“Tồn thực tế” trong phần còn lại được ký hiệu là `T`: **tổng số dư đang hiện hữu theo sổ dữ liệu đã được hệ thống chấp nhận tại snapshot**. Bài không xác minh số lượng ngoài đời và không khẳng định số ghi nhận luôn bằng thực tế vật lý. Nếu một đầu vào khác báo số khác, đó là vấn đề đối chiếu nguồn dữ liệu, không phải lý do tự thay số để làm công thức khớp.

Một màn hình nên nói rõ cách dùng thuật ngữ này, chẳng hạn:

> Tổng tồn ghi nhận: 100 u. Phạm vi LEDGER-SIM-A / SKU-SIM-04 / u. Phiên bản 7. Đây là số dư trên hệ thống.

## 3. Định nghĩa bốn số dư

| Số dư | Ký hiệu | Câu hỏi trả lời | Điều không thể suy ra chỉ từ số đó |
|---|---|---|---|
| Tồn thực tế được ghi nhận | `T` | Tổng số dư thuộc phạm vi đang hiện hữu trên sổ là bao nhiêu? | Không chứng minh số lượng vật lý; không có nghĩa toàn bộ đều còn trống |
| Tồn giữ chỗ | `R` | Bao nhiêu đơn vị trong `T` đang gắn với các cam kết giữ chỗ còn hiệu lực? | Không chứng minh các đơn vị đó không bị khóa; không phải đã hoàn tất nghiệp vụ |
| Tồn bị khóa | `L` | Bao nhiêu đơn vị trong `T` đang mang cờ khóa có hiệu lực? | Không có nghĩa số dư đã bị xóa; không nói căn cứ chuyên môn của quyết định khóa |
| Tồn khả dụng | `A` | Bao nhiêu đơn vị trong `T` hiện không giữ chỗ và không bị khóa, theo mô hình này? | Không phải cam kết đáp ứng mọi yêu cầu tương lai; không thay thế quyết định chuyên môn hay quyền truy cập |

Giữ chỗ và khóa là hai chiều phân loại độc lập:

- **Giữ chỗ** trả lời số dư đang gắn với cam kết dữ liệu nào.
- **Khóa** trả lời số dư đang mang hạn chế trạng thái nào.

Một cam kết giữ chỗ không tự biến mất khi có cờ khóa. Ngược lại, hủy cam kết không tự gỡ cờ khóa. Hai thay đổi này phải có dấu vết riêng.

### 3.1. Không coi bốn tên gọi là bốn “ngăn” ngang hàng

`T` là tổng. `A`, `R`, `L` là các phép nhìn lên tổng đó; chúng không mặc nhiên là ba nhóm loại trừ nhau. Vì vậy, cộng `T + A + R + L` không tạo ra một đại lượng nghiệp vụ có nghĩa.

Ngay cả `A + R + L` cũng có thể lớn hơn `T` nếu giữ chỗ và khóa giao nhau. Muốn một báo cáo có các dòng cộng đúng bằng tổng, cần phân loại theo các nhóm không giao nhau.

## 4. Mô hình hai chiều và công thức không đếm trùng

Trong phạm vi bài học, mỗi phần số dư có hai thuộc tính: có giữ chỗ hay không, có bị khóa hay không. Từ đó hình thành bốn nhóm loại trừ nhau:

| Nhóm | Giữ chỗ? | Bị khóa? | Ký hiệu | Ý nghĩa dữ liệu |
|---|---|---|---|---|
| Tự do | Không | Không | `F` | Có thể tính vào số khả dụng |
| Chỉ giữ chỗ | Có | Không | `H` | Thuộc cam kết đang hiệu lực, chưa mang cờ khóa |
| Chỉ khóa | Không | Có | `K` | Có cờ khóa, chưa thuộc cam kết giữ chỗ |
| Vừa giữ chỗ vừa khóa | Có | Có | `I` | Đồng thời thuộc hai chiều trạng thái |

Các nhóm này bao phủ đúng tổng số dư của mô hình:

```text
T = F + H + K + I
R = H + I
L = K + I
A = F = T - R - L + I
```

`I` là phần giao giữa giữ chỗ và khóa. Khi trừ `R` rồi trừ `L`, phần này bị trừ hai lần; phải cộng lại một lần. Đây là cách đếm tập hợp, không phải một quy tắc chuyên môn về hàng hóa.

### 4.1. Ví dụ snapshot đầu kỳ

Với `SKU-SIM-04`, cùng phạm vi và phiên bản 7:

| Nhóm không giao nhau | Số lượng giả lập |
|---|---:|
| `F`: không giữ chỗ, không khóa | 65 u |
| `H`: chỉ giữ chỗ | 20 u |
| `K`: chỉ khóa | 10 u |
| `I`: vừa giữ chỗ vừa khóa | 5 u |
| **Tổng `T`** | **100 u** |

Suy ra:

```text
R = 20 + 5 = 25 u
L = 10 + 5 = 15 u
A = 100 - 25 - 15 + 5 = 65 u
```

Công thức thiếu phần giao sẽ trả về `60 u`, thấp hơn đúng `5 u`. Sai lệch không nằm ở việc thiếu tổng, mà nằm ở việc cùng một phần số dư bị trừ hai lần.

### 4.2. Khi nào được dùng công thức ngắn?

Chỉ dùng `A = T - R - L` khi hợp đồng dữ liệu quy định rõ `R` và `L` không giao nhau. Ví dụ một hệ thống có thể định nghĩa cột `reserved_unlocked` chỉ chứa `H`, còn `locked_total` chứa `K + I`. Khi ấy:

```text
A = T - reserved_unlocked - locked_total
```

Nhưng `reserved_unlocked` không còn là **toàn bộ cam kết giữ chỗ**. Báo cáo các cam kết còn hiệu lực vẫn cần `H + I`. Đổi tên cột rõ nghĩa tốt hơn dùng chữ “giữ chỗ” cho hai đại lượng khác nhau.

Nếu hệ thống chỉ cung cấp `T`, `R`, `L` mà cho phép giao nhau nhưng không có `I` hoặc dữ liệu chi tiết để tính `I`, **không đủ dữ liệu để tính chính xác `A`**. Không được tự giả định `I = 0` cho tiện.

### 4.3. Các bất biến dữ liệu

Với các giả định trên, một snapshot hợp lệ cần thỏa mãn:

```text
T, R, L, I, A >= 0
I <= min(R, L)
R + L - I <= T
A = T - R - L + I
```

Nếu lưu bốn nhóm chi tiết thì còn phải kiểm tra:

```text
F + H + K + I = T
R = H + I
L = K + I
A = F
```

Kết quả âm là tín hiệu vi phạm hợp đồng dữ liệu hoặc phiên bản không đồng nhất, không phải con số nên âm thầm thay bằng 0. Thay bằng 0 có thể che mất lỗi trong giữ chỗ hoặc tính phần giao.

## 5. Giữ chỗ hoặc khóa làm thay đổi số nào?

Bảng dưới đây chỉ mô tả **biến động trạng thái trong sổ**. Không mô tả thao tác với hàng hóa thật. `x` là số lượng học tập thuộc đúng nhóm nguồn; mọi thay đổi phải thỏa mãn điều kiện dữ liệu và quyền thao tác.

| Sự kiện dữ liệu | Chuyển nhóm | Thay đổi `T` | Thay đổi `R` | Thay đổi `L` | Thay đổi `I` | Thay đổi `A` |
|---|---|---:|---:|---:|---:|---:|
| Chấp nhận giữ chỗ từ phần tự do | `F → H` | 0 | `+x` | 0 | 0 | `-x` |
| Hủy giữ chỗ ở phần không khóa | `H → F` | 0 | `-x` | 0 | 0 | `+x` |
| Hủy giữ chỗ ở phần đang khóa | `I → K` | 0 | `-x` | 0 | `-x` | 0 |
| Nhận sự kiện khóa cho phần đang tự do | `F → K` | 0 | 0 | `+x` | 0 | `-x` |
| Nhận sự kiện khóa cho phần đang giữ chỗ | `H → I` | 0 | 0 | `+x` | `+x` | 0 |
| Nhận sự kiện mở khóa cho phần không giữ chỗ | `K → F` | 0 | 0 | `-x` | 0 | `+x` |
| Nhận sự kiện mở khóa cho phần đang giữ chỗ | `I → H` | 0 | 0 | `-x` | `-x` | 0 |

Hai kết luận dễ bị bỏ sót:

- **Khóa thêm không phải lúc nào cũng làm giảm khả dụng.** Khi phần bị khóa đã thuộc giữ chỗ, nó vốn không nằm trong `A`.
- **Mở khóa không phải lúc nào cũng làm tăng khả dụng.** Khi cam kết giữ chỗ vẫn còn, phần được mở khóa trở về `H`, không trở về `F`.

Nguồn tạo các quyết định khóa/mở khóa nằm ngoài bài học và được coi là **hộp đen**. Hệ thống trong bài chỉ ghi nhận một sự kiện trạng thái đã được xác thực cùng phạm vi, số lượng và tham chiếu quyết định. Không suy ra quyền mở khóa từ việc một dịch vụ đã hủy, một khoản tiền đã hoàn hoặc một kết quả đã sửa.

Các sự kiện làm tăng hoặc giảm `T` không nằm trong bảng này. Nếu phạm vi nghiệp vụ có những sự kiện đó, phải mô hình hóa và kiểm chứng riêng; không dùng giữ chỗ hay khóa để thay thế chúng.

### 5.1. Sơ đồ tiếp nhận sự kiện số dư

Sơ đồ chỉ mô tả xử lý dữ liệu trừu tượng. Với cờ khóa/mở khóa, hệ thống tiếp nhận tham chiếu quyết định opaque từ nguồn được cho phép; không tạo quyết định đó.

```mermaid
flowchart TD
    E["Sự kiện và phạm vi SKU giả lập"] --> P{"Đúng quyền và nguồn được phép?"}
    P -->|Không| X["Từ chối và ghi dấu vết tối thiểu"]
    P -->|Có| D{"Mã sự kiện đã được chấp nhận?"}
    D -->|Có| M{"Nội dung trùng khớp?"}
    M -->|Có| O["Trả kết quả cũ, không đổi phiên bản số dư"]
    M -->|Không| X
    D -->|Chưa| Q{"Tạo mới trùng yêu cầu đã có cam kết?"}
    Q -->|Có| U["Báo trùng nghiệp vụ và tham chiếu cam kết cũ"]
    Q -->|Chưa| V{"Đúng phiên bản và bất biến?"}
    V -->|Không| X
    V -->|Có| B{"Đúng loại sự kiện và đủ nhóm nguồn?"}
    B -->|Không| X
    B -->|Có| C["Ghi nhất quán số dư, cam kết và nhật ký"]
    C --> S["Snapshot mới kèm tham chiếu sự kiện"]
    S --> R["Trả kết quả chấp nhận cho bên có quyền"]
```

Với sự kiện tạo mới, nhánh kiểm tra cam kết dùng `business_request_id`; sự kiện hủy thì phải tham chiếu đúng cam kết đang xử lý, không bị xem là tạo mới trùng. Nhánh kiểm tra nhóm nguồn bao gồm loại sự kiện hợp lệ, số lượng dương và đủ số dư của nhóm chuyển đi. Kiểm tra phiên bản và ghi nhận phải cùng một ranh giới nhất quán; nếu bị cạnh tranh tại thời điểm ghi, toàn bộ thay đổi của yêu cầu đó thất bại, không công bố snapshot thành công dở dang. Sự kiện không làm đổi số dư có thể có dấu vết tiếp nhận riêng nhưng không làm tăng phiên bản số dư.

## 6. Dữ liệu cần để giải thích một số dư

Chỉ lưu bốn con số tổng hợp thường chưa đủ để giải thích “vì sao đang giữ chỗ 25”. Mô hình minh họa cần ba lớp dữ liệu tách biệt.

### 6.1. Snapshot tổng hợp

```text
balance_scope
version
total_recorded_quantity           // T
reserved_total_quantity           // R
locked_total_quantity             // L
reserved_and_locked_quantity      // I
available_quantity                // A, giá trị suy ra
recorded_at
```

Nên phân biệt thời điểm hệ thống ghi nhận với thời điểm sự kiện nguồn được khai báo có hiệu lực. Truy vấn số dư hiện tại không được trộn hai cách cắt thời gian. Bài tập bên dưới dùng thứ tự **phiên bản ghi nhận**, không hồi tố số dư cũ.

### 6.2. Các cam kết và phần giao

```text
reservation_id
business_request_id
balance_scope
reserved_quantity
active_quantity
active_locked_quantity
reservation_state
last_event_id
```

Trong mô hình này:

- `active_locked_quantity` không lớn hơn `active_quantity` của cùng giữ chỗ.
- Một phần số dư không được tính cho hai giữ chỗ đang hiệu lực cùng lúc.
- `R` là tổng `active_quantity` trong phạm vi; `I` là tổng `active_locked_quantity` tương ứng.
- Các cờ khóa độc lập tác động lên cùng một phần số dư chỉ làm phần đó xuất hiện **một lần** trong `L`, không cộng lặp theo số lượng lý do khóa.

Nếu hệ thống thực tế cho phép nhiều ràng buộc cùng tồn tại, việc tính “còn bị khóa hay không” phải dựa vào tập cờ khóa còn hiệu lực. Một sự kiện kết thúc một cờ không đồng nghĩa đã kết thúc tất cả cờ còn lại. Bài không thiết kế căn cứ tạo hoặc gỡ các cờ đó.

### 6.3. Nhật ký sự kiện

| Trường | Mục đích |
|---|---|
| `event_id` | Phát hiện cùng sự kiện được gửi lại |
| `event_type` | Phân biệt giữ chỗ, hủy giữ chỗ và thay đổi cờ khóa |
| `balance_scope` | Tránh cập nhật nhầm phạm vi |
| `expected_version` | Phát hiện yêu cầu dựa trên snapshot đã cũ |
| `quantity` và phân rã nhóm nguồn | Xác định chính xác phần số dư chuyển trạng thái |
| `reservation_id`, nếu có | Truy về đúng cam kết |
| `business_reference` | Liên kết đến yêu cầu nghiệp vụ, không sao chép toàn bộ hồ sơ |
| `source_decision_reference`, nếu có | Tham chiếu đầu vào opaque đối với sự kiện khóa/mở khóa |
| `actor_or_source`, `recorded_at`, `reason_code` | Truy vết nguồn và lý do nghiệp vụ đã ghi nhận |
| `before_version`, `after_version`, kết quả xử lý | Giải thích sự kiện có tạo thay đổi hay không |

Nhật ký không cần chứa chẩn đoán, nội dung kết quả, tên thật hoặc dữ liệu cá nhân không phục vụ đối chiếu số dư.

## 7. Đặt bốn số dư đúng chỗ trong luồng nghiệp vụ y tế

Không đồng nhất các đối tượng sau:

| Đối tượng | Ý nghĩa trong bài | Quan hệ với số dư trừu tượng |
|---|---|---|
| Hồ sơ người bệnh giả lập | Định danh chủ thể nghiệp vụ | Không phải bản ghi tồn; sửa định danh không tự thay số dư |
| Lịch hẹn | Cam kết về thời gian | Một lịch hẹn không tự chứng minh đã tạo giữ chỗ |
| Lượt khám | Một lần tiếp nhận nghiệp vụ riêng | Có thể là tham chiếu ngữ cảnh, không phải số lượng tồn |
| Chỉ định/yêu cầu dịch vụ | Yêu cầu nghiệp vụ có mã riêng | Chỉ liên kết tới giữ chỗ khi quy tắc minh họa yêu cầu và có sự kiện giữ chỗ được chấp nhận |
| Kết quả | Dữ liệu đầu ra có phiên bản riêng | Sửa kết quả không tự tạo biến động tồn |
| Giữ chỗ | Cam kết dữ liệu trên một phạm vi số dư | Tác động `R` và có thể tác động `A` theo nhóm nguồn |
| Khoản phải thu, khoản đã thu và hoàn tiền | Sổ trách nhiệm thanh toán | Không trực tiếp quyết định bốn số dư tồn |

Ví dụ, hai lịch hẹn trùng có thể tạo hai dòng công việc cần rà soát, nhưng không được suy ra phải có hai giữ chỗ hợp lệ. Nếu cùng một yêu cầu dịch vụ đã có `business_request_id`, việc gửi lại thông điệp cho yêu cầu đó không được tạo thêm giữ chỗ.

Tương tự, khi hai hồ sơ người bệnh giả lập được gộp sau phê duyệt của người có thẩm quyền, liên kết định danh có thể đổi nhưng phải giữ lịch sử nguồn. Không nhân đôi hoặc xóa cam kết chỉ vì mã hồ sơ thay đổi. Quy trình gộp hồ sơ và quyết định gộp nằm ngoài bài; ở đây chỉ xác định rằng một thay đổi định danh **không phải** sự kiện số dư.

## 8. Sản phẩm mẫu: hủy yêu cầu không đồng nghĩa toàn bộ số giữ chỗ trở lại khả dụng

### 8.1. Dữ kiện và giả định

Toàn bộ mã, thời điểm, đơn vị và số tiền sau là giả lập:

- Phạm vi: `LEDGER-SIM-A / SKU-SIM-04 / u`.
- Snapshot ban đầu: phiên bản 7, `T = 100`, `R = 25`, `L = 15`, `I = 5`, `A = 65`.
- Chủ thể: hồ sơ `P-SIM-11`; lịch hẹn `AP-SIM-31`; lượt nghiệp vụ `V-SIM-21`; yêu cầu dịch vụ `SR-SIM-04`. Đây là các định danh khác nhau, không dùng thay nhau.
- Yêu cầu `SR-SIM-04` gắn với giữ chỗ mới `RSV-SIM-10` có `10 u`, chỉ nhằm minh họa số dư dữ liệu.
- Các sự kiện khóa/mở khóa dưới đây được cung cấp sẵn dưới dạng đầu vào opaque; không suy luận lý do chuyên môn hoặc cách ra quyết định.
- `T` giữ nguyên trong toàn bộ tình huống. Không có nghiệp vụ tăng, giảm tổng số dư hay thao tác vật lý.

### 8.2. Chuỗi sự kiện và số dư kỳ vọng

| Phiên bản sau xử lý | Sự kiện được chấp nhận | `T` | `R` | `L` | `I` | `A` |
|---|---|---:|---:|---:|---:|---:|
| 7 | Snapshot ban đầu | 100 | 25 | 15 | 5 | 65 |
| 8 | Giữ chỗ `10 u` từ `F` cho `RSV-SIM-10` | 100 | 35 | 15 | 5 | 55 |
| 9 | Nhận sự kiện khóa `8 u` thuộc chính giữ chỗ mới, trước đó chưa khóa | 100 | 35 | 23 | 13 | 55 |
| 10 | Nhận sự kiện khóa thêm `4 u` từ phần tự do | 100 | 35 | 27 | 13 | 51 |
| 11 | Nhận sự kiện mở khóa `6 u` trong `8 u` của giữ chỗ mới | 100 | 35 | 21 | 7 | 51 |
| 12 | Hủy toàn bộ giữ chỗ mới `10 u`: `8 u` không khóa và `2 u` còn khóa | 100 | 25 | 21 | 5 | 59 |

Đối chiếu phiên bản 12:

```text
A = 100 - 25 - 21 + 5 = 59 u
```

Tại thời điểm hủy, giữ chỗ mới có:

```text
8 u chỉ giữ chỗ:               H → F
2 u vừa giữ chỗ vừa bị khóa:   I → K
```

Vì vậy, `R` giảm `10 u` nhưng `A` chỉ tăng `8 u`. `L` không giảm, bởi hủy cam kết không gỡ cờ khóa. Hai đơn vị còn khóa vẫn nằm trong tổng, nhưng không thuộc khả dụng.

Nếu cùng sự kiện hủy được gửi lại với cùng `event_id`, hệ thống trả về kết quả xử lý cũ, không giảm `R` thêm lần nữa. Việc ghi nhận một lần tiếp nhận thông điệp trùng không phải một phiên bản số dư mới.

### 8.3. Trách nhiệm tài chính của ca hủy

Để tách sổ số dư khỏi sổ tiền, giả sử yêu cầu `SR-SIM-04` có phân bổ phí giả lập như sau:

| Bên chịu phí | Trước khi hủy | Đã thu | Còn phải thu |
|---|---:|---:|---:|
| Người bệnh giả lập | 40.000 đồng | 40.000 đồng | 0 đồng |
| Bên bảo hiểm giả lập | 80.000 đồng | 0 đồng | 80.000 đồng |
| **Tổng** | **120.000 đồng** | **40.000 đồng** | **80.000 đồng** |

Giả định riêng của bài: yêu cầu hủy đã được chấp thuận toàn phần, không có phí giữ lại. Bút toán điều chỉnh nghĩa vụ đưa phần chịu của cả hai bên về 0. Kết quả cần phân biệt:

- Với người bệnh giả lập: có khoản phải hoàn `40.000 đồng`; chỉ khi giao dịch hoàn được xác nhận mới nói **đã hoàn**.
- Với bên bảo hiểm giả lập: hủy phần phải thu `80.000 đồng`, không ghi hoàn `80.000 đồng` vì chưa có tiền đã nhận từ bên này.
- Với giữ chỗ: xử lý sự kiện hủy riêng như phiên bản 12; không dùng trạng thái “đã hoàn tiền” để suy ra `A` tăng `10 u`.
- Với cờ khóa còn lại: không thay đổi chỉ vì nghĩa vụ thanh toán đã điều chỉnh.

Đây là số liệu để đối chiếu các sổ độc lập, không phải hướng dẫn tính quyền lợi bảo hiểm hoặc chính sách hoàn tiền trong thực tế.

### 8.4. Nhánh ngoại lệ phải nhìn thấy được

**Nhánh 1: yêu cầu hủy đã chấp thuận nhưng sự kiện hủy giữ chỗ chưa được chấp nhận.** Ứng dụng không được hiển thị rằng toàn bộ xử lý liên quan đã xong. Cần thể hiện riêng: dịch vụ đã hủy, giải phóng giữ chỗ còn chờ, hoàn tiền còn chờ hoặc đã xong theo sổ tiền. Không tự sửa số dư để khớp với trạng thái dịch vụ.

**Nhánh 2: có sự kiện khóa khác đến trước khi xử lý hủy.** Số phân rã `H/I` có thể thay đổi. Yêu cầu hủy phải được kiểm tra trên phiên bản mới; không dùng phân rã cũ để cộng vào `A`.

**Nhánh 3: điều chỉnh kết quả nghiệp vụ đã liên kết.** Kết quả mới phải có phiên bản và tham chiếu phiên bản trước, nhưng sự kiện sửa kết quả không trực tiếp làm thay đổi `T`, `R`, `L`, `I` hoặc `A`. Nếu có một quyết định nghiệp vụ riêng cần tác động tới cam kết dữ liệu thì phải có sự kiện riêng được cho phép và truy vết, không suy ra từ nội dung kết quả.

### 8.5. Bộ tiêu chí nghiệm thu và lựa chọn thiết kế

Sản phẩm đầu ra của ca này gồm bảng snapshot phiên bản 7–12 ở mục 8.2, đối chiếu nghĩa vụ tiền ở mục 8.3 và bộ tiêu chí dưới đây. Ba đầu ra phải liên kết cùng `SR-SIM-04` nhưng không dùng chung một trạng thái thay cho nhau.

| Mã | Given: dữ kiện trước xử lý | When: sự kiện kiểm thử | Then: kết quả phải quan sát được |
|---|---|---|---|
| AC-01 | Snapshot v7, `A = 65`, chưa có cam kết cho yêu cầu | Giữ chỗ mới `10 u` được chấp nhận | Có `RSV-SIM-10`; v8 có `R = 35`, `A = 55`; tổng `T = 100` |
| AC-02 | v8, giữ chỗ mới có `10 u` chưa khóa | Tiếp nhận đầu vào opaque khóa `8 u` thuộc cam kết này | v9 có `L = 23`, `I = 13`, `A = 55`; không giảm khả dụng thêm |
| AC-03 | v9, phần tự do còn đủ `4 u` | Tiếp nhận đầu vào opaque khóa `4 u` tự do | v10 có `L = 27`, `I = 13`, `A = 51` |
| AC-04 | v10, phần `8 u` của cam kết mới vẫn còn khóa | Tiếp nhận đầu vào opaque mở khóa `6 u` thuộc phần này | v11 có `L = 21`, `I = 7`, `R = 35`, `A = 51`; cam kết không bị xóa |
| AC-05 | v11, cam kết mới gồm `8 u` ở `H` và `2 u` ở `I` | Hủy cam kết được chấp nhận | v12 có `T/R/L/I/A = 100/25/21/5/59`; cam kết mới hết hiệu lực, phần khóa còn được giữ |
| AC-06 | Sự kiện hủy của AC-05 đã thành công | Nhận lại cùng `event_id` và cùng nội dung | Trả kết quả cũ; không có lần trừ `R` thứ hai, vẫn là v12 |
| AC-07 | Trước khi hủy, có sự kiện khác đã làm phiên bản tăng | Hủy bằng `expected_version` cũ | Trả `VERSION_CONFLICT`; không thay đổi số dư; chưa tuyên bố giải phóng xong |
| AC-08 | Nghĩa vụ hủy toàn phần và chưa xác nhận giao dịch hoàn | Đối chiếu sau chấp thuận hủy dịch vụ | Phần chịu của hai bên về 0; phải hoàn cho người bệnh 40.000 đồng, hủy khoản phải thu bảo hiểm 80.000 đồng; không ghi “đã hoàn” khi chưa xác nhận |

**Vì sao chọn các điểm thiết kế này?**

1. **Lưu cả phần giao và phân rã theo cam kết:** Chỉ biết hủy `10 u` không thể suy ra tăng khả dụng bao nhiêu. Phân rã `8 H + 2 I` giải thích được số tăng `8 u` và cho phép truy ngược tới cam kết gốc.
2. **Snapshot nhất quán kèm phiên bản:** Quy tắc số học đúng vẫn cho kết quả sai nếu lấy `R` cũ ghép với `L` mới. Phiên bản chặn việc dùng lại phân rã trước một sự kiện trạng thái đến chen ngang; AC-07 là nhánh biên bắt buộc.
3. **Hai khóa chống trùng với mục đích khác nhau:** `event_id` bảo vệ lần truyền tin, còn `business_request_id` bảo vệ cam kết có cùng ý nghĩa nghiệp vụ dù thông điệp mang mã mới. Nhờ đó AC-06 không tạo một cam kết hoặc lần hủy mới.
4. **Tách số dư và trách nhiệm tài chính:** `40.000 đồng` đã thu và `80.000 đồng` chưa thu tạo hai kết quả điều chỉnh khác nhau. Cả hai không chứng minh thao tác số dư thành công; giao diện cần thể hiện trạng thái chờ của từng sổ.

## 9. Chấp nhận giữ chỗ khi nhiều yêu cầu cùng đến

Số khả dụng trên màn hình chỉ là một snapshot, không phải lời hứa giữ chỗ đã thành công.

Ví dụ độc lập, không cộng dồn với tình huống ở mục 8: tại phiên bản 30, `A = 6 u`. Hai yêu cầu giả lập `REQ-A` và `REQ-B` cùng xin giữ chỗ `4 u`, cùng đọc phiên bản 30. Mỗi yêu cầu riêng lẻ có vẻ đủ số dư, nhưng tổng `8 u` vượt quá `6 u`.

Trong mô hình minh họa, việc kiểm tra và ghi nhận phải là một thao tác nhất quán:

1. Kiểm tra quyền trên đúng phạm vi, mã yêu cầu và số lượng hợp lệ.
2. Kiểm tra sự kiện hoặc yêu cầu nghiệp vụ đã được chấp nhận trước đó chưa.
3. Đối chiếu phiên bản, đọc số khả dụng hiện hành và thử ghi nhận giữ chỗ trong cùng ranh giới nhất quán.
4. Nếu được chấp nhận, cập nhật số dư cùng bản ghi giữ chỗ và nhật ký; nếu không, không cập nhật dở dang một phần.

Kết quả có thể là `REQ-A` được chấp nhận, `A` còn `2 u`; `REQ-B` phải nhận xung đột phiên bản hoặc phản hồi không đủ khả dụng khi đánh giá lại. Không được trả thành công cho cả hai rồi âm thầm cho số dư âm.

Hai loại trùng khác nhau cần kiểm soát:

- **Trùng truyền tin:** cùng một `event_id` được gửi lại. Trả lại kết quả cũ nếu nội dung khớp; nội dung khác với cùng mã là lỗi cần ghi nhận.
- **Trùng ý nghĩa nghiệp vụ:** cùng `business_request_id` nhưng được bọc trong `event_id` mới. Cần ràng buộc cam kết theo yêu cầu nghiệp vụ, không chỉ kiểm tra mã thông điệp.

Một yêu cầu bị từ chối không mặc nhiên được chuyển thành giữ chỗ một phần. Nếu hệ thống hỗ trợ giữ chỗ một phần, đó phải là quy tắc và kết quả phản hồi riêng, không phải cách che giấu thiếu số dư.

## 10. Quyền truy cập và dấu vết tối thiểu

Phân quyền ở đây là phân quyền **đọc hoặc thay đổi dữ liệu trạng thái**, không phải thẩm quyền chuyên môn đối với hàng hóa thật.

| Vai trò dữ liệu giả lập | Được phép trong phạm vi minh họa | Không được suy ra là có quyền |
|---|---|---|
| Người xem tiến độ yêu cầu | Xem kết quả giữ chỗ của yêu cầu thuộc phạm vi được giao | Xem toàn bộ hồ sơ người bệnh hoặc số dư của mọi phân vùng |
| Dịch vụ xử lý cam kết | Gửi yêu cầu tạo/hủy giữ chỗ theo quyền được cấp | Gỡ cờ khóa để yêu cầu của mình thành công |
| Bộ tiếp nhận sự kiện trạng thái | Kiểm tra tính hợp lệ của nguồn, phiên bản và tham chiếu sự kiện opaque | Tự tạo căn cứ chuyên môn hoặc tự quyết định mở khóa |
| Nhân sự đối chiếu tài chính | Xem khoản phải thu, đã thu, phải hoàn theo quyền và tham chiếu liên quan | Điều chỉnh số dư tồn bằng một thao tác hoàn tiền |
| Người kiểm tra được ủy quyền | Xem nhật ký và các phiên bản trong phạm vi kiểm tra | Sửa trực tiếp lịch sử để xóa sai lệch |

Nên hiển thị nguyên nhân thất bại ở mức đủ dùng: `VERSION_CONFLICT`, `INSUFFICIENT_AVAILABLE`, `DUPLICATE_BUSINESS_REQUEST`, `UNAUTHORIZED_SCOPE`. Không đưa nội dung hồ sơ hoặc kết quả vào thông báo số dư khi người nhận không có quyền xem chúng.

Khi phát hiện sự kiện sai đã ghi nhận, cách xử lý phải có bản ghi sửa sai hoặc sự kiện bù theo thiết kế đã được phê duyệt, kèm liên kết với bản ghi gốc. Không sửa lịch sử tại chỗ chỉ để số cuối cùng “trông đúng”. Quy tắc sửa sai chi tiết nằm ngoài tình huống giữ nguyên `T` của bài này.

## 11. Màn hình và báo cáo nên trình bày thế nào?

Một giao diện có thể hiển thị:

```text
LEDGER-SIM-A / SKU-SIM-04 / u — phiên bản 12
Tổng tồn ghi nhận:              100
Đang giữ chỗ:                   25
Đang bị khóa:                   21
Trong đó vừa giữ chỗ vừa khóa:   5
Khả dụng:                       59

Khả dụng = tổng - giữ chỗ - khóa + phần giao
```

Nếu muốn các dòng chi tiết cộng đúng bằng tổng, hiển thị theo nhóm không giao nhau:

| Phân nhóm ở phiên bản 12 | Số lượng |
|---|---:|
| Tự do `F` | 59 u |
| Chỉ giữ chỗ `H = R - I` | 20 u |
| Chỉ khóa `K = L - I` | 16 u |
| Vừa giữ chỗ vừa khóa `I` | 5 u |
| **Tổng** | **100 u** |

Không đặt nhãn “Tổng các trạng thái” bên dưới phép cộng `59 + 25 + 21` vì có đếm trùng. Không ẩn cột phần giao trong khi vẫn để người dùng tự đối chiếu bằng công thức thiếu phần giao.

Báo cáo chi tiết giữ chỗ nên truy ngược được từ `R` về các `reservation_id` còn hiệu lực. Báo cáo khóa nên cho biết phạm vi và tham chiếu trạng thái được phép xem, không cần bộc lộ căn cứ chuyên môn hoặc dữ liệu cá nhân. Hai báo cáo có phần giao là điều mô hình cho phép, không mặc nhiên là lỗi dữ liệu.

## Lỗi thường gặp và cách sửa

| Nhầm lẫn | Hậu quả trong mô hình | Cách đặc tả rõ hơn |
|---|---|---|
| “Tồn thực tế” luôn bằng khả dụng | Chấp nhận cam kết vượt phần tự do | Ghi rõ `T` là tổng, `A` là phần không giữ chỗ và không khóa |
| `R` và `L` luôn không giao nhau | Trừ trùng hoặc báo sai số dư | Khai báo mô hình hai chiều và cung cấp `I` |
| Khóa làm mất số lượng khỏi tổng | `T` giảm dù chỉ có thay đổi cờ | Tách thay đổi trạng thái khỏi thay đổi tổng số dư |
| Hủy `10 u` giữ chỗ thì khả dụng tăng `10 u` | Tính cả phần còn khóa vào khả dụng | Phân rã phần hủy theo `H` và `I` tại phiên bản xử lý |
| Mở khóa là xóa giữ chỗ | Mất cam kết với yêu cầu đang hiệu lực | Chuyển `I → H`, giữ nguyên `R` |
| Hoàn tiền thành công chứng minh đã hủy giữ chỗ | Che mất bước dữ liệu còn chờ | Theo dõi riêng tiến độ yêu cầu, cam kết và tiền |
| Đổi mã hồ sơ hoặc sửa kết quả là một biến động tồn | Tạo thay đổi không có sự kiện được phép | Giữ liên kết và lịch sử, không tự suy ra tác động số dư |
| Gửi lại cùng yêu cầu tạo thêm cam kết mới | Nhân đôi `R` | Chống trùng cả mã sự kiện lẫn mã yêu cầu nghiệp vụ |
| Làm tròn hoặc ép số âm về 0 để báo cáo đẹp | Che sai lệch | Giữ đơn vị thống nhất, đánh dấu snapshot không hợp lệ và đối chiếu dữ liệu nguồn |

## Bài thực hành

Các bài tập dưới đây **độc lập với nhau** và độc lập với mục 8. Không cộng dồn số lượng giữa các bài. Tất cả vẫn dùng SKU giả lập và `u` phi lâm sàng.

### Bài 1 — Đọc snapshot có phần giao

Một snapshot có `T = 72`, `R = 18`, `L = 14`, `I = 6`.

1. Tính `A`, `H`, `K`.
2. Kiểm tra bốn nhóm không giao nhau cộng lại có bằng `T` không.
3. Nếu ai đó công bố `A = 40`, họ đã bỏ sót thành phần nào?

### Bài 2 — Hủy giữ chỗ có phần còn khóa

Một cam kết có `9 u` còn hiệu lực: `5 u` chỉ giữ chỗ và `4 u` vừa giữ chỗ vừa khóa. Sự kiện hủy toàn bộ cam kết được chấp nhận, không có sự kiện mở khóa.

1. Nêu biến động của `T`, `R`, `L`, `I`, `A`.
2. Giải thích vì sao số hủy không bằng số tăng khả dụng.
3. Nếu người thao tác đề nghị xóa cờ khóa để cộng đủ `9 u` vào khả dụng, yêu cầu đó có nằm trong quyền hủy cam kết không?

### Bài 3 — Không đủ dữ liệu

Báo cáo có `T = 50`, `R = 12`, `L = 8`. Hợp đồng dữ liệu cho biết giữ chỗ và khóa có thể giao nhau nhưng không cung cấp số phần giao.

1. Có thể kết luận chính xác `A = 30` không?
2. Cần thêm dữ liệu nào?
3. Nếu `I` có thể từ 0 đến 8, hãy nêu khoảng giá trị khả dụng có thể có để minh họa sự thiếu xác định, không dùng khoảng này thay cho một số dư đã xác nhận.

### Bài 4 — Đối chiếu nhiều sổ

Một yêu cầu giả lập đã được chấp thuận hủy. Hệ thống tài chính ghi người bệnh đã được hoàn khoản tiền đã thu, nhưng sự kiện hủy giữ chỗ trả `VERSION_CONFLICT` và chưa có lần xử lý thành công sau đó.

1. Có thể kết luận giữ chỗ đã hủy không?
2. Màn hình tổng hợp phải trình bày trạng thái nào còn chờ?
3. Vì sao số tiền đã hoàn không thể dùng để tính số khả dụng?

### Bài 5 — Thiết kế kết quả khi tranh chấp và gửi trùng

Snapshot độc lập tại v40 có `T = 40`, `R = 10`, `L = 8`, `I = 3`. Hai yêu cầu khác nhau `BR-A` và `BR-B` cùng đề nghị giữ chỗ `16 u` từ phần tự do, đều dựa vào v40. Giả định `BR-A` được chấp nhận trước bằng sự kiện `EV-A`. Sau đó có bản gửi lại đúng `EV-A` và bản gửi mới `EV-A2` nhưng cùng `BR-A`, cùng nội dung giữ chỗ; không có thay đổi nào khác. Mô hình không cho giữ chỗ một phần.

1. Tính snapshot sau khi chấp nhận `BR-A`, nêu kết quả của `BR-B` khi còn dùng v40 và khi đánh giá lại trên phiên bản mới.
2. Lập bảng kết quả bốn thông điệp: `EV-A` lần đầu, `BR-B` dùng v40, gửi lại `EV-A`, và `EV-A2`.
3. Viết ba tiêu chí Given–When–Then bảo vệ số dư, phân biệt hai loại trùng và nêu các trường truy vết cần có. Không đưa dữ liệu cá nhân vào bằng chứng kiểm thử.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1:** `A = 72 - 18 - 14 + 6 = 46`; `H = 12`; `K = 8`. Tổng bốn nhóm là `46 + 12 + 8 + 6 = 72`. Kết quả 40 đã trừ phần giao hai lần mà không cộng lại 6.

**Bài 2:** `ΔT = 0`, `ΔR = -9`, `ΔL = 0`, `ΔI = -4`, `ΔA = +5`. Bốn đơn vị chuyển từ vừa giữ chỗ vừa khóa sang chỉ khóa nên không khả dụng. Quyền hủy cam kết không bao gồm quyền gỡ cờ khóa; quyết định khóa/mở khóa là đầu vào opaque riêng.

**Bài 3:** Không đủ dữ liệu để kết luận chính xác. Cần `I` cùng snapshot hoặc dữ liệu chi tiết xác định phần giao. Với giả định đã nêu, `A = 30 + I`, nên khoảng có thể là 30 đến 38. Đây chỉ là khoảng suy ra từ dữ kiện thiếu, không phải số được xác nhận để chấp nhận giữ chỗ.

**Bài 4:** Chưa thể kết luận giữ chỗ đã hủy. Màn hình phải tách trạng thái hoàn tiền đã xác nhận khỏi việc giải phóng giữ chỗ còn chờ xử lý thành công trên dữ liệu hiện hành. Sổ tiền không cung cấp phân rã `H/I`, cũng không chứng minh đã có thay đổi số dư; vì vậy không dùng số hoàn tiền để suy ra `A`.

**Bài 5:** Ban đầu `A = 40 - 10 - 8 + 3 = 25 u`. Sau `BR-A`, v41 có `T/R/L/I/A = 40/26/8/3/9`. Nhóm `H = 23`, `K = 5`; `9 + 23 + 5 + 3 = 40`. Chỉ chuyển `16 u` từ `F` sang `H`, nên phần giao và tổng không đổi.

| Thông điệp | Kết quả gợi ý | Phiên bản số dư sau phản hồi |
|---|---|---|
| `EV-A` lần đầu | Chấp nhận một giữ chỗ `16 u` cho `BR-A` | 41 |
| `BR-B` dùng v40 | `VERSION_CONFLICT`; nếu đánh giá lại thì `9 < 16`, trả `INSUFFICIENT_AVAILABLE` | 41 |
| Gửi lại `EV-A` đúng nội dung | Trả kết quả chấp nhận cũ, không tác động thêm | 41 |
| `EV-A2` cùng `BR-A` | Phát hiện `DUPLICATE_BUSINESS_REQUEST`, liên kết cam kết đã có, không tạo cam kết thứ hai | 41 |

Ba tiêu chí mẫu: (a) Given v41 còn `9 u`, When đánh giá lại yêu cầu `16 u`, Then không tạo giữ chỗ một phần và snapshot không đổi. (b) Given `EV-A` đã chấp nhận, When gửi lại cùng mã và nội dung, Then trả kết quả cũ, không tăng phiên bản số dư. (c) Given `BR-A` đã có cam kết, When nhận `EV-A2`, Then báo trùng nghiệp vụ, không cộng `R`. Cần truy vết `event_id`, `business_request_id`, `balance_scope`, `expected_version`, `reservation_id`, phiên bản trước/sau và kết quả xử lý. Cách tách này chứng minh chống trùng theo cả lần gửi lẫn ý nghĩa yêu cầu.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `T` trong bài không chứng minh một số lượng đã được xác minh ngoài đời?
2. Vì sao `A + R + L` có thể lớn hơn `T` trong khi dữ liệu vẫn hợp lệ?
3. Khi nào mở khóa không làm tăng `A`, dù `L` giảm?
4. Điều gì xảy ra nếu kết hợp `T` ở phiên bản mới với `R`, `L`, `I` ở phiên bản cũ, ngay cả khi kết quả không âm?
5. Vì sao chỉ chống trùng bằng `event_id` không đủ bảo vệ một yêu cầu nghiệp vụ?
6. Vì sao gộp hồ sơ đã được phê duyệt hoặc điều chỉnh một phiên bản kết quả không tự thay đổi số dư?
7. Người có quyền hủy cam kết và xem tiến độ có được tự tạo quyết định mở khóa hoặc xem toàn bộ hồ sơ không?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. `T` là tổng được hệ thống chấp nhận trên sổ tại một snapshot. Bài không có bằng chứng kiểm chứng vật lý và không mô hình hóa quy trình đó, nên không được mở rộng ý nghĩa của số ghi nhận.
2. `R` và `L` cùng chứa phần giao `I`. Do đó `A + R + L = T + I`; tổng lớn hơn `T` đúng bằng phần bị đếm hai lần, không nhất thiết là lỗi.
3. Khi đầu vào opaque chuyển phần vừa giữ chỗ vừa khóa `I → H`. Phần đó vẫn được cam kết, vì vậy `L` và `I` cùng giảm nhưng `R` và `A` không đổi.
4. Bộ số ghép có thể không từng tồn tại ở bất cứ thời điểm nhất quán nào. Việc không âm không chứng minh đúng; phải lấy cùng phạm vi và snapshot để tránh công bố một khả dụng giả.
5. Cùng yêu cầu có thể được gửi với mã sự kiện khác. Không ràng buộc `business_request_id` thì mỗi thông điệp mới có thể tạo thêm cam kết dù chỉ có một nhu cầu nghiệp vụ.
6. Đây là thay đổi định danh hoặc nội dung có phiên bản, không phải sự kiện số dư. Cần giữ lịch sử liên kết; nếu có tác động số dư riêng thì phải có một sự kiện đúng quyền, không suy ra từ thay đổi hồ sơ/kết quả.
7. Không. Quyền dữ liệu chỉ áp dụng trên hành động và phạm vi được cấp; quyền hủy cam kết không bao gồm quyết định mở khóa, còn quyền xem tiến độ không cho phép đọc mọi nội dung cá nhân.

</details>

## Checklist nghiệm thu

- [ ] Đã ghi đủ `ledger_id`, `synthetic_sku_id`, `unit_code`, phiên bản và thời điểm snapshot cho mọi bộ số so sánh.
- [ ] Đã định nghĩa `T` là tổng trên sổ, không gắn nhãn như bằng chứng kiểm chứng vật lý.
- [ ] Đã kiểm tra phần giao `I` và công thức `A = T - R - L + I`; không mặc định `I = 0` khi thiếu dữ liệu.
- [ ] Bốn nhóm `F/H/K/I` không âm, cộng đúng bằng `T`; `I <= min(R,L)` và `R + L - I <= T`.
- [ ] Đã kiểm thử hủy cam kết có phần còn khóa, bảo đảm `R` giảm nhưng `A` chỉ tăng theo phần `H`.
- [ ] Đã kiểm thử mở khóa trên phần đang giữ chỗ, bảo đảm `R` và `A` không đổi.
- [ ] Đã kiểm thử xung đột phiên bản và hai yêu cầu cạnh tranh; không có thay đổi dở dang hoặc tự ép số âm về 0.
- [ ] Đã kiểm thử gửi lại cùng sự kiện, cùng mã khác nội dung và cùng yêu cầu nghiệp vụ dưới mã sự kiện mới; không tạo cam kết lặp.
- [ ] Đã tách trạng thái dịch vụ, cam kết và tiền; phân biệt phải hoàn, đã hoàn và hủy phải thu theo từng bên.
- [ ] Đã kiểm tra quyền đọc/ghi trên đúng phạm vi, nhật ký tối thiểu và liên kết phiên bản; không lộ nội dung hồ sơ hay sửa xóa lịch sử.
- [ ] Mọi mã, đơn vị và số liệu đều giả lập; quyết định khóa/mở khóa vẫn là đầu vào opaque, không có hướng dẫn xử lý hàng hóa thật hoặc nội dung lâm sàng.

## 12. Chốt lại mô hình

Một báo cáo đáng tin không chỉ đưa ra “còn bao nhiêu”, mà còn trả lời **còn theo định nghĩa nào, trong phạm vi nào, tại phiên bản nào, và truy về sự kiện nào**.

Trong mô hình của bài:

- `T` là tổng số dư ghi nhận, không phải lời khẳng định về kiểm chứng vật lý.
- `R` và `L` là hai chiều có thể giao nhau; `I` giúp tránh đếm trùng.
- `A = T - R - L + I`, với mọi thành phần thuộc cùng snapshot.
- Hủy giữ chỗ không tự mở khóa; mở khóa không tự hủy giữ chỗ.
- Hồ sơ, lịch hẹn, lượt khám, yêu cầu dịch vụ, kết quả, cam kết số dư và trách nhiệm tiền là các đối tượng liên quan nhưng không đồng nhất.
- Chỉ sự kiện dữ liệu đúng quyền, đúng phạm vi và được chấp nhận mới làm thay đổi số dư; việc đổi trạng thái ở một sổ khác không thay thế bằng chứng đó.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để đối chiếu khái niệm báo cáo và trạng thái dữ liệu. Công thức có phần giao cùng bảng chuyển nhóm trong bài là mô hình minh họa được định nghĩa tại đây, không phải quy tắc bắt buộc của FHIR hay công thức có thể sao chép nguyên trạng từ một sản phẩm khác. Chỉ đọc phần định nghĩa số dư và báo cáo được nêu; không dùng tài liệu này làm hướng dẫn thao tác với thuốc hoặc hàng hóa thật.

1. [Microsoft Learn — Inventory on-hand list](https://learn.microsoft.com/en-us/dynamics365/supply-chain/inventory/inventory-on-hand-list): Tra cứu định nghĩa số ghi nhận, số đã giữ chỗ, số khả dụng và ảnh hưởng của phạm vi tổng hợp. Nguồn minh họa vì sao phải kiểm tra định nghĩa cột; các đại lượng trong sản phẩm không mặc nhiên đồng nhất với `T/R/L/I/A` của bài.
2. [Microsoft Learn — Inventory statuses](https://learn.microsoft.com/en-us/dynamics365/supply-chain/inventory/inventory-statuses): Tra cứu sự phân biệt giữa trạng thái khả dụng/không khả dụng và tổng số vẫn được ghi nhận. Bài chỉ dùng ý nghĩa trạng thái dữ liệu, không lấy căn cứ hoặc quy trình tạo, thay đổi cờ khóa từ nguồn này.
3. [HL7 FHIR R5 — InventoryReport, Detailed Descriptions](https://hl7.org/fhir/R5/inventoryreport-definitions.html): Tra cứu `countType` để phân biệt snapshot với chênh lệch, cùng `reportedDateTime`, `reportingPeriod`, `itemStatus` và `quantity` để mô tả báo cáo. Đây là tài nguyên mức Trial Use; nguồn không chuẩn hóa bốn số dư hoặc phần giao của mô hình bài học.
