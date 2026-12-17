# Yêu cầu bằng chứng tương ứng với từng lý do giao thất bại

> **Trọng tâm bài học:** Thiết kế bộ bằng chứng đủ hỗ trợ đúng lý do giao thất bại, gắn với từng kiện và từng lần giao thay vì chỉ đếm số ảnh đã nộp. **Nguyên tắc cốt lõi:** Tách kết quả giao, mức hoàn thiện hồ sơ và trách nhiệm giữ hàng/tiền; thiếu hoặc mâu thuẫn bằng chứng phải có luồng xác minh, không được suy diễn hay tạo dữ liệu thay thế.

## Mục tiêu học tập

- Phân biệt giá trị chứng minh của nhật ký liên hệ, quét mã, ảnh hiện trường, xác nhận người nhận và bảng kê COD.
- Lập ma trận lý do – bằng chứng – điều kiện thay thế cho những tình huống giao thất bại cụ thể.
- Thiết kế quy tắc chuyển trạng thái hồ sơ, kết quả từng kiện và người giữ hàng khi bằng chứng chưa đầy đủ.
- Tính kết quả tổng hợp và chênh lệch COD khi giao một phần mà không làm sai lịch sử giao nhận.
- Kiểm chứng tiêu chí nghiệm thu cho quét trùng, mất kết nối, cập nhật sai thứ tự và hạn chế thu thập dữ liệu riêng tư.

## 1. Bằng chứng phải chứng minh đúng điều đang được khai báo

Trong nghiệp vụ giao nhận, một lần giao không thành công có thể dẫn đến giao lại, đổi địa chỉ, giữ tại điểm nhận hoặc hoàn về. Nếu chỉ cho tài xế chọn một lý do mà không quy định bằng chứng tương ứng, hệ thống rất dễ ghi nhận các tình huống khác nhau như cùng một sự kiện: chưa đi giao nhưng báo khách vắng, gọi không được nhưng báo sai địa chỉ, hoặc lệch tiền nhưng báo khách từ chối nhận.

Mục tiêu của phân tích nghiệp vụ không phải là yêu cầu thật nhiều ảnh. Mục tiêu là xác định:

- Mỗi lý do đang khẳng định sự việc nào, ở cấp đơn hàng, kiện hàng hay lần giao.
- Dữ liệu nào đủ hỗ trợ sự việc đó và dữ liệu nào chỉ là dấu hiệu tham khảo.
- Ai được ghi nhận, ai được xác minh và trường hợp nào cần chuyển xử lý ngoại lệ.
- Bằng chứng được kiểm tra trước khi chuyển trạng thái nào, đặc biệt khi mất kết nối hoặc đồng bộ sai thứ tự.
- Hàng, tiền và trách nhiệm đang ở đâu trong thời gian chờ xác minh.

**Phạm vi bài học:** hàng hóa thông thường trong luồng giao nhận hợp lệ. Mã lý do, khoảng cách, số lần gọi và ngưỡng thời gian dưới đây là cấu hình minh họa để phân tích yêu cầu, không phải quy định chung của mọi doanh nghiệp.

### Phân biệt bốn đối tượng trước khi thiết kế

| Đối tượng | Vai trò trong bài toán | Sai lầm cần tránh |
|---|---|---|
| Đơn hàng | Cam kết thương mại, có thể được chia thành nhiều kiện | Một kiện giao thất bại không có nghĩa toàn bộ đơn hàng đều thất bại |
| Kiện hàng | Đơn vị vật lý được quét, giữ và bàn giao | Không dùng ảnh của một kiện để chứng minh tình trạng tất cả các kiện |
| Vận đơn | Hồ sơ vận chuyển liên kết các kiện và thông tin giao nhận theo mô hình của doanh nghiệp | Không mặc định một vận đơn luôn chỉ có một kiện hoặc một lần giao |
| Lần giao | Một lần thực hiện giao theo định danh riêng, có phạm vi kiện, kết quả và bằng chứng | Gọi điện, thử tải ảnh hoặc quét lại cùng một kiện không tự tạo thêm lần giao |

Ví dụ: đơn `DH-731` có vận đơn `VD-731` gồm kiện `K-731A` và `K-731B`. Trong lần giao `LG-731-01`, kiện A đã được nhận, kiện B bị từ chối vì vỏ kiện ướt. Bằng chứng giao hàng của A và bằng chứng từ chối B phải tồn tại độc lập. Trạng thái tổng hợp có thể là “giao một phần” nếu dịch vụ cho phép; không được đổi cả hai kiện thành “giao thất bại”.

## 2. Phân loại thông tin trước khi quy định bằng chứng

### 2.1. Không trộn lý do, bằng chứng và hướng xử lý

Ba thành phần này trả lời ba câu hỏi khác nhau:

| Thành phần | Câu hỏi | Ví dụ |
|---|---|---|
| Lý do kết quả lần giao | Vì sao chưa bàn giao được kiện? | Người nhận không có mặt tại địa chỉ |
| Bằng chứng | Dựa vào đâu để ghi nhận như vậy? | Nhật ký đến điểm giao, kết quả liên hệ, ghi nhận của tài xế |
| Hướng xử lý | Sau đó làm gì? | Chờ xác nhận lịch giao lại |

“Giao lại ngày mai” không chứng minh vì sao lần giao hôm nay thất bại. “Có ảnh” cũng chưa phải lý do. Một bộ lý do tốt cần đủ khác biệt để lựa chọn bằng chứng và hành động tiếp theo, nhưng không biến mọi chi tiết của cuộc gọi thành một mã riêng.

### 2.2. Phân biệt sự kiện liên hệ với sự kiện giao

Một cuộc gọi không được trả lời chỉ chứng minh rằng một lần liên hệ chưa thành công theo nhật ký được ghi nhận. Nó không tự chứng minh:

- Tài xế đã đến địa chỉ.
- Người nhận vắng mặt.
- Địa chỉ không tồn tại.
- Khách từ chối nhận hàng.

Vì vậy cần có `contact_event_id` riêng với `delivery_attempt_id`. Nếu doanh nghiệp cho phép dừng chuyến trước khi đến điểm giao vì khách đã xác nhận hẹn lại, phải quy định rõ đó là “hoãn trước khi đến điểm” hay một loại lần giao được tính riêng. Không để hệ thống tự cộng số lần giao chỉ vì có cuộc gọi.

### 2.3. Đánh giá giá trị chứng minh của từng nguồn

| Nguồn | Có thể hỗ trợ | Không đủ để tự kết luận |
|---|---|---|
| Nhật ký quét mã | Kiện đã được xử lý tại một điểm, bởi tài khoản hoặc thiết bị nào | Khách đã có mặt, đã từ chối hay đã nhận kiện |
| Vị trí và thời gian thiết bị | Thiết bị được ghi nhận gần điểm giao vào một thời điểm | Tài xế đã gặp đúng người hoặc đã cố gắng bàn giao |
| Nhật ký cuộc gọi của hệ thống | Số liên hệ theo hồ sơ, thời điểm, trạng thái kết nối | Nội dung khách nói hoặc ý định từ chối |
| Ảnh hiện trường | Tình trạng nhìn thấy tại thời điểm chụp | Nguyên nhân hư hỏng, lỗi thuộc về bên nào hoặc người nhận thực sự vắng mặt |
| Xác nhận qua kênh được chấp nhận | Ý kiến hoặc yêu cầu được gắn với người có quyền phản hồi | Tình trạng vật lý của tất cả kiện trong vận đơn |
| Ghi chú tài xế | Diễn biến và bối cảnh cần giải thích | Bằng chứng độc lập cho mọi khẳng định của chính người khai báo |
| Biên bản, bảng kê bàn giao hoặc COD | Phạm vi kiện, tiền và trách nhiệm tại mốc bàn giao | Tự thay thế được bằng chứng của lần giao tại địa chỉ người nhận |

Tính hợp lệ cần xem cả mối liên kết, thời điểm và mâu thuẫn giữa các nguồn. Không nên thiết kế một quy tắc kiểu “đủ ba tệp là đạt” mà không kiểm tra chúng đang nói về kiện nào và sự kiện nào.

## 3. Ma trận lý do và bằng chứng tương ứng

Ma trận sau là mẫu chính sách nội bộ. Khi áp dụng, BA cần chốt với vận hành từng trường hợp bắt buộc, điều kiện thay thế và người có quyền duyệt. Trường hợp không thể lấy bằng chứng phải có luồng ngoại lệ, không ép tài xế chọn một lý do sai để đóng công việc.

