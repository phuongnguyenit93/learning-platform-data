# Xác nhận nơi nhận và thời điểm hoàn thành bàn giao

> **Trọng tâm bài học:** Phân biệt bằng chứng gửi, đến nơi, nhận trách nhiệm theo từng mục và hoàn thành vòng bàn giao vận hành. **Nguyên tắc cốt lõi:** Chỉ đổi chủ việc khi đúng nơi nhận xác nhận đúng phạm vi, quyền và phiên bản; phần chưa được nhận vẫn phải có chủ việc rõ ràng, kể cả khi phiếu đã truyền thành công.

## Mục tiêu học tập

- Phân biệt bốn mốc **gửi**, **đến nơi**, **nhận trách nhiệm**, **hoàn thành bàn giao** bằng bằng chứng tương ứng.
- Đặc tả nơi nhận bằng đơn vị, hàng đợi, vai trò hiệu lực và người xác nhận thay vì chỉ ghi một tên khoa.
- Lập bảng chủ việc trước và sau khi nhận một phần, phản hồi muộn hoặc đổi phiên bản.
- Kiểm chứng điều kiện đóng bàn giao và xác định các sự kiện phải đối soát.
- Tính thời gian nhận đủ, thời gian đóng và số tiền giả lập còn phải hoàn mà không đồng nhất bàn giao với tất toán.

## Phạm vi bài học

Trong chương **Chuyển tiếp phục vụ**, một gói thông tin đã rời đơn vị gửi chưa có nghĩa là đơn vị nhận đã đồng ý chịu trách nhiệm. Bài học phân tích cách xác nhận đúng nơi nhận, đúng phạm vi công việc và đúng thời điểm hoàn thành **bàn giao vận hành** tại cơ sở y tế.

Phạm vi thuộc BUSINESS_DOMAIN_HEALTHCARE: liên kết từ lịch hẹn, tiếp nhận, lượt khám đến yêu cầu dịch vụ, trả kết quả, viện phí và đối chiếu quyền lợi bảo hiểm. Kiến thức BA cơ bản đã có trong BUSINESS_ANALYSIS, nên bài tập trung vào đối tượng và ngoại lệ đặc thù của hoạt động y tế, không trình bày lại kỹ thuật khảo sát yêu cầu chung.

Tất cả mã, đơn vị, số tiền, thời gian và quy tắc thời hạn dưới đây là **giả lập để học**, không phải dữ liệu người bệnh thật hay quy định áp dụng cho mọi cơ sở. Bài không xác định điều kiện chuyển người bệnh, không phân loại mức độ bệnh và không hướng dẫn chẩn đoán hoặc điều trị. Quyết định chuyên môn do người có thẩm quyền thực hiện theo quy trình của cơ sở; hệ thống trong bài chỉ ghi nhận bằng chứng và trách nhiệm vận hành đã được xác định.

## 1. Bốn câu nói giống nhau nhưng mang ý nghĩa khác nhau

Một nhân viên nói: “Tôi đã gửi sang khu B.” Cổng tích hợp báo: “Đã nhận.” Người ở khu B nói: “Tôi thấy hồ sơ rồi.” Không câu nào tự chứng minh được rằng khu B đã nhận đúng công việc cần làm.

Cần hỏi rõ:

1. Gửi **cái gì**, phiên bản nào, về đối tượng nghiệp vụ nào?
2. Đến **đâu**: cổng tích hợp, hàng đợi của đơn vị, hay đúng người được giao?
3. Ai đồng ý nhận **những nghĩa vụ cụ thể nào**, còn từ chối phần nào?
4. Điều kiện đóng vòng bàn giao đã đủ chưa? Hai bên có xem được cùng một xác nhận không?

