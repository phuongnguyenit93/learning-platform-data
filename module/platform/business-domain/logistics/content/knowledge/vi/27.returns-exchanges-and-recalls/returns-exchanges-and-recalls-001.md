# Phân biệt trả hàng sau giao thành công với chuyển hoàn do giao thất bại

> **Trọng tâm bài học:** Phân loại luồng đi ngược theo lịch sử giao thành công của đúng dòng hàng và số lượng, không theo nơi kiện quay về. **Nguyên tắc cốt lõi:** Giữ riêng bằng chứng giao, quyền trả/chuyển hoàn, bàn giao vật lý và nghĩa vụ tiền để một scan kho không xóa lịch sử hoặc tự sinh hoàn tiền.

## Mục tiêu học tập

- Phân biệt trả sau giao thành công và chuyển hoàn do giao thất bại bằng POD, kết quả lần giao và quyết định có thẩm quyền.
- Ánh xạ đơn hàng, dòng hàng, kiện, vận đơn và lần giao trong trường hợp giao hoặc trả một phần.
- Thiết kế điều kiện chuyển trạng thái, quyền xử lý và bằng chứng bắt buộc cho nhận, kiểm nhận và đóng luồng ngược.
- Kiểm chứng kết quả khi quét trùng, nhận sự kiện sai thứ tự hoặc đồng bộ POD sau thời gian mất kết nối.
- Tính riêng chênh lệch COD và nghĩa vụ hoàn khách, đồng thời viết tiêu chí nghiệm thu không bù trừ trái phép.


Một kiện quay về kho không tự giải thích được vì sao nó quay về. Kiện có thể chưa từng được khách nhận, hoặc khách đã nhận rồi mới được chấp thuận trả lại. Hai trường hợp đều tạo luồng vận chuyển ngược, nhưng khác nhau về sự kiện khởi phát, người có quyền quyết định, chứng từ, cách xử lý thu hộ và tiêu chí kết thúc.

Trong phân tích nghiệp vụ logistics, câu hỏi quan trọng không chỉ là “hàng đang ở đâu?” mà còn là: **trước khi đi ngược, phần hàng này đã được giao thành công hay chưa, bằng chứng nào xác nhận điều đó và nghĩa vụ nào vẫn còn mở?** Nếu gộp cả hai vào một trạng thái `RETURNED`, hệ thống dễ tự hoàn tiền cho đơn chưa thu tiền, xóa lịch sử giao thành công hoặc đóng hồ sơ dù hàng vẫn chưa được kho kiểm nhận.

Bài học sử dụng hàng tiêu dùng thông thường, không nguy hiểm. Các tên trạng thái, thời hạn và chính sách trong ví dụ là quy ước minh họa cho một hệ thống cụ thể, không phải quy định chung của mọi đơn vị vận chuyển hay chính sách pháp lý bắt buộc.

## 1. Hai luồng giống hướng di chuyển, khác bản chất nghiệp vụ

### 1.1. Trả hàng sau giao thành công

Trả hàng sau giao thành công là luồng mà người nhận đã tiếp nhận một lượng hàng được xác nhận giao thành công; sau đó phát sinh yêu cầu trả lại một phần hoặc toàn bộ lượng hàng đó theo chính sách đã thỏa thuận.

Ví dụ: khách đã nhận hai hộp đồ gia dụng, bằng chứng giao hàng xác nhận đủ hai hộp. Hôm sau khách yêu cầu trả một hộp còn nguyên niêm phong. Yêu cầu được duyệt, đơn vị vận chuyển đến lấy lại một hộp và đưa về điểm tiếp nhận được chỉ định.

Cần phân biệt ba điều thường bị gộp:

- Khách **yêu cầu trả** không có nghĩa yêu cầu đã được duyệt.
- Yêu cầu **được duyệt** không có nghĩa bên vận chuyển đã nhận lại hàng.
- Hàng **đã nhận về kho** không có nghĩa đã kiểm nhận đạt yêu cầu hoặc đã hoàn tiền.

Một hệ thống có thể gọi hồ sơ này là “yêu cầu trả hàng”, “return request” hoặc RMA. Trong bài, `POST_DELIVERY_RETURN` là loại luồng, còn RMA là hồ sơ quản lý quyền trả, phạm vi số lượng và điều kiện tiếp nhận. Không coi RMA là một kiện hàng hay một vận đơn.

### 1.2. Chuyển hoàn do giao thất bại

Chuyển hoàn do giao thất bại là luồng đưa hàng về địa điểm được chỉ định khi phần hàng đó chưa được xác nhận giao thành công và đã có quyết định không tiếp tục giao theo kế hoạch hiện tại.

Ví dụ: người nhận từ chối kiện ngay tại cửa, không nhận hàng, không trả COD. Nhân viên giao ghi nhận lần giao thất bại cùng lý do và bằng chứng theo quy trình. Bộ phận có thẩm quyền quyết định chuyển hoàn thay vì giao lại. Kiện được bàn giao về kho hoàn.

Trong bài, `FAILED_DELIVERY_RETURN` hoặc RTO là loại luồng này. “Đã thử giao” khác “đã giao thành công”; “giao thất bại” cũng khác “đã được phép chuyển hoàn”. Một lần không liên lạc được có thể dẫn đến giao lại, chờ xác minh hoặc chuyển hoàn tùy hợp đồng và quyết định có thẩm quyền.

Không tự đặt quy tắc “cứ thất bại N lần là chuyển hoàn” khi chưa xác nhận N, phạm vi áp dụng, trường hợp ngoại lệ và người có quyền quyết định.

### 1.3. Bảng đối chiếu nghiệp vụ

| Khía cạnh | Trả sau giao thành công | Chuyển hoàn do giao thất bại |
|---|---|---|
| Điều kiện lịch sử | Lượng hàng thuộc yêu cầu đã được giao thành công có bằng chứng hợp lệ | Lượng hàng chuyển hoàn chưa được giao thành công; kết quả giao đã được xác minh |
| Sự kiện mở đầu | Yêu cầu trả sau giao | Kết quả giao không thành công hoặc không thể tiếp tục giao |
| Quyết định cho phép hàng đi ngược | Phê duyệt trả và chỉ định điểm nhận | Phê duyệt chuyển hoàn hoặc quy tắc chuyển hoàn đã được ủy quyền |
| Hàng đang do ai giữ khi bắt đầu | Thường ở người đã nhận hàng | Thường còn trong chuỗi quản lý của đơn vị giao nhận; cần xác định qua từng bàn giao |
| Chứng từ trọng tâm | Tham chiếu giao thành công, yêu cầu/duyệt trả, biên bản lấy lại và kiểm nhận | Nhật ký lần giao, lý do thất bại, quyết định chuyển hoàn và bàn giao hoàn |
| COD | Có thể đã thu; việc hoàn tiền là nghĩa vụ riêng cần xác minh | Không được tự suy ra đã thu hay chưa thu chỉ từ kết quả giao; phải đối chiếu sổ thu tiền |
| Ý nghĩa tại kho | Tiếp nhận hàng từ khách đã nhận; cần kiểm điều kiện trả | Tiếp nhận hàng chưa giao thành công; vẫn phải kiểm số lượng và tình trạng |
| Kết thúc | Các đầu việc lấy lại, nhận, kiểm, xử lý hàng và nghĩa vụ tiền đã được xử lý hoặc tách thành hồ sơ còn mở | Hàng đã bàn giao và được kiểm nhận tại đích hoàn; tiền, phí và ngoại lệ đã đối soát hoặc có hồ sơ theo dõi riêng |

Địa điểm nhận hàng ngược không quyết định loại luồng. Cả hai có thể về cùng một kho. Việc phương tiện chạy quay về kho sau ca giao cũng chưa phải “chuyển hoàn”: hàng có thể chỉ quay lại bưu cục để chờ giao tiếp ngày hôm sau.

## 2. Xác định đúng đối tượng trước khi gắn trạng thái

Bốn đối tượng cần được phân biệt xuyên suốt:

| Đối tượng | Câu hỏi nó trả lời | Ví dụ |
|---|---|---|
| Đơn hàng | Khách mua mặt hàng gì, bao nhiêu, theo thỏa thuận nào? | `O-271` gồm hai hộp A và một hộp B |
| Kiện hàng | Hàng vật lý nào được đóng, dán mã và bàn giao cùng nhau? | `P-A` chứa hai hộp A; `P-B` chứa một hộp B |
| Vận đơn | Đơn vị giao nhận thực hiện dịch vụ vận chuyển nào, với nơi đi/đến và nghĩa vụ nào? | `WB-F-A` vận chuyển `P-A` theo chiều đi |
| Lần giao | Một lần thực hiện giao cụ thể đã diễn ra thế nào? | `ATT-B-01` thất bại vì người nhận từ chối |

Một đơn có thể được tách thành nhiều kiện. Một vận đơn có thể quản lý một hoặc nhiều kiện tùy thiết kế dịch vụ. Một kiện có thể qua nhiều lần giao. Một lượng hàng đã giao có thể quay về trong kiện mới, qua vận đơn chiều ngược mới. Do đó không dùng các mã này thay thế cho nhau.

Đối với trả một phần, cần liên kết đến **dòng hàng và số lượng thực giao**, không chỉ đến mã đơn. Có thể dùng mã đơn vị hàng/serial nếu doanh nghiệp quản lý đến cấp đó; nếu không, phải nêu cơ chế xác định dòng hàng, số lượng và tình trạng. Không giả định mọi hàng tiêu dùng đều có serial riêng.

### 2.1. Lưu lịch sử thay vì đảo ngược một nhãn

Nếu `P-A` đã giao thành công hai hộp, sau đó khách trả một hộp thì:

