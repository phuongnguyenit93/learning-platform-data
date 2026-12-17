# Đối chiếu bảng giá nội bộ với bảng mã đề nghị bảo hiểm thanh toán

> **Trọng tâm bài học:** Đối chiếu từng dòng giá nội bộ với đúng phiên bản ánh xạ, rồi tách kết quả phân bổ mô phỏng khỏi nhật ký tiền đã thu và hoàn. **Nguyên tắc cốt lõi:** Chỉ chốt dòng có đủ căn cứ, giữ giá trị chưa xác định ở hàng chờ và bảo toàn liên kết về phát sinh gốc thay vì ép tổng tiền khớp bằng cách chuyển phần chưa rõ sang người bệnh.

## Mục tiêu học tập

- Phân biệt được bảng giá, mã tham chiếu, quy tắc ánh xạ, quy tắc phân bổ và bằng chứng thu/hoàn qua các trường của một dòng đối chiếu.
- Chọn đúng phiên bản ánh xạ theo cơ sở, đơn vị và khoảng hiệu lực; phát hiện trường hợp không có hoặc có nhiều ánh xạ xung đột.
- Tính và kiểm chứng phần từng bên cùng giá trị chưa phân bổ của bộ số liệu giả lập bằng các đẳng thức bảo toàn ở mức dòng và toàn lượt.
- Thiết kế ảnh chụp đối chiếu, liên kết điều chỉnh và khóa chống tạo trùng để chạy lại không làm tăng dòng tiền hoặc số lượng dịch vụ.
- Xác định quyền duyệt, điều kiện dừng và bằng chứng cần giữ khi gộp hồ sơ, hủy dịch vụ đã thu hoặc điều chỉnh phiên bản kết quả.

## 1. Đối chiếu để không nhầm “có mã” với “đã xác định bên chịu tiền”

Một dịch vụ trong cơ sở y tế có thể đồng thời xuất hiện trong danh mục dịch vụ, bảng giá nội bộ, chỉ định thực hiện, dòng thu tiền và bảng mã tham chiếu của một bên chi trả. Các đối tượng này liên quan nhưng không thay thế nhau. Tìm được một mã tham chiếu không có nghĩa dịch vụ đã đủ điều kiện được bên chi trả chấp nhận, cũng không chứng minh người bệnh phải chịu toàn bộ phần chênh lệch.

Đối chiếu đúng cần trả lời riêng bốn câu hỏi:

1. Dòng phát sinh đang nói đến dịch vụ nội bộ và phiên bản nào?
2. Có quy tắc ánh xạ phù hợp với đơn vị, thời điểm và phạm vi của dòng đó không?
3. Trong tình huống mô phỏng, quy tắc phân bổ xác định bao nhiêu cho từng bên và bao nhiêu còn chưa xác định?
4. Người nào đã kiểm tra, phê duyệt và lưu bằng chứng cho kết quả đối chiếu?

> **Phạm vi:** Bài này chỉ phân tích quy trình nghiệp vụ và dữ liệu hành chính của `BUSINESS_DOMAIN_HEALTHCARE`. Toàn bộ mã `INT-*`, `REF-*`, bảng `MAP-*`, chương trình `PAY-SIM-*`, số tiền và tỷ lệ dưới đây đều do bài học tự đặt. Chúng không phải mã bảo hiểm, mã chẩn đoán, mức hưởng, quy định, hồ sơ đề nghị thanh toán hay hướng dẫn yêu cầu bồi hoàn thực tế. Không tạo hoặc gửi hồ sơ cho bên ngoài, không liên hệ bên chi trả, không sử dụng dữ liệu người bệnh thật; không hướng dẫn chẩn đoán hoặc điều trị.

Trong bài, cụm “bảng mã đề nghị bảo hiểm thanh toán” được dùng theo tiêu đề nghiệp vụ, nhưng chỉ được biểu diễn bằng **bảng tham chiếu chi trả giả lập**. Đầu ra là bảng đối chiếu và sổ phân bổ phục vụ học tập nội bộ, không phải kết luận quyền lợi của bất kỳ ai.

## 2. Những đối tượng phải giữ tách biệt

| Đối tượng | Ví dụ giả lập | Vai trò trong đối chiếu |
|---|---|---|
| Hồ sơ người bệnh | `PAT-SIM-01` | Định danh chủ thể; không phải khóa của dòng chi phí |
| Lịch hẹn | `APT-SIM-01` | Dự kiến sử dụng nguồn lực; chưa tự sinh dịch vụ đã thực hiện hoặc khoản bên chi trả phải chịu |
| Lượt khám | `ENC-SIM-01` | Ngữ cảnh vận hành của các chỉ định và dịch vụ phát sinh |
| Chỉ định dịch vụ | `ORD-SIM-A` | Yêu cầu thực hiện; vẫn cần phân biệt với lần thực hiện và dòng tính tiền |
| Lần thực hiện dịch vụ | `OCC-SIM-A1` | Đơn vị phát sinh thực tế dùng để chống tính trùng trong mô hình |
| Phiên bản kết quả | `RES-SIM-A/v1`, `/v2` | Dữ liệu đầu ra có dòng phiên bản; điều chỉnh kết quả không mặc nhiên tạo dịch vụ mới |
| Dịch vụ và giá nội bộ | `INT-A`, giá `PL-SIM-01/v1` | Xác định dịch vụ, đơn vị bán và thành tiền nội bộ |
| Mã tham chiếu chi trả | `REF-ALPHA` | Định danh giả lập ở phía bảng tham chiếu; không phải giá hoặc cam kết trả tiền |
| Quy tắc ánh xạ | `MAP-A/v1` | Nối dịch vụ với mã tham chiếu trong một phạm vi xác định |
| Quy tắc phân bổ mô phỏng | `RULE-SIM-01/v1` | Tính phần từng bên theo giả định của bài |
| Dòng đối chiếu | `REC-SIM-A1` | Chốt đầu vào, phiên bản quy tắc, kết quả và trạng thái kiểm tra |
| Giao dịch thu, hoàn, phân bổ | `PAY-SIM-01`, `REFUND-SIM-01` | Phản ánh dòng tiền và việc cấn trừ; không được thay bằng trạng thái “đã có mã” |

Không dùng họ tên, tên dịch vụ gần giống nhau hoặc cùng một mã tham chiếu để kết luận hai dòng là một. Hai lần thực hiện hợp lệ có thể cùng ánh xạ đến `REF-ALPHA`. Ngược lại, hai dòng nhập trùng cho cùng một lần thực hiện không được biến thành hai khoản chỉ vì chúng có hai mã dòng khác nhau.

## 3. Bảng ánh xạ là một tập quy tắc có phiên bản

### 3.1. Không nối bảng chỉ bằng tên dịch vụ

Tên hiển thị có thể thay đổi, bị viết tắt hoặc giống nhau giữa nhiều cơ sở. Khóa tra cứu của mô hình phải được thiết kế từ các thuộc tính có ý nghĩa nghiệp vụ, chẳng hạn:

