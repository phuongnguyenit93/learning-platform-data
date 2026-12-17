# Giới hạn trách nhiệm, giá trị khai báo và yêu cầu mua bảo hiểm

> **Trọng tâm bài học:** Đưa giá trị khai, giới hạn trách nhiệm và yêu cầu bảo hiểm vào đúng cổng nhận/xuất của từng kiện, không nhầm với tiền thu hộ. **Nguyên tắc cốt lõi:** Chỉ xác nhận điều kiện bảo vệ hoặc khoản thanh toán khi có căn cứ đúng đối tượng, phạm vi và thẩm quyền; lựa chọn mua, phí đã thu, mã quét và hạn mức không thay thế quyết định đó.

## Mục tiêu học tập

- Phân biệt giá trị hàng, giá trị khai được chấp nhận, giới hạn trách nhiệm, số tiền bảo hiểm và COD trong cùng một hồ sơ giao nhận.
- Thiết kế điều kiện chờ/cho phép bàn giao theo từng kiện cùng bằng chứng, phiên bản và người kiểm.
- Kiểm chứng phạm vi hồ sơ khi đổi tuyến, đổi nhãn hoặc tách kiện mà không nhân đôi giá trị và nghĩa vụ thu hộ.
- Tính mức dự kiến theo một quy tắc giả định đã cho, đồng thời tách yêu cầu tổn thất, quyết định và khoản đã thanh toán.
- Xử lý phản hồi trùng, đến muộn hoặc thao tác mất mạng mà vẫn giữ được lịch sử nhận giữ và chênh lệch COD.

## Bối cảnh và phạm vi

Một kiện hàng có giá trị 18 triệu đồng, COD 6 triệu đồng và một giới hạn trách nhiệm được thỏa thuận là ba con số phục vụ ba mục đích khác nhau. Nếu dùng một trường “giá trị hàng” cho cả ba, hệ thống có thể thu sai tiền, nhận một kiện chưa đáp ứng điều kiện bảo hiểm hoặc hứa bồi thường vượt quá căn cứ đã được chấp nhận.

Bài học tập trung vào cách đưa các điều kiện bảo vệ hàng vào luồng nhận đơn, nhận kiện, bàn giao và xử lý sự cố. Các mã, ngưỡng tiền, quy tắc dịch vụ và phép tính trong ví dụ đều là giả định để học phân tích nghiệp vụ. Khi áp dụng thật, bộ phận có thẩm quyền phải xác nhận luật, hợp đồng vận chuyển và điều kiện bảo hiểm phù hợp; bài học không xác định quyền lợi bảo hiểm hay trách nhiệm pháp lý cho một vụ việc cụ thể.

## 1. Tách các lớp trách nhiệm và các loại giá trị

**Trách nhiệm nhận giữ trong vận hành** trả lời ai đang tiếp nhận, bảo quản hoặc vận chuyển kiện theo bằng chứng bàn giao. **Trách nhiệm bồi thường** trả lời một bên phải thanh toán thiệt hại nào theo căn cứ được áp dụng. Việc một bên đang giữ kiện là dữ kiện quan trọng để điều tra, nhưng chưa tự chứng minh bên đó gây ra tổn thất hoặc phải trả toàn bộ giá trị khai báo.

Bên cạnh trách nhiệm của nhà vận chuyển, **bảo hiểm hàng hóa** có phạm vi, điều kiện hiệu lực và cơ chế giải quyết quyền lợi riêng. Doanh nghiệp vận chuyển có bảo hiểm trách nhiệm của chính mình cũng chưa chứng minh chủ hàng đã có bảo hiểm hàng hóa cho kiện đang gửi. Cần xác định đúng người được bảo hiểm, đối tượng bảo hiểm và hồ sơ làm phát sinh bảo vệ.

| Khái niệm | Câu hỏi nghiệp vụ | Dữ liệu cần giữ | Điều không được suy ra |
| --- | --- | --- | --- |
| Giá trị hàng có chứng từ | Hàng này có căn cứ giá trị nào? | Loại chứng từ, số tiền, tiền tệ, phần hàng được chứng minh | Giá bán niêm yết luôn là thiệt hại được chấp nhận |
| Giá trị khai báo khi gửi | Chủ hàng đã khai giá trị nào cho phạm vi nào? | Số khai báo, đơn vị khai báo, phiên bản, người khai và bằng chứng | Cứ khai là được chấp nhận hoặc được trả đủ |
| Giá trị khai báo được dịch vụ chấp nhận | Cấu hình vận chuyển đã nhận mức khai nào? | Kết quả kiểm tra, người hoặc quy tắc chấp nhận, điều kiện kèm theo | Đã phát hành một hợp đồng bảo hiểm hàng hóa |
| Giới hạn trách nhiệm áp dụng | Có trần nào cần xét khi đánh giá yêu cầu bồi thường? | Cơ sở tính, đơn vị giới hạn, phiên bản điều khoản, ngoại lệ | Đó là khoản mặc định phải trả sau mọi sự cố |
| Số tiền bảo hiểm | Hồ sơ bảo hiểm ghi số tiền nào cho đối tượng được bảo vệ? | Đơn/chứng nhận, tiền tệ, hạn mức, cơ sở định giá | Mọi tổn thất trong và ngoài tuyến đều được chi trả |
| COD cần thu | Người nhận phải trả bao nhiêu theo phương án thu đã duyệt? | Phân bổ cho phần hàng, lần giao và điều kiện thu | Đây là giá trị của toàn bộ hàng hoặc hạn mức bồi thường |
| Thiệt hại yêu cầu và thiệt hại được chấp nhận | Bên yêu cầu đề nghị gì, cơ quan xử lý công nhận gì? | Hồ sơ tổn thất, căn cứ tính, kết luận và người duyệt | Số tiền yêu cầu bằng số tiền đã được duyệt |

Số tiền bảo hiểm có thể được xác định trên một cơ sở khác với số tiền trên hóa đơn hàng, tùy điều kiện đã thỏa thuận. Vì vậy, không đặt quy tắc chung “số tiền bảo hiểm luôn bằng giá trị khai báo”. Nếu có quy tắc quy đổi hoặc cộng thêm chi phí được chấp nhận, lưu chính quy tắc đó cùng phiên bản, thay vì biến nó thành một tỷ lệ ngầm trong màn hình.

