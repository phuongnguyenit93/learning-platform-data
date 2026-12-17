# Đăng ký nhập viện, xác nhận khoa tiếp nhận người bệnh và bàn giao hồ sơ

> **Trọng tâm bài học:** Theo dõi riêng đăng ký hành chính, xác nhận của đơn vị nhận và xác nhận gói hồ sơ bằng đúng định danh, thế hệ yêu cầu và phiên bản. **Nguyên tắc cốt lõi:** Chỉ chuyển trạng thái khi có bằng chứng đúng đối tượng và đúng quyền; gửi lại, thay đơn vị hoặc cập nhật kết quả không được xóa lịch sử hay làm phát sinh thêm nghĩa vụ tài chính.

## Mục tiêu học tập

- Phân biệt hồ sơ người bệnh, lịch hẹn, lượt khám, đăng ký nhập viện, chỉ định và kết quả bằng khóa tham chiếu riêng.
- Mô tả luồng từ tiếp nhận yêu cầu hành chính đến ACK của đơn vị nhận và ACK của gói bàn giao.
- Kiểm chứng tính hợp lệ của một ACK khi gửi lặp, gửi muộn hoặc thay đổi đơn vị nhận.
- Thiết kế vết phiên bản, quyền đọc/ghi và ngoại lệ mà không xóa lịch sử.
- Đối chiếu nghĩa vụ, tiền đã nhận và tiền chờ hoàn theo từng bên chịu mà không đồng nhất đăng ký thành công với đã thanh toán.

## 1. Phạm vi: hoàn tất hồ sơ hành chính, không quyết định nhập viện

Trong bài này, đăng ký nhập viện là việc tạo và điều phối một **hồ sơ đăng ký hành chính** dựa trên đầu vào đã được cung cấp độc lập. Đích của quy trình là biết rõ đăng ký nào đang có hiệu lực, đơn vị nào đã xác nhận nhận việc, gói hồ sơ phiên bản nào đã được bàn giao và các bên đã xác nhận đến đâu.

> **Giới hạn của mô hình:** Mọi mã, người dùng, đơn vị, dịch vụ và số tiền bên dưới đều giả lập. Quyết định nhập viện là một tham chiếu đầu vào độc lập, được coi là hộp đen: bài học không mô tả nội dung, cách tạo, tiêu chí, mức ưu tiên hay tính phù hợp của quyết định đó. Xác nhận hành chính của khoa không thay thế quyết định chuyên môn và không chứng minh người bệnh đã có mặt, đã được chăm sóc hay đã được bố trí giường. Không dùng nội dung này làm hướng dẫn chẩn đoán, điều trị, pháp lý hoặc tài chính cho một trường hợp thực tế.

Các tên trạng thái và thông điệp ở đây là quy ước của hệ thống học tập, không phải bộ mã chuẩn bắt buộc dùng tại mọi cơ sở.

## 2. Các đối tượng dễ bị nhầm

| Đối tượng | Ý nghĩa trong bài | Không được suy ra từ đối tượng này |
|---|---|---|
| Hồ sơ người bệnh `patientRecordId` | Hồ sơ định danh nghiệp vụ dùng chung trong các lần sử dụng dịch vụ | Không phải một lần nhập viện và không có nghĩa mọi người dùng được đọc mọi dữ liệu |
| Lịch hẹn `appointmentId` | Một đặt chỗ theo lịch, nếu ca giả lập có lịch hẹn | Không tự động là lượt khám hay đăng ký nhập viện |
| Lượt khám `encounterId` | Một ngữ cảnh hoạt động cụ thể đã được hệ thống nguồn cấp mã | Không đồng nhất với hồ sơ người bệnh hoặc yêu cầu đăng ký |
| Tham chiếu quyết định đầu vào `admissionDecisionRef` | Mã opaque do nguồn được cấu hình cung cấp | Không chứa tiêu chí nhập viện; không để bộ phận đăng ký suy luận lại quyết định |
| Đăng ký nhập viện `admissionRegistrationId` | Bản ghi hành chính liên kết các đối tượng và điều phối đơn vị nhận | Không chứng minh đã nhận hồ sơ, người bệnh đã đến hay đã thu đủ tiền |
| Chỉ định dịch vụ `serviceOrderId` | Yêu cầu dịch vụ có định danh và vòng đời riêng | Không tự sinh lại do đăng ký hoặc bàn giao được gửi lại |
| Kết quả `resultId`, `version` | Đối tượng kết quả tham chiếu đến dịch vụ, có lịch sử phiên bản | Không được sửa nội dung chuyên môn từ màn hình đăng ký |
| Gói bàn giao `handoffPackageId`, `version` | Danh mục tài liệu/tham chiếu được gửi đến một đơn vị cụ thể | Không phải bản sao có quyền công khai toàn bộ hồ sơ |
| Sổ nghĩa vụ, thu tiền và hoàn tiền | Các bản ghi tài chính có nguồn, trạng thái và định danh riêng | Không được suy ra đã quyết toán từ ACK tiếp nhận |

Ví dụ: hai lần gửi cùng yêu cầu đăng ký không tạo hai lượt khám. Một lịch hẹn bị trùng cũng không làm hai hồ sơ người bệnh trở thành cùng một người. Mỗi vấn đề phải được xử lý trên đúng đối tượng trước khi thay đổi liên kết.

Với lượt nội trú, hệ thống có thể nhận một mã lượt từ phân hệ có thẩm quyền. Bài không quy định thời điểm chuyên môn tạo lượt; chỉ yêu cầu lưu mã nguồn đã cấp và không tự dựng lượt mới vì thiếu ACK.

## 3. Một đăng ký cần lưu gì?

### 3.1. Định danh, nguồn và phiên bản

Một mô hình tối thiểu cho bài thực hành gồm:

| Nhóm dữ liệu | Ví dụ giả lập | Quy tắc nghiệp vụ |
|---|---|---|
| Khóa đăng ký | `REG-SIM-026` | Bất biến sau khi tạo; không tái sử dụng cho đăng ký khác |
| Khóa chống xử lý lặp | `REQ-SIM-701` | Cùng nguồn và cùng khóa chỉ tạo một hiệu ứng nghiệp vụ |
| Người bệnh và lượt nguồn | `PAT-SIM-021`, `ENC-SIM-088` | Lưu riêng; liên kết sửa đổi phải có vết và lý do |
| Đầu vào độc lập | `DEC-SIM-044` | Chỉ giữ tham chiếu, nguồn và thông tin đối chiếu kỹ thuật cần thiết; không đưa tiêu chí chuyên môn vào đăng ký |
| Phiên bản đăng ký | `registrationVersion = 1` | Tăng khi trường ảnh hưởng tiếp nhận thay đổi; không âm thầm ghi đè |
| Đơn vị nhận | `UNIT-SIM-A` | Gắn với một yêu cầu tiếp nhận cụ thể và thế hệ gửi cụ thể |
| Chủ thể thao tác | `USR-SIM-REG-01` | Lưu tài khoản và vai trò thực hiện, không chỉ tên hiển thị |
| Trạng thái tài chính | Tham chiếu `FIN-SIM-026` | Lấy từ nguồn tài chính; kèm phiên bản và thời điểm cập nhật |
| Lưu vết | Mã sự kiện, thời điểm, lý do, phiên bản trước/sau | Ghi theo sự kiện, tránh nhét toàn bộ hồ sơ vào nhật ký |

