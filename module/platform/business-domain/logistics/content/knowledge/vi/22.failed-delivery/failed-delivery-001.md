# Phân loại kết quả không gặp người nhận, từ chối nhận và không thể tiếp cận

> **Trọng tâm bài học:** Phân loại một lần giao không thành theo bằng chứng về người có quyền nhận, điểm giao thỏa thuận và trở ngại thực tế, không theo suy đoán của người giao. **Nguyên tắc cốt lõi:** Ghi kết quả đúng từng kiện và từng lần giao; không dùng nhãn thất bại để tự hủy đơn, chuyển trách nhiệm giữ hàng hoặc làm mất giao dịch COD.

## Mục tiêu học tập

- Phân biệt ba nhóm không gặp người nhận, từ chối nhận và không thể tiếp cận bằng dữ kiện quyết định của từng nhóm.
- Xác định phạm vi kết quả theo vận đơn, kiện và lần giao, kể cả khi chỉ giao thành công một phần.
- Thiết kế điều kiện chốt kết quả và việc xử lý tiếp dựa trên nhật ký quét mã, liên hệ và bằng chứng được phép.
- Kiểm chứng tác động của sự kiện trùng, đồng bộ muộn và đính chính đối với lịch sử giao, trách nhiệm giữ kiện và COD.
- Viết tiêu chí nghiệm thu cho phân loại thất bại, bàn giao cuối tuyến và đối soát tiền mà không thu thập bằng chứng riêng tư thừa.

Một lần giao chưa hoàn tất không tự động có nghĩa là người nhận từ chối hàng. Người giao có thể đã đến đúng điểm nhưng không gặp ai, đã liên hệ được người có quyền nhận và được trả lời là không nhận, hoặc chưa thể tiếp cận điểm giao vì một trở ngại cụ thể. Ba kết quả này dẫn đến những quyết định vận hành khác nhau: xác minh liên hệ, hẹn giao lại, xử lý yêu cầu của người gửi, thay đổi điểm tiếp cận hay chuyển một ngoại lệ cho điều phối.

Bài học tập trung vào cách phân biệt và đặc tả ba kết quả đó trong nghiệp vụ logistics. Mục tiêu không phải tạo thêm thật nhiều mã lỗi, mà là để mỗi mã trả lời được: **điều gì đã xảy ra, với kiện nào, trong lần giao nào, căn cứ nào chứng minh và ai phải xử lý tiếp**.

## 1. Xác định đúng đối tượng trước khi phân loại

Trong một hệ thống giao nhận, bốn đối tượng sau không được dùng thay thế cho nhau:

| Đối tượng | Ý nghĩa trong bài | Vì sao cần phân biệt khi giao thất bại |
|---|---|---|
| Đơn hàng | Yêu cầu thương mại của người mua với người bán | Một đơn có thể có nhiều kiện hoặc nhiều vận đơn. Một kiện giao không thành không chứng minh toàn bộ đơn bị từ chối |
| Kiện hàng | Đơn vị vật lý được đóng gói, có mã nhận diện để quét và bàn giao | Kết quả phải gắn với kiện thực tế đã mang đi, giao được hoặc mang về |
| Vận đơn | Hồ sơ vận chuyển theo thỏa thuận, tham chiếu người gửi, người nhận, dịch vụ và các kiện liên quan | Vận đơn có thể phải tổng hợp kết quả của nhiều kiện; không nên lấy kết quả của một kiện áp cho tất cả |
| Lần giao | Một lượt thực hiện giao có mã riêng, gắn với phân công, các kiện thuộc lượt đó và kết quả của lượt | Kết quả của lần giao trước vẫn phải được giữ khi lần sau giao thành công |

Một lần giao có thể chứa nhiều sự kiện: xuất tuyến, đến điểm, gọi người nhận, ghi nhận trở ngại, hoàn tất kết quả và bàn giao kiện chưa giao về điểm khai thác. Một cuộc gọi không trả lời là một sự kiện liên hệ, **chưa mặc nhiên là một lần giao thất bại hợp lệ**. Doanh nghiệp phải quy định điều kiện nào được tính là một lần giao: có đến điểm hay không, có cần bằng chứng tiếp cận, trường hợp nào được miễn đến điểm và ai duyệt ngoại lệ.

Ví dụ, vận đơn `VD-2201` có hai kiện `K-01`, `K-02`. Trong lần giao `LG-01`, người nhận nhận `K-01` nhưng từ chối `K-02`. Kết quả của vận đơn có thể là “giao một phần, chờ xử lý phần còn lại”, không phải “giao thất bại toàn bộ”. Điều này chỉ hợp lệ nếu dịch vụ cho phép tách kết quả theo kiện và xác định được phần COD tương ứng. Nếu không được phép giao tách, hệ thống phải áp dụng quy trình của dịch vụ đó thay vì để nhân viên tự chia.

### Ba lớp thông tin cần tách

- **Kết quả lần giao:** lần này không gặp người nhận, bị từ chối, không thể tiếp cận hoặc giao thành công theo phạm vi được phép.
- **Tình trạng và trách nhiệm giữ kiện:** kiện vẫn ở người giao, đã về bưu cục, đang chờ kiểm tra hay đã bàn giao cho đơn vị khác.
- **Quyết định xử lý tiếp:** chờ xác minh, hẹn giao lại, điều phối lại, chờ chỉ dẫn người gửi hoặc đủ điều kiện vào luồng hoàn.

Không thể suy ra “đã về bưu cục” từ thao tác chọn “không gặp người nhận”. Muốn đổi trách nhiệm giữ kiện, phải có bằng chứng bàn giao phù hợp, chẳng hạn quét nhận kiện và xác nhận bảng kê tại điểm khai thác.

## 2. Ranh giới giữa ba nhóm kết quả

### 2.1. Không gặp người nhận

Đây là trường hợp đã thực hiện hoạt động tiếp cận phù hợp với quy định dịch vụ nhưng không gặp hoặc không hoàn tất liên hệ với người có quyền nhận tại thời điểm đó. Chưa có bằng chứng người nhận chủ động từ chối nhận hàng.

Các tình huống có thể thuộc nhóm này:

- Đến đúng địa chỉ trong điều kiện được phép giao nhưng không có người nhận hoặc người được ủy quyền.
- Người nhận cho biết đang đi vắng và chưa bố trí người nhận thay.
- Không ai ra nhận tại địa chỉ, các lần gọi được ghi nhận không có trả lời.
- Bảo vệ tiếp nhận thông tin nhưng không được ủy quyền nhận hàng; người nhận không có mặt. Trường hợp này cần xác định điểm giao thỏa thuận là cổng bảo vệ hay bên trong tòa nhà trước khi phân loại.

Không trả lời điện thoại không đồng nghĩa với từ chối. “Hôm nay tôi không có ở nhà, ngày mai giao lại” cũng không phải lời từ chối hàng. Thông tin ngày mai là đầu vào cho việc xác nhận lịch lại, không nhất thiết đã là một lịch hẹn được doanh nghiệp chấp thuận.

Bằng chứng phù hợp có thể gồm quét đến điểm, thời gian thực tế, tham chiếu địa điểm, nhật ký liên hệ và ghi chú ngắn về việc không có người được quyền nhận. Tọa độ hoặc ảnh cổng nhà chỉ hỗ trợ chứng minh việc tiếp cận; riêng chúng không chứng minh đã gặp hoặc đã bị người nhận từ chối.

### 2.2. Từ chối nhận

Đây là trường hợp người nhận hoặc người được xác định có quyền quyết định nhận hàng đã bày tỏ rõ việc không chấp nhận nhận toàn bộ hoặc một phần phạm vi hàng đang được giao.

Cần ghi rõ:

1. Ai đưa ra quyết định và vai trò của họ đối với việc nhận hàng.
2. Họ từ chối kiện nào hoặc phạm vi hàng nào.
3. Lý do được chính họ nêu, nếu có.
4. Kênh, thời điểm và bằng chứng theo chính sách dịch vụ.
5. Có yêu cầu kiểm tra, xác minh hay tranh chấp đi kèm không.

Ví dụ: “Người nhận xác nhận không đặt kiện này và không nhận” là một tuyên bố từ chối; ghi chú phải thể hiện đó là thông tin người nhận cung cấp, không phải kết luận đã xác minh rằng đơn hàng giả. “Nhân viên bảo vệ nói chắc chủ nhà không lấy đâu” chưa phải bằng chứng đủ để ghi người nhận từ chối nếu người đó không có quyền quyết định.

