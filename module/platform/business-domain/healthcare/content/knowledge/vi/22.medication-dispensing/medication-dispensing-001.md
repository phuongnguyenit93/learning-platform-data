# Nhận đơn vào hàng đợi cấp phát và xác nhận quầy phụ trách

> **Trọng tâm:** Phân tích việc ghi nhận một mục việc hành chính và xác nhận đúng một quầy chịu trách nhiệm về mục việc đó. **Nguyên tắc cốt lõi:** Chỉ công nhận chủ sở hữu sau khi đã lưu xác nhận hợp lệ, còn trước đó điều phối vẫn phải theo dõi. Bài học chỉ dùng phong bì dữ liệu giả lập, không chứa nội dung chuyên môn. Xác nhận quầy phụ trách không có nghĩa là đơn đã được thẩm định, được phép thực hiện hay đã cấp phát.

## Mục tiêu học tập

- Phân biệt được thông báo đã ghi nhận, mục việc đã được đề xuất quầy và quầy đã xác nhận trách nhiệm.
- Xác định khóa chống tạo trùng mà không gộp nhầm các mục việc chỉ vì cùng hồ sơ hoặc cùng lượt khám.
- Mô tả được điều kiện xác nhận, xử lý hai quầy cùng xác nhận và từ chối xác nhận cũ.
- Xác định quyền xem metadata, quyền điều phối, nhật ký cần lưu và điểm chuyển ngoại lệ.
- Kiểm chứng được rằng thay đổi hàng đợi không tự thay đổi hồ sơ người bệnh, lịch hẹn, kết quả hoặc nghĩa vụ viện phí.

## 1. Bối cảnh và phạm vi

Trong chương Cấp phát thuốc thuộc BUSINESS_DOMAIN_HEALTHCARE, cụm từ “nhận đơn” ở bài này được giới hạn thành **nhận thông báo công việc hành chính có mã tham chiếu bất khả kiến**. Người học không tiếp nhận đơn thật, không mở nội dung chuyên môn, không đánh giá đơn và không thực hiện thao tác cấp phát. Phần nội dung chuyên môn luôn được niêm phong ngoài mô hình. Các mã bắt đầu bằng `SIM-` đều là dữ liệu học tập không gắn với người thật.

Phạm vi phân tích bắt đầu khi hệ thống nguồn gửi một phong bì metadata giả lập và kết thúc khi hàng đợi lưu được xác nhận quầy phụ trách, hoặc lưu một ngoại lệ có người theo dõi. Không trình bày thuốc, liều dùng, cách sử dụng, quyết định điều trị, kiểm tra tính hợp lệ chuyên môn hay thủ tục thực hiện đơn. Bài cũng không xây dựng chức năng lấy đơn từ bất kỳ nguồn thực tế nào.

Các khái niệm BA nền tảng được xem là đã có ở BUSINESS_ANALYSIS. Nội dung dưới đây tập trung vào ngữ nghĩa và ranh giới vận hành trong cơ sở y tế.

## 2. Đừng biến một hàng đợi thành nhiều nguồn sự thật

Một hàng trên màn hình không đại diện cho toàn bộ hành trình người bệnh. Cần tách rõ các đối tượng sau:

| Đối tượng | Ý nghĩa trong tình huống giả lập | Điều không được suy ra |
|---|---|---|
| Hồ sơ người bệnh `SIM-P-101` | Định danh hành chính được tham chiếu có kiểm soát | Không có nghĩa mọi mục việc của hồ sơ là một mục việc duy nhất |
| Lịch hẹn `SIM-A-201` | Một lần đặt chỗ theo lịch | Không tự tạo lượt khám hoặc mục việc hàng đợi khi phát hiện bản đặt trùng |
| Lượt khám `SIM-V-301` | Một lần tương tác vận hành đã được hệ thống nguồn định danh | Không thay cho mã lịch hẹn hoặc mã yêu cầu |
| Yêu cầu nguồn `SIM-R-401` | Mã tham chiếu bất khả kiến đến đối tượng ngoài phạm vi bài | Không cho phép hàng đợi mở hoặc đánh giá nội dung được tham chiếu |
| Mục việc `SIM-Q-501` | Đơn vị được xếp hàng và phân công quầy | Không chứng minh đã thực hiện dịch vụ hay có kết quả |
| Kết quả `SIM-RES-601@v1` | Tham chiếu phiên bản của một kết quả ở phân hệ khác | Không được sửa kết quả khi thay đổi quầy phụ trách |
| Hồ sơ viện phí `SIM-F-701` | Tham chiếu đối chiếu tài chính độc lập | Không có nghĩa đã thu đủ hoặc bên bảo hiểm đã chấp nhận thanh toán |

Một yêu cầu nguồn có thể có nhiều sự kiện metadata theo thời gian nhưng không vì thế sinh nhiều mục việc đang hoạt động. Ngược lại, hai yêu cầu nguồn khác nhau trong cùng lượt khám không được gộp bằng điều kiện “cùng người, cùng ngày”.