Hệ thống đăng ký chỉ kiểm tra những điều kiện hành chính đã được cấu hình cho bài: khóa tham chiếu có tồn tại trong bộ dữ liệu mô phỏng, nguồn có được phép gửi không, người thao tác có quyền không và yêu cầu có bị lặp không. Kiểm tra đó **không đánh giá quyết định nhập viện**.

Nếu thiếu `admissionDecisionRef`, bản nháp được giữ ở trạng thái chờ đầu vào và phát sinh một mục việc hành chính cho vai trò phụ trách. Không tự tạo một quyết định, không suy ra từ lịch hẹn và không đề xuất xử trí người bệnh.

### 3.2. Trạng thái tổng hợp không phải một cột “đã xong”

Cần ít nhất ba trục độc lập:

1. **Đăng ký hành chính:** `DRAFT → REGISTERED`, hoặc chuyển `CANCELLED` bởi vai trò được phép theo quy trình giả lập.
2. **Xác nhận đơn vị nhận:** `NOT_SENT → AWAITING_ACK → ACCEPTED` hoặc `NEEDS_ADMIN_REVIEW`; yêu cầu cũ có thể là `SUPERSEDED` khi được thay thế có lưu vết.
3. **Bàn giao hồ sơ:** `NOT_PREPARED → READY → SENT → ACKNOWLEDGED`; nếu có cập nhật liên quan thì đặt `UPDATE_REQUIRED` cho lần bàn giao kế tiếp.

Trạng thái tiền nằm ngoài ba trục này. Có thể đồng thời có:

```text
Đăng ký hành chính: REGISTERED
Đơn vị nhận: ACCEPTED, request RCV-SIM-011, generation 1
Bàn giao: SENT, package PKG-SIM-026 version 1, chưa có ACK nghiệp vụ
Tài chính: có nghĩa vụ đang mở; nguồn FIN-SIM-026 version 3
```

Cách hiển thị này chính xác hơn nhãn “nhập viện hoàn tất”. Ngay cả `ACKNOWLEDGED` cũng chỉ có nghĩa đơn vị nhận đã xác nhận gói hồ sơ hành chính theo phạm vi đã thống nhất, không xác nhận việc chăm sóc hoặc sự hiện diện thực tế.

## 4. Vai trò và quyền đối với từng phần thông tin

Các vai trò sau được đặt cho môi trường giả lập, không mô tả chức danh bắt buộc của cơ sở thực tế.

| Vai trò | Được thực hiện trong bài | Không được thực hiện từ quyền này |
|---|---|---|
| Nhân viên đăng ký | Tạo bản nháp, gửi đăng ký, theo dõi ACK, sửa trường hành chính được phân quyền | Tạo hoặc diễn giải quyết định chuyên môn; sửa kết quả; tự xác nhận thay khoa |
| Điều phối hành chính | Gửi lại có kiểm soát, xử lý hàng đợi ngoại lệ, yêu cầu thay đơn vị theo đầu vào được phê duyệt riêng | Chọn nơi tiếp nhận bằng tiêu chí lâm sàng; xóa ACK cũ |
| Đại diện đơn vị nhận | Đọc phần thông tin được cấp cho nhiệm vụ; ACK yêu cầu và gói hồ sơ gửi đúng đơn vị mình | ACK cho đơn vị khác; xem mặc định mọi hồ sơ của người bệnh |
| Quản trị định danh | Đối chiếu và lập đề nghị xử lý hồ sơ trùng theo luồng riêng | Gộp tự động chỉ vì hai yêu cầu đăng ký có dữ liệu giống nhau |
| Bộ phận tài chính | Cập nhật bút toán, phân bổ trách nhiệm và trạng thái thu/hoàn trong phân hệ nguồn | Sửa hoặc hủy xác nhận tiếp nhận để biểu thị thiếu tiền |
| Người rà soát được phân công | Xem lịch sử và bằng chứng phù hợp với nhiệm vụ | Truy cập không giới hạn vào nội dung chuyên môn hoặc dữ liệu không liên quan |

Một người có quyền thấy mã gói bàn giao chưa chắc được mở từng tài liệu trong gói. Phải kiểm tra quyền ở thời điểm mở tài liệu, không chỉ khi tạo đường dẫn. Quyền theo nhiệm vụ có phạm vi đối tượng, đơn vị, hành động và thời hạn được cấu hình; việc phát hành gói mới không tự kéo dài mọi quyền cũ.

Khi thay đơn vị nhận, vô hiệu quyền do nhiệm vụ cũ cấp theo chính sách mô phỏng; các quyền độc lập khác vẫn phải được đánh giá riêng. Không giả định rằng đổi một trường đơn vị đã thu hồi toàn bộ quyền hoặc đã xóa các bản dữ liệu từng được truy cập. Ghi nhận thao tác và ngoại lệ để rà soát.

## 5. Luồng đăng ký, xác nhận và bàn giao

### 5.1. Luồng chính

1. **Nhận yêu cầu hành chính.** Tiếp nhận khóa yêu cầu từ nguồn, tham chiếu hồ sơ, lượt nguồn và quyết định độc lập. Kiểm tra quyền, cấu trúc và tham chiếu trong bộ dữ liệu giả lập.
2. **Kiểm tra xử lý lặp.** Nếu cùng nguồn, cùng khóa và cùng nội dung nghiệp vụ đã được nhận thì trả lại `REG-SIM-026` hiện có. Nếu khóa giống nhưng nội dung khác, tạo ngoại lệ xung đột, không cập nhật âm thầm.
3. **Ghi đăng ký.** Tạo phiên bản đăng ký và sự kiện `RegistrationRecorded` một cách nhất quán. Chưa đánh dấu đơn vị đã tiếp nhận.
4. **Gửi yêu cầu đến đơn vị được đầu vào phân công.** Tạo `receivingRequestId`, lưu thế hệ gửi, đơn vị, phiên bản đăng ký được gửi và trạng thái `AWAITING_ACK`.
5. **Nhận ACK nghiệp vụ của đơn vị.** Kiểm tra tương quan và quyền; nếu hợp lệ thì ghi `ACCEPTED`. ACK vận chuyển đơn thuần không đủ cho bước này.
6. **Lập gói hồ sơ hành chính.** Đóng băng danh mục tài liệu/tham chiếu theo phiên bản, ghi dấu kiểm tra tính toàn vẹn và quyền truy cập. Không tự sao chép toàn bộ kết quả hay hồ sơ.
7. **Gửi gói bàn giao.** Ghi riêng trạng thái vận chuyển và trạng thái chờ ACK nghiệp vụ. Nếu gửi lại do lỗi đường truyền, giữ cùng khóa nghiệp vụ của lần gửi đó.
8. **Nhận ACK gói.** Đối chiếu mã gói, phiên bản, đơn vị và lần gửi còn hiệu lực; lưu người xác nhận và các mục còn thiếu nếu có.
9. **Tổng hợp kết quả hành chính.** Chỉ hiển thị “bàn giao hồ sơ đã được xác nhận” khi các điều kiện hành chính trong mục 10 được thỏa mãn. Trạng thái viện phí vẫn thể hiện độc lập.

