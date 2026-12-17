# Theo dõi yêu cầu quá giờ lấy và điều phối lại theo cam kết

> Một yêu cầu đã qua giờ lấy cần được đưa vào xử lý, nhưng thiếu bản quét chưa chứng minh nhân viên chưa nhận hàng. Muốn điều phối lại đúng, phải xác định phạm vi cam kết, kết quả thực tế đã có căn cứ và phần việc còn mở; lịch khắc phục mới không được xóa dấu vết của cam kết cũ.


## Mục tiêu học tập

- Phân biệt nguy cơ trễ, quá hạn chưa rõ kết quả và nhận trễ đã được xác minh trên đúng phạm vi cam kết.
- Lập bảng kết quả theo thời điểm sự việc và mốc dữ liệu được chấp nhận, không dùng giờ tải ảnh thay giờ bàn giao.
- Tính mốc khắc phục khả thi từ giờ xuất phát, sẵn sàng, tiếp cận và phục vụ; kiểm thêm tải cùng hạn kho nhận.
- Chuyển đúng phần chưa nhận sang người mới sau khi có căn cứ kết thúc quyền cũ, không tạo hai quyền nhận xung đột.
- Nghiệm thu riêng việc lấy, kết quả dịch vụ, giao cuối và đối soát COD; chỉ rõ chủ thể của phần việc còn mở.

Bài học xem xét công việc của điều phối khi một yêu cầu lấy hàng có nguy cơ trễ, đã quá hạn hoặc chưa rõ kết quả do dữ liệu đến muộn. Trọng tâm là quy tắc nghiệp vụ để phát hiện, xác minh, phân công lại và nghiệm thu đúng phần hàng, không phải thuật toán tối ưu tuyến hay thiết kế hệ thống thông báo.

Mọi mã, thời điểm, số tiền, thời lượng và điều kiện dịch vụ trong các ví dụ là giả định để học. Khi áp dụng thực tế, phải lấy đúng thỏa thuận với khách, chính sách đang hiệu lực, lịch làm việc và quyền quyết định của doanh nghiệp. Không lấy khung giờ hoặc cách xử lý của một hãng làm quy tắc chung cho mọi mạng lấy hàng.

## 1. Xác định đang quá hạn nghĩa vụ nào

Một màn hình ghi “hẹn 10:00–10:30” có thể đang nói về giờ xe đến, giờ bắt đầu phục vụ hoặc giờ hoàn tất nhận hàng. Ba nghĩa vụ này không tương đương. Nếu cam kết là hoàn tất trước 10:30 thì đến cổng lúc 10:29 và nhận xong lúc 10:45 vẫn có thể trễ. Nếu chỉ cam kết đến trong cửa sổ thì phải đánh giá mốc đến hợp lệ, đồng thời theo dõi thời gian phục vụ bằng một tiêu chí khác.

Trước khi theo dõi quá giờ, hồ sơ cam kết cần làm rõ:

| Thành phần | Câu hỏi cần chốt | Ví dụ về cách ghi đủ rõ |
|---|---|---|
| Đối tượng | Cam kết cho yêu cầu, lần ghé hay một tập kiện cụ thể? | Nhận ba kiện K91-A, K91-B, K91-C của YC-91 |
| Mốc đánh giá | Đến điểm, bắt đầu kiểm hay hoàn tất bàn giao? | Bên lấy xác nhận nhận giữ từng kiện không muộn hơn cuối cửa sổ |
| Khoảng thời gian | Ngày, giờ, múi giờ và biên có bao gồm không? | D0, 10:00–10:30, UTC+07, hoàn tất đúng 10:30 được tính đạt |
| Điều kiện phía gửi | Hàng sẵn sàng, người bàn giao, cổng và chứng từ nào? | Đủ ba kiện tại cổng G2 từ 10:00, có người được giao bàn giao |
| Căn cứ chấp thuận | Yêu cầu đã được hãng nhận hay mới là giờ khách mong muốn? | Xác nhận CT-91-v1 đã được hai bên chấp thuận |
| Ngoại lệ | Điều gì được phép loại trừ, ai duyệt và có ảnh hưởng nào? | Không có loại trừ tự động; mọi điều chỉnh phải có quyết định |
| Phần việc sau lấy | Hạn bàn giao kho, giờ chốt chuyến và nghĩa vụ khác là gì? | Hàng phải tới kho nhận trước 12:00 theo kế hoạch chặng |

Cần giữ riêng **mong muốn của người gửi**, **dự kiến hiện tại của điều phối** và **cam kết được chấp thuận**. Một yêu cầu nhập lúc 09:40 với ghi chú “mong lấy trước 10:00” chưa tự tạo nghĩa vụ đã hứa lấy trước 10:00. Ngược lại, một ETA mới là 11:00 không tự thay thế cam kết hoàn tất 10:30 đã chấp thuận.

### Phân biệt đơn, yêu cầu lấy, lần ghé và kiện

- **Đơn hàng** thể hiện nhu cầu thương mại; một đơn có thể xuất từ nhiều kho.
- **Yêu cầu lấy** mô tả phần hàng cần nhận tại một điểm cùng điều kiện đã đề nghị hoặc chấp thuận.
- **Lần ghé lấy** là một lượt thực hiện tại điểm. Một lần ghé có thể nhận phần hàng của nhiều yêu cầu nếu được phép, hoặc chỉ nhận một phần của một yêu cầu.
- **Kiện hàng** là đối tượng vật lý được kiểm và nhận giữ. Số lượt quét không thay cho số kiện khác nhau đã nhận.
- **Vận đơn** xác định phạm vi dịch vụ vận chuyển; tạo mã vận đơn chưa chứng minh hãng đã lấy hàng.
- **Lần giao** trong chặng phát đến người nhận là đối tượng khác với lần ghé lấy tại người gửi. Đổi nhân viên lấy không tạo thêm một lần giao cuối.

Nếu YC-91 có ba kiện và chỉ hai kiện đã được nhận giữ, trạng thái “đã lấy một phần” phải chỉ ra hai kiện nào, kiện nào còn ở người gửi và ai đang chịu trách nhiệm nhận phần còn lại. Không đánh dấu cả đơn đã lấy chỉ vì có một bản quét vận đơn.

## 2. Tách quá hạn, thiếu dữ liệu và nguyên nhân

Theo dõi cần ít nhất ba chiều độc lập: **tình trạng so với thời hạn**, **mức chắc chắn của kết quả** và **phần việc cần khắc phục**. Một nhãn duy nhất như “lấy thất bại” không diễn đạt được ba chiều đó.

| Chiều theo dõi | Giá trị minh họa | Ý nghĩa vận hành |
|---|---|---|
| Thời hạn | Chưa đến hạn / nguy cơ trễ / đã quá hạn cần kiểm | Có cần ưu tiên xử lý theo cam kết không? |
| Kết quả được xác nhận | Chưa có đủ căn cứ / chưa nhận / nhận một phần / nhận đủ | Đã biết chắc hàng nào được bàn giao chưa? |
| Công việc khắc phục | Chờ xác minh / đang lập phương án / đã chấp thuận lịch mới / đang thực hiện / kết thúc | Ai phải làm gì tiếp theo? |
| Nguyên nhân | Chưa xác định / xe chậm / không vào được điểm / hàng chưa sẵn sàng | Được kết luận từ bằng chứng nào và có cần xét trách nhiệm riêng không? |