```text
cơ sở + chương trình chi trả giả lập
+ định danh dịch vụ/phiên bản nội bộ + đơn vị nội bộ
+ thời điểm phát sinh được chọn theo quy tắc
+ phạm vi áp dụng bổ sung nếu đã được định nghĩa
```

Trong bài này, quy tắc lấy **thời điểm thực hiện dịch vụ** để chọn phiên bản; thời điểm nhập sổ chỉ dùng theo dõi thao tác. Đây là giả định của bài, không phải quy tắc được suy ra cho một hệ thống thực tế. Khoảng hiệu lực dùng dạng `[từ, đến)`: có hiệu lực tại mốc bắt đầu, không còn hiệu lực tại mốc kết thúc. Dữ liệu lưu cả múi giờ để không phải đoán phiên bản ở ranh giới ngày.

Nếu tổ chức sử dụng quy tắc thời gian khác, yêu cầu nghiệp vụ phải nêu rõ trường thời gian và cách xử lý nhập muộn. Không cho phép người nhập chọn ngày nhằm tìm một kết quả phân bổ có lợi hơn.

### 3.2. Các trường tối thiểu của một quy tắc ánh xạ

| Nhóm | Dữ liệu cần có | Lý do |
|---|---|---|
| Nhận diện | ID ánh xạ, phiên bản, dịch vụ nội bộ, mã tham chiếu | Truy nguyên chính xác quy tắc đã dùng |
| Phạm vi | Cơ sở, chương trình giả lập, đơn vị, điều kiện phân loại đã được định nghĩa | Ngăn lấy quy tắc của phạm vi khác |
| Quy đổi | Đơn vị nguồn, đơn vị đích, tử số/mẫu số quy đổi | Tránh lấy số lượng ở hai đơn vị khác nhau để so trực tiếp |
| Thời gian | Hiệu lực từ/đến, trường thời gian dùng chọn phiên bản | Tái hiện được kết quả lịch sử |
| Quan hệ | Một-một, nhiều-một hoặc một-nhiều; khóa nhóm nếu có | Không nhân hoặc bỏ sót số lượng khi ghép bảng |
| Kiểm soát | Trạng thái soạn/duyệt/ngừng áp dụng, người duyệt, lý do | Không sử dụng bản nháp làm quy tắc đang hoạt động |
| Liên kết | Phiên bản bảng giá, bảng tham chiếu và quy tắc phân bổ liên quan | Phân biệt thay đổi mã, giá và phần từng bên chịu |

ID ánh xạ không nhất thiết chứa toàn bộ khóa tra cứu; hệ thống vẫn phải kiểm tra rằng với cùng phạm vi và thời điểm, chỉ có **một kết quả ánh xạ xác định**. Trường hợp một-nhiều là một tập quy tắc duy nhất có cấu trúc, không phải nhiều bản ghi xung đột để tùy ý chọn một.

### 3.3. Phân biệt ba thay đổi độc lập

- **Đổi giá nội bộ:** Cùng dịch vụ, cùng mã tham chiếu nhưng giá bán nội bộ khác. Phiên bản giá đổi; không sửa ngược dòng đã chốt.
- **Đổi ánh xạ:** Dịch vụ được nối đến mã tham chiếu khác hoặc đổi đơn vị quy đổi. Phải có phiên bản ánh xạ mới và mốc hiệu lực.
- **Đổi giả định phân bổ:** Giữ nguyên mã nhưng cơ sở tính, tỷ lệ mô phỏng hoặc cách làm tròn thay đổi. Phải có phiên bản quy tắc phân bổ riêng.

Một dòng đối chiếu cần giữ cả ba phiên bản. Chỉ lưu “mã hiện tại” sẽ không giải thích được tại sao cùng dịch vụ lại có hai kết quả ở hai thời điểm.

## 4. Kiểm soát số lượng, quan hệ ánh xạ và làm tròn

### 4.1. Một-một

Một dịch vụ nội bộ nối đến một mã tham chiếu với đơn vị tương thích. Vẫn phải kiểm tra thời gian, phạm vi và số lượng; không được bỏ kiểm tra vì cấu trúc đơn giản.

Trong dữ liệu mẫu, `INT-A` và `REF-ALPHA` đều dùng đơn vị giả lập `lần chuẩn`, quy đổi `1:1`. Hai lần thực hiện hợp lệ tạo hai dòng chi tiết. Có thể gộp hiển thị số lượng 2, nhưng phải giữ danh sách hai lần thực hiện để đối chiếu ngược.

### 4.2. Nhiều-một

Nhiều dịch vụ nội bộ có thể dùng chung một mã tham chiếu. Điều đó không cho phép xóa bớt dịch vụ hoặc cộng gộp không có giới hạn:

- Giữ khóa của từng lần thực hiện, từng chỉ định và dòng giá nguồn.
- Xác định có cho phép tổng hợp hiển thị hay có quy tắc nhóm riêng hay không.
- Nếu có giới hạn theo nhóm trong mô hình, xác định nhóm trước rồi mới phân bổ; không áp cùng một giới hạn độc lập cho từng dòng nếu quy tắc chỉ cho cả nhóm.
- Mọi dòng tổng hợp phải bung lại được thành các dòng nguồn mà không làm tăng hoặc mất số lượng.

### 4.3. Một-nhiều

Không nhân nguyên số lượng và nguyên giá sang tất cả mã đích. Cần quy tắc tách rõ thành phần, đơn vị, tỷ trọng hoặc giá trị cùng điều kiện bảo toàn tổng. Nếu chưa có quy tắc, đưa dòng vào chờ xử lý, không tự suy ra từ tên.

Ví dụ ngoài bộ số liệu chính: một gói giả lập giá 100.001 đồng được phép tách theo tỷ trọng 60% và 40%. Nếu làm tròn từng phần đến đồng gần nhất và phần dư đặt vào dòng cuối, hai phần là 60.001 đồng và 40.000 đồng; tổng vẫn là 100.001 đồng. Đây chỉ là quy tắc tách giá trị của ví dụ, **không suy ra** mỗi mã đích được tính một đơn vị dịch vụ hoặc được trả thêm tiền. Các đơn vị và số lượng phải có quy tắc riêng.

### 4.4. Làm tròn là thuộc tính của quy tắc

Phải ghi rõ làm tròn ở mức dòng hay mức tổng, số chữ số, cách xử lý điểm giữa và dòng nhận phần dư. Số lượng quy đổi không hợp lệ với đơn vị đích phải chờ xử lý, không tự làm tròn thành một dịch vụ đầy đủ. Giá trị tiền chưa làm tròn có thể được giữ trong dấu vết tính toán, nhưng số hiển thị và số dùng phân bổ phải tuân theo cùng một quy tắc đã chốt.

## 5. Luồng đối chiếu và các điểm dừng

