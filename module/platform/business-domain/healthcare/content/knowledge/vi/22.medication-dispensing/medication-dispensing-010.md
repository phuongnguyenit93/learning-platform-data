# Cấp thuốc cho khoa nội trú và xác nhận đơn vị nhận

> **Trọng tâm bài học:** Đặc tả khoa nào xác nhận phần dữ liệu nào của một bản công bố nội bộ, đồng thời tách trạng thái chứng từ, mức bao phủ ACK và trạng thái đối chiếu. **Nguyên tắc cốt lõi:** Mỗi ACK phải gắn với đúng khoa, đúng phiên bản và phần còn mở; mọi hiệu chỉnh là sự kiện có liên kết, không ghi đè lịch sử hoặc biến xác nhận dữ liệu thành kết luận về hiện vật hay viện phí.

## Mục tiêu học tập

- Phân biệt yêu cầu nội bộ, bản công bố, ACK của khoa và hồ sơ đối chiếu qua định danh và trách nhiệm của từng đối tượng.
- Thiết kế điều kiện xác nhận đúng khoa, đúng bản dữ liệu và đúng phần còn mở, kể cả khi quyền thay đổi hoặc hai người thao tác đồng thời.
- Kiểm chứng chống ghi trùng và hợp đồng ACK nhiều dòng bằng các kết quả chấp nhận hoặc từ chối có thể kiểm thử.
- Tính điểm ACK, phần mở, phần đảo và giá trị quy ước theo bất biến trên từng dòng; giải thích trạng thái sau hiệu chỉnh.
- Xây dựng dấu vết kiểm toán và màn hình đối chiếu không suy diễn nghĩa vụ người bệnh, bảo hiểm hay xác nhận sử dụng thuốc.

> **Phạm vi học tập:** Bài này phân tích hồ sơ cấp phát ở mức **sổ giao dịch nội bộ trừu tượng** và **ACK giả lập của khoa nhận**. ACK là lời xác nhận của một tài khoản đại diện đơn vị đối với một phiên bản dữ liệu, không phải bằng chứng giao nhận hiện vật, sử dụng thuốc hay hoàn thành chăm sóc. Các mã, điểm ghi sổ và số tiền bên dưới hoàn toàn giả lập, không quy đổi sang thuốc thật, số lượng thuốc hoặc liều dùng. Bài không mô tả lựa chọn, chuẩn bị, vận chuyển, bảo quản, tìm nguồn hay sử dụng thuốc; không đưa ra hướng dẫn chuyên môn y tế hoặc pháp lý.

## 1. Bài toán nghiệp vụ cần làm rõ

Một hồ sơ có nhãn “đã cấp cho khoa” thường bị hiểu thành nhiều việc khác nhau: bộ phận quản lý đã công bố dữ liệu, khoa đã xác nhận dữ liệu, chênh lệch đã được xử lý, hoặc chi phí đã được phân bổ. Nếu gom tất cả vào một ô `done`, hệ thống không trả lời được đơn vị nào đang chịu trách nhiệm và số liệu nào còn cần đối chiếu.

Trong bài, “cấp cho khoa” chỉ có nghĩa là **ghi nhận một giao dịch phân bổ nội bộ giả lập**. Tên nghiệp vụ của chương được giữ lại, nhưng mọi thao tác đều diễn ra trên bản ghi, không trên thuốc hoặc tài sản thực.

Bài tập trung vào phân tích vận hành cơ sở y tế; không nhắc lại các kỹ thuật BA nền tảng đã có trong BUSINESS_ANALYSIS.

## 2. Đơn vị nhận là đối tượng nào?

### 2.1. Không dùng tên hiển thị làm định danh

Khoa nhận cần được xác định bằng khóa ổn định trong đúng cơ sở và tổ chức. Ví dụ `ORG-SIM/FAC-SIM-A/DEPT-SIM-21` là một đơn vị giả lập, còn “Khoa nội trú A” chỉ là nhãn hiển thị. Hai cơ sở có thể có khoa cùng tên; một khoa cũng có thể đổi tên mà không trở thành đơn vị khác.

ACK cần giữ cả:

- Đơn vị đích được ghi trên giao dịch.
- Người thao tác và tư cách đại diện đơn vị tại lúc hệ thống chấp nhận ACK.
- Phiên bản phân quyền được dùng để kiểm tra tư cách đó.
- Phiên bản giao dịch và nội dung từng dòng được xác nhận.

Tài khoản thuộc đơn vị khác không được xác nhận chỉ vì biết mã phiếu. Thay đổi tài khoản phụ trách không cho phép sửa người xác nhận trong lịch sử.

### 2.2. Phân biệt các hồ sơ liên quan

| Đối tượng | Câu hỏi mà đối tượng trả lời | Điều không được suy ra |
|---|---|---|
| Hồ sơ người bệnh | Thông tin thuộc về người nào? | Không chứng minh khoa đã ACK |
| Lịch hẹn | Có kế hoạch tiếp nhận vào một khung thời gian không? | Không phải lượt nội trú hay giao dịch cấp khoa |
| Lượt khám/lượt điều trị nội trú | Đợt hoạt động nào đang được quản lý? | Không tự tạo phiếu cấp khoa |
| Chỉ định chuyên môn | Yêu cầu chuyên môn nào được lập bởi chủ thể có thẩm quyền? | Không được thay bằng yêu cầu ghi sổ nội bộ |
| Kết quả chuyên môn | Nội dung kết quả nào đã được công bố và ở phiên bản nào? | Không phải ACK của khoa |
| Yêu cầu nội bộ của khoa | Khoa đề nghị một hồ sơ phân bổ giả lập nào? | Không phải chỉ định cho người bệnh |
| Giao dịch ghi sổ | Nội dung phân bổ nào đã được công bố? | Không chứng minh giao nhận hiện vật |
| ACK đơn vị | Đại diện khoa xác nhận phần dữ liệu nào? | Không xác nhận thuốc đã được sử dụng hoặc khoản nào đã được bảo hiểm chấp nhận |

Tình huống chính là cấp khoa, vì vậy không cần sao chép thông tin định danh người bệnh vào ACK. Nếu một hệ thống khác có liên kết đến lượt nội trú thì chỉ giữ tham chiếu có kiểm soát; người được xem sổ khoa không mặc nhiên được mở toàn bộ hồ sơ đó.

## 3. Mô hình hồ sơ và trách nhiệm

### 3.1. Bốn đối tượng trung tâm

1. **Yêu cầu khoa — `DepartmentRequest`:** mã yêu cầu, đơn vị yêu cầu, phiên bản, các dòng điểm ghi sổ giả lập và người lập.
2. **Giao dịch công bố — `LedgerPublication`:** bản chụp nội dung được phê duyệt cho ghi sổ, đơn vị đích, mã dòng, giá trị quy ước và liên kết đến đúng phiên bản yêu cầu.
3. **Xác nhận khoa — `DepartmentAck`:** sự kiện bổ sung, chỉ rõ phần dữ liệu được xác nhận và người đại diện đơn vị; không sửa trực tiếp giao dịch gốc.
4. **Hồ sơ đối chiếu — `ReconciliationCase`:** giữ phần còn mở, lý do chênh lệch, người xử lý và các sự kiện điều chỉnh liên quan.