### 3.1. Nhóm liên hệ, người nhận và địa chỉ

| Mã minh họa và lý do | Sự việc phải làm rõ | Bộ bằng chứng theo cấu hình minh họa | Không đủ hoặc không phù hợp | Hướng xử lý tiếp theo |
|---|---|---|---|---|
| `F01` Không liên hệ được | Các lần liên hệ được yêu cầu đã thực hiện nhưng không kết nối được với đầu mối hợp lệ | Nhật ký liên hệ gắn số liên hệ trong hồ sơ, thời điểm, kết quả từng lượt; nếu đã đến điểm giao thì bổ sung sự kiện đến điểm và ghi nhận tại điểm | Một ghi chú “không nghe máy”; cuộc gọi tới số ngoài hồ sơ không có lý do; ảnh cuộc gọi cũ | Xác minh thông tin liên hệ, chờ hướng dẫn hoặc giao lại theo chính sách; không tự suy thành “khách vắng” |
| `F02` Người nhận vắng mặt | Đã đến đúng điểm được phép giao nhưng chưa có người đủ điều kiện nhận | Sự kiện đến điểm kèm thời gian và vị trí hoặc phương án thay thế; kết quả liên hệ tại điểm; ghi chú cách xác định không có người nhận phù hợp | Chỉ có cuộc gọi không trả lời; ảnh ngôi nhà không gắn lần giao; suy từ cửa đóng rằng khách từ chối | Giữ kiện, xác nhận lịch giao lại hoặc điểm nhận hợp lệ |
| `F03` Địa chỉ chưa đủ hoặc không xác định được | Thông tin địa chỉ hiện có không đủ để tiếp cận điểm giao | Bản địa chỉ đã dùng tại lúc thực hiện; phần bị thiếu hoặc mâu thuẫn; nhật ký tìm điểm và liên hệ làm rõ; ghi nhận vị trí liên quan nếu có | Ghi chung “sai địa chỉ”; chỉ dựa vào bản đồ không tìm thấy; tự sửa địa chỉ rồi dùng bản mới để đánh giá lần giao cũ | Yêu cầu bổ sung hoặc xác nhận địa chỉ; giữ lịch sử trước và sau khi sửa |
| `F04` Không được tiếp cận điểm giao | Một rào cản thực tế ngăn tiếp cận người nhận hoặc điểm nhận được phép | Ghi nhận cổng/khu vực và thời điểm; dạng hạn chế tiếp cận; kết quả liên hệ đầu mối; ảnh biển thông báo hoặc nhật ký xác minh nếu an toàn và được phép | Chụp người bảo vệ làm điều kiện bắt buộc; ghi “khách vắng” khi chưa vào được khu vực | Chọn đầu mối, khung giờ hoặc điểm giao được cho phép; không tự để kiện ngoài cổng |
| `F05` Người nhận đề nghị đổi lịch | Có yêu cầu đổi lịch từ đúng người có quyền đề nghị, trong phạm vi dịch vụ | Xác nhận qua kênh doanh nghiệp chấp nhận; thời điểm yêu cầu; người đề nghị; phạm vi kiện; thời gian mong muốn và trạng thái đã/chưa được vận hành xác nhận | Tài xế tự ghi “hẹn lại” không có căn cứ; giờ mong muốn bị trình bày như một lịch đã được cam kết | Xử lý xác nhận lịch, không tự chuyển thành đã giao hoặc tự tăng số lần đến điểm |

Với `F02`, ảnh có thể giúp mô tả lối vào nhưng không chứng minh tuyệt đối sự vắng mặt. Với `F04`, cần ưu tiên an toàn và nội quy điểm giao. Chính sách có thể cho phép xác minh qua điều phối thay vì buộc tài xế chụp ảnh tại nơi bị cấm chụp.

### 3.2. Nhóm từ chối, thu tiền và tình trạng kiện

| Mã minh họa và lý do | Sự việc phải làm rõ | Bộ bằng chứng theo cấu hình minh họa | Không đủ hoặc không phù hợp | Hướng xử lý tiếp theo |
|---|---|---|---|---|
| `F06` Người nhận từ chối nhận | Người có quyền nhận đã bày tỏ việc không nhận phạm vi kiện cụ thể | Kênh xác nhận hoặc bản ghi xác minh được chấp nhận; thời điểm; vai trò người phản hồi; kiện bị từ chối; nội dung lý do theo lời phản hồi | Cuộc gọi nhỡ; thái độ do tài xế suy đoán; ảnh người nhận không đồng ý chụp | Chuyển xử lý từ chối, xác nhận với bên có thẩm quyền; chưa tự mặc định hoàn hàng |
| `F07` Không hoàn tất thu COD theo điều kiện giao | Số phải thu, số đã thu và trở ngại thanh toán tại lần giao | Số COD theo phiên bản phân bổ áp dụng; kết quả giao dịch hoặc xác minh với người nhận; số thực nhận nếu có; trạng thái tiền đã được xác minh hay chưa | Ảnh tiền; ghi “khách không có tiền” trong khi số phải thu trên hệ thống đang tranh chấp; giao dịch chờ bị coi là thất bại dứt điểm | Giữ kiểm soát cả kiện lẫn tiền; đối chiếu thanh toán và xử lý ngoại lệ, không thu lại khi chưa biết giao dịch trước có thành công hay không |
| `F08` Kiện có dấu hiệu hư hỏng, rách hoặc ướt | Tình trạng nhìn thấy ở kiện cụ thể tại mốc phát hiện, và ảnh hưởng đến khả năng bàn giao | Mã kiện; ảnh bao quát và chi tiết vùng bất thường khi được phép; thời gian phát hiện; người đang giữ; tham chiếu bàn giao/quét trước đó; phản hồi người nhận nếu có | Một ảnh không thấy mã liên kết; khẳng định mất hàng bên trong chỉ từ vỏ rách; tự mở kiện để lấy bằng chứng khi không có quy trình cho phép | Cách ly hoặc giữ xử lý theo quy trình; xác minh tình trạng và chuỗi bàn giao, không tự quy trách nhiệm bồi thường |
| `F09` Số lượng hoặc nhận dạng kiện không khớp khi giao | Kiện có mặt khác với phạm vi phải giao | Danh sách kiện được giao nhiệm vụ; mã thực quét; kiện thiếu/thừa/sai; mốc đối chiếu; bằng chứng bàn giao gần nhất | Dùng trạng thái “khách từ chối” để che việc thiếu kiện; sửa danh sách nhiệm vụ sau sự việc mà không lưu vết | Dừng bàn giao phần không đủ điều kiện, điều phối kiểm đếm và truy tìm theo mã kiện |

Đối với `F06`, yêu cầu “khách ký xác nhận từ chối” không phải lúc nào cũng thực hiện được. Nếu khách không hợp tác ký hoặc không muốn chụp ảnh, quy trình phải ghi nhận điều đó và cho phép điều phối xác minh bằng kênh thay thế. Không được tạo chữ ký, câu xác nhận hoặc ảnh giả để đủ hồ sơ.

Đối với `F08`, có hai câu hỏi riêng: **kiện có bất thường không** và **người nhận có từ chối vì bất thường đó không**. Ảnh kiện ướt có thể hỗ trợ câu hỏi thứ nhất nhưng không tự trả lời câu hỏi thứ hai. Nếu người nhận từ chối do kiện ướt, hồ sơ có thể có kết quả “từ chối nhận” kèm tình trạng kiện liên quan; không tạo hai kết quả thất bại và tính hai lần giao.

### 3.3. Nhóm nguyên nhân vận hành

| Tình huống | Bằng chứng và cách ghi nhận phù hợp | Điều không được làm |
|---|---|---|
| Chưa đến điểm do hết ca, phân tuyến quá tải hoặc phương tiện gặp sự cố | Sự kiện gián đoạn tuyến, phạm vi nhiệm vụ bị ảnh hưởng, xác nhận của điều phối khi cần; ghi rõ chưa đến địa chỉ | Đổi thành “khách vắng” để hoàn tất tuyến hoặc tính toàn bộ kiện là đã có lần giao thực tế |
| Điểm nhận đóng cửa ngoài dự kiến | Thời gian đến, giờ mở cửa đã được sử dụng khi lập kế hoạch, ghi nhận tại điểm và kết quả xác minh | Mặc định lỗi người nhận khi kế hoạch giao nằm ngoài giờ nhận đã biết |
| Tuyến bị hạn chế do sự cố tại khu vực | Ghi nhận sự cố chung, phạm vi khu vực và thời gian hiệu lực; các nhiệm vụ liên quan tham chiếu sự kiện đó | Bắt chụp ảnh giống nhau cho mọi kiện hoặc gán ảnh chung như bằng chứng từng người nhận từ chối |
| Ứng dụng không có kết nối | Lưu sự kiện và bằng chứng tại thiết bị, ghi tình trạng chờ đồng bộ; xác định lý do nghiệp vụ riêng | Chọn “không liên hệ được” chỉ vì ứng dụng không gửi được dữ liệu |

