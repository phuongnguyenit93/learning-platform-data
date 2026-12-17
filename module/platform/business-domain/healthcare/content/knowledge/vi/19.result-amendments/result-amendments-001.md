# Phân biệt bổ sung, đính chính, thu hồi và phát hành lại kết quả

> **Trọng tâm bài học:** phân loại đúng ý định bổ sung, đính chính, thu hồi và phát hành lại để truy được nội dung, hiệu lực và từng lần phân phối. **Nguyên tắc cốt lõi:** chỉ thực thi đầu vào đúng thẩm quyền, giữ nguyên lịch sử và tách việc quản lý phiên bản khỏi quyền gửi, bằng chứng ACK và quyết định viện phí.

## Mục tiêu học tập

- Phân biệt bốn loại sự kiện theo ba trục nội dung, hiệu lực và phân phối trong một yêu cầu đã được duyệt.
- Thiết kế bộ khóa liên kết báo cáo, phiên bản, hiện vật, quyết định và lần phân phối mà không ghi đè lịch sử.
- Kiểm chứng bản hiện hành khi có thu hồi, yêu cầu đồng thời hoặc sự kiện đến lệch thứ tự.
- Xác định quyền cần kiểm tra lại tại thời điểm thực thi và bằng chứng đủ để đóng từng công việc thông báo.
- Đối soát trách nhiệm thanh toán và số dư khi gửi lại hoặc thay đổi kết quả nhưng chưa có quyết định tài chính.
- Viết tiêu chí nghiệm thu cho thử lại chống lặp, ACK đến trễ và công việc gửi thất bại bằng dữ liệu giả lập.

## 1. Phạm vi của bài học

Trong vận hành dữ liệu y tế, câu “kết quả đã sửa và gửi lại” chưa đủ để xác định hệ thống phải ghi nhận điều gì. Nội dung được bổ sung hay thay thế? Bản nào còn hiệu lực? Gửi lại đúng bản đã duyệt hay tạo một bản nội dung mới? Những bên từng nhận bản cũ đã xác nhận đến đâu? Viện phí có căn cứ điều chỉnh riêng hay không?

Bài học thuộc BUSINESS_DOMAIN_HEALTHCARE, tập trung vào hồ sơ, lượt, chỉ định, bản ghi kết quả, kênh phát hành và viện phí/bảo hiểm. Các kỹ thuật BA nền tảng đã thuộc BUSINESS_ANALYSIS; ở đây chỉ áp dụng vào các đối tượng và ngoại lệ đặc thù của dòng dữ liệu kết quả.

**Ranh giới bắt buộc:** mọi tổ chức, mã, nội dung báo cáo, số tiền và chính sách dưới đây đều giả lập. Nội dung báo cáo chỉ được biểu diễn bằng khối dữ liệu trừu tượng như `PAYLOAD-A`. Bài không đánh giá ý nghĩa chuyên môn, không quyết định phải bổ sung hoặc sửa kết quả như thế nào, không hướng dẫn chẩn đoán hay điều trị. Mọi ý định thay đổi đều là đầu vào đã được người có thẩm quyền xác định; hệ thống chỉ kiểm tra, ghi nhận và thực thi trong phạm vi được cấp.

## 2. Bốn cách gọi, ba trục khác nhau

Các tên gọi nghiệp vụ có thể khác giữa cơ sở và sản phẩm. Vì vậy, trước khi ánh xạ sang mã tích hợp, phải thống nhất định nghĩa nội bộ. Bảng sau là quy ước thiết kế của tình huống học tập, không phải quy định áp dụng chung cho các cơ sở y tế.

| Sự kiện | Ý định đầu vào đã có thẩm quyền | Điều cần ghi nhận | Không được ngầm suy ra |
| --- | --- | --- | --- |
| **Bổ sung** | Thêm một phần được duyệt, không thay thế nội dung đã có | Phần được thêm, bản nền, người duyệt, quan hệ phiên bản | Bản cũ bị xóa hoặc toàn bộ nội dung cũ bị kết luận là sai |
| **Đính chính** | Thay thế một phần xác định theo yêu cầu đã được duyệt | Phạm vi thay đổi, bản trước/sau, căn cứ, thẩm quyền | Hệ thống được tự chọn nội dung mới hay áp dụng sang bản ghi khác |
| **Thu hồi** | Ngừng cho phép sử dụng bản ghi hoặc chuỗi bản được chỉ định theo quyết định hợp lệ | Đích, phạm vi, hiệu lực, lý do hành chính, bên đã nhận và trạng thái thông báo | Xóa lịch sử, xóa mọi bản tải xuống, hoàn tiền tự động hoặc có bản thay thế sẵn |
| **Phát hành lại** | Phân phối lại một phiên bản đủ điều kiện theo phạm vi được duyệt | Phiên bản nội dung, hiện vật được phát hành, người nhận, kênh, lần gửi và ACK | Một dịch vụ mới đã diễn ra, nội dung mới được duyệt, bản đã thu hồi tự sống lại |

Ba trục phải tách riêng:

1. **Nội dung:** có gì được thêm hoặc thay thế? Đây là trục phiên bản nội dung.
2. **Hiệu lực sử dụng:** bản nào đủ điều kiện xuất hiện như bản hiện hành? Đây là trục điều khiển hiệu lực.
3. **Phân phối:** bản nào được gửi cho ai, qua kênh nào, lần nào? Đây là trục phát hành và xác nhận.

Một thao tác thực tế có thể chứa nhiều sự kiện liên kết. Chẳng hạn, “đính chính rồi phát hành lại” gồm một thay đổi nội dung đã duyệt và ít nhất một lần phân phối bản mới. Không ép hai việc thành một trạng thái `SENT_CORRECTED` duy nhất rồi làm mất khả năng trả lời ai đang giữ phiên bản nào.

### 2.1. Bổ sung không phải ghi đè

Trong mô hình giả lập, phiên bản `v2` có thể gồm phần nội dung bất biến của `v1` cộng thêm đoạn `NOTE-B` đã duyệt. `v1` vẫn được giữ nguyên để đối chiếu; màn hình thông thường chọn `v2` nếu nó là bản hiện hành hợp lệ. Quan hệ `addsTo=v1` cho biết nguồn gốc, không có nghĩa người xem chỉ cần đọc phần mới tách rời khỏi bản nền.

Nếu yêu cầu vừa thêm đoạn mới vừa thay thế phần cũ, bộ phận tiếp nhận không tự chọn một nhãn thuận tiện. Yêu cầu phải chỉ rõ các phần đã được duyệt và loại sự kiện tương ứng. Nếu thiếu, chuyển về trạng thái chờ làm rõ, không suy đoán từ khác biệt văn bản.

### 2.2. Đính chính cần phạm vi xác định

Ví dụ hành chính: quyết định đã duyệt yêu cầu đổi nhãn hiển thị tài liệu từ `PHIEU-A` thành `PHIEU-B`, giữ nguyên khối nội dung trừu tượng. Hệ thống ghi phiên bản mới và dấu vết thay đổi nhãn; không suy ra phải sửa thông tin người bệnh, gộp hồ sơ hoặc thay một chỉ định khác.

