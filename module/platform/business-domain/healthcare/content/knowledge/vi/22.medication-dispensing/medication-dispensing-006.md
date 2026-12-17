# Cấp thiếu do hết hàng và ghi nhận phần chưa đáp ứng

> **Trọng tâm bài học:** Nhận diện căn cứ hết hàng và lập hồ sơ hành chính cho phần chưa đáp ứng của đúng dòng yêu cầu, phiên bản và đơn vị đếm. **Nguyên tắc cốt lõi:** Số tồn trong ảnh chụp chỉ giải thích căn cứ thiếu; không phải bằng chứng đáp ứng, nên không được tự làm giảm phần còn lại hoặc thay đổi hồ sơ nguồn, tiền hay quyền lợi.

## Mục tiêu học tập

- Phân biệt `N`, `H`, `U`, `A`, `S` và tính đúng phần chưa đáp ứng trên bộ dữ liệu giả lập hợp lệ.
- Kiểm chứng định danh, đơn vị, phiên bản và hiệu lực ảnh chụp trước khi kết luận hết hàng trong một phạm vi cụ thể.
- Thiết kế hồ sơ theo dõi có căn cứ, vai trò phụ trách và dấu vết, không tạo trùng khi nhận lại cùng thông điệp.
- Xử lý trên mô hình dữ liệu các tình huống chưa biết tồn, lịch sử trùng, xung đột phiên bản và báo cáo nhiều lần kiểm tra.
- Đối chiếu phần tiền giả lập từng bên dự kiến chịu và xác định quyền truy cập mà không biến bản ghi thiếu thành chứng từ thanh toán hoặc bằng chứng đáp ứng.

## 1. Phạm vi của bài học

Trong phân tích vận hành cơ sở y tế, một dòng yêu cầu có thể còn phần chưa đáp ứng vì dữ liệu tồn khả dụng tại phạm vi đang xét bằng không. Nếu phần mềm chỉ cho chọn “xong” hoặc “chưa xong”, phần còn thiếu dễ bị che khuất bởi các bản ghi đã có trước đó. Ngược lại, nếu mỗi lần kiểm tra lại đều tạo một yêu cầu mới, hệ thống có thể đếm nhu cầu nhiều lần.

Bài học tập trung vào hai việc: **nhận diện thiếu hàng từ một ảnh chụp dữ liệu hợp lệ** và **ghi nhận chính xác số đơn vị còn chưa đáp ứng**. Đầu ra là bản ghi theo dõi công việc hành chính có người phụ trách và lịch sử thay đổi, không phải quyết định chuyên môn.

Toàn bộ mã người bệnh, mã mặt hàng, số lượng, thời điểm và số tiền dưới đây đều giả lập. `HH-MO-PHONG-A` là ký hiệu trừu tượng của bộ dữ liệu, không đại diện cho một thuốc thật. `ĐV-MP` là đơn vị đếm học tập, không phải liều hay đơn vị sử dụng. Bài không mô tả thao tác cấp phát, không đề xuất thay thế, không tìm nguồn thay thế, không hướng dẫn chẩn đoán hoặc điều trị. Các sự kiện “đã ghi nhận đáp ứng” chỉ là dữ liệu lịch sử có sẵn của bài toán, không phải yêu cầu thực hiện hành động mới.

## 2. Đặt bản ghi thiếu hàng vào đúng chuỗi nghiệp vụ

Chương này mang tên cấp phát thuốc, nhưng bài chỉ xét lớp dữ liệu theo dõi phần chưa đáp ứng. Không dùng một mã chung cho tất cả đối tượng trong hành trình người bệnh.

| Đối tượng | Ý nghĩa trong bài toán | Không được suy ra từ việc thiếu hàng |
|---|---|---|
| Hồ sơ người bệnh `NB-MP-017` | Định danh người được liên kết trong bộ dữ liệu giả lập | Không tự gộp hai hồ sơ vì tên giống nhau |
| Lịch hẹn `LH-MP-104` | Một lịch dự kiến của người bệnh | Thiếu hàng không tự tạo hoặc dời lịch hẹn |
| Lượt khám `LK-MP-061` | Lần tiếp nhận cụ thể mà yêu cầu đang tham chiếu | Không tự kết thúc hay mở lại lượt khám |
| Yêu cầu/chỉ định `YC-MP-208`, phiên bản 2 | Nguồn nhu cầu đã được xác lập ngoài phạm vi bài | Không đổi nội dung hoặc số lượng nguồn để làm cho phần thiếu biến mất |
| Dòng yêu cầu `D-01` | Đơn vị đối soát số lượng cho một mã trừu tượng | Không coi hai dòng cùng mã hàng là cùng một nghĩa vụ |
| Bản ghi lịch sử đáp ứng `LS-MP-511` | Bằng chứng có sẵn để tính phần còn lại | Không tạo bằng chứng đáp ứng mới chỉ vì đã kiểm tra tồn |
| Hồ sơ thiếu `TH-MP-031` | Công việc hành chính theo dõi phần còn chưa đáp ứng | Không phải kết quả chuyên môn hoặc chứng từ xác nhận đã đáp ứng đủ |
| Kết quả chuyên môn `KQ-MP-901` nếu có | Đối tượng khác trong hệ thống | Không sửa kết quả khi cập nhật hồ sơ thiếu |
| Dòng tài chính `TC-MP-087` | Tham chiếu đối soát quyền lợi và tiền | Không đồng nhất số tiền đã thu với số đơn vị đã đáp ứng |

Khóa đối soát tối thiểu của bài là **dòng yêu cầu + phiên bản nguồn + mã hàng trừu tượng + đơn vị đếm**. Hồ sơ người bệnh và lượt khám cung cấp ngữ cảnh, không thay thế khóa dòng yêu cầu. Nếu nguồn nhu cầu đổi phiên bản, hồ sơ thiếu phải thể hiện quan hệ với phiên bản cũ và mới; không được âm thầm dùng dữ liệu mới để diễn giải lại quá khứ.

Hai lịch hẹn trùng giờ là một vấn đề điều phối lịch. Hai hồ sơ trùng định danh là một vấn đề quản trị định danh. Cả hai đều có thể làm dữ liệu đầu vào sai, nhưng không được giải quyết bằng cách xóa hồ sơ thiếu. Khi phát hiện xung đột, bản ghi theo dõi phải giữ liên kết nguồn và chuyển sang cần xác minh dữ liệu.

## 3. Từ điển số lượng: phải biết đang đếm đại lượng nào

### 3.1. Bốn đại lượng chính

Trong mô hình đơn giản của bài, nguồn yêu cầu đang có hiệu lực và chưa có sự kiện hành chính làm giảm nhu cầu:

| Ký hiệu | Tên | Cách hiểu |
|---|---|---|
| `N` | Nhu cầu nguồn | Số đơn vị theo dòng yêu cầu tại phiên bản đã chọn |
| `H` | Đã được ghi nhận đáp ứng trong lịch sử | Tổng ròng của các bản ghi lịch sử hợp lệ, thuộc đúng dòng và phiên bản theo quy tắc đối soát |
| `U` | Chưa đáp ứng | Phần nhu cầu chưa có bằng chứng lịch sử đáp ứng tương ứng |
| `A` | Tồn khả dụng tại thời điểm kiểm tra | Số liệu do nguồn tồn có thẩm quyền cung cấp, đúng phạm vi và đơn vị đếm |

