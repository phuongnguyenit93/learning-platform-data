# Tiếp nhận công việc từ phiếu chỉ định vào từng bộ phận thực hiện

> **Trọng tâm:** Phân biệt yêu cầu dịch vụ được cho phép với công việc được giao và lần tiếp nhận công việc đó. **Nguyên tắc cốt lõi:** Mỗi công việc phải truy được về đúng dòng nguồn, đúng phiên bản và đúng đơn vị chịu trách nhiệm; gửi lại hoặc chuyển bộ phận không được làm phát sinh thực hiện hay tính phí hai lần.

## Mục tiêu học tập

- Phân rã một phiếu ba dòng thành yêu cầu dịch vụ và công việc theo từng bộ phận mà không dùng mã phiếu làm mã công việc chung.
- Viết điều kiện nhận, chấp nhận, từ chối, chuyển tuyến nội bộ và hủy cho một công việc có phiên bản.
- Chỉ ra bên giữ trách nhiệm ở mỗi bước và cơ chế ngăn hai bộ phận cùng sở hữu một công việc độc quyền.
- Đối chiếu được yêu cầu, công việc, bằng chứng thực hiện, kết quả và phí khi có gửi trùng, đổi nơi nhận hoặc hủy sau thu tiền.

## 1. Bối cảnh và phạm vi

Một phiếu chỉ định có nhiều dòng không đi nguyên khối vào một hàng đợi duy nhất. Từng nhu cầu dịch vụ phải được chuyển thành công việc đúng bộ phận, có người chịu trách nhiệm nhận, có bằng chứng giao nhận và có cách xử lý khi yêu cầu thay đổi. Nếu hệ thống chỉ có nút “đã gửi” trên đầu phiếu, bộ phận gửi có thể nghĩ việc đã được nhận trong khi bộ phận thực hiện chưa hề xác nhận.

Bài thuộc phạm vi **BUSINESS_DOMAIN_HEALTHCARE**, nối dòng vận hành từ lịch, tiếp nhận, lượt khám, chỉ định và kết quả đến viện phí/bảo hiểm. Kiến thức BA nền tảng được giả định đã học trong BUSINESS_ANALYSIS. Ở đây tập trung vào ranh giới đối tượng, điều kiện chuyển trạng thái, trách nhiệm, dữ liệu bàn giao và tiêu chí nghiệm thu theo nghiệp vụ y tế.

Tất cả mã, vai trò, số tiền, mốc thời gian và chính sách trong bài là giả lập để phân tích hệ thống. Không dùng nội dung này để lựa chọn dịch vụ cho người bệnh, hướng dẫn chẩn đoán, điều trị hay thực hiện thủ thuật. Quyết định chuyên môn, điều kiện an toàn chuyên môn và nội dung kết quả do người có thẩm quyền bên ngoài bài học xác nhận; hệ thống điều phối chỉ tiếp nhận tín hiệu và bằng chứng đã được cho phép.

## 2. Tách các đối tượng trước khi mô tả màn hình

### 2.1. Những bản ghi thường bị gộp nhầm

| Đối tượng | Câu hỏi nghiệp vụ được trả lời | Điểm cần giữ riêng |
|---|---|---|
| Hồ sơ người bệnh | Công việc liên quan đến chủ thể nào? | Mã người bệnh và thông tin đối chiếu trong phạm vi quyền; không lấy tên làm khóa |
| Lịch hẹn | Đã dự kiến phục vụ vào khung thời gian nào? | Có lịch chưa đồng nghĩa đã đến, đã tiếp nhận hoặc có yêu cầu dịch vụ hợp lệ |
| Tiếp nhận tại cơ sở | Cơ sở đã ghi nhận việc đến và xác định bối cảnh phục vụ chưa? | Khác với tiếp nhận công việc tại bộ phận thực hiện |
| Lượt khám/lượt phục vụ | Các hoạt động đang thuộc lượt nghiệp vụ nào? | Lượt gắn với người bệnh; một người có thể có nhiều lượt khác nhau |
| Phiếu chỉ định | Các dòng nào được tập hợp và phát hành cùng nhau? | Mã nhóm, người phát hành và lịch sử sửa; trạng thái đầu phiếu là tổng hợp |
| Dòng chỉ định | Dịch vụ nào, số lượng nào và điều kiện nào được yêu cầu trên phiếu? | Mã dòng ổn định, liên kết phiên bản danh mục và yêu cầu dịch vụ |
| Yêu cầu dịch vụ | Phạm vi dịch vụ được cho phép hiện tại là gì? | Vòng đời, phiên bản, người phê duyệt và các yêu cầu bị thay thế |
| Công việc bộ phận | Đơn vị nào phải làm phần việc nào để đáp ứng yêu cầu? | Chủ sở hữu, bước nghiệp vụ, lần phân công, hạn tiếp nhận và đầu ra cần có |
| Lần giao nhận | Bên nhận đã nhận bản nào và phản hồi gì? | Người gửi/nhận, phiên bản, thời điểm, lý do từ chối; không thay cho công việc |
| Bản ghi thực hiện | Phần việc thực tế nào đã được ghi nhận? | Ai ghi, khi nào, thực hiện cho yêu cầu và công việc nào; không chứa hướng dẫn thao tác trong bài |
| Kết quả | Đầu ra nào đã được tạo, duyệt và phát hành? | Tài liệu logic, từng phiên bản và phạm vi người được xem |
| Khoản phí, phân bổ và thanh toán | Dịch vụ nào được tính, ai có nghĩa vụ trả và đã trả bao nhiêu? | Tách khoản tính phí khỏi tiền đã thu, công nợ và hoàn tiền |

Ví dụ một dòng cần ba bước nội bộ như tiếp nhận, xử lý và phát hành thì có thể có ba công việc theo mô hình của cơ sở. Không được suy ra ba dịch vụ tính tiền chỉ vì có ba công việc. Ngược lại, một phiếu có ba dịch vụ độc lập không nên bị ép thành một công việc duy nhất chỉ vì cùng người bệnh.