```mermaid
flowchart TD
    A["Chọn dòng dịch vụ và phiên bản giá nguồn"] --> B{"Đủ khóa và không trùng phát sinh?"}
    B -- Không --> X["Chờ xử lý có mã lý do"]
    B -- Có --> C{"Có đúng một tập ánh xạ đã duyệt phù hợp?"}
    C -- Không có hoặc xung đột --> X
    C -- Có --> D{"Đơn vị và số lượng quy đổi hợp lệ?"}
    D -- Không --> X
    D -- Có --> E["Tính phân bổ theo quy tắc mô phỏng có phiên bản"]
    E --> F{"Bảo toàn tổng và đúng trạng thái dịch vụ?"}
    F -- Không --> X
    F -- Có --> G["Người có quyền kiểm tra và chốt ảnh chụp đối chiếu"]
    G --> H["Ghi sổ phân bổ nội bộ và lưu vết"]
    X --> I["Người có thẩm quyền sửa dữ liệu hoặc quy tắc"]
    I --> A
```

Có thể tổ chức trạng thái như sau:

| Trạng thái | Ý nghĩa | Điều không được suy ra |
|---|---|---|
| `SOURCE_READY` | Đủ dữ liệu nguồn để kiểm tra | Chưa có kết luận phân bổ |
| `MAPPING_HOLD` | Thiếu ánh xạ, xung đột, sai đơn vị hoặc nghi trùng phát sinh | Không có nghĩa bên chi trả từ chối |
| `CALCULATED` | Đã tính thử theo mô hình | Chưa phải bản được duyệt |
| `REVIEWED` | Người có quyền đã kiểm tra | Chưa chứng minh đã thu đủ tiền |
| `POSTED_INTERNAL` | Đã ghi sổ phân bổ nội bộ có tham chiếu | Không có nghĩa đã gửi ra ngoài hoặc được bên ngoài chấp nhận |
| `SUPERSEDED` | Có bản đối chiếu thay thế và chuỗi liên kết | Không được xóa bản lịch sử |

Lý do chờ xử lý nên đủ cụ thể: `NO_MAPPING`, `MULTIPLE_ACTIVE_MAPS`, `UNIT_MISMATCH`, `DUPLICATE_OCCURRENCE`, `PRICE_VERSION_MISSING`, `SERVICE_CANCELLED`. Mỗi lý do có người xử lý và điều kiện ra khỏi hàng chờ. Việc sửa xong bảng mã không tự động cho phép một nhân viên không có quyền chốt sổ.

## 6. Sản phẩm mẫu: đối chiếu và phân bổ có dòng chưa xác định

### 6.1. Dữ liệu và giả định đầy đủ

Cơ sở giả lập `FAC-SIM-01` có hồ sơ `PAT-SIM-01`, lịch hẹn `APT-SIM-01` và lượt `ENC-SIM-01`. Một lịch hẹn nhập trùng `APT-SIM-02` đã bị hủy trước khi thực hiện dịch vụ; nó không có lần thực hiện và không có dòng chi phí. Các dòng dưới đây đều thuộc cùng một lượt, dùng đồng Việt Nam làm đơn vị tiền học tập.

- Bảng giá `PL-SIM-01/v1` và các quy tắc liên quan có hiệu lực từ `T0` đến trước `T1`.
- Thời điểm thực hiện của A, B, C đều nằm trong khoảng đó; không có trường hợp sát ranh giới. `T0`, `T1` là mốc thời gian giả lập của bộ dữ liệu.
- Hai lần thực hiện A khác nhau, đã được xác minh không trùng; B và C mỗi loại một lần.
- Dịch vụ D đã thu tiền nhưng sau đó hủy, chưa thực hiện. D không được đưa vào tập dịch vụ phân bổ chi trả.
- Không có thuế, giảm giá, phụ phí, bên chi trả thứ ba hoặc biến động giá nào khác trong tình huống.
- Các khoản phân bổ giả lập là **giá trị quy ước của bài**, không đại diện quyền lợi thực tế.

| Dòng nguồn | Chỉ định/lần thực hiện | Dịch vụ | Số lượng × đơn giá | Thành tiền gốc | Trạng thái |
|---|---|---|---:|---:|---|
| `LINE-A1` | `ORD-SIM-A` / `OCC-SIM-A1` | `INT-A` | 1 × 300.000 | 300.000 | Đã thực hiện |
| `LINE-A2` | `ORD-SIM-A` / `OCC-SIM-A2` | `INT-A` | 1 × 300.000 | 300.000 | Đã thực hiện |
| `LINE-B1` | `ORD-SIM-B` / `OCC-SIM-B1` | `INT-B` | 1 × 180.000 | 180.000 | Đã thực hiện |
| `LINE-C1` | `ORD-SIM-C` / `OCC-SIM-C1` | `INT-C` | 1 × 250.000 | 250.000 | Đã thực hiện, ánh xạ xung đột |
| `LINE-D1` | `ORD-SIM-D` / chưa có lần thực hiện | `INT-D` | 1 × 150.000 | 150.000 | Đã thu, sau đó hủy |

Tổng dòng giá gốc là **1.180.000 đồng**. Hủy D tạo dòng điều chỉnh **−150.000 đồng** tham chiếu `LINE-D1`, không xóa dòng gốc. Giá trị dịch vụ thuần còn lại là **1.030.000 đồng**.

### 6.2. Bảng tham chiếu và quy tắc giả lập

Chương trình học tập `PAY-SIM-01` có các cấu hình sau:

| Quy tắc | Dịch vụ → mã tham chiếu | Đơn vị/quy đổi | Cơ sở tính giả lập | Phần bên chi trả mô phỏng |
|---|---|---|---:|---:|
| `MAP-A/v1` | `INT-A` → `REF-ALPHA` | `lần chuẩn` → `lần chuẩn`, 1:1 | Tối đa 220.000 mỗi lần | 75% cơ sở tính |
| `MAP-B/v1` | `INT-B` → `REF-BETA` | `gói chuẩn` → `gói chuẩn`, 1:1 | Tối đa 150.000 mỗi gói | 60% cơ sở tính |
| `MAP-CX/v1` và `MAP-CY/v1` | `INT-C` → hai mã khác nhau | Cùng phạm vi, cùng thời gian | Hai bản ghi xung đột; không phải quy tắc tách | Không được tính |

Cả `MAP-CX/v1` và `MAP-CY/v1` đang cùng được đánh dấu hoạt động trong dữ liệu lỗi. Vì chúng có cùng điều kiện mà không có quy tắc tách hay ưu tiên hợp lệ, `LINE-C1` phải vào `MAPPING_HOLD`. Không chọn bản mới nhất theo thời gian nhập, không dùng số tiền cao hơn để phân xử.

Đối với A và B, `RULE-SIM-01/v1` quy định riêng cho bài:

```text
Cơ sở tính = min(thành tiền nội bộ, số lượng quy đổi × mức tối đa giả lập)
Phần bên chi trả mô phỏng = làm tròn_đồng(cơ sở tính × tỷ lệ giả lập)
Phần người bệnh mô phỏng = thành tiền nội bộ − phần bên chi trả mô phỏng
```

