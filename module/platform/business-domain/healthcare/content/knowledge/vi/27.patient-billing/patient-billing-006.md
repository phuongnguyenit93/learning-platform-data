# Phân bổ từng dòng phí cho người bệnh, bảo hiểm và bên bảo lãnh

> **Trọng tâm bài học:** thiết kế phân bổ trên từng phiên bản dòng phí để giải thích rõ phần NB, BH, BL và phần chưa xác định bên chịu. **Nguyên tắc cốt lõi:** tổng phân bổ phải cân với giá trị dòng, nhưng trách nhiệm, tiền đã đối chiếu và khoản có chờ xử lý phải theo dõi riêng; mọi thay đổi cần căn cứ, phê duyệt và lịch sử truy ngược được.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Truy từ một dòng phí về hồ sơ người bệnh, lượt khám và chỉ định nguồn mà không nhầm chúng với lịch hẹn hoặc kết quả.
- Lập bảng phân bổ theo dòng có đủ người bệnh, bảo hiểm, bên bảo lãnh và phần chưa xác định; đối chiếu tổng chính xác.
- Phân biệt dự kiến, trách nhiệm đã được phê duyệt trong mô hình, tiền nhận thực tế đã đối chiếu và số dư chờ xử lý.
- Mô tả các bước tạo đề xuất, kiểm tra chứng cứ, phê duyệt, ban hành phiên bản mới và xử lý phản hồi đến muộn.
- Theo dõi hủy một dịch vụ đã thu một phần, đảo phân bổ và khoản cần hoàn mà không xóa lịch sử hoặc coi đã hoàn khi mới duyệt.
- Xác định ai được xem, đề xuất, duyệt, đối chiếu và xem lịch sử thay đổi trên từng dòng.

> **Phạm vi bài học:** phân tích nghiệp vụ viện phí trong một hệ thống vận hành cơ sở y tế. Tất cả mã, bên chi trả, số tiền, tỷ lệ, chứng cứ, phê duyệt và giao dịch dưới đây đều giả lập. Chúng không mô tả quyền lợi bảo hiểm, nghĩa vụ thanh toán hoặc quy định đang áp dụng ở bất kỳ cơ sở nào; không phải tư vấn y khoa, tài chính hay pháp lý. Các thao tác thu, hoàn, bù trừ và đảo chỉ được mô hình hóa trong sổ mô phỏng, không phải hướng dẫn thực hiện thanh toán thật.

Phân bổ viện phí không chỉ là lấy tổng tiền nhân với một tỷ lệ rồi chia cho ba bên. Mỗi dòng có nguồn phát sinh, trạng thái dịch vụ, giá phiên bản, chứng cứ xác định trách nhiệm và tiến trình thu khác nhau. Một dòng đã được phân bổ cho bảo hiểm chưa có nghĩa bảo hiểm đã chuyển tiền. Một khoản người bệnh nộp trước cũng chưa chứng minh người bệnh phải chịu toàn bộ khoản đó. Phần chưa đủ căn cứ phải được giữ riêng là **chưa xác định bên chịu**, thay vì lặng lẽ đẩy sang người bệnh hoặc bên bảo lãnh.

Bài học tập trung vào câu hỏi: **Với đúng một phiên bản dòng phí, từng bên được ghi nhận chịu bao nhiêu, dựa trên căn cứ nào, đã đối chiếu được bao nhiêu tiền và còn việc gì chưa giải quyết?** Những kỹ thuật BA nền tảng đã có trong BUSINESS_ANALYSIS không được trình bày lại; trọng tâm ở các đối tượng, ngoại lệ và kiểm soát của nghiệp vụ y tế.

## 1. Đơn vị phân bổ là dòng phí có định danh, không phải tên dịch vụ

### 1.1. Chuỗi đối tượng phải giữ tách biệt

| Đối tượng | Vai trò trong việc phân bổ | Không được suy ra |
|---|---|---|
| Hồ sơ người bệnh `PAT-SIM-041` | Liên kết định danh giả lập của đối tượng sử dụng dịch vụ | Người đứng tên hồ sơ chắc chắn là bên tự trả mọi khoản |
| Lịch hẹn `APT-SIM-108` | Giữ chỗ cho một thời điểm/tài nguyên | Có lịch hẹn đồng nghĩa đã phát sinh phí hoặc đã thực hiện dịch vụ |
| Lượt khám `ENC-SIM-024` | Ngữ cảnh vận hành của lần tiếp nhận và cung cấp dịch vụ | Một lượt khám chỉ có một dòng phí hoặc một bên chi trả |
| Chỉ định dịch vụ `ORD-SIM-A` | Nguồn yêu cầu dịch vụ; có thể liên kết dòng phí theo quy tắc mô phỏng | Chỉ định đã tạo đồng nghĩa dịch vụ hoàn tất, được bảo hiểm chấp thuận hoặc đã thanh toán |
| Kết quả `RES-SIM-A/v1` | Sản phẩm thông tin có phiên bản và quyền truy cập riêng | Có bản kết quả mới đồng nghĩa phát sinh một dòng phí mới |
| Dòng phí `F01/v1` | Đơn vị giá trị cần phân bổ và điều chỉnh | Cùng tên danh mục đồng nghĩa cùng một dòng phí |
| Phân bổ `AL-F01/v1` | Ảnh chụp trách nhiệm trên phiên bản dòng phí tương ứng | Có bản phân bổ đồng nghĩa có chứng từ nhận tiền |
| Ghi nhận thu/hoàn `RC-SIM-*` | Sự kiện tiền trong sổ mô phỏng, liên kết bên thực nộp và dòng được đối chiếu | Bên thực nộp luôn là bên chịu phí cuối cùng |

Khóa dòng phí cần bền vững. Việc sửa tên hiển thị, gộp hai hồ sơ người bệnh sau phê duyệt hoặc cập nhật thông tin người bảo lãnh không được tự tạo một dòng trùng. Ngược lại, hai lần cung cấp dịch vụ độc lập có thể dùng cùng mã danh mục nhưng phải có định danh phát sinh khác nhau.

### 1.2. Ba nhóm bên chịu và một nhóm chưa xác định

Trong mô hình bài học:

- **Người bệnh (NB):** phần đã có căn cứ giả lập và phê duyệt để ghi cho vai trò người bệnh. Không dùng NB như tài khoản mặc định để lấp số còn thiếu.
- **Bảo hiểm (BH):** phần được ghi nhận cho một tổ chức bảo hiểm và hồ sơ phản hồi cụ thể trong mô hình. Dữ liệu xác nhận hiệu lực không được đánh đồng với kết quả xét dòng phí.
- **Bên bảo lãnh (BL):** tổ chức hoặc cá nhân có cam kết giả lập được kiểm tra về đối tượng, phạm vi dịch vụ, phiên bản, thời hạn và giá trị. Chỉ có tên trong danh bạ không đủ để ghi trách nhiệm.
- **Chưa xác định (CXĐ):** giá trị chưa đủ căn cứ để gán cho bất kỳ bên nào. Đây là một nhóm kiểm soát nội bộ, **không phải một bên chi trả thật và không phải khoản phải thu của người bệnh**.

Một tổ chức có thể giữ nhiều vai trò. Vì vậy, cần lưu cả `partyId`, `payerRole` và `agreementId` hoặc `coverageRef`, không chỉ lưu chuỗi tên. Nếu có hai bảo hiểm hoặc nhiều bên bảo lãnh, tách tiếp thành các bên chi tiết. Tổng nhóm BH hoặc BL là phép cộng các phần không trùng nhau, không phải sao chép cùng một giá trị cho từng bên.

## 2. Bốn lớp giá trị không được trộn lẫn

### 2.1. Giá trị dòng phí hiệu lực

Gọi `T_i` là giá trị thuần của dòng `i` sau các điều chỉnh giá trị đã được duyệt trong sổ mô phỏng. Với một dòng còn hiệu lực và có giá trị không âm:

```text
T_i = NB_i + BH_i + BL_i + CXĐ_i
NB_i, BH_i, BL_i, CXĐ_i >= 0
```

Nếu có nhiều bên trong một nhóm, thay nhóm đó bằng tổng các bên chi tiết. Các thành phần dùng cùng đơn vị tiền và cùng cơ sở tính. Không cộng chung nhiều loại tiền khi chưa có một quy tắc chuyển đổi riêng được phê duyệt.