Các lý do chi tiết có thể là không có nhu cầu, không nhận vì sai hàng theo phản ánh, bao bì có dấu hiệu hư hỏng, không đồng ý khoản COD hoặc không có khả năng thanh toán lúc giao. Tuy nhiên, **thiếu tiền ngay lúc đó chưa mặc nhiên là từ chối**: người nhận có thể yêu cầu hẹn lại và chưa từ bỏ việc nhận hàng. BA cần cùng vận hành định nghĩa cách ghi nhận trường hợp trì hoãn thanh toán, thay vì ép mọi tình huống vào mã “khách từ chối”.

Nếu hàng có dấu hiệu hư hỏng, có thể đồng thời tồn tại hai hồ sơ: kết quả từ chối của lần giao và ngoại lệ tình trạng hàng. Không được chỉ chọn “từ chối” rồi làm mất yêu cầu kiểm tra hư hỏng.

### 2.3. Không thể tiếp cận

Đây là trường hợp có một trở ngại ngăn người giao tiếp cận điểm giao đã thỏa thuận hoặc thực hiện việc bàn giao tại điểm đó. Kết quả không đủ căn cứ để kết luận người nhận vắng mặt hay từ chối.

Ví dụ:

- Đường vào điểm giao bị chặn; không có lối tiếp cận được phép phù hợp với tuyến hiện tại.
- Tòa nhà yêu cầu thủ tục ra vào chưa hoàn tất và không cho người giao tiếp cận điểm bàn giao đã thỏa thuận.
- Khu vực giao tạm dừng tiếp nhận hàng trong khoảng thời gian thực hiện.
- Thông tin địa chỉ không đủ để xác định điểm giao, sau khi đã thực hiện bước xác minh theo quy trình.

“Địa chỉ không đủ thông tin” có thể là một nhóm riêng trong bộ mã của doanh nghiệp. Nếu hệ thống đặt nó dưới nhóm không thể tiếp cận, phải có mã con và quy trình xác minh địa chỉ riêng; không ghi rằng người giao đã đến đúng địa chỉ khi chưa xác định được điểm đến.

Điểm giao thỏa thuận rất quan trọng. Nếu hợp đồng quy định giao tại quầy nhận hàng ở tầng trệt, việc không được lên căn hộ không phải là không thể tiếp cận khi quầy đó vẫn hoạt động và được phép nhận. Ngược lại, không được tự để hàng ở quầy nếu quầy không có quyền nhận thay.

### Bảng so sánh nhanh

| Câu hỏi | Không gặp người nhận | Từ chối nhận | Không thể tiếp cận |
|---|---|---|---|
| Đã xác định được người có quyền quyết định nhận? | Có thể chưa, hoặc biết họ đang vắng | Phải xác định đủ theo quy định | Có thể có hoặc chưa |
| Có phát biểu rõ ràng không nhận? | Không | Có | Không phải điều kiện của nhóm này |
| Trở ngại chính của lần giao | Không có người có quyền nhận sẵn sàng tại thời điểm thực hiện | Có quyết định không nhận đối với phạm vi hàng xác định | Chưa thể tiếp cận hoặc bàn giao tại điểm được phép |
| Điều cần xác minh tiếp | Khả năng liên hệ, người nhận thay, thời gian giao lại | Chủ thể từ chối, phạm vi, lý do, chỉ dẫn xử lý | Vị trí, quyền vào, điều kiện tiếp cận, phương án hợp lệ |
| Không được suy diễn thành | Người nhận hủy đơn | Đơn đã được hủy thương mại hoặc đã hoàn vật lý | Người nhận vắng mặt hoặc cố tình không nhận |

## 3. Quy trình ra quyết định và bộ mã lý do

Một bộ mã tốt cho phép hai nhân viên dùng cùng dữ kiện đi đến cùng kết quả. Bộ mã chỉ gồm “thất bại” và một ô ghi chú tự do sẽ khó hỗ trợ điều phối, khiếu nại và đo lường nguyên nhân.

### 3.1. Luồng ra quyết định theo dữ kiện

1. **Xác định phạm vi:** mã vận đơn, mã từng kiện, mã lần giao và người đang chịu trách nhiệm giữ kiện.
2. **Kiểm tra kết quả thực tế:** có kiện nào đã bàn giao hợp lệ không? Nếu có, ghi nhận đúng phạm vi thành công trước; không đánh dấu thất bại cho kiện đã giao.
3. **Kiểm tra quyết định từ chối:** có bằng chứng hợp lệ từ người có quyền quyết định không nhận không? Nếu có, ghi từ chối cho đúng phạm vi, kể cả khi quyết định được xác nhận trước lúc đến điểm theo quy trình được phép.
4. **Nếu chưa có từ chối hợp lệ, kiểm tra trở ngại tiếp cận:** có vật cản hoặc điều kiện vận hành cụ thể ngăn tiếp cận điểm giao thỏa thuận không? Nếu có, ghi không thể tiếp cận và mã chi tiết.
5. **Nếu tiếp cận được, kiểm tra người nhận:** không có người được phép nhận hoặc người nhận đang vắng thì ghi không gặp người nhận theo điều kiện tính lần giao.
6. **Nếu chưa đủ căn cứ:** để hồ sơ chờ bổ sung hoặc chuyển điều phối. Không ép chọn một trong ba nhóm chỉ để đóng tuyến.

Luồng trên không phải thứ tự ưu tiên để xóa các sự kiện khác. Nếu ban đầu không vào được cổng nhưng sau đó người nhận liên hệ và từ chối rõ ràng, nhật ký vẫn giữ sự kiện bị chặn. Kết quả cuối của lần giao phản ánh diễn biến đã được xác minh sau cùng, theo quy tắc chốt và sửa kết quả. Ngược lại, nếu cuộc gọi đến sau chỉ là một ghi chú chưa được xác thực, không được dùng nó thay thế kết quả đã xác nhận.

### 3.2. Ví dụ bộ mã minh họa

Các mã dưới đây phục vụ phân tích, không phải tiêu chuẩn bắt buộc cho mọi đơn vị vận chuyển.

| Nhóm | Mã lý do minh họa | Điều kiện sử dụng | Dữ liệu bổ sung quan trọng |
|---|---|---|---|
| Không gặp người nhận | `ABSENT_AT_POINT` | Đã tiếp cận đúng điểm nhưng không có người được quyền nhận | Bằng chứng đến điểm, kết quả liên hệ |
| Không gặp người nhận | `RECIPIENT_AWAY` | Người nhận xác nhận đang vắng, chưa nhận được trong lượt này | Tham chiếu liên hệ, yêu cầu thời gian khác nếu có |
| Từ chối nhận | `REFUSED_NO_NEED` | Người có quyền nhận xác nhận không còn nhu cầu và không nhận | Vai trò người từ chối, phạm vi kiện |
| Từ chối nhận | `REFUSED_COD_DISPUTE` | Người nhận không chấp nhận nhận hàng vì bất đồng khoản COD | Khoản được yêu cầu thu, phản ánh của người nhận, hồ sơ xác minh |
| Từ chối nhận | `REFUSED_CONDITION` | Người nhận từ chối do phản ánh tình trạng hàng | Tham chiếu bằng chứng tình trạng, hồ sơ ngoại lệ liên quan |
| Không thể tiếp cận | `ACCESS_RESTRICTED` | Điểm giao bị giới hạn quyền vào hoặc bàn giao | Điểm bị chặn, điều kiện cần để vào, kết quả liên hệ |
| Không thể tiếp cận | `ROUTE_BLOCKED` | Lối tiếp cận bị gián đoạn thực tế | Khu vực, thời điểm, phương án đã được điều phối xem xét |
| Không thể tiếp cận | `ADDRESS_UNRESOLVED` | Chưa xác định được điểm giao sau bước xác minh quy định | Phần địa chỉ thiếu hoặc mâu thuẫn, kết quả xác minh |

Mỗi mã cần có định nghĩa, ví dụ đúng, ví dụ không được dùng, yêu cầu bằng chứng, chủ thể được chọn mã và tác động xử lý tiếp. Trường “khác” nếu tồn tại phải có ghi chú và được rà soát định kỳ; không nên trở thành mã phổ biến nhất.

### 3.3. Không đánh đồng nguyên nhân với trách nhiệm

