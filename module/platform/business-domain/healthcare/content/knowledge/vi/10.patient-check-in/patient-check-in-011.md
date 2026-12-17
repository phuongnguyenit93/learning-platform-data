# Bàn giao trạng thái sẵn sàng phục vụ từ quầy sang phòng khám

> **Trọng tâm bài học:** Thiết kế bàn giao hành chính từ quầy sang phòng khám sao cho một lượt đến, dù gửi lại nhiều lần, vẫn có một hiệu lực nhận và một mục hàng đợi hoạt động cho cùng chặng. **Nguyên tắc cốt lõi:** Chỉ kết luận đã bàn giao khi có bằng chứng đúng lượt, đích, phiên bản và đầu mối nhận có quyền; trạng thái này không thay thế quyết định chăm sóc, kết quả chuyên môn hay xác nhận thanh toán.

## Mục tiêu học tập

- Phân biệt hồ sơ người bệnh, lịch hẹn, lượt khám, bàn giao, hàng đợi, chỉ định, kết quả và hồ sơ viện phí trong cùng một lần đến.
- Thiết kế điều kiện gửi, bằng chứng nhận và trách nhiệm theo dõi mà không đánh đồng gửi thành công với phòng đã nhận.
- Kiểm chứng ca gửi lặp, mất phản hồi và đổi phòng bằng mã bàn giao, phiên bản, đích và khóa chống trùng.
- Tính độ trễ xác nhận từ thời điểm nghiệp vụ và tách khỏi thời điểm quầy nhìn thấy phản hồi hoặc nhập bù.
- Lập tiêu chí nghiệm thu cho phân quyền, dữ liệu tối thiểu và luồng đối soát tài chính độc lập với tiếp nhận hành chính.

## 1. Bàn giao điều gì và khi nào được xem là hoàn tất?

Trong vận hành tiếp nhận, quầy có thể đã xác minh người đến, đối chiếu lịch và mở lượt khám, nhưng phòng khám vẫn chưa thấy người đó trong hàng đợi. Nếu màn hình quầy hiển thị “đã sẵn sàng” ngay sau thao tác gửi, nhân viên dễ tưởng trách nhiệm đã được chuyển giao. Người bệnh có thể chờ mà không đơn vị nào theo dõi trường hợp còn treo.

Bài học này phân tích **bàn giao hành chính của một lượt khám** từ quầy tiếp nhận sang đầu mối nhận tại phòng khám. Phạm vi thuộc nghiệp vụ cơ sở y tế: nhận diện đối tượng, phân luồng hành chính, hàng đợi, trách nhiệm tiếp nhận, bằng chứng giao nhận và các liên kết viện phí. Đây không phải hướng dẫn chẩn đoán, điều trị hay quyết định chuyên môn.

> **“Sẵn sàng phục vụ” trong bài là kết luận hành chính có phạm vi rõ ràng:** các kiểm tra tiếp nhận cần thiết đã hoàn thành hoặc có ngoại lệ được người có thẩm quyền ghi nhận, đích nhận đang hợp lệ và phòng khám đã xác nhận nhận đúng phiên bản bàn giao. Kết luận này không khẳng định người bệnh sẵn sàng về mặt lâm sàng, không đảm bảo phòng đang trống và không có nghĩa là đã được khám hay đã sử dụng dịch vụ.

Một lượt bàn giao hoàn tất khi có bằng chứng của bên nhận, không chỉ có bằng chứng bên gửi đã nhấn nút. Nếu chưa nhận được phản hồi, cần hiển thị trạng thái chưa chắc chắn và giữ đầu mối theo dõi, thay vì tạo thêm lượt khám hoặc tự kết luận thành công.

Các quy tắc và mã trạng thái dưới đây là thiết kế minh họa cho cơ sở giả lập, không phải quy định áp dụng chung cho mọi cơ sở y tế.

## 2. Những đối tượng phải được phân biệt

| Đối tượng | Ý nghĩa trong bàn giao | Không được suy ra |
|---|---|---|
| Hồ sơ người bệnh `patientId` | Định danh hồ sơ liên kết với lượt đang tiếp nhận | Một hồ sơ chỉ có một lượt khám suốt đời |
| Lịch hẹn `appointmentId` | Cam kết lịch dự kiến; có thể không có với người đến trực tiếp | Có lịch nghĩa là đã đến hoặc đã được phòng nhận |
| Lượt khám `visitId` | Đơn vị hoạt động thực tế cần theo dõi từ tiếp nhận đến kết thúc | Mỗi lần gửi bàn giao là một lượt khám mới |
| Lần bàn giao `handoffId` | Hồ sơ chuyển giao trách nhiệm hành chính cho một lượt và một chặng nhận | Đã gửi nghĩa là đã nhận |
| Mục hàng đợi `queueEntryId` | Vị trí theo dõi lượt tại đích nhận đã xác định | Được xếp hàng nghĩa là đã bắt đầu khám |
| Chỉ định `orderId` | Yêu cầu dịch vụ phát sinh theo thẩm quyền ở bước liên quan | Hoàn tất tiếp nhận tự sinh hoặc hoàn tất mọi chỉ định |
| Kết quả `resultId`, phiên bản kết quả | Đầu ra của dịch vụ và lịch sử điều chỉnh | Bàn giao hành chính cho phép sửa kết quả hoặc bỏ qua phiên bản |
| Hồ sơ viện phí `financialCaseId` | Liên kết các khoản tạm tính, thu, hoàn, công nợ, quyền lợi | Phòng xác nhận nhận lượt nghĩa là đã quyết toán |

Ví dụ: `PAT-DEMO-031` có lịch `APT-DEMO-814`, đến và được mở lượt `VIS-DEMO-220`. Quầy gửi `HOF-DEMO-220-01`. Mất mạng rồi gửi lại không được tạo `VIS-DEMO-221` cho cùng lần đến. Chỉ định và kết quả không phải dữ liệu bắt buộc trong gói bàn giao từ quầy sang phòng khám ban đầu.

### Đơn vị kiểm soát trùng

Cần thống nhất ngay từ thiết kế:

- Một lần đến hợp lệ cho lịch hẹn đang xét được nối với một lượt khám hoạt động, sau khi đối chiếu các ngoại lệ đã quy định.
- Một lượt có tối đa một mục hàng đợi hoạt động cho **cùng chặng tiếp nhận khám ban đầu** tại một thời điểm.
- Gửi lại cùng yêu cầu sử dụng lại `handoffId` và khóa chống xử lý trùng; không tạo thêm hàng đợi.
- Người bệnh có thể có nhiều lượt khám hợp lệ khác nhau. Không áp dụng giới hạn “một người, một lượt” cho mọi thời điểm và mọi loại hoạt động.
- Các chặng đến phòng khác sau này là những hoạt động riêng có mã chặng, không bị gộp vào lỗi trùng của bước ban đầu.

Nếu phát hiện hai hồ sơ người bệnh nghi trùng, nhân viên chuyển quy trình xác minh hồ sơ. Không tự gộp hồ sơ, không chuyển kết quả giữa hai hồ sơ và không tạo lượt thứ ba để “làm cho nhanh”. Mọi hợp nhất cần thẩm quyền, bằng chứng và dấu vết riêng.

## 3. Tách các chiều trạng thái

Một trường `status = READY` không đủ diễn tả toàn bộ tình huống. Nên xác định rõ đối tượng mang trạng thái và người được phép thay đổi.