```text
U = N - H
Điều kiện dữ liệu hợp lệ của mô hình: 0 <= H <= N
S = max(0, U - A), chỉ tính khi A đã được xác minh và A >= 0
```

`S` là **phần thiếu so với tồn khả dụng trong ảnh chụp**, còn `U` là **phần chưa đáp ứng của dòng yêu cầu**. `A` không phải bằng chứng đáp ứng, không phải số lượng dành riêng cho dòng này và không phải sự cho phép thực hiện hành động nào.

Ví dụ: `N = 12`, `H = 5`, nên `U = 7 ĐV-MP`.

| Ảnh chụp tồn | Kết luận từ dữ liệu | Điều không được làm |
|---|---|---|
| `A = 0` đã xác minh | `S = 7`; có căn cứ ghi nhận hết hàng trong phạm vi ảnh chụp | Không sửa `N` thành 5 hoặc `H` thành 12 |
| `A = 4` đã xác minh | `S = 3`, nhưng `U` vẫn là 7 | Không tự giảm phần chưa đáp ứng xuống 3 |
| `A = 10` đã xác minh | `S = 0`, nhưng `U` vẫn là 7 | Không đánh dấu dòng yêu cầu đã đáp ứng đủ |
| Không nhận được `A` | Chưa tính được `S`; nguyên nhân tồn chưa xác minh | Không thay dữ liệu chưa biết bằng 0 |
| Bản ghi `A` đã quá hạn hiệu lực theo quy định giả lập | Chưa đủ căn cứ kết luận hiện tại | Không ghi “hết hàng hiện tại” từ số liệu cũ |

Sự phân biệt này ngăn hai sai lệch phổ biến: đếm tồn như đã đáp ứng, và coi “không còn thiếu trên ảnh chụp” là “không còn công việc tồn đọng”.

### 3.2. Không che lỗi bằng công thức

Nếu `H > N`, không dùng `max(0, N - H)` rồi xem như dữ liệu hợp lệ. Kết quả âm là tín hiệu cần đối soát: có thể trùng sự kiện, sai đơn vị, sai liên kết dòng hoặc nguồn đã đổi phiên bản. Bản ghi cần giữ giá trị phát hiện và nguyên nhân nghi vấn, còn số lượng chính thức để tổng hợp phải theo quy tắc xử lý dữ liệu lỗi đã thống nhất.

Tương tự, `A < 0` là bất thường của dữ liệu tồn, không tự động diễn giải thành “thiếu thêm”. Không cộng số âm đó vào phần thiếu của người bệnh. Trước khi cộng hoặc trừ, phải kiểm tra cùng đơn vị đếm và cùng phạm vi; bài không xây dựng quy tắc quy đổi giữa các đơn vị.

### 3.3. Phạm vi của kết luận “hết hàng”

Một ảnh chụp tồn cần ít nhất: mã hàng trừu tượng, điểm tồn giả lập, thời điểm quan sát, thời điểm hệ thống nhận dữ liệu, nguồn và phiên bản. Kết luận đúng là: “Tồn khả dụng bằng 0 tại điểm `DT-MP-01`, theo ảnh chụp `TON-MP-014/v3` lúc kiểm tra”. Không mở rộng thành khẳng định mọi nơi đều hết hàng hoặc chắc chắn sẽ có hàng vào một thời điểm nào đó.

`Tồn sổ`, `tồn hiện diện` và `tồn khả dụng` có thể là ba trường khác nhau trong hệ thống của cơ sở. BA cần thống nhất trường nguồn nào được dùng để nhận diện thiếu, chủ sở hữu dữ liệu và giới hạn độ trễ. Không tự suy luận tồn khả dụng từ một số tồn tổng nếu chưa có định nghĩa nghiệp vụ.

## 4. Hồ sơ phần chưa đáp ứng phải lưu những gì?

Một dòng ghi chú “thiếu 7” không đủ để đối soát, vì người đọc không biết thiếu của yêu cầu nào, so với số liệu nào, vào lúc nào và ai đang chịu trách nhiệm theo dõi.

| Nhóm | Trường gợi ý trong mô hình học tập | Mục đích |
|---|---|---|
| Định danh | `shortageCaseId`, `requestId`, `requestVersion`, `requestLineId` | Liên kết duy nhất với nguồn nhu cầu |
| Ngữ cảnh giới hạn | `patientRecordRef`, `encounterRef`, `abstractItemCode` | Tránh nhầm người, lượt hoặc mã hàng |
| Số lượng | `unitCode`, `requestedUnits`, `historicalRecordedUnits`, `unresolvedUnits` | Giải thích được `N`, `H`, `U` |
| Căn cứ lịch sử | Danh sách mã và phiên bản sự kiện lịch sử được tính vào `H` | Tránh tính trùng hoặc tính bản đã bị thay thế |
| Căn cứ tồn | `stockSnapshotRef`, `stockScope`, `availableUnits`, `observedAt`, `receivedAt` | Chứng minh cơ sở nhận diện thiếu |
| Phân loại | `reasonCode`, `evidenceState` | Tách hết hàng đã xác minh khỏi lỗi đồng bộ hoặc chưa biết |
| Công việc | `caseState`, `ownerRole`, `reviewDueAt` | Không bỏ quên hồ sơ hành chính |
| Kiểm soát | `recordVersion`, `recordedBy`, `recordedAt`, `changeReason`, `correlationId` | Truy nguyên thay đổi và liên kết các hệ thống |
| Tài chính | `financialReviewRef` nếu có | Chỉ dẫn tới hồ sơ đối soát riêng, không dùng thay chứng từ |

`reviewDueAt` chỉ là mốc rà soát hồ sơ hành chính trong bài, không phải thời hạn có hàng, thời gian điều trị hay cam kết thực hiện yêu cầu. Mốc này phải được đơn vị vận hành định nghĩa; không để hệ thống tự bịa lời hẹn với người bệnh.

Nên dùng mã lý do có kiểm soát, chẳng hạn:

- `STOCKOUT_CONFIRMED`: có ảnh chụp tồn khả dụng bằng 0, còn hiệu lực trong phạm vi xét.
- `INSUFFICIENT_SNAPSHOT`: ảnh chụp cho thấy tồn khả dụng nhỏ hơn `U` nhưng lớn hơn 0.
- `STOCK_DATA_UNKNOWN`: chưa có căn cứ tồn hợp lệ.
- `SOURCE_MISMATCH`: sai khác định danh dòng, đơn vị hoặc phiên bản nguồn.

Đây là **bộ mã nội bộ giả lập**, không phải mã chuẩn quốc gia hay mã FHIR. Ghi chú tự do chỉ bổ sung hoàn cảnh, không thay mã lý do và các số lượng bắt buộc.

## 5. Luồng nhận diện và ghi nhận trên dữ liệu giả lập