Nguyên nhân vận hành cần xuất hiện trong báo cáo chất lượng vận hành, không bị đẩy thành nguyên nhân từ khách hàng. Một sự cố chung có thể liên quan nhiều nhiệm vụ, nhưng phạm vi kiện và trạng thái giữ hàng vẫn phải được xác định riêng.

## 4. Hợp đồng dữ liệu cho hồ sơ giao thất bại

### 4.1. Thông tin nền bắt buộc

Mỗi hồ sơ cần đủ dữ liệu để trả lời “ai, với kiện nào, trong lần nào, khi nào, ở đâu và dựa vào đâu”. Không nhất thiết đưa tất cả vào một biểu mẫu nhập tay.

| Nhóm | Dữ liệu cần quản lý | Ý nghĩa nghiệp vụ |
|---|---|---|
| Định danh | Mã sự kiện, mã lần giao hoặc nhiệm vụ chưa đến điểm, mã vận đơn, danh sách kiện | Ngăn gắn nhầm hồ sơ và đếm sai số lần giao |
| Người và trách nhiệm | Tài khoản thực hiện, vai trò, tuyến, người đang giữ kiện, ca làm việc | Phân biệt người ghi nhận với người đang chịu trách nhiệm vật lý |
| Kết quả | Mã lý do chính, tình tiết bổ sung, kết quả của từng kiện, ghi chú giới hạn | Cho phép một lần giao có kiện thành công và kiện chưa giao |
| Thời gian | Thời điểm phát sinh, thời điểm thiết bị ghi nhận, thời điểm máy chủ nhận, múi giờ và độ tin cậy nếu có | Xử lý mất kết nối và tránh dùng giờ đồng bộ làm giờ đến điểm |
| Điểm giao | Phiên bản địa chỉ áp dụng, điểm được phân công, vị trí ghi nhận và độ chính xác nếu có | Không đánh giá lại sự kiện cũ theo địa chỉ đã sửa sau đó |
| Tham chiếu bằng chứng | Mã tệp hoặc sự kiện, loại, người tạo, lúc tạo, phạm vi kiện, tình trạng tải lên, quyền xem | Đủ liên kết để rà soát mà không đưa dữ liệu nhạy cảm vào mọi màn hình |
| Kiểm tra | Phiên bản chính sách, trạng thái kiểm tra, lỗi thiếu/mâu thuẫn, người duyệt, kết quả ngoại lệ | Giải thích vì sao hồ sơ được chấp nhận tại thời điểm đó |
| Tiền, nếu có | Mã nghĩa vụ COD, số phải thu theo phiên bản phân bổ, số thực thu, tham chiếu giao dịch và đối soát | Không suy tiền thực thu từ trạng thái kiện |

Không phải lý do nào cũng cần ảnh, ghi âm hay tọa độ. Thay vì bắt mọi trường trên giao diện, hệ thống xác định trường bắt buộc theo lý do, loại dịch vụ và tình huống. Các dữ liệu không lấy được phải có mã thiếu, lý do thiếu và cách xử lý ngoại lệ, không dùng giá trị giả.

### 4.2. Ví dụ một sự kiện có phạm vi rõ ràng

```json
{
  "event_id": "EV-731-18",
  "event_type": "delivery_failure_reported",
  "delivery_attempt_id": "LG-731-01",
  "waybill_id": "VD-731",
  "parcel_ids": ["K-731B"],
  "reason_code": "F06",
  "related_condition": "outer_packaging_wet",
  "occurred_at": "2026-04-14T10:18:00+07:00",
  "recorded_at": "2026-04-14T10:18:30+07:00",
  "received_at": "2026-04-14T10:34:00+07:00",
  "actor_id": "NV-GH-17",
  "address_version": 2,
  "evidence_refs": ["PHOTO-731B-02", "CONFIRM-731-09"],
  "evidence_policy_version": "FD-EXAMPLE-1",
  "evidence_review_status": "pending",
  "custody_holder_id": "NV-GH-17"
}
```

Mẫu này không khẳng định mọi nguồn đều do thiết bị tạo: `received_at` là thời điểm máy chủ tiếp nhận; `evidence_review_status` do bước kiểm tra hồ sơ quản lý. Các mã là dữ liệu minh họa, không chứa tên, số điện thoại hoặc ảnh thật.

Kiện `K-731A` cần sự kiện giao thành công và bằng chứng riêng. Không thêm nó vào `parcel_ids` của sự kiện thất bại chỉ vì hai kiện cùng vận đơn.

### 4.3. Bảo toàn và sửa bằng chứng

- Tệp gốc và thông tin nguồn cần được bảo toàn theo chính sách lưu giữ. Có thể dùng dấu kiểm toàn vẹn để phát hiện tệp đã thay đổi; dấu kiểm đó không chứng minh nội dung là sự thật.
- Tệp tải lại phải giữ liên kết với cùng hồ sơ, không tự trở thành bằng chứng của một lần giao mới.
- Thay mã lý do, phạm vi kiện hoặc kết luận phải để lại phiên bản điều chỉnh, người sửa và lý do sửa. Không ghi đè khiến lịch sử cũ biến mất.
- Nếu dùng ảnh từ thư viện thiết bị thay vì chụp tại chỗ, phải ghi rõ nguồn và áp dụng mức xác minh phù hợp. Không tự coi thời điểm tải lên là thời điểm chụp.
- Cờ “không thể lấy bằng chứng” cần khác với “không có yêu cầu bằng chứng”. Trường hợp thứ nhất còn nghĩa vụ xử lý ngoại lệ.

## 5. Quy tắc xác minh và chuyển trạng thái

### 5.1. Tách ít nhất ba trục trạng thái

Một trường `status` duy nhất khó thể hiện đúng cả hồ sơ và dòng hàng. Nên mô hình hóa riêng:

1. **Kết quả thực hiện:** chưa đến điểm, đang thực hiện, đã bàn giao, chưa bàn giao hoặc giao một phần ở cấp tổng hợp.
2. **Tình trạng hồ sơ bằng chứng:** chờ tải lên, chờ kiểm tra, hợp lệ, cần bổ sung, có mâu thuẫn hoặc ngoại lệ đã được duyệt.
3. **Tình trạng giữ hàng và tiền:** ai đang giữ kiện, đã bàn giao về kho chưa; đã thu, chưa thu, giao dịch chờ xác nhận hay đang chênh lệch COD.

Ví dụ: kiện chưa bàn giao, ảnh đang chờ tải lên, tài xế vẫn giữ kiện. Việc ảnh chưa có trên máy chủ không làm kiện tự trở về kho, cũng không cho phép hệ thống giả định kiện đã được giao. Người điều phối vẫn cần nhìn thấy nhiệm vụ để xử lý ngay, nhưng báo cáo xác nhận lý do phải thể hiện hồ sơ còn chờ.

```mermaid
flowchart TD
    A["Ghi nhận diễn biến và phạm vi kiện"] --> B["Lưu mã sự kiện và nguồn bằng chứng"]
    B --> C{"Đã đồng bộ đủ nguồn cần kiểm tra?"}
    C -->|Chưa| D["Chờ đồng bộ hoặc bổ sung; vẫn theo dõi người giữ kiện"]
    D --> E["Đồng bộ lại cùng mã sự kiện"]
    E --> C
    C -->|Rồi| F{"Đúng đối tượng và hỗ trợ lý do?"}
    F -->|Không hoặc mâu thuẫn| G["Điều phối xác minh và ghi nhận kết luận có thẩm quyền"]
    D -->|Không thể bổ sung| G
    G --> H{"Đủ căn cứ hoặc được duyệt ngoại lệ?"}
    H -->|Chưa| D
    H -->|Rồi| I["Chốt lý do và lưu căn cứ hoặc cờ ngoại lệ"]
    F -->|Có| I
    I --> J["Chọn giao lại, giữ xử lý hoặc đề nghị hoàn theo quyền"]
    J --> K["Bàn giao thực tế và đối soát COD bằng hồ sơ riêng"]
```

