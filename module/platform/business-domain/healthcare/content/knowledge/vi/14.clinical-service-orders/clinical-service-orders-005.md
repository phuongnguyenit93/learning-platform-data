# Phân rã phiếu nhiều dịch vụ thành các công việc có trạng thái riêng

> **Trọng tâm bài học:** Phân rã một phiếu nhiều dịch vụ theo dòng, đơn vị hoàn thành và công việc để biết chính xác ai đang giữ phần việc nào. **Nguyên tắc cốt lõi:** Trạng thái yêu cầu, tiến độ công việc, lần thử, phiên bản kết quả và nghĩa vụ phí phải có ranh giới riêng; chỉ tổng hợp từ phạm vi và bằng chứng đã được xác nhận, không dùng một nhãn “xong” thay cho tất cả.

## Mục tiêu học tập

1. Phân biệt các đối tượng trên một phiếu và chỉ ra chủ sở hữu trạng thái của từng đối tượng.
2. Phân rã một phiếu ba dòng thành các công việc có thể giao độc lập, kể cả dòng có số lượng lớn hơn một.
3. Mô tả được ba nhánh ngoại lệ: hoàn thành một phần, hủy phần còn lại và sửa phiên bản đầu ra.
4. Viết chính sách tổng hợp trạng thái có mẫu số, thời điểm và phiên bản rõ ràng.
5. Đối soát số đơn vị được yêu cầu, được nghiệm thu, bị hủy và được tính phí mà không cộng trùng lần thử hoặc phiên bản kết quả.

## 1. Bối cảnh và phạm vi

Một phiếu có nhiều dịch vụ thường đi qua nhiều hàng đợi vận hành. Nếu chỉ gắn một trạng thái cho cả phiếu, bộ phận tiếp theo khó biết phần nào đã được giao, phần nào đang chờ, phần nào bị hủy và phần nào còn phải đối soát tiền.

Bài học thuộc chương **Chỉ định dịch vụ** của miền nghiệp vụ y tế. Từ “chỉ định” ở đây chỉ đối tượng yêu cầu dịch vụ đã được người có thẩm quyền xác lập. Bài không hướng dẫn lựa chọn dịch vụ, chẩn đoán, điều trị hay cách thực hiện thủ thuật. Các mã dịch vụ, vai trò, mức tiền và chính sách dưới đây hoàn toàn giả lập, không đại diện cho quy định của một cơ sở hoặc chính sách bảo hiểm thực tế.

Kiến thức nền như định danh, quan hệ dữ liệu, bảng quyết định và tiêu chí nghiệm thu được giả định đã học trong BUSINESS_ANALYSIS. Trọng tâm ở đây là ranh giới vận hành đặc thù: **phiếu → dòng dịch vụ → công việc → lần thực hiện → đầu ra có phiên bản**, với phí và thanh toán được quản lý riêng.

## 2. Vì sao không thể dùng một cột trạng thái cho tất cả?

Giả sử phiếu có ba dòng. Dòng thứ nhất đã xong một trong hai đơn vị, dòng thứ hai đang chờ giao, dòng thứ ba đã có đầu ra nhưng chưa phát hành. Nhãn “Đang thực hiện” cho cả phiếu không trả lời được:

- Người phụ trách nào đang giữ phần việc tiếp theo?
- Có thể phát hành đầu ra của dòng đã đủ điều kiện hay phải đợi các dòng khác?
- Hủy dòng đang chờ có làm mất đầu ra đã hoàn tất không?
- Hai lần thử cho một đơn vị có tạo hai khoản phí không?
- Một đầu ra sửa từ phiên bản 1 sang phiên bản 2 có làm tăng số lượng dịch vụ không?

Điểm bắt đầu của BA là xác định **đối tượng nào đang đổi trạng thái**, không phải bổ sung thêm nhãn vào một danh sách chung.

Trạng thái “đã thanh toán” không chứng minh công việc đã xong. Trạng thái “đã có đầu ra” không chứng minh đầu ra đã được phép cung cấp. Trạng thái “đã kết thúc xử lý” không chứng minh mọi đơn vị yêu cầu đều đã được thực hiện.

## 3. Tách đối tượng và định danh

### 3.1. Các ranh giới chính

| Đối tượng | Câu hỏi nghiệp vụ | Ví dụ định danh | Ranh giới quan trọng |
|---|---|---|---|
| Phiếu yêu cầu | Nhóm các yêu cầu nào được quản lý cùng ngữ cảnh? | `ORD-SIM-005` | Không tự đại diện cho một lần thực hiện |
| Dòng dịch vụ | Mã nào, số lượng nào, điều khoản nào đã được cho phép? | `L01` | Mã dịch vụ giống nhau chưa chắc là cùng dòng |
| Đơn vị hoàn thành | Phần số lượng nào đang được đáp ứng? | `U-A1`, `U-A2` | Giúp tách “hai đơn vị” khỏi “thử hai lần” |
| Công việc | Ai phải làm việc gì, với đầu vào và điều kiện kết thúc nào? | `T-A2-X` | Một công việc có thể trải qua nhiều lần thử |
| Lần thực hiện công việc | Một đợt xử lý cụ thể đã diễn ra ra sao? | `ATT-A2-01` | Lần lỗi vẫn giữ dấu vết, không mặc nhiên là đơn vị tính phí |
| Đầu ra/kết quả | Sản phẩm nào được tạo, phiên bản nào được phát hành? | `RES-C1`, phiên bản `v1`, `v2` | Phiên bản mới không mặc nhiên là một dịch vụ mới |
| Phí và phân bổ trách nhiệm | Khoản nào phải thu, ai chịu, theo căn cứ nào? | `CHG-C1` | Tách khỏi tình trạng thu tiền |
| Giao dịch tiền | Thực thu, hoàn hoặc điều chuyển khoản nào? | `PAY-01`, `REF-01` | Chấp thuận chi trả chưa phải tiền đã nhận |

“Đơn vị hoàn thành” là khái niệm mô hình hóa bổ sung cho dòng có số lượng. Nó có thể là bản ghi riêng hoặc một khóa phân bổ ổn định. Bài dùng số lượng nguyên để dễ theo dõi; không mặc định mọi dịch vụ thực tế đều chia thành đơn vị rời rạc. Với số lượng liên tục, BA cần thống nhất đơn vị đo, độ chính xác và quy tắc phân bổ trước khi thiết kế tương tự.

### 3.2. Không nhập nhằng với hồ sơ, lịch và lượt

- **Hồ sơ người bệnh giả lập** trả lời “đối tượng sử dụng dịch vụ nào?”.
- **Lịch hẹn** là kế hoạch thời gian và nguồn lực. Đổi lịch không tự tạo thêm yêu cầu, công việc hoặc phí.
- **Lượt tiếp nhận/lượt phục vụ** là ngữ cảnh vận hành đã được xác lập theo quy trình cơ sở.
- **Phiếu và dòng yêu cầu** xác định phạm vi đã được cho phép.
- **Công việc và lần thực hiện** theo dõi việc đáp ứng phạm vi đó.
- **Kết quả** là đầu ra có nguồn gốc và phiên bản, không phải trạng thái của lịch hẹn.

Mỗi liên kết phải có định danh riêng. Không dùng họ tên, giờ hẹn hoặc tên dịch vụ làm khóa nối. Nếu phát hiện hai lịch hẹn nghi trùng, đưa vào luồng kiểm tra; không tự xóa công việc đã giao chỉ vì màn hình lịch có hai dòng giống nhau.

### 3.3. Quan hệ đề xuất cho bài tập

```mermaid
flowchart LR
    P["Phiếu ORD-SIM-005"] --> L["Dòng dịch vụ L01..L03"]
    L --> U["Đơn vị hoàn thành"]
    U --> T["Công việc theo vai trò"]
    T --> A["Các lần thực hiện"]
    A --> R["Đầu ra và phiên bản"]
    U --> C["Căn cứ tính phí ổn định"]
    C --> S["Phân bổ người bệnh / bên chi trả"]
    S --> M["Thu, hoàn và công nợ"]
    R -. "không tự nhân số lượng" .-> C
```

Một đơn vị có thể cần nhiều công việc: xử lý, kiểm tra điều kiện phát hành, phát hành. Một công việc có thể có nhiều lần thử. Sơ đồ minh họa các mối liên kết chính, không khẳng định quan hệ một-một giữa công việc, lần thử và tài liệu kết quả. Nếu một đầu ra bao phủ nhiều đơn vị, cần bảng liên kết phạm vi, không sao chép toàn bộ kết quả và phí cho từng công việc.

## 4. Phân rã từ dòng dịch vụ thành công việc