- Kết quả giao chiều đi vẫn là giao thành công hai hộp.
- Một hồ sơ trả mới tham chiếu một hộp đã giao.
- Hàng lấy lại được đóng thành kiện ngược, chẳng hạn `P-RA1`, với quan hệ đến dòng hàng gốc.
- Trạng thái tổng hợp của đơn có thể là “đã giao một phần, có trả sau giao và có chuyển hoàn”, nhưng đây là kết quả tính từ các phần, không thay thế sổ sự kiện.

Nếu chỉ đổi `P-A: DELIVERED → RETURNED`, hệ thống không còn biết một hay hai hộp đã quay về, không phân biệt ai đã giữ hàng và có thể tính hoàn tiền sai toàn bộ kiện.

### 2.2. Một lần giao có thể có kết quả theo từng phần

Khi chính sách cho phép giao một phần và mở kiện tại điểm giao, phải ghi rõ số lượng khách nhận, số lượng không nhận, số tiền thực thu và cách đóng lại phần còn lại. Không lấy một chữ ký ở cấp kiện để mặc nhiên xác nhận khách đã nhận mọi dòng hàng.

Nếu khách nhận một hộp và từ chối một hộp tại cửa:

- Phần khách nhận có thể đủ điều kiện cho một yêu cầu trả sau giao về sau.
- Phần không nhận thuộc luồng giao chưa thành công, có thể giao lại hoặc chuyển hoàn.
- Phải có ánh xạ phần hàng tới hai kết quả. Nếu bị tách/đóng lại, lưu quan hệ giữa mã kiện cũ và mã kiện mới cùng biên bản bàn giao.

Nếu dịch vụ không cho phép mở kiện hoặc giao một phần, không tự tạo nghiệp vụ “nhận một nửa”. Ghi nhận tình huống theo quy trình ngoại lệ và xin quyết định đúng thẩm quyền.

## 3. Cây quyết định phân loại tại thời điểm phát sinh

```mermaid
flowchart TD
    A["Xác định dòng hàng và lượng đi ngược"] --> B{"Bằng chứng có mâu thuẫn?"}
    B -->|Có| X["Mở xác minh; chặn tác vụ mâu thuẫn"]
    B -->|Không| C{"Có POD hợp lệ cho lượng này?"}
    C -->|Có| D{"Đã duyệt trả hợp lệ?"}
    D -->|Có| E["Trả sau giao thành công"]
    D -->|Chưa| F["Chờ xử lý yêu cầu; chưa lấy lại"]
    C -->|Chưa có| G{"Giao thất bại đã được xác minh?"}
    G -->|Chưa| H["Chưa đủ căn cứ; kiểm bản tin ngoại tuyến"]
    G -->|Có| I{"Đã có quyền chuyển hoàn?"}
    I -->|Có| J["Chuyển hoàn do giao thất bại"]
    I -->|Chưa| K["Chờ quyết định hoặc giao lại theo quy tắc"]
```

Cây quyết định áp dụng cho lượng hàng, không áp dụng mù quáng cho cả đơn. “Không thấy POD” chưa đủ để kết luận giao thất bại: thiết bị có thể đang mất kết nối hoặc chứng từ chưa được tải lên. Ngược lại, một dòng `DELIVERED` không có đủ bằng chứng theo chính sách cũng không được xem là căn cứ chắc chắn để duyệt hoàn tiền.

POD là bằng chứng giao hàng. Doanh nghiệp cần quy định loại bằng chứng hợp lệ theo dịch vụ, ví dụ mã xác nhận, chữ ký, xác nhận người nhận hoặc chứng từ điện tử phù hợp. Ảnh, vị trí và ghi chú có vai trò gì phải được thống nhất; không coi riêng một ảnh trước cửa là bằng chứng mặc định khách đã nhận hàng.

## 4. Phân rã luồng vận hành và trách nhiệm

### 4.1. Luồng trả sau giao thành công

1. **Tiếp nhận yêu cầu.** Ghi người yêu cầu, tham chiếu giao thành công, mặt hàng, số lượng, lý do và phương án tiếp nhận mong muốn. Chưa ghi nhận hàng đã quay về.
2. **Đánh giá và phê duyệt.** Bên có quyền theo chính sách quyết định chấp thuận, từ chối hoặc yêu cầu bổ sung. Lưu phiên bản chính sách, hạn hiệu lực, điều kiện hàng và địa điểm nhận.
3. **Tạo nhiệm vụ chiều ngược.** Tạo lệnh lấy lại hoặc hướng dẫn gửi trả đã được phép. Ghi rõ ai đóng gói, ai cung cấp nhãn, ai chịu phí theo quyết định đã duyệt. Không mặc định tài xế giao ban đầu phải tự lấy lại hàng.
4. **Nhận hàng từ khách.** Kiểm tra mã hồ sơ, đúng dòng hàng, lượng hàng và tình trạng có thể kiểm tại chỗ; ghi bằng chứng và người nhận giữ hàng. Việc nhận vận chuyển không đồng nghĩa xác nhận hàng đủ điều kiện hoàn tiền.
5. **Vận chuyển và bàn giao.** Quét mã qua các điểm nhận, trung chuyển và kho đích, có bảng kê cùng đối soát số kiện.
6. **Kiểm nhận tại đích.** Xác nhận số lượng thực nhận, tình trạng, chênh lệch và kết quả kiểm theo quyền hạn. Hàng đã đến cửa kho chưa phải hàng đã kiểm xong.
7. **Xử lý hàng và nghĩa vụ tài chính.** Chỉ nhập lại hàng sẵn bán khi đủ điều kiện; hàng chờ quyết định phải được tách khỏi tồn khả dụng. Xử lý hoàn tiền hoặc phương án khác theo quyết định riêng.

Đổi hàng có thể bao gồm một luồng trả và một luồng giao hàng thay thế liên kết với nhau. Không coi việc xuất hàng thay thế là bằng chứng đã thu hồi hàng cũ, và không coi khách trả hàng là đồng ý nhận hàng thay thế nếu chưa có thỏa thuận.

### 4.2. Luồng chuyển hoàn do giao thất bại

1. **Ghi nhận lần giao.** Lưu đúng kết quả, lý do, thời điểm thực hiện và bằng chứng theo quy trình. “Không liên lạc được”, “địa chỉ chưa xác minh” và “từ chối nhận” không phải cùng một lý do.
2. **Quyết định bước tiếp.** Có thể giao lại, chờ người gửi bổ sung thông tin hoặc chuyển hoàn. Lưu người/quy tắc cho phép và lý do không tiếp tục giao.
3. **Khóa kế hoạch mâu thuẫn.** Khi chuyển hoàn được duyệt, hủy hoặc chặn nhiệm vụ giao tiếp chưa thực hiện theo quy tắc. Nếu kiện đã lên tuyến giao mới, chuyển sang xử lý ngoại lệ thay vì cho hai luồng cùng sở hữu.
4. **Bàn giao chiều hoàn.** Xác nhận kiện do ai giữ, vị trí nào, mã vận đơn nào; tạo vận đơn ngược hoặc chặng hoàn theo thiết kế, luôn giữ liên kết với vận đơn đi.
5. **Nhận tại đích hoàn.** Kho nhận theo bảng kê, xác nhận mã kiện, số lượng và tình trạng. Thiếu kiện hoặc sai đích thì chưa đóng hoàn cho kiện đó.
6. **Đối soát tiền và trách nhiệm.** Kiểm khoản đã thu nếu có, phí vận chuyển/hoàn theo hợp đồng và ngoại lệ mất, thiếu, hư hỏng. Kết quả giao thất bại không tự chứng minh nhân viên không giữ tiền.

Điểm nhận hoàn có thể là kho người gửi hoặc kho được ủy quyền khác, không nhất thiết là nơi xuất phát vật lý đầu tiên. Cần có danh mục đích hoàn hợp lệ, kiểm tra phạm vi được phép và người nhận bàn giao.

### 4.3. Ai xác nhận việc gì?

| Vai trò | Xác nhận/chịu trách nhiệm trong phạm vi bài | Không được tự suy ra |
|---|---|---|
| Chăm sóc khách hàng/bên duyệt chính sách | Tính hợp lệ yêu cầu trả, kết quả trao đổi và quyết định theo quyền được giao | Không xác nhận hàng đã về kho chỉ từ cuộc gọi |
| Nhân viên giao/lấy lại | Kết quả thực hiện, số lượng bàn giao, tiền thực thu, bằng chứng | Không tự duyệt hoàn tiền hay nhập lại hàng sẵn bán |
| Điều phối | Quyết định tuyến tiếp theo, phân công và kiểm soát xung đột nhiệm vụ | Không sửa POD để làm khớp một kế hoạch mới |
| Kho tiếp nhận/kiểm nhận | Hàng thực đến, chênh lệch, tình trạng và quyết định kho theo quyền hạn | Không lấy trạng thái “đến kho” thay cho “kiểm đạt” |
| Bộ phận đối soát | Tiền phải thu, đã thu, đã nộp, phải hoàn và đã hoàn dựa trên chứng từ | Không dùng một nhãn giao nhận để tự cân bằng mọi khoản tiền |

Ranh giới vai trò thực tế tùy tổ chức, nhưng yêu cầu hệ thống phải chỉ rõ ai được ghi nhận sự kiện vật lý, ai được duyệt và ai được điều chỉnh. Đổi tên vai trò không được làm mất kiểm soát thẩm quyền.

## 5. Thiết kế trạng thái theo các trục độc lập

Một trạng thái tổng duy nhất khó thể hiện cả hàng, yêu cầu và tiền. Có thể tách các trục như sau:

| Trục | Ví dụ trạng thái minh họa | Ý nghĩa |
|---|---|---|
| Kết quả giao chiều đi, theo phần hàng | `PENDING`, `DELIVERED`, `FAILED_PENDING_DECISION`, `RETURN_TO_ORIGIN_AUTHORIZED` | Phần hàng đã được giao chưa và xử lý lần giao ra sao |
| Hồ sơ trả sau giao | `REQUESTED`, `APPROVED`, `REJECTED`, `EXPIRED`, `CLOSED` | Quyền trả và vòng đời yêu cầu |
| Di chuyển chiều ngược | `PLANNED`, `PICKED_UP`, `IN_TRANSIT`, `ARRIVED`, `RECEIVED_WITH_VARIANCE`, `RECEIVED_CONFIRMED` | Vị trí và bàn giao hàng vật lý |
| Kiểm nhận/xử lý kho | `AWAITING_INSPECTION`, `ACCEPTED`, `DISPUTED`, `DISPOSITION_COMPLETED` | Hàng có khớp yêu cầu và được xử lý thế nào |
| Tiền thu hộ/hoàn tiền | Các số dư và trạng thái riêng theo từng nghĩa vụ | Ai đang giữ tiền, còn thiếu gì, khoản hoàn đã thực hiện chưa |

Không phải triển khai đúng các tên tiếng Anh trên. Điều bắt buộc là định nghĩa rõ trạng thái ở cấp đối tượng nào, ai được thay đổi, bằng chứng đầu vào và tác động đến tác vụ tiếp theo.

### 5.1. Quy tắc chuyển trạng thái mẫu

| Sự kiện | Tiền điều kiện | Kết quả hợp lệ | Khi không đủ điều kiện |
|---|---|---|---|
| `DELIVERY_CONFIRMED` | Xác định phần hàng, lần giao và POD đạt chính sách | Ghi lượng đã giao và bằng chứng; mở nghĩa vụ thu/đối soát tương ứng | Chờ xác minh, không gán thành công chỉ để đóng tuyến |
| `RETURN_REQUEST_APPROVED` | Lượng yêu cầu thuộc lượng đã giao còn có thể trả; người duyệt có quyền | Mở quyền lấy lại đúng lượng và hạn được duyệt | Từ chối hoặc yêu cầu bổ sung; không tạo lấy lại ngoài phạm vi |
| `DELIVERY_ATTEMPT_FAILED` | Có lần giao và lý do/bằng chứng phù hợp | Đánh dấu kết quả lần giao, chờ quyết định tiếp | Không tự biến thành `RTO_RECEIVED` |
| `RTO_AUTHORIZED` | Lượng hàng chưa giao thành công, không có kết quả giao mâu thuẫn chưa giải quyết, quyết định hợp lệ | Mở luồng chuyển hoàn, xử lý nhiệm vụ giao còn treo | Giữ ngoại lệ; không để đồng thời giao và hoàn cùng lượng hàng |
| `REVERSE_PICKUP_CONFIRMED` | Có lệnh trả hợp lệ, khớp mặt hàng/số lượng; có bàn giao | Ghi hàng đã lấy lại và bên đang giữ | Lập chênh lệch nếu hàng khác hoặc vượt lượng; không sửa yêu cầu để che lệch |
| `REVERSE_RECEIPT_CONFIRMED` | Đúng đích nhận, đối chiếu bảng kê và hàng thực tế | Ghi thực nhận, chênh lệch và bên nhận giữ | Giữ mở phần thiếu hoặc sai đích |
| `REFUND_AUTHORIZED` | Chính sách áp dụng, đối chiếu khoản đã thanh toán và kết quả xử lý; có người duyệt | Tạo nghĩa vụ hoàn có mã riêng, chưa coi là đã trả tiền | Không suy từ một scan kho; chặn trùng và chặn vượt quyền |

Một số đơn vị hoàn tiền sớm trước kiểm nhận kho. Nếu có chính sách đó, phải mô tả riêng điều kiện, hạn mức, thẩm quyền và cách xử lý khi hàng về không khớp. Ví dụ xuyên suốt dưới đây sử dụng chính sách chỉ duyệt hoàn sau khi kiểm nhận đạt; đây là lựa chọn của tình huống, không phải quy tắc áp dụng cho mọi mô hình.

### 5.2. Tách “hoàn vận chuyển” khỏi “đóng hồ sơ”

Có thể kết thúc một chặng vận chuyển khi bên nhận hợp lệ đã ký nhận đủ kiện, trong khi hồ sơ trả vẫn chờ kiểm hàng hoặc chờ hoàn tiền. Giao diện cần nói đúng: “đã bàn giao kho hoàn”, “chờ kiểm nhận”, “chờ đối soát” thay vì chỉ ghi “hoàn tất”.

Nếu phần mềm cho đóng tác vụ logistics khi còn tranh chấp tài chính, phải giữ hồ sơ đối soát liên kết, người phụ trách và số dư chưa xử lý. Không xóa nghĩa vụ chỉ vì bộ phận vận chuyển đã xong việc.

## 6. Dữ liệu và bằng chứng phải theo được từng lần bàn giao

### 6.1. Nhóm dữ liệu tối thiểu

- **Liên kết nguồn:** mã đơn, dòng hàng, lượng/đơn vị tính, mã kiện gốc, vận đơn đi, lần giao liên quan và tham chiếu POD nếu đã giao.
- **Phân loại chiều ngược:** loại luồng, lý do, mã hồ sơ trả hoặc quyết định chuyển hoàn; phiên bản chính sách và người/quy tắc phê duyệt.
- **Phạm vi được phép:** lượng được duyệt, lượng đang xử lý ở hồ sơ khác, lượng đã lấy/nhận và lượng còn lại; thời hạn nếu áp dụng.
- **Vận chuyển ngược:** mã kiện ngược/chặng ngược, liên kết kiện cha khi đóng lại, nơi nhận hợp lệ và các bảng kê bàn giao.
- **Sự kiện quét:** định danh sự kiện, hành động nghiệp vụ, đối tượng, vị trí, bên giao/nhận, thời điểm thực hiện và thời điểm hệ thống tiếp nhận.
- **Bằng chứng:** mã chứng từ/bản ghi tham chiếu, ai tạo, khi nào tạo, liên hệ với dòng hàng và lần bàn giao; lưu lịch sử điều chỉnh theo quyền.
- **Tài chính:** khoản phải thu và thực thu, chứng từ nộp COD, tiền tệ, khoản chênh lệch, nghĩa vụ hoàn tiền và chứng từ hoàn. Không lưu tiền dưới dạng ghi chú tự do nếu cần đối soát tự động.

Chỉ thu thập thông tin cá nhân cần thiết cho xác nhận và xử lý yêu cầu. Phân quyền xem chứng từ chứa thông tin người nhận; nhật ký kỹ thuật và báo cáo phổ biến nên dùng mã tham chiếu thay vì phát tán ảnh hoặc dữ liệu liên hệ.

### 6.2. Ví dụ một bản ghi nghiệp vụ

```json
{
  "event_id": "EV-RA1-004",
  "event_type": "REVERSE_RECEIPT_CONFIRMED",
  "flow_type": "POST_DELIVERY_RETURN",
  "return_case_id": "RA-271-01",
  "original_order_id": "O-271",
  "original_order_line_id": "LINE-A",
  "original_parcel_id": "P-A",
  "original_waybill_id": "WB-F-A",
  "original_delivery_attempt_id": "ATT-A-01",
  "original_pod_ref": "POD-A-01",
  "reverse_parcel_id": "P-RA1",
  "reverse_waybill_id": "WB-RA1",
  "receipt_line_id": "RCV-RA1-01",
  "received_quantity": 1,
  "unit": "hop",
  "receiving_location_id": "WH-RET-01",
  "handover_ref": "MAN-RA1-02",
  "evidence_ref": "RCPT-RA1-01",
  "occurred_at": "2026-03-13T09:00:00+07:00",
  "received_at": "2026-03-13T09:04:00+07:00",
  "inspection_status": "AWAITING_INSPECTION"
}
```

Bản ghi minh họa chỉ xác nhận kho nhận một hộp và đang chờ kiểm. Nó không chứa sự kiện hoàn tiền. `receipt_line_id` giúp nhận ra một dòng nhận bị gửi lặp; mỗi lần nhận thực sự một phần khác phải có dòng nhận riêng. Nếu ghi nhận nhiều lần nhận, cần nói rõ số lượng là phần tăng thêm hay tổng lũy kế để tránh cộng hai lần.

### 6.3. Những điều kiện bảo toàn dữ liệu

Với một dòng hàng đã giao, có thể kiểm soát quyền trả theo nguyên tắc:

```text
Lượng đã được chấp nhận trả
+ Lượng đang được giữ chỗ trong các hồ sơ trả còn hiệu lực
<= Lượng giao thành công đủ điều kiện trả
```

Các tập số lượng phải không chồng lấn. Khi một hồ sơ chuyển từ giữ chỗ sang chấp nhận trả, chuyển lượng giữa hai nhóm thay vì cộng vào cả hai. Khi hủy hoặc hết hạn, chỉ giải phóng phần chưa được thực hiện theo quy tắc xử lý tình huống thực tế.

Với mô hình quản lý theo serial, khóa trên chính đơn vị hàng. Với hàng không có serial, cần kiểm soát đồng thời theo dòng hàng và lượng còn được phép trả. Hai yêu cầu được duyệt gần cùng lúc không được cùng sử dụng một quyền trả còn lại.

Một lượng hàng không được đồng thời coi là “chưa từng giao và đang chuyển hoàn” và “đã giao, đang lấy lại từ khách”. Nếu có bằng chứng muộn làm xuất hiện cả hai, tạo xung đột cần giải quyết, không tự chọn loại luồng theo bản tin đến sau cùng.

## 7. Xử lý quét trùng, cập nhật sai thứ tự và mất kết nối

### 7.1. Quét trùng không tạo thêm hàng hoặc thêm tiền

Cần phân biệt:

- **Gửi lại cùng một sự kiện:** thiết bị gửi lại bản tin chưa nhận xác nhận. Cùng `event_id` phải trả về kết quả đã xử lý, không cộng thêm lượng nhận hoặc tạo khoản hoàn mới.
- **Quét lặp cùng một nghiệp vụ bằng mã sự kiện khác:** người dùng bấm lại hoặc hai thiết bị cùng quét. Cần khóa nghiệp vụ như mã hồ sơ + dòng nhận + kiện + hành động, hoặc nhận diện một bàn giao đã được ghi nhận.
- **Lần bàn giao thật khác:** cùng kiện được nhận tại hai chặng kế tiếp. Không được bỏ nhầm chỉ vì trùng mã kiện; vị trí, chặng, bên giữ và chứng từ khác nhau.

Ngay cả khi có lớp chống trùng scan, khâu tài chính vẫn phải chống trùng theo nghĩa vụ hoàn tiền và mã giao dịch. Một scan đến kho được gửi năm lần không thể tạo năm lệnh hoàn tiền.

### 7.2. Thời điểm xảy ra khác thời điểm đồng bộ

Thiết bị mất mạng có thể ghi “đã lấy lại” lúc 14:00 nhưng gửi lên hệ thống sau sự kiện “đã nhận tại điểm gom”. Vì vậy cần giữ cả `occurred_at` và `received_at`, kèm quan hệ chuyến/chặng hoặc bảng kê. Không dùng thứ tự tiếp nhận máy chủ như thứ tự vật lý duy nhất.

Đồng thời không tin tuyệt đối đồng hồ thiết bị. Thời gian bất hợp lý, địa điểm không khớp hoặc bản tin trái với quyền sở hữu hiện tại phải được đánh dấu xác minh. Không đơn giản sắp xếp toàn bộ sự kiện theo giờ do thiết bị khai rồi bỏ qua xung đột.

Nếu nhận sự kiện kho trước sự kiện bàn giao nguồn, hệ thống có thể ghi “đã thấy hàng tại kho, thiếu xác nhận chặng trước”, bảo toàn bằng chứng và chờ bổ sung. Không tự hạ trạng thái về “đang vận chuyển” khi bản tin cũ đến muộn; cũng không giả tạo chứng từ chặng trước cho đủ chuỗi.

### 7.3. Bằng chứng giao thành công đến sau quyết định chuyển hoàn

Ví dụ điều phối đã duyệt RTO do chưa có bản tin giao thành công, nhưng sau đó thiết bị đồng bộ POD cho cùng phần hàng. Đây là xung đột có ảnh hưởng đến cả hàng và tiền:

1. Giữ nguyên hai bản ghi nguồn cùng thời điểm xảy ra/tiếp nhận.
2. Tạm chặn các tác động chưa thực hiện có thể gây hại, như giao lại, lấy lại trùng hoặc hoàn tiền tự động.
3. Xác minh POD, số lượng, người đang giữ kiện và tiền đã thu; kiểm tra quyết định nào được đưa ra trên dữ liệu chưa đủ.
4. Người có quyền xác nhận kết quả thực tế và lập bản ghi hiệu chỉnh, nêu lý do cùng chứng từ tham chiếu.
5. Hủy các nhiệm vụ không còn phù hợp và tính lại bản tổng hợp từ lịch sử đã được hiệu chỉnh, không xóa dấu vết.

Nếu POD hợp lệ xác nhận hàng đã ở khách, không thể tiếp tục giả định kiện vẫn nằm ở bưu cục để chuyển hoàn. Nếu POD bị xác nhận nhập nhầm, phải hiệu chỉnh kết quả giao trước; không mở một hồ sơ trả sau giao chỉ để “bù” cho trạng thái sai.

### 7.4. Thu tiền nhầm trong lần giao không thành công

Không thiết kế bất biến “giao thất bại ⇒ tiền thực thu bằng 0”. Đó có thể là kỳ vọng vận hành, nhưng một sự cố thu nhầm vẫn phải được ghi đúng. Trường hợp khách chưa nhận hàng mà đã bị thu tiền cần:

- Ghi nhận kết quả hàng chưa giao và khoản tiền thực thu thực tế.
- Mở ngoại lệ tài chính, xác định chứng từ và bên đang giữ tiền.
- Xử lý trả lại hoặc phân bổ khoản tiền theo quyết định hợp lệ.
- Không đổi giả kết quả thành giao thành công chỉ để hệ thống cho phép ghi tiền.

Nhờ tách sổ tiền khỏi trạng thái vật lý, ngoại lệ có thể được thấy và xử lý thay vì bị giấu bởi một trạng thái “đẹp”.

## 8. COD, hoàn tiền và phí: ba nghĩa vụ không được trộn

COD là khoản thu hộ theo phạm vi được giao. Trong bài này, cần theo dõi ít nhất:

1. **Phải thu từ người nhận:** được xác định theo lượng thực giao và chính sách được duyệt.
2. **Đã thu thực tế:** theo chứng từ của lần giao hoặc khoản thanh toán liên quan.
3. **Đã nộp/bàn giao cho bên có quyền nhận:** theo bảng kê COD và bằng chứng thanh toán.
4. **Phải hoàn cho khách:** theo yêu cầu trả được chấp nhận và chính sách tiền áp dụng.
5. **Đã hoàn thực tế:** theo giao dịch hoàn đã xác nhận thành công.

Khoản phải thu trên vận đơn ban đầu không tự động bằng khoản đã thu. Tương tự, nghĩa vụ hoàn tiền không đồng nghĩa khách đã nhận được tiền. Cần xử lý riêng các giao dịch chờ, lỗi hoặc chưa có xác nhận cuối cùng.

Phí giao đi, phí giao lại và phí hoàn là nghĩa vụ theo hợp đồng/chính sách, không phải số lượng hàng hay số COD còn thiếu. Nếu được bù trừ, phải có quy tắc và chứng từ rõ ràng. Không tự lấy tiền hoàn cho khách để bù khoản nhân viên nộp thiếu; không tự coi hàng chuyển hoàn là phát sinh khoản hoàn tiền bằng toàn bộ giá trị đơn.

Một bồi hoàn do mất/hư hỏng trong quá trình vận chuyển cũng khác hoàn tiền trả hàng. Bên nhận tiền, cơ sở tính, hồ sơ và trách nhiệm có thể khác nhau, vì vậy cần mã nghĩa vụ riêng dù các hồ sơ có liên kết.

## 9. Sản phẩm mẫu: một đơn, hai nguyên nhân đi ngược

### 9.1. Dữ kiện

Đây là tình huống giả định dùng thống nhất trong bài:

| Thuộc tính | Dữ kiện |
|---|---|
| Đơn hàng | `O-271` |
| Dòng A | Hai hộp đồ gia dụng A, 300.000 đồng/hộp |
| Dòng B | Một hộp phụ kiện B, 400.000 đồng/hộp |
| Đóng gói chiều đi | `P-A`: hai hộp A; `P-B`: một hộp B |
| Vận đơn đi | `WB-F-A` cho `P-A`; `WB-F-B` cho `P-B` |
| Thu tiền | COD; chỉ thu phần được nhận; không có phí, thuế, giảm giá hoặc thanh toán trước trong bài tính |
| Chính sách trả giả định | Cho phép trả một phần đã giao; chỉ duyệt hoàn sau khi kho kiểm nhận đạt |
| Đích nhận chiều ngược | `WH-RET-01`, có thẩm quyền nhận cả hai loại luồng |

Ngày 10/03/2026:

- `ATT-A-01`: giao thành công đủ hai hộp A, POD `POD-A-01` hợp lệ; nhân viên thu 600.000 đồng.
- `ATT-B-01`: khách từ chối hộp B, không nhận hàng và không nộp tiền cho B. Nhân viên giữ `P-B` theo chuỗi bàn giao.
- Điều phối duyệt chuyển hoàn `P-B` trong hồ sơ `RT-271-B`; tạo vận đơn ngược `WB-RB`. Không bố trí lần giao B tiếp theo.

Ngày 11/03/2026:

- Khách đề nghị trả một hộp A. Bên có thẩm quyền duyệt hồ sơ `RA-271-01` cho đúng một hộp A, hạn lấy lại tới hết 13/03/2026.
- Bảng kê COD xác nhận nghĩa vụ phải nộp từ lần giao A là 600.000 đồng, nhưng khoản nộp được xác minh mới có 590.000 đồng. Chênh lệch 10.000 đồng đang chờ xử lý; không có quyết định bù trừ.

Ngày 12–13/03/2026:

- Đơn vị vận chuyển nhận lại một hộp A từ khách, đóng trong `P-RA1`, theo `WB-RA1`.
- Kho `WH-RET-01` nhận đúng một hộp A trong `P-RA1` và đúng một hộp B trong `P-B` từ luồng chuyển hoàn.
- Kiểm nhận xác nhận hộp A đáp ứng điều kiện trả; hộp B khớp hồ sơ chuyển hoàn, không chênh lệch hàng.
- Đến thời điểm chốt dữ liệu, nghĩa vụ hoàn 300.000 đồng cho A đã được duyệt nhưng chưa có giao dịch hoàn thành công.

### 9.2. Phân loại đúng và các liên kết cần có

| Phần hàng | Đã giao thành công? | Loại luồng ngược | Hồ sơ/bằng chứng trọng tâm |
|---|---|---|---|
| Một hộp A được khách trả | Có, thuộc hai hộp đã giao | Trả sau giao thành công | `RA-271-01` → `POD-A-01` → dòng A; `P-RA1`/`WB-RA1`; chứng từ nhận và kiểm |
| Một hộp B bị từ chối | Chưa | Chuyển hoàn do giao thất bại | `RT-271-B` → `ATT-B-01` → `P-B`/`WB-F-B`; quyết định hoàn và `WB-RB` |
| Một hộp A khách vẫn giữ | Có | Không có luồng ngược | Giữ tham chiếu `POD-A-01`; không đưa vào số lượng lấy lại |