| Chiều trạng thái | Ví dụ giá trị | Ai chịu trách nhiệm nghiệp vụ? |
|---|---|---|
| Tiếp nhận hành chính | Đang kiểm tra / Đủ điều kiện hành chính / Có ngoại lệ đã ghi nhận / Cần đối soát | Quầy và người phê duyệt ngoại lệ theo phân quyền |
| Bàn giao | Đang chuẩn bị / Chờ xác nhận / Đã nhận / Bị từ chối / Đã hủy / Được thay thế | Quầy gửi, phòng nhận xác nhận; người điều phối giải quyết bất đồng |
| Mức chắc chắn khi theo dõi | Đã đối chiếu / Chưa rõ kết quả do mất phản hồi / Đang đối soát | Đầu mối theo dõi của lần bàn giao |
| Hoạt động phục vụ | Chờ gọi / Đang phục vụ / Đã kết thúc, nếu hệ thống có quản lý | Vai trò được phân quyền ở quy trình phục vụ, không phải hành động bàn giao |
| Tài chính | Chờ xác minh quyền lợi / Tạm tính / Có khoản đã thu / Chờ hoàn / Đã đối chiếu | Thu ngân, bộ phận quyền lợi hoặc tài chính theo phân quyền |

“Đã nhận” phải gắn với người hoặc đầu mối tổ chức nhận được phân quyền, thời điểm nhận, đích nhận và phiên bản được nhận. Đó là xác nhận phòng chịu trách nhiệm theo dõi hành chính tiếp theo, không mặc nhiên là bác sĩ đã đọc, người bệnh đã có mặt trong phòng hoặc đã được chuyên môn đánh giá.

Đặc biệt, **mất phản hồi là sự không chắc chắn của bên quan sát**, không nhất thiết là một thay đổi tại bên nhận. Nếu phòng đã nhận thành công nhưng quầy không nhận được thông báo, không được đổi ngược trạng thái gốc “Đã nhận” thành “Chưa nhận”. Quầy hiển thị “Chưa rõ kết quả, đang đối soát” và truy vấn lại bằng định danh cũ.

### Quy ước kết luận trên giao diện

- Trước khi gửi: “Đủ điều kiện hành chính để gửi bàn giao”.
- Đã gửi, chưa có bằng chứng nhận: “Chờ phòng khám xác nhận”.
- Có xác nhận hợp lệ cho phiên bản hiện hành: “Phòng khám đã nhận bàn giao hành chính, đang chờ gọi”.
- Mất phản hồi: “Chưa xác định kết quả gửi, không tạo lại lượt”.
- Phòng đã nhận nhưng sau đó đổi đích: hiển thị tiến trình điều chuyển, không tiếp tục dùng xác nhận cũ cho phòng mới.

Không dùng màu xanh duy nhất để biểu thị đồng thời hoàn tất tiếp nhận, được khám và đã thanh toán.

Sơ đồ sau mô tả quyết định hiển thị ở quầy, không phải sơ đồ quyết định chăm sóc. “Cần xử lý” có người theo dõi và kênh phối hợp, không đồng nghĩa giữ người bệnh tại quầy:

```mermaid
flowchart TD
    A["Đối chiếu lượt và đích nhận"] --> B{"Đủ điều kiện hành chính hoặc có ngoại lệ hợp lệ?"}
    B -->|Không| C["Giao đầu mối xử lý và phối hợp ngoại lệ"]
    B -->|Có| D["Gửi mã bàn giao và phiên bản hiện hành"]
    D --> E{"Có bằng chứng nhận nghiệp vụ?"}
    E -->|Chưa rõ| F["Quầy giữ theo dõi và tra cứu cùng mã"]
    F --> E
    E -->|Có| G{"Đúng đích và phiên bản còn hiệu lực?"}
    G -->|Không| H["Lưu lịch sử và chuyển điều phối đối soát"]
    G -->|Có| I{"Có đúng một hàng đợi hiệu lực cùng chặng?"}
    I -->|Không| H
    I -->|Có| J["Hiển thị đã nhận hành chính và chuyển theo dõi cho phòng"]
```

## 4. Điều kiện hành chính và dữ liệu tối thiểu

### 4.1. Kiểm tra trước khi gửi

Cơ sở giả lập yêu cầu:

1. Liên kết được đúng hồ sơ người bệnh và lượt khám đang hoạt động bằng các yếu tố nhận diện được cơ sở cho phép, thực hiện qua kênh phù hợp.
2. Lịch hẹn, nếu có, đã được đối chiếu với lần đến. Nghi trùng lịch hoặc trùng lượt được gắn cờ để người có thẩm quyền xử lý, không tự mở thêm lượt.
3. Đích nhận hành chính hợp lệ: đúng cơ sở, khoa/phòng, chặng tiếp nhận và đầu mối nhận đang được phân công.
4. Không tồn tại lần bàn giao hoặc mục hàng đợi hoạt động khác cho cùng chặng mà chưa được giải quyết.
5. Những thông tin còn thiếu đã được ghi rõ là ngoại lệ, có người theo dõi và cách bổ sung; không ghi “đã đủ” để vượt qua màn hình.
6. Hồ sơ có phiên bản hiện hành, người gửi và thời điểm gửi có thể truy vết.

Đây là điều kiện của **kênh bàn giao thông thường**, không phải điều kiện cho phép hay từ chối chăm sóc. Vướng giấy tờ, viện phí hoặc hệ thống không được biến thành lý do tự động giữ người bệnh tại quầy. Khi có tình huống cần ưu tiên do nhân sự chuyên môn có thẩm quyền xác định, quầy kích hoạt luồng phối hợp của cơ sở; việc chăm sóc không chờ đủ hồ sơ hoặc chờ xác nhận điện tử. Bài học chỉ mô tả ghi nhận và chuyển trách nhiệm hành chính, không quy định cách đánh giá lâm sàng.

### 4.2. Gói bàn giao

| Trường hoặc nhóm dữ liệu | Mục đích | Giới hạn chia sẻ |
|---|---|---|
| `handoffId`, `visitId`, `receptionStage`, `revision` | Xác định đúng công việc và phiên bản cần nhận | Không thay bằng họ tên làm khóa |
| `patientId` và nhận diện tối thiểu theo quyền | Đối chiếu đúng người với đúng lượt | Không đính kèm bản sao toàn bộ giấy tờ tùy thân |
| `appointmentId` nếu có | Nối lịch hẹn với lần đến | Để trống có ý nghĩa nếu đến trực tiếp |
| Nguồn gửi và đích nhận | Biết ai giao, ai nhận, ở đâu | Không phát rộng tới phòng không liên quan |
| Kết luận kiểm tra hành chính, ngoại lệ | Biết việc đã làm và phần còn cần theo dõi | Tránh ghi mô tả bệnh lý vào ô ghi chú tự do |
| Thời điểm gửi, định danh người gửi | Truy vết, đo thời gian chờ | Nhật ký theo quyền; không đưa lên màn hình công cộng |
| Khóa chống xử lý trùng | Giữ một hiệu lực khi gửi lại | Có phạm vi rõ theo lần bàn giao và thao tác |
| Mã liên kết viện phí và cờ cần phối hợp, nếu thật sự cần | Chuyển yêu cầu đến đúng bộ phận | Mặc định không kèm chi tiết số tiền hoặc điều kiện bảo hiểm cho toàn bộ phòng |

Bảng hàng đợi công cộng chỉ dùng mã gọi phù hợp chính sách cơ sở, không hiển thị giấy tờ định danh, thông tin bảo hiểm hay số tiền còn phải thu. Vai trò phòng khám chỉ xem phần cần cho tiếp nhận; thu ngân xem phần tài chính theo quyền; bộ phận hỗ trợ kỹ thuật mặc định không được xem toàn bộ thông tin cá nhân trong nhật ký lỗi.

Ví dụ gói dữ liệu giả lập, không chứa thông tin của người bệnh thật:

```json
{
  "handoffId": "HOF-DEMO-220-01",
  "visitId": "VIS-DEMO-220",
  "patientId": "PAT-DEMO-031",
  "appointmentId": "APT-DEMO-814",
  "receptionStage": "INITIAL_CONSULT_RECEPTION",
  "revision": 1,
  "sourceDesk": "DESK-DEMO-A",
  "destination": "CLINIC-DEMO-03",
  "administrativeReadiness": "VERIFIED",
  "administrativeExceptions": [],
  "senderId": "STAFF-DEMO-08",
  "sentAt": "2026-09-15T08:10:00+07:00",
  "idempotencyKey": "HOF-DEMO-220-01:SEND:1"
}
```

Các tên trường là mô hình minh họa, không khẳng định đây là cấu trúc của một chuẩn tích hợp y tế. Thông tin nhận diện để nhân viên đối chiếu có thể được truy cập riêng theo phân quyền; không cần sao chép tất cả vào mỗi thông điệp.

## 5. Luồng bàn giao có xác nhận

### 5.1. Luồng thuận

1. **Quầy hoàn tất kiểm tra hành chính.** Ghi nhận các kiểm tra và ngoại lệ, liên kết một lượt đã xác định. Chưa đổi trạng thái phục vụ chuyên môn.
2. **Quầy lập bản bàn giao.** Chọn đích nhận, phiên bản và khóa chống trùng. Hệ thống kiểm tra lượt còn hiệu lực và không có hàng đợi hoạt động trùng chặng.
3. **Gửi yêu cầu.** Quầy thấy “Chờ xác nhận”; tên đầu mối đang theo dõi được giữ rõ. Sự kiện gửi được lưu ngay cả khi mạng chập chờn.
4. **Phòng nhận kiểm tra trong phạm vi hành chính.** Đích có đúng phân công không, lượt có hiệu lực không, phiên bản có mới nhất không, đã có lần nhận tương ứng chưa?
5. **Ghi nhận tiếp nhận và hàng đợi nhất quán.** Một hành động được coi là thành công khi hệ thống nhận có thể chứng minh lượt đã được tiếp nhận và có đúng một mục hàng đợi hiệu lực. Không được xác nhận nhận xong trong khi việc tạo hàng đợi vẫn bị bỏ quên.
6. **Trả bằng chứng nhận.** Phản hồi mang `handoffId`, phiên bản, đích, người hoặc đầu mối nhận, thời điểm nhận và `queueEntryId`.
7. **Quầy đối chiếu phản hồi.** Chỉ áp dụng phản hồi cho đúng phiên bản, đúng đích còn hiệu lực. Sau đó hiển thị đã nhận bàn giao hành chính; phòng là đầu mối theo dõi hàng đợi.

Trách nhiệm theo dõi cần luôn có chủ: trước khi có bằng chứng nhận, quầy là đầu mối đôn đốc; sau khi có bằng chứng nhận, phòng quản lý hàng đợi. Nếu bằng chứng chưa đến quầy nhưng phòng đã nhận, hai bên có thể tạm cùng theo dõi để bảo đảm liên tục, song không tạo hai lượt hoặc hai mục hàng đợi. Điều phối viên xử lý bất đồng dựa trên hồ sơ nhận và nhật ký, không chỉ dựa vào màu trạng thái trên màn hình.

```mermaid
sequenceDiagram
    participant Q as Quầy tiếp nhận
    participant H as Hệ thống bàn giao
    participant P as Phòng khám nhận
    participant K as Hàng đợi phòng
    participant L as Nhật ký nghiệp vụ
    Q->>H: Gửi mã bàn giao, lượt, đích và phiên bản
    H->>L: Ghi yêu cầu, bản, người gửi và thời điểm
    H-->>Q: Đã lưu yêu cầu, chờ xác nhận
    H->>P: Yêu cầu nhận bàn giao hành chính
    P->>H: Xác nhận nhận đúng phiên bản theo quyền
    H->>K: Liên kết một hàng đợi hiệu lực theo lượt và chặng
    K-->>H: Mã hàng đợi được liên kết
    H->>L: Lưu bằng chứng nhận cùng liên kết hàng đợi
    H-->>P: Bằng chứng nhận được lưu
    alt Quầy nhận được phản hồi
        H-->>Q: Xác nhận nhận và mã hàng đợi
        Q->>Q: Hiển thị đã nhận bàn giao hành chính
    else Phản hồi về quầy bị mất
        Q->>H: Tra cứu bằng mã bàn giao cũ
        H-->>Q: Trả lại bằng chứng nhận đã có
        Q->>Q: Đối chiếu và cập nhật, không tạo lại lượt
    end
```

### 5.2. Bằng chứng nhận tối thiểu

Một phản hồi “OK” từ tầng truyền tin chỉ chứng minh thông điệp đi qua một điểm kỹ thuật. Phản hồi đó chưa chứng minh phòng khám đã nhận công việc.

Bằng chứng nghiệp vụ minh họa:

```json
{
  "receiptId": "RCP-DEMO-927",
  "handoffId": "HOF-DEMO-220-01",
  "acceptedRevision": 1,
  "visitId": "VIS-DEMO-220",
  "receptionStage": "INITIAL_CONSULT_RECEPTION",
  "destination": "CLINIC-DEMO-03",
  "decision": "RECEIVED_ADMINISTRATIVELY",
  "receiverId": "STAFF-DEMO-19",
  "receivedAt": "2026-09-15T08:11:00+07:00",
  "queueEntryId": "QUE-DEMO-512"
}
```

Nếu nhận tự động theo chính sách cơ sở, hồ sơ phải ghi nhận quy tắc áp dụng và đơn vị chịu trách nhiệm; không bịa một người đã thao tác. Nếu mô hình yêu cầu nhân viên xác nhận, phản hồi tự động của máy chủ không được giả làm xác nhận của nhân viên.

## 6. Ngoại lệ bắt buộc phải thiết kế

| Tình huống | Cách xử lý hành chính | Dữ liệu hoặc bằng chứng phải giữ |
|---|---|---|
| Mất phản hồi sau khi gửi | Đánh dấu kết quả chưa rõ ở phía quầy; tra cứu cùng mã trước khi gửi lại | Mã yêu cầu, phiên bản, lần gửi, kết quả tra cứu |
| Nhấn nút hai lần | Cùng khóa chỉ có một hiệu lực nhận và một mục hàng đợi | Liên kết lần gửi lặp với bằng chứng nhận ban đầu |
| Phòng không đúng đích | Từ chối có lý do; quầy hoặc điều phối sửa đích đúng quyền | Đích cũ, lý do từ chối, người xử lý, đích mới |
| Phản hồi đến muộn của phiên bản cũ | Lưu lịch sử nhưng không làm hiện hành xác nhận đã lỗi thời | Phiên bản phản hồi và phiên bản đang hiệu lực |
| Phòng chưa có đầu mối nhận | Chuyển đầu mối điều phối dự phòng theo quy trình cơ sở | Người đang theo dõi, thời hạn nhắc lại, kênh liên hệ |
| Hai quầy cùng mở lượt cho một lịch | Đối chiếu lần đến, khóa công việc còn xử lý; người có quyền quyết định lượt giữ lại | Hai mã liên quan, lý do chọn lượt, xử lý trạng thái phụ thuộc |
| Nghi hồ sơ người bệnh trùng | Giữ nhận diện đang xác minh và phối hợp đầu mối có quyền; không tự hợp nhất | Liên kết nghi trùng, người xử lý, lịch sử quyết định |
| Người bệnh rời đi khi chưa có xác nhận | Ghi nhận sự kiện, xác minh trạng thái phía nhận và đóng hoặc hủy theo thẩm quyền | Thời điểm, người ghi, xác nhận có hay chưa hàng đợi |
| Hủy hoặc đổi phòng đồng thời với nhận | Xử lý theo thứ tự sự kiện và phiên bản; không xóa bằng chứng đã nhận | Yêu cầu hủy/đổi, nhận trước đó, trạng thái hàng đợi cũ và mới |
| Mất hệ thống | Dùng cơ chế bàn giao dự phòng đã phê duyệt, có bên nhận xác nhận; đối soát sau | Mã tạm, người giao/nhận, thời điểm thực tế, thời điểm nhập bù |