**Quá hạn cần kiểm** là một tín hiệu theo dõi tại thời điểm hiện tại, không phải lúc nào cũng là kết luận cuối cùng về vi phạm cam kết. Ví dụ, đến 10:35 chưa có xác nhận nhưng sau đó nhận được chứng từ chứng minh hàng được bàn giao lúc 10:20. Hồ sơ đã từng cần xử lý vì quá hạn mà chưa rõ kết quả; kết luận hồi cứu có thể là thực hiện đúng hạn. Cả hai điều đều cần giữ được, với mốc dữ liệu tương ứng.

**Nguyên nhân chưa rõ không được biến thành lỗi người gửi.** Nhân viên không gọi được chưa chứng minh người gửi vắng mặt; tới sai cổng chưa chứng minh điểm không thể tiếp cận. Cần tách quan sát gốc, thông tin mỗi bên khai báo, căn cứ đã đối chiếu và kết luận có người chịu trách nhiệm duyệt.

**Kết thúc lần ghé không đồng nghĩa hoàn tất yêu cầu.** Lần ghé có thể kết thúc với hai kiện đã nhận, một kiện chưa sẵn sàng. Phần còn lại vẫn cần quyết định lấy tiếp, đổi lịch, hủy trước nhận hoặc một phương án khác theo thỏa thuận.

## 3. Bộ dữ liệu để phát hiện sớm và xác minh nhanh

Một danh sách quá giờ hữu ích phải giúp điều phối ra quyết định mà không bắt họ mở từng màn hình để đoán bối cảnh. Dữ liệu cần bám vào đúng nghĩa vụ và có nguồn.

| Nhóm dữ liệu | Nội dung tối thiểu | Cách dùng |
|---|---|---|
| Cam kết | Mã, phiên bản, phạm vi kiện, mốc đánh giá, đầu/cuối cửa sổ | Xác định cái gì đang bị theo dõi |
| Phân công | Mã nhiệm vụ, người thực hiện, xe, hiệu lực và xác nhận nhận việc | Biết ai có quyền thực hiện ở thời điểm xét |
| Sẵn sàng và tiếp cận | Số kiện, khối lượng/thể tích, giờ sẵn sàng, cổng, người liên hệ | Kiểm lại tính khả thi thay vì chỉ dời giờ |
| Tiến độ | Nơi thực hiện đã được xác nhận, dự kiến đến, công việc đang dở | Nhận biết nguy cơ và tác động lên các điểm sau |
| Bằng chứng lấy | Mã kiện, phạm vi bàn giao, người giao/nhận, thời điểm sự việc | Xác định hàng đã vào nhận giữ của ai |
| Tình trạng dữ liệu | Mốc phát sinh, mốc tiếp nhận, mốc được chấp nhận, kết quả gửi lại | Không lấy giờ đồng bộ làm giờ lấy |
| Ngoại lệ và liên hệ | Mã hồ sơ, người xử lý, lời khai/căn cứ, hạn phản hồi | Tránh nhiều người cùng mở một vấn đề |
| Phương án khắc phục | Phạm vi còn mở, khả thi, người duyệt, chấp thuận của khách | Giữ riêng mục tiêu mới với lịch sử ban đầu |
| Tiền và chứng từ | Phí tại lấy nếu có, yêu cầu COD, biên nhận thu/nộp tương ứng | Không dùng tiền kế hoạch làm tiền thực thu |

Khi dùng dữ liệu vị trí hoặc trạng thái thiết bị, cần biết lần cập nhật gần nhất và phạm vi ý nghĩa của nó. Vị trí điện thoại gần kho không chứng minh đã đến đúng điểm bàn giao. Thiết bị tắt mạng cũng không chứng minh chưa nhận kiện. Chúng là tín hiệu để xác minh, không phải bằng chứng đủ cho mọi kết luận.

Mốc thời gian nên được trình bày đầy đủ, nhất là khi đối tác có múi giờ khác hoặc hàng chuyển qua ngày. Ví dụ “10:42” chỉ dùng được khi đã xác định cùng ngày D0 và UTC+07. Các sự kiện của ca ngày hôm trước không được ghép vào ca hiện tại chỉ vì trùng mã điểm hoặc cùng nhân viên.

### Điều kiện phát cảnh báo cần có chủ thể

Quy tắc minh họa có thể là: tại mốc theo dõi, nếu dự kiến hoàn tất vượt thời hạn hoặc đã hết thời hạn mà chưa đủ bằng chứng hoàn tất toàn phạm vi, mở hoặc cập nhật **một hồ sơ xử lý cùng nghĩa vụ**. Hồ sơ cần người tiếp nhận và hạn phản hồi rõ. Lần kiểm tiếp theo cập nhật hồ sơ đang mở, không tạo thêm hồ sơ giống nhau rồi làm tăng giả số sự cố.

Ngưỡng cảnh báo sớm tùy dịch vụ và địa bàn. Nếu doanh nghiệp đặt ngưỡng 15 phút trước hạn, phải ghi đây là cấu hình cảnh báo, không đổi ý nghĩa của thời hạn. Việc không có cảnh báo sớm do thiếu ETA cũng không làm cam kết bị xóa khỏi danh sách theo dõi.

## 4. Quy trình xử lý một yêu cầu đã quá giờ

Có thể tổ chức luồng nghiệp vụ như sau:

```mermaid
flowchart TD
    A["Đến mốc theo dõi cam kết"] --> B["Đối chiếu phạm vi và bằng chứng đã chấp nhận"]
    B --> C{"Đã hoàn tất đúng phạm vi?"}
    C -->|Có| D["Đánh giá thời hạn và giữ lịch sử xử lý"]
    C -->|Chưa rõ| E["Xác minh người gửi và người đang có nhiệm vụ"]
    C -->|Còn phần chưa nhận| F["Khoanh phần còn mở và người đang giữ"]
    E --> F
    F --> G["Lập phương án khả thi theo tải và thời gian"]
    G --> H["Chốt quyền dừng hoặc chuyển nhiệm vụ cũ"]
    H --> I["Chấp thuận mục tiêu khắc phục và giao việc mới"]
    I --> J["Theo dõi thực nhận từng kiện"]
    J --> K{"Đủ bằng chứng và hết phần mở?"}
    K -->|Chưa| L["Cập nhật hồ sơ hoặc chuyển cấp có người nhận"]
    L --> G
    K -->|Đủ| M["Đóng công việc khắc phục, đánh giá cam kết riêng"]
```

### 4.1. Kiểm lại trước khi điều xe khác

Điều phối cần trả lời lần lượt:

1. Nghĩa vụ đã chấp thuận có còn hiệu lực cho đúng phần hàng không?
2. Bằng chứng nào đã có: lời báo, nhật ký thiết bị, biên bản giao nhận hay xác nhận của bên nhận tiếp theo?
3. Nhân viên cũ đang đi tới, đang kiểm hàng, đã nhận một phần hay đã rời điểm?
4. Kiện còn lại đang do người gửi giữ hay đã nằm trên xe? Có phần nào chưa rõ không?
5. Có yêu cầu sửa/hủy/đổi lịch đến sau nhưng phát sinh trước đó không?
6. Có nhân viên hoặc đối tác nào khác đang có nhiệm vụ cho cùng phần hàng không?

Nếu chưa xác minh được hàng đã nhận hay chưa, không phát hành một nhiệm vụ có thể khiến người thứ hai nhận lại cùng kiện mà không có kiểm soát. Có thể giao người đến **xác minh hoặc hỗ trợ** với quyền rõ ràng, nhưng không ghi đó là phân công nhận hàng độc lập đã được phép thực hiện. Cách phân biệt quyền giúp doanh nghiệp vừa xử lý nhanh vừa không tạo hai người cùng nghĩ mình được quyền nhận cùng phần hàng.

### 4.2. Khoanh phần còn mở

Cần lập bảng theo tập mã kiện hoặc phần hàng đã được xác nhận, không chỉ lấy số dự kiến trừ số lượt quét. Ví dụ, ba lượt quét K91-A không làm số đã nhận thành ba kiện. Với yêu cầu chưa có mã kiện cuối cùng, phải dùng danh sách phần hàng và quy tắc đối chiếu được chấp nhận; không tự tạo mã hoặc gán danh tính cho vật chưa kiểm nhận.

Khi kết quả một phần đang tranh chấp, cần giữ riêng phần đã biết với phần chưa đủ căn cứ. Không đóng toàn yêu cầu để “giải phóng” danh sách quá giờ, cũng không giữ mọi kiện tại chỗ khi một phần đã có đủ điều kiện tiếp tục và chính sách cho phép tách.

### 4.3. Lập phương án khả thi

Một ETA mới cần có cơ sở: giờ người thay có thể xuất phát, thời gian tới điểm, giờ hàng sẵn sàng, thời lượng kiểm/bàn giao, khả năng chở và thời hạn kho nhận. Nếu chỉ dời cam kết sang “trong ngày”, doanh nghiệp chưa có phương án có thể nghiệm thu.

Một kiểm tra đơn giản cho mốc hoàn tất sớm nhất là:

`max(giờ tới điểm khả thi, giờ hàng sẵn sàng, giờ điểm cho tiếp cận) + thời gian phục vụ`.

Phép tính này là điều kiện cần của ví dụ, chưa thay thế kiểm tra tải, hướng đi, quyền nhận tiền, thời gian làm việc hay các điểm đã cam kết trên tuyến. Cần xét tải trên từng chặng và thời gian về kho, không chỉ tổng số kiện cuối chuyến. Nếu không có phương án trong khung đã hứa, phải báo kết quả không khả thi cùng lựa chọn cụ thể để người có thẩm quyền xử lý.

### 4.4. Chốt lịch khắc phục và chuyển quyền

Bốn quyết định cần tách nhưng liên kết được:

- **Thu hồi hoặc giới hạn nhiệm vụ cũ:** xác nhận phần nào không còn được tiếp tục nhận, từ mốc nào và người cũ đã nhận chỉ dẫn chưa.
- **Chuyển nhận giữ thực tế nếu có:** kiện đang trên xe cũ phải có bàn giao vật lý; sửa người trên màn hình không chuyển kiện sang xe mới.
- **Chấp thuận phương án dịch vụ:** khách được thông tin về phạm vi, thời gian khắc phục, phần không đáp ứng được và tác động cần chấp thuận.
- **Nhận nhiệm vụ mới:** người mới xác nhận đúng phiên bản, đúng phần hàng, quyền và năng lực thực hiện.

Nếu thiết bị cũ mất kết nối, trạng thái “đã gửi lệnh dừng” chưa đủ để khẳng định người cũ đã dừng. Cần kênh xác minh được quy trình cho phép, xác định hàng và công việc còn dở. Không dùng một thời gian chờ tùy ý để tự coi quyền cũ đã hết và giao quyền trùng. Khi chưa giải quyết được xung đột, hồ sơ phải chuyển cấp với người tiếp nhận, không bị bỏ trong trạng thái “đang xử lý”.

## 5. Giữ lịch sử cam kết và đo hai kết quả khác nhau

Một yêu cầu có thể **trễ cam kết ban đầu nhưng đạt mục tiêu khắc phục**. Đây là hai kết quả cần thiết cho hai câu hỏi khác nhau:

| Góc nhìn | Câu hỏi | Căn cứ |
|---|---|---|
| Cam kết ban đầu | Hãng đã thực hiện điều đã chấp thuận trước khi phát sinh trễ chưa? | Phiên bản ban đầu, thời điểm sự việc và điều kiện áp dụng |
| Mục tiêu khắc phục | Phương án mới được chấp thuận có được hoàn thành không? | Phạm vi còn mở, mục tiêu mới, xác nhận giao việc và kết quả |
| Mốc dữ liệu | Tại thời điểm báo cáo, doanh nghiệp đã biết và chấp nhận điều gì? | Thời điểm tiếp nhận/kiểm nhận chứng từ |
| Phần việc kế tiếp | Sau khi lấy xong, còn nghĩa vụ kho, phát, tiền hay khiếu nại nào? | Bàn giao chặng sau, POD và đối soát tương ứng |

Không ghi đè hạn 10:30 bằng 11:30 rồi kết luận “đúng hạn 100%”. Nếu một sửa đổi được chấp thuận trước khi nghĩa vụ cũ hết hạn, phải có quy tắc xác định phiên bản nào dùng đánh giá và giữ lại quan hệ sửa đổi. Nếu thay đổi chỉ là phương án cứu trễ sau 10:30, lịch mới vẫn cần được thực hiện nhưng không tự xóa kết quả ban đầu.

Đo lường phải dùng mẫu số đúng. Số yêu cầu, số kiện và số lần ghé là ba đại lượng khác nhau. Một yêu cầu ba kiện có hai kiện nhận đúng hạn và một kiện trễ không được báo đơn giản là “hai lần thành công trên ba lần” khi thực tế có hai lần ghé. Nếu thước đo ở cấp yêu cầu đòi toàn phạm vi được nhận đúng hạn, yêu cầu đó không đạt; vẫn có thể trình bày tỷ lệ kiện đạt để thấy phần ảnh hưởng.

Một hồ sơ hủy hợp lệ trước nhận có thể được xử lý theo chính sách mẫu số riêng, nhưng phải còn trong dấu vết và có lý do loại trừ. Không chuyển yêu cầu trễ thành hủy để làm chỉ tiêu đẹp. Những yêu cầu chỉ là đề nghị chưa được chấp thuận cũng không được đưa vào mẫu số vi phạm cam kết như thể hãng đã hứa.

## 6. Ví dụ hoàn chỉnh: nhận một phần, đổi người và dữ liệu đến muộn

### 6.1. Chính sách và dữ kiện đầu vào