Kết quả lần giao mô tả sự kiện. Trách nhiệm và chi phí có thể cần điều tra thêm. Một tuyến đường bị chặn không tự động chứng minh bên vận chuyển được miễn mọi trách nhiệm. Một ghi nhận “không gặp” không tự động cho phép thu phí giao lại. Quy tắc tính phí, tính cam kết thời gian và tính số lần giao phải được đặc tả riêng theo thỏa thuận dịch vụ.

## 4. Dữ liệu và bằng chứng cần giữ cho một lần giao không thành

Không cần lưu nhiều dữ liệu nhất có thể. Cần lưu đủ dữ liệu để tái dựng quyết định, đối chiếu vật lý và giải quyết tranh chấp trong phạm vi được phép.

| Nhóm dữ liệu | Nội dung tối thiểu cần cân nhắc | Mục đích nghiệp vụ |
|---|---|---|
| Định danh | Mã sự kiện, mã lần giao, mã phân công, vận đơn, danh sách kiện bị tác động | Tránh áp nhầm kết quả hoặc gộp nhầm các lượt |
| Thực hiện | Người ghi nhận, đơn vị, thời điểm xảy ra thực tế, thời điểm hệ thống nhận | Phân biệt diễn biến ngoài thực tế với thứ tự đồng bộ |
| Tiếp cận | Điểm giao thỏa thuận, tham chiếu đến điểm hoặc trở ngại cụ thể | Phân biệt vắng người với chưa tiếp cận được |
| Liên hệ | Kênh, thời điểm, kết quả, vai trò người liên hệ; tham chiếu bằng chứng được phép | Chứng minh nội dung và chủ thể của phản hồi |
| Kết quả | Nhóm, mã lý do, phạm vi kiện, ghi chú dữ kiện | Phục vụ quyết định tiếp và báo cáo nhất quán |
| Hàng hóa | Kiện còn giữ, tình trạng quan sát được, điểm dự kiến bàn giao về | Kiểm soát thất lạc và trách nhiệm giữ hàng |
| COD | Khoản phải thu theo phạm vi hợp lệ, khoản thực thu, tham chiếu giao dịch nếu có | Không cộng tiền chỉ vì đã quét một kết quả |
| Kiểm soát | Trạng thái đủ bằng chứng, người duyệt ngoại lệ, sự kiện được đính chính | Giữ lịch sử và ngăn sửa kết quả không có căn cứ |

### Nguyên tắc sử dụng bằng chứng

- Nhật ký cuộc gọi ghi “không trả lời” chỉ chứng minh kết quả liên hệ đó, không tự chứng minh đã đến điểm hoặc bị từ chối.
- Ảnh chụp kiện vẫn còn trên xe không đủ chứng minh lý do không giao được.
- Bằng chứng giao hàng thành công, thường gọi là POD, phải gắn đúng người nhận và đúng kiện. Bằng chứng của lần giao thất bại không được hiển thị như POD thành công.
- Với từ chối qua điện thoại hoặc tin nhắn, yêu cầu xác minh và lưu bằng chứng phải theo chính sách đã thống nhất. Không tự giả định mọi cuộc gọi đều được ghi âm hay mọi lời nói đều được lưu làm chứng cứ.
- Chỉ thu thập thông tin cần thiết, phân quyền xem và quy định thời hạn lưu. Không yêu cầu nhân viên chụp khuôn mặt, giấy tờ hoặc nội dung riêng tư không cần cho việc chứng minh nghiệp vụ.

### Ví dụ bản ghi kết quả

```yaml
attempt_id: LG-2207-01
assignment_id: PC-2207
waybill_id: VD-2207
parcel_ids:
  - K-2207-A
occurred_at: '2026-05-12T14:20:00+07:00'
received_at: '2026-05-12T14:42:00+07:00'
outcome_group: RECIPIENT_NOT_AVAILABLE
reason_code: RECIPIENT_AWAY
contact_reference: LH-882
contact_role: RECIPIENT
contact_result: 'Người nhận báo đang vắng, đề nghị trao đổi lịch khác'
custody_after_event: COURIER
cod_collected_vnd: 0
evidence_references:
  - EV-2207-ARRIVAL
event_id: EV-RESULT-2207-01
```

Bản ghi minh họa không có trường “đã hủy đơn” hoặc “đã nhập kho” vì hai việc đó chưa xảy ra. Trường thời gian nhận muộn hơn thời gian thực tế giúp nhận diện đồng bộ chậm, không phải tạo thêm một lần giao.

## 5. Quy tắc chuyển trạng thái và trách nhiệm xử lý tiếp

Các tên trạng thái dưới đây là mô hình minh họa. BA cần ánh xạ sang trạng thái thực của doanh nghiệp, nhất là khi hệ thống tách trạng thái vận chuyển, tình trạng kiện và trạng thái đối soát tiền.

```mermaid
flowchart TD
    A["Đang giao trong LG-01"] --> B{"Kiểm tra căn cứ của kết quả"}
    B -->|Không gặp người nhận| C["Chờ xác minh hoặc kế hoạch giao lại"]
    B -->|Từ chối nhận| D["Chờ xử lý từ chối hoặc chỉ dẫn người gửi"]
    B -->|Không thể tiếp cận| E["Chờ xử lý điều kiện tiếp cận"]
    B -->|Chưa đủ căn cứ| F["Bổ sung bằng chứng hoặc chuyển duyệt ngoại lệ"]
    C --> G["Điều phối duyệt quyết định giao lại"]
    G --> H["Phân công LG-02 và giữ nguyên lịch sử LG-01"]
    A -.-> I["Theo dõi độc lập người đang giữ kiện chưa giao"]
    I --> J["Bàn giao và xác nhận nhận thực tế"]
    J --> K["Điểm khai thác nhận trách nhiệm giữ kiện"]
```

Sơ đồ áp dụng cho phạm vi kiện chưa giao; kiện đã có POD hợp lệ giữ kết quả thành công riêng. Các nhánh kết quả không tự chuyển trách nhiệm giữ kiện: nhánh bàn giao chỉ hoàn tất khi có xác nhận thực tế.

### 5.1. Điều kiện để chốt kết quả

Một kết quả hợp lệ cần thỏa các điều kiện đã được thống nhất, chẳng hạn:

- Lần giao và danh sách kiện có tồn tại, thuộc phân công phù hợp hoặc có điều chỉnh phân công được ghi nhận.
- Kiện chưa được giao thành công hợp lệ trong cùng phạm vi mà kết quả thất bại định áp vào.
- Mã lý do phù hợp với dữ kiện và có đủ tham chiếu bằng chứng bắt buộc.
- Người ghi nhận có quyền; ngoại lệ ngoài quy trình có người duyệt.
- Thời điểm sự kiện, liên hệ và quét mã không mâu thuẫn đến mức không thể xác định kết quả.
- Khoản COD thực thu, nếu có, không bị bỏ qua hoặc tự quy về không để khớp nhãn thất bại.

Nếu thiếu điều kiện, hồ sơ có thể được tiếp nhận vào nhật ký nhưng chưa được dùng làm kết quả đã xác nhận để tính cam kết hoặc phát sinh quyết định hoàn. “Đã nhận dữ liệu” và “đã chấp nhận kết quả nghiệp vụ” là hai việc khác nhau.

### 5.2. Việc tiếp theo theo từng nhóm

| Nhóm kết quả | Người hoặc bộ phận thường xử lý | Việc cần làm rõ trước quyết định tiếp |
|---|---|---|
| Không gặp người nhận | Điều phối, chăm sóc khách hàng theo phân công | Khi nào có người nhận, có được nhận thay không, địa chỉ có đúng không, số lượt còn được phép |
| Từ chối nhận | Bộ phận xử lý ngoại lệ, chăm sóc người gửi | Xác thực phản hồi, toàn phần hay một phần, có tranh chấp hàng/COD không, quy tắc chờ hay hoàn |
| Không thể tiếp cận | Điều phối, điểm khai thác hoặc người phụ trách địa bàn | Trở ngại còn tồn tại không, có thể giao ở điểm khác được phép không, có cần đổi lịch/tuyến không |

Không mặc định “từ chối là hoàn ngay” hoặc “không gặp thì tự giao lại ngày mai”. Giới hạn số lượt, khoảng chờ, quyền đổi địa chỉ, điều kiện yêu cầu ý kiến người gửi và điều kiện vào luồng hoàn đều là chính sách cần xác nhận. Nhân viên giao không được tự thay đổi địa chỉ hay đặt hàng tại nơi khác chỉ để hoàn thành tuyến.

