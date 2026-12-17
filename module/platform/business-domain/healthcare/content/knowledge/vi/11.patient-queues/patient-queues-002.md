# Trạng thái chờ, đang gọi, đang phục vụ và bỏ lượt

> **Trọng tâm bài học:** Đặc tả trạng thái của từng phiếu tại từng công đoạn, tách rõ đang gọi, bắt đầu phục vụ và bỏ lượt có bằng chứng. **Nguyên tắc cốt lõi:** Gọi lại trong cùng phiên không phải đưa phiếu bỏ lượt trở lại hàng; mỗi thay đổi phải giữ định danh, kiểm tra quyền và lưu lịch sử để đối soát mà không tự sửa lịch hẹn, yêu cầu dịch vụ hay tiền.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt sáu trạng thái phiếu và chỉ ra vì sao chúng không thay thế trạng thái hồ sơ, lịch hẹn, lượt, yêu cầu dịch vụ hoặc kết quả.
2. Thiết kế điều kiện chuyển trạng thái, quyền sở hữu quầy và cơ chế từ chối lệnh từ phiên gọi cũ.
3. Phân loại gọi lại nghiệp vụ, gửi lại kỹ thuật và đưa lại hàng bằng các định danh cùng bằng chứng phù hợp.
4. Tính thời lượng theo từng đoạn và tỷ lệ với tử số, mẫu số, thời điểm chốt rõ ràng từ ca bốn phiếu.
5. Kiểm chứng ngoại lệ bỏ lượt, hủy dịch vụ, hoàn tiền, nghi trùng hồ sơ và giao lại kết quả mà không làm mất lịch sử hoặc vượt quyền.

## 1. Phạm vi: trạng thái của phiếu hàng đợi, không phải trạng thái của mọi thứ

Trong vận hành cơ sở y tế, câu “người bệnh đang chờ” chưa đủ chính xác. Người đó có thể đã hoàn tất tiếp nhận, đang chờ tại một điểm phục vụ khác và còn một dịch vụ chưa được thực hiện. Nếu hệ thống chỉ lưu một nhãn chung trên hồ sơ người bệnh, các bộ phận sẽ dễ gọi nhầm, kết thúc nhầm lượt hoặc hiểu sai nghĩa vụ thanh toán.

Bài học tập trung vào **vòng đời của một phiếu hàng đợi tại một công đoạn**: chờ → đang gọi → đang phục vụ, cùng nhánh bỏ lượt và đưa lại vào hàng. Đây là nội dung phân tích nghiệp vụ vận hành thuộc BUSINESS_DOMAIN_HEALTHCARE; không nhắc lại phương pháp BA cơ bản.

> **Giới hạn học tập:** Mọi mã, thời điểm, số tiền và chính sách xếp hàng trong bài đều là giả lập. Bài không quy định thời gian chờ chuẩn, số lần gọi chuẩn, thứ tự ưu tiên lâm sàng, tiêu chí phân loại người bệnh hoặc cách chẩn đoán, điều trị. Quyết định chuyên môn thuộc quy trình riêng do người có thẩm quyền thực hiện; không suy ra từ số thứ tự, viện phí hoặc dữ liệu ví dụ này.

### Những đối tượng phải tách biệt

| Đối tượng | Trả lời câu hỏi nào? | Không được suy diễn từ phiếu hàng đợi |
|---|---|---|
| Hồ sơ người bệnh `patientId` | Đang nói đến cá nhân nào, dùng định danh đã xác minh nào? | Bỏ lượt không làm hồ sơ mất hiệu lực; phát hiện hồ sơ trùng không tự cho phép gộp |
| Lịch hẹn `appointmentId` | Đã có thỏa thuận về thời gian, địa điểm nào? | Lịch hẹn còn hiệu lực không có nghĩa đã vào hàng; bỏ lượt không đồng nghĩa vắng lịch hẹn |
| Lượt khám/tiếp nhận `encounterId` | Hoạt động thực tế được quản lý trong lượt nào? | Xong một phiếu không tự kết thúc toàn bộ lượt |
| Chỉ định/yêu cầu dịch vụ `serviceRequestId` | Đang yêu cầu dịch vụ nào, còn hiệu lực không? | Phiếu bỏ lượt không có nghĩa dịch vụ đã hủy hoặc đã hoàn thành |
| Phiếu hàng đợi `ticketId` | Công việc đang ở bước phục vụ nào, thuộc hàng nào? | Không thay thế hồ sơ, lịch hẹn, chỉ định, kết quả hay sổ tiền |
| Kết quả `resultId`, `version` | Đã có đầu ra nào và phiên bản nào được phát hành? | Hoàn tất phục vụ không tự chứng minh đã có kết quả; gọi lại không sinh phiên bản kết quả mới |
| Khoản phải thu, phân bổ bên chịu, thu/hoàn tiền | Ai có nghĩa vụ trả bao nhiêu, thực thu/hoàn bao nhiêu? | Đã thu tiền không có nghĩa đã phục vụ; hủy phiếu không tự phát sinh hoàn tiền |