Doanh nghiệp giả định theo dõi cam kết **hoàn tất bàn giao nhận giữ** của từng kiện trong cửa sổ đã chấp thuận. Biên cuối được tính bao gồm; cùng ngày D0, UTC+07. Không có loại trừ tự động cho ùn tắc, mất mạng hoặc khách chậm. Việc xem xét ngoại lệ chất lượng dịch vụ là hồ sơ riêng có người duyệt.

Yêu cầu YC-91 thuộc đơn DH-91 và vận đơn VD-91, gồm:

| Kiện | Khối lượng cả bì | COD được chủ hàng chấp thuận phân bổ |
|---|---:|---:|
| K91-A | 5 kg | 400.000 đồng |
| K91-B | 7 kg | 300.000 đồng |
| K91-C | 3 kg | 200.000 đồng |
| **Tổng** | **15 kg** | **900.000 đồng** |

Người gửi cho phép nhận và giao tách theo kiện. Người gửi báo ba kiện đã đóng gói và đặt tại cổng G2 từ 10:00; sự sẵn sàng về chứng từ vẫn phải được đối chiếu khi nhận. CT-91-v1 cam kết nhận đủ trong 10:00–10:30. Nhân viên M có nhiệm vụ NV-M-91. Phí vận chuyển được thanh toán riêng, không nằm trong COD và không có thu tiền tại lúc lấy của tình huống này.

Lúc 10:15, dự kiến xe M đến trễ vì công việc trước kéo dài. Điều phối xác minh được M dự kiến đến 10:35 và cần ít nhất 7 phút phục vụ. Do đó mốc hoàn tất sớm nhất đã dự kiến là 10:42, không đáp ứng hạn 10:30. Mục tiêu cảnh báo là tạo việc khắc phục sớm; ETA 10:42 chưa sửa cam kết.

### 6.2. Nhật ký theo sự việc và dữ liệu được biết

| Thời điểm | Sự việc hoặc dữ liệu tiếp nhận | Kết quả được phép ghi |
|---|---|---|
| 10:15 | Điều phối xác minh ETA và thời gian phục vụ, mở XL-91 cho cả ba kiện | Nguy cơ trễ; có điều phối viên Q nhận hồ sơ và hạn cập nhật 10:25 |
| 10:25 | Q báo phương án xe M tiếp tục tới, giữ CT-91-v1 và theo dõi thực hiện | Có phương án tạm; chưa có kết quả nhận hàng |
| 10:30 | Chạm biên cuối, chưa có đủ bằng chứng nhận giữ toàn phạm vi | Kiểm kết quả tại biên; sau 10:30 nếu vẫn thiếu căn cứ thì quá hạn cần xác minh, không suy hàng chưa được lấy chỉ từ thiếu bản quét |
| 10:35 | M tới đúng cổng; người gửi phát hiện K91-C chưa có tệp đối chiếu cần thiết nên tạm giữ C để bổ sung | M đang kiểm A/B; C vẫn ở người gửi và chưa đủ điều kiện nhận |
| 10:42 | M và người gửi ký nhận A/B trên phiếu BG-91-1; thiết bị chưa tải được ảnh phiếu | Thực tế M nhận hai kiện; bằng chứng số đang chờ đồng bộ, chưa tự đóng YC-91 |
| 10:46 | Q liên hệ M và người gửi theo kênh xác minh cho phép, ghi lời báo nhận A/B và C còn tại G2 | Phạm vi báo cáo được khoanh; bằng chứng BG-91-1 chưa hoàn tất kiểm nhận số |
| 10:50 | M và người gửi xác nhận C chưa bàn giao; người gửi dự kiến bổ sung hồ sơ xong 11:05; M nhận chỉ dẫn dừng nhận C trong NV-M-91 | Có căn cứ giải phóng quyền nhận C, không thu hồi nhận giữ A/B |
| 10:55 | Khách chấp thuận phương án khắc phục riêng C, 11:00–11:30; N nhận NV-N-91-C | C có nhiệm vụ mới; CT-91-v1 vẫn được giữ để đánh giá ban đầu |
| 11:02 | Máy chủ nhận và Q chấp nhận ảnh BG-91-1 hợp lệ, ghi thời điểm nhận giữ 10:42 cho A/B | A/B đã nhận trễ 12 phút; không dùng 11:02 làm giờ nhận |
| 11:05 | Người gửi xác nhận hồ sơ C đã đủ và hàng sẵn sàng; N đã đi từ 11:00, thời gian tới điểm 15 phút | Dự kiến đến 11:15; phục vụ 5 phút, hoàn tất khả thi 11:20 |
| 11:20 | N và người gửi xác nhận nhận C trên BG-91-2 | C đã nhận, trễ cam kết ban đầu 50 phút nhưng đạt cửa sổ khắc phục |
| 11:25 | Thiết bị M gửi lại bản nhận A/B cùng định danh và gửi bản phân công cũ cho cả ba kiện | Không nhận thêm kiện, không khôi phục quyền nhận C của M |
| 11:45 | Kho W xác nhận nhận đủ A/B từ M | Nhận giữ A/B chuyển theo đúng bằng chứng kho, không suy từ việc M kết thúc tuyến |
| 11:50 | Kho W xác nhận nhận C từ N | Đủ ba kiện tại kho trước kế hoạch chặng 12:00; đây là mốc khác với giờ lấy |

Phương án cho C còn phải kiểm năng lực: N được phép nhận loại hàng này, còn tải ít nhất 3 kg và thể tích phù hợp, có thể tới G2 và về W trước 12:00. Việc chỉ nhìn 11:20 nhỏ hơn 11:30 chưa đủ nếu kho không thể nhận hoặc N chưa được giao quyền hợp lệ. Trong tình huống, các điều kiện đó đã được điều phối xác minh và ghi căn cứ trước 10:55.

### 6.3. Sản phẩm đầu ra: bảng kết quả đúng phạm vi

| Phạm vi | Căn cứ nhận giữ | Kết quả với CT-91-v1 | Công việc khắc phục và việc còn lại |
|---|---|---|---|
| K91-A | BG-91-1, M nhận 10:42, chấp nhận dữ liệu 11:02 | Trễ 12 phút | Đã tới W 11:45; tiếp tục dịch vụ theo chặng |
| K91-B | BG-91-1, M nhận 10:42, chấp nhận dữ liệu 11:02 | Trễ 12 phút | Đã tới W 11:45; không giao lại cho N |
| K91-C | BG-91-2, N nhận 11:20 | Trễ 50 phút | Đạt mục tiêu khắc phục 11:30; tới W 11:50 |
| YC-91 | Đủ ba mã kiện, tổng 15 kg có hai phiếu nhận | Không đạt cam kết nhận toàn phạm vi trước 10:30 | Hết phần cần lấy; hồ sơ đánh giá nguyên nhân và chăm sóc khách có thể vẫn mở |
| VD-91 / DH-91 | Ba kiện được nhận vào mạng, chưa có POD cuối | Chưa có căn cứ nói đã giao cho người nhận | Tiếp tục kho, vận chuyển và các lần giao riêng |