Việc so sánh hai bản có thể hỗ trợ phát hiện thay đổi ngoài phạm vi. Nó không trao quyền cho phần mềm quyết định nội dung chuyên môn nào đúng. Nếu bản được nộp chứa khác biệt ngoài phạm vi được phê duyệt, hồ sơ yêu cầu cần được trả về đúng vai trò có thẩm quyền.

### 2.3. Thu hồi cần đích và phạm vi hiệu lực

“Thu hồi kết quả” có thể được dùng để chỉ thu hồi một phiên bản, ngừng phát hành cả chuỗi hiện hành, hoặc vô hiệu hóa một hiện vật phát hành nhầm. Ba đích này khác nhau. Yêu cầu hợp lệ phải định danh đích; tác nhân thực hiện không tự mở rộng hoặc thu hẹp phạm vi.

Trong mô hình bài học, khi chuỗi bản hiện hành bị thu hồi, truy vấn “bản dùng hiện tại” trả về trạng thái không có bản đủ điều kiện, kèm thông tin hành chính phù hợp quyền truy cập. Nó **không lùi tự động về bản cũ**. Lịch sử và bằng chứng được giữ trong khu vực có quyền riêng.

Thu hồi trên máy chủ cũng không chứng minh đã xóa được bản giấy, bản tải xuống hoặc dữ liệu tại hệ thống khác. Phải theo dõi thông báo và đối soát theo từng bên đã nhận; không thay thế bằng lời hứa “đã thu hồi toàn bộ”.

### 2.4. Phát hành lại không đồng nghĩa phiên bản nội dung mới

Nếu gửi lại cùng một hiện vật đã duyệt, lần phân phối mới có mã riêng nhưng vẫn tham chiếu cùng phiên bản và dấu kiểm toàn vẹn. Nếu tạo tệp trình bày mới, hiện vật mới phải có mã và quan hệ với cùng bản nội dung; chính sách giả lập yêu cầu kiểm tra các thành phần được phép thay đổi. Không dùng hàm băm của hai tệp khác nhau để kết luận nội dung nghiệp vụ tương đương.

Nếu nội dung nghiệp vụ thay đổi, phải có bước quản lý thay đổi và phê duyệt tương ứng trước lần phát hành mới. Không gắn nhãn “in lại” để vượt qua bước đó. Bản đã thu hồi không đủ điều kiện gửi lại chỉ vì nó từng được duyệt; cần đầu vào có thẩm quyền riêng để xác lập bản đủ điều kiện và phạm vi phát hành sau đó.

## 3. Các đối tượng cần tách trong mô hình dữ liệu

| Đối tượng | Khóa minh họa | Trách nhiệm |
| --- | --- | --- |
| Báo cáo logic | `RPT-101` | Định danh chuỗi bản của một báo cáo; liên kết hồ sơ, lượt và chỉ định đã xác minh |
| Phiên bản nội dung | `RPT-101/v2` | Bản chụp bất biến của nội dung được quản lý; tham chiếu bản trước và quyết định duyệt |
| Yêu cầu thay đổi | `CHG-102` | Ý định đã được xác định, bản nền, phạm vi, căn cứ, người lập và trạng thái xử lý |
| Quyết định thẩm quyền | `AUTH-102` | Ai được quyền duyệt việc gì, trên đối tượng nào, có hiệu lực lúc nào |
| Sự kiện hiệu lực | `CTL-103` | Thu hồi hoặc thay đổi điều kiện sử dụng theo quyết định; có thứ tự riêng |
| Hiện vật phát hành | `ART-101-v2-A` | Tệp/bản thể hiện cụ thể của phiên bản, mã kiểm toàn vẹn và thông tin trình bày |
| Lần phân phối | `DEL-104` | Hiện vật, phiên bản, người nhận, mục đích, kênh và mã tương quan |
| Xác nhận | `ACK-104-T` | Loại xác nhận, bên xác nhận, đích chính xác, kết quả và thời điểm |
| Điều chỉnh tài chính | `FIN-201` | Căn cứ thu/hoàn/phân bổ riêng, chứng từ và bên chịu trách nhiệm |

`v2` là ký hiệu phiên bản nghiệp vụ trong bài, không mặc định bằng `meta.versionId` của một máy chủ tích hợp. Một bản ghi có thể được cập nhật kỹ thuật nhiều lần mà không phát sinh bản nội dung mới đã phát hành. Ngược lại, bản nội dung mới phải được nhận diện rõ ngay cả khi máy chủ bên nhận dùng cách đánh số riêng.

Không lấy tên tệp, thời điểm nhận gần nhất hoặc số lớn nhất làm bằng chứng duy nhất của “bản đúng”. Khóa nghiệp vụ, quan hệ phiên bản, quyết định duyệt và sự kiện hiệu lực đều cần được xét đến.

### 3.1. Hợp đồng sự kiện minh họa

Đây là cấu trúc nội bộ giả lập, không phải tài nguyên FHIR hay đặc tả API bắt buộc:

```json
{
  "eventId": "EVT-102",
  "eventType": "APPEND_APPROVED",
  "reportId": "RPT-101",
  "baseContentVersion": "v1",
  "newContentVersion": "v2",
  "changeRequestId": "CHG-102",
  "authorityDecisionId": "AUTH-102",
  "scope": "approved-opaque-segment-NOTE-B",
  "expectedControlSequence": 1,
  "occurredAt": "2030-04-08T10:00:00+07:00",
  "recordedAt": "2030-04-08T10:00:03+07:00",
  "idempotencyKey": "RPT-101-CHG-102-APPEND",
  "financialImpact": "NO_ADJUSTMENT_AUTHORIZED"
}
```

`occurredAt` mô tả thời điểm sự kiện theo nguồn; `recordedAt` là lúc hệ thống ghi nhận. Sự kiện đến trễ vẫn giữ hai giá trị riêng, không sửa thời gian để trông như xử lý đúng hạn. `expectedControlSequence` giúp phát hiện đầu vào đang dựa trên trạng thái cũ; nó không chứng minh người gửi có quyền.

Khóa chống lặp cũng phải gắn với nội dung yêu cầu. Cùng khóa và cùng dữ liệu được nhận lại thì trả kết quả xử lý trước đó. Cùng khóa nhưng khác đích hoặc khác nội dung phải báo xung đột, không âm thầm bỏ qua.

## 4. Luồng xử lý và các điều kiện chặn