### 5.3. Kiểm soát kiện chưa giao khi kết thúc tuyến

Kết quả giao và bàn giao cuối tuyến phải đối chiếu được:

1. Danh sách kiện đã xuất cho người giao.
2. Danh sách đã giao có bằng chứng hợp lệ.
3. Danh sách chưa giao, kèm kết quả và lý do theo từng kiện.
4. Danh sách thực nhận lại tại điểm khai thác, kèm chênh lệch.

Nếu một kiện được ghi “không thể tiếp cận” nhưng không được quét nhận về, hệ thống không được coi việc giữ hàng đã hoàn tất. Cần mở ngoại lệ thiếu bàn giao và xác định người đang chịu trách nhiệm. Kết quả thất bại đúng không làm biến mất chênh lệch vật lý.

## 6. Các tình huống dễ làm sai dữ liệu

### 6.1. Một vận đơn nhiều kiện, kết quả khác nhau

Giả sử dịch vụ cho phép giao tách theo kiện và COD đã được người gửi xác nhận theo từng kiện:

| Kiện | COD được phép thu | Kết quả trong LG-01 | Tiền thực thu |
|---|---:|---|---:|
| K-A | 300.000 đồng | Giao thành công | 300.000 đồng |
| K-B | 200.000 đồng | Người nhận từ chối do không còn nhu cầu | 0 đồng |

Kết quả đúng:

- `K-A` giữ trạng thái giao thành công, có POD và khoản thu 300.000 đồng.
- `K-B` có kết quả từ chối trong `LG-01`, vẫn được quản lý trách nhiệm giữ kiện cho đến khi bàn giao tiếp.
- Vận đơn thể hiện giao một phần; tổng COD thực thu của lượt là 300.000 đồng, không phải 500.000 đồng và cũng không phải 0 đồng.
- Phần COD 200.000 đồng chưa thu được theo kết quả từ chối không tự động trở thành tiền người giao phải nộp. Cách điều chỉnh khoản phải thu của phần hàng đó phải theo quy trình.

Không được tự phân bổ COD theo cân nặng, số kiện hoặc chia đều nếu hồ sơ chỉ có một khoản COD chung và chưa có quy tắc tách. Trường hợp đó cần chặn giao tách hoặc yêu cầu chỉ dẫn được phép trước khi bàn giao một phần.

### 6.2. Quét trùng hoặc bấm gửi nhiều lần

Thiết bị có thể gửi lại cùng một kết quả vì mất phản hồi xác nhận. Nếu `event_id` và nội dung không đổi, hệ thống nên nhận diện đó là gửi lại của cùng sự kiện:

- Không tạo thêm lần giao.
- Không tăng số lần thất bại.
- Không gửi thêm yêu cầu giao lại hay tạo thêm hồ sơ hoàn.
- Không cộng hoặc trừ COD thêm lần nữa.
- Trả về kết quả tiếp nhận đã có để người giao biết dữ liệu không bị mất.

Nếu cùng mã sự kiện nhưng nội dung khác, đây không còn là một bản gửi lại bình thường; cần báo xung đột. Hai mã sự kiện khác nhau nhưng giống thời điểm và kiện cũng không nên bị xóa tự động chỉ dựa vào vẻ ngoài giống nhau: có thể là hai thao tác khác nhau hoặc một lần gửi trùng do lỗi thiết bị. Quy tắc phát hiện nghi trùng phải chuyển được hồ sơ cho người xử lý và giữ dấu vết.

### 6.3. Sự kiện đến sai thứ tự do mất kết nối

Ví dụ cùng `LG-01`:

| Thời điểm xảy ra | Thời điểm nhận trên hệ thống | Sự kiện |
|---|---|---|
| 14:10 | 14:40 | Quét đến điểm giao |
| 14:16 | 14:41 | Ghi nhận người nhận đang vắng |
| 15:05 | 15:06 | Điểm khai thác quét nhận lại kiện |

Nếu hệ thống nhận theo thứ tự trên, vẫn phải kiểm tra liên kết và tính hợp lệ của chuỗi. Nếu bản ghi 14:16 lại đồng bộ sau 15:06, không được kéo trạng thái giữ kiện từ “điểm khai thác” trở về “người giao” chỉ vì đó là bản ghi vừa nhận.

Đối với một lần giao `LG-02` đã thành công vào ngày sau, bản ghi thất bại của `LG-01` đến muộn chỉ bổ sung lịch sử `LG-01`. Nó không được ghi đè kết quả thành công của `LG-02`. Mã lần giao, thời gian thực tế, thứ tự nghiệp vụ và quan hệ bàn giao quan trọng hơn nguyên tắc đơn giản “bản cập nhật cuối cùng thắng”.

Thời gian trên thiết bị cũng có thể sai. Khi dấu thời gian mâu thuẫn với phân công, bằng chứng liên hệ hoặc bàn giao, cần gắn cờ xác minh thay vì tin tuyệt đối vào đồng hồ thiết bị. Màn hình ngoại tuyến phải cho người giao thấy kết quả đang chờ đồng bộ, không khiến họ hiểu nhầm rằng điều phối đã nhận và duyệt.

### 6.4. Sửa nhầm lý do sau khi đã chốt

Một nhân viên chọn “từ chối nhận” nhưng nhật ký liên hệ chỉ cho thấy người nhận đang vắng. Cách xử lý đúng là đính chính có tham chiếu kết quả cũ, người yêu cầu, người duyệt nếu cần và lý do sửa. Không xóa dấu vết ban đầu.

Sau đính chính, hệ thống phải tính lại các tác động liên quan trong phạm vi được phép: nhóm nguyên nhân, hàng chờ xử lý, chỉ số báo cáo và quyết định chưa thực hiện. Nếu đã có quyết định hoàn hoặc thông báo gửi đi, phải tạo việc rà soát tác động chứ không giả định sửa nhãn là đã thu hồi được mọi hành động ngoài thực tế.

### 6.5. COD không khớp với kết quả giao

Với một kiện thất bại hoàn toàn và chưa có thanh toán hợp lệ, COD thực thu thường là 0. Tuy nhiên, không được ép về 0 nếu có giao dịch thực tế cần xác minh, ví dụ người nhận đã chuyển tiền nhưng việc bàn giao chưa hoàn thành.

Cần tách ba loại chênh lệch:

- **Chênh lệch nghĩa vụ thu:** khoản được yêu cầu thu không đúng hồ sơ được phép; cần xác minh trước khi yêu cầu người nhận trả.
- **Chênh lệch kết quả và giao dịch:** kết quả là thất bại nhưng có tiền đã thu hoặc giao dịch chờ xác nhận; phải mở ngoại lệ, không tự ghi đã giao.
- **Chênh lệch tiền nộp:** các giao dịch thực thu hợp lệ không khớp bảng kê và khoản người giao đã nộp; xử lý ở đối soát, không sửa lý do thất bại để làm cân tiền.

Trong ví dụ giao tách ở trên, nếu người giao nộp 280.000 đồng trong khi bảng kê tiền mặt thực thu hợp lệ là 300.000 đồng, chênh lệch cần xác minh là 20.000 đồng. Khoản COD 200.000 đồng chưa thu của `K-B` không được cộng vào thiếu tiền nộp. Ví dụ này giả định toàn bộ 300.000 đồng là tiền mặt cần nộp, không có phí được khấu trừ hay giao dịch qua kênh khác.

## 7. Sản phẩm mẫu: từ phân loại đến chốt tuyến

Các dữ kiện và chính sách trong phần này là giả định học tập, không đại diện cho cam kết của một nhà vận chuyển cụ thể.

Đầu vào là bốn vận đơn dưới đây, mỗi vận đơn có một kiện được phân công trên tuyến `T-7`. Các mã chỉ là định danh học tập; bằng chứng liên hệ chỉ lưu tham chiếu và vai trò đã xác minh, không lưu số điện thoại hay nội dung riêng tư không cần thiết.

### Chính sách giả định của dịch vụ