Một giao dịch có thể có nhiều ACK hợp lệ, nhưng các ACK phải xác nhận những phần chưa được xác nhận trước đó. Một ACK có thể bao gồm nhiều dòng của cùng một phiên bản giao dịch. Mô hình học tập không cho ACK bao trùm nhiều cơ sở, nhiều khoa hoặc nhiều phiên bản.

### 3.2. Ma trận trách nhiệm giả lập

| Vai trò | Được thực hiện | Giới hạn |
|---|---|---|
| Người lập yêu cầu khoa | Lập, sửa bản nháp của khoa mình | Không sửa yêu cầu đã khóa hoặc tự công bố sổ |
| Người phê duyệt dữ liệu nội bộ | Phê duyệt đúng phiên bản yêu cầu | Trong mô hình này không tự duyệt yêu cầu do mình lập |
| Người công bố sổ | Công bố bản chụp đã duyệt | Không ACK thay khoa nhận |
| Đại diện khoa nhận | ACK phần dữ liệu thuộc khoa mình hoặc ghi nhận tranh chấp | Không đổi giá trị gốc, đơn vị đích hay tài khoản xác nhận |
| Người đối chiếu | Đề xuất xử lý chênh lệch, lập liên kết điều chỉnh | Không ghi đè ACK đã có; không tự duyệt điều chỉnh của mình |
| Người duyệt điều chỉnh | Phê duyệt điều chỉnh có lý do | Không bỏ qua kiểm tra phần đã ACK |
| Người kiểm tra được phân quyền | Đọc lịch sử cần thiết | Không sửa sổ; quyền xem nhật ký nhạy cảm được cấp riêng |

Đây là phân công giả lập để luyện đặc tả, không phải mô tả chức danh bắt buộc của mọi cơ sở. Nếu có ủy quyền, mô hình phải lưu người ủy quyền, người được ủy quyền, đơn vị, loại hành động, thời hạn và phiên bản. Kiểm tra quyền ở phía hệ thống xử lý, không chỉ ẩn nút trên giao diện.

## 4. Dữ liệu tối thiểu của giao dịch và ACK

| Nhóm | Thuộc tính gợi ý | Ý nghĩa kiểm soát |
|---|---|---|
| Định danh | `organizationId`, `facilityId`, `requestId`, `requestVersion` | Không nhận nhầm giữa cơ sở hoặc phiên bản yêu cầu |
| Giao dịch | `publicationId`, `publicationVersion`, `targetDepartmentId`, `contentDigest` | Buộc ACK vào bản nội dung đã công bố |
| Dòng dữ liệu | `lineId`, `abstractCode`, `postedPoints`, `valuationVersion`, `valuePerPoint` | Điểm và giá trị chỉ phục vụ đối chiếu giả lập |
| ACK | `ackId`, `clientEventKey`, `lineId`, `acceptedDeltaPoints` | Nhận biết sự kiện duy nhất và phần xác nhận tăng thêm |
| Đại diện khoa | `actorId`, `actingForDepartmentId`, `authorizationVersion` | Phân biệt người thao tác với đơn vị được đại diện |
| Thời gian | `assertedAt`, `recordedAt` | Tách lúc người dùng khai báo với lúc hệ thống ghi nhận |
| Kiểm soát đồng thời | `expectedReconciliationVersion` | Ngăn hai ACK cùng tiêu thụ một phần còn mở |
| Chênh lệch | `caseId`, `reasonCode`, `reasonText`, `resolutionState` | Không che phần chưa khớp bằng cách sửa tổng |
| Điều chỉnh | `adjustmentId`, `refersToEventId`, `approvedBy`, `reason` | Truy nguyên đúng sự kiện được hiệu chỉnh |

`acceptedDeltaPoints` là **phần tăng thêm**, không phải tổng cộng dồn trên màn hình. Ví dụ đã ACK 7 điểm rồi ACK thêm 3 điểm thì sự kiện thứ hai mang giá trị 3, không phải 10. Giao diện được phép hiển thị tổng 10, nhưng phải phân biệt rõ với dữ liệu gửi lên.

Bản công bố là bất biến. Phiên bản tiến trình đối chiếu có thể tăng khi thêm ACK hoặc điều chỉnh, nhưng không được làm thay đổi nội dung của `publicationVersion` đã được các ACK tham chiếu. Dấu băm hỗ trợ nhận diện nội dung, không tự chứng minh người thao tác có quyền và cũng không thay thế cơ chế xác thực.

## 5. Trạng thái phải tách ba chiều

### 5.1. Trạng thái chứng từ

`DRAFT` → `APPROVED` → `POSTED` là vòng đời dữ liệu của chứng từ trong mô hình giả lập. `CANCELLED` chỉ áp dụng trước khi công bố sổ. Sau `POSTED`, sai sót được xử lý bằng sự kiện liên kết, không xóa giao dịch cũ.

### 5.2. Mức bao phủ ACK

- `NONE`: chưa có phần dữ liệu nào được ACK hợp lệ.
- `PARTIAL`: có phần đã ACK, nhưng không phải toàn bộ điểm công bố ban đầu.
- `FULL`: toàn bộ điểm công bố ban đầu đã được ACK hợp lệ và chưa bị điều chỉnh giảm ACK.

Tình trạng ACK không tự đổi thành `FULL` chỉ vì phần chưa ACK đã được đảo ghi sổ. “Đã đối chiếu xong có điều chỉnh” khác với “khoa đã xác nhận toàn bộ bản công bố ban đầu”.

### 5.3. Trạng thái đối chiếu

```mermaid
stateDiagram-v2
    [*] --> OPEN: Công bố bản ghi giả lập
    OPEN --> OPEN: ACK một phần hợp lệ
    OPEN --> DISPUTED: Ghi nhận chênh lệch
    DISPUTED --> DISPUTED: Bổ sung bằng chứng dữ liệu
    DISPUTED --> OPEN: Giải quyết tranh chấp, còn phần mở
    OPEN --> CLOSED_MATCHED: Hết phần mở, không có đảo sổ
    DISPUTED --> CLOSED_ADJUSTED: Điều chỉnh được duyệt, hết phần mở
    OPEN --> CLOSED_ADJUSTED: Đảo phần chưa ACK được duyệt
    CLOSED_MATCHED --> REVIEW_OPEN: Phát hiện sai dữ liệu sau đóng
    CLOSED_ADJUSTED --> REVIEW_OPEN: Phát hiện sai dữ liệu sau đóng
    REVIEW_OPEN --> CLOSED_ADJUSTED: Chuỗi hiệu chỉnh đã đối chiếu
```

Sơ đồ chỉ biểu diễn sự kiện dữ liệu. Không có bước nào xác nhận hiện vật hoặc hoạt động chăm sóc.