### 4.1. Tiêu chí để tách thành công việc riêng

Nên tách khi phần việc có ít nhất một đặc điểm cần theo dõi độc lập:

- Được giao cho một vai trò hoặc một hàng đợi khác.
- Có đầu vào, điều kiện bắt đầu hoặc điều kiện hoàn tất riêng.
- Có thể bị tạm giữ, từ chối nhận hoặc hủy độc lập.
- Có hạn xử lý và cơ chế chuyển cấp riêng.
- Cần bằng chứng bàn giao hoặc phê duyệt riêng.

Không tạo công việc mới chỉ vì màn hình có thêm một nút. Ngược lại, không gộp các phần cần phê duyệt độc lập vào một ô ghi chú dưới phiếu.

### 4.2. Hợp đồng công việc tối thiểu

| Thuộc tính | Ý nghĩa trong thiết kế |
|---|---|
| `taskId`, `lineId`, `fulfillmentUnitId` | Truy ngược công việc về đúng dòng và phần số lượng |
| `taskKind`, `templateVersion` | Loại công việc và phiên bản mẫu phân rã được áp dụng |
| `ownerQueue`, `ownerId` | Hàng đợi chịu trách nhiệm và chủ nhận việc hiện tại |
| `status`, `statusReason` | Trạng thái công việc và lý do hiện tại |
| `inputRefs`, `dependsOnTaskIds` | Đầu vào và các điều kiện phụ thuộc |
| `completionEvidenceRefs` | Bằng chứng để công nhận hoàn tất, không chỉ dấu bấm nút |
| `requiredForFulfillment` | Công việc có nằm trong điều kiện nghiệm thu đơn vị không |
| `dueAt`, `handoffHistory` | Hạn xử lý và lịch sử chuyển giao |
| `version`, `changedBy`, `changedAt`, `changeReason` | Kiểm soát cập nhật đồng thời và truy vết |

`ownerQueue` có thể tồn tại trước khi một người nhận việc. Khi chưa có người nhận, hàng đợi vẫn phải có đơn vị quản lý để tránh “việc không thuộc về ai”. Người tạo yêu cầu, người nhận việc và người phê duyệt đầu ra có thể là ba vai trò khác nhau.

### 4.3. Mẫu phân rã giả lập

Trong ca này, mỗi đơn vị có hai công việc bắt buộc:

1. `X`: xử lý tác vụ vận hành, giao cho hàng đợi thực hiện tương ứng.
2. `R`: kiểm tra điều kiện phát hành và phát hành đầu ra, giao cho vai trò được phép. `R` chỉ sẵn sàng sau khi `X` đủ bằng chứng hoàn tất.

Đây là mẫu vận hành trừu tượng. Bài không mô tả thao tác chuyên môn bên trong `X`, không suy ra người bệnh cần loại dịch vụ nào. Mẫu `TPL-SIM-v1` được chụp lại khi phân rã để thay đổi cấu hình sau này không tự thêm việc vào phiếu đang chạy.

Phân rã lại sau khi một thông điệp được gửi lại phải trả về cùng các công việc đã tạo. Khóa chống tạo trùng có thể gồm `lineId + fulfillmentUnitId + taskKind + templateInstanceId`; cần ràng buộc duy nhất được kiểm soát tại nơi lưu công việc. Một phiên bản mẫu mới không được âm thầm tạo bản sao của toàn bộ công việc cũ. Nếu thật sự đổi phạm vi, phải có quyết định thay thế và quan hệ với phiên bản trước.

## 5. Trạng thái riêng cho từng lớp

### 5.1. Trạng thái công việc trong mô hình bài học

Các nhãn sau là bộ từ vựng nội bộ của tình huống, không phải danh sách mã chuẩn dùng chung cho mọi hệ thống.

| Trạng thái | Ý nghĩa | Điều kiện/nhánh đi tiếp |
|---|---|---|
| `BLOCKED` | Chưa đủ đầu vào hoặc phụ thuộc | Chỉ sang `READY` khi điều kiện được xác nhận |
| `READY` | Có thể nhận và bắt đầu | Người/vai trò hợp lệ nhận việc rồi bắt đầu |
| `IN_PROGRESS` | Đang có xử lý được ghi nhận | Hoàn tất, tạm giữ hoặc kết thúc theo quyền |
| `ON_HOLD` | Tạm dừng, có lý do và chủ theo dõi | Xem xét lại để sẵn sàng, hoặc quyết định kết thúc |
| `DONE` | Đủ bằng chứng hoàn tất công việc | Không tùy tiện ghi đè để diễn tả sửa kết quả |
| `CANCELLED` | Công việc bị hủy có thẩm quyền | Giữ lịch sử và tác động đã phát sinh |
| `FAILED` | Đã kết thúc không thành công | Phải có quyết định xử lý phần yêu cầu còn thiếu |

Một lần thử `ATT-*` thất bại không nhất thiết làm công việc thành `FAILED`. Nếu chính sách cho phép xử lý lại trong cùng phạm vi, công việc có thể chuyển sang `ON_HOLD`, sau đó `READY`; lần thử mới có mã riêng. `FAILED` của công việc trong bài là trạng thái kết thúc, không dùng như tên gọi chung cho mọi lỗi tạm thời.

Lỗi kỹ thuật được ghi nhận chỉ phục vụ vận hành. Hệ thống không tự quyết định việc thực hiện lại một dịch vụ chuyên môn; phần việc ngoài thẩm quyền phải chờ người có thẩm quyền xác nhận phạm vi.

### 5.2. Các trục trạng thái không thay thế nhau

| Lớp | Trục trạng thái ví dụ | Không được suy ra trực tiếp |
|---|---|---|
| Phiếu/dòng yêu cầu | Hiệu lực: nháp, có hiệu lực, tạm giữ, hủy phần còn lại | Tiền đã thu hoặc kết quả đã phát hành |
| Công việc | Sẵn sàng, đang làm, tạm giữ, hoàn tất, hủy, thất bại | Tự động tăng số lượng tính phí |
| Đơn vị hoàn thành | Đang mở, đã nghiệm thu, bị hủy, kết thúc chưa đáp ứng | Số lần thử bằng số đơn vị hoàn thành |
| Đầu ra | Nháp, đã phát hành, bị thay thế, thu hồi quyền cung cấp | Có thêm một đơn vị dịch vụ |
| Phí | Dự tính, đủ căn cứ, đã ghi nhận, đã điều chỉnh | Người bệnh hoặc bên chi trả đã trả tiền |
| Thu tiền/công nợ | Chưa thu, thu một phần, đủ thu, dư chờ hoàn | Dòng yêu cầu đã hoàn tất vận hành |

Một công việc `FAILED` không tự xác nhận hủy yêu cầu; điều phối phải xác định có chuyển giao, thay thế hoặc kết thúc chưa đáp ứng. Không được đưa phiếu về “xong” chỉ vì không còn công việc nào đang chạy.

## 6. Sản phẩm mẫu: ca giả lập đầu-cuối

### 6.1. Đầu vào và chính sách của ca

Người bệnh giả lập `PAT-SIM-005`, lịch hẹn `APT-SIM-005` và lượt `ENC-SIM-005` được tham chiếu riêng. Phiếu `ORD-SIM-005` có hiệu lực theo phê duyệt đã tồn tại; bài không phân tích căn cứ chuyên môn để tạo phiếu.

Đơn vị tiền trong toàn bộ ca là **đồng giả lập**. Không có thuế, phụ phí hoặc chiết khấu trong bài.

| Dòng | Mã dịch vụ trừu tượng | Số lượng yêu cầu | Đơn giá giả lập | Dự tính ban đầu | Hàng đợi `X` |
|---|---|---:|---:|---:|---|
| `L01` | `SV-A11` | 2 đơn vị | 200.000 | 400.000 | `Q-A` |
| `L02` | `SV-B22` | 1 đơn vị | 300.000 | 300.000 | `Q-B` |
| `L03` | `SV-C33` | 1 đơn vị | 500.000 | 500.000 | `Q-C` |
| **Tổng** | **3 dòng, 4 đơn vị** | **4** | | **1.200.000** | |

Chính sách giả lập `POL-SIM-v1` quy định:

- Đơn vị chỉ được nghiệm thu khi cả công việc `X` và `R` bắt buộc đều `DONE`, có đầu ra được phép phát hành.
- Các dòng độc lập; phát hành một dòng không cần đợi dòng khác, trừ khi có phụ thuộc được khai báo rõ. Ca này không có phụ thuộc chéo dòng.
- Có thể hủy đơn vị chưa bắt đầu sau phê duyệt hợp lệ. Với phần đã bắt đầu, phải đưa vào nhánh đánh giá tác động riêng, không xóa lịch sử hoặc tự áp dụng quy tắc hủy trước bắt đầu.
- Chỉ đơn vị nghiệm thu mới được ghi nhận phí; lần thử lỗi và công việc sửa phiên bản không tự tạo phí.
- Phân bổ trách nhiệm giả lập: người bệnh chịu 40%, bên chi trả giả lập chịu 60%. Giả định cơ chế chi trả đã được chấp thuận trong phạm vi ca; không dùng tỷ lệ này làm hướng dẫn về bảo hiểm thực tế.
- Người bệnh nộp trước 480.000 trên dự tính. Bên chi trả mới chấp thuận phần dự tính 720.000, chưa chuyển tiền.
- Hủy trước bắt đầu không có phí. Tiền nộp trước thừa sau đối soát được hoàn bằng giao dịch được duyệt.

### 6.2. Kết quả phân rã ban đầu

| Dòng/đơn vị | Công việc xử lý | Công việc phát hành | Phụ thuộc ban đầu |
|---|---|---|---|
| `L01 / U-A1` | `T-A1-X`, `Q-A`, `READY` | `T-A1-R`, `Q-R`, `BLOCKED` | `T-A1-R` chờ `T-A1-X` |
| `L01 / U-A2` | `T-A2-X`, `Q-A`, `READY` | `T-A2-R`, `Q-R`, `BLOCKED` | `T-A2-R` chờ `T-A2-X` |
| `L02 / U-B1` | `T-B1-X`, `Q-B`, `READY` | `T-B1-R`, `Q-R`, `BLOCKED` | `T-B1-R` chờ `T-B1-X` |
| `L03 / U-C1` | `T-C1-X`, `Q-C`, `READY` | `T-C1-R`, `Q-R`, `BLOCKED` | `T-C1-R` chờ `T-C1-X` |

Có 8 công việc cơ sở nhưng chỉ có 4 đơn vị yêu cầu và 3 dòng. Đếm công việc để tính phí sẽ làm sai ngay từ đầu.

### 6.3. Diễn biến và dấu vết cần giữ

| Mốc logic | Sự kiện | Tác động hợp lệ | Điều không được làm |
|---|---|---|---|
| E01 | Điều phối tạo công việc theo mẫu đã chụp | Ghi liên kết dòng, đơn vị, mẫu, hàng đợi và người thao tác | Tạo một phiếu mới cho mỗi hàng đợi mà mất liên kết nguồn |
| E02 | `U-A1` xử lý và phát hành xong | Hai công việc bắt buộc `DONE`, đơn vị được nghiệm thu | Đánh dấu toàn bộ `L01` hoàn tất khi còn `U-A2` |
| E03 | Lần `ATT-A2-01` lỗi truyền tệp đầu ra | Giữ lần lỗi; `T-A2-X` tạm giữ có lý do | Xóa lần lỗi hoặc tạo thêm đơn vị `U-A3` |
| E04 | Người có quyền cho phép khôi phục công việc trong phạm vi cũ | Tạo `ATT-A2-02`; khi đủ điều kiện, hoàn tất `X`, rồi `R` | Tự tăng số lượng yêu cầu từ 2 thành 3 |
| E05 | Đề nghị hủy `U-B1` khi chưa bắt đầu được duyệt | Hủy cả `T-B1-X` và `T-B1-R`, giữ quyết định và lý do | Chỉ hủy việc `X` rồi để `R` chờ vô hạn |
| E06 | `U-C1` xử lý và phát hành `RES-C1/v1` | Hai công việc cơ sở hoàn tất, nghiệm thu một đơn vị | Ghi thêm phí theo từng công việc |
| E07 | Phát hiện sai thông tin hành chính trên đầu ra C | Tạo việc sửa `T-C1-CORR`; lưu phạm vi sửa, người duyệt, liên kết tới `v1` | Sửa âm thầm tệp đã phát hành hoặc tạo một đơn vị C thứ hai |
| E08 | Bản sửa được duyệt, phát hành `RES-C1/v2` | `v2` thay thế `v1` theo lịch sử phiên bản; đóng việc sửa | Xóa dấu vết `v1` hay tính thêm 500.000 |

Các lần `ATT-A2-01` và `ATT-A2-02` đều thuộc `T-A2-X`, cùng đáp ứng `U-A2`. Lỗi truyền tệp trong ca là sự cố vận hành, không đưa ra kết luận nào về nội dung chuyên môn của đầu ra.

E07 là nhánh sau phát hành. Hệ thống cần cờ riêng như `correctionOpen` và trạng thái cung cấp của phiên bản. Trong ca, `v1` bị chặn cấp mới trong lúc chờ sửa; lịch sử ai đã nhận trước đó vẫn giữ. Khi E08 hoàn tất, phiên bản hiện hành là `v2`. Nếu cần thông báo bên đã nhận `v1`, tạo nghĩa vụ theo dõi riêng với người phụ trách, nội dung và kênh được phép; không coi việc tạo bản sửa là bằng chứng thông báo đã đến nơi.

### 6.4. Bộ đầu ra bàn giao và lý do thiết kế

Sản phẩm mẫu là một **bộ đặc tả vận hành hoàn chỉnh**: bảng phân rã 8 công việc tại mục 6.2, sổ sự kiện E01–E08 tại mục 6.3, bảng quyết định và ảnh chụp tổng hợp cuối ca tại mục 7, sổ đối soát ở mục 10, cùng AC01–AC06 ở mục 12. Người nghiệm thu có thể lần theo từng đơn vị từ yêu cầu đến chủ xử lý, đầu ra và nghĩa vụ phí, kể cả khi có ngoại lệ. Ba dòng vẫn thuộc một phiếu; không tạo ba phiếu mới chỉ vì đi qua ba hàng đợi.

Bốn điểm phân tích quyết định thiết kế:

1. **Giữ đơn vị hoàn thành ổn định:** `U-A2` vẫn là một đơn vị dù có hai lần thử. Nhờ vậy có thể giải thích vì sao số lần xử lý tăng nhưng số lượng nghiệm thu và căn cứ phí không tăng.
2. **Tách công việc xử lý và phát hành:** `X DONE` chưa đủ nghiệm thu nếu `R` chưa xong. Quyền kiểm tra điều kiện phát hành không bị thay thế bằng quyền cập nhật tiến độ của hàng đợi xử lý.
3. **Tách kết thúc có hủy khỏi đáp ứng đủ:** khi B hủy và A/C đã xong, phiếu không còn phần mở nhưng chỉ đáp ứng 3/4 đơn vị. Nhãn cuối cùng phải thể hiện cả kết thúc và phần hủy, tránh khiến bộ phận sau hiểu rằng bốn đơn vị đã được cung cấp.
4. **Tách căn cứ phí khỏi giao dịch tiền và phiên bản:** bản sửa hành chính C không tạo nghĩa vụ phí mới; khoản người bệnh nộp trước được đối trừ với trách nhiệm thực tế, còn khoản bên chi trả chấp thuận chưa phải tiền đã nhận. Điều này giữ được cả lịch sử vận hành lẫn công nợ.

Nhánh biên được đưa vào sản phẩm nghiệm thu, không để trong ghi chú ngoài luồng: hủy B chỉ tác động phần chưa bắt đầu và các việc phụ thuộc; sự kiện đến muộn phải chờ tra soát. Sửa C mở công việc riêng, chặn cấp mới `v1` theo chính sách ca và chỉ chuyển bản hiện hành khi `v2` được duyệt. Các nhánh này không tự thay đổi phạm vi, xóa lịch sử hoặc nhân phí.

## 7. Tổng hợp trạng thái theo chính sách, không theo cảm tính

### 7.1. Tách trạng thái hiệu lực khỏi tiến độ

Một thiết kế đọc được nên trả về nhiều trường thay vì ép tất cả vào một nhãn:

```text
requestLifecycle       = DRAFT | ACTIVE | ON_HOLD | CANCELLED | CLOSED
fulfillmentSummary     = NOT_STARTED | IN_PROGRESS | PARTIAL |
                         FULFILLED | ENDED_WITH_CANCELLATION |
                         ENDED_WITH_EXCEPTION
acceptedQty            = số đơn vị đã nghiệm thu
cancelledQty           = số đơn vị đã hủy hợp lệ
unmetEndedQty          = số đơn vị kết thúc nhưng chưa đáp ứng, không phải hủy
openQty                = số đơn vị còn phải xử lý
correctionOpen         = có việc sửa sau phát hành đang mở hay không
financialSummary       = theo sổ phí, phân bổ, thu và hoàn riêng
aggregationPolicy      = POL-SIM-v1
asOfEvent              = mốc dữ liệu đã dùng để tính tổng hợp
```