HL7 FHIR phân biệt Appointment dùng cho hoạt động được lên kế hoạch và Encounter dùng cho thông tin lượt tương tác thực tế. Việc liên kết hai đối tượng không làm chúng trở thành một đối tượng duy nhất. [HL7 FHIR R4 — Appointment](https://hl7.org/fhir/R4/appointment.html), [HL7 FHIR R4 — Encounter](https://hl7.org/fhir/R4/encounter.html).

## 2. Đơn vị quản lý: một phiếu tại một công đoạn

Một lượt có thể đi qua tiếp nhận, điểm thực hiện dịch vụ, điểm nhận kết quả hoặc quầy đối chiếu viện phí. Mỗi công đoạn cần phiếu và lịch sử phù hợp; không kéo một trạng thái “đang phục vụ” chạy xuyên suốt mọi nơi.

Ví dụ giả lập:

- Người bệnh `NB-G01` có lịch `LH-G01`, được liên kết với lượt `LK-G01` sau xác nhận tiếp nhận theo quy trình giả lập.
- Phiếu `PH-TN-01` thuộc hàng tiếp nhận `H-TN`; hoàn tất phiếu chỉ xác nhận công việc tại quầy tiếp nhận đã xong.
- Phiếu `PH-DV-01` thuộc hàng phục vụ `H-DV`, liên quan yêu cầu `YC-G01` của cùng lượt.
- Quầy viện phí nhìn thấy `YC-G01` và số tiền theo quyền của mình, không lấy trạng thái của `PH-TN-01` làm bằng chứng dịch vụ đã thực hiện.

Cần thống nhất **khóa chống tạo trùng theo công đoạn**, chẳng hạn:

```text
(cơ sở, lượt, công đoạn, yêu cầu dịch vụ nếu có, lần thực hiện được phép)
```

Trong mô hình bài học, một khóa công việc chỉ có một phiếu chưa kết thúc, bao gồm phiếu đang bỏ lượt nhưng còn quyền đưa lại hàng. Gọi lại và đưa lại vào hàng dùng phiếu cũ, không phát số mới. Một công việc lặp hợp lệ phải có lần thực hiện được phê duyệt riêng, không lách ràng buộc bằng đổi số hiển thị.

Số như `A001` có thể lặp theo ngày hoặc hàng, nên không phải định danh toàn hệ thống. `ticketId` phải ổn định; bảng hiển thị chỉ sử dụng mã công khai đã được thiết kế để hạn chế lộ danh tính.

## 3. Định nghĩa các trạng thái

Bốn trạng thái trong tiêu đề là trọng tâm. Mô hình cần thêm hai điểm kết thúc để phân biệt “xong công việc” và “không tiếp tục công việc này”. Các mã bên dưới là **từ điển nội bộ của ví dụ**, không phải bộ mã hàng đợi bắt buộc của FHIR hay quy định áp dụng chung.

| Trạng thái | Ý nghĩa nghiệp vụ | Ai/hành động nào tạo ra? | Có được chọn bởi “gọi tiếp” không? |
|---|---|---|---|
| `WAITING` — Chờ | Phiếu đã vào hàng; chỉ được chọn khi đủ điều kiện phục vụ tại công đoạn | Tiếp nhận tạo phiếu hoặc điều phối đưa phiếu trở lại hàng | Có, nếu không bị chặn và phù hợp điểm phục vụ |
| `CALLING` — Đang gọi | Điểm phục vụ đã nhận quyền gọi phiếu; chưa xác nhận bắt đầu phục vụ | Nhân viên có quyền gọi hoặc bộ điều phối được phân quyền | Không, đã được một điểm nhận xử lý |
| `SERVING` — Đang phục vụ | Đã xác nhận đúng người/đúng công việc và bắt đầu công đoạn | Nhân viên phục vụ xác nhận | Không |
| `SKIPPED` — Bỏ lượt | Sau quy trình gọi hợp lệ, nhân viên ghi nhận chưa có mặt để bắt đầu; phiếu tạm rời tập được gọi tiếp | Nhân viên có quyền ghi nhận với lý do, bằng chứng gọi | Không; phải qua thao tác đưa lại hàng |
| `COMPLETED` — Hoàn tất phiếu | Công việc mà phiếu đại diện đã kết thúc thành công theo tiêu chí của công đoạn | Nhân viên phụ trách công đoạn | Không |
| `CANCELLED` — Hủy phiếu | Không tiếp tục phiếu này; có lý do và người chịu trách nhiệm | Vai trò có quyền hủy theo tình trạng hiện tại | Không |

### Các phân biệt dễ bị bỏ sót

**“Đang gọi” khác “đang phục vụ”.** Thao tác gọi không chứng minh người bệnh đã tới đúng quầy. Cần một bước bắt đầu riêng sau xác nhận danh tính và ngữ cảnh công việc. Màn hình công khai không phải bằng chứng định danh.

**“Bỏ lượt” khác “vắng lịch hẹn”.** Người bệnh có thể đã đến cơ sở và hoàn tất công đoạn trước nhưng không có mặt ở điểm đang gọi. Không tự ghi `noshow` vào lịch hẹn, không tự kết thúc lượt khám và không áp phí chỉ từ `SKIPPED`.

**“Bỏ lượt” khác “hủy”.** Trong ví dụ, bỏ lượt còn cho phép trở lại hàng nếu công việc vẫn hợp lệ. Hủy là kết thúc phiếu, không phải cách tạm cất một người đang chờ.

**“Chờ” khác “sẵn sàng được gọi”.** Phiếu có thể còn chờ nhưng đang bị chặn vì cần xác minh liên kết lượt hoặc quầy đang tạm ngưng. Tách `holdReason`, `heldAt`, `heldBy` khỏi trạng thái; bộ chọn không được gọi phiếu đang bị chặn. Không dùng nhãn “bỏ lượt” để che lỗi hệ thống hoặc việc thiếu thông tin.

**“Hoàn tất phiếu” khác “hoàn tất dịch vụ/kết quả/thanh toán”.** Với công đoạn trả kết quả, tiêu chí hoàn tất có thể bao gồm bằng chứng giao đúng phiên bản cho đúng người được phép nhận. Với công đoạn khác, đầu ra khác. Trạng thái phải được hiểu theo loại công việc, không dùng một dấu hoàn tất thay mọi chứng từ.

## 4. Ma trận chuyển trạng thái và điều kiện

```mermaid
stateDiagram-v2
    [*] --> WAITING: Tạo phiếu hợp lệ
    WAITING --> CALLING: Nhận quyền gọi
    CALLING --> CALLING: Gọi lại có ghi nhận
    CALLING --> SERVING: Xác nhận bắt đầu
    CALLING --> SKIPPED: Ghi nhận vắng sau gọi hợp lệ
    CALLING --> WAITING: Hủy phiên gọi vì lỗi vận hành
    SKIPPED --> WAITING: Xác nhận trở lại và xếp hàng lại
    SERVING --> COMPLETED: Hoàn tất công đoạn
    WAITING --> CANCELLED: Hủy hợp lệ
    CALLING --> CANCELLED: Hủy hợp lệ trước phục vụ
    SKIPPED --> CANCELLED: Kết thúc phiếu không tiếp tục
    COMPLETED --> [*]
    CANCELLED --> [*]
```

Sơ đồ không cho phép kéo `SERVING` về `SKIPPED`: đã bắt đầu công việc thì không được ghi nhận như chưa tới. Các trường hợp gián đoạn sau khi bắt đầu cần quy trình xử lý riêng theo công đoạn, ghi nhận phần đã làm và bàn giao; không xóa lịch sử để ép khớp mô hình đơn giản.

| Chuyển/Thao tác | Điều kiện tối thiểu | Kết quả và bằng chứng | Khi điều kiện không đạt |
|---|---|---|---|
| Tạo → `WAITING` | Đúng hồ sơ đã xác minh, lượt và công đoạn; yêu cầu liên quan còn hợp lệ; chưa có phiếu trùng khóa công việc | Lưu thời điểm vào hàng, thứ tự, hàng, mã công khai | Trả phiếu đã có nếu là yêu cầu lặp; trường hợp mâu thuẫn chuyển xác minh, không phát thêm số |
| `WAITING` → `CALLING` | Không bị chặn; đúng hàng; quầy được phép và đang sẵn sàng; thắng quyền chọn phiếu | Lưu quầy nhận, người gọi, phiên gọi, phiên bản trạng thái | Không đổi trạng thái; đọc lại nếu phiếu vừa bị người khác nhận |
| `CALLING` → `CALLING` | Cùng phiên gọi còn hiệu lực, đúng người/quầy có quyền gọi lại | Thêm lần gọi nghiệp vụ, kênh gửi và kết quả phát; không tạo phiếu/lượt/dịch vụ mới | Không phát lại từ màn hình cũ hoặc tự chuyển quyền sở hữu |
| `CALLING` → `SERVING` | Xác nhận đúng người, đúng lượt/công việc; quầy đang sở hữu phiên gọi; kiểm tra lại điều kiện công đoạn | Ghi thời điểm bắt đầu, nhân viên, quầy, phiên bản mới | Chưa bắt đầu; gỡ nhầm liên kết qua quy trình có vết nếu phát hiện sai danh tính |
| `CALLING` → `SKIPPED` | Có bằng chứng quy trình gọi đã thực hiện; người có quyền xác nhận chưa có mặt, chọn lý do | Lưu lý do, người xác nhận, thời điểm; giải phóng quyền gọi/quầy | Không tự bỏ lượt do mất kết nối, hết giờ trên trình duyệt hoặc loa lỗi |
| `CALLING` → `WAITING` | Lỗi vận hành hoặc kết thúc phiên gọi trước bắt đầu; có quyền và lý do | Đóng phiên gọi, trả phiếu về hàng theo chính sách; giữ lịch sử đã gọi | Không ghi thành người bệnh bỏ lượt; không âm thầm đổi thời gian vào hàng |
| `SKIPPED` → `WAITING` | Xác nhận người bệnh trở lại; công việc vẫn hợp lệ; không có phiếu thay thế đang xử lý; có quyền điều phối | Ghi lần trở lại, lý do, thời điểm xếp lại và vị trí theo chính sách | Nếu yêu cầu đã hủy hoặc lượt không cho tiếp tục, chuyển đầu mối xử lý, không hồi sinh tự động |
| `SERVING` → `COMPLETED` | Có đầu ra hoặc xác nhận hoàn tất đúng loại công đoạn; đúng chủ thể đang xử lý | Lưu kết thúc, người thực hiện và tham chiếu bằng chứng | Giữ trạng thái thực tế, báo thiếu đầu ra; không “đóng cho sạch hàng” |
| Trước phục vụ → `CANCELLED` | Phiếu thuộc `WAITING`, `CALLING` hoặc `SKIPPED`; lý do hợp lệ; quyền hủy phù hợp | Hủy phiếu, đóng phiên gọi nếu có; tạo việc đối soát liên quan khi cần | Không kéo theo hủy chỉ định, kết quả, lịch hoặc thu/hoàn tiền nếu chưa có quyết định riêng |

### Chuyển trạng thái không nằm trong bảng

Mặc định từ chối. Ví dụ `WAITING` → `COMPLETED`, `SKIPPED` → `SERVING` và `COMPLETED` → `WAITING` đều không phải đường tắt hợp lệ trong mô hình này. Người trở lại phải được đưa vào hàng rồi nhận quyền gọi trước khi bắt đầu.

Nếu phát hiện ghi sai “hoàn tất”, cần yêu cầu điều chỉnh có thẩm quyền, ghi sự kiện sửa sai liên kết sự kiện gốc và xác định tác động đến công đoạn sau. Không sửa trực tiếp trạng thái cũ thành `WAITING` rồi làm mất dấu sai sót.

## 5. Gọi lại và đưa lại hàng: hai thao tác khác nhau

### 5.1. Gọi lại trong cùng phiên gọi

Khi phiếu vẫn `CALLING`, quầy có thể phát lại thông báo theo chính sách vận hành đã được phê duyệt. Mỗi lần gọi nghiệp vụ có `callAttemptId` riêng, liên kết cùng `callSessionId`. Trạng thái vẫn là `CALLING`.

Cần phân biệt ba mức bằng chứng:

1. **Đã chấp nhận lệnh gọi:** máy chủ nhận quyền xử lý, chưa nói rằng loa/màn hình đã phát.
2. **Kênh đã nhận/đã phát:** thiết bị hoặc đầu mối vận hành ghi nhận kết quả theo khả năng thực tế.
3. **Người được gọi đã xuất hiện:** nhân viên xác nhận tại quầy trước khi bắt đầu.

Không nâng bằng chứng mức 1 thành mức 2 hoặc 3. Nếu không có xác nhận thiết bị, phải ghi đúng là chưa biết kết quả phát hoặc có xác nhận thủ công của người được phân quyền; không tự bịa trạng thái “đã nghe”.

Một yêu cầu mạng gửi lại với **cùng mã chống lặp** phải trả kết quả cũ, không tạo lần gọi nghiệp vụ mới. Ngược lại, khi nhân viên chủ động nhấn “gọi lại” hợp lệ, đó là lần gọi mới và phải để lại dấu vết. Số lần gửi mạng, số lần thiết bị phát và số lần gọi nghiệp vụ không nhất thiết bằng nhau.

### 5.2. Đưa phiếu bỏ lượt trở lại hàng

Trong chính sách giả lập của ca ở phần 9:

- Giữ `ticketId` và mã công khai cũ.
- Giữ `firstQueuedAt` để biết lịch sử từ lần vào hàng đầu tiên.
- Tạo đoạn chờ mới với `requeuedAt` và `queueOrderAt` tại thời điểm trở lại.
- Xếp cuối tập chờ đủ điều kiện của cùng hàng tại thời điểm đó; nếu bằng thời gian thì dùng số thứ tự tăng do máy chủ cấp.
- Không đẩy phiếu đang gọi hoặc đang phục vụ ra khỏi quầy.

Đây chỉ là lựa chọn để kiểm chứng dữ liệu học tập, không phải khuyến nghị thứ tự phục vụ thực tế. Nếu cơ sở chọn giữ vị trí cũ, xếp nhóm khác hoặc yêu cầu điều phối duyệt, BA phải ghi rõ phiên bản chính sách, người có quyền và thông tin hiển thị cho người bệnh; không để từng nhân viên tự hiểu.

### 5.3. Khi sự cố xuất phát từ cơ sở

Quầy đóng, thiết bị gọi lỗi hoặc nhân viên nhận nhầm hàng không phải bằng chứng người bệnh bỏ lượt. Sử dụng lý do vận hành, đóng phiên gọi và trả về `WAITING` theo quyết định điều phối có lưu vết. Cần lưu rõ chính sách giữ/đổi vị trí khi trả lại hàng, tránh khiến lỗi cơ sở bị tính vào số người vắng.

## 6. Dữ liệu đủ để truy vết và quyền cập nhật

### 6.1. Dữ liệu hiện tại và lịch sử

| Nhóm | Trường tiêu biểu | Mục đích nghiệp vụ |
|---|---|---|
| Định danh, phạm vi | `ticketId`, `facilityId`, `queueId`, `businessDate`, `publicToken` | Phân biệt phiếu thật với số hiển thị có thể lặp |
| Ngữ cảnh | `patientId`, `encounterId`, `appointmentId` nếu có, `serviceRequestId` nếu cần, `stageCode` | Đúng người, đúng lượt, đúng công đoạn; người không có lịch vẫn có thể có phiếu hợp lệ |
| Trạng thái và thứ tự | `state`, `version`, `firstQueuedAt`, `queueOrderAt`, `orderSequence` | Biết trạng thái hiện hành và lý do thứ tự hiện tại |
| Chặn phục vụ | `holdReason`, `heldAt`, `heldBy`, `releasedAt` | Không gọi phiếu cần xác minh; có người xử lý việc gỡ chặn |
| Phiên gọi | `callSessionId`, `ownerCounterId`, `ownerUserId` | Không để hai quầy cùng gọi/nhận một phiếu |
| Lần gọi | `callAttemptId`, thời điểm, kênh, kết quả phát, người xác nhận nếu thủ công | Phân biệt gọi lại nghiệp vụ với gửi lại kỹ thuật |
| Lịch sử chuyển | Trạng thái trước/sau, thời điểm có hiệu lực, thời điểm ghi nhận, người/quầy, lý do, mã yêu cầu | Dựng lại diễn biến thay vì chỉ nhìn nhãn cuối |
| Bắt đầu/kết thúc | Các mốc của từng đoạn, bằng chứng hoàn tất, tham chiếu bàn giao | Đo đúng từng công đoạn; phân biệt kết thúc phiếu với đầu ra khác |
| Điều chỉnh | Mã sự kiện gốc, lý do điều chỉnh, người phê duyệt, phiên bản sau sửa | Sửa sai có lưu vết, không xóa chứng cứ |

Thời điểm có hiệu lực và thời điểm ghi nhận có thể khác khi nhập bù sau sự cố. Báo cáo phải nêu cách xử lý dữ liệu nhập muộn. Bản ghi hiện tại phục vụ màn hình vận hành; lịch sử sự kiện phục vụ truy nguyên. Không lấy dòng trạng thái cuối thay cho toàn bộ thời gian chờ.

### 6.2. Phân quyền theo vai trò và phạm vi

| Vai trò giả lập | Được làm | Không mặc nhiên được làm |
|---|---|---|
| Nhân viên tiếp nhận | Xác minh thông tin theo quyền, tạo phiếu tại cơ sở/công đoạn được giao, xem phiếu đã có | Gộp hồ sơ trùng, sửa kết quả, quyết định phần bảo hiểm chịu |
| Nhân viên quầy phục vụ | Gọi, gọi lại, bắt đầu và hoàn tất phiếu thuộc quầy; ghi bỏ lượt theo quyền | Tự sửa tiền, xóa lịch sử, xử lý phiếu cơ sở khác |
| Điều phối hàng | Gỡ chặn vận hành, đưa lại hàng, chuyển quầy/hàng hoặc hủy trước phục vụ theo quyền | Tự phê duyệt quyết định chuyên môn hoặc hợp thức hóa dịch vụ đã thực hiện |
| Nhân viên viện phí/đối soát | Xem trạng thái cần thiết, theo dõi khoản phải thu và yêu cầu hoàn theo quyền | Thay trạng thái phiếu để khớp tiền hoặc suy ra dịch vụ đã làm từ biên lai |
| Người quản lý hồ sơ/kết quả | Xử lý yêu cầu gộp hoặc điều chỉnh theo phạm vi được giao | Làm mất liên kết cũ hoặc sửa ngược lịch sử hàng đợi |
| Người xem bảng công khai | Xem mã phiếu và quầy cần đến | Xem tên đầy đủ, hồ sơ, nội dung dịch vụ nhạy cảm, tiền hoặc tình trạng quyền lợi |

Quyền phải được kiểm tra khi thực hiện thao tác, không chỉ khi mở màn hình. Người đã đổi ca hoặc bị thu hồi quyền không được tiếp tục gọi từ màn hình cũ. Lưu cả thao tác thất bại do thiếu quyền hoặc xung đột để có thể điều tra mà không làm lộ nội dung hồ sơ cho người không được phép.

HL7 FHIR AuditEvent là tham chiếu cho nhật ký kiểm toán, đặc biệt về truy cập và hành động có liên quan bảo mật. Lịch sử chuyển trạng thái vận hành trong bài vẫn cần thiết kế riêng và không bị thay thế chỉ bằng việc có nhật ký đăng nhập. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

## 7. Bảo đảm không gọi trùng, phục vụ trùng hoặc mất phiếu

### 7.1. Hai quầy đồng thời gọi cùng một phiếu

Giả sử `PH-G11` đang `WAITING`, phiên bản 4. Quầy `Q-A` và `Q-B` đều nhìn thấy phiếu trên màn hình.

1. Máy chủ chỉ chấp nhận một thao tác chuyển từ `WAITING`, phiên bản 4 sang `CALLING`, phiên bản 5 và gán chủ sở hữu.
2. Thao tác còn lại nhận thông báo phiếu đã thay đổi, không được tiếp tục phát loa từ dữ liệu cũ.
3. Quầy không thắng phải tải lại hàng trước khi chọn tiếp.
4. Chỉ sự kiện gọi đã được chấp nhận mới được chuyển tới kênh phát. Mã sự kiện hỗ trợ chống xử lý lặp ở phía nhận.

Đây là yêu cầu nghiệp vụ về tính duy nhất và tính nhất quán. Không dựa vào việc “nhân viên thường không bấm cùng lúc”. Khi phát thông báo qua hệ thống khác, cần theo dõi gửi thành công, chưa rõ kết quả, gửi lại và xử lý trùng; không hứa một mạng phân tán không bao giờ lặp thông báo.

### 7.2. Xung đột giữa bắt đầu phục vụ và ghi bỏ lượt

Hai lệnh cùng dựa trên một phiên bản `CALLING` không được đều thành công. Nếu bắt đầu phục vụ đã được chấp nhận, lệnh bỏ lượt từ màn hình cũ phải bị từ chối. Nếu bỏ lượt được chấp nhận trước, nhân viên phải thực hiện quy trình đưa lại hàng khi người bệnh xuất hiện, không tự bắt đầu trên phiên gọi đã đóng.

### 7.3. Mất kết nối sau thao tác

Khi nhân viên chưa nhận phản hồi, không kết luận thao tác chưa xảy ra. Tra theo mã yêu cầu hoặc tải lại phiếu:

- Nếu máy chủ đã ghi nhận bắt đầu thì hiển thị `SERVING`, không bắt đầu lần hai.
- Nếu lệnh chưa được chấp nhận thì kiểm tra trạng thái hiện tại trước khi thử lại.
- Nếu chưa xác định được thì báo chưa rõ kết quả và chuyển đầu mối vận hành; không tự đặt `SKIPPED`, không tự tạo phiếu khác.

### 7.4. Chuyển điểm phục vụ

Chuyển một phiếu giữa hai quầy cùng hàng phải thay quyền sở hữu có kiểm soát. Chuyển sang công đoạn/hàng khác cần liên kết phiếu đi và phiếu đến hoặc một cơ chế chuyển có vết được thống nhất. Không để cùng công việc có hai phiếu cùng được gọi; không xóa phiếu cũ rồi mất bằng chứng đã chờ/gọi ở đâu.

Nếu đang `SERVING`, cần bàn giao phần công việc đã thực hiện, không mô tả lại thành “chưa đến”. Trường hợp này nằm ngoài đường đi rút gọn của sơ đồ và cần đặc tả ngoại lệ riêng trước khi triển khai.

## 8. Hàng đợi không tự quyết định hủy dịch vụ, hoàn tiền hay sửa kết quả

### 8.1. Bỏ lượt sau khi đã thu tiền

Yêu cầu dịch vụ giả lập `YC-T01` có giá sau điều chỉnh là **300.000 đồng**. Dữ liệu phân bổ đã được phê duyệt riêng cho ca giả lập:

- Người bệnh chịu 100.000 đồng, đã nộp 100.000 đồng.
- Bên chi trả mô phỏng chịu 200.000 đồng, chưa thanh toán khoản nào.
- Không coi phân bổ này là quy tắc bảo hiểm thực tế.

Khi phiếu chuyển `CALLING` → `SKIPPED`, chỉ trạng thái hàng đợi thay đổi. Yêu cầu vẫn còn hiệu lực; nghĩa vụ 100.000/200.000 và chứng từ thu 100.000 không tự bị xóa. Không trả lại tiền chỉ vì bỏ lượt.

Nếu sau đó người có quyền **phê duyệt hủy toàn bộ dịch vụ trước khi thực hiện**, ca giả lập quy định không có phí giữ lại:

| Mốc | Giá trị dịch vụ còn hiệu lực | Phần người bệnh chịu | Phần bên chi trả chịu | Thu người bệnh lũy kế | Hoàn đã chi | Tiền ròng đã thu |
|---|---:|---:|---:|---:|---:|---:|
| Trước hủy | 300.000 | 100.000 | 200.000 | 100.000 | 0 | 100.000 |
| Đã duyệt hủy, chưa chi hoàn | 0 | 0 | 0 | 100.000 | 0 | 100.000 |
| Đã chi hoàn đủ và có chứng từ | 0 | 0 | 0 | 100.000 | 100.000 | 0 |

Ở mốc giữa, phải thể hiện **khoản phải hoàn 100.000 đồng**, không báo đã hoàn. Phần bên chi trả 200.000 đồng được điều chỉnh theo hồ sơ hủy; vì chưa nhận tiền từ bên đó nên không sinh khoản chi hoàn 200.000 đồng. Giữ chứng từ thu gốc và chứng từ điều chỉnh/hoàn, không xóa biên lai để làm số dư bằng không.

Phiếu hàng đợi, quyết định hủy dịch vụ, điều chỉnh khoản phải thu và chi hoàn là những sự kiện riêng, có liên kết để đối soát. Nếu một sự kiện chưa xong, danh sách ngoại lệ phải cho biết đang chờ ai; không tự “hoàn tất tất cả” từ một nút hủy phiếu.

### 8.2. Đặt lịch trùng và hồ sơ trùng

- Hai lịch `LH-X01`, `LH-X02` bị nghi trùng không cho phép tự tạo hai phiếu cho cùng công việc hoặc tự hủy một lịch. Tiếp nhận xác minh và chuyển người có quyền xử lý; chỉ phát phiếu khi ngữ cảnh công việc đã rõ.
- Hai hồ sơ nghi của cùng người phải qua xác minh và phê duyệt trước khi gộp. Phiếu đang chờ có thể bị chặn gọi để xác minh, nhưng không được đánh dấu bỏ lượt do lỗi hồ sơ.
- Sau gộp được duyệt, giữ tham chiếu/ánh xạ định danh cũ, người duyệt và lịch sử liên kết. Không sinh lại phiếu từ đầu hoặc tính hai phiếu thành hai người chỉ vì hồ sơ từng mang hai mã.

### 8.3. Kết quả được điều chỉnh

Nếu một kết quả giả lập `KQ-X01` được sửa từ phiên bản 1 sang phiên bản 2 qua quy trình phê duyệt, phiếu đã hoàn tất trước đó không bị viết lại để giả vờ đã giao phiên bản 2. Giữ bằng chứng đã giao phiên bản 1; ghi việc thu hồi/thay thế và thông báo lại theo quyền truy cập. Nếu cần công việc giao lại, tạo công việc/phiếu mới có liên kết phiên bản cần giao. Không suy ra nội dung chuyên môn hoặc khuyến nghị điều trị từ thay đổi này.

## 9. Sản phẩm mẫu: một quầy, bốn phiếu và một lần bỏ lượt

### 9.1. Dữ kiện và chính sách chỉ dùng trong ca

Ngày giả lập `NGAY-G01`, hàng `H-G01` có một quầy `Q-G01`. Thời gian dưới đây chỉ để dựng lại sự kiện, không phải cam kết hay định mức. Tất cả hồ sơ đã được xác minh; các phiếu thuộc bốn lượt khác nhau và đều đủ điều kiện vào hàng. Không có chặn, chuyển hàng hoặc chính sách ưu tiên chuyên môn trong ca.

- Gọi theo `queueOrderAt` tăng dần; bằng nhau dùng `orderSequence` tăng do máy chủ cấp.
- Quầy chỉ có một phiếu ở `CALLING` hoặc `SERVING` tại một thời điểm.
- Khi bỏ lượt, quầy được giải phóng. Chỉ nhân viên có quyền xác nhận bỏ lượt sau quy trình gọi hợp lệ; không dùng bộ đếm tự động trong ca.
- Khi trở lại, giữ phiếu và xếp theo thời điểm đưa lại hàng, không lấy lại vị trí đầu.
- Hoàn tất công đoạn không đóng toàn bộ lượt, không hạch toán tự động.

| Phiếu | Hồ sơ | Lịch hẹn liên kết | Lượt | Yêu cầu | Vào hàng lần đầu |
|---|---|---|---|---|---|
| `PH-G01` | `NB-G01` | `LH-G01` | `LK-G01` | `YC-G01` | 08:00 |
| `PH-G02` | `NB-G02` | `LH-G02` | `LK-G02` | `YC-G02` | 08:01 |
| `PH-G03` | `NB-G03` | Không có | `LK-G03` | `YC-G03` | 08:02 |
| `PH-G04` | `NB-G04` | `LH-G04` | `LK-G04` | `YC-G04` | 08:03 |

Việc có hoặc không có lịch không quyết định thứ tự trong ca này. Điều kiện tạo phiếu và xác minh lượt đã được hoàn tất trước từng thời điểm vào hàng.

### 9.2. Nhật ký được chấp nhận

| Thời điểm | Sự kiện | Trạng thái sau sự kiện và tác động |
|---|---|---|
| 08:00 | Phát hành `PH-G01` | `PH-G01 = WAITING` |
| 08:01 | Phát hành `PH-G02` | `PH-G02 = WAITING` |
| 08:02 | Phát hành `PH-G03` | `PH-G03 = WAITING` |
| 08:02 | Quầy gọi `PH-G01`, kênh phát được xác nhận | `PH-G01 = CALLING`; quầy giữ phiên gọi này |
| 08:03 | Phát hành `PH-G04` | `PH-G04 = WAITING` |
| 08:03 | Nhân viên xác nhận `PH-G01` chưa có mặt sau quy trình gọi của ca | `PH-G01 = SKIPPED`; giải phóng quầy, không hủy `YC-G01` |
| 08:03 | Sau sự kiện bỏ lượt, quầy gọi `PH-G02` | `PH-G02 = CALLING`; `PH-G03`, `PH-G04` còn chờ |
| 08:04 | Xác nhận đúng người/công việc, bắt đầu `PH-G02` | `PH-G02 = SERVING` |
| 08:05 | Người có quyền hủy `PH-G03` trước phục vụ với lý do được lưu | `PH-G03 = CANCELLED`; việc xử lý yêu cầu/liên quan tài chính theo quy trình riêng |
| 08:06 | `NB-G01` trở lại, điều phối xác minh và đưa `PH-G01` vào hàng | `PH-G01 = WAITING`, `queueOrderAt = 08:06`; đứng sau `PH-G04` có mốc 08:03 |
| 08:07 | Hoàn tất `PH-G02`; sau đó gọi `PH-G04` | `PH-G02 = COMPLETED`, `PH-G04 = CALLING` |
| 08:08 | Bắt đầu `PH-G04` | `PH-G04 = SERVING` |
| 08:10 | Hoàn tất `PH-G04`; sau đó gọi lại phiếu `PH-G01` trong phiên gọi mới | `PH-G04 = COMPLETED`, `PH-G01 = CALLING` |
| 08:11 | Xác nhận đúng người/công việc, bắt đầu `PH-G01` | `PH-G01 = SERVING` |
| 08:15 | Hoàn tất `PH-G01` | `PH-G01 = COMPLETED` |

Các sự kiện cùng phút vẫn có thứ tự máy chủ rõ ràng. Không suy ra chúng xảy ra đồng thời hoặc cho phép quầy vừa phục vụ vừa gọi một phiếu khác. Lần gọi lúc 08:10 là **phiên gọi mới sau đưa lại hàng**, khác với nhấn gọi lại khi còn `CALLING` trong cùng phiên.

### 9.3. Đối soát tại các mốc

Ngay sau các sự kiện 08:03:

```text
WAITING:   PH-G03, PH-G04  = 2
CALLING:   PH-G02          = 1
SERVING:   không có        = 0
SKIPPED:   PH-G01          = 1
COMPLETED: không có        = 0
CANCELLED: không có        = 0
Tổng phiếu duy nhất       = 4
```

Ngay sau 08:06: chờ `PH-G04`, `PH-G01` = 2; đang phục vụ `PH-G02` = 1; đã hủy `PH-G03` = 1; các trạng thái khác bằng 0. Tổng vẫn là 4 dù `PH-G01` đã vào hàng hai lần.

Sau 08:15: hoàn tất 3 phiếu, hủy 1 phiếu; không còn chờ/đang gọi/đang phục vụ/bỏ lượt. **Có 1 sự kiện bỏ lượt trong lịch sử nhưng 0 phiếu đang ở trạng thái bỏ lượt.** Không lấy một chỉ số thay chỉ số còn lại.

### 9.4. Thời gian của `PH-G01`

- Các đoạn `WAITING`: 08:00–08:02 và 08:06–08:10 → **6 phút**.
- Các đoạn `CALLING`: 08:02–08:03 và 08:10–08:11 → **2 phút**.
- Đoạn `SKIPPED`: 08:03–08:06 → **3 phút**.
- Đoạn `SERVING`: 08:11–08:15 → **4 phút**.
- Từ vào hàng lần đầu đến bắt đầu phục vụ: **11 phút = 6 + 2 + 3**.
- Từ vào hàng lần đầu đến hoàn tất: **15 phút = 6 + 2 + 3 + 4**.

Nếu báo cáo định nghĩa “thời gian chờ đến phục vụ” là toàn bộ 11 phút, phải ghi rõ bao gồm thời gian đang gọi và bỏ lượt. Nếu muốn đo riêng thời gian ở `WAITING`, dùng 6 phút. Không tự trừ thời gian người bệnh vắng khỏi mốc đầu rồi đặt cùng một tên chỉ số.

### 9.5. Điểm kiểm chứng ca

1. Gửi lặp sự kiện đưa lại hàng lúc 08:06 với cùng mã yêu cầu không sinh phiếu thứ năm hoặc đoạn chờ thứ ba.
2. Lệnh bắt đầu `PH-G01` từ phiên gọi lúc 08:02 gửi đến sau khi đã bỏ lượt phải bị từ chối, không chiếm quầy đang phục vụ `PH-G02`.
3. Sự kiện `PH-G03` hủy không biến `LH-G01`, `YC-G01` hoặc tiền của người khác thành đã hủy/đã hoàn.
4. Trước lúc 08:10 hoàn tất `PH-G04`, quầy không được nhận `PH-G01` trong mô hình một quầy của ca.
5. Cuối ca, ba phiếu hoàn tất có bằng chứng theo công đoạn; không lấy số tiền đã thu làm bằng chứng đó.

### 9.6. Các quyết định thiết kế và lý do

1. **Một phiếu ổn định, nhiều đoạn trạng thái:** Giữ `PH-G01` xuyên suốt lần bỏ lượt và trở lại để tổng phiếu vẫn là bốn. Tách `firstQueuedAt` và `queueOrderAt` giúp giải thích cả 15 phút toàn trình lẫn vị trí sau `PH-G04`, không phải chọn một thông tin rồi xóa thông tin kia.
2. **Một quầy chỉ giữ một công việc đang gọi/phục vụ:** Nhận quyền gọi phải kiểm tra cùng lúc phiên bản phiếu và khả năng nhận việc của quầy. Chỉ khóa phiếu chưa đủ: quầy có thể gọi hai phiếu khác nhau nếu không kiểm tra sức chứa của chính quầy.
3. **Đóng phiên cũ trước khi mở phiên mới:** Phiên gọi lúc 08:02 không còn quyền bắt đầu sau 08:03. Lần gọi 08:10 tạo phiên mới; cách này chặn lệnh cũ đến muộn mà vẫn giữ được bằng chứng hai lần xuất hiện trong hàng của cùng phiếu.
4. **Kết thúc phiếu và hạch toán độc lập:** `PH-G03` hủy không xóa nghĩa vụ hay chứng từ ở đối tượng khác. Nhật ký phiếu giữ tham chiếu việc đối soát cần xử lý; không suy ra số tiền của ca bốn phiếu từ ví dụ 300.000 đồng ở mục 8.1.

### 9.7. Bộ tiêu chí nghiệm thu đầu-cuối

Sản phẩm đầu ra của ca là ma trận chuyển ở mục 4, hợp đồng dữ liệu/quyền ở mục 6, nhật ký mục 9.2, các số dư trạng thái/thời gian mục 9.3–9.4 và bộ tiêu chí dưới đây. Các tiêu chí được kiểm tra trên cùng bốn phiếu, không tạo thêm ca tài chính ngầm.

| Mã | Given — Điều kiện trước | When — Thao tác/sự kiện | Then — Kết quả phải kiểm chứng |
|---|---|---|---|
| AC-01 | Quầy rảnh; `PH-G01` đang chờ, đủ điều kiện lúc 08:02 | Quầy nhận quyền gọi và kênh phát được xác nhận | Chỉ phiếu này sang `CALLING`; có phiên gọi, lần gọi, người/quầy và bằng chứng phát; chưa có thời điểm bắt đầu phục vụ |
| AC-02 | `PH-G01` đang ở phiên gọi cũ | Xác nhận bỏ lượt hợp lệ lúc 08:03 | Phiếu sang `SKIPPED`, phiên đóng, quầy rảnh để gọi `PH-G02`; `YC-G01` không tự hủy |
| AC-03 | `PH-G01` bỏ lượt; `PH-G04` chờ từ 08:03 | Điều phối đưa lại hàng lúc 08:06 rồi gửi lại cùng mã yêu cầu | `firstQueuedAt = 08:00`, `queueOrderAt = 08:06`; chỉ một đoạn chờ mới; đứng sau `PH-G04`; tổng phiếu vẫn bốn |
| AC-04 | `PH-G02` đang phục vụ; phiên 08:02 của `PH-G01` đã đóng | Lệnh bắt đầu dựa trên phiên cũ đến muộn | Từ chối do sai trạng thái/phiên bản/phiên gọi; không đổi quyền quầy, không ghi thêm bắt đầu; yêu cầu đọc lại dữ liệu |
| AC-05 | `PH-G04` hoàn tất lúc 08:10 và giải phóng quầy | Gọi `PH-G01` ở phiên mới, xác nhận bắt đầu 08:11, kết thúc 08:15 | Lưu đầy đủ phiên mới và bằng chứng hoàn tất; thời gian của `PH-G01` là chờ 6, gọi 2, bỏ lượt 3, phục vụ 4 phút |
| AC-06 | Đã xử lý toàn bộ nhật ký, không chuyển hàng hay tạo phiếu khác | Chốt báo cáo sau 08:15 | Hoàn tất 3, hủy 1, tổng 4; bỏ lượt hiện tại 0 nhưng lịch sử có 1 sự kiện; không tự đóng lượt, sửa kết quả hoặc thu/hoàn tiền |

Nhánh lỗi loa hoặc chưa rõ kết quả phát phải theo mục 5.3 và 7.3, không được giả lập thành AC-02 đạt. Với hủy dịch vụ đã thu tiền, dùng quy trình và chứng từ riêng ở mục 8.1; ca này không cung cấp số tiền để tính thêm.

## 10. Đối soát vận hành theo trạng thái và theo sự kiện

### 10.1. Đếm đúng tập phiếu

Với một **tập phiếu cố định**, mỗi phiếu có đúng một trạng thái hiện tại:

```text
Tổng phiếu duy nhất
= Chờ + Đang gọi + Đang phục vụ + Bỏ lượt + Hoàn tất + Hủy
```

Áp dụng công thức trên ảnh chụp cùng thời điểm và cùng phạm vi cơ sở/hàng/ngày nghiệp vụ. Đưa lại hàng không tăng tổng phiếu, gọi lại không tăng tổng phiếu. Nếu có chuyển hàng, phải chọn rõ đếm theo hàng hiện tại hay theo nguồn phát hành và đối soát phiếu chuyển đi/đến; không cộng hai cách rồi coi là số người.

Số lượt khám duy nhất, số người bệnh duy nhất, số phiếu và số sự kiện gọi là bốn đại lượng khác nhau. Một người đi ba công đoạn không phải ba người bệnh; một phiếu gọi ba lần không phải ba dịch vụ.

### 10.2. Tử số, mẫu số và thời điểm chốt

Trong ca bốn phiếu, tập cố định gồm `PH-G01`, `PH-G02`, `PH-G03`, `PH-G04` của hàng `H-G01`, ngày `NGAY-G01`; chốt sau 08:15. Không thêm dữ liệu bài thực hành hoặc ví dụ viện phí vào tập này.

| Chỉ số được đặt tên đầy đủ | Tử số | Mẫu số | Kết quả trong ca |
|---|---|---|---|
| Tỷ lệ phiếu hoàn tất trên tổng phiếu phát hành | 3 phiếu `COMPLETED` | 4 phiếu duy nhất, có cả phiếu hủy | 75% |
| Tỷ lệ phiếu hủy trên tổng phiếu phát hành | 1 phiếu `CANCELLED` | 4 phiếu duy nhất | 25% |
| Tỷ lệ phiếu từng bỏ lượt trên tổng phiếu phát hành | 1 phiếu từng có sự kiện bỏ lượt | 4 phiếu duy nhất | 25% |
| Tỷ lệ phiếu đang bỏ lượt tại thời điểm chốt | 0 phiếu hiện ở `SKIPPED` | 4 phiếu duy nhất | 0% |
| Tỷ lệ phiếu từng bỏ lượt trên số phiếu đã được gọi | 1 phiếu từng bỏ lượt | 3 phiếu từng được gọi: `PH-G01`, `PH-G02`, `PH-G04` | Khoảng 33,33% |

Không gọi chung các dòng có mẫu số hoặc cơ sở đếm khác nhau là “tỷ lệ bỏ lượt” rồi so sánh trực tiếp. Nếu mẫu số bằng 0, hiển thị “không áp dụng/chưa có mẫu”, không báo 0% như thể đã đo được.

Ca có **4 phiên gọi và 4 lần gọi nghiệp vụ**, nhưng chỉ **3 phiếu từng được gọi**: `PH-G01` có hai phiên, mỗi phiên một lần gọi; hai phiếu còn lại mỗi phiếu một phiên/lần gọi. Không có thao tác gọi lại trong cùng phiên ở nhật ký này. Khi một phiếu bỏ lượt nhiều lần, số sự kiện bỏ lượt có thể lớn hơn số phiếu từng bỏ lượt; vì vậy phải khử trùng `ticketId` trước khi tính tỷ lệ theo phiếu.

### 10.3. Những chênh lệch phải tạo việc xử lý

| Dấu hiệu | Cần kiểm tra | Chủ trì xử lý theo ví dụ |
|---|---|---|
| Cùng phiếu đang được hai quầy hiển thị là đang gọi | Phiên bản hiện tại, chủ sở hữu, độ trễ bảng hiển thị, sự kiện phát lặp | Điều phối và đầu mối hệ thống |
| Phiếu đang gọi nhưng không có bằng chứng phát | Trạng thái kênh, lỗi thiết bị, xác nhận thủ công hợp lệ | Quầy và đầu mối thiết bị |
| Phiếu chờ nhưng yêu cầu liên quan đã hủy | Thứ tự sự kiện, việc chặn phiếu và quyết định hủy phiếu | Điều phối và bộ phận sở hữu yêu cầu |
| Phiếu hoàn tất nhưng thiếu bằng chứng đầu ra | Loại công đoạn, sự kiện bắt đầu/kết thúc, quyền người đóng | Phụ trách công đoạn |
| Phiếu bỏ lượt có tiền đã thu | Yêu cầu còn hiệu lực không, có đề nghị hủy hay hoàn nào không | Điều phối phối hợp viện phí; không hoàn tự động |
| Phiếu bị chặn chưa có người xử lý | Lý do, thời điểm chặn, người phụ trách và việc bàn giao | Điều phối |
| Sự kiện nhập bù làm mốc thời gian đảo chiều | Thời điểm thực tế/ghi nhận, bằng chứng, phê duyệt điều chỉnh | Quản lý vận hành |

Không xóa phiếu ngoại lệ để báo cáo “hết hàng”. Khi kết ca, phiếu chưa kết thúc phải được xác nhận tiếp tục, bàn giao hoặc hủy theo thẩm quyền. Không tự hết ngày là chuyển tất cả thành bỏ lượt hay hoàn tất. Thời hạn theo dõi và cơ chế cảnh báo phải được cơ sở xác định riêng, không lấy các phút trong ví dụ làm chuẩn.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách sửa trong đặc tả |
|---|---|---|
| Gộp trạng thái hàng đợi vào hồ sơ người bệnh | Một công đoạn ghi đè công đoạn khác | Trạng thái theo phiếu/công đoạn, liên kết tới hồ sơ và lượt |
| Nhấn gọi là bắt đầu phục vụ | Sai thời gian phục vụ, dễ nhận nhầm | Bước xác nhận bắt đầu riêng, kiểm tra người và phiên gọi |
| Mọi lỗi không gọi được đều gán bỏ lượt | Quy trách nhiệm sai, số liệu vắng bị thổi phồng | Phân biệt lỗi vận hành, chưa rõ kết quả phát và vắng sau gọi hợp lệ |
| Gọi lại phát số mới | Tăng giả số phiếu/người/dịch vụ | Giữ phiếu; tách phiên gọi, lần gọi và yêu cầu mạng |
| Đưa lại hàng sửa mất giờ vào đầu | Không giải thích được thời gian chờ | Giữ mốc đầu và lịch sử từng đoạn; lưu chính sách xếp lại |
| Bỏ lượt tự hủy lịch hoặc hoàn tiền | Sai nghĩa vụ, có thể hoàn khi chưa hủy dịch vụ | Quy trình riêng có liên kết, thẩm quyền và trạng thái chờ xử lý |
| Hủy phiếu sau khi đã phục vụ để báo cáo đẹp | Mất bằng chứng công việc đã làm | Ngoại lệ gián đoạn/điều chỉnh có vết, không lùi trạng thái tùy tiện |
| Chỉ kiểm quyền trên giao diện | Màn hình cũ vẫn thực hiện được thao tác | Kiểm quyền và phiên bản ngay khi chấp nhận lệnh |
| Bảng công khai hiển thị toàn bộ nội dung phiếu | Lộ thông tin không cần thiết | Mã công khai, quầy, nội dung tối thiểu; màn hình nội bộ phân quyền |
| Dùng `WAITING`, `CALLING` như mã FHIR chuẩn | Tích hợp sai ngữ nghĩa | Từ điển nội bộ, ánh xạ riêng theo phiên bản/profile và kiểm chứng giao tiếp |

## Bài thực hành

Các tình huống dưới đây **độc lập với ca bốn phiếu**, không cộng chung số phiếu hay số tiền.

### Bài 1 (A) — Gọi lại, bỏ lượt và báo cáo

Ngày giả lập khác, `PH-B01` vào hàng 09:00, được gọi 09:03, nhân viên chủ động gọi lại 09:04, được ghi bỏ lượt hợp lệ 09:06, trở lại hàng 09:10, được gọi trong phiên mới 09:12, bắt đầu 09:13 và hoàn tất 09:18. Không có chặn hay chuyển hàng.

1. Liệt kê các đoạn trạng thái và thời lượng từng đoạn.
2. Phân biệt số phiếu, số phiên gọi và số lần gọi nghiệp vụ.
3. Lúc 09:11 có bao nhiêu phiếu đang bỏ lượt trong tập chỉ chứa `PH-B01`? Trong lịch sử có bao nhiêu sự kiện bỏ lượt?
4. Nếu thiết bị gửi lại xác nhận lần gọi 09:04 hai lần, số lần gọi nghiệp vụ có tăng không? Đề xuất trường cần để nhận biết bản lặp.

### Bài 2 (B) — Phiếu và tiền không cùng trạng thái

Một dịch vụ giả lập giá 500.000 đồng: người bệnh chịu và đã nộp 150.000 đồng; bên chi trả mô phỏng chịu 350.000 đồng, chưa trả. Phiếu bỏ lượt sau quy trình gọi hợp lệ. Sau đó dịch vụ được phê duyệt hủy toàn bộ trước thực hiện, không phí giữ lại; yêu cầu hoàn cho người bệnh đã được duyệt nhưng chưa chi. Chưa có lệnh hủy phiếu riêng; điều phối đã được giao xử lý ngoại lệ do yêu cầu dịch vụ không còn hiệu lực.

1. Nêu riêng trạng thái phiếu, hiệu lực yêu cầu, phần mỗi bên chịu sau hủy, khoản phải hoàn và tiền ròng còn giữ.
2. Có khoản chi hoàn 350.000 đồng cho bên chi trả không? Vì sao?
3. Liệt kê bằng chứng cần kiểm tra trước khi ghi “đã hoàn đủ”.
4. Viết điều kiện từ chối cho thao tác “bắt đầu phục vụ” gửi muộn từ phiên gọi cũ.

### Bài 3 (C) — Mâu thuẫn hồ sơ và điều chỉnh kết quả

Phiếu `PH-C01` đang chờ bị phát hiện liên kết với một trong hai hồ sơ nghi trùng. Một kết quả của công đoạn trước đã phát hành phiên bản 1, đã giao đúng người nhận được ủy quyền và có bằng chứng; sau quy trình điều chỉnh hợp lệ, phiên bản 2 được phát hành. Chưa có phê duyệt gộp hồ sơ.

Hãy xác định: việc nào được chặn để xác minh; việc nào không được tự làm; ai được xem danh tính, ai chỉ được xem mã công khai; cách giữ liên kết phiên bản kết quả đã giao; và điều kiện để tạo công việc giao lại mà không ghi đè bằng chứng cũ.

### Bài 4 (D) — Thiết kế nhận quyền và báo cáo ngoại lệ

Trong hàng giả lập `H-D01`, hai quầy `Q-D1` và `Q-D2` đều đang rảnh, cùng có quyền nhận công việc. Hai phiếu `PH-D01` và `PH-D02` chờ hợp lệ từ 10:00 và 10:01. Lúc 10:03, hai quầy cùng gửi lệnh nhận `PH-D01` phiên bản 7; máy chủ chấp nhận `Q-D1` trước và tạo phiên `CG-D1`, phiên bản phiếu 8. Sau đó `Q-D1` gửi lệnh nhận tiếp `PH-D02` dù vẫn giữ `CG-D1`. Lệnh bắt đầu của `PH-D01` được chấp nhận lúc 10:04 nhưng giao diện mất phản hồi. Không có bỏ lượt, hủy, chặn hay chuyển hàng.

1. Viết ít nhất ba tiêu chí Given–When–Then cho lệnh thua quyền, nhận vượt sức chứa quầy và gửi lại lệnh bắt đầu với cùng mã yêu cầu. Nêu dữ liệu máy chủ phải kiểm tra, không chỉ mô tả nút bị mờ.
2. Lập ảnh chụp trạng thái cả hai phiếu ngay sau 10:04 và nêu ai có thể nhận `PH-D02` nếu điều kiện không đổi.
3. Tính tỷ lệ phiếu đang phục vụ trên hai phiếu phát hành và tỷ lệ phiếu từng được gọi trên hai phiếu; giải thích vì sao số lệnh gửi không phải mẫu số.
4. Nêu cách thông báo cho nhân viên khi chưa tra được kết quả lệnh, không tự tạo phiếu khác hoặc ghi bỏ lượt.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Bài 1 (A)

1. `WAITING`: 09:00–09:03 = 3 phút và 09:10–09:12 = 2 phút, tổng **5 phút**. `CALLING`: 09:03–09:06 = 3 phút, 09:12–09:13 = 1 phút, tổng **4 phút**; gọi lại lúc 09:04 không tách đoạn trạng thái. `SKIPPED`: 09:06–09:10 = **4 phút**. `SERVING`: 09:13–09:18 = **5 phút**. Tổng từ vào lần đầu đến hoàn tất là 18 phút, bằng 5 + 4 + 4 + 5; đến bắt đầu là 13 phút.
2. **1 phiếu, 2 phiên gọi, 3 lần gọi nghiệp vụ**: 09:03 và 09:04 cùng phiên thứ nhất; 09:12 thuộc phiên thứ hai sau đưa lại hàng. Không tạo thêm phiếu vì quay lại.
3. Lúc 09:11 phiếu đã là `WAITING` nên **0 phiếu đang bỏ lượt**; lịch sử vẫn có **1 sự kiện bỏ lượt**. Hai số trả lời hai câu hỏi khác nhau.
4. Không tăng số lần gọi nghiệp vụ. Liên kết xác nhận với `ticketId`, `callSessionId`, `callAttemptId` và mã sự kiện xác nhận/mã chống lặp; kiểm tra nguồn thiết bị và kết quả đã xử lý. Nhiều xác nhận kỹ thuật của cùng lần gọi không phải nhân viên chủ động gọi thêm.

### Bài 2 (B)

1. Theo dữ kiện, phiếu **vẫn `SKIPPED` và đang chờ điều phối xử lý**, vì chưa có lệnh hủy phiếu riêng; không được đưa lại hàng khi yêu cầu đã hủy. Dịch vụ không còn hiệu lực, phần nghĩa vụ còn lại của người bệnh và bên chi trả đều bằng **0 đồng**. Thu lũy kế **150.000**, đã chi hoàn **0**, phải hoàn **150.000**, tiền ròng còn giữ **150.000 đồng**. Ghi ngoại lệ có đầu mối xử lý để trạng thái phiếu được kết thúc hợp lệ, không âm thầm coi đã hủy tất cả.
2. **Không có khoản chi hoàn 350.000 đồng**, vì bên chi trả chưa thanh toán. Điều chỉnh nghĩa vụ không đồng nghĩa đã nhận tiền để phải hoàn tiền.
3. Cần quyết định hủy hợp lệ trước thực hiện, phân bổ điều chỉnh, chứng từ thu gốc, phê duyệt hoàn đúng người nhận và bằng chứng chi hoàn thành công có tham chiếu giao dịch. Phê duyệt hoàn đơn thuần chưa chứng minh tiền đã chi. Sau chi thành công đủ 150.000, phải hoàn còn 0 và tiền ròng còn giữ 0.
4. Từ chối nếu trạng thái không còn `CALLING`, phiên gọi đã đóng, phiên bản không khớp, quầy/người gửi không sở hữu hoặc yêu cầu dịch vụ không còn hiệu lực. Trong bài có nhiều điều kiện cùng không đạt; kiểm tra tại máy chủ và lưu lý do, không hợp thức hóa lệnh muộn từ màn hình cũ.

### Bài 3 (C)

- Có thể chặn gọi `PH-C01` để xác minh liên kết hồ sơ/lượt, lưu lý do và người phụ trách; trạng thái vẫn là `WAITING`. Không đánh `SKIPPED` do lỗi định danh và không kéo theo dừng mọi công việc không liên quan.
- Chưa được tự gộp hai hồ sơ, hủy lịch nghi trùng, đổi người nhận kết quả, ghi đè kết quả hoặc tạo phiếu thay thế để né xác minh. Cần người có quyền xác minh, phê duyệt và giữ ánh xạ định danh cũ nếu gộp được duyệt.
- Nhân viên tiếp nhận/quản lý hồ sơ được xem thông tin định danh trong phạm vi vai trò để xác minh; người giao kết quả chỉ xem phần cần thiết và kiểm tra quyền nhận. Người xem bảng công khai chỉ xem mã phiếu/quầy, không xem danh tính, nội dung kết quả hay viện phí; các vai trò khác không tự được cấp toàn bộ hồ sơ.
- Giữ bằng chứng đã giao **phiên bản 1** cho người được phép nhận, ghi phiên bản 2 cùng quan hệ thay thế/điều chỉnh, người duyệt và lịch sử thông báo. Không sửa phiếu giao bản 1 thành đã giao bản 2.
- Chỉ tạo công việc giao lại khi xác minh được đúng người/lượt, quyền nhận, bản được phép phát hành và thẩm quyền yêu cầu giao lại. Công việc mới liên kết kết quả phiên bản 2, công việc giao cũ và lý do; kiểm tra chống trùng khóa công việc. Phiếu đã hoàn tất cũ không được mở lại để xóa lịch sử; không suy diễn ý nghĩa chuyên môn của điều chỉnh.

### Bài 4 (D)

1. Ba tiêu chí có thể dùng:
   - **Given** `PH-D01` đã được `Q-D1` nhận ở phiên bản 8, **When** lệnh `Q-D2` còn dựa trên phiên bản 7 đến, **Then** từ chối, không mở phiên hay phát thông báo gọi cho quầy thua; đọc lại trạng thái/quyền sở hữu. Kiểm tra phiên bản và trạng thái ngay khi nhận quyền.
   - **Given** `Q-D1` đang giữ `CG-D1` ở `CALLING`, **When** quầy nhận `PH-D02`, **Then** từ chối do quầy đã bận dù phiếu thứ hai vẫn chờ hợp lệ. Phải kiểm tra sức chứa và quyền sở hữu quầy cùng thao tác nhận phiếu, không chỉ khóa từng phiếu riêng lẻ.
   - **Given** lệnh bắt đầu đúng người/công việc đã được máy chủ chấp nhận lúc 10:04, **When** giao diện gửi lại cùng mã yêu cầu, **Then** trả kết quả đã ghi: `SERVING` với một mốc bắt đầu; không mở phiên hoặc ghi bắt đầu lần hai. Kiểm tra kết quả chống lặp trước khi diễn giải gửi lại là một lệnh nghiệp vụ mới.
2. Sau 10:04: `PH-D01 = SERVING`, quầy `Q-D1` sở hữu; `PH-D02 = WAITING`. Tổng 2 = 1 phục vụ + 1 chờ. `Q-D2` có thể nhận phiếu thứ hai sau khi đọc lại hàng và được máy chủ xác nhận vẫn đủ điều kiện; `Q-D1` không thể nhận khi chưa giải phóng công việc thứ nhất.
3. Đang phục vụ **1/2 = 50%**; từng được gọi **1/2 = 50%**. Các lệnh bị từ chối/gửi lại không tạo phiếu, nên mẫu số vẫn là hai phiếu duy nhất. Ở đây hai tỷ lệ tình cờ bằng nhau, không đồng nghĩa khái niệm của chúng giống nhau.
4. Hiển thị “Chưa xác định kết quả thao tác, đang kiểm tra”, giữ mã yêu cầu và tra cứu dữ liệu máy chủ. Nếu chưa xác minh được, chuyển đầu mối vận hành; không cho nhân viên hiểu rằng thao tác chắc chắn thất bại hoặc tự bấm tạo số khác.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao xác nhận kênh đã phát thông báo chưa đủ để chuyển phiếu sang `SERVING`?
2. Phiếu `WAITING` có `holdReason` có được bộ chọn “gọi tiếp” lấy ra không? Chỉ nhìn tên trạng thái có đủ không?
3. Khi nào dùng cùng `callSessionId` nhưng `callAttemptId` mới, và khi nào phải mở phiên gọi mới?
4. Cuối ngày không còn phiếu `SKIPPED` có chứng minh trong ngày không ai từng bỏ lượt không? Vì sao?
5. Một tỷ lệ báo cáo có mẫu số bằng 0 nên hiển thị thế nào, và cần những thông tin nào để so sánh với ca khác?
6. Vì sao không gán thẳng `CALLING` vào `Task.status` khi tích hợp FHIR R4, dù Task có thể hỗ trợ hàng công việc?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Kênh phát chỉ chứng minh ở mức thiết bị/đầu mối vận hành, không xác nhận đúng người đã xuất hiện. Cần xác minh đúng người, đúng lượt/công việc, chủ sở hữu phiên gọi và điều kiện công đoạn trước khi ghi bắt đầu.
2. Không được gọi khi chặn còn hiệu lực. `WAITING` là trạng thái vòng đời, còn đủ điều kiện để chọn phụ thuộc cả chặn, hàng, điểm phục vụ và quyền; chỉ lọc tên trạng thái sẽ gọi nhầm công việc chưa sẵn sàng.
3. Nhân viên chủ động gọi lại khi vẫn `CALLING` dùng cùng phiên và một lần gọi mới. Sau `SKIPPED` → `WAITING` rồi được nhận quyền gọi lại là phiên mới; gửi lại kỹ thuật cùng mã chống lặp không tạo lần gọi nghiệp vụ mới.
4. Không. Người từng bỏ lượt có thể đã trở lại và hoàn tất, hoặc phiếu đã được hủy hợp lệ. Ảnh chụp hiện tại cần tách khỏi số sự kiện và số phiếu từng bỏ lượt trong lịch sử của kỳ báo cáo.
5. Hiển thị không áp dụng/chưa có mẫu thay vì 0%. Khi so sánh phải cùng định nghĩa tử số, đơn vị khử trùng, mẫu số, phạm vi cơ sở/hàng/ngày, thời điểm chốt và quy tắc dữ liệu nhập muộn; nếu khác cần ghi rõ, không gộp số tùy tiện.
6. `CALLING` là mã từ điển nội bộ của bài, không thuộc bộ mã vòng đời `Task.status` R4. Cần quyết định ánh xạ/profile được thống nhất và kiểm chứng; phân biệt trạng thái vòng đời với trạng thái nghiệp vụ chi tiết, không suy ra tương đương chỉ vì tên gần nghĩa. Tra cấu trúc chính thức tại [HL7 FHIR R4 — Task](https://hl7.org/fhir/R4/task.html).

</details>

## Checklist trước khi xuất bản

- [ ] Xác định phiếu theo đúng cơ sở, ngày, hàng, lượt và công đoạn; mã công khai không bị dùng làm định danh toàn hệ thống.
- [ ] Chứng minh một khóa công việc không sinh hai phiếu chưa kết thúc khi tạo, gọi lại hoặc đưa lại hàng.
- [ ] Kiểm thử mọi chuyển trong ma trận và từ chối đường tắt `SKIPPED` → `SERVING`, `SERVING` → `SKIPPED`.
- [ ] Phân biệt nhận lệnh, xác nhận phát và xác nhận người đến; lỗi loa/mất mạng không tự tạo sự kiện bỏ lượt.
- [ ] Kiểm thử xung đột hai quầy, một quầy nhận hai phiếu và lệnh từ phiên cũ; mỗi thao tác thắng có đúng chủ sở hữu/phiên bản.
- [ ] Gửi lại cùng mã yêu cầu không thêm lần gọi, đoạn chờ, mốc bắt đầu hoặc phiếu; gọi lại chủ động vẫn có dấu vết riêng.
- [ ] Giữ `firstQueuedAt`, các đoạn chờ và chính sách `queueOrderAt`; ca `PH-G01` khớp 6 + 2 + 3 + 4 = 15 phút.
- [ ] Chốt bốn phiếu thành 3 hoàn tất + 1 hủy; ghi đúng 0 bỏ lượt hiện tại, 1 sự kiện lịch sử và mẫu số từng tỷ lệ.
- [ ] Tách hủy phiếu, hủy yêu cầu, điều chỉnh phần mỗi bên chịu, phải hoàn và đã chi hoàn; kiểm tra chứng từ trước ghi đã hoàn.
- [ ] Kiểm tra quyền tại thao tác và dữ liệu công khai tối thiểu; nghi trùng hồ sơ chỉ gộp sau duyệt, giao lại kết quả giữ đúng phiên bản và bằng chứng cũ.

## Tài liệu tham khảo

- [HL7 FHIR R4 — Appointment](https://hl7.org/fhir/R4/appointment.html): tham chiếu đối tượng lịch được đặt trước; không dùng trạng thái lịch hẹn làm trạng thái phiếu hàng đợi tại cơ sở.
- [HL7 FHIR R4 — Encounter](https://hl7.org/fhir/R4/encounter.html): tham chiếu ranh giới lượt tương tác, quan hệ với lịch và lịch sử trạng thái; không đồng nhất lượt với một bước phục vụ.
- [HL7 FHIR R4 — Task](https://hl7.org/fhir/R4/task.html): tham chiếu việc theo dõi hoạt động thực hiện, quản lý trạng thái và các hàng công việc. Task có trạng thái vòng đời và trường ngữ cảnh nghiệp vụ; muốn ánh xạ mô hình bài này cần quyết định riêng, không gán trực tiếp `CALLING` vào bộ mã `Task.status`.
- [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tham chiếu nhật ký kiểm toán và kiểm soát truy cập; không thay cho sổ thu/hoàn hay toàn bộ lịch sử vận hành.

Các tài liệu trên không ban hành chính sách “gọi bao nhiêu lần”, “chờ bao lâu”, “trở lại đứng vị trí nào” cho ca giả lập. Những lựa chọn hàng đợi, quyền thao tác và số tiền ở đây là dữ liệu/thiết kế học tập phải được xác nhận lại với cơ sở trước khi áp dụng thực tế.