```mermaid
sequenceDiagram
    participant S as Nguồn hành chính giả lập
    participant R as Phân hệ đăng ký
    participant U as Đơn vị nhận được phân công
    participant H as Kho gói bàn giao
    participant P as Thành phần kiểm tra quyền
    S->>R: Yêu cầu + khóa chống lặp + tham chiếu đầu vào
    R->>P: Kiểm tra quyền gửi và phạm vi tham chiếu
    P-->>R: Kết quả cho phép theo nhiệm vụ giả lập
    R->>R: Kiểm tra khóa và liên kết
    R-->>S: Mã đăng ký và phiên bản
    R->>U: Yêu cầu tiếp nhận + thế hệ gửi
    U-->>R: ACK nghiệp vụ đúng yêu cầu
    R->>H: Tạo manifest gói phiên bản 1
    H-->>R: Mã gói và dấu kiểm tra toàn vẹn
    R->>U: Gửi gói phiên bản 1
    U-->>R: ACK gói phiên bản 1
    R-->>S: Trạng thái hành chính đã xác nhận bàn giao
```

Sơ đồ chỉ mô tả trao đổi thông tin. Đường mũi tên không đại diện cho vận chuyển người bệnh, chỉ định chuyên môn hay phân bổ giường.

### 5.2. Khi đơn vị nhận chưa ACK

`AWAITING_ACK` là trạng thái nghiệp vụ bình thường có thể quan sát được, không phải bằng chứng hệ thống đã mất dữ liệu. Màn hình phải hiện yêu cầu nào đang chờ, lần gửi nào còn hiệu lực và vai trò nào đang phụ trách hàng đợi.

Hết hạn phản hồi hành chính theo cấu hình giả lập chỉ tạo một mục việc nhắc kiểm tra hoặc một cảnh báo hàng đợi. Không chuyển sang `ACCEPTED`, không tự thay đơn vị và không đánh giá mức ưu tiên của người bệnh. Nếu nguồn phân công cung cấp thay đổi hợp lệ, luồng thay yêu cầu ở mục 6 mới được thực hiện.

## 6. ACK đúng yêu cầu, đúng phiên bản, đúng chủ thể

### 6.1. Hai loại xác nhận khác nhau

- **Xác nhận vận chuyển:** hệ thống nhận được thông điệp hoặc lưu thành công vào hàng đợi. Có thể do phần mềm phát ra.
- **ACK nghiệp vụ:** chủ thể/tiến trình được cấu hình có thẩm quyền tại đơn vị nhận xác nhận một yêu cầu hoặc một gói xác định.

Mã phản hồi thành công từ API không mặc nhiên là ACK nghiệp vụ. Thiết kế cần ghi rõ sự kiện nào thể hiện từng loại xác nhận.

Một ACK tiếp nhận giả lập cần tương quan tối thiểu với:

```json
{
  "messageId": "MSG-SIM-909",
  "eventType": "ReceivingRequestAcknowledged",
  "admissionRegistrationId": "REG-SIM-026",
  "registrationVersion": 1,
  "receivingRequestId": "RCV-SIM-011",
  "generation": 1,
  "targetUnitId": "UNIT-SIM-A",
  "outcome": "ACCEPTED",
  "actorId": "USR-SIM-A-02",
  "correlationId": "COR-SIM-026"
}
```

Đây là hợp đồng sự kiện tự đặt cho bài, không phải ví dụ thông điệp của một chuẩn trao đổi y tế. Thời điểm tạo, thời điểm hệ thống nhận và nguồn phát được lưu bổ sung để đối chiếu, không dùng đồng hồ phía gửi làm bằng chứng duy nhất về thứ tự hiệu lực.

### 6.2. Các điều kiện chấp nhận ACK

ACK chỉ được áp dụng khi đồng thời thỏa mãn:

- Bản đăng ký chưa bị hủy hoặc thay thế theo luồng hành chính có lưu vết.
- `receivingRequestId` và `generation` khớp yêu cầu đang có hiệu lực.
- Đơn vị trong ACK là đơn vị đích của yêu cầu, người/tiến trình gửi có quyền xác nhận đúng đối tượng đó.
- Phiên bản đăng ký khớp ảnh chụp đã gửi cho yêu cầu; nếu đã có thay đổi ảnh hưởng tiếp nhận thì phải xử lý phiên bản mới trước.
- Thông điệp chưa được áp dụng hoặc là bản lặp có nội dung tương đương của kết quả đã lưu.

ACK sai đơn vị hoặc sai thế hệ vẫn có thể được lưu vào lịch sử tiếp nhận thông điệp để truy vết, nhưng không làm đổi trạng thái hiện hành. Phải phân biệt rõ “đã nhận thông điệp” và “đã áp dụng xác nhận”.

### 6.3. Gửi lại, xung đột và đổi đơn vị

| Tình huống giả lập | Xử lý hành chính |
|---|---|
| ACK cùng `messageId` đến hai lần | Trả lại kết quả xử lý trước; không tạo thêm sự kiện chuyển trạng thái |
| Hai thông điệp khác mã nhưng cùng yêu cầu, cùng kết quả đã xác nhận | Xem là thông điệp lặp nghiệp vụ theo hợp đồng; giữ liên kết vết gửi, không cộng thêm một lần tiếp nhận |
| Cùng khóa yêu cầu nhưng dữ liệu khác | Đưa vào hàng đợi xung đột; không coi là lần gửi lại hợp lệ |
| ACK yêu cầu cũ đến sau khi đã thay đơn vị | Ghi nhận ACK muộn, không ghi đè yêu cầu hiện hành |
| Phản hồi `NEEDS_ADMIN_REVIEW` | Ghi lý do hành chính và mục việc cần bổ sung; không diễn giải là kết luận chuyên môn |
| Hai người cùng cập nhật đăng ký | Kiểm tra phiên bản kỳ vọng; một thao tác xung đột phải đọc lại thay vì thắng theo lần ghi cuối |

Ví dụ: ban đầu yêu cầu `RCV-SIM-011` thế hệ 1 gửi đến `UNIT-SIM-A`. Sau đó nguồn phân công độc lập cung cấp thay đổi đã được phê duyệt cho `UNIT-SIM-B`. Hệ thống tạo đăng ký phiên bản 2, đánh dấu yêu cầu cũ `SUPERSEDED` và tạo `RCV-SIM-012` thế hệ 2. ACK của A đến muộn không thể xác nhận thay cho B.

Việc thay đơn vị trong ví dụ là cập nhật hành chính theo đầu vào đã có, không phải hệ thống đăng ký tự quyết định khoa tiếp nhận. Nếu yêu cầu cũ từng được ACK, giữ nguyên bằng chứng ACK đó và ghi thêm sự kiện thay thế; không sửa lịch sử thành “chưa từng xác nhận”.

## 7. Gói bàn giao: danh mục có phiên bản thay vì một thư mục không kiểm soát

### 7.1. Nội dung manifest

Manifest là danh mục mô tả gói hồ sơ, có thể gồm:

| Trường | Vai trò |
|---|---|
| Mã gói và phiên bản | Phân biệt gói `PKG-SIM-026` phiên bản 1 với phiên bản 2 |
| Mã đăng ký và yêu cầu tiếp nhận | Biết gói phục vụ đăng ký nào và thế hệ nhận nào |
| Đơn vị gửi, đơn vị nhận | Tránh ACK nhầm đích khi đã thay phân công |
| Danh sách mục | Mỗi mục có mã, loại, tham chiếu nguồn, phiên bản và tính bắt buộc trong cấu hình giả lập |
| Dấu kiểm tra toàn vẹn | Đối chiếu manifest đã gửi với manifest được xác nhận; không thay thế kiểm tra quyền |
| Trạng thái quyền | Chính sách/phạm vi cấp quyền và kết quả kiểm tra truy cập phù hợp |
| Bằng chứng gửi và nhận | Mã lần gửi, vận chuyển, ACK nghiệp vụ, người thực hiện, thời điểm và lý do |

Danh mục có thể chỉ giữ tham chiếu đến kết quả ở kho nguồn, không chứa nội dung kết quả. Khi bên nhận cần mở một đối tượng, kho nguồn vẫn đánh giá quyền riêng của đối tượng đó.

Danh sách mục bắt buộc chỉ là cấu hình học tập do đề bài cung cấp. Không dùng việc có hay thiếu một tài liệu trong manifest để xây dựng tiêu chí nhập viện hoặc lời khuyên chuyên môn.

### 7.2. Bàn giao thiếu hoặc có thay đổi

Nếu bên nhận báo không mở được một tham chiếu, ghi lỗi đúng mục và kiểm tra lại quyền hoặc khả năng truy cập. Không giải quyết bằng cách gửi ảnh hồ sơ ra kênh ngoài hệ thống hay cấp quyền rộng cho toàn đơn vị.

Nếu một kết quả nguồn được phát hành bản điều chỉnh, phân hệ đăng ký chỉ nhận sự kiện về phiên bản và quan hệ thay thế. Nó không sửa nội dung kết quả. Gói đã gửi được giữ bất biến, tạo gói phiên bản mới có liên kết đến phiên bản mới nhất được nguồn cho phép phát hành; đánh dấu cần xác nhận bản cập nhật.

Ví dụ:

```text
PKG-SIM-026 v1 → tham chiếu RES-SIM-033 v1 → ACK gói v1 đã lưu
Nguồn phát hành RES-SIM-033 v2, quan hệ replaces = v1
PKG-SIM-026 v2 → tham chiếu RES-SIM-033 v2 → chờ ACK gói v2
```

ACK của gói v1 vẫn có giá trị làm bằng chứng “đã xác nhận gói v1”, nhưng không được hiển thị thành “đã nhận bản cập nhật v2”. Màn hình nguồn có trách nhiệm thể hiện bản hiện hành và lịch sử theo quyền; không để đường dẫn “bản mới nhất” làm mất khả năng chứng minh gói cũ từng chứa phiên bản nào.

## 8. Trạng thái viện phí: tách nghĩa vụ, tiền đã nhận và tiền hoàn

Đăng ký và bàn giao có thể tham chiếu ảnh chụp tài chính gồm phiên bản, nguồn và thời điểm cập nhật. Không để nhãn `REGISTERED`, `ACCEPTED` hay `ACKNOWLEDGED` thay cho trạng thái thu tiền.

Phân biệt:

- **Giá trị dịch vụ có hiệu lực:** tổng giá trị còn được ghi nhận sau các điều chỉnh đã được nguồn xác nhận.
- **Phần từng bên chịu:** phân bổ giả lập giữa người bệnh và bên bảo trợ/bảo hiểm. Trong bài này, phân bổ là dữ liệu đầu vào đã xác nhận, không tính từ quy tắc quyền lợi thực tế.
- **Khoản đã nhận:** có giao dịch xác nhận thành công, phân bổ vào đúng nghĩa vụ. Tiền tạm thu chưa phân bổ phải được thể hiện riêng.
- **Khoản hoàn:** yêu cầu hoàn, hoàn đang xử lý và hoàn đã xác nhận là ba sự kiện khác nhau. Yêu cầu hoàn chưa làm giảm tiền thực nhận.
- **Còn phải thu hoặc chênh lệch cần xử lý:** tính từ nghĩa vụ có hiệu lực và các khoản đã phân bổ; không lấy tổng dịch vụ trừ một số tiền thu không rõ thuộc bên nào.

Không đặt điều kiện tự động “còn nợ thì không tiếp nhận” hoặc “ACK xong thì đã được bảo hiểm chấp nhận”. Nếu một quy tắc vận hành cần áp dụng trong một hệ thống thực, nó phải được xác lập ở phạm vi công việc khác với đầu vào và thẩm quyền phù hợp; bài này không đề xuất quy tắc đó.

### Ví dụ đối chiếu giả lập sau hủy một phần dịch vụ đã thu tiền

Dữ kiện ban đầu từ sổ mô phỏng `FIN-SIM-026 v1`:

| Chỉ tiêu | Tổng | Người bệnh | Bên bảo trợ giả lập |
|---|---:|---:|---:|
| Nghĩa vụ ban đầu | 1.000.000 | 400.000 | 600.000 |
| Tiền đã nhận, đã phân bổ | 600.000 | 400.000 | 200.000 |
| Còn phải thu ban đầu | 400.000 | 0 | 400.000 |

Nguồn dịch vụ và tài chính gửi bản điều chỉnh đã xác nhận: hủy một phần trị giá 250.000 đồng, giảm nghĩa vụ người bệnh 100.000 đồng và bên bảo trợ 150.000 đồng. Không suy ra tỷ lệ này từ hợp đồng thật; đây là dữ kiện đã cho. Sự kiện hủy tạo liên kết đến dịch vụ và bản ghi điều chỉnh gốc, không xóa giao dịch thu ban đầu.

Sau khi **hoàn 100.000 đồng cho người bệnh đã được xác nhận thành công**, ảnh chụp mới là:

| Chỉ tiêu | Tổng | Người bệnh | Bên bảo trợ giả lập |
|---|---:|---:|---:|
| Nghĩa vụ còn hiệu lực | 750.000 | 300.000 | 450.000 |
| Tiền thực nhận ròng đã phân bổ | 500.000 | 300.000 | 200.000 |
| Còn phải thu | 250.000 | 0 | 250.000 |

Đối chiếu trong phạm vi ca: `750.000 = 500.000 + 250.000`. Riêng người bệnh: `400.000 đã nhận − 100.000 đã hoàn = 300.000`. Riêng bên bảo trợ: `450.000 nghĩa vụ − 200.000 đã nhận = 250.000 còn phải thu`.

Khi hoàn còn đang chờ, chưa dùng bảng sau hoàn: tiền thực nhận vẫn là 600.000 đồng; có 100.000 đồng chênh lệch người bệnh chờ hoàn và 250.000 đồng bên bảo trợ còn phải thu. Trạng thái đó không được rút gọn thành “còn phải thu tổng 150.000” vì sẽ bù trừ hai bên khác nhau.

Phân hệ đăng ký chỉ hiển thị bản tài chính có nguồn. Người chỉ được xem trạng thái tổng hợp không mặc nhiên được xem phân bổ chi tiết. Mọi thay đổi tiền ở ví dụ không làm phát sinh thêm đăng ký, không thu hồi ACK hồ sơ cũ và không tự xác nhận gói mới.

## 9. Sản phẩm mẫu: ca xuyên suốt và các nhánh kiểm chứng

### 9.1. Đầu vào của ca