- Mỗi lần giao có mã riêng. Điều phối duyệt việc mở lần giao tiếp theo.
- Một cuộc gọi không trả lời khi chưa đến điểm không đủ để chốt “không gặp người nhận”.
- Từ chối qua liên hệ từ xa có thể được tiếp nhận nếu đã xác minh người nhận và có tham chiếu bằng chứng theo quy định. Trường hợp này không bị ghi giả là đã đến điểm.
- Ghi nhận thất bại không tự động thay đổi trách nhiệm giữ kiện, hủy đơn hay phát lệnh hoàn.
- Các kiện trong tình huống đều là hàng hóa thông thường; không có điều kiện giao tách hoặc thanh toán trước đặc biệt.

### Dữ kiện

| Hồ sơ | Diễn biến |
|---|---|
| `VD-71`, kiện `K-71`, lần `LG-71-01` | Người giao quét đến đúng điểm lúc 09:10. Người nhận trả lời lúc 09:12 rằng đang đi làm, chưa có người nhận thay và đề nghị trao đổi lịch sau 18:00. Kiện vẫn trên xe. COD yêu cầu 450.000 đồng, chưa thu |
| `VD-72`, kiện `K-72`, lần `LG-72-01` | Người giao đến điểm lúc 09:40. Người nhận đã được xác minh nói không còn nhu cầu và không nhận. Tham chiếu liên hệ được lưu. Kiện chưa bàn giao, COD 320.000 đồng chưa thu |
| `VD-73`, kiện `K-73`, lần `LG-73-01` | Lúc 10:05, người giao gặp hạn chế ra vào tại cổng khu vực; điểm giao thỏa thuận nằm bên trong. Không có điểm nhận thay được cho phép. Cuộc gọi lúc 10:08 không có trả lời. Kiện chưa bàn giao, chưa thu COD |
| `VD-74`, kiện `K-74`, lần `LG-74-01` | Lúc 10:20, người giao gọi nhưng không có trả lời. Chưa có bằng chứng đến điểm hoặc ngoại lệ được duyệt; chưa chọn được lý do có đủ căn cứ |

### Bộ kết quả đầu ra hoàn chỉnh

| Phạm vi | Kết quả được chốt | Dữ kiện quyết định | Việc tiếp theo và điều không được suy diễn |
|---|---|---|---|
| `K-71`, `LG-71-01` | Không gặp người nhận, `RECIPIENT_AWAY` | Đến đúng điểm và người nhận xác nhận đang vắng, chưa có người nhận thay | Điều phối xác minh khả năng giao sau 18:00; chưa xác nhận lịch, không ghi khách từ chối; COD thực thu 0 đồng |
| `K-72`, `LG-72-01` | Từ chối nhận, `REFUSED_NO_NEED` | Người nhận đã xác minh quyết định không nhận kiện này | Chuyển hàng chờ xử lý từ chối theo dịch vụ; không tự hủy đơn hay xác nhận đã hoàn; COD thực thu 0 đồng |
| `K-73`, `LG-73-01` | Không thể tiếp cận, `ACCESS_RESTRICTED` | Cổng ngăn tới điểm thỏa thuận, không có điểm thay được phép | Điều phối xử lý quyền vào hoặc phương án hợp lệ; cuộc gọi không trả lời không đổi nhóm sang vắng người |
| `K-74`, `LG-74-01` | Chờ bổ sung căn cứ, chưa tính thất bại hợp lệ | Chỉ có cuộc gọi không trả lời, thiếu đến điểm hoặc ngoại lệ được duyệt | Chuyển xác minh hoạt động thực hiện; không tự tạo chứng cứ đến điểm để đóng hồ sơ |

### Hoàn tất dòng hàng và dòng tiền

1. **Chốt dữ liệu thực hiện:** mỗi kết quả đủ căn cứ gắn đúng mã lần giao, kiện và sự kiện; hồ sơ `LG-74-01` vẫn chờ xác minh. Cả bốn kiện chưa bàn giao cho người nhận và vẫn thuộc người giao, không có POD thành công.
2. **Nhận lại vật lý:** bổ sung diễn biến cuối tuyến: lúc 16:30, điểm khai thác quét nhận đủ `K-71` đến `K-74`, đối chiếu mã kiện và tình trạng trên bảng kê `BK-T7`, hai bên xác nhận bàn giao. Từ sự kiện này trách nhiệm giữ bốn kiện mới chuyển sang điểm khai thác; nhận về điểm khai thác không phải đã hoàn cho người gửi.
3. **Đối chiếu COD:** trong kịch bản này cả bốn hồ sơ đều được xác minh chưa thu tiền, không có giao dịch chờ xử lý. Bảng kê thực thu là 0 đồng, tiền thực nộp là 0 đồng, chênh lệch tiền nộp bằng 0. Các khoản 450.000 và 320.000 đồng chưa thu không được ghi là tiền mặt thiếu; không suy ra việc xóa nghĩa vụ COD cho những lần giao sau.
4. **Bàn giao việc xử lý:** điều phối nhận việc xác nhận lịch cho `K-71`, xử lý tiếp cận cho `K-73` và xác minh hồ sơ `K-74`; bộ phận ngoại lệ tiếp nhận `K-72`. Kết thúc tuyến vật lý không đồng nghĩa mọi ngoại lệ đã đóng. Chỉ mở mã lần giao mới sau khi có quyết định được duyệt.

### Điểm phân tích thiết kế và nhánh ngoại lệ

- **Theo từng kiện và lần giao:** kết quả của `K-72` không lây sang ba hồ sơ khác; lịch sử lần cũ vẫn được giữ khi có lượt mới. Cách này cũng mở rộng được cho vận đơn nhiều kiện mà không đánh dấu sai toàn bộ đơn hàng.
- **Tách kết quả, trách nhiệm giữ kiện và công việc tiếp theo:** ba lớp cập nhật bằng ba loại căn cứ khác nhau. Việc chọn một mã thất bại không thể thay thế xác nhận nhận hàng tại điểm khai thác hay phê duyệt giao lại.
- **Tách dữ kiện khỏi cam kết:** đề nghị sau 18:00 của `K-71` chưa là lịch đã hẹn; cuộc gọi không trả lời của `K-73` chưa là bằng chứng vắng người. Giữ ranh giới này tránh thông báo sai cho người gửi và người nhận.
- **Ngoại lệ gửi lại:** nếu thiết bị gửi lại cùng mã sự kiện và nội dung của `LG-72-01` ba lần, chỉ một kết quả nghiệp vụ được tính; COD thực thu vẫn là 0 đồng, không tạo thêm việc hoàn hoặc tăng số lượt.
- **Nhánh biên bàn giao độc lập:** nếu thay dữ kiện “nhận đủ” bằng “thiếu quét nhận `K-73`”, không chuyển trách nhiệm của kiện đó chỉ nhờ có nhãn thất bại. Giữ chủ thể đang chịu trách nhiệm, mở ngoại lệ thiếu bàn giao và xác minh vật lý; ba kiện đã bàn giao hợp lệ vẫn được ghi nhận riêng.

## 8. Tiêu chí nghiệm thu cần thể hiện trong đặc tả

Tiêu chí phải kiểm tra được cả hiển thị, lịch sử và tác động phía sau, không chỉ việc lưu thành công một mã lý do.