Một số nhà cung cấp phân biệt riêng việc tăng giới hạn trách nhiệm và sản phẩm bảo hiểm. Chẳng hạn, trang giải pháp bảo vệ kiện của UPS trình bày Declared Value bên cạnh các giải pháp bảo vệ và bảo hiểm khác nhau. Đây là lý do cần tra đúng sản phẩm, quốc gia và điều khoản, thay vì coi mọi nút “bảo vệ hàng” đều là mua bảo hiểm. [UPS: Package Protection Solutions](https://www.ups.com/us/en/support/shipping-support/shipping-services/package-protection).

## 2. Đọc một giới hạn trách nhiệm như điều kiện nghiệp vụ

Một con số “tối đa 8 triệu” chưa đủ để dựng yêu cầu. Người phân tích cần chốt nó được áp cho **mỗi kiện, mỗi vận đơn, mỗi sự cố hay một tổng hạn mức khác**. Khi đổi cách đóng kiện hoặc chuyển sang đối tác khác, kết quả không được tự thay đổi chỉ vì hệ thống có nhiều hồ sơ hơn.

Cần ghi rõ ít nhất các yếu tố sau trong cấu hình dịch vụ đã được phê duyệt:

| Yếu tố cần chốt | Ví dụ câu hỏi vận hành | Hệ quả đối với hệ thống |
| --- | --- | --- |
| Chủ thể và vai trò | Đơn vị đang ký dịch vụ hay nhà thầu chặng có nghĩa vụ gì? | Không lấy điều khoản của nhà thầu thay cho điều khoản với chủ hàng |
| Phạm vi thiệt hại | Mất, hỏng, chậm giao hay sai sót thu hộ được xem theo quy tắc nào? | Tách loại yêu cầu; không dùng một công thức cho mọi nguyên nhân |
| Đơn vị giới hạn | Theo kiện, vận đơn, khối lượng hay một sự kiện tổn thất? | Giữ mẫu số và tập đối tượng của phép tính |
| Căn cứ giá trị | Chứng từ nào đủ để chứng minh phần hàng bị ảnh hưởng? | Lưu hồ sơ nguồn, không chỉ giữ số cuối cùng |
| Điều kiện tăng giới hạn | Cần khai trước, kiểm hàng, xác nhận và khoản phí nào? | Có cổng kiểm soát trước bàn giao và trạng thái chờ rõ ràng |
| Loại trừ hoặc điều kiện riêng | Hàng dễ vỡ, bao gói không đạt hoặc chặng hoàn được xử lý thế nào? | Chặn hoặc chuyển duyệt đúng trường hợp; không tự hứa bảo vệ |
| Thời điểm áp dụng | Phiên bản nào gắn với lần nhận hàng? | Không lấy bảng điều khoản hiện tại để sửa ngược hồ sơ cũ |
| Quyền đánh giá, phê duyệt | Ai kết luận trách nhiệm, mức tổn thất và số tiền? | Nhân viên nhận hàng không được tự chốt khoản bồi thường |

Không tự gắn một giới hạn mẫu vào tất cả phương thức vận tải hoặc mọi tuyến nội địa/quốc tế. Tài liệu FIATA về Model Rules nêu riêng cơ sở trách nhiệm, loại trừ và giới hạn tiền; đồng thời lưu ý sự khác nhau về yêu cầu áp dụng theo quốc gia. Trong phân tích thực tế, đây là căn cứ để yêu cầu người phụ trách pháp chế/hợp đồng xác nhận bộ điều khoản, không phải để sao chép một quy tắc mẫu vào hệ thống rồi coi là luật. [FIATA: Model Rules on Freight Forwarding Services](https://fiata.org/n/model-rules-on-freight-forwarding-services-update/).

### Ví dụ phép tính chỉ có ý nghĩa sau khi đã qua cổng thẩm định

Giả sử một dịch vụ học tập quy định: với một yêu cầu hỏng hàng đã được bộ phận xử lý xác nhận thuộc trách nhiệm, mức dự kiến không vượt quá phần thiệt hại hợp lệ, giá trị khai báo đã chấp nhận của phần bị ảnh hưởng và trần 8 triệu đồng cho chính phạm vi đó. Không có ngoại lệ khác trong bài toán này.

- Thiệt hại hợp lệ: 5.000.000 đồng.
- Giá trị khai báo được chấp nhận của kiện bị ảnh hưởng: 18.000.000 đồng.
- Trần áp dụng trong giả định: 8.000.000 đồng.
- Kết quả theo **riêng mô hình đã cho**: nhỏ nhất trong ba giá trị, tức 5.000.000 đồng.

Kết quả này chưa phải lệnh chi, không phải công thức pháp luật chung và không phải cách tính quyền lợi bảo hiểm. Nếu chưa xác nhận trách nhiệm, chưa có cơ sở thiệt hại hoặc điều khoản áp dụng chưa rõ, đầu ra là **chờ thẩm định**, không phải tự động 0 đồng hoặc 8 triệu đồng. Tương tự, COD 6 triệu đồng không tham gia phép tính này chỉ vì nó có trên vận đơn.

## 3. Khai báo giá trị phải bám đúng phần hàng và phiên bản

Một đơn hàng có thể đi từ nhiều kho, chia thành nhiều kiện, nằm trên nhiều vận đơn và được giao qua nhiều lần. Bảng khai giá trị cần nối được về phần hàng cụ thể để khi chỉ một kiện hỏng, hồ sơ không kéo toàn bộ giá trị của đơn vào yêu cầu cho kiện đó.

Ví dụ, đơn `DH-830` có tổng giá trị hàng khai 33 triệu đồng. Ba kiện lần lượt được khai 18 triệu, 12 triệu và 3 triệu đồng. Nếu giao diện yêu cầu “giá trị vận đơn”, cần xác định vận đơn đó bao gồm những kiện nào, số tổng có phải dữ liệu suy ra từ các phân bổ hay một khai báo ở cấp khác, và bên dịch vụ chấp nhận đơn vị nào. Không vừa cộng tổng 33 triệu trên đầu vận đơn, vừa cộng lại 33 triệu trên các kiện để ghi thành 66 triệu được bảo vệ.

Những dữ liệu cốt lõi cần giữ gồm:

- **Đối tượng và phạm vi:** mã kiện, dòng hàng, số lượng, mã vận đơn liên quan; không chỉ một tên người gửi.
- **Giá trị và tiền tệ:** phân biệt 18.000.000 VND với 18.000 USD; lưu cơ sở quy đổi nếu phải đối chiếu hai tiền tệ.
- **Căn cứ:** hóa đơn, chứng từ mua, bảng kê hoặc loại bằng chứng được dịch vụ chấp thuận; trạng thái đã kiểm hay còn thiếu.
- **Lịch sử:** số khai ban đầu, số sửa đổi, nguyên nhân, người gửi đề nghị, thời điểm phát sinh và thời điểm hệ thống tiếp nhận.
- **Kết quả chấp nhận:** chấp thuận, từ chối hoặc chờ; người/quy tắc ra quyết định và điều kiện phải hoàn tất.
- **Ràng buộc liên quan:** yêu cầu bảo hiểm, ngưỡng kiểm tra riêng, quyền giao một phần và điều kiện chuyển hoàn.

**Sửa giá trị sau khi đã có sự cố là một trường hợp cần kiểm soát riêng.** Hệ thống có thể nhận chứng từ bổ sung để thẩm định, nhưng không ghi đè lịch sử rằng một mức khai cao hơn đã được chấp nhận trước bàn giao. Phải giữ tách ngày chứng từ, ngày yêu cầu thay đổi và thời điểm thay đổi thực sự có hiệu lực.

Nếu tách kiện 18 triệu đồng thành hai kiện con được phân bổ 10 triệu và 8 triệu, lịch sử giá trị hàng phải bảo toàn 18 triệu. Tuy nhiên, hiệu lực khai báo hoặc bảo hiểm cho hai kiện mới **không tự được suy từ phép cộng**. Người có thẩm quyền cần xác nhận việc đổi đối tượng, nhãn và cách đóng có còn thuộc phạm vi đã chấp nhận hay phải điều chỉnh. Cho đến khi rõ, giữ đúng nhánh chờ, không nhân bản hạn mức cũ cho cả hai kiện.

## 4. Yêu cầu mua bảo hiểm là một luồng có bằng chứng

Câu “khách có chọn bảo hiểm” chỉ phản ánh một yêu cầu. Người phân tích cần phân biệt các mốc **đề nghị, có phương án/chào phí, gửi yêu cầu, được xác nhận hiệu lực và đóng/điều chỉnh hồ sơ**. Tên trạng thái có thể khác giữa các doanh nghiệp; điều kiện chuyển phải kiểm chứng được.

| Mốc hồ sơ | Bằng chứng tối thiểu theo thiết kế dịch vụ | Điều được phép thông báo | Điều phải tránh |
| --- | --- | --- | --- |
| Chưa yêu cầu | Lựa chọn của khách và kết quả kiểm điều kiện dịch vụ | Chưa yêu cầu bảo hiểm qua dịch vụ này | Khẳng định khách không có bảo hiểm ở nơi khác |
| Đã yêu cầu | Phạm vi, giá trị, tuyến, chủ thể và chỉ dẫn cụ thể | Đã nhận yêu cầu, đang xử lý | “Kiện đã được bảo hiểm” |
| Chờ điều kiện | Có điều kiện còn thiếu và người xử lý: chứng từ, kiểm bao gói hoặc thông tin khác | Nêu chính xác điều đang chờ | Cho rằng đã thu phí là hết điều kiện |
| Đã gửi hồ sơ | Mã yêu cầu và xác nhận nhận hồ sơ của bên tiếp nhận | Hồ sơ đã được gửi | Đồng nhất tiếp nhận kỹ thuật với chấp nhận rủi ro |
| Đã xác nhận | Chứng từ có thẩm quyền và kiểm khớp đối tượng, giá trị, tuyến, thời gian, điều kiện | Phạm vi đã được xác nhận theo tài liệu cụ thể | Hứa trả đủ giá trị trong mọi tình huống |
| Cần rà soát thay đổi | Có đổi tuyến, chuyển hoàn, tách kiện hoặc sửa giá trị ảnh hưởng phạm vi | Đang kiểm tra hiệu lực đối với thay đổi | Tự kết luận mất hiệu lực hoàn toàn hoặc vẫn bao phủ mọi chặng |
| Kết thúc/hủy theo căn cứ | Quyết định, thời điểm và hậu quả được xác nhận | Trạng thái theo hồ sơ được duyệt | Dùng yêu cầu hủy để xóa một sự cố đã xảy ra |

Hồ sơ đã xác nhận cần cho phép truy ra: bên bảo hiểm, bên thu xếp nếu có, người được bảo hiểm, đối tượng, số tiền/tiền tệ, tuyến/phương thức, điều kiện thời gian, các điều kiện đặc biệt, mức khấu trừ nếu áp dụng và hướng dẫn thông báo tổn thất. Không tự suy tất cả chi tiết từ tên một gói dịch vụ.

Bảo hiểm theo từng chuyến và thỏa thuận theo kỳ cũng cần cách kiểm khác nhau. Với một hợp đồng theo kỳ, phải xác định doanh nghiệp có cần khai báo từng lô, giới hạn mỗi chuyến, loại hàng được nhận và giới hạn tuyến hay không. Chỉ lưu mã hợp đồng năm mà không kiểm sự phù hợp của kiện chưa đủ để mở cổng xuất hàng. DHL Global Forwarding có mô tả riêng lựa chọn bảo hiểm cho một lô và lựa chọn theo một thời kỳ; điều kiện cụ thể vẫn cần đọc trên hồ sơ được cấp. [DHL Global Forwarding: Cargo Insurance](https://www.dhl.com/vn-en/home/global-forwarding/products-and-solutions/cargo-insurance.html).

### “Bắt buộc mua” phải chỉ rõ nguồn yêu cầu

Trong phân tích logistics, yêu cầu có thể đến từ **chính sách của dịch vụ, thỏa thuận khách hàng, điều kiện đối tác hoặc một quy định áp dụng đã được xác nhận**. Ghi rõ nguồn nào, phiên bản nào, ai chấp thuận và hành động nào bị chặn. Không tự đổi “dịch vụ này yêu cầu” thành “pháp luật bắt buộc”, hoặc dùng một quy định của tuyến này cho tuyến khác.

Nếu dịch vụ cho phép chủ hàng sử dụng bảo hiểm bên ngoài, hệ thống cần trạng thái kiểm chứng từ và tiêu chí chấp nhận phạm vi đó. Không ép mua trùng qua đơn vị vận chuyển chỉ vì màn hình chỉ có hai lựa chọn “có mua/không mua”. Ngược lại, việc khách từ chối mua không tự cho phép bỏ một điều kiện bắt buộc của sản phẩm đã chọn. Cần đổi sang sản phẩm được phép, xin phê duyệt đúng thẩm quyền nếu chính sách cho phép, hoặc từ chối nhận theo căn cứ.

```mermaid
flowchart TD
    A["Nhận mô tả hàng, giá trị và dịch vụ"] --> B["Kiểm đối tượng cùng điều kiện nhận"]
    B --> C{"Có yêu cầu bảo hiểm cho phạm vi này?"}
    C -->|Không| D["Ghi kết quả kiểm và lựa chọn đã xác nhận"]
    C -->|Có| E["Kiểm hồ sơ sẵn có hoặc gửi yêu cầu mới"]
    E --> F{"Có bằng chứng đủ điều kiện hiệu lực?"}
    F -->|Chưa| G["Giữ phạm vi chờ và giao người xử lý"]
    G --> E
    F -->|Có| H["Chốt kết quả, phạm vi và phiên bản"]
    D --> I["Kiểm bằng chứng bàn giao từng kiện"]
    H --> I
    I --> J["Theo dõi kho, chặng và lần giao"]
    J --> K["Có thay đổi: rà soát phạm vi bảo vệ"]
    J --> L["Có sự cố: mở hồ sơ tổn thất riêng"]
    L --> M["Đối chiếu quyết định và khoản thanh toán"]
```

## 5. Gắn cổng kiểm soát vào kho và từng lần bàn giao

Cổng kiểm soát cần chặn **đúng hành động**, không chỉ tô đỏ một nhãn trên đơn. Một kiện có thể được phép nhập khu chờ bảo quản nhưng chưa được phép giao cho chặng vận chuyển. Nếu việc giữ tại kho trước nhận vận chuyển có điều kiện riêng, cần ghi rõ đơn vị nhận giữ, căn cứ, thời điểm và bằng chứng; không im lặng coi mọi giai đoạn đều được bảo vệ như nhau.

Một thiết kế nghiệp vụ có thể gồm các cổng sau:

1. **Trước chấp nhận dịch vụ:** kiểm loại hàng, giá trị, tuyến và sản phẩm; hiển thị điều kiện hoặc từ chối có lý do.
2. **Trước nhận giữ thực tế:** xác định ai được tiếp nhận hàng khi hồ sơ còn chờ, tình trạng bao gói và giới hạn phần việc được làm.
3. **Trước bàn giao xuất chặng:** kiểm phiên bản khai giá và bằng chứng đáp ứng điều kiện bảo hiểm cho từng kiện liên quan.
4. **Khi đổi tuyến, đối tác hoặc cấu trúc kiện:** xác định trường thay đổi nào cần rà soát, ai phê duyệt và phần hàng nào phải chờ.
5. **Khi có tổn thất:** giữ hàng/chứng từ phù hợp quy trình, ghi tình trạng, người tiếp nhận, thông báo đúng đầu mối; không tự sửa giá trị đã chấp nhận.
6. **Trước đóng hồ sơ:** đối chiếu quyết định, các khoản đã thanh toán và việc còn mở, thay vì đóng toàn bộ vì tracking hiện “đã giao”.

Nhật ký quét phục vụ xác nhận **diễn biến vật lý**, không làm thay vai trò của chứng nhận bảo hiểm. Một bản quét “đã xuất” trong khi điều kiện bảo hiểm chưa đủ là sự kiện cần ghi nhận và xử lý vượt cổng, không phải lý do tự chuyển hồ sơ bảo hiểm thành “đã xác nhận”. Tương tự, không xóa bản quét để che việc bàn giao sai điều kiện.

| Tình huống dữ liệu | Quy tắc cần chốt | Đầu ra nghiệp vụ mong muốn |
| --- | --- | --- |
| Thiết bị gửi lại cùng bản quét nhập khu chờ | Dùng định danh sự kiện và phạm vi kiện để nhận diện gửi lại | Một lần nhận giữ; giữ dấu vết bản gửi lại mà không nhân bản hàng |
| Phản hồi hồ sơ bảo hiểm được gửi lại | Kiểm mã yêu cầu và phiên bản phản hồi, không chỉ chuỗi “thành công” | Một kết quả chấp nhận tương ứng, không thu phí hoặc tạo chứng nhận mới vì trùng tin |
| Phản hồi cũ “đang chờ” đến sau xác nhận hợp lệ | Đối chiếu quan hệ và hiệu lực hồ sơ | Bổ sung lịch sử; không tự lùi trạng thái hiện tại |
| Mất mạng lúc giao chặng | Thực hiện quy trình dự phòng đã duyệt, ghi bằng chứng quyết định và phạm vi | Có thể kiểm lại vì sao cho đi hoặc giữ lại; không cấp quyền vượt điều kiện mặc định |
| Sửa giá trị sau thời điểm phát hiện hỏng | Giữ lịch sử bản khai và thời điểm có hiệu lực | Hồ sơ bổ sung để thẩm định, không tạo lịch sử khai cao trước sự cố |
| Đối tác báo chặng hoàn khác tuyến đã xác nhận | Mở yêu cầu rà soát phạm vi bảo vệ | Có người xử lý và chỉ dẫn giữ/bàn giao; không tự gắn “được bảo hiểm” cho chặng mới |

## 6. Ví dụ hoàn chỉnh: ba kiện, một hồ sơ còn chờ và một sự cố hỏng

### 6.1. Dữ kiện và các quy tắc giả định đã chốt

Dịch vụ học tập `LH-BAO-02` chấp nhận ba kiện của đơn `DH-830`, vận đơn `VD-830`. Toàn bộ số tiền dưới đây là VND, không có phí vận chuyển gộp vào COD. Dịch vụ cho phép xử lý và giao tách từng kiện.

| Kiện | Giá trị hàng được khai và chấp nhận | COD phải thu nếu khách nhận kiện | Tình trạng ban đầu của yêu cầu bảo hiểm |
| --- | ---: | ---: | --- |
| `K-A` | 18.000.000 | 6.000.000 | Có hồ sơ riêng của chủ hàng, chờ đối chiếu phạm vi |
| `K-B` | 12.000.000 | 0 | Khách đã yêu cầu thu xếp, chưa có xác nhận hiệu lực |
| `K-C` | 3.000.000 | 1.200.000 | Không yêu cầu thu xếp qua dịch vụ |
| **Tổng** | **33.000.000** | **7.200.000** | Không có một trạng thái chung thay cho cả ba hồ sơ |

Các quy tắc dùng riêng cho ví dụ:

- `R-01`: kiện có giá trị khai trên 10 triệu đồng phải có bằng chứng bảo hiểm phù hợp được bộ phận phụ trách chấp nhận trước bàn giao xuất chặng. Được sử dụng hồ sơ bên ngoài. Đây là điều kiện giả định của sản phẩm, không phải một ngưỡng pháp luật.
- `R-02`: kho được nhận giữ kiện chưa đủ hồ sơ tại khu chờ theo phiếu riêng, nhưng chưa được xuất chặng. Bên giữ và tình trạng hàng vẫn phải được xác nhận.
- `R-03`: việc đã thu khoản phí thu xếp không tự mở cổng. Phải kiểm đối tượng, giá trị, tuyến, điều kiện thời gian và chứng từ xác nhận có thẩm quyền.
- `R-04`: khai báo được chấp nhận của từng kiện không tự thay đổi khi giao một phần, thay nhãn hoặc tạo thêm lần giao.
- `R-05`: chỉ ghi COD thực thu cho kiện được chấp nhận giao và có chứng từ thu tương ứng; tiền thu và tiền nộp được theo dõi riêng.
- `R-06`: sự cố hỏng hàng mở hồ sơ riêng, bộ phận có thẩm quyền xác định trách nhiệm và phối hợp hồ sơ bảo hiểm. Không tự động trả bằng giá trị khai báo.

### 6.2. Chuỗi diễn biến và quyết định được phép

| Mốc | Sự kiện và bằng chứng | Quyết định đúng phạm vi |
| --- | --- | --- |
| Ngày D, 08:00 | Kho xác nhận nhận giữ ba kiện theo `PG-830`; bao gói ban đầu được ghi tình trạng | Ghi kho giữ A/B/C; A và B chờ kiểm điều kiện xuất, C đủ điều kiện riêng của ví dụ |
| 08:20 | Bộ phận phụ trách đối chiếu chứng từ `BH-A-01`: đúng K-A, 18 triệu, phạm vi chặng đã chọn và thời gian phù hợp | Chấp nhận điều kiện R-01 cho A, giữ tham chiếu hồ sơ và người kiểm |
| 08:30 | Hồ sơ K-B chỉ có yêu cầu `YCBH-B-01` cùng biên nhận phí thu xếp | B tiếp tục chờ, không ghi “đã có bảo hiểm” |
| 09:00 | A và C được bên chặng nhận theo `BG-830-01`; B ở khu chờ | Ghi đã xuất A/C, chưa xuất B; VD-830 có kết quả bàn giao một phần |
| 10:30 | Có chứng từ xác nhận K-B theo `BH-B-01`, kiểm phù hợp giá trị 12 triệu và bắt đầu hiệu lực trước giờ bàn giao dự kiến | Bộ phận phụ trách chấp nhận điều kiện và mở cổng xuất riêng B |
| 11:00 | B được bên chặng nhận theo `BG-830-02` | Ghi xuất B dựa vào lần bàn giao này; không sửa bảng kê 09:00 thành nhận đủ |
| D+1 | Tại điểm phát, A được ghi nhận vỏ hỏng; lần giao `LG-A-01` khách từ chối, không thu tiền; có ảnh và biên bản `BB-A-01` | A chưa giao, đang được giữ tại điểm phát; mở hồ sơ tổn thất để kiểm, chưa kết luận mức trách nhiệm |
| D+1 | C giao thành công trong `LG-C-01`, POD đúng K-C, thu 1.200.000; B giao thành công trong `LG-B-01`, không thu COD | C và B hoàn tất kết quả giao riêng; không kéo A thành thành công |
| Đồng bộ sau đó | Cùng sự kiện giao C được gửi lại; bản quét “đang chuyển” của A đến sau biên bản hỏng | Không thu COD C lần hai; giữ lịch sử A, không xóa hồ sơ sự cố vì bản tin cũ |
| Kỳ nộp tiền | Bảng kê `BK-C-01` xác nhận thực nộp 1.180.000 cho khoản thực thu C | Mở chênh lệch COD 20.000; không tự đưa vào yêu cầu hỏng hàng A |

Giả sử bước kiểm sau đó xác nhận phần thiệt hại hợp lệ của A là 5 triệu đồng. Hồ sơ vẫn phải lưu **yêu cầu của chủ hàng**, **kết quả đánh giá trách nhiệm vận chuyển** và **kết quả xử lý bảo hiểm** thành các lớp riêng. Chỉ khi bộ phận có thẩm quyền xác nhận các điều kiện giả định ở mục 2 mới có thể ghi mức dự kiến 5 triệu theo mô hình trách nhiệm đó. Chưa có quyết định chi bảo hiểm thì số tiền bảo hiểm được duyệt vẫn là “chưa có quyết định”, không được suy ra 18 triệu hoặc cộng thêm 18 triệu vào khoản trách nhiệm.

### 6.3. Sản phẩm phân tích: phiếu kết quả và tiêu chí nghiệm thu

Phiếu điều hành tại thời điểm cuối chuỗi trên có thể thể hiện:

| Phạm vi | Hàng và nhận giữ | Điều kiện bảo vệ | Việc tiền còn mở |
| --- | --- | --- | --- |
| K-A | Chưa giao; điểm phát giữ, hồ sơ hỏng `BB-A-01` | Điều kiện trước xuất đã được kiểm; hồ sơ yêu cầu đang thẩm định theo chứng từ liên quan | Chưa thu COD 6 triệu; chưa có quyết định thanh toán tổn thất |
| K-B | Đã giao, có POD và lần giao riêng | Cổng xuất mở từ bằng chứng nhận được lúc 10:30, không từ biên nhận phí lúc 08:30 | COD bằng 0 theo phương án; không có khoản thu để nộp |
| K-C | Đã giao, có POD; không còn hàng trong chặng | Không thuộc ngưỡng bắt buộc của ví dụ; không ghi rằng không thể có quyền khiếu nại | Thu 1.200.000, nộp 1.180.000; còn lệch 20.000 |
| VD-830 / DH-830 | Kết quả hỗn hợp; chưa đóng toàn bộ vì A còn mở | Không dùng nhãn bảo hiểm chung để thay trạng thái từng kiện | Chưa thu không đồng nghĩa thất thoát; chênh lệch tiền tách khỏi tổn thất hàng |

Các tiêu chí nghiệm thu cụ thể:

1. **B chưa đủ hồ sơ:** Given B có yêu cầu và biên nhận phí nhưng thiếu xác nhận hiệu lực, When lập bảng kê xuất lúc 09:00, Then không đưa B vào tập kiện được bên chặng xác nhận nhận.
2. **Hồ sơ A từ bên ngoài:** Given chính sách chấp nhận bảo hiểm bên ngoài và hồ sơ A phù hợp, When người có thẩm quyền xác nhận kiểm tra, Then không buộc mua lại qua dịch vụ chỉ vì trường “mua qua chúng tôi” là không.
3. **Bản quét vượt cổng:** Given điều kiện B chưa đạt, When có bản tin “đã xuất” gửi tới, Then lưu sự kiện thực tế và mở ngoại lệ vượt cổng, không tự tạo bằng chứng bảo hiểm để hợp thức hóa.
4. **Giao một phần:** Given B và C có POD nhưng A bị từ chối nhận, When tổng hợp vận đơn, Then giữ A chưa giao và trạng thái tổng hỗn hợp; COD kế hoạch của A không được ghi thành thực thu.
5. **Sự kiện trùng:** Given khoản thu C đã ghi nhận, When cùng sự kiện được gửi lại sau mất mạng, Then không tạo thêm lần giao, khoản thu, phí bảo hiểm hoặc chứng nhận.
6. **Hồ sơ hỏng hàng:** Given A khai 18 triệu và phần thiệt hại đang kiểm, When khách đề nghị 18 triệu, Then lưu yêu cầu và căn cứ; không tự duyệt 18 triệu hoặc lấy COD 6 triệu làm giá trị tổn thất.
7. **Tiền nộp thiếu:** Given thực thu C là 1.200.000 và thực nộp là 1.180.000, When đối chiếu, Then mở chênh lệch 20.000 với đúng bảng kê, không sửa POD, giá trị A hay số tiền khách C đã trả.

### 6.4. Vì sao cần thiết kế như vậy và xử lý nhánh biên

**Thứ nhất, kiểm theo kiện cho phép vận hành tách hợp lệ.** Một hồ sơ còn chờ của B không tự chặn A/C nếu dịch vụ cho giao tách; ngược lại, việc A/C đã đi không làm B đủ điều kiện. Nếu sản phẩm khác yêu cầu xuất trọn bộ, cần thay chính sách chặn, không sửa âm thầm dữ kiện.

**Thứ hai, bằng chứng hiệu lực và bằng chứng nhận hàng có vai trò riêng.** Chứng từ BH-B-01 trả lời điều kiện bảo vệ, BG-830-02 trả lời ai thực nhận B. Hai mã liên kết được nhưng không thay thế cho nhau; nhờ đó điều tra được một lần bàn giao vượt cổng.

**Thứ ba, kết quả hỏng hàng và tiền thu hộ được tách.** Chủ hàng còn 6 triệu chưa thu của A không chứng minh đã mất 6 triệu tiền mặt. Chênh lệch 20.000 của C là khoản đã thu nhưng chưa nộp đủ, cần đầu mối riêng. Không tự coi bảo hiểm hàng hóa bao gồm khoản lệch COD nếu hồ sơ không ghi điều đó.

**Thứ tư, các khoản xử lý phải được đối chiếu để tránh chi trùng.** Nếu nhà vận chuyển và bên bảo hiểm cùng tham gia, hồ sơ phải cho thấy khoản nào đã được trả, bên nhận, phạm vi tổn thất và căn cứ phối hợp. Không suy “được 5 triệu trách nhiệm cộng 18 triệu bảo hiểm” chỉ từ hai hồ sơ đang mở; việc phân bổ, quyền truy đòi hoặc hoàn trả phải theo quyết định được xác nhận.

Nhánh độc lập: nếu A được đề nghị chuyển hoàn qua một đối tác/tuyến chưa thể hiện trong phạm vi đã kiểm, mở yêu cầu rà soát thay đổi. A vẫn có bên nhận giữ và hồ sơ hỏng đang xử lý; hệ thống không tự gia hạn bảo vệ, không tự kết luận đã mất mọi bảo vệ và không coi yêu cầu hoàn là bằng chứng chủ hàng đã nhận lại hàng. Chỉ khi có chỉ dẫn được chấp nhận mới tổ chức bàn giao tiếp; sự kiện phát sinh và thời điểm chấp thuận đều được giữ lại.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả trong vận hành | Cách sửa cụ thể |
| --- | --- | --- |
| Dùng COD làm giá trị hàng khai | Hàng đã trả trước bị coi không có giá trị; phân bổ giao tách sai | Giữ riêng giá trị có căn cứ, khai báo được chấp nhận và COD theo phần giao |
| Thấy ô “mua bảo hiểm” được chọn thì mở cổng xuất | Hàng đi khi hồ sơ chưa được xác nhận đúng phạm vi | Đòi bằng chứng và kết quả kiểm có thẩm quyền, không dựa riêng vào lựa chọn hoặc phí |
| Lấy trần bồi thường làm số tiền phải trả | Tự hứa thanh toán trước khi xác định thiệt hại và trách nhiệm | Lưu trần, mức yêu cầu, mức được đánh giá và quyết định duyệt thành các trường khác nhau |
| Có hợp đồng bảo hiểm của hãng nên gắn mọi kiện là đã được bảo hiểm | Nhầm bảo hiểm trách nhiệm của hãng với bảo hiểm hàng của chủ hàng | Xác định đúng loại hồ sơ, người được bảo hiểm, đối tượng, tuyến và thời gian |
| Tách một kiện rồi gắn toàn bộ giá trị và hạn mức cũ cho từng kiện con | Tổng khai và mức bảo vệ bị nhân đôi; không biết thiệt hại thuộc phần nào | Phân bổ bảo toàn giá trị hàng và yêu cầu xác nhận thay đổi đối tượng/phạm vi theo điều kiện |
| Sửa mức khai sau sự cố như thể đã khai từ lúc nhận | Không truy được căn cứ và phiên bản trước rủi ro | Tạo yêu cầu sửa/bổ sung có thời điểm và quyết định, không ghi đè lịch sử |
| Dùng POD “đã nhận” để đóng mọi yêu cầu hỏng và COD | Mất hồ sơ khách nhận có bảo lưu, tổn thất ẩn hoặc tiền nộp thiếu | Tách kết quả lần giao, bảo lưu, hồ sơ tổn thất và chuỗi đối soát tiền; áp điều kiện đóng riêng |
| Cho bản phản hồi nhận sau cùng quyết định trạng thái hồ sơ | Tin chờ cũ làm lùi hồ sơ; tin “thành công” sai phiên bản mở nhầm cổng | Kiểm mã yêu cầu, quan hệ phiên bản, hiệu lực và đối tượng; lưu phản hồi không đủ điều kiện vào ngoại lệ |

## Bài thực hành

Bốn bài dưới đây độc lập với tình huống DH-830 và không cộng dồn tiền hay hồ sơ giữa các bài. Dùng đúng những điều kiện được nêu, không bổ sung giả định pháp luật hoặc điều khoản bảo hiểm chưa có.

### Bài 1. Tách giá trị khai, COD và cổng xuất

Đơn `DH-910` có K1 trị giá khai 14.000.000 đồng, COD 0; K2 trị giá khai 4.000.000 đồng, COD 2.000.000. Hai giá trị đã được dịch vụ chấp nhận. Quy tắc sản phẩm yêu cầu kiện trên 10 triệu phải có chứng từ bảo hiểm phù hợp trước xuất; được xuất riêng từng kiện. K1 mới có yêu cầu và biên nhận phí, K2 không yêu cầu mua qua dịch vụ. Kho đã nhận giữ cả hai tại khu chờ được phép.

**Đầu ra:** lập bảng mỗi kiện có giá trị khai, COD, kết quả cổng xuất và việc cần làm. Tính tổng giá trị khai và tổng COD kế hoạch. Giải thích vì sao một kiện COD bằng 0 vẫn phải kiểm điều kiện bảo hiểm, và vì sao K2 không yêu cầu mua qua dịch vụ không đồng nghĩa nhà vận chuyển không còn trách nhiệm.

### Bài 2. Phạm vi thay đổi và phản hồi đến muộn

K3 khai 16.000.000 đồng, có chứng từ `BH-16-v1` đã được kiểm cho tuyến `T1`, hồ sơ điều kiện xuất đang là đã chấp nhận. Chủ hàng yêu cầu đổi sang tuyến `T2`; quy trình giả định yêu cầu bộ phận phụ trách xác nhận lại phạm vi trước khi bàn giao T2. Thiết bị mất mạng và đang giữ bản cho phép T1. Sau yêu cầu đổi tuyến, hệ thống lần lượt nhận: một phản hồi cũ “đang kiểm hồ sơ v1”; bản xác nhận tiếp nhận đề nghị điều chỉnh; rồi xác nhận có thẩm quyền `BH-16-v2` ghi T2, thời gian và giá trị phù hợp.

**Đầu ra:** lập bảng xử lý ba phản hồi, chỉ ra lúc nào được mở cổng T2; nêu chỉ dẫn cho người đang giữ kiện khi chưa có v2 và dữ liệu phải lưu nếu thực tế đã bàn giao vượt cổng. Không tự kết luận hiệu lực của T1 bị hủy chỉ từ việc có yêu cầu đổi tuyến.

### Bài 3. Thẩm định tổn thất và khoản thu hộ không khớp

Đối với K4, bộ phận có thẩm quyền đã xác nhận một yêu cầu hỏng hàng thuộc trách nhiệm theo mô hình học tập: phần thiệt hại hợp lệ 4.500.000 đồng, giá trị khai được chấp nhận 9.000.000 đồng, trần áp dụng 3.000.000 đồng; không có ngoại lệ khác. Quy tắc duy nhất của bài là lấy giá trị nhỏ nhất trong ba số này để lập mức dự kiến trách nhiệm, chưa phải lệnh chi. Chủ hàng yêu cầu 9.000.000 đồng. Một hồ sơ bảo hiểm cho K4 đang chờ quyết định. Ở một kiện K5 khác cùng đợt, khách đã trả COD 700.000 đồng, bảng kê xác nhận nộp 680.000 đồng.

**Đầu ra:** tính mức dự kiến theo mô hình; lập bảng tách mức yêu cầu, mức dự kiến trách nhiệm, trạng thái quyết định bảo hiểm và chênh lệch COD. Nêu ít nhất ba dữ kiện cần có trước khi đánh dấu “đã thanh toán xong”, và giải thích vì sao không cộng hạn mức bảo hiểm vào mức dự kiến trách nhiệm.

### Bài 4. Tách kiện và dữ liệu cũ trên thiết bị mất mạng

Kiện `K6` khai 19.000.000 đồng, COD kế hoạch 5.000.000 đồng, có hồ sơ bảo hiểm đã kiểm cho chính K6. Khi chưa xuất chặng, kho được duyệt tách thành `K6-A` và `K6-B`; bản kê kiểm đóng phân bổ giá trị lần lượt 12.000.000 và 7.000.000 đồng, COD lần lượt 3.000.000 và 2.000.000 đồng. Được xuất riêng từng kiện. Chính sách học tập yêu cầu: mọi mã kiện mới phải được chấp nhận khai báo; kiện trên 10 triệu còn phải có xác nhận bảo hiểm phù hợp trước xuất; hồ sơ cũ không tự mở cổng cho mã mới. Người phụ trách đã chấp nhận khai báo của cả A/B và kiểm chứng từ `BH-6A` phù hợp cho A, chưa có xác nhận bảo hiểm cho B.

Lúc 14:00 thiết bị mất mạng gửi lại yêu cầu xuất K6 theo quyền cũ. Nhật ký kho chứng minh K6 đã được mở tách và không còn là đơn vị nguyên vẹn để xuất. Quy trình dự phòng yêu cầu đối chiếu bản kê tách mới trước bàn giao. Lúc 14:10 kho bàn giao riêng A cho chặng theo `BG-6A`; B vẫn được giữ tại kho. Máy chủ sau đó nhận hai bản gửi của cùng sự kiện `EV-6A` và một phản hồi cũ nói hồ sơ bảo hiểm K6 đang chờ.

**Đầu ra:** lập bảng nguồn/đầu ra về giá trị, COD, nhận giữ và cổng xuất; tính các tổng cần bảo toàn. Nêu cách xử lý yêu cầu xuất mã nguồn, hai bản gửi lại, phản hồi cũ và ba tiêu chí nghiệm thu cho tình huống. Phân biệt “B không bị cổng bảo hiểm theo ngưỡng chặn” với “B đã được bảo hiểm”.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Tách giá trị và điều kiện từng kiện.** Bảng kết quả của DH-910:

   | Kiện | Giá trị khai được chấp nhận | COD kế hoạch | Kết quả cổng trong bài | Việc cần làm |
   | --- | ---: | ---: | --- | --- |
   | K1 | 14.000.000 | 0 | Chờ bằng chứng bảo hiểm phù hợp | Hoàn thiện hồ sơ, kiểm hiệu lực theo thẩm quyền rồi mới xuất |
   | K2 | 4.000.000 | 2.000.000 | Không bị ngưỡng trên 10 triệu chặn | Kiểm các điều kiện nhận/bàn giao còn lại; không gắn nhãn đã có bảo hiểm |
   | Tổng | 18.000.000 | 2.000.000 | Không gộp thành một cổng chung | COD thực thu vẫn chưa phát sinh |

   Giá trị hàng không phụ thuộc số tiền còn thu của người nhận. K1 có thể đã được khách thanh toán trước nên COD bằng 0, nhưng rủi ro hỏng/mất hàng vẫn liên quan giá trị 14 triệu. Với K2, việc không yêu cầu bảo hiểm qua dịch vụ chỉ xác định lựa chọn thu xếp bảo hiểm; trách nhiệm vận chuyển vẫn phải được xét theo căn cứ áp dụng, không bị tự xóa bởi lựa chọn đó.

2. **Kiểm hiệu lực theo tuyến và phiên bản.** Ba phản hồi được xử lý riêng:

   | Phản hồi | Kết quả được ghi | Cổng T2 |
   | --- | --- | --- |
   | Chờ kiểm hồ sơ v1, đến muộn | Lưu lịch sử v1; không tự xóa xác nhận đã có cho T1 | Chưa mở |
   | Đã tiếp nhận đề nghị điều chỉnh | Hồ sơ điều chỉnh đang xử lý, không phải đã chấp nhận | Chưa mở |
   | BH-16-v2 có thẩm quyền và được kiểm khớp K3/T2/giá trị/thời gian | Ghi kết quả kiểm mới, liên kết v1 và căn cứ thay đổi | Mở theo đúng phạm vi v2 và các điều kiện khác đã đạt |

   Trước đó, người giữ kiện phải nhận chỉ dẫn chờ/giữ phù hợp quy trình dự phòng; bản cho phép T1 trên thiết bị không cấp quyền bàn giao T2. Nếu đã có bàn giao thực tế, vẫn ghi bên giao, bên nhận, thời điểm, bản quy tắc mà thiết bị sử dụng và bằng chứng; mở ngoại lệ vượt cổng để xử lý. Không sửa v2 thành có hiệu lực sớm hoặc xóa bản quét nhằm làm hồ sơ có vẻ hợp lệ.

3. **Tính riêng từng lớp, không cộng tiền chưa được duyệt.** Theo mô hình được cho, nhỏ nhất của 4,5 triệu, 9 triệu và 3 triệu là **3 triệu đồng**:

   | Phạm vi/chỉ tiêu | Kết quả | Vì sao |
   | --- | --- | --- |
   | Mức yêu cầu của chủ hàng cho K4 | 9.000.000 đồng | Giữ nguyên nội dung yêu cầu, không sửa thành mức đánh giá |
   | Mức dự kiến trách nhiệm cho K4 | 3.000.000 đồng | Áp riêng quy tắc tối thiểu sau khi điều kiện đã được xác nhận |
   | Quyết định bảo hiểm cho K4 | Đang chờ; chưa có số được duyệt | Không suy từ giá trị khai hoặc hạn mức |
   | Chênh lệch COD K5 | 700.000 − 680.000 = 20.000 đồng | Là tiền đã thu nhưng chưa nộp đủ, không phải thiệt hại K4 |

   Trước khi ghi thanh toán xong, cần có quyết định duyệt xác định số tiền và phạm vi, bên trả/bên nhận cùng bằng chứng giao dịch thanh toán, và đối chiếu khoản đã nhận từ các kênh liên quan để tránh chi trùng; đồng thời bảo đảm điều kiện đóng từng hồ sơ được đáp ứng. Hạn mức là giới hạn xem xét, không phải khoản tiền đã được duyệt. Nếu có quyết định bảo hiểm sau đó, việc phối hợp hai khoản và quyền của các bên phải được người có thẩm quyền xác nhận, không dùng phép cộng tự động.

4. **Bảo toàn giá trị nhưng không kế thừa điều kiện xuất bằng suy đoán.** Tại mốc sau 14:10:

   | Đối tượng | Giá trị khai | COD kế hoạch | Nhận giữ và cổng xuất |
   | --- | ---: | ---: | --- |
   | K6 nguồn | 19.000.000, chỉ giữ làm lịch sử nguồn | 5.000.000, chỉ giữ làm lịch sử phân bổ | Đã tách; chặn yêu cầu xuất mã nguồn như một kiện nguyên vẹn |
   | K6-A | 12.000.000 | 3.000.000 | Khai báo đã chấp nhận và BH-6A đã kiểm; chặng đã nhận theo BG-6A |
   | K6-B | 7.000.000 | 2.000.000 | Kho vẫn giữ; không bị cổng ngưỡng bảo hiểm chặn, nhưng chưa có căn cứ ghi đã được bảo hiểm |

   Tổng đầu ra là **19.000.000 đồng giá trị khai và 5.000.000 đồng COD kế hoạch**, bằng nguồn; không cộng tiếp dòng lịch sử K6 để thành 38 triệu/10 triệu. COD thực thu bằng 0 vì bài chỉ có bàn giao chặng, chưa có giao khách hoặc thu tiền. Quyền cũ trên thiết bị không cho phép xuất lại nguồn đã tách; nếu có chứng cứ bàn giao thực tế trái quy trình, ghi ngoại lệ và người nhận giữ thực tế thay vì che giấu sự việc.

   Hai bản EV-6A chỉ tạo một kết quả bàn giao A, không nhân đôi A hoặc tạo khoản COD. Phản hồi chờ của K6 được lưu theo hồ sơ nguồn; không làm lùi kết quả kiểm BH-6A hoặc coi B đã có bảo hiểm. Ba tiêu chí nghiệm thu: (a) quét xuất K6 sau khi đã tách phải chặn nghiệp vụ xuất nguồn và chỉ đúng bản kê mới; (b) nhận lại EV-6A không tăng số kiện, số lần giao hoặc khoản thu; (c) bảng điều hành còn chỉ ra B do kho giữ, khai báo của A/B đã chấp nhận và trạng thái bảo hiểm từng đầu ra riêng biệt. Các điều kiện này kiểm được lịch sử lẫn hiện trạng, không chỉ kiểm hai phép cộng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao số tiền COD bằng 0 không đủ để kết luận kiện không có giá trị hoặc không cần kiểm ngưỡng bảo hiểm?
2. “Giá trị khai đã được chấp nhận” khác “hồ sơ bảo hiểm đã được xác nhận” ở điểm nào trong cổng xuất?
3. Tại sao một trần trách nhiệm không thể tự trở thành số phải thanh toán ngay khi khách báo hỏng?
4. Vì sao bản quét xuất chặng không được dùng để tự chuyển hồ sơ bảo hiểm còn chờ thành đã xác nhận?
5. Khi tách một kiện, bảo toàn tổng giá trị có chứng minh các kiện con được bảo hiểm như kiện cũ không?
6. POD đã hợp lệ nhưng bảng kê COD còn lệch hoặc hồ sơ tổn thất chưa có quyết định thì có thể đóng mọi phần việc không?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. COD là tiền còn phải thu theo phương án giao, không phải căn cứ duy nhất về giá trị hàng; hàng đã thanh toán trước vẫn có giá trị. Kiểm ngưỡng theo giá trị và quy tắc được chấp nhận cho đúng kiện.
2. Chấp nhận khai báo ghi nhận mức khai mà dịch vụ đã kiểm; xác nhận bảo hiểm cần chứng từ và kết quả kiểm đúng đối tượng, tuyến, thời gian cùng điều kiện liên quan. Nếu sản phẩm yêu cầu cả hai, đạt điều kiện thứ nhất chưa mở cổng thứ hai.
3. Trần là một giới hạn cần xét sau khi thẩm định căn cứ trách nhiệm và thiệt hại, không phải khoản mặc định được duyệt. Hồ sơ còn cần quyết định có thẩm quyền và sau đó bằng chứng thanh toán; yêu cầu của khách vẫn phải được giữ riêng.
4. Bản quét phản ánh diễn biến vật lý, không xác nhận một bên bảo hiểm đã chấp nhận phạm vi. Nếu bàn giao vượt cổng, phải giữ sự việc và mở ngoại lệ để xử lý, không làm giả một điều kiện cho khớp lịch sử.
5. Không. Phép cộng bảo toàn phần hàng/giá trị, còn hiệu lực bảo vệ phụ thuộc đối tượng và điều kiện trong hồ sơ. Cần kiểm căn cứ thay đổi để quyết định có cần điều chỉnh, không tự nhân đôi hoặc tự hủy mọi quyền lợi.
6. Không. POD chỉ xác nhận kết quả giao trong phạm vi của nó; tiền nộp thiếu và yêu cầu tổn thất có điều kiện đóng cùng người xử lý riêng. Chỉ đóng phần đã đủ căn cứ, vẫn theo dõi các phần việc còn mở.

</details>

## Checklist nghiệm thu

- [ ] Giá trị hàng, giá trị khai được chấp nhận, giới hạn trách nhiệm, số tiền bảo hiểm và COD có trường, đối tượng và tiền tệ phân biệt.
- [ ] Giới hạn được gắn với đơn vị áp dụng, phiên bản điều khoản và người xác nhận, không tự dùng chung cho mọi tuyến.
- [ ] Hồ sơ yêu cầu, biên nhận phí và bằng chứng xác nhận hiệu lực không bị gộp thành một trạng thái “đã bảo hiểm”.
- [ ] Cổng nhận giữ và cổng xuất chặng có điều kiện tách riêng cho từng kiện cùng người được quyền kiểm/duyệt.
- [ ] Tách/gộp hoặc đổi nhãn bảo toàn nguồn gốc và giá trị mà không nhân đôi tổng hoặc mặc định kế thừa phạm vi bảo vệ.
- [ ] Thay đổi tuyến, đối tác hay chuyển hoàn tạo yêu cầu rà soát với lịch sử và chỉ dẫn cho người đang giữ hàng.
- [ ] Thử lại cùng mã sự kiện hoặc phản hồi cũ không tạo thêm kiện, phí, chứng nhận, lần giao hay khoản thu.
- [ ] Trường hợp mất mạng giữ được bản quy tắc đã dùng, bằng chứng quyết định và ngoại lệ bàn giao vượt cổng nếu có.
- [ ] Hồ sơ giữ riêng mức yêu cầu, mức được đánh giá, quyết định, khoản thực trả và đối chiếu các nguồn để tránh chi trùng.
- [ ] Giao một phần, tổn thất hàng và chênh lệch COD có kết quả, bằng chứng, đầu mối xử lý và điều kiện đóng riêng.

## 7. Những câu hỏi cần chốt trước khi đưa yêu cầu vào vận hành

- “Khai giá” ở sản phẩm cụ thể đang mang ý nghĩa nào: thông tin hàng, cơ sở xét giới hạn, hay yêu cầu thu xếp một sản phẩm bảo vệ riêng?
- Những nguồn nào quyết định việc phải có bảo hiểm; kiện nào và hành động nào bị chặn; có chấp nhận chứng từ bên ngoài không?
- Ai có quyền xác nhận giá trị, kiểm phạm vi bảo hiểm, cho xuất ngoại lệ và quyết định thanh toán? Quyền nào không được suy từ vai trò nhận hàng?
- Nếu tuyến đổi, giao tách, hoàn hoặc thay nhà thầu, dữ kiện nào cần báo lại và ai quyết định có cần điều chỉnh hồ sơ?
- Tại mỗi thời điểm, màn hình phân biệt được đã yêu cầu, đã được kiểm, đã xảy ra tổn thất, đã duyệt và đã trả tiền hay chưa?
- Khi mất mạng, người đang giữ kiện có chỉ dẫn nào, bằng chứng tối thiểu nào và cách phát hiện bàn giao vượt cổng khi kết nối lại?
- Khi kết quả giao, yêu cầu hỏng và COD đã nộp không cùng hoàn tất, bảng điều hành còn chỉ ra từng phần việc và chủ thể phải xử lý không?

## 8. Ghi nhớ

Phân tích đúng bắt đầu bằng việc tách **giá trị hàng, giá trị khai được chấp nhận, giới hạn trách nhiệm, số tiền bảo hiểm và COD**. Mỗi giá trị cần có đối tượng, nguồn, điều kiện và phiên bản; mỗi quyết định nhận/xuất kiện phải có bằng chứng đúng vai trò. Các con số và nhãn trạng thái chỉ hữu ích khi giải thích được phần hàng nào đang được giữ, điều kiện nào đã đạt và việc nào còn chờ ai xử lý.

Khi xảy ra sự cố, giữ nguyên lịch sử khai báo, nhật ký bàn giao và bằng chứng giao/thu tiền. Mở hồ sơ tổn thất và chênh lệch tiền theo đúng phạm vi, để bộ phận có thẩm quyền thẩm định; không biến một hạn mức, một yêu cầu mua bảo hiểm hoặc một chữ ký nhận hàng thành cam kết thanh toán tự động.

## Tài liệu tham khảo

- [UPS: Package Protection Solutions](https://www.ups.com/us/en/support/shipping-support/shipping-services/package-protection): tra cứu sự phân biệt giữa trách nhiệm của nhà vận chuyển, Declared Value và các sản phẩm bảo vệ/bảo hiểm tại thị trường được trang mô tả. Không lấy lựa chọn hoặc điều kiện của thị trường đó làm quy tắc chung cho ví dụ nội địa.
- [DHL Global Forwarding Việt Nam: Cargo Insurance](https://www.dhl.com/vn-en/home/global-forwarding/products-and-solutions/cargo-insurance.html): tham khảo cách phân biệt bảo hiểm cho một lô với bảo hiểm theo thời kỳ; khi triển khai cần kiểm tài liệu được cấp và phạm vi thực của từng hồ sơ.
- [FIATA: Updates Model Rules on Freight Forwarding Services](https://fiata.org/n/model-rules-on-freight-forwarding-services-update/): định hướng tra cứu cơ sở trách nhiệm, loại trừ và giới hạn của hoạt động giao nhận; bản Model Rules là tài liệu mẫu, không tự thay thế luật hay hợp đồng áp dụng.