Tất cả mã sau là dữ liệu học tập, không gắn với người bệnh thật:

```text
Hồ sơ: PAT-SIM-021
Lịch hẹn nguồn: APT-SIM-053
Lượt nguồn: ENC-SIM-088
Tham chiếu quyết định độc lập: DEC-SIM-044
Khóa yêu cầu đăng ký: REQ-SIM-701
Đơn vị đầu vào phân công: UNIT-SIM-A
Dịch vụ nguồn: ORD-SIM-077
Kết quả nguồn: RES-SIM-033 v1
Nguồn tài chính: FIN-SIM-026 v1, số liệu tại mục 8
```

Các nhánh dưới đây là các thử nghiệm riêng từ ảnh chụp phù hợp, không cộng dồn thành một chuỗi quyết định cho người bệnh.

### 9.2. Nhánh A: đăng ký và bàn giao bình thường

- Gửi `REQ-SIM-701`, hệ thống trả `REG-SIM-026 v1`.
- Tạo `RCV-SIM-011 generation 1` cho `UNIT-SIM-A`; trạng thái chờ ACK.
- Chủ thể có quyền tại A ACK đúng yêu cầu; lưu bằng chứng xác nhận.
- Tạo `PKG-SIM-026 v1`, trong đó mục kết quả là tham chiếu `RES-SIM-033 v1`; quyền mở vẫn do nguồn đánh giá.
- Bên nhận ACK đúng gói v1. Màn hình thể hiện bàn giao hồ sơ đã được xác nhận, tài chính vẫn có 400.000 đồng bên bảo trợ còn phải thu theo bản v1.

Kết quả mong đợi: một đăng ký, một yêu cầu hiện hành, một gói đã ACK; không tạo thêm dịch vụ, kết quả hoặc giao dịch thu tiền.

### 9.3. Nhánh B: gửi lặp và lịch hẹn trùng

Gửi lại nguyên `REQ-SIM-701` hai lần: cả hai phản hồi phải chỉ đến `REG-SIM-026`; không phát sinh thêm đăng ký và không tạo thêm lượt nguồn.

Nếu phát hiện lịch hẹn thứ hai có dấu hiệu trùng, tạo ngoại lệ ở phân hệ lịch hẹn và đối chiếu theo luồng riêng. Không xóa lịch hẹn, hủy đăng ký hoặc gộp người bệnh chỉ từ phát hiện đó. Đăng ký tham chiếu lịch hẹn nào phải có bằng chứng thay đổi rõ ràng nếu cần cập nhật.

### 9.4. Nhánh C: hồ sơ trùng có đề nghị gộp

Phát hiện `PAT-SIM-022` nghi trùng với `PAT-SIM-021`. Cờ nghi trùng chưa đủ để thay `patientRecordId` trên đăng ký. Luồng định danh riêng phải có người rà soát, người phê duyệt phù hợp, sự kiện gộp và ánh xạ mã cũ sang mã còn hiệu lực trước khi cập nhật liên kết.

Sau sự kiện gộp đã được phê duyệt, đăng ký giữ vết mã tham chiếu trước và sau; không tạo thêm đăng ký để “chuyển hồ sơ”. Nếu cập nhật liên kết ảnh hưởng gói đã gửi, lập phiên bản mới và yêu cầu ACK lại phần cập nhật. Các khoản thu và kết quả vẫn theo mã nguồn của chúng, được truy vết qua ánh xạ, không nhân đôi theo hai hồ sơ.

### 9.5. Nhánh D: ACK cũ sau thay phân công

Từ trạng thái chờ yêu cầu đầu tiên, nhận đầu vào thay phân công hợp lệ sang B và tạo yêu cầu thế hệ 2. Sau đó ACK của A thế hệ 1 đến. Kết quả mong đợi: thông điệp được ghi nhận là muộn/không áp dụng, yêu cầu B vẫn chờ ACK. Chỉ ACK hợp lệ của B mới xác nhận yêu cầu hiện hành.

### 9.6. Nhánh E: dịch vụ hủy và hoàn tiền

Áp dụng đúng dữ kiện điều chỉnh ở mục 8. Trước khi nguồn xác nhận hoàn thành công, màn hình phải phân biệt chênh lệch chờ hoàn của người bệnh và khoản còn phải thu từ bên bảo trợ. Sau hoàn, hiển thị 500.000 đồng ròng đã nhận và 250.000 đồng còn phải thu. Không thay đổi ACK tiếp nhận khoa để biểu thị trạng thái tiền.

### 9.7. Nhánh F: kết quả có bản điều chỉnh

Nguồn phát hành `RES-SIM-033 v2`, giữ quan hệ với v1. Bài không đọc hoặc diễn giải nội dung kết quả. Tạo `PKG-SIM-026 v2` cho phiên bản mới được phép phát hành. Khi chỉ có ACK v1, trạng thái phải nói “gói v1 đã xác nhận, bản cập nhật v2 đang chờ”, không nói toàn bộ hồ sơ hiện hành đã được bàn giao xong.

### 9.8. Đầu ra hoàn chỉnh và các quyết định thiết kế

Để nhánh A tự kiểm chứng được, cấu hình học tập của nhánh này yêu cầu manifest gồm đúng hai mục: tham chiếu bản đăng ký v1 và tham chiếu kết quả nguồn v1. Đây không phải danh mục hồ sơ bắt buộc cho một ca nhập viện thực tế. Bộ dữ liệu giả lập cho phép chủ thể `USR-SIM-A-02` xác nhận yêu cầu, xác nhận gói và mở hai mục đó trong nhiệm vụ tại A; mỗi thao tác vẫn phải kiểm tra quyền riêng tại thời điểm thực hiện.

**Ảnh chụp đầu ra của nhánh A sau hai ACK nghiệp vụ:**

| Thành phần đầu ra | Giá trị và bằng chứng phải lưu |
|---|---|
| Đăng ký | `REG-SIM-026 v1`, trạng thái `REGISTERED`, khóa nguồn `REQ-SIM-701`; liên kết `PAT-SIM-021`, `APT-SIM-053`, `ENC-SIM-088`, `DEC-SIM-044`; quyết định chỉ là tham chiếu opaque |
| Yêu cầu nhận hiện hành | `RCV-SIM-011`, thế hệ 1, ảnh chụp đăng ký v1, đích `UNIT-SIM-A`, trạng thái `ACCEPTED` |
| Bằng chứng ACK yêu cầu | Thông điệp `MSG-SIM-909` theo mẫu mục 6.1, người xác nhận `USR-SIM-A-02`, đúng đích và thế hệ; nguồn và thời điểm nhận do hệ thống mô phỏng ghi |
| Manifest gói hiện hành | `PKG-SIM-026 v1`, thuộc `REG-SIM-026 v1` và `RCV-SIM-011` thế hệ 1, đích A; hai mục lần lượt tham chiếu `REG-SIM-026 v1` và `RES-SIM-033 v1`; bản manifest đã gửi và dấu kiểm tra toàn vẹn được giữ nguyên |
| Bằng chứng ACK gói | `MSG-SIM-910`, loại `HandoffPackageAcknowledged` tự đặt, chỉ đến `PKG-SIM-026 v1`, `RCV-SIM-011` thế hệ 1, đích A, người xác nhận `USR-SIM-A-02`; kết quả `ACKNOWLEDGED` sau kiểm tra tương quan và quyền |
| Tài chính độc lập | `FIN-SIM-026 v1`: nghĩa vụ người bệnh 400.000, bên bảo trợ 600.000; đã nhận tương ứng 400.000 và 200.000; bên bảo trợ còn phải thu 400.000 đồng. Không áp dụng số sau hoàn của nhánh E vào nhánh A |
| Màn hình và nhật ký | Hiện riêng `REGISTERED`, đơn vị `ACCEPTED`, gói v1 `ACKNOWLEDGED` và khoản phải thu; chuỗi tạo đăng ký → gửi yêu cầu → ACK yêu cầu → tạo/gửi gói → ACK gói truy ngược được qua `COR-SIM-026`, chủ thể, nguồn và thời điểm từng sự kiện |