Các nhãn là lựa chọn thiết kế của ca, chưa phải mã liên thông. `requestLifecycle` do luồng có thẩm quyền quản lý; `fulfillmentSummary` là thông tin tổng hợp từ dữ liệu thực hiện. Bộ máy tổng hợp không được tự viết ngược trạng thái `DONE` xuống các công việc con.

### 7.2. Quy tắc mẫu cho tiến độ đơn vị và dòng

Trong ca, mỗi đơn vị yêu cầu phải nằm trong đúng một nhóm đếm hiện tại:

```text
requestedQty = acceptedQty + cancelledQty + unmetEndedQty + openQty
```

Nhóm đếm dựa trên quyết định nghiệp vụ đã xác nhận, không chỉ dựa trên một công việc bất kỳ. Một đơn vị có `X DONE` nhưng `R BLOCKED` còn nằm trong `openQty`. Một đơn vị có công việc thất bại chưa được điều phối kết thúc cũng còn mở.

Chính sách tổng hợp minh họa, xét theo thứ tự:

| Điều kiện tại cùng mốc dữ liệu | Tóm tắt tiến độ |
|---|---|
| Thiếu dữ liệu hoặc vi phạm tổng số lượng | Hiển thị chưa xác định/khoanh vùng đối soát; không báo hoàn tất |
| `openQty > 0`, chưa có hoạt động nào | `NOT_STARTED` |
| `openQty > 0`, `acceptedQty = 0`, đã có hoạt động | `IN_PROGRESS` |
| `openQty > 0`, `acceptedQty > 0` | `PARTIAL` |
| `openQty = 0`, `unmetEndedQty > 0` | `ENDED_WITH_EXCEPTION` |
| `openQty = 0`, `unmetEndedQty = 0`, `cancelledQty > 0` | `ENDED_WITH_CANCELLATION` |
| `openQty = 0`, `acceptedQty = requestedQty`, không có phần hủy | `FULFILLED` |

Trường hợp tất cả đơn vị đều bị hủy vẫn thuộc nhóm kết thúc có hủy trong chính sách này; giao diện cần hiển thị thêm `acceptedQty = 0` để không bị hiểu là đã cung cấp dịch vụ. Hệ thống thực tế có thể dùng nhãn khác, nhưng phải chốt bằng bảng quyết định được phê duyệt.

`correctionOpen` là lớp thông tin bổ sung sau phát hành. Nó không tự tăng hoặc giảm số đơn vị đã nghiệm thu. Quyền cung cấp đầu ra phải xét riêng trạng thái phiên bản và việc sửa đang mở, không chỉ nhìn nhãn tiến độ cũ. Nếu chính sách cơ sở yêu cầu đánh giá lại nghiệm thu do một loại sửa đổi, phải có sự kiện điều chỉnh và thẩm quyền rõ, không âm thầm thay mẫu số.

### 7.3. Áp dụng vào ca

Sau E02, `L01` có `acceptedQty = 1`, `openQty = 1`, nên là `PARTIAL`. Không được ghi “xong 50% công việc” nếu đang nói về đơn vị dịch vụ; cần ghi “1/2 đơn vị đã nghiệm thu”.

Sau E08:

| Phạm vi | Yêu cầu | Nghiệm thu | Hủy | Chưa đáp ứng đã kết thúc | Còn mở | Tóm tắt |
|---|---:|---:|---:|---:|---:|---|
| `L01` | 2 | 2 | 0 | 0 | 0 | `FULFILLED` |
| `L02` | 1 | 0 | 1 | 0 | 0 | `ENDED_WITH_CANCELLATION` |
| `L03` | 1 | 1 | 0 | 0 | 0 | `FULFILLED`, không còn việc sửa mở |
| **Phiếu** | **4** | **3** | **1** | **0** | **0** | **`ENDED_WITH_CANCELLATION`** |

Nhãn phù hợp với người dùng: **“Đã kết thúc xử lý: 3/4 đơn vị được đáp ứng, 1 đơn vị hủy”**. Không rút gọn thành “đã thực hiện đủ”. Việc chuyển hiệu lực phiếu sang đóng còn phải đáp ứng điều kiện đóng phiếu đã thống nhất, chẳng hạn không còn việc sửa hoặc bàn giao bắt buộc đang mở. Đóng xử lý vận hành vẫn không xóa công nợ bên chi trả.

Không cộng tỷ lệ phần trăm của ba dòng để lấy tiến độ phiếu. Có thể tổng hợp số lượng trong ca vì cùng quy ước đếm đơn vị giả lập. Khi các dòng dùng đơn vị đo khác nhau hoặc có trọng số khác nhau, phải hiển thị theo dòng hoặc định nghĩa mẫu số riêng, không cộng cơ học.

## 8. Hủy một phần và sửa phiên bản

### 8.1. Hủy là quyết định có phạm vi

Hồ sơ hủy tối thiểu cần có:

- Đơn vị/dòng/phần số lượng được đề nghị hủy; phần đã nghiệm thu không được lẫn vào phạm vi còn lại.
- Người đề nghị, người được quyền quyết định, lý do, thời điểm hiệu lực và phiên bản đối tượng đã xét.
- Công việc bị ảnh hưởng, người đang giữ việc, đầu ra đã tồn tại và tác động tài chính.
- Cách xử lý việc đang chạy, phụ thuộc chưa mở và thông điệp phản hồi đến muộn.

Với `U-B1`, kiểm tra chưa bắt đầu phải được xác nhận tại thời điểm quyết định được ghi, không chỉ tại lúc mở màn hình. Nếu người thực hiện bắt đầu đồng thời với người điều phối duyệt hủy, một cập nhật phải được nhận diện là cũ và yêu cầu đánh giá lại. Không cho hai quyết định mâu thuẫn cùng có hiệu lực.

Nếu có yêu cầu hủy sau khi đã thu tiền, tách kết quả xử lý vận hành khỏi việc hoàn tiền. Nhánh chính của ca là hủy trước bắt đầu, chưa ghi nhận phí B: không cần tạo bút toán đảo phí B chưa từng tồn tại. Phần tiền người bệnh nộp trước thừa sẽ được xử lý ở bước đối soát.

Với phần đã bắt đầu hoặc đã phát hành, bài không đặt quy tắc hủy tự động. Cần một nhánh riêng để người có thẩm quyền xác định phạm vi ngừng, việc giữ đầu ra, quyền cung cấp và nghĩa vụ phí theo chính sách đã thỏa thuận. Trạng thái “hủy” không tự chứng minh phải hoàn toàn bộ tiền.

### 8.2. Sửa kết quả không phải thực hiện thêm

`RES-C1/v2` cần trỏ tới `RES-C1/v1` bằng quan hệ thay thế, giữ người sửa, người duyệt, lý do và thời điểm phát hành. Phiên bản đã phát hành không bị ghi đè. Truy xuất thông thường trả phiên bản hiện hành mà người đọc được phép xem; truy xuất lịch sử cần quyền tương ứng.

Trong ca chỉ sửa thông tin hành chính, nên:

- Không tăng số lượng của `L03`.
- Không tạo thêm đơn vị hoàn thành.
- Không mở lại rồi ghi đè các công việc cơ sở đã `DONE`.
- Có một công việc sửa riêng, liên kết đầu ra và phiên bản cần sửa.
- Không tạo thêm phí chỉ vì nhận được sự kiện phát hành phiên bản thứ hai.

Nếu sửa đổi thực sự làm thay đổi phạm vi yêu cầu hoặc phí, phải có luồng phê duyệt thay đổi riêng. Không được áp dụng giả định “mọi sửa đổi đều miễn phí” cho tình huống ngoài chính sách của ca.

## 9. Giao đúng chủ, truy cập đúng phạm vi

| Vai trò giả lập | Được thực hiện | Giới hạn cần giữ |
|---|---|---|
| Điều phối | Phân rã, định tuyến, xử lý việc chưa có người nhận, chuyển giao theo quyền | Không thay người phê duyệt đầu ra chỉ để làm hết hàng đợi |
| Người nhận việc `Q-A/Q-B/Q-C` | Nhận việc được giao, cập nhật tiến độ, ghi lần thử và bằng chứng | Không tự sửa số lượng đã được phê duyệt hoặc tỷ lệ chi trả |
| Vai trò phát hành `Q-R` | Xác nhận điều kiện phát hành trong phạm vi được phép | Không sửa lịch sử lần thử để làm đẹp trạng thái |
| Người duyệt hủy/sửa | Quyết định nhánh tương ứng, ghi lý do và tác động | Không dùng một quyền hủy để xóa dấu vết thu tiền |
| Thu ngân | Thu, hoàn theo căn cứ được duyệt; xem dữ liệu tài chính cần thiết | Không cần đọc toàn bộ nội dung đầu ra dịch vụ |
| Đối soát bên chi trả | Xem dòng phí, phân bổ và bằng chứng tối thiểu được phép | Không mặc nhiên có quyền xem mọi phiên bản kết quả |
| Người sử dụng dịch vụ | Xem phần được cung cấp theo quyền và phiên bản hợp lệ | Không thấy dữ liệu của người khác hoặc ghi chú nội bộ không được chia sẻ |