Quy tắc đầu vào của bài tập là số nguyên VND giả lập. Nếu cần minh họa phân chia tạo số lẻ, phải chỉ rõ cách làm tròn, thứ tự và nơi giữ chênh lệch; không tự làm tròn độc lập từng bên rồi bỏ sai lệch. Quy tắc làm tròn trong mô hình học tập không đại diện cho quy định hóa đơn hay hợp đồng thật.

### 2.2. Dự kiến phân bổ không phải trách nhiệm đã xác lập

Một công cụ tính có thể đề xuất `NB = 100.000`, `BH = 300.000` cho dòng 400.000. Nếu chưa có căn cứ và chưa được duyệt, đó chỉ là **kịch bản dự kiến**. Không đưa nó vào cột trách nhiệm đã ghi nhận, không dùng nó để gửi đòi tiền và không biến nó thành bằng chứng quyền lợi.

Nên có hai vùng riêng:

| Vùng | Mục đích | Điều kiện sử dụng |
|---|---|---|
| `proposedAllocation` | Thử quy tắc mô phỏng, so sánh phương án | Hiển thị rõ là dự kiến, chưa ghi sổ trách nhiệm |
| `effectiveAllocation` | Phản ánh phiên bản phân bổ đã qua thẩm quyền trong bài tập | Có căn cứ, người duyệt, thời điểm, phiên bản dòng và lý do |

Bản phân bổ hiệu lực vẫn có thể chứa CXĐ. **Hiệu lực của bản ghi** khác với **đã giải quyết toàn bộ trách nhiệm**. Ví dụ, một bản được duyệt có 100.000 CXĐ nhằm công khai đúng phần đang chờ xác minh, chứ không tuyên bố tất cả bên chịu đã xác định xong.

### 2.3. Trách nhiệm khác tiền đã đối chiếu

Gọi `A_i,p` là phần trách nhiệm đã ghi nhận của bên `p` trên dòng `i`. Gọi `C_i,p` là tiền thu thuần đã được đối chiếu cho chính phần đó trong sổ mô phỏng:

```text
C_i,p = tổng ghi nhận thu hợp lệ đã ghép dòng
        - tổng ghi nhận hoàn đã hoàn tất và ghép lại đúng nguồn

S_i,p = A_i,p - C_i,p
```

- `S_i,p > 0`: phần trách nhiệm đã ghi nhận nhưng chưa được bù đủ bởi tiền đối chiếu.
- `S_i,p = 0`: phần đó đã cân bằng tại thời điểm xem.
- `S_i,p < 0`: có tiền vượt phần trách nhiệm hiện hành trên chính dòng đó; phải phân loại thành khoản có/hoàn chờ xử lý, không giấu bằng cách chuyển sang bên khác.

Một khoản nhận chưa xác định được dòng hoặc bên chịu phải ở **tiền chưa ghép**, tách với CXĐ. CXĐ nói về **trách nhiệm của phí**; tiền chưa ghép nói về **nguồn tiền đã nhận nhưng chưa đối chiếu được**. Không dùng khoản thu chưa ghép để giảm ngẫu nhiên dòng phí có số dư.

Công thức tổng chỉ áp dụng trong phạm vi các dòng và các khoản thu đã ghép đang xét:

```text
Tổng phí thuần - Tổng thu thuần đã ghép
= Tổng số dư có dấu của các bên + Tổng CXĐ
```

Để người vận hành không hiểu nhầm, báo cáo còn cần tách **số dư dương theo dòng**, **khoản có chờ hoàn** và **CXĐ**. Không chỉ đưa ra một số dư ròng che mất bên đang dư và bên đang thiếu.

### 2.4. Điều chỉnh giá trị khác chuyển trách nhiệm

- **Chuyển trách nhiệm:** dòng vẫn 800.000; giảm CXĐ 100.000, tăng NB 40.000 và BL 60.000. Tổng phí không đổi, tiền đã thu cũng không đổi.
- **Điều chỉnh giá trị:** dòng giảm từ 400.000 xuống 0 do một sự kiện hủy được duyệt trong tình huống mô phỏng. Phải giảm cả tổng phí và phân bổ liên quan theo quyết định được ghi nhận.
- **Thu hoặc hoàn:** chỉ thay lớp tiền thực nhận trong sổ mô phỏng khi sự kiện hoàn tất; không sửa giá hoặc quyền chịu phí chỉ vì tiền đã tới hoặc đã rời đi.

Không gọi cả ba việc trên là “cập nhật thanh toán”. Nếu một màn hình có chung nút, hồ sơ thay đổi vẫn phải chỉ rõ đang tác động lớp nào và cần thẩm quyền nào.

## 3. Căn cứ và dữ liệu tối thiểu của một bản phân bổ

### 3.1. Căn cứ cần được liên kết, không chép tự do vào số tiền

Người phân tích cần làm rõ nguồn dữ liệu dùng cho từng quyết định:

1. Dòng phí phát sinh hợp lệ từ sự kiện vận hành nào? Đã có dòng trùng hay thay thế chưa?
2. Giá và số lượng thuộc phiên bản nào? Có điều chỉnh đã duyệt không?
3. Bên nào được đề xuất chịu? Căn cứ giả lập nào nói tới đúng người, đúng lượt, đúng dịch vụ và thời điểm?
4. Phản hồi là kiểm tra hiệu lực, dự kiến, cam kết bảo lãnh hay kết quả xét hồ sơ? Nó có phạm vi từng dòng hay cả bộ?
5. Có phần bị từ chối, còn thiếu chứng cứ, chờ làm rõ hoặc bị giới hạn trong mô hình không?
6. Ai duyệt phân bổ, ai xử lý tranh chấp và khi nào phải xem lại?

Việc BH phản hồi giảm 100.000 **không tự xác lập** NB hoặc BL phải chịu 100.000 đó. Khi chưa có căn cứ thay thế và phê duyệt tương ứng, đưa phần bị rút về CXĐ, giữ nguyên lý do và mở việc xác minh.

### 3.2. Nhóm trường dữ liệu

| Nhóm | Trường gợi ý | Ý nghĩa nghiệp vụ |
|---|---|---|
| Liên kết nguồn | `chargeLineId`, `chargeVersion`, `accountId`, `encounterId`, `orderId`, `sourceEventId` | Chứng minh phân bổ áp dụng cho đúng lần phát sinh |
| Giá trị | `currency`, `netChargeAmount`, `quantitySnapshot`, `priceVersionRef` | Cùng một cơ sở tổng cho mọi bên |
| Phiên bản phân bổ | `allocationId`, `allocationVersion`, `expectedPreviousVersion`, `supersedes` | Không ghi đè lịch sử; kiểm soát cạnh tranh |
| Bên chịu | `payerRole`, `partyId`, `agreementRef`, `assignedAmount` | Phân biệt vai trò, tổ chức và khoản chịu |
| Căn cứ | `evidenceRef`, `evidenceVersion`, `evidenceType`, `reasonCode`, `effectivePeriod` | Tra ngược được vì sao có con số đó |
| Phần chưa xác định | `unresolvedAmount`, `unresolvedReason`, `owner`, `reviewDue` | Không để CXĐ thành nơi treo vô chủ |
| Kiểm soát | `proposedBy`, `approvedBy`, `approvedAt`, `recordedAt`, `businessEffectiveAt` | Tách người đề xuất, phê duyệt và mốc hiệu lực |
| Điều chỉnh | `reversalOf`, `replacementRef`, `caseRef`, `changeReason` | Ghép đúng bản đảo, bản thay thế và hồ sơ xử lý |
| Đối chiếu tiền | Liên kết riêng tới sự kiện thu/hoàn và chi tiết ghép dòng | Không đặt “đã thu” chỉ dựa trên phân bổ |

Đây là mô hình nội bộ minh họa, không phải lược đồ FHIR hoặc một chuẩn trao đổi bắt buộc. Các dữ liệu nhạy cảm như số thẻ thật, thông tin ngân hàng, chẩn đoán hoặc bản kết quả không cần cho bài tập và không được đưa vào bộ dữ liệu giả lập.

## 4. Luồng phân bổ và các điểm dừng nghiệp vụ