Tên thông điệp bổ sung trong bảng là hợp đồng mô phỏng, không phải mã chuẩn HL7. Hệ thống không cần đọc nội dung quyết định hay nội dung kết quả để xây dựng đầu ra hành chính này. Dấu kiểm tra toàn vẹn được tính từ manifest thực tế trong môi trường thử, không thay bằng một chuỗi tự bịa.

**Bộ quy tắc nghiệm thu Given–When–Then cho sản phẩm mẫu:**

| Mã | Given — dữ kiện ban đầu | When — sự kiện | Then — kết quả quan sát được |
|---|---|---|---|
| AC01 | Đầu vào nhánh A hợp lệ, hai mục được phép truy cập | Gửi đăng ký, nhận ACK yêu cầu rồi ACK gói đúng tương quan | Thu được ảnh chụp đầu ra ở trên; có đúng một đăng ký và không thêm giao dịch tiền |
| AC02 | `REQ-SIM-701` đã tạo `REG-SIM-026` | Gửi lại cùng nguồn, khóa và nội dung | Trả cùng mã; số đăng ký, lượt nguồn và giao dịch thu không tăng |
| AC03 | Nhánh D đã chuyển sang `RCV-SIM-012` thế hệ 2 tại B | Nhận ACK của A thế hệ 1 | Ghi nhận không áp dụng; yêu cầu B vẫn chờ, không hồi phục quyền do nhiệm vụ A cũ cấp |
| AC04 | Nhánh F đã phát hành gói v2 nhưng chỉ có ACK v1 | Tổng hợp trạng thái bàn giao | Giữ vết v1; hiển thị v2 đang chờ, không báo gói hiện hành đã được xác nhận |
| AC05 | Một chủ thể được thấy danh mục nhưng không có quyền mở mục kết quả | Chủ thể đó mở tham chiếu kết quả | Từ chối đúng mục và lưu sự kiện truy cập; không gửi bản sao ngoài hệ thống để vượt quyền |

**Vì sao chọn thiết kế này:**

1. **Đăng ký và yêu cầu nhận có khóa riêng:** đăng ký giữ danh tính ổn định, còn yêu cầu có thế hệ để thay phân công mà không nhận nhầm ACK cũ. Vì vậy xung đột được gắn đúng yêu cầu thay vì xóa cả đăng ký.
2. **Hai ACK chứng minh hai cam kết khác nhau:** nhận việc không đồng nghĩa đã nhận đủ danh mục hồ sơ. Tách ACK yêu cầu và ACK gói giúp chỉ rõ mốc nào còn thiếu, không dùng mã phản hồi mạng để lấp mốc nghiệp vụ.
3. **Manifest đóng băng tham chiếu có phiên bản:** bản đã gửi có thể tái đối chiếu sau điều chỉnh kết quả hoặc gộp hồ sơ được phê duyệt. Gói mới bổ sung bằng chứng mới, không sửa ngược bằng chứng v1.
4. **Nguồn quyền và nguồn tiền độc lập:** thấy danh mục không mặc nhiên được mở nội dung; ACK hồ sơ không chứng minh đã thanh toán. Tách hai nguồn tránh vừa vượt quyền vừa che khoản phải thu/chờ hoàn của từng bên.

## 10. Điều kiện nghiệm thu luồng hành chính

Một đăng ký chỉ được ghi nhận đạt mốc **bàn giao hồ sơ đã được xác nhận** trong mô hình này khi:

1. Mã đăng ký duy nhất, đầu vào và nguồn tham chiếu truy vết được; không còn xung đột định danh chặn xử lý theo cấu hình của bài.
2. Yêu cầu tiếp nhận hiện hành có ACK hợp lệ của đúng đơn vị, đúng thế hệ và đúng ảnh chụp đăng ký.
3. Manifest gói hiện hành đủ các mục hành chính bắt buộc theo cấu hình giả lập hoặc có ngoại lệ được phê duyệt đúng phạm vi.
4. ACK gói khớp mã gói, phiên bản và đơn vị nhận; chưa có bản cập nhật liên quan bị bỏ sót.
5. Quyền truy cập được kiểm tra theo nhiệm vụ; không phát hành đường dẫn vượt phạm vi người nhận.
6. Các lần gửi lại, thay thế, sửa liên kết và thông điệp không áp dụng đều có vết.

Trạng thái tiền được hiển thị từ bản nguồn hiện có với phần từng bên chịu và các khoản đang chờ, nhưng **không nằm trong điều kiện tự động quyết định nhập viện**. Mốc nghiệm thu trên chỉ dành cho hồ sơ hành chính của bài học.

### Bảng kiểm thử kết quả quan sát được

| Mã thử | Đầu vào | Kết quả cần thấy |
|---|---|---|
| T01 | Cùng khóa, cùng nội dung gửi lại | Cùng mã đăng ký; không thêm hiệu ứng nghiệp vụ |
| T02 | Cùng khóa, nội dung khác | Ngoại lệ xung đột; bản hiện hành không bị ghi đè |
| T03 | ACK đúng mã nhưng sai đơn vị | Không xác nhận yêu cầu; có vết không áp dụng |
| T04 | ACK thế hệ cũ sau thay phân công | Không đổi thế hệ hiện hành |
| T05 | Chỉ có phản hồi vận chuyển thành công | Vẫn chờ ACK nghiệp vụ |
| T06 | ACK gói v1 khi gói v2 đang chờ | Giữ bằng chứng v1; v2 chưa hoàn tất |
| T07 | Mở tài liệu ngoài quyền nhiệm vụ | Từ chối truy cập đúng phạm vi, ghi vết tối thiểu cần thiết |
| T08 | Hủy một phần dịch vụ đã thu | Có bản điều chỉnh và trạng thái hoàn riêng, không xóa thu cũ |
| T09 | Chỉ phát hiện nghi trùng hồ sơ | Chưa gộp, chưa tự đổi khóa người bệnh |
| T10 | Hai cập nhật cùng phiên bản kỳ vọng | Một thao tác xung đột được báo rõ, không mất thay đổi |

## Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Cách sửa trong phạm vi bài |
|---|---|---|
| Dùng một cờ `admitted = true` cho mọi thứ | Không biết đã đăng ký, khoa nhận hay hồ sơ nhận | Tách ba trục hành chính và trạng thái tài chính |
| Một ACK áp dụng cho cả yêu cầu và gói hồ sơ | Thiếu tài liệu nhưng màn hình vẫn báo xong | Hai loại ACK, tương quan riêng theo đối tượng và phiên bản |
| Nhận thành công HTTP là khoa đã nhận việc | Bỏ sót hàng đợi chờ xác nhận nghiệp vụ | Lưu riêng vận chuyển và ACK nghiệp vụ |
| Đổi khoa bằng cách sửa trực tiếp một trường | ACK cũ ghi đè đơn vị mới, mất lịch sử | Yêu cầu có thế hệ, sự kiện thay thế và kiểm tra phiên bản |
| Đường dẫn kết quả luôn trỏ bản mới nhất | Không chứng minh gói đã ACK từng chứa gì | Manifest đóng băng mã đối tượng và phiên bản; tạo gói cập nhật |
| Gộp hồ sơ khi thấy dữ liệu giống nhau | Liên kết đăng ký, kết quả và tiền vào sai hồ sơ | Luồng rà soát/phê duyệt riêng; lưu ánh xạ và nguồn thay đổi |
| Hủy dịch vụ bằng cách xóa khoản thu | Không đối chiếu được hoàn tiền | Giữ giao dịch gốc, thêm điều chỉnh và xác nhận hoàn riêng |
| Hiển thị “đã thanh toán” khi mới gửi yêu cầu thu | Nhầm trạng thái chờ với tiền đã nhận | Chỉ lấy giao dịch đã xác nhận; ghi trạng thái chờ riêng |
| Gửi toàn hồ sơ để bên nhận “khỏi thiếu” | Mở rộng người đọc ngoài nhiệm vụ | Manifest tối thiểu, tham chiếu và kiểm tra quyền từng đối tượng |

## Bài thực hành

### Bài 1. Tìm trạng thái đúng

Một đăng ký đã có ACK hợp lệ của đơn vị A. Gói v1 đã gửi, máy chủ bên nhận đã báo nhận thông điệp, nhưng chưa có ACK nghiệp vụ gói. Kho tài chính cho biết còn khoản phải thu từ bên bảo trợ.

Hãy viết bốn dòng trạng thái để người dùng không nhầm “đã tiếp nhận yêu cầu” với “đã xác nhận hồ sơ” hoặc “đã thu đủ”. Nêu hai dữ kiện còn thiếu để xác nhận bàn giao gói.

### Bài 2. ACK muộn

Yêu cầu thế hệ 1 gửi đến A. Đầu vào thay phân công hợp lệ đã tạo thế hệ 2 đến B. Sau đó nhận ACK của A, rồi nhận cùng ACK đó lần nữa.

Hãy xác định trạng thái hiện hành, bằng chứng cần giữ và cách xử lý lần gửi lặp. Không đề xuất tiêu chí chọn A hay B.

### Bài 3. Hai loại chênh lệch tiền

Một ảnh chụp tài chính giả lập đã được nguồn xác nhận điều chỉnh nghĩa vụ: người bệnh chịu 300.000 đồng, bên bảo trợ chịu 450.000 đồng. Tiền đã nhận và phân bổ lần lượt là 400.000 đồng và 200.000 đồng. Yêu cầu hoàn 100.000 đồng cho người bệnh đang chờ, chưa có giao dịch hoàn thành công; không có khoản tiền nào khác trong bài này.

Hãy lập bảng cho từng bên: nghĩa vụ, đã nhận, chờ hoàn và còn phải thu. Tính tổng tiền thực nhận hiện tại và giải thích vì sao không bù hai bên thành một số dư thuần. Sau đó tính lại khi hoàn 100.000 đồng được xác nhận thành công.

### Bài 4. Cập nhật gói sau điều chỉnh kết quả

Gói `PKG-SIM-260 v1` của đăng ký `REG-SIM-260 v1` đã được ACK tại đơn vị C; yêu cầu nhận hiện hành là `RCV-SIM-260` thế hệ 3. Manifest chỉ gồm một mục bắt buộc, tham chiếu `RES-SIM-260 v1`. Nguồn kết quả phát hành v2 có quan hệ thay thế v1 và cho phép phát hành tới C; đăng ký và yêu cầu nhận không thay đổi. Một người tại C có quyền thấy danh mục nhưng không có quyền mở mục kết quả, một chủ thể khác có quyền ACK gói theo nhiệm vụ. Các mã trong bài này độc lập với ca mẫu.

Hãy thiết kế manifest v2, liệt kê liên kết và bằng chứng phải giữ, viết nhãn trạng thái trước ACK mới và hai tiêu chí nghiệm thu: ACK v1 đến lặp, mở kết quả ngoài quyền. Không phân tích nội dung kết quả và không cấp thêm quyền để làm bài kiểm thử thành công.

### Gợi ý tự đối chiếu

<details>
<summary>Mở sau khi đã làm bài</summary>