Khi chuyển giao công việc, ghi `fromOwner`, `toOwner`, người yêu cầu, người chấp nhận, lý do và thời điểm. Trạng thái “đã đề nghị chuyển” khác với “bên mới đã nhận”. Trong thời gian chờ nhận, quy định rõ ai còn chịu trách nhiệm theo dõi; không để cả hai bên đều cho rằng việc đã thuộc bên kia.

Nếu thu hồi quyền của người đang giữ công việc, điều phối cần xử lý tái phân công và thu hồi phiên truy cập phù hợp. Không tự chuyển công việc sang `DONE` để xóa nó khỏi danh sách người mất quyền. Nhật ký truy cập và nhật ký thay đổi nghiệp vụ phải truy ngược được đối tượng, nhưng không sao chép nội dung nhạy cảm không cần thiết vào mọi bản ghi sự kiện.

## 10. Đối soát phí không tính đôi

### 10.1. Chọn căn cứ phí ổn định

Trong chính sách của ca, căn cứ phí là **một đơn vị đã nghiệm thu**, không phải công việc, lần thử hoặc phiên bản đầu ra.

Ví dụ khóa căn cứ: `lineId + fulfillmentUnitId + chargePurpose`. Một khóa chỉ có một chuỗi ghi nhận/điều chỉnh hợp lệ cho cùng nghĩa vụ phí. Phiên bản bảng giá và chính sách được lưu làm bằng chứng định giá, không được đổi phiên bản để vượt kiểm soát trùng rồi thu lần thứ hai.

Mỗi sự kiện đầu vào có mã duy nhất để nhận diện gửi lại. Khi cùng sự kiện hoàn tất được gửi hai lần, hệ thống chỉ công nhận một tác động tài chính. Nếu sự kiện khác mã nhưng cùng căn cứ đơn vị, ràng buộc căn cứ phí vẫn ngăn nhân đôi. Điều chỉnh hợp lệ phải tham chiếu khoản gốc, ghi phần chênh lệch và lý do; không tạo lại toàn bộ phí mà bỏ khoản trước.

### 10.2. Đối chiếu cuối ca

| Căn cứ | Số đơn vị tính phí | Thành tiền | Người bệnh 40% | Bên chi trả 60% |
|---|---:|---:|---:|---:|
| `L01 / U-A1` | 1 | 200.000 | 80.000 | 120.000 |
| `L01 / U-A2` | 1 | 200.000 | 80.000 | 120.000 |
| `L02 / U-B1` | 0 | 0 | 0 | 0 |
| `L03 / U-C1` | 1 | 500.000 | 200.000 | 300.000 |
| **Tổng** | **3** | **900.000** | **360.000** | **540.000** |

Kiểm tra tiền và công nợ: ảnh chụp tài chính cuối ca dưới đây được lấy sau E08, sau khi khoản hoàn được duyệt và giao dịch giả lập `REF-01` đã được xác nhận thành công. Nhật ký hoàn giữ liên kết tới khoản nộp trước `PAY-01`, căn cứ đối soát, người duyệt và xác nhận giao dịch; quyết định hoàn riêng lẻ chưa đủ để gọi là tiền đã ra.

```text
Dự tính ban đầu                         = 1.200.000
Giá trị phần hủy trước bắt đầu          =   300.000
Phí thực tế đủ căn cứ                   =   900.000
Trách nhiệm người bệnh                  =   360.000
Trách nhiệm bên chi trả                 =   540.000

Người bệnh đã nộp trước                 =   480.000
Hoàn người bệnh đã xác nhận thành công  =   120.000
Tiền thu ròng từ người bệnh             =   360.000
Tiền thực nhận bên chi trả              =         0
Công nợ bên chi trả                     =   540.000

900.000 = 360.000 + 540.000
480.000 - 120.000 = 360.000
```

Trước khi giao dịch hoàn được xác nhận, 120.000 là khoản dư/chờ hoàn, chưa được gọi là “đã hoàn”. Sau khi hoàn thành công, tiền thu ròng là 360.000. Chấp thuận ban đầu 720.000 của bên chi trả không được đưa vào cột thực nhận; cần điều chỉnh hồ sơ phân bổ/yêu cầu chi trả về phần thực tế 540.000 theo quy trình giả lập.

Một hệ thống khác có thể đã ghi nhận khoản phí B trước khi hủy. Khi đó cần nhánh điều chỉnh khoản gốc B với số tiền phù hợp và chứng từ liên quan. Đây là **phương án khác** với nhánh chính “B chưa ghi phí” của ca; không cộng cả hai cách rồi trừ hai lần 300.000. Quy tắc chứng từ, kế toán và chi trả thực tế phải do đơn vị có thẩm quyền xác nhận.

### 10.3. Ba phép đếm cần đối chiếu riêng

1. **Số lượng yêu cầu:** 4 = 3 nghiệm thu + 1 hủy + 0 còn mở + 0 kết thúc chưa đáp ứng.
2. **Công việc/lần thử:** phục vụ theo dõi vận hành, không thay thế số lượng yêu cầu. Công việc sửa phiên bản được thống kê riêng với công việc cơ sở.
3. **Căn cứ phí:** chỉ 3 đơn vị nghiệm thu có phí. Hai lần thử của `U-A2` vẫn một căn cứ; `v1` và `v2` của C vẫn một căn cứ.

## 11. Thông điệp đến muộn và cập nhật đồng thời

BA cần mô tả kết quả nghiệp vụ mong muốn khi có các sự kiện khó:

| Tình huống | Cách xử lý được kỳ vọng |
|---|---|
| Thông điệp tạo công việc được gửi lại | Trả/nhận diện các công việc cũ, không tạo thêm bộ công việc |
| Phản hồi hoàn tất đến sau quyết định hủy | Giữ phản hồi để tra soát; không tự khôi phục yêu cầu đã hủy hoặc tự ghi phí |
| Người dùng cập nhật từ màn hình có phiên bản cũ | Báo cần tải lại/đánh giá lại; không ghi đè quyết định mới |
| Sự kiện phát hành `v1` đến sau sự kiện `v2` | Dựa trên quan hệ phiên bản và thẩm quyền, không lấy thời gian nhận thông điệp làm thứ tự phiên bản |
| Một phần dữ liệu đồng bộ bị thiếu | Nêu mốc cập nhật cuối và trạng thái chưa đối soát; không suy ra mọi phần việc đã xong |
| Cơ cấu hàng đợi thay đổi | Lưu lịch sử định tuyến; tái phân công có kiểm soát thay vì nhân bản yêu cầu |

Tối thiểu mỗi sự kiện cần có đối tượng đích, mã sự kiện, phiên bản nguồn, thời điểm nghiệp vụ, thời điểm nhận và nguồn gửi. Dấu thời gian không thay thế thứ tự nghiệp vụ hoặc kiểm tra quyền. Quy trình khôi phục dữ liệu cần tạo kết quả nhất quán khi xử lý lại mà không cộng đôi phí hay xóa bằng chứng ngoại lệ.

## 12. Các yêu cầu có thể nghiệm thu

### AC01. Phân rã không trùng

**Cho trước** phiếu `ORD-SIM-005`, mẫu `TPL-SIM-v1` và bốn đơn vị đã xác lập. **Khi** yêu cầu phân rã được nhận hai lần. **Thì** chỉ có tám công việc cơ sở theo bảng ở mục 6.2; mọi công việc truy về đúng dòng và đơn vị; không tạo thêm phí.

### AC02. Tiến độ một phần

**Cho trước** `U-A1` đã có `X` và `R` hoàn tất, `U-A2` chưa xong. **Khi** tính tổng hợp `L01`. **Thì** kết quả là 1/2 đơn vị nghiệm thu, `PARTIAL`; không phát hành nhãn hoàn tất cho cả dòng.

### AC03. Xử lý lại trong cùng phạm vi