Điều kiện đóng hồ sơ gồm: không còn điểm chưa xử lý, không còn tranh chấp mở và chuỗi sự kiện hợp lệ. Khi phát hiện sai sau đóng, tạo hồ sơ rà soát liên kết và phiên bản trạng thái mới; giữ nguyên ảnh chụp báo cáo đã chốt để biết tại thời điểm đó hệ thống đã ghi nhận gì.

## 6. Các bất biến cần đặc tả

### 6.1. Không đếm một giao dịch hai lần

Khóa chống trùng khi công bố cần gắn với cơ sở, mã yêu cầu, phiên bản yêu cầu và phân đoạn công bố. Mô hình có thể cho một yêu cầu được công bố thành nhiều phân đoạn dữ liệu, nhưng tổng điểm đã công bố hiệu lực trên từng dòng không vượt phần được phê duyệt.

Với ACK:

- Cùng `clientEventKey`, cùng nội dung: trả lại kết quả cũ, không ghi thêm điểm.
- Cùng khóa, khác nội dung: từ chối do xung đột, không coi là bản sửa hợp lệ.
- Khóa khác nhưng cùng `ackId`: không tạo ACK thứ hai.
- Khóa khác và mã khác: vẫn phải kiểm tra phần còn mở, không mặc định đây là một sự kiện mới hợp lệ.

Chống trùng truyền thông không thay thế kiểm soát nghiệp vụ. Một yêu cầu ghi sổ bị nhập trùng với hai mã khác nhau cần được phát hiện theo nguồn yêu cầu và đối chiếu bởi người có quyền, không tự hợp nhất chỉ dựa trên tên khoa.

### 6.2. Công thức bảo toàn trên từng dòng

Đặt:

- `P`: điểm đã công bố ban đầu, không đổi.
- `K`: điểm ACK hiệu lực sau mọi sự kiện điều chỉnh ACK hợp lệ.
- `H`: điểm còn mở, đang chờ ACK hoặc đang tranh chấp.
- `R`: điểm đảo ghi sổ hiệu lực đã được phê duyệt.

Bất biến của bài:

```text
P = K + H + R
K >= 0; H >= 0; R >= 0
Điểm ghi sổ ròng = P - R = K + H
```

Điểm đang tranh chấp vẫn nằm trong `H`; mã tranh chấp chỉ phân loại phần đó, không tạo thêm điểm. Không cộng điểm tranh chấp lần nữa vào vế phải. Công thức được kiểm tra riêng từng dòng, không lấy phần thừa của dòng này bù phần thiếu của dòng khác.

ACK hợp lệ tăng `K` và giảm `H` cùng một lượng. Đảo phần chưa ACK tăng `R` và giảm `H` cùng một lượng. Nếu cần sửa một ACK sai, sự kiện hiệu chỉnh giảm `K` và tăng `H` trước khi có quyết định xử lý tiếp theo; không xóa ACK cũ. Các thay đổi liên quan phải được kiểm tra và ghi nhất quán, không để báo cáo đọc một nửa chuỗi thao tác đang thực hiện.

### 6.3. Xác nhận đúng khoa, đúng bản và đúng phần còn mở

Một ACK chỉ được ghi khi đồng thời thỏa mãn:

1. Giao dịch đã công bố; mã cơ sở và mã khoa khớp với bản công bố.
2. Chủ thể có quyền đại diện đơn vị tại thời điểm hệ thống tiếp nhận; lời khai thời gian cũ không tự khôi phục quyền đã hết hạn.
3. Phiên bản và dấu nhận diện nội dung khớp bản mà người dùng đã xem.
4. Mỗi dòng thuộc bản công bố, điểm tăng thêm dương và không vượt phần `H` được phép ACK; phần đang tranh chấp không được ACK khi chưa có quyết định giải quyết.
5. Phiên bản tiến trình đối chiếu còn hiệu lực; nếu có thao tác đồng thời thì phải đọc lại và kiểm tra lại.
6. Sự kiện chưa được áp dụng trước đó.

Hai người cùng nhìn thấy còn 2 điểm không có nghĩa cả hai đều được ACK 2 điểm. Chỉ thao tác đầu tiên hợp lệ được chấp nhận; thao tác còn lại nhận xung đột, không được tự giảm số rồi gửi lại mà người dùng không thấy thay đổi.

## 7. Sản phẩm mẫu: Tình huống giả lập từ đầu đến cuối

### 7.1. Dữ kiện độc lập

Cơ sở `FAC-SIM-A`, khoa `DEPT-SIM-21` lập yêu cầu `REQ-SIM-010`, phiên bản 1. Người lập là `USR-SIM-11`; người duyệt dữ liệu là `USR-SIM-12`; người công bố sổ là `USR-SIM-13`. Người đại diện khoa nhận `USR-SIM-21` có quyền ACK hợp lệ cho khoa đó.

Bản công bố `PUB-SIM-010/v1` có hai dòng trừu tượng:

| Dòng | Mã không đại diện thuốc | Điểm ghi sổ `P` | Giá trị quy ước mỗi điểm | Tổng giá trị giả lập |
|---|---|---:|---:|---:|
| L1 | `ABSTRACT-A` | 12 | 50.000 đồng | 600.000 đồng |
| L2 | `ABSTRACT-B` | 8 | 25.000 đồng | 200.000 đồng |
| Tổng | | 20 | Không cộng các mức đơn giá | 800.000 đồng |

Một “điểm” chỉ là đơn vị tính toán của bài, không có ánh xạ sang bất kỳ sản phẩm hoặc đơn vị vật lý nào. Giá trị quy ước được chụp ở phiên bản `VAL-SIM-01`; đổi bảng giá về sau không viết lại bản công bố này.

### 7.2. Công bố và ACK một phần

Sau khi bản công bố được ghi, cả 800.000 đồng nằm trong nhóm giá trị **chờ đối chiếu nội bộ**. Đây là phân loại phục vụ bài học, không phải hướng dẫn lập bút toán kế toán thực tế.

`ACK-SIM-01` xác nhận L1 tăng thêm 10 điểm, L2 tăng thêm 8 điểm. Nó tham chiếu `PUB-SIM-010/v1`, khoa `DEPT-SIM-21`, phiên bản quyền `AUTH-SIM-04` và phiên bản tiến trình đối chiếu đang mở.

| Dòng | P | K sau ACK | H sau ACK | R | Giá trị đã ACK | Giá trị còn mở |
|---|---:|---:|---:|---:|---:|---:|
| L1 | 12 | 10 | 2 | 0 | 500.000 đồng | 100.000 đồng |
| L2 | 8 | 8 | 0 | 0 | 200.000 đồng | 0 đồng |
| Tổng | 20 | 18 | 2 | 0 | 700.000 đồng | 100.000 đồng |

Mức bao phủ ACK là `PARTIAL`, đối chiếu là `OPEN`. Gửi lại `ACK-SIM-01` cùng khóa và nội dung chỉ trả lại kết quả đã có. Không được tăng `K` lên 36 hoặc phân bổ thêm 700.000 đồng.