Sơ đồ mô tả kiểm tra hồ sơ, không thay thế nhật ký dòng hàng. Bước K chỉ đổi người giữ kiện khi có bàn giao được xác nhận; việc đi đến bước I không có nghĩa kiện đã về kho hoặc tiền đã thu đủ.

### 5.2. Kiểm tra theo từng lớp

| Lớp kiểm tra | Câu hỏi | Cách xử lý khi không đạt |
|---|---|---|
| Đúng đối tượng | Kiện có thuộc nhiệm vụ, vận đơn và lần giao này không? Người ghi nhận có được phân công hoặc được ủy quyền không? | Chặn gắn nhầm; chuyển xác minh nếu có đổi người thực hiện chưa đồng bộ |
| Đủ thành phần | Lý do đã chọn cần những bằng chứng nào theo phiên bản chính sách áp dụng? | Hiện chính xác phần thiếu; cho lưu sự kiện tạm theo quy trình thay vì làm mất dấu hàng |
| Phù hợp ngữ nghĩa | Bằng chứng có thực sự hỗ trợ mã lý do không? | Yêu cầu làm rõ hoặc đề xuất mã đúng để người có quyền xác nhận |
| Hợp lý thời gian, địa điểm | Tệp, cuộc gọi và mốc đến điểm có cùng bối cảnh không? | Gắn cờ để xem xét; không kết tội chỉ từ vị trí sai lệch hoặc đồng hồ thiết bị |
| Không mâu thuẫn | Có bằng chứng giao thành công, giao dịch COD hoặc bàn giao kho trái với khai báo không? | Ngăn tự động chốt; chuyển hàng đợi tranh chấp dữ liệu |
| Đủ quyền chốt | Trường hợp có cần điều phối, giám sát hoặc bộ phận tài chính duyệt không? | Giữ trạng thái chờ xác minh và chỉ rõ người tiếp nhận |

Ngưỡng kỹ thuật cần cấu hình gắn với điều kiện vận hành. Ví dụ, nếu dùng vùng lân cận điểm giao để cảnh báo, phải tính cả độ chính xác vị trí, tòa nhà lớn và điểm giao được phép khác cửa nhà. Không nên biến một bán kính cố định thành tiêu chí duy nhất loại mọi hồ sơ hợp lệ.

### 5.3. Ví dụ quy tắc nghiệp vụ

- `BR-01`: Một kiện trong một lần giao chỉ có một kết quả hiệu lực. Sửa kết quả bằng sự kiện điều chỉnh, không thêm một kết quả song song để cả hai cùng được tính.
- `BR-02`: `F02` chỉ được xác nhận tự động khi có bằng chứng đến điểm theo chính sách và thông tin liên hệ cần thiết. Nếu thiếu do lý do hợp lệ, phải qua luồng ngoại lệ; nhật ký gọi nhỡ đơn lẻ không đủ.
- `BR-03`: `F06` cần căn cứ về việc từ chối từ người có quyền phản hồi. Nếu chưa có, hồ sơ chưa được chốt là “người nhận từ chối”, dù kiện thực tế vẫn chưa giao.
- `BR-04`: Ghi nhận thất bại không tự sinh lệnh hoàn. Điều kiện giao lại, giữ hàng, đổi địa chỉ hoặc hoàn được đánh giá trong bước tiếp theo.
- `BR-05`: Bằng chứng bổ sung sau đồng bộ không tạo thêm lần giao và không tự mở lại kiện đã có kết quả giao thành công được xác nhận.
- `BR-06`: Bảng kê tiền chỉ ghi số đã thu thực tế được xác nhận. Số COD dự kiến không được tự điền thành số thực thu khi đóng lần giao.
- `BR-07`: Hồ sơ được duyệt ngoại lệ phải giữ cờ ngoại lệ, lý do và người duyệt. “Đã duyệt” không được làm biến mất việc thiếu nguồn bằng chứng ban đầu.
- `BR-08`: Bằng chứng giao thành công xuất hiện sau một hồ sơ thất bại cần được đối chiếu theo thời điểm phát sinh và phạm vi kiện. Nếu là lần giao lại hợp lệ thì giữ cả lịch sử; nếu cùng một lần giao mà mâu thuẫn thì cần điều chỉnh có kiểm soát.

### 5.4. Ai xử lý phần chưa rõ?

Tài xế ghi nhận sự kiện và giữ hàng theo phân công. Điều phối kiểm tra bối cảnh tuyến, đầu mối liên hệ và phương án tiếp theo. Giám sát có thể duyệt ngoại lệ bằng chứng trong phạm vi được cấp quyền. Bộ phận đối soát xác minh tiền, không sửa bằng chứng giao nhận để ép khớp bảng kê. Bộ phận giải quyết khiếu nại sử dụng hồ sơ đã lưu, không chỉ nhìn mã lý do cuối cùng.

BA cần chốt thời hạn bổ sung và cơ chế quá hạn theo từng dịch vụ. Hết hạn bổ sung có thể chuyển giám sát xử lý, nhưng không được tự biến thành “khách từ chối” hoặc “đã bàn giao về kho”.

## 6. Các trường hợp dễ làm sai hồ sơ

### 6.1. Giao một phần: phạm vi bằng chứng và COD phải khớp nhau

Giả sử `VD-731` được phép bàn giao theo từng kiện:

| Kiện | COD được phân bổ trước lần giao | Kết quả thực tế |
|---|---:|---|
| `K-731A` | 360.000 đồng | Người nhận nhận kiện, có bằng chứng giao hàng hợp lệ |
| `K-731B` | 240.000 đồng | Người nhận từ chối vì vỏ kiện ướt, tài xế tiếp tục giữ |
| Tổng vận đơn | 600.000 đồng | Không được kết luận toàn bộ đã giao hoặc toàn bộ thất bại |

Nếu thu đúng 360.000 đồng cho kiện A, bảng kê COD ghi thực thu 360.000 đồng, đồng thời nghĩa vụ còn lại 240.000 đồng được xử lý theo trạng thái kiện B và quy trình thương mại. Không ghi thực thu 600.000 đồng. Nếu dịch vụ không có quy tắc phân bổ COD cho giao một phần, tài xế không tự chia tiền theo số kiện hoặc tự tính theo giá trị ước lượng.

Nếu sau đối soát chỉ xác nhận thu được 350.000 đồng, cần hồ sơ chênh lệch 10.000 đồng liên kết với nghĩa vụ COD của A và chứng từ liên quan. Không sửa kiện A thành “giao thất bại” để làm mất khoản chênh lệch; cũng không đổi lý do của B để bù tiền.

Trường hợp giao một phần bên trong một kiện chỉ được phép nếu có quy trình mở kiện, phân tách và ghi nhận đơn vị hàng tương ứng. Không dùng khả năng giao từng kiện để suy ra được phép giao một phần nội dung của kiện niêm phong.

### 6.2. Quét trùng và gửi lại khi mất kết nối

Một tài xế ghi thất bại lúc 10:18, ứng dụng gửi lại ba lần vì chưa nhận phản hồi. Nếu máy chủ tạo ba hồ sơ mới, số lần giao và tỷ lệ thất bại đều sai.

Yêu cầu nghiệp vụ cần nêu:

- Cùng mã sự kiện được gửi lại phải trả cùng kết quả xử lý, không tạo tác động nghiệp vụ lần thứ hai.
- Quét cùng mã kiện nhiều lần trong một thao tác không tự sinh lần giao mới.
- Hai sự kiện khác mã nhưng cùng kiện, cùng lần giao và cùng kết quả phải được kiểm tra trùng ngữ nghĩa; không chỉ dựa vào thời gian gần nhau để xóa.
- Hai tài xế cùng khai báo cho một kiện cần được đối chiếu với phân công và bàn giao, không gộp mù thành một người thực hiện.
- Việc loại tác động trùng cần giữ dấu vết nguồn để điều tra sự cố, không làm biến mất nhật ký đồng bộ.

### 6.3. Cập nhật sai thứ tự

Ví dụ minh họa:

1. 10:18: tài xế ghi kiện B bị từ chối; hồ sơ lưu trên thiết bị.
2. 10:34: máy chủ nhận hồ sơ thất bại nhưng ảnh vẫn đang tải.
3. 11:05: ảnh chụp lúc 10:18 tải lên hoàn tất.
4. 16:20: kiện B được quét bàn giao thực tế về kho, có bảng kê và người nhận giữ hàng.

Ảnh đến lúc 11:05 chỉ bổ sung hồ sơ 10:18, không phải một lần thất bại mới. Nếu đến 16:30 máy chủ mới nhận bản gửi lại của sự kiện 10:18, hệ thống vẫn phải giữ thông tin bàn giao kho 16:20. Không dùng quy tắc “bản tin nhận sau cùng thắng” để kéo kiện trở lại trạng thái tài xế đang giữ.