Luồng dưới đây dừng ở hồ sơ theo dõi phần chưa đáp ứng. Nó không điều khiển hàng hóa, không sinh giao dịch xuất kho và không mô tả thao tác cấp phát.

```mermaid
flowchart TD
    A[Nhận tham chiếu dòng yêu cầu và phiên bản] --> B{Đủ định danh và đơn vị?}
    B -- Không --> X[Ghi vấn đề dữ liệu cần xác minh]
    B -- Có --> C[Đối soát bản ghi lịch sử hợp lệ để xác định U]
    C --> D{U hợp lệ và lớn hơn 0?}
    D -- Dữ liệu lỗi --> X
    D -- U bằng 0 --> Y[Không tạo phần chưa đáp ứng mới]
    D -- Có --> E{Có ảnh chụp tồn hợp lệ?}
    E -- Không --> F[Ghi U với lý do chưa xác minh tồn]
    E -- Có --> G[So sánh U với A và lưu căn cứ]
    G --> H[Ghi hoặc cập nhật hồ sơ hành chính theo dõi U]
    F --> H
    H --> I[Gắn người phụ trách và dấu vết phiên bản]
    I --> J[Đưa vào danh sách đối soát hành chính]
```

### 5.1. Xác minh đúng nguồn nhu cầu

Một yêu cầu gửi lại sau lỗi mạng phải được nhận diện là cùng yêu cầu, không phải nhu cầu mới. Mã lịch hẹn không đủ làm khóa vì một lịch hẹn có thể liên quan nhiều dòng yêu cầu; mã người bệnh cũng không đủ vì một người có thể có nhiều lượt khám.

Nếu nguồn yêu cầu không còn đúng phiên bản được hồ sơ thiếu tham chiếu, dừng việc đưa ra kết luận mới từ bộ dữ liệu trộn phiên bản. Ghi rõ “cần đối soát phiên bản nguồn” thay vì tự kéo số lượng mới vào hồ sơ cũ.

### 5.2. Tính phần chưa đáp ứng từ dữ liệu lịch sử

Lấy `H` từ các bản ghi được xác định là hợp lệ theo hợp đồng dữ liệu của hệ thống. Không cộng lại bản tin gửi trùng, không cộng đồng thời một phiên bản bị thay thế và phiên bản thay thế của cùng sự kiện. Mỗi lần tính `U` phải giải thích được các bản ghi đầu vào.

Nếu thông tin lịch sử chưa đầy đủ, lưu tình trạng “chưa xác minh số lượng lịch sử”, không khẳng định toàn bộ `N` đều chưa đáp ứng. Mất kết nối không làm các sự kiện quá khứ biến mất.

### 5.3. Phân loại căn cứ tồn

Hệ thống ghi riêng kết quả kiểm tra hợp lệ của ảnh chụp tồn. Khi `U > 0` và `A = 0` đã xác minh, mới dùng lý do hết hàng trong phạm vi xét. Nếu thông tin tồn chưa rõ, vẫn có thể có công việc theo dõi `U`, nhưng lý do phải là chưa xác minh dữ liệu tồn.

Một sự kiện “đã kiểm tra tồn” không thay đổi `H`. Do đó, việc đọc lại ảnh chụp hoặc đổi mã lý do không tạo bằng chứng đáp ứng và không tự giảm `U`.

### 5.4. Ghi hồ sơ và bàn giao trách nhiệm hành chính

Hồ sơ phải có vai trò phụ trách, thời điểm ghi và mốc rà soát. Bàn giao giữa hai nhóm phải lưu được bên giao, bên nhận và trạng thái tiếp nhận công việc. “Đã thông báo” chỉ phản ánh thông điệp đã được ghi nhận, không có nghĩa người nhận đã xử lý, và càng không có nghĩa nhu cầu đã được đáp ứng.

Nếu thông báo lỗi, hồ sơ thiếu vẫn tồn tại. Trạng thái thông báo được theo dõi riêng để việc gửi lại không làm tăng số lượng thiếu. Nội dung hiển thị cho nhóm có quyền phù hợp cần trung tính: “Còn 7 ĐV-MP chưa đáp ứng theo dữ liệu đối soát; căn cứ tồn khả dụng bằng 0 tại phạm vi DT-MP-01”. Không thêm lời khuyên sử dụng hay cam kết cung ứng.

## 6. Mô hình trạng thái không đánh tráo ý nghĩa

Nên tách ít nhất ba chiều, thay vì gom vào một trường `status`:

| Chiều trạng thái | Giá trị minh họa | Câu hỏi trả lời |
|---|---|---|
| Tình trạng số lượng | `UNRESOLVED_PRESENT`, `QUANTITY_UNVERIFIED`, `DATA_CONFLICT` | Còn bao nhiêu và số liệu có đáng tin không? |
| Căn cứ thiếu | `STOCKOUT_CONFIRMED`, `STOCK_DATA_UNKNOWN` hoặc mã nội bộ tương ứng | Có căn cứ kết luận nguyên nhân chưa? |
| Công việc hành chính | `RECORDED`, `ASSIGNED`, `REVIEW_REQUIRED` | Ai đang theo dõi và cần rà soát gì? |

Hoàn thành công việc “ghi nhận thiếu” chỉ có nghĩa đã lập đủ hồ sơ. Nó không làm dòng yêu cầu thành đã đáp ứng đủ. Một công việc theo dõi có thể được chuyển vai trò phụ trách trong khi `U` vẫn giữ nguyên.