### 7.3. Tranh chấp dữ liệu và điều chỉnh

Đại diện khoa ghi nhận chênh lệch dữ liệu ở 2 điểm còn mở của L1. Mã `CASE-SIM-01` giữ lý do giả lập: “phần dữ liệu công bố chưa được đơn vị xác nhận”. Bài không suy diễn nguyên nhân vật lý.

Người đối chiếu đề xuất đảo 2 điểm chưa ACK; một người duyệt độc lập chấp thuận sự kiện `ADJ-SIM-01`, tham chiếu dòng L1 của bản công bố và hồ sơ chênh lệch. Sự kiện tăng `R` lên 2, giảm `H` về 0; không làm giảm phần 10 điểm mà khoa đã ACK.

| Dòng | P | K cuối | H cuối | R cuối | Giá trị ròng `P-R` | Giá trị đảo |
|---|---:|---:|---:|---:|---:|---:|
| L1 | 12 | 10 | 0 | 2 | 500.000 đồng | 100.000 đồng |
| L2 | 8 | 8 | 0 | 0 | 200.000 đồng | 0 đồng |
| Tổng | 20 | 18 | 0 | 2 | 700.000 đồng | 100.000 đồng |

Kiểm tra: `20 = 18 + 0 + 2`; `800.000 - 100.000 = 700.000` đồng. Hồ sơ chênh lệch được đóng bằng liên kết tới quyết định điều chỉnh. Trạng thái đối chiếu là `CLOSED_ADJUSTED`, còn mức bao phủ ACK đối với bản công bố ban đầu vẫn là `PARTIAL`. Màn hình cần hiển thị cả hai, không đổi nhãn thành “khoa đã nhận đủ”.

### 7.4. Tiêu chí chấp nhận tình huống

- Nhật ký thể hiện ai lập, ai duyệt, ai công bố, ai ACK, ai đề xuất và ai duyệt điều chỉnh.
- Chỉ một bản công bố hiệu lực được ghi cho cùng phân đoạn yêu cầu.
- Đọc lại lịch sử thấy `ACK-SIM-01` vẫn còn nguyên và `ADJ-SIM-01` là một sự kiện riêng.
- Tổng cuối cùng là 18 điểm ACK, 2 điểm đảo, không còn điểm mở; giá trị ròng 700.000 đồng.
- Người xem chỉ biết khoa xác nhận dữ liệu nội bộ, không thấy một khẳng định về sử dụng thuốc hoặc người bệnh đã nhận dịch vụ.

### 7.5. Giải thích lựa chọn thiết kế và nhánh ngoại lệ

1. **Tách ba chiều trạng thái:** Sau điều chỉnh, chứng từ vẫn là `POSTED`, bao phủ vẫn `PARTIAL`, đối chiếu là `CLOSED_ADJUSTED`. Thiết kế này cho phép đóng trách nhiệm xử lý chênh lệch mà không khẳng định khoa đã ACK toàn bộ 20 điểm ban đầu.
2. **Giữ bản công bố và giá trị quy ước bất biến:** `PUB-SIM-010/v1` cùng `VAL-SIM-01` giải thích được cả 800.000 đồng ban đầu lẫn 700.000 đồng ròng. Nếu sửa bản gốc thành 18 điểm, báo cáo không còn giải thích được vì sao có điều chỉnh 100.000 đồng.
3. **Ghi ACK theo phần tăng thêm và kiểm tra nguyên tử:** Một sự kiện chứa L1 và L2 chỉ thành công khi cả hai dòng hợp lệ. Nhờ vậy thông báo thành công không che một dòng thất bại và thao tác gửi lại không tăng tổng lần nữa.
4. **Tách tư cách đại diện khỏi người thao tác:** Giữ `actorId`, khoa được đại diện và phiên bản quyền giúp kiểm tra cả lúc tiếp nhận ACK lẫn khi xem lịch sử sau khi người phụ trách đã thay đổi.

**Nhánh biên độc lập tại bước 7.2:** Giả sử trước khi có `ACK-SIM-01`, một yêu cầu thử `ACK-SIM-REJECT` gửi L1 = 13 điểm và L2 = 8 điểm. Do L1 chỉ có 12 điểm mở, hệ thống từ chối toàn bộ yêu cầu: L1 vẫn `K=0,H=12,R=0`, L2 vẫn `K=0,H=8,R=0`. Không tạo ACK có hiệu lực hay thay đổi phiên bản đối chiếu; ghi nhật ký từ chối và lý do, không ghi nội dung nhạy cảm không cần thiết. Sau đó người dùng xem lại bản dữ liệu và gửi `ACK-SIM-01` hợp lệ với khóa riêng như luồng chính. Các số cuối ở bước 7.3 không thay đổi; không cộng yêu cầu bị từ chối vào tổng ACK.

### 7.6. Bộ tiêu chí Given–When–Then dùng nghiệm thu

| Mã | Given: dữ kiện ban đầu | When: sự kiện | Then: kết quả phải quan sát được |
|---|---|---|---|
| AC-01 | `REQ-SIM-010/v1` đã được duyệt bởi người khác người lập, chưa có bản công bố cùng phân đoạn | Người có quyền công bố sổ | Tạo `PUB-SIM-010/v1`, L1 `P=12,H=12`, L2 `P=8,H=8`, cả hai `K=R=0`; chứng từ `POSTED`, bao phủ `NONE`, đối chiếu `OPEN` |
| AC-02 | Bản công bố ở AC-01 còn nguyên, quyền đại diện khoa và phiên bản đối chiếu hợp lệ | Nhận `ACK-SIM-01` tăng L1=10, L2=8 | Cả hai dòng được áp dụng cùng nhau; tổng `K=18,H=2,R=0`, bao phủ `PARTIAL`, lưu tác nhân và nguồn quyền |
| AC-03 | `ACK-SIM-01` đã thành công, người tra lại vẫn có quyền cần thiết | Gửi lại cùng khóa và cùng nội dung | Trả kết quả sự kiện cũ; số ACK hiệu lực, điểm và phiên bản đối chiếu không tăng |
| AC-04 | 2 điểm mở của L1 đang tranh chấp; đề xuất `ADJ-SIM-01` đã có người duyệt độc lập | Áp dụng đảo phần mở và đóng hồ sơ chênh lệch | L1 `K=10,H=0,R=2`, L2 `K=8,H=0,R=0`; đối chiếu `CLOSED_ADJUSTED`, bao phủ `PARTIAL`; giữ nguyên ACK gốc, giá trị ròng 700.000 đồng và không tạo khoản thu/hoàn |
| AC-05 | Chưa có ACK nào; L1 còn mở 12, L2 còn mở 8 | Nhận yêu cầu thử L1=13, L2=8 | Từ chối nguyên tử như nhánh biên; L2 không được ghi riêng và không có giá trị ACK phát sinh |

## 8. Chi phí khoa không phải viện phí từng bên