Trong FHIR R4, ServiceRequest biểu diễn yêu cầu dịch vụ; Task theo dõi một hoạt động công việc để đáp ứng yêu cầu. Đây là cơ sở tham khảo cho việc giữ riêng hai vòng đời, không phải yêu cầu rằng cơ sở phải đặt tên bảng dữ liệu giống tài nguyên FHIR. [HL7 FHIR R4: ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html), [HL7 FHIR R4: Task](https://hl7.org/fhir/R4/task.html).

### 2.2. Quan hệ sử dụng trong mô hình giả lập

Trong bài, một phiếu có nhiều dòng; mỗi dòng đang hiệu lực tương ứng một yêu cầu dịch vụ. Một yêu cầu có thể có nhiều công việc theo bước và nhiều lần thử phân công. Đối với cùng một bước độc quyền, chỉ một công việc được giữ quyền thực hiện tại một thời điểm. Quan hệ một dòng/một yêu cầu là quy ước của tình huống, không phải mô hình bắt buộc cho mọi cơ sở.

```mermaid
flowchart TD
    P["Hồ sơ người bệnh"] --> E["Lượt phục vụ đã xác nhận"]
    A["Lịch hẹn nếu có"] -. đối chiếu .-> E
    E --> O["Phiếu chỉ định"]
    O --> L1["Dòng 01"]
    O --> L2["Dòng 02"]
    O --> L3["Dòng 03"]
    L1 --> R1["Yêu cầu R01 và phiên bản"]
    L2 --> R2["Yêu cầu R02 và phiên bản"]
    L3 --> R3["Yêu cầu R03 và phiên bản"]
    R1 --> T1["Công việc bộ phận A"]
    R2 --> T2["Công việc bộ phận B"]
    R3 --> T3["Công việc bộ phận C"]
    T1 --> H["Lần giao nhận có phiên bản"]
    T1 --> X["Bằng chứng thực hiện"]
    X --> K["Kết quả và các phiên bản"]
    L1 --> F["Khoản phí theo dòng nguồn"]
    F --> Q["Phân bổ nghĩa vụ trả"]
    Q --> M["Thu tiền và công nợ"]
```

Sơ đồ chỉ mở rộng các đối tượng phía sau dòng 01 để dễ đọc. Dòng 02 và dòng 03 cũng phải có các liên kết tương ứng, không được dùng chung kết quả hoặc khoản thu chỉ vì cùng đầu phiếu.

## 3. Hợp đồng bàn giao theo phiên bản

### 3.1. Trước khi phát công việc

BA cần thống nhất một bộ quy tắc có chủ sở hữu, thay vì mô tả chung “hệ thống tự chuyển về khoa phù hợp”. Bộ quy tắc tối thiểu gồm:

1. **Nguồn hợp lệ:** Phiếu đã phát hành bởi vai trò được phép; dòng còn hiệu lực, yêu cầu chưa bị thu hồi hoặc thay thế.
2. **Đúng bối cảnh:** Mã người bệnh và lượt phục vụ liên kết nhất quán. Nếu phát hiện hai lịch hẹn có vẻ trùng, không tự tạo hai yêu cầu cho cùng ý định phục vụ; chuyển xử lý lịch theo quy trình riêng trước khi nhân bản công việc.
3. **Phân tuyến có căn cứ:** Dịch vụ, cơ sở, đơn vị phục vụ, khoảng hiệu lực và phiên bản quy tắc phân tuyến đều xác định được. Không có tuyến phù hợp thì đưa vào hàng chờ xử lý ngoại lệ có người phụ trách.
4. **Điều kiện hành chính rõ:** Các giấy tờ hoặc xác nhận vận hành bắt buộc đã có hoặc được đánh dấu chờ. Chỉ nêu phần được phép kiểm tra tại bộ phận; không đưa toàn bộ hồ sơ sang mọi hàng đợi.
5. **Điều kiện tài chính tách riêng:** Xác định trạng thái đủ điều kiện theo chính sách đã được cơ sở phê duyệt. Không mặc định mọi dịch vụ phải thu xong mới tiếp nhận. Ngoại lệ và quyền phê duyệt đi theo quy trình của cơ sở, không do nhân viên hàng đợi tự đặt ra.
6. **Chưa có công việc hoạt động trùng:** Với bước cần một chủ sở hữu, kiểm tra cả công việc đang gửi, đang chờ nhận và đã chấp nhận, không chỉ kiểm tra công việc đã bắt đầu.

Nếu thiếu dữ liệu, hàng chờ phải nói rõ “chờ làm rõ mã lượt” hay “chưa xác định nơi nhận”, ai xử lý và thời hạn phản hồi. Một thông báo lỗi kỹ thuật không thay thế trách nhiệm giải quyết nghiệp vụ.

### 3.2. Nội dung gói giao việc

Các trường dưới đây là thiết kế nghiệp vụ minh họa, không phải cấu trúc thông điệp FHIR hay đặc tả API hoàn chỉnh.

| Nhóm | Dữ liệu cần bàn giao | Ý nghĩa khi tiếp nhận |
|---|---|---|
| Định danh | Mã cơ sở, mã người bệnh, mã lượt, mã phiếu, mã dòng, mã yêu cầu, mã công việc | Không chọn nhầm lượt và không dò công việc bằng tên người bệnh |
| Phiên bản | Phiên bản phiếu nguồn, yêu cầu, quy tắc tuyến và lần phân công | Người nhận biết chính xác mình đang nhận bản nào |
| Phạm vi việc | Mã dịch vụ, phiên bản danh mục, số lượng, đơn vị, mã bước công việc | Không suy phạm vi từ ghi chú tự do hoặc tên gần giống |
| Trách nhiệm | Đơn vị yêu cầu, người phát hành, đơn vị nhận dự kiến, vai trò được phép chấp nhận | Thông điệp đến hệ thống chưa đồng nghĩa có người nhận trách nhiệm |
| Điều kiện | Điều kiện hành chính, liên kết xác nhận tài chính, điều kiện phụ thuộc và tín hiệu ưu tiên đã phê duyệt | Biết có thể nhận việc hay cần làm rõ; không suy luận quyết định chuyên môn |
| Giao nhận | Mã lần giao, mã sự kiện, thời điểm gửi, hạn phản hồi, mã tương quan | Đối chiếu gửi lại, đến trễ và trách nhiệm thông báo |
| Truy cập | Phạm vi dữ liệu, mục đích sử dụng, liên kết bản nguồn được cấp quyền | Chỉ cung cấp dữ liệu cần cho phần việc |

Không lấy số thứ tự trên màn hình làm định danh bền vững. Dòng có thể bị sắp xếp lại; mã dòng phải tiếp tục trỏ về cùng ý định dịch vụ hoặc có quan hệ thay thế rõ ràng.

### 3.3. Phân biệt các mốc nhận

- **Đã chuyển đến hệ thống đích:** Kênh gửi báo nhận thông điệp. Đây là bằng chứng vận chuyển dữ liệu.
- **Đã ghi vào hàng đợi:** Hệ thống đích đã tạo hoặc tìm thấy đúng công việc. Chưa chắc một người đã đánh giá khả năng nhận.
- **Đã nhận để xem xét:** Vai trò hợp lệ của đơn vị đích nhận trách nhiệm phản hồi tiếp nhận.
- **Đã chấp nhận thực hiện:** Đơn vị nhận cam kết phần việc và phiên bản cụ thể, nhưng chưa bắt đầu.
- **Đã bắt đầu/đã hoàn thành:** Có sự kiện nghiệp vụ tương ứng và bằng chứng được yêu cầu; không suy ra từ việc mở màn hình.

FHIR R4 phân biệt các mã Task như `requested`, `received`, `accepted`, `in-progress` và `completed`. Khi dùng `received`, cần lưu ý nghĩa nhận quyền sở hữu để đánh giá khả năng thực hiện, không dùng nó cho ACK truyền tin đơn thuần. Mô hình nội bộ phải công bố cách ánh xạ nếu tích hợp. [HL7 FHIR R4: Task status](https://hl7.org/fhir/R4/valueset-task-status.html).

## 4. Vòng đời và chuyển trách nhiệm

### 4.1. Trạng thái công việc ở mức nghiệp vụ

| Trạng thái minh họa | Điều kiện vào | Trách nhiệm tại trạng thái này |
|---|---|---|
| Chờ gửi | Đã xác định việc cần làm nhưng chưa giao thành công | Điều phối theo dõi và xử lý lỗi gửi |
| Chờ tiếp nhận | Công việc đã xuất hiện ở đúng hàng đợi theo bản đang hiệu lực | Đơn vị đích phản hồi trong hạn; điều phối theo dõi việc quá hạn |
| Đang xem xét nhận | Người có quyền nhận đánh giá thông tin và khả năng nhận | Người/đơn vị đã nhận xem xét chịu trách nhiệm phản hồi |
| Đã chấp nhận | Điều kiện nhận đạt hoặc có ngoại lệ được duyệt; đã ghi xác nhận phiên bản | Đơn vị nhận là chủ sở hữu phần việc; chưa được coi là đã thực hiện |
| Đang thực hiện | Vai trò được phép ghi nhận bắt đầu trên công việc còn hiệu lực | Đơn vị thực hiện chịu trách nhiệm về tiến độ và bằng chứng |
| Tạm dừng | Có lý do dừng, người quyết định và bước cần giải quyết | Giữ rõ chủ sở hữu, người xử lý vướng mắc và điều kiện tiếp tục |
| Hoàn thành | Đủ đầu ra của bước theo hợp đồng bàn giao | Bên nhận đầu ra xác nhận nếu quy trình yêu cầu; còn theo dõi phát hành kết quả riêng |
| Từ chối nhận | Chưa thực hiện; có mã lý do và phản hồi về điều phối | Điều phối giải quyết; đơn vị từ chối không âm thầm đẩy sang hàng đợi khác |
| Đã hủy | Quyết định hủy hợp lệ đã có hiệu lực với công việc này | Giữ lịch sử và đối chiếu tác động; không khôi phục bằng một ACK cũ |
| Không hoàn tất | Đã có lần thực hiện nhưng không đáp ứng đầu ra | Người có quyền đánh giá hướng xử lý tiếp, không tự coi là chưa từng thực hiện |

Bảng là mô hình nội bộ giả lập. Các nhãn không được dùng lẫn với trạng thái của phiếu, dòng, kết quả hay thanh toán. Đặc biệt, “từ chối nhận” khác “yêu cầu dịch vụ bị hủy”: sau từ chối có thể cần phân công lại, trong khi yêu cầu gốc vẫn hợp lệ.

### 4.2. Giao lại không được tạo hai chủ sở hữu

```mermaid
flowchart LR
    S["Chờ tiếp nhận"] --> R["Đang xem xét nhận"]
    R --> A["Đã chấp nhận"]
    R --> J["Từ chối nhận"]
    A --> I["Đang thực hiện"]
    I --> D["Hoàn thành bước"]
    A --> H["Tạm dừng có chủ sở hữu"]
    I --> H
    H --> I
    J --> C["Điều phối xem xét tuyến mới"]
    C --> N["Lần phân công mới"]
    N --> S
    S --> X["Đã hủy theo quyết định"]
    A --> X
```

Sơ đồ chỉ nêu các đường thường dùng; chuyển sau khi đã bắt đầu cần quy tắc riêng về phần việc đang dở, đầu ra đã có và trách nhiệm tiếp tục. Không dùng đường từ chối trước thực hiện để che một lần thực hiện không thành công.

Một chuyển bộ phận hợp lệ phải có ba bằng chứng:

1. Phần việc của nơi cũ đã kết thúc, được thu hồi hoặc được bàn giao có phê duyệt. Nếu không nhận được phản hồi nơi cũ, đưa vào ngoại lệ và cơ chế leo thang; hết thời gian chờ không tự chứng minh nơi cũ đã ngừng làm.
2. Lần phân công mới tham chiếu lần cũ và chỉ bắt đầu hiệu lực theo quy tắc đã chốt. Trạng thái và quyền độc quyền được thay đổi cùng nhau, không có khoảng hai nơi cùng được phép bắt đầu.
3. Nơi mới chấp nhận đúng phiên bản yêu cầu và gói bàn giao. Mất mạng hoặc nhấn lại không tạo thêm một chủ sở hữu.

Trong mô hình bài học, một bước độc quyền có khóa nghiệp vụ `(mã yêu cầu, thế hệ đáp ứng, mã bước)`. Mỗi lần phân công có mã riêng, nhưng chỉ một lần có thể giữ quyền hoạt động cho khóa này. Chỉ đổi đơn vị nhận không làm tăng “thế hệ đáp ứng”. Việc làm lại có chủ đích cần quyết định mới, quan hệ với lần trước và kết luận riêng về phí; không được ngụy trang thành gửi lại.

## 5. Quy tắc tiếp nhận có thể kiểm thử

### 5.1. Kiểm tra tại điểm chấp nhận

Tại thao tác “Chấp nhận”, hệ thống kiểm tra lại dữ liệu có thẩm quyền, không chỉ dựa vào ảnh chụp màn hình khi mở danh sách:

- Yêu cầu còn hiệu lực, mã lượt và người bệnh khớp, không có tín hiệu cần làm rõ danh tính đang chặn thao tác theo chính sách.
- Phiên bản yêu cầu, lần phân công và trạng thái công việc chưa thay đổi.
- Người nhận thuộc đơn vị, vai trò và cơ sở được phép nhận; không nhận thay bằng tài khoản dùng chung.
- Phần việc chưa có chủ sở hữu hoạt động khác; điều kiện phụ thuộc được chứng minh hoặc có ngoại lệ đúng thẩm quyền.
- Kết quả phản hồi được ghi bền vững cùng trạng thái và dấu vết của lần nhận. Nếu mất kết nối sau khi lưu, truy vấn lại kết quả bằng cùng mã thao tác trước khi thử lại.

### 5.2. Phiên bản nào thay đổi thì cần làm gì?

| Thay đổi sau khi đã gửi | Xử lý nghiệp vụ minh họa | Điều không được làm |
|---|---|---|
| Sửa ghi chú hành chính không đổi phạm vi | Ghi phiên bản mới, thông báo phần thay đổi và lưu xác nhận theo chính sách tác động | Âm thầm ghi đè bản đã được nhận |
| Thay mã dịch vụ, số lượng hoặc điều kiện ảnh hưởng thực hiện | Người có quyền sửa yêu cầu; đánh giá tác động đến công việc, kết quả và phí; yêu cầu nhận lại nếu cần | Cho tiếp tục chỉ vì cùng mã phiếu |
| Đổi đơn vị nhận, không đổi yêu cầu | Thay lần phân công; đóng/thu hồi quyền của nơi cũ theo quy trình; nơi mới nhận lại | Tạo yêu cầu và khoản phí mới mặc định |
| Thu hồi yêu cầu chưa bắt đầu | Chặn bắt đầu, thông báo nơi nhận và xác nhận hủy; xử lý tài chính riêng | Xóa dòng và mất khả năng giải thích khoản đã thu |
| Đề nghị hủy khi đã bắt đầu | Ghi yêu cầu hủy; bên có quyền xác nhận trạng thái thực tế và tác động trước khi kết luận | Coi nút bấm ở nơi gửi là bằng chứng mọi nơi đã dừng |
| Sửa kết quả đã phát hành | Giữ phiên bản cũ, phát hành bản sửa có liên kết và thông báo đúng bên nhận | Tạo lại yêu cầu hay tính lại phí tự động |

Bộ phận thực hiện không được sửa yêu cầu gốc để “khớp với khả năng nhận” của mình. Họ gửi yêu cầu làm rõ hoặc từ chối có lý do. Khi người có quyền thay đổi phạm vi, phải có bằng chứng người nhận đã biết bản đang hiệu lực trước thao tác bị ảnh hưởng.

### 5.3. Quy tắc không nhân đôi

- **Gửi trùng cùng một sự kiện:** Trả lại kết quả xử lý đã có; số công việc, số lần thực hiện và phí không tăng.
- **Hai sự kiện khác mã nhưng cùng việc:** Kiểm tra khóa nghiệp vụ và quan hệ nguồn. Chống trùng mã sự kiện là cần thiết nhưng chưa đủ.
- **Hai nhân viên cùng bấm nhận:** Chỉ một thao tác giành quyền thành công trên phiên bản trạng thái hiện hành. Thao tác còn lại nhận thông báo ai đã giữ quyền, trong giới hạn được phép xem.
- **ACK đến trễ:** Ghi nhận để điều tra nhưng không cho xác nhận phiên bản cũ thay đổi trạng thái bản mới.
- **Cùng dịch vụ xuất hiện hai dòng khác mã:** Không tự gộp. Có thể là trùng nhập liệu hoặc hai nhu cầu hợp lệ; người có quyền xác minh ý định, quyết định giữ/hủy và lưu lý do.
- **Hàng đợi tạm thời không thấy công việc:** Đối chiếu bản ghi nguồn và trạng thái giao nhận trước khi tạo lại; bộ lọc, phân quyền hoặc trễ đồng bộ không chứng minh công việc chưa tồn tại.
- **Có nhiều bước nội bộ:** Đếm số việc theo bước, nhưng tính phí theo quy tắc dịch vụ và sự kiện tài chính đã phê duyệt, không theo số lần gửi hay số lần nhận.

## 6. Phân quyền, lưu vết và thông tin cần hiển thị

### 6.1. Quyền theo vai trò và phạm vi

| Vai trò giả lập | Được làm trong phạm vi được giao | Không mặc định được làm |
|---|---|---|
| Người phát hành yêu cầu | Tạo, phát hành hoặc đề nghị sửa/hủy theo quyền được cấp | Ép công việc ở đơn vị khác thành hoàn thành |
| Điều phối | Theo dõi giao nhận, xử lý tuyến, đề nghị giao lại và leo thang | Sửa nội dung chuyên môn hoặc tự phê duyệt nghĩa vụ bảo hiểm |
| Người nhận bộ phận | Xem tối thiểu dữ liệu cần thiết, nhận xem xét, chấp nhận hoặc từ chối có lý do | Nhận việc của cơ sở khác ngoài quyền hoặc sửa yêu cầu nguồn |
| Người thực hiện được phân công | Ghi tiến độ và bằng chứng của phần việc được phép | Sửa khoản thu, đánh dấu đã thanh toán hoặc tự xóa phiên bản kết quả |
| Người duyệt/phát hành kết quả | Duyệt, phát hành hoặc sửa kết quả theo thẩm quyền | Coi việc duyệt kết quả là xác nhận đã thu đủ tiền |
| Thu ngân/kế toán | Xem liên kết dịch vụ cần đối chiếu, thu, điều chỉnh hoặc hoàn theo quyền | Đánh dấu đã thực hiện để thuận tiện khóa sổ |
| Bộ phận đối soát bên trả | Xử lý phân bổ và hồ sơ nghĩa vụ trả theo phạm vi | Xem tất cả nội dung kết quả khi không cần cho mục đích được phép |
| Kiểm soát/kiểm toán | Truy vết theo quyền và mục đích kiểm soát | Sửa lịch sử nghiệp vụ để làm sạch báo cáo |

Một người có thể giữ nhiều vai trò theo thiết kế cơ sở, nhưng thao tác vẫn phải xác định vai trò đang dùng và giới hạn tương ứng. Phê duyệt hoàn tiền, sửa phạm vi và đổi chủ sở hữu cần điều kiện riêng, không gom thành quyền “quản trị tất cả” trên màn hình điều phối.

### 6.2. Dấu vết tối thiểu

Mỗi thay đổi quan trọng lưu mã đối tượng, phiên bản trước/sau, hành động, thời điểm xảy ra và thời điểm hệ thống ghi nhận, tài khoản/vai trò, đơn vị, lý do, nguồn phát sinh và mã liên kết chuỗi sự kiện. Thông điệp giao nhận phải lưu bản nào đã gửi và phản hồi bản nào, thay vì chỉ ghi “gửi thành công”.

Nhật ký truy cập và nhật ký chuyển trạng thái phục vụ hai câu hỏi khác nhau: ai đã xem/thao tác dữ liệu và việc đã đi qua các bước nào. Không ghi toàn bộ dữ liệu nhạy cảm vào log để tiện gỡ lỗi; lưu định danh/liên kết được kiểm soát và bảo vệ quyền đọc log. HL7 mô tả AuditEvent phục vụ ghi sự kiện kiểm toán, đồng thời phân biệt với Provenance về nguồn gốc hình thành dữ liệu. [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

### 6.3. Thông tin trên ba góc nhìn

- **Nơi yêu cầu:** Hiển thị từng dòng với phiên bản, đơn vị đang chịu trách nhiệm, mốc giao/nhận, lý do chờ/từ chối và trạng thái kết quả; không chỉ tô xanh đầu phiếu.
- **Nơi tiếp nhận công việc:** Hiển thị hàng đợi đúng đơn vị, mã dòng/yêu cầu, bối cảnh người bệnh/lượt tối thiểu, phạm vi việc, điều kiện còn thiếu, hạn nhận và thay đổi chưa xác nhận. Bộ lọc không được che công việc quá hạn khỏi người chịu trách nhiệm.
- **Đối soát tài chính:** Hiển thị dòng dịch vụ, lượng được tính, phiên bản giá, điều chỉnh, nghĩa vụ từng bên, tiền đã thu/hoàn và công nợ; không coi công việc hoàn thành là tiền đã thu.

Màn hình công khai hoặc bảng gọi không được lộ toàn bộ tên dịch vụ, kết quả hay thông tin bảo hiểm của người bệnh. Nội dung hiển thị ra ngoài phạm vi bộ phận cần thiết kế riêng.

## 7. Sản phẩm mẫu: ba dòng, hai nơi chấp nhận, một lần chuyển và một lần hủy

### 7.1. Dữ kiện và chính sách giả lập

Cơ sở CS-MO có người bệnh giả lập `NB-015`, một lượt phục vụ đã xác nhận `LK-015` từ lịch `LH-015`. Phiếu `PCD-015` bản 1 có ba dòng, mỗi dòng số lượng 1 và đã được người có quyền phát hành. Mọi bước sau đây chỉ mô tả giao nhận dữ liệu và trạng thái vận hành. Ca có ba bộ phận đích A/B/C, nhưng chỉ A và B chấp nhận và thực hiện công việc hợp lệ; C có dòng chờ bị hủy trước khi chấp nhận. Vì vậy “hai nơi chấp nhận” không có nghĩa phiếu chỉ có hai địa chỉ hàng đợi.

| Dòng | Yêu cầu bản đầu | Mã dịch vụ giả lập | Bộ phận đúng | Giá giả lập | Người bệnh chịu | Bên bảo hiểm giả lập chịu |
|---|---|---|---|---:|---:|---:|
| L01 | R01 bản 1 | DV-A | Bộ phận A | 350.000 | 150.000 | 200.000 |
| L02 | R02 bản 1 | DV-B | Bộ phận B | 650.000 | 250.000 | 400.000 |
| L03 | R03 bản 1 | DV-C | Bộ phận C | 200.000 | 200.000 | 0 |
| **Tổng** | | | | **1.200.000** | **600.000** | **600.000** |

Đơn vị tiền: đồng. Các tỷ lệ phân bổ đã được xác nhận riêng cho bài toán; đây không phải chính sách BHYT thực tế. Người bệnh đã nộp 600.000 trước khi xảy ra các ngoại lệ; bên bảo hiểm giả lập chưa thanh toán. Bài giả định hủy DV-C trước khi bắt đầu thì được đảo toàn bộ phí 200.000 và hoàn đủ phần người bệnh đã nộp cho dòng đó. Không có phí hủy, thuế hoặc khoản giữ lại. Thay tuyến hay sửa phiên bản kết quả không làm đổi giá trong tình huống này.

### 7.2. Diễn tiến và quyết định tại điểm giao nhận

| Bước | Sự kiện | Quyết định và bằng chứng cần có |
|---|---|---|
| 1 | Phát hành phiếu bản 1 | Tạo R01, R02, R03; các dòng có mã bền vững; ghi nguồn phát hành và phiên bản giá |
| 2 | Tạo công việc `T01`, `T02A`, `T03` | T01 đúng bộ phận A; T02A bị định tuyến nhầm vào A; T03 gửi C. Hệ thống không đánh dấu cả phiếu đã tiếp nhận |
| 3 | Thông điệp tạo T01 được gửi lại do mất ACK | Dùng mã sự kiện và khóa nghiệp vụ để tìm T01 hiện hữu; trả lại kết quả giao, không tạo T01 thứ hai |
| 4 | Người nhận A xem xét R02/T02A | Phát hiện sai bộ phận, ghi `WRONG_DEPARTMENT`, từ chối trước thực hiện; điều phối nhận ngoại lệ |
| 5 | Điều phối duyệt đổi nơi nhận R02 | Đóng quyền của T02A; tạo `T02B` ở B, liên kết T02A; R02 vẫn bản 1, lần phân công tăng từ 1 lên 2 |
| 6 | A và B nhận việc hợp lệ | A chấp nhận T01 theo R01 bản 1; B chấp nhận T02B theo R02 bản 1/lần phân công 2; từng xác nhận có người nhận và thời điểm |
| 7 | C chưa chấp nhận T03, nơi phát hành đề nghị hủy L03 | Kiểm tra chưa có ghi nhận bắt đầu; người có quyền thu hồi R03 thành bản 2 và hủy T03; gửi thông báo hủy, giữ lịch sử bản 1 |
| 8 | ACK giao bản cũ của T03 đến muộn | Ghi liên kết với R03 bản 1, đánh dấu cũ; không khôi phục T03 và không cấp quyền bắt đầu |
| 9 | Các phần việc của T01/T02B được người có quyền xác nhận hoàn thành | Mỗi việc có một bản ghi thực hiện và đầu ra tương ứng; chỉ ghi sự kiện vận hành, không mô tả cách thực hiện dịch vụ |
| 10 | Phát hành `KQ01` bản 1 và `KQ02` bản 1 | Liên kết đúng R01/T01 và R02/T02B; bước phát hành có quyền riêng, không lấy mốc hoàn thành công việc thay chữ ký phát hành |
| 11 | KQ01 cần sửa thông tin hành chính được phép | Tạo KQ01 bản 2 với lý do, người phê duyệt và liên kết bản 1; thông báo bên đã nhận bản 1, không tạo yêu cầu hay lần thực hiện mới |
| 12 | Tài chính xử lý hủy L03 | Ghi điều chỉnh giảm 200.000 và hoàn tiền 200.000 có phê duyệt; lưu tham chiếu khoản thu ban đầu, không xóa giao dịch cũ |

Ở bước 5, điều phối không tạo R04 để che việc phân tuyến sai. Nếu phân công mới dùng mã yêu cầu mới không có quan hệ thay thế, các báo cáo có thể tính nhầm thành hai dịch vụ và hai khoản công nợ.

Ở bước 7, thu hồi không xóa R03 bản 1. Khi đối chiếu thông điệp đến muộn, hệ thống cần bản cũ để giải thích tại sao thông điệp từng hợp lệ lúc gửi nhưng hiện không còn quyền tác động.

### 7.3. Bốn trục phiên bản trong cùng ca

| Trục | Diễn biến cuối ca | Điều cần tránh suy diễn |
|---|---|---|
| Phiếu nhóm | Có bản mới phản ánh L03 đã bị thu hồi; giữ bản phát hành đầu | Đổi bản phiếu không có nghĩa mọi dòng đều đổi phạm vi |
| Yêu cầu dịch vụ | R01/R02 còn bản 1 hiệu lực; R03 bản 2 bị thu hồi | Không tăng bản R02 chỉ để che việc đổi tuyến nếu phạm vi yêu cầu không đổi |
| Phân công | R02 có lần 1/T02A bị từ chối và lần 2/T02B hoàn thành | Một yêu cầu có hai lần phân công không có nghĩa hai lần thực hiện |
| Kết quả | KQ01 có bản 1 và bản 2; KQ02 có bản 1 | Ba phiên bản tài liệu không có nghĩa ba dịch vụ đã thực hiện |

Việc sửa phiếu nhóm không được khiến công việc theo R01/R02 tự nhiên thành cũ nếu các dòng của chúng không đổi. Gói giao phải ghi được bản phiếu dùng làm nguồn lẫn bản yêu cầu cụ thể; chính sách đánh giá tác động xác định dòng nào cần nhận lại. Khi hiển thị, cho thấy yêu cầu đã nhận và bản hiện hành để người dùng không nhầm “phiếu mới” với “phạm vi việc mới”.

### 7.4. Số đếm nghiệm thu

Cuối ca có:

- Một người bệnh, một lịch liên quan và một lượt phục vụ; không phát sinh lượt mới do gửi lại hoặc đổi bộ phận.
- Một phiếu logic, ba dòng logic và ba yêu cầu logic, trong đó R03 đã bị thu hồi.
- Bốn công việc: T01 hoàn thành, T02A từ chối, T02B hoàn thành, T03 đã hủy. Chỉ hai công việc có bản ghi thực hiện.
- Hai tài liệu kết quả logic, tổng cộng ba phiên bản; KQ01 bản 2 là bản hiện hành thay bản 1.
- Ba khoản phí nguồn; khoản của L03 được đảo bằng bản ghi điều chỉnh có liên kết, không bị xóa. Số công việc hay số bản kết quả không dùng làm số lượng tính phí.

Một dòng có thể “đã hủy và chờ hoàn tiền”, trong khi dòng khác “đã hoàn thành và đã phát hành kết quả”. Nếu đầu phiếu chỉ có một nhãn, phải kèm diễn giải tổng hợp và danh sách dòng còn ngoại lệ. Không dùng nhãn “hoàn tất” để che khoản hoàn đang chờ thực hiện.

### 7.5. Đối chiếu viện phí và trách nhiệm từng bên

| Chỉ tiêu | Người bệnh | Bên bảo hiểm giả lập | Tổng |
|---|---:|---:|---:|
| Nghĩa vụ trả ban đầu | 600.000 | 600.000 | 1.200.000 |
| Giảm do hủy L03 | 200.000 | 0 | 200.000 |
| Nghĩa vụ trả ròng | 400.000 | 600.000 | 1.000.000 |
| Tiền đã nhận trước hoàn | 600.000 | 0 | 600.000 |
| Tiền đã hoàn thực tế | 200.000 | 0 | 200.000 |
| Tiền giữ ròng sau hoàn | 400.000 | 0 | 400.000 |
| Còn phải thu sau hoàn | 0 | 600.000 | 600.000 |

Đối chiếu: **phí ròng 1.000.000 = nghĩa vụ người bệnh 400.000 + nghĩa vụ bảo hiểm 600.000 = tiền giữ ròng 400.000 + còn phải thu 600.000**. Không nói cơ sở đã thu 1.000.000 khi phần 600.000 mới là công nợ bảo hiểm giả lập.

Trước khi lệnh hoàn 200.000 thực sự hoàn thành, phải thể hiện khoản phải hoàn 200.000 riêng. Không ghi tiền đã hoàn chỉ vì yêu cầu hủy được chấp thuận. Trong quy trình thực tế, số tiền bảo hiểm chấp nhận có thể còn phải xét duyệt; bài chỉ dùng phân bổ cố định để luyện đối chiếu và không hướng dẫn chính sách chi trả.

Nếu phát sinh làm lại có chủ đích hoặc thay phạm vi, người có quyền phải kết luận trách nhiệm phí trước khi phát hành khoản tăng/giảm. Không mặc định người bệnh chịu thêm vì nội bộ đã định tuyến sai.

### 7.6. Sản phẩm bàn giao: sổ công việc cuối ca

Sổ dưới đây cùng bảng tài chính ở mục 7.5 là đầu ra nghiệm thu của ca. Mọi công việc cùng thuộc NB-015/LK-015/PCD-015; phiên bản yêu cầu được ghi theo bản đã nhận hoặc bản hủy, không suy từ phiên bản đầu phiếu.

| Công việc và nguồn | Lần phân công / nơi đích | Trạng thái cuối và quyền hoạt động | Bằng chứng đầu ra | Liên kết phí và giao nhận |
|---|---|---|---|---|
| T01 ← L01/R01 bản 1 | 1 / A | Hoàn thành, không còn quyền bắt đầu | Một lần thực hiện TH01; KQ01 bản 2 hiện hành, bản 1 lưu lịch sử | Phí nguồn L01: 350.000; gửi lặp vẫn trả T01, chỉ một xác nhận chấp nhận có hiệu lực |
| T02A ← L02/R02 bản 1 | 1 / A | Từ chối trước thực hiện, quyền đã đóng | Không có lần thực hiện hoặc kết quả | Lý do WRONG_DEPARTMENT; không tạo khoản phí mới; được thay bởi T02B |
| T02B ← L02/R02 bản 1 | 2 / B | Hoàn thành, không còn quyền bắt đầu | Một lần thực hiện TH02; KQ02 bản 1 | Tham chiếu T02A và quyết định đổi tuyến; vẫn phí nguồn L02: 650.000 |
| T03 ← L03/R03 bản 1, thu hồi bản 2 | 1 / C | Đã hủy, không còn quyền bắt đầu | Không có lần thực hiện hoặc kết quả | Phí nguồn 200.000, điều chỉnh −200.000; hoàn thực tế 200.000; ACK bản 1 được lưu là đến muộn |

Một bản ghi chấp nhận T02B tối thiểu phải trả lời được: **ai** (tài khoản và vai trò được phép của B), **ở đâu** (CS-MO/B), **nhận gì** (T02B, L02/R02 bản 1), **theo lần giao nào** (phân công 2, liên kết lần 1 đã đóng), **khi nào** (thời điểm sự kiện và thời điểm lưu), **kết quả gì** (đã chấp nhận, phiên bản trạng thái mới) và **dựa vào đâu** (quyết định đổi tuyến, điều kiện hành chính/tài chính đã xác nhận). Hai lần gửi có thể tạo hai dấu vết vận chuyển, nhưng không được tạo hai hiệu lực chấp nhận.

### 7.7. Vì sao chọn thiết kế này?

1. **Tách yêu cầu và phân công:** R02 giữ bản 1 vì phạm vi không đổi; T02A/T02B cho thấy sửa sai thuộc điều phối. Nhờ vậy không đếm nhầm một nhu cầu thành hai dịch vụ hay hai khoản phải thu.
2. **Chốt quyền trước khi giao lại:** B chỉ bắt đầu sau khi quyền T02A đã đóng và lần phân công 2 có hiệu lực. Kiểm tra lại tại thời điểm bắt đầu ngăn màn hình cũ ở A tạo lần thực hiện song song; nếu chưa xác minh quyền cũ đã đóng, giữ ngoại lệ có người phụ trách, chưa cho B bắt đầu.
3. **Giữ độc lập phiên bản kết quả:** KQ01 bản 2 thay bản 1 nhưng cùng TH01/R01. Việc sửa thông tin hành chính tạo dòng lịch sử và thông báo bên đã nhận, không tự tạo lần thực hiện hoặc phí mới.
4. **Tách quyết định hủy, điều chỉnh phí và hoàn tiền:** R03 thu hồi không chứng minh tiền đã về người bệnh. Lệnh hoàn được đối chiếu bằng chứng thanh toán riêng; nhánh hoàn còn chờ vẫn hiện khoản phải hoàn, nên đầu phiếu không che nghĩa vụ tài chính còn mở.

## 8. Các đường ngoại lệ phải đưa vào yêu cầu nghiệp vụ

| Ngoại lệ | Cách xử lý ở ranh giới tiếp nhận | Bằng chứng để đóng ngoại lệ |
|---|---|---|
| Không xác định đúng bộ phận | Giữ việc chưa được chấp nhận, giao điều phối làm rõ; không phát tán sang nhiều khoa để nơi nào nhận trước thì làm | Quyết định tuyến, người duyệt, lần giao mới và kết thúc quyền nơi cũ |
| Nhận nhầm lượt hoặc nghi trùng hồ sơ người bệnh | Đánh dấu cần xác minh và chặn thao tác bị ảnh hưởng theo chính sách; chuyển người có quyền xác minh | Kết luận định danh, phê duyệt nếu hợp nhất hồ sơ, liên kết cũ/mới và đánh giá lại công việc |
| Nguồn đề nghị hợp nhất hồ sơ tự động | Không tự gộp hồ sơ và không tự chuyển mọi quyền truy cập; giữ kiểm tra/duyệt của con người, lịch sử nguồn và phạm vi dữ liệu | Quyết định hợp nhất được duyệt và đối chiếu không mất liên kết yêu cầu/kết quả/phí |
| Hai lịch có vẻ trùng | Không dùng hai lịch để tự tạo hai lượt/hai bộ công việc; xác minh lịch nào và lượt nào được dùng | Kết luận lịch/lượt được giữ, xử lý lịch còn lại theo quyền và lưu dấu vết |
| Hết hạn tiếp nhận | Nhắc đúng người chịu trách nhiệm và leo thang; có thể đưa vào hàng chờ can thiệp | Có phản hồi hoặc quyết định thu hồi/giao lại hợp lệ, không chỉ gửi nhắc thành công |
| Đơn vị nhận ngừng phục vụ | Điều phối đánh giá tuyến thay thế theo quy tắc đã được phê duyệt, không để nhân viên sửa mã dịch vụ nhằm đi qua tuyến | Bằng chứng đóng bàn giao cũ và chấp nhận bàn giao mới |
| Yêu cầu thay đổi khi công việc đang mở | Kiểm tra phiên bản tại lúc chấp nhận/bắt đầu; hiển thị khác biệt và yêu cầu nhận lại khi cần | Ai đã chấp nhận bản mới và tác động đến đầu ra/chi phí được quyết định |
| Mất mạng sau khi bấm nhận | Tra cứu kết quả theo mã thao tác; không tạo công việc mới để thử | Một chủ sở hữu hợp lệ, các lần gửi lại liên kết cùng thao tác |
| Bằng chứng thực hiện về sau quyết định hủy | Không bỏ qua và không tự hoàn tiền cuối cùng; kiểm tra trình tự thực tế, quyền và độ trễ ghi nhận | Kết luận có thẩm quyền, trạng thái được sửa có vết và điều chỉnh tài chính nếu phát sinh |
| Kết quả sửa đã phát hành cho bên khác | Lưu bản cũ, phát hành bản mới có quan hệ sửa/thay thế và thông báo đúng phạm vi đã chia sẻ | Bản hiện hành rõ, có dấu vết thông báo/nhận lại, không tính thành lần thực hiện mới |

Nhận diện nghi trùng và quyết định hợp nhất hồ sơ là hai quyền khác nhau. Điều phối chỉ được giữ hoặc chuyển công việc đang bị ảnh hưởng theo quyền; không được tự đổi người bệnh của một kết quả hay chuyển nghĩa vụ trả để “khớp số”.

Đối với kết quả, FHIR R4 có DiagnosticReport chứa thông tin báo cáo và liên kết về yêu cầu; đó là tham khảo để giữ kết quả tách khỏi yêu cầu và công việc. Quy trình sửa bản, phát hành và thông báo vẫn cần thiết kế rõ trong hệ thống triển khai. [HL7 FHIR R4: DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html).

## 9. Tiêu chí chấp nhận cho chức năng tiếp nhận

Các tiêu chí sau được viết cho mô hình giả lập trong bài, không thay thế quy trình được cơ sở phê duyệt.

| Mã | Cho trước | Khi | Kết quả phải quan sát được |
|---|---|---|---|
| AC01 | Phiếu có ba dòng thuộc ba bộ phận | Phát hành phiếu | Có yêu cầu/công việc liên kết theo từng dòng; không có một xác nhận nhận chung cho cả ba bộ phận |
| AC02 | T01 đã có và còn hoạt động | Cùng sự kiện tạo việc đến hai lần | Cả hai lần trả cùng tham chiếu T01; không thêm công việc, lần thực hiện hoặc phí |
| AC03 | Hai nhân viên hợp lệ cùng mở bản trạng thái hiện hành | Cùng bấm chấp nhận T01 | Chỉ một người/đơn vị giữ quyền theo chính sách; lần còn lại được báo xung đột và dữ liệu hiện hành |
| AC04 | Công việc được gửi theo R03 bản 1 nhưng R03 đã thu hồi ở bản 2 | Nhận ACK cũ hoặc bấm bắt đầu từ màn hình cũ | Lưu dấu vết đến muộn; không chuyển thành đã chấp nhận/đang thực hiện; người dùng được báo yêu cầu đã đổi |
| AC05 | T02A sai đơn vị và chưa thực hiện | Đơn vị từ chối có lý do | Yêu cầu R02 chưa bị hủy; điều phối có ngoại lệ cần xử lý; không tự sinh phí hoặc kết quả |
| AC06 | T02A đã kết thúc quyền, quyết định giao B đã duyệt | Tạo T02B | Lần phân công 2 liên kết lần 1; không có khoảng hai công việc cùng được phép bắt đầu cho một bước độc quyền |
| AC07 | T03 chưa bắt đầu và đã được người bệnh nộp đủ 200.000 cho dòng | Hủy được duyệt, bộ phận xác nhận dừng và hoàn được phê duyệt | Phí L03 giảm 200.000; lệnh hoàn có trạng thái riêng, chỉ ghi đã hoàn khi có bằng chứng tiền hoàn |
| AC08 | KQ01 bản 1 đã phát hành | Người có quyền phát hành bản sửa 2 | Giữ lịch sử, bản hiện hành rõ, có thông báo cho bên đã nhận; số yêu cầu/lần thực hiện/phí không tăng |
| AC09 | Người dùng ngoài đơn vị và ngoài phạm vi được cấp | Truy cập trực tiếp mã công việc | Bị từ chối theo quyền tại nguồn dữ liệu, không chỉ bị ẩn nút; ghi sự kiện truy cập phù hợp |
| AC10 | Hai dòng đã hoàn thành, một dòng hủy còn chờ hoàn | Xem đầu phiếu | Nhìn được trạng thái từng dòng và tồn đọng hoàn tiền; không chỉ thấy “đã hoàn tất” |

BA cần phân biệt tiêu chí chức năng với bằng chứng vận hành sau triển khai. Nhật ký gửi thành công chỉ chứng minh một bước; để nghiệm thu tiếp nhận phải xem được phản hồi nghiệp vụ và phiên bản đã nhận.

## Lỗi thường gặp và cách sửa

| # | Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|---|
| 1 | Dùng một trạng thái “đã xong” cho phiếu, công việc và tiền | Gộp các vòng đời khiến nơi gửi tưởng đã có kết quả hoặc thu đủ, trong khi mới nhận việc | Tách trạng thái từng dòng/yêu cầu/công việc/kết quả/thanh toán; đầu phiếu tổng hợp kèm các tồn đọng |
| 2 | Đưa mọi dòng đến bộ phận của dòng đầu | Phân tuyến theo đầu phiếu làm B không thấy việc hoặc A nhận sai phạm vi | Phân tuyến từng yêu cầu theo dịch vụ, danh mục và đơn vị phục vụ còn hiệu lực; tuyến chưa rõ vào ngoại lệ có chủ sở hữu |
| 3 | Coi ACK vận chuyển là đã nhận trách nhiệm | Hệ thống báo xanh nhưng chưa ai ở nơi đích cam kết; nhắc quá hạn sai mốc | Tách vận chuyển → ghi hàng đợi → nhận xem xét → chấp nhận; chỉ mốc nghiệp vụ có người, quyền và phiên bản mới chứng minh nhận việc |
| 4 | Sao chép dòng chỉ định để chuyển bộ phận | Mất quan hệ lần giao cũ/mới, dễ tạo hai nhu cầu và hai chủ sở hữu | Giữ R02 nếu không đổi phạm vi; đóng T02A và tạo phân công 2/T02B có tham chiếu, không tự sinh phí |
| 5 | Xóa công việc hủy hoặc ghi đè kết quả đã phát hành | Không giải thích được ACK cũ, bản đã chia sẻ hoặc khoản đã thu | Giữ bản cũ, lý do và người duyệt; thu hồi R03 bằng bản 2, sửa KQ01 bằng bản 2 và thông báo đúng bên đã nhận |
| 6 | Tăng phí theo số Task hay số bản kết quả | Bước nội bộ hoặc sửa bản bị biến thành nghĩa vụ trả mới | Tính theo dòng dịch vụ, sự kiện tài chính đã phê duyệt và điều chỉnh liên kết; 4 công việc/3 bản kết quả trong ca vẫn chỉ phí ròng 1.000.000 |
| 7 | Chống trùng chỉ theo người bệnh/ngày | Chặn hai nhu cầu hợp lệ hoặc lọt việc trùng khác mã sự kiện | Kết hợp mã sự kiện với khóa ý định dịch vụ/thế hệ đáp ứng/bước; nghi trùng cần người có quyền xác minh, không tự gộp |
| 8 | Chỉ ẩn nút để phân quyền | Người ngoài đơn vị vẫn có thể mở mã công việc hoặc gửi thao tác trực tiếp | Kiểm tra quyền đọc/đổi trạng thái tại nguồn theo cơ sở, đơn vị, vai trò và mục đích; ghi dấu vết cả từ chối theo chính sách |
| 9 | Quá hạn thì tự giao nơi mới dù nơi cũ vẫn được bắt đầu | Giả định “im lặng là đã dừng” làm hai nơi cùng thực hiện | Leo thang và thu hồi quyền có hiệu lực; chỉ kích hoạt nơi mới khi có bằng chứng quyền cũ đã đóng, không dùng thời gian chờ làm bằng chứng dừng |

## Bài thực hành

Các bài là những ca độc lập; không cộng dồn số liệu hoặc sự kiện giữa các bài.

### Bài 1: Tìm sai ranh giới

Một màn hình chỉ có mã phiếu P-21 và trạng thái “Đã tiếp nhận”. Phiếu có bốn dòng: D1 ở A đã chấp nhận, D2 ở A đang chờ xem xét, D3 ở B đã chấp nhận và D4 vừa được thu hồi trước bắt đầu. Yêu cầu của D3 đang ở bản 3, phân công lần 1.

**Đầu ra:** Đề xuất các đối tượng và cột trạng thái cần tách; lập bốn hàng cho bốn dòng thể hiện đơn vị/trách nhiệm/trạng thái; liệt kê dữ liệu tối thiểu chứng minh B đã nhận đúng bản 3. Không suy ra đã thực hiện hay đã thu tiền từ mốc chấp nhận.

### Bài 2: Nhận lại sau mất mạng

Nhân viên A1 bấm chấp nhận T-22 theo yêu cầu R-22 bản 1, phân công 1, phiên bản trạng thái 5 bằng mã thao tác OP-22; màn hình mất kết nối. A2 cũng thuộc bộ phận A và có quyền nhận, đang mở phiên bản trạng thái 5 của cùng T-22.

**Đầu ra:** Viết bảng xử lý hai nhánh OP-22 đã lưu/chưa lưu, chỉ rõ cách tra cứu kết quả OP-22, điều kiện cập nhật trên bản hiện hành và phản hồi cho người không nhận được quyền. Giải thích vì sao không tạo T-22 mới và không được mù quáng nhận lại từ màn hình cũ.

### Bài 3: Đối chiếu biến thể độc lập

Dữ kiện cố định của ca này: phí nguồn 1.200.000 đồng, người bệnh chịu 600.000 và đã nộp đủ; bảo hiểm giả lập chịu 600.000. Dòng L03 giá 200.000 do người bệnh chịu toàn bộ đã được hủy hợp lệ và đảo toàn bộ phí. Khoản hoàn 200.000 mới được duyệt, chưa chi trả. Bảo hiểm đã chuyển 250.000 cho các dòng còn lại. Không có phí hủy, thuế hoặc khoản khác.

**Đầu ra:** Bảng gồm phí ròng, nghĩa vụ từng bên, tiền đã nhận từng bên, tiền đã hoàn, khoản còn phải thu bảo hiểm và khoản phải hoàn người bệnh; viết một đẳng thức đối chiếu không ghi tiền chưa hoàn là đã hoàn. Đây là nhánh độc lập, không cộng vào ca chính ở mục 7.

### Bài 4: Đổi tuyến gặp thông điệp cũ và yêu cầu sửa

Ca mới: D4/R-24 bản 1 có số lượng 1, công việc T-24A tại A bị từ chối trước thực hiện; điều phối đã đóng quyền cũ và duyệt phân công 2/T-24B tại B. B đang mở màn hình theo R-24 bản 1, phiên bản trạng thái T-24B là 2. Trước khi B chấp nhận, người có quyền đã sửa phạm vi thành số lượng 2 ở R-24 bản 2; quy tắc giả lập yêu cầu nhận lại khi lượng thay đổi. ACK chấp nhận cũ của T-24A/R-24 bản 1 sau đó đến muộn. Chưa có lần thực hiện; tài chính chưa đánh giá tác động thay lượng.

**Đầu ra:** Viết ít nhất bốn tiêu chí Given–When–Then cho: B chấp nhận từ màn hình cũ; ACK cũ đến; nhận lại đúng bản; đối soát phí. Nêu người chịu trách nhiệm giải quyết, các phiên bản cần lưu và điều kiện để công việc có thể bắt đầu. Không tự tính giá mới khi dữ kiện giá chưa có.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Tách phiếu/dòng, yêu cầu có phiên bản, công việc có phân công, lần giao nhận, bản ghi thực hiện, kết quả có phiên bản và khoản phí/phân bổ/thu/hoàn. Hồ sơ người bệnh, lịch và lượt là bối cảnh liên kết, không phải một trạng thái nhận việc chung.

| Dòng | Đơn vị và trạng thái việc | Trách nhiệm còn phải theo dõi |
|---|---|---|
| D1 | A / đã chấp nhận | A giữ phần việc được giao, chưa được coi đã bắt đầu |
| D2 | A / chờ xem xét | A phản hồi tiếp nhận; điều phối giám sát quá hạn |
| D3 | B / đã chấp nhận bản 3, phân công 1 | B giữ phần việc theo đúng bản 3 |
| D4 | Theo đơn vị đích đã giao / yêu cầu đã thu hồi; trạng thái hủy công việc cần xác minh | Điều phối xác nhận chặn bắt đầu và trạng thái việc với nơi nhận; lưu người duyệt, tài chính kiểm tra khoản đã thu nếu có |

Dữ kiện D4 chưa chứng minh bộ phận đã xác nhận hủy công việc; vì vậy không tự ghi “đã hủy việc” chỉ từ trạng thái yêu cầu. Với D3 cần mã dòng/yêu cầu bản 3/công việc/phân công 1, cơ sở và B, tài khoản/vai trò người nhận, mã thao tác/lần giao, thời điểm, phiên bản trạng thái trước/sau và kết quả chấp nhận. Tách các trường này giúp truy đúng bản đã nhận mà không suy tiến độ/khoản thu từ trạng thái phiếu.

**Bài 2.** Tra OP-22 trong phạm vi được phép; việc không thấy ở một màn hình/bộ lọc chưa chứng minh thao tác chưa lưu. Dùng nguồn trạng thái có thẩm quyền để xử lý:

| Kết quả xác minh | Hành vi đúng |
|---|---|
| OP-22 đã lưu thành công | Trả lại cùng kết quả gắn T-22; không nhận thêm lần nữa. A2 tải bản hiện hành và thấy quyền đã được ghi cho A1/đơn vị theo chính sách |
| OP-22 chưa tạo hiệu lực, T-22 vẫn bản trạng thái 5 | A1 có thể thử lại cùng mã OP-22 sau kiểm tra quyền/yêu cầu/phân công; A2 dùng mã thao tác riêng gắn tài khoản A2, không mượn OP-22 của A1. Chỉ một thao tác cập nhật có điều kiện thành công, thao tác kia nhận xung đột và dữ liệu hiện hành |
| Chưa xác minh được kết quả hoặc trạng thái đã đổi | Hiện đang xác minh/xung đột, không tự khẳng định thất bại rồi tạo lại; truy vấn và xử lý theo bản hiện hành |

Mã OP-22 chống hiệu lực lặp của một thao tác; khóa nghiệp vụ của R-22/thế hệ đáp ứng/bước và quyền hoạt động ngăn sự kiện khác mã tạo chủ sở hữu thứ hai. Cả hai cần thiết vì chống trùng mã thao tác đơn thuần không giải quyết cuộc đua A1/A2.

**Bài 3.** Đơn vị: đồng; không có tiền hoàn thực tế ở nhánh này.

| Chỉ tiêu | Người bệnh | Bảo hiểm giả lập | Tổng |
|---|---:|---:|---:|
| Nghĩa vụ ròng sau đảo L03 | 400.000 | 600.000 | 1.000.000 |
| Tiền đã nhận | 600.000 | 250.000 | 850.000 |
| Tiền đã hoàn thực tế | 0 | 0 | 0 |
| Khoản còn phải thu | 0 | 350.000 | 350.000 |
| Khoản phải hoàn | 200.000 | 0 | 200.000 |

Phí ròng = 1.200.000 − 200.000 = **1.000.000 = 400.000 + 600.000 = 850.000 + 350.000 − 200.000**. Cơ sở đang giữ 850.000 nhưng trong đó còn nghĩa vụ hoàn 200.000; “đã duyệt hoàn” không phải dòng tiền chi. Nếu ghi đã hoàn 200.000 sẽ làm sai số tiền thực tế đang giữ.

**Bài 4.** Các tiêu chí có thể viết như sau:

1. **Given** B đang mở R-24 bản 1 trong khi bản 2 đổi lượng đã hiệu lực; **When** B bấm chấp nhận theo bản cũ; **Then** từ chối hiệu lực chấp nhận đó, hiển thị khác biệt, yêu cầu tải và nhận lại bản 2; không ghi đã bắt đầu.
2. **Given** T-24A đã đóng quyền, phân công 2 mới là lần có thể hoạt động; **When** ACK chấp nhận của phân công 1 đến; **Then** lưu vào lịch sử cũ để đối chiếu, không mở lại quyền A và không ghi đè T-24B. Nếu ACK cho thấy mâu thuẫn diễn tiến thực tế thì giao điều phối xác minh, không xóa bằng chứng.
3. **Given** T-24B đã được đánh giá tác động và cập nhật gói giao theo R-24 bản 2, người B có quyền và đang đọc phiên bản trạng thái hiện hành; **When** B nhận lại hợp lệ; **Then** lưu người nhận, bản 2, phân công 2, mã thao tác/lần giao và phiên bản trạng thái mới. Chỉ được bắt đầu sau các điều kiện hành chính/tài chính được phê duyệt và kiểm tra lại quyền độc quyền/bản hiện hành tại mốc bắt đầu.
4. **Given** lượng tăng nhưng chưa có quyết định phí; **When** đối soát; **Then** chuyển tài chính đánh giá theo chính sách, chưa phát sinh mức phí mới chỉ vì nhận việc hay ACK đến. Không đủ dữ kiện để nhân đôi tiền.

Người có quyền sửa yêu cầu chịu trách nhiệm xác nhận phạm vi; điều phối xử lý việc cập nhật và giao nhận lại; B chỉ nhận bản còn hiệu lực; tài chính đánh giá phí. Giữ R-24 bản 1/bản 2, hai phân công, trạng thái T-24A/T-24B và lịch sử ACK để giải thích nguồn thay đổi, không tạo yêu cầu mới che việc đổi tuyến.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một công việc bị từ chối không nhất thiết làm yêu cầu nguồn bị hủy?
2. Trường hợp nào cần nhận lại theo phiên bản thay vì chỉ gửi một thông báo ghi chú?
3. Cần kiểm tra gì trước khi cho một bộ phận mới bắt đầu phần việc của bộ phận cũ?
4. Làm thế nào chứng minh hai lần gửi chỉ tạo một hiệu lực nghiệp vụ nhưng vẫn giữ đủ dấu vết gửi lại?
5. Khi kết quả có bản sửa, những bên nào cần biết và quyền xem bản cũ/bản mới được kiểm soát thế nào?
6. Vì sao công nợ bên trả và tiền thực nhận phải được trình bày riêng?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Từ chối là quyết định về nhận phần việc của một nơi**, còn yêu cầu là phạm vi dịch vụ được cho phép. Có thể giao lại nơi khác khi yêu cầu còn hiệu lực; chỉ người có quyền mới thu hồi yêu cầu theo quy trình.
2. **Khi thay đổi ảnh hưởng phạm vi hoặc điều kiện thực hiện**, chẳng hạn dịch vụ, số lượng hoặc điều kiện bắt buộc. Nhận lại chứng minh nơi thực hiện đã xác nhận bản mới; ghi chú hành chính không đổi phạm vi có thể chỉ cần thông báo theo chính sách đánh giá tác động, nhưng vẫn lưu vết.
3. Kiểm tra **quyền nơi cũ đã đóng, phân công mới có hiệu lực, bản yêu cầu còn hợp lệ, nơi mới đã nhận đúng bản và điều kiện bắt đầu đạt**. Nếu phần việc cũ đã bắt đầu thì cần bàn giao phần dở/đầu ra và quyết định có thẩm quyền, không dùng từ chối trước thực hiện để che việc dở.
4. Lưu từng lần vận chuyển với mã sự kiện, liên kết tương quan và phản hồi, nhưng liên kết về cùng công việc/kết quả thao tác. Đối chiếu khóa nghiệp vụ và phiên bản để chứng minh không tăng công việc có hiệu lực, lần thực hiện hoặc phí; nhiều log không đồng nghĩa nhiều dịch vụ.
5. Thông báo các bên **đã nhận bản cũ hoặc đang sử dụng đầu ra bị ảnh hưởng trong phạm vi được phép**, đồng thời chỉ rõ bản hiện hành thay bản nào. Kiểm tra quyền theo cơ sở/vai trò/mục đích ở cả bản cũ và mới; có quyền xem một phiên bản không có nghĩa được truy cập toàn bộ lịch sử hoặc chia sẻ tiếp.
6. **Nghĩa vụ trả không đồng nghĩa tiền đã vào cơ sở.** Bảo hiểm có thể còn nợ, còn người bệnh có khoản phải hoàn; tách phí/phân bổ/thu/hoàn/công nợ giúp đối chiếu mà không báo thu đủ hoặc hoàn xong chỉ dựa vào quyết định nghiệp vụ.

</details>

## Checklist nghiệm thu

- [ ] Đối chiếu mã hồ sơ, lịch liên quan và lượt; không sinh lượt mới do gửi lại hoặc đổi nơi nhận.
- [ ] Theo được từng dòng phiếu đến yêu cầu có phiên bản, công việc, lần phân công và lần giao nhận; không dùng một mã phiếu làm khóa của mọi việc.
- [ ] Kiểm thử từng hàng đợi theo dịch vụ/đơn vị/quy tắc còn hiệu lực; dòng chưa xác định tuyến có người xử lý ngoại lệ.
- [ ] Phân biệt ACK vận chuyển, ghi hàng đợi, nhận xem xét, chấp nhận và bắt đầu; từng mốc nghiệp vụ có bằng chứng đúng nghĩa.
- [ ] Gửi lặp cùng sự kiện và hai sự kiện khác mã cùng việc không tăng hiệu lực nhận việc, lần thực hiện hoặc phí.
- [ ] Hai người nhận đồng thời chỉ tạo một quyền hợp lệ; thao tác thua nhận thông báo xung đột và bản hiện hành theo quyền.
- [ ] Chuyển bộ phận đóng quyền cũ trước khi nơi mới bắt đầu; mọi phân công mới liên kết lần cũ và quyết định duyệt.
- [ ] Bản yêu cầu cũ/ACK trễ không mở lại công việc đã hủy; thay phạm vi buộc đánh giá tác động và nhận lại khi cần.
- [ ] Công việc hoàn thành có bằng chứng riêng; phát hành/sửa kết quả giữ bản cũ, người duyệt và thông báo cho bên bị ảnh hưởng.
- [ ] Hủy sau thu tiền giữ phí nguồn và điều chỉnh liên kết; chỉ ghi tiền đã hoàn khi có bằng chứng chi trả, hiện riêng khoản còn phải hoàn.
- [ ] Đối chiếu ca chính đúng 4 công việc, 2 lần thực hiện, 2 tài liệu/3 phiên bản và phí ròng 1.000.000; BH còn phải thu 600.000 sau khi hoàn NB 200.000 thực tế.
- [ ] Kiểm tra quyền tại nguồn khi đọc/thay trạng thái, dữ liệu bàn giao tối thiểu và dấu vết có tài khoản/vai trò/đơn vị/phiên bản; không đưa hướng dẫn lâm sàng hoặc thủ thuật vào nội dung điều phối.

## Tài liệu tham khảo

Các trang chính thức đã dùng để đối chiếu khái niệm:

- [HL7 FHIR R4: ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html): ranh giới yêu cầu dịch vụ và quan hệ với công việc đáp ứng yêu cầu.
- [HL7 FHIR R4: Task](https://hl7.org/fhir/R4/task.html): theo dõi hoạt động công việc và tiến trình thực hiện.
- [HL7 FHIR R4: Task status](https://hl7.org/fhir/R4/valueset-task-status.html): phân biệt các mốc yêu cầu, nhận xem xét, chấp nhận, thực hiện và hoàn thành.
- [HL7 FHIR R4: DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html): giữ báo cáo kết quả tách biệt và có liên kết yêu cầu.
- [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html): sự kiện kiểm toán và phân biệt với nguồn gốc hình thành dữ liệu.

Bài dùng nhất quán tài liệu FHIR R4 để tham khảo, không tuyên bố R4 là phiên bản mới nhất, không cung cấp một hồ sơ tích hợp FHIR hoàn chỉnh. Khóa chống trùng, mô hình phân công độc quyền, biểu mẫu, số tiền, thời hạn và quyền trong bài là thiết kế giả lập cần được tổ chức triển khai thẩm định. Các tài liệu trên không quy định bảng giá, phạm vi bảo hiểm, điều kiện thu trước hay quyền quyết định chuyên môn của một cơ sở cụ thể.