```mermaid
flowchart TD
    A["Nhận dòng phí có định danh nguồn"] --> B{"Dòng và phiên bản hợp lệ?"}
    B -- Không --> X["Treo xử lý lỗi hoặc trùng; không phân bổ mới"]
    B -- Có --> C["Đọc giá trị và căn cứ đúng phiên bản"]
    C --> D["Tạo đề xuất NB - BH - BL - CXĐ"]
    D --> E{"Tổng khớp và căn cứ đủ cho từng phần đã gán?"}
    E -- Không --> R["Trả bổ sung hoặc để phần thiếu ở CXĐ"]
    R --> D
    E -- Có --> F["Người có thẩm quyền kiểm tra và duyệt"]
    F --> G{"Phiên bản nguồn còn đúng?"}
    G -- Không --> C
    G -- Có --> H["Ban hành bản phân bổ hiệu lực; giữ lịch sử"]
    H --> I["Đối chiếu tiền trên luồng riêng"]
    H --> J{"Có phản hồi hoặc điều chỉnh mới?"}
    J -- Có --> K["Mở hồ sơ thay đổi liên kết bản trước"]
    K --> C
```

### 4.1. Tiếp nhận và tính đề xuất

Kiểm tra quan hệ giữa dòng phí với lượt khám và chỉ định nguồn. Một dòng bị nghi trùng không được tự động đưa vào cả hai hồ sơ phân bổ để “xử lý sau”. Khi giá chưa xác nhận hoặc nguồn còn lỗi, bản đề xuất ở trạng thái chờ; chưa ban hành thành trách nhiệm chính thức trong mô hình.

Dịch vụ tính từ một bảng giá và giá trị BH được xét theo một cơ sở khác phải được biểu diễn riêng. Không được đổi ngầm `T_i` thành cơ sở xét BH chỉ để phép cộng cân. Nếu có phần chênh chưa rõ bên chịu, thể hiện ở CXĐ hoặc hồ sơ điều chỉnh đang chờ, không tự nhận đó là đồng chi trả của NB.

### 4.2. Duyệt và ban hành

Người duyệt kiểm tra ít nhất: đúng dòng, đúng giá trị, đúng căn cứ, đúng bên, tổng không vượt/thiếu, không áp dụng lặp cùng phần tiền. Trạng thái có thể dùng trong hệ thống mô phỏng:

- `DRAFT`: chưa trình duyệt.
- `PENDING_REVIEW`: đã trình, chưa ghi nhận làm bản hiệu lực.
- `EFFECTIVE`: bản được duyệt đang được sử dụng.
- `SUPERSEDED`: bản cũ đã có bản thay thế, vẫn xem được.
- `REVERSED`: hiệu ứng đã được đảo bằng sự kiện liên kết.

Các mã trên là quy ước nội bộ của bài, không phải các mã trạng thái FHIR. Tình trạng “còn CXĐ” nên là một thuộc tính riêng, không dùng một trường trạng thái duy nhất cho cả phê duyệt, mức hoàn tất và tiền thu.

### 4.3. Khi có nhiều nguồn chi trả

Thứ tự xét các nguồn phải là đầu vào đã được xác nhận cho tình huống, không mặc định “BH trước, BL sau, NB chịu tất cả còn lại”. Cần mô tả rõ:

- Phần nào đã được phân bổ, phần nào chỉ đang đề xuất hoặc giữ chỗ?
- Hạn mức giả lập tính theo dòng, theo lượt hay theo toàn bộ cam kết?
- Hai yêu cầu đồng thời có cùng dùng một phần hạn mức không?
- Khi hết thời gian giữ chỗ hoặc đề xuất bị hủy, ai giải phóng phần giữ đó?

Ví dụ kiểm soát đồng thời: trong một tình huống độc lập, BL có 200.000 khả dụng theo dữ liệu giả lập. Hai đề xuất cùng muốn dùng 150.000 không thể đều được duyệt trên ảnh chụp cũ. Bước phê duyệt phải kiểm tra lại khả dụng một cách nguyên tử hoặc sử dụng cơ chế giữ chỗ có định danh. Khi xung đột, một đề xuất phải tính lại; phần chưa có nguồn đã duyệt ở CXĐ. Đây là kiểm soát tính nhất quán của mô hình, không phải quy tắc bảo lãnh áp dụng thực tế.

### 4.4. Phản hồi đến muộn và ghi nhận lặp

Mọi phản hồi phải ghép bằng định danh nghiệp vụ và phiên bản, không chỉ dựa vào tên NB hoặc tổng số tiền. Nếu phản hồi của `F04/v1` đến sau khi dịch vụ đã hủy ở `F04/v2`, nó được đưa vào hàng chờ soát xét, không làm sống lại trách nhiệm của phiên bản cũ.

Một khóa xử lý lặp có thể gồm hệ thống nguồn, mã sự kiện và loại sự kiện. Nhận lại cùng một phản hồi không được tăng BH thêm lần nữa. Cùng khóa nhưng nội dung khác là xung đột cần điều tra, không phải một lần cập nhật hợp lệ. Khóa chống lặp không thay thế việc kiểm tra phiên bản nguồn trước khi duyệt.

## 5. Sản phẩm mẫu: phân bổ, nhận một phần, hủy một dòng và giải quyết CXĐ

### 5.1. Dữ kiện giả lập và ranh giới ca

Cơ sở giả lập `FAC-SIM-01` có hồ sơ `PAT-SIM-041`, lịch hẹn `APT-SIM-108`, lượt khám `ENC-SIM-024` và tài khoản nghiệp vụ `ACC-SIM-024`. Bốn chỉ định khác nhau sinh bốn dòng `F01` đến `F04`. Tên dịch vụ chỉ là DV-A, DV-B, DV-C, DV-D, không mang ý nghĩa chỉ định chuyên môn.

Có ba bên giả lập: `NB-SIM-041`, `BH-SIM-A`, `BL-SIM-B`. Các con số phân bổ ở bảng dưới là **dữ kiện đã được phê duyệt trong tình huống**, không phải kết quả suy ra từ một tỷ lệ hoặc chính sách bảo hiểm thật. Phần CXĐ có người phụ trách và hồ sơ xác minh riêng. Mọi số tiền dùng VND giả lập.

### 5.2. Mốc T0: bản phân bổ hiệu lực đầu tiên

| Dòng/phiên bản | Giá trị dòng | NB | BH | BL | CXĐ |
|---|---:|---:|---:|---:|---:|
| F01/v1, DV-A | 300.000 | 60.000 | 180.000 | 60.000 | 0 |
| F02/v1, DV-B | 800.000 | 100.000 | 400.000 | 200.000 | 100.000 |
| F03/v1, DV-C | 500.000 | 150.000 | 0 | 250.000 | 100.000 |
| F04/v1, DV-D | 400.000 | 100.000 | 200.000 | 0 | 100.000 |
| **Tổng** | **2.000.000** | **410.000** | **780.000** | **510.000** | **300.000** |

Đối chiếu: 410.000 + 780.000 + 510.000 + 300.000 = 2.000.000. Ba nhóm bên chịu mới có 1.700.000 trách nhiệm được ghi nhận. Không hiển thị 300.000 CXĐ như khoản người bệnh phải trả.

Thông tin tiền đã hoàn tất đối chiếu trong sổ mô phỏng tại T0:

| Dòng | Tiền từ NB đã ghép | Tiền từ BH đã ghép | Tiền từ BL đã ghép | Tổng thu đã ghép |
|---|---:|---:|---:|---:|
| F01 | 60.000 | 180.000 | 60.000 | 300.000 |
| F02 | 100.000 | 200.000 | 100.000 | 400.000 |
| F03 | 150.000 | 0 | 140.000 | 290.000 |
| F04 | 100.000 | 120.000 | 0 | 220.000 |
| **Tổng** | **410.000** | **500.000** | **300.000** | **1.210.000** |

Ở T0 chưa có khoản hoàn. Phần trách nhiệm đã ghi nhận nhưng chưa được bù đủ là:

- BH: 780.000 - 500.000 = 280.000.
- BL: 510.000 - 300.000 = 210.000.
- NB: 410.000 - 410.000 = 0.
- CXĐ: 300.000, vẫn là việc xác minh riêng.

Tổng chênh lệch giữa phí và thu là 790.000 = 490.000 trách nhiệm chưa được bù + 300.000 CXĐ. Không báo “NB còn nợ 790.000”.

### 5.3. Mốc T1a: hủy DV-D đã thu 220.000, chưa hoàn tiền

Giả định tình huống: DV-D chưa được cung cấp; hồ sơ hủy `CAN-SIM-04` đã được người có thẩm quyền chấp thuận và quyết định **giảm toàn bộ dòng F04 về 0**, không giữ khoản phí nào. Đây là dữ kiện riêng của bài, không phải quy tắc hoàn tiền phổ quát.

