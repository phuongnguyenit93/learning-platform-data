# Chuyển người bệnh sang phòng phù hợp theo quy trình đã được duyệt

> **Trọng tâm bài học:** Đặc tả bàn giao theo đúng lượt, căn cứ đã duyệt, cấu hình phòng và phản hồi có xác thực của bên nhận. **Nguyên tắc cốt lõi:** Tách gửi yêu cầu, chấp nhận tác vụ và tiếp nhận thực tế thành các sự kiện có bằng chứng riêng; đối soát tài nguyên đúng một lần mà không làm thay đổi trách nhiệm viện phí.

> **Phạm vi:** Bài học phân tích việc phân công phòng và xác nhận bàn giao về mặt nghiệp vụ, sau khi người có thẩm quyền đã ban hành quyết định chuyên môn. Quyết định ấy là đầu vào mờ: hệ thống tiếp nhận chỉ dùng mã tham chiếu, phiên bản, hiệu lực và phạm vi điểm đến được phê duyệt; không đọc nội dung để suy luận lại. Bài không hướng dẫn đánh giá triệu chứng, phân loại người bệnh, đặt tiêu chí chọn phòng lâm sàng hay quyết định chăm sóc. Mọi phòng, mã, số lượng và thời điểm bên dưới đều là dữ liệu giả lập.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt tám đối tượng dữ liệu trong bàn giao, chỉ ra vì sao chuyển phòng không tạo lượt, chỉ định hoặc kết quả mới.
- Lập bảng kiểm căn cứ, phiên bản, cấu hình và quyền của bên gửi, bên nhận, người đối soát trong phạm vi điểm đến đã duyệt.
- Tính dung lượng còn lại của từng phòng và tài nguyên dùng chung; kiểm chứng một lần giữ và một lần chuyển từ đang giữ sang đang dùng.
- Đặc tả chuỗi gửi yêu cầu, chấp nhận, tiếp nhận thực tế và hoàn tất bằng điều kiện nghiệm thu có bằng chứng.
- Xử lý gửi lặp, sai quyền, phản hồi cũ và sửa sai sau tiếp nhận bằng sự kiện truy nguyên được, đồng thời giữ ranh giới tài chính và chăm sóc.

## 1. Bài toán nghiệp vụ tại quầy tiếp nhận

Kết quả cần đạt của thao tác “chuyển phòng” không chỉ là in một số phòng. Cơ sở cần biết yêu cầu thuộc lượt khám nào, dựa vào quyết định phiên bản nào, phòng nào được phân công, bên nhận đã phản hồi chưa và lịch sử đã được ghi nhận ra sao.

Ví dụ, quầy gửi yêu cầu tới phòng A-201 nhưng màn hình bên nhận chưa cập nhật. Nếu quầy tự coi “đã gửi” là “đã nhận”, hai bên có thể cùng nghĩ bên kia đang theo dõi công việc. Ngược lại, nếu mỗi lần bấm lại đều tạo yêu cầu mới, một lượt khám có thể chiếm nhiều đơn vị tiếp nhận trên bảng điều phối.

**Ranh giới quan trọng:** Lỗi giấy tờ, lỗi phần mềm, tài nguyên hiển thị chưa đồng bộ hoặc vấn đề viện phí không được biến thành hướng dẫn trì hoãn chăm sóc. Luồng ngoại lệ dưới đây chuyển việc xử lý giao dịch hành chính cho đầu mối được chỉ định trong quy trình của cơ sở. Nó không quyết định người bệnh phải chờ ở đâu, chờ bao lâu hoặc có được tiếp cận chăm sóc hay không.

## 2. Xác định đúng đối tượng trước khi chuyển

| Đối tượng | Vai trò trong bàn giao phòng | Điều không được suy diễn |
| --- | --- | --- |
| Hồ sơ người bệnh `patientId` | Tham chiếu danh tính đã được đối chiếu theo quy trình tiếp nhận | Một người có nhiều lượt không có nghĩa cần gộp các lượt |
| Lịch hẹn `appointmentId` | Nguồn tham chiếu nếu lượt được hình thành từ lịch hẹn | Phòng ghi ở lịch hẹn chưa chắc là phân công hiện hành |
| Lượt khám `encounterId` | Phạm vi quản lý yêu cầu bàn giao đang xét | Chuyển phòng không mặc nhiên tạo lượt khám mới hoặc kết thúc lượt cũ |
| Quyết định đã duyệt `approvedDecisionRef` | Căn cứ ngoài chức năng này, có phiên bản và phạm vi điểm đến được phép | Nhân viên tiếp nhận không tự thay quyết định dựa vào thông tin chuyên môn |
| Yêu cầu bàn giao `handoffId` | Ghi bên gửi, bên nhận, trạng thái và phản hồi | Gửi thành công về kỹ thuật không có nghĩa bên nhận đã chấp nhận |
| Phân công phòng `assignmentId` | Liên kết lượt khám với phòng và khoảng hiệu lực nghiệp vụ | Phân công dự kiến không chứng minh người bệnh đang ở phòng |
| Chỉ định dịch vụ `serviceRequestId` | Chỉ tham chiếu nếu quyết định đã duyệt có liên kết | Chuyển phòng không tự tạo, sửa hoặc hủy chỉ định |
| Kết quả `resultId`, `resultVersion` | Được truy cập qua quyền riêng nếu cần trong quy trình khác | Thông điệp chuyển phòng không sao chép kết quả hoặc thay phiên bản kết quả |

Nếu phát hiện hai lịch hẹn giống nhau, chức năng này cần chỉ ra liên kết để đối chiếu với lượt đang xử lý, không tạo hai bàn giao chỉ vì tồn tại hai dòng lịch. Nếu nghi có hai hồ sơ người bệnh trùng nhau, ghi nhận ngoại lệ và chuyển quy trình xác minh có người phê duyệt; không tự gộp hồ sơ để giao dịch chuyển phòng đi tiếp.

Một lượt có thể đi qua nhiều phòng trong lịch sử. Trong mô hình đơn giản của bài này, tại cùng thời điểm chỉ có **một yêu cầu bàn giao còn hiệu lực cho cùng lượt và cùng bước nghiệp vụ**. Đây là bất biến của bài thực hành, không phải khẳng định mọi mô hình cơ sở y tế đều chỉ có một vị trí hoặc một công việc đồng thời.

## 3. “Phòng phù hợp” là gì trong phạm vi vận hành?

### 3.1. Đầu vào được duyệt là hợp đồng giữa hai chức năng

Giả sử hệ thống nguồn cung cấp quyết định `QD-009/v3` với:

```text
encounterId: LK-009
approvedDecisionRef: QD-009
decisionVersion: 3
approvalStatus: APPROVED
approvedRouteSet: [A-201, A-202]
routeSetVersion: RS-17
validityReference: HL-009
```

`approvedRouteSet` là tập điểm đến đã được cơ sở phê duyệt từ trước. Nhân viên tiếp nhận chỉ đối chiếu mã và hiệu lực. Nội dung dẫn đến tập này không được mô tả, tính toán hoặc diễn giải trong bài học. Trường `validityReference` trỏ đến thông tin hiệu lực ở nguồn có thẩm quyền, không phải khoảng thời gian do quầy tự đặt.

Nếu nguồn chỉ cấp một điểm đến, hệ thống phải giữ đúng điểm đến ấy. Nếu nguồn cấp nhiều điểm đến được phép, quy tắc phân công vận hành giữa các điểm đến này cũng phải được cơ sở duyệt sẵn. Không thêm một phòng ngoài tập vì “gần hơn”, “vắng hơn” hoặc do nhân viên tự đánh giá.

### 3.2. Tách bốn lớp thông tin