Làm tròn đến đồng gần nhất, trường hợp đúng nửa đồng làm tròn lên, thực hiện trên từng dòng nguồn. Bộ số liệu A và B cho kết quả nguyên đồng nên không có phần dư. Trong bài không có bên thứ ba; do **giả định được nêu rõ này**, phần còn lại của dòng hợp lệ được phân cho người bệnh. Không đem công thức phần còn lại này áp vào dòng C chưa xác định hoặc tình huống ngoài bài.

### 6.3. Kết quả đối chiếu dự kiến

| Dòng | Nội bộ thuần | Cơ sở tính giả lập | Bên chi trả mô phỏng | Người bệnh mô phỏng | Chưa phân bổ | Kết luận |
|---|---:|---:|---:|---:|---:|---|
| A1 | 300.000 | 220.000 | 165.000 | 135.000 | 0 | Ánh xạ xác định |
| A2 | 300.000 | 220.000 | 165.000 | 135.000 | 0 | Lần thực hiện khác A1 |
| B1 | 180.000 | 150.000 | 90.000 | 90.000 | 0 | Ánh xạ xác định |
| C1 | 250.000 | Chưa xác định | Chưa xác định | Chưa xác định | 250.000 | Dừng do xung đột |
| D1 sau điều chỉnh hủy | 0 | Không áp dụng | 0 | 0 | 0 | Giữ dòng gốc và dòng đảo |
| **Tổng** | **1.030.000** | **590.000 đã xác định** | **420.000 đã xác định** | **360.000 đã xác định** | **250.000** | **Chưa chốt toàn lượt** |

Ô “chưa xác định” không phải số 0. Tổng 420.000 và 360.000 chỉ thuộc các dòng A1, A2, B1 đã đủ căn cứ trong mô hình; chúng chưa phải kết quả cuối cùng của toàn lượt.

Các phép kiểm tra bắt buộc:

```text
Giá gốc:                     300.000 + 300.000 + 180.000 + 250.000 + 150.000 = 1.180.000
Sau điều chỉnh hủy:          1.180.000 − 150.000 = 1.030.000
Giá trị đã phân bổ:          600.000 + 180.000 = 780.000
Bảo toàn giá trị đã phân bổ: 420.000 + 360.000 = 780.000
Bảo toàn toàn lượt:          420.000 + 360.000 + 250.000 chưa phân bổ = 1.030.000
```

Chênh lệch giá nội bộ của A so với cơ sở tính là 160.000 cho hai lần; của B là 30.000. Phần người bệnh giả lập còn gồm phần cơ sở tính không phân cho bên chi trả: A là 110.000, B là 60.000. Vì vậy, chỉ lấy chênh lệch giá 190.000 làm phần người bệnh sẽ thiếu 170.000. Tổng đúng theo giả định là 360.000, không phải 190.000.

### 6.4. Đối chiếu tiền đã thu không được che phần chưa xác định

Giả sử nhật ký tiền học tập có các giao dịch đã xác minh:

| Giao dịch | Giá trị | Cách giữ liên kết |
|---|---:|---|
| Người bệnh nộp cho A và B | +360.000 | Cấn trừ đúng các dòng A1, A2, B1 đã phân bổ |
| Người bệnh nộp tạm cho C | +250.000 | Giữ ở khoản tạm thu C; chưa kết luận phần người bệnh phải chịu |
| Người bệnh nộp cho D trước khi hủy | +150.000 | Tham chiếu `LINE-D1` |
| Hoàn D đã xác nhận | −150.000 | Tham chiếu thu gốc, hủy dịch vụ và giao dịch hoàn |
| Bên chi trả giả lập đã chuyển | +300.000 | Cấn trừ A1: 165.000; A2: 135.000; không cấn vào C |

Kết quả vận hành:

- Thu người bệnh ban đầu: 760.000; đã hoàn: 150.000; tiền người bệnh ròng: **610.000**.
- Trong 610.000, chỉ **360.000** đã được cấn trừ vào phần người bệnh xác định của A và B; **250.000** vẫn là tạm thu của C.
- Phần bên chi trả xác định: 420.000; đã nhận: 300.000; còn theo dõi: **120.000**, gồm A2: 30.000 và B1: 90.000.
- Tổng dòng tiền ròng đã nhận: 610.000 + 300.000 = **910.000**. Đối chiếu số học: 910.000 + 120.000 = 1.030.000, nhưng 250.000 trong tiền đã nhận vẫn chưa có kết luận phân bổ cuối cùng.

Đẳng thức tiền khớp không làm mất trạng thái chờ của C. Nếu sau xử lý, C có phần bên chi trả, khoản tạm thu có thể cần phân bổ lại hoặc hoàn theo quyết định được duyệt. Không tự động thu thêm, hoàn thêm hoặc ghi một khoản nợ mới chỉ vì đã sửa mã ánh xạ.

Sổ trong bài phục vụ theo dõi nghiệp vụ, không thay cho quy định hạch toán kế toán hoặc xác nhận thanh toán của bên ngoài.

### 6.5. Quyết định thiết kế và tiêu chí chấp nhận sản phẩm

Sản phẩm bàn giao của tình huống gồm bảng dòng nguồn tại mục 6.1, bảng quy tắc tại mục 6.2, kết quả phân bổ tại mục 6.3 và sổ tiền mô phỏng tại mục 6.4. Báo cáo cuối phải ghi **chốt từng phần, không chốt toàn lượt**; danh sách chờ chứa `LINE-C1`, hai phiên bản xung đột, mã lý do `MULTIPLE_ACTIVE_MAPS`, giá trị chưa phân bổ 250.000 và vai trò quản trị danh mục xử lý.

Bốn lựa chọn thiết kế cần giải thích được khi bàn giao:

1. **Giữ khóa dòng nguồn và lần thực hiện:** A1/A2 cùng mã đích nhưng là hai phát sinh khác nhau; tổng hợp theo mã đích chỉ là góc nhìn báo cáo, không thay thế chi tiết chống trùng.
2. **Lưu bộ phiên bản và ảnh chụp:** giá, ánh xạ và giả định phân bổ thay đổi độc lập; ảnh chụp cho phép tái hiện con số đã duyệt mà không dùng nhầm cấu hình hiện hành.
3. **Tách giá trị chưa phân bổ khỏi phần từng bên:** ô chưa xác định của C không thể thay bằng 0; nhờ đó báo cáo không coi lỗi cấu hình nội bộ là quyết định từ chối của bên ngoài.
4. **Tách điều chỉnh giá trị dịch vụ khỏi thu/hoàn:** D có giá trị thuần bằng 0 sau điều chỉnh, nhưng chỉ bằng chứng hoàn mới giảm tiền đang giữ. Điều này giúp phát hiện trường hợp hủy xong mà chưa hoàn hoặc thao tác lại bị tạo trùng.