AHRQ nhấn mạnh việc chuyển thông tin phải đi cùng sự rõ ràng về trách nhiệm, có xác nhận của bên nhận và cơ hội làm rõ nội dung. Không được mặc định bên nhận đã hiểu hoặc nhận trách nhiệm chỉ vì đã có thông tin điện tử. Bài học vận dụng nguyên tắc giao tiếp này vào quy trình vận hành, không sử dụng các ví dụ quyết định lâm sàng của tài liệu nguồn. [AHRQ, Tool: Handoff](https://www.ahrq.gov/teamstepps-program/curriculum/communication/tools/handoff.html).

**Quy tắc thiết kế xuyên suốt:** mỗi nghĩa vụ đang mở phải có chủ việc xác định được; thông báo giao hàng thành công không tự chuyển chủ việc.

## 2. Không gộp nhầm đối tượng khi bàn giao

| Đối tượng | Ý nghĩa trong luồng vận hành | Điều không được suy ra chỉ từ bàn giao |
|---|---|---|
| Hồ sơ người bệnh `PAT-SIM-041` | Định danh hồ sơ và liên kết dữ liệu được phép | Không tự hợp nhất hồ sơ nghi trùng |
| Lịch hẹn `APT-SIM-051` | Cam kết về khung giờ và nơi phục vụ | Không tự sinh lịch mới hoặc hủy lịch cũ |
| Lượt khám `ENC-SIM-061` | Lần tương tác phục vụ đã được ghi nhận | Không tự kết thúc lượt khám khi đóng bàn giao |
| Yêu cầu dịch vụ `SR-SIM-071` | Công việc dịch vụ đã được lập, có trạng thái riêng | Không coi dịch vụ đã làm hoặc được phép hủy chỉ vì đã nhận bàn giao |
| Kết quả `RES-SIM-081/v2` | Một phiên bản kết quả hoặc tài liệu có liên kết nguồn | Không sửa nội dung kết quả hay diễn giải ý nghĩa chuyên môn |
| Hồ sơ viện phí `ACC-SIM-091` | Phân bổ khoản phải thu, đã thu, hoàn trả, đối chiếu | Không chuyển người chịu tiền hoặc coi đã thanh toán |
| Phiếu bàn giao `HO-SIM-006` | Thỏa thuận chuyển tiếp các nghĩa vụ vận hành đã liệt kê | Không thay thế các đối tượng ở những hàng trên |

Ví dụ, phát hiện hai lịch hẹn cùng hồ sơ không có nghĩa là có hai người bệnh; hai hồ sơ nghi trùng cũng không được gộp chỉ để nơi nhận thuận tiện tra cứu. Phiếu bàn giao ghi nghi vấn và chủ việc xác minh, còn thay đổi định danh phải theo quy trình riêng có phê duyệt và lưu vết.

Nếu bàn giao tài liệu kết quả, cần định danh phiên bản được giao và người có quyền tiếp nhận tài liệu. Người xác nhận vận hành không vì vậy có quyền sửa hay phê duyệt nội dung kết quả.

## 3. Định nghĩa riêng từng mốc

Các tên mã viết hoa trong bài là **mã mô hình học tập**, không phải bộ trạng thái chuẩn bắt buộc của FHIR.

| Mốc | Bằng chứng tối thiểu trong mô hình | Điều đã được chứng minh | Điều chưa được chứng minh |
|---|---|---|---|
| Gửi `SENT` | Mã lần gửi, phiên bản gói, đích dự kiến, thời điểm gửi | Bên gửi đã phát hành đúng một lần gửi có truy vết | Gói đã tới đích hoặc có người đồng ý nhận |
| Đến nơi `DELIVERED` | Xác nhận của hệ thống tại đích định danh, mã tương quan | Gói tới điểm tiếp nhận được chỉ rõ | Người có thẩm quyền đã xem và nhận trách nhiệm |
| Nhận trách nhiệm `ACCEPTED` | Người xác nhận, vai trò hiệu lực, phiên bản, phạm vi nhận, chủ việc và mốc hiệu lực | Các nghĩa vụ được nêu đã có bên nhận hợp lệ | Toàn bộ phiếu đã đủ điều kiện đóng hoặc công việc sau bàn giao đã làm xong |
| Hoàn thành bàn giao `CLOSED` | Sự kiện đóng qua điều kiện kiểm soát, tham chiếu toàn bộ bằng chứng cần có | Vòng bàn giao đúng phạm vi đã kết thúc và bên gửi được thông báo | Mọi yêu cầu dịch vụ, kết quả, viện phí, bảo hiểm đều đã hoàn tất |

Có thể ghi thêm “đã mở”, “đã đọc” để hỗ trợ liên lạc nhưng không dùng chúng thay thế mốc nhận trách nhiệm. Một nút “Đã nhận” cần tên rõ: **Đã nhận thông tin** hay **Nhận trách nhiệm các mục đã chọn**.

Nếu thông tin đi qua cổng trung gian, phải ghi `đến cổng trung gian`, không hiển thị như đã đến hàng đợi đích. Nếu theo dõi người bệnh đến một địa điểm vật lý, sự kiện đến địa điểm đó cũng là một sự kiện riêng, không thay cho xác nhận trách nhiệm của đơn vị nhận.

FHIR R4 phân biệt `Communication.sent` với `Communication.received`; trường sau là thời điểm thông tin đến đích, không phải lời cam kết thực hiện công việc. Khi cần theo dõi xác nhận riêng theo từng người nhận, định nghĩa `Communication.recipient` hướng dẫn tách bản ghi tương ứng. Đây là căn cứ để không nhập nhằng trạng thái truyền thông với nhận trách nhiệm. [HL7 FHIR R4, Communication definitions](https://hl7.org/fhir/R4/communication-definitions.html).

## 4. Xác nhận nơi nhận bằng một địa chỉ nghiệp vụ

### 4.1. Nơi nhận gồm nhiều lớp

Một đích nhận có thể mô tả bằng bộ giá trị:

```text
Cơ sở: FAC-SIM-B
Đơn vị: UNIT-SIM-B02
Địa điểm phục vụ dự kiến: LOC-SIM-B02-1
Hàng đợi: QUEUE-SIM-B02-RECEPTION
Vai trò được nhận: ROLE-RECEPTION-HANDOFF
Người xác nhận thực tế: STAFF-SIM-B17
Ca hoặc khoảng hiệu lực: SHIFT-SIM-B-AM
Kênh xác nhận: ứng dụng nội bộ được phép
```

Cơ sở, đơn vị và địa điểm không đồng nghĩa. Một đơn vị có nhiều địa điểm; một địa điểm có thể phục vụ nhiều loại công việc. Hàng đợi có thể nhận yêu cầu suốt ngày nhưng người trực thay đổi theo ca. Vì vậy:

- Đích dự kiến phải hợp lệ khi phát hành.
- Người xác nhận phải có vai trò phù hợp tại thời điểm nhận trách nhiệm.
- Nếu đơn vị là chủ việc, vẫn phải truy được người đã xác nhận và đầu mối ca chịu trách nhiệm thực hiện.
- Người được gửi bản sao để biết không mặc nhiên là người nhận chính.
- Chuyển sang nơi khác tạo thay đổi tuyến có lý do và lịch sử; không sửa đè tên nơi nhận rồi giữ nguyên xác nhận cũ.

### 4.2. Điều kiện để xác nhận có giá trị

Mô hình giả lập chỉ chấp nhận sự kiện nhận trách nhiệm khi đồng thời thỏa mãn:

1. Đúng phiếu, lần gửi và nơi nhận đang hiệu lực.
2. Đúng người thực hiện và vai trò nhận đối với phạm vi được chọn.
3. Đọc được các thành phần bắt buộc của phạm vi đó theo quyền được cấp.
4. Định danh đúng hồ sơ, lượt khám và các đối tượng liên quan; không chỉ so bằng tên hiển thị.
5. Phiên bản được xác nhận vẫn hợp lệ theo quy tắc phiên bản của phiếu.
6. Có danh sách mục nhận, mục chưa nhận và lý do tương ứng.
7. Không mâu thuẫn với sự kiện hủy, thay tuyến hoặc chuyển chủ việc đã có hiệu lực trước đó.

Đây là quy tắc nghiệp vụ đề xuất cho tình huống học tập, không phải tuyên bố về hiệu lực pháp lý của chữ ký hoặc quy trình bắt buộc tại cơ sở thật.

### 4.3. Quyền đọc và quyền nhận trách nhiệm là hai quyền khác nhau

Người được xem danh sách có thể không được nhận công việc. Người được nhận một nhóm công việc có thể không được xem toàn bộ hồ sơ. Không giải quyết lỗi quyền bằng cách cấp mọi quyền cho mọi nhân viên nơi nhận.

Khi thiếu quyền với thành phần bắt buộc, ghi nhận bị chặn và chuyển yêu cầu cho đầu mối quản lý quyền. Bên gửi giữ trách nhiệm của phần chưa được nhận; không ghi “đã bàn giao xong” để thoát danh sách chờ. Nếu phạm vi cho phép tách độc lập, chỉ nhận phần đã hợp lệ.

Căn cứ truy cập phải theo chính sách cơ sở và quy định áp dụng, bao gồm đồng ý khi trường hợp đó yêu cầu. Không mặc định một phiếu bàn giao luôn cho phép mở toàn bộ dữ liệu hoặc luôn là một căn cứ đồng ý mới.

## 5. Chủ việc không phải là một cột duy nhất trên phiếu

Một phiếu có thể chứa nhiều nghĩa vụ độc lập. Thiết kế nên phân biệt:

- **Chủ việc của nghĩa vụ:** người/đơn vị chịu trách nhiệm bảo đảm mục đó được xử lý.
- **Người thực hiện:** người thao tác cụ thể.
- **Đầu mối điều phối bàn giao:** theo dõi phiếu, nhắc hạn, xử lý lệch giữa hai bên.
- **Người xử lý ngoại lệ chuyên biệt:** quản lý quyền, quản trị dữ liệu, thu ngân hoặc đầu mối bảo hiểm.

Người điều phối không tự nhận toàn bộ các nghĩa vụ và không được tự quyết định nội dung chuyên môn ngoài thẩm quyền.

### Bảng chuyển chủ việc mẫu

| Nghĩa vụ vận hành | Trước khi được nhận hợp lệ | Sau khi nơi nhận nhận hợp lệ | Ai sửa thiếu sót phát hiện sau đó? |
|---|---|---|---|
| Tiếp tục liên hệ về lịch phục vụ đã có | Đầu mối A | Đầu mối B cho phạm vi đã nhận | B điều phối; A sửa dữ liệu nguồn do A lập khi được giao |
| Giao tài liệu kết quả đúng phiên bản cho đầu mối được phép | Đầu mối A | Đầu mối B cho việc tiếp tục phân phối đúng quyền | Đơn vị phát hành sửa nguồn; B nhận và xác nhận bản cập nhật |
| Bổ sung tài liệu đang thiếu | A | Vẫn là A nếu chưa có thỏa thuận chuyển mục này | A chịu trách nhiệm bổ sung; B phản hồi khả năng truy cập |
| Thực hiện khoản hoàn tiền thuộc thu ngân A | Thu ngân A | Vẫn là thu ngân A nếu không có chuyển giao riêng | Thu ngân A xác nhận hoàn; B chỉ theo dõi trạng thái được phép |
| Đối soát lệch trạng thái hai hệ thống | Điều phối bàn giao | Điều phối tiếp tục cho đến khi có bằng chứng giải quyết | Hai bên cung cấp bằng chứng; người được phân quyền quyết định kết quả đối soát |

Trong mô hình này, một nghĩa vụ nguyên tử có một chủ việc hiệu lực tại một thời điểm; có thể có nhiều người hỗ trợ. Khi nhận một phần, **chủ việc phải được lưu theo từng mục**, không chuyển tất cả sang B chỉ vì B đã nhận một trong ba mục.

Nếu bên nhận thấy dữ liệu sai sau khi đã nhận trách nhiệm, không được tự xóa xác nhận cũ hoặc âm thầm đẩy trách nhiệm trở lại A. Ghi ngoại lệ, chỉ định người sửa, và nếu cần chuyển trả phải có lần chuyển trách nhiệm mới được xác nhận. Lịch sử trách nhiệm vẫn thể hiện khoảng thời gian B đã nhận.

## 6. Tách trạng thái truyền thông, trạng thái nhận và trạng thái công việc

Không nên dùng một trường `status` chung cho toàn bộ đời sống phiếu. Một mô hình phân lớp giả lập gồm:

| Lớp | Ví dụ giá trị | Câu hỏi được trả lời |
|---|---|---|
| Truyền thông của mỗi lần gửi | `SENT`, `DELIVERED`, `DELIVERY_FAILED` | Gói thông tin đang ở đâu? |
| Nhận trách nhiệm theo từng mục | `PENDING`, `ACCEPTED`, `REJECTED` | Ai đã nhận nghĩa vụ nào? |
| Vòng bàn giao tổng hợp | `OPEN`, `PARTIALLY_ACCEPTED`, `READY_TO_CLOSE`, `CLOSED`, `CANCELLED` | Phiếu đã đủ điều kiện kết thúc chưa? |
| Thực hiện công việc sau khi nhận | Chưa làm, đang làm, hoàn thành, tạm dừng | Nghĩa vụ được bàn giao đã được thực hiện đến đâu? |
| Ngoại lệ | Quá hạn, sai tuyến, sai phiên bản, chờ quyền, chờ đối soát | Có gì đang cản trở hoặc cần theo dõi? |

“Quá hạn” là một cờ cảnh báo có thời điểm, không xóa việc gói đã đến và không thay cho chủ việc. “Hủy” khác “hoàn thành”: phiếu hủy cần lý do và cách xử lý các nghĩa vụ còn mở.

```mermaid
flowchart TD
    A[Chốt phạm vi và nơi nhận] --> B[Gửi gói có phiên bản]
    B --> C{Đến đúng điểm nhận?}
    C -->|Không hoặc chưa có bằng chứng| D[Bên gửi theo dõi và xử lý tuyến]
    D --> B
    C -->|Có| E[Người nhận kiểm tra quyền và phiên bản]
    E --> F{Nhận được phạm vi nào?}
    F -->|Chưa nhận| G[Giữ chủ việc cũ và ghi ngoại lệ]
    F -->|Một phần| H[Đổi chủ việc từng mục đã nhận]
    F -->|Đủ phạm vi bắt buộc| I[Kiểm tra điều kiện đóng]
    H --> J[Bổ sung hoặc làm rõ phần còn lại]
    G --> J
    J --> E
    I -->|Thiếu bằng chứng hoặc còn lệch chặn đóng| J
    I -->|Đủ| K[Phát hành sự kiện hoàn thành bàn giao]
    K --> L[Thông báo bên gửi và giữ liên kết việc còn tiếp tục]
```

FHIR R4 `Task.status` có các khái niệm `received`, `accepted`, `in-progress` và `completed`. Đặc biệt, `received` của **Task** mang nghĩa bên thực hiện tiềm năng đã nhận xem xét công việc, không có cùng nghĩa với thời điểm thông tin đến của **Communication**. Vì vậy không ánh xạ mọi chữ “nhận” trong giao diện vào cùng một mã. [HL7 FHIR R4, TaskStatus](https://hl7.org/fhir/R4/codesystem-task-status.html).

FHIR R4 cũng có `Task.owner`, `Task.partOf` và `Task.businessStatus` để diễn tả chủ thể chịu trách nhiệm thực hiện, nhiệm vụ con và sắc thái nghiệp vụ. Có thể tham khảo chúng khi đặc tả tích hợp, nhưng cấu trúc dữ liệu học tập trong bài không phải profile FHIR đã được công bố. [HL7 FHIR R4, Task definitions](https://hl7.org/fhir/R4/task-definitions.html).

## 7. Khi nào được ghi hoàn thành bàn giao?

Trước khi lập phiếu, hai bên phải thống nhất **phạm vi bắt buộc để đóng**. Không bổ sung tiêu chí sau khi có kết quả chỉ để làm cho số liệu đúng hạn hơn.

Với phiếu `HO-SIM-006`, định nghĩa học tập là:

```text
Đủ điều kiện đóng bàn giao khi:
  Nơi nhận cuối cùng đã được xác thực;
  Mọi mục bắt buộc chuyển trách nhiệm đã có xác nhận hợp lệ;
  Mỗi xác nhận gắn đúng phiên bản hoặc có xác nhận tiếp tục hiệu lực rõ ràng;
  Các nghĩa vụ không chuyển đã có chủ việc, thời hạn và liên kết theo dõi;
  Không còn sai lệch định danh / nơi nhận / phiên bản / quyền đang chặn đóng;
  Bằng chứng và lịch sử chuyển chủ việc đã được lưu;
  Sự kiện đóng cùng thông báo cho bên gửi đã được ghi nhận theo cơ chế đã thống nhất.
```

Trong mô hình này, `acceptedAt` của mục cuối cùng và `closedAt` của phiếu có thể khác nhau. Ví dụ B nhận đủ lúc 09:13 nhưng dịch vụ ghi nhận bằng chứng đóng và thông báo về A lúc 09:14. Khi đó **hoàn thành bàn giao là 09:14**, không tự lấy thời gian gửi hoặc thời điểm đã nhận đầu tiên.

Cần phân biệt ba loại việc còn lại:

1. **Việc bắt buộc để bàn giao:** chưa xong thì không đóng phiếu, chẳng hạn chưa xác định người nhận chịu trách nhiệm cho một mục.
2. **Việc được chuyển để thực hiện sau bàn giao:** có thể chưa thực hiện xong khi đóng, vì mục đích của phiếu là chuyển chủ việc chứ không phải hoàn thành dịch vụ đó.
3. **Việc tiếp tục ở nơi cũ:** chỉ được loại khỏi điều kiện đóng nếu đã được xác định rõ từ đầu hoặc qua thay đổi phạm vi được phê duyệt và lưu vết; phải có chủ việc và nơi theo dõi riêng.

Không được đổi một mục bắt buộc thành “không bắt buộc” chỉ bằng thao tác bỏ chọn để đóng nhanh. Nếu có thay đổi phạm vi hợp lệ, lưu người phê duyệt, lý do, phiên bản phạm vi mới và xác nhận của các bên bị ảnh hưởng.

## 8. Sản phẩm mẫu: nhận một phần rồi nhận đủ

### 8.1. Dữ kiện và phạm vi giả lập

Ngày mô phỏng `2030-04-08`, tất cả thời điểm dùng `+07:00`. Đơn vị A bàn giao phần tiếp tục phục vụ hành chính cho đơn vị B, theo một tuyến đã được người có thẩm quyền xác định trước. Không có quyết định chuyên môn nào cần được suy ra từ tình huống.

Phiếu `HO-SIM-006/v1` gắn với `PAT-SIM-041` và `ENC-SIM-061`, gồm:

| Mục | Nội dung bàn giao | Bắt buộc để đóng? | Chủ việc trước bàn giao |
|---|---|---|---|
| I1 | Tiếp tục đầu mối liên hệ cho lịch `APT-SIM-051`, không tạo lịch mới | Có | STAFF-SIM-A03 |
| I2 | Tiếp nhận nghĩa vụ theo dõi bàn giao tài liệu `RES-SIM-081/v2` đúng quyền; không diễn giải kết quả | Có | STAFF-SIM-A03 |
| I3 | Theo dõi liên kết hồ sơ viện phí `ACC-SIM-091` và thông báo trạng thái được phép | Có, chỉ cho phần theo dõi | STAFF-SIM-A03 |
| F1 | Thực hiện khoản hoàn tiền đã được phê duyệt tại A | Không chuyển; theo hồ sơ riêng `REF-SIM-101` | CASHIER-SIM-A02 |

Giả lập hồ sơ viện phí có tổng gốc 500.000 đồng, phân bổ người bệnh 200.000 và bên bảo hiểm 300.000. Khoản điều chỉnh giảm 80.000 thuộc phần người bệnh đã được phê duyệt ở quy trình riêng. Sau điều chỉnh, tổng thuần là 420.000, gồm người bệnh 120.000 và bên bảo hiểm 300.000. Người bệnh đã nộp 200.000; A còn phải hoàn 80.000. Bảo hiểm chưa thanh toán 300.000, chỉ là số phải đối chiếu giả lập, không phải khẳng định quyền lợi thật.

Việc nhận I3 **không** cho B quyền ghi F1 đã hoàn và **không** chuyển khoản phải hoàn từ thu ngân A sang B. Thông tin tài chính chỉ mở cho vai trò cần biết; nếu người nhận I1 không có quyền tài chính thì dùng đầu mối khác cho I3, không gửi toàn bộ chi tiết cho người đó.

### 8.2. Diễn biến và chủ việc

| Thời điểm | Sự kiện | Hệ quả nghiệp vụ |
|---|---|---|
| 09:00 | A gửi `HO-SIM-006/v1`, lần gửi `TX-SIM-01` | Chưa mục nào chuyển chủ việc |
| 09:01 | Cổng tại B xác nhận gói vào đúng hàng đợi | Mốc đến nơi; A vẫn giữ I1–I3 |
| 09:04 | STAFF-SIM-B17 có vai trò phù hợp nhận I1; I2 bị thiếu quyền, I3 chờ đầu mối có quyền | I1 sang B17; I2–I3 còn A03; phiếu nhận một phần |
| 09:05 | A03 mở yêu cầu sửa quyền cho I2, điều phối tìm đầu mối I3 | Chưa có thêm chuyển trách nhiệm |
| 09:08 | Hoàn tất cấp quyền theo quy trình riêng; chỉ mở phần cần thiết của I2 | Quyền được sửa nhưng không tự sinh xác nhận nhận I2 |
| 09:10 | B17 nhận I2 trên đúng phiên bản tài liệu; xác nhận đã tiếp nhận nghĩa vụ theo dõi | I2 sang B17; không ghi tài liệu đã được giao cho người bệnh |
| 09:13 | STAFF-SIM-B21 đủ quyền nhận I3; xác nhận F1 vẫn ở thu ngân A | I3 sang B21; đủ xác nhận cho ba mục bắt buộc |
| 09:14 | Điều phối kiểm tra điều kiện, ghi sự kiện đóng; thông báo về A được hệ thống ghi nhận | Phiếu hoàn thành bàn giao lúc 09:14; F1 vẫn mở tại A |
| 10:00 | Thu ngân A ghi bằng chứng hoàn 80.000 trong `REF-SIM-101` | Cập nhật trạng thái liên kết cho B; không sửa `closedAt` của phiếu |

Nếu lúc 09:14 có sự cố khiến A không tra cứu được bằng chứng đóng, áp dụng cơ chế khôi phục và đối soát đã thống nhất; không hiển thị một sự kiện đóng chưa hề được lưu. Nếu hệ thống đã lưu đóng hợp lệ nhưng thông báo đẩy bị lỗi, hiển thị riêng lỗi thông báo và gửi lại thông báo với cùng mã sự kiện, không tạo lần chuyển chủ việc mới. Mô hình phải chỉ rõ cơ chế thông báo nào nằm trong điều kiện đóng; không đồng nhất “đã đọc thông báo” với “đã ghi nhận thông báo”.

### 8.3. Điểm chốt cần rút ra

- 09:01 là thời gian đến nơi, không phải thời gian hoàn thành.
- 09:04 chỉ I1 đổi chủ việc. Báo cáo “B đã nhận phiếu” phải kèm “1/3 mục bắt buộc”.
- Cấp quyền lúc 09:08 không đồng nghĩa B đã nhận I2.
- 09:13 là mốc nhận đủ phạm vi bắt buộc; 09:14 mới là mốc hoàn thành theo quy tắc tình huống.
- Hoàn thành bàn giao không có nghĩa khoản hoàn tiền hoặc đối chiếu bảo hiểm đã hoàn tất.
- Trường hợp có tài liệu cập nhật, phải kiểm tra ảnh hưởng phiên bản trước khi tiếp tục dùng các mốc trên.

### 8.4. Sản phẩm đầu ra và tiêu chí chấp nhận

Sau sự kiện 09:14, bản tổng hợp cho vai trò điều phối đủ quyền phải thể hiện được toàn bộ kết quả sau. Đây là mẫu đặc tả nghiệp vụ, không phải thông điệp tích hợp đã được chuẩn hóa:

```text
Phiếu: HO-SIM-006/v1; lần gửi: TX-SIM-01
Liên kết: PAT-SIM-041; ENC-SIM-061
Nơi nhận: FAC-SIM-B / UNIT-SIM-B02 / QUEUE-SIM-B02-RECEPTION
Gửi: 2030-04-08 09:00 +07:00
Đến đúng hàng đợi: 2030-04-08 09:01 +07:00
I1: ACCEPTED; STAFF-SIM-B17; 09:04; nguồn APT-SIM-051
I2: ACCEPTED; STAFF-SIM-B17; 09:10; nguồn RES-SIM-081/v2
I3: ACCEPTED; STAFF-SIM-B21; 09:13; nguồn ACC-SIM-091/version-sim-3
Phạm vi bắt buộc đã nhận hợp lệ: 3/3
F1: KHÔNG CHUYỂN; CASHIER-SIM-A02; REF-SIM-101
F1: đã phê duyệt hoàn 80.000 đồng; chưa có bằng chứng thực hiện tại 09:14
F1: mốc xử lý trong ca giả lập là 10:00; theo dõi trên REF-SIM-101
Bảo hiểm: 300.000 đồng chờ đối chiếu, chưa nhận tiền
Vòng bàn giao: CLOSED; closedAt = 2030-04-08 09:14 +07:00
Bằng chứng đóng: liên kết các xác nhận I1–I3 và kiểm tra điều kiện mục 7
Thông báo về A: đã ghi nhận cùng sự kiện đóng; không yêu cầu A đã đọc
```

Mốc theo dõi F1 là giả định của ca học tập để nghĩa vụ ngoài phạm vi có thời hạn rõ; không phải cam kết hoàn tiền của cơ sở thật. Bản tổng hợp chỉ công bố sau khi các tham chiếu bằng chứng truy xuất được theo quyền. Người chỉ được xem I1 không nhận toàn bộ bản chứa số tiền này.

| Mã | Given — điều kiện đầu vào | When — sự kiện | Then — kết quả kiểm tra được |
|---|---|---|---|
| AC1 | I1–I3 chưa được nhận; đúng gói v1 | B xác nhận đến hàng đợi lúc 09:01 | Lưu `DELIVERED`; bộ đếm nhận vẫn 0/3; A03 giữ cả ba mục |
| AC2 | B17 đủ quyền I1 nhưng thiếu quyền tài liệu bắt buộc I2 | B17 nhận I1 lúc 09:04 | Chỉ I1 chuyển sang B17; I2–I3 ở A03; phiếu chưa đóng |
| AC3 | Quyền I2 đã sửa lúc 09:08, tài liệu hiện hành là `RES-SIM-081/v2` | B17 xác nhận đúng I2 lúc 09:10 | I2 đổi chủ việc lúc 09:10; không lùi thời điểm nhận về 09:08 |
| AC4 | I1–I3 đã được nhận hợp lệ, không còn lệch chặn đóng; F1 có chủ việc và hạn riêng | Điều phối lưu bằng chứng và thông báo về A lúc 09:14 | Phiếu đóng lúc 09:14; F1 vẫn chưa hoàn; bảo hiểm vẫn chờ đối chiếu |
| AC5 | Phiếu đã đóng, F1 còn mở | Thu ngân lưu bằng chứng hoàn lúc 10:00 | Chỉ hồ sơ hoàn và trạng thái liên kết được cập nhật; không sửa `closedAt` |

**Nhánh ngoại lệ của sản phẩm:** nếu tại bước AC3, B17 xác nhận tài liệu kết quả `v1` thay vì `v2` bắt buộc, không ghi I2 đã nhận hợp lệ. A03 vẫn giữ I2; ghi lý do sai phiên bản, cung cấp tham chiếu đúng quyền đến `v2`, rồi yêu cầu một xác nhận mới. Không đánh đồng `HO-SIM-006/v1` là phiên bản phiếu với `RES-SIM-081/v2` là phiên bản tài liệu nguồn.

### 8.5. Vì sao chọn thiết kế này?

1. **Chủ việc theo từng mục:** I1, I2 và I3 có quyền và thời điểm nhận khác nhau. Bảng mức mục ngăn một xác nhận I1 giải phóng nhầm trách nhiệm I2–I3 của A03.
2. **Phiên bản phiếu và nguồn tách biệt:** gói v1 có thể tham chiếu kết quả v2. Lưu cả hai loại phiên bản giúp kiểm tra chính xác nội dung người nhận đã cam kết theo dõi và xử lý được nhánh AC3 sai bản.
3. **Sổ tài chính có nguồn riêng:** I3 chỉ chuyển nghĩa vụ theo dõi; F1 ở thu ngân A. Nhờ vậy số phải hoàn 80.000 không bị xóa khi đóng phiếu và khoản bảo hiểm chưa nhận không bị tính thành tiền đã thu.
4. **Sự kiện đóng riêng với nhận đủ:** khoảng 09:13–09:14 dùng để kiểm tra và công bố bằng chứng. Cách này cho phép đo thời gian đóng trung thực và xử lý lỗi thông báo mà không tạo thêm lần chuyển trách nhiệm.

## 9. Thời gian, phản hồi muộn và phiên bản thay thế

### 9.1. Lưu ít nhất hai thời điểm cho sự kiện ngoại tuyến

- `occurredAt`: thời điểm sự kiện được tuyên bố là đã xảy ra tại nguồn.
- `recordedAt`: thời điểm hệ thống nhận và ghi sự kiện vào sổ.
- Bổ sung nguồn thời gian, múi giờ, người ghi, chứng cứ và tình trạng xác minh khi cần.

Không dùng thời gian cập nhật cuối cùng của phiếu để thay mọi mốc. Bản ghi sửa số điện thoại không làm thay đổi thời điểm nhận trách nhiệm. Không tự ép đồng hồ lệch thành một chuỗi đẹp; ghi nhận bất thường và đối soát.

Trong chính sách mô phỏng, xác nhận trực tuyến chỉ có hiệu lực khi được hệ thống kiểm tra và ghi nhận thành công. Xác nhận ngoại tuyến gửi muộn cần đối soát trước khi được dùng để xác định lịch sử chủ việc. Đây là lựa chọn của tình huống, không phải quy tắc thời gian phổ quát.

### 9.2. Hết hạn không tự chuyển trách nhiệm

Giả sử thời hạn nhận trách nhiệm là 5 phút kể từ 09:00:

- Lúc 09:05, I2 và I3 của ca mẫu chưa được nhận nên ghi quá hạn và báo điều phối.
- Không tự đổi chúng sang đã nhận lúc 09:05.
- Nhắc lại hoặc gửi lại cùng phiên bản không làm đặt lại đồng hồ lần đầu.
- Nếu tạm dừng đo thời hạn được phép, phải có lý do, người cho phép và khoảng dừng; báo cáo thời gian thực tế lẫn thời gian sau điều chỉnh.
- Điều phối liên hệ theo tuyến dự phòng đã phê duyệt. Việc báo vượt cấp không tự làm cấp trên thành chủ việc của I2 hoặc I3.

### 9.3. Nhánh phản hồi muộn: không ghép vào tuyến mới

Đây là **nhánh độc lập**, không cộng vào diễn biến ở mục 8:

1. A gửi yêu cầu cho B lúc 11:00.
2. Đến 11:08 chưa có xác nhận hợp lệ. Điều phối thực hiện thay tuyến được phép sang C, lưu hủy hiệu lực lời mời nhận của B cho phần chưa được nhận.
3. C xác nhận nhận trách nhiệm hợp lệ lúc 11:10.
4. Lúc 11:12, hệ thống nhận phản hồi từ B, ghi `occurredAt=11:06`, nhưng không có bằng chứng ngoại tuyến đã được công nhận trước đó.

Hệ thống ghi phản hồi B là **đến muộn, chờ đối soát**, không tự thay C bằng B và không xóa khoảng thời gian chủ việc đang được hệ thống công nhận. Điều phối kiểm tra chứng cứ, tình trạng tuyến tại thời điểm liên quan và những hành động đã được thực hiện; kết quả đối soát là một sự kiện mới có người có thẩm quyền xác nhận. Nếu cần sửa lịch sử hiệu lực sau xác minh, phải giữ dấu vết bản công bố trước và phát hành bản điều chỉnh cho các bên, không sửa âm thầm.

### 9.4. Nhánh sai phiên bản

Giả sử sau khi B nhận I1 của `v1`, A phát hành `v2` vì thay đổi nơi tiếp tục liên hệ và thay tài liệu bắt buộc của I2:

- Không coi B đã nhận `v2` chỉ vì B từng nhận `v1`.
- I1 bị thay đổi nội dung cần B xác nhận thay đổi hoặc thực hiện chuyển lại theo quy trình; chủ việc hiện có không biến mất trong lúc chờ.
- I2 chưa được nhận phải xác nhận trên tài liệu hiện hành của `v2`.
- I3 nếu không thay đổi chỉ được giữ hiệu lực xác nhận khi quy tắc kế thừa đã thống nhất, có đối chiếu phạm vi và lưu rõ phần được giữ. Không tự kế thừa toàn bộ phiếu.
- Lưu cả phiên bản cũ và mới cùng mối liên hệ thay thế. Không xóa bản cũ làm mất ý nghĩa xác nhận trước đây.

Nếu một kết quả được đính chính sau khi phiếu đã đóng, đơn vị phát hành giữ lịch sử phiên bản kết quả và tạo nhiệm vụ thông báo/nhận cập nhật liên kết phiếu cũ. Không sửa nội dung gói cũ rồi khiến người xem tưởng B đã nhận bản mới từ trước.

## 10. Sự kiện và đối soát giữa các bên

### 10.1. Dữ liệu sự kiện tối thiểu

Một bản ghi mô tả nghiệp vụ có thể gồm:

```text
eventId: EVT-SIM-006-013
handoffId: HO-SIM-006
handoffVersion: 1
transmissionId: TX-SIM-01
eventType: RESPONSIBILITY_ACCEPTED
recipientUnit: UNIT-SIM-B02
actor: STAFF-SIM-B21
actorRole: ROLE-FINANCIAL-FOLLOWUP
scopeAccepted: [I3]
scopeNotAccepted: []
sourceReferences: [ACC-SIM-091/version-sim-3]
previousOwner: STAFF-SIM-A03
newOwner: STAFF-SIM-B21
occurredAt: 2030-04-08T09:13:00+07:00
recordedAt: 2030-04-08T09:13:00+07:00
reason: Nhận phần theo dõi; F1 vẫn do thu ngân A thực hiện
evidenceRef: EVIDENCE-SIM-013
```

Đây là bản ghi minh họa, không phải JSON/FHIR sẵn dùng và không mô tả nội dung kết quả thật. Mã vai trò có thể chỉ ra loại quyền, nhưng vẫn cần bằng chứng kiểm tra quyền hiệu lực chứ không tin một chuỗi vai trò do bên gửi tự khai.

### 10.2. Đối soát cái gì?

Đối soát tối thiểu cần so theo `handoffId + version + itemId`, sau đó đối chiếu:

- Đích nhận được phát hành với đích đã nhận thực tế.
- Lần gửi và xác nhận đến nơi tương ứng.
- Danh mục bắt buộc với danh mục đã nhận trách nhiệm.
- Phiên bản từng đối tượng nguồn với phiên bản được xác nhận.
- Chủ việc cũ, chủ việc mới và thời điểm hiệu lực.
- Những việc không chuyển, hồ sơ hoàn tiền và đối chiếu bảo hiểm liên kết nếu có.
- Thời điểm xảy ra, thời điểm ghi nhận, hạn phản hồi và các ngoại lệ.
- Sự kiện đóng tại hệ thống chủ quản với bản thể hiện tại các hệ thống liên quan.

Thỏa thuận hệ thống nào là nguồn công bố có thẩm quyền cho trạng thái bàn giao, hệ thống nào giữ nguồn dữ liệu tài liệu, hệ thống nào giữ sổ viện phí. “Lấy bản mới nhất” không đủ khi ba hệ thống nói về ba loại sự thật khác nhau.

### 10.3. Gửi lại không phải nhận lại

Sự kiện nhận trùng cùng mã từ cơ chế gửi lại chỉ được áp dụng một lần vào trạng thái nghiệp vụ. Có thể vẫn giữ nhật ký các lần truyền để điều tra, nhưng không tăng số mục đã nhận hay chuyển chủ việc lần hai. Khác mã sự kiện nhưng cùng nội dung vẫn cần kiểm tra tương quan, không chỉ dựa vào thời điểm gần nhau.

Nếu hai sự kiện cùng phiên bản mâu thuẫn, chẳng hạn một bên báo từ chối còn bên kia báo đã nhận, không chọn ngẫu nhiên bản đến sau. Tạm giữ việc tự đóng, chỉ định đầu mối đối soát và giữ nguyên bằng chứng cả hai bên. Hành động vận hành thực tế tiếp tục được phối hợp theo quy trình đang có, không bị bỏ mặc vì hệ thống đang chờ đối soát.

### 10.4. Nhật ký không thay thế bằng chứng nghiệp vụ

Nhật ký truy cập giúp biết ai đã mở dữ liệu hoặc bị từ chối quyền; bằng chứng nhận trách nhiệm giúp biết ai đồng ý làm gì. Hai loại này liên kết nhưng không thay thế nhau. FHIR `AuditEvent` có mục đích chính là ghi nhật ký bảo mật; không nên lấy một lần truy cập thành công làm bằng chứng rằng toàn bộ nghĩa vụ đã được chấp nhận. [HL7 FHIR R4, AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

Không lưu cả nội dung nhạy cảm vào thông báo lỗi hay báo cáo điều phối nếu chỉ cần mã tham chiếu. Sổ sự kiện và bằng chứng xác nhận cũng phải được bảo vệ bằng quyền riêng; không cho mọi người xem toàn bộ nhật ký chỉ vì họ xem được phiếu tóm tắt.

## 11. Bảng ngoại lệ và trách nhiệm xử lý

| Ngoại lệ | Có được tự đóng? | Chủ việc và cách xử lý vận hành | Dấu vết cần giữ |
|---|---|---|---|
| Gói tới cổng nhưng chưa vào hàng đợi B | Không | A theo dõi gửi; hỗ trợ tích hợp sửa tuyến; không giao việc cho một địa chỉ không rõ | Điểm đã tới, mã lần gửi, lỗi định tuyến |
| Sai đơn vị nhận | Không | A/điều phối xác định lại tuyến; đầu mối quyền xử lý nguy cơ lộ dữ liệu theo quy trình | Đích sai, thu hồi quyền liên quan, tuyến sửa; không xóa lịch sử |
| Đúng đơn vị nhưng nhân viên hết ca | Không nếu chưa có người nhận hợp lệ | Điều phối đơn vị chỉ định người/ca tiếp nhận; không dùng tài khoản người đã rời ca | Danh sách phân công và hiệu lực vai trò |
| Nhận một phần | Không nếu còn mục bắt buộc chưa nhận | B chịu phần đã nhận; A giữ phần còn lại; mỗi mục có hạn và đầu mối | Mục nhận, mục chưa nhận, lý do và chủ việc |
| Đã đọc nhưng không có quyền nhận trách nhiệm | Không | Người đọc không được xác nhận thay; tìm đúng vai trò | Sự kiện đọc tách khỏi nhận việc |
| Tài liệu bắt buộc không mở được | Không cho phần bị chặn | A sửa nguồn hoặc đầu mối quyền xử lý; B phản hồi lại khả năng truy cập rồi mới xác nhận | Lỗi truy cập, phiên bản, lần xác nhận sau sửa |
| Xác nhận bản cũ | Không dùng để đóng bản mới | So thay đổi và yêu cầu nhận lại phần bị ảnh hưởng | Hai phiên bản và phạm vi còn/không còn hiệu lực |
| Im lặng hoặc phản hồi quá hạn | Không | Chủ việc cũ tiếp tục; điều phối báo theo tuyến và thời hạn đã định | Hạn gốc, lần nhắc, thời điểm phản hồi thật |
| Trả lời muộn sau thay tuyến | Không tự áp vào tuyến mới | Đầu mối đối soát xác minh; không tạo hai chủ việc hiệu lực cho cùng nghĩa vụ | Tuyến cũ/mới, sự kiện muộn, kết luận có thẩm quyền |
| Việc hoàn tiền còn mở ngoài phạm vi chuyển | Có thể, nếu điều kiện mục 7 đã đủ | Thu ngân nguồn tiếp tục F1; nơi nhận chỉ theo dõi đúng quyền | Mã hồ sơ hoàn, chủ việc, hạn và bằng chứng khi hoàn |
| Gửi lại cùng sự kiện | Không tạo lần đóng mới | Hệ thống nhận biết trùng; điều phối xem khi có mâu thuẫn | Mã sự kiện gốc và các lần truyền |
| Hủy sau khi đã có mục được nhận | Không coi là hoàn thành | Xử lý từng mục đã nhận bằng thỏa thuận chuyển/hủy hợp lệ; không chỉ tắt phiếu | Người phê duyệt, lý do, chủ việc còn lại và thông báo các bên |

Nếu gửi sai nơi làm lộ thông tin, không yêu cầu người nhận sai đọc thêm để chứng minh đã nhận nhầm. Giới hạn tiếp cận, xử lý liên kết/quyền theo chính sách và giao đầu mối bảo mật phù hợp. Một nút “gửi lại đúng nơi” không tự giải quyết sự cố đã xảy ra.

## 12. Thể hiện trên màn hình và tiêu chí nghiệm thu nghiệp vụ

### 12.1. Màn hình phải trả lời ngay bốn câu hỏi

1. Gói ở đâu: đã gửi, đến cổng nào, đến đúng hàng đợi chưa?
2. Ai đang chịu từng mục: A03, B17, B21 hay thu ngân A?
3. Điều gì còn thiếu: quyền, tài liệu, xác nhận, phiên bản hay đối soát?
4. Khi nào đủ điều kiện đóng và bằng chứng nằm ở đâu?

Một thẻ phiếu có thể hiển thị:

```text
HO-SIM-006 / phiên bản 1
Đến hàng đợi B02: 09:01
Nhận trách nhiệm: 1/3 mục bắt buộc
I1: B17 nhận lúc 09:04
I2: A03 đang giữ; chờ sửa quyền; hạn 09:05
I3: A03 đang giữ; chờ đầu mối có quyền; hạn 09:05
Việc ngoài phạm vi: F1 do thu ngân A thực hiện
Hoàn thành bàn giao: Chưa
```

Thông tin viện phí chi tiết chỉ hiện ở giao diện đủ quyền. Không phát nội dung nhạy cảm trong thông báo đẩy. Nút đóng không hoạt động khi chỉ có bằng chứng giao hàng; nếu có thao tác ngoại lệ được phép, phải có quyền, lý do và bằng chứng riêng, không biến thành lối tắt bỏ mọi kiểm soát.

### 12.2. Một số tiêu chí nghiệm thu có thể kiểm tra

- **Đến nơi không tự nhận:** khi chỉ có `DELIVERED`, số mục được nhận vẫn là 0 và chủ việc I1–I3 vẫn ở A.
- **Nhận từng mục:** B17 nhận I1 không làm thay đổi chủ việc I2, I3 hoặc F1.
- **Đúng quyền:** người chỉ có quyền xem không thực hiện được nhận trách nhiệm; lỗi không tiết lộ nội dung không được phép xem.
- **Đúng phiên bản:** xác nhận I2 bản cũ không thỏa điều kiện đóng khi I2 bắt buộc đã đổi sang bản mới.
- **Không nhận hai lần:** gửi lại cùng sự kiện I1 không tăng bộ đếm từ 1/3 lên 2/3.
- **Không sửa thời gian để đẹp số:** phản hồi đến muộn giữ cả thời điểm khai báo xảy ra lẫn thời điểm ghi nhận.
- **Đóng đúng phạm vi:** nhận đủ I1–I3 và đủ bằng chứng có thể đóng vòng bàn giao; F1 vẫn có chủ việc và trạng thái riêng.
- **Không sửa lịch sử đóng vì công việc tiếp tục:** hoàn tiền lúc 10:00 không thay `closedAt=09:14`.

Đây là các ví dụ kiểm tra yêu cầu cụ thể của bài, không phải chứng nhận hệ thống đạt một chuẩn triển khai y tế.

## 13. Đo lường mà không khuyến khích đóng sai

Chỉ số “đã chuyển sang đơn vị khác” không cho biết trách nhiệm đã được nhận. Nên tách:

| Chỉ số | Cách tính trong mô hình học tập | Lưu ý |
|---|---|---|
| Thời gian đến nơi | `deliveredAt - firstSentAt` của lần phát hành theo dõi | Phân biệt cổng trung gian với đích cuối |
| Thời gian nhận đủ | `lastRequiredAcceptedAt - firstSentAt` | Chỉ tính xác nhận hợp lệ, còn hiệu lực với phạm vi cần nhận |
| Thời gian hoàn thành bàn giao | `closedAt - firstSentAt` | Chỉ cho phiếu đóng; không tính phiếu hủy như hoàn thành |
| Số mục bắt buộc quá hạn chưa được nhận | Đếm mục chưa có xác nhận hợp lệ tại hạn của mục | Có chủ việc cũ và tuổi tồn đọng |
| Số sai lệch cần đối soát | Đếm hồ sơ lệch còn mở theo mã sai lệch | Không đếm mọi lần gửi lại thành một lỗi mới |

Trong ca mẫu: thời gian đến nơi là 1 phút, nhận đủ là 13 phút, hoàn thành bàn giao là 14 phút. I2 và I3 trễ hạn 09:05 lần lượt 5 và 8 phút. Không báo “mọi mục được nhận đúng hạn” vì I1 nhận lúc 09:04.

Nên xem đồng thời số nhận một phần, sai tuyến, sai quyền và phản hồi muộn. Chỉ ép giảm thời gian đóng có thể làm nhân viên đánh dấu đã nhận khi chưa đủ quyền hoặc chưa hiểu phạm vi.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Hiển thị “hoàn thành” ngay khi cổng tích hợp trả báo đã nhận | Gộp truyền tin với cam kết nhận việc; A bỏ theo dõi khi B chưa có người nhận | Sai: `DELIVERED → CLOSED`. Đúng: giữ A làm chủ việc, yêu cầu xác nhận từng mục và kiểm tra điều kiện đóng |
| B nhận I1 thì đổi chủ việc cả I1–I3 sang B | Một trường chủ việc ở mức phiếu che khuất nhận một phần; I2 thiếu quyền và I3 chờ đầu mối bị bỏ sót | Lưu chủ việc, phạm vi và thời điểm hiệu lực từng mục; tại 09:04 chỉ I1 sang B17, I2–I3 còn A03 |
| Cấp quyền toàn bộ hồ sơ để người nhận bấm nhận nhanh | Nhầm quyền xem với quyền nhận trách nhiệm; lộ dữ liệu và tạo xác nhận ngoài thẩm quyền | Kiểm tra hai loại quyền riêng theo phạm vi; sửa quyền tối thiểu cho I2, dùng B21 cho I3 và vẫn yêu cầu xác nhận sau khi sửa |
| Dùng xác nhận tài liệu cũ để đóng gói hiện hành | Chỉ so mã phiếu, không so phiên bản nguồn; người nhận bị ghi là đã nhận nội dung chưa từng xem | Lưu `handoffVersion` và phiên bản từng nguồn; lập bảng phần thay đổi, chỉ kế thừa phần được quy tắc cho phép và có bằng chứng |
| Phản hồi B đến muộn làm ghi đè C hoặc bị sửa thời gian cho đúng hạn | Chỉ tin `occurredAt` tự khai hoặc chọn bản đến cuối; lịch sử có hai chủ việc mâu thuẫn và báo cáo sai | Giữ cả `occurredAt`, `recordedAt`, tuyến cũ/mới; đánh dấu chờ đối soát, không đổi C khi chưa có kết luận có thẩm quyền |
| Đóng bàn giao đồng thời ghi đã hoàn 80.000 và bảo hiểm đã trả 300.000 | Gộp I3 theo dõi với F1 thực hiện và sổ thanh toán; xóa sai nghĩa vụ còn mở | Giữ F1 tại thu ngân A, khoản bảo hiểm ở trạng thái chờ đối chiếu; chỉ ghi tiền đã hoàn/đã nhận khi có chứng cứ của quy trình tài chính riêng |
| Mỗi lần gửi lại xác nhận làm tăng số mục nhận hoặc tạo sự kiện đóng mới | Thiếu kiểm tra trùng và mã tương quan; 1/3 có thể bị đếm sai thành 2/3 | Áp dụng mỗi sự kiện hợp lệ một lần; giữ nhật ký lần truyền nhưng không lặp tác động chuyển chủ việc; mâu thuẫn chuyển đối soát |

## Bài thực hành

Các bài dưới đây là **bốn ca độc lập**, không cộng tiền hoặc nối tuyến giữa các ca. Mọi thời điểm dùng cùng ngày mô phỏng và múi giờ `+07:00`. Với sự kiện trực tuyến, thời điểm xảy ra và ghi nhận bằng nhau trừ khi đề nêu khác.

### Bài 1. Ba loại xác nhận

Gói `HO-SIM-A/v1` gửi 08:00, tới hàng đợi 08:01. Nhân viên B xem tóm tắt 08:02, nhưng người đó chỉ có quyền xem. Người đúng vai trò nhận I1 và I2 lúc 08:06. I3 còn thiếu tài liệu bắt buộc, chủ việc A được ghi rõ. Hỏi:

1. Mốc nào chứng minh đến nơi? Mốc nào chuyển chủ việc?
2. Lúc 08:03 có thể hiển thị “B đã nhận trách nhiệm” không?
3. Nếu cả I1–I3 đều là mục bắt buộc, phiếu đã đóng được lúc 08:06 chưa?
4. Cần bổ sung bằng chứng nào để đóng mà không sửa lại thời gian cũ?

**Đầu ra:** bảng bốn mốc với giá trị đã biết hoặc “chưa có”, bảng chủ việc I1–I3 lúc 08:03 và 08:06, cùng danh sách điều kiện còn thiếu.

### Bài 2. Phiên bản và phản hồi muộn

Gói `HO-SIM-B/v1` gửi cho B lúc 13:00. Chưa có mục nào được B nhận hợp lệ. Lúc 13:07, A được phép thay tuyến sang C và phát hành `v2`. C nhận đủ phạm vi `v2` lúc 13:09. Phản hồi B với `v1` đến hệ thống lúc 13:11, tự khai đã xác nhận lúc 13:05. Chưa có kết luận đối soát hay bằng chứng ngoại tuyến được công nhận.

**Đầu ra:** lập bảng sự kiện gồm thời điểm xảy ra, thời điểm ghi nhận, phiên bản, nơi nhận, tình trạng xác minh và tác động đến chủ việc. Giải thích vì sao không tự đưa B trở thành chủ việc của `v2`, vì sao vẫn phải giữ phản hồi B để đối soát và vì sao chưa suy ra được mốc đóng chỉ từ việc C nhận đủ.

### Bài 3. Bàn giao không phải tất toán

Ca `HO-SIM-C/v1` có tổng gốc 500.000 đồng, người bệnh chịu 200.000 và bảo hiểm dự kiến đối chiếu 300.000. Điều chỉnh giảm 80.000 thuộc phần người bệnh đã được phê duyệt. Người bệnh đã nộp 200.000, bảo hiểm chưa trả tiền, khoản hoàn chưa được thực hiện. I1–I3 đã nhận đủ; I3 chỉ là theo dõi viện phí. F1 thực hiện hoàn thuộc thu ngân A, có liên kết và thời hạn riêng, không chặn đóng theo phạm vi đã thống nhất.

- Xác định tổng thuần sau điều chỉnh, phần người bệnh, phần bảo hiểm và khoản còn phải hoàn.
- Phân biệt “đã phê duyệt hoàn”, “đã thực hiện hoàn” và “đã bàn giao việc theo dõi”.
- Viết một dòng hiển thị không khiến người nhận tưởng khoản phải hoàn đã thanh toán.
- Liệt kê ít nhất hai quyền không được suy ra từ việc B nhận I3.

**Đầu ra:** bảng đối soát nghĩa vụ và tiền thực nhận/thực chi, dòng hiển thị, hai giới hạn quyền; nêu liệu khoản hoàn đang mở có tự chặn đóng vòng bàn giao hay không.

### Bài 4. Thiết kế kiểm soát phiên bản và đóng phiếu

Gói `HO-SIM-D/v1` có D1 liên hệ lịch hẹn và D2 tiếp nhận theo dõi tài liệu kết quả; cả hai bắt buộc. A gửi 14:00, B xác nhận đến đúng hàng đợi 14:01. B17 nhận D1 hợp lệ lúc 14:03. Lúc 14:04, A phát hành gói `v2` chỉ đổi nguồn của D2 từ `RES-SIM-D/v1` sang `RES-SIM-D/v2`. Quy tắc đã phê duyệt cho phép giữ hiệu lực D1 khi không đổi và phải lưu đối chiếu. Chủ việc D2 vẫn ở A03. B17 xác nhận bản nguồn cũ cho D2 lúc 14:05; sau đó xác nhận đúng bản mới lúc 14:07. Hệ thống nhận lại chính sự kiện 14:07 lúc 14:08 do gửi lại. Không có sai lệch chặn đóng khác. Điều phối lưu bằng chứng, thông báo về A và đóng hợp lệ lúc 14:09. Hạn nhận là 14:05, không đặt lại khi đổi bản.

**Đầu ra:** thiết kế bảng diễn biến mức mục qua các mốc, ít nhất ba tiêu chí Given–When–Then kiểm tra bản cũ, kế thừa D1 và gửi lại; tính thời gian đến nơi, nhận đủ, đóng và độ trễ D2 so với hạn. Nêu bằng chứng ngăn xác nhận trùng chuyển chủ việc lần hai.

**Gợi ý phương pháp:** luôn lập bảng từng nghĩa vụ trước, xác định chủ việc và phiên bản hiệu lực, rồi mới tổng hợp trạng thái phiếu. Không bắt đầu bằng việc chọn một nhãn “hoàn thành” cho toàn bộ câu chuyện.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Bài 1

| Mốc | Kết luận |
|---|---|
| Gửi | 08:00 |
| Đến nơi | 08:01, dựa trên xác nhận đúng hàng đợi |
| Nhận trách nhiệm | I1 và I2 lúc 08:06; I3 chưa có; chưa có mốc nhận đủ |
| Hoàn thành bàn giao | Chưa có vì I3 bắt buộc chưa được nhận |

Lúc 08:03, A giữ I1–I3; người xem lúc 08:02 không có quyền nhận nên không thể hiển thị B đã nhận trách nhiệm. Lúc 08:06, người đủ vai trò B giữ I1–I2, A giữ I3. Để đóng, cần bổ sung tài liệu I3 đúng phiên bản và quyền, người hợp lệ xác nhận I3, kiểm tra các điều kiện còn lại rồi lưu sự kiện đóng/thông báo. Dùng thời điểm thực của các sự kiện mới; không sửa 08:01 thành thời điểm bàn giao xong vì nó chỉ chứng minh đến nơi.

### Bài 2

| Sự kiện | `occurredAt` | `recordedAt` | Phiên bản / đích | Xác minh và tác động |
|---|---|---|---|---|
| Phát hành | 13:00 | 13:00 | v1 / B | Đã ghi; A vẫn giữ công việc |
| Thay tuyến được phép | 13:07 | 13:07 | v2 / C | Đã ghi; lời mời nhận cũ cho B hết hiệu lực theo thay tuyến; A giữ đến khi C nhận |
| C nhận đủ | 13:09 | 13:09 | v2 / C | Hợp lệ; C nhận đúng phạm vi v2 |
| Phản hồi B đến muộn | 13:05 tự khai | 13:11 | v1 / B | Chờ đối soát; không tự đổi chủ việc C |

Phản hồi B vừa thuộc bản/tuyến cũ vừa chưa có bằng chứng ngoại tuyến được công nhận, nên không thay được xác nhận C. Vẫn giữ nó để xác minh liệu có sự kiện thực tế cần điều chỉnh lịch sử bằng kết luận có thẩm quyền hay không; không xóa bằng chứng bất lợi. Chưa có dữ kiện về sự kiện đóng, bằng chứng và thông báo nên không tự lấy 13:09 làm `closedAt`.

### Bài 3

| Thành phần | Giá trị / trạng thái |
|---|---|
| Tổng thuần | 500.000 − 80.000 = 420.000 đồng |
| Nghĩa vụ người bệnh sau điều chỉnh | 200.000 − 80.000 = 120.000 đồng |
| Phần bảo hiểm chờ đối chiếu | 300.000 đồng; thực nhận 0 |
| Tiền người bệnh đã nộp | 200.000 đồng |
| Khoản phải hoàn / đã hoàn | 80.000 đồng / 0 đồng |
| Tiền thực giữ trong ca trước hoàn | 200.000 đồng; không phải tổng thuần 420.000 |
| Chủ việc thực hiện hoàn | Thu ngân A qua F1; B chỉ theo dõi I3 |

“Đã phê duyệt” chứng minh có quyết định cho phép, chưa chứng minh tiền đã chi. “Đã thực hiện” cần chứng từ thực chi của quy trình hoàn; “đã bàn giao theo dõi” chỉ xác nhận ai tiếp tục theo dõi. Dòng phù hợp: **“Đã nhận theo dõi I3; A còn phải hoàn 80.000 đồng, chưa có bằng chứng hoàn; bảo hiểm 300.000 đồng đang chờ đối chiếu.”**

B nhận I3 không có nghĩa được thực hiện/phê duyệt hoàn, sửa phân bổ viện phí hoặc truy cập mọi nội dung hồ sơ. Khoản hoàn mở không tự chặn vòng bàn giao vì F1 được xác định ngoài phạm vi, có chủ việc và hạn riêng; các điều kiện đóng khác vẫn phải kiểm tra. Không lấy việc nhận đủ làm bằng chứng tất toán.

### Bài 4

| Mốc | D1 | D2 | Vòng bàn giao |
|---|---|---|---|
| 14:01 | A03, chưa nhận | A03, chưa nhận | Đã đến; 0/2 |
| 14:03 | B17 nhận hợp lệ | A03, chưa nhận | Nhận một phần; 1/2 |
| 14:04 | B17; lưu đối chiếu kế thừa sang gói v2 | A03; bắt buộc nguồn `RES-SIM-D/v2` | 1/2; thay bản không làm mất chủ việc D1 |
| 14:05 | Không đổi | A03; xác nhận nguồn cũ không hợp lệ | Chưa đóng; không tính đủ |
| 14:07 | Không đổi | B17 nhận bản mới hợp lệ | Nhận đủ 2/2; chờ công bố đóng |
| 14:08 | Không đổi | Không đổi | Sự kiện trùng không tăng số mục, không đổi thời điểm nhận |
| 14:09 | Không đổi | Không đổi | Đóng hợp lệ qua bằng chứng và thông báo riêng |

Ba tiêu chí mẫu:

1. **Given** D2 hiện yêu cầu nguồn v2, **When** xác nhận nguồn v1 đến 14:05, **Then** từ chối tác động nhận D2, giữ A03 và lưu lý do sai bản.
2. **Given** D1 không đổi và quy tắc kế thừa đã duyệt, **When** phát hành gói v2, **Then** giữ B17 và mốc nhận 14:03, kèm đối chiếu và bằng chứng phạm vi không đổi.
3. **Given** sự kiện nhận D2 14:07 đã được áp dụng, **When** nhận lại cùng mã lúc 14:08, **Then** giữ 2/2, không tạo chủ việc hoặc xác nhận mới.

Thời gian đến nơi: 1 phút; nhận đủ: 7 phút; hoàn thành bàn giao: 9 phút tính từ lần gửi đầu 14:00. D2 trễ hạn 2 phút (14:07 − 14:05), không trễ 3 phút vì 14:08 chỉ là truyền lại. Khóa nhận biết trùng bằng mã sự kiện kết hợp phiếu, phiên bản và mục, cùng dấu vết lần áp dụng đầu, giúp ngăn chuyển chủ việc lần hai.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao người bệnh đến địa điểm B chưa đủ để chứng minh đơn vị B đã nhận trách nhiệm vận hành?
2. `Communication.received` và `Task.status = received` của FHIR R4 có cùng nghĩa không?
3. Nếu nhân viên được sửa số điện thoại trên hồ sơ, có được thay `acceptedAt` theo thời gian sửa không? Vì sao?
4. Vì sao gửi lại một thông báo không được tự đặt lại hạn nhận lần đầu?
5. Sau khi phiếu đã đóng, đơn vị phát hành đính chính kết quả thì cần xử lý dấu vết bàn giao thế nào?
6. Khi hai hệ thống cùng báo trạng thái khác nhau cho một mục, tại sao không đơn giản chọn bản cập nhật cuối cùng?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Chưa đủ.** Đến địa điểm là bằng chứng hiện diện, còn nhận trách nhiệm cần người/đơn vị đúng vai trò xác nhận đúng mục, quyền và phiên bản. Hai loại sự kiện trả lời hai câu hỏi khác nhau.
2. **Không.** `Communication.received` là thời điểm thông tin đến đích; `Task.status = received` là bước bên thực hiện tiềm năng nhận quyền phụ trách để xem xét có thực hiện hay không. Cam kết thực hiện được diễn tả bằng `accepted`; không ánh xạ chỉ dựa trên chữ “nhận” trong nhãn giao diện.
3. **Không.** Cập nhật số điện thoại là sự kiện sửa dữ liệu nguồn, không phải một lần nhận nghĩa vụ mới. Ghi lịch sử sửa riêng, giữ bằng chứng và mốc nhận cũ để không làm sai tuổi tồn đọng hay lịch sử chủ việc.
4. **Vì gửi lại không phải nghĩa vụ mới.** Nếu đặt lại hạn mỗi lần nhắc, hồ sơ có thể chờ lâu nhưng vẫn được báo đúng hạn. Thay hạn hợp lệ phải qua quy tắc/phê duyệt, giữ hạn gốc và dấu vết điều chỉnh.
5. **Giữ gói và bằng chứng đã đóng.** Phát hành phiên bản kết quả mới, tạo nhiệm vụ thông báo/nhận cập nhật liên kết phiếu cũ cho đúng đầu mối được phép. Không sửa gói cũ khiến người xem tưởng đã nhận bản đính chính từ trước.
6. **Vì thời gian cập nhật không xác định thẩm quyền hay nội dung đúng.** Một bên có thể ghi truyền tin, bên kia ghi nhận việc, hoặc bản mới đến là phản hồi cũ. So khóa phiếu–phiên bản–mục, nguồn công bố có thẩm quyền và chứng cứ; giữ hai bản, chỉ định đầu mối đối soát và chặn tự đóng khi lệch ảnh hưởng điều kiện đóng.

</details>

## Checklist trước khi xuất bản

- [ ] Bốn mốc gửi, đến nơi, nhận trách nhiệm và hoàn thành có bằng chứng riêng; không dùng mốc đến để điền mốc đóng.
- [ ] Nơi nhận có cơ sở/đơn vị, hàng đợi, vai trò hiệu lực và người xác nhận truy vết được.
- [ ] Mỗi mục bắt buộc có chủ việc trước/sau nhận; nhận một phần không đổi chủ việc phần chưa nhận.
- [ ] Kiểm thử người chỉ có quyền xem không nhận được công việc; thông báo lỗi không lộ phần bị hạn chế.
- [ ] Mỗi xác nhận gắn phiên bản phiếu và nguồn; thay bản có bảng ảnh hưởng và bằng chứng kế thừa hoặc nhận lại.
- [ ] Phản hồi muộn giữ `occurredAt`, `recordedAt`, tuyến cũ/mới và trạng thái đối soát; không âm thầm ghi đè chủ việc mới.
- [ ] Gửi lại cùng sự kiện chỉ áp dụng một lần; số mục nhận và mốc nhận không tăng vì truyền lại.
- [ ] Các mục ngoài phạm vi chuyển có chủ việc, thời hạn và hồ sơ liên kết; không tự biến chúng thành đã hoàn thành.
- [ ] Tiền giả lập phân biệt tổng thuần, phải hoàn, đã hoàn, bảo hiểm chờ đối chiếu và tiền thực nhận; I3 không cấp quyền thực hiện F1.
- [ ] Đóng phiếu kiểm tra đủ bằng chứng và cơ chế thông báo đã thống nhất; lỗi thông báo được phân biệt với chưa lưu đóng.
- [ ] Các chỉ số dùng lần gửi đầu, hạn và sự kiện hợp lệ; không lùi thời gian, đặt lại hạn hay gộp phiếu hủy vào hoàn thành.
- [ ] Ví dụ không chứa dữ liệu thật hoặc chỉ dẫn chuyên môn; hồ sơ, lịch hẹn, lượt khám, yêu cầu dịch vụ và kết quả không bị gộp thành một đối tượng.

## Ghi nhớ

Chỉ hoàn thành bàn giao khi đúng nơi nhận đã nhận đúng phạm vi, trên đúng bằng chứng và phiên bản, các phần chưa chuyển vẫn có chủ việc, và vòng xác nhận đã được đóng theo quy tắc thống nhất. “Đã gửi” không thay thế được bất kỳ điều kiện nào trong số đó.

## Tài liệu tham khảo

Các nguồn dưới đây đã được mở để đối chiếu khái niệm. Bài sử dụng FHIR R4 ở các đường dẫn phiên bản cố định để nhất quán thuật ngữ, không tuyên bố R4 là phiên bản mới nhất. Quy tắc thời hạn, mã sự kiện, danh sách điều kiện đóng, số tiền và mô hình chủ việc của tình huống là thiết kế giả lập; cơ sở phải xác định chính sách thực tế và phạm vi tích hợp trước khi áp dụng.

1. [AHRQ — TeamSTEPPS: Tool: Handoff](https://www.ahrq.gov/teamstepps-program/curriculum/communication/tools/handoff.html): căn cứ về xác nhận, làm rõ thông tin và chuyển trách nhiệm; không sao chép ví dụ chuyên môn của nguồn.
2. [HL7 FHIR R4 — Communication, Detailed Descriptions](https://hl7.org/fhir/R4/communication-definitions.html): phân biệt gửi, đến đích và người nhận; không dùng làm bằng chứng cam kết nhận việc.
3. [HL7 FHIR R4 — TaskStatus](https://hl7.org/fhir/R4/codesystem-task-status.html): đối chiếu nghĩa trạng thái công việc, đặc biệt `received` và `accepted`.
4. [HL7 FHIR R4 — Task, Detailed Descriptions](https://hl7.org/fhir/R4/task-definitions.html): đối chiếu chủ thể thực hiện, nhiệm vụ con và sắc thái trạng thái nghiệp vụ.
5. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): phân biệt nhật ký bảo mật với chứng cứ nhận trách nhiệm vận hành.