Hệ thống tạo `F04/v2` với giá trị 0 và bản phân bổ thay thế bằng 0. Bản `F04/v1`, phân bổ cũ và các sự kiện thu được giữ nguyên để truy vết. Hiệu ứng đảo liên kết dòng cũ:

| Thành phần bị đảo | Giá trị đảo có dấu |
|---|---:|
| Giá trị dòng F04 | -400.000 |
| Trách nhiệm NB | -100.000 |
| Trách nhiệm BH | -200.000 |
| Trách nhiệm BL | 0 |
| CXĐ | -100.000 |

Bản đảo là sự kiện có dấu để giải thích biến động; không phải một dòng dịch vụ mới có giá âm để thu tiền. Hệ thống chọn cách tổng hợp từ chuỗi sự kiện hoặc từ phiên bản hiện hành, nhưng không cộng cả hai cách vào cùng báo cáo.

Sau khi giảm phí, tiền 220.000 vẫn nằm trong lịch sử thu. Chỉ mới duyệt hủy thì **chưa được ghi “đã hoàn 220.000”**. Hệ thống mô phỏng ghi nhận:

| Khoản trên F04 | Trách nhiệm hiện hành | Thu thuần chưa hoàn | Kết quả kiểm soát |
|---|---:|---:|---|
| NB | 0 | 100.000 | Khoản có 100.000 chờ xử lý hoàn về đúng nguồn giả lập |
| BH | 0 | 120.000 | Khoản có 120.000 chờ xử lý hoàn/đối chiếu theo hồ sơ giả lập |
| Phần BH chưa thu trước đó | Giảm 80.000 về 0 | Không có tiền nhận | Xóa hiệu ứng phải thu bằng bản đảo, không tạo hoàn tiền 80.000 |
| CXĐ trước đó | Giảm 100.000 về 0 | Không phải tiền | Đóng phần CXĐ theo hồ sơ hủy, không ghi một khoản hoàn 100.000 |

Trên ba dòng còn lại, trách nhiệm đang ghi nhận là NB 310.000, BH 580.000, BL 510.000; tổng 1.400.000. CXĐ còn 200.000. Tổng phí hiện hành là 1.600.000.

Báo cáo ở T1a phải cho thấy đồng thời:

- Trách nhiệm dương chưa được bù trên các dòng còn lại: 410.000, gồm BH 200.000 và BL 210.000.
- CXĐ còn 200.000.
- Khoản có trên F04 chờ hoàn: 220.000.
- Thu thuần chưa hoàn vẫn 1.210.000.

Đối chiếu có dấu: 1.600.000 - 1.210.000 = 390.000 = 410.000 + 200.000 - 220.000. Số 390.000 không thay thế ba nhóm công việc trên. Đặc biệt, không tự bù 120.000 BH đang dư ở F04 vào BH còn thiếu ở F02 nếu chưa có quyết định và hồ sơ bù trừ được phép trong tình huống.

### 5.4. Mốc T1b: sự kiện hoàn giả lập đã hoàn tất

Dữ kiện tiếp theo: hai sự kiện hoàn trong sổ mô phỏng được xác nhận hoàn tất, liên kết chính xác các khoản thu gốc của F04, gồm 100.000 từ NB và 120.000 từ BH. Không có bù trừ sang dòng khác. Không có hướng dẫn tài khoản nhận hay thao tác chuyển tiền thật.

Khi đó:

```text
Tổng tiền nhận ban đầu             = 1.210.000
Tổng hoàn đã hoàn tất              =   220.000
Thu thuần còn lại                  =   990.000
Phí hiện hành                     = 1.600.000
Chênh lệch phí - thu thuần         =   610.000
                                  = 410.000 trách nhiệm chưa bù
                                    + 200.000 CXĐ
```

Nếu hồ sơ hoàn mới được duyệt hoặc sự kiện hoàn báo lỗi, không được dùng con số thu thuần 990.000. Giữ trạng thái thực tế và nêu việc đang chờ. Nhận lại cùng thông báo hoàn đã hoàn tất không tạo thêm lần giảm 220.000.

### 5.5. Mốc T2: giải quyết 200.000 CXĐ bằng căn cứ mới

Đề bài cung cấp thêm hai quyết định giả lập đã được duyệt:

1. Trên F02, chuyển 100.000 CXĐ thành NB 40.000 và BL 60.000.
2. Trên F03, chuyển 100.000 CXĐ thành BH 100.000.

Giá trị phí không đổi; không phát sinh thêm tiền thu. Các bản phân bổ mới liên kết bản cũ và căn cứ mới. F04 vẫn ở phiên bản hủy giá trị 0.

| Dòng hiện hành | Giá trị dòng | NB | BH | BL | CXĐ |
|---|---:|---:|---:|---:|---:|
| F01 | 300.000 | 60.000 | 180.000 | 60.000 | 0 |
| F02 | 800.000 | 140.000 | 400.000 | 260.000 | 0 |
| F03 | 500.000 | 150.000 | 100.000 | 250.000 | 0 |
| F04, đã hủy | 0 | 0 | 0 | 0 | 0 |
| **Tổng** | **1.600.000** | **350.000** | **680.000** | **570.000** | **0** |

Thu thuần sau hoàn không đổi so với T1b: NB 310.000, BH 380.000, BL 300.000. Vì không có khoản dư và không có tiền chưa ghép trong ca này:

| Bên | Trách nhiệm hiện hành | Thu thuần đã ghép | Chưa được bù |
|---|---:|---:|---:|
| NB | 350.000 | 310.000 | 40.000 |
| BH | 680.000 | 380.000 | 300.000 |
| BL | 570.000 | 300.000 | 270.000 |
| **Tổng** | **1.600.000** | **990.000** | **610.000** |

Việc CXĐ bằng 0 chỉ nói **trách nhiệm trong mô hình đã được phân bổ hết**. Nó không nói đã thu đủ, đã đối chiếu xong với mọi bên hoặc hồ sơ đã có thể đóng theo tất cả điều kiện khác.

### 5.6. Dấu vết cần giữ để tái dựng ca

Một người kiểm tra được cấp quyền phải đi được từ F04 hiện hành về hồ sơ hủy, bản phân bổ cũ, bản đảo, hai khoản thu gốc và hai sự kiện hoàn. Từ F02 hoặc F03 phải thấy được giá trị CXĐ trước đây, bằng chứng giải quyết, người đề xuất, người duyệt và phần trách nhiệm đã chuyển từ CXĐ sang từng bên; đây không phải sự kiện chuyển tiền.

Không sửa T0 thành như thể phân bổ T2 đã tồn tại từ đầu. Một báo cáo “tại T0” phải tái dựng số liệu theo dữ liệu có hiệu lực và đã được ghi nhận tại mốc tương ứng, kèm cách xử lý điều chỉnh hồi tố nếu hệ thống có. Mốc hiệu lực nghiệp vụ và mốc hệ thống ghi nhận cần tách để giải thích phản hồi đến muộn.

### 5.7. Sản phẩm đầu ra và lý do thiết kế

Bộ đầu ra của ca gồm các bảng hiện hành ở T0–T2, chuỗi bản phân bổ thay thế/đảo, liên kết thu–hoàn theo nguồn và bộ tiêu chí nghiệm thu dưới đây. Đây là sản phẩm phân tích nghiệp vụ cho sổ mô phỏng, không phải chứng từ thanh toán thật.

| Điểm thiết kế | Cách áp dụng trong ca | Vì sao cần |
|---|---|---|
| Phân bổ theo dòng và phiên bản | F04/v2 bằng 0 liên kết F04/v1 và CAN-SIM-04 | Không làm mất căn cứ ban đầu hoặc cộng cả bản cũ và bản mới |
| Tách phí, trách nhiệm và tiền | T1a giảm phí 400.000 nhưng chưa giảm thu 220.000 | Không đánh dấu hoàn tất một sự kiện tiền chưa xảy ra |
| Tách CXĐ, số dư dương và khoản có | T1a hiển thị riêng 200.000, 410.000 và 220.000 | Tránh số ròng 390.000 che mất ba nhóm công việc |
| Phê duyệt và kiểm tra phiên bản | Bản giải quyết CXĐ ở T2 trỏ căn cứ mới và bản trước | Không để phản hồi cũ ghi đè bản hủy hoặc hai người tiêu cùng một phần CXĐ |