```mermaid
flowchart TD
    A["Nhận ý định đã được xác định bởi vai trò có thẩm quyền"] --> B{"Đủ đích, phạm vi, bản nền và bằng chứng quyền?"}
    B -- Không --> H["Chờ làm rõ hoặc từ chối có lưu vết"]
    B -- Có --> C{"Còn khớp trạng thái và thứ tự hiện tại?"}
    C -- Không --> X["Chặn xung đột; yêu cầu rà soát lại phạm vi"]
    C -- Có --> D{"Loại sự kiện đã được duyệt"}
    D -- Bổ sung hoặc đính chính --> E["Ghi bản nội dung mới và quan hệ nguồn gốc"]
    D -- Thu hồi --> F["Ghi sự kiện hiệu lực đúng phạm vi"]
    D -- Phát hành lại --> G["Chọn bản và hiện vật đang đủ điều kiện"]
    E --> I["Đánh giá quyền phân phối và tạo công việc gửi"]
    F --> J["Lập danh sách bên đã nhận cần thông báo"]
    G --> I
    I --> K["Theo dõi gửi, xác nhận và đối soát"]
    J --> K
    K --> L["Đánh giá tác động tài chính bằng quy trình riêng"]
```

Sơ đồ thể hiện nhánh áp dụng sự kiện mới. Với yêu cầu nhận lại, phải tra khóa chống lặp và đối chiếu dữ liệu trước khi định áp dụng lại; nếu đã xử lý thì trả kết quả cũ, không chạy lại bước tạo phiên bản trên bản nền cũ. Việc trả kết quả cũng tuân thủ quyền truy cập hiện tại; mọi thao tác gửi tiếp vẫn phải kiểm tra quyền và hiệu lực tại điểm thực thi.

Đây là luồng ghi nhận và phân phối hành chính, không phải luồng ra quyết định chuyên môn. Công việc thông báo và đánh giá tài chính có thể tiếp tục sau khi sự kiện nội dung/hiệu lực đã được lưu. Vì vậy, cần ghi rõ tiêu chí hoàn tất của từng phần, thay vì một nút “xong” che mọi việc còn mở.

### 4.1. Các bất biến thiết kế

- Bản nội dung đã phát hành không bị sửa đè. Thay đổi hợp lệ tạo quan hệ mới có thể truy ngược.
- Sự kiện chỉ được áp dụng trên đúng đích và bản nền đã được cho phép. Bản nền lệch cần được rà soát lại, không tự trộn.
- Một yêu cầu không được coi là đã duyệt chỉ vì người lập có tài khoản hoặc gửi từ một hệ thống tin cậy.
- Trạng thái hiện hành phải xét cả phiên bản nội dung và hiệu lực. Bản mới nhất về thời gian không nhất thiết đủ điều kiện dùng.
- Thu hồi không làm mất lịch sử và không tự khôi phục bản trước. Phạm vi thu hồi phải được lưu rõ.
- Gửi thành công không sửa nội dung và không tự sinh dịch vụ mới. Gửi lại không được làm tăng số lượng tính phí.
- Mỗi ACK gắn với đúng lần phân phối, hiện vật và phiên bản; không dùng ACK của bản cũ để đóng công việc của bản mới.
- Một bản được chấp nhận ở nguồn chưa chắc đã được bên nhận tiếp nhận; trạng thái các hệ thống được đối soát thay vì đánh đồng.
- Dấu vết thất bại, bị từ chối, phát hiện xung đột và kiểm tra quyền cũng cần được giữ, với quyền xem log tách riêng.

### 4.2. Thực thi thay đổi không làm mất việc thông báo

Nếu ghi bản mới thành công nhưng gửi thông báo thất bại, không tạo thêm một bản nội dung giống hệt khi thử lại. Có thể dùng một công việc phân phối bền vững gắn với sự kiện đã lưu; chỉ thử lại phần chưa hoàn tất và giữ mã tương quan.

Nếu hệ thống dừng giữa chừng, khi khôi phục cần biết sự kiện nào đã được áp dụng, công việc gửi nào đã tạo, lần gửi nào có bằng chứng và điều gì vẫn chưa rõ. Thiết kế không được tuyên bố giao dịch xuyên nhiều hệ thống đã “nguyên tử” khi không có cơ chế bảo đảm điều đó.

## 5. Quyền, xác nhận và lưu vết

### 5.1. Không gom mọi quyền vào nút “sửa kết quả”

| Vai trò giả lập | Được làm trong bài | Không được tự làm |
| --- | --- | --- |
| Nhân viên tiếp nhận yêu cầu | Tạo hồ sơ hành chính, đính kèm căn cứ và theo dõi thiếu dữ liệu | Quyết định ý nghĩa chuyên môn hoặc tự duyệt thay đổi |
| Người duyệt được chỉ định | Xác nhận đúng loại, đích và phạm vi theo thẩm quyền đã cấp | Phê duyệt ngoài phạm vi cơ sở/đối tượng/thời gian được giao |
| Dịch vụ ghi nhận phiên bản | Áp dụng đầu vào đã duyệt, kiểm tra bản nền và lưu quan hệ | Tự chọn bản đúng từ nội dung khác nhau |
| Bộ phận phát hành | Phân phối đúng bản đủ điều kiện đến đúng người nhận | Khôi phục bản thu hồi hoặc mở rộng danh sách người nhận |
| Bộ phận viện phí/bảo hiểm | Đánh giá hồ sơ tài chính được giao và ghi điều chỉnh đã duyệt | Coi mọi đính chính là lý do thu thêm hoặc hoàn tiền |
| Người kiểm tra dấu vết | Truy xuất lịch sử theo nhiệm vụ và quyền được cấp | Sửa hoặc xóa bằng chứng để che sai lệch |

Quyền cần xét theo **người thực hiện, hành động, đối tượng, đơn vị, mục đích và thời điểm**. Quyền xem bản hiện hành không mặc nhiên là quyền xem mọi lịch sử hoặc quyền tải toàn bộ nhật ký. Người từng được nhận `v1` cũng không mặc nhiên còn quyền nhận `v3`.

Ở thời điểm công việc được thực thi, hệ thống kiểm tra lại quyền và điều kiện hiệu lực. Một quyết định hợp lệ trước đây không phải giấy phép gửi mãi đến mọi người nhận cũ. Nếu việc thông báo thu hồi cần cơ chế thông báo giới hạn nội dung, chính sách đó phải được người có thẩm quyền xác định riêng; không gửi toàn bộ nội dung để “cho chắc”.

### 5.2. ACK phải có nghĩa rõ ràng

Trong bài, phân biệt ba mức bằng chứng:

1. **Kết quả vận chuyển:** kênh gửi cho biết đã nhận gói tin hay báo lỗi. Điều này chưa chứng minh ứng dụng đích lưu được bản hợp lệ.
2. **Xác nhận ứng dụng:** ứng dụng nhận phản hồi đã chấp nhận hoặc từ chối lần phân phối cụ thể, kèm phiên bản và mã tương quan.
3. **Xác nhận nghiệp vụ được yêu cầu:** một vai trò được xác định xác nhận đã xử lý công việc hành chính theo chính sách giả lập, ví dụ đã đánh dấu bản cũ không còn được chọn như bản hiện hành tại hệ thống của họ.