Trường hợp thời gian thiết bị không đáng tin, hệ thống cần gắn cờ và đối chiếu các mốc quét, phân công, bàn giao. Không nên chỉ sắp mọi bản tin theo thời gian do thiết bị khai báo rồi tự sửa lịch sử đã xác nhận.

### 6.4. Thông tin hoặc lý do thay đổi sau khi ghi nhận

Một tài xế chọn “người nhận vắng”, nhưng điều phối xác minh người nhận đã từ chối qua kênh hợp lệ trước khi tài xế đến. Cần làm rõ:

- Đã có lần đến điểm thực tế hay chỉ là hoãn nhiệm vụ trước khi đến?
- Khai báo ban đầu sai mã hay có hai sự kiện khác thời điểm?
- Chứng cứ nào cho phép kết luận lại?
- Người nào được duyệt sửa và số lần giao có thay đổi không?

Sửa mã có kiểm soát phải giữ lý do cũ và căn cứ sửa. Không xóa nhật ký gọi không thành công chỉ vì sau đó đã liên hệ được khách; nhật ký đó vẫn phản ánh một sự kiện đã xảy ra.

## 7. Yêu cầu giao diện và kiểm soát vận hành

### 7.1. Hướng dẫn theo lý do, không phải một biểu mẫu dài giống nhau

Khi chọn `F03`, giao diện nên hỏi phần địa chỉ nào chưa rõ và đưa đúng bản địa chỉ đã giao nhiệm vụ. Khi chọn `F08`, giao diện cần hướng dẫn chụp mã liên kết kiện và vùng bất thường, nếu điều kiện cho phép. Khi chọn `F07`, giao diện phải hiển thị số phải thu theo phân bổ hiện hành cùng giao dịch đang chờ, tránh yêu cầu thu lần nữa.

Các thông báo nên cho biết cần làm gì:

- Chưa phù hợp: “Bằng chứng không hợp lệ.”
- Phù hợp hơn: “Chưa có kết quả liên hệ gắn với lần giao này. Thêm kết quả hoặc chuyển điều phối xác minh nếu không thể thực hiện.”
- Chưa phù hợp: “Sai vị trí, không thể lưu.”
- Phù hợp hơn: “Vị trí ghi nhận khác điểm giao được phân công. Kiểm tra điểm giao hoặc ghi nhận nguyên nhân để điều phối xem xét. Sự kiện vẫn được lưu ở trạng thái chờ.”

Không để thao tác “cần bổ sung hồ sơ” che mất người đang giữ kiện trên màn hình điều phối.

### 7.2. Hàng đợi kiểm tra phải ưu tiên rủi ro thật

Nên có bộ lọc các nhóm: thiếu tệp sau thời hạn đồng bộ, mã lý do không được bằng chứng hỗ trợ, phạm vi kiện mâu thuẫn, kiện vừa có báo thất bại vừa có bằng chứng giao thành công, giao dịch COD chưa rõ kết quả, hoặc khai báo sau khi đã bàn giao trách nhiệm.

Chỉ số có ích gồm:

- Tỷ lệ hồ sơ đầy đủ hoặc được duyệt ngoại lệ trên số hồ sơ thuộc diện phải kiểm tra trong kỳ xác định.
- Thời gian từ lúc phát sinh đến lúc bằng chứng sẵn sàng trên máy chủ và thời gian đến lúc có kết luận.
- Tỷ lệ đổi lý do sau xác minh, tách theo lý do cũ và lý do mới.
- Số trường hợp đếm trùng lần giao đã được ngăn hoặc điều chỉnh.
- Hồ sơ còn giữ hàng nhưng chưa có người phụ trách xử lý tiếp.

Cần thống nhất mẫu số và cách tính một hồ sơ để không lấy số tệp tải lên làm số lần giao. Tỷ lệ thiếu ảnh cao không tự chứng minh tài xế làm sai; có thể do chính sách không phù hợp hoặc lỗi đồng bộ. Chỉ số dùng để chọn nơi kiểm tra, không thay thế kết luận từng vụ việc.

### 7.3. Dữ liệu riêng tư và quyền xem

Chỉ thu dữ liệu cần thiết cho mục đích xác minh. Không mặc định yêu cầu ảnh khuôn mặt, giấy tờ tùy thân, nội thất nhà hoặc toàn bộ màn hình trò chuyện. Việc ghi âm cuộc gọi chỉ được đưa vào quy trình khi doanh nghiệp đã xác định điều kiện cho phép và cách thông báo thích hợp; không coi đó là lựa chọn mặc định.

Phân quyền xem cần theo nhiệm vụ: tài xế xem phần liên quan công việc; điều phối xem hồ sơ để xử lý tuyến; đối soát xem phần cần cho tiền; người gửi chỉ xem phần bằng chứng được phép chia sẻ. Nhật ký truy cập, thời hạn lưu giữ và xử lý yêu cầu xóa cần được chốt trong chính sách dữ liệu. Không giữ mọi tệp vô thời hạn chỉ vì có thể phát sinh khiếu nại.

Một mã tham chiếu bằng chứng có thể xuất hiện trong sự kiện dùng chung, nhưng đường dẫn tải tệp và nội dung nhạy cảm không nên lộ cho người không có quyền. Bản đã che thông tin để chia sẻ cần được phân biệt với bản gốc hạn chế truy cập.

## 8. Tiêu chí nghiệm thu bám sát bằng chứng

Bảng dưới kiểm tra chính sách minh họa trong bài, không thay thế việc chốt cấu hình dịch vụ trước triển khai.

| Ca kiểm thử | Dữ kiện ban đầu và thao tác | Kết quả mong đợi |
|---|---|---|
| TC-01: Chỉ gọi nhỡ | Có nhật ký gọi không kết nối, không có dấu đến điểm; chọn `F02` | Không tự xác nhận “người nhận vắng”; chỉ rõ bằng chứng thiếu, giữ sự kiện chờ xử lý hoặc chuyển đúng loại liên hệ theo thẩm quyền |
| TC-02: Vắng mặt đủ hồ sơ | Có mốc đến điểm phù hợp, kết quả liên hệ và phạm vi một kiện rõ ràng | Xác nhận hồ sơ theo chính sách; kiện vẫn chưa bàn giao; không tự tạo lệnh hoàn |
| TC-03: Từ chối chưa xác minh | Ghi chú “khách từ chối”, không có nguồn xác nhận được chấp nhận | Trạng thái bằng chứng cần bổ sung; không công bố lý do là kết luận đã xác nhận |
| TC-04: Không thể chụp ảnh | Điểm giao cấm chụp, có ghi nhận hạn chế và nguồn xác minh thay thế | Cho đi luồng ngoại lệ có người duyệt; không buộc chụp lén hoặc chọn lý do khác |
| TC-05: Giao một phần | A giao thành công, B bị từ chối; chính sách cho phép giao theo kiện | Chỉ B gắn hồ sơ thất bại; A giữ kết quả và bằng chứng giao thành công; trạng thái tổng hợp phản ánh giao một phần |
| TC-06: COD theo phần được giao | Phân bổ A là 360.000 đồng, B là 240.000 đồng; A được nhận và đã xác nhận thu 360.000 đồng | Thực thu là 360.000 đồng; không tự ghi 600.000 đồng; B còn được xử lý riêng theo nghĩa vụ liên quan |
| TC-07: Tiền chênh lệch | A đã giao, sau đó xác minh thực thu chỉ 350.000 đồng thay vì 360.000 đồng | Mở chênh lệch 10.000 đồng, liên kết chứng từ; không đảo A thành thất bại để xóa chênh lệch |
| TC-08: Gửi lại sự kiện | Cùng mã sự kiện thất bại được đồng bộ ba lần | Chỉ một tác động lên kết quả lần giao và chỉ số; phản hồi lặp có thể đối chiếu |
| TC-09: Ảnh đến muộn | Sự kiện đã có, ảnh tải lên sau 30 phút | Bổ sung cùng hồ sơ, giữ thời điểm phát sinh; không tăng số lần giao |
| TC-10: Bản tin cũ đến sau bàn giao kho | Sự kiện phát sinh trước nhưng nhận sau mốc bàn giao kho đã xác nhận | Giữ trạng thái giữ hàng ở kho; nối sự kiện vào lịch sử và kiểm tra mâu thuẫn nếu có |
| TC-11: Tệp của kiện khác | Bằng chứng chụp kiện C được gắn cho thất bại của kiện B | Không đạt liên kết đối tượng; yêu cầu sửa có lưu vết, không chấp nhận chỉ vì đủ số ảnh |
| TC-12: Xung đột kết quả | Cùng kiện, cùng lần giao có bằng chứng giao thành công và báo thất bại | Không lấy bản tin mới nhận để ghi đè; chuyển xác minh và điều chỉnh theo quyền |
| TC-13: Sửa địa chỉ sau lần giao | Địa chỉ được bổ sung sau khi đã báo không xác định được | Giữ phiên bản đã dùng cho hồ sơ cũ; nhiệm vụ tiếp theo dùng phiên bản mới được phê duyệt |
| TC-14: Chưa đến điểm vì sự cố tuyến | Có sự cố vận hành chung và danh sách nhiệm vụ bị ảnh hưởng | Phân loại nguyên nhân vận hành; không tự tính các kiện là người nhận vắng |