Ở cuối tình huống, 700.000 đồng là giá trị quy ước được phân bổ nội bộ cho khoa trong mô hình. Nó không phải doanh thu, số tiền đã thu, hóa đơn người bệnh hoặc khoản bảo hiểm phải trả.

| Sổ/đối tượng | Giá trị phát sinh từ tình huống này | Cách hiểu |
|---|---:|---|
| Phân bổ nội bộ hiệu lực cho khoa | 700.000 đồng | Chỉ phục vụ đối chiếu nội bộ giả lập |
| Phần nội bộ còn chờ xử lý | 0 đồng | Không còn phần `H` trong giao dịch này |
| Khoản phải thu người bệnh được tạo bởi giao dịch này | 0 đồng | Không có nghiệp vụ thu người bệnh trong bài |
| Khoản phải thu bảo hiểm được tạo bởi giao dịch này | 0 đồng | ACK khoa không xác định quyền lợi hoặc trách nhiệm bảo hiểm |
| Tiền thực thu/hoàn được tạo bởi giao dịch này | 0 đồng | Đảo ghi sổ nội bộ không phải hoàn tiền |

Các số 0 chỉ có nghĩa giao dịch này **không tạo** các khoản đó, không khẳng định người bệnh hoặc bảo hiểm không có nghĩa vụ ở nghiệp vụ khác. Nếu cần phân bổ viện phí cho một lượt cụ thể, phải có hồ sơ tính phí riêng, nguồn phát sinh riêng và quy tắc đã được chủ sở hữu nghiệp vụ phê duyệt. Không chia cơ học 700.000 đồng cho danh sách người bệnh của khoa.

Nếu một dịch vụ ở hệ thống viện phí bị hủy sau khi đã thu tiền, nó có vòng đời điều chỉnh và hoàn tiền riêng. Không lấy `ADJ-SIM-01` làm bằng chứng đã hoàn tiền; chỉ liên kết hồ sơ khi có căn cứ nghiệp vụ, giữ nguyên số tiền và trạng thái độc lập.

## 9. Ngoại lệ cần đưa vào đặc tả

| Tình huống dữ liệu | Hành vi mong đợi | Điều phải tránh |
|---|---|---|
| ACK thuộc khoa khác | Từ chối ghi, ghi dấu vết quyết định quyền | Đổi đơn vị đích tự động để làm ACK hợp lệ |
| Người dùng xác nhận bản cũ | Báo xung đột phiên bản, yêu cầu xem lại dữ liệu | Gắn ACK cũ vào bản mới mà không được xác nhận lại |
| ACK vượt phần mở | Từ chối toàn bộ ACK theo hợp đồng nguyên tử của bài | Âm thầm cắt bớt điểm rồi báo thành công |
| Ghi nhận thành công nhưng ứng dụng không nhận được phản hồi | Tra lại bằng khóa sự kiện, trả kết quả cũ | Tạo mã mới ngay và ghi thêm lần nữa |
| Khoa không phản hồi | Giữ hồ sơ mở, đưa vào danh sách chờ dữ liệu theo cấu hình | Coi hết hạn là đã ACK |
| Sai đơn vị đích sau công bố | Mở hồ sơ điều chỉnh dữ liệu có người duyệt; xử lý phần ACK liên quan riêng | Sửa trực tiếp `targetDepartmentId` của bản đã công bố |
| Sửa ACK sai sau đóng | Mở rà soát, liên kết sự kiện hiệu chỉnh với ACK gốc, tính lại số hiệu lực | Xóa ACK hoặc sửa lịch sử báo cáo cũ |
| Tài khoản bị thu hồi quyền | Từ chối hành động mới theo quyền hiện hành, giữ lịch sử hành động đã hợp lệ | Xóa toàn bộ ACK cũ chỉ vì quyền thay đổi |
| Hai hồ sơ người bệnh được gộp ở nghiệp vụ khác | Giữ tham chiếu nguồn và vết gộp có người phê duyệt; không sinh lại giao dịch cấp khoa | Coi gộp hồ sơ là sự kiện ACK hoặc thu phí |
| Lịch hẹn trùng được xử lý ở hệ thống lịch | Không làm thay đổi sổ khoa khi không có căn cứ liên kết | Dùng lịch hẹn làm khóa duy nhất cho cấp khoa |
| Kết quả chuyên môn được điều chỉnh | Giữ kết quả và phiên bản của nó ở vòng đời riêng | Coi ACK khoa là xác nhận kết quả hoặc ghi đè phiên bản kết quả |

Trong mô hình này, một ACK nhiều dòng được xử lý theo nguyên tắc tất cả hoặc không dòng nào được áp dụng. Nếu sản phẩm chọn cho phép từng dòng thành công riêng, cần định nghĩa hợp đồng khác và trả trạng thái riêng cho từng dòng; không để người dùng đoán từ một thông báo “thành công”.

## 10. Truy vết, hiển thị và kiểm soát truy cập

### 10.1. Truy vết đủ để giải thích số cuối

Lịch sử nghiệp vụ cần nối được:

```text
REQ-SIM-010/v1
  -> PUB-SIM-010/v1, dòng L1 và L2
     -> ACK-SIM-01, đúng khoa và đúng phiên bản quyền
     -> CASE-SIM-01, phần 2 điểm còn mở của L1
        -> ADJ-SIM-01, người đề xuất và người duyệt độc lập
           -> bản tổng hợp đối chiếu cuối: 700.000 đồng
```

Ngoài trạng thái hiện tại, báo cáo cần cho xem giá trị công bố ban đầu, các ACK hiệu lực, các điều chỉnh, phần mở và nguồn tạo nên từng số. Sổ sự kiện nghiệp vụ, thông tin nguồn gốc phiên bản và nhật ký an ninh có mục đích khác nhau; không nên thay thế tất cả bằng một trường “người cập nhật cuối”.

### 10.2. Màn hình cần nói đúng sự thật

Thay vì một nút “Đã nhận đủ” và tổng 700.000 đồng, trang đối chiếu nên thể hiện:

- Đơn vị đích: `DEPT-SIM-21`; bản công bố: `PUB-SIM-010/v1`.
- Ban đầu: 20 điểm, 800.000 đồng.
- ACK hiệu lực: 18 điểm, 700.000 đồng; phần mở: 0.
- Đảo ghi sổ: 2 điểm, 100.000 đồng; có liên kết đến quyết định.
- Bao phủ ACK: một phần; đối chiếu: đã đóng có điều chỉnh.
- Nhãn phạm vi: “Xác nhận dữ liệu nội bộ, không phải xác nhận sử dụng hoặc thanh toán”.