| Mã | Given – trạng thái đầu vào | When – sự kiện mô phỏng | Then – kết quả cần nghiệm thu |
|---|---|---|---|
| AC-01 | Bốn dòng T0 và các khoản thu đã ghép ở mục 5.2 | Lập báo cáo T0 | Tổng phí 2.000.000, trách nhiệm 1.700.000, CXĐ 300.000, thu 1.210.000; không gán chênh lệch 790.000 cho NB |
| AC-02 | F04/v1 có phí 400.000 và thu 220.000 | CAN-SIM-04 được duyệt, chưa có hoàn hoàn tất | F04/v2 và phân bổ hiện hành bằng 0; thu toàn ca vẫn 1.210.000, khoản có F04 là 220.000 |
| AC-03 | T1a, hai khoản hoàn tham chiếu đúng hai nguồn thu F04 | Hai sự kiện hoàn hoàn tất được ghi nhận một lần | Thu toàn ca còn 990.000, khoản có F04 bằng 0; bản cũ và sự kiện tiền vẫn truy được |
| AC-04 | T1b, CXĐ F02/F03 mỗi dòng 100.000 | Hai quyết định T2 được duyệt đúng phiên bản | NB 350.000, BH 680.000, BL 570.000, CXĐ 0; phí 1.600.000 và thu 990.000 không đổi |
| AC-05 | F04/v2 đã hủy hoặc đã có mã sự kiện hoàn hoàn tất | Nhận phản hồi F04/v1 đến muộn hoặc gửi lại sự kiện hoàn | Phản hồi cũ chờ soát xét; sự kiện hoàn lặp không có hiệu ứng lần hai; không làm sống lại F04 |
| AC-06 | Tài khoản đối chiếu chỉ có quyền xem dữ liệu tiền của ca | Yêu cầu sửa phân bổ hoặc mở nội dung kết quả | Từ chối ngoài quyền và ghi nhật ký; không đổi số tiền hoặc mở dữ liệu chuyên môn |

## 6. Các ngoại lệ đặc thù cần thiết kế

### 6.1. Đặt trùng lịch, sau đó phát hiện hai dòng phí giống nhau

Hai lịch hẹn cùng người, cùng khung giờ không tự chứng minh có hai dịch vụ hoặc chỉ có một dịch vụ. Hệ thống mở hồ sơ nghi trùng; kiểm tra sự kiện tiếp nhận, chỉ định và nguồn tạo dòng. Chỉ sau quyết định hợp lệ mới hủy/đảo đúng dòng thừa. Không đơn giản chia một khoản thu cho cả hai dòng để làm mỗi dòng trông cân bằng.

Nếu thông báo phát sinh từ cùng một chỉ định bị gửi lại, khóa chống lặp cần ngăn tạo dòng lần hai. Nếu hai chỉ định độc lập được xác nhận hợp lệ, không gộp dòng chỉ vì trùng mã danh mục. Cả hai tình huống phải được kiểm chứng bằng dữ liệu giả lập, không suy luận từ tên dịch vụ.

### 6.2. Gộp hồ sơ người bệnh trùng

Gộp sau phê duyệt có lưu vết chỉ thay quan hệ định danh theo phương án được duyệt. Phải giữ mã hồ sơ trước gộp, hồ sơ đích và lịch sử liên kết. Không tự cộng lại tiền đã thu như một lần thu mới, không chuyển mọi trách nhiệm sang bên bảo lãnh của hồ sơ đích và không xóa hồ sơ đối chiếu cũ.

Nếu hai hồ sơ có cam kết BL khác nhau, phân bổ liên quan được đưa vào việc rà soát phạm vi chứng cứ. Người thực hiện gộp định danh không mặc nhiên có quyền sửa trách nhiệm phí hoặc duyệt hoàn. Hồ sơ nào cần xem lại phải có chủ xử lý; phần chưa được xác lập lại vẫn được biểu diễn rõ, không gán mặc định.

### 6.3. Điều chỉnh kết quả có phiên bản

Kết quả `RES-SIM-A/v2` phải liên kết bản trước theo quy trình quản lý kết quả và quyền truy cập. Sự xuất hiện của v2 không tự động làm tăng giá, tạo thêm chỉ định hoặc đổi bên chịu phí. Nếu sự kiện điều chỉnh có tác động viện phí theo giả định của một tình huống, cần hồ sơ đánh giá tác động riêng, người phê duyệt phù hợp và liên kết dòng tài chính bị tác động.

Nhân viên phân bổ chỉ cần thông tin vận hành tối thiểu như mã kết quả, phiên bản và tình trạng liên quan; không cần đọc nội dung chuyên môn để tự quyết định khoản chi trả. Bài này không xét đúng sai lâm sàng hay hướng dẫn chẩn đoán, điều trị.

### 6.4. Rút xác nhận hoặc giảm phần đã ghi cho BH/BL

Giữ nguyên chứng cứ cũ cùng phiên bản; ghi phản hồi mới và lý do thay đổi. Nếu phần giảm chưa có bên thay thế được xác lập, chuyển về CXĐ trong một bản điều chỉnh được duyệt. Khoản thu trước đó có thể tạo khoản có theo dòng; không tự chuyển tiền hoặc trách nhiệm sang NB để xóa cảnh báo.

Nếu người bệnh đang tranh chấp phần phân bổ, trạng thái tranh chấp và việc có được tiếp tục thao tác tài chính nào phải là quy tắc riêng do chủ nghiệp vụ xác nhận. Không suy từ “đã ban hành bảng kê” thành “trách nhiệm không thể thay đổi”.

### 6.5. Một khoản nhận bao phủ nhiều dòng hoặc nhiều lượt

Cần bảng ghép tiền với các dòng đích và số tiền từng phần. Tổng ghép không vượt giá trị thu hợp lệ sau hoàn; cùng một phần tiền không được ghép hai lần. Phần chưa rõ để ở tiền chưa ghép, kèm chủ xử lý. Không dùng tổng nhận của toàn tài khoản để kết luận mọi dòng đã được chi trả đầy đủ.

Một khoản nhận từ tổ chức X cho vai trò BH không được tự ghép vào phần BL của cùng tổ chức X chỉ vì trùng `partyId`. Việc điều chuyển vai trò hoặc bù trừ, nếu có trong kịch bản, cần một sự kiện điều chỉnh và phê duyệt riêng.

## 7. Quyền truy cập và tách nhiệm vụ

Ma trận sau là một phương án mô phỏng để người học kiểm chứng, không phải quy định nhân sự bắt buộc:

| Vai trò | Được làm trong phạm vi công việc | Không mặc nhiên được làm |
|---|---|---|
| Tiếp nhận | Kiểm tra liên kết hồ sơ, lịch hẹn, lượt khám; xem tóm tắt tình trạng phí cần thiết | Duyệt phần BH/BL, sửa tiền nhận hoặc đọc toàn bộ kết quả |
| Nhân viên xử lý BH/BL | Xem dòng và căn cứ tối thiểu được giao; lập đề xuất phân bổ | Tự duyệt đề xuất của mình hoặc tự xác nhận đã nhận tiền |
| Người duyệt viện phí | Xem lý do, tổng kiểm soát và tác động; duyệt theo phạm vi được cấp | Xóa lịch sử, duyệt vượt phạm vi hoặc bỏ qua xung đột phiên bản |
| Nhân viên đối chiếu tiền | Ghép các sự kiện tiền mô phỏng với dòng/bên theo hồ sơ hợp lệ | Tự đổi phần trách nhiệm để khớp khoản tiền nhận |
| Bộ phận xử lý hoàn | Lập hoặc cập nhật hồ sơ hoàn theo thẩm quyền trong mô hình | Đánh dấu hoàn tất khi chỉ có quyết định duyệt |
| Kiểm soát viên | Đọc lịch sử trong phạm vi được giao, tái dựng biến động | Sửa số tiền hoặc phát hành phân bổ thay thế |
| Người bệnh/bên chi trả | Xem bản giải thích hoặc trích xuất được phép, đúng đối tượng/phạm vi | Xem dữ liệu người khác, chứng cứ nội bộ hoặc toàn bộ hồ sơ chuyên môn |