Các ca cần kiểm tra cả màn hình tài xế, điều phối, lịch sử kiện, bảng kê bàn giao và báo cáo. Một giao diện báo thành công nhưng báo cáo vẫn đếm ba lần từ cùng sự kiện chưa đạt nghiệm thu.

## 9. Sản phẩm mẫu: bộ quyết định bằng chứng cho VD-731

### Kịch bản đầu-cuối và đầu vào

Đây là kịch bản minh họa hoàn chỉnh hóa các dữ kiện `VD-731` trong bài, không phải hồ sơ vận hành thật. Đơn `DH-731` có hai kiện A (`K-731A`) và B (`K-731B`) thuộc `VD-731`; được phép giao theo kiện. Phân bổ COD hợp lệ là A 360.000 đồng, B 240.000 đồng. Cả hai được phân công cho `NV-GH-17` trong `LG-731-01`.

- 10:16: A được nhận, có bằng chứng giao hàng hợp lệ và xác nhận thực thu 360.000 đồng.
- 10:18: người có quyền nhận từ chối B do vỏ ướt. Nguồn `CONFIRM-731-09` xác nhận việc từ chối qua kênh được chấp nhận; `PHOTO-731B-02` ghi tình trạng vỏ của đúng kiện B, không chứa ảnh mặt hoặc giấy tờ người nhận.
- 10:18:30: thiết bị ghi sự kiện `EV-731-18` theo mẫu mục 4.2, tham chiếu địa chỉ phiên bản 2. Tài xế còn giữ B.
- 10:34: máy chủ nhận sự kiện nhưng ảnh chưa tải xong; 11:05 nhận đủ ảnh chụp lúc 10:18. Cùng mã sự kiện được gửi lại do mất kết nối.
- 16:20: B được quét và bàn giao thực tế về kho; bảng kê xác nhận người nhận giữ kiện. Một bản gửi lại của sự kiện cũ đến máy chủ lúc 16:30.

### Sản phẩm đầu ra: bảng quyết định và hồ sơ kết luận

Áp dụng ma trận nội bộ minh họa ở mục 3, kiểm tra tài khoản được phân công và không phát hiện nguồn mâu thuẫn ngoài các tình huống nêu dưới đây:

| Điểm quyết định | Điều kiện đã kiểm tra | Kết quả phải ghi và tác động bị ngăn |
|---|---|---|
| Nhận hồ sơ lúc 10:34 | Đúng B, đúng lần giao; nguồn ảnh được yêu cầu còn chờ tải | Lưu khai báo `F06`, hồ sơ chờ đủ bằng chứng; B chưa giao và tài xế giữ. Không công bố đây là lý do đã xác minh |
| Ảnh sẵn sàng lúc 11:05 | Xác nhận từ chối hợp lệ, ảnh đúng B, mốc tạo phù hợp và không có xung đột | Hồ sơ hợp lệ theo chính sách minh họa; lý do hiệu lực của B là `F06`, kèm tình trạng vỏ ướt. Không suy thành mất hàng bên trong |
| Gửi lại `EV-731-18` | Cùng định danh và cùng nội dung sự kiện đã nhận | Trả kết quả gắn hồ sơ hiện có; không tăng số lần giao, số thất bại hoặc số kiện |
| Tổng hợp lần giao | A thành công với thực thu đã xác nhận; B chưa được nhận | Kết quả vận đơn là giao một phần; thực thu 360.000 đồng; 240.000 đồng còn gắn nghĩa vụ của B, chưa phải tiền đã thu |
| Bàn giao lúc 16:20 | Quét đúng B, có bảng kê và xác nhận người nhận giữ hàng | Cập nhật người giữ B sang kho; giữ hồ sơ thất bại trong lịch sử. Bản tin cũ lúc 16:30 không đảo trách nhiệm về tài xế |
| Chọn xử lý tiếp | Hồ sơ từ chối đã đủ nhưng chưa có quyết định xử lý tiếp được duyệt | Điều phối tiếp nhận quyết định giữ/giao lại/đề nghị hoàn theo dịch vụ; không tự sinh lệnh hoàn chỉ từ `F06` |

**Bản kết luận bàn giao hồ sơ:** A có bằng chứng giao thành công riêng, không nằm trong `parcel_ids` của `EV-731-18`. B có hồ sơ từ chối hợp lệ sau 11:05, liên kết hai nguồn nêu trên và lịch sử giữ hàng; sau 16:20, kho là bên giữ thực tế. `LG-731-01` vẫn chỉ là một lần giao dù có gửi lại và bổ sung tệp. Bảng kê COD chỉ phản ánh 360.000 đồng đã xác nhận, không phải tổng dự kiến 600.000 đồng.

### Vì sao thiết kế như vậy và xử lý nhánh ngoại lệ

1. **Tách phạm vi kiện:** ảnh vỏ ướt của B không làm mất bằng chứng thành công của A; cách này giữ đúng trạng thái giao một phần.
2. **Tách căn cứ từ chối và tình trạng vật lý:** `CONFIRM-731-09` hỗ trợ ý kiến người nhận, còn `PHOTO-731B-02` hỗ trợ tình trạng kiện; một nguồn không bị dùng để suy diễn điều nó không chứng minh.
3. **Tách thời điểm phát sinh và thời điểm nhận:** mốc 11:05 là tải ảnh xong, không phải lần giao mới; mốc 16:30 cũng không thay thế bàn giao kho 16:20.
4. **Tách nghĩa vụ tiền với trạng thái kiện:** thu đủ cho A không có nghĩa thu đủ cả vận đơn. Nếu đối soát chỉ xác nhận 350.000 đồng cho A, mở chênh lệch thiếu 10.000 đồng; không sửa A thành thất bại.

**Nhánh ngoại lệ độc lập:** Nếu tại 11:05 phát hiện ảnh là của kiện khác, hồ sơ B chuyển cần bổ sung hoặc có mâu thuẫn, chưa đạt bước xác nhận bình thường. Điều phối yêu cầu sửa liên kết có lưu vết; nếu không thể bổ sung vì hạn chế chụp tại điểm giao, chỉ giám sát có quyền mới duyệt nguồn thay thế theo chính sách và giữ cờ ngoại lệ. Trong thời gian đó, người giữ B vẫn được cập nhật theo bàn giao thực tế; không tạo ảnh thay thế, không gán lý do khác để đóng việc.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Chỉ có cuộc gọi nhỡ nhưng chốt `F02` người nhận vắng | Trộn sự kiện liên hệ với lần đến điểm; quy lỗi cho người nhận khi chưa có căn cứ | Sai: “gọi không được = vắng”. Đúng: giữ kết quả liên hệ `F01` phù hợp dữ kiện; chỉ xác nhận `F02` khi đủ căn cứ đến điểm hoặc qua ngoại lệ có thẩm quyền |
| Dùng ảnh của một kiện để kết luận cả vận đơn thất bại | Thiếu phạm vi bằng chứng; có thể đảo cả kiện đã nhận thành chưa giao | Gắn `parcel_ids` đúng từng kiện và kiểm tra liên kết với lần giao; tách bằng chứng giao thành công của A khỏi hồ sơ thất bại của B |
| Ảnh vỏ rách được coi là bằng chứng mất hàng hoặc lỗi của tài xế | Suy nguyên nhân từ hiện trạng; dẫn tới xử lý khiếu nại sai trách nhiệm | Ghi “vỏ rách được ghi nhận”, chưa kết luận phần bên trong; đối chiếu chuỗi quét/bàn giao và quy trình kiểm tra được phép trước khi xác định trách nhiệm |
| Mỗi bản gửi lại hoặc ảnh tải muộn sinh thêm một lần giao | Đồng nhất bản tin kỹ thuật với sự kiện nghiệp vụ; báo cáo sai tỷ lệ thất bại | Dùng cùng mã sự kiện cho gửi lại, ảnh nối vào hồ sơ gốc; kiểm tra cả báo cáo và lịch sử chỉ còn một tác động |
| Bản tin thất bại cũ đến sau làm kiện quay về người giữ trước đó | Dùng thứ tự nhận làm thứ tự thực tế; mất dấu trách nhiệm kho | Giữ bàn giao kho đã xác nhận, gắn bản tin cũ vào lịch sử; mốc đáng ngờ chuyển xác minh thay vì ghi đè tự động |
| Ghi tổng COD dự kiến thành thực thu hoặc đổi lý do giao để xóa lệch tiền | Gộp nghĩa vụ với dòng tiền; thu lặp hoặc bỏ sót chênh lệch | Đối chiếu phân bổ, giao dịch và bảng kê; số phải thu 360.000 đồng nhưng xác nhận thu 350.000 đồng phải mở thiếu 10.000 đồng, giữ nguyên kết quả giao |
| Bắt ảnh mặt, chữ ký hoặc ảnh tại nơi cấm chụp để đủ hồ sơ | Chỉ có một cách chứng minh cứng nhắc; gây xâm phạm riêng tư và khuyến khích tạo hồ sơ giả | Quy định nguồn thay thế, lý do không thu được và người duyệt ngoại lệ; chỉ chụp kiện hoặc cảnh cần thiết khi được phép, không bắt người nhận tạo bằng chứng ngoài quy trình |