- **Bài 1:** Đăng ký `REGISTERED`; đơn vị nhận `ACCEPTED`; gói `SENT/AWAITING_BUSINESS_ACK`; tài chính có khoản còn phải thu theo bản nguồn. Cần ACK nghiệp vụ đúng mã/phiên bản gói và đúng chủ thể/đơn vị nhận; xác nhận vận chuyển không thay thế hai dữ kiện đó.
- **Bài 2:** Thế hệ 2 tại B vẫn là hiện hành và chưa được ACK. Lưu thông điệp A là xác nhận muộn không áp dụng, kèm tương quan đến thế hệ 1. Lần lặp trả cùng kết quả đã xử lý, không tạo thêm lần tiếp nhận hoặc chuyển trạng thái.
- **Bài 3:** Trước hoàn, bảng người bệnh là nghĩa vụ 300.000, đã nhận 400.000, chờ hoàn 100.000, còn phải thu 0 đồng; bên bảo trợ là 450.000, 200.000, 0, 250.000 đồng. Tiền thực nhận tổng vẫn 600.000 đồng. Sau hoàn thành công, người bệnh còn 300.000 đồng đã nhận ròng, chờ hoàn 0; bên bảo trợ không đổi. Tổng ròng còn 500.000 đồng và còn phải thu 250.000 đồng, khớp nghĩa vụ 750.000 đồng. Không bù chờ hoàn với phải thu vì khác chủ thể và khác trạng thái thực hiện.
- **Bài 4:** Manifest `PKG-SIM-260 v2` vẫn thuộc `REG-SIM-260 v1`, yêu cầu `RCV-SIM-260` thế hệ 3, đích C; mục bắt buộc duy nhất tham chiếu `RES-SIM-260 v2`, kèm dấu kiểm tra toàn vẹn của manifest mới. Giữ gói v1, ACK v1, tham chiếu kết quả v1 cùng quan hệ kết quả v2 thay thế v1; bổ sung liên kết gói v2 thay v1 và lần gửi mới có vết nguồn/chủ thể/thời điểm. Nhãn trước ACK mới là “v1 đã xác nhận, cập nhật v2 đang chờ”, vì ACK chỉ chứng minh bản được nêu. Tiêu chí thứ nhất: khi ACK v1 lặp, trả kết quả xử lý cũ, không xác nhận v2. Tiêu chí thứ hai: khi người chỉ được xem danh mục mở kết quả, từ chối và lưu vết tối thiểu; quyền ACK của người khác không cấp quyền đọc cho người này.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `admissionDecisionRef` chỉ là tham chiếu đầu vào, còn `REGISTERED` không phải bằng chứng người bệnh đã có mặt?
2. Lịch hẹn, lượt khám và hồ sơ người bệnh khác nhau ở điểm nào khi cần truy ngược một đăng ký?
3. Vì sao ACK tiếp nhận yêu cầu không thay cho ACK gói hồ sơ và phản hồi vận chuyển không thay cho cả hai?
4. Nếu cùng khóa đăng ký nhưng nội dung gửi lại đã thay đổi, tại sao không trả thành công như một lần gửi lặp bình thường?
5. Sau khi gộp hồ sơ được phê duyệt hoặc nguồn kết quả phát hành bản mới, cần bảo toàn những gì để chứng minh gói đã gửi trước đó?
6. Tại sao quyền xem danh mục và quyền ACK không mặc nhiên bao gồm quyền đọc từng tài liệu?
7. Vì sao trạng thái `ACKNOWLEDGED` không chứng minh phần viện phí của từng bên đã được thu đủ hoặc đã hoàn xong?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Tham chiếu trỏ tới đầu vào độc lập mà bài không diễn giải hoặc đánh giá. `REGISTERED` chỉ chứng minh bản ghi hành chính đã được tạo từ đầu vào hợp lệ; nó không ghi nhận sự hiện diện hay quyết định chuyên môn.
2. Hồ sơ người bệnh là định danh nghiệp vụ dùng qua nhiều lần sử dụng dịch vụ; lịch hẹn là đặt chỗ theo lịch; lượt khám là ngữ cảnh hoạt động do nguồn cấp mã. Đăng ký phải lưu mã nguồn riêng để việc trùng lịch không bị xử lý nhầm thành gộp hồ sơ hoặc tạo lượt mới.
3. ACK yêu cầu chứng minh đúng đơn vị đã nhận việc, ACK gói chứng minh đã xác nhận đúng danh mục/phiên bản. Vận chuyển chỉ chứng minh thông điệp tới hệ thống nhận, chưa chứng minh hai cam kết nghiệp vụ đó.
4. Khóa giống nhưng nội dung khác có thể che một thay đổi đăng ký hoặc sai nguồn. Phải báo xung đột và giữ bản hiện hành để vai trò có quyền xử lý; nếu trả thành công như bản lặp sẽ khiến người gửi tưởng thay đổi đã được áp dụng.
5. Giữ mã trước/sau cùng nguồn và phê duyệt gộp nếu có, phiên bản kết quả cũ/mới và quan hệ thay thế; giữ nguyên manifest đã gửi, ACK cũ và tham chiếu phiên bản. Tạo gói cập nhật có ACK riêng vì bằng chứng cũ không tự chứng minh bản mới đã được nhận.
6. Đây là những hành động và đối tượng khác nhau. Mỗi lần mở tài liệu phải đánh giá chủ thể, nhiệm vụ, đơn vị, đối tượng và thời hạn; chỉ cấp quyền thấy danh mục hoặc ACK không đủ để mở toàn bộ dữ liệu nguồn.
7. ACK là bằng chứng bàn giao hành chính, không phải giao dịch tài chính. Phải đối chiếu bản nguồn có phiên bản, nghĩa vụ từng bên, thu đã xác nhận và hoàn đã xác nhận; một yêu cầu hoàn đang chờ chưa làm giảm tiền thực nhận.

</details>

## Checklist nghiệm thu

- [ ] Xác nhận bộ dữ liệu hoàn toàn giả lập; quyết định đầu vào chỉ giữ tham chiếu opaque, không thêm tiêu chí nhập viện hoặc ưu tiên chuyên môn.
- [ ] Đối chiếu riêng khóa hồ sơ, lịch hẹn, lượt, đăng ký, dịch vụ, kết quả và gói; mỗi liên kết truy được nguồn cấp mã.
- [ ] Thử cùng nguồn/khóa/nội dung hai lần và chứng minh số đăng ký, lượt, chỉ định và giao dịch tiền không tăng.
- [ ] Thử cùng khóa khác nội dung và chứng minh có ngoại lệ, không ghi đè bản hiện hành.
- [ ] Hiển thị ba trục hành chính riêng; chỉ có phản hồi vận chuyển thì yêu cầu/gói vẫn chờ ACK nghiệp vụ.
- [ ] Từ chối áp dụng ACK sai đơn vị, sai thế hệ hoặc sai phiên bản; vẫn truy được vết thông điệp không áp dụng.
- [ ] Sau thay phân công, giữ bằng chứng cũ và kiểm tra quyền do nhiệm vụ cũ cấp; ACK muộn không khôi phục yêu cầu/quyền cũ.
- [ ] Kiểm chứng manifest và ACK cùng mã gói, phiên bản, yêu cầu nhận và đơn vị; gói cũ không bị sửa khi phát hành gói cập nhật.
- [ ] Thử người chỉ được xem danh mục mở một mục ngoài quyền; quan sát từ chối truy cập và vết tối thiểu, không lộ bản sao.
- [ ] Chỉ cập nhật liên kết hồ sơ sau sự kiện gộp có rà soát/phê duyệt; giữ ánh xạ và không nhân đôi kết quả hoặc khoản thu.
- [ ] Đối chiếu bảng tiền trước/sau hoàn theo từng bên; trạng thái chờ hoàn không bị bù với khoản phải thu của bên khác.
- [ ] Thử hai cập nhật cùng phiên bản kỳ vọng và kiểm tra một thao tác báo xung đột; lần ghi cuối không làm mất thay đổi trước.

## Tổng kết

**Điểm cần giữ:** Đăng ký nhập viện trong bài là một chuỗi cam kết hành chính có định danh, phiên bản và bằng chứng xác nhận. Chỉ nói hệ thống đã hoàn tất điều gì mà bằng chứng thực sự chứng minh; không suy rộng từ hồ sơ sang quyết định chuyên môn, từ ACK sang sự hiện diện của người bệnh, hoặc từ hoàn tất đăng ký sang hoàn tất viện phí.

## Tài liệu tham khảo

Các nguồn dưới đây dùng đối chiếu khái niệm quản lý lượt, tham chiếu tài liệu, kiểm soát truy cập và lưu vết. Các mã trạng thái, manifest hai mục và hợp đồng ACK trong bài là thiết kế giả lập, không phải bộ mã FHIR hay hướng dẫn vận hành bắt buộc của một cơ sở.

1. [HL7 FHIR R4 — Encounter](https://hl7.org/fhir/R4/encounter.html): tra cứu phạm vi lượt và mục Boundaries and Relationships để phân biệt Encounter với Appointment; không dùng tài nguyên này để suy ra tiêu chí nhập viện.
2. [HL7 FHIR R4 — DocumentReference](https://hl7.org/fhir/R4/documentreference.html): tra cứu metadata của tài liệu, tham chiếu tới nội dung nguồn và quan hệ tài liệu; làm nền đối chiếu cho manifest có phiên bản, không đồng nhất manifest tự đặt với một tài nguyên chuẩn.
3. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tra cứu bằng chứng sự kiện liên quan chủ thể, đối tượng, thời điểm và kết quả; dùng rà soát truy cập và phân biệt nhật ký bảo mật với nội dung hồ sơ.
4. [HL7 FHIR R4 — Security](https://hl7.org/fhir/R4/security.html): tra cứu Authentication, Authorization/Access Control và Audit; FHIR không tự cung cấp một chính sách quyền hoàn chỉnh cho ứng dụng.