| Tiêu chí | Given: dữ kiện | When: thao tác trong mô hình | Then: kết quả kiểm chứng |
|---|---|---|---|
| AC-01 | A1/A2 có hai ID lần thực hiện khác nhau, cùng `MAP-A/v1` | Đối chiếu rồi tổng hợp hiển thị | Giữ hai dòng nguồn; mỗi dòng 165.000 bên chi trả và 135.000 người bệnh; không gộp mất một lần |
| AC-02 | C có hai ánh xạ cùng điều kiện, không có quy tắc tách | Chạy kiểm tra ánh xạ | `MAPPING_HOLD/MULTIPLE_ACTIVE_MAPS`; 250.000 chưa phân bổ, không chốt toàn lượt |
| AC-03 | D đã thu 150.000 và có quyết định hủy | Ghi điều chỉnh giá trị dịch vụ | Giữ gốc +150.000 và điều chỉnh −150.000; chỉ ghi tiền hoàn −150.000 khi có xác nhận giả lập đã hoàn |
| AC-04 | Sổ mô phỏng có các khoản đã xác minh tại mục 6.4 | Đối chiếu thu/hoàn và cấn trừ | Người bệnh ròng 610.000 gồm 360.000 đã cấn và 250.000 tạm thu; bên chi trả còn theo dõi 120.000 |
| AC-05 | C chưa có quy tắc phân bổ hợp lệ sau sửa | Người dùng đề nghị đóng lượt hoặc hoàn tạm thu | Từ chối chốt/hoàn tự động, giữ hàng chờ; chỉ tính lại khi đủ dữ kiện và qua người duyệt đúng quyền |
| AC-06 | Cùng dòng nguồn, phiên bản đối chiếu và mã yêu cầu đã xử lý | Gửi lại cùng yêu cầu | Trả kết quả có sẵn hoặc từ chối có lý do; số dòng phân bổ, thu và hoàn không tăng |

## 7. Ảnh chụp đối chiếu và xử lý thay đổi

### 7.1. Dòng đối chiếu phải tái hiện được

Một bản ghi đã duyệt cần giữ tối thiểu:

```text
ID bản đối chiếu và bản bị thay thế, nếu có
ID dòng giá nguồn + chỉ định + lần thực hiện + lượt
ID hồ sơ chuẩn và liên kết định danh lịch sử được phép sử dụng
thời điểm thực hiện và thời điểm đối chiếu
phiên bản dịch vụ, giá, bảng tham chiếu, ánh xạ và quy tắc phân bổ
số lượng/đơn vị nguồn; số lượng/đơn vị quy đổi
thành tiền, cơ sở tính, phần mỗi bên, phần chưa phân bổ
kết quả kiểm tra, mã lý do chờ, người duyệt và thời điểm duyệt
tham chiếu dòng điều chỉnh, giao dịch thu/hoàn/cấn trừ liên quan
```

Không chỉ lưu tổng tiền hoặc mã tham chiếu cuối cùng. Khi mở lại một lượt cũ, phần mềm phải hiển thị được bản đã chốt theo phiên bản cũ, thay vì âm thầm tính lại bằng bảng hiện hành.

### 7.2. Sửa xung đột của C

Người quản trị danh mục xác minh phạm vi hai bản ghi, đề xuất ngừng một bản và gửi người có quyền duyệt. Dòng lịch sử được giữ nguyên cùng lý do sửa; bản cấu hình mới không được làm sai các đối chiếu đã chốt khác.

Sau khi quy tắc hợp lệ được phê duyệt:

1. Chạy lại đối chiếu riêng cho C với tham chiếu bản chờ trước đó.
2. Xác nhận đơn vị, số lượng, phiên bản giá và quy tắc phân bổ còn phù hợp.
3. So sánh kết quả cũ/mới; lập quyết định phân bổ khoản tạm thu nếu có đủ căn cứ trong mô hình.
4. Người có quyền duyệt rồi mới cập nhật sổ phân bổ; mọi khoản hoàn phải đi qua luồng hoàn riêng.
5. Không ghi đè bản cũ, không coi thao tác sửa cấu hình là bằng chứng đã thu hoặc hoàn tiền.

Bài không cung cấp quy tắc phân bổ hợp lệ cho C sau sửa, nên **không thể tính thêm phần bên chi trả hoặc người bệnh của C**. Đây là dữ kiện cố ý để kiểm tra hành vi dừng an toàn.

### 7.3. Chạy lại không sinh thêm khoản tiền

Khóa chống tạo trùng có thể dựa trên dòng nguồn, loại nghiệp vụ, phiên bản đối chiếu và mã yêu cầu thao tác. Chạy lại cùng yêu cầu phải trả về kết quả đã có hoặc bị từ chối có lý do, không tạo thêm thu, hoàn hay phân bổ. Một bản thay thế có chủ đích phải được liên kết với bản trước và xử lý chênh lệch rõ ràng.

## 8. Phân quyền và bằng chứng kiểm soát

Không phải ai xem được bảng giá cũng được phép sửa ánh xạ hoặc duyệt hoàn tiền. Bài dùng mô hình vai trò giả lập:

| Vai trò | Quyền cần có cho công việc | Giới hạn |
|---|---|---|
| Quản trị danh mục | Soạn phiên bản giá, đơn vị, ánh xạ; xem báo cáo lỗi cấu hình | Không tự duyệt phiên bản do mình soạn; không cần xem nội dung kết quả chuyên môn |
| Nhân viên đối chiếu | Xem dữ liệu hành chính tối thiểu và tính thử; đưa dòng vào hàng chờ | Không sửa nguồn đã khóa hoặc tự tạo quy tắc mới để vượt hàng chờ |
| Người duyệt đối chiếu | Xem bằng chứng và chốt phân bổ trong phạm vi được giao | Không thay phê duyệt gộp hồ sơ hay phê duyệt hoàn tiền nếu chưa được cấp quyền riêng |
| Thu ngân | Xem phần được phép thu, khoản tạm thu, thu/hoàn đã được duyệt | Không suy quyền lợi từ tên mã; không tự chuyển tạm thu C thành phần người bệnh |
| Người duyệt hoàn | Kiểm tra căn cứ hủy, thu gốc và số tiền hoàn | Không duyệt trùng một giao dịch; tách người thực hiện theo cơ chế kiểm soát của mô hình |
| Kiểm tra nội bộ | Đọc lịch sử phiên bản, quyết định, nhật ký và đối chiếu tiền | Không sửa lịch sử để làm báo cáo khớp |