## Bài thực hành

Các bài độc lập, không cộng gộp tiền hoặc số lần giao giữa các bài. Áp dụng chính sách minh họa của bài học; không dùng tên, số điện thoại hoặc tệp của người thật.

### Bài 1. Chọn lý do theo căn cứ đang có

**Đầu vào:** `K-901` được phân công trong `LG-901-01`. Nhật ký hệ thống ghi một cuộc gọi không kết nối tới đầu mối hợp lệ lúc 09:00. Không có sự kiện đến điểm hoặc nguồn xác minh thay thế. Tài xế đang giữ kiện; biểu mẫu đã chọn `F02`, chưa được duyệt. Giả định chính sách `F01` trong ca này chỉ yêu cầu một lần liên hệ hợp lệ.

**Yêu cầu:** (a) Xác định điều đã và chưa được chứng minh. (b) Đề xuất cách xử lý mã lý do và trạng thái hồ sơ. (c) Nêu người giữ kiện và tác động lên số lần đến điểm thực tế.

### Bài 2. Bằng chứng thay thế ở nơi cấm chụp

**Đầu vào:** Với `K-902`, tài xế không được qua cổng nên chưa tiếp cận điểm nhận; có mốc đến cổng, ghi nhận hạn chế tiếp cận và nhật ký liên hệ. Khu vực cấm chụp. Điều phối đã xác minh rào cản qua kênh nội bộ được chấp nhận. Chính sách cho phép giám sát duyệt thay ảnh bằng bản ghi xác minh đó cho `F04`; chưa có quyết định duyệt. Không có xác nhận người nhận từ chối, tài xế vẫn giữ kiện.

**Yêu cầu:** (a) Chọn lý do và liệt kê liên kết bằng chứng tối thiểu. (b) Xác định hồ sơ trước và sau khi được duyệt. (c) Viết một tiêu chí Given–When–Then ngăn ép chụp ảnh hoặc dùng `F06` sai.

### Bài 3. Giao một phần có chênh lệch COD

**Đầu vào:** `VD-903` gồm A và B, được phép giao theo kiện; COD phân bổ A 280.000 đồng, B 120.000 đồng. A đã nhận và có bằng chứng giao thành công hợp lệ. B bị từ chối trên kênh được chấp nhận, có hồ sơ `F06` hợp lệ và tài xế giữ B. Đối soát chỉ xác nhận tài xế thu 270.000 đồng cho A, không có giao dịch nào khác. Không được tự cấn trừ nghĩa vụ của B.

**Yêu cầu:** Lập bảng gồm (a) kết quả từng kiện và kết quả vận đơn, (b) số thực thu, số thiếu phải mở hồ sơ, nghĩa vụ còn gắn B, (c) ba nguồn cần liên kết để truy nguyên chênh lệch mà không sửa sai kết quả giao.

### Bài 4. Tổng hợp bằng chứng, đồng bộ và bàn giao

Vận đơn minh họa `VD-842` có hai kiện `K-842A`, `K-842B`; được phép giao theo kiện. COD đã được phân bổ hợp lệ: A là 420.000 đồng, B là 180.000 đồng. Hai kiện cùng được giao cho tài xế trong lần giao `LG-842-01`. Giả định chính sách trong bài áp dụng và các mốc sau đều cùng múi giờ:

- 14:02: có nhật ký cuộc gọi không được trả lời.
- 14:10: có sự kiện đến đúng điểm giao và ghi nhận vị trí với độ chính xác phù hợp.
- 14:14: người nhận nhận A; có bằng chứng giao hàng hợp lệ và giao dịch thu 420.000 đồng đã được xác nhận.
- 14:16: người nhận từ chối B vì vỏ kiện rách; xác nhận này có trên kênh được chấp nhận. Ảnh B nhìn rõ vùng rách và mã liên kết kiện. Không có căn cứ kết luận hàng bên trong bị thiếu.
- 14:17: tài xế gửi hồ sơ `F06` cho B. Do mất kết nối, thiết bị gửi lại cùng mã sự kiện hai lần nữa.
- 14:40: máy chủ nhận hồ sơ; 15:05 nhận đủ ảnh có thời điểm chụp 14:16.
- 18:10: B được bàn giao về kho theo bảng kê, có người nhận giữ hàng và quét mã tương ứng.
- 18:20: máy chủ nhận một bản gửi lại của hồ sơ lúc 14:17.

Hãy xác định:

1. Lý do nào có thể kết luận cho từng kiện? Cuộc gọi lúc 14:02 chứng minh được điều gì?
2. Cần liên kết những nguồn bằng chứng nào cho B? Có đủ căn cứ ghi “mất hàng bên trong” không?
3. Kết quả giao và số thực thu của vận đơn được tổng hợp như thế nào?
4. Số lần giao có thay đổi vì gửi lại bản tin hoặc ảnh đến muộn không?
5. Sau 18:20, ai đang giữ B và hồ sơ nào chứng minh điều đó?
6. Từ chối nhận có đủ để tự tạo lệnh hoàn không?

<details>
<summary>Đáp án gợi ý Bài 1–4</summary>

### Đáp án Bài 1

(a) Có một lần liên hệ không thành công; chưa chứng minh đã đến điểm, người nhận vắng hoặc từ chối. (b) Chưa xác nhận `F02`; điều chỉnh về `F01` theo thẩm quyền và lưu lý do sửa, tham chiếu nhật ký cuộc gọi. Theo giả định đã đủ yêu cầu cho `F01`, hồ sơ có thể được xác nhận sau kiểm tra liên kết; không phải tạo nguồn bổ sung giả. (c) Tài xế vẫn giữ `K-901`; chưa có căn cứ tính một lần đến điểm thực tế. Việc sửa mã không tự phát sinh lần giao mới.

### Đáp án Bài 2

(a) Dùng `F04`, nối mốc đến cổng, ghi nhận rào cản, nhật ký liên hệ và bản ghi điều phối với đúng kiện/lần thực hiện; không dùng `F06` vì chưa có người nhận từ chối. (b) Trước duyệt: chờ xác minh ngoại lệ, tài xế giữ kiện. Sau duyệt: ngoại lệ đã duyệt, vẫn lưu thiếu ảnh, căn cứ thay thế và người duyệt; người giữ kiện chưa đổi nếu chưa bàn giao. (c) **Given** ca `F04` tại nơi cấm chụp có nguồn thay thế hợp lệ và chờ duyệt, **When** giám sát được cấp quyền duyệt, **Then** hồ sơ được chấp nhận theo ngoại lệ, không bắt tải ảnh và không đổi sang từ chối nhận. Cách này giữ đúng nguyên nhân mà không tạo rủi ro thu thập dữ liệu không phù hợp.

### Đáp án Bài 3