### 6.1. Mất phản hồi: không tạo công việc mới để che trạng thái chưa rõ

Giả sử phòng đã nhận `HOF-DEMO-220-01` và tạo `QUE-DEMO-512`, nhưng phản hồi tới quầy bị mất. Quầy cần:

1. Giữ nguyên `VIS-DEMO-220`, không đổi mã lượt.
2. Tra cứu hồ sơ bàn giao theo `handoffId` và phiên bản.
3. Nếu có bằng chứng nhận đúng phiên bản, cập nhật màn hình từ bằng chứng đó.
4. Nếu nguồn tra cứu có thẩm quyền xác nhận chưa xử lý, có thể gửi lại đúng yêu cầu với cùng khóa chống trùng.
5. Nếu vẫn chưa xác định, chuyển điều phối và phối hợp trực tiếp với đầu mối phòng theo kênh nội bộ được phép. Mốc đôn đốc do cơ sở quy định, không chờ vô hạn.

Một lần gửi lại cùng khóa nhưng nội dung khác phải bị báo xung đột; không được lặng lẽ ghi đè. Khi có thay đổi nghiệp vụ thật, lập phiên bản mới có lý do và vô hiệu hóa hiệu lực của phiên bản trước theo quy trình, giữ nguyên lịch sử.

### 6.2. Đổi phòng sau khi đã nhận

Sau khi phòng 03 nhận, điều phối muốn chuyển sang phòng 05. Không sửa trực tiếp trường đích của bản đã nhận rồi giữ nguyên dấu “Đã nhận”. Cần ghi nhận điều chuyển, xử lý mục hàng đợi cũ và lập bàn giao tới đích mới. Xác nhận của phòng 03 không có hiệu lực thay cho xác nhận phòng 05.

Nếu hai hệ thống không thể cập nhật đồng thời, luồng phải có trạng thái “Đang điều chuyển” và đầu mối chịu trách nhiệm. Chỉ kích hoạt hàng đợi mới sau khi điều kiện đóng hiệu lực hàng đợi cũ được xác nhận, hoặc dùng cơ chế chuyển giao đã bảo đảm không có hai mục hoạt động cùng chặng. Ghi nhận đặt chỗ dự kiến không được bị hiểu là một hàng đợi đang hoạt động thứ hai.

### 6.3. Hủy lượt không tự hủy tiền hoặc kết quả

Nếu người bệnh đề nghị hủy một dịch vụ đã thu tiền, bàn giao hành chính chỉ chuyển yêu cầu đến đúng bộ phận và phản ánh ảnh hưởng tới hàng đợi. Trạng thái lượt, trạng thái chỉ định, khoản đã thu và giao dịch hoàn tiền là các đối tượng riêng. Không đánh dấu “đã hoàn” chỉ vì quầy hủy lịch hay phòng từ chối nhận.

Tương tự, nếu một kết quả được điều chỉnh ở quy trình khác, bàn giao không ghi đè kết quả cũ hoặc tự chọn bản dùng cho chuyên môn. Hệ thống liên quan phải giữ mã kết quả, phiên bản và liên kết thay thế. Nhân viên hành chính chỉ thấy thông tin cần thiết và chuyển đúng đầu mối có thẩm quyền.

## 7. Viện phí tách riêng, không làm nghẽn bàn giao chăm sóc

Thiết kế cần làm rõ **khoản thu hiện tại**, **phân bổ dự kiến** và **trách nhiệm được xác nhận**. Ba ý này có thể khác nhau. Hồ sơ tài chính có thể đang đối chiếu quyền lợi trong khi phòng đã nhận bàn giao hành chính hợp lệ.

Ví dụ giả lập cho `VIS-DEMO-220`:

| Nội dung | Số tiền giả lập | Ý nghĩa |
|---|---:|---|
| Tổng khoản dịch vụ đang tạm tính | 450.000 đồng | Chưa phải quyết toán cuối |
| Phần người bệnh dự kiến chịu | 150.000 đồng | Còn phụ thuộc kết quả xác minh quyền lợi và phát sinh hợp lệ |
| Phần bên bảo hiểm dự kiến chịu | 300.000 đồng | Chưa được coi là bên bảo hiểm đã chấp nhận hoặc đã trả |
| Người bệnh đã nộp theo biên nhận | 100.000 đồng | Có giao dịch thu riêng, không chứng minh dịch vụ đã thực hiện |

Đối chiếu số học: 150.000 + 300.000 = 450.000 đồng. Chênh lệch giữa phần người bệnh dự kiến chịu và đã nộp là 50.000 đồng; đây là số còn cần theo dõi theo giả định hiện tại, không tự trở thành khoản nợ đã chốt. Toàn bộ 300.000 đồng dự kiến phía bảo hiểm chịu vẫn chưa phải tiền đã thu.

Cách xử lý bàn giao:

- Phòng khám nhận phần hành chính và hàng đợi, không phải ký xác nhận bảo hiểm sẽ thanh toán.
- Thu ngân hoặc bộ phận quyền lợi tiếp tục xác minh, lưu căn cứ và cập nhật phiên bản tài chính riêng.
- Gói bàn giao thông thường chỉ cần mã liên kết và cờ phối hợp nếu có; không phát toàn bộ bảng tiền cho mọi người nhận.
- Thay đổi số tiền hoặc kết quả bảo hiểm không tự động thu hồi bằng chứng phòng đã nhận lượt.
- Hủy dịch vụ đã thu cần yêu cầu hoàn, phê duyệt và giao dịch hoàn riêng; cho tới khi có bằng chứng giao dịch, chỉ ghi “Chờ xử lý hoàn”.
- Quy trình thu hoặc xác minh không được đặt làm chốt chặn tự động khiến chậm chăm sóc. Ngoại lệ được chuyển đúng đầu mối và ghi nhận song song theo quy trình của cơ sở.

## 8. Phân quyền và dấu vết giao nhận

| Vai trò | Được thực hiện trong phạm vi bài | Không được mặc định có quyền |
|---|---|---|
| Nhân viên quầy | Chuẩn bị, gửi, theo dõi, bổ sung hành chính trong phạm vi được giao | Nhận thay phòng, sửa kết quả, tự duyệt hoàn tiền |
| Đầu mối nhận tại phòng | Xác nhận nhận hoặc từ chối có lý do, quản lý hàng đợi theo phân công | Sửa nhận diện gốc hoặc quyết toán bảo hiểm chỉ từ quyền nhận bàn giao |
| Điều phối tiếp nhận | Giải quyết treo, điều chuyển theo phân quyền, phân công người theo dõi | Xóa lịch sử cũ hoặc vượt quyền chuyên môn |
| Thu ngân/bộ phận quyền lợi | Xử lý thu, hoàn, đối chiếu theo quyền tài chính cụ thể | Đánh dấu đã khám để hợp thức hóa khoản thu |
| Vai trò kiểm tra được cấp quyền | Xem dấu vết cần thiết, đối chiếu trách nhiệm | Truy cập toàn bộ bệnh án vì có quyền xem log |

Dấu vết nên phân biệt: tạo bản bàn giao; gửi; gửi lại; nhận; từ chối; tra cứu sau mất phản hồi; điều chuyển; hủy; nhập bù sau gián đoạn. Mỗi sự kiện ghi được mã đối tượng, phiên bản, người hoặc dịch vụ thực hiện, thời điểm sự kiện, thời điểm hệ thống ghi nhận, kết quả và lý do khi có ngoại lệ.