Không mức nào tự chứng minh một người đã hiểu nội dung chuyên môn. Tên ACK ở hệ thống thật có thể khác; hợp đồng tích hợp phải định nghĩa nghĩa, đích, mã phản hồi, giới hạn thời gian và cách xử lý thiếu ACK. Không gắn nhãn “đã thông báo” chỉ vì một hàng đã được thêm vào hàng đợi gửi.

Khi hết hạn chờ, trạng thái là **chưa có bằng chứng hoàn tất**, không phải “bên nhận đã bỏ qua”. Nhân viên điều phối được giao rà soát mã lỗi, thử lại trong quyền cho phép hoặc chuyển cấp theo chính sách vận hành. Bài không đặt ngưỡng thời gian xử lý chuyên môn.

### 5.3. Hai nhóm bằng chứng khác mục đích

**Nguồn gốc phiên bản** trả lời bản này được tạo từ bản nào, bởi hoạt động nào và theo quyết định của ai. **Nhật ký truy cập/thao tác** trả lời ai đã đọc, xuất, gửi, từ chối hay thực thi điều gì, khi nào và kết quả ra sao. Một nhóm không thay thế nhóm kia.

Tối thiểu cần truy được: mã báo cáo, phiên bản, sự kiện, yêu cầu, quyết định, tác nhân, hành động, đích, phạm vi, thời điểm hiệu lực và ghi nhận, kết quả, lỗi, mã tương quan và quan hệ với hiện vật/lần phân phối. Log không cần chứa toàn bộ nội dung báo cáo nếu các tham chiếu và dữ liệu tối thiểu đã phục vụ mục đích kiểm tra; quyền xem và thời hạn lưu được xác định theo chính sách áp dụng.

## 6. Sản phẩm mẫu: một chuỗi bản, nhiều lần gửi

### 6.1. Dữ kiện ban đầu

Cơ sở giả lập `CS-MO-PHONG`, hồ sơ `HS-101`, lượt `LUOT-101`, chỉ định hành chính `YC-101` liên kết với báo cáo `RPT-101`. Nội dung là khối mờ, không có giá trị, diễn giải hay thông tin chuyên môn. Các liên kết này đã được xác minh từ trước; bài không thay đổi danh tính hay gộp hồ sơ.

Ngày giả lập `08/04/2030`, hệ thống có bản `v1`, nội dung `PAYLOAD-A`, nhãn `PHIEU-A`, quyết định `AUTH-101`. Hai bên nhận được phép là `BEN-NHAN-A` và `BEN-NHAN-B`. Quy ước bài tập yêu cầu theo dõi xác nhận ứng dụng của mỗi lần phát hành; với thông báo thu hồi, còn cần công việc đối soát riêng cho mỗi bên.

Phí dịch vụ gốc là **600.000 đồng**, trong đó trách nhiệm giả lập của người sử dụng là **200.000 đồng**, của bên chi trả là **400.000 đồng**. Toàn bộ đã được thanh toán. Không có khoản thu/hoàn nào khác và không có dịch vụ mới trong tình huống.

### 6.2. Chuỗi sự kiện đã được phê duyệt

| Mốc giả lập | Đầu vào có thẩm quyền | Cách ghi nhận hành chính |
| --- | --- | --- |
| 09:00 | Phát hành `v1` theo `AUTH-101` | Tạo hiện vật `ART-v1`, hai lần phân phối `DEL-101-A`, `DEL-101-B` |
| 10:00 | `CHG-102`/`AUTH-102`: thêm đoạn trừu tượng `NOTE-B`, không đổi phần cũ | Tạo `v2`, quan hệ bổ sung từ `v1`; phát hành hiện vật `ART-v2` |
| 10:20 | Yêu cầu gửi lại đúng `ART-v2` cho A sau lỗi kênh trước đó | Tạo lần phân phối mới cho `v2`; không tạo `v3` và không sinh phí |
| 11:00 | `CHG-103`/`AUTH-103`: sửa riêng nhãn hiển thị thành `PHIEU-B` | Tạo `v3`, quan hệ đính chính từ `v2`; giữ nội dung trừu tượng, lưu phạm vi được duyệt |
| 11:30 | `AUTH-104`: thu hồi chuỗi hiện hành của `RPT-101`, có hiệu lực ngay tại mốc này | Ghi `CTL-104`, chặn phát hành thông thường của chuỗi; lập công việc thông báo theo lịch sử phân phối |
| 11:40 | Tác vụ cũ yêu cầu gửi lại `v3`, không có quyết định mới | Chặn do không đủ điều kiện hiện hành, lưu lý do; không suy ra được khôi phục |

Các mốc chỉ phục vụ thứ tự hành chính giả lập. Không dùng chúng làm khuyến nghị về thời gian xử lý tại cơ sở thực tế.

### 6.3. Truy vấn “bản hiện hành” phải trả gì?

- Sau 09:00 và trước 10:00: `v1` đủ điều kiện theo dữ kiện giả lập.
- Sau 10:00 và trước 11:00: `v2` là bản hiện hành; lịch sử còn `v1`.
- Sau 11:00 và trước 11:30: `v3` là bản hiện hành; `v1`, `v2` không biến mất.
- Từ 11:30: không có bản đủ điều kiện dùng như bản hiện hành theo phạm vi `AUTH-104`. Không tự chọn lại `v2` hoặc `v1`.

Tạo một bản mới sau đó nằm ngoài dữ kiện đã cho. Muốn làm tiếp phải có đầu vào và quyết định hợp lệ mới; phần mềm không tự viết nội dung thay thế, không tự khôi phục chuỗi và không chọn nội dung dựa trên lịch sử.

### 6.4. Đối soát bên nhận, không chỉ đối soát số lần gửi

Giả sử A đã xác nhận ứng dụng cho `v3`, B mới xác nhận cho `v1`. Khi phát sinh thu hồi chuỗi, cả A và B đều nằm trong tập cần rà soát theo chính sách giả lập vì đều từng nhận một bản thuộc chuỗi đó. Không chỉ tìm người đã nhận phiên bản mới nhất.

Nếu cổng gửi báo đã giao thông báo cho cả hai nhưng chỉ A xác nhận ứng dụng, trạng thái của B vẫn còn mở. ACK muộn của B cho `v1` không đóng thông báo thu hồi `CTL-104`; nó được lưu đúng đích và có thể cho thấy một phần việc cũ đã hoàn tất sau khi hiệu lực thay đổi. Hệ thống phải giữ cả hai sự kiện, không cho ACK muộn làm bản cũ trở lại hiện hành.

Nếu B đã tải tệp trước đó, phần mềm nguồn chỉ có thể ghi nhận việc đã thông báo và bằng chứng đối soát nhận được. Không báo “tệp trên máy B đã bị xóa” khi không có bằng chứng và không có quyền thực hiện việc đó.

### 6.5. Đối soát viện phí độc lập

Bổ sung, đính chính nhãn, thu hồi chuỗi hoặc gửi lại trong tình huống không tạo dịch vụ mới và chưa có quyết định tài chính. Vì vậy:

```text
Phí dịch vụ gốc                         600.000 đồng
Trách nhiệm người sử dụng               200.000 đồng
Trách nhiệm bên chi trả                 400.000 đồng
Tổng trách nhiệm                       600.000 đồng
Đã thanh toán                          600.000 đồng
Điều chỉnh được duyệt trong tình huống        0 đồng
Số dư còn phải thanh toán                    0 đồng
```

Bộ phận tài chính có thể nhận công việc **đánh giá tác động**, nhưng công việc đó khác với bút toán đã được duyệt và thực hiện. Nếu sau này có căn cứ hoàn hoặc phân bổ lại, phải có hồ sơ riêng, chỉ rõ chứng từ, khoản đã thu, đối tượng nhận, số tiền và thẩm quyền. Không xóa khoản thu gốc để che giấu dấu vết và không tự chuyển trách nhiệm giữa hai bên vì trạng thái báo cáo thay đổi.

### 6.6. Bộ đầu ra nghiệm thu của tình huống

Bảng sau là sổ phiên bản và hiệu lực sau toàn bộ chuỗi đã cho. Ký hiệu nối nội dung chỉ nhận diện các khối mờ đã được duyệt, không phải phép diễn giải nội dung chuyên môn.

| Bản/điều khiển | Thành phần được ghi nhận | Quan hệ và căn cứ | Kết quả tại cuối tình huống |
| --- | --- | --- | --- |
| `v1` / `ART-v1` | `PAYLOAD-A`, nhãn `PHIEU-A` | Bản gốc, `AUTH-101` | Lưu lịch sử; không được chọn làm bản hiện hành |
| `v2` / `ART-v2` | `PAYLOAD-A` và `NOTE-B`, nhãn `PHIEU-A` | Bổ sung từ `v1`, `CHG-102/AUTH-102` | Lưu lịch sử; gửi lại lúc 10:20 vẫn là bản này |
| `v3` / hiện vật `ART-v3` | Giữ các khối mờ của `v2`, nhãn `PHIEU-B` | Đính chính từ `v2`, `CHG-103/AUTH-103` | Bản nội dung cuối đã có, nhưng không còn đủ điều kiện sau thu hồi |
| `CTL-104` | Hiệu lực thu hồi chuỗi `RPT-101` từ 11:30 | `AUTH-104`; không phải phiên bản nội dung thứ tư | Chặn gửi thông thường, không khôi phục `v1` hay `v2` |

Mã `ART-v3` đặt ở đây là định danh hiện vật minh họa của lần phát hành `v3`. Lần gửi lại `ART-v2` lúc 10:20 phải có mã phân phối mới, chẳng hạn `DEL-102-A-R1`, liên kết lần lỗi trước đó và cùng `RPT-101/v2`; mã này không thay thế mã sự kiện tạo nội dung.

| Đầu ra cuối chuỗi | Bằng chứng đã có trong dữ kiện | Trạng thái đúng / phần còn thiếu |
| --- | --- | --- |
| Truy vấn hiện hành `RPT-101` | `CTL-104` đã có hiệu lực | Không có bản đủ điều kiện; lịch sử vẫn truy được theo quyền |
| Tác vụ gửi `v3` lúc 11:40 | Chưa có quyết định mới | Bị chặn; ghi lý do và người/tiến trình thực hiện |
| Đối soát `BEN-NHAN-A` | ACK ứng dụng cho `v3` và cho thông báo thu hồi | Giữ riêng hai ACK; chỉ đóng đối soát khi có bằng chứng nghiệp vụ mà chính sách tình huống yêu cầu |
| Đối soát `BEN-NHAN-B` | ACK ứng dụng cho `v1`; vận chuyển báo đã giao thông báo thu hồi | Còn mở; thiếu ACK ứng dụng cho thông báo và bằng chứng đối soát tương ứng |
| Hồ sơ tài chính | Thu đủ 600.000 đồng; chưa duyệt điều chỉnh | Tổng trách nhiệm 600.000 đồng, điều chỉnh 0 đồng, số dư 0 đồng |

Không tự thêm trạng thái “A đã đối soát xong” vì dữ kiện mới nêu ACK ứng dụng, chưa nêu xác nhận nghiệp vụ riêng. Hồ sơ bàn giao gồm sổ phiên bản, sự kiện hiệu lực, từng lần phân phối/ACK, danh sách công việc còn mở và đối soát tài chính; không gom chúng thành một dấu “hoàn tất”.

### 6.7. Vì sao chọn thiết kế này?

1. **Tách chuỗi logic khỏi bản nội dung và hiện vật:** truy được `v2` đã được gửi lại mà không tăng số bản nội dung; một hiện vật mới cũng không tự chứng minh đã có thay đổi nghiệp vụ.
2. **Dùng sự kiện hiệu lực riêng:** thu hồi chuỗi chặn cả cơ chế lùi về bản cũ; giữ nguyên bằng chứng về các bản đã từng phát hành thay vì xóa chúng.
3. **Đóng công việc theo đúng đích ACK:** B từng nhận `v1` vẫn cần thông báo; ACK cũ chỉ bổ sung bằng chứng cho lần cũ, không thể hoàn tất `CTL-104`.
4. **Tách quyền và viện phí:** quyền được duyệt nội dung không cấp quyền gửi vô hạn; số tiền chỉ đổi theo hồ sơ tài chính đã duyệt, tránh vừa lộ dữ liệu vừa thu trùng khi thử lại.

### 6.8. Tiêu chí chấp nhận đầu-cuối

| Mã | Given — Điều kiện | When — Sự kiện | Then — Đầu ra kiểm chứng được |
| --- | --- | --- | --- |
| AC-01 | `v1` còn khớp bản nền; `AUTH-102` đúng phạm vi | Áp dụng `CHG-102` | Có đúng một `v2` bất biến, liên kết `v1` và quyết định; `v1` không bị ghi đè |
| AC-02 | Cùng khóa chống lặp và dữ liệu của `CHG-102` đã ghi thành công | Nhận lại yêu cầu do mất phản hồi | Trả lại kết quả xử lý cũ; không tạo thêm bản nội dung hay phí |
| AC-03 | `ART-v2` còn đủ điều kiện; A còn quyền | Gửi lại sau lỗi kênh | Lần phân phối có mã mới, tham chiếu đúng `v2`/`ART-v2`; ACK gắn đúng lần gửi |
| AC-04 | `CTL-104` đã có hiệu lực cho chuỗi | Tác vụ cũ đòi gửi `v3` | Chặn phát hành; không lùi về bản trước, lưu lý do và công việc tiếp theo |
| AC-05 | B chưa xác nhận thông báo `CTL-104` | ACK của `v1` đến trễ | Ghi ACK vào đích cũ; đối soát thu hồi vẫn mở, không thay đổi hiệu lực ở nguồn |
| AC-06 | Phí gốc đã thanh toán đủ và chưa duyệt điều chỉnh | Bổ sung, đính chính, thu hồi hoặc gửi lại | Tổng trách nhiệm vẫn 600.000 đồng; điều chỉnh 0 đồng và số dư 0 đồng |

## 7. Ngoại lệ cần mô tả trước khi triển khai

