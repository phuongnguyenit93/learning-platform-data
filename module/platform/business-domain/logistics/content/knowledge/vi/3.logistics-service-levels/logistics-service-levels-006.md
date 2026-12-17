# Dịch vụ giao hẹn giờ, giao có xác nhận và giao cho người được ủy quyền

> Một cuộc gọi báo “sắp tới” không tự tạo ra một lịch giao đã được hai bên chấp nhận, và có chữ ký chưa đủ chứng minh đã giao cho đúng người. Khi phân tích dịch vụ giao nhận đặc biệt, phải xác định rõ khung giờ, phạm vi kiện, điều kiện người nhận và bằng chứng đủ để chốt kết quả; không dùng một dấu xác nhận chung để thay cho tất cả các điều kiện đó.

## Mục tiêu học tập

- Phân biệt lịch hẹn đã được chấp nhận, bằng chứng giao và phạm vi nhận thay trong một lần giao nhiều kiện.
- Thiết kế bộ điều kiện quyết định được bàn giao cho ai, vào lúc nào và đối với những kiện nào.
- Kiểm chứng kết quả đúng khung giờ bằng mốc sự việc, phiên bản lịch và POD đúng phạm vi.
- Xử lý việc hết hạn, thu hồi hoặc xung đột chỉ dẫn nhận thay mà không xóa lịch sử hay giao vượt quyền.
- Đối chiếu số kiện thực giao, giao dịch COD và bảng kê nộp khi thiết bị gửi trùng hoặc cập nhật muộn.

Bài học tập trung vào cách chuyển ba yêu cầu dịch vụ thành quy tắc vận hành: giao theo lịch hẹn, ghi nhận xác nhận nhận hàng và giao cho người được cho phép nhận thay. Các mã, thời điểm, số tiền, cách xét cửa sổ thời gian và chính sách trong ví dụ là dữ liệu giả định để học, không phải điều kiện của một hãng vận chuyển hay kết luận về hiệu lực pháp lý của giấy ủy quyền.

## 1. Ba yêu cầu phục vụ ba mục tiêu khác nhau

| Yêu cầu | Vấn đề cần giải quyết | Điều phải được chốt | Điều không được suy ra |
|---|---|---|---|
| Giao hẹn giờ | Bố trí hàng, người nhận và năng lực giao trong khoảng đã thống nhất | Khoảng thời gian, địa điểm, phạm vi kiện, mốc được tính hoàn thành, bên chấp nhận | Có lịch là đã giao; ETA là cam kết; tới cổng đúng giờ là mọi nghĩa vụ đã hoàn tất |
| Giao có xác nhận | Có căn cứ kiểm tra kết quả bàn giao | Ai xác nhận, xác nhận phần hàng nào, bằng phương thức nào, bằng chứng nào được giữ | Một ảnh hoặc chữ ký chứng minh mọi kiện hay cả nội dung bên trong đã đủ |
| Giao cho người được ủy quyền | Cho phép một người khác nhận trong phạm vi đã được phê duyệt | Ai cho phép, cho ai, đối tượng nào, thời hạn, điều kiện, quyền thu/thanh toán liên quan | Ai ở địa chỉ cũng được nhận; có mã OTP là có mọi quyền; nhận thay đồng nghĩa được sửa COD |

Ba yêu cầu có thể kết hợp. Một kiện có thể phải được giao trong khung giờ đã xác nhận, cho đúng người nhận thay có hiệu lực và có bằng chứng gắn với kiện đó. Đạt hai điều kiện không tự bù cho điều kiện thứ ba.