Không sửa thời điểm nhập bù thành thời điểm thực tế để che việc nhập muộn. Lưu cả hai để phân biệt thời gian vận hành và thời gian hệ thống. Không đưa bản chụp giấy tờ, mô tả bệnh lý hoặc toàn bộ payload vào log thông báo chỉ để tiện hỗ trợ.

## 9. Sản phẩm mẫu: một lượt, hai lần gửi, một lần nhận

### 9.1. Dữ kiện

Toàn bộ mã, thời điểm và số tiền đều giả lập:

- Hồ sơ `PAT-DEMO-031`, lịch `APT-DEMO-814`, lượt `VIS-DEMO-220`.
- Chặng nhận ban đầu `INITIAL_CONSULT_RECEPTION`, đích `CLINIC-DEMO-03`.
- 08:10 quầy A gửi bản 1 của `HOF-DEMO-220-01` với khóa `HOF-DEMO-220-01:SEND:1`.
- 08:11 phòng 03 xác nhận nhận, bằng chứng `RCP-DEMO-927`, hàng đợi `QUE-DEMO-512`.
- Phản hồi về quầy bị mất. 08:12 nhân viên bấm gửi lại với cùng mã, cùng phiên bản, cùng nội dung và cùng khóa.
- Quyền lợi bảo hiểm đang chờ đối chiếu; các giá trị tạm tính giống mục 7.

Các mốc trong ca đều thuộc ngày 15/09/2026, múi giờ `+07:00`, như gói dữ liệu mục 4.2. Hai lần gửi ở đây là hai lần truyền của cùng một yêu cầu nghiệp vụ, không phải hai bản bàn giao khác nhau.

### 9.2. Kết quả thiết kế cần đạt

| Điểm kiểm chứng | Kết quả mong đợi |
|---|---|
| Số lượt khám của lần đến này | Vẫn chỉ có `VIS-DEMO-220` |
| Số mục hàng đợi đang hoạt động của chặng nhận | Một: `QUE-DEMO-512` |
| Lần gửi lại | Liên kết với bản gốc; trả lại bằng chứng đã có |
| Thời điểm phòng nhận | Giữ 08:11, không thay bằng 08:12 |
| Hiển thị khi quầy chưa đối chiếu xong | Chưa rõ kết quả gửi, đang đối soát |
| Hiển thị sau khi tra cứu được bằng chứng | Phòng 03 đã nhận bàn giao hành chính, chờ gọi |
| Hoạt động phục vụ | Không tự chuyển thành đã khám hoặc đã hoàn thành dịch vụ |
| Tài chính | Tiếp tục đối chiếu riêng; không ghi bảo hiểm đã trả và không trì hoãn chăm sóc vì việc đó |

Đầu ra cuối ca là bộ liên kết `VIS-DEMO-220` → `HOF-DEMO-220-01`, bản 1, đích `CLINIC-DEMO-03` → `RCP-DEMO-927` → `QUE-DEMO-512`. Bằng chứng nhận giữ `receivedAt = 2026-09-15T08:11:00+07:00`; sự kiện gửi lại lúc 08:12 được lưu riêng, không sửa thời điểm nhận. Độ trễ nhận nghiệp vụ là **1 phút** từ 08:10 đến 08:11, không phải 2 phút tính tới lần gửi lại. Chưa có dữ kiện xác nhận đã khám, nên báo cáo không tăng số lượt đã phục vụ từ ca bàn giao này.

### 9.3. Nhánh cần kiểm thử thêm

- **Bản 1 đến muộn sau khi đổi đích:** không gán bằng chứng nhận phòng 03 cho bản 2 tới phòng 05. Có người theo dõi điều chuyển và không có hai hàng đợi hiệu lực cùng chặng.
- **Gửi lại nhưng khác người bệnh:** hệ thống báo xung đột nội dung; không cập nhật nhận diện của lần nhận cũ bằng dữ liệu mới.
- **Phòng từ chối do sai đích:** lưu lý do và giữ đầu mối xử lý tại quầy/điều phối; không biểu diễn là đã nhận.
- **Không tra cứu được trạng thái do gián đoạn:** bàn giao dự phòng có xác nhận theo quy trình cơ sở; dùng mã tạm để nhập bù và đối soát với lượt gốc, không tự tạo lượt mới.
- **Khoản đã nộp 100.000 đồng cần hoàn khi hủy dịch vụ:** chỉ ghi yêu cầu hoàn và người xử lý cho tới khi giao dịch hoàn thực sự có bằng chứng. Không cộng yêu cầu hoàn vào tiền đã hoàn.

### 9.4. Vì sao chọn thiết kế này?

1. **Khóa nghiệp vụ có phạm vi:** `visitId` + chặng xác định nơi không được có hàng đợi hoạt động trùng; `handoffId` + bản + thao tác chống xử lý lặp. Không dùng họ tên hoặc quy tắc một người chỉ được có một lượt để tránh chặn nhầm các hoạt động hợp lệ khác.
2. **Bằng chứng nhận gắn bản và đích:** xác nhận phòng 03 cho bản 1 không thể xác nhận thay phòng 05 cho bản 2. Giữ lịch sử giúp giải quyết phản hồi đến muộn thay vì ghi đè trạng thái mới.
3. **Một hiệu lực, nhiều dấu vết truyền:** gửi lại đúng nội dung trả bằng chứng cũ; cùng khóa nhưng khác nội dung báo xung đột. Nhờ đó không nhân đôi hàng đợi mà vẫn biết quầy đã thử gửi bao nhiêu lần.
4. **Thời gian và quyền tách biệt:** giờ nhận do bằng chứng nghiệp vụ xác lập; giờ nhập bù và giờ quan sát lưu riêng. Chỉ đầu mối nhận có quyền mới xác nhận; quyền gửi của quầy không mở quyền sửa kết quả hoặc duyệt tiền.
5. **Các chiều trạng thái độc lập:** phòng chịu trách nhiệm hàng đợi sau khi nhận, bộ phận quyền lợi tiếp tục đối chiếu 300.000 đồng dự kiến riêng. Không suy diễn đã khám, đã có kết quả hay bảo hiểm đã trả từ dấu nhận hành chính.

### 9.5. Bộ tiêu chí nghiệm thu cho ca mẫu

| Mã | Given — điều kiện | When — sự kiện | Then — đầu ra kiểm chứng được |
|---|---|---|---|
| AC-01 | Bản 1 hợp lệ, chưa có nhận, chưa có hàng đợi cùng chặng | Đầu mối phòng 03 có quyền nhận lúc 08:11 | Có một `RCP-DEMO-927` liên kết một `QUE-DEMO-512` hoạt động; không đổi trạng thái đã khám |
| AC-02 | AC-01 đã thành công nhưng quầy mất phản hồi | Quầy gửi lại nguyên yêu cầu với cùng khóa lúc 08:12 | Trả cùng bằng chứng và mã hàng đợi, giữ giờ nhận 08:11; ghi lần truyền lại riêng, không thêm lượt hoặc hiệu lực nhận |
| AC-03 | Cùng khóa gửi của bản 1 đã có nội dung cố định | Gửi lại nhưng thay `patientId` | Báo xung đột, không sửa người bệnh của bản gốc hoặc tạo hàng đợi mới; quầy/điều phối xử lý theo quyền |
| AC-04 | Bản 1 phòng 03 đã được thay bằng tiến trình chuyển bản 2 phòng 05 | Phản hồi nhận bản 1 đến muộn | Lưu dấu nhận cũ nhưng không hiển thị phòng 05 đã nhận; kiểm tra hàng đợi cũ và trách nhiệm theo dõi trước khi kích hoạt hàng đợi mới |
| AC-05 | Người thao tác chỉ có quyền gửi tại quầy | Người đó yêu cầu xác nhận thay phòng hoặc sửa kết quả | Từ chối thao tác ngoài quyền, giữ dữ liệu cũ và lưu quyết định quyền; chỉ chuyển đúng đầu mối, không ghi nhận thay |
| AC-06 | Nhận hành chính đã có; 100.000 đồng đã thu, bảo hiểm chưa xác minh | Đề nghị hủy dịch vụ và hoàn khoản đã thu | Theo dõi hủy/hàng đợi theo thẩm quyền; mở yêu cầu hoàn riêng, chưa ghi đã hoàn khi chưa có giao dịch; không đổi hoặc xóa phiên bản kết quả |