Thông tin người thao tác và lịch sử nhạy cảm chỉ hiển thị cho người có nhu cầu nghiệp vụ phù hợp. Bảng tổng hợp của khoa khác không được phép mở chi tiết nhờ sửa mã trên đường dẫn. Tệp xuất phải áp dụng cùng phạm vi quyền như màn hình, không kèm thông tin người bệnh hoặc bản dữ liệu ẩn ngoài nhu cầu đối chiếu.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Chỉ lưu người bấm nút; suy khoa từ hồ sơ tài khoản hiện tại | Một người có nhiều vai trò hoặc đổi khoa, khiến lịch sử bị diễn giải theo phân công mới | Lưu người thao tác, khoa được đại diện và phiên bản quyền trong ACK; kiểm tra quyền tại lúc tiếp nhận |
| Coi đã công bố hoặc hết thời gian chờ là đã xác nhận | Không có sự kiện ACK nhưng `K` vẫn tăng, phần mở biến mất khỏi danh sách đối chiếu | Công bố chỉ tạo `H`; giữ hồ sơ mở và chỉ tăng `K` bằng ACK hợp lệ |
| Sửa tổng tiền để hết chênh lệch | Mất nguyên nhân và không tái lập được giá trị ban đầu | Giữ `P` và giá trị quy ước; xử lý bằng phần mở, hồ sơ chênh lệch và sự kiện đảo có duyệt |
| Đóng đối chiếu rồi đổi nhãn thành nhận đủ | Đánh đồng hết phần mở với ACK toàn bộ bản gốc; che việc L1 có 2 điểm đảo | Hiển thị đồng thời `POSTED / PARTIAL / CLOSED_ADJUSTED` và liên kết quyết định, không đổi `PARTIAL` thành `FULL` |
| Lấy 700.000 đồng nội bộ làm khoản phải thu người bệnh hoặc bảo hiểm | Nhầm sổ khoa với hồ sơ tính phí và quyền lợi; có thể phát sinh thu trùng | Giữ nguồn sổ riêng; tình huống không tạo khoản phải thu hay tiền thu/hoàn, không chia cơ học giá trị nội bộ cho người bệnh |
| Gửi tổng cộng dồn 10 khi trước đó đã ACK 7 và chỉ muốn thêm 3 | Hợp đồng dùng delta nhưng giao diện gửi tổng, gây ACK vượt hoặc đếm trùng | Tách nhãn tổng đang hiển thị và phần tăng thêm; sự kiện thứ hai gửi 3, kiểm tra `H` trước khi ghi |
| Bỏ kiểm tra phiên bản sau khi đã kiểm tra quyền | Hai người cùng đọc còn 2 điểm và cùng xác nhận, làm `K` vượt `P` | Gửi phiên bản đối chiếu kỳ vọng; chỉ một thao tác được ghi, thao tác xung đột phải đọc lại và được người dùng xác nhận lại |

## Bài thực hành

Mỗi bài dưới đây là một bộ dữ liệu giả lập độc lập, không cộng số liệu với sản phẩm mẫu hoặc bài khác. Điểm chỉ là đơn vị sổ dữ liệu; giá trị quy ước không ánh xạ sang sản phẩm vật lý.

### Bài 1. Đọc đúng phần tăng thêm

Cơ sở `FAC-SIM-B`, khoa `DEPT-SIM-31` có `REQ-EX-01/v2` và bản công bố `PUB-EX-01/v1`. Một dòng có `P=10,K=6,H=4,R=0`, giá trị quy ước 30.000 đồng/điểm; chứng từ `POSTED`, đối chiếu `OPEN`. Chủ thể có quyền hợp lệ ACK thêm 2 điểm, đúng bản và đúng phiên bản tiến trình; không có tranh chấp.

**Đầu ra:** Nêu vai trò của yêu cầu, bản công bố, ACK mới và hồ sơ đối chiếu; tính `K,H,R`, giá trị ACK, giá trị mở, giá trị ròng và ba chiều trạng thái sau ACK. Chỉ ra giá trị delta mà ACK mới cần mang.

### Bài 2. Từ chối nguyên tử và gửi lại

`PUB-EX-02/v1` của khoa `DEPT-SIM-41` có L1 `P=6,K=4,H=2,R=0`, L2 `P=5,K=4,H=1,R=0`; phiên bản đối chiếu là 7, không có tranh chấp. Tất cả người gửi có quyền hiện hành đúng khoa. Trong bài này, mỗi ACK mới thành công tăng phiên bản đối chiếu một đơn vị; yêu cầu bị từ chối hoặc phát lại không tăng phiên bản. Xử lý lần lượt:

1. `ACK-EX-21`, khóa `KEY-EX-21`, kỳ vọng phiên bản 7, delta L1=2 và L2=2.
2. Sau khi xem lại dữ liệu, gửi `ACK-EX-22`, khóa `KEY-EX-22`, kỳ vọng phiên bản 7, delta L1=2 và L2=1.
3. Gửi lại nguyên vẹn yêu cầu số 2, kể cả kỳ vọng phiên bản 7.
4. Dùng lại khóa `KEY-EX-22` nhưng đổi delta thành L1=1 và L2=1.

**Đầu ra:** Lập bảng kết quả của bốn yêu cầu, số `K,H,R` trên từng dòng và phiên bản sau mỗi yêu cầu. Giải thích vì sao yêu cầu số 3 không phải một ACK mới dù phiên bản kỳ vọng đã cũ, còn số 4 là xung đột nội dung.

### Bài 3. Sửa ACK sau khi đã đóng

`PUB-EX-03/v1` có một dòng `P=9,K=9,H=0,R=0`, giá trị 40.000 đồng/điểm; bao phủ `FULL`, đối chiếu `CLOSED_MATCHED`. Phát hiện ACK gốc `ACK-EX-31` có 3 điểm dữ liệu sai. Hồ sơ rà soát `CASE-EX-31` được mở. Chủ thể có quyền ghi sự kiện hiệu chỉnh `COR-EX-31` giảm ACK 3 điểm, tăng lại phần mở; sau đó đề xuất đảo đúng 3 điểm đó được một người khác phê duyệt thành `ADJ-EX-31`, giải quyết hết tranh chấp.

**Đầu ra:** Lập bảng trước hiệu chỉnh, sau `COR-EX-31`, sau `ADJ-EX-31`; nêu `K,H,R`, bao phủ ACK, trạng thái đối chiếu và giá trị ròng cuối. Vẽ chuỗi tham chiếu bằng văn bản, chỉ ra thông tin phải giữ trong báo cáo đã chốt và việc có hay không phát sinh hoàn tiền từ chuỗi này.

### Bài 4. Thiết kế quyền và bộ nghiệm thu tổng hợp

`PUB-EX-04/v1` của `FAC-SIM-E/DEPT-SIM-61` có một dòng `P=7,K=0,H=7,R=0`, giá trị 20.000 đồng/điểm và phiên bản đối chiếu 1. Không có dữ liệu người bệnh trong bản công bố. Các yêu cầu dưới đây đều tham chiếu đúng bản; hai yêu cầu đầu không làm thay đổi dữ liệu nếu bị từ chối:

- `USR-EX-61` từng đại diện khoa 61 nhưng quyền đã bị thu hồi trước lúc hệ thống tiếp nhận ACK 5 điểm; thời gian khai báo của ACK ở trước lúc thu hồi.
- `USR-EX-62` có quyền hiện hành chỉ cho khoa 62, thử ACK 5 điểm cho khoa 61.
- `USR-EX-63` có quyền hiện hành xem và ACK cho khoa 61, gửi ACK 5 điểm với phiên bản kỳ vọng 1; sau thành công, tiến trình lên phiên bản 2.
- `USR-EX-64` có quyền đối chiếu, ghi tranh chấp 2 điểm còn mở và đề xuất đảo 2 điểm. Người này thử tự duyệt nhưng mô hình không cho phép; `USR-EX-65` có quyền duyệt độc lập tiếp nhận đề xuất trên phiên bản mới nhất rồi phê duyệt.

**Đầu ra:** Viết ít nhất năm dòng quyết định hoặc tiêu chí Given–When–Then bao phủ thu hồi quyền, sai khoa, ACK hợp lệ, tự duyệt bị chặn và duyệt độc lập. Tính số và ba chiều trạng thái cuối; liệt kê dữ liệu truy vết cần có và quy tắc cho màn hình/tệp xuất không lộ chi tiết ngoài phạm vi được xem. Nêu rõ số tiền nào không được suy ra thành nghĩa vụ người bệnh hoặc bảo hiểm.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** `REQ-EX-01/v2` nêu đề nghị khoa; `PUB-EX-01/v1` là bản chụp được công bố; ACK mới ghi phần tăng thêm 2, không ghi tổng 8; hồ sơ đối chiếu theo dõi phần chưa xử lý. Sau ACK: `P=10,K=8,H=2,R=0`, bảo toàn `10=8+2+0`. Giá trị ACK 240.000 đồng, giá trị mở 60.000 đồng, giá trị ròng 300.000 đồng. Ba chiều là `POSTED / PARTIAL / OPEN`. Giá trị ròng còn gồm phần mở nên không đồng nhất với giá trị đã ACK.

**Bài 2.**

| Yêu cầu | Quyết định và lý do | L1: K,H,R | L2: K,H,R | Phiên bản sau |
|---|---|---|---|---:|
| 1 | Từ chối toàn bộ vì delta L2=2 vượt `H=1` | 4,2,0 | 4,1,0 | 7 |
| 2 | Chấp nhận cả hai dòng, đúng phần mở và phiên bản | 6,0,0 | 5,0,0 | 8 |
| 3 | Trả kết quả đã lưu của yêu cầu 2, không áp dụng lại | 6,0,0 | 5,0,0 | 8 |
| 4 | Từ chối xung đột vì khóa đã gắn với nội dung khác | 6,0,0 | 5,0,0 | 8 |

Với người gửi còn quyền, hệ thống nhận diện sự kiện đã xử lý và so nội dung trước khi đánh giá đây có phải ACK mới cần kiểm tra phiên bản hay không. Vì số 3 là phát lại, không tiêu thụ phần mở lần nữa; số 4 không được coi là cách sửa ACK. Sau yêu cầu 2, nếu không còn tranh chấp hoặc lỗi chuỗi, bao phủ là `FULL`, đối chiếu có thể đóng `CLOSED_MATCHED`; việc phát lại không mở lại hồ sơ.

**Bài 3.**

| Mốc | K | H | R | Bao phủ ACK | Đối chiếu |
|---|---:|---:|---:|---|---|
| Trước hiệu chỉnh | 9 | 0 | 0 | `FULL` | `CLOSED_MATCHED` |
| Sau `COR-EX-31` trong hồ sơ rà soát | 6 | 3 | 0 | `PARTIAL` | `REVIEW_OPEN` |
| Sau `ADJ-EX-31` và giải quyết hồ sơ | 6 | 0 | 3 | `PARTIAL` | `CLOSED_ADJUSTED` |

Bảo toàn cuối: `9=6+0+3`; giá trị ròng `6 × 40.000 = 240.000` đồng, giá trị đảo 120.000 đồng. Chuỗi phải nối `PUB-EX-03/v1 → ACK-EX-31 → CASE-EX-31 → COR-EX-31 → ADJ-EX-31`; từng hiệu chỉnh chỉ rõ sự kiện/dòng gốc, tác nhân, lý do, quyền và người duyệt tương ứng. Giữ ảnh chụp báo cáo cũ cho biết tại lần chốt trước `K=9`; báo cáo hiệu lực mới dẫn chuỗi hiệu chỉnh chứ không sửa lén ảnh chụp cũ. Không có hoàn tiền phát sinh từ chuỗi đối chiếu nội bộ này.

**Bài 4.** Bộ quyết định tối thiểu:

| Dữ kiện và hành động | Kết quả nghiệm thu |
|---|---|
| Quyền `USR-EX-61` đã hết lúc tiếp nhận, dù thời gian khai báo sớm hơn | Từ chối ACK mới; `K=0,H=7,R=0`, phiên bản vẫn 1; lưu dấu vết quyết định quyền |
| `USR-EX-62` chỉ đại diện khoa 62, ACK cho khoa 61 | Từ chối, không tự đổi khoa đích và không thay đổi điểm |
| `USR-EX-63` còn quyền đúng khoa, ACK 5 điểm trên phiên bản 1 | Chấp nhận một lần, `K=5,H=2,R=0`, phiên bản lên 2, bao phủ `PARTIAL` |
| `USR-EX-64` đề xuất rồi tự duyệt đảo 2 điểm | Không áp dụng điều chỉnh; `K=5,H=2,R=0`, hồ sơ tranh chấp còn mở |
| `USR-EX-65` duyệt đề xuất hợp lệ trên phiên bản mới nhất | Áp dụng đảo đúng 2 điểm chưa ACK, `K=5,H=0,R=2`, đóng tranh chấp bằng liên kết quyết định |