| Lớp | Câu hỏi nghiệp vụ | Ví dụ giả lập |
| --- | --- | --- |
| Phạm vi được duyệt | Phòng có nằm trong tập điểm đến của quyết định còn hiệu lực không? | `A-201` thuộc `RS-17` |
| Năng lực được cấu hình | Phòng được phép nhận loại **tác vụ hành chính** này trong phiên vận hành không? | Có cấu hình nhận tác vụ `BG-TIEPNHAN`, phiên cấu hình `CFG-12` |
| Tài nguyên vận hành | Đầu mối nhận, phiên máy trạm và tài nguyên dùng chung có trạng thái được xác nhận không? | Nhóm nhận `NHOM-A`; trạm `WS-A1`; kênh nội bộ đang hoạt động |
| Dung lượng phân công | Số đơn vị tiếp nhận đã giữ và đang dùng có vượt giới hạn mô phỏng không? | Giới hạn 2, đang dùng 1, đang giữ 0 |

“Năng lực” ở đây là khả năng xử lý tác vụ đã được cấu hình và công bố bởi đơn vị quản lý. Bài không đặt yêu cầu về nhân sự, trang thiết bị hay điều kiện chuyên môn để phục vụ một tình trạng bệnh. Các đánh giá đó nằm ngoài chức năng bàn giao hành chính.