Nhật ký cần ghi ai làm gì, trước/sau ra sao, lúc nào, vì lý do gì và tham chiếu quyết định nào. Với tác vụ xuất bảng đối chiếu, phải xác định người nhận và cột được phép xem. Một bảng học tập hoặc báo cáo mã không cần chứa chẩn đoán, toàn bộ kết quả, địa chỉ hay thông tin nhận diện không phục vụ việc đối chiếu. Trong bài chỉ dùng định danh giả lập.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
|---|---|---|
| Hai lịch hẹn trùng cùng người; sai: Tạo hai dòng chi phí từ hai lịch hẹn | Nhầm dự kiến lịch với phát sinh đã thực hiện sẽ làm tăng số lượng và tổng tiền dù chỉ có một lần thực hiện. | Giải quyết trùng lịch; kiểm tra có lần thực hiện thực sự không |
| Hai hồ sơ người bệnh được xác nhận là trùng; sai: Cộng lại mọi dòng của hai hồ sơ rồi thu lần nữa | Nhầm phê duyệt định danh với phê duyệt chi phí sẽ thu trùng và mất khả năng truy nguyên hai hồ sơ nguồn. | Chỉ gộp sau phê duyệt; giữ định danh cũ, liên kết hồ sơ chuẩn và toàn bộ lịch sử |
| Sau gộp, cùng một lần thực hiện xuất hiện ở hai nhánh nhập liệu; sai: Xóa tùy ý dòng có số tiền nhỏ hơn | Dựa vào số tiền thay vì bằng chứng cùng lần thực hiện có thể xóa nhầm dòng hợp lệ và làm mất lịch sử. | Đưa nghi vấn vào kiểm tra; bảo toàn nguồn và quyết định hợp nhất/điều chỉnh được duyệt |
| Hủy dịch vụ đã thu; sai: Đổi trạng thái dịch vụ thành hủy rồi giả định tiền đã trả lại | Trạng thái dịch vụ và bằng chứng hoàn là hai luồng độc lập; cập nhật một luồng không chứng minh luồng kia đã xong. | Giữ giá gốc, tạo điều chỉnh hủy; theo dõi thu và hoàn riêng |
| Kết quả được điều chỉnh từ v1 sang v2; sai: Tạo thêm lần thực hiện hoặc tự đổi phần chi trả chỉ vì có v2 | Nhầm phiên bản đầu ra với phát sinh mới khiến số lượng và phần từng bên tăng dù dịch vụ không tăng. | Giữ dòng phiên bản và lý do; rà lại liên kết hành chính nếu bị ảnh hưởng |
| Thiếu mã tham chiếu; sai: Lấy mã gần tên hoặc chuyển toàn bộ tiền sang người bệnh | Tên gần giống không đủ chứng minh cùng nghĩa và đơn vị; việc chọn đại mã che dữ kiện còn thiếu. | Chờ với `NO_MAPPING`, giao đúng người xử lý |
| Hai ánh xạ cùng có hiệu lực; sai: Chọn bản cập nhật mới nhất như một quy tắc ưu tiên ngầm | Thời điểm nhập không phải quy tắc ưu tiên đã duyệt; lựa chọn tùy ý tạo kết quả không tái hiện được. | Chờ với `MULTIPLE_ACTIVE_MAPS`; kiểm tra phạm vi và phê duyệt cấu hình |
| Đổi giá sau khi đã chốt; sai: Tính lại tất cả lượt cũ bằng giá hiện tại | Bảng hiện hành không phản ánh điều kiện đã chốt; ghi đè làm báo cáo cũ thay đổi mà không có quyết định. | Bản mới chỉ áp theo mốc được định nghĩa; sửa lịch sử cần quyết định và bản thay thế |
| Đã nhận tiền nhưng chưa biết dòng cấn trừ; sai: Chia đều theo số dòng để làm hết chênh lệch | Tiền đến chưa xác định dòng đích không đủ căn cứ cấn trừ; chia đều có thể đóng sai khoản và che tạm thu. | Giữ khoản chưa phân bổ với tham chiếu tiền đến |

Gộp hồ sơ là quyết định về định danh, điều chỉnh kết quả là quyết định về phiên bản đầu ra, còn đổi mã là quyết định về tham chiếu. Không dùng một quyết định để hợp thức hóa thay đổi ở hai loại còn lại.

## Bài thực hành

Bốn bài dưới đây độc lập với nhau và với bộ số liệu mục 6; không cộng các tổng giữa các bài. Mọi định danh, thời điểm, tỷ lệ và nhật ký tiền đều là dữ liệu học tập giả lập; không thực hiện giao dịch hoặc suy ra quyền lợi thật.

### Bài 1. Tạo một dòng đối chiếu hợp lệ

**Đầu vào:** `FAC-EX1` có một lần thực hiện `OCC-X`, dòng nguồn `LX`, dịch vụ `INT-X`, số lượng 1 đơn vị chuẩn, giá `PX/v1` là 200.000 đồng. `MX/v1` đã duyệt, duy nhất và đúng hiệu lực, nối 1:1 đến `REF-X`. `RX/v1` quy định cơ sở tính bằng min(thành tiền, 160.000), bên chi trả mô phỏng 50% cơ sở tính, người bệnh mô phỏng chịu phần còn lại; không có thuế, giảm giá hoặc bên thứ ba; làm tròn đến đồng gần nhất, nửa đồng lên. Chưa có thu/hoàn.

**Đầu ra:** Lập dòng có ID nguồn, ID lần thực hiện, ba phiên bản, mã đích, cơ sở tính và phần từng bên; viết đẳng thức bảo toàn. Phân biệt kết quả tính thử với bằng chứng đã thu.

### Bài 2. Chọn phiên bản tại ranh giới và phát hiện xung đột

**Đầu vào:** Một dòng `LY` của `INT-Y` có thời điểm thực hiện đúng `T1`, nhập sổ muộn tại `T2`. Các mốc có cùng múi giờ, `T0 < T1 < T2 < T3`. Cùng cơ sở, chương trình và đơn vị, có `MY/v1` hiệu lực `[T0,T1)` nối `REF-Y-OLD`, `MY/v2` hiệu lực `[T1,T3)` nối `REF-Y-NEW`; cả hai đã duyệt. Quy tắc chọn phiên bản dựa vào thời điểm thực hiện. Nhánh kiểm thử thứ hai bổ sung bản lỗi `MY-C/v1` cùng hiệu lực `[T1,T3)` nhưng nối `REF-Y-OTHER`, không có quy tắc ưu tiên hay tách.

**Đầu ra:** Nêu phiên bản/mã được chọn ở nhánh đầu; trạng thái, mã lý do và bằng chứng cần giữ ở nhánh có xung đột. Không yêu cầu tính tiền vì bài không cung cấp quy tắc phân bổ.

### Bài 3. Hủy đã thu nhưng khoản hoàn còn chờ

**Đầu vào:** Dòng `LD` giá 125.000 đồng, chưa có lần thực hiện, đã có khoản thu mô phỏng xác nhận +125.000. Quyết định hủy và điều chỉnh được duyệt; yêu cầu hoàn `RQ-D` 125.000 ở trạng thái chờ, chưa có xác nhận tiền hoàn. Cùng yêu cầu `RQ-D` được gửi lại hai lần. Không có giao dịch hay dòng giá nào khác.

**Đầu ra:** Tách sổ giá trị dịch vụ và sổ tiền; tính giá trị thuần, tiền ròng đang giữ và khoản hoàn chờ. Viết điều kiện đổi trạng thái hoàn và quy tắc chống ghi trùng nếu sau đó bộ dữ liệu nhận một xác nhận hoàn hợp lệ. Không giả định thao tác gửi yêu cầu là tiền đã được hoàn.

### Bài 4. Thiết kế kiểm soát sau gộp hồ sơ và sửa kết quả