Hai kiện cùng tới một kho không khiến B trở thành trả sau giao. Một đơn có phát sinh RMA cũng không khiến mọi phần chưa giao của đơn trở thành RMA.

### 9.3. Kiểm tra số lượng và tiền

**Số lượng hàng:**

- Đặt mua: ba hộp.
- Giao thành công ban đầu: hai hộp A.
- Chưa giao thành công và chuyển hoàn: một hộp B.
- Trả sau giao đã được kiểm nhận: một hộp A.
- Khách đang giữ tại thời điểm chốt: một hộp A.

Phép đối chiếu vật lý tại thời điểm chốt, với dữ kiện không có mất/thiếu:

```text
3 hộp ban đầu
= 1 hộp khách đang giữ
+ 1 hộp A đã nhận về theo trả sau giao
+ 1 hộp B đã nhận về theo chuyển hoàn
```

**Tiền:**

```text
Giá trị hàng đặt ban đầu = 2 × 300.000 + 400.000 = 1.000.000 đồng
COD phải thu của phần được nhận = 2 × 300.000 = 600.000 đồng
COD thực thu = 600.000 đồng
COD đã nộp được xác minh = 590.000 đồng
COD còn phải giải trình/nộp bổ sung = 10.000 đồng
Nghĩa vụ hoàn tiền được duyệt = 1 × 300.000 = 300.000 đồng
Đã hoàn thành công tại thời điểm chốt = 0 đồng
Còn phải hoàn cho khách = 300.000 đồng
```

Giá trị hàng khách còn giữ là 300.000 đồng, nhưng điều đó không làm COD thực thu lịch sử giảm từ 600.000 xuống 300.000. Chỉ khi hoàn tiền được thực hiện mới ghi nhận dòng tiền trả lại riêng. Khoản chuyển hoàn B không tạo thêm nghĩa vụ hoàn 400.000 đồng vì dữ kiện cho biết chưa thu tiền B và không có thanh toán trước.

Chênh lệch COD 10.000 đồng không làm nghĩa vụ hoàn A giảm còn 290.000 đồng. Nếu giao diện chỉ hiện “còn thiếu 310.000 đồng” thì đã trộn hai đối tượng công nợ khác nhau. Cần hiện rõ một khoản COD phải giải trình và một khoản phải hoàn khách, cùng bên chịu trách nhiệm của từng khoản.

### 9.4. Báo cáo nào mới trả lời đúng câu hỏi?

- “Hàng đã được khách nhận ban đầu?”: hai hộp A, giá trị 600.000 đồng trong tình huống.
- “Hàng quay về vì không giao thành công?”: một hộp B, không tính hộp A trả sau giao vào chỉ số này.
- “Hàng trả sau giao đã kiểm nhận?”: một hộp A, không tính B.
- “Khách còn giữ bao nhiêu?”: một hộp A.
- “Đã hoàn tiền xong chưa?”: chưa; có nghĩa vụ 300.000 đồng đang chờ thực hiện.
- “Đã đối soát COD xong chưa?”: chưa; còn chênh lệch 10.000 đồng.

Nếu báo cáo tỷ lệ, phải nêu mẫu số là đơn, kiện hay đơn vị hàng và kỳ ghi nhận. Tỷ lệ trả sau giao theo lượng đã giao không dùng mẫu số là toàn bộ lần giao; tỷ lệ thất bại của lần giao cũng không đồng nghĩa tỷ lệ đơn bị chuyển hoàn. Trong ví dụ, không thể dùng riêng nhãn cấp đơn để suy ra tỷ lệ của hai luồng.

### 9.5. Bộ quy tắc đầu ra và lý do thiết kế

Bộ đặc tả của tình huống gồm bảng liên kết ở mục 9.2, bảng số lượng/tiền ở mục 9.3 và các tiêu chí Cho trước–Khi–Thì ở mục 10. Bảng dưới chốt tác động đầu-cuối; việc tiền còn mở phải được chuyển đến đúng người phụ trách, không bị đóng theo chặng xe.

| Quy tắc | Căn cứ được kiểm | Kết quả phải lưu và đầu việc tiếp theo |
|---|---|---|
| A trả một hộp | POD giao hai hộp, duyệt trả một hộp, lấy lại và kiểm đạt một hộp | Giữ lịch sử giao hai; ghi một hộp trả sau giao và một hộp khách giữ; bộ phận hoàn tiền thực hiện nghĩa vụ 300.000 đồng đang mở |
| B bị từ chối | Lần giao thất bại, quyết định hoàn, bảng kê nhận và kiểm khớp một hộp B | Ghi RTO nhận đủ một hộp; không tạo hoàn khách cho B vì chưa thu tiền; lưu kết quả xử lý kho theo thẩm quyền |
| Đối soát COD | Phiếu thu 600.000 đồng và bảng kê nộp xác minh 590.000 đồng | Mở chênh lệch 10.000 đồng cho bộ phận đối soát; không trừ vào khoản hoàn A |
| Gửi lặp hoặc thiếu bằng chứng | Mã sự kiện, dòng nhận, chặng, thời điểm xảy ra/đồng bộ và chứng từ gốc | Tác động một lần cho cùng nghiệp vụ; giữ ngoại lệ nếu thiếu/mâu thuẫn, không tự hoàn tiền hoặc tạo chứng từ bù |

Ba lựa chọn thiết kế quan trọng:

1. **Phân loại ở dòng hàng/số lượng:** Một đơn có cả hai luồng; cấp đơn chỉ tổng hợp nên không thể quyết định quyền trả của từng hộp.
2. **Tách nhận kho, kiểm nhận và tài chính:** Nhận vật lý không chứng minh đúng hàng hay đã chuyển tiền; tách mốc cho phép kho hoàn thành bàn giao mà không che khoản hoàn đang chờ.
3. **Bảo toàn lịch sử và liên kết chứng từ:** Trả một hộp không phủ nhận hai hộp từng được giao; liên kết POD–RMA–kiện ngược–dòng nhận giúp truy trách nhiệm và chặn hoàn trùng.

**Nhánh biên:** Nếu kho nhận nhầm hàng thay cho hộp A, vẫn ghi thực nhận và sai lệch nhưng chưa xác nhận kiểm đạt/duyệt hoàn theo chính sách của tình huống. Nếu khoản hoàn đã được duyệt nhưng giao dịch báo lỗi, giữ nghĩa vụ còn mở, đối chiếu kết quả giao dịch trước khi thử lại; không tạo một nghĩa vụ mới chỉ vì người dùng bấm lại.

## 10. Tiêu chí nghiệm thu có thể kiểm chứng

Các tiêu chí dưới đây kiểm tra tác động vận hành, không chỉ kiểm tra giao diện có nút “Hoàn”. Mỗi ca phải đối chiếu cả lịch sử sự kiện, lượng hàng, tác vụ đang mở và sổ tiền liên quan.

### 10.1. Trả một phần sau giao thành công

**Cho trước:** `POD-A-01` xác nhận hai hộp A, quyền trả còn hai hộp; hồ sơ `RA-271-01` được duyệt một hộp.

**Khi:** nhân viên xác nhận lấy lại và kho xác nhận nhận đúng một hộp A.

**Thì:**

- Hồ sơ nhận đúng một hộp, còn một hộp A ở khách theo dữ liệu đã biết.
- Lịch sử giao hai hộp A không bị xóa hoặc đổi giả thành giao thất bại.
- Luồng ngược tham chiếu đúng RMA, dòng hàng và POD.
- Trước kiểm nhận, không tự ghi “đã hoàn tiền”. Sau kiểm nhận đạt và phê duyệt tài chính, chỉ tạo một nghĩa vụ hoàn 300.000 đồng theo chính sách tình huống.

### 10.2. Thất bại không đồng nghĩa được chuyển hoàn

**Cho trước:** `ATT-B-01` thất bại và chưa có quyết định tiếp theo.

**Khi:** hệ thống nhận sự kiện thất bại.

**Thì:** lần giao được ghi nhận đúng lý do; chưa tự đóng đơn, chưa xác nhận kho đã nhận hoàn và chưa tạo nghĩa vụ hoàn 400.000 đồng. Tác vụ chuyển hoàn chỉ mở khi có quyết định/quy tắc được ủy quyền, đồng thời kiểm soát nhiệm vụ giao tiếp.

### 10.3. Gửi trùng xác nhận nhận hàng

**Cho trước:** `EV-RA1-004` đã ghi nhận một hộp theo `RCV-RA1-01`.

**Khi:** bản tin được gửi lại cùng `event_id`, hoặc người dùng gửi mã sự kiện khác cho cùng dòng nhận đã hoàn tất.

**Thì:** tổng lượng nhận vẫn là một hộp, bảng kê không phát sinh hai dòng vật lý cho một lần nhận và không có nghĩa vụ hoàn tiền thứ hai. Nhật ký phản ánh bản tin lặp hoặc cảnh báo phù hợp; không bỏ nhầm một lần bàn giao hợp lệ khác chặng.

### 10.4. Hai hồ sơ tranh cùng quyền trả

**Cho trước:** sau các hồ sơ trước, dòng A chỉ còn quyền trả một hộp.

**Khi:** hai yêu cầu mỗi yêu cầu một hộp được duyệt gần đồng thời.

**Thì:** tối đa một hộp được giữ chỗ trong tổng các yêu cầu còn hiệu lực. Yêu cầu còn lại không được âm thầm phê duyệt vượt lượng. Người vận hành thấy rõ lý do và hồ sơ đã sử dụng quyền trả.

### 10.5. Sự kiện chiều ngược đến sai thứ tự

**Cho trước:** sự kiện lấy lại đang lưu ngoại tuyến; hệ thống nhận sự kiện kho trước.

**Khi:** hai bản tin lần lượt được tiếp nhận theo thứ tự ngược với diễn biến vật lý.