Cũng cần phân biệt phòng tồn tại trong danh mục với phòng đang có phiên vận hành hợp lệ. HL7 FHIR R4 tách trạng thái danh mục `Location.status` khỏi `Location.operationalStatus`; tài nguyên Location biểu diễn địa điểm, không tự chứng minh có thể nhận một yêu cầu cụ thể. Đây là tham khảo mô hình dữ liệu, không phải thuật toán phân phòng của cơ sở. [HL7 FHIR R4: Location](https://hl7.org/fhir/R4/location.html).

### 3.3. Dữ liệu dung lượng phải có đơn vị

Bài thực hành dùng đơn vị **phân công tiếp nhận hành chính đồng thời**, không phải số giường, công suất điều trị hay tiêu chuẩn chuyên môn.

```text
dung_luong_con_lai = gioi_han_cau_hinh - so_dang_dung - so_dang_giu
```

Với giới hạn 2, đang dùng 1, đang giữ 0, dung lượng còn lại là `2 - 1 - 0 = 1`. Sau khi một giao dịch giữ thành công, số đang giữ thành 1 và dung lượng còn lại thành 0. Khi bên nhận xác nhận sự kiện tiếp nhận thực tế, giao dịch đổi một đơn vị từ “đang giữ” sang “đang dùng”; không cộng thêm lần thứ hai.

Phải chốt thêm các quy tắc:

- Một tài nguyên hành chính dùng chung cho hai phòng không được tính thành hai tài nguyên độc lập.
- Giá trị “không biết” khác giá trị 0. Dữ liệu cũ hoặc chưa xác nhận không được hiển thị như còn trống.
- Đổi giới hạn cấu hình không được sửa mất các phân công đã xảy ra; cần thời điểm hiệu lực và người phê duyệt.
- Số liệu trên màn hình chỉ là ảnh chụp. Quyết định ghi nhận phân công cần đối chiếu lại phiên bản hiện hành trong cùng giao dịch.
- Hết dung lượng mô phỏng là ngoại lệ điều phối của phần mềm, không phải kết luận về khả năng chăm sóc hay mệnh lệnh để người bệnh chờ.

## 4. Vai trò, trách nhiệm và dữ liệu được xem

| Vai trò | Quyền trong bài thực hành | Giới hạn |
| --- | --- | --- |
| Nhân viên tiếp nhận | Xem quyết định tham chiếu còn hiệu lực; khởi tạo, xem trạng thái, đề nghị rút yêu cầu của phạm vi được giao | Không sửa quyết định chuyên môn, tự thêm phòng hoặc tự nhận thay bên đích |
| Đầu mối điều phối | Xử lý xung đột nghiệp vụ; chọn trong tập đã được duyệt theo quy tắc vận hành được giao; yêu cầu nguồn có thẩm quyền xác nhận lại khi cần | Không vượt phạm vi quyết định bằng quyền quản trị phần mềm |
| Nhân viên nhận được phân công tại phòng | Xem thông tin bàn giao tối thiểu; chấp nhận hoặc phản hồi chưa nhận được yêu cầu; ghi nhận tiếp nhận theo quyền | Chỉ xử lý đúng phòng, phiên làm việc và phạm vi được phân công |
| Người phê duyệt cấu hình | Duyệt hiệu lực cấu hình phòng, tài nguyên, quy tắc phân công và người nhận | Thay đổi cấu hình không thay cho quyết định chuyên môn của từng lượt |
| Quản trị kỹ thuật | Vận hành tài khoản, kênh tích hợp và phục hồi lỗi | Không mặc nhiên được xem toàn bộ hồ sơ hoặc thay xác nhận thực tế |
| Kiểm soát/kiểm toán được ủy quyền | Tra cứu lịch sử cần thiết theo phạm vi và mục đích | Không sửa, xóa dấu vết hoặc dùng dữ liệu ngoài mục đích được giao |

Thông điệp hiển thị cho bên nhận có thể gồm mã yêu cầu, mã lượt, thông tin đối chiếu danh tính tối thiểu theo chính sách của cơ sở, phòng đích, mã quyết định, phiên bản và thời điểm gửi. Không đính toàn bộ hồ sơ, kết quả, lịch sử thanh toán hay nội dung chuyên môn vào thông báo chỉ để bên nhận biết có công việc mới.

Quyền cần được kiểm tra lúc đọc danh sách, mở chi tiết và thực hiện phản hồi. Biết một `handoffId` không đủ để đọc được yêu cầu. Người ở phòng A-202 không tự chấp nhận yêu cầu của A-201 nếu không có phân công thay thế còn hiệu lực. Quyền thay thế cũng phải ghi ai ủy quyền, khoảng hiệu lực và phạm vi.

“Bên nhận chịu trách nhiệm” trong bài chỉ có nghĩa **nhận quyền sở hữu tác vụ hành chính**. Việc phân định trách nhiệm chuyên môn thuộc quy trình đã được cơ sở phê duyệt, không suy ra từ một nút bấm.

## 5. Luồng bàn giao có phản hồi khép kín

### 5.1. Luồng chuẩn

1. **Xác định lượt và căn cứ:** Bên gửi đối chiếu lượt `LK-009` với hồ sơ đã xác minh, lấy tham chiếu quyết định cùng phiên bản hiện hành.
2. **Đối chiếu cấu hình vận hành:** Hệ thống chỉ xét các điểm đến thuộc tập đã duyệt, theo cấu hình có hiệu lực. Chưa có dữ liệu xác nhận thì chuyển ngoại lệ cho đầu mối nghiệp vụ, không tự đoán.
3. **Ghi phân công dự kiến:** Trong một giao dịch, kiểm tra yêu cầu còn hiệu lực, dung lượng và tài nguyên dùng chung; tạo `assignmentId` cùng đơn vị giữ tương ứng.
4. **Gửi yêu cầu bàn giao:** Lưu `handoffId`, bên gửi, bên nhận dự kiến, khóa chống gửi lặp và phiên bản cấu hình. Giao diện hiển thị “Đã gửi yêu cầu”, chưa hiển thị “Đã tiếp nhận”.
5. **Bên nhận phản hồi:** Người được phân công kiểm tra đúng yêu cầu, đúng phòng và phiên bản rồi chấp nhận hoặc phản hồi lý do chưa thể nhận tác vụ hành chính. Phản hồi trả về bên gửi và đầu mối điều phối nếu có ngoại lệ.
6. **Ghi nhận sự kiện tiếp nhận thực tế:** Vai trò được giao xác nhận sự kiện đã xảy ra, thời điểm thực tế và nguồn xác nhận. Không lấy thời điểm bấm chấp nhận làm thời điểm người bệnh có mặt.
7. **Đối soát và đóng tác vụ:** Kiểm tra liên kết lượt, phân công, bên nhận và sự kiện thực tế; cập nhật dung lượng đúng một lần, lưu lịch sử, hiển thị kết quả cho các bên có quyền.

Các thao tác trên mô tả luồng ghi nhận trong hệ thống. Việc hỗ trợ di chuyển, giao tiếp trực tiếp và chăm sóc thực tế vẫn theo quy trình chuyên môn đã được duyệt của cơ sở, không chờ một trạng thái phần mềm được hoàn tất mới được thực hiện.

```mermaid
sequenceDiagram
    participant S as Bên gửi
    participant H as Hệ thống điều phối
    participant D as Bên nhận được phân công
    participant C as Đầu mối điều phối
    participant N as Nguồn quyết định đã duyệt
    S->>H: Tạo yêu cầu theo quyết định đã duyệt
    H->>N: Đối chiếu mã, phiên bản và hiệu lực
    N-->>H: Trả tham chiếu và tập điểm đến được phép
    H->>H: Đối chiếu phiên bản, quyền, tài nguyên
    alt Ghi nhận phân công thành công
        H-->>S: Mã yêu cầu và trạng thái đã gửi
        H->>D: Thông báo yêu cầu tối thiểu
        alt Bên nhận chấp nhận
            D->>H: Chấp nhận đúng mã và phiên bản
            H-->>S: Bên nhận đã nhận tác vụ hành chính
            D->>H: Ghi nhận tiếp nhận thực tế khi có bằng chứng
            H->>H: Đối soát và cập nhật một lần
            H-->>S: Tác vụ hoàn tất, có lịch sử
        else Có ngoại lệ hoặc chưa có phản hồi
            H->>C: Chuyển xử lý giao dịch ngoại lệ
            H-->>S: Chưa xác nhận hoàn tất bàn giao
        end
    else Xung đột hoặc dữ liệu chưa được xác nhận
        H->>C: Mã ngoại lệ và dữ liệu cần đối chiếu
        H-->>S: Không xác nhận phân công tự động
    end
```

### 5.2. Mô hình trạng thái tác vụ

Các tên sau là quy ước nội bộ của bài, không phải tập mã FHIR bắt buộc:

| Trạng thái | Ý nghĩa | Bằng chứng tối thiểu |
| --- | --- | --- |
| `DRAFT` | Chưa phát hành yêu cầu | Người tạo, lượt và căn cứ dự kiến |
| `REQUESTED` | Yêu cầu đã được ghi và gửi đến bên nhận dự kiến | Mã yêu cầu, phiên bản, thời điểm gửi, phân công giữ |
| `ACCEPTED` | Bên nhận đã chấp nhận tác vụ hành chính | Người nhận có quyền, thời điểm và phiên bản phản hồi |
| `RECEIPT_RECORDED` | Sự kiện tiếp nhận thực tế đã được ghi nhận | Thời điểm thực tế, thời điểm nhập, nguồn xác nhận |
| `COMPLETED` | Các dữ liệu bàn giao đã được đối soát | Sự kiện tiếp nhận và cập nhật phân công nhất quán |
| `REJECTED` | Bên nhận không chấp nhận yêu cầu hành chính này | Mã lý do, người phản hồi, liên kết xử lý tiếp theo |
| `CANCELLED` | Yêu cầu được rút đúng thẩm quyền trước khi ghi nhận tiếp nhận thực tế | Người rút, lý do và việc giải phóng phần giữ |
| `ATTENTION_REQUIRED` | Có bất nhất hoặc thiếu phản hồi cần người xử lý | Loại ngoại lệ, người phụ trách, trạng thái đối soát |

`DRAFT → REQUESTED → ACCEPTED → RECEIPT_RECORDED → COMPLETED` là nhánh thành công. `REQUESTED → REJECTED` kết thúc lần yêu cầu đó; nếu phát hành lại thì dùng mã yêu cầu mới có liên kết tới lần trước. Không đổi `REJECTED` thành `COMPLETED` bằng cách ghi đè.

`ATTENTION_REQUIRED` không phải trạng thái “người bệnh phải chờ”. Hồ sơ ngoại lệ phải giữ trạng thái ổn định trước đó, đơn vị giữ liên quan và người phụ trách đối soát. Sau xử lý, kết quả được ghi bằng sự kiện mới, có thể hoàn tất, hủy yêu cầu chưa xảy ra thực tế hoặc mở lần yêu cầu thay thế theo quyền. Không có bước phục hồi ngầm.

Đối với yêu cầu đã `ACCEPTED` nhưng chưa có sự kiện tiếp nhận, đề nghị rút phải được đối soát với bên nhận để tránh hủy một việc đã xảy ra nhưng chưa nhập. Khi đã có sự kiện tiếp nhận thực tế, sửa sai qua nghiệp vụ điều chỉnh, không dùng nút hủy để xóa lịch sử.

FHIR R4 Task là một tham khảo để tách tiến độ công việc khỏi dữ liệu nghiệp vụ mà công việc trỏ tới. BA cần lập bảng ánh xạ riêng nếu tích hợp, không gửi nguyên các tên trạng thái nội bộ và gọi đó là tương thích FHIR. [HL7 FHIR R4: Task](https://hl7.org/fhir/R4/task.html).

### 5.3. Tách trạng thái tác vụ khỏi lịch sử vị trí

Một yêu cầu đang `ACCEPTED` chưa đủ để khẳng định vị trí hiện tại của người bệnh. Tương tự, tác vụ `COMPLETED` không đồng nghĩa lượt khám đã kết thúc hoặc dịch vụ đã hoàn thành.

FHIR R4 mô tả `Encounter.location.status` bằng các mã `planned`, `active`, `reserved`, `completed`, với ý nghĩa riêng cho mối liên hệ giữa lượt và vị trí. Không gán `active` chỉ vì đã gửi thông báo. Các mốc vị trí phải dựa trên sự kiện thực tế và quy tắc ánh xạ được duyệt. [HL7 FHIR R4: Encounter Location Status](https://hl7.org/fhir/R4/codesystem-encounter-location-status.html).

## 6. Giữ phân công, tài nguyên dùng chung và cập nhật đồng thời

### 6.1. Tránh phân công vượt cấu hình

Nếu hai quầy cùng thấy A-201 còn một đơn vị, việc “đọc còn trống rồi ghi sau” có thể tạo hai phân công. Yêu cầu nghiệp vụ cần nêu kết quả nhất quán:

- Kiểm tra dung lượng, ghi phần giữ và tạo yêu cầu có hiệu lực phải thành công cùng nhau hoặc không để lại phân công dở dang.
- Mỗi lần xác nhận căn cứ vào phiên bản cấu hình và số liệu hiện hành, không tin giá trị đã tải từ trước.
- Cùng một khóa thao tác gửi lại chỉ trả về cùng một kết quả đã ghi; không tạo yêu cầu, thông báo hay đơn vị giữ mới.
- Xung đột giữa hai quầy có kết quả rõ ràng: một giao dịch được ghi, giao dịch còn lại nhận mã cần điều phối; không để âm dung lượng hoặc tự phân phòng ngoài tập duyệt.

Ví dụ khóa chống lặp có thể gồm `encounterId + stepCode + requestAttemptId`. Nếu người dùng thực sự phát hành một lần yêu cầu mới sau khi lần trước kết thúc thì phải có `requestAttemptId` mới. Không dùng riêng `patientId`, vì một người có thể có những lượt và bước công việc khác nhau.

### 6.2. Hạn hiệu lực của phần giữ

Cơ sở cần duyệt cách xử lý phần giữ khi không có phản hồi, kể cả việc cảnh báo trước, người chịu trách nhiệm và điều kiện giải phóng. **Hạn giữ chỉ quản lý bản ghi phân công**, không đặt giới hạn chăm sóc hoặc chỉ dẫn người bệnh chờ.

Khi phần giữ đã được giải phóng theo quy trình mà một phản hồi chấp nhận cũ mới đến:

1. Ghi nhận đã nhận được thông điệp, mã nguồn và phiên bản.
2. Không tự mở lại phần giữ, không tự tăng dung lượng và không tạo thêm phân công đang dùng.
3. Đánh dấu phản hồi không còn khớp phiên bản hiện hành, chuyển đối soát cho đầu mối được giao.
4. Nếu xác định sự kiện thực tế đã xảy ra, ghi bổ sung đúng thời điểm thực tế và thời điểm nhập, kèm người xác minh. Điều chỉnh dung lượng phải có căn cứ và dấu vết riêng.

### 6.3. Tài nguyên dùng chung

Giả sử A-201 và A-202 dùng chung phiên tiếp nhận `TN-CHUNG-1`, chỉ có một đơn vị phân công hành chính đồng thời. Dù mỗi phòng hiển thị còn dung lượng riêng, một yêu cầu mới vẫn cần đối chiếu phần giữ của tài nguyên chung. Mô hình nên có liên kết rõ `roomId ↔ resourcePoolId`, đơn vị tính và phiên bản cấu hình, tránh cộng tổng dung lượng phòng rồi coi đó là số lượt có thể phân công.

## 7. Ngoại lệ và cách mô tả yêu cầu xử lý

| Ngoại lệ | Xử lý giao dịch hành chính cần đặc tả | Điều không được làm |
| --- | --- | --- |
| Thiếu quyết định hoặc nguồn không xác nhận được hiệu lực | Ghi dữ kiện thiếu, báo đầu mối có quyền xác nhận căn cứ; chưa kết luận phân công tự động thành công | Suy diễn điểm đến từ thông tin chuyên môn hoặc ép nhập một phòng bất kỳ |
| Quyết định đổi từ v3 sang v4 khi yêu cầu còn mở | Giữ lịch sử v3; cảnh báo phiên bản không còn khớp; người có quyền đối soát yêu cầu và quyết định mới | Tự thay mã quyết định trong yêu cầu cũ mà không có sự kiện điều chỉnh |
| Cấu hình phòng hoặc đầu mối nhận thay đổi | Đối chiếu hiệu lực; chuyển người phụ trách xử lý công việc chưa được nhận | Cho tài khoản hết phân công tiếp tục nhận chỉ vì đường dẫn cũ còn mở |
| Bên nhận phản hồi không nhận được tác vụ | Ghi lý do vận hành có cấu trúc, báo bên gửi và điều phối; kết thúc lần yêu cầu đúng quy tắc | Hiểu là từ chối chăm sóc hoặc tự đổi sang phòng ngoài tập đã duyệt |
| Không có phản hồi từ kênh phần mềm | Phân biệt chưa giao thông báo, đã giao thông báo và chưa có phản hồi của người nhận; dùng kênh đối soát dự phòng đã được duyệt | Tự chấp nhận thay phòng sau một khoảng thời gian |
| Hệ thống gián đoạn, sự kiện đã xảy ra được ghi bằng phương thức dự phòng | Lưu mã bản ghi dự phòng, người ghi, thời điểm thực tế; khi khôi phục đối soát để nhập đúng một lần | Nhập thời gian đồng bộ thành thời gian thực tế, tạo lại lượt hoặc tính phí lần nữa |
| Ghi nhận nhầm phòng sau khi đã hoàn tất | Tạo sự kiện điều chỉnh liên kết bản cũ, người duyệt, lý do và dữ liệu trước/sau | Xóa bản cũ hoặc dùng sửa phòng để che sai lệch |
| Có giao dịch viện phí chưa khớp | Chuyển đối chiếu tài chính độc lập với việc theo dõi bàn giao | Biến số dư thành điều kiện chặn chăm sóc trong luồng này |

Các thông điệp lỗi nên nói rõ tác vụ phần mềm, ví dụ: “Yêu cầu BG-009 chưa được xác nhận bởi tài khoản có quyền tại A-201; đã chuyển điều phối đối soát”. Tránh thông điệp mơ hồ như “Không đủ điều kiện” khiến người dùng hiểu nhầm đó là kết luận về người bệnh.

## 8. Hồ sơ bàn giao và dấu vết cần giữ

### 8.1. Dữ liệu cốt lõi

| Nhóm | Trường gợi ý | Mục đích |
| --- | --- | --- |
| Định danh giao dịch | `handoffId`, `assignmentId`, `requestAttemptId`, `idempotencyKey` | Chống trùng và truy nguyên lần thao tác |
| Liên kết nghiệp vụ | `patientId`, `encounterId`, `appointmentId` nếu có, `stepCode` | Đúng người, đúng lượt và đúng bước |
| Căn cứ | `approvedDecisionRef`, `decisionVersion`, `routeSetVersion` | Chứng minh dùng đúng đầu vào đã duyệt |
| Phân công | `fromUnitId`, `toRoomId`, `resourcePoolId`, `configVersion`, `reservationId` | Biết phòng và tài nguyên được ghi nhận theo cấu hình nào |
| Chủ thể | `requesterId`, `receiverRoleAssignmentId`, `acceptedBy`, `reconciledBy` | Phân biệt người gửi, người nhận và người đối soát |
| Sự kiện | `eventType`, `previousState`, `newState`, `reasonCode` | Giải thích quá trình thay đổi |
| Thời gian | `occurredAt`, `recordedAt`, múi giờ, nguồn đồng bộ | Không nhầm thực tế với lúc ghi hoặc lúc nhận thông điệp |
| Liên kết phiên bản | `eventVersion`, `previousEventId`, `replacementHandoffId` nếu có | Theo dõi sửa sai, phát hành lại và phản hồi cũ |

Bản ghi nghiệp vụ cần cho biết sự việc nào đã diễn ra. Nhật ký an ninh cần cho biết ai đã đọc, thao tác, được cho phép hay bị từ chối. Hai nhu cầu có liên quan nhưng không nên gom thành một ô ghi chú tự do rồi cho mọi nhân viên cùng xem.

HL7 FHIR R4 AuditEvent tham khảo cách biểu diễn chủ thể, đối tượng, hành động, thời điểm và kết quả của sự kiện phục vụ nhật ký an ninh. Tài liệu cũng phân biệt AuditEvent với Provenance về nguồn gốc hình thành dữ liệu. Việc áp dụng cụ thể cần chính sách quyền đọc và bảo vệ nhật ký của cơ sở. [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

### 8.2. Những sự kiện không nên bỏ sót

- Tạo, phát hành, chấp nhận, phản hồi không nhận, rút và đối soát yêu cầu.
- Kiểm tra quyền thất bại hoặc tài khoản thử phản hồi ngoài phạm vi được giao.
- Thay đổi cấu hình phòng, tài nguyên dùng chung và phân công người nhận.
- Nhận thông điệp lặp, phản hồi quá phiên bản hoặc xung đột dung lượng.
- Ghi bổ sung sau gián đoạn, sửa sai vị trí, phát hành yêu cầu thay thế.

Trong mô hình giả lập, các sự kiện được ghi nối tiếp và bảo vệ khỏi sửa/xóa tùy tiện; điều chỉnh phải có sự kiện bù hoặc phiên bản mới. Chỉ lưu dữ liệu cần cho mục đích truy nguyên. Không chép nội dung chuyên môn vào `reasonCode`, nhật ký kỹ thuật hoặc đường dẫn thông báo.

## 9. Sản phẩm mẫu: một lượt, hai phòng được duyệt

### 9.1. Dữ kiện đầu vào

Tất cả dữ liệu sau thuộc cùng một ca giả lập và chỉ dùng để học. Các nhánh ngoại lệ được thử từ mốc chỉ định, không cộng dồn thành nhiều yêu cầu thành công:

| Thành phần | Giá trị giả lập |
| --- | --- |
| Hồ sơ và lượt | `NB-009`, lượt `LK-009` đã xác minh danh tính |
| Lịch hẹn nguồn | `LH-009`, chỉ liên kết với `LK-009` |
| Quyết định ngoài chức năng | `QD-009/v3`, nguồn xác nhận còn hiệu lực |
| Tập phòng được duyệt | `RS-17 = {A-201, A-202}`; không diễn giải căn cứ chuyên môn |
| Quy tắc vận hành đã duyệt | Thử phân công A-201 trước A-202 trong tập `RS-17`; chỉ áp dụng khi dữ liệu cấu hình hiện hành cho phép |
| A-201 | `CFG-12`, giới hạn 2 đơn vị; đang dùng 1; đang giữ 0 |
| A-202 | `CFG-12`, giới hạn 1 đơn vị; đang dùng 0; đang giữ 0 |
| Tài nguyên chung | Hai phòng dùng `TN-CHUNG-1`, giới hạn 1 đơn vị; đang dùng 0; đang giữ 0 |
| Bên gửi | `TN-01`, có quyền tạo yêu cầu cho lượt này |
| Bên nhận | `NR-201`, có phân công hiện hành tại A-201 |
| Tài chính tham chiếu | Dịch vụ giả lập `DV-009`, tổng 500.000 đồng; NB chịu 200.000 đồng, bên chi trả mô phỏng chịu 300.000 đồng; đã ghi nhận thu 200.000 đồng từ NB |

Quy tắc thử A-201 trước là cấu hình phục vụ bài tập, không phải khuyến nghị ưu tiên phòng trong thực tế. Các con số tài chính chỉ minh họa việc giữ nguyên trách nhiệm thanh toán; không phải báo giá, chính sách bảo hiểm hoặc điều kiện tiếp nhận.

**Giả định phạm vi tính đếm:** Một đơn vị A-201 đang dùng ban đầu thuộc phân công trước đó không tiêu thụ phiên `TN-CHUNG-1` đang xét. Các yêu cầu bàn giao mới trong ca này đều cần phiên chung ấy. Vì vậy số đang dùng của phiên chung không bằng tổng số đang dùng tại hai phòng; cấu hình phải chỉ rõ phân công nào cần tài nguyên nào.

### 9.2. Chuỗi sự kiện thành công

1. `TN-01` phát hành `BG-009` cho `LK-009` dựa trên `QD-009/v3`, khóa thao tác `LK-009/BG/LAN-01`.
2. Giao dịch ghi giữ một đơn vị tại A-201 và một đơn vị của `TN-CHUNG-1`. A-201 chuyển từ `(đang dùng 1, đang giữ 0)` sang `(1, 1)`. Tài nguyên chung chuyển từ `(0, 0)` sang `(0, 1)`.
3. Hệ thống gửi yêu cầu tới vai trò nhận A-201, ghi trạng thái `REQUESTED`. Một lần gửi lại cùng khóa chỉ trả về `BG-009`.
4. `NR-201` xác nhận `ACCEPTED`. Việc này không đổi số đang giữ sang đang dùng và không khẳng định người bệnh đã có mặt.
5. Khi có sự kiện tiếp nhận thực tế được ghi đúng quyền, hệ thống ghi `RECEIPT_RECORDED`: A-201 thành `(2, 0)`, tài nguyên chung thành `(1, 0)`. Dung lượng A-201 còn `2 - 2 - 0 = 0`.
6. Đối soát thành công chuyển tác vụ sang `COMPLETED`. `LK-009` giữ nguyên định danh; không tự kết thúc lượt, không sinh chỉ định hoặc kết quả.

Khi đơn vị phân công hành chính này thực sự kết thúc theo quy trình, một sự kiện riêng mới giải phóng dung lượng đang dùng. Không giải phóng chỉ vì tác vụ bàn giao `COMPLETED`.

### 9.3. Các điểm cần kiểm chứng từ tình huống

- **Quầy khác bấm cùng lúc:** Nếu một lượt độc lập muốn giữ `TN-CHUNG-1` ngay sau bước 2, giao dịch không được xác nhận phân công tự động dù A-202 còn một đơn vị. Đầu mối điều phối nhận ngoại lệ tài nguyên chung; phần mềm không đưa ra quyết định chăm sóc.
- **Nhận nhầm quyền:** Tài khoản chỉ được phân công tại A-202 không thể chấp nhận `BG-009` của A-201. Thử thao tác được lưu nhật ký, không thay trạng thái.
- **Nguồn đổi quyết định:** Nếu nguồn công bố v4 trước phản hồi, phản hồi cho v3 không tự hoàn tất giao dịch; cần đối soát theo đầu vào mới bởi người có quyền. Giữ nguyên dấu vết v3.
- **Sửa sai sau tiếp nhận:** Nếu dữ liệu phòng đã ghi sai, ghi bản điều chỉnh liên kết sự kiện ban đầu; không tạo lượt mới và không xóa bằng chứng cũ.
- **Tài chính:** Sau bàn giao, vẫn chỉ có khoản phải chịu 200.000 + 300.000 = 500.000 đồng và khoản NB đã nộp 200.000 đồng. Thao tác phòng không tự tạo hóa đơn thứ hai, không tự hoàn tiền và không tự thay phần mỗi bên chịu. Hủy dịch vụ đã thu tiền, nếu phát sinh ở quy trình khác, phải có giao dịch hủy/hoàn riêng và quyền riêng.

### 9.4. Sản phẩm đầu ra: bộ điều kiện nghiệm thu bàn giao

Bảng dưới là đặc tả nghiệp vụ để kiểm thử ca `BG-009`. Các mã điều kiện là mã nội bộ của ví dụ, không phải quy định của HL7 FHIR.

| Mã | Cho trước (Given) | Khi (When) | Thì (Then): kết quả phải kiểm chứng được |
| --- | --- | --- | --- |
| AC-01 | `LK-009`, `QD-009/v3`, `RS-17`, `CFG-12` còn hiệu lực; `TN-01` có quyền; số liệu như mục 9.1 | Phát hành lần đầu với khóa `LK-009/BG/LAN-01` | Chỉ tạo một `BG-009` tới A-201; ghi căn cứ v3 và cấu hình CFG-12; A-201 là `(1,1)`, A-202 là `(0,0)`, tài nguyên chung là `(0,1)`; bên gửi thấy `REQUESTED` |
| AC-02 | AC-01 đã ghi thành công | Gửi lại cùng khóa, cùng nội dung | Trả lại mã và kết quả đã ghi của `BG-009`; không tạo thêm yêu cầu, phần giữ, thông báo nghiệp vụ mới hoặc khoản thu. Nếu cùng khóa nhưng đổi nội dung thì trả lỗi xung đột khóa, không ghi đè yêu cầu cũ |
| AC-03 | `BG-009` còn `REQUESTED`, căn cứ v3 vẫn hiện hành | `NR-201` có phân công A-201 còn hiệu lực chấp nhận | Ghi `ACCEPTED`, người nhận, phiên bản và thời điểm; số liệu vẫn như AC-01; chưa ghi vị trí thực tế và chưa hoàn tất bàn giao |
| AC-04 | AC-03 đã xảy ra, có bằng chứng tiếp nhận thực tế được vai trò có quyền ghi nhận | Ghi sự kiện tiếp nhận với thời điểm thực tế và thời điểm nhập tách biệt | Ghi một `RECEIPT_RECORDED`; A-201 thành `(2,0)`, A-202 giữ `(0,0)`, tài nguyên chung thành `(1,0)`; nhập lại cùng sự kiện không tăng số đang dùng |
| AC-05 | Liên kết lượt, phân công, bên nhận, sự kiện và số liệu AC-04 đã khớp | Người có quyền hoặc tác vụ đối soát được duyệt kết thúc đối soát | `BG-009` thành `COMPLETED`; giữ `LK-009` và lịch sử; không giải phóng dung lượng đang dùng; `DV-009` vẫn 500.000 đồng, NB chịu 200.000 đồng đã thu, bên chi trả chịu 300.000 đồng; không tự ghi đã thu phần 300.000 đồng |
| AC-06 | Thử riêng từ sau AC-01, chưa có xác nhận hợp lệ | Tài khoản chỉ có quyền A-202 phản hồi cho `BG-009` | Từ chối thao tác, giữ `REQUESTED` và số liệu AC-01, ghi nhật ký kiểm tra quyền; bên nhận hợp lệ vẫn theo dõi công việc |
| AC-07 | Thử riêng từ sau AC-01; nguồn đánh dấu v3 bị thay thế bởi v4 trước phản hồi | Phản hồi chấp nhận v3 đến muộn | Lưu thông điệp và mã nguồn, không áp dụng như phản hồi hiện hành; mở ngoại lệ `ATTENTION_REQUIRED`, giữ dấu vết trạng thái trước đó và phần giữ để người có quyền đối soát, không âm thầm thay v3 bằng v4 |

Hồ sơ đầu ra tối thiểu của nhánh thành công gồm `BG-009`, liên kết `LK-009`, `QD-009/v3`, `RS-17`, `CFG-12`, phân công A-201 và `TN-CHUNG-1`, khóa chống lặp, các sự kiện gửi/chấp nhận/tiếp nhận/đối soát cùng chủ thể và hai mốc thời gian. Bảng theo dõi cho bên gửi chỉ hiển thị trạng thái hoàn tất khi đủ AC-04 và AC-05. Nhật ký an ninh và hồ sơ tài chính được truy cập theo quyền riêng, không đính toàn bộ vào thông báo.

### 9.5. Vì sao chọn thiết kế này?

1. **Giữ một lượt xuyên suốt:** Dùng `LK-009` làm liên kết thay vì mở lượt khi đổi phòng giúp truy nguyên đúng lịch hẹn, dịch vụ và kết quả, tránh tạo nghĩa vụ thanh toán trùng.
2. **Kiểm tra phòng và tài nguyên chung trong cùng giao dịch:** A-202 còn dung lượng riêng vẫn không tạo thêm đơn vị của `TN-CHUNG-1`; chỉ nhìn số phòng sẽ cho kết quả phân công vượt cấu hình.
3. **Ba bằng chứng riêng cho gửi, nhận và thực tế:** Thông báo có thể tới chậm hoặc người nhận chỉ nhận tác vụ trước khi sự kiện thực tế diễn ra. Vì vậy chấp nhận không tự làm tăng số đang dùng.
4. **Phiên bản và quyền được kiểm tra tại thời điểm thao tác:** Đường dẫn cũ hoặc phản hồi cũ không đủ thẩm quyền thay đổi trạng thái hiện hành. Ngoại lệ có chủ sở hữu để giải quyết, thay vì tự đổi phòng hay che mất lịch sử.

## 10. Các câu hỏi BA cần chốt với đơn vị vận hành

Những câu hỏi dưới đây phục vụ phân tích tác vụ, không dùng để xây dựng tiêu chí chuyên môn:

1. Nguồn nào xác nhận quyết định đã duyệt? Làm sao nhận biết quyết định bị thay thế và xử lý yêu cầu đang mở theo phiên bản cũ?
2. Mỗi cấu hình phòng có đơn vị dung lượng nào? Một tài nguyên có được nhiều phòng cùng sử dụng không? Ai duyệt thay đổi và hiệu lực bắt đầu khi nào?
3. Ai sở hữu yêu cầu chưa được phản hồi? Khi người nhận đổi phiên làm việc, công việc được bàn giao cho ai và quyền cũ hết hiệu lực ra sao?
4. Bằng chứng nào cho phép ghi nhận tiếp nhận thực tế? Ai được ghi bổ sung sau sự kiện, với lý do và người xác nhận nào?
5. Kênh dự phòng đã được duyệt là gì khi phần mềm lỗi? Mã đối soát nào ngăn nhập trùng lúc khôi phục?
6. Ai xem được thông tin nhận dạng và lịch sử sửa sai? Có tách quyền xem chi tiết khỏi quyền chỉ nhìn số lượng công việc không?
7. Khi không thể xác nhận giao dịch tự động, đầu mối nào xử lý và theo dõi đến cùng để người bệnh không bị bỏ quên giữa hai bên? Quy trình hiện hành bảo đảm chăm sóc độc lập với lỗi hành chính như thế nào?
8. Sự kiện nào chỉ đổi phân công, sự kiện nào thuộc quy trình dịch vụ hoặc tài chính khác? Cần liên kết chứ không gộp quyền tới đâu?

Không nên chốt yêu cầu bằng câu “chuyển tới phòng trống”. Đặc tả đủ phải chỉ rõ căn cứ được duyệt, phiên bản cấu hình, quyền thực hiện, trạng thái phản hồi, tính nhất quán tài nguyên và bằng chứng hoàn tất.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| “Đã gửi thông báo” được hiển thị thành “Đã tiếp nhận” | Gộp trạng thái kênh truyền với phản hồi con người; bên gửi không biết ai đang sở hữu tác vụ | Sai: gửi thành công → `COMPLETED`. Đúng: `REQUESTED` → người có quyền `ACCEPTED` → bằng chứng `RECEIPT_RECORDED` → đối soát `COMPLETED` |
| Chỉ trừ dung lượng A-201/A-202, bỏ tài nguyên chung | Nhầm mỗi phòng có nguồn lực độc lập; hai yêu cầu giữ cùng một đơn vị `TN-CHUNG-1` | Ghi kiểm tra phòng, tài nguyên chung và phần giữ trong một giao dịch; giao dịch không được ghi thì không để lại phần giữ dở dang |
| Bấm lại tạo thêm một yêu cầu hoặc cộng đang dùng lần nữa | Không có khóa thao tác và định danh sự kiện; số liệu vượt thực tế | Trả lại kết quả cho cùng khóa/cùng nội dung; từ chối khóa bị dùng với nội dung khác; đối soát mã sự kiện tiếp nhận trước khi cập nhật số đang dùng |
| Tài khoản A-202 nhận thay A-201 qua đường dẫn cũ | Chỉ kiểm tra đăng nhập, bỏ phạm vi phân công hiện hành; mất trách nhiệm bên nhận | Kiểm tra quyền đọc và phản hồi theo phòng, phiên và hiệu lực; chỉ nhận thay nếu có ủy quyền phù hợp còn hiệu lực, lưu chủ thể ủy quyền |
| Sửa trực tiếp `decisionVersion: 3` thành `4` trong yêu cầu cũ | Muốn bỏ cảnh báo nhanh; không còn chứng minh yêu cầu đã dựa trên căn cứ nào | Giữ v3, ghi ngoại lệ và đối soát với nguồn có thẩm quyền; dùng sự kiện điều chỉnh hoặc yêu cầu thay thế có liên kết theo quy trình được duyệt |
| `COMPLETED` tự giải phóng tài nguyên và tự đóng viện phí | Nhầm hoàn tất tác vụ với kết thúc phân công, lượt và dịch vụ; mất dấu đang dùng hoặc tính sai tiền | Chỉ giải phóng khi có sự kiện kết thúc phân công riêng; giữ nguyên các khoản 200.000/300.000 đồng của ca mẫu; hủy/hoàn và điều chỉnh kết quả đi luồng riêng |
| Nhập sau gián đoạn bằng thời gian đồng bộ rồi xóa bản cũ | Không tách thời điểm thực tế với thời điểm nhập; sai trình tự sự kiện, khó phát hiện nhập trùng | Giữ `occurredAt`, `recordedAt`, múi giờ, mã dự phòng và người xác minh; sửa sai bằng sự kiện liên kết trước/sau, không xóa lịch sử |

## Bài thực hành

Các bài là bốn ca độc lập, không cộng số lượng hoặc trạng thái giữa các bài. Chỉ đặc tả ghi nhận hành chính, không đặt tiêu chí lâm sàng hoặc điều kiện chờ chăm sóc.

### Bài tập 1: Phân biệt đúng đối tượng và mốc hoàn tất

Đầu vào giả lập: hồ sơ `NB-041`, lịch hẹn `LH-041`, lượt đã xác minh `LK-041`; quyết định nguồn `QD-041/v1` còn hiệu lực chỉ cho phép A-202. Yêu cầu `BG-041` đã `REQUESTED`. Tài khoản `NR-202` có phân công A-202 còn hiệu lực chấp nhận nhưng chưa có bằng chứng tiếp nhận thực tế. Quầy đề xuất tạo lượt mới, sao chép kết quả và đóng yêu cầu ngay.

Đầu ra: lập bảng xác định mã thuộc hồ sơ/lịch hẹn/lượt/yêu cầu/căn cứ; ghi trạng thái đúng sau phản hồi, hai bước còn thiếu để hoàn tất và ba thao tác đề xuất phải bỏ. Giải thích mỗi quyết định bằng ranh giới dữ liệu.

### Bài tập 2: Xung đột tài nguyên dùng chung

Đầu vào: A-201 giới hạn 2 đơn vị, đang dùng 1, đang giữ 0; A-202 giới hạn 1, đang dùng 0, đang giữ 0; `TN-CHUNG-1` giới hạn 1, đang dùng 0, đang giữ 0. Hai lượt độc lập `LK-X1`, `LK-X2` có căn cứ và quyền hợp lệ; hai quầy phát hành hai yêu cầu cùng lúc, lần lượt tới A-201 và A-202. Cả hai cùng cần một đơn vị tài nguyên chung. Giao dịch tới A-201 được ghi trước, chưa có bên nào chấp nhận hoặc ghi tiếp nhận thực tế.

Giả định riêng của bài: đơn vị A-201 đang dùng ban đầu không tiêu thụ phiên `TN-CHUNG-1`; chỉ hai yêu cầu mới đang xét cần phiên này.

Đầu ra: bảng số đang dùng, đang giữ và còn lại của hai phòng cùng tài nguyên chung; kết quả và mã lý do cho yêu cầu A-202; chủ thể tiếp tục xử lý và điều phần mềm không được kết luận về chăm sóc.

### Bài tập 3: Có phản hồi nhưng sai phiên bản

Đầu vào: `BG-020` đang `REQUESTED` dựa trên `QD-020/v1`, vẫn giữ một đơn vị tại phòng và tài nguyên chung, chưa có sự kiện tiếp nhận thực tế. Nguồn có thẩm quyền đã công bố v2 và đánh dấu v1 bị thay thế. Sau đó, hệ thống nhận thông điệp chấp nhận cho v1 do kênh truyền chậm; người phản hồi có quyền tại phòng nhưng không được sửa quyết định nguồn.

Đầu ra: bảng dữ liệu cần giữ, kết quả xử lý thông điệp, cách theo dõi phần giữ và giới hạn quyền của người đối soát. Phân biệt việc ghi nhận thông điệp đã đến với việc áp dụng nội dung của thông điệp vào trạng thái hiện hành.

### Bài tập 4: Hoàn tất bàn giao có làm xong mọi việc không?

Đầu vào: tác vụ `BG-030` đã `COMPLETED`, lượt `LK-030` còn đang mở, dịch vụ `DV-030` đã thu tiền chưa hoàn tất và kết quả `KQ-030/v2` liên kết bản trước `v1` ở quy trình riêng. Chưa có yêu cầu hủy dịch vụ, hoàn tiền hoặc sửa kết quả mới. Chưa ghi sự kiện kết thúc phân công hành chính đang dùng. Bên nhận muốn gửi toàn bộ hồ sơ, viện phí và kết quả cho mọi tài khoản của phòng để đối soát.

Đầu ra: sơ đồ hoặc bảng ranh giới năm nhóm dữ liệu (bàn giao, lượt/phân công, dịch vụ, tài chính, kết quả), nêu liên kết cần giữ và bốn điều kiện nghiệm thu kiểm tra không phát sinh thay đổi ngoài phạm vi. Đề xuất nội dung thông báo tối thiểu và cách người có quyền tra cứu chi tiết.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài tập 1.** `NB-041` là hồ sơ, `LH-041` là lịch hẹn, `LK-041` là lượt, `BG-041` là yêu cầu, `QD-041/v1` là căn cứ được tham chiếu. Trạng thái đúng là `ACCEPTED` vì `NR-202` mới nhận tác vụ. Còn thiếu ghi nhận tiếp nhận thực tế có bằng chứng rồi đối soát để `COMPLETED`. Bỏ tạo lượt mới vì đang bàn giao trong `LK-041`; bỏ sao chép kết quả vì thông báo phòng không quản lý phiên bản kết quả; bỏ đóng ngay vì chưa chứng minh sự kiện thực tế đã xảy ra.

**Bài tập 2.** Sau giao dịch thứ nhất: A-201 `(đang dùng 1, đang giữ 1, còn 0)`; A-202 `(0,0,1)`; `TN-CHUNG-1` `(0,1,0)`. Yêu cầu A-202 không được ghi nhận phân công tự động, không để lại phần giữ tại A-202; trả mã ngoại lệ nội bộ như `SHARED_RESOURCE_CONFLICT`, mã lần thao tác và thông tin đối soát tối thiểu theo quyền. Chuyển đầu mối điều phối, báo kết quả cho quầy gửi để theo dõi. Vì một đơn vị chung đã được giữ nên số trống riêng A-202 không đủ để xác nhận; phần mềm không kết luận từ chối hoặc yêu cầu trì hoãn chăm sóc.

**Bài tập 3.** Giữ mã thông điệp nguồn, `BG-020`, căn cứ v1, bằng chứng nguồn thay bằng v2, người phản hồi và quyền hiện hành, thời điểm thực tế nếu có, thời điểm nhận/nhập và phiên bản sự kiện. Ghi nhận thông điệp đã đến nhưng không chuyển thẳng `ACCEPTED` hay sửa v1 thành v2. Mở `ATTENTION_REQUIRED`, giữ trạng thái ổn định trước đó là `REQUESTED`, liên kết phần giữ và giao chủ sở hữu đối soát. Phần giữ không được tự tăng, tự mở lại hoặc âm thầm giải phóng chỉ vì phản hồi cũ; người có quyền áp dụng quy tắc đã duyệt sau khi xác minh thực tế. Họ có thể yêu cầu nguồn xác nhận và ghi điều chỉnh/yêu cầu thay thế theo quyền, không tự sửa quyết định chuyên môn. Cách này giữ được bằng chứng của cả lần gửi lẫn phản hồi không còn hiện hành.

**Bài tập 4.** Một bảng ranh giới hợp lệ:

| Nhóm | Trạng thái / liên kết cần giữ | Không phát sinh tự động từ `BG-030 COMPLETED` |
| --- | --- | --- |
| Bàn giao | `BG-030` trỏ `LK-030`, phân công và sự kiện tiếp nhận/đối soát | Không tạo bàn giao trùng hoặc xóa lịch sử |
| Lượt/phân công | `LK-030` vẫn mở; phân công vẫn đang dùng đến sự kiện kết thúc riêng | Không đóng lượt, giải phóng dung lượng hoặc tạo lượt mới |
| Dịch vụ | `DV-030` liên kết lượt và trạng thái thực hiện riêng | Không ghi đã hoàn tất, không tự hủy dịch vụ |
| Tài chính | Tham chiếu giao dịch thu của `DV-030`, người được quyền tra cứu | Không tạo khoản thu thứ hai, hoàn tiền hoặc đổi trách nhiệm chi trả |
| Kết quả | `KQ-030/v2` liên kết `v1`, giữ lịch sử điều chỉnh và quyền riêng | Không sao chép/ghi đè kết quả bằng sự kiện bàn giao |

Bốn điều kiện nghiệm thu có thể kiểm chứng: (1) đối chiếu trước/sau thấy lượt và dung lượng đang dùng không đổi; (2) trạng thái `DV-030` giữ nguyên; (3) không có giao dịch tài chính mới hoặc thay phần mỗi bên chịu; (4) `KQ-030/v2` và liên kết v1 giữ nguyên, thử tài khoản ngoài quyền không đọc được chi tiết. Thông báo chỉ gồm mã bàn giao, mã lượt, phòng, mốc phản hồi, căn cứ tham chiếu và thông tin nhận dạng tối thiểu theo chính sách. Không gửi toàn bộ hồ sơ cho mọi tài khoản; người có quyền mở liên kết chi tiết qua kiểm tra quyền tại thời điểm đọc. Các nhóm có vòng đời khác nhau nên phải liên kết thay vì cùng đóng theo một nút bấm.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao A-202 hiển thị còn một đơn vị vẫn chưa đủ để xác nhận phân công mới?
2. Khác biệt giữa `ACCEPTED`, `RECEIPT_RECORDED` và `COMPLETED` là gì?
3. Biết mã `handoffId` có đủ để nhận thay tác vụ cho phòng khác không? Vì sao?
4. Khi cùng khóa thao tác được gửi lại nhưng đổi phòng đích, hệ thống nên trả lại thành công hay báo xung đột?
5. Vì sao thời điểm ghi bổ sung sau gián đoạn không được dùng thay cho thời điểm tiếp nhận thực tế?
6. Bảng ánh xạ FHIR có thể gán `Encounter.location.status = active` chỉ dựa vào việc thông báo đã gửi không? Vì sao?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Cần đối chiếu cả tài nguyên dùng chung, căn cứ, cấu hình và quyền hiện hành trong giao dịch. Số trống trên màn hình chỉ là một ảnh chụp của riêng phòng, không bảo đảm đủ tài nguyên chung khi ghi.
2. `ACCEPTED` chứng minh bên nhận có quyền đã nhận tác vụ; `RECEIPT_RECORDED` chứng minh sự kiện tiếp nhận thực tế được ghi với căn cứ và thời điểm; `COMPLETED` chứng minh các dữ liệu bàn giao đã đối soát. Tách ba mốc tránh coi phản hồi phần mềm là bằng chứng sự kiện thực tế.
3. Không. Mã chỉ định danh bản ghi, không cấp quyền. Cần phân công/ủy quyền hợp lệ đúng phòng, phiên và phạm vi tại thời điểm đọc hoặc phản hồi; thử sai quyền phải có nhật ký.
4. Báo xung đột khóa và giữ kết quả cũ, vì cùng khóa chỉ được dùng để nhận lại cùng thao tác. Nếu có nhu cầu thay đổi thực sự thì đi quy trình điều chỉnh/phát hành lại có liên kết, không ghi đè nội dung đã chấp nhận.
5. Hai mốc phản ánh hai sự việc khác nhau. Dùng thời gian nhập thay thực tế làm sai trình tự bàn giao và che khoảng gián đoạn; giữ cả hai cùng nguồn dự phòng giúp đối soát và chống ghi trùng.
6. Không. Mã `active` mô tả người bệnh đang ở vị trí đó hoặc đã ở trong khoảng được chỉ định, không phải kênh thông báo đã chuyển tin. Phải có sự kiện vị trí thực tế và quy tắc ánh xạ được duyệt; trạng thái tác vụ nội bộ không ánh xạ máy móc sang trạng thái vị trí.

</details>

## Checklist trước khi xuất bản

- [ ] Đối chiếu mẫu dữ liệu cho thấy hồ sơ, lịch hẹn, lượt, yêu cầu, chỉ định và kết quả có định danh/phạm vi riêng, không tạo lượt mới chỉ vì đổi phòng.
- [ ] Mỗi yêu cầu lưu mã quyết định, phiên bản, hiệu lực tham chiếu và tập điểm đến được duyệt; không có quy tắc suy luận nội dung chuyên môn.
- [ ] Thử phòng ngoài tập được duyệt và cấu hình chưa xác nhận: không ghi nhận phân công tự động, có chủ sở hữu xử lý ngoại lệ hành chính.
- [ ] Tính lại dung lượng phòng cùng tài nguyên chung; hai quầy cạnh tranh một đơn vị không tạo hai phần giữ và không để bản ghi dở dang.
- [ ] Gửi lại cùng khóa/cùng nội dung trả cùng kết quả; cùng khóa/khác nội dung báo xung đột; gửi lại sự kiện tiếp nhận không tăng đang dùng lần nữa.
- [ ] Thử tài khoản sai phòng, hết phân công và đường dẫn cũ: quyền đọc/phản hồi bị từ chối đúng phạm vi và có nhật ký.
- [ ] Mốc gửi, chấp nhận, tiếp nhận thực tế và đối soát tách biệt; chỉ AC-04/AC-05 cho phép báo hoàn tất bàn giao.
- [ ] Phản hồi cũ, phần giữ đã giải phóng và ghi bổ sung sau gián đoạn có mã nguồn, phiên bản, hai mốc thời gian và người phụ trách đối soát, không phục hồi ngầm.
- [ ] Hoàn tất bàn giao không giải phóng đang dùng, kết thúc lượt, sinh dịch vụ/thu/hoàn hoặc sửa kết quả; đối chiếu ca mẫu vẫn NB 200.000 đồng và bên chi trả 300.000 đồng.
- [ ] Sửa sai giữ sự kiện cũ và liên kết trước/sau; thông báo tối thiểu, nhật ký và hồ sơ chi tiết được bảo vệ theo quyền, không đưa lỗi hành chính thành yêu cầu trì hoãn chăm sóc.

## Tổng kết

Bàn giao phòng đáng tin cậy cần đúng lượt, đúng căn cứ đã duyệt, đúng cấu hình và tài nguyên vận hành, có phản hồi của bên nhận và có bằng chứng thực tế riêng. Lịch sử, quyền truy cập và giao dịch tài chính phải được giữ ranh giới rõ ràng. Chức năng tiếp nhận không tự biến thành công cụ quyết định chuyên môn.

## Tài liệu tham khảo

Các nguồn dưới đây là tài liệu kỹ thuật chính thức, được dùng để đối chiếu khái niệm dữ liệu. Chúng không quy định quy trình phân phòng, phân công nhân sự, mức dung lượng hay chính sách viện phí của cơ sở trong tình huống giả lập:

- [HL7 FHIR R4: Location](https://hl7.org/fhir/R4/location.html): phân biệt danh mục địa điểm, trạng thái và đơn vị quản lý.
- [HL7 FHIR R4: Task](https://hl7.org/fhir/R4/task.html): tham khảo tiến độ tác vụ và liên kết tới đối tượng nghiệp vụ.
- [HL7 FHIR R4: Encounter Location Status](https://hl7.org/fhir/R4/codesystem-encounter-location-status.html): tham khảo ý nghĩa trạng thái liên hệ giữa lượt và vị trí.
- [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tham khảo ghi nhận sự kiện phục vụ kiểm soát an ninh và truy nguyên thao tác.
