# Tách phần hoàn cho người bệnh khỏi phần giảm đề nghị bên bảo hiểm chi trả

> **Trọng tâm bài học:** Tách khoản hoàn người bệnh, mức giảm đề nghị bên chi trả và điều chỉnh khoản phải thu đã xác nhận thành các đối tượng có số tiền, trạng thái và bằng chứng riêng. **Nguyên tắc cốt lõi:** Một quyết định hủy chỉ liên kết các nhánh; nó không biến phần bên chi trả thành tiền hoàn người bệnh và không biến đề nghị mới thành kết quả điều chỉnh đã được xác nhận.

## Mục tiêu học tập

- Phân biệt giá trị dòng bị hủy, giảm trách nhiệm người bệnh, số hoàn được duyệt và số hoàn thành công trong một ca giả lập.
- Tính số dư ứng viên hoàn và phần còn được khởi tạo theo đúng khoản thu, phê duyệt và số đang giữ chỗ.
- Đối chiếu đề nghị bên chi trả với kết quả xác nhận, số đã nhận, phần phải thu còn mở và phần nhận vượt mà không tự suy luận chính sách.
- Thiết kế hai nhánh trạng thái, liên kết phiên bản, quyền truy cập và cơ chế chống thực hiện lặp cho cùng sự kiện hủy.
- Viết tiêu chí nghiệm thu kiểm chứng được nhánh chờ xác minh, kết quả đến muộn và điều kiện đóng hồ sơ điều chỉnh.

## 1. Vì sao một lần hủy phải có hai nhánh tiền riêng?

Một dịch vụ đã thu tiền có thể đồng thời gắn với khoản người bệnh đã nộp và phần dự kiến do bên bảo hiểm chịu. Vì vậy, hủy một dịch vụ giá 900.000 đồng không đồng nghĩa với hoàn 900.000 đồng cho người bệnh. Có thể chỉ 300.000 đồng của dịch vụ đó được phân bổ cho người bệnh, còn 600.000 đồng thuộc phần đề nghị bên bảo hiểm chi trả.

Bài này thuộc quy trình **hủy và hoàn tiền trong vận hành cơ sở y tế**. Mục tiêu là thiết kế dữ liệu, trạng thái và đối chiếu để không trả nhầm phần của bên bảo hiểm cho người bệnh, không tiếp tục đề nghị thanh toán phần dịch vụ đã hủy, và không ghi giảm công nợ khi mới có một đề nghị điều chỉnh.

> **Phạm vi học tập:** Tất cả mã, số tiền, quyết định và trạng thái dưới đây là giả lập. Chính sách, kết quả phân bổ trách nhiệm và quyết định của bên bảo hiểm đều là đầu vào đã được người có thẩm quyền cung cấp cho tình huống, không phải thứ hệ thống tự suy luận. Bài không xác định quyền lợi, điều kiện được hưởng bảo hiểm, quy tắc kế toán, cách nộp hồ sơ bảo hiểm hoặc cách chuyển tiền; không đưa ra tư vấn tài chính, pháp lý hay hướng dẫn chẩn đoán, điều trị.

Kết thúc bài, người học cần phân biệt được ba con số có thể khác nhau tại cùng một thời điểm:

1. Số còn được phép hoàn cho người bệnh.
2. Số đề nghị bên bảo hiểm chi trả sau điều chỉnh.
3. Số phải thu bên bảo hiểm còn lại, nếu đã có đầu vào xác nhận khoản phải thu và điều chỉnh tương ứng.

## 2. Xác định đúng đối tượng bị hủy

Không dùng một cờ `cancelled` chung để suy ra tất cả thay đổi tài chính. Cần nối được sự kiện hủy với đúng đối tượng nghiệp vụ.

| Đối tượng | Vai trò trong bài | Không được suy diễn |
|---|---|---|
| Hồ sơ người bệnh | Định danh người liên quan, ví dụ `PAT-SIM-201` | Hoàn một khoản không phải xóa hay gộp hồ sơ |
| Lịch hẹn | Sắp xếp thời gian, ví dụ `APT-SIM-201` | Hủy một dòng dịch vụ không mặc nhiên hủy lịch hẹn |
| Lượt khám | Gom các hoạt động của một lần phục vụ, ví dụ `ENC-SIM-201` | Một dòng bị hủy không có nghĩa cả lượt bị hủy |
| Chỉ định/dòng dịch vụ | Đơn vị được quyết định hủy, ví dụ `ORD-SIM-02` | Không hủy các dòng khác chỉ vì cùng lượt |
| Kết quả | Đối tượng có vòng đời và phiên bản riêng | Không xóa kết quả để làm cho tiền khớp |
| Dòng phân bổ tiền | Gắn một phần giá trị với người bệnh hoặc bên chi trả | Không cộng mọi phần rồi gọi là tiền người bệnh |
| Chứng từ thu, yêu cầu hoàn, điều chỉnh đề nghị | Bằng chứng cho từng nhánh xử lý tiền | Một chứng từ không thay thế tất cả các nhánh |

Trong tình huống chính, `ORD-SIM-02` đã có quyết định hủy nghiệp vụ hợp lệ, chưa có kết quả gắn với dòng này. Nếu một hệ thống thực tế có kết quả liên quan, nó phải nhận quyết định xử lý nghiệp vụ phù hợp trước; bài không chỉ ra khi nào nên hủy dịch vụ về mặt chuyên môn.

## 3. Các khái niệm phải đặt tên riêng

### 3.1. Trách nhiệm được phân bổ và tiền đã thu là hai dữ kiện

**Trách nhiệm người bệnh** là phần giá trị được giao cho người bệnh trong một phiên bản phân bổ đã được duyệt. **Tiền người bệnh đã thu** là các khoản thu thành công đã có bằng chứng. Hai giá trị không nhất thiết bằng nhau.

Một phần trách nhiệm bị giảm chưa chắc tạo ra khoản hoàn. Nếu người bệnh chưa nộp tiền, có thể chỉ cần giảm số còn phải thu. Ngược lại, hoàn tiền không thể chỉ dựa trên giá dịch vụ mà phải xét khoản thu liên quan, các lần hoàn trước và đầu vào cho phép hoàn.

### 3.2. Đề nghị bên bảo hiểm chi trả không tự động là khoản phải thu

Trong mô hình của bài:

- `payerRequestedAmount`: số đang đề nghị bên bảo hiểm chi trả theo phiên bản đề nghị.
- `payerConfirmedAmount`: giá trị đã được xác nhận trong đầu vào có thẩm quyền của ca giả lập.
- `payerReceivedAmount`: số đã nhận từ bên chi trả theo dữ liệu thu đã xác nhận.
- `payerOpenReceivable`: phần phải thu còn lại trong mô hình vận hành, chỉ tính khi đủ đầu vào xác nhận.

Đổi đề nghị từ 1.600.000 xuống 1.000.000 đồng không chứng minh rằng bên chi trả đã đồng ý giảm 600.000 đồng trong dữ liệu công nợ. Hai thay đổi có thể diễn ra ở hai mốc khác nhau.