Quyền phải kiểm tra ở dịch vụ xử lý dữ liệu, không chỉ ẩn nút trên giao diện. Nhật ký cần ghi người truy cập/thay đổi, phạm vi, hành động và kết quả. Liên kết tải chứng cứ cũng phải được kiểm soát như màn hình chính. Trong bộ dữ liệu học tập chỉ dùng mã và chứng cứ giả lập; không dùng tài liệu người bệnh thật để thử chức năng.

Bảng kê giải thích cho NB nên chỉ nêu các dòng được phép xem, phần trách nhiệm, CXĐ, khoản đã đối chiếu, tình trạng điều chỉnh và đầu mối làm rõ trong mô hình. Không gửi nguyên bộ hồ sơ kỹ thuật của BH/BL hoặc bản kết quả chỉ vì cùng nằm trong tài khoản viện phí.

## 8. Quy tắc kiểm tra có thể dùng để nghiệm thu nghiệp vụ

| Mã | Quy tắc trong mô hình | Biểu hiện cần chặn hoặc cảnh báo |
|---|---|---|
| PB-01 | Tổng NB + BH + BL + CXĐ bằng giá trị thuần từng dòng hiệu lực | Dòng thiếu hoặc vượt tổng dù tổng cả lượt vô tình cân |
| PB-02 | Chỉ một bản phân bổ hiệu lực cho cùng dòng/phiên bản tại một mốc | Hai bản cùng được cộng vào báo cáo hiện hành |
| PB-03 | Mỗi phần trách nhiệm có bên và căn cứ/phiên bản truy được | Chỉ lưu tỷ lệ hoặc ghi chú “đã duyệt” không xác định nguồn |
| PB-04 | CXĐ không phải bên thật, có chủ xử lý và lý do | CXĐ bị tính vào khoản NB phải chịu hoặc không ai xử lý |
| PB-05 | Phân bổ, điều chỉnh giá và sự kiện tiền là ba lớp tách | Duyệt phân bổ làm tăng tiền nhận hoặc hủy phí làm ghi hoàn ngay |
| PB-06 | Thu/hoàn được ghép theo dòng, nguồn và định danh sự kiện | Một khoản thu/hoàn bị dùng hai lần hoặc hoàn vượt nguồn còn hợp lệ |
| PB-07 | Bản thay thế kiểm tra phiên bản nguồn ở lúc duyệt | Đề xuất dựa trên dòng đã hủy vẫn được ban hành |
| PB-08 | Trùng sự kiện không tạo hiệu ứng lần hai | Phản hồi BH gửi lại làm tăng trách nhiệm hoặc tiền nhận |
| PB-09 | Thay đổi đã duyệt có trước/sau, lý do, người và căn cứ | Ghi đè số cũ, không tái dựng được mốc trước |
| PB-10 | Khoản có, số dư dương và CXĐ hiển thị tách | Chỉ báo số dư ròng, che mất khoản cần hoàn và việc chưa xác định |
| PB-11 | Gộp hồ sơ và điều chỉnh kết quả không tự đổi tài chính | Tiền bị nhân đôi, thêm phí hoặc đổi bên chịu không có quyết định riêng |
| PB-12 | Quyền xem và quyền hành động đúng phạm vi, có tách đề xuất/duyệt | Nhân viên bất kỳ xem mọi chứng cứ hoặc tự duyệt thay đổi của mình |

Không đóng hồ sơ chỉ dựa vào “tổng tiền bằng nhau”. Một dòng có NB dư 100.000 và BL thiếu 100.000 vẫn còn hai việc nghiệp vụ, dù số dư ròng bằng 0. CXĐ bằng 0 cũng chưa chứng minh tiền đã nhận đủ.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Lấy toàn bộ phí trừ tiền nhận rồi gán cho NB | Trộn trách nhiệm với tiền và CXĐ, khiến NB bị ghi thêm phần chưa có căn cứ | Tách cột NB/BH/BL/CXĐ và tiền đã ghép; tại T0 giữ 300.000 CXĐ, không ghi NB 790.000 |
| Đánh dấu BH đã trả vì phân bổ BH được duyệt | Dùng một trạng thái cho phê duyệt và sự kiện tiền, che thiếu đối chiếu | Giữ trạng thái phân bổ riêng, chỉ cập nhật thu từ sự kiện tiền hoàn tất có liên kết |
| Hủy F04 thì tự ghi hoàn 400.000 | Nhầm giá trị dòng với tiền đã nhận, tạo hoàn vượt nguồn mô phỏng | Đảo phân bổ 400.000 nhưng khoản có chỉ là 220.000 đã thu; chờ sự kiện hoàn hoàn tất |
| Chỉ hiển thị số ròng 390.000 tại T1a | Bù trừ ngầm giữa dòng/bên, che phần dư cần xử lý | Hiển thị 410.000 số dư dương, 200.000 CXĐ và 220.000 khoản có theo đúng dòng và bên |
| Áp phản hồi F04/v1 sau khi F04/v2 đã hủy | Chỉ ghép theo mã dòng, bỏ kiểm tra phiên bản | Kiểm tra phiên bản ở lúc duyệt; phản hồi cũ vào hàng chờ soát xét, không tăng trách nhiệm |
| Tính lại thu sau gộp hồ sơ hoặc tạo phí khi kết quả có v2 | Dùng thay đổi định danh/thông tin như một sự kiện tiền hoặc dịch vụ mới | Giữ định danh nguồn, liên kết trước–sau; chỉ đổi tài chính khi có hồ sơ tác động được duyệt riêng |
| Cho người đề xuất tự duyệt vì màn hình đã kiểm tra tổng | Nhầm phép cộng cân với kiểm soát thẩm quyền, làm mất kiểm tra độc lập | Kiểm tra quyền tại dịch vụ; tách người đề xuất và duyệt trong mô hình, lưu cả hai định danh |

## Bài thực hành

Các bài sau độc lập với ca ở mục 5, không cộng số liệu giữa các ca. Không suy ra tỷ lệ hoặc quy định chi trả ngoài dữ kiện đề bài.

### Bài A: phát hiện phần chưa xác định và đối chiếu tiền

Ba dòng giả lập đã có phân bổ được duyệt:

| Dòng | Giá trị | NB | BH | BL | CXĐ | Thu NB | Thu BH | Thu BL |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| X1 | 250.000 | 50.000 | 100.000 | 50.000 | 50.000 | 50.000 | 80.000 | 40.000 |
| X2 | 450.000 | 100.000 | 200.000 | 0 | 150.000 | 70.000 | 120.000 | 0 |
| X3 | 300.000 | 80.000 | 120.000 | 100.000 | 0 | 80.000 | 100.000 | 60.000 |

Yêu cầu:

1. Kiểm tra cân từng dòng và cả ba dòng. Tính trách nhiệm từng nhóm, CXĐ và thu đã ghép.
2. Tính phần trách nhiệm chưa được bù theo bên và phần chênh lệch tổng phí trừ thu. Giải thích vì sao hai số này không bằng nhau khi còn CXĐ.
3. Một bản xuất ghi “NB còn phải chịu toàn bộ phần chưa thu”. Chỉ ra lỗi và đề xuất các cột thay thế.
4. Có quyết định giả lập mới giảm X2 đi 50.000, toàn bộ phần giảm lấy từ CXĐ; không thay trách nhiệm các bên và chưa có sự kiện tiền mới. Lập phiên bản mới, chỉ ra tổng nào thay đổi, tổng nào giữ nguyên.

### Bài B: hai người cùng sửa một phân bổ

Dòng Y1/v3 có tổng 600.000: NB 100.000, BH 300.000, BL 0, CXĐ 200.000. Chuyên viên A đề xuất đưa 200.000 CXĐ sang BL dựa trên căn cứ giả lập `EV-A/v1`. Chuyên viên B, cũng từ bản v3, đề xuất đưa 100.000 CXĐ sang BH dựa trên `EV-B/v1`. Đề xuất A được duyệt trước và trở thành bản v4. Chưa có sự kiện thu hoặc hoàn nào.

Hãy mô tả vì sao không thể áp thêm đề xuất B một cách máy móc; trạng thái trả về cho B; dữ liệu cần đọc lại; và bằng chứng nào cần được người có thẩm quyền xét trước khi có bản mới. Không tự quyết định EV-A hay EV-B có giá trị cao hơn khi đề chưa cung cấp quy tắc đó.

### Bài C: sự kiện kết quả và phí

Dịch vụ Z1 có dòng phí 200.000 đã phân bổ NB 50.000, BH 150.000; tiền đã ghép NB 50.000, BH 100.000. Kết quả giả lập được thay từ v1 sang v2, có lưu bản cũ. Không có quyết định thay đổi giá hoặc hủy dịch vụ.