| Ngoại lệ | Cách xử lý hành chính trong mô hình | Bằng chứng cần giữ |
| --- | --- | --- |
| Hai yêu cầu cùng dựa vào `v1` | Yêu cầu đến sau bị chặn nếu bản nền không còn khớp; chờ rà soát lại phạm vi | Hai mã yêu cầu, bản nền, thứ tự và quyết định xử lý |
| Ý định đầu vào ghi “sửa” nhưng không nêu loại hoặc đích | Chờ làm rõ; không tự phân loại từ nội dung | Phần còn thiếu, người được giao làm rõ, thời điểm |
| Quyền duyệt không bao phủ cơ sở hoặc đối tượng | Không áp dụng sự kiện; chuyển đúng đầu mối theo quy trình được phép | Kết quả kiểm tra quyền và lý do từ chối |
| Yêu cầu thu hồi đến khi đang có công việc gửi | Kiểm tra lại hiệu lực tại điểm gửi; chặn việc chưa gửi khi không còn đủ điều kiện; lần đã gửi được đưa vào đối soát | Mốc hiệu lực, trạng thái công việc, bằng chứng gửi |
| Nhận thông báo thu hồi trước bản phát hành do lệch thứ tự kênh | Lưu sự kiện điều khiển; không cho bản phát hành đến trễ tự trở thành bản hiện hành | Mã chuỗi, thứ tự nguồn, đích và trạng thái đối soát |
| Thử lại sau lỗi nhưng không biết lần trước đã nhận hay chưa | Giữ mã tương quan/khóa chống lặp, truy vấn hoặc đối soát trước khi kết luận | Bằng chứng đã có và phần chưa xác định |
| Người nhận mất quyền trước lần gửi lại | Không gửi theo danh sách cũ một cách tự động; kiểm tra phạm vi thông báo được phép riêng | Chính sách tại thời điểm thực thi và kết quả đánh giá |
| Tệp trình bày không khớp bản nội dung đã duyệt | Chặn phát hành hiện vật; giao rà soát đúng vai trò, không sửa nội dung tại cổng gửi | Phiên bản, mã hiện vật, dấu kiểm và lỗi |
| Bên nhận yêu cầu hoàn phí vì đã nhận thông báo thu hồi | Mở hồ sơ tài chính nếu đủ điều kiện tiếp nhận; chưa ghi nhận hoàn khi chưa có quyết định | Yêu cầu, chứng từ liên quan và trạng thái xét duyệt |

Không dùng câu “đã xử lý lỗi” làm bằng chứng cuối cùng. Mỗi nhánh phải nói rõ cái gì bị chặn, cái gì đã được lưu, ai có trách nhiệm tiếp theo và điều kiện nào cho phép tiếp tục.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Ghi đè `v1` rồi đổi nhãn thành “đã sửa” | Gộp yêu cầu và phiên bản; không còn chứng minh bên nhận đã nhận nội dung nào | Sai: thay nội dung trong bản đã phát hành → Đúng: tạo bản mới bất biến, ghi bản nền, phạm vi và quyết định duyệt |
| Tự ánh xạ mọi “thu hồi” thành `cancelled` | Không đọc định nghĩa mã/đích; hai hệ thống có thể hiểu sai cùng một thông báo | Ghi rõ thu hồi bản, chuỗi hay hiện vật; đối chiếu bộ mã và profile đã thống nhất trước khi ánh xạ |
| Sau thu hồi chuỗi, chọn lại `v2` vì đó là bản cũ chưa xóa | Chỉ sắp xếp phiên bản mà bỏ qua hiệu lực; tiếp tục phát hành bản không đủ điều kiện | Truy vấn đồng thời phiên bản và sự kiện điều khiển; trường hợp `CTL-104` phải trả “không có bản đủ điều kiện” |
| Đánh dấu thu hồi đã xong khi có báo giao từ kênh gửi | Đánh đồng vận chuyển với chấp nhận ứng dụng/đối soát; bỏ sót bên nhận chưa xử lý | Lưu riêng từng loại ACK và đích; công việc chỉ đóng khi đủ tập bằng chứng được chính sách yêu cầu |
| Thử lại một yêu cầu thành công bằng cách tạo thêm phiên bản | Không tra khóa chống lặp khi mất phản hồi; lịch sử và công việc thông báo bị nhân đôi | Cùng khóa/cùng dữ liệu trả kết quả cũ; cùng khóa/khác dữ liệu báo xung đột; chỉ thử lại phần phân phối chưa xong |
| Dùng quyền gửi của lần trước cho mọi lần phát hành lại | Coi quyền là thuộc tính vĩnh viễn; gửi nội dung cho người đã mất quyền | Kiểm tra lại người nhận, mục đích, phạm vi và hiệu lực ở thời điểm gửi; thông báo thu hồi dùng chính sách riêng nếu cần |
| Tăng phí theo số lần gửi hoặc hoàn ngay khi thu hồi | Gộp vòng đời báo cáo với sổ tài chính; thu trùng hoặc hoàn khi chưa có căn cứ | Giữ phí gốc và trách nhiệm mỗi bên; chỉ ghi bút toán điều chỉnh khi có hồ sơ và quyết định tài chính hợp lệ |

## Bài thực hành

### Bài tập 1: phân loại đúng sự kiện

Với báo cáo giả lập `RPT-201/v1`, từng yêu cầu dưới đây đã được người có thẩm quyền nêu rõ ý định và phạm vi. Các trường hợp độc lập, không cộng dồn:

1. Thêm `NOTE-X` mà không thay đổi phần cũ.
2. Thay đúng nhãn tài liệu `TEM-01` bằng `TEM-02` theo quyết định hợp lệ.
3. Gửi lại đúng hiện vật của `v1` cho người nhận còn quyền sau lỗi kết nối; bản vẫn đủ điều kiện.
4. Ngừng sử dụng chuỗi hiện hành theo quyết định thu hồi; chưa có bản thay thế.

Hãy xác định loại sự kiện, có cần bản nội dung mới không, cần mã lần phân phối mới trong trường hợp nào, và điều gì tuyệt đối không được tự suy ra. Không cần và không được thêm nội dung chuyên môn vào báo cáo.

### Bài tập 2: tách viện phí

Một dịch vụ giả lập có phí 900.000 đồng, trách nhiệm bên sử dụng 300.000 đồng và bên chi trả 600.000 đồng; đã thanh toán đầy đủ. Có hai lần gửi lại cùng bản đủ điều kiện, sau đó có yêu cầu đánh giá tài chính nhưng chưa có quyết định điều chỉnh. Lập bảng tổng phí, tổng trách nhiệm, tổng đã thanh toán, điều chỉnh đã được duyệt và số dư. Nêu vì sao số lần gửi không được dùng làm số lượng dịch vụ tính phí.

### Bài tập 3: ACK đến trễ