Tên trường và trạng thái trong bài chỉ phục vụ thiết kế phần mềm. Chúng không quy định thời điểm ghi nhận kế toán, không xác lập quyền đòi tiền và không thay thế chính sách của đơn vị.

### 3.3. Bốn số không được nhập chung

| Chỉ số | Câu hỏi nó trả lời | Có làm tiền thực nhận giảm ngay không? |
|---|---|---|
| Giá trị dịch vụ bị hủy | Bao nhiêu giá trị dịch vụ không còn hiệu lực theo quyết định hủy? | Không |
| Khoản hoàn được duyệt cho người bệnh | Bao nhiêu tiền được phép hoàn theo đầu vào phê duyệt? | Chưa, phải có kết quả hoàn thành công |
| Mức giảm đề nghị bên bảo hiểm chi trả | Phiên bản đề nghị mới giảm bao nhiêu? | Không |
| Mức điều chỉnh khoản phải thu đã xác nhận | Dữ liệu phải thu thay đổi bao nhiêu theo kết quả xác nhận? | Không nhất thiết; đây không phải khoản hoàn người bệnh |

## 4. Sản phẩm mẫu: hủy một dòng trong lượt đã thu tiền

### 4.1. Bộ dữ kiện đầu vào

Các mã chỉ là mã mô phỏng. Đơn vị tiền: VND, số nguyên. Tình huống không có phí hủy, khấu trừ hay làm tròn bổ sung; đây là dữ kiện riêng của bài, không phải một quy tắc áp dụng chung.

- Hồ sơ: `PAT-SIM-201`.
- Lịch hẹn: `APT-SIM-201`.
- Lượt: `ENC-SIM-201`.
- Bên chi trả giả lập: `PAYER-SIM-A`.
- Phân bổ trước hủy: `ALLOC-SIM-07`.
- Quyết định hủy: `CXL-SIM-09`, chỉ áp dụng cho `ORD-SIM-02`.
- Phân bổ sau hủy đã được duyệt: `ALLOC-SIM-08`.
- Chứng từ thu người bệnh: `RCPT-SIM-11`, số đã thu thành công 800.000, chưa có lần hoàn trước.
- Đầu vào cho phép hoàn: `REFUND-AUTH-SIM-03`, cho phép hoàn 300.000 cho đúng khoản thu và đúng người liên quan của ca.
- Đề nghị bên chi trả: `REQ-SIM-04` trước điều chỉnh và `REQ-SIM-05` sau điều chỉnh. Đây chỉ là hai phiên bản lưu trong mô phỏng, không có việc nộp hồ sơ ra ngoài.

| Dòng dịch vụ | Giá trị trước hủy | Phần người bệnh trước hủy | Phần bên chi trả trước hủy | Quyết định |
|---|---:|---:|---:|---|
| `ORD-SIM-01` | 1.200.000 | 400.000 | 800.000 | Giữ nguyên |
| `ORD-SIM-02` | 900.000 | 300.000 | 600.000 | Hủy toàn bộ dòng |
| `ORD-SIM-03` | 300.000 | 100.000 | 200.000 | Giữ nguyên |
| **Tổng** | **2.400.000** | **800.000** | **1.600.000** | |

Phân bổ sau hủy do đầu vào `ALLOC-SIM-08` cung cấp:

| Dòng dịch vụ | Giá trị còn hiệu lực | Phần người bệnh | Phần bên chi trả |
|---|---:|---:|---:|
| `ORD-SIM-01` | 1.200.000 | 400.000 | 800.000 |
| `ORD-SIM-02` | 0 | 0 | 0 |
| `ORD-SIM-03` | 300.000 | 100.000 | 200.000 |
| **Tổng** | **1.500.000** | **500.000** | **1.000.000** |

Hai bảng là dữ liệu được cấp sẵn. Không lấy một tỷ lệ bảo hiểm tự nghĩ ra để tính lại chúng. Nếu thiếu bảng phân bổ hợp lệ sau hủy, hệ thống phải đánh dấu chờ đầu vào, không tự chuyển toàn bộ giá trị hủy thành tiền hoàn.

### 4.2. Tách biến động theo bên chịu tiền

```text
Giá trị hủy                         = 2.400.000 - 1.500.000 = 900.000
Giảm phần trách nhiệm người bệnh    =   800.000 -   500.000 = 300.000
Giảm phần đề nghị bên chi trả       = 1.600.000 - 1.000.000 = 600.000

Đối chiếu biến động của ca:
900.000 = 300.000 + 600.000
```

Đây là kiểm tra tính nhất quán của **bộ số được duyệt trong ca**, không phải công thức xác định quyền lợi.

Ở nhánh người bệnh, thu thành công 800.000 và trách nhiệm mới 500.000 tạo ra số dư ứng viên hoàn 300.000. Vì ca còn có đầu vào cho phép hoàn đúng 300.000, yêu cầu hoàn có thể được chuẩn bị theo đầu vào đó.

Ở nhánh bên chi trả, phiên bản đề nghị mới là 1.000.000. Giảm đề nghị 600.000 không phải là một khoản chi 600.000 cho người bệnh. Nếu một giao diện chỉ hiển thị “Tổng hoàn: 900.000”, giao diện đó đang làm mất khác biệt quan trọng nhất của nghiệp vụ.

### 4.3. Đầu ra đầu-cuối và quyết định thiết kế

Sản phẩm mẫu là **hồ sơ điều chỉnh `ADJ-SIM-09`**, kèm bảng diễn tiến và tiêu chí nghiệm thu dưới đây. Phần 5–8 triển khai phép tính, luồng và bản ghi đầu ra của chính hồ sơ này. Mọi “kết quả thành công” trong sản phẩm là dữ liệu mô phỏng được cấp; người học không thực hiện thanh toán hay gửi đề nghị ra ngoài.

| Bước mô phỏng | Đầu vào/bằng chứng | Đầu ra cần lưu hoặc hiển thị |
|---|---|---|
| 1. Tiếp nhận hủy | `CXL-SIM-09`, `ORD-SIM-02`, `ALLOC-SIM-07` và `ALLOC-SIM-08` | Tạo một hồ sơ điều chỉnh, giữ hai phiên bản phân bổ và liên kết đúng dòng; giá trị hủy 900.000 |
| 2. Chuẩn bị hai nhánh | Khoản thu 800.000; trách nhiệm mới 500.000; `REFUND-AUTH-SIM-03`; đề nghị cũ 1.600.000 | Nhánh người bệnh được phép hoàn 300.000; nhánh đề nghị tạo `REQ-SIM-05` trị giá 1.000.000, mức giảm 600.000 |
| 3. Nhận kết quả hoàn giả lập | Tác vụ `REF-SIM-09`, bằng chứng `REF-OUTCOME-SIM-09` xác nhận hoàn thành 300.000 | `refundStatus=COMPLETED`, đã hoàn 300.000, giữ chỗ 0; tiền người bệnh còn giữ ròng 500.000 |
| 4. Đối chiếu trong lúc chờ | Mới có `PAYER-OUTCOME-SIM-08`, đã nhận bên chi trả 0 | Đề nghị hiện hành 1.000.000 nhưng phải thu theo đầu vào cũ vẫn 1.600.000; điều chỉnh giảm 600.000 đang chờ; hồ sơ tổng chưa đóng |
| 5. Nhận kết quả điều chỉnh giả lập | `PAYER-OUTCOME-SIM-09` khớp `REQ-SIM-05`, xác nhận giá trị mới 1.000.000 | `adjustmentStatus=CONFIRMED`, phải thu còn mở 1.000.000, nhận vượt 0; đóng hồ sơ điều chỉnh khi không còn ngoại lệ bắt buộc |