Tại 10:35, bảng theo mốc dữ liệu chưa có căn cứ đủ để ghi A/B đã nhận. Khi 11:02 chấp nhận chứng từ, báo cáo hồi cứu xác nhận A/B nhận 10:42. Lịch sử không được sửa để giả vờ rằng điều phối đã biết đầy đủ vào 10:35; đồng thời kết quả thực tế không bị đẩy sang 11:02 chỉ vì tải ảnh muộn.

**Bảng kế hoạch nhận giữ sau khi khắc phục:** ba kiện, 15 kg = M nhận hai kiện, 12 kg + N nhận một kiện, 3 kg. Hai người cùng tham gia không làm phát sinh sáu kiện hoặc hai nghĩa vụ vận chuyển cho mỗi kiện. Số lần ghé lấy cần đọc từ hồ sơ thực hiện, không đếm số lần thiết bị tải lại dữ liệu.

### 6.4. Bốn điểm thiết kế cần giải thích

1. **Giữ cam kết ban đầu:** phương án 11:00–11:30 chỉ dành cho C để khắc phục. Không sửa CT-91-v1 thành một hạn muộn hơn cho cả ba kiện.
2. **Chuyển quyền ở phạm vi còn mở:** M đã nhận giữ A/B; N chỉ được nhận C sau xác nhận dừng của M và xác minh C còn tại người gửi. Sửa tên nhân viên ở đầu yêu cầu sẽ làm mất sự khác biệt này.
3. **Giữ hai loại thời gian:** thời điểm bàn giao quyết định đánh giá thực hiện; thời điểm bằng chứng được chấp nhận quyết định doanh nghiệp có thể kết luận điều gì tại mỗi mốc dữ liệu.
4. **Tách đóng việc lấy với đóng sự cố:** khi đủ ba kiện đã nhận, không tiếp tục điều xe lấy. Tuy nhiên đánh giá nguyên nhân, phản hồi khách và chênh lệch dịch vụ chỉ đóng khi có kết quả thuộc thẩm quyền tương ứng.

### 6.5. Nhánh biên: tưởng quá giờ nhưng thực tế đã nhận đúng hạn

YC-92 có hai kiện Q92-A và Q92-B, cam kết hoàn tất 09:30–10:00. Phiếu BG-92 ghi nhân viên P và người gửi bàn giao đủ lúc 09:55; ảnh được tải 10:18, được kiểm nhận 10:22 vì thiết bị mất mạng.

- Tại 10:05, có thể mở hồ sơ “hết hạn, chưa rõ kết quả”, xác minh P và người gửi. Không tự kết luận P đã bỏ điểm.
- Trước khi giao người khác tới nhận, phải kiểm hai kiện có còn ở người gửi không. Nếu đã có lời báo nhận và đang kiểm bằng chứng, không tạo nhiệm vụ nhận lại không kiểm soát.
- Sau 10:22, ghi thực hiện đúng hạn theo 09:55 nếu phiếu hợp lệ. Ghi riêng khoảng trễ đồng bộ và thời điểm hồ sơ được xử lý.
- Không cộng YC-92 vào số yêu cầu thực hiện trễ chỉ vì dữ liệu số đến sau 10:00; vẫn giữ việc nó từng cần điều phối xác minh.

Nhánh này độc lập với YC-91, không đưa hai kiện YC-92 vào các tổng 15 kg hoặc 900.000 đồng của YC-91.

### 6.6. Theo dõi giao cuối và COD sau khi đã lấy xong

Để không đóng nhầm nghĩa vụ tiền, giả định riêng cho diễn biến tiếp của YC-91: A được giao trong LG-A-01 và có POD hợp lệ, thực thu 400.000 đồng; B giao lại thành công trong LG-B-02, thực thu 300.000 đồng; C chưa giao và chưa thu 200.000 đồng. Bản gửi lại POD của A không tạo khoản thu mới.

Bảng kê nộp BK-T-91 gom đúng hai khoản thu đã xác nhận, tổng phải đối chiếu 700.000 đồng. Quỹ xác nhận nhận 690.000 đồng, nên có chênh 10.000 đồng cần xử lý. Phần 200.000 đồng của C chưa được thu không phải tiền nhân viên đã thu nhưng chưa nộp. Việc YC-91 đã nhận đủ hàng tại kho không cho phép ghi đã thu 900.000 đồng hoặc đã thanh toán đủ cho chủ hàng.

Điều phối lấy có thể hoàn tất công việc lấy của mình mà vẫn phải chuyển tiếp tham chiếu cho vận hành phát, đối soát hoặc chăm sóc khách. Không để việc đóng nhiệm vụ lấy xóa liên kết giữa BG-91-1/BG-91-2, kiện, vận đơn và các công việc sau đó.

## 7. Quy tắc nghiệm thu cho theo dõi và điều phối lại

Các quy tắc dưới đây có thể kiểm bằng hồ sơ nghiệp vụ, không cần dựa vào một màn hình có màu xanh hay đỏ:

| Mã | Tình huống | Kết quả đạt |
|---|---|---|
| NT-01 | Đến hạn nhưng chưa có bằng chứng đủ | Tạo/cập nhật hồ sơ đúng nghĩa vụ, có người xử lý và hạn phản hồi; chưa gán nguyên nhân thiếu căn cứ |
| NT-02 | ETA vượt hạn | Có cảnh báo nguy cơ cùng căn cứ, giữ nguyên cam kết đang hiệu lực |
| NT-03 | Chỉ một phần được nhận | Tập mã đã nhận và còn mở tách rõ; có căn cứ nhận giữ cho từng phần |
| NT-04 | Chuyển người nhận phần còn lại | Có xác nhận dừng/phạm vi nhiệm vụ cũ và người mới nhận việc; không có hai quyền nhận độc lập xung đột |
| NT-05 | Hàng đã nằm trên xe cũ | Không chuyển nhận giữ chỉ bằng đổi người phân công; có bàn giao thực tế nếu chuyển xe |
| NT-06 | Lập lịch khắc phục | Kiểm thời gian, tải, tiếp cận và kho nhận; ghi người duyệt, chấp thuận và phiên bản |
| NT-07 | Nhận sau hạn cũ nhưng trước mục tiêu mới | Lưu hai kết quả riêng, không sửa lịch sử để xóa trễ |
| NT-08 | Phiếu nhận đến muộn | Lưu thời điểm sự việc và thời điểm chấp nhận; đối chiếu hợp lệ trước đánh giá hồi cứu |
| NT-09 | Gửi lại cùng sự kiện | Không tăng số kiện, lần lấy hoặc khoản thu; vẫn truy được bản gửi lại và kết quả xử lý |
| NT-10 | Bản phân công cũ đến sau | Không tự khôi phục quyền đã kết thúc; giữ lịch sử và xử lý xung đột nếu có |
| NT-11 | Đã nhận đủ và hết phần mở | Đóng công việc khắc phục lấy, nhưng không tự đóng sự cố chất lượng, giao cuối hoặc đối soát tiền |
| NT-12 | Báo cáo tỷ lệ đúng hạn | Có cấp đo, mẫu số, mốc dữ liệu và quy tắc loại trừ; không dùng số lượt quét làm số kiện |