Các tiêu chí là thiết kế của tình huống giả lập. Tài liệu [HL7 FHIR R4 Task](https://hl7.org/fhir/R4/task.html) hỗ trợ tra cứu công việc, bên chịu trách nhiệm và trạng thái, nhưng không quy định bộ mã nội bộ hay quy tắc hàng đợi của ví dụ này.

## Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả vận hành | Cách sửa |
|---|---|---|
| Dùng trạng thái gửi thành công làm đã bàn giao | Không ai đôn đốc khi phòng chưa nhận | Tách đã gửi và đã nhận; yêu cầu bằng chứng nghiệp vụ |
| Mỗi lần thử lại tạo một lượt hoặc một số thứ tự | Hai nơi cùng gọi một người hoặc một lượt bị thu hai lần | Khóa chống trùng, đối chiếu một lượt, một mục hàng đợi hiệu lực mỗi chặng |
| Chỉ lưu trạng thái hiện tại, không lưu phiên bản | Phản hồi cũ ghi đè đích mới | Lưu phiên bản và kiểm tra hiệu lực khi áp dụng phản hồi |
| Chỉ có trạng thái chờ, không có người chịu trách nhiệm | Lượt treo không được phát hiện | Gắn đầu mối theo dõi và mốc đôn đốc cấu hình được |
| Bắt hoàn tất tài chính trước mọi xác nhận nhận | Vướng viện phí có thể làm chậm chăm sóc | Luồng tài chính độc lập và cơ chế phối hợp ngoại lệ |
| Ghi “đã tiếp nhận” nhưng chưa có hàng đợi | Người bệnh biến mất khỏi màn hình phòng | Bằng chứng nhận liên kết mục hàng đợi; đối soát lỗi cập nhật dở dang |
| Cho phép quầy nhận thay phòng không lưu căn cứ | Dấu vết trách nhiệm không đáng tin | Phân quyền rõ; tiếp nhận dự phòng cần cơ chế ủy quyền hoặc xác nhận hợp lệ |
| Đưa toàn bộ hồ sơ vào ghi chú tự do | Lộ thông tin, sai phiên bản, khó kiểm tra quyền | Trường có cấu trúc, liên kết có kiểm soát, dữ liệu tối thiểu |
| Hiểu đã nhận bàn giao là đã phục vụ | Báo cáo hoạt động và viện phí sai | Tách trạng thái hành chính, phục vụ và tài chính |

## 10. Đo lường để phát hiện bàn giao bị rơi

Các chỉ số vận hành nên dựa trên định nghĩa đã thống nhất:

- **Độ trễ xác nhận nhận:** thời điểm nhận nghiệp vụ trừ thời điểm gửi bản hợp lệ. Không dùng thời điểm quầy cuối cùng nhìn thấy phản hồi thay cho thời điểm phòng nhận.
- **Số bàn giao chưa có bằng chứng nhận quá mốc nhắc:** chia theo đích nhận và người đang theo dõi. Mốc nhắc là cấu hình của cơ sở, không phải ngưỡng y khoa.
- **Tỷ lệ gửi lặp được hợp nhất đúng:** số lần gửi lặp hợp lệ không sinh thêm hiệu lực chia cho số lần gửi lặp hợp lệ đã quan sát.
- **Số lượt có trên một hàng đợi hoạt động cùng chặng:** cần điều tra từng trường hợp; không xóa tự động một hàng chỉ để làm đẹp chỉ số.
- **Số bàn giao đã nhận nhưng thiếu hàng đợi tương ứng:** phát hiện cập nhật dở dang hoặc lỗi đồng bộ.
- **Số hồ sơ nhập bù chưa đối soát:** theo dõi sau gián đoạn để không mất trường hợp đã nhận thủ công.

Báo cáo phân biệt lượt gửi, số lần truyền lại, số lần nhận và số lượt khám. Hai lần gửi cùng một bàn giao không làm số lượt đã phục vụ tăng thêm hai.

## Bài thực hành

Các bài độc lập, dùng dữ liệu giả lập, không cộng dồn khoản tiền hay số lượt giữa các bài.

### Bài 1. Đếm đúng và tính đúng thời gian

Lượt `VIS-DEMO-407`, bàn giao `HOF-DEMO-407-01` bản 1 tới phòng 04. Cùng ngày 16/09/2026, múi giờ `+07:00`: quầy gửi lúc 09:00; phòng nhận hợp lệ và tạo `QUE-DEMO-607` lúc 09:01; quầy mất phản hồi, gửi lại cùng khóa/nội dung lúc 09:03; tới 09:05 quầy mới tra cứu được bằng chứng nhận. Không có sự kiện bắt đầu phục vụ.

**Đầu ra:** Lập bảng số lần truyền, số hiệu lực nhận, số lượt và số hàng đợi hoạt động. Tính độ trễ nhận, khoảng thời gian từ nhận đến khi quầy thấy bằng chứng và thời gian từ gửi đến khi quầy biết kết quả. Ghi nhãn hiển thị trước/sau đối soát; nêu có đủ bằng chứng đếm lượt đã phục vụ chưa.

### Bài 2. Tách tài chính khỏi tiếp nhận

Lượt giả lập `VIS-DEMO-406` đã được phòng xác nhận nhận hành chính. Tổng tạm tính 600.000 đồng gồm phần người bệnh dự kiến 200.000 đồng và phía bảo hiểm dự kiến 400.000 đồng. Người bệnh đã nộp 150.000 đồng. Quyền lợi chưa được xác minh xong.

**Đầu ra:** Lập bảng thể hiện các khoản dự kiến, khoản đã thu và phần còn theo dõi; nêu trạng thái tài chính nào chưa thể kết luận. Giải thích vì sao hồ sơ tài chính chưa xong không tự động làm mất hiệu lực bằng chứng phòng đã nhận. Không đưa ra quyết định về quyền lợi thực tế hoặc quyết định chuyên môn.

### Bài 3. Nhận muộn và điều chuyển

Lượt giả lập `VIS-DEMO-405` có bản bàn giao 1 tới phòng 02. Quầy chưa thấy phản hồi. Điều phối dự kiến chuyển sang phòng 06, trong khi phòng 02 vừa ghi nhận nhận bản 1. Chưa có bằng chứng đóng hiệu lực hàng đợi cũ và phòng 06 chưa nhận.

**Đầu ra:** Viết bảng xử lý gồm: lý do không thể sửa đích rồi giữ “Đã nhận”; bằng chứng phải tra cứu; điều kiện kích hoạt hàng đợi mới; đầu mối theo dõi trong khi chuyển; dữ liệu tối thiểu chuyển tới phòng 06 và dữ liệu không nên sao chép. Bổ sung một tiêu chí Given–When–Then cho phản hồi bản 1 đến muộn sau khi bản 2 được lập.

### Bài 4. Thiết kế nhập bù có phân quyền

Ngày 17/09/2026, múi giờ `+07:00`, hệ thống gián đoạn. Theo quy trình dự phòng đã được cơ sở giả lập phê duyệt, quầy giao hành chính lượt `VIS-DEMO-408` tới phòng 07 bằng mã tạm `TMP-DEMO-408`. Đầu mối phòng có quyền ký nhận thực tế lúc 10:20, có mã hàng đợi tạm `QT-DEMO-408`. Lúc 10:35 hệ thống phục hồi; cùng bản xác nhận giấy được nhập hai lần lúc 10:35 và 10:36. Quầy có quyền nhập bù sự kiện gửi, không có quyền xác nhận thay phòng, sửa kết quả hoặc phê duyệt hoàn tiền. Điều phối và phòng phải đối soát bản nhập với xác nhận gốc trước khi chốt bằng chứng điện tử.

**Đầu ra:** Thiết kế bảng ít nhất 5 trường phục vụ đối soát; quy tắc liên kết mã tạm với lượt/hàng đợi chính thức; ma trận cho phép/từ chối ba thao tác của quầy; ba tiêu chí Given–When–Then về thời gian, nhập lặp và vượt quyền. Không bịa giờ gửi hoặc thay người ký nhận bằng người nhập bù; không yêu cầu làm lại hoạt động phục vụ chỉ vì nhập bù.

<details>
<summary>Đáp án gợi ý 4 bài thực hành</summary>

**Bài 1.**

| Chỉ số | Kết quả và lý do |
|---|---|
| Lần truyền yêu cầu | 2, lúc 09:00 và 09:03; tra cứu 09:05 là sự kiện tra cứu, không phải lần gửi bàn giao thứ ba |
| Hiệu lực nhận | 1, bởi lần gửi lại dùng cùng khóa và nội dung |
| Lượt của lần đến | 1: `VIS-DEMO-407`, không sinh lượt mới khi thử lại |
| Hàng đợi hoạt động cùng chặng | 1: `QUE-DEMO-607` |
| Độ trễ nhận nghiệp vụ | 1 phút: 09:01 trừ 09:00 |
| Độ trễ nhìn thấy bằng chứng sau khi nhận | 4 phút: 09:05 trừ 09:01 |
| Thời gian quầy biết kết quả từ lúc gửi | 5 phút: 09:05 trừ 09:00 |

Trước đối soát, quầy hiển thị “Chưa rõ kết quả, đang đối soát”, dù nguồn nhận đã có bằng chứng. Sau đối soát, hiển thị phòng 04 đã nhận hành chính, chờ gọi. Giữ giờ nhận 09:01, không lấy giờ gửi lại hoặc giờ tra cứu thay thế. Không đủ bằng chứng để ghi đã phục vụ; đếm nhận hành chính không thay cho đếm hoạt động khám.

**Bài 2.**

| Khoản | Số tiền | Kết luận được phép |
|---|---:|---|
| Tổng tạm tính | 600.000 đồng | Chưa là quyết toán cuối |
| Người bệnh dự kiến chịu | 200.000 đồng | Một phần phân bổ dự kiến |
| Bảo hiểm dự kiến chịu | 400.000 đồng | Chưa được xác nhận và chưa có bằng chứng đã nhận tiền |
| Đã thu người bệnh | 150.000 đồng | Khoản thu có biên nhận riêng |
| Phần người bệnh còn theo dõi theo giả định | 50.000 đồng | 200.000 trừ 150.000; chưa mặc định là công nợ đã chốt |

200.000 + 400.000 = 600.000 đồng. Không cộng 150.000 đồng đã thu vào tổng phân bổ vì đó là dòng tiền, không phải phần trách nhiệm thứ ba. Không kết luận đã quyết toán, đã thu đủ hoặc bên bảo hiểm chắc chắn chịu 400.000 đồng. Tiếp nhận hành chính, thực hiện dịch vụ và tài chính được quản lý độc lập, có liên kết theo lượt. Việc còn xác minh được giao đúng bộ phận và xử lý song song, không đặt làm rào cản gây chậm chăm sóc.

**Bài 3.**

Xác nhận của phòng 02 chỉ có hiệu lực với đích và phiên bản đã nhận; sửa đích thành phòng 06 rồi giữ dấu nhận sẽ giả tạo trách nhiệm của phòng mới. Cần kiểm tra bằng chứng nhận, mục hàng đợi cũ, các sự kiện hủy/điều chuyển và phiên bản hiện hành. Điều phối phối hợp quầy và phòng đang giữ lượt để có người theo dõi liên tục, hiển thị “Đang điều chuyển”. Chỉ kích hoạt hàng đợi mới khi đã bảo đảm không tạo hai mục hoạt động cùng chặng; phòng 06 cần có xác nhận riêng.

Chuyển mã lượt, định danh phù hợp quyền, mã chặng, bản bàn giao, ngoại lệ cần biết và đích; không sao chép toàn bộ hồ sơ, kết quả hay chi tiết viện phí khi không cần. **Given** bản 2 đã được lập cho phòng 06, **When** phản hồi nhận bản 1 từ phòng 02 đến muộn, **Then** lưu dấu nhận bản 1 trong lịch sử, không dùng nó xác nhận phòng 06 đã nhận và không tạo thêm hàng đợi hoạt động khi hàng đợi cũ chưa được giải quyết. Bởi vì phiên bản mới không xóa được sự kiện nhận thực tế tại đích cũ.

**Bài 4.**

Bảng đối soát có thể gồm `temporaryHandoffId`, `visitId`, chặng, đích, mã xác nhận giấy, người ký nhận, giờ nhận thực tế, người nhập bù, giờ nhập bù, mã hàng đợi tạm, mã chính thức liên kết và kết quả đối soát. Các trường phải đủ chứng minh cùng một sự kiện; không chỉ dựa vào họ tên hoặc giờ nhập gần nhau.

| Thao tác quầy yêu cầu | Quyết định | Lý do |
|---|---|---|
| Nhập bù sự kiện gửi và đính tham chiếu xác nhận gốc theo quyền | Cho phép, chờ đối soát với phòng | Đây là ghi nhận hành chính, không phải quầy tự ký nhận thay |
| Tự xác nhận phòng đã nhận hoặc sửa kết quả | Từ chối; chuyển đầu mối có thẩm quyền | Quyền nhập bù không mở rộng quyền của vai trò; giữ nguyên kết quả và phiên bản |
| Duyệt hoàn tiền | Từ chối; chuyển yêu cầu tới tài chính | Cần quyền phê duyệt và giao dịch riêng, không suy ra đã hoàn từ nhập bù |

Ba tiêu chí nghiệm thu:

1. **Given** xác nhận gốc phòng nhận lúc 10:20, **When** nhập bù lúc 10:35, **Then** giữ giờ nhận 10:20 và giờ ghi nhận 10:35, người ký nhận khác người nhập nếu thực tế khác; giờ gửi chưa biết được ghi là chưa xác định. Không tính độ trễ gửi–nhận khi thiếu giờ gửi.
2. **Given** mã tạm và xác nhận gốc đã đối soát với một lượt/một hàng đợi chính thức, **When** nhập lại cùng chứng từ lúc 10:36, **Then** liên kết lần nhập lặp vào sự kiện gốc, không tạo nhận hay hàng đợi hoạt động thứ hai. Hàng đợi tạm được nối/đóng hiệu lực tương ứng khi chuyển chính thức; không bắt người bệnh xếp lại từ đầu chỉ do nhập bù.
3. **Given** tài khoản quầy chỉ có quyền nhập bù hành chính, **When** yêu cầu sửa kết quả, nhận thay phòng hoặc duyệt hoàn, **Then** từ chối và lưu dấu quyết định quyền, không làm đổi kết quả, người nhận hay giao dịch tiền. Điều phối/phòng đối soát và xác lập bằng chứng đúng quyền từ hồ sơ gốc, không bịa một thao tác điện tử trước đó.

</details>

## Câu hỏi tự kiểm tra

1. Phản hồi HTTP thành công khác bằng chứng phòng nhận hành chính ở điểm nào?
2. Vì sao “một người chỉ có một lượt” không phải quy tắc chống trùng phù hợp cho mọi hoạt động?
3. “Đã nhận hành chính” có chứng minh người bệnh sẵn sàng lâm sàng hoặc đã được khám không? Vì sao?
4. Nếu dùng lại khóa gửi nhưng đổi nội dung, tại sao không nên coi đó là gửi lại hợp lệ?
5. Vì sao phải lưu cả thời điểm xảy ra và thời điểm nhập bù?
6. Có nhiều bản ghi audit của cùng sự kiện ở các hệ thống có đồng nghĩa có nhiều hiệu lực nhận không?

<details>
<summary>Đáp án gợi ý 6 câu hỏi tự kiểm tra</summary>

1. HTTP thành công chỉ cho biết kết quả tương tác kỹ thuật theo hợp đồng API; bằng chứng nhận cần ràng buộc đúng lượt, bản, đích, đầu mối có quyền, giờ nhận và hàng đợi. Một hệ thống có thể đã lưu yêu cầu nhưng phòng chưa nhận trách nhiệm nghiệp vụ.
2. Một người có thể có nhiều lượt hợp lệ khác ngày hoặc khác hoạt động. Cần đối chiếu lần đến/lịch và chặng của lượt đang xét, nếu không sẽ chặn nhầm hoạt động hợp lệ hoặc gộp sai dữ liệu.
3. Không. Đây chỉ là chuyển trách nhiệm hành chính theo phạm vi đã định; quyết định chuyên môn và sự kiện thực hiện dịch vụ có vai trò, bằng chứng và trạng thái riêng.
4. Khóa đại diện cho một yêu cầu đã xác định. Đổi nội dung mà giữ khóa sẽ làm không rõ ai đã nhận dữ liệu nào; cần báo xung đột, rồi sửa qua quy trình có phiên bản và lý do nếu thay đổi là hợp lệ.
5. Hai thời điểm trả lời hai câu hỏi: việc xảy ra lúc nào và hệ thống biết lúc nào. Gộp chúng gây sai đo lường, thứ tự sự kiện và trách nhiệm, đặc biệt trong gián đoạn.
6. Không. Nhiều hệ thống có thể ghi dấu cùng giao dịch để kiểm tra chéo, như bối cảnh được mô tả trong [HL7 FHIR R4 AuditEvent](https://hl7.org/fhir/R4/auditevent.html); phải liên kết bằng mã đối tượng, phiên bản, mã bằng chứng và loại sự kiện. Số dòng audit không thay cho số nhận nghiệp vụ; chỉ kết luận trùng khi có thêm hiệu lực nhận/hàng đợi không hợp lệ.

</details>

## Checklist trước khi xuất bản

- [ ] Tách rõ hồ sơ, lịch, lượt, bàn giao, hàng đợi, chỉ định, kết quả và hồ sơ viện phí; không dùng chung mã hoặc trạng thái thay thế.
- [ ] Gói gửi xác định lượt, chặng, đích, phiên bản, nguồn gửi và khóa chống trùng; không dùng họ tên làm khóa.
- [ ] Bằng chứng nhận có đúng phiên bản, đích, đầu mối có quyền, giờ nhận và một hàng đợi hiệu lực tương ứng.
- [ ] Thử gửi lại cùng yêu cầu trả cùng bằng chứng; thay nội dung cùng khóa bị báo xung đột và không đổi dữ liệu gốc.
- [ ] Ca mất phản hồi giữ đầu mối quầy/điều phối và tra cứu cùng mã; không tự tạo lượt mới hay đổi nguồn nhận thành chưa nhận.
- [ ] Ca đổi phòng giữ lịch sử, không áp dụng phản hồi cũ cho đích mới và không có hai hàng đợi hoạt động cùng chặng.
- [ ] Thử tài khoản quầy nhận thay phòng, sửa kết quả hoặc duyệt hoàn đều bị từ chối ngoài quyền và có dấu vết phù hợp.
- [ ] Log ghi riêng thời điểm sự kiện, thời điểm ghi nhận và chủ thể thực tế; nhập bù không giả thành thao tác điện tử đã xảy ra.
- [ ] Ca dự phòng liên kết mã tạm với lượt/hàng đợi gốc; nhập lặp không nhân đôi công việc, vẫn có đối soát của phòng.
- [ ] Bảng tiền tách phân bổ dự kiến, khoản thu và khoản hoàn thực tế; chưa có giao dịch thì không ghi đã hoàn hoặc bảo hiểm đã trả.
- [ ] Màn hình công cộng và thông điệp chỉ có dữ liệu cần thiết theo quyền; không phát toàn bộ giấy tờ, kết quả hoặc bảng tiền.
- [ ] Trạng thái nhận không tự đổi thành đã khám/đã hoàn tất dịch vụ; vướng hồ sơ, tiền hoặc hệ thống được phối hợp riêng, không tạo chốt chặn tự động cho chăm sóc.

## 11. Kết luận

Bàn giao sẵn sàng phục vụ cần chứng minh được **đúng người, đúng lượt, đúng chặng, đúng đích, đúng phiên bản và có bên nhận chịu trách nhiệm**. Hệ thống phải giữ một hiệu lực nhận khi thông điệp được gửi lại, không đánh đồng mất phản hồi với chưa nhận và không dùng một trạng thái để đại diện cả hành chính, chuyên môn lẫn tiền.

Khi rà soát thiết kế, hãy hỏi: “Nếu phản hồi biến mất ngay sau khi phòng nhận, ai còn theo dõi lượt này và bằng chứng nào giúp hai bên khôi phục cùng một trạng thái?” Nếu chưa trả lời được, quy trình bàn giao vẫn còn khoảng trống trách nhiệm.

## Tài liệu tham khảo

Các trang chính thức dưới đây là bản **FHIR R4 v4.0.1** được chọn làm mốc tra cứu ổn định, không phải tuyên bố về bản FHIR mới nhất. Quy tắc bàn giao, chống trùng, phân quyền và hàng đợi của bài là thiết kế giả lập cần được cơ sở đặc tả; các ví dụ JSON không phải FHIR resource hay một ánh xạ triển khai đã được xác nhận.

1. [HL7 FHIR R4 — Task](https://hl7.org/fhir/R4/task.html). Tra cứu theo dõi trạng thái công việc, bên yêu cầu/bên chịu trách nhiệm và quan hệ giữa công việc với quy trình y tế; không đồng nhất việc hoàn tất bàn giao với hoàn tất dịch vụ.
2. [HL7 FHIR R4 — Encounter](https://hl7.org/fhir/R4/encounter.html). Tra cứu ranh giới giữa lịch hẹn dự kiến và tương tác thực tế, cùng vòng đời lượt; cách xác định lượt cụ thể còn tùy bối cảnh tổ chức.
3. [HL7 FHIR R4 — RESTful API](https://hl7.org/fhir/R4/http.html). Tra cứu đọc bản hiện tại/bản cụ thể, lịch sử và cập nhật có kiểm soát phiên bản; không suy ra cơ chế chống trùng toàn quy trình chỉ từ một phản hồi HTTP.
4. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html). Tra cứu chủ thể, thời điểm hoạt động so với thời điểm ghi log, kết quả sự kiện và quyền truy cập dấu vết; nhiều hệ thống có thể ghi cùng sự kiện, không có nghĩa có nhiều lần nhận nghiệp vụ.