| Mã | Dữ kiện và hành động | Kết quả mong đợi |
|---|---|---|
| AC-01 | Người nhận đã xác minh báo đang vắng, chưa từ chối hàng; người giao chọn kết quả phù hợp | Lưu nhóm không gặp người nhận và tham chiếu liên hệ; không tạo kết luận người nhận hủy đơn |
| AC-02 | Chỉ có cuộc gọi không trả lời, thiếu điều kiện tính lần giao theo dịch vụ | Không chốt một lần giao thất bại hợp lệ; nêu rõ dữ liệu còn thiếu hoặc chuyển duyệt ngoại lệ |
| AC-03 | Điểm thỏa thuận bên trong khu vực đang bị hạn chế ra vào, không có chỗ nhận thay được phép | Lưu không thể tiếp cận, mã hạn chế quyền vào và dữ kiện trở ngại; không tự ghi người nhận vắng |
| AC-04 | Người có quyền nhận từ chối rõ ràng một kiện xác định, đủ bằng chứng | Lưu từ chối đúng kiện, đúng lần; tạo việc xử lý tiếp theo chính sách, không tự hủy đơn hoặc xác nhận đã hoàn |
| AC-05 | Người không có quyền nhận đưa ra nhận xét rằng chủ hàng không muốn nhận | Không chốt từ chối từ nhận xét này; lưu kết quả liên hệ và yêu cầu xác minh |
| AC-06 | Một kiện đã giao thành công, kiện khác bị từ chối trong dịch vụ được phép giao tách | Giữ POD và COD của kiện thành công; chỉ áp kết quả từ chối lên kiện còn lại; tổng hợp vận đơn là giao một phần |
| AC-07 | Cùng mã sự kiện và cùng nội dung được gửi lại nhiều lần | Chỉ một kết quả được tính; không tăng số lần giao, không tạo trùng việc xử lý hoặc bút toán COD |
| AC-08 | Cùng mã sự kiện nhưng nội dung khác với bản đã nhận | Báo xung đột, không âm thầm ghi đè; giữ dữ kiện để xác minh |
| AC-09 | Kết quả thất bại của lần trước đồng bộ sau khi lần mới đã giao thành công | Bổ sung lịch sử lần trước; không đổi kết quả mới nhất hợp lệ của kiện thành thất bại |
| AC-10 | Sự kiện thất bại ngoại tuyến đến sau sự kiện quét nhận về điểm khai thác | Không đưa trách nhiệm giữ kiện trở về người giao chỉ vì nhận bản ghi muộn |
| AC-11 | Kết quả thất bại nhưng có một giao dịch thu tiền liên quan | Mở ngoại lệ tiền và kết quả; không tự xóa tiền, không tự ghi đã giao, không đóng đối soát khi chưa rõ |
| AC-12 | Đính chính kết quả từ từ chối sang không gặp theo bằng chứng được duyệt | Giữ lịch sử cũ và lý do đính chính; cập nhật báo cáo và việc chờ xử lý, cảnh báo các quyết định đã phát sinh cần rà soát |
| AC-13 | Tuyến kết thúc, một kiện có kết quả thất bại nhưng thiếu xác nhận nhận về | Không coi đã bàn giao đủ; hiển thị chênh lệch kiện và chủ thể đang chịu trách nhiệm |

Đối với mỗi tiêu chí, cần thống nhất thêm thông báo nào gửi cho ai và vào thời điểm nào. Nội dung gửi cho người nhận hoặc người gửi phải phản ánh kết quả đã xác nhận, không biến một ghi chú chưa kiểm chứng thành lời khẳng định như “khách đã từ chối” hay “đã giao đủ”.

## 9. Câu hỏi BA cần chốt với vận hành

Trước khi đưa bộ mã vào sử dụng, cần có câu trả lời rõ cho các điểm sau. Đây là câu hỏi khai thác chính sách riêng của doanh nghiệp, không phải bộ câu hỏi tự kiểm tra có đáp án cố định:

1. Điểm giao thỏa thuận là cổng, quầy nhận hàng hay vị trí khác? Ai được quyền nhận thay và ai được quyền từ chối?
2. Điều kiện nào làm một lần thực hiện được tính là lần giao hợp lệ? Liên hệ từ xa có được chốt kết quả không, trong trường hợp nào?
3. “Không có tiền lúc giao”, “đề nghị đổi giờ” và “đề nghị đổi địa chỉ” được ghi nhận ra sao mà không biến thành từ chối sai?
4. Lý do chi tiết nào bắt buộc có bằng chứng? Ai được duyệt thiếu bằng chứng hoặc sửa kết quả đã chốt?
5. Có cho phép kết quả khác nhau theo từng kiện không? Nếu có, COD được xác định theo kiện bằng nguồn nào?
6. Sau mỗi nhóm thất bại, ai sở hữu việc xử lý, hạn xử lý là bao lâu và điều kiện nào mới được chuyển giao lại hoặc hoàn?
7. Sự kiện trùng, đến muộn, sai thời gian hoặc mâu thuẫn với POD được xử lý thế nào? Người vận hành nhìn thấy hồ sơ chờ xác minh ở đâu?
8. Khi đóng tuyến, danh sách chưa giao có khớp danh sách nhận lại và bảng kê COD không? Chênh lệch chuyển cho ai giải quyết?

Nếu theo dõi tỷ lệ nguyên nhân, mẫu số phải được ghi rõ: số kết quả thất bại đã xác nhận, số lần giao hợp lệ hay số vận đơn. Một vận đơn giao lại nhiều lần có thể có nhiều kết quả lịch sử. Không trộn số cuộc gọi, số lần gửi dữ liệu và số lần giao vào cùng một chỉ số; không dùng tỷ lệ “khách từ chối” để đánh giá con người khi chưa kiểm soát chất lượng phân loại.

## Lỗi thường gặp và cách sửa

| # | Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|---|
| 1 | Chọn “khách từ chối” sau cuộc gọi không trả lời | Suy diễn ý định từ kết quả liên hệ; báo cáo từ chối sai và có thể đẩy hàng vào luồng hoàn không đúng | Không trả lời → lưu sự kiện liên hệ; chỉ chốt nhóm kết quả khi đủ điều kiện thực hiện, riêng từ chối phải có quyết định từ đúng chủ thể |
| 2 | Bị chặn cổng nhưng ghi người nhận vắng | Không đối chiếu điểm giao thỏa thuận; điều phối đi xác minh người nhận thay vì gỡ trở ngại tiếp cận | Điểm thỏa thuận bên trong và không có điểm thay hợp lệ → ghi `ACCESS_RESTRICTED`, nêu điều kiện ra vào cần xử lý |
| 3 | Một kiện từ chối làm cả vận đơn thành thất bại | Gộp phạm vi vận đơn với kiện; mất POD và tính sai phần COD đã thu | Giữ kết quả từng kiện; nếu dịch vụ cho phép giao tách thì tổng hợp giao một phần, không chép lý do của một kiện sang tất cả |
| 4 | Ba lần gửi lại làm tăng ba lượt thất bại | Đếm bản tin thay cho sự kiện nghiệp vụ; sai giới hạn số lượt và tạo trùng việc xử lý | Cùng `event_id` và nội dung → trả kết quả đã có, không tăng lượt hay tiền; cùng mã nhưng khác nội dung → báo xung đột |
| 5 | Bản ghi thất bại cũ đến muộn ghi đè lần mới đã giao | Dùng thứ tự nhận dữ liệu làm thứ tự nghiệp vụ; kiện đã giao bị kéo về thất bại | Gắn đúng mã lần giao, kiểm tra chuỗi và POD; dữ liệu cũ chỉ bổ sung lịch sử, trường hợp mâu thuẫn chuyển xác minh |
| 6 | Chọn thất bại là tự ghi kiện đã về bưu cục | Nhầm kết quả lần giao với bàn giao vật lý; không ai chịu trách nhiệm khi thiếu kiện | Chỉ chuyển trách nhiệm giữ kiện sau xác nhận bàn giao đúng mã kiện và bảng kê; thiếu quét nhận phải mở ngoại lệ |
| 7 | Gộp COD chưa thu với thiếu tiền nộp, hoặc xóa khoản đã thu để khớp thất bại | Không tách nghĩa vụ thu, thực thu và thực nộp; đối soát sai và che mất giao dịch cần xử lý | Đối chiếu ba khoản riêng theo kênh tiền; tiền mặt thiếu = tiền mặt phải nộp hợp lệ trừ thực nộp; khoản thu nhưng chưa giao phải mở ngoại lệ |
| 8 | Ghi đè lý do cũ mà không có dấu vết đính chính | Chỉ giữ một nhãn hiện tại; mất căn cứ giải quyết khiếu nại và không rà soát được quyết định đã phát sinh | Tạo đính chính tham chiếu bản cũ, căn cứ, người yêu cầu và thẩm quyền duyệt; tính lại báo cáo, việc chờ xử lý và rà soát quyết định đã thực hiện |

## Bài thực hành

Các bài độc lập với nhau và với sản phẩm mẫu; mọi mã, số tiền và chính sách dưới đây là dữ kiện giả định học tập. Không suy ra số lần giao tối đa hoặc quyền hoàn hàng của nhà vận chuyển thực tế.

### Bài 1. Phân loại từ dữ kiện trực tiếp

**Đầu vào:** ba kiện độc lập, mỗi kiện có một lần giao hợp lệ và chưa thu COD. `BT1-A` đã đến đúng điểm; người nhận đã xác minh báo đang đi vắng, chưa có người nhận thay. `BT1-B` đã đến điểm; người nhận đã xác minh nói rõ không còn nhu cầu và không nhận kiện. `BT1-C` bị chặn tại cổng, điểm giao thỏa thuận ở bên trong, không có điểm nhận thay được phép; cuộc gọi không trả lời. Các bằng chứng nêu trên đều có tham chiếu hợp lệ; kiện vẫn do người giao giữ.