FHIR R4 `Task` phân biệt việc theo dõi công việc với chi tiết nghiệp vụ của đối tượng được tham chiếu, đồng thời có trạng thái và ngữ cảnh trạng thái nghiệp vụ. Đây là gợi ý hữu ích khi phân tích việc ghi nhận thiếu; mô hình trạng thái nội bộ ở trên là thiết kế học tập, không phải ánh xạ FHIR sẵn dùng. [HL7 FHIR R4: Task](https://hl7.org/fhir/R4/task.html).

Bài không định nghĩa điều kiện thực hiện đáp ứng tiếp, thay đổi yêu cầu, hủy hay kết thúc nghĩa vụ. Khi có sự kiện ngoài phạm vi đó, cần quy trình có thẩm quyền và bằng chứng riêng; không dùng chức năng ghi nhận thiếu để tự tạo các sự kiện ấy.

## 7. Sản phẩm mẫu: ca đối soát còn 7 đơn vị, không phải 7 lần yêu cầu

### 7.1. Dữ kiện ban đầu

Tại cơ sở giả lập `CS-MP-01`, bộ dữ liệu có:

| Dữ kiện | Giá trị |
|---|---|
| Người bệnh/lượt | `NB-MP-017` / `LK-MP-061` |
| Dòng nguồn | `YC-MP-208/v2`, dòng `D-01` |
| Mã hàng trừu tượng | `HH-MO-PHONG-A` |
| Đơn vị | `ĐV-MP` |
| Nhu cầu nguồn `N` | 12 |
| Lịch sử hợp lệ | `LS-MP-511/v1`: 3; `LS-MP-512/v1`: 2 |
| Tổng lịch sử `H` | 5 |
| Ảnh chụp tồn | `TON-MP-014/v3`, điểm `DT-MP-01`, `A = 0` |
| Thời điểm quan sát | `2030-04-12T09:00:00+07:00` |
| Thời điểm nhận | `2030-04-12T09:00:10+07:00` |
| Giả định hiệu lực | Ảnh chụp còn hiệu lực tại lúc ghi nhận trong ca này |
| Công việc theo dõi | Chưa có hồ sơ thiếu cho đúng khóa dòng nguồn này |

Tính trên bộ dữ liệu giả lập:

```text
H = 3 + 2 = 5 ĐV-MP
U = 12 - 5 = 7 ĐV-MP
A = 0 ĐV-MP, đã xác minh
S = max(0, 7 - 0) = 7 ĐV-MP
```

Kết quả cần lưu là một hồ sơ `TH-MP-031/v1`, gắn đúng dòng nguồn, có `unresolvedUnits = 7`, căn cứ `TON-MP-014/v3`, lý do `STOCKOUT_CONFIRMED`, vai trò phụ trách `NHOM-DOI-SOAT-MP` và dấu vết ghi nhận. Cả `N = 12` lẫn `H = 5` được giữ nguyên. Không tạo sự kiện hàng hóa hay sự kiện đáp ứng mới.

### 7.2. Những lần xuất hiện tiếp theo của cùng dữ kiện

| Sự kiện dữ liệu | Cách diễn giải và ghi nhận đúng | Số `U` sau đối soát |
|---|---|---:|
| Cùng yêu cầu ghi nhận được gửi lại với cùng mã sự kiện | Trả về kết quả ghi nhận đã có; không thêm hồ sơ trùng và không cộng thêm 7 | 7 |
| Ảnh chụp mới hợp lệ `TON-MP-015/v1` vẫn có `A = 0` | Thêm bằng chứng kiểm tra mới vào lịch sử cùng hồ sơ; không tạo nhu cầu mới | 7 |
| Bản tin `LS-MP-512/v1` được gửi lại | Nhận diện trùng theo mã và phiên bản; `H` vẫn là 5 | 7 |
| Nguồn tồn tạm mất kết nối | Giữ lịch sử đã xác nhận; hiển thị rõ chưa có căn cứ mới, không khẳng định lại tồn hiện tại | 7 theo lần đối soát số lượng hợp lệ gần nhất |
| Ảnh chụp mới hợp lệ cho biết `A = 4` | Lưu đánh giá thiếu theo ảnh chụp mới là 3; không tạo bằng chứng đáp ứng từ số tồn | 7 |

Khi `A = 4`, cần hiển thị được hai dòng thông tin khác nhau: “chưa đáp ứng: 7” và “chênh lệch so với ảnh chụp tồn khả dụng mới: 3”. Nếu giao diện chỉ còn một ô “thiếu”, người dùng dễ hiểu sai phạm vi của số 3.

### 7.3. Cách đọc bản tổng hợp

Giả sử kiểm tra tồn ba lần đều cho kết quả bằng 0. Báo cáo có thể ghi “3 lần kiểm tra, 1 dòng yêu cầu còn chưa đáp ứng, 7 ĐV-MP chưa đáp ứng”. Không được báo “21 ĐV-MP thiếu” bằng cách cộng ba ảnh chụp của cùng một nghĩa vụ.

Muốn xem tình trạng tại cuối một ngày giả lập, chọn phiên bản đối soát có hiệu lực ở thời điểm cắt dữ liệu. Muốn xem diễn biến, trình bày các phiên bản theo thời gian. Hai báo cáo này có mục đích khác nhau, không cộng lẫn ảnh chụp với luồng sự kiện.

### 7.4. Bộ đầu ra hành chính và tiêu chí nghiệm thu

Ca bắt đầu từ dữ kiện ở mục 7.1 và kết thúc khi hồ sơ theo dõi được lưu, gắn vai trò phụ trách và xuất hiện đúng một lần trong danh sách đối soát. Đây là điểm kết thúc của bài; mọi kết quả xử lý ở quy trình khác đều ngoài phạm vi, không được giả định đã xảy ra.

| Thành phần đầu ra | Giá trị hoàn chỉnh của ca mẫu |
|---|---|
| Hồ sơ / phiên bản | `TH-MP-031/v1` |
| Khóa nguồn | `YC-MP-208/v2`, dòng `D-01`, `HH-MO-PHONG-A`, `ĐV-MP` |
| Ngữ cảnh được phân quyền | `NB-MP-017`, `LK-MP-061` |
| Số lượng | `requestedUnits = 12`, `historicalRecordedUnits = 5`, `unresolvedUnits = 7` |
| Căn cứ lịch sử | `LS-MP-511/v1 = 3`, `LS-MP-512/v1 = 2`, mỗi bản ghi tính một lần |
| Căn cứ tồn | `TON-MP-014/v3`, `DT-MP-01`, `availableUnits = 0`, `S = 7` |
| Thời điểm căn cứ | Quan sát `2030-04-12T09:00:00+07:00`; nhận `2030-04-12T09:00:10+07:00` |
| Ba chiều trạng thái | Số lượng `UNRESOLVED_PRESENT`; lý do `STOCKOUT_CONFIRMED`; công việc `ASSIGNED` |
| Người phụ trách | Vai trò `NHOM-DOI-SOAT-MP`, nhận công việc hành chính trong ca giả lập |
| Ghi nhận | Tác nhân giả lập `NV-HC-MP-01`, lúc `2030-04-12T09:01:00+07:00`, lý do tạo “đối soát nguồn và ảnh chụp tồn hợp lệ” |
| Mốc rà soát | `2030-04-12T10:00:00+07:00`, do đề bài giả định cho công việc hành chính, không phải lời hẹn cung ứng |
| Chống trùng | Sự kiện ghi nhận `EV-MP-031`, mã liên kết `COR-MP-031`; gửi lại cùng sự kiện trả cùng hồ sơ |
| Liên kết tài chính | `TC-MP-087`, chỉ tham chiếu để đối soát riêng theo quyền |
| Dòng báo cáo đầu ra | 1 hồ sơ, 1 dòng yêu cầu, `7 ĐV-MP` chưa đáp ứng tại mốc ghi nhận |

Các tiêu chí sau là bộ kiểm thử chấp nhận của **mô hình học tập**, không phải lệnh thực hiện cấp phát:

| Mã | Given — Dữ kiện | When — Tình huống kiểm chứng | Then — Kết quả hành chính phải thấy |
|---|---|---|---|
| AC-01 | Đúng nguồn, `N = 12`, lịch sử hợp lệ `3 + 2`, `A = 0` còn hiệu lực | Ghi nhận sự kiện `EV-MP-031` lần đầu | Có đúng `TH-MP-031/v1`, `U = 7`, `S = 7`, lý do hết hàng có phạm vi, vai trò phụ trách và căn cứ đầy đủ |
| AC-02 | `EV-MP-031` đã được ghi nhận | Nhận lại chính sự kiện đó | Trả lại hồ sơ đã có; không thêm dòng tổng hợp, không tăng `U`, không thêm một lần kiểm tra thực tế |
| AC-03 | `U = 7`, có ảnh chụp mới hợp lệ `A = 4` | Đối soát lại căn cứ tồn | Lưu phiên bản đánh giá mới với `S = 3`, lý do `INSUFFICIENT_SNAPSHOT`; `U = 7`, `N = 12`, `H = 5` không đổi, giữ bản cũ |
| AC-04 | Lịch sử hợp lệ vẫn cho `U = 7`, ảnh chụp tồn không còn hiệu lực | Ghi nhận lần rà soát chưa có căn cứ mới | Hiển thị `U = 7` theo đối soát số lượng đã xác minh; `S` hiện tại chưa xác định, lý do `STOCK_DATA_UNKNOWN`; không ghi số 0 thay dữ liệu thiếu |
| AC-05 | Nguồn nhận được là phiên bản khác hoặc `H > N` | Kiểm tra dữ liệu đầu vào | Đánh dấu xung đột và giao rà soát; không thay bộ số liệu đã xác nhận bằng một kết quả giả hợp lệ |
| AC-06 | Vai trò quản trị dữ liệu tồn không có quyền sửa nguồn yêu cầu hay xem tiền | Kiểm tra quyền xem và sửa | Chỉ thấy căn cứ tồn cần thiết; thao tác ngoài quyền bị từ chối và có nhật ký, không làm đổi hồ sơ nguồn hoặc tài chính |

### 7.5. Vì sao chọn thiết kế này?

1. **Tách khóa hồ sơ và khóa sự kiện:** Khóa dòng nguồn xác định nghĩa vụ đang theo dõi; mã sự kiện xác định lần nhận dữ liệu. Nhờ đó nhiều lần kiểm tra thật có thể cùng thuộc một hồ sơ, còn một thông điệp gửi lại không sinh nhu cầu mới.
2. **Tách `U` khỏi `S` và lưu căn cứ phiên bản:** Khi ảnh chụp chuyển từ 0 sang 4, giao diện giải thích được vì sao `S` đổi còn `U` giữ nguyên. Giữ cả quan sát và thời điểm nhận giúp không để dữ liệu đến muộn viết lại hiện trạng.
3. **Tách hoàn tất ghi nhận khỏi đáp ứng và tiền:** Vai trò phụ trách chỉ nhận công việc theo dõi; trạng thái thông báo, số lượng và tham chiếu `TC-MP-087` có nghĩa riêng. Không có chuyển trạng thái nào trong ca này được dùng làm bằng chứng hàng hóa, kết quả chuyên môn hoặc thanh toán.

## 8. Tài chính: theo dõi riêng, không suy từ trạng thái thiếu

Việc còn phần chưa đáp ứng có thể cần đối soát tài chính, nhưng bản ghi thiếu không phải bằng chứng cho phép ghi doanh thu, đòi bảo hiểm, hoàn tiền hoặc thay đổi người chịu tiền. Bài chỉ minh họa sự tách biệt dữ liệu và trách nhiệm.

Trong **mô hình tiền giả lập tuyến tính của riêng ca này**, mỗi `ĐV-MP` có giá quy ước 10.000 đồng; phần dự kiến người bệnh chịu là 40%, bên bảo hiểm giả lập chịu 60%. Đây không phải chính sách quyền lợi hoặc quy tắc thanh toán thực tế. Không có phụ phí, giới hạn, làm tròn hoặc điều kiện loại trừ trong ví dụ.

| Phạm vi số lượng | Giá trị quy ước | Người bệnh dự kiến chịu | Bảo hiểm giả lập dự kiến chịu |
|---|---:|---:|---:|
| Toàn bộ `N = 12` | 120.000 | 48.000 | 72.000 |
| Phần có lịch sử `H = 5` | 50.000 | 20.000 | 30.000 |
| Phần chưa đáp ứng `U = 7` | 70.000 | 28.000 | 42.000 |

Bảng dùng để đối chiếu phân tách, không tuyên bố số nào đã được thu, được duyệt hay phải hoàn. Nếu giả định có biên nhận đã thu trước 48.000 đồng từ người bệnh, đó là một sự kiện tiền riêng. Số 28.000 đồng liên quan phần chưa đáp ứng trong phép tính chỉ là **giá trị cần xem xét khi đối soát**, không phải lệnh hoàn tiền hay kết luận được giữ lại.

Tương tự, 42.000 đồng ở cột bảo hiểm của phần chưa đáp ứng không phải khoản chắc chắn được chi trả. Bản ghi thiếu chỉ cần tham chiếu hồ sơ đối soát `TC-MP-087`, để nhóm có quyền nhìn thấy phần tách và các chứng từ liên quan. Khi hệ thống khác xử lý hủy một dịch vụ đã thu tiền hoặc điều chỉnh tài chính, phải có hồ sơ có thẩm quyền và lịch sử riêng; bài này không tạo các giao dịch đó.

Điểm BA cần làm rõ là thời điểm nào được ghi nhận nghĩa vụ tài chính, ai có quyền xác nhận và làm sao liên kết tới đúng phiên bản nhu cầu. Không dùng một nhãn “đã thanh toán” để che phần `U` còn chưa đáp ứng.

## 9. Quyền truy cập và lưu vết

Nguyên tắc của bài là chỉ cho xem thông tin cần cho công việc được phân công, với ngữ cảnh người bệnh được giới hạn theo vai trò. Mã giả lập trong bài không cho phép đưa dữ liệu thật vào môi trường học tập.

| Vai trò giả lập | Phạm vi cần xem hoặc ghi | Giới hạn quan trọng |
|---|---|---|
| Nhóm ghi nhận hành chính | Định danh dòng nguồn, số lượng đối soát, lý do và vai trò theo dõi | Không sửa nội dung chỉ định hoặc ghi nhận sự kiện đáp ứng ngoài phạm vi |
| Nhóm quản trị dữ liệu tồn | Mã hàng trừu tượng, phạm vi, ảnh chụp và chất lượng dữ liệu tồn | Không cần xem toàn bộ hồ sơ lâm sàng |
| Nhóm tài chính | Tham chiếu dòng nguồn, `U`, giá trị đối chiếu, chứng từ được phân quyền | Không tự sửa số lượng lịch sử để làm khớp tiền |
| Nhóm quản trị định danh | Tham chiếu cần thiết khi có nghi vấn trùng hồ sơ | Không gộp tự động từ một hồ sơ thiếu |
| Kiểm toán được ủy quyền | Lịch sử phiên bản, tác nhân, mục đích truy cập, kết quả sự kiện | Không được dùng quyền xem để xóa hoặc viết lại lịch sử |

Một điều chỉnh thông tin sai phải lưu: giá trị trước và sau, lý do, tác nhân, thời điểm, phiên bản nguồn và bản ghi bị thay thế. Không xóa bản cũ để báo cáo chỉ còn số đẹp. Nếu phát hiện liên kết nhầm hồ sơ, giữ dấu vết nguồn sai và liên kết đã được xác nhận theo quy trình quản trị; không tự gộp hồ sơ người bệnh.

Có hai câu hỏi khác nhau cần trả lời:

- **Nguồn gốc bản ghi:** Phiên bản hồ sơ thiếu này được tạo hoặc sửa từ dữ liệu nào, bởi ai? FHIR R4 `Provenance` mô tả ngữ cảnh hình thành và chỉnh sửa một phiên bản tài nguyên. [HL7 FHIR R4: Provenance](https://hl7.org/fhir/R4/provenance.html).
- **Nhật ký truy cập và hành động:** Ai đã xem, tạo, sửa hoặc bị từ chối quyền, vào lúc nào? FHIR R4 `AuditEvent` phục vụ ghi nhận sự kiện kiểm toán, trong đó có các sự kiện liên quan bảo mật và quyền truy cập. [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

Hai lớp này hỗ trợ đối soát nhưng không thay bảng nghiệp vụ lưu `N`, `H`, `U` và căn cứ tồn. Nếu một kết quả chuyên môn được điều chỉnh ở luồng khác, bản ghi thiếu chỉ giữ tham chiếu phù hợp và không viết lại nội dung hay lịch sử kết quả.

## 10. Những điểm BA cần chốt trong yêu cầu hệ thống

### 10.1. Hợp đồng dữ liệu giữa các hệ thống

Cần thống nhất một chủ sở hữu cho từng trường: nguồn yêu cầu quản lý `N` và phiên bản; nguồn lịch sử cung cấp bằng chứng để xác định `H`; nguồn tồn cung cấp `A` theo phạm vi; hồ sơ thiếu quản lý căn cứ đánh giá, `U` đã đối soát và trách nhiệm theo dõi. Một hệ thống có thể đảm nhiệm nhiều vai trò nhưng vẫn phải tách nghĩa dữ liệu.

Cùng một sự kiện được gửi lại phải cho cùng hiệu quả nghiệp vụ. Khóa nhận diện trùng của thông điệp không nhất thiết giống khóa hồ sơ thiếu: nhiều lần kiểm tra khác nhau có thể thuộc cùng một hồ sơ, còn cùng một thông điệp gửi lại không được tạo thêm một lần kiểm tra thực tế.

Hai người cùng cập nhật một hồ sơ cần nhìn thấy xung đột phiên bản. Bản ghi cũ không được ghi đè bản mới chỉ vì thông điệp tới muộn. Hệ thống phải giữ cả thời điểm sự kiện xảy ra và thời điểm nhận để giải thích thứ tự đối soát.

### 10.2. Giao diện và báo cáo

Màn hình theo dõi cần đặt cạnh nhau: nhu cầu nguồn, lịch sử đã đối soát, phần chưa đáp ứng, phạm vi tồn, thời điểm ảnh chụp và tình trạng xác minh. Nếu số liệu lỗi, hiển thị lỗi thay vì số 0 mặc định.

Báo cáo hành chính có thể theo dõi số dòng còn `U > 0`, tổng `U` theo cùng mã hàng và đơn vị, số hồ sơ chưa xác minh dữ liệu, tuổi hồ sơ và số hồ sơ chưa có vai trò phụ trách. Không cộng các đơn vị khác nhau vào một tổng số lượng duy nhất. Chỉ số cần ghi rõ thời điểm cắt dữ liệu; số lần phát hiện thiếu không thay thế số đơn vị chưa đáp ứng.

### 10.3. Các câu hỏi phân tích còn phải được cơ sở trả lời

- Trường tồn khả dụng nào là nguồn chính thức và phạm vi nào được phép đưa ra kết luận?
- Ảnh chụp có hiệu lực bao lâu, hệ thống thể hiện mất kết nối thế nào?
- Bản ghi lịch sử bị thay thế được nhận diện ra sao khi tính `H`?
- Vai trò nào chịu trách nhiệm xác minh xung đột định danh, số lượng hoặc phiên bản?
- Ai được xem số tiền người bệnh và bên bảo hiểm dự kiến chịu, ai xác nhận chứng từ riêng?
- Thời hạn rà soát hồ sơ hành chính được định nghĩa thế nào để không bị hiểu là cam kết chuyên môn hoặc cung ứng?

Không tự điền những câu trả lời này bằng một thông lệ tưởng tượng. Chúng là điều kiện thiết kế cần được chủ quy trình xác nhận trước khi áp dụng ngoài bộ dữ liệu học tập.

## Lỗi thường gặp và cách sửa

| Lỗi / biểu hiện sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Gán `U = 3` khi `N = 12`, `H = 5`, `A = 4` | Lấy chênh lệch ảnh chụp tồn làm phần chưa đáp ứng; che mất 4 đơn vị chưa có bằng chứng lịch sử | Tính `U = 7` từ nguồn và lịch sử; ghi riêng `S = 3`, cùng đơn vị và căn cứ ảnh chụp |
| Mất kết nối tồn được lưu thành `A = 0` | Trộn “chưa biết” với giá trị đã quan sát; báo hết hàng không có căn cứ | Giữ dữ liệu hiện tại chưa xác định, ghi `STOCK_DATA_UNKNOWN`; bảo toàn ảnh chụp cũ cùng thời điểm, không dùng làm kết luận hiện tại |
| Ba lần kiểm tra cùng dòng `U = 7` thành thiếu 21 | Cộng các ảnh chụp của cùng một nghĩa vụ như ba nhu cầu khác nhau | Tách số lần kiểm tra khỏi tổng số lượng; lấy đúng phiên bản hiệu lực mỗi khóa dòng tại mốc cắt, báo 1 dòng / 7 đơn vị |
| Dùng `max(0, N - H)` để giấu `H > N` | Che lỗi lịch sử, đơn vị hoặc phiên bản và tạo vẻ đã đáp ứng đủ | Giữ giá trị phát hiện, đánh dấu xung đột và giao đối soát; không đưa số 0 giả hợp lệ vào tổng số liệu xác nhận |
| Thông điệp cũ ghi đè vai trò phụ trách hoặc nguồn phiên bản mới | Không kiểm tra phiên bản đích; mất lịch sử và trách nhiệm hành chính | Kiểm tra phiên bản mong đợi trước cập nhật, từ chối ghi đè cũ, lưu dấu vết xung đột; không tự trộn hai phiên bản nguồn |
| Đánh dấu “đã đáp ứng” hoặc “phải hoàn” vì công việc ghi nhận đã xong | Gom trạng thái công việc, số lượng và tiền vào một trường; suy kết quả ngoài phạm vi | Giữ ba chiều trạng thái riêng, chỉ tham chiếu hồ sơ tài chính được phân quyền; giữ `N`, `H`, `U` và các kết quả ngoài phạm vi không đổi |

## Bài thực hành

Mỗi bài sau là một bộ dữ liệu độc lập, không nối tiếp ca ở mục 7 hoặc cộng dồn với bài khác. Chỉ lập đầu ra hành chính trên dữ liệu trừu tượng; không suy ra hành động đáp ứng tiếp theo.

### Bài 1. Phân biệt hai số lượng cơ bản

Đầu vào: `YC-MP-301/v1`, dòng `D-02`, `HH-MO-PHONG-B`, `ĐV-MP`; `N = 9`. Hai bản ghi lịch sử hợp lệ, khác nhau có số lượng 2 và 1. Ảnh chụp `TON-MP-301/v1` đúng mã, đơn vị, phạm vi `DT-MP-02`, còn hiệu lực, `A = 0`. Các định danh đều đã xác minh.

Yêu cầu: Tính `H`, `U`, `S`; viết một dòng đầu ra gồm khóa nguồn, số lượng và mã lý do; nêu hai trường nguồn không được thay đổi chỉ vì ghi nhận thiếu.

### Bài 2. Lịch sử gửi lại và căn cứ tồn hết hiệu lực

Đầu vào: `YC-MP-302/v1`, dòng `D-01`, `HH-MO-PHONG-C`, `ĐV-MP`, `N = 10`. Lịch sử đã xác minh đầy đủ gồm `LS-MP-601/v1 = 4`, `LS-MP-602/v1 = 2`; sau đó nhận lại `LS-MP-602/v1 = 2` với cùng mã sự kiện. Ảnh chụp tồn cũ ghi `A = 0` nhưng đã hết hiệu lực theo giả định đề bài; nguồn tồn hiện mất kết nối.

Yêu cầu: Viết bảng `H`, `U`, `A hiện tại`, `S hiện tại`, mã lý do; nêu cách giữ bằng chứng cũ và cách phản ánh bản tin trùng. Giải thích vì sao không thể khẳng định hết hàng hiện tại.

### Bài 3. Bản cập nhật hành chính đến muộn

Đầu vào: `TH-MP-401/v1` gắn đúng nguồn `YC-MP-401/v1`, dòng `D-01`; `N = 8`, `H = 2`, `U = 6`, ảnh chụp hợp lệ lúc 10:00 có `A = 0`. Lúc 10:02 hồ sơ hành chính được cập nhật thành `TH-MP-401/v2`, vai trò phụ trách từ `NHOM-A` sang `NHOM-B`, không đổi số lượng. Lúc 10:03 nhận một cập nhật yêu cầu phiên bản đích `v1`, muốn ghi vai trò `NHOM-A`; không có dữ liệu nguồn, lịch sử hoặc căn cứ tồn mới.

Yêu cầu: Lập bảng “trước / sau xử lý thông điệp muộn” cho phiên bản hiện hành, vai trò và `U`; xác định kết quả xử lý xung đột. Liệt kê ít nhất sáu trường dấu vết cần ghi, không tự chấp nhận một phiên bản mới từ nội dung cũ.

### Bài 4. Thiết kế báo cáo và tách tiền theo quyền

Đầu vào: Hai dòng độc lập tại cùng mốc cắt đều đã xác minh, cùng `HH-MO-PHONG-G`, `ĐV-MP`, cùng phạm vi; dòng `YC-MP-501/v1/D-01` có `N = 10`, `H = 3`; dòng `YC-MP-502/v1/D-01` có `N = 6`, `H = 2`. Mỗi dòng có hai lần kiểm tra thật khác nhau, tất cả ảnh chụp đều hợp lệ `A = 0` và không làm đổi lịch sử. Mô hình tiền riêng của bài tập: 10.000 đồng/đơn vị, người bệnh dự kiến chịu 40%, bảo hiểm giả lập 60%, không phí khác hoặc làm tròn. Không có chứng từ thu, duyệt hoặc hoàn tiền.

Yêu cầu: Lập báo cáo số dòng, số lần kiểm tra, tổng `U` và tổng `S` theo ảnh chụp mới nhất mỗi dòng; tính phần tiền quy ước cho tổng `U` của từng bên. Viết ba tiêu chí Given–When–Then bao phủ chống cộng trùng ảnh chụp, giới hạn quyền nhóm dữ liệu tồn và không suy kết quả thanh toán. Giao diện nhóm tồn chỉ cần mã trừu tượng, phạm vi, ảnh chụp và chất lượng dữ liệu, không cần số tiền hay ngữ cảnh người bệnh.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** `H = 2 + 1 = 3`, `U = 9 - 3 = 6`, `S = max(0, 6 - 0) = 6 ĐV-MP`. Dòng đầu ra: `YC-MP-301/v1 / D-02 / HH-MO-PHONG-B / ĐV-MP | U = 6 | S = 6 | STOCKOUT_CONFIRMED | TON-MP-301/v1 / DT-MP-02`. Giữ `N = 9` và `H = 3` vì công việc ghi nhận không thay nguồn hay tạo thêm bằng chứng lịch sử.

**Bài 2.**

| Trường | Kết quả |
|---|---|
| `H` | `4 + 2 = 6 ĐV-MP` |
| `U` | `10 - 6 = 4 ĐV-MP` |
| `A hiện tại` | Chưa xác định |
| `S hiện tại` | Chưa xác định |
| Mã lý do | `STOCK_DATA_UNKNOWN` |

Bản gửi lại không tăng `H` vì cùng sự kiện và phiên bản đã tính. Giữ ảnh chụp cũ cùng thời điểm và dấu hết hiệu lực như bằng chứng quá khứ; không xóa cũng không dùng nó để khẳng định hiện trạng. Mất kết nối chỉ là thiếu căn cứ mới, không phải một quan sát bằng 0.

**Bài 3.**

| Trường | Trước nhận thông điệp muộn | Sau xử lý thông điệp muộn |
|---|---|---|
| Phiên bản hiện hành | `TH-MP-401/v2` | `TH-MP-401/v2` |
| Vai trò phụ trách | `NHOM-B` | `NHOM-B` |
| `U` | 6 | 6 |

Từ chối cập nhật do sai phiên bản đích và đưa xung đột vào đối soát, không thay vai trò bằng dữ liệu cũ. Dấu vết gồm mã hồ sơ, mã thông điệp, tác nhân/vai trò gửi, phiên bản mong đợi `v1`, phiên bản thực tế `v2`, thời điểm nhận 10:03, thay đổi được đề nghị và kết quả từ chối kèm lý do. Không có bằng chứng lịch sử mới nên `U` không đổi; bản cập nhật bị từ chối không trở thành phiên bản nghiệp vụ hiện hành.

**Bài 4.** Hai dòng có `U` lần lượt 7 và 4; báo cáo là **2 dòng, 4 lần kiểm tra thật, tổng `U = 11`, tổng `S = 11 ĐV-MP`** từ hai ảnh chụp mới nhất. Tổng tiền quy ước phần chưa đáp ứng là 110.000 đồng, phần người bệnh 44.000, bảo hiểm giả lập 66.000. Đây chỉ là phân tách dự kiến của bài tập, không phải số đã thu, được duyệt hay phải hoàn.

- Given hai ảnh chụp cho mỗi dòng, When tổng hợp tại mốc cắt, Then chỉ lấy một phiên bản hiệu lực mỗi dòng để tổng `U = 11`, không cộng thành 22; số lần kiểm tra vẫn là 4.
- Given vai trò quản trị dữ liệu tồn, When mở báo cáo, Then chỉ hiện các trường tồn được yêu cầu trong đề, không lộ tiền hoặc ngữ cảnh người bệnh; yêu cầu ngoài quyền bị từ chối và ghi nhật ký.
- Given không có chứng từ tiền, When hiển thị 44.000 và 66.000 cho nhóm tài chính có quyền, Then ghi rõ “giá trị quy ước cần đối soát”, không sinh nhãn đã thu, đã duyệt hoặc lệnh hoàn; thiếu hàng không chứng minh các kết quả đó.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `A >= U` chưa đủ để đánh dấu dòng yêu cầu đã được đáp ứng?
2. Khóa hồ sơ thiếu khác mã sự kiện nhận dữ liệu ở điểm nào?
3. Khi nào `U` có thể đã xác minh nhưng `S` hiện tại vẫn chưa xác định?
4. Vì sao hoàn tất công việc ghi nhận không đồng nghĩa kết thúc phần chưa đáp ứng?
5. `Provenance` và `AuditEvent` trả lời hai loại câu hỏi nào trong hồ sơ này?
6. Nếu phát hiện nguồn liên kết sang hồ sơ người bệnh nghi trùng hoặc một kết quả được điều chỉnh ở hệ thống khác, chức năng ghi nhận thiếu có được tự gộp hồ sơ hay viết lại kết quả không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. `A` chỉ là ảnh chụp tồn khả dụng, không dành riêng cho dòng yêu cầu và không phải bằng chứng lịch sử đáp ứng. Khi không có thay đổi hợp lệ từ nguồn lịch sử, `H` và `U` vẫn giữ nguyên dù `S = 0`.
2. Khóa hồ sơ xác định dòng nghĩa vụ theo nguồn, phiên bản, mã trừu tượng và đơn vị; mã sự kiện nhận diện một lần dữ liệu cụ thể. Nhiều kiểm tra thật có thể cùng một hồ sơ, còn gửi lại cùng sự kiện phải có cùng hiệu quả nghiệp vụ, không nhân số lượng.
3. Khi `N` và lịch sử hợp lệ đã đủ để tính `U`, nhưng không có ảnh chụp tồn hiện tại hợp lệ, chẳng hạn ảnh chụp hết hiệu lực hoặc nguồn tồn mất kết nối. Không thể tính `S` từ một `A` chưa biết.
4. Công việc đó chỉ xác nhận hồ sơ hành chính đã được ghi đủ và có trách nhiệm theo dõi. Nó không tạo bằng chứng đáp ứng và không thay nhu cầu nguồn, nên không tự làm `U` về 0 hoặc quyết định kết quả ngoài phạm vi.
5. `Provenance` giúp truy nguyên dữ liệu, tác nhân và hoạt động tạo/sửa một phiên bản; `AuditEvent` giúp xem sự kiện truy cập/hành động và quyết định quyền có liên quan. Cả hai bổ trợ việc đối soát chứ không thay bảng số lượng nghiệp vụ.
6. Không. Chỉ giữ tham chiếu và dấu vết cần thiết, nêu vấn đề dữ liệu để bộ phận có thẩm quyền xác minh; không biến thiếu hàng thành chức năng gộp định danh hoặc sửa kết quả. Kết quả xử lý tại hệ thống khác vẫn ngoài phạm vi bài.

</details>

## Checklist trước khi xuất bản

- [ ] Xác nhận mọi mã, số lượng, tiền và thời điểm đều giả lập; không chứa tên thuốc thật, liều hoặc hướng dẫn thao tác cấp phát.
- [ ] Phân biệt đủ hồ sơ người bệnh, lịch hẹn, lượt khám, dòng nguồn, lịch sử, kết quả và hồ sơ thiếu; không dùng một mã thay tất cả.
- [ ] Kiểm tra nguồn, phiên bản, mã trừu tượng và đơn vị khớp trước khi tính; trường hợp `H > N` được báo lỗi, không ép về 0.
- [ ] Tính `H` từ bản ghi lịch sử hợp lệ, không cộng bản tin gửi lại hoặc cả bản bị thay thế và bản thay thế.
- [ ] Hiển thị riêng `U` và `S`; chỉ tính `S` khi `A` đã xác minh, không âm và còn hiệu lực trong phạm vi kết luận.
- [ ] Thử ảnh chụp quá hạn và mất kết nối: không được tự gán `A = 0` hoặc khẳng định hết hàng hiện tại.
- [ ] Thử gửi lại cùng sự kiện: không tạo thêm hồ sơ, số lượng hay lần kiểm tra thật; thông điệp sai phiên bản đích không ghi đè hiện trạng.
- [ ] Đối chiếu báo cáo tại mốc cắt bằng một phiên bản hiệu lực mỗi dòng; không cộng các ảnh chụp hoặc đơn vị không cùng loại.
- [ ] Xác nhận hồ sơ có vai trò phụ trách, mốc rà soát hành chính và dấu vết trước/sau; mốc rà soát không là lời hẹn cung ứng.
- [ ] Kiểm thử quyền xem tồn, tiền và ngữ cảnh người bệnh theo vai trò; ghi nhật ký hành động và từ chối ngoài quyền.
- [ ] Đối chiếu phép chia tiền giả lập từng bên, đồng thời không suy trạng thái thu, duyệt bảo hiểm hay hoàn từ bản ghi thiếu.
- [ ] Kiểm tra mọi đầu ra dừng ở hồ sơ theo dõi: không tự gộp hồ sơ, sửa chỉ định/kết quả, chọn thay thế, tìm nguồn hoặc tạo sự kiện đáp ứng mới.

## 11. Tóm tắt

Nhận diện hết hàng cần một ảnh chụp tồn hợp lệ và đúng phạm vi. Ghi nhận phần chưa đáp ứng cần đối soát đúng dòng yêu cầu, phiên bản, đơn vị đếm và lịch sử. Trong mô hình của bài, `U = N - H`; kiểm tra tồn chỉ cung cấp căn cứ nguyên nhân, không làm `H` tăng hoặc `U` giảm.

Một hồ sơ theo dõi tốt giữ được số lượng còn lại, người phụ trách, căn cứ dữ liệu và lịch sử phiên bản. Nó không làm thay công việc chuyên môn, không tự thay đổi chỉ định, không xóa vấn đề định danh và không tự xử lý tiền hay quyền lợi bảo hiểm.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây dùng để tham khảo việc mô hình hóa công việc và lưu vết dữ liệu. Bộ mã, công thức đơn giản và tình huống giả lập trong bài là mô hình học tập, không phải quy trình cấp phát hay hồ sơ triển khai FHIR hoàn chỉnh.

1. [HL7 FHIR R4, phiên bản 4.0.1: Task](https://hl7.org/fhir/R4/task.html) — theo dõi công việc và trạng thái; tham khảo cho hồ sơ hành chính thiếu hàng.
2. [HL7 FHIR R4, phiên bản 4.0.1: Provenance](https://hl7.org/fhir/R4/provenance.html) — nguồn gốc và hoạt động hình thành hoặc sửa một phiên bản dữ liệu.
3. [HL7 FHIR R4, phiên bản 4.0.1: AuditEvent](https://hl7.org/fhir/R4/auditevent.html) — nhật ký sự kiện kiểm toán, quyền truy cập và hành động trên dữ liệu.