Ba quyết định thiết kế cần giải thích được khi bàn giao:

1. **Tách đối tượng hoàn và đối tượng đề nghị:** mỗi nhánh có mã tác vụ và số tiền riêng để việc thử lại nhánh bên chi trả không khởi tạo lại khoản hoàn 300.000 đã xong.
2. **Tách đề nghị khỏi kết quả xác nhận:** lưu cả `REQ-SIM-05` và đầu vào kết quả tương ứng để màn hình không trình bày số mong muốn như khoản phải thu đã được xác nhận. Bài coi quyết định chính sách là đầu vào, không thiết kế bộ máy quyết định quyền lợi.
3. **Giữ phiên bản và bằng chứng theo phạm vi:** liên kết dòng, khoản thu, phê duyệt, bên chi trả và phiên bản trước/sau để giải thích được từng biến động. Không lấy kết quả cho phiên bản cũ ghi đè bản hiện hành.

Tiêu chí nghiệm thu có thể dùng trực tiếp cho kiểm thử bằng dữ liệu giả lập:

| Mã | Given — dữ kiện đã có | When — sự kiện mô phỏng | Then — kết quả quan sát được |
|---|---|---|---|
| AC-01 | Đúng quyết định hủy và hai phân bổ đã duyệt | Tạo hồ sơ điều chỉnh lần đầu | Chỉ tạo một hồ sơ với hai nhánh: hoàn được duyệt 300.000 và đề nghị giảm 600.000; không tạo hoàn 900.000 |
| AC-02 | Yêu cầu hoàn 300.000 đang giữ chỗ, chưa rõ kết quả | Nhận lại thao tác tạo hoàn cùng phạm vi | Trả về tác vụ đang có; không giữ chỗ thêm, không tăng số hoàn thành công |
| AC-03 | Hoàn người bệnh đã xong; chưa nhận kết quả mới bên chi trả | Mở bảng đối chiếu | Hiện riêng đề nghị 1.000.000, phải thu theo đầu vào cũ 1.600.000 và điều chỉnh chờ 600.000; hồ sơ tổng còn mở |
| AC-04 | Đã có `REQ-SIM-05`, đầu vào thu bên chi trả bằng 0 | Nhận `PAYER-OUTCOME-SIM-09` đúng phiên bản | Ghi phải thu còn mở 1.000.000; không ghi thêm tiền hoàn người bệnh; giữ lịch sử 1.600.000 trước điều chỉnh |
| AC-05 | Đã áp dụng kết quả mới cho `REQ-SIM-05` | Nhận muộn kết quả tham chiếu `REQ-SIM-04` | Lưu bằng chứng đến muộn vào lịch sử, không ghi đè kết quả hiện hành; chuyển đối chiếu nếu có mâu thuẫn |

**Nhánh biên độc lập:** thay đầu vào đã nhận bên chi trả từ 0 thành 1.100.000 như phần 6.4. Sau xác nhận giá trị mới 1.000.000, đầu ra là phải thu còn mở 0 và nhận vượt 100.000 gắn đúng bên chi trả; hồ sơ còn ngoại lệ chờ hướng xử lý được duyệt. Khoản hoàn người bệnh vẫn 300.000, không tăng lên 400.000. Nhánh này không cộng với số đã nhận bằng 0 của ca chính.

## 5. Xử lý nhánh hoàn cho người bệnh

### 5.1. Tính số dư ứng viên, rồi kiểm tra phê duyệt

Các số dưới đây chỉ áp dụng khi dữ liệu thu và phân bổ cùng phạm vi `ENC-SIM-201` và không có khoản tiền chưa phân bổ.

```text
Tiền ròng người bệnh trước lần hoàn mới
  = Tổng thu thành công liên quan - Tổng hoàn thành công trước đó

Ứng viên hoàn
  = max(0, Tiền ròng người bệnh trước lần hoàn mới
           - Trách nhiệm người bệnh sau hủy)
```

Với ca chính: `max(0, 800.000 - 500.000) = 300.000`.

Ứng viên hoàn không phải một lệnh chi tự động. Hệ thống còn phải kiểm tra:

- Có đầu vào cho phép hoàn, khớp phiên bản phân bổ và khoản thu không?
- Đã có yêu cầu hoàn khác giữ chỗ cho cùng phần tiền chưa?
- Khoản thu đã thành công hay mới chỉ là yêu cầu thu?
- Yêu cầu trước đang chờ xác minh, thất bại đã được xác nhận hay đã hoàn tất?
- Người nhận trong dữ liệu được duyệt có khớp đối tượng của khoản hoàn không?

Ví dụ, nếu 300.000 đã nằm trong một yêu cầu đang xử lý, **không tạo thêm** yêu cầu 300.000 chỉ vì màn hình chưa hiện hoàn thành. Giữ chỗ đang hoạt động phải được tính vào phần còn được phép khởi tạo.

```text
Phần còn được khởi tạo theo phê duyệt
  = max(0, Số được phép hoàn
           - Số đã hoàn thành công thuộc phê duyệt
           - Số đang giữ chỗ trong yêu cầu còn hiệu lực)
```

Nếu các kiểm tra không thống nhất, chuyển sang chờ xác minh thay vì dùng giá trị nhỏ nhất một cách im lặng để che dữ liệu sai.

### 5.2. Vòng đời yêu cầu hoàn tách khỏi vòng đời hủy

Một mô hình trạng thái có thể dùng trong bài:

```mermaid
stateDiagram-v2
    [*] --> WAITING_AUTHORIZATION
    WAITING_AUTHORIZATION --> AUTHORIZED: Đủ đầu vào phê duyệt
    AUTHORIZED --> PROCESSING: Ghi tác vụ và giữ chỗ
    PROCESSING --> COMPLETED: Có kết quả thành công
    PROCESSING --> VERIFICATION_REQUIRED: Chưa xác định kết quả
    VERIFICATION_REQUIRED --> COMPLETED: Xác minh thành công
    VERIFICATION_REQUIRED --> FAILED_CONFIRMED: Xác minh thất bại
```