**Yêu cầu đầu ra:** lập bảng ba dòng gồm nhóm kết quả, dữ kiện quyết định và một việc điều phối phải xử lý tiếp cho mỗi kiện. Nêu có được tự chuyển kiện sang “đã hoàn” hay không.

### Bài 2. Gửi lại và đồng bộ sai thứ tự

**Đầu vào:** kiện `BT2-A` có `LG-BT2-01` ngày D1: đến điểm lúc 14:00 và chốt không gặp lúc 14:05 với đủ căn cứ. Sự kiện kết quả `E-BT2-01` nằm ngoại tuyến. Cuối D1 kiện được điểm khai thác nhận lại có xác nhận. Ngày D2, `LG-BT2-02` được duyệt và đã giao thành công lúc 10:00, có POD hợp lệ, không COD. Lúc 10:30 ngày D2, hệ thống nhận ba bản giống hệt nhau của `E-BT2-01`; lúc 10:31 nhận thêm bản cùng mã nhưng đổi nội dung thành từ chối, không có yêu cầu đính chính. Đồng hồ và phân công đã được kiểm chứng, không có bằng chứng nào phủ nhận POD D2.

**Yêu cầu đầu ra:** xác định số kết quả được ghi vào lịch sử D1, trạng thái hiện tại của kiện, cách xử lý bản 10:31 và tác động được phép lên việc giao lại. Viết hai tiêu chí Given–When–Then cho bản đến muộn và bản xung đột.

### Bài 3. Giao một phần và đối soát COD

**Đầu vào:** vận đơn `VD-BT3` có `BT3-A` và `BT3-B`, dịch vụ cho phép giao tách, COD đã xác nhận theo kiện lần lượt 260.000 và 160.000 đồng. Trong `LG-BT3-01`, `BT3-A` giao hợp lệ, có POD, thu tiền mặt đúng 260.000 đồng; `BT3-B` bị người có quyền nhận từ chối rõ ràng vì không còn nhu cầu, không thu tiền. Cuối tuyến điểm khai thác nhận lại `BT3-B` có xác nhận, người giao nộp 250.000 đồng. Không có phí được khấu trừ, tiền đầu kỳ, giao dịch khác hoặc khoản nộp trước.

**Yêu cầu đầu ra:** lập kết quả từng kiện và tổng hợp vận đơn; tính COD thực thu, phần COD chưa thu và chênh lệch tiền nộp. Nêu người đang giữ `BT3-B`, việc phải mở để xử lý chênh lệch và một thao tác sửa kết quả bị cấm.

### Bài 4. Thiết kế xử lý từ chối có giao dịch tiền

**Đầu vào:** `BT4-A`, vận đơn `VD-BT4`, lần giao `LG-BT4-01`, là hàng thông thường có COD 180.000 đồng. Dịch vụ cho phép người nhận chuyển khoản vào tài khoản doanh nghiệp khi giao, nhưng chỉ có giao dịch tiền thì chưa đủ xác nhận giao hàng. Lúc 11:00 người nhận đã xác minh chuyển khoản đủ 180.000 đồng, giao dịch `TX-BT4` được xác nhận. Trước khi nhận hàng, họ phát hiện vỏ kiện móp và tuyên bố không nhận; chưa có bàn giao hay POD. Có tham chiếu phản hồi và ảnh tình trạng kiện không lộ người hoặc giấy tờ. Lúc 11:20, điểm khai thác nhận lại kiện bằng quét mã và xác nhận bảng kê. Chưa có quyết định xử lý tiền; hoàn tiền cần quy trình riêng được duyệt, không có tiền mặt qua tay người giao.

**Yêu cầu đầu ra:** viết bộ bốn quy tắc bao phủ kết quả giao, ngoại lệ tình trạng, trách nhiệm giữ kiện và xử lý giao dịch; kèm bốn tiêu chí Given–When–Then tương ứng. Xác định việc nào được ghi nhận ngay, việc nào phải chờ duyệt và tiền mặt người giao phải nộp.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1:** bảng phân loại và việc xử lý tiếp:

   | Kiện | Nhóm kết quả | Dữ kiện quyết định | Việc xử lý tiếp |
   |---|---|---|---|
   | `BT1-A` | Không gặp người nhận | Người nhận xác nhận đang vắng, chưa có người nhận thay | Điều phối xác minh thời gian có thể nhận |
   | `BT1-B` | Từ chối nhận | Có quyết định không nhận rõ ràng từ đúng chủ thể | Chuyển xử lý từ chối hoặc chỉ dẫn người gửi |
   | `BT1-C` | Không thể tiếp cận | Cổng ngăn tới điểm được phép và không có điểm thay hợp lệ | Điều phối làm rõ quyền vào hoặc điểm thay được duyệt |

   Cuộc gọi không trả lời ở `BT1-C` không chứng minh vắng người, vì chưa tiếp cận được điểm thỏa thuận. Không kiện nào được tự ghi đã hoàn vì chưa có quyết định và dòng bàn giao hoàn thực tế.

2. **Bài 2:** ba bản giống nhau chỉ ghi một kết quả không gặp trong `LG-BT2-01`; không tạo thêm lượt. Kiện hiện đã giao theo `LG-BT2-02`, không kéo trách nhiệm về người giao của lượt D1 và không mở thêm lịch giao lại chỉ do dữ liệu cũ. Bản 10:31 là xung đột, phải giữ dấu vết và chuyển xác minh, không âm thầm đổi sang từ chối. **AC đến muộn:** Given POD hợp lệ của D2, When nhận sự kiện thất bại D1 có căn cứ, Then bổ sung lịch sử D1 mà giữ kết quả đã giao D2, không tạo việc giao lại. **AC xung đột:** Given `E-BT2-01` đã được tiếp nhận, When cùng mã đến với nội dung khác và không có đính chính hợp lệ, Then báo xung đột, giữ bản đã chấp nhận và không phát sinh tác động xử lý mới. Lý do là số bản truyền và thứ tự nhận không phải số lần giao hoặc thứ tự xảy ra nghiệp vụ.

3. **Bài 3:** `BT3-A` đã giao với POD và COD 260.000 đồng; `BT3-B` từ chối trong lượt này, hiện do điểm khai thác giữ sau bàn giao. Vận đơn giao một phần, chưa phải đã giao đủ hay đã hoàn phần còn lại. Thực thu 260.000 đồng; COD chưa thu 160.000 đồng; tiền mặt phải nộp 260.000 đồng, đã nộp 250.000 đồng nên thiếu cần xác minh **10.000 đồng**. Mở ngoại lệ đối soát tiền nộp, không cộng 160.000 đồng chưa thu vào tiền mặt thiếu và không sửa `BT3-A` thành thất bại để cân tiền. Nghĩa vụ COD phần chưa giao chờ xử lý theo dịch vụ, không mặc nhiên được xóa.

4. **Bài 4:** bộ quy tắc và tiêu chí có thể trình bày như sau:

   | Quy tắc | Tiêu chí nghiệm thu Given–When–Then |
   |---|---|
   | R1: Ghi `REFUSED_CONDITION` cho đúng kiện/lần, không có POD thành công | Given người nhận đã xác minh từ chối trước khi nhận, When chốt kết quả với tham chiếu phản hồi, Then lưu từ chối đúng phạm vi, không ghi đã giao chỉ vì có thanh toán |
   | R2: Mở hồ sơ kiểm tra tình trạng, liên kết ảnh và kết quả từ chối | Given có phản ánh vỏ kiện móp và ảnh hợp lệ, When lưu kết quả từ chối, Then giữ một ngoại lệ tình trạng riêng chờ kiểm tra, không kết luận trách nhiệm bồi thường từ ảnh |
   | R3: Chuyển trách nhiệm giữ kiện tại bàn giao 11:20 | Given quét nhận và xác nhận bảng kê khớp `BT4-A`, When điểm khai thác xác nhận nhận lại, Then điểm khai thác là chủ thể giữ kiện; kết quả thất bại không thay thế sự kiện bàn giao |
   | R4: Giữ `TX-BT4` là giao dịch đã nhận 180.000 đồng, mở ngoại lệ tiền–kết quả | Given tiền vào tài khoản doanh nghiệp nhưng chưa giao hàng, When đối chiếu kết quả từ chối, Then không xóa tiền, không tự tạo POD hay tự hoàn tiền; giao việc xác minh và chờ quyết định theo quy trình tiền |

   Kết quả, liên kết bằng chứng, ngoại lệ và bàn giao đã đủ căn cứ được ghi nhận ngay; quyết định kiểm tra trách nhiệm, xử lý tiếp hàng và hoàn tiền phải theo đúng thẩm quyền. Tiền mặt người giao phải nộp cho ca này là **0 đồng**, vì 180.000 đồng đi qua tài khoản doanh nghiệp, không phải tiền mặt đã thu. Dòng tiền vẫn còn ngoại lệ phải giải quyết, không được coi là đã đối soát đóng chỉ vì tiền mặt khớp.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một kết quả từ chối nhận chưa đủ để kết luận đơn hàng đã hủy hoặc kiện đã hoàn cho người gửi?