**Cho trước** `ATT-A2-01` lỗi vận hành, có quyết định cho phép khôi phục. **Khi** `ATT-A2-02` thành công và công việc phát hành hoàn tất. **Thì** giữ cả hai lần thử, chỉ nghiệm thu một `U-A2`, chỉ có một căn cứ phí cho đơn vị này.

### AC04. Hủy phần chưa bắt đầu

**Cho trước** `U-B1` chưa bắt đầu và quyết định hủy hợp lệ được ghi nhận. **Khi** xử lý quyết định. **Thì** cả công việc `X` và `R` tương ứng bị hủy theo phạm vi, không để phụ thuộc treo, không xóa lịch sử, không ghi phí B trong nhánh chính.

### AC05. Sửa phiên bản sau phát hành

**Cho trước** `RES-C1/v1` đã phát hành và mở việc sửa. **Khi** người có quyền duyệt, phát hành `v2`. **Thì** `v2` là phiên bản hiện hành, `v1` được giữ trong lịch sử theo quyền, việc sửa có dấu vết, số lượng và phí C không tăng.

### AC06. Đối soát và đóng việc

**Cho trước** E01 đến E08 đã được đối soát. **Khi** xem phiếu và tài chính. **Thì** thấy 3/4 đơn vị được đáp ứng, 1 hủy; phí 900.000; người bệnh chịu 360.000; bên chi trả chịu 540.000. Sau giao dịch hoàn được xác nhận, tiền thu ròng là 360.000; không hiển thị bên chi trả đã trả 540.000 khi chưa có tiền nhận.

## 13. Câu hỏi chốt yêu cầu với các bên

Trước khi chốt thiết kế cho một cơ sở cụ thể, BA cần thống nhất:

- Dòng nào được vận hành độc lập, dòng nào có phụ thuộc được khai báo? Ai có quyền thay đổi phụ thuộc?
- Điều kiện nào làm một đơn vị đủ nghiệm thu? Có cần kiểm tra phát hành tách biệt không?
- Ai sở hữu công việc khi chưa có người nhận hoặc khi đề nghị chuyển chưa được chấp nhận?
- Trạng thái kết thúc có hủy khác kết thúc chưa đáp ứng thế nào? Có cho đóng phiếu khi còn việc sửa hoặc nghĩa vụ thông báo không?
- Một lần thử mới trong phạm vi cũ được cho phép bởi ai? Trường hợp nào phải tạo thay đổi phạm vi thay vì chỉ mở lần thử?
- Hủy trước bắt đầu, sau bắt đầu, sau phát hành và sau thu tiền có các nhánh phê duyệt nào?
- Căn cứ phí là gì; thời điểm ghi nhận nào đã được đơn vị xác nhận; điều chỉnh và hoàn tiền phải tham chiếu khoản nào?
- Khi đầu ra sửa phiên bản, ai còn được xem bản cũ và ai chịu trách nhiệm theo dõi bên đã nhận?
- Chính sách tổng hợp dùng mẫu số, phiên bản và mốc dữ liệu nào? Khi chưa đủ dữ liệu, màn hình sẽ nói gì?

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Mỗi phiếu chỉ có một `status` | Gộp nhiều trục vào một nhãn nên không biết bộ phận nào đang giữ việc | Tách hiệu lực yêu cầu, công việc, phát hành và tài chính; cho phép hiển thị đồng thời “đang xử lý” và “dư chờ hoàn” |
| Một mã dịch vụ đồng nghĩa một công việc | Mất khác biệt số lượng, vai trò và lần thử | Chốt dòng, đơn vị, loại việc và mẫu phân rã: L01 có 2 đơn vị, mỗi đơn vị 2 việc, không phải chỉ 1 việc cho mã A |
| Công việc cuối xong thì ghi toàn phiếu hoàn tất đủ | Che mất dòng bị hủy hoặc chưa đáp ứng | Tổng hợp theo bảng chính sách; sau E08 phải ghi “3/4 đáp ứng, 1 hủy”, không ghi “4/4 hoàn tất” |
| Xóa công việc bị hủy | Không giải thích được thiếu đầu ra, việc phụ thuộc và số tiền cần đối soát | Giữ trạng thái kết thúc, quyết định, lý do và người duyệt; hủy cả việc X/R của B trong đúng phạm vi |
| Lấy số lần thử để tính phí | Thu trùng khi xử lý lại một đơn vị | Dùng căn cứ ổn định theo đơn vị đủ điều kiện; 2 lần thử của A2 vẫn chỉ 1 khoản 200.000 |
| Lấy phiên bản kết quả làm dịch vụ mới | Tăng khống số lượng và tiền khi sửa thông tin hành chính | Giữ chuỗi `v1 → v2`, việc sửa riêng và căn cứ C gốc; không thu thêm 500.000 vì có `v2` |
| Ghi “đã chuyển việc” ngay khi gửi yêu cầu chuyển | Bỏ qua bước chấp nhận nên việc rơi giữa hai bên | Lưu riêng đề nghị/chấp nhận, chủ theo dõi trong lúc chờ; không đổi người chịu trách nhiệm chỉ vì thông báo đã gửi |
| Tính thu tiền từ mức bên chi trả chấp thuận | Gộp cam kết và tiền thật làm sai dòng tiền, công nợ | Tách trách nhiệm/chấp thuận/thực nhận/còn nợ; cuối ca bên chi trả chịu 540.000, thực nhận 0, còn nợ 540.000 |

## Bài thực hành

Các bài dưới đây có đầu vào riêng và giải độc lập, không cộng tiền hoặc số lượng giữa các bài. Tất cả đều là vận hành giả lập, không suy ra quyết định chuyên môn.

### Bài tập 1. Hủy phần còn lại của một dòng

Dòng `L-EX1`, mã trừu tượng `SV-D44`, yêu cầu 3 đơn vị cùng đơn giá giả lập 150.000. Mỗi đơn vị có X/R bắt buộc như mẫu trong bài; chỉ tính phí khi nghiệm thu, không có phụ phí hủy. Đơn vị D1 đã nghiệm thu, D2 đang mở nhưng chưa bắt đầu, D3 đang mở nhưng chưa bắt đầu. Quyết định hủy hợp lệ chỉ áp dụng cho D3.

Hãy lập bảng trạng thái/đếm số lượng sau hủy; nêu các công việc phụ thuộc cần kết thúc; tính phí đủ căn cứ hiện tại. Giải thích vì sao không được báo “đã hoàn tất” hoặc tính phí hai đơn vị chỉ vì một đơn vị đã hủy.

### Bài tập 2. Phản hồi đến muộn

Dùng một bản sao độc lập của nhánh `U-B1`: đơn vị bị hủy trước bắt đầu theo quyết định `CAN-EX2`, hai việc `T-B1-X/R` đã `CANCELLED`, chưa có phí. Sau hủy, hệ thống nhận `EV-EX2` báo X hoàn tất từ nguồn `SRC-EX2`; thông điệp có phiên bản nguồn cũ hơn phiên bản được duyệt hủy, thời điểm nghiệp vụ chưa được đối soát. Người gửi có quyền báo tiến độ, không có quyền hủy hoặc khôi phục yêu cầu.

Hãy mô tả những bản ghi cần giữ, người cần nhận việc tra soát, thông tin phải kiểm tra và các thay đổi tự động bị cấm. Viết một tiêu chí Cho trước–Khi–Thì cho trường hợp thông điệp này được gửi lại. Không tự kết luận phản hồi đến muộn đồng nghĩa dịch vụ đã được phép thực hiện.

### Bài tập 3. Kiểm tra không tính đôi

Dùng ảnh chụp độc lập sau E08: A1/A2 mỗi đơn vị đã nghiệm thu có phí 200.000; B hủy trước bắt đầu, không ghi phí; C đã nghiệm thu có phí 500.000 và bản sửa hành chính `v2` thay `v1`. A2 có hai lần thử nhưng chỉ một đơn vị yêu cầu. Người bệnh chịu 40%, đã nộp 480.000; bên chi trả chịu 60%, chưa trả tiền. Chính sách không có phụ phí xử lý lại hoặc sửa hành chính. Lập danh sách căn cứ phí, trách nhiệm từng bên, khoản dư cần hoàn và công nợ sau khi hoàn thành công. Sau đó mô tả kết quả mong muốn nếu:

1. Thông điệp hoàn tất A2 được gửi lại hai lần.
2. Sự kiện phát hành C `v2` được gửi lại.
3. Một người đổi phiên bản chính sách giá rồi thử ghi lại toàn bộ phí C.

Nêu khóa và bằng chứng cần đối chiếu ở từng trường hợp. Tách kiểm soát gửi lại thông điệp khỏi kiểm soát trùng cùng nghĩa vụ phí.