- `AUTHORIZED` không có nghĩa tiền đã được hoàn.
- `PROCESSING` hoặc `VERIFICATION_REQUIRED` không được coi là “chưa làm gì” để tạo một lần hoàn mới.
- `COMPLETED` cần bằng chứng kết quả hoàn, số tiền và định danh tác vụ liên quan trong hệ thống mô phỏng.
- `FAILED_CONFIRMED` chỉ được dùng khi có kết quả xác nhận thất bại; hết thời gian chờ không tự chứng minh thất bại.

Bài không mô tả phương thức thanh toán hay thao tác ngân hàng. Tác vụ bên ngoài, nếu có trong hệ thống triển khai, phải tuân theo quy trình và phân quyền đã được đơn vị cho phép.

### 5.3. Sau khi hoàn thành công

```text
Tiền người bệnh còn giữ ròng = 800.000 - 300.000 = 500.000
Trách nhiệm người bệnh mới  = 500.000
Chênh lệch của ca           = 0
```

Chỉ lúc này nhánh người bệnh mới được ghi là hoàn xong. Việc nhánh bên chi trả còn chờ kết quả không làm thay đổi số 300.000 đã được phê duyệt trong ca này. Đây là sự độc lập do dữ kiện của ca cho phép, không phải quy tắc chung cho mọi cơ sở.

## 6. Xử lý nhánh giảm đề nghị và điều chỉnh phải thu bên chi trả

### 6.1. Tạo phiên bản đề nghị mới, giữ phiên bản cũ

`REQ-SIM-04` chứa giá trị 1.600.000. Sau khi nhận quyết định hủy và phân bổ mới, tạo `REQ-SIM-05` có giá trị 1.000.000, liên kết:

- phiên bản tiền nhiệm `REQ-SIM-04`;
- quyết định hủy `CXL-SIM-09`;
- dòng bị hủy `ORD-SIM-02`;
- phân bổ mới `ALLOC-SIM-08`;
- mức giảm đề nghị 600.000;
- người lập, người duyệt và thời điểm xử lý.

Không sửa đè bản cũ thành 1.000.000 rồi mất dấu nó từng chứa 1.600.000. Không tạo một đề nghị mới không liên quan rồi để cả hai cùng được hiểu là đang có hiệu lực.

### 6.2. Nếu mới chỉ có đề nghị, chưa có xác nhận khoản phải thu

Hiển thị riêng:

```text
Đề nghị trước điều chỉnh:          1.600.000
Đề nghị hiện hành sau điều chỉnh:  1.000.000
Mức giảm đề nghị:                    600.000
Khoản phải thu đã xác nhận:        Chưa có đầu vào xác nhận
```

Không hiển thị “phải thu còn 1.000.000” chỉ từ các dữ kiện này. Cũng không coi phần chưa xác nhận là đã bị từ chối hay tự chuyển nó sang người bệnh.

### 6.3. Nếu đã có xác nhận khoản phải thu trước hủy

Để kiểm chứng phần phải thu, ca chính có thêm hai đầu vào giả lập được cấp sẵn:

| Đầu vào | Nội dung được xác nhận cho mô phỏng |
|---|---|
| `PAYER-OUTCOME-SIM-08` | Giá trị trước hủy đã xác nhận: 1.600.000; đã nhận từ bên chi trả: 0 |
| `PAYER-OUTCOME-SIM-09` | Chấp nhận điều chỉnh giảm đúng 600.000 gắn với `REQ-SIM-05`; giá trị sau điều chỉnh: 1.000.000 |

Hai đầu vào là kết quả có thẩm quyền của tình huống. Người học không cần và không được suy luận chính sách khiến bên chi trả đi đến kết quả đó.

Trước khi nhận `PAYER-OUTCOME-SIM-09`, hệ thống có thể đồng thời có:

- Đề nghị hiện hành 1.000.000.
- Giá trị phải thu đang căn cứ vào đầu vào cũ 1.600.000.
- Điều chỉnh giảm 600.000 đang chờ kết quả.

Đây là chênh lệch có trạng thái chờ xử lý, không phải lý do xóa dữ liệu cũ cho bằng đề nghị mới. Sau khi có đầu vào mới phù hợp, mô hình tính được:

```text
Giá trị bên chi trả đã xác nhận sau điều chỉnh = 1.000.000
Đã nhận từ bên chi trả                         =         0
Phải thu còn mở trong mô hình                  = 1.000.000
```

Số phải thu giảm 600.000, nhưng dòng tiền hoàn cho người bệnh vẫn chỉ là 300.000. Đừng tạo thêm một “phiếu hoàn 600.000 cho người bệnh” từ sự kiện giảm phải thu.

### 6.4. Nhánh độc lập: bên chi trả đã chuyển một phần tiền

Nhánh sau **thay thế**, không cộng thêm vào ca chính. Giữ nguyên phân bổ và kết quả điều chỉnh, nhưng đầu vào thu bên chi trả xác nhận đã nhận 1.100.000.

Trước hủy:

```text
Giá trị đã xác nhận = 1.600.000
Đã nhận            = 1.100.000
Phải thu còn mở    =   500.000
```

Sau khi đầu vào mới xác nhận giá trị còn 1.000.000:

```text
Chênh lệch có dấu        = 1.000.000 - 1.100.000 = -100.000
Phải thu còn mở          = max(0, Chênh lệch)     =        0
Nhận vượt cần xử lý riêng = max(0, -Chênh lệch)   =  100.000
```

Vì vậy, mức điều chỉnh 600.000 gồm 500.000 làm hết phần còn phải thu và 100.000 trở thành chênh lệch nhận vượt cần một hướng xử lý được duyệt riêng đối với **bên chi trả**. Không ghi số phải thu còn mở âm 100.000 rồi trình bày nó như một khoản nợ thông thường; cũng không che mất số nhận vượt bằng cách chỉ ép số phải thu về 0.

Bài không quyết định số nhận vượt phải được hoàn, bù trừ hay xử lý bằng phương án nào. Hệ thống chỉ giữ chênh lệch và chờ chỉ dẫn có thẩm quyền. Số đó không được nhập vào khoản hoàn người bệnh. Trong nhánh độc lập này, khoản hoàn người bệnh vẫn là 300.000 theo đầu vào đã duyệt.

## 7. Luồng phối hợp và điểm chốt dữ liệu

```mermaid
flowchart TD
    A[Nhận quyết định hủy đúng dòng dịch vụ] --> B[Kiểm tra phạm vi và phiên bản phân bổ đã duyệt]
    B --> C[Tạo hồ sơ điều chỉnh có liên kết nguồn]
    C --> D[Nhánh người bệnh]
    C --> E[Nhánh bên chi trả]
    D --> F[Đối chiếu tiền thu và đầu vào cho phép hoàn]
    F --> G[Giữ chỗ yêu cầu hoàn và theo dõi kết quả]
    G --> H[Ghi số hoàn thành công hoặc trạng thái chờ xác minh]
    E --> I[Tạo phiên bản đề nghị giảm]
    I --> J{Có kết quả xác nhận điều chỉnh phù hợp?}
    J -->|Chưa| K[Giữ chờ kết quả và không tự giảm phải thu]
    J -->|Có| L[Đối chiếu giá trị xác nhận với số đã nhận]
    L --> M[Tách phải thu còn mở và chênh lệch nhận vượt nếu có]
    H --> N[Đối chiếu hồ sơ theo từng nhánh]
    K --> N
    M --> N
```