Nếu việc tiếp theo chưa thực hiện được, báo cáo phải nêu được phần hàng đang ở đâu theo bằng chứng gần nhất, ai đang giữ, ai đang quyết định và hạn xử lý kế tiếp. Một dòng “chờ điều phối” không có người tiếp nhận không được coi là bàn giao công việc thành công.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Hết hạn mà thiếu bản quét thì tự ghi “chưa lấy” | Giao xe thứ hai nhận hàng đã đi, phát sinh tranh chấp và hai nhiệm vụ trùng | Dùng nhãn chưa rõ kết quả, đối chiếu bên gửi/bên nhận và phạm vi hàng trước khi cấp quyền mới |
| Lấy giờ máy chủ nhận ảnh làm giờ nhận hàng | Báo trễ giả với phiếu nhận đúng hạn; không phân biệt trễ vận hành và trễ dữ liệu | Lưu thời điểm bàn giao có căn cứ, mốc tải lên và mốc chấp nhận riêng |
| Dời giờ hẹn trên yêu cầu rồi báo đúng hạn | Xóa dấu vết cam kết cũ và làm sai báo cáo dịch vụ | Lưu bản cam kết cũ, liên kết mục tiêu khắc phục và đánh giá hai kết quả |
| Đổi người trên toàn yêu cầu sau khi đã lấy hai trong ba kiện | Người mới nghĩ phải nhận cả ba; mất đầu mối giữ hai kiện đã lên xe | Chuyển đúng phần còn mở; giữ nhiệm vụ và nhận giữ của phần đã bàn giao |
| Gửi lệnh dừng rồi coi là người cũ đã dừng | Hai người cùng tới lấy khi thiết bị cũ chưa nhận chỉ dẫn | Yêu cầu xác nhận phạm vi và kết quả công việc theo kênh được phép; chưa rõ thì giữ quyền mới ở mức xác minh |
| Chỉ dùng khoảng cách gần nhất để chọn người thay | Xe không đủ thể tích, không vào cổng hoặc trễ bàn giao kho | Xét năng lực xuyên chặng, tải từng đoạn, thời gian phục vụ, tiếp cận và các cam kết đã có |
| Chọn “khách chưa sẵn sàng” chỉ vì không liên hệ được | Gán trách nhiệm sai và bỏ qua địa chỉ/cổng hoặc lỗi phân công | Ghi quan sát thực tế, bằng chứng liên hệ, lời khai mỗi bên; kết luận nguyên nhân có thẩm quyền |
| Đóng tất cả nghĩa vụ khi nhận đủ hàng | Không còn theo dõi POD, tiền chưa thu và tiền thiếu nộp | Đóng đúng việc lấy; chuyển các việc phát/tiền còn mở với tham chiếu và người nhận cụ thể |

## Bài thực hành

### Bài 1 — Cùng thiếu bản quét nhưng kết quả khác nhau

YC-X có hai kiện, cam kết hoàn tất 08:30–09:00. Đến 09:05 chưa có cập nhật. Lúc 09:12, điều phối nhận phiếu hợp lệ và chấp nhận chứng từ, chứng minh hai bên nhận đủ lúc 08:58. YC-Y có một kiện cùng hạn, phiếu hợp lệ xác nhận nhận lúc 09:07, dữ liệu được chấp nhận lúc 09:08. Cả hai yêu cầu không có sửa đổi hoặc loại trừ.

Hãy lập bảng cho từng yêu cầu với: trạng thái xử lý tại 09:05, thời điểm thực nhận được chấp nhận sau xác minh, kết luận đúng/trễ hạn và số phút trễ nếu có. Nêu thêm điều không được làm trước khi điều xe thứ hai.


### Bài 2 — Chỉ chuyển phần chưa nhận

YC-Z có Z-A nặng 8 kg, Z-B nặng 6 kg và Z-C nặng 4 kg; cam kết nhận đủ trước 14:00. Nhân viên T nhận Z-A và Z-B lúc 14:10 trên phiếu hợp lệ; Z-C chưa bàn giao. Điều phối đã xác minh Z-C còn tại người gửi và T chấp nhận dừng nhận C lúc 14:18. Nhân viên U có thể xuất phát 14:20, tới điểm trong 15 phút; C sẵn sàng 14:30, cần 5 phút phục vụ; U đủ tải và kho nhận trước 15:00. Người gửi chấp thuận mục tiêu khắc phục hoàn tất C trước 14:45.

Hãy xác định phạm vi nhiệm vụ của T/U, mốc nhận C khả thi sớm nhất, kết quả đối với cam kết ban đầu và mục tiêu khắc phục nếu U thực nhận lúc đó. Đối chiếu tổng khối lượng và nêu một điều kiện còn phải kiểm nếu U chưa được xác nhận quyền nhận việc.


### Bài 3 — Đóng việc lấy nhưng không đóng nhầm tiền

YC-P có P-A và P-B đã được lấy đủ sau một lượt điều phối lại. COD phân bổ A 450.000 đồng, B 250.000 đồng; không có phí gộp vào COD. A đã được giao với POD hợp lệ, thực thu 450.000 đồng; thiết bị gửi lại cùng kết quả A hai lần. B giao chưa thành công, chưa thu. Quỹ xác nhận nhận 440.000 đồng từ khoản thu của A. Phiếu khắc phục lấy đã đủ bằng chứng, nhưng khách còn yêu cầu giải thích vì sao lấy trễ.

Hãy lập bốn dòng kết quả cho công việc lấy, giao hàng, đối soát tiền và phản hồi chất lượng. Tính thực thu được chấp nhận, tiền đã nộp, chênh cần xử lý và phần chưa thu. Nêu ai cần nhận việc tiếp theo theo vai trò, không tự đặt tên cá nhân.


### Bài 4 — Chứng từ đến sau khi đã chuyển phần còn mở

YC-R gồm R-A 4 kg, R-B 6 kg và R-C 5 kg; cam kết hoàn tất nhận giữ cả ba kiện trong 14:30–15:00, biên cuối được tính bao gồm. Không có loại trừ hoặc sửa đổi cam kết. Quy tắc của tình huống chỉ chấp nhận kết quả nhận giữ sau khi phiếu được kiểm hợp lệ; lời báo qua điện thoại là đầu vào xác minh, chưa phải kết luận cuối. Các mốc cùng ngày, UTC+07.

| Mốc | Dữ kiện đã có |
|---|---|
| 15:05 | Hết hạn; chưa có phiếu nhận được chấp nhận trong hệ thống |
| 15:08 | M báo đã nhận A/B lúc 14:58, còn C ở người gửi; ảnh phiếu chưa tải được |
| 15:12 | M và người gửi xác nhận C chưa bàn giao; M xác nhận dừng nhận C; không có nhân viên khác có quyền nhận C |
| 15:15 | Khách chấp thuận mục tiêu khắc phục riêng C trước 15:45; U nhận đúng nhiệm vụ C, đủ tải và có quyền thực hiện |
| 15:18 | U xuất phát, đi 12 phút; cổng mở liên tục; C sẵn sàng từ 15:35, cần 5 phút kiểm và bàn giao; kho nhận trước 16:10, đi từ điểm tới kho mất 15 phút |
| 15:25 | Phiếu A/B tải lên và được chấp nhận, xác nhận M nhận đúng hai kiện lúc 14:58 |
| 15:40 | U cùng người gửi xác nhận nhận C; phiếu được chấp nhận ngay |
| 15:45 | M gửi lại cùng phiếu A/B và bản phân công cũ ghi cả ba kiện |