### Bài tập 4. Thiết kế bàn giao khi thu hồi quyền và đang sửa đầu ra

Phiếu độc lập `ORD-EX4` có một dòng, hai đơn vị E1/E2. Mẫu có hai việc X/R cho mỗi đơn vị; chỉ nghiệm thu khi cả X/R `DONE`. Ở mốc `EV-EX4-10`, E1 đã nghiệm thu và có `RES-E1/v1`; E2 chưa bắt đầu, X `READY`, R `BLOCKED`. Hàng đợi `Q-EX4` chịu trách nhiệm theo dõi E2. Người đang được gán việc P-old vừa mất quyền; đề nghị chuyển sang P-new đã gửi nhưng chưa được chấp nhận. Đồng thời có việc sửa hành chính E1 đang mở; theo chính sách bài tập, v1 bị chặn cấp mới trong lúc sửa và việc sửa không thay đổi số đơn vị nghiệm thu. Chưa có v2 được duyệt. Không có hủy hoặc kết thúc chưa đáp ứng.

Đầu ra cần nộp: (a) bảng tổng hợp có mẫu số, mốc dữ liệu và cờ sửa; (b) bảng quyền/chủ theo dõi trong lúc chờ nhận và sau nhận; (c) bộ trường lưu vết chuyển giao/sửa phiên bản; (d) năm tiêu chí Cho trước–Khi–Thì kiểm chứng thu hồi quyền, chấp nhận bàn giao, quyền cung cấp, số lượng và điều kiện đóng phiếu. Không đặt E2 hoặc việc sửa thành `DONE` chỉ để dọn hàng đợi.

## Câu hỏi tự kiểm tra

1. Vì sao hai dòng có cùng mã dịch vụ vẫn có thể cần hai định danh dòng khác nhau?
2. Một việc có lần thử thất bại có bắt buộc chuyển thành `FAILED` kết thúc không? Vì sao?
3. `X DONE` nhưng `R BLOCKED` đóng góp vào `acceptedQty` hay `openQty` trong chính sách của bài?
4. Nếu không còn phần mở nhưng mọi đơn vị đều bị hủy, có được gắn nhãn `FULFILLED` không?
5. Vì sao không lấy thời điểm nhận thông điệp để quyết định bản kết quả hiện hành?
6. Đóng xử lý phiếu có tự xóa công nợ hoặc cho thu ngân quyền đọc toàn bộ nội dung kết quả không?

## Đáp án gợi ý

<details>
<summary>Đáp án 4 bài thực hành</summary>

### Bài tập 1

| Đơn vị | Nhóm đếm sau quyết định | Công việc cần giữ hoặc xử lý | Phí đủ căn cứ |
|---|---|---|---:|
| D1 | Nghiệm thu | Giữ X/R `DONE` cùng bằng chứng | 150.000 |
| D2 | Còn mở | X `READY`, R `BLOCKED`; không hủy ngoài phạm vi | 0 |
| D3 | Hủy | X/R cùng `CANCELLED`, lưu quyết định và lý do | 0 |

Tổng số lượng: `3 = 1 nghiệm thu + 1 hủy + 0 kết thúc chưa đáp ứng + 1 mở`; tóm tắt `PARTIAL`, phí hiện tại 150.000. D2 chưa được đáp ứng nên chưa thể báo kết thúc toàn dòng; D3 hủy không tạo thêm đơn vị nghiệm thu hoặc căn cứ phí. Không xóa R của D3 hoặc để R chờ X vô hạn vì phụ thuộc đó đã kết thúc theo quyết định hủy.

### Bài tập 2

Giữ `CAN-EX2`, phiên bản đối tượng đã được xét, lịch sử trạng thái hai việc, và bản ghi tiếp nhận `EV-EX2` gồm nguồn, đối tượng, phiên bản nguồn, thời điểm nghiệp vụ/nhận, dấu nhận diện gửi lại. Lưu tham chiếu bằng chứng theo quyền, không sao chép nội dung nhạy cảm vào mọi nhật ký. Đưa một việc tra soát cho điều phối và người có thẩm quyền duyệt hủy; chủ hàng đợi nguồn cung cấp bằng chứng, không tự khôi phục yêu cầu.

Cần đối chiếu thời điểm bắt đầu thực tế với quyết định hủy, phiên bản đã xét, phạm vi, quyền người thao tác, nguồn gửi và bằng chứng hoàn tất. Phiên bản cũ là tín hiệu xung đột, chưa đủ để kết luận sự kiện sai hay đúng. Cấm tự chuyển X/R sang `DONE`, tự bỏ hủy, tăng đơn vị nghiệm thu hoặc ghi phí. Kết luận tra soát phải có quyết định riêng và dấu vết vì thông điệp báo tiến độ không có thẩm quyền thay quyết định hủy.

Tiêu chí gợi ý: **Cho trước** `CAN-EX2` còn hiệu lực và `EV-EX2` đã được tiếp nhận để tra soát; **Khi** cùng `EV-EX2` được gửi lại; **Thì** nhận diện gửi lại, giữ liên kết tới hồ sơ tra soát hiện có, không mở hồ sơ trùng và không thay trạng thái/tiền tự động.

### Bài tập 3

Ba căn cứ là `L01/U-A1/chargePurpose`, `L01/U-A2/chargePurpose`, `L03/U-C1/chargePurpose`, trong đó `chargePurpose` là cùng mục đích phí đã được cấu hình ổn định; không có căn cứ tính phí B trong nhánh này. Tổng `200.000 + 200.000 + 500.000 = 900.000`; người bệnh 360.000, bên chi trả 540.000. Khoản dư người bệnh là `480.000 − 360.000 = 120.000`; chỉ sau giao dịch hoàn thành công mới ghi đã hoàn 120.000 và tiền thu ròng 360.000. Bên chi trả chưa trả nên thực nhận 0, công nợ vẫn 540.000, kể cả sau khi hoàn cho người bệnh.

- **Gửi lại hoàn tất A2:** đối chiếu mã sự kiện/nguồn và nhật ký tiếp nhận để bỏ tác động gửi lại; đối chiếu tiếp khóa căn cứ `lineId + fulfillmentUnitId + chargePurpose` và khoản gốc, kể cả khi bên gửi cấp mã sự kiện khác. Hai lần thử không tạo hai căn cứ.
- **Gửi lại C v2:** nhận diện gửi lại sự kiện, giữ quan hệ `v2` thay `v1`; số lượng C vẫn 1, phí vẫn 500.000 vì đây là sửa hành chính trong chính sách đã cho.
- **Đổi phiên bản giá để ghi lại C:** giữ phiên bản làm bằng chứng, không dùng nó để tạo một nghĩa vụ phí thứ hai. Nếu cần điều chỉnh thật, yêu cầu quyết định đúng quyền, tham chiếu khoản gốc và chỉ ghi phần chênh lệch hợp lệ; việc đổi cấu hình không đủ thẩm quyền thu lại toàn bộ.

Hai lớp kiểm soát đều cần thiết: chặn cùng thông điệp chưa ngăn được hai thông điệp khác mã cùng đòi ghi một nghĩa vụ phí.

### Bài tập 4

Ảnh tổng hợp ở `EV-EX4-10`: `requestedQty=2`, `acceptedQty=1`, `cancelledQty=0`, `unmetEndedQty=0`, `openQty=1`, `fulfillmentSummary=PARTIAL`, `correctionOpen=true`; ghi phiên bản chính sách áp dụng. Điều phối chưa được đóng phiếu vì E2 còn mở và việc sửa chưa xong. Không cần tính tiền vì đề không có chính sách phí hoặc giao dịch.

| Mốc | Quyền thao tác cá nhân | Chủ theo dõi và bằng chứng |
|---|---|---|
| Chưa chấp nhận chuyển | P-old không còn quyền; P-new chưa được coi là đã nhận việc, chỉ được xử lý bước nhận nếu có quyền phù hợp | `Q-EX4`/điều phối giữ trách nhiệm; hiển thị đề nghị đang chờ, bảo toàn gán cũ trong lịch sử |
| P-new chấp nhận hợp lệ | Kiểm tra quyền hiện tại trước khi giao/cập nhật `ownerId` | Ghi P-new là chủ mới; thời điểm chấp nhận khác thời điểm đề nghị |
| Sửa E1 đang mở | Chỉ người được quyền sửa/duyệt mới xử lý; không cấp mới v1 theo chính sách bài tập | Chủ việc sửa theo dõi tới khi v2 được duyệt; không xóa người đã nhận v1 trước đó |