Không cần biến hai nhánh thành một giao dịch kéo dài cho đến khi mọi bên phản hồi. Điều quan trọng là tạo được một hồ sơ điều chỉnh nhất quán, mỗi tác vụ có mã riêng, và biết nhánh nào đã xong, nhánh nào còn chờ.

Trong phạm vi lưu trữ nội bộ của bài, việc ghi quyết định hủy, phiên bản phân bổ được chọn và liên kết hai nhánh phải tránh trạng thái ghi dở không truy được nguồn. Không tuyên bố giao dịch nội bộ có thể bảo đảm nguyên tử với một kết quả bên ngoài.

### Các mốc kiểm soát của ca chính

| Mốc | Hoàn người bệnh | Đề nghị bên chi trả | Phải thu bên chi trả | Hồ sơ tổng |
|---|---|---:|---:|---|
| Trước hủy | Chưa phát sinh | 1.600.000 | 1.600.000 theo đầu vào cũ, đã nhận 0 | Chưa có điều chỉnh |
| Có phân bổ sau hủy | Chờ/đã được phép hoàn 300.000 theo đầu vào | Chuẩn bị phiên bản 1.000.000 | Chưa tự đổi | Đang xử lý |
| Người bệnh hoàn xong, bên chi trả chưa xác nhận điều chỉnh | Hoàn thành 300.000 | 1.000.000 trong phiên bản mới | Vẫn 1.600.000 theo đầu vào cũ; 600.000 đang chờ điều chỉnh | Không được ghi đóng toàn bộ |
| Nhận kết quả điều chỉnh hợp lệ | Hoàn thành 300.000 | 1.000.000 | 1.000.000 | Có thể đóng hồ sơ điều chỉnh nếu các kiểm tra khác đều đạt |

“Đóng hồ sơ điều chỉnh” không có nghĩa bên chi trả đã thanh toán 1.000.000 còn lại. Khoản phải thu tiếp tục thuộc quy trình theo dõi riêng.

## 8. Dữ liệu tối thiểu để tránh trộn nhánh

### 8.1. Một hồ sơ điều chỉnh, các đối tượng con riêng

| Nhóm dữ liệu | Trường gợi ý | Ý nghĩa |
|---|---|---|
| Liên kết hủy | `cancellationId`, `encounterId`, `orderLineId` | Chỉ rõ sự kiện và dòng bị tác động |
| Phân bổ | `allocationBeforeId`, `allocationAfterId`, `currency` | Giữ hai phiên bản cùng đơn vị tiền |
| Nhánh người bệnh | `refundRequestId`, `receiptId`, `refundAuthorizationId`, `authorizedAmount`, `completedAmount`, `reservedAmount`, `refundStatus` | Phân biệt phê duyệt, giữ chỗ và kết quả hoàn |
| Nhánh đề nghị | `payerId`, `requestBeforeId`, `requestAfterId`, `requestReductionAmount`, `requestStatus` | Biết phiên bản đang dùng và mức đề nghị giảm |
| Nhánh phải thu | `payerOutcomeId`, `confirmedAfterAmount`, `receivedAmount`, `openReceivable`, `excessReceivedAmount`, `adjustmentStatus` | Chỉ tính theo đầu vào xác nhận đúng phạm vi |
| Kiểm soát | `correlationId`, `idempotencyKey`, `version`, `actor`, `approvedBy`, `recordedAt` | Liên kết, chống thực hiện lặp và truy vết |

Không bắt buộc gom các trường vào một bảng vật lý. Thiết kế phải giữ được quan hệ, phạm vi tính toán và nguồn chứng minh của từng số.

Ví dụ dữ liệu **sau khi cả hai nhánh điều chỉnh của ca chính đã xử lý xong**, đơn vị VND:

```json
{
  "caseId": "ADJ-SIM-09",
  "cancellationId": "CXL-SIM-09",
  "orderLineId": "ORD-SIM-02",
  "allocationBeforeId": "ALLOC-SIM-07",
  "allocationAfterId": "ALLOC-SIM-08",
  "currency": "VND",
  "patient": {
    "receiptId": "RCPT-SIM-11",
    "authorizationId": "REFUND-AUTH-SIM-03",
    "refundRequestId": "REF-SIM-09",
    "refundOutcomeId": "REF-OUTCOME-SIM-09",
    "refundAuthorizedAmount": 300000,
    "refundCompletedAmount": 300000,
    "refundReservedAmount": 0,
    "refundStatus": "COMPLETED"
  },
  "payer": {
    "payerId": "PAYER-SIM-A",
    "requestBeforeId": "REQ-SIM-04",
    "requestAfterId": "REQ-SIM-05",
    "requestBeforeAmount": 1600000,
    "requestAfterAmount": 1000000,
    "requestReductionAmount": 600000,
    "outcomeId": "PAYER-OUTCOME-SIM-09",
    "confirmedAfterAmount": 1000000,
    "receivedAmount": 0,
    "openReceivable": 1000000,
    "excessReceivedAmount": 0,
    "adjustmentStatus": "CONFIRMED"
  }
}
```

Không đặt một trường `refundAmount: 900000` ở cấp hồ sơ rồi dùng nó cho cả hai đối tượng con. Nếu cần chỉ số tổng, đặt tên rõ là `cancelledServiceValue`, không gọi là số đã hoàn.

### 8.2. Phiên bản và chống thực hiện lặp

- Yêu cầu hủy lặp lại phải tìm được `CXL-SIM-09` đã có thay vì tạo một lần giảm nữa.
- Mã chống lặp cho hoàn người bệnh phải khác mã cho điều chỉnh đề nghị bên chi trả. Hai nhánh cần có thể thử lại độc lập mà không nhân đôi nhánh đã xong.
- Kết quả đến muộn phải đối chiếu phiên bản. Một kết quả cho `REQ-SIM-04` không tự được xem là xác nhận cho `REQ-SIM-05`.
- Không dùng một mã chống lặp cũ để xử lý một quyết định điều chỉnh mới có số tiền khác. Quyết định mới cần phiên bản và quan hệ kế thừa rõ ràng.
- Khi kết quả trước chưa xác định, tra cứu và đối chiếu tác vụ đã có; không tạo tác vụ mới chỉ để “thử lại cho nhanh”.

### 8.3. Các điều kiện đối chiếu bắt buộc

Trong đúng bộ dữ kiện của ca:

1. Tổng phân bổ từng dòng bằng giá trị dòng cùng phiên bản.
2. Tổng giảm 900.000 bằng 300.000 phần người bệnh cộng 600.000 phần bên chi trả.
3. Tổng đã hoàn và đang giữ chỗ không vượt phần được phép hoàn tương ứng.
4. Kết quả hoàn thành công không vượt số thu ròng có thể đối chiếu của khoản thu liên quan.
5. Mỗi số phải thu hoặc nhận vượt đều truy được kết quả xác nhận và số đã nhận cùng phạm vi.
6. Mỗi phiên bản đề nghị có trạng thái hiệu lực rõ; không có hai phiên bản cùng được cộng vào số hiện hành.
7. Đóng hồ sơ điều chỉnh không làm biến mất khoản còn phải thu hay một ngoại lệ chưa được xử lý.

## 9. Quyền truy cập và chứng cứ xử lý

Tách quyền nhìn thấy số tiền, quyền đề nghị, quyền phê duyệt và quyền ghi nhận kết quả. Không mặc định nhân viên được xem lịch hẹn cũng được xem toàn bộ dữ liệu tài chính hoặc hồ sơ người bệnh.

| Vai trò giả lập | Quyền cần cho bài | Giới hạn |
|---|---|---|
| Bộ phận tiếp nhận/vận hành | Xem dòng dịch vụ và trạng thái hủy cần thiết | Không sửa số hoàn hay xác nhận thay bên chi trả |
| Người lập yêu cầu hoàn | Chuẩn bị yêu cầu gắn khoản thu, xem phân bổ và đầu vào cần thiết | Không tự cấp phê duyệt còn thiếu |
| Người duyệt hoàn | Duyệt trong phạm vi được phân quyền | Không sửa đè chứng từ thu hoặc kết quả bên chi trả |
| Bộ phận đối chiếu bên chi trả | Quản lý phiên bản đề nghị, nhận đầu vào kết quả và đối chiếu | Không chuyển phần bên chi trả thành hoàn người bệnh |
| Người kiểm tra | Đọc dữ liệu và lịch sử cần cho đối chiếu | Không sửa lịch sử để xóa sai lệch |

Mỗi sự kiện cần lưu mã đối tượng, phiên bản trước/sau, hành động, người thực hiện, căn cứ phê duyệt và định danh kết quả liên quan. Nhật ký cần đủ để trả lời: “Vì sao hoàn 300.000 mà không phải 900.000?” và “Vì sao có lúc đề nghị là 1.000.000 nhưng phải thu vẫn là 1.600.000?”.

Không đưa dữ liệu sức khỏe không cần thiết hoặc thông tin thanh toán nhạy cảm vào log. Màn hình của từng vai trò chỉ nên hiện phần dữ liệu cần cho nhiệm vụ đó. Ví dụ và bài tập chỉ dùng mã giả lập, không thay bằng dữ liệu người bệnh thật.

## 10. Ngoại lệ phải có cách thể hiện rõ

| Tình huống | Hành vi trong mô hình | Không được làm |
|---|---|---|
| Chưa có phân bổ sau hủy đã duyệt | Đánh dấu chờ phân bổ, giữ nguồn cũ để đối chiếu | Tự dùng tỷ lệ cũ hoặc mặc định toàn bộ là tiền người bệnh |
| Người bệnh chưa nộp phần được giảm | Đối chiếu giảm phần còn phải thu theo đầu vào, không tạo hoàn cho số chưa thu | Hoàn theo mức giảm trách nhiệm mà bỏ qua tiền thu |
| Hoàn người bệnh đang chờ xác minh | Giữ tác vụ và số giữ chỗ, truy vết kết quả | Tạo yêu cầu hoàn thứ hai |
| Bên chi trả chưa trả lời điều chỉnh | Đề nghị mới và điều chỉnh chờ được thể hiện riêng | Ghi kết quả như đã được chấp nhận |
| Kết quả bên chi trả không khớp đề nghị | Chuyển ngoại lệ đối chiếu, giữ nguyên bằng chứng và chờ đầu vào xử lý được duyệt | Tự ép số cho khớp hoặc tự tăng phần người bệnh |
| Đã nhận tiền bên chi trả vượt giá trị mới | Tách phần nhận vượt theo đúng bên và chờ hướng xử lý được duyệt | Cộng vào tiền hoàn người bệnh |
| Hai nhân viên thao tác cùng hồ sơ | Kiểm tra phiên bản và chống lặp trước khi ghi | Cả hai cùng tạo hoàn hoặc cùng giảm đề nghị một lần nữa |
| Có kết quả dịch vụ hoặc quyết định hủy bị sửa đổi | Yêu cầu quyết định nghiệp vụ phù hợp, tạo lịch sử điều chỉnh kế tiếp | Xóa kết quả hay sửa đè lịch sử để thuận tiện đối chiếu tiền |

Nếu bên chi trả từ chối mức giảm hoặc trả về một số khác, đây là kết quả cần xử lý trong quy trình được cho phép. Không thể chỉ từ việc đó kết luận người bệnh phải trả thêm, được hoàn thêm hay mất một quyền lợi. Mọi phân bổ trách nhiệm mới phải đến từ đầu vào có thẩm quyền, có phiên bản và được đối chiếu lại.

## Lỗi thường gặp và cách sửa

### Cộng hai biến động thành một khoản hoàn

**Sai:** Hủy 900.000, hệ thống tạo hoàn người bệnh 900.000 và đồng thời giảm đề nghị bên chi trả 600.000.

**Hậu quả trong ca:** Tổng tác động bị nhân đôi một phần; người bệnh được hoàn nhiều hơn số của mình trong dòng bị hủy.

**Sửa:** Lưu giảm trách nhiệm người bệnh 300.000 và giảm đề nghị 600.000 thành hai nhánh. Yêu cầu hoàn người bệnh còn phải đối chiếu khoản thu và phê duyệt.

### Giảm phải thu ngay khi lưu đề nghị điều chỉnh

**Sai:** Đề nghị mới có giá trị 1.000.000 nên hệ thống lập tức coi phải thu đã giảm 600.000 dù chưa có đầu vào kết quả phù hợp.

**Hậu quả:** Bảng đối chiếu mất khoản điều chỉnh đang chờ và báo thiếu 600.000 phải thu so với đầu vào xác nhận hiện có.

**Sửa:** Tách `requestStatus` và `adjustmentStatus`. Số đề nghị có thể đã đổi, số phải thu theo đầu vào xác nhận cũ vẫn còn, kèm điều chỉnh đang chờ.

### Đánh dấu “đã hoàn” khi yêu cầu vừa được duyệt

**Sai:** Phê duyệt 300.000 được hiển thị như hoàn thành công 300.000.

**Hậu quả:** Nhân viên tưởng người bệnh đã được hoàn trong khi tác vụ có thể chưa bắt đầu hoặc còn chờ xác minh; báo cáo số hoàn sai bằng chứng.

**Sửa:** Tách số được phép hoàn, số đang xử lý và số đã hoàn thành công. Báo cáo tiền chỉ dùng kết quả hoàn thành có bằng chứng.

### Chỉ có một trạng thái `DONE`