**Đầu vào:** Hai hồ sơ giả lập đã được duyệt gộp về `PAT-Z`, nhưng hai dòng nguồn `LZ-1`, `LZ-2` vẫn tồn tại, mỗi dòng giá 240.000, cùng trỏ tới `OCC-Z` và `ORD-Z`. Tài liệu nguồn cho biết đây là hai lần nhập của **cùng một** phát sinh, không phải hai lần thực hiện. Một lịch hẹn trùng đã hủy và không sinh phát sinh mới. Kết quả `RES-Z/v2` thay thế v1 vì sửa thông tin hành chính; không có chỉ định/lần thực hiện mới. Giá `PZ/v1`, ánh xạ duy nhất `MZ/v3` 1:1 đến `REF-Z` và quy tắc `RZ/v1` đều hợp lệ: cơ sở tính min(240.000, 200.000), bên chi trả mô phỏng 60%, người bệnh phần còn lại, làm tròn đến đồng gần nhất/nửa đồng lên, không thuế/giảm giá/bên thứ ba, chưa thu tiền. Tại bước A mới có phê duyệt gộp định danh, chưa có phê duyệt sửa dòng chi phí. Tại bước B người duyệt phù hợp đã cấp `ADJ-Z` cho điều chỉnh −240.000 vào `LZ-2`, giữ `LZ-1` là dòng phân bổ.

**Đầu ra:** Thiết kế trạng thái và quyền xử lý ở bước A; tại bước B lập giá trị thuần và phần từng bên cho đúng một phát sinh. Liệt kê bằng chứng nguồn/định danh/phiên bản cần giữ, và một tiêu chí Given–When–Then để chứng minh chạy lại không tính thêm do lịch hẹn, gộp hồ sơ hay kết quả v2.

<details>
<summary>Đáp án gợi ý 4 bài thực hành</summary>

1. Dòng `LX/OCC-X` giữ `PX/v1`, `MX/v1`, `RX/v1`, mã `REF-X`; cơ sở tính 160.000, bên chi trả 80.000, người bệnh 120.000, chưa phân bổ 0. Kiểm tra 200.000 = 80.000 + 120.000. Đây mới là kết quả tính thử `CALCULATED`, cần người có quyền kiểm tra/duyệt; số tiền thu bằng 0 theo đầu vào, không suy từ kết quả phân bổ.
2. Nhánh đầu chọn `MY/v2 → REF-Y-NEW` vì `T1` thuộc khoảng mới nhưng không thuộc `[T0,T1)`; thời điểm nhập `T2` không điều khiển lựa chọn. Nhánh có `MY-C/v1` phải giữ `MAPPING_HOLD/MULTIPLE_ACTIVE_MAPS`, lưu cả hai bản ứng viên, phạm vi, khoảng hiệu lực và thời điểm thực hiện để người quản trị sửa và người có quyền duyệt. Không chọn bản nhập muộn nhất hoặc biến giá trị chưa xác định thành 0.
3. Sổ giá trị giữ gốc +125.000 và điều chỉnh −125.000 tham chiếu `LD`: thuần 0. Sổ tiền mới có +125.000 đã xác nhận, hoàn đã xác nhận bằng 0: đang giữ ròng 125.000 và hoàn chờ 125.000; không coi đây là phần người bệnh cuối cùng. Chỉ sau một xác nhận hoàn mô phỏng hợp lệ, được đối chiếu với thu gốc/quyết định/quyền duyệt, mới ghi −125.000, lúc đó ròng 0. Dùng khóa yêu cầu `RQ-D` và tham chiếu thu gốc để thao tác lại không nhân khoản hoàn; các lần gửi lại trước xác nhận không tạo dòng tiền hoàn.
4. Bước A đưa hai dòng nghi trùng vào `MAPPING_HOLD/DUPLICATE_OCCURRENCE`, chưa chốt phân bổ và chưa sửa/xóa dòng; phê duyệt định danh không thay phê duyệt chi phí. Nhân viên đối chiếu lập hàng chờ; người được phân quyền duyệt điều chỉnh chi phí kiểm tra bằng chứng trước khi thực hiện sửa, tách khỏi quyền duyệt gộp định danh. Bước B dùng `ADJ-Z` giữ hai gốc +240.000 cùng điều chỉnh −240.000 liên kết `LZ-2`; tổng thuần 240.000, chỉ `LZ-1/OCC-Z` được phân bổ. Cơ sở tính 200.000, bên chi trả 120.000 và người bệnh 120.000; 240.000 = 120.000 + 120.000, chưa thu tiền. Giữ hai ID hồ sơ trước gộp và hồ sơ chuẩn, quyết định gộp, hai dòng nguồn, chỉ định/lần thực hiện, kết quả v1/v2 và lý do sửa, quyết định `ADJ-Z`, bộ `PZ/v1–MZ/v3–RZ/v1`, người/thời điểm duyệt và mã yêu cầu. **Given** bộ bằng chứng đã duyệt này cùng mã yêu cầu đã xử lý, **When** chạy lại sau khi hiển thị hồ sơ chuẩn và kết quả v2, **Then** giữ một lần thực hiện được phân bổ, thuần 240.000 và không thêm dòng tiền/điều chỉnh. Các thay đổi định danh và phiên bản kết quả không phải phát sinh dịch vụ mới.

</details>

## Câu hỏi tự kiểm tra

Sử dụng đúng dữ liệu tại mục 6, không thêm quy tắc thực tế từ bên ngoài:

1. Cùng mã tham chiếu có chứng minh cùng một lần thực hiện không? A1/A2 và B1 dùng ánh xạ nào, còn C/D khác ở điểm gì?
2. Vì sao phần người bệnh của các dòng đã xác định là 360.000, không phải 190.000? Giá trị chưa phân bổ khác số 0 thế nào?
3. Tiền người bệnh ròng 610.000 gồm những phần nào, và vì sao chưa thể coi đó là nghĩa vụ cuối cùng? Bên chi trả còn bao nhiêu chưa nhận trong mô hình?
4. Lỗi ánh xạ của C có đủ để kết luận bên chi trả từ chối và chuyển 250.000 sang người bệnh không? Vì sao?
5. Vì sao không thể dựa vào ID bản ghi mới sinh khi chạy lại để kết luận có thêm một lần thực hiện A2?
6. Kết quả A1 có thêm v2 nhưng không có chỉ định/lần thực hiện mới. Cần giữ dấu vết gì, và có được tự tăng số lượng không?

<details>
<summary>Đáp án gợi ý 6 câu hỏi tự kiểm tra</summary>