HL7 FHIR R4 mô tả `Task` như đối tượng theo dõi công việc, trạng thái và trách nhiệm, tách khỏi chi tiết của đối tượng mà công việc tham chiếu. Đây là cơ sở tham khảo cho cách tách hàng đợi khỏi nội dung chuyên môn. Bảng trạng thái và mã `SIM-` trong bài là thiết kế học tập, không phải một hồ sơ triển khai FHIR. [HL7 FHIR R4: Task](https://hl7.org/fhir/R4/task.html).

## 3. Hai xác nhận khác nhau

### 3.1. Xác nhận hệ thống đã ghi nhận

`RECORDED_ACK` chỉ có nghĩa hệ thống hàng đợi đã lưu bền vững metadata hoặc đã tìm thấy bản ghi tương ứng của lần gửi trước. Nó trả về cùng một `queueItemId` khi một sự kiện được gửi lại đúng nghĩa.

Không trả xác nhận thành công chỉ vì máy chủ đã nhận được gói tin vào bộ nhớ. Nếu lưu không thành công, bên gửi chưa có bằng chứng rằng mục việc tồn tại. Khi hết thời gian chờ, bên gửi lại phong bì mô phỏng với cùng mã sự kiện; hệ thống không dựa vào số lần gửi để tạo mục việc mới.

### 3.2. Xác nhận quầy nhận trách nhiệm

`OWNER_ACK` là việc một tài khoản có quyền đại diện cho quầy xác nhận nhận **trách nhiệm hành chính đối với mục việc đang hiển thị**. Hệ thống chỉ công nhận sau khi lưu thành công quầy, người xác nhận, phiên phân công và thời điểm máy chủ.

`OWNER_ACK` không phải là:

- Phê duyệt hoặc xác thực nội dung của yêu cầu nguồn.
- Xác nhận đã có đủ điều kiện chuyên môn, vật tư hay tài chính.
- Bằng chứng đã giao bất kỳ sản phẩm hoặc dịch vụ nào.
- Quyền mở nội dung chuyên môn hoặc quyền sửa khoản phải thu.

Màn hình có thể hiển thị “Quầy SIM-C01 đã nhận trách nhiệm hàng đợi”, không hiển thị “Đơn hợp lệ” hay “Đã cấp phát”.

## 4. Phong bì metadata tối thiểu

Bảng này là hợp đồng dữ liệu học tập. Tất cả trường đều giả lập; không có nội dung đơn, tệp đính kèm chuyên môn hoặc đường dẫn cho phép truy xuất nội dung đó.

| Trường | Ví dụ | Mục đích |
|---|---|---|
| `facilityId` | `SIM-FAC-01` | Giới hạn cơ sở được quyền xử lý |
| `sourceSystemId` | `SIM-SOURCE-A` | Phân biệt nguồn phát metadata |
| `sourceEventId` | `SIM-EVT-001` | Chống xử lý lại cùng sự kiện |
| `sourceSequence` | `1` | Thứ tự phiên bản metadata do nguồn giả lập cấp |
| `opaqueRequestRef` | `SIM-R-401` | Định danh yêu cầu, không có thao tác mở nội dung |
| `patientRef` | `SIM-P-101` | Tham chiếu hành chính hạn chế truy cập |
| `encounterRef` | `SIM-V-301` | Phân biệt lượt khám; không dùng lịch hẹn thay thế |
| `queueItemId` | `SIM-Q-501` | Mã mục việc do hàng đợi cấp |
| `queueState` | `WAITING` | Trạng thái phân công hành chính |
| `proposedCounterId` | `SIM-C01` | Quầy được đề xuất, chưa phải quầy sở hữu |
| `ownerCounterId` | Chưa có | Quầy đã được xác nhận sau `OWNER_ACK` |
| `assignmentVersion` | `1` | Phiên phân công, dùng loại xác nhận đã cũ |
| `recordVersion` | `1` | Phiên bản bản ghi để tránh cập nhật đè nhau |
| `receivedAt`, `offeredAt`, `ackAt` | Thời điểm do hệ thống lưu | Đo thời gian chờ và dựng lại diễn biến |
| `reasonCode`, `correlationId` | `SIM-ROUTE-01`, `SIM-COR-501` | Giải thích điều phối và đối chiếu nhật ký |
| `sealedPayload` | `NOT_AVAILABLE_IN_TRAINING` | Khẳng định không có nội dung chuyên môn trong bài |

Không đưa họ tên, số điện thoại, thông tin định danh thực, tên thuốc, số lượng, liều hoặc ảnh đơn vào phong bì, màn hình hàng đợi, thông báo hay nhật ký. Mã thay thế vẫn có thể liên kết đến dữ liệu cá nhân trong hệ thống thật, nên không được coi metadata là dữ liệu công khai.

Các trường tài chính chỉ xuất hiện ở màn hình đối chiếu được cấp quyền riêng; hàng đợi chỉ có thể giữ `financialCaseRef` và cờ hành chính do chính sách giả lập quy định. Một cờ tài chính không thay cho số liệu chi tiết và không xác lập quyền lợi bảo hiểm.

## 5. Trạng thái và các bất biến nghiệp vụ

### 5.1. Trạng thái phân công của bài

| Trạng thái | Ý nghĩa | Chủ thể chịu trách nhiệm theo dõi |
|---|---|---|
| `WAITING` | Metadata đã được lưu, chưa có đề xuất quầy còn hiệu lực | Nhóm điều phối |
| `OFFERED` | Đã đề xuất một quầy, đang chờ `OWNER_ACK` | Nhóm điều phối; quầy được đề xuất chưa phải chủ sở hữu |
| `OWNED` | Đã lưu `OWNER_ACK` hợp lệ cho một quầy | Quầy đã nhận trách nhiệm |
| `HOLD` | Đang chờ giải quyết xung đột hành chính hoặc thông tin tham chiếu | Chủ thể được chỉ định trong bản ghi ngoại lệ |
| `CANCELLED` | Mục việc hành chính đã đóng theo sự kiện được phép | Không còn quầy sở hữu hoạt động; vẫn có trách nhiệm đối chiếu các việc phụ |

`HOLD` phải có lý do, người/nhóm theo dõi và mốc xem lại. Nếu chuyển sang `HOLD` từ `OWNED`, bài giả lập giữ quầy đang sở hữu để tránh bỏ trách nhiệm, nhưng không cho phát sinh hành động phân công tiếp theo ngoài xử lý ngoại lệ được phép. Nếu chuyển từ `WAITING` hoặc `OFFERED`, chủ thể theo dõi là nhóm điều phối. Chỉ quay lại trạng thái phù hợp sau khi có sự kiện giải quyết và lưu vết.

Trong bài, không có trạng thái `DISPENSED` hoặc suy luận tương đương. Đạt `OWNED` là điểm kết thúc luồng thành công đang học.

### 5.2. Bất biến phải giữ

1. Một mục việc có tối đa một `ownerCounterId` đang có hiệu lực, kể cả khi hai màn hình cùng xác nhận.
2. Mọi mục việc chưa đóng luôn có quầy sở hữu hoặc nhóm theo dõi ngoại lệ/điều phối, không rơi vào khoảng trống trách nhiệm.
3. `proposedCounterId` khác về ý nghĩa với `ownerCounterId`; không điền sẵn chủ sở hữu khi mới đề xuất.
4. Mọi xác nhận tạo thay đổi phải khớp `queueItemId`, quầy được đề xuất, `assignmentVersion` và phiên bản bản ghi còn hiệu lực. Trường hợp trả lại kết quả của ACK đã lưu được đối chiếu riêng với thao tác gốc sau khi kiểm tra quyền hiện tại, không áp lại thay đổi.
5. Việc xác nhận và việc ghi nhật ký kết quả thuộc cùng một thay đổi nghiệp vụ; không hiển thị thành công trước khi lưu xong.
6. Sự kiện gửi lại không tạo thêm mục việc; sự kiện cũ không khôi phục mục việc đã hủy.
7. Thay đổi chủ sở hữu không sửa định danh nguồn, nội dung niêm phong hoặc sổ tài chính.
8. Quyền nhận trách nhiệm hàng đợi không cấp thêm quyền đọc nội dung chuyên môn.

## 6. Luồng nhận và xác nhận quầy

```mermaid
flowchart TD
    A["Phong bì metadata giả lập"] --> B{"Đúng phạm vi và cấu trúc metadata?"}
    B -->|Không| X["Phản hồi lỗi hành chính có mã theo dõi"]
    B -->|Có| C{"Sự kiện đã được lưu?"}
    C -->|Có, metadata tương ứng| D["Trả lại mã mục việc đã có"]
    C -->|Có, metadata xung đột| H["HOLD và nhóm điều phối theo dõi"]
    C -->|Chưa| E["Liên kết mục việc hoặc tạo đúng một mục việc"]
    E --> F["RECORDED_ACK sau khi lưu"]
    F --> G{"Có quầy phù hợp theo chính sách hành chính?"}
    G -->|Chưa| W["WAITING và điều phối theo dõi"]
    G -->|Có| I["OFFERED với phiên phân công"]
    I --> J{"OWNER_ACK còn hiệu lực và có quyền?"}
    J -->|Không| K["Giữ trạng thái đúng và ghi lý do"]
    J -->|Có| L["Lưu nguyên tử một owner và nhật ký"]
    L --> M["OWNED: kết thúc phạm vi bài"]
```

### Bước 1: Ghi nhận metadata, không mở nội dung

Kiểm tra cấu trúc của phong bì hành chính: mã nguồn, mã sự kiện, mã cơ sở, tham chiếu giả lập và thứ tự phiên bản. Đây không phải kiểm tra đơn hoặc đánh giá yêu cầu chuyên môn. Thiếu trường hành chính bắt buộc thì trả lỗi rõ ràng; không bổ sung bằng cách đoán từ tên người bệnh hay từ lịch hẹn.

Nếu cùng `sourceEventId` nhưng metadata khác lần đã lưu, không coi là một lần gửi lại bình thường. Tạo ngoại lệ liên kết đến mục việc gốc nếu đã có, giữ nguyên bằng chứng và không dùng bản mới để ghi đè. Trạng thái `HOLD` được áp dụng theo phạm vi xung đột hành chính; không lấy xung đột này làm kết luận về nội dung niêm phong.

### Bước 2: Chống trùng ở hai lớp

- **Lớp sự kiện:** khóa gồm `facilityId + sourceSystemId + sourceEventId`.
- **Lớp mục việc:** trong mô hình một mục việc cho một yêu cầu nguồn của bài, khóa gồm `facilityId + sourceSystemId + opaqueRequestRef`.

`sourceSequence` không nằm trong khóa mục việc. Một phiên bản metadata mới của cùng yêu cầu không tự tạo mục việc mới. Hệ thống so thứ tự phiên bản để không áp sự kiện cũ đè lên trạng thái mới; nguồn thiếu quy tắc thứ tự thì chuyển ngoại lệ thay vì tự suy đoán.

Khóa mục việc phải phân biệt đúng loại công việc nếu triển khai sau này có nhiều công việc khác nhau cho cùng yêu cầu. Bài này chỉ có một loại công việc hành chính đã nêu, không thiết kế chuỗi thực hiện đơn. Không dùng `patientRef + ngày` hoặc `encounterRef` làm khóa duy nhất.

### Bước 3: Đề xuất quầy theo metadata vận hành

Chính sách giả lập chỉ xét cơ sở, mã nhóm hàng đợi hành chính, quầy đang mở ca, quyền tiếp nhận mục việc của quầy và lượng mục việc đang chờ. Không dùng tên thuốc, nội dung đơn, chẩn đoán hoặc đánh giá người bệnh làm tiêu chí.

Trong bài, nếu nhiều quầy cùng phù hợp, nhóm điều phối dùng quy tắc giả lập đã công bố: chọn quầy có ít mục việc `OWNED` hơn, hòa thì theo mã quầy. Mỗi lần thay đề xuất tăng `assignmentVersion`. Không xem quy tắc minh họa này là quy định chung cho cơ sở y tế.

### Bước 4: Quầy xác nhận trách nhiệm

Trước khi ghi nhận, hệ thống kiểm tra quyền hiện tại của tài khoản, đúng cơ sở, đúng quầy, đúng phiên phân công, trạng thái còn cho phép và chưa bị hủy/tạm giữ. Quyền không chỉ được kiểm tra lúc tải màn hình; cần kiểm tra lại khi xác nhận để xử lý trường hợp đã đổi ca hoặc thu hồi quyền.

Nếu đủ điều kiện, lưu cùng một lần thay đổi: `queueState = OWNED`, `ownerCounterId`, người xác nhận, `ackAt`, phiên bản mới và sự kiện nhật ký. Đóng đề xuất đã được chấp nhận, để `proposedCounterId` rỗng nhưng giữ `assignmentVersion` đã xác nhận cùng lịch sử đề xuất. Sau đó mới trả kết quả thành công. Một xác nhận gửi lại sau khi phản hồi bị thất lạc phải trả lại kết quả đã lưu nếu khớp cùng phiên và cùng quầy, không tạo thêm lượt nhận.

### Bước 5: Giải quyết không phản hồi, từ chối hoặc tranh chấp

Giả sử mốc nhắc việc là 60 giây trong bài mô phỏng. Đây là ngưỡng quản lý hàng đợi học tập, không phải ngưỡng y khoa hoặc cam kết dùng cho hệ thống thật.

- Chưa có chủ sở hữu và quầy không phản hồi: điều phối kết thúc đề xuất cũ, tăng phiên, đưa về `WAITING` hoặc đề xuất quầy khác.
- Quầy từ chối vì sai phạm vi hành chính: lưu mã lý do; nhóm điều phối vẫn chịu trách nhiệm cho đến khi có quầy nhận.
- Hai quầy cùng xác nhận: chỉ thay đổi khớp phiên bản đang có mới thành công; phía còn lại đọc lại trạng thái, không hiện hai chủ sở hữu.
- Đã `OWNED` mà quầy mất kết nối: không tự xóa chủ sở hữu chỉ vì mất tín hiệu. Điều phối xử lý theo quy tắc bàn giao hành chính có lưu vết.
- Đổi quầy đã sở hữu: ghi một đề xuất chuyển riêng trong khi quầy cũ vẫn chịu trách nhiệm. Chỉ khi quầy mới xác nhận đúng phiên thì thay chủ sở hữu trong một giao dịch và đóng đề xuất chuyển. Thất bại hoặc hết hạn chuyển thì giữ quầy cũ. Không tạo bản sao mục việc để “chia đôi” trách nhiệm.

## 7. Ví dụ hoàn chỉnh: một mục việc, hai lần gửi, một quầy nhận

### 7.1. Dữ kiện độc lập

Cơ sở giả lập `SIM-FAC-01` có hai quầy `SIM-C01` và `SIM-C02`, cùng thuộc nhóm hàng đợi hành chính `SIM-G01`. Nhóm điều phối là `SIM-COORD-01`.

Phong bì nguồn có `SIM-EVT-001`, `SIM-R-401`, `SIM-P-101`, `SIM-V-301`, `sourceSequence = 1`. Phần nội dung chuyên môn không tồn tại trong dữ liệu bài tập và không được yêu cầu bổ sung. Chính sách hiện tại đề xuất quầy `SIM-C01`.

| Mốc tương đối | Sự kiện giả lập | Kết quả cần lưu |
|---|---|---|
| T+0 | Nhận metadata lần đầu | Tạo `SIM-Q-501`, `WAITING`, rồi trả `RECORDED_ACK` |
| T+1 giây | Đề xuất `SIM-C01` | `OFFERED`, `assignmentVersion = 1`, chưa có owner |
| T+3 giây | Cùng `SIM-EVT-001` được gửi lại | Trả lại `SIM-Q-501`; tổng số mục việc vẫn là 1 |
| T+61 giây | Đề xuất 1 hết hạn; điều phối đề xuất `SIM-C02` | `OFFERED`, `assignmentVersion = 2`, chưa có owner |
| T+62 giây | `SIM-C01` xác nhận bằng phiên 1 | Từ chối xác nhận cũ; không đổi quầy được đề xuất |
| T+63 giây | `SIM-C02` xác nhận phiên 2 với phiên bản bản ghi hiện tại | `OWNED`, owner duy nhất là `SIM-C02`, lưu người xác nhận |
| T+64 giây | `SIM-C02` gửi lại cùng xác nhận do mất phản hồi | Trả kết quả đã lưu, không tăng số lần nhận thành công |

Thứ tự thời gian ở đây chỉ phục vụ mô phỏng hệ thống. Khi đọc nhật ký, dùng phiên bản bản ghi và thứ tự sự kiện đã lưu để giải quyết tranh chấp, không chỉ so giờ hiển thị từ hai máy trạm.

### 7.2. Các quyết định thiết kế cần bảo vệ

- Tạo mục việc và xác nhận lưu metadata là một ranh giới; xác nhận chủ sở hữu là ranh giới khác. Tách hai ranh giới giúp nhận diện mục việc đã tồn tại nhưng vẫn chưa có quầy nhận trách nhiệm.
- Mã sự kiện chống lặp thông báo; mã yêu cầu nguồn chống lặp mục việc khi nguồn có nhiều sự kiện. Hai lớp khóa ngăn tạo hàng trùng mà vẫn giữ được lịch sử cập nhật nguồn.
- Quầy đề xuất chưa chịu trách nhiệm như quầy đã nhận; nhóm điều phối không được “buông” mục việc trong khoảng chờ. Nhờ vậy, hết hạn đề xuất không làm mục việc mất người theo dõi.
- Phiên phân công 2 vô hiệu hóa xác nhận của phiên 1, kể cả màn hình cũ còn mở. Kiểm tra phiên tại thời điểm lưu ngăn màn hình chậm giành lại trách nhiệm đã được điều phối sang quầy khác.
- Thành công được quyết định ở bản ghi trung tâm, không ở màu xanh của nút trên từng màn hình. Lưu owner và nhật ký cùng lần thay đổi cho phép truy lại bằng chứng ngay cả khi phản hồi bị mất.

### 7.3. Tiêu chí nghiệm thu

1. Sau hai lần gửi `SIM-EVT-001`, tìm được đúng một `SIM-Q-501` và đủ dấu vết hai lần nhận thông báo.
2. Trước T+63, `ownerCounterId` rỗng; trách nhiệm theo dõi thuộc nhóm điều phối.
3. Xác nhận phiên 1 bị từ chối với lý do “Phiên phân công đã thay đổi”; nhật ký không chứa dữ liệu chuyên môn.
4. Sau T+63, truy vấn từ mọi màn hình được cấp quyền đều thấy cùng owner `SIM-C02`.
5. Lần gửi lại xác nhận không làm phát sinh bản ghi sở hữu mới hoặc một lần thực hiện dịch vụ giả định.
6. Không trường nào về hồ sơ, kết quả, viện phí hoặc nội dung niêm phong bị thay đổi do xác nhận quầy.

### 7.4. Sản phẩm đầu ra để đối chiếu

Bảng dưới là bản đặc tả kết quả sau T+64, không phải hướng dẫn thao tác trên hệ thống thật. Riêng ca này quy ước `recordVersion` khởi đầu bằng 1 khi tạo mục việc và tăng một lần cho mỗi thay đổi bản ghi thành công: đề xuất lần đầu, thay đề xuất và nhận owner. Gửi lại hoặc xác nhận bị từ chối chỉ thêm bằng chứng nhật ký, không tăng phiên bản mục việc.

| Thuộc tính đầu ra | Giá trị phải thấy | Căn cứ nghiệm thu |
|---|---|---|
| Số mục việc theo khóa yêu cầu nguồn | `1` | Hai lần nhận `SIM-EVT-001` liên kết cùng `SIM-Q-501` |
| `queueItemId`, `opaqueRequestRef` | `SIM-Q-501`, `SIM-R-401` | Không thay định danh vì đề xuất hết hạn |
| `queueState`, `ownerCounterId` | `OWNED`, `SIM-C02` | Xác nhận hợp lệ tại T+63 đã được lưu |
| `proposedCounterId` | Rỗng | Đề xuất phiên 2 đã được chấp nhận và đóng; lịch sử vẫn giữ quầy được đề xuất |
| `assignmentVersion`, `recordVersion` | `2`, `4` | T+62 không thay bản ghi; T+64 chỉ trả lại kết quả đã lưu |
| Người xác nhận và `ackAt` | Tài khoản giả lập có quyền đại diện `SIM-C02`, thời điểm máy chủ tại T+63 | Không thay bằng người gửi lại hoặc giờ ở máy trạm |
| Bằng chứng tiếp nhận nguồn | Hai lần nhận, một sự kiện nguồn duy nhất | Không nhầm số lần nhận thông báo với số mục việc |
| Bằng chứng xác nhận | Một lần nhận owner thành công; một lần từ chối phiên cũ; một lần trả lại kết quả | Không đếm lần trả lại là một lần nhận trách nhiệm mới |
| Nội dung chuyên môn và tài chính | Không được đọc hoặc thay đổi | Không có thông tin về việc thực hiện đơn hoặc thanh toán |

Quy tắc trả lại kết quả phải kiểm tra quyền hiện tại của người gửi trước khi tiết lộ metadata đã lưu. Một tài khoản bị thu hồi quyền không được nhận lại nội dung chỉ vì biết mã xác nhận cũ. Lần gửi lại của tài khoản vẫn có quyền, khớp cùng thao tác đã lưu, có thể trả kết quả cũ mà không áp lại điều kiện chuyển trạng thái `OFFERED` sang `OWNED`; nếu kiểm tra như một thao tác mới thì sẽ từ chối sai lần gửi lại hợp lệ.

## 8. Ngoại lệ liên phân hệ: chỉ tham chiếu, không làm thay

Các nhánh sau là kiểm chứng độc lập, không cộng số liệu và không xem là những bước bắt buộc của một mục việc.

### 8.1. Đặt trùng lịch hẹn

Hai lịch giả lập `SIM-A-211` và `SIM-A-212` bị đánh dấu nghi trùng. Hàng đợi không tự tạo thêm mục việc chỉ vì thấy hai lịch và cũng không tự hủy một lịch. Bộ phận quản lý lịch xử lý theo quyền được cấp. Đối với hàng đợi, phải dựa vào mã yêu cầu nguồn và lượt khám liên quan, không dựa vào số lịch hẹn hoặc họ tên.

Nếu nhận hai yêu cầu nguồn khác nhau nhưng có cờ liên hệ nghi trùng do nguồn cung cấp, giữ nguyên hai định danh, chuyển kiểm tra hành chính có trách nhiệm theo dõi; không tự gộp yêu cầu bằng suy đoán.

### 8.2. Gộp hồ sơ trùng

Hệ thống quản lý định danh báo `SIM-P-OLD` có thể trùng `SIM-P-NEW`. Chưa có quyết định con người phê duyệt thì hàng đợi không tự thay định danh hoặc chuyển quyền xem. Sau phê duyệt, lưu tham chiếu quyết định gộp và ánh xạ định danh hiện hành; giữ định danh gốc trong lịch sử sự kiện để đối chiếu.

Mục việc không đổi mã và không có thêm owner chỉ vì đổi tham chiếu hồ sơ. Quyền truy cập được kiểm tra lại theo định danh hiện hành; việc gộp hồ sơ không phải lý do mặc nhiên mở rộng quyền.

### 8.3. Hủy yêu cầu đã có khoản thu

Một sự kiện hủy hành chính được phép có thể đóng mục việc `SIM-Q-502`; hệ thống lưu người thực hiện, căn cứ, phiên bản và chặn xác nhận đến muộn. Nếu thông tin phân hệ khác chưa rõ, chuyển ngoại lệ có người theo dõi thay vì suy ra được hoàn tiền từ trạng thái hàng đợi.

Ví dụ tài chính độc lập của `SIM-F-702`:

| Nội dung giả lập trước đối chiếu hủy | Số tiền VND |
|---|---:|
| Tổng giá trị đang phân bổ | 100.000 |
| Phần người bệnh được phân bổ chịu | 40.000 |
| Phần bên bảo hiểm được phân bổ chịu | 60.000 |
| Đã thu từ người bệnh | 40.000 |
| Đã nhận từ bên bảo hiểm | 0 |
| Phần bảo hiểm còn theo dõi phải thu | 60.000 |

`40.000 + 60.000 = 100.000`; tiền đã nhận là `40.000`, không phải `100.000`. Đây là số liệu giả lập đang theo dõi, không phải quyết định quyền lợi bảo hiểm. Việc đóng hàng đợi không tự ghi nhận hoàn `40.000`, không tự xóa khoản `60.000` và không xác nhận bên bảo hiểm đã thanh toán. Phân hệ tài chính phải xử lý điều chỉnh và hoàn tiền theo thẩm quyền riêng, có bằng chứng riêng; hàng đợi chỉ giữ mã hồ sơ đối chiếu và trạng thái chờ xử lý.

### 8.4. Điều chỉnh kết quả có lưu vết

Thông báo metadata cho biết `SIM-RES-602@v2` thay thế `@v1`. Hàng đợi không xem nội dung, không sửa hoặc xóa `@v1`, không tự suy ra phải tạo mục việc mới. Nếu chính sách hành chính giả lập yêu cầu rà lại tham chiếu, tạo `HOLD` kèm người phụ trách và mã sự kiện; việc xử lý nội dung và quyết định chuyên môn nằm hoàn toàn ngoài bài.

Trong nhật ký, giữ tham chiếu phiên bản trước và sau của metadata, người cập nhật và căn cứ. Không sao chép nội dung kết quả vào lý do tạm giữ.

## 9. Quyền truy cập và bằng chứng vận hành

| Vai trò giả lập | Được phép | Không được phép trong bài |
|---|---|---|
| Tài khoản hệ thống nguồn | Gửi metadata trong đúng cơ sở và nhận kết quả ghi nhận | Chọn owner bằng cách sửa trực tiếp dữ liệu hàng đợi |
| Nhóm điều phối | Xem metadata cần thiết, đề xuất quầy, theo dõi ngoại lệ và bàn giao có lưu vết | Mở nội dung niêm phong, tự kết luận quyền lợi bảo hiểm |
| Tài khoản đại diện quầy | Xem phần hàng đợi được cấp quyền, xác nhận hoặc từ chối đề xuất phù hợp | Nhận thay quầy khác hoặc dùng lại phiên phân công cũ |
| Bộ phận tài chính | Xem hồ sơ tài chính được phân quyền, đối chiếu khoản phân bổ và khoản thu | Coi `OWNED` là bằng chứng thực hiện dịch vụ hoặc tự sửa owner |
| Người kiểm tra nhật ký | Xem lịch sử metadata theo phạm vi được cấp | Sửa lịch sử, đọc nội dung chuyên môn chỉ nhờ có quyền xem log |

Nhật ký tối thiểu lưu: mã sự kiện, mã mục việc, chủ thể thực hiện, phạm vi cơ sở/quầy, hành động, trạng thái trước/sau, owner trước/sau, phiên phân công, phiên bản bản ghi, thời điểm máy chủ, mã lý do và mã liên kết ngoại lệ. Ghi cả những xác nhận bị từ chối, nhưng không ghi thông tin bí mật hoặc nội dung niêm phong trong thông báo lỗi.

Có thể xây báo cáo tồn đọng từ metadata: số mục việc `WAITING`, số đề xuất hết hạn, thời gian từ ghi nhận đến xác nhận owner, số xác nhận cũ bị từ chối và số ngoại lệ chưa có người theo dõi. Chỉ số cuối phải bằng 0 theo bất biến trách nhiệm của mô hình. Không diễn giải các chỉ số này thành chất lượng điều trị hoặc tình trạng người bệnh.

FHIR không tự cung cấp một hệ thống bảo mật hoàn chỉnh; tài liệu bảo mật của HL7 tách xác thực, kiểm soát quyền và nhật ký. Do đó, dùng tên đối tượng theo chuẩn không thay cho việc thiết kế quyền cụ thể, kể cả khi chỉ lưu metadata. [HL7 FHIR R4: Security](https://hl7.org/fhir/R4/security.html).

HL7 FHIR R4 `AuditEvent` là nguồn đối chiếu cho dấu vết an ninh, bao gồm quyết định kiểm soát quyền. Phân biệt số bản ghi nhật ký với số hành động nghiệp vụ thành công: nhiều thành phần có thể ghi dấu cùng một sự kiện, nhưng không vì thế có nhiều lần nhận owner. Quyền xem dấu vết cũng cần giới hạn; không sửa hoặc xóa lịch sử để làm khớp màn hình hiện tại. Đây là gợi ý thiết kế nhật ký cho mô hình học tập, không khẳng định bài đã triển khai tài nguyên FHIR. [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

## Lỗi thường gặp và cách sửa

| Sai sót | Hệ quả nghiệp vụ | Cách sửa trong mô hình |
|---|---|---|
| Vừa vào hàng đã ghi “quầy nhận” | Không phân biệt đề xuất với trách nhiệm đã nhận | Tách `proposedCounterId` và `ownerCounterId` |
| Lấy mã người bệnh làm khóa duy nhất | Gộp nhầm các yêu cầu khác nhau | Dùng khóa mục việc theo yêu cầu nguồn trong đúng cơ sở/nguồn |
| Gửi lại thông báo thì tạo hàng mới | Tăng giả tải công việc và có nguy cơ phân công kép | Chống lặp ở lớp sự kiện và mục việc |
| Kiểm tra quyền chỉ lúc mở màn hình | Tài khoản hết quyền vẫn xác nhận được | Kiểm tra lại tại thời điểm lưu thay đổi |
| Chuyển quầy bằng tạo bản sao mục việc | Hai quầy cùng tưởng mình là owner | Giữ một mục việc, chuyển owner nguyên tử khi có ACK mới |
| Timeout làm mất owner đã xác nhận | Không ai chịu trách nhiệm sau mất kết nối | Giữ owner cho đến khi bàn giao hợp lệ hoặc đóng có căn cứ |
| Hủy hàng đợi là tự hoàn tiền | Sai sổ và sai phần mỗi bên chịu | Tách trạng thái hàng đợi khỏi đối chiếu tài chính |
| Mở nội dung niêm phong để giải thích ngoại lệ | Vượt phạm vi dữ liệu và quyền | Chỉ dùng mã lý do hành chính, chuyển đúng bộ phận có thẩm quyền |

## Bài thực hành

Mỗi bài dưới đây là một bộ dữ kiện độc lập, dùng metadata giả lập và không nối với số liệu của ví dụ hoàn chỉnh. Không bổ sung nội dung chuyên môn để giải bài.

### Bài 1. Đọc chuỗi xác nhận và quyền hiện tại

Tại `SIM-FAC-02`, mục việc `SIM-Q-801` tham chiếu `SIM-R-901`. Nguồn đã gửi `SIM-EVT-801` hai lần với metadata giống nhau. Đề xuất hiện hành là `SIM-C12`, `assignmentVersion = 4`, chưa có owner. Nhóm theo dõi là `SIM-COORD-02`.

Ba thông báo tới theo thứ tự:

1. `SIM-C11` gửi xác nhận phiên 3.
2. `SIM-C12` gửi xác nhận phiên 4 với phiên bản bản ghi hiện hành.
3. Một người không thuộc `SIM-C12` gửi xác nhận với dữ liệu giống thông báo thứ hai.

Trả lời: cần có bao nhiêu mục việc; ai đang theo dõi trước thông báo thứ hai; owner sau từng thông báo là ai; và bằng chứng nào cần lưu cho thông báo thứ ba? Không bổ sung nội dung chuyên môn để giải bài.

### Bài 2. Tách lặp sự kiện khỏi lặp mục việc

Tại `SIM-FAC-03`, cùng nguồn `SIM-SOURCE-B` gửi bốn phong bì theo thứ tự sau. Các phong bì đều đủ trường hành chính; chưa có đề xuất quầy. Tất cả tham chiếu cùng `SIM-P-302` và `SIM-V-302`.

| Lần nhận | Mã sự kiện | Yêu cầu nguồn | Thứ tự nguồn | Quan hệ metadata |
|---|---|---|---:|---|
| 1 | `SIM-E-301` | `SIM-R-301` | 1 | Bản đầu |
| 2 | `SIM-E-302` | `SIM-R-301` | 2 | Bản metadata mới được phép của cùng yêu cầu |
| 3 | `SIM-E-302` | `SIM-R-301` | 2 | Giống hệt lần 2 |
| 4 | `SIM-E-303` | `SIM-R-302` | 1 | Yêu cầu nguồn khác, không có cờ nghi trùng |

Lập bảng ánh xạ mỗi lần nhận tới một mục việc do người học đặt mã `SIM-`; nêu số sự kiện nguồn duy nhất, số lần nhận, số mục việc cuối cùng và bên chịu trách nhiệm theo dõi. Giải thích vì sao cùng hồ sơ và lượt khám không làm hai yêu cầu thành một.

### Bài 3. Chuyển trách nhiệm mà không tạo khoảng trống

Mục việc `SIM-Q-803` đang `OWNED` bởi `SIM-C21`. Điều phối đã lưu đề xuất chuyển riêng tới `SIM-C22`, phiên chuyển hiện hành 6, `recordVersion = 11`; `SIM-C21` vẫn là owner. Đề xuất chuyển chưa hết hạn. Xét lần lượt: quầy cũ mất kết nối; quầy mới gửi ACK nhầm phiên 5; sau đó quầy mới gửi ACK phiên 6 với phiên bản bản ghi hiện hành và đủ quyền. Chỉ lần đổi owner thành công tăng `recordVersion`; nhật ký từ chối không tăng phiên bản mục việc.

Lập bảng owner, trạng thái mục việc và phiên bản sau từng sự kiện; chỉ ra lúc nào đề xuất chuyển đóng. Viết thêm kết quả của nhánh độc lập: đề xuất phiên 6 hết hạn mà chưa có ACK hợp lệ. Không giả định mất kết nối là từ chối trách nhiệm.

### Bài 4. Hủy hành chính không quyết định khoản hoàn

`SIM-Q-804` đang `OWNED` bởi `SIM-C31`. Một sự kiện hủy hành chính đúng thẩm quyền đã được lưu, đóng mục việc; ACK của đề xuất cũ đến sau đó. Hồ sơ đối chiếu riêng `SIM-F-804` trước hủy có tổng phân bổ 250.000 VND, người bệnh chịu 100.000, bảo hiểm chịu 150.000; đã thu người bệnh 100.000 và đã nhận từ bảo hiểm 50.000. Chưa có chứng từ điều chỉnh phân bổ, xóa phải thu hoặc hoàn tiền.

Nêu kết quả ACK đến muộn, owner hoạt động sau đóng, tổng tiền thực nhận và số bảo hiểm còn theo dõi trước điều chỉnh. Lập hai cột “Có bằng chứng” và “Chưa thể kết luận” cho kết quả tài chính; nêu bộ phận tiếp tục theo dõi và tối thiểu bốn trường dấu vết cần giữ. Các số tiền chỉ là giả lập hành chính, không phải quyền lợi bảo hiểm thật.

### Bài 5. Tham chiếu thay đổi nhưng không mở rộng quyền

`SIM-Q-805` đang `OWNED` bởi `SIM-C41`, theo dõi tham chiếu `SIM-P-OLD5` và `SIM-RES-805@v1`. Có hai sự kiện độc lập: (a) hệ thống định danh cung cấp quyết định gộp do người có thẩm quyền phê duyệt `SIM-MERGE-805`, ánh xạ hồ sơ sang `SIM-P-NEW5`; (b) hệ thống nguồn cung cấp metadata `SIM-RES-805@v2` thay thế `@v1`. Chính sách hành chính giả lập yêu cầu tạm giữ để nhóm `SIM-COORD-05` rà lại tham chiếu; quầy cũ vẫn chịu trách nhiệm trong lúc tạm giữ. Tài khoản đang xem chỉ có quyền metadata, chưa được xác nhận phạm vi truy cập theo định danh mới.

Soạn bốn tiêu chí Given–When–Then kiểm tra: lưu vết gộp; chuỗi phiên bản kết quả; trách nhiệm khi `HOLD`; và chặn truy cập khi quyền chưa được xác nhận. Không thay đổi mã mục việc, không mở nội dung tham chiếu và không tự tạo thêm công việc thực hiện đơn.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1.**

Chỉ có một mục việc nếu hai lần gửi đầu thực sự là cùng sự kiện và cùng metadata. Trước thông báo thứ hai, nhóm `SIM-COORD-02` vẫn theo dõi, owner chưa có. Xác nhận phiên 3 bị từ chối; xác nhận hợp lệ phiên 4 làm owner thành `SIM-C12`. Thông báo thứ ba không được coi là một ACK hợp lệ chỉ vì dữ liệu giống nhau: phải kiểm tra quyền của chủ thể gửi, từ chối và lưu chủ thể, lý do, phiên, thời điểm cùng mã liên kết. Owner vẫn là `SIM-C12`. Không có căn cứ kết luận đã thực hiện bất kỳ dịch vụ nào.

**Bài 2.** Có thể đặt `SIM-Q-831` cho `SIM-R-301`, `SIM-Q-832` cho `SIM-R-302`: lần 1, 2, 3 đều ánh xạ `SIM-Q-831`; lần 4 ánh xạ `SIM-Q-832`. Có 3 sự kiện nguồn duy nhất, 4 lần nhận và 2 mục việc `WAITING`, đều do nhóm điều phối của cơ sở theo dõi. Lần 2 là cập nhật cùng yêu cầu, không phải tạo hàng mới; lần 3 là gửi lại cùng sự kiện. Cùng hồ sơ/lượt khám chỉ là quan hệ tham chiếu, không phải khóa đồng nhất yêu cầu.

**Bài 3.**

| Sự kiện | Owner | Trạng thái | `recordVersion` | Đề xuất chuyển |
|---|---|---|---:|---|
| Quầy cũ mất kết nối | `SIM-C21` | `OWNED` | 11 | Phiên 6 vẫn chờ |
| Quầy mới gửi phiên 5 | `SIM-C21` | `OWNED` | 11 | Từ chối phiên cũ; phiên 6 vẫn chờ |
| Quầy mới xác nhận hợp lệ phiên 6 | `SIM-C22` | `OWNED` | 12 | Đóng cùng lần đổi owner và lưu lịch sử |

Ở nhánh hết hạn độc lập, owner vẫn là `SIM-C21`; đóng đề xuất chuyển và lưu dấu vết kết thúc đề xuất, không tạo bản sao mục việc. Mất kết nối không phải bằng chứng đã bàn giao; vì thế owner cũ được giữ cho tới khi có nhận trách nhiệm hợp lệ. Không áp bảng số phiên bản của nhánh thành công sang nhánh hết hạn.

**Bài 4.** ACK đến muộn bị từ chối vì mục việc đã `CANCELLED`; không còn owner hoạt động nhưng lịch sử `SIM-C31` phải giữ.

| Có bằng chứng | Chưa thể kết luận |
|---|---|
| Tổng đã nhận `100.000 + 50.000 = 150.000` VND | Có hoàn hay chưa, hoàn bao nhiêu và cho bên nào |
| Phần bảo hiểm còn theo dõi trước điều chỉnh `150.000 − 50.000 = 100.000` VND | Số phải thu cuối cùng sau điều chỉnh |
| Phân bổ trước hủy `100.000 + 150.000 = 250.000` VND | Khoản phân bổ nào được điều chỉnh và theo căn cứ nào |

Không tự ghi hoàn 150.000 hoặc xóa phải thu chỉ vì đóng hàng đợi. Bộ phận tài chính tiếp tục theo dõi hồ sơ đối chiếu riêng; giữ mã mục việc/hồ sơ đối chiếu, chủ thể hủy, căn cứ sự kiện, trạng thái trước/sau, phiên bản, thời điểm và lý do từ chối ACK. Hai loại bằng chứng tách nhau để tránh biến hủy hành chính thành quyết định thanh toán.

**Bài 5.** Bốn tiêu chí chấp nhận có thể viết:

1. **Given** quyết định `SIM-MERGE-805` đã có phê duyệt hợp lệ, **When** cập nhật ánh xạ metadata, **Then** giữ `SIM-Q-805`, định danh gốc trong lịch sử và định danh hiện hành `SIM-P-NEW5` cùng mã quyết định; không mở rộng quyền tự động. Điều này giữ được khả năng đối chiếu trước/sau gộp.
2. **Given** nguồn cung cấp quan hệ `SIM-RES-805@v2` thay thế `@v1`, **When** ghi nhận metadata phiên bản mới, **Then** giữ cả tham chiếu trước/sau và sự kiện nguồn, không xóa `@v1`, không sao chép nội dung. Nhờ vậy không mất chuỗi nguồn gốc.
3. **Given** chính sách yêu cầu rà lại tham chiếu, **When** chuyển `HOLD`, **Then** owner vẫn là `SIM-C41`, nhóm rà soát `SIM-COORD-05` có lý do và mốc xem lại, không tạo owner thứ hai. Phân biệt owner với nhóm rà soát để không có khoảng trống hoặc trách nhiệm kép.
4. **Given** quyền theo định danh mới chưa được xác nhận, **When** tài khoản yêu cầu xem metadata liên quan, **Then** chặn phần chưa được cấp quyền và ghi quyết định kiểm soát truy cập, không tiết lộ nội dung qua thông báo lỗi. Biết mã gộp hoặc mã phiên bản không thay cho quyền hiện tại.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao có `RECORDED_ACK` chưa đủ để hiển thị “Quầy đã nhận trách nhiệm”?
2. `sourceEventId`, `opaqueRequestRef` và `encounterRef` trả lời ba câu hỏi khác nhau nào?
3. Khi ACK hợp lệ đã được lưu nhưng phản hồi bị mất, tại sao không chạy lại toàn bộ chuyển trạng thái như một ACK mới?
4. Số lần ghi dấu vết tăng có chứng minh số lần nhận owner thành công tăng không? Vì sao?
5. Vì sao quyền xem nhật ký hoặc metadata không cho phép mở nội dung được tham chiếu?
6. Sau khi gộp hồ sơ đã được phê duyệt, vì sao vẫn phải kiểm tra lại quyền truy cập và giữ định danh cũ trong lịch sử?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. `RECORDED_ACK` chứng minh metadata đã được lưu hoặc đã tìm thấy bản tương ứng; chưa có hành động nhận trách nhiệm của tài khoản đại diện quầy. Trước `OWNER_ACK` hợp lệ, điều phối vẫn theo dõi mục việc.
2. `sourceEventId` phân biệt sự kiện nguồn nào đang được nhận lại; `opaqueRequestRef` phân biệt yêu cầu nguồn nào có mục việc; `encounterRef` cho biết thuộc lượt khám nào. Một lượt có thể có nhiều yêu cầu, mỗi yêu cầu có thể có nhiều sự kiện nên ba mã không thay thế nhau.
3. Mục việc đã `OWNED`, không còn đề xuất mở để áp lại chuyển trạng thái. Sau kiểm tra quyền hiện tại và đối chiếu đúng thao tác đã lưu, trả lại kết quả cũ giúp giữ tính chống lặp, không tạo thêm nhận trách nhiệm hoặc từ chối sai do trạng thái đã thay đổi.
4. Không. Sự kiện nhận lại, ACK bị từ chối hoặc nhiều thành phần ghi dấu cùng hành động đều có thể tăng số dòng nhật ký. Phải đối chiếu mã liên kết, loại kết quả và lần thay đổi owner đã lưu, không đếm mọi dòng log như thành công.
5. Các quyền này chỉ phục vụ theo dõi vận hành trong phạm vi được cấp. Mã tham chiếu có thể dẫn tới dữ liệu nhạy cảm ở nơi khác; biết mã hoặc đọc log không phải thẩm quyền đọc dữ liệu đó, và mô hình bài này không cung cấp nội dung chuyên môn.
6. Ánh xạ mới có thể thay đổi phạm vi dữ liệu liên quan nên không được kế thừa quyền một cách mặc định. Định danh cũ cùng quyết định phê duyệt cho phép dựng lại sự kiện trước gộp mà không viết lại lịch sử.

</details>

## Checklist nghiệm thu

- [ ] Phân biệt hồ sơ, lịch hẹn, lượt khám, yêu cầu nguồn, mục việc và tham chiếu kết quả; không dùng thay mã cho nhau.
- [ ] Chỉ có mã và metadata giả lập; không có nội dung đơn, dữ liệu người thật, tệp hoặc đường dẫn truy xuất nội dung chuyên môn.
- [ ] `RECORDED_ACK` chỉ xuất hiện sau lưu bền vững hoặc tìm thấy bản tương ứng, không đồng nghĩa `OWNER_ACK`.
- [ ] Cả khóa sự kiện và khóa mục việc đều chứa phạm vi cơ sở/nguồn; cùng sự kiện không tạo thêm hàng, khác yêu cầu không bị gộp vì cùng lượt khám.
- [ ] Chưa có owner thì điều phối theo dõi; mọi `HOLD` có lý do, chủ thể và mốc xem lại.
- [ ] ACK được kiểm tra quyền hiện tại, quầy, phiên phân công và phiên bản bản ghi; thử phiên cũ, tài khoản hết quyền và hai xác nhận tranh chấp.
- [ ] Lưu owner, đóng đề xuất được nhận và ghi nhật ký cùng thay đổi; gửi lại hợp lệ trả kết quả đã lưu, không tạo lần nhận mới.
- [ ] Mất kết nối và chuyển quầy không làm mất owner cũ trước ACK bàn giao hợp lệ; không tạo bản sao để chuyển trách nhiệm.
- [ ] Hủy hợp lệ chặn ACK đến muộn; lịch sử owner vẫn còn và hồ sơ tài chính được đối chiếu riêng, không tự hoàn hoặc xóa phải thu.
- [ ] Gộp hồ sơ có phê duyệt con người và giữ định danh gốc; tham chiếu kết quả có chuỗi phiên bản; cả hai không tự mở rộng quyền hoặc mở nội dung.
- [ ] Báo cáo tách số mục việc, số sự kiện nguồn, số lần nhận và số lần nhận owner thành công; nhật ký không lộ dữ liệu niêm phong.

## Tóm tắt

Nhận vào hàng đợi là ghi nhận một mục việc hành chính; xác nhận quầy là ghi nhận một chủ thể chịu trách nhiệm. Hai việc này cần bằng chứng riêng, khóa chống trùng riêng phù hợp và cơ chế loại xác nhận đã cũ. Trước khi có owner, điều phối vẫn phải theo dõi. Sau khi có owner, mất kết nối không tự xóa trách nhiệm.

Giữ nội dung chuyên môn niêm phong và giữ ranh giới với hồ sơ, lịch hẹn, lượt khám, kết quả, tài chính. Một hàng đợi được mô tả đúng phải trả lời được “ai đang chịu trách nhiệm, từ phiên nào, dựa trên sự kiện nào” mà không cần mở hoặc đánh giá nội dung đơn.

## Tài liệu tham khảo

- [HL7 FHIR R4, Task: Scope, Background, Boundaries and Relationships](https://hl7.org/fhir/R4/task.html). Tham khảo cách tách trạng thái công việc, chủ thể phụ trách và đối tượng được tham chiếu; không ánh xạ máy móc trạng thái học tập thành mã chuẩn.
- [HL7 FHIR R4, Security](https://hl7.org/fhir/R4/security.html). Tham khảo việc phân biệt xác thực, quyền truy cập và nhật ký; không xem chuẩn trao đổi dữ liệu là hệ thống bảo mật hoàn chỉnh.
- [HL7 FHIR R4, AuditEvent: Scope and Usage; Background and Context](https://hl7.org/fhir/R4/auditevent.html). Tra cứu dấu vết quyết định quyền truy cập, giới hạn quyền xem log và khả năng nhiều thành phần ghi dấu cùng sự kiện; không đếm log thành số lần nhận owner.

Các nguồn chính thức trên đã được mở để đối chiếu. Toàn bộ mã định danh, trạng thái nội bộ, thời lượng, tình huống và số tiền trong bài là giả lập để phân tích nghiệp vụ, không phải hướng dẫn chuyên môn hoặc quy định áp dụng chung.