| Nội dung | Kết quả và giải thích |
|---|---|
| (a) Kết quả | A thành công; B chưa giao do từ chối, tài xế giữ; vận đơn giao một phần vì dịch vụ cho phép và kết quả hai kiện khác nhau |
| (b) Tiền | Thực thu đã xác nhận 270.000 đồng; thiếu cho A là 280.000 − 270.000 = 10.000 đồng. B còn nghĩa vụ 120.000 đồng chưa được thu/xử lý tiếp; đây không phải tiền tài xế thiếu của kiện đã nhận |
| (c) Nguồn đối chiếu | Liên kết phiên bản phân bổ COD, bằng chứng giao thành công A và bảng kê/chứng từ thực thu đã đối soát. Ba nguồn giải thích số phải thu, điều kiện phát sinh và số thật sự đã thu, thay vì suy tiền từ mã trạng thái |

Giữ hồ sơ chênh lệch riêng cho 10.000 đồng, không lấy nghĩa vụ B bù vào và không biến A thành thất bại.

### Đáp án Bài 4

1. A giao thành công. B chưa giao vì người nhận từ chối; tình trạng vỏ rách là tình tiết liên quan. Cuộc gọi không trả lời chỉ chứng minh lần liên hệ lúc 14:02 chưa thành công, không thay thế diễn biến thực tế sau đó.
2. B cần liên kết xác nhận từ chối, ảnh đúng kiện, thời gian và sự kiện của lần giao, cùng thông tin giữ hàng. Ảnh vỏ rách không đủ kết luận mất hàng bên trong hoặc xác định ai gây ra hư hỏng.
3. Vận đơn có kết quả tổng hợp giao một phần. Thực thu đã xác nhận là 420.000 đồng, không phải 600.000 đồng. Khoản 180.000 đồng còn lại không tự thành tiền đã thu; được xử lý theo nghĩa vụ COD và quyết định tiếp theo cho B.
4. Vẫn là một lần giao `LG-842-01`. Gửi lại cùng mã sự kiện không tạo lần giao mới. Ảnh bổ sung làm đầy đủ hồ sơ 14:16, không tạo thêm kết quả.
5. Sau 18:20, kho vẫn đang giữ B theo bàn giao 18:10 đã xác nhận. Bản tin cũ đến muộn không đảo trách nhiệm về tài xế.
6. Không. Hồ sơ từ chối cung cấp đầu vào để xử lý tiếp; lệnh hoàn còn phụ thuộc điều kiện và thẩm quyền trong quy trình hoàn hàng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao đủ số lượng ảnh vẫn có thể không đủ bằng chứng cho `F06`?
2. Khác biệt giữa hồ sơ “cần bổ sung” và “không có yêu cầu ảnh” là gì?
3. Quét trùng cùng mã kiện khác gì một lần giao lại thực sự?
4. Vì sao không dùng thời điểm máy chủ nhận tệp làm thời điểm diễn ra giao thất bại?
5. Nếu người nhận từ chối ký nhưng có kênh xác minh thay thế được chấp nhận thì hệ thống nên xử lý thế nào?
6. Vì sao ảnh đang tải không được chặn ghi nhận bàn giao thực tế về kho hoặc che mất người giữ kiện?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. `F06` cần căn cứ về ý kiến từ chối của người có quyền nhận và phạm vi kiện. Ảnh có thể đúng kiện nhưng chỉ mô tả tình trạng vỏ, nên đủ ảnh không thay thế được xác nhận từ chối.
2. “Cần bổ sung” nghĩa là chưa đáp ứng yêu cầu áp dụng hoặc đang thiếu nguồn thay thế; cần người xử lý và thời hạn. “Không có yêu cầu ảnh” là chính sách không đòi ảnh cho ca đó, không phải hồ sơ tự động thiếu; các nguồn khác vẫn phải được kiểm tra.
3. Quét trùng là lặp thao tác đối với cùng sự kiện, không tự tăng số lần giao. Giao lại là một lần thực hiện mới có định danh/phân công và diễn biến riêng theo chính sách, có thể vẫn liên quan cùng kiện và vận đơn.
4. Mất kết nối làm tệp tới muộn hoặc sai thứ tự. Dùng giờ nhận sẽ đổi sai trình tự thực tế, có thể đảo cả trách nhiệm sau bàn giao; phải giữ riêng các mốc và kiểm chứng độ tin cậy.
5. Lưu việc không có chữ ký và áp dụng nguồn thay thế theo chính sách, đúng người duyệt khi cần ngoại lệ. Không bịa chữ ký hay ép chụp người nhận; giá trị hồ sơ nằm ở căn cứ hợp lệ chứ không ở việc điền đủ một mẫu cố định.
6. Tình trạng hồ sơ và chuỗi giữ hàng là hai trục riêng. Kho nhận thực tế phải được ghi bằng quét và bảng kê hợp lệ dù tệp của lần giao còn chờ, nếu không điều phối sẽ truy trách nhiệm nhầm người.

</details>

## Checklist nghiệm thu

- [ ] Mỗi mã lý do nêu rõ khẳng định cần chứng minh, nguồn bắt buộc, nguồn thay thế và vai trò được duyệt.
- [ ] Bằng chứng được kiểm tra đúng mã kiện, vận đơn, lần giao, người thực hiện và phiên bản địa chỉ áp dụng.
- [ ] Nhật ký gọi không kết nối đơn lẻ không tự chốt người nhận vắng hoặc từ chối.
- [ ] Giao một phần giữ riêng bằng chứng thành công/thất bại và tính COD theo phân bổ hợp lệ.
- [ ] Hồ sơ chờ ảnh hoặc chờ xác minh vẫn hiển thị người giữ kiện và người phụ trách xử lý tiếp.
- [ ] Gửi lại cùng mã sự kiện và quét trùng không tăng số lần giao hoặc chỉ tiêu thất bại trên báo cáo.
- [ ] Ảnh đến muộn bổ sung đúng hồ sơ; bản tin cũ không ghi đè bàn giao kho đã xác nhận.
- [ ] Chênh lệch COD có hồ sơ, số tiền và chứng từ đối chiếu riêng; không sửa kết quả giao để ép khớp tiền.
- [ ] Nguồn mâu thuẫn được chuyển xác minh, sửa kết luận có thẩm quyền và lưu nguyên lịch sử.
- [ ] Không thể chụp/ký có luồng thay thế và cờ ngoại lệ; không tạo dữ liệu giả hoặc thu ảnh riêng tư không cần thiết.
- [ ] Quyền xem, bản chia sẻ đã che thông tin và thời hạn lưu bằng chứng được chốt theo mục đích sử dụng.
- [ ] Từ chối nhận không tự tạo lệnh hoàn; đổi người giữ kiện chỉ dựa trên bàn giao thực tế được xác nhận.

## Kết luận

Yêu cầu bằng chứng đúng bắt đầu từ ý nghĩa của từng lý do, không bắt đầu từ số ảnh phải chụp. Một thiết kế tốt gắn bằng chứng với đúng kiện và đúng lần giao, tách kết quả giao khỏi mức hoàn thiện hồ sơ, bảo toàn chuỗi giữ hàng và đối chiếu COD độc lập. Nhờ vậy, giao một phần, quét trùng, mất kết nối hay dữ liệu đến sai thứ tự không bị biến thành lý do giao thất bại sai hoặc trách nhiệm không rõ ràng.

## Tài liệu tham khảo

Các chuẩn dưới đây hỗ trợ thiết kế định danh và hồ sơ sự kiện làm căn cứ xác minh. Chúng không áp đặt ma trận `F01`–`F09`, số ảnh hay điều kiện duyệt trong bài; những phần đó là chính sách minh họa phải được doanh nghiệp chốt. Liên kết dẫn về cổng chính thức để tra cứu tài liệu theo tên chuẩn và phiên bản áp dụng.

1. [GS1 — EPCIS Standard](https://www.gs1.org): Tra cứu cấu trúc sự kiện truy xuất, thời điểm sự kiện/ghi nhận, đối tượng và bối cảnh để thiết kế liên kết giữa quét mã, lần giao và bằng chứng đến muộn.
2. [GS1 — Core Business Vocabulary Standard (CBV)](https://www.gs1.org): Tra cứu từ vựng dùng với EPCIS cho bước nghiệp vụ và tình trạng đối tượng; hỗ trợ ánh xạ trạng thái nhất quán thay vì gộp lý do thất bại với trạng thái giữ hàng.
3. [GS1 — Global Traceability Standard](https://www.gs1.org): Tra cứu sự kiện theo dõi trọng yếu và dữ liệu cần lưu để truy lại luồng hàng, đặc biệt khi đối chiếu bằng chứng lần giao với các mốc bàn giao trách nhiệm.