Lưu vết chuyển giao gồm `taskId`, chủ cũ/mới, người đề nghị/chấp nhận, hàng đợi, lý do, thời điểm và phiên bản khi xét. Lưu vết sửa gồm kết quả/phiên bản gốc, việc sửa, phạm vi hành chính, người sửa/duyệt, lý do, trạng thái cấp bản và quan hệ thay thế khi v2 thật sự tồn tại. Không ghi v2 là đã phát hành chỉ vì mới có yêu cầu sửa.

Năm tiêu chí gợi ý:

1. **Cho trước** P-old đã mất quyền; **Khi** gửi cập nhật E2 bằng phiên cũ; **Thì** kiểm tra quyền và từ chối tác động không hợp lệ, lưu dấu kiểm tra phù hợp, không chuyển E2 sang `DONE`.
2. **Cho trước** đề nghị chuyển đang chờ; **Khi** P-new được phép chấp nhận trên phiên bản hiện hành; **Thì** đổi chủ có lưu vết chấp nhận, không nhân bản công việc và không có khoảng trống trách nhiệm hàng đợi.
3. **Cho trước** v1 đang bị chặn cấp mới; **Khi** có yêu cầu cấp bản thông thường; **Thì** không cấp v1 chỉ dựa vào việc E1 từng được nghiệm thu, chỉ cung cấp thông tin trạng thái trong quyền người yêu cầu.
4. **Cho trước** E1 nghiệm thu, E2 mở; **Khi** mở việc sửa hành chính; **Thì** vẫn 1/2 nghiệm thu và `PARTIAL`, cờ sửa bật, không tự tăng hoặc giảm số lượng.
5. **Cho trước** E2 hoặc việc sửa còn mở; **Khi** đề nghị đóng phiếu; **Thì** báo điều kiện chưa đạt, nêu phần còn mở và chủ theo dõi, không sửa trạng thái con để ép đóng.

</details>

<details>
<summary>Đáp án 6 câu hỏi tự kiểm tra</summary>

1. **Mã dịch vụ mô tả loại, định danh dòng mô tả lần yêu cầu cụ thể.** Cùng mã có thể khác số lượng, phạm vi đã được cho phép hoặc điều khoản, nên gộp theo mã sẽ mất nguồn gốc và làm sai căn cứ phí.
2. **Không bắt buộc.** Một lần thử lỗi vẫn được giữ riêng; nếu người có thẩm quyền cho phép khôi phục trong phạm vi cũ, công việc có thể tạm giữ rồi sẵn sàng lại. `FAILED` trong bài là kết thúc không thành công của công việc, không phải nhãn cho mọi lần thử lỗi.
3. **Thuộc `openQty`.** Cả X/R đều là điều kiện nghiệm thu bắt buộc, nên X xong một mình chưa chứng minh đơn vị đã đủ đầu ra được phép phát hành.
4. **Không.** Chính sách dùng `ENDED_WITH_CANCELLATION`, `acceptedQty=0`, hiển thị rõ không có đơn vị nào được đáp ứng. Không còn mở chỉ chứng minh đã kết thúc xử lý các phần, không chứng minh đã cung cấp đủ.
5. **Vì thứ tự truyền nhận có thể đảo.** Phải dựa vào quan hệ phiên bản, trạng thái phát hành và thẩm quyền; v1 đến muộn không được thay v2 đã được duyệt làm bản hiện hành.
6. **Không cho cả hai.** Công nợ chỉ thay đổi theo căn cứ tài chính/giao dịch hợp lệ; quyền đọc kết quả được kiểm soát riêng theo vai trò và mục đích. Đóng vận hành không cấp thêm quyền hoặc xóa nghĩa vụ tiền.

</details>

## Checklist trước khi xuất bản

- [ ] Phiếu, dòng, đơn vị, công việc, lần thử, kết quả/phiên bản, phí và giao dịch có định danh/liên kết truy ngược riêng.
- [ ] Hồ sơ, lịch hẹn và lượt không bị dùng thay cho phiếu; đổi lịch hoặc lịch nghi trùng không tự nhân/xóa công việc.
- [ ] Mẫu phân rã có phiên bản, khóa chống trùng và điều kiện phụ thuộc; ca mẫu tạo đúng 8 việc cơ sở cho 4 đơn vị.
- [ ] Mỗi công việc có hàng đợi chịu trách nhiệm, điều kiện kết thúc và bằng chứng; đề nghị chuyển khác với đã nhận.
- [ ] Bảng tổng hợp thỏa phương trình số lượng tại cùng mốc dữ liệu, phân biệt một phần, hủy và kết thúc chưa đáp ứng.
- [ ] `X DONE` nhưng `R` chưa xong không bị tính nghiệm thu; không ghi ngược trạng thái tổng hợp xuống việc con.
- [ ] Hủy được kiểm tra lại phạm vi/phiên bản/quyền khi ghi quyết định, kết thúc đúng việc phụ thuộc và giữ lịch sử.
- [ ] Lần thử lỗi, sự kiện gửi lại/đến muộn và thay đổi cấu hình không làm nhân đơn vị, công việc hoặc căn cứ phí.
- [ ] Sửa hành chính có việc riêng, người duyệt, chuỗi v1/v2 và kiểm soát cấp bản; không ghi đè bản đã phát hành.
- [ ] Đối soát ca mẫu ra phí 900.000, người bệnh 360.000, bên chi trả 540.000; chỉ ghi hoàn 120.000 sau khi giao dịch được xác nhận.
- [ ] Thực nhận bên chi trả 0 và công nợ 540.000 không bị thay bằng số chấp thuận; đóng vận hành không xóa công nợ.
- [ ] Quyền mỗi vai trò và nhật ký theo dõi đúng phạm vi; toàn bộ ví dụ giả lập, không hướng dẫn chẩn đoán/điều trị hoặc áp tỷ lệ chi trả thành quy định thực tế.

## Ghi nhớ

Phân rã tốt phải trả lời được ba câu riêng: phần yêu cầu nào được đáp ứng, ai đang chịu trách nhiệm phần việc tiếp theo và nghĩa vụ phí nào đã có căn cứ. Lần thử và phiên bản là lịch sử cần giữ để giải thích kết quả, không phải cách tăng số lượng hoặc thu tiền thêm.

## Tài liệu tham khảo

Các trang HL7 dưới đây dùng **FHIR R4 (v4.0.1)** làm phiên bản tham chiếu cố định, không khẳng định đây là bản FHIR mới nhất. Chúng hỗ trợ kiểm tra ranh giới khái niệm, không quy định mô hình nội bộ hoặc chính sách tính phí của ca giả lập.

FHIR R4 mô tả `ServiceRequest.requisition` để nhóm yêu cầu; các yêu cầu cùng nhóm vẫn có thể được quản lý trạng thái độc lập. Tài liệu cũng tách trạng thái yêu cầu khỏi hoạt động của bên thực hiện. Đây là điểm tham chiếu hữu ích khi thảo luận ranh giới phiếu, dòng và công việc; mô hình dữ liệu nội bộ trong bài không phải ánh xạ FHIR hoàn chỉnh. [HL7 FHIR R4, ServiceRequest, Detailed Descriptions](https://hl7.org/fhir/R4/servicerequest-definitions.html).

FHIR R4 `Task` có các khái niệm trạng thái, trạng thái nghiệp vụ, chủ phụ trách, đối tượng công việc và liên kết công việc con. Chúng hỗ trợ việc phân biệt công việc và yêu cầu trong trao đổi thiết kế. Bộ nhãn nội bộ, chính sách nghiệm thu, mẫu phân rã và cách tính phí của ca này do bài học đặt ra, không phải quy định của FHIR. [HL7 FHIR R4, Task, Detailed Descriptions](https://hl7.org/fhir/R4/task-definitions.html).

[HL7 FHIR R4, ChargeItem, Scope and Usage / Boundaries and Relationships](https://hl7.org/fhir/R4/chargeitem.html): tra cứu dữ liệu làm căn cứ hỗ trợ tính phí và ranh giới với giao dịch tài chính. Nguồn giúp kiểm tra vì sao có dữ liệu phục vụ tính phí không đồng nghĩa đã có tiền thực nhận; không suy ra từ nguồn tỷ lệ 40/60 hay thời điểm ghi phí bắt buộc của mọi cơ sở.

[HL7 FHIR R4, Provenance, Scope and Usage / Boundaries and Relationships](https://hl7.org/fhir/R4/provenance.html): tra cứu dấu vết hoạt động tạo/sửa/ký một phiên bản và các tác nhân, dữ liệu nguồn liên quan. Dùng để đối chiếu yêu cầu truy nguyên bản sửa; quyền xem lịch sử và quy tắc cấp bản vẫn phải được đặc tả riêng.