Hãy nộp: (a) bảng kết quả tại mốc dữ liệu 15:10, 15:25 và 15:40; (b) phép tính mốc hoàn tất C và về kho sớm nhất; (c) kết quả theo cam kết gốc ở cấp kiện và cấp yêu cầu, cùng kết quả mục tiêu khắc phục C; (d) bảng phạm vi quyền/nhận giữ của M và U, đối chiếu số kiện và khối lượng; (e) hai tiêu chí nghiệm thu cho bản tin 15:45. Không bổ sung giả định rằng U nhận thay cả A/B hoặc lấy lịch khắc phục làm hạn mới cho cả yêu cầu.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1 — Phân biệt thiếu dữ liệu với nhận trễ:** bảng theo dữ kiện như sau.

   | Yêu cầu | Tại 09:05 | Thực nhận được chấp nhận sau xác minh | Kết luận hồi cứu |
   |---|---|---|---|
   | YC-X | Hết hạn, chưa rõ kết quả, cần xác minh | 08:58; chứng từ chấp nhận 09:12 | Đúng hạn, trễ 0 phút |
   | YC-Y | Hết hạn, chưa có đủ căn cứ kết quả tại mốc này | 09:07; chứng từ chấp nhận 09:08 | Trễ 7 phút |

   Hai yêu cầu có tín hiệu theo dõi giống nhau tại 09:05 nhưng kết quả thực tế khác nhau. Không được điền ngược bảng tại 09:05 bằng thông tin chỉ biết sau đó. Trước khi điều xe thứ hai, phải xác minh hàng còn ở người gửi không, người cũ đã nhận phần nào và quyền nhận phần còn lại đã dừng đúng phạm vi chưa; nếu chưa rõ có thể phân công xác minh với quyền hạn riêng, không mặc nhiên cho nhận lại.

2. **Bài 2 — T chỉ giữ A/B, U chỉ được nhận C:** U tới điểm lúc 14:35; C đã sẵn sàng 14:30, nên mốc hoàn tất sớm nhất là **max(14:35, 14:30) + 5 phút = 14:40**. Kho có thể nhận trước 15:00 theo dữ kiện, nhưng U vẫn cần xác nhận nhiệm vụ đúng phiên bản trước khi thực hiện.

   | Phạm vi | Người thực hiện/nhận giữ | So với hạn gốc 14:00 | So với mục tiêu C 14:45 |
   |---|---|---|---|
   | Z-A, Z-B | T đã nhận 14:10, tổng 14 kg | Hai kiện trễ 10 phút | Không thuộc phạm vi mục tiêu mới |
   | Z-C | U nhận 14:40, 4 kg, nếu thực hiện theo phương án | Trễ 40 phút | Đạt, sớm 5 phút |
   | YC-Z | Ba kiện được nhận, 18 kg = 14 + 4 | Không đạt cam kết nhận đủ | Không được đánh giá cả yêu cầu bằng hạn riêng C |

   Xác nhận T dừng nhận C không chuyển nhận giữ A/B sang U. Nếu U chưa nhận việc, lịch mới vẫn chỉ là phương án đã chấp thuận về dịch vụ, chưa đủ bằng chứng phân công hợp lệ; cần chốt quyền, phiên bản và xác nhận nhận việc.

3. **Bài 3 — Đóng đúng loại việc:** bốn dòng kết quả cần được tách như sau.

   | Loại việc | Kết quả có căn cứ | Việc/chủ thể tiếp theo |
   |---|---|---|
   | Khắc phục lấy | Đã lấy đủ, phiếu đủ bằng chứng; có thể đóng công việc này | Điều phối lưu liên kết và bàn giao thông tin cho chặng sau |
   | Giao cuối | A đã giao; B chưa giao thành công | Vận hành phát xử lý B theo dịch vụ đã chấp thuận |
   | Đối soát tiền | Thực thu 450.000; quỹ nhận 440.000; thiếu nộp 10.000 đồng | Bộ phận đối soát nhận hồ sơ chênh và giao việc xử lý theo quyền |
   | Phản hồi chất lượng | Khách còn chờ giải thích việc lấy trễ | Đầu mối dịch vụ/chăm sóc khách nhận việc, có hạn phản hồi |

   Gửi lại cùng kết quả A không tạo thêm khoản thu. 250.000 đồng của B chưa thu khác với 10.000 đồng đã thu nhưng thiếu nộp; không ghi thiếu nộp 260.000 đồng. Hồ sơ chưa có bằng chứng chuyển trả chủ hàng, nên không kết luận chủ hàng đã được thanh toán.

4. **Bài 4 — Bảo toàn mốc dữ liệu và chuyển phần còn mở:** bảng đọc theo những căn cứ được chấp nhận tại mỗi mốc là:

   | Mốc dữ liệu | A/B | C | Kết quả YC-R |
   |---|---|---|---|
   | 15:10 | Có lời báo nhận 14:58, đang xác minh; chưa được coi đã nhận theo quy tắc đề bài | Có lời báo còn tại người gửi, chưa có kết quả nhận | Hết hạn cần xác minh; không cấp quyền nhận trùng A/B |
   | 15:25 | Phiếu hợp lệ xác nhận nhận 14:58, đúng hạn | C còn nhiệm vụ U; chưa có phiếu nhận | Đã nhận hai, còn một; yêu cầu chưa hoàn tất |
   | 15:40 | M vẫn là bên nhận giữ A/B theo phiếu, nếu chưa có bàn giao kế tiếp | U đã nhận C, trễ hạn gốc 40 phút | Hết phần cần lấy; yêu cầu không đạt hạn gốc, mục tiêu khắc phục C đạt |

   U tới 15:30; chờ C sẵn sàng 15:35, rồi phục vụ 5 phút, nên **max(15:30, 15:35) + 5 = 15:40**. Về kho sớm nhất 15:55, trước 16:10. Phép tính khả thi dựa trên quyền, tải và tiếp cận đã cho, không chỉ nhìn thời gian đến điểm.

   | Người/phạm vi | Quyền nhận còn hiệu lực sau 15:15 | Nhận giữ sau 15:40 |
   |---|---|---|
   | M với A/B | Không tạo lại nhiệm vụ lấy cho phần đã nhận | Hai kiện, 10 kg, căn cứ nhận 14:58 |
   | M với C | Đã dừng nhận C từ 15:12 | Không có nhận giữ C |
   | U với C | Có nhiệm vụ C đã được nhận, tới khi hoàn tất | Một kiện, 5 kg, căn cứ nhận 15:40 |

   Tổng vẫn là ba kiện, 15 kg = 10 + 5, không phải năm kiện sau khi thêm nhiệm vụ U. Ở cấp kiện, A/B đạt nên tỷ lệ đúng hạn là 2/3; ở cấp yêu cầu đòi nhận đủ, YC-R không đạt nên 0/1. Mục tiêu khắc phục C đạt 1/1 trong phạm vi mục tiêu ấy, không được thay thế mẫu số đánh giá ban đầu.

   Hai tiêu chí nghiệm thu: gửi lại cùng phiếu A/B lúc 15:45 không tăng số kiện đã nhận hoặc tạo lượt lấy mới; bản phân công cũ không phục hồi quyền nhận C của M hoặc làm mất căn cứ U nhận C. Nếu phát sinh chứng cứ trái với các kết luận đã chấp nhận, phải mở xét lại đúng phạm vi và giữ lịch sử, không âm thầm lấy bản đến cuối làm kết quả.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “đã quá giờ, chưa rõ kết quả” không đồng nghĩa “nhân viên chưa lấy hàng”?