2. Điểm giao thỏa thuận ở quầy tầng trệt thay vì căn hộ làm thay đổi cách xét “không thể tiếp cận” như thế nào?
3. Ảnh cổng nhà và quét đến điểm có chứng minh người nhận đã từ chối hay không? Còn thiếu yếu tố nào?
4. Người nhận nói “hiện chưa đủ tiền, tôi vẫn muốn nhận, xin đổi giờ” có mặc nhiên là từ chối nhận không? BA cần làm rõ điều gì?
5. Tại sao giữ cả thời điểm xảy ra và thời điểm nhận dữ liệu vẫn chưa đủ để tự động chấp nhận mọi bản ghi ngoại tuyến?
6. Khi người nhận từ chối do phản ánh kiện hư hỏng, vì sao cần giữ cả kết quả từ chối lẫn hồ sơ tình trạng hàng?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. **Câu 1:** từ chối mô tả kết quả của một lần giao trên phạm vi kiện xác định. Hủy đơn là quyết định thương mại, còn hoàn cho người gửi cần điều kiện xử lý và bàn giao vật lý; ba việc có thẩm quyền và bằng chứng khác nhau.
2. **Câu 2:** phải xét khả năng bàn giao tại quầy nếu đó là điểm đã thỏa thuận và có người được quyền nhận. Không được lên căn hộ không đủ để ghi không thể tiếp cận trong trường hợp quầy vẫn nhận bình thường; cũng không được tự để hàng ở quầy không có quyền nhận thay.
3. **Câu 3:** không; chúng hỗ trợ chứng minh tiếp cận, không thể hiện ý định của người nhận. Cần quyết định không nhận rõ ràng từ người có quyền quyết định, đúng phạm vi và bằng chứng theo dịch vụ.
4. **Câu 4:** không, vì người nhận chưa từ bỏ việc nhận. Cần xác nhận mã ghi nhận trì hoãn thanh toán, điều kiện tính lượt, quyền và khả năng chấp thuận lịch lại; đề nghị của khách chưa phải cam kết giao của doanh nghiệp.
5. **Câu 5:** đồng hồ thiết bị có thể sai, bản ghi có thể trùng hoặc thuộc phân công/lần giao khác. Phải kiểm chứng quan hệ kiện–lần giao, chuỗi quét mã, POD, bàn giao và quyền ghi nhận; trường hợp mâu thuẫn chuyển xác minh thay vì chỉ sắp theo thời gian.
6. **Câu 6:** kết quả từ chối giải thích vì sao chưa bàn giao được, hồ sơ tình trạng phục vụ kiểm tra hàng và trách nhiệm liên quan. Chỉ giữ nhãn từ chối sẽ làm mất công việc kiểm tra; ghi nhận phản ánh cũng chưa phải kết luận nguyên nhân hay bên phải bồi thường.

</details>

## Checklist nghiệm thu

- [ ] Mỗi kết quả xác định được mã lần giao, vận đơn, danh sách kiện và phân công; không áp lý do của một kiện lên cả đơn hàng.
- [ ] Ba nhóm có điều kiện sử dụng, ví dụ không được dùng và yêu cầu bằng chứng riêng; trường hợp thiếu căn cứ đi vào hàng chờ xác minh.
- [ ] Thử ca chỉ gọi không trả lời, hệ thống không tự ghi đã đến điểm, từ chối hoặc một lượt thất bại hợp lệ khi chưa đủ điều kiện.
- [ ] Thử ca cổng bị chặn với điểm giao bên trong và với quầy được phép nhận ở tầng trệt, kết quả phản ánh đúng điểm giao thỏa thuận.
- [ ] Trong dịch vụ cho phép giao tách, kiện đã giao giữ POD và COD riêng; phần chưa giao không kéo cả vận đơn về thất bại toàn bộ.
- [ ] Gửi lại cùng sự kiện không tăng số lượt, công việc xử lý hoặc tiền; cùng mã khác nội dung tạo xung đột có dấu vết.
- [ ] Bản thất bại cũ đến muộn không ghi đè lượt đã giao mới, không đảo trách nhiệm sau bàn giao; đồng hồ mâu thuẫn được gắn cờ xác minh.
- [ ] Việc chuyển trách nhiệm giữ kiện đối chiếu được mã quét nhận và bảng kê; thiếu kiện có ngoại lệ và người phụ trách rõ ràng.
- [ ] Đối soát tách COD phải thu, thực thu theo kênh và thực nộp; thử ca chưa giao nhưng đã có tiền không làm mất giao dịch hoặc tự tạo POD.
- [ ] Đính chính giữ bản cũ, căn cứ và thẩm quyền; việc chờ xử lý, báo cáo và quyết định đã phát sinh đều có bước rà soát tác động.
- [ ] Bằng chứng chỉ chứa thông tin cần cho nghiệp vụ, có phân quyền và thời hạn lưu; thông báo không khẳng định từ chối khi dữ kiện chưa được xác nhận.

## Kết luận

Ba nhóm kết quả khác nhau ở căn cứ nghiệp vụ: **không gặp người nhận** là chưa có người được quyền nhận sẵn sàng trong điều kiện thực hiện hợp lệ; **từ chối nhận** là có quyết định không nhận rõ ràng từ đúng chủ thể; **không thể tiếp cận** là có trở ngại ngăn tới hoặc bàn giao tại điểm được phép. Khi chưa đủ căn cứ, cần xác minh thay vì chọn mã cho xong.

Một đặc tả tốt giữ đúng phạm vi kiện và lần giao, tách kết quả khỏi trách nhiệm giữ hàng, dùng bằng chứng để kiểm soát chuyển trạng thái và giữ COD độc lập với nhãn thất bại. Nhờ đó, giao lại, xử lý từ chối, hoàn hàng và đối soát đều dựa trên cùng một lịch sử đáng tin cậy.

## Tài liệu tham khảo

1. [USPS — Domestic Mail Manual 508, Recipient Services](https://pe.usps.com/text/dmm300/508.htm)
   - Tra cứu mục 1.1.2 về từ chối khi giao và các quy định liên quan đến người nhận; đây là ví dụ chính sách chính thức của USPS, không phải mặc định áp dụng cho mọi doanh nghiệp logistics.
2. [UPU — Standards](https://www.upu.int/en/Postal-Solutions/Programmes-Services/Standards)
   - Tra cứu hệ thống tiêu chuẩn nhận diện, mã hóa sự kiện theo dõi và thông điệp EDI, bao gồm tài liệu mã sự kiện EMSEVT; dùng để đối chiếu khi thiết kế bộ mã giao không thành trong mạng bưu chính.
3. [GS1 — What is Electronic Product Code Information Services (EPCIS)?](https://support.gs1.org/support/solutions/articles/43000755325-what-is-electronic-product-code-information-services-epcis-)
   - Tra cứu các chiều dữ liệu sự kiện như đối tượng, thời gian, nơi xảy ra và bối cảnh nghiệp vụ; tham khảo để tổ chức nhật ký quét mã phục vụ kiểm chứng quyết định phân loại.

Bộ mã lý do, trạng thái, chính sách COD và dữ kiện trong bài là thiết kế minh họa, không phải bộ mã được sao chép từ ba nguồn trên. Khi triển khai, cần đối chiếu quy định dịch vụ và thỏa thuận vận chuyển thực tế; không tự áp giới hạn số lượt hoặc quyền hoàn hàng từ một mạng bưu chính khác.