Hãy xác định những tổng tiền nào phải giữ nguyên; liệt kê liên kết phiên bản cần giữ; nêu vì sao không được tự hoàn 150.000, thêm một phí 200.000 hoặc tự mở quyền xem nội dung kết quả cho nhân viên đối chiếu tiền. Chỉ phân tích vận hành, không đánh giá nội dung chuyên môn.

### Bài D: thiết kế bộ nghiệm thu sau gộp và hủy dòng trùng

Hai lịch hẹn giả lập `APT-D1`, `APT-D2` thuộc hai hồ sơ `PAT-D1`, `PAT-D2` nghi trùng. Hai dòng `D1/v1`, `D2/v1` cùng giá 300.000, mỗi dòng có NB 100.000, BL 100.000, CXĐ 100.000; BH bằng 0. Tiền đã ghép: D1 có NB 100.000; D2 có NB 80.000 và BL 50.000. Không có tiền chưa ghép hoặc hoàn trước đó.

Đề bài cung cấp hai quyết định riêng đã được duyệt: gộp PAT-D2 vào PAT-D1 có bảng liên kết cũ–mới; sau xác minh nguồn, D2 là dòng thừa và được hủy toàn bộ bằng D2/v2 giá trị 0. D1 giữ nguyên. Hồ sơ hoàn cho D2 mới được duyệt; sau đó lần lượt nhận sự kiện hoàn NB 80.000 hoàn tất, cùng thông báo này gửi lại, rồi sự kiện hoàn BL 50.000 báo lỗi. Không cho phép bù trừ sang D1; chưa có quyết định giải quyết CXĐ D1.

Đầu ra: (1) bảng phí, NB/BH/BL/CXĐ, thu thuần, khoản có theo dòng ở trước hủy, sau hủy và sau ba thông báo hoàn; (2) danh sách liên kết phải giữ sau gộp; (3) bốn tiêu chí Given–When–Then về quyền, chống lặp, hoàn lỗi và không tự chuyển CXĐ cho NB. Chỉ lập bản ghi mô phỏng, không thực hiện thu/hoàn thật.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài A–D</summary>

**Bài A.** Mỗi dòng đều cân: X1 = 250.000, X2 = 450.000, X3 = 300.000. Tổng phí 1.000.000; NB 230.000, BH 420.000, BL 150.000, CXĐ 200.000. Thu đã ghép NB 200.000, BH 300.000, BL 100.000, tổng 600.000.

Trách nhiệm chưa được bù: NB 30.000, BH 120.000, BL 50.000, tổng 200.000. Chênh phí–thu là 400.000 = 200.000 trách nhiệm chưa bù + 200.000 CXĐ; không có khoản có trong ca này. Bản xuất gán toàn bộ 400.000 cho NB sai vì chưa xác lập trách nhiệm cho 200.000 CXĐ và bỏ qua phần đã ghi cho BH/BL. Thay bằng các cột trách nhiệm, thu thuần, số dư dương, khoản có theo từng bên và CXĐ riêng.

Phiên bản mới X2/v2 có phí 400.000, NB 100.000, BH 200.000, BL 0, CXĐ 100.000, liên kết X2/v1 và quyết định giảm 50.000. Tổng phí còn 950.000, CXĐ 150.000, chênh phí–thu 350.000. Trách nhiệm ba nhóm, thu 600.000 và phần trách nhiệm chưa bù 200.000 giữ nguyên vì đề chỉ giảm phần CXĐ, không có sự kiện tiền mới. Không cộng X2/v1 và X2/v2 vào tổng hiện hành.

**Bài B.** Sau A, v4 là NB 100.000, BH 300.000, BL 200.000, CXĐ 0. B vẫn dựa trên v3; nếu cộng cơ học sẽ dùng lại phần CXĐ đã phân bổ, làm vượt tổng hoặc tạo CXĐ âm. Trả trạng thái nghiệp vụ “xung đột phiên bản, cần soát xét”, không âm thầm ban hành.

B phải đọc lại phiên bản phân bổ, dòng phí và giá trị hiện hành, căn cứ EV-A/v1 và EV-B/v1, phạm vi đã được duyệt, người/thời điểm duyệt và các hồ sơ thay đổi đang mở. Người có thẩm quyền xét hiệu lực và khả năng chồng lấn chứng cứ theo quy tắc được cung cấp thêm. Có thể yêu cầu bổ sung hoặc lập đề xuất thay thế dựa trên v4; chưa đủ dữ kiện để chọn BH hay BL hoặc tự phát hành v5. Phí 600.000 và tiền không đổi trong lúc chờ vì xung đột chưa phải quyết định mới.

**Bài C.** Giữ phí 200.000, NB 50.000, BH 150.000, BL/CXĐ 0; thu NB 50.000 và BH 100.000, tổng 150.000; phần BH chưa bù 50.000. Bản kết quả v2 không phải một sự kiện tiền hay quyết định giá nên không có căn cứ giảm thu hoặc thêm phí.

Giữ mã kết quả và v1/v2, liên kết thay thế, chỉ định nguồn, lượt khám, hồ sơ người bệnh, dòng phí/phiên bản phân bổ và sự kiện thu đã ghép. Nhật ký sửa kết quả lưu tác nhân, thời điểm, lý do theo phạm vi được cấp. Nhân viên đối chiếu chỉ thấy thông tin vận hành cần thiết; liên kết tới v2 không tự mở quyền đọc nội dung chuyên môn. Không tự hoàn 150.000 vì chưa có hồ sơ tác động viện phí hay sự kiện hoàn hợp lệ.

**Bài D.** Đơn vị VND giả lập, BH luôn bằng 0. Bảng kiểm soát:

| Mốc | Dòng | Phí | NB | BL | CXĐ | Thu thuần NB / BL | Khoản có NB / BL |
|---|---|---:|---:|---:|---:|---:|---:|
| Trước hủy | D1/v1 | 300.000 | 100.000 | 100.000 | 100.000 | 100.000 / 0 | 0 / 0 |
| Trước hủy | D2/v1 | 300.000 | 100.000 | 100.000 | 100.000 | 80.000 / 50.000 | 0 / 0 |
| Sau hủy | D1/v1 | 300.000 | 100.000 | 100.000 | 100.000 | 100.000 / 0 | 0 / 0 |
| Sau hủy | D2/v2 | 0 | 0 | 0 | 0 | 80.000 / 50.000 | 80.000 / 50.000 |
| Sau ba thông báo | D1/v1 | 300.000 | 100.000 | 100.000 | 100.000 | 100.000 / 0 | 0 / 0 |
| Sau ba thông báo | D2/v2 | 0 | 0 | 0 | 0 | 0 / 50.000 | 0 / 50.000 |

Trước hủy: phí 600.000, thu 230.000, trách nhiệm chưa bù 170.000, CXĐ 200.000, không có khoản có. Sau hủy: phí 300.000, thu vẫn 230.000; số dư dương D1 là BL 100.000, CXĐ D1 100.000, khoản có D2 130.000; đối chiếu 70.000 = 100.000 + 100.000 − 130.000. Sau ba thông báo: hoàn hoàn tất duy nhất 80.000, thu thuần 150.000, khoản có BL D2 50.000 còn chờ; đối chiếu 150.000 = 100.000 + 100.000 − 50.000. Thông báo lặp không giảm thu lần hai, hoàn BL báo lỗi không được coi là đã hoàn.

Giữ ánh xạ PAT-D2→PAT-D1, quyết định/người duyệt gộp, hai lịch hẹn, nguồn chỉ định của D1/D2, quyết định hủy, D2/v1→v2, các bản phân bổ/đảo, mã thu gốc, từng mã hoàn và trạng thái. Gộp định danh không tự gộp vai trò BL hoặc nhân đôi tiền.