**Sai:** Người bệnh đã nhận khoản hoàn, nên toàn bộ hồ sơ điều chỉnh được đóng dù nhánh bên chi trả chưa đối chiếu.

**Hậu quả:** Điều chỉnh bên chi trả bị bỏ khỏi hàng đợi theo dõi; trường hợp nhận vượt hoặc phản hồi không khớp không còn người xử lý.

**Sửa:** Có trạng thái từng nhánh và trạng thái tổng. Trong ca chính, hồ sơ tổng chỉ được đóng khi các tác vụ điều chỉnh và ngoại lệ bắt buộc đều đã được xử lý; khoản còn phải thu không bị xem là đã thu.

### Sửa số lịch sử thay vì tạo phiên bản

**Sai:** Đổi 1.600.000 thành 1.000.000 ngay trên bản cũ làm mất nguồn gốc mức giảm.

**Hậu quả:** Không chứng minh được quyết định nào tạo chênh lệch 600.000; kết quả đến muộn dễ bị áp vào sai phiên bản và ghi giảm lần nữa.

**Sửa:** Tạo phiên bản mới, ghi chênh lệch và quan hệ kế thừa. Kết quả đến muộn được đối chiếu với đúng phiên bản mà nó tham chiếu.

## Bài thực hành

Các ca dưới đây tách biệt nhau, không cộng dồn với ca chính. Tất cả số tiền là VND. Chỉ sử dụng các đầu vào được cấp, không tự suy luận quy tắc bảo hiểm.

### Bài A: Giảm trách nhiệm nhưng chưa thu đủ

Đầu vào sau hủy đã duyệt: trách nhiệm người bệnh từ 600.000 xuống 400.000. Tiền đã thu thành công 350.000; chưa có hoàn, chưa có yêu cầu đang xử lý. Một bảng theo dõi cũ đề xuất “hoàn 200.000” vì thấy trách nhiệm giảm 200.000.

1. Số dư ứng viên hoàn là bao nhiêu?
2. Người bệnh còn thiếu bao nhiêu so với trách nhiệm mới trong mô hình?
3. Vì sao không thể dùng riêng mức giảm trách nhiệm làm số hoàn?

**Đầu ra:** Bảng ba dòng gồm ứng viên hoàn, phần còn thiếu và quyết định có/không tạo yêu cầu hoàn từ các đầu vào hiện có, kèm căn cứ cho từng dòng.

### Bài B: Yêu cầu hoàn đang xử lý

Đầu vào cho phép hoàn 120.000. Đã hoàn thành công 20.000 và còn một yêu cầu hợp lệ đang giữ chỗ 100.000. Một nhân viên mở lại màn hình và bấm tạo tiếp khoản hoàn 100.000.

1. Phần còn được khởi tạo theo phê duyệt là bao nhiêu?
2. Hệ thống nên đưa nhân viên tới đối tượng nào để kiểm tra tiến độ?
3. Nếu yêu cầu đang giữ chỗ hết thời gian chờ mà chưa rõ kết quả, có được tự giải phóng rồi tạo khoản mới không?

**Đầu ra:** Phép tính số còn được khởi tạo và mô tả phản hồi màn hình khi thao tác bị lặp, trong đó nêu trạng thái giữ chỗ cần bảo toàn.

### Bài C: Giảm đề nghị chưa có kết quả xác nhận

Đề nghị trước là 800.000, đề nghị mới sau hủy là 500.000. Đầu vào cũ xác nhận giá trị bên chi trả 800.000; đã nhận 100.000. Chưa có đầu vào chấp nhận điều chỉnh giảm 300.000.

1. Mức giảm đề nghị là bao nhiêu?
2. Phần còn phải thu theo đầu vào xác nhận hiện có là bao nhiêu?
3. Cần hiển thị điều gì để không làm người đọc tưởng điều chỉnh đã hoàn tất?

**Đầu ra:** Một dòng bảng đối chiếu có đủ đề nghị mới, mức giảm đề nghị, phải thu theo đầu vào xác nhận cũ, số đã nhận và trạng thái điều chỉnh chờ.

### Bài D: Nhận vượt từ bên chi trả

Trong một ca khác, đầu vào mới đã xác nhận giá trị bên chi trả còn 700.000; dữ liệu thu xác nhận đã nhận 750.000. Một khoản hoàn người bệnh 80.000 cũng đã được duyệt riêng, chưa thực hiện.

1. Phải thu còn mở và phần nhận vượt là bao nhiêu?
2. Có được đổi khoản hoàn người bệnh thành 130.000 không?
3. Còn thiếu đầu vào gì để xử lý phần nhận vượt?

**Đầu ra:** Bảng tách riêng nhánh người bệnh và bên chi trả, kèm một tiêu chí Given–When–Then chặn cộng phần nhận vượt vào hoàn người bệnh và nêu điều kiện chưa được đóng ngoại lệ.

<details>
<summary>Gợi ý tự đối chiếu bài thực hành</summary>

**Bài A:** Bảng đầu ra: ứng viên hoàn 0, phần còn thiếu 50.000, không tạo yêu cầu hoàn từ dữ kiện hiện có. Ứng viên hoàn bằng `max(0, 350.000 - 400.000) = 0`. Giảm trách nhiệm 200.000 không phải bằng chứng đã thu thừa 200.000; không có khoản tiền tương ứng để coi là số dư hoàn.

**Bài B:** Phần còn được khởi tạo bằng `120.000 - 20.000 - 100.000 = 0`. Màn hình chặn tạo thêm, dẫn đến yêu cầu đang xử lý và lịch sử của nó, giữ nguyên 100.000 đang giữ chỗ khi chưa xác định kết quả. Không tự coi hết thời gian chờ là thất bại; phải xác minh kết quả trước khi giải phóng giữ chỗ theo quy trình được phép.

**Bài C:** Dòng đối chiếu: đề nghị mới 500.000; giảm đề nghị 300.000; giá trị xác nhận cũ 800.000; đã nhận 100.000; phải thu còn mở 700.000; điều chỉnh chờ xác nhận. Theo đầu vào xác nhận hiện có, phần còn phải thu là `800.000 - 100.000 = 700.000`; không tự giảm xuống 400.000 khi chưa có đầu vào phù hợp.

**Bài D:** Phải thu còn mở bằng 0 và phần nhận vượt là 50.000. Không cộng 50.000 vào khoản hoàn người bệnh 80.000 vì khác bên và khác căn cứ. Cần hướng xử lý có thẩm quyền dành riêng cho phần nhận vượt của bên chi trả; bài không mặc định phương án hoàn hay bù trừ.

| Nhánh | Giá trị đầu ra | Trạng thái cần thể hiện |
|---|---:|---|
| Người bệnh | Hoàn được duyệt 80.000, chưa thực hiện | Chưa được báo hoàn thành |
| Bên chi trả | Phải thu còn mở 0; nhận vượt 50.000 | Ngoại lệ nhận vượt chờ hướng xử lý được duyệt |