Cuối cùng: chứng từ `POSTED`, bao phủ `PARTIAL`, đối chiếu `CLOSED_ADJUSTED`; `7=5+0+2`. Giá trị ban đầu 140.000 đồng, ACK/ròng 100.000 đồng, đảo 40.000 đồng. Không suy 100.000 đồng thành khoản người bệnh hoặc bảo hiểm phải trả, cũng không suy 40.000 đồng là tiền hoàn. Dấu vết cần mã cơ sở/khoa/bản công bố/dòng, sự kiện và khóa chống trùng, delta, tác nhân/tư cách/phiên bản quyền, thời gian tiếp nhận, phiên bản đối chiếu, lý do tranh chấp và hai chủ thể đề xuất/duyệt độc lập. Màn hình và tệp xuất kiểm tra quyền cùng phạm vi khoa ở phía xử lý; không cho sửa mã để xem khoa khác, không nhúng hồ sơ người bệnh hoặc nhật ký an ninh chi tiết khi chưa được cấp quyền riêng. Lịch sử ACK hợp lệ trước đây được giữ dù tài khoản về sau đổi quyền, vì tính hợp lệ được đánh giá theo đúng thời điểm sự kiện.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao phiên bản bản công bố và phiên bản tiến trình đối chiếu không được dùng thay nhau?
2. Có `contentDigest` khớp nhưng không có quyền đại diện khoa, ACK có hợp lệ không? Vì sao?
3. Nếu 2 điểm đang tranh chấp đã nằm trong `H`, có cộng thêm 2 điểm đó vào vế phải `P=K+H+R` không?
4. Vì sao `H=0` chưa đủ để kết luận bao phủ ACK là `FULL`?
5. Tại sao ACK cấp khoa nên tránh sao chép định danh người bệnh, và khoản phải thu bằng 0 do giao dịch này tạo ra có ý nghĩa gì?
6. Sổ sự kiện đối chiếu, Provenance và AuditEvent trả lời ba câu hỏi khác nhau nào?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Bản công bố xác định nội dung bất biến được xem và xác nhận; tiến trình xác định trạng thái xử lý hiện hành.** Thêm ACK làm thay đổi tiến trình nhưng không sửa bản gốc; gộp hai loại phiên bản sẽ làm mất mốc tham chiếu hoặc bỏ sót xung đột đồng thời.
2. **Không.** Dấu nhận diện chỉ giúp so nội dung. Hệ thống còn phải xác thực chủ thể và kiểm tra quyền hiện hành đối với đúng khoa khi nhận hành động mới; biết dấu băm không tạo ra tư cách đại diện.
3. **Không cộng lần nữa.** Tranh chấp là cách phân loại một phần `H`, không phải một lượng điểm mới. Cộng thêm sẽ phá bất biến và phóng đại phần chưa đối chiếu.
4. **Phần mở có thể đã được chuyển sang `R`, không phải `K`.** Khi `P>0,R>0` và `H=0`, khoa chưa ACK toàn bộ bản ban đầu; kết luận đóng có điều chỉnh phải đi cùng bao phủ một phần hoặc không có ACK tùy `K`.
5. **Cần tối thiểu hóa dữ liệu theo mục đích xác nhận của đơn vị.** ACK nội bộ không cần xác định người bệnh, không cấp quyền đọc hồ sơ chuyên môn và không tự tạo nguồn tính phí. Số 0 chỉ nói giao dịch này không tạo khoản phải thu, không miễn hoặc xác nhận nghĩa vụ của người bệnh/bảo hiểm ở hồ sơ khác.
6. **Sổ đối chiếu giải thích điểm và giá trị hiệu lực; Provenance giải thích ai và nguồn nào tạo/sửa phiên bản; AuditEvent ghi sự kiện phục vụ kiểm tra an ninh, trong đó có truy cập và quyết định quyền.** Chúng có thể liên kết nhưng không thay thế nhau; không dùng nhật ký truy cập để tính lại điểm ACK như một ACK nghiệp vụ.

</details>

## Checklist trước khi xuất bản

- [ ] Định danh đơn vị nhận gồm đúng tổ chức/cơ sở/khoa, không dựa vào tên hiển thị.
- [ ] Yêu cầu, bản công bố, ACK và hồ sơ đối chiếu có mã riêng, liên kết đúng phiên bản và không thay hồ sơ người bệnh/chỉ định/kết quả.
- [ ] Bản công bố và giá trị quy ước ban đầu bất biến; mọi hiệu chỉnh giữ liên kết sự kiện gốc, lý do và người duyệt.
- [ ] Ma trận quyền chặn sai khoa, quyền đã thu hồi và tự duyệt điều chỉnh; không chỉ ẩn nút giao diện.
- [ ] ACK dùng delta dương, kiểm tra từng dòng và không ACK phần tranh chấp khi chưa có quyết định giải quyết.
- [ ] Kiểm thử gửi lại cùng khóa/cùng nội dung không tăng số; cùng khóa/khác nội dung bị từ chối và không làm mất ACK gốc.
- [ ] Hai ACK đồng thời chỉ có thao tác hợp lệ được ghi; thao tác xung đột phải đọc lại, không tự cắt điểm.
- [ ] ACK nhiều dòng thực hiện tất cả hoặc không dòng nào; lỗi một dòng không để lại cập nhật một phần.
- [ ] Mọi dòng thỏa `P=K+H+R` với các phần không âm; giá trị được nhân theo đúng mức quy ước từng dòng, không cộng lẫn đơn giá.
- [ ] Điều kiện đóng kiểm tra hết phần mở, hết tranh chấp và chuỗi hợp lệ; màn hình tách ba chiều trạng thái kể cả khi đóng có điều chỉnh.
- [ ] Mở lại sau đóng giữ ảnh chụp báo cáo cũ; báo cáo hiệu lực mới truy được ACK, hiệu chỉnh và quyết định liên quan.
- [ ] Màn hình/tệp xuất cùng phạm vi quyền, không chứa dữ liệu người bệnh thừa và không biến giá trị nội bộ thành thu/hoàn hoặc nghĩa vụ bảo hiểm; mọi ví dụ chỉ dùng điểm trừu tượng, không hướng dẫn thao tác với thuốc thật.

## Ghi nhớ

**Kết luận:** Đặc tả tốt phải trả lời riêng ba câu: dữ liệu nào đã được công bố, khoa nào đã ACK phần nào và phần chênh lệch đã được xử lý bằng sự kiện nào. Khi giữ nguyên ranh giới này, hệ thống giải thích được trách nhiệm và giá trị hiệu lực mà không biến một xác nhận cấp khoa thành kết luận về chăm sóc, sử dụng thuốc hoặc nghĩa vụ viện phí.

## Tài liệu tham khảo

Các tài liệu dưới đây chỉ hỗ trợ cách biểu diễn công việc, phiên bản và dấu vết. Chúng không quy định mô hình điểm, quy trình cấp khoa, trách nhiệm thanh toán hay các trạng thái tùy chỉnh của bài.

- **HL7 FHIR R4 Task:** mô tả công việc và trạng thái hoàn thành; có các khái niệm người yêu cầu, chủ thể chịu trách nhiệm và đối tượng công việc tác động đến. Có thể tham khảo để tách công việc xác nhận khỏi chứng từ nguồn. Không coi các trạng thái `OPEN`, `CLOSED_ADJUSTED` trong bài là mã FHIR chuẩn. [Task, FHIR R4 v4.0.1](https://hl7.org/fhir/R4/task.html).
- **HL7 FHIR R4 Provenance:** ghi bối cảnh tạo hoặc sửa một phiên bản tài nguyên, tác nhân và các nguồn liên quan; tham chiếu đến đúng phiên bản giúp giải thích chuỗi hiệu chỉnh. [Provenance, FHIR R4 v4.0.1](https://hl7.org/fhir/R4/provenance.html).
- **HL7 FHIR R4 AuditEvent:** phục vụ nhật ký an ninh, gồm các sự kiện liên quan truy cập và quyết định kiểm soát quyền. Không dùng nhật ký này thay cho sổ đối chiếu nghiệp vụ hoặc bằng chứng về thực tế ngoài hệ thống. [AuditEvent, FHIR R4 v4.0.1](https://hl7.org/fhir/R4/auditevent.html).