1. Given người chỉ có quyền gộp định danh, When họ duyệt hoàn, Then từ chối và ghi nhật ký vì ngoài quyền.
2. Given mã hoàn NB đã hoàn tất 80.000, When nhận lại cùng mã và nội dung, Then thu thuần giữ 150.000, không phát sinh hiệu ứng mới.
3. Given hoàn BL 50.000 báo lỗi, When lập báo cáo, Then khoản có 50.000 vẫn chờ xử lý với chủ phụ trách; không giảm thu.
4. Given CXĐ D1 100.000 chưa có quyết định mới, When hoàn D2 đã được xử lý một phần, Then CXĐ D1 và trách nhiệm NB D1 giữ nguyên vì hai việc độc lập.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao có thông tin bảo hiểm còn hiệu lực chưa đủ để phân bổ mọi dòng cho BH?
2. Một bảng phân bổ đã được duyệt có thể còn CXĐ không? Cần hiển thị và quản lý thế nào?
3. Khi BH giảm phần đã xác nhận, vì sao NB không tự động chịu phần giảm đó?
4. Phân biệt 100.000 CXĐ với 100.000 tiền nhận chưa ghép.
5. Sau khi hủy toàn bộ một dòng đã thu một phần, vì sao phải tách phần trách nhiệm bị đảo và khoản tiền cần hoàn?
6. Tại T1a của ca xuyên suốt, số dư ròng 390.000 che mất những công việc nào nếu hiển thị riêng nó?
7. Vì sao gộp hồ sơ người bệnh không được tự đổi cam kết BL hoặc tạo lại các khoản thu?
8. Dữ liệu nào giúp ngăn phản hồi cũ làm sống lại một dòng phí đã hủy?
9. Vì sao cùng một tổ chức ở vai trò BH và BL vẫn cần phân biệt vai trò khi đối chiếu?
10. Khi người đề xuất và người duyệt cùng là một tài khoản, rủi ro kiểm soát nào chưa được giải quyết?

<details>
<summary>Mở đáp án câu hỏi tự kiểm tra 1–10</summary>

1. Thông tin hiệu lực chỉ phản ánh phạm vi dữ liệu kế hoạch/phản hồi đó. Phân bổ từng dòng còn cần căn cứ đúng dịch vụ, phiên bản và phê duyệt trong mô hình; càng không chứng minh đã nhận tiền.
2. Có. Bản hiệu lực được phép phản ánh đúng phần chưa biết; CXĐ cần số tiền, lý do, chủ xử lý và mốc rà soát, không được đưa vào khoản NB chịu.
3. Phản hồi giảm chỉ làm thay đổi căn cứ của BH, chưa tạo căn cứ cho NB. Phần chưa có bên thay thế trở về CXĐ qua điều chỉnh được duyệt, thay vì chuyển mặc định.
4. CXĐ là phần giá trị dòng chưa gán trách nhiệm; tiền chưa ghép là sự kiện tiền đã nhận chưa xác định được đích đối chiếu. Hai đối tượng khác lớp nên không tự triệt tiêu nhau.
5. Đảo trách nhiệm dựa trên giá trị phân bổ bị hủy, còn khoản hoàn dựa trên tiền đã nhận còn hợp lệ. Phần chưa thu hoặc CXĐ không phải tiền để hoàn; hủy cũng chưa xác nhận hoàn tất hoàn.
6. Nó che 410.000 trách nhiệm chưa bù, 200.000 CXĐ và 220.000 khoản có chờ hoàn. Các nhóm có chủ thể và việc xử lý khác nhau dù cho ra cùng số ròng.
7. Gộp chỉ xử lý định danh theo quyết định; cam kết BL và sự kiện thu có căn cứ, nguồn và lịch sử riêng. Tự đổi BL hoặc tạo lại thu sẽ sai phạm vi và đếm trùng.
8. Cần định danh dòng, phiên bản nguồn/dòng hiện hành, mã sự kiện nguồn, liên kết bản thay thế/đảo, trạng thái và quyết định hủy. Kiểm tra phiên bản chặn phản hồi cũ, khóa sự kiện chặn lặp; hai kiểm soát không thay nhau.
9. Cùng partyId không đồng nghĩa cùng phạm vi cam kết. Vai trò, agreementRef/coverageRef và dòng đích phải đi cùng khoản ghép để không dùng tiền của một vai trò che thiếu của vai trò khác.
10. Chưa có kiểm tra độc lập đối với quyết định phân bổ. Tổng tiền có thể cân nhưng căn cứ hoặc đối tượng vẫn sai; phải tách đề xuất/duyệt và kiểm tra quyền ở nơi xử lý dữ liệu trong mô hình.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi dòng truy được hồ sơ, lượt khám, chỉ định và phiên bản giá; không dùng lịch hẹn hay bản kết quả thay cho nguồn phát sinh phí.
- [ ] Từng dòng hiện hành có NB + BH + BL + CXĐ đúng bằng giá trị thuần và chỉ một bản phân bổ hiệu lực được cộng vào báo cáo.
- [ ] Phần gán cho mỗi bên có vai trò, căn cứ và phê duyệt truy được; phần CXĐ có lý do, chủ xử lý và mốc rà soát.
- [ ] Báo cáo tách trách nhiệm, thu thuần đã ghép, tiền chưa ghép, số dư dương và khoản có; không tự gán chênh lệch cho NB.
- [ ] Ca T0–T2 tái dựng được từ 2.000.000 phí ban đầu tới 1.600.000 phí hiện hành và 990.000 thu thuần, không cộng trùng phiên bản.
- [ ] Hủy F04 chỉ tạo khoản có 220.000 đã thu; duyệt hoàn hoặc hoàn lỗi chưa làm giảm thu, sự kiện hoàn lặp không có hiệu ứng mới.
- [ ] Phản hồi phiên bản cũ và hai đề xuất đồng thời bị kiểm tra lại trước duyệt, không làm sống lại dòng hủy hoặc tạo CXĐ âm.
- [ ] Gộp hồ sơ, đặt lịch trùng và sửa kết quả đã có kiểm thử không tự nhân phí, đổi bên chịu hoặc tạo lại tiền nhận.
- [ ] Quyền xem, đề xuất, duyệt, đối chiếu và hoàn tách theo phạm vi; truy cập chứng cứ ngoài quyền bị từ chối và lưu nhật ký.
- [ ] Toàn bộ bài tập có dữ liệu giả lập, không chứa hồ sơ thật, tỷ lệ quyền lợi thật hay thao tác thu/hoàn ngoài sổ mô phỏng.

## Ghi nhớ

**Điểm chốt:** luôn nhìn được từng dòng đang có giá trị bao nhiêu, bên nào được ghi nhận chịu phần nào, phần nào chưa xác định, tiền nào đã đối chiếu và quyết định nào làm thay đổi các con số đó. Một phép cộng cân chỉ là điều kiện đầu tiên; khả năng giải thích, truy vết và sửa sai có kiểm soát mới làm cho phân bổ sử dụng được trong vận hành.

## Tài liệu tham khảo

Các nguồn dưới đây giúp đối chiếu cách tách khái niệm và trao đổi thông tin, **không cung cấp tỷ lệ phân bổ cho ví dụ, không thay thế chính sách của cơ sở và không xác lập quyền lợi hay nghĩa vụ thật**. Bài dùng đường dẫn cố định FHIR R4 v4.0.1 để tránh trộn mô hình các phiên bản.

- [HL7 FHIR R4 – Account](https://hl7.org/fhir/R4/account.html): mô tả tài khoản làm điểm liên kết các giá trị và bên chịu; tính số dư và phân bổ chi tiết được để cho hệ thống viện phí nội bộ. Vì vậy, bảng NB/BH/BL/CXĐ trong bài là thiết kế minh họa, không phải trường bắt buộc được chuẩn ấn định.
- [HL7 FHIR R4 – CoverageEligibilityResponse](https://hl7.org/fhir/R4/coverageeligibilityresponse.html): phân biệt thông tin hiệu lực/quyền lợi kế hoạch với việc xét một yêu cầu cụ thể. Bài không dùng kết quả kiểm tra hiệu lực như bằng chứng đã chi trả từng dòng.
- [HL7 FHIR R4 – ClaimResponse](https://hl7.org/fhir/R4/claimresponse.html): mô tả phản hồi xét yêu cầu, kể cả bối cảnh dự kiến/ủy quyền và các thay đổi. Việc phân biệt loại phản hồi giúp tránh coi dự kiến là trách nhiệm cuối cùng hoặc tiền đã nhận.
- [HL7 FHIR R4 – PaymentReconciliation](https://hl7.org/fhir/R4/paymentreconciliation.html): hỗ trợ liên kết khoản chi trả với các mục được đối chiếu; tài liệu nêu rõ ClaimResponse không xác nhận tiền đã thực sự được thanh toán. Đây là cơ sở đối chiếu cho việc tách lớp phân bổ với lớp tiền trong bài.