`BEN-NHAN-C` xác nhận ứng dụng cho `RPT-301/v1` sau khi nguồn đã ghi thu hồi chuỗi. Chưa có xác nhận nào cho thông báo thu hồi. Hãy mô tả trạng thái bản hiện hành ở nguồn, cách lưu ACK đến trễ, công việc còn mở và bằng chứng cần có trước khi đóng công việc thông báo. Phân biệt rõ điều đã biết với điều chưa biết ở hệ thống nhận.

### Bài tập 4: yêu cầu đồng thời và thử lại sau lỗi

Báo cáo giả lập `RPT-401/v1` đang ở thứ tự điều khiển `7`. Hai yêu cầu độc lập có thẩm quyền phù hợp đều khai bản nền `v1` và thứ tự `7`: `CHG-401A` bổ sung khối mờ `NOTE-4`, `CHG-401B` đính chính nhãn `TEM-4` thành `TEM-5`. A được áp dụng trước, tạo `v2`; sau khi lưu thành công thì phần gửi bị lỗi. B đến sau. Tiếp đó A được nhận lại với cùng khóa chống lặp và cùng dữ liệu. Chưa có quyết định tài chính hay thu hồi nào. Không thêm hoặc diễn giải nội dung chuyên môn.

Lập bảng kết quả cho ba lần xử lý: A đầu tiên, B đến sau, A thử lại. Mỗi dòng cần nêu có tạo bản không, trạng thái công việc gửi, bằng chứng giữ lại và vai trò phải xử lý tiếp. Viết hai tiêu chí Given–When–Then để chứng minh không tự trộn yêu cầu B và không nhân đôi phiên bản do thử lại A; chỉ rõ điều kiện để B được tiếp tục.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài tập 1**

| Trường hợp | Phân loại | Bản nội dung / lần phân phối | Không tự suy ra |
| --- | --- | --- | --- |
| 1 | Bổ sung | Tạo bản nội dung mới từ bản nền; nếu gửi bản mới thì tạo lần phân phối riêng | Không xóa phần cũ hoặc kết luận phần cũ sai |
| 2 | Đính chính nhãn | Tạo bản mới và lưu phạm vi đổi nhãn; việc gửi là bước riêng | Không đổi khối mờ, danh tính hay chỉ định ngoài phạm vi |
| 3 | Phát hành lại | Không tạo bản nội dung mới; tạo mã lần phân phối mới gắn đúng hiện vật `v1` | Không thêm dịch vụ tính phí hay tạo phê duyệt nội dung mới |
| 4 | Thu hồi chuỗi hiện hành | Ghi sự kiện hiệu lực, không tự tạo bản nội dung mới; thông báo có mã phân phối riêng | Không có bản thay thế sẵn, không tự lùi bản hoặc tự hoàn tiền |

Phân loại theo ý định và phạm vi đã được duyệt, không theo tên nút trên màn hình. Tạo bản nội dung và gửi bản đó là hai loại bản ghi khác nhau nên không bắt buộc xảy ra cùng thời điểm.

**Bài tập 2**

| Khoản đối soát | Giá trị |
| --- | --- |
| Phí dịch vụ gốc | 900.000 đồng |
| Trách nhiệm bên sử dụng | 300.000 đồng |
| Trách nhiệm bên chi trả | 600.000 đồng |
| Tổng trách nhiệm | 900.000 đồng |
| Tổng đã thanh toán | 900.000 đồng |
| Điều chỉnh đã được duyệt | 0 đồng |
| Số dư | 0 đồng |

Hai lần gửi lại chỉ tăng số bản ghi phân phối, không tăng số dịch vụ. “Đánh giá tài chính” mới là công việc đang xét, chưa phải bút toán được phép làm thay đổi khoản phải trả hoặc khoản đã thu.

**Bài tập 3**

Ở nguồn, chuỗi đã thu hồi nên không có bản hiện hành đủ điều kiện trong phạm vi thu hồi. Lưu ACK đến trễ vào đúng lần phân phối đã tham chiếu `RPT-301/v1`, cùng loại xác nhận, người gửi ACK, mã tương quan và thời điểm; không ghi nó vào công việc thông báo thu hồi. Công việc thông báo vẫn mở vì chưa có xác nhận đúng đích. Cần bằng chứng ứng dụng và, nếu chính sách yêu cầu, đối soát nghiệp vụ cho chính thông báo thu hồi trước khi đóng. Chỉ biết bên C đã xác nhận bản cũ, chưa biết C đã nhận hoặc xử lý thu hồi; không tuyên bố tệp của C đã bị xóa.

**Bài tập 4**

| Lần xử lý | Bản nội dung | Phân phối / xử lý tiếp | Bằng chứng |
| --- | --- | --- | --- |
| A đầu tiên | Tạo đúng một `v2` liên kết `v1`, quyết định và phạm vi A | Giữ công việc gửi ở trạng thái lỗi/chờ thử lại; điều phối phát hành xử lý kênh | Mã sự kiện, khóa chống lặp, kết quả lưu `v2`, mã công việc và lỗi gửi |
| B đến sau | Không tạo bản vì `v1` không còn khớp bản nền hiện hành | Chặn xung đột; vai trò có thẩm quyền rà soát phạm vi B | Mã B, bản nền `v1`, bản hiện tại `v2`, lý do chặn |
| A thử lại | Không tạo bản mới; trả kết quả A đã lưu | Khôi phục/theo dõi đúng công việc chưa hoàn tất, không nhân đôi công việc do nhận lại lệnh | Khóa và dữ liệu khớp A; tham chiếu `v2` và lịch sử lần thử |

- **Given** B dựa trên `v1` nhưng A đã tạo `v2`, **When** xử lý B, **Then** B bị chặn để rà soát; `v2` không bị ghi đè và không có bản tự trộn hai phạm vi.
- **Given** A đã lưu thành công và yêu cầu nhận lại có cùng khóa/cùng dữ liệu, **When** hệ thống tra kết quả chống lặp, **Then** trả đúng `v2` đã có, không tạo `v3`; lỗi gửi được xử lý riêng.