**Thì:** giữ cả hai mốc thời gian, cho biết thiếu xác nhận chặng trước trong thời gian chờ và liên kết lại khi đủ bằng chứng. Không cộng thêm hàng, không hạ trạng thái từ đã nhận về đang vận chuyển và không bỏ cảnh báo nếu các bằng chứng thực tế mâu thuẫn.

### 10.6. POD đến muộn xung đột với RTO

**Cho trước:** cùng một lượng hàng có quyết định RTO và sau đó xuất hiện POD do thiết bị đồng bộ muộn.

**Khi:** hệ thống phát hiện xung đột.

**Thì:** giữ hai bằng chứng, mở hồ sơ xác minh và chặn tác vụ mâu thuẫn chưa thực hiện. Không tự chọn RMA/RTO theo bản tin đến cuối, không xóa POD và không tự hoàn tiền. Kết quả xác minh có người duyệt, lý do và bản ghi điều chỉnh.

### 10.7. Lệch COD không được che bằng tiền hoàn

**Cho trước:** thực thu 600.000 đồng, đã nộp 590.000 đồng, phải hoàn khách 300.000 đồng như tình huống.

**Khi:** chạy đối soát và tạo yêu cầu hoàn đã được duyệt.

**Thì:** hiển thị riêng chênh lệch COD 10.000 đồng và nghĩa vụ hoàn 300.000 đồng; không tự giảm hoàn còn 290.000 đồng, không đổi thực thu lịch sử và không đóng đối soát COD chỉ vì RMA đã kiểm xong.

### 10.8. Sai hàng hoặc thiếu lượng khi kho nhận

**Cho trước:** hồ sơ duyệt một hộp A, nhưng kho nhận hàng khác hoặc không đủ lượng trên bảng kê.

**Khi:** thực hiện kiểm nhận.

**Thì:** ghi thực nhận và sai lệch có chứng từ, giữ phần chờ xử lý ngoài tồn sẵn bán; không sửa mặt hàng trong hồ sơ gốc để làm khớp thực nhận và không tự duyệt hoàn theo số lượng yêu cầu. Quyết định tiếp theo theo đúng quyền hạn, có lịch sử.

## 11. Những câu hỏi cần chốt với vận hành

Khi đặc tả hai luồng cho một doanh nghiệp, cần có câu trả lời cụ thể cho các điểm sau:

- Bằng chứng nào xác nhận giao thành công, ở cấp kiện hay cấp dòng hàng? Ai được kết luận khi chứng từ mâu thuẫn?
- Đơn vị có cho giao một phần, mở kiện, thu tiền một phần hoặc từ chối một phần không? Phần còn lại được đóng và quản lý mã như thế nào?
- Ai được duyệt trả sau giao, ai được duyệt chuyển hoàn? Quy tắc tự động nào đã được ủy quyền và theo hợp đồng nào?
- Sau một lần thất bại, khi nào được giao lại, chờ bổ sung hay chuyển hoàn? Hàng quay về bưu cục cuối ca có còn trên kế hoạch giao không?
- Chiều ngược dùng vận đơn mới hay chặng của vận đơn cũ? Dù chọn cách nào, liên kết tới hàng, lần giao và quyết định gốc được giữ ra sao?
- Kho nào được nhận từng loại luồng? Nhận kiện, kiểm hàng và đưa vào tồn khả dụng là ba mốc nào, do ai xác nhận?
- Khi nhận sai hàng, thiếu hàng hoặc mất bằng chứng, ai giữ hàng, ai xác minh và ai có quyền hiệu chỉnh?
- COD phân bổ theo phần thực giao thế nào? Ai đối chiếu khoản thực thu, khoản đã nộp và khoản phải hoàn? Có bù trừ được phép hay không?
- Khi mất mạng hoặc quét trùng, nghiệp vụ nào được ghi ngoại tuyến, tác động nào phải chờ xác minh và người vận hành nhìn thấy cảnh báo ở đâu?
- Các báo cáo dùng đơn, kiện, lần giao hay số lượng hàng làm đơn vị? Ngày giao, ngày nhận hoàn hay ngày duyệt trả là mốc ghi nhận của từng chỉ số?

Đầu ra tốt không phải một sơ đồ có nhiều trạng thái nhất. Đó là mô hình cho phép xác định đúng **phần hàng, căn cứ đi ngược, bên đang giữ hàng, bằng chứng bàn giao và nghĩa vụ tiền còn mở**, kể cả khi một đơn chứa đồng thời cả hai loại luồng.


## Lỗi thường gặp và cách sửa

| # | Biểu hiện / cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|---|
| 1 | Mọi kiện về kho đều gắn RMA | Dùng vị trí làm nguyên nhân; B chưa giao bị tính là trả sau giao, làm sai tỷ lệ và quyền hoàn | Sai: “về kho ⇒ RMA”. Đúng: kiểm POD theo phần hàng, lần giao thất bại và quyết định trước khi chọn luồng |
| 2 | Đổi kết quả hai hộp A từ giao thành công thành giao thất bại khi khách trả một hộp | Ghi đè lịch sử để có nhãn dễ nhìn; mất cơ sở COD và mất lượng khách vẫn giữ | Giữ POD hai hộp, thêm RMA một hộp và kiện ngược liên kết dòng A; tổng hợp riêng phần giữ, trả và chưa giao |
| 3 | Một lần không nghe máy tự tạo lệnh hoàn | Đồng nhất kết quả lần giao với quyết định điều phối; hàng có thể bị hoàn trong khi vẫn có nhiệm vụ giao | Ghi thất bại/chờ quyết định; chỉ mở RTO theo người/quy tắc được ủy quyền và kiểm nhiệm vụ giao còn mở |
| 4 | Scan tới cửa kho được coi là kiểm đạt và đã hoàn tiền | Gộp vị trí, chất lượng và tiền vào một trạng thái; hàng sai có thể vào tồn sẵn bán, tiền chưa chuyển bị báo đã xong | Tách nhận vật lý, kiểm nhận và giao dịch hoàn; hàng chờ kiểm không tăng tồn sẵn bán |
| 5 | Mỗi bản tin nhận kho tăng thêm một hộp và một khoản hoàn | Chỉ chống trùng theo mã kiện hoặc không có khóa nghiệp vụ; gửi lại khi mất mạng làm phình số lượng/tiền | Chặn gửi lặp theo event_id, chặn lặp nghiệp vụ theo dòng nhận/chặng; chặn trùng khoản hoàn theo mã nghĩa vụ, không bỏ bàn giao thật khác chặng |
| 6 | Bản tin lấy lại đến muộn kéo trạng thái đã nhận kho về đang vận chuyển | Dùng thời điểm máy chủ nhận làm lịch sử vật lý duy nhất; điều phối tìm nhầm bên giữ hàng | Giữ hai mốc thời gian và bảng kê; bổ sung lịch sử khi hợp lệ, không hạ trạng thái chỉ vì bản tin cũ đến sau |
| 7 | Hoàn cho khách 290.000 đồng vì nhân viên nộp thiếu COD 10.000 đồng | Bù trừ nghĩa vụ khác bên chịu trách nhiệm mà không có quyền; khách bị giảm khoản hoàn đã duyệt | Hiện riêng hoàn khách 300.000 đồng và chênh COD 10.000 đồng; đối soát từng chứng từ, không sửa thực thu lịch sử |
| 8 | Hai màn hình cùng duyệt trả vượt số lượng đã giao còn đủ điều kiện | Cùng đọc một số dư cũ; lượng giữ chỗ bị dùng hai lần và có thể lấy lại vượt lượng | Kiểm và giữ chỗ trong một quyết định kiểm soát đồng thời; báo lượng còn lại và hồ sơ đã sử dụng quyền trả |

## Bài thực hành

Bốn bài độc lập, tăng dần từ phân loại/đối chiếu đến xử lý sự kiện và thiết kế tổng hợp. Không cộng dữ kiện của bài này sang bài khác; mọi khoản tiền dưới đây bằng đồng, không có phí, thuế, giảm giá hoặc thanh toán trước nếu đề không nêu.

### Bài 1. Lập bảng kết quả hàng và tiền

**Đầu vào:** Đơn O-271 có hai hộp A giá 300.000/hộp trong P-A, một hộp B giá 400.000 trong P-B. ATT-A-01 giao đủ hai A, POD-A-01 hợp lệ, thực thu 600.000, đã nộp xác minh 590.000. ATT-B-01 bị từ chối, chưa thu tiền B; RT-271-B được duyệt chuyển hoàn. RA-271-01 được duyệt trả một A sau giao, lấy lại bằng P-RA1. Kho có thẩm quyền đã nhận và kiểm đạt một A theo RA-271-01, một B theo RT-271-B; không có mất/thiếu hàng. Hoàn khách 300.000 đã được duyệt nhưng chưa có giao dịch thành công; không có quyền bù trừ. Một A còn ở khách; xử lý tồn sau kiểm chưa được đề xác nhận.

**Đầu ra:** Lập bảng có cột phần hàng, kết quả chiều đi, căn cứ đi ngược, hồ sơ, lượng kho nhận, việc hàng còn mở và việc tiền còn mở. Giải thích thêm theo các ý 1.1–1.5:

1.1. Nếu chỉ có nhãn RETURNED ở cấp đơn, ba thông tin quan trọng nào bị mất?

1.2. Vì sao không thể hoàn 1.000.000 chỉ vì cả P-B và P-RA1 đã tới kho?

1.3. Cần kiểm gì trước khi đóng toàn bộ hồ sơ, ngoài trạng thái xe đã dỡ hàng?

1.4. Nếu cùng xác nhận nhận P-RA1 được gửi ba lần, số lượng và khoản hoàn phải đổi thế nào?

1.5. Quy tắc nào chặn hai hồ sơ trả cùng dùng một quyền trả còn lại?

### Bài 2. Nhật ký quét trùng và sai thứ tự