Tên dịch vụ không đủ để mô hình hóa. Chẳng hạn, [FedEx Vietnam có các tùy chọn chữ ký khác nhau](https://www.fedex.com/en-vn/shipping/signature-options.html), còn [DHL On Demand Delivery](https://delivery.dhl.com/on-demand-delivery.xhtml?ctrycode=VN) trình bày việc chọn ngày giao và chỉ định bên nhận thay như những lựa chọn riêng. Đây là ví dụ về sự khác nhau giữa cấu hình dịch vụ; không được lấy tên sản phẩm của một hãng làm quy tắc chung cho mạng giao nhận đang phân tích.

Cần hỏi người vận hành về **điều kiện thực tế của dịch vụ đã mua**, chứ không chỉ hỏi “có giao hẹn giờ không?”. Một số dịch vụ chỉ cho chọn ngày, một số có khung giờ, một số có giới hạn địa bàn hoặc loại hàng. Khả năng thay đổi người nhận cũng có thể bị giới hạn bởi chỉ dẫn của bên gửi và điều kiện dịch vụ. Trong phạm vi bài học, những giới hạn đó được ghi thành cấu hình đã chấp thuận, không tự suy đoán từ mong muốn của người nhận.

## 2. Đặt điều kiện đúng cấp đơn, kiện, vận đơn và lần giao

**Đơn hàng** biểu diễn nhu cầu thương mại; **kiện hàng** là phần hàng vật lý được bàn giao; **vận đơn** liên kết phạm vi dịch vụ vận chuyển; **lần giao** ghi một lượt thực hiện với phạm vi cụ thể. Các điều kiện phải chỉ rõ đang gắn với cấp nào.

Ví dụ, đơn `DH-601` có hai kiện `K-A` và `K-B` cùng vận đơn `VD-601`. Người nhận đồng ý lịch chiều cho cả hai nhưng người nhận thay chỉ được phép nhận `K-A`. Nếu nhân viên gặp người nhận thay và giao A, kết quả đúng là A đã giao theo phạm vi được phép, B còn đang do nhân viên giữ. Không được ghi cả vận đơn “đã giao” vì đã lấy được một chữ ký.

Bảng cấu hình cần tránh các trường mơ hồ như `confirmed=true`:

| Nhóm dữ liệu | Nội dung nghiệp vụ cần giữ | Ví dụ rõ nghĩa |
|---|---|---|
| Lịch hẹn | Mã lịch, phiên bản, kiện, địa điểm, khoảng giờ và múi giờ | `HEN-601/v1`, A+B, điểm X, D1 14:00–16:00, UTC+07 |
| Chấp nhận lịch | Bên xác nhận, căn cứ, lúc xác nhận, trạng thái hiệu lực | Người nhận N và điều phối chấp nhận qua kênh đã xác thực |
| Phân công giao | Mã lần giao, kiện thực xuất, người thực hiện, lịch áp dụng | `LG-01` mang A+B theo HEN-601/v1 |
| Điều kiện nhận | Người nhận chỉ định hoặc hồ sơ nhận thay có hiệu lực | N; hoặc Q nhận riêng A theo `UT-01` |
| Bằng chứng giao | Kiện thực nhận, lần giao, người thực nhận, kết quả và căn cứ | `POD-A-01` xác nhận riêng A trong LG-01 |
| Thu hộ | Nghĩa vụ phải thu theo phần hàng, giao dịch thực thu và bên giữ tiền | A: 450.000 đồng; `THU-A-01` do nhân viên giao thu |

Một lần giao có thể mang nhiều kiện, nhưng chi tiết kết quả từng kiện phải giữ được sự khác nhau về người nhận, tiền phải thu và ngoại lệ. Không đếm mỗi lần quét hoặc mỗi lần tải lại POD thành một lần giao mới. Ngược lại, khi B được phân công giao lại vào ngày sau thì cần một lần giao mới, dù vẫn cùng đơn và vận đơn.

## 3. Giao hẹn giờ là một cam kết có vòng đời

### 3.1. Phân biệt đề nghị, đã chấp nhận và đang thực hiện

Vòng đời nghiệp vụ tối thiểu có thể gồm:

1. **Đề nghị lịch:** Người nhận hoặc bên gửi đưa ra ngày, khoảng giờ và địa điểm mong muốn.
2. **Kiểm tra khả năng:** Điều phối đối chiếu vùng phục vụ, vị trí thực tế của kiện, tuyến, người thực hiện và hạn chế nhận hàng.
3. **Chấp nhận lịch:** Những bên theo chính sách phải chấp nhận đã hoàn tất việc xác nhận; tạo phiên bản có hiệu lực.
4. **Phân công:** Gắn lịch đang hiệu lực vào lần giao, xác nhận phạm vi kiện thực xuất.
5. **Thực hiện:** Ghi nhận diễn biến đến điểm, liên hệ, kiểm điều kiện nhận, bàn giao và thu hộ nếu có.
6. **Kết quả:** Đã giao trong lịch, chưa giao, giao ngoài lịch hoặc có phần giao/ phần chưa giao; giữ nguyên nguyên nhân và chứng từ.
7. **Đổi hoặc hủy lịch:** Có yêu cầu, kiểm quyền, chấp nhận và thời điểm hiệu lực; liên kết phiên bản cũ, không xóa quá khứ.

Thông báo đã gửi tới điện thoại chỉ chứng minh đã thực hiện một thao tác thông báo ở mức hệ thống ghi nhận được. Nó không tự chứng minh người nhận đã chấp nhận lịch, trừ khi quy trình dịch vụ đã định nghĩa và có căn cứ đáp ứng cách chấp nhận đó. Tương tự, cuộc gọi không kết nối không được biến thành xác nhận từ khách.

### 3.2. Chốt mốc tính đúng giờ trước khi tính kết quả

Cùng một cửa sổ 14:00–16:00 có ít nhất ba cách hiểu: xe tới điểm, nhân viên bắt đầu bàn giao hoặc người nhận hoàn tất nhận hàng. Nếu đặc tả chỉ ghi “giao trong hai giờ” thì đội giao nhận, chăm sóc khách và báo cáo có thể cùng dùng số liệu khác nhau nhưng đều cho là đúng.

Trong cấu hình minh họa của bài:

- Khung giờ là giờ địa phương UTC+07 của điểm nhận.
- Mốc xét đạt là **thời điểm hoàn thành bàn giao hợp lệ cho từng kiện**, được bằng chứng chấp nhận hỗ trợ.
- Mốc cuối 16:00 được tính trong khung; 16:00:01 nằm ngoài khung nếu dữ liệu đủ độ chính xác để phân biệt.
- Thời điểm máy chủ nhận bản tin không thay thế thời điểm sự việc. Bằng chứng ghi lúc 15:40 nhưng đồng bộ lúc 16:20 có thể vẫn thuộc khung nếu sự việc và bằng chứng được xác minh.
- Chỉ dữ liệu đang mâu thuẫn hoặc chưa xác minh mới ở trạng thái chờ kết luận; không mặc định “đúng giờ” để làm đẹp báo cáo.

Đây là quy tắc bài học, không phải mặc định cho mọi doanh nghiệp. Với một dịch vụ đo mốc đến điểm, phải lưu riêng kết quả đến điểm; không đổi tên nó thành kết quả bàn giao. Ví dụ, tới cổng lúc 15:58 và ký nhận lúc 16:04 có thể đạt mục tiêu đến điểm nhưng không đạt mục tiêu hoàn tất bàn giao trước 16:00 theo cấu hình trên.

### 3.3. Đổi lịch không xóa lần thực hiện trước

Một đề nghị đổi lịch chưa được chấp nhận không tự thay thế lịch cũ. Khi việc đổi lịch có hiệu lực, cần biết:

- Ai đề nghị và có quyền gì đối với các kiện liên quan.
- Lịch nào bị thay thế, lịch nào còn áp dụng cho phần đã giao hoặc phần đang mở.
- Người giữ kiện và điều phối đã nhận được thay đổi hay chưa.
- Thay đổi được chấp nhận lúc nào và có áp dụng cho lần giao đã xuất hay không.
- Sự kiện nào phải được giữ để giải thích một lần giao không thành công trước đó.

Nếu A đã giao lúc 14:40 còn B chưa giao, lịch mới cho B không làm A “chờ giao lại”. Cũng không được sửa đè `HEN-601/v1` thành ngày sau rồi kết luận mọi phần hàng đều đã đúng lịch. Báo cáo cần giữ lịch ban đầu, lý do không hoàn tất B, lịch thay thế và cách đánh giá trách nhiệm theo chính sách đã được phê duyệt. Có lịch mới không tự đồng nghĩa được miễn mọi cam kết cũ.

## 4. Xác nhận giao hàng phải có phạm vi và mức bằng chứng

Bằng chứng giao hàng, thường gọi là POD, là hồ sơ để đối chiếu việc bàn giao. Phương thức có thể là chữ ký, xác nhận điện tử hoặc hình thức được dịch vụ chấp nhận. Điều quan trọng là nó xác nhận **sự việc nào**, không chỉ là tồn tại một tệp ảnh.

Một bộ thông tin nghiệp vụ nên trả lời được:

| Câu hỏi | Nội dung cần xác định | Rủi ro nếu thiếu |
|---|---|---|
| Nhận cái gì? | Tập kiện hoặc phần hàng được phép giao; lượng nếu thuộc phạm vi kiểm | Một chữ ký bị áp cho cả đơn nhiều kiện |
| Nhận trong lần nào? | Mã lần giao và người thực hiện | POD tải lại tạo kết quả mới hoặc gắn nhầm lần thất bại |
| Ai thực nhận? | Danh tính/ vai trò theo mức kiểm của dịch vụ; quan hệ nhận thay nếu có | Bảo vệ, hàng xóm hoặc người không có quyền được ghi thành người nhận chỉ định |
| Đã kiểm điều kiện nào? | Lịch, quyền nhận, tình trạng bao bì, điều kiện thu hộ theo cấu hình | Cứ có chữ ký là bỏ qua mọi hạn chế |
| Khi nào, ở đâu? | Thời điểm sự việc, điểm giao và thời điểm tiếp nhận dữ liệu | Đồng bộ muộn bị coi là giao muộn hoặc làm sai địa bàn |
| Kết quả ra sao? | Đã nhận, từ chối, nhận một phần được phép, bất thường được ghi nhận | Một cờ thành công che khuất kiện còn giữ hoặc bị từ chối |
| Có tiền không? | Liên kết giao dịch thu thực tế nếu phát sinh | Ký nhận bị hiểu là đã thu và đã nộp COD |

Một ảnh kiện đặt tại sảnh không tự chứng minh người được phép đã nhận. Chữ ký của Q không tự chứng minh Q có quyền nhận B. Mã OTP đúng không tự chứng minh mọi điều kiện dịch vụ khác đã đạt; cần xác định mã dùng cho mục đích nào, ai được sử dụng và có ràng buộc với đúng kiện/lần giao hay không. Không biến một phương thức xác nhận thành bảo đảm tuyệt đối về danh tính.

Cũng phải tách **nhận kiện kín** với **xác nhận nội dung bên trong**. Nếu quy trình chỉ kiểm đếm kiện và tình trạng bao bì, POD không được diễn đạt thành “đã nhận đủ mọi sản phẩm theo đơn”. Ngược lại, dịch vụ có kiểm hàng phải xác định danh mục kiểm, giới hạn thao tác và kết quả từng phần theo thỏa thuận. Bài này không mặc định nhân viên được mở hàng hoặc sao chụp giấy tờ cá nhân.

Với dữ liệu cá nhân, yêu cầu nghiệp vụ nên ghi rõ mục đích, thông tin tối thiểu được thu, người có quyền xem và cơ chế bảo vệ theo chính sách được phê duyệt. Không yêu cầu lưu toàn bộ ảnh giấy tờ tùy tiện chỉ vì cần xác nhận nhận thay. Sự tiện lợi cho tra cứu không tự tạo quyền thu thập hoặc chia sẻ dữ liệu.

## 5. Nhận thay là một quyền có giới hạn, không phải thuộc tính của địa chỉ

### 5.1. Mô tả hồ sơ nhận thay

Trong mô hình của bài, một hồ sơ nhận thay có ít nhất các ý nghĩa sau:

| Thành phần | Ví dụ | Cần phân biệt |
|---|---|---|
| Bên đưa ra chỉ dẫn | Người nhận N qua kênh được phép; bên gửi chấp thuận nếu dịch vụ yêu cầu | Người báo tin không nhất thiết có quyền thay người nhận |
| Người được phép nhận | Q, với cách kiểm theo dịch vụ | Người có mặt ở cùng nhà không tự được coi là Q |
| Đối tượng | Riêng `K-A`, không gồm K-B | “Nhận hộ đơn này” có thể quá rộng nếu đơn thay đổi cấu trúc |
| Hiệu lực | D1 13:00–16:00, tại điểm X | Đúng người nhưng ngoài thời hạn hoặc sai điểm chưa đủ điều kiện |
| Điều kiện | Được nhận kiện kín và thanh toán COD của A; không được đổi địa chỉ | Nhận thay không mặc nhiên cho phép đổi người hưởng tiền hay giảm phải thu |
| Trạng thái | Đã duyệt, còn hiệu lực, đã sử dụng theo phạm vi, bị thu hồi | Có hồ sơ cũ không có nghĩa luôn được dùng |
| Căn cứ và lịch sử | Mã UT-01, kênh xác nhận, thời điểm phê duyệt/thu hồi | Không chỉ lưu dòng ghi chú không truy được nguồn |

Hệ thống không nhất thiết dùng các tên trường này, nhưng phải giữ đủ ý nghĩa để người vận hành ra quyết định. Nếu chỉ có ghi chú “khách đồng ý”, cần truy tiếp: khách nào, đồng ý điều gì, cho ai, với kiện nào và hiệu lực ra sao.

### 5.2. Kiểm điều kiện trước khi bàn giao

Một quyết định giao cho Q cần đối chiếu đồng thời:

1. Chính dịch vụ và chỉ dẫn bên gửi có cho phép hình thức nhận thay đang yêu cầu không.
2. Chỉ dẫn nhận thay xuất phát từ bên có quyền và đã được chấp thuận theo quy trình.
3. Người thực nhận đáp ứng cách kiểm nhận diện của dịch vụ; không lấy thông tin nhân viên tự nhập làm bằng chứng duy nhất nếu quy trình đòi bước khác.
4. Hồ sơ còn hiệu lực tại thời điểm bàn giao, đúng địa điểm và chưa bị thu hồi hoặc sử dụng ngoài phạm vi.
5. Đúng tập kiện, điều kiện xác nhận và nghĩa vụ COD; mọi thay đổi tiền phải có căn cứ độc lập.
6. Không có xung đột giữa bản chỉ dẫn trên thiết bị và chỉ dẫn mới đã được tiếp nhận mà chưa được giải quyết.

Không đủ điều kiện thì **giữ hàng theo quy trình, ghi lý do và giao người xử lý**, thay vì yêu cầu người đứng tại cửa ký cho xong. Không cần tự kết luận người đó gian lận; có thể chỉ là hồ sơ chưa cập nhật, nhầm phạm vi hoặc thiếu dữ kiện. Trạng thái và hướng xử lý phải phản ánh đúng mức chắc chắn.

### 5.3. Phân biệt cho nhận thay với cho để hàng không cần người nhận

“Giao cho Q” đòi hỏi Q hoặc vai trò được chỉ định thực sự tiếp nhận theo điều kiện. “Để tại vị trí đã chấp thuận” là một kiểu chỉ dẫn khác, có điều kiện khác. Không được suy từ việc N cho Q nhận thay sang quyền để kiện trước cửa khi Q vắng.

Tương tự, ký trước hoặc chấp thuận điện tử không mặc nhiên thay thế bước bàn giao trực tiếp của mọi dịch vụ. [UPS mô tả các yêu cầu chữ ký và điều kiện giao riêng](https://www.ups.com/us/en/support/shipping-support/shipping-services/signature-requirements); vì vậy BA phải đối chiếu chính sách đúng sản phẩm và thị trường thay vì sao chép một cách xử lý chung. Bài này không áp các ngưỡng tuổi hoặc điều kiện pháp lý của một quốc gia vào mạng giả định.

## 6. Luồng quyết định cho lần giao kết hợp ba yêu cầu

```mermaid
flowchart TD
    A["Lần giao có kiện và lịch đang hiệu lực"] --> B["Kiểm điều kiện điểm giao và khung giờ"]
    B --> C["Đối chiếu người nhận và quyền nhận thay"]
    C --> D{"Đủ căn cứ nhận đúng phạm vi?"}
    D -->|Không| E["Giữ kiện, ghi lý do, xin xử lý theo thẩm quyền"]
    D -->|Có| F["Đối chiếu kiện, điều kiện xác nhận và COD"]
    F --> G{"Đủ điều kiện bàn giao?"}
    G -->|Không| E
    G -->|Có| H["Bàn giao đúng phần hàng và ghi thực thu"]
    H --> I["Lưu POD gắn kiện, lần giao và người thực nhận"]
    I --> J["Đánh giá lịch từ thời điểm sự việc được xác minh"]
    E --> K["Giao lại hoặc đổi lịch khi được chấp thuận"]
    J --> L["Tổng hợp kết quả từng kiện, đối soát tiền riêng"]
    K --> L
```

“Kiểm khung giờ” trong sơ đồ không có nghĩa tự bỏ hàng khi đến ngoài giờ. Nếu ngoài khung, hệ thống cần áp cách xử lý của dịch vụ: xin chấp thuận thực hiện ngoài lịch, lập lại lịch hoặc giữ hàng. Kết quả thực hiện ngoài khung phải được ghi đúng, không sửa mốc hẹn để nó thành trong khung.

Tại một điểm giao, điều kiện có thể khác nhau giữa các kiện. Vì vậy quyết định cuối cần ở cấp đủ chi tiết. Lấy `K-A` làm đại diện cho toàn vận đơn sẽ làm mất khả năng xử lý giao một phần, quyền nhận thay khác nhau hoặc chứng từ của từng phần.

## 7. Ví dụ hoàn chỉnh: hai kiện, lịch hẹn và người nhận thay có phạm vi

### 7.1. Dữ kiện và chính sách đã chốt

Một dịch vụ nội địa giả định có đơn DH-601, vận đơn VD-601, người nhận N tại điểm X. Hai kiện đã được điểm phát kiểm nhận:

| Kiện | COD được phân bổ, đã được chấp thuận | Điều kiện nhận |
|---|---:|---|
| K-A | 450.000 đồng | N hoặc Q theo UT-01 còn hiệu lực |
| K-B | 350.000 đồng | N; chưa có chỉ dẫn cho Q nhận B |
| Tổng | 800.000 đồng | Được giao từng kiện, thu đúng tiền của phần được nhận |

Không có phí phát sinh trong COD của ví dụ. UT-01 cho phép Q nhận riêng A tại X trong D1 13:00–16:00 và thanh toán 450.000 đồng; không cho đổi địa chỉ, giảm COD hoặc mở rộng sang B. Lịch HEN-601/v1 đã được chấp nhận cho A+B vào D1 14:00–16:00, UTC+07. Mốc xét khung là hoàn tất bàn giao hợp lệ của từng kiện như đã nêu ở mục 3.

Thiết bị giao tạm mất mạng. Chính sách giả định cho phép sử dụng chỉ dẫn đã được xác thực và còn hiệu lực trong bộ hồ sơ đã nhận trước khi xuất; nếu phát hiện xung đột, hết hiệu lực hoặc không xác minh được thì giữ kiện chờ điều phối. Quy tắc này là lựa chọn quản trị của tình huống, không phải mặc định rằng mọi giấy ủy quyền ngoại tuyến đều đáng tin.

### 7.2. Nhật ký sự việc và dữ liệu tiếp nhận

| Mã/mốc | Sự việc và bằng chứng | Kết quả đúng phạm vi |
|---|---|---|
| EV-01, D1 13:30 | Điểm phát bàn giao A+B cho nhân viên theo LG-01; hồ sơ lịch và UT-01 đã được nhận | Nhân viên giữ hai kiện; chưa kiện nào đã giao |
| EV-02, D1 14:35 | Tới điểm X, gặp Q; đối chiếu Q và UT-01 theo cách kiểm dịch vụ | Q đủ điều kiện nhận A, chưa đủ điều kiện nhận B |
| EV-03, D1 14:40 | Q nhận A, POD-A-01 gắn K-A/LG-01/UT-01; giao dịch THU-A-01 thực thu 450.000 đồng | A đã giao trong khung; nhân viên giữ khoản thu 450.000 đồng |
| EV-04, D1 14:43 | Q đề nghị lấy cả B; không có căn cứ mở rộng UT-01, N không có mặt | B không được bàn giao; ghi chưa giao do điều kiện người nhận chưa đáp ứng |
| EV-05, D1 16:10 | Điều phối tiếp nhận đề nghị của N, chấp nhận HEN-601/v2 cho B vào D2 10:00–12:00 | B có lịch mới; lịch v1 và kết quả LG-01 vẫn tồn tại |
| EV-05B, D1 16:15 | Nhân viên trả B về điểm phát theo BG-601-B; điểm phát xác nhận thực nhận B, bao bì không ghi bất thường | Điểm phát giữ B chờ LG-02; không tạo POD giao khách hoặc khoản thu B |
| Đồng bộ, D1 16:20 | EV-03 được gửi hai lần với cùng định danh; thiết bị gửi POD cùng khoản thu cũ | Một kết quả giao A và một khoản thu 450.000 đồng; không tạo LG-02 từ bản gửi lại |
| Tiếp nhận muộn, D1 16:25 | EV-01 mới tới máy chủ sau EV-03 | Bổ sung lịch sử xuất giao; không kéo A về đang giao |
| EV-06, D2 10:20 | B được phân công và xuất theo LG-02, lịch v2 | Nhân viên giữ B cho lần thực hiện mới |
| EV-07, D2 10:50 | N nhận B, POD-B-02 hợp lệ, THU-B-02 thực thu 350.000 đồng | B đã giao trong v2; tổng thực thu hai kiện là 800.000 đồng |
| EV-08, kỳ nộp tiền | Bảng kê nộp BK-601 được quỹ xác nhận thực nhận 790.000 đồng, không có khoản điều chỉnh hợp lệ | Chênh lệch cần xử lý 10.000 đồng; không sửa POD hoặc COD của khách cho khớp |

Tại cuối D1, chỉ A đã giao. B chưa đáp ứng điều kiện người nhận và đã có lịch mới; không được gọi B là thất lạc chỉ vì chưa giao, cũng không được ghi B đã giao khi Q ký A. B được điểm phát xác nhận nhận giữ qua BG-601-B sau LG-01; từ mốc đó đến khi xuất LG-02, điểm phát là bên giữ được xác nhận. Như vậy việc đổi lịch không tạo khoảng trống không rõ ai giữ hàng.

Hồ sơ UT-01 chỉ áp dụng cho D1 và A; không được tự dùng lại để giao B cho Q ở D2. Trong diễn biến chính, N trực tiếp nhận B nên không cần mở rộng UT-01. Nếu Q xuất hiện thay N ở D2, phải kiểm một chỉ dẫn nhận thay mới đủ phạm vi và hiệu lực, hoặc giữ B chưa giao.

### 7.3. Sản phẩm đầu ra: kết quả hàng, lịch và tiền

| Phạm vi | Kết quả được chấp nhận | Việc còn phải tách riêng |
|---|---|---|
| A tại cuối D1 | Đã giao Q theo UT-01, POD-A-01; hoàn tất D1 14:40 thuộc khung v1 | Tiền 450.000 đồng đang ở người thu, chưa phải đã nộp quỹ |
| B tại cuối D1 | Chưa giao trong v1; có v2, điểm phát giữ B theo BG-601-B | Nguyên nhân, người xử lý và đánh giá trách nhiệm lịch gốc theo chính sách |
| B sau D2 10:50 | Đã giao N trong LG-02 theo v2, có POD-B-02 | Không sửa LG-01 thành giao thành công |
| VD-601 sau D2 | Cả hai kiện đã giao qua hai lần thực hiện; A do Q nhận, B do N nhận | Không áp một người ký hoặc một thời điểm chung cho cả hai |
| COD sau BK-601 | Thực thu 800.000, quỹ thực nhận 790.000, lệch 10.000 đồng | Chưa đối soát xong; chưa có căn cứ xác nhận đã chuyển trả đủ cho chủ hàng |

Việc B được giao đúng v2 không xóa sự thật B chưa được giao trong v1. Tình huống đủ dữ kiện để xác định kết quả từng khung, nhưng không tự đủ để kết luận bên nào phải bồi thường hoặc được miễn trách nhiệm. Báo cáo nguyên nhân cần dùng quy tắc đánh giá đã được phê duyệt, tách khỏi trạng thái vật lý và bằng chứng nhận hàng.

Bộ quy tắc nghiệm thu đầu ra:

| Mã | Điều kiện kiểm | Kết quả phải thấy |
|---|---|---|
| AC-01 | Q chỉ có UT-01 cho A nhưng yêu cầu nhận A+B | Chỉ A đủ điều kiện; B giữ chưa giao, có lý do cụ thể |
| AC-02 | A có POD hợp lệ 14:40, đồng bộ 16:20 | Thời điểm hoàn tất A là 14:40 sau xác minh, không phải giờ tiếp nhận |
| AC-03 | EV-03, POD-A-01 và THU-A-01 gửi lại | Không tăng số lần giao, số kiện giao hoặc số tiền thu |
| AC-04 | Lịch v2 chỉ áp dụng B | A giữ nguyên kết quả v1; B giữ liên kết v1→v2, không sửa quá khứ |
| AC-05 | B có lần giao mới D2 | LG-02 độc lập với LG-01; không tái sử dụng mã lần cũ cho lượt mới |
| AC-06 | Có POD của A nhưng chưa có POD của B | Không đóng cả vận đơn đã giao; không thu dự kiến B thành thực thu |
| AC-07 | THU-A-01 + THU-B-02 = 800.000, BK-601 nhận 790.000 | Mở lệch 10.000 đồng với đầu mối xử lý, không tự gọi đó là phí |
| AC-08 | UT-01 hết hạn hoặc ngoài phạm vi kiện | Không cho phép bàn giao dựa riêng hồ sơ cũ, cần xử lý chỉ dẫn phù hợp |

Có bốn lý do chọn thiết kế này. **Thứ nhất**, gắn quyền nhận với kiện ngăn một chữ ký làm mất phần hàng còn giữ. **Thứ hai**, lịch có phiên bản giúp giải thích thay đổi thay vì sửa báo cáo hồi tố. **Thứ ba**, tách thời điểm sự việc khỏi tiếp nhận và giữ định danh sự kiện giúp chống thu/giao trùng khi mất mạng. **Thứ tư**, chuỗi COD riêng chỉ ra chênh lệch ở bước nộp tiền mà không làm sai kết quả người nhận đã nhận hàng.

### 7.4. Nhánh ngoại lệ độc lập: thu hồi quyền khi đang giao

Xét một biến thể độc lập với chuỗi chính: trước bàn giao A, điều phối đã tiếp nhận việc thu hồi UT-01 nhưng thiết bị nhân viên chưa có thông tin mới. Khi nhân viên phát hiện thông báo hoặc thấy hồ sơ mâu thuẫn, không dùng bản cũ để cố hoàn tất; giữ A và xin xác minh bằng kênh cho phép. Ghi đủ các mốc thu hồi, tiếp nhận, cập nhật và sự việc thực tế để điều tra.

Nếu POD đã tồn tại và tranh chấp mới xuất hiện sau đó, không tự xóa POD hay ghi rằng A chưa từng được giao. Giữ dấu vết kết quả đã ghi, mở hồ sơ tranh chấp và điều chỉnh theo quyết định có thẩm quyền. Bài học không kết luận quyền nhận có hiệu lực pháp lý thế nào trong mọi trường hợp mất mạng; nó yêu cầu hệ thống không che giấu xung đột và không dựng lại quá khứ chỉ để có trạng thái đẹp.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả cụ thể | Cách sửa |
|---|---|---|
| Dùng ETA làm lịch hẹn đã xác nhận | Nhân viên và khách hiểu khác nhau về cam kết; đổi dự báo làm đổi cả hạn | Tách đề nghị, lịch được chấp nhận và dự báo; lưu căn cứ chấp nhận |
| Chỉ ghi “giao 14–16 giờ”, không chốt mốc đo | Đến cổng đúng giờ nhưng bàn giao muộn vẫn bị báo đạt ở bộ phận khác | Chốt loại mốc, múi giờ, cách xét biên và mức bằng chứng trước khi tính |
| Có một POD thì đóng cả vận đơn | Kiện chưa giao bị ẩn, COD dự kiến bị tính đã thu | Bắt buộc phạm vi POD và tổng hợp từ kết quả từng kiện |
| Người ở địa chỉ hoặc có OTP được mặc định có quyền nhận | Giao sai phạm vi người nhận thay, bỏ qua hạn chế dịch vụ | Kiểm quyền, người thực nhận, thời hạn, kiện và mục đích của phương thức xác nhận |
| Ghi nhận thay mà không lưu căn cứ hoặc hiệu lực | Không giải thích được vì sao Q được nhận khi có tranh chấp | Hồ sơ chỉ dẫn có nguồn, phạm vi, trạng thái, mốc hiệu lực và liên kết bằng chứng |
| Đồng bộ lại POD tạo lần giao và tiền thu mới | Thống kê số lần/tiền tăng giả | Tách định danh sự kiện, lần giao và giao dịch thu; đối chiếu bản gửi lại |
| Đổi lịch bằng cách sửa đè lịch cũ | Mất kết quả không hoàn tất ban đầu, không phân tích được nguyên nhân | Giữ phiên bản cũ, chấp thuận thay đổi và phạm vi áp dụng mới |
| Ký nhận được coi là đã nộp đủ COD | Bỏ sót người đang giữ tiền hoặc tiền nộp thiếu | Đối chiếu phải thu, thực thu, nộp quỹ và chuyển trả theo chứng từ riêng |

## Bài thực hành

Bốn bài dưới đây độc lập với nhau; không cộng dồn tiền hay lịch giữa các bài. Chính sách đều là cấu hình học tập, không phải quy định chung.

### Bài 1. Một hồ sơ nhận thay cho hai kiện có điều kiện khác nhau

**Dữ kiện:** Vận đơn VD-T1 có A và B. COD A là 200.000 đồng, B là 500.000 đồng. Dịch vụ cho giao từng kiện. Chỉ dẫn đã được duyệt cho P nhận A trong ngày D1 tại điểm Y, không gồm B. P đáp ứng bước kiểm người nhận, có mặt ở Y, đề nghị trả 700.000 đồng để lấy cả hai. Người nhận chỉ định chưa xác nhận chỉ dẫn bổ sung.

**Yêu cầu đầu ra:** Lập bảng quyết định cho A và B gồm: được phép giao hay chưa, tiền cần thu nếu thực sự giao, bằng chứng cần ghi và việc cần xử lý tiếp. Giải thích tại sao số tiền P sẵn sàng trả không tự mở rộng quyền nhận.

### Bài 2. Xét lịch từ thời điểm sự việc và phạm vi từng kiện

**Dữ kiện:** Lịch H2/v1 cho C và D là D1 09:00–11:00, UTC+07, mốc đo là hoàn tất bàn giao hợp lệ, biên cuối được tính. C có POD xác minh lúc 10:55, máy chủ nhận lúc 11:20 và nhận lại cùng mã lúc 11:25. D chưa có POD; nhân viên tới điểm lúc 10:50 nhưng người nhận D không có mặt. Dịch vụ chưa có quy tắc tự tạm dừng đồng hồ vì vắng người nhận.

**Yêu cầu đầu ra:** Bảng kết quả lịch cho C và D; số kiện đã giao, số kết quả giao từ hai bản gửi C; các mốc phải lưu. Nêu dữ kiện còn cần để quyết định xử lý trách nhiệm hoặc lịch mới của D.

### Bài 3. Thiết kế tiêu chí nghiệm thu cho đổi lịch và tiền nộp thiếu

**Dữ kiện:** E có COD 300.000 đồng, người nhận chỉ định là R. Lịch H3/v1 D1 15:00–17:00 được thay bằng H3/v2 D2 08:00–10:00, việc đổi lịch đã được các bên cần thiết chấp nhận lúc D1 14:00 trước xuất giao. F là kiện khác cùng đơn, đã giao D1 theo lịch riêng, thực thu 400.000 đồng. E giao R trong LG-E-02 lúc D2 09:30, POD hợp lệ, thực thu 300.000 đồng. Bảng kê nộp đúng phạm vi hai khoản chỉ được quỹ xác nhận 680.000 đồng, không có bù trừ hợp lệ. Một bản tin chuẩn bị giao E từ D1 đến máy chủ sau POD D2.

**Yêu cầu đầu ra:** Ít nhất bốn tiêu chí nghiệm thu bao gồm hiệu lực lịch, bảo toàn kết quả F, xử lý bản tin muộn và đối chiếu COD. Lập bảng kết quả hàng/tiền cuối tình huống, nêu số chênh lệch và hồ sơ cần mở.

### Bài 4. Ranh giới hiệu lực và tranh chấp sau đồng bộ

**Dữ kiện:** Kiện G có COD 250.000 đồng, người nhận chỉ định là M. Lịch H4/v1 là D1 15:00–16:00, UTC+07; mốc hoàn tất bàn giao và biên cuối được tính. Chỉ dẫn UT-G/v1 cho S nhận G tại Z trong cùng khung, biên cuối được tính. Không có quyền để hàng khi S vắng. Khi thiết bị mất mạng, chỉ được dùng bản chỉ dẫn đã xác thực còn hiệu lực và không có dấu hiệu xung đột; nếu không đáp ứng thì phải giữ kiện và xin điều phối.

Xét **hai biến thể độc lập**:

- **A:** Nhân viên gặp S, hoàn tất đúng điều kiện lúc 16:00:00, có POD và khoản thu 250.000 đồng; máy chủ nhận lúc 16:20. Sau đó tiếp nhận tranh chấp của M. Chưa có quyết định nào xác nhận POD sai hoặc hủy giao dịch.
- **B:** Đến 16:00:01 mới có thể bàn giao; nhân viên biết bộ hồ sơ chỉ có UT-G/v1, chưa được gia hạn. S đề nghị nhân viên ghi lùi thời điểm về 16:00:00 để nhận cho kịp. Chưa có POD hay khoản thu.

**Yêu cầu đầu ra:** Lập bảng cho mỗi biến thể gồm quyết định bàn giao/kết quả hiện có, kết quả xét lịch, trạng thái POD và COD, hồ sơ cần mở. Viết ít nhất bốn tiêu chí kiểm thử, có kiểm ranh giới thời gian, việc nhận bản tin muộn, quyền nhận thay và bảo toàn bằng chứng sau tranh chấp. Không cộng tiền hai biến thể.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Phân biệt khả năng thanh toán với quyền nhận.**

   | Kiện | Quyết định từ dữ kiện | COD nếu giao hợp lệ | Bằng chứng và việc tiếp theo |
   |---|---|---:|---|
   | A | Đủ điều kiện theo chỉ dẫn, vẫn cần hoàn tất bàn giao | 200.000 đồng | POD gắn A, lần giao, P và chỉ dẫn; giao dịch thu riêng nếu phát sinh |
   | B | Chưa được bàn giao cho P | Chưa ghi thực thu 500.000 đồng | Giữ B, ghi bên nhận giữ, lý do thiếu phạm vi và người xác minh chỉ dẫn bổ sung |

   Tiền P đề nghị trả không thay thế quyết định của bên có quyền cho nhận B. Đề bài chưa cho biết A đã thực sự bàn giao hoặc khoản tiền nào đã được thu; vì vậy không ghi cả 700.000 đồng vào thực thu chỉ từ lời đề nghị. Nếu A được giao và thu đúng tiền, vận đơn mới hoàn tất một phần.

2. **Chỉ một kiện được xác nhận đã giao.**

   | Kiện | Kết quả bàn giao | Kết quả H2/v1 | Dữ liệu cần giữ |
   |---|---|---|---|
   | C | Đã giao một lần theo POD đã xác minh | Trong khung vì hoàn tất 10:55 | Mốc sự việc 10:55; tiếp nhận 11:20; lần gửi lại 11:25; cùng định danh POD/sự kiện |
   | D | Chưa có bằng chứng bàn giao | Chưa hoàn tất trong v1 theo dữ kiện | Mốc tới 10:50, nguyên nhân chưa giao, bên giữ D, lịch gốc và yêu cầu xử lý |

   Hai bản gửi C chỉ tạo **một** kết quả giao C, không làm tổng thành hai kiện hoặc tự tạo lần giao mới. Để xử lý D cần quy tắc về người nhận vắng, bên có quyền đổi lịch, căn cứ chấp nhận lịch mới và cách đánh giá nguyên nhân. Không tự tạo khoảng tạm dừng hay kết luận trách nhiệm khi cấu hình chưa cho phép.

3. **Bốn tiêu chí nghiệm thu tối thiểu:**

   - Khi H3/v2 đã được chấp nhận có hiệu lực cho E trước xuất giao, lần giao mới tham chiếu v2 và kết quả 09:30 nằm trong khung; v1 vẫn có lịch sử thay thế.
   - Khi E đổi lịch, lịch/POD và khoản thu 400.000 đồng của F không bị đổi theo vì khác phạm vi kiện.
   - Khi bản tin chuẩn bị giao D1 tới sau POD D2, lưu diễn biến hợp lệ nhưng không kéo E từ đã giao về đang giao, không tạo khoản thu thứ hai.
   - Khi hai giao dịch thực thu tổng 700.000 đồng nhưng quỹ chỉ nhận 680.000 đồng, mở chênh lệch 20.000 đồng; không điều chỉnh POD hay nghĩa vụ khách để cân số.

   | Đối tượng | Kết quả cuối | Chứng từ hoặc phần còn mở |
   |---|---|---|
   | E | Đã giao R lúc D2 09:30 trong v2; thực thu 300.000 đồng | LG-E-02, POD, giao dịch thu và lịch v2 |
   | F | Đã giao theo lịch riêng; thực thu 400.000 đồng | Giữ nguyên POD và giao dịch của F |
   | Hai khoản COD | Thực thu 700.000; quỹ nhận 680.000; lệch 20.000 đồng | Hồ sơ chênh lệch gắn bảng kê, hai khoản thu, người nộp/người nhận quỹ và đầu mối xử lý |

   Hai kiện đã giao nhưng đối soát tiền chưa xong. Chưa có căn cứ để xác nhận chuyển trả đủ tiền cho chủ hàng; khoản thiếu cũng chưa tự là phí hoặc gian lận.

4. **Tách kết quả đã xảy ra khỏi quyết định chưa được phép.**

   | Biến thể | Kết quả bàn giao/lịch | POD và COD | Hồ sơ cần xử lý |
   |---|---|---|---|
   | A | Theo dữ kiện, đã hoàn tất hợp lệ lúc 16:00:00, thuộc biên cuối của lịch và chỉ dẫn | Giữ POD; một khoản thực thu 250.000 đồng, chưa suy ra đã nộp quỹ | Mở tranh chấp của M, lưu mốc tiếp nhận, chứng cứ và người quyết định; chưa tự đảo kết quả |
   | B | 16:00:01 nằm ngoài cả lịch và UT-G/v1; chưa được bàn giao dựa trên bộ hồ sơ cũ | Chưa có POD, chưa có thực thu; G vẫn cần bên giữ được xác nhận | Giữ kiện, ghi yêu cầu giao ngoài khung và nhu cầu chỉ dẫn còn hiệu lực; xin xử lý qua kênh được phép |

   Bộ kiểm thử có thể gồm:

   - Với cùng độ chính xác giây và hai biên cuối được tính, 16:00:00 còn trong khung; 16:00:01 không được xử lý như mốc đó.
   - POD của A phát sinh hợp lệ 16:00:00 nhưng nhận 16:20 thì xét theo sự việc đã xác minh; tiếp nhận muộn không tự biến thành giao muộn hoặc một lần giao mới.
   - Khi chỉ UT-G/v1 hết hạn, không cho biến thể B hoàn tất bàn giao cho S bằng cách ghi lùi giờ; phải có căn cứ nhận phù hợp và phương án lịch được chấp thuận trước khi thực hiện tiếp.
   - Khi A bị tranh chấp nhưng chưa có quyết định xác định sai, giữ POD và khoản thu để tra soát, không tự xóa hoặc ghi G chưa từng giao. Nếu sau đó cần điều chỉnh, gắn quyết định và dấu vết sửa thay vì che lịch sử.
   - Không có chỉ dẫn để hàng thì S vắng không được đổi sang để hàng tại Z. Việc này vẫn cần kiểm ngay cả khi khung giờ còn hiệu lực.

   Chỉ biến thể A có khoản thực thu được nêu; không cộng 250.000 đồng của một kịch bản giả định khác vào báo cáo A.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao xác nhận đã gửi thông báo lịch không mặc nhiên chứng minh người nhận đã chấp nhận lịch đó?
2. Một chữ ký gắn với một vận đơn có luôn đủ để đóng kết quả mọi kiện không? Cần thông tin gì để quyết định?
3. Có mã OTP đúng thì đã đủ quyền nhận thay và thay đổi COD chưa? Vì sao?
4. Khi lịch mới chỉ áp dụng kiện chưa giao, dữ liệu nào của kiện đã giao phải được bảo toàn?
5. Vì sao phải phân biệt POD phát sinh lúc 15:40 với dữ liệu tiếp nhận lúc 16:20 khi xét khung kết thúc 16:00?
6. Giao hàng thành công nhưng bảng kê nộp tiền thiếu có cần đảo trạng thái giao hàng để đối soát không?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Gửi thông báo là hành động của hệ thống hoặc bên gửi, còn chấp nhận là hành động đáp ứng quy trình của bên có quyền. Phải có căn cứ và trạng thái chấp nhận theo chính sách, không thay chúng bằng một dấu gửi thành công.
2. Không tự động. Cần phạm vi kiện thực nhận, lần giao, người thực nhận, điều kiện đã kiểm và ngoại lệ ghi trên bằng chứng. Nếu chữ ký chỉ xác nhận A hoặc chưa rõ phạm vi, không được áp cho B chỉ vì cùng vận đơn.
3. Chưa đủ. OTP là một phương thức xác nhận có mục đích riêng; quyền nhận phải còn hiệu lực, đúng người, kiện và điều kiện dịch vụ. Quyền nhận hoặc trả tiền cho kiện không đồng nghĩa quyền sửa số phải thu hay người hưởng tiền.
4. Giữ lịch và phiên bản đã áp dụng, lần giao, POD, thời điểm, người nhận và giao dịch thu của kiện đã giao. Thay lịch B không được đưa A về hàng chờ hoặc thay kết quả đánh giá của A vì phạm vi thay đổi khác nhau.
5. Giờ tiếp nhận thể hiện lúc hệ thống biết sự kiện, không phải lúc bàn giao. POD được xác minh lúc 15:40 có thể chứng minh trong khung; nếu bằng chứng mâu thuẫn thì chờ xác minh thay vì mặc định đúng giờ hoặc lấy 16:20 thay cho sự việc.
6. Không. Khi POD vẫn hợp lệ, kết quả hàng được giữ nguyên; mở sai lệch ở chuỗi tiền với giao dịch thu, bảng kê, xác nhận quỹ và người xử lý. Đảo giao để cân tiền sẽ làm sai cả lịch sử hàng lẫn căn cứ tra soát.

</details>

## Checklist nghiệm thu

- [ ] Mỗi lịch nêu rõ phạm vi kiện, điểm giao, múi giờ, mốc đo và cách xét hai biên.
- [ ] Phân biệt được đề nghị lịch, lịch đã chấp nhận và ETA; có căn cứ chấp nhận truy được nguồn.
- [ ] Lần giao tham chiếu đúng phiên bản lịch có hiệu lực; thay đổi không sửa đè lần đã thực hiện.
- [ ] Hồ sơ nhận thay xác định người có quyền chỉ dẫn, người nhận thay, tập kiện, thời hạn và điều kiện sử dụng.
- [ ] Có đường xử lý cụ thể khi chỉ dẫn hết hạn, thu hồi, xung đột hoặc không xác minh được lúc mất mạng.
- [ ] POD cho biết kiện thực nhận, lần giao, người thực nhận và căn cứ; không suy ra kiểm đủ nội dung kiện kín.
- [ ] Một kiện giao thành công không tự đóng kiện còn giữ hoặc toàn bộ vận đơn nhiều kiện.
- [ ] Bản gửi lại giữ định danh và không tăng số lần giao, số kiện đã giao hay giao dịch thực thu.
- [ ] Bản tin đến muộn giữ cả thời điểm sự việc/tiếp nhận, không tự kéo lùi kết quả đã có bằng chứng.
- [ ] Bảng kê COD được đối chiếu với đúng khoản thực thu; chênh lệch và tranh chấp có hồ sơ, người xử lý và lịch sử riêng.

## 8. Ghi nhớ khi nghiệm thu yêu cầu dịch vụ

Một đặc tả dùng được phải giúp người giao biết **có được bàn giao lúc này, cho người này, với những kiện này hay không**, và giúp người tra soát giải thích kết quả bằng bằng chứng. Lịch, người nhận, POD và COD có liên quan nhưng không thay thế nhau.

Khi gặp một trường hợp mới, lần theo bốn câu hỏi: lịch nào đang có hiệu lực, quyền nhận bao phủ phần hàng nào, chứng từ xác nhận đúng điều gì, và tiền đang ở bước nào. Nếu chưa trả lời được, phải giữ phần chưa xác minh và chỉ ra người xử lý, không dùng “đã giao” hoặc “khách đã xác nhận” để đóng toàn bộ hồ sơ.

## Tài liệu tham khảo

1. [FedEx Vietnam — Delivery Signature Options](https://www.fedex.com/en-vn/shipping/signature-options.html): tham khảo việc tách các tùy chọn xác nhận/chữ ký của một nhà cung cấp cụ thể; đối chiếu điều kiện áp dụng thay vì coi mọi chữ ký có cùng ý nghĩa.
2. [DHL Express — On Demand Delivery tại Việt Nam](https://delivery.dhl.com/on-demand-delivery.xhtml?ctrycode=VN): tham khảo sự phân biệt giữa thay đổi ngày giao và chỉ định bên nhận thay trong một dịch vụ cụ thể; không suy mọi địa bàn đều có cùng lựa chọn.
3. [UPS — Signature-Required Deliveries](https://www.ups.com/us/en/support/shipping-support/shipping-services/signature-requirements): tham khảo cách nhà cung cấp mô tả điều kiện xác nhận và giao có yêu cầu chữ ký; đây là trang cho thị trường Hoa Kỳ, không được áp nguyên điều kiện hoặc ngưỡng tuổi vào mạng giao nhận khác.