1. Cùng mã tham chiếu không chứng minh cùng lần thực hiện: A1 và A2 có hai ID phát sinh khác nhau nên vẫn giữ hai dòng. A1/A2 dùng `MAP-A/v1` nối `INT-A` với `REF-ALPHA`; B1 dùng `MAP-B/v1` nối `INT-B` với `REF-BETA`. C giữ cả `MAP-CX/v1`, `MAP-CY/v1` trong bằng chứng lỗi; không chọn một mã vì cùng phạm vi và thời gian mà không có quy tắc ưu tiên/tách. D đã hủy nên không đưa vào tập dịch vụ phân bổ.
2. A1/A2 mỗi dòng có 165.000 bên chi trả và 135.000 người bệnh; B1 có 90.000 mỗi bên. Tổng đã phân bổ 780.000 = 420.000 + 360.000, chưa phân bổ 250.000, thuần toàn lượt 1.030.000 vì D có điều chỉnh −150.000. Phần người bệnh 360.000 gồm chênh lệch giá 190.000 cộng 170.000 cơ sở tính không được phân cho bên chi trả theo giả định; chỉ lấy chênh lệch sẽ thiếu. Còn 250.000 chưa phân bổ là giá trị chưa đủ căn cứ xác định bên chịu, khác số 0 là kết quả đã xác định bằng không; chưa có con số cuối cùng cho phần C của từng bên.
3. Người bệnh đã nộp 760.000, đã hoàn 150.000, còn giữ ròng 610.000; gồm 360.000 đã cấn trừ và 250.000 tạm thu. Còn theo dõi bên chi trả 120.000 vì 420.000 đã xác định mới nhận 300.000. Không dùng tiền tạm thu làm kết luận nghĩa vụ cuối cùng của C.
4. C đang lỗi ánh xạ nội bộ, chưa có quy tắc phân bổ hợp lệ và không có bằng chứng về quyết định của bên ngoài. Giữ `MAPPING_HOLD/MULTIPLE_ACTIVE_MAPS`; quản trị danh mục sửa, người được phân quyền duyệt, đủ cấu hình mới tính lại và xét khoản tạm thu. Không chuyển 250.000 sang người bệnh để đóng lượt.
5. Kiểm tra dòng giá nguồn, lần thực hiện `OCC-SIM-A2`, chỉ định, phiên bản đối chiếu và mã yêu cầu. Nếu cùng phát sinh/cùng yêu cầu thì đây là bản ghi lặp cần chặn hoặc đưa kiểm tra, không phải lần thực hiện mới chỉ vì có ID bản ghi khác; việc sửa nguồn đã ghi phải có phê duyệt và lưu vết.
6. Giữ liên kết kết quả v1/v2, lý do, người và thời điểm điều chỉnh, cùng tham chiếu phát sinh nguồn và ảnh chụp đối chiếu nếu liên kết hành chính bị ảnh hưởng. Không tự tăng số lượng, tạo giá mới hay đổi phân bổ vì phiên bản kết quả mới không chứng minh có thêm lần thực hiện.

</details>

## Checklist trước khi xuất bản

Bảng đối chiếu đạt yêu cầu khi người kiểm tra có thể xác minh:

- [ ] Mỗi dòng nguồn còn hiệu lực được biểu diễn đúng một lần, hoặc được đánh dấu chờ/loại có lý do; không bị mất sau một phép nối bảng.
- [ ] A1 và A2 vẫn là hai lần thực hiện riêng dù cùng mã `REF-ALPHA`; lịch hẹn trùng không tạo thêm dòng.
- [ ] Giá, mã tham chiếu, ánh xạ và quy tắc phân bổ có phiên bản; thời điểm chọn phiên bản được nêu rõ.
- [ ] C có trạng thái chờ do xung đột; giá trị 250.000 chưa bị biến thành phần người bệnh hay bên chi trả.
- [ ] D có cả dòng gốc và điều chỉnh hủy; khoản hoàn 150.000 có liên kết thu gốc và bằng chứng đã hoàn.
- [ ] Giá trị thuần 1.030.000 khớp 420.000 bên chi trả đã xác định + 360.000 người bệnh đã xác định + 250.000 chưa phân bổ.
- [ ] Khoản đã nhận 300.000 của bên chi trả chỉ cấn vào A1/A2 như dữ kiện; còn 120.000 của A2/B1 được theo dõi riêng.
- [ ] Tiền người bệnh ròng 610.000 không bị báo thành toàn bộ nghĩa vụ cuối cùng; trong đó 250.000 vẫn là tạm thu.
- [ ] Chạy lại cùng yêu cầu không nhân đôi dòng; bản thay thế có liên kết bản cũ.
- [ ] Có thể đọc lịch sử mà không cần sửa dữ liệu gốc hoặc cấp quyền vượt phạm vi.

Không gọi toàn lượt là “đã hoàn tất đối chiếu” khi C còn chờ, kể cả các tổng tiền đang khớp số học. Có thể ghi rõ “đã chốt ba dòng A1, A2, B1; một dòng C1 chờ; D1 đã điều chỉnh và hoàn”.

## Kết luận

Bảng giá nội bộ trả lời cơ sở đang tính giá gì; bảng tham chiếu giúp nhận diện đối tượng đối chiếu; quy tắc phân bổ có phiên bản mới xác định phần từng bên trong phạm vi giả định. Tiền đã thu, tiền đã hoàn và tiền còn theo dõi là một lớp dữ liệu khác. Giữ các lớp này tách biệt, nối được đến từng phát sinh và dừng ở dòng thiếu căn cứ sẽ tránh tình trạng “mã đã khớp” nhưng nghĩa vụ hoặc dòng tiền vẫn sai.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra cứu cách biểu diễn dữ liệu và kiểm soát nghiệp vụ. Bộ ánh xạ, giá, công thức, trạng thái và phân quyền trong bài là thiết kế mô phỏng của bài học, không được các nguồn này xác nhận là quyền lợi bảo hiểm, chuẩn kế toán hoặc quy tắc thanh toán tại Việt Nam; bài không triển khai/gửi hồ sơ FHIR ra ngoài.

1. [HL7 FHIR R4 – ConceptMap](https://hl7.org/fhir/R4/conceptmap.html): Tra quan hệ giữa hệ mã nguồn/đích, ngữ cảnh sử dụng, phiên bản và điều kiện của ánh xạ; không đồng nhất việc ánh xạ mã với một mức giá hay cam kết trả tiền.
2. [HL7 FHIR R4 – ChargeItemDefinition](https://hl7.org/fhir/R4/chargeitemdefinition.html): Tra cấu trúc định nghĩa quy tắc áp dụng và tính giá; đối chiếu cách tách mã dịch vụ khỏi điều kiện tính giá thay đổi theo phiên bản.
3. [HL7 FHIR R4 – Invoice](https://hl7.org/fhir/R4/invoice.html): Tra cấu trúc dòng dịch vụ, số lượng và thành phần giá; dùng tham khảo cách truy vết từ tổng về chi tiết, không dùng làm bằng chứng tiền đã được nhận hoặc hoàn.
4. [HL7 FHIR R4 – AuditEvent](https://hl7.org/fhir/R4/auditevent.html): Tra nhật ký sự kiện, tác nhân và đối tượng liên quan để thiết kế bằng chứng kiểm tra truy cập và thay đổi; lịch sử sự kiện không thay cho quyết định duyệt phân bổ/hoàn.