2. Một yêu cầu có hai kiện nhận đúng hạn, một kiện nhận trễ thì đánh giá cấp yêu cầu và cấp kiện khác nhau thế nào?
3. ETA mới là 11:00 có thể tự thay cam kết 10:30 không? Cần phân biệt dự báo với quyết định nào?
4. Sau khi đổi người cho phần chưa nhận, hai kiện đã trên xe cũ thuộc nhận giữ của ai?
5. Vì sao cần lưu cả thời điểm sự việc và thời điểm bằng chứng được chấp nhận khi làm báo cáo quá giờ?
6. Vì sao đóng công việc khắc phục lấy không cho phép đóng chênh lệch COD hoặc yêu cầu giải thích chất lượng?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. **Thiếu thông tin không phủ định sự việc.** Thiết bị có thể ngoại tuyến hoặc chứng từ chưa kiểm nhận; cần xác minh đúng phần hàng và bên bàn giao trước khi kết luận hoặc điều người nhận lại. Tín hiệu quá giờ thúc đẩy xử lý, không tự là bằng chứng chưa nhận.
2. **Hai mẫu số trả lời hai câu hỏi.** Nếu cấp yêu cầu đòi toàn phạm vi, yêu cầu không đạt dù 2/3 kiện đạt; tỷ lệ kiện cho thấy mức ảnh hưởng. Không dùng số lần ghé hoặc lượt quét thay số yêu cầu/kiện.
3. **Không.** ETA là dự báo có căn cứ tại một thời điểm; sửa đổi cam kết cần thẩm quyền, chấp thuận, phạm vi và phiên bản theo chính sách. Mục tiêu cứu trễ sau hạn phải được đo riêng, không xóa hạn gốc.
4. **Bên nhận giữ đã được xác nhận vẫn giữ trách nhiệm đó.** Chuyển người phân công phần còn lại không chuyển hàng đã nhận; chỉ bằng chứng bàn giao thực tế hợp lệ mới xác nhận thay đổi nhận giữ cho hai kiện ấy.
5. **Để tách thực hiện dịch vụ với độ trễ dữ liệu.** Thời điểm sự việc hỗ trợ đánh giá đúng/trễ hạn hồi cứu; mốc chấp nhận chỉ ra tại mỗi thời điểm doanh nghiệp biết đủ điều gì. Giữ cả hai ngăn báo trễ giả và sửa lịch sử nhận biết.
6. **Vì chúng là nghĩa vụ khác với bằng chứng và người xử lý riêng.** Hết phần cần lấy chỉ hoàn tất việc lấy; thiếu nộp COD cần đối soát/giải quyết tiền, phản hồi chất lượng cần kết luận và phản hồi có thẩm quyền. Đóng gộp sẽ che phần việc còn mở.

</details>

## Checklist nghiệm thu

- [ ] Hồ sơ chỉ rõ mốc đánh giá, cửa sổ, ngày, múi giờ và quy tắc biên của cam kết đang có hiệu lực.
- [ ] Phạm vi theo dõi nối được từ yêu cầu đến đúng tập kiện; không lấy lượt quét làm số kiện nhận.
- [ ] Tách nguy cơ trễ, quá hạn chưa rõ kết quả, nhận trễ đã xác minh và nguyên nhân được duyệt.
- [ ] Mỗi lời báo/chứng từ giữ nguồn, thời điểm phát sinh, tiếp nhận và chấp nhận; không đổi giờ nhận thành giờ tải ảnh.
- [ ] Bảng phần đã nhận/còn mở có căn cứ và bên giữ gần nhất; không giao lại phần đã lên xe.
- [ ] Trước khi cấp quyền mới, có căn cứ dừng đúng phần của nhiệm vụ cũ và người mới xác nhận đúng phiên bản.
- [ ] Phương án khắc phục kiểm đủ thời gian, tải, tiếp cận, quyền và hạn bàn giao kho; phần không khả thi có người quyết định.
- [ ] Kết quả cam kết gốc và mục tiêu khắc phục được đo riêng, có mẫu số/cấp đo và mốc dữ liệu.
- [ ] Bản tin trùng hoặc phân công cũ đến muộn không tăng số kiện/lượt nhận hay khôi phục quyền đã dừng.
- [ ] Đóng việc lấy vẫn chuyển phần phát, COD và phản hồi chất lượng còn mở sang đúng vai trò, có tham chiếu và hạn xử lý.

## 8. Ghi nhớ khi rà soát một danh sách quá giờ

Với mỗi yêu cầu, hãy lần theo chuỗi **cam kết có hiệu lực → phạm vi còn mở → bằng chứng thực tế → người có quyền thực hiện → phương án khả thi → kết quả được nghiệm thu**. Tách kết luận tại mốc dữ liệu khỏi kết luận hồi cứu, giữ nguyên dấu vết hạn cũ và mục tiêu khắc phục.

Một hồ sơ được xử lý tốt không nhất thiết là hồ sơ cuối cùng được tô “đúng hạn”. Nó phải cho phép giải thích đúng hàng nào nhận trễ, hàng nào chỉ cập nhật muộn, phần việc nào đã chuyển người hợp lệ và nghĩa vụ nào vẫn còn mở sau khi kiện đã rời người gửi.

## Tài liệu tham khảo

- [UPS: Pickup Status](https://www.ups.com/ipr/pickup-status-check?loc=en_PR): tham khảo việc tra cứu yêu cầu lấy bằng định danh yêu cầu và thông tin điểm. Đây là công cụ của một dịch vụ cụ thể, không phải quy tắc xác định trễ cho tình huống giả định trong bài.
- [DHL Vietnam: Prepare your shipment on MyDHL+](https://www.dhl.com/discover/en-vn/starter-hub/prepare-shipment-on-mydhl): tra cứu mục Pickup Arrangement về đặt lấy và giới hạn của giờ lấy mong muốn khi nhân viên đang đi tuyến; không dùng ví dụ của hãng để tự đặt cam kết cho tình huống giả định.
- [GS1: EPCIS and CBV Linked Data Model, ObjectEvent](https://ref.gs1.org/epcis/ObjectEvent): đối chiếu cách mô tả đối tượng, địa điểm và thời gian sự kiện. Phân biệt thời điểm sự việc với thời điểm kho sự kiện ghi nhận dữ liệu; các quy tắc điều phối lại, cam kết và COD trong bài là mô hình nghiệp vụ giả định riêng.