Cần nhận diện yêu cầu đã xử lý trước khi định áp dụng lại lên bản nền cũ. B chỉ tiếp tục sau khi phạm vi, bản nền và hiệu lực hiện tại đã được người có thẩm quyền rà soát, xác lập đầu vào hợp lệ mới theo chính sách; không tự đổi `baseContentVersion` thành `v2` rồi coi phê duyệt cũ đã bao phủ mọi thay đổi. Không phát sinh phí mới vì không có dịch vụ hoặc điều chỉnh tài chính được duyệt.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “đã sửa” chưa đủ để cập nhật trạng thái báo cáo?
2. Thu hồi một phiên bản khác gì thu hồi chuỗi hiện hành hoặc một hiện vật phát hành?
3. Bản có thời điểm ghi nhận muộn nhất có luôn là bản đủ điều kiện dùng không?
4. Khi nào phát hành lại tạo lần phân phối mới nhưng không tạo phiên bản nội dung mới?
5. ACK vận chuyển, ACK ứng dụng và xác nhận nghiệp vụ chứng minh những điều gì khác nhau?
6. Vì sao lịch sử phiên bản, quyền phân phối và hồ sơ viện phí phải được liên kết nhưng không gộp thành một trạng thái?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. “Đã sửa” không cho biết phần nào thay đổi, dựa trên bản nào, ai duyệt và tác động hiệu lực/phân phối ra sao. Cần các thuộc tính này để không ghi sai phiên bản hoặc gửi sai đích.
2. Thu hồi một phiên bản chỉ nhắm bản được chỉ định; thu hồi chuỗi tác động điều kiện sử dụng của chuỗi theo quyết định; thu hồi hiện vật nhắm bản thể hiện cụ thể. Không tự suy từ một phạm vi sang phạm vi khác, vì có thể chặn quá rộng hoặc bỏ sót đối tượng cần chặn.
3. Không. Bản ghi muộn có thể là sự kiện đến trễ hoặc thuộc chuỗi đã thu hồi; phải xét quan hệ, quyết định và hiệu lực chứ không chỉ sắp xếp thời gian.
4. Khi gửi lại đúng bản nội dung/hiện vật đã duyệt, còn đủ điều kiện và người nhận còn quyền. Mã lần phân phối mới phân biệt bằng chứng lần gửi, không chứng minh nội dung mới đã được tạo.
5. ACK vận chuyển nói về chặng giao theo hợp đồng kênh; ACK ứng dụng nói về chấp nhận/từ chối của ứng dụng cho lần phân phối cụ thể; xác nhận nghiệp vụ nói về công việc được giao đã được xử lý theo chính sách. Không mức nào tự chứng minh người nhận đã hiểu ý nghĩa chuyên môn.
6. Các nhóm cần liên kết để truy từ thay đổi đến người nhận và chứng từ, nhưng có vòng đời và thẩm quyền khác nhau. Gộp chúng dễ dẫn đến gửi sai quyền, tuyên bố hoàn tất khi thiếu ACK hoặc thu/hoàn tự động không có căn cứ.

</details>

## Checklist nghiệm thu

- [ ] Mỗi yêu cầu nêu đúng một đích hoặc phạm vi tường minh: phiên bản, chuỗi hay hiện vật; không chỉ ghi “sửa”.
- [ ] Quyết định phê duyệt truy được người có thẩm quyền, đối tượng, cơ sở, phạm vi và thời điểm hiệu lực.
- [ ] Bổ sung/đính chính tạo bản nội dung bất biến có bản nền và quan hệ nguồn gốc, không ghi đè bản đã phát hành.
- [ ] Truy vấn hiện hành xét cả phiên bản và sự kiện hiệu lực; thử thu hồi chuỗi không làm lùi về bản cũ.
- [ ] Cùng khóa/cùng dữ liệu trả kết quả đã lưu; cùng khóa/khác dữ liệu và hai bản nền xung đột đều có kết quả chặn rõ ràng.
- [ ] Mỗi lần gửi có mã, hiện vật, phiên bản, người nhận và mã tương quan; thử lại gửi không tự tạo bản nội dung mới.
- [ ] Quyền phân phối và hiệu lực được kiểm tra lại khi thực thi; người nhận mất quyền không được nhận lại toàn bộ nội dung theo danh sách cũ.
- [ ] Tập bên cần thông báo thu hồi xét lịch sử phân phối trong phạm vi, không chỉ người nhận bản cuối.
- [ ] ACK đến trễ gắn đúng công việc cũ; vận chuyển thành công không tự đóng công việc cần ACK ứng dụng hoặc đối soát nghiệp vụ.
- [ ] Thử lỗi sau lưu nội dung chứng minh khôi phục được công việc gửi mà không nhân đôi sự kiện hoặc làm mất dấu vết thất bại.
- [ ] Đối soát phí, trách nhiệm từng bên và khoản đã thu khớp nhau; thay đổi số tiền chỉ khi có quyết định tài chính riêng.
- [ ] Bàn giao ghi rõ công việc còn mở, chủ thể phụ trách và bằng chứng còn thiếu; dữ liệu và quyết định chuyên môn vẫn là khối mờ giả lập.

## 8. Kết luận

Bổ sung và đính chính mô tả ý định thay đổi nội dung đã được duyệt; thu hồi mô tả thay đổi điều kiện sử dụng theo phạm vi; phát hành lại mô tả việc phân phối bản đủ điều kiện. Thiết kế tốt giữ được cả ba trục: **nội dung nào, còn hiệu lực ra sao, đã đến bên nào với bằng chứng gì**. Mọi tác động viện phí được đánh giá trên căn cứ riêng, không suy ra từ số phiên bản hoặc số lần gửi.

## Tài liệu tham khảo

Đọc các nguồn chính thống dưới đây để đối chiếu mô hình dữ liệu và thuật ngữ tích hợp, không dùng chúng để suy ra chính sách cơ sở.

[HL7 FHIR R4 DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html) mô tả tài nguyên báo cáo và quan hệ với các dữ liệu thành phần hoặc bản thể hiện. Khi trao đổi, cần thống nhất đối tượng nào đang được định danh; tên “kết quả” không đủ để phân biệt báo cáo tổng thể với dữ liệu được tham chiếu.

Trong [bộ mã DiagnosticReportStatus R4](https://hl7.org/fhir/R4/codesystem-diagnostic-report-status.html), `amended` bao quát thay đổi sau bản cuối; `corrected` nêu sửa lỗi, còn `appended` nêu thêm nội dung mà phần cũ không đổi. Không có một mã chung mang tên `reissued`. Không ánh xạ mọi nghĩa “thu hồi” địa phương thành `entered-in-error` hoặc `cancelled`; phải kiểm tra định nghĩa mã và ngữ cảnh của giao diện. Việc chọn mã không thay thế quyết định có thẩm quyền.

[HL7 FHIR R4 Provenance](https://hl7.org/fhir/R4/provenance.html) cung cấp mô hình ghi hoạt động, tác nhân và thực thể góp phần tạo nên một tài nguyên hoặc phiên bản. Đây là cơ sở tham khảo cho việc gắn nguồn gốc với đúng bản, thay vì chỉ lưu tên người sửa gần nhất.

[HL7 FHIR R4 AuditEvent](https://hl7.org/fhir/R4/auditevent.html) phục vụ ghi nhận sự kiện kiểm tra, gồm các hành động và kết quả liên quan an ninh, truy cập hoặc sử dụng dữ liệu. Không coi việc có Provenance là đã đủ log truy cập, hoặc có log truy cập là đã đủ nguồn gốc phiên bản.

Các trang HL7 chính thức trên đã được mở và đối chiếu ở Phase 2. Bảng quyền, ngưỡng hoàn tất ACK, sơ đồ xử lý, quy ước phiên bản và số tiền trong bài là thiết kế giả lập của tình huống, không phải yêu cầu pháp lý hay chính sách bắt buộc do FHIR quy định. Khi triển khai thực tế phải xác định phiên bản chuẩn, profile, hợp đồng tích hợp và chính sách được cơ sở phê duyệt.