**Đầu vào:** RA-22 cho phép trả một hộp C đã giao; P-R22 là kiện ngược, RCV-22 là dòng nhận duy nhất. Lấy lại từ khách có chứng từ hợp lệ lúc 09:00 bằng EV-P22, nhưng thiết bị mất mạng nên máy chủ nhận lúc 11:00. Kho nhận đúng hộp lúc 10:30 bằng EV-W22, máy chủ nhận 10:31. EV-W22 được gửi lại nguyên mã lúc 10:32. Lúc 10:33 một thiết bị gửi EV-W23 cho cùng dòng RCV-22, cùng kiện, hành động, chặng và chứng từ nhận; không có bàn giao vật lý mới. Tất cả thời điểm cùng ngày, cùng múi giờ và được chứng từ xác nhận. Chính sách chỉ cho hoàn sau kiểm đạt và phê duyệt; chưa có kết quả kiểm.

**Đầu ra:** Lập bảng theo thứ tự máy chủ nhận bốn bản tin, ghi tác động số lượng, cảnh báo và bên giữ hàng. Chốt lượng nhận cuối, trạng thái kiểm/tiền và hai tiêu chí Cho trước–Khi–Thì: một cho gửi trùng, một cho bản tin lấy lại đến muộn.

### Bài 3. POD ngoại tuyến xung đột RTO

**Đầu vào:** P-33 chứa một hộp D, giá COD 450.000. Máy chủ có ATT-33 thất bại vì “không gặp người nhận”; điều phối duyệt RT-33 lúc 16:00, kiện chưa bàn giao chiều hoàn. Lúc 17:00 thiết bị đồng bộ một khai báo giao thành công có POD-33, occurred_at 15:00 và phiếu thu 450.000; POD chưa được kiểm hợp lệ. Chưa xác định người đang giữ kiện. Chưa có khoản nộp COD được xác nhận, chưa có yêu cầu trả của khách. Mọi thời điểm cùng ngày, cùng múi giờ.

**Đầu ra:** Viết quy tắc tạm giữ/xác minh gồm bằng chứng giữ nguyên, tác vụ phải chặn, vai trò xử lý và số dư tiền phải theo dõi. Nêu hai kết quả có điều kiện: POD hợp lệ hoặc POD nhập nhầm. Không tự chọn một kết quả khi dữ kiện chưa đủ và không dùng RMA làm bản ghi sửa sai.

### Bài 4. Thiết kế giao một phần, tranh quyền trả và lệch COD

**Đầu vào:** O-44 có bốn hộp E giá 200.000/hộp trong P-44, WB-F44. Dịch vụ cho giao một phần. ATT-44/POD-44 xác nhận khách nhận ba hộp, từ chối một; thu 600.000 và nộp xác minh 580.000 theo bảng kê COD-44. Biên bản tách kiện ánh xạ một hộp bị từ chối sang P-R44; RT-44 được duyệt đưa hộp này về kho có thẩm quyền và kho nhận/kiểm khớp. Khách gửi hai yêu cầu RA-44A, RA-44B, mỗi yêu cầu trả hai hộp E thuộc ba hộp đã giao; lúc đầu chưa có quyền trả nào bị dùng. Quy tắc duyệt toàn bộ hoặc từ chối cả yêu cầu, không tự giảm lượng yêu cầu. Hai yêu cầu đến gần đồng thời, chỉ một được duyệt; hồ sơ thắng lấy lại đúng hai E trong kiện ngược riêng, kho nhận và kiểm đạt đủ hai. Hoàn 400.000 được duyệt theo chính sách nhưng chưa có giao dịch thành công. Không có bù trừ; một E còn ở khách.

**Đầu ra:** Lập ít nhất sáu quy tắc/tiêu chí nghiệm thu bao phủ ánh xạ đối tượng, giao một phần, RTO, kiểm soát đồng thời, chống trùng nhận/hoàn và tách tiền. Nêu lượng đã giao, đã RTO, đã trả sau giao, khách giữ; lượng quyền trả còn lại và kết quả yêu cầu thua. Tính riêng chênh lệch COD, khoản phải hoàn và việc còn mở.

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

### Đáp án Bài 1

| Phần hàng | Kết quả chiều đi | Căn cứ đi ngược | Hồ sơ | Kho nhận | Việc hàng còn mở | Việc tiền còn mở |
|---|---|---|---|---|---|---|
| Một A trả | Thuộc hai A đã giao thành công | POD-A-01 và phê duyệt một A | RA-271-01 / P-RA1 | Một A, kiểm đạt | Xác nhận quyết định xử lý tồn trước khi đóng nhánh kho | Hoàn khách 300.000 chưa thực hiện |
| Một B bị từ chối | Chưa giao thành công | ATT-B-01 và quyết định hoàn | RT-271-B / P-B | Một B, kiểm khớp | Xác nhận xử lý kho theo quyết định | Không phát sinh hoàn B vì chưa thu B |
| Một A khách giữ | Đã giao thành công | Không áp dụng | Không có luồng ngược | Không áp dụng | Không có nhiệm vụ lấy lại cho hộp này | Không tạo hoàn cho hộp khách giữ |

Ngoài từng phần hàng, hồ sơ đối soát COD còn mở 600.000 − 590.000 = 10.000, thuộc trách nhiệm giải trình/nộp bổ sung chứ không phải khoản giảm hoàn khách.

1.1. Nhãn cấp đơn làm mất nguyên nhân quay về, phạm vi lượng theo kết quả giao và nghĩa vụ tiền theo từng phần; cũng không phân biệt nhận kiện với kiểm nhận. Cần giữ các trục độc lập để biết phần nào thực sự đã xong.

1.2. Giá trị đặt 1.000.000 không phải tiền đã thu hay quyền hoàn. Khách chỉ trả 600.000, một A còn giữ; quyền hoàn được duyệt chỉ 300.000. B chưa giao/chưa thu nên không có căn cứ hoàn thêm 400.000.

1.3. Kiểm chứng từ nhận/kiểm, quyết định xử lý tồn, giao dịch hoàn thành công và đối soát COD; nếu chỉ đóng tác vụ logistics thì phải có hồ sơ tiền liên kết, người phụ trách và số dư mở. Đề chưa xác nhận xử lý tồn nên không suy ra đã xong chỉ từ kiểm đạt.

1.4. Lượng nhận vẫn một A, nghĩa vụ hoàn vẫn 300.000 chứ không phải ba A/900.000; bản tin gửi lại không phải bàn giao mới.

1.5. Kiểm lượng còn lại và giữ chỗ trong cùng quyết định có kiểm soát đồng thời; tổng lượng đã chấp nhận trả cộng giữ chỗ hợp lệ không vượt lượng giao đủ điều kiện. Chuyển giữ chỗ sang chấp nhận không cộng vào cả hai nhóm vì sẽ trừ quyền trả hai lần.

### Đáp án Bài 2

| Thứ tự tiếp nhận | Tác động lượng nhận | Cảnh báo / trạng thái và bên giữ |
|---|---|---|
| 10:31 EV-W22 | Ghi một hộp theo RCV-22 | Kho đang giữ theo chứng từ nhận; cảnh báo thiếu xác nhận chặng lấy lại |
| 10:32 EV-W22 lặp | Không tăng | Nhận diện gửi lại event_id; giữ nguyên kết quả và nhật ký lặp |
| 10:33 EV-W23 | Không tăng | Cùng dòng nhận, chặng và chứng từ nên là lặp nghiệp vụ dù khác event_id |
| 11:00 EV-P22, thực hiện 09:00 | Không tăng lượng kho nhận | Bổ sung bàn giao khách → người lấy trước bàn giao kho; gỡ cảnh báo thiếu chặng sau khi liên kết hợp lệ, không đổi bên giữ khỏi kho |

Cuối cùng nhận một hộp, chờ kiểm; chưa có căn cứ duyệt hoàn và tuyệt đối chưa có bằng chứng đã hoàn. Lấy lại là mốc bàn giao khác, không phải nhận kho lần hai.

- **Cho trước** RCV-22 đã nhận một hộp; **Khi** nhận lại EV-W22 hoặc EV-W23 cùng nghiệp vụ; **Thì** lượng nhận vẫn một, không thêm khoản hoàn và có dấu vết chống trùng.
- **Cho trước** kho giữ hộp theo EV-W22 và đang thiếu chặng trước; **Khi** EV-P22 đến muộn có chứng từ khớp; **Thì** bổ sung lịch sử 09:00 trước 10:30, giữ trạng thái kho/chờ kiểm và không tạo chứng từ giả. Cách này phân biệt thứ tự đồng bộ với diễn biến thực.

### Đáp án Bài 3

Giữ nguyên ATT-33, RT-33, POD-33, phiếu thu và cả hai mốc thời gian. Mở xung đột cùng một lượng hàng; tạm chặn giao tiếp, bàn giao RTO chưa thực hiện và hoàn tiền tự động. Điều phối xác minh bên giữ kiện; người có quyền kiểm POD/kết quả lần giao, bộ phận đối soát kiểm phiếu thu và tiền đang do ai giữ. Không được xóa bản ghi chỉ vì đến trước hoặc đến sau.

Theo dữ liệu tạm ghi, có khai báo thu 450.000 cần xác minh và chưa có khoản nộp xác nhận; không gán bằng 0 do giao thất bại, cũng chưa kết luận tiền đã nộp. Chưa có quyền hoàn khách được duyệt. Nếu phiếu thu được xác minh đúng và phải nộp đủ thì số còn phải nộp là 450.000; khi chưa xác minh, gắn trạng thái chờ đối soát thay vì công bố số dư đã chốt.