Tiêu chí mẫu: **Given** hai khoản có căn cứ riêng như trên, **When** tổng hợp hồ sơ điều chỉnh, **Then** vẫn giữ hoàn người bệnh 80.000 và nhận vượt bên chi trả 50.000 riêng biệt; không hiển thị hoàn người bệnh 130.000 và không đóng ngoại lệ khi chưa có đầu vào xử lý được duyệt. Hai bên khác nhau nên không có căn cứ tự bù chéo.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một trường `refundAmount` duy nhất ở cấp hồ sơ không đủ mô tả một lần hủy có hai bên chịu tiền?
2. Quyết định cho phép hoàn khác bằng chứng hoàn thành công ở điểm nào khi đọc báo cáo?
3. Nếu mới chỉ có đề nghị bên chi trả mà chưa có đầu vào xác nhận khoản phải thu, nên biểu diễn số phải thu như thế nào?
4. Vì sao cần hai mã chống lặp riêng cho nhánh hoàn và nhánh đề nghị điều chỉnh?
5. Đóng hồ sơ điều chỉnh có chứng minh bên chi trả đã thanh toán hết không? Vì sao?
6. Người kiểm tra cần xem được những liên kết nào để giải thích một kết quả điều chỉnh đến muộn mà không cần xem dữ liệu sức khỏe không liên quan?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Giá trị hủy gồm các phần trách nhiệm khác bên, còn số hoàn là một tác vụ có phê duyệt và kết quả riêng. Một trường tổng không cho biết bên nào được hoàn, phần nào chỉ đang đề nghị giảm hay phần nào đã xác nhận điều chỉnh; cần các đối tượng con và nhãn chỉ số riêng.
2. Quyết định xác định phạm vi và mức được phép hoàn; bằng chứng kết quả cho biết tác vụ nào thực sự hoàn thành với số tiền nào. Vì vậy báo cáo số đã hoàn chỉ cộng kết quả thành công đã đối chiếu, không cộng phê duyệt đang chờ.
3. Hiển thị “chưa có đầu vào xác nhận” cùng số đề nghị và phiên bản tương ứng. Không điền 0 như thể đã xác nhận hết nợ, cũng không lấy số đề nghị làm khoản phải thu vì hai khái niệm có nguồn chứng minh khác nhau.
4. Hai nhánh có vòng đời và kết quả độc lập. Mã riêng giúp thử lại hoặc đối chiếu nhánh đang chờ mà không thực hiện lại nhánh đã xong; mỗi mã vẫn phải gắn đúng phạm vi, nội dung và phiên bản.
5. Không. Đóng hồ sơ điều chỉnh chỉ cho biết các tác vụ điều chỉnh và ngoại lệ bắt buộc đã được xử lý theo đầu vào của ca. Khoản phải thu còn mở vẫn được theo dõi riêng, nên `adjustmentStatus=CONFIRMED` không thay thế dữ liệu tiền đã nhận.
6. Cần liên kết quyết định hủy, dòng dịch vụ, phân bổ trước/sau, đề nghị tiền nhiệm và hiện hành, kết quả tham chiếu từng phiên bản, tác vụ hoàn và lịch sử người ghi nhận. Các liên kết giải thích nguồn biến động mà không cần đưa nội dung sức khỏe không phục vụ đối chiếu vào màn hình hoặc log.

</details>

## Checklist nghiệm thu

- [ ] Xác định đúng hồ sơ, lượt và dòng dịch vụ bị hủy; không dùng lịch hẹn thay cho đối tượng dòng tiền.
- [ ] Đối chiếu đủ phiên bản phân bổ trước/sau, cùng đơn vị tiền và căn cứ cho phép hoàn đúng phạm vi.
- [ ] Kiểm chứng riêng tiền người bệnh đã nộp và trách nhiệm được phân bổ; không hoàn phần chưa thu.
- [ ] Hiển thị riêng giá trị hủy, số được phép hoàn, số hoàn thành công và mức giảm đề nghị bên chi trả.
- [ ] Chỉ cập nhật số phải thu theo kết quả xác nhận phù hợp; đề nghị giảm còn chờ không được trình bày như đã hoàn tất.
- [ ] Biểu diễn “chưa có đầu vào xác nhận” khi chưa đủ dữ liệu phải thu, không tự thay bằng 0 hay số đề nghị.
- [ ] Kiểm thử thao tác lặp và tác vụ chờ xác minh; tổng đã hoàn cộng giữ chỗ không vượt phê duyệt tương ứng.
- [ ] Đối chiếu số đã nhận bên chi trả, tách phải thu còn mở và nhận vượt; không chuyển phần nhận vượt sang hoàn người bệnh.
- [ ] Kiểm thử kết quả đến muộn theo đúng phiên bản, giữ bằng chứng cũ và không tự chuyển chênh lệch sang người bệnh.
- [ ] Xác nhận quyền từng vai trò, lịch sử, nguồn số liệu và trạng thái từng nhánh; không đóng hồ sơ khi còn ngoại lệ bắt buộc.

## Ghi nhớ

**Điểm nhớ:** Hủy dịch vụ tạo ra một thay đổi về nghĩa vụ và dữ liệu đề nghị, nhưng không phải mọi thay đổi đó đều là tiền hoàn. Trong ca chính, **900.000 giá trị hủy = 300.000 phần người bệnh + 600.000 phần đề nghị bên chi trả giảm**. Khoản hoàn người bệnh, đề nghị điều chỉnh và kết quả điều chỉnh phải thu cần ba loại bằng chứng riêng, được nối với nhau bằng cùng một sự kiện hủy có lưu vết.

## Tài liệu tham khảo

Các trang dưới thuộc bản **HL7 FHIR R4, v4.0.1** và dùng để tra cứu khái niệm tài nguyên, không xác định quyền lợi, quy tắc kế toán hay thời điểm ghi nhận khoản phải thu của cơ sở. Mô hình trường dữ liệu và các phép tính trong bài là thiết kế phục vụ tình huống giả lập, không phải bản ánh xạ FHIR bắt buộc hoặc hướng dẫn nộp hồ sơ.

1. [HL7 FHIR R4 — ClaimResponse](https://hl7.org/fhir/R4/claimresponse.html). Tra cứu cách mô tả kết quả xử lý của bên chi trả và liên kết với yêu cầu gốc; giúp phân biệt đề nghị với dữ liệu phản hồi, không suy diễn kết quả xử lý thành tiền đã nhận.
2. [HL7 FHIR R4 — PaymentReconciliation](https://hl7.org/fhir/R4/paymentreconciliation.html). Tra cứu việc liên kết khoản tiền và phân bổ của nó với các đối tượng liên quan để đối chiếu; phần Boundaries and Relationships phân biệt kết quả xử lý với việc thanh toán đã xảy ra.
3. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html). Tra cứu cấu trúc sự kiện kiểm tra, tác nhân, đối tượng, thời điểm ghi nhận và kết quả, hỗ trợ thiết kế truy vết thao tác cùng giới hạn truy cập nhật ký.