- **POD hợp lệ:** Ghi nhận giao thành công theo thời điểm thực, hủy/chặn RT-33 và nhiệm vụ không còn phù hợp bằng quyết định có dấu vết; xử lý khoản thu/nộp thật. Chưa có yêu cầu trả nên không mở RMA; muốn trả sau này phải có yêu cầu/phê duyệt riêng.
- **POD nhập nhầm:** Người có quyền hiệu chỉnh kèm lý do và bằng chứng, bảo toàn nguồn. Chỉ tiếp tục RTO khi đã xác minh hàng chưa giao và bên đang giữ hợp lệ. Phiếu thu kiểm riêng: nếu thu nhầm thật thì ghi tiền thực thu và mở ngoại lệ xử lý trả lại/phân bổ hợp lệ; nếu phiếu cũng sai thì hiệu chỉnh có chứng từ, không tự xóa tiền theo kết quả POD.

Hai nhánh đều cần xác minh thực tế vì mốc 15:00 trên thiết bị không tự chứng minh POD đúng, còn RT-33 cũng không phủ định một giao hàng có thật.

### Đáp án Bài 4

Một bộ quy tắc nghiệm thu đạt yêu cầu:

1. O-44 liên kết dòng E, P-44, WB-F44 và ATT-44; POD-44 phải chỉ rõ nhận ba/từ chối một. Không dùng chữ ký cấp kiện để tính giao đủ bốn vì đã có kết quả theo lượng.
2. Một hộp từ chối chỉ vào RTO theo RT-44 và P-R44 có biên bản tách; không vào RMA. Nhận/kiểm đủ tại kho kết thúc bàn giao vật lý, không tạo hoàn cho hộp chưa thu tiền.
3. Với ba E đủ quyền trả, hai yêu cầu mỗi yêu cầu hai phải được xét và giữ chỗ có kiểm soát đồng thời: tối đa một yêu cầu được duyệt đủ hai; yêu cầu kia bị từ chối vì còn một, không âm thầm duyệt một. Có thể gửi yêu cầu mới một hộp nếu chính sách cho phép.
4. Kiện ngược của yêu cầu thắng liên kết tới POD-44, dòng E và hồ sơ thắng; nhận/kiểm hai E không xóa lịch sử giao ba. Chỉ hai E được chuyển từ giữ chỗ sang lượng chấp nhận trả, không đếm trong hai nhóm cùng lúc.
5. Gửi lại xác nhận nhận không làm hai thành bốn; giao dịch hoàn phải gắn một mã nghĩa vụ 400.000. Khi gửi lại hoặc giao dịch chưa rõ kết quả, đối chiếu trước khi thử lại để tránh trả hai lần.
6. Sổ COD giữ thực thu 600.000, đã nộp 580.000, chênh lệch 20.000 cần xử lý; sổ hoàn giữ phải hoàn 400.000, đã hoàn 0. Không tự giảm khoản hoàn còn 380.000 hoặc sửa thực thu thành 200.000.

Kết quả lượng: giao thành công ban đầu ba; RTO một; trả sau giao đã kiểm đạt hai; khách giữ một. Bốn ban đầu = một RTO + hai trả sau giao + một khách giữ. Quyền trả còn lại là một nếu các điều kiện chính sách khác vẫn đạt, vì chỉ hai trong ba E đã dùng quyền. Không biết hồ sơ nào thắng nếu đề không quy định thứ tự xét, nhưng bất kỳ kết quả hợp lệ nào cũng chỉ có một hồ sơ hai hộp thắng. Việc tiền mở là chênh COD 20.000 và hoàn 400.000; việc kho cần hoàn thành quyết định xử lý tồn theo quyền, không coi “kiểm đạt” là tự động được bán lại.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao kiện quay lại bưu cục cuối ca chưa đủ để gọi là chuyển hoàn do giao thất bại?
2. RMA, kiện hàng và vận đơn chiều ngược khác nhau ở trách nhiệm quản lý nào?
3. Một ảnh trước cửa và nhãn DELIVERED có luôn đủ để mở quyền trả sau giao không? Vì sao?
4. Khi đã có kiểm nhận đạt, điều gì vẫn ngăn hồ sơ được gọi là “đã hoàn tiền”?
5. Vì sao không thể chống mọi quét trùng chỉ bằng khóa mã kiện?
6. Báo cáo “tỷ lệ trả sau giao” cần chốt mẫu số và kỳ ghi nhận thế nào để không lẫn với tỷ lệ giao thất bại?

<details>
<summary>Đáp án gợi ý cho Câu 1–6</summary>

1. Hàng có thể chỉ quay về điểm giữ để giao lại ngày sau. RTO cần kết quả phần hàng chưa giao được xác minh và quyết định/quy tắc cho phép chuyển hoàn, không chỉ cần tọa độ kho.
2. RMA quản lý quyền trả, lượng và điều kiện; kiện nhận diện hàng vật lý đóng gói; vận đơn quản lý dịch vụ/chặng vận chuyển theo thiết kế. Một hồ sơ có thể có nhiều lần nhận/kiện nên không dùng một mã thay cho cả ba.
3. Không. Bằng chứng phải đạt chính sách dịch vụ và xác định đúng phần hàng đã nhận. Ảnh có thể chỉ ghi vị trí hoặc lần thử giao; thiếu/mâu thuẫn POD phải xác minh trước khi cấp quyền dựa trên giao thành công.
4. Còn cần nghĩa vụ hoàn được duyệt theo chính sách và giao dịch hoàn có xác nhận thành công. Kiểm đạt là bằng chứng về hàng, không phải bằng chứng tiền đã về khách; giao dịch chờ/lỗi phải giữ mở.
5. Cùng kiện có nhiều bàn giao thật ở các chặng khác nhau. Khóa chỉ mã kiện sẽ bỏ cả scan hợp lệ; cần phân biệt event_id và khóa nghiệp vụ có dòng nhận/hành động/chặng/chứng từ phù hợp.
6. Chọn rõ đơn vị là đơn, kiện hay đơn vị hàng, tập đã giao đủ điều kiện và mốc ghi nhận trả; không lấy tổng số lần giao làm mẫu số tùy tiện. Tỷ lệ giao thất bại đo kết quả lần giao, còn RTO đo phần hàng được quyết định chuyển hoàn; các tập và kỳ khác nhau có thể cho kết quả khác.

</details>

## Checklist nghiệm thu

- [ ] Mỗi phần hàng có kết luận đã giao/chưa giao dựa trên POD hoặc kết quả lần giao đã xác minh; thiếu bằng chứng được ghi là chờ xác minh.
- [ ] Đơn, dòng hàng, kiện, vận đơn và lần giao có liên kết riêng; kiện ngược/tách kiện truy được về lượng gốc.
- [ ] Yêu cầu trả và quyết định RTO ghi người/quy tắc có quyền, lượng, điều kiện, đích và hiệu lực áp dụng.
- [ ] Giao/trả một phần không ghi đè kết quả các phần khác; số lượng ban đầu đối chiếu được với bên giữ hiện tại và lượng có ngoại lệ.
- [ ] Tổng lượng chấp nhận trả cộng giữ chỗ không vượt lượng đủ quyền; có ca thử hai yêu cầu đồng thời và cơ chế giải phóng phần chưa thực hiện.
- [ ] Nhận kiện, kiểm nhận, quyết định xử lý tồn và xác nhận hoàn tiền là các mốc riêng; hàng chờ kiểm/tranh chấp chưa vào tồn sẵn bán.
- [ ] Gửi lại cùng event_id và khác event_id cho cùng dòng nhận không tăng hàng/tiền; bàn giao thật khác chặng vẫn được ghi.
- [ ] Sự kiện ngoại tuyến giữ occurred_at và received_at; bản tin cũ không hạ trạng thái hoặc tự tạo chứng từ thiếu.
- [ ] POD đến muộn xung đột RTO mở xác minh và chặn tác vụ mâu thuẫn; hiệu chỉnh lưu người duyệt, lý do, bằng chứng, không xóa lịch sử.
- [ ] Đối soát so riêng tiền phải thu, thực thu, đã nộp, chênh lệch và nghĩa vụ/đã hoàn; không tự bù trừ tiền hoàn với COD thiếu.
- [ ] Đóng chặng logistics không xóa việc tiền; mỗi việc mở có hồ sơ liên kết, số dư và người phụ trách, chứng từ nhạy cảm chỉ người cần thiết được xem.
- [ ] Ca nghiệm thu bao gồm sai/thiếu hàng, giao thất bại nhưng có thu nhầm, quét trùng, mất mạng và thử lại hoàn tiền chưa rõ kết quả.

## Tài liệu tham khảo

Các nguồn sau dùng để tra cứu cách doanh nghiệp/chuẩn ngành mô tả quyền trả, luồng hoàn và sự kiện bàn giao; tên trạng thái, chính sách duyệt và số tiền trong bài vẫn là mô hình giả định, không phải quy tắc bắt buộc từ các nguồn.

1. [GS1 — EPCIS](https://www.gs1.org/standards/epcis): Tra cứu mô hình sự kiện truy xuất hàng hóa, địa điểm, thời điểm và bước nghiệp vụ để thiết kế lịch sử nhận/bàn giao chiều ngược có bằng chứng.
2. [GS1 — Global Traceability Standard](https://www.gs1.org/standards/traceability): Tra cứu yêu cầu truy xuất và liên kết dữ liệu qua các bên bàn giao, hỗ trợ xác định lượng hàng và trách nhiệm khi hàng quay về.
3. [Shopify Help Center](https://help.shopify.com/): Tra mục Orders, Returns and exchanges và Refunds để đối chiếu ranh giới giữa yêu cầu trả, nhận hàng và hoàn tiền; không áp dụng mặc định chính sách một nền tảng cho mọi hãng giao nhận.
4. [DHL eCommerce — Customer Service](https://www.dhl.com/): Chọn thị trường/dịch vụ và tra hướng dẫn giao không thành công, nhận lại/hoàn về người gửi; dùng để chốt quy tắc RTO theo đúng dịch vụ thay vì đặt ngưỡng thất bại chung.
