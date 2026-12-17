# Kiểm tra quy cách đóng gói và điều kiện chống rò rỉ, va đập

> Một kiện có nhãn hợp lệ và vỏ ngoài đẹp chưa chứng minh bao gói phù hợp với hàng bên trong hoặc với mạng vận chuyển đã chọn. Quyết định nhận gửi phải dựa trên quy cách đang hiệu lực, mức kiểm thực sự được phép thực hiện và bằng chứng của đúng kiện; không lấy chữ ký chung trên vận đơn để bỏ qua một kiện đang rò rỉ hoặc chờ đóng lại.

## Mục tiêu học tập

- Phân biệt kết quả ngoại quan, căn cứ quy cách, kiểm có thẩm quyền và xác nhận nhận giữ của từng kiện.
- Lập hồ sơ kiểm nối đúng phiên bản quy cách, lần đóng, lần kiểm và bằng chứng để không áp kết quả cũ lên cấu hình mới.
- Thiết kế bảng quyết định cho kiện đạt, thiếu căn cứ, cần đóng lại hoặc không vào luồng nhận thông thường, có người xử lý và phạm vi bị chặn.
- Kiểm chứng trạng thái sau quét trùng, đồng bộ muộn, thay nhãn hoặc nhận từng phần mà không tăng giả số kiện, số lần kiểm hay COD.
- Đối chiếu kết quả bao gói, phạm vi đã nhận vận chuyển, POD và tiền thực thu để viết tiêu chí nghiệm thu có thể kiểm bằng hồ sơ.

Bài học phân tích yêu cầu nghiệp vụ tại điểm lấy hàng, quầy nhận và kho tiếp nhận. Mục tiêu là biến câu “đóng gói chắc chắn” thành điều kiện có thể kiểm, có người quyết định và có kết quả theo từng phần hàng. Đây không phải tài liệu thiết kế bao bì hay chứng nhận khả năng chịu lực.

Các tình huống chỉ dùng sách, cốc gốm và nước uống đóng chai thông thường đã xác định là hàng không nguy hiểm. Mã quy cách, kết quả kiểm, lịch và chính sách là giả định phục vụ học tập. Hàng không rõ thành phần, nghi nguy hiểm hoặc có dấu hiệu không an toàn phải được dừng khỏi luồng nhận thông thường và chuyển người có chuyên môn theo quy trình được phê duyệt; không tự mở, thử chất, gia cố rồi cho đi.

## 1. Phạm vi kiểm phải rõ trước khi lập checklist

“Kiểm đóng gói” có thể là bốn công việc khác nhau:

| Công việc | Căn cứ có thể tạo ra | Điều chưa được phép suy ra |
|---|---|---|
| Quan sát vỏ ngoài tại nhận gửi | Ghi nhận tình trạng nhìn thấy của mặt ngoài, đường đóng, nhãn và dấu ẩm | Chất lượng mọi lớp đệm hoặc toàn bộ hàng bên trong |
| Đối chiếu hồ sơ đóng gói | Xác định khách khai đã dùng cấu hình nào, phiên bản nào, cho loại hàng nào | Chứng minh từng kiện thực tế đều đã làm đúng hồ sơ |
| Kiểm phần bên trong có thẩm quyền | Ghi nhận phần hàng, vật liệu và cách bố trí thật sự được quan sát trong phạm vi mở kiểm | Cam kết không vỡ hoặc không rò trong mọi điều kiện vận chuyển |
| Đánh giá hoặc thử nghiệm chuyên môn | Kết quả theo phương pháp, mẫu và điều kiện thử được duyệt | Tự động áp kết quả mẫu lên mọi cấu hình, mọi trọng lượng hay mọi dịch vụ |

Người phân tích phải hỏi rõ **ai kiểm, tại đâu, được mở tới mức nào, dùng tiêu chí nào và kết quả dùng cho quyết định nào**. Nếu nhân viên điểm nhận chỉ được quan sát vỏ ngoài, biểu mẫu không được bắt họ xác nhận “đệm bên trong đạt” bằng một dấu chọn mặc định.

Một ảnh thùng khô cho biết tại thời điểm chụp chưa thấy dấu ẩm trong phạm vi ảnh. Nó không chứng minh chai bên trong kín tuyệt đối. Tương tự, một hồ sơ thử bao bì của mẫu cốc khác không đủ để khẳng định cấu hình cốc hiện tại đã được đánh giá.

Cần tách ba câu hỏi:

1. **Hàng có thuộc phạm vi được nhận của dịch vụ không?** Bao bì tốt không biến hàng ngoài phạm vi thành hàng được nhận.
2. **Bao gói của kiện hiện tại có đáp ứng quy cách áp dụng không?** Phải biết quy cách nào có hiệu lực và kiểm được những gì.
3. **Bên nhận đã chấp nhận giữ đúng kiện chưa?** Kết quả kiểm “đạt” chỉ là một điều kiện; vẫn cần bằng chứng bàn giao và xác nhận nhận giữ theo quy trình.

Không dùng quy trình kiểm đóng gói để lách điều kiện nhận hàng. Khi chưa xác định được loại hàng hoặc chưa có người đủ thẩm quyền, đầu ra hợp lệ là một hồ sơ chờ xác minh có chủ thể, không phải “đạt có điều kiện” để hàng đi tiếp.

## 2. Quy cách áp dụng là một bộ điều kiện có phiên bản

Một hướng dẫn đóng gói thường phụ thuộc vào loại hàng, kích thước, khối lượng, số món, cách gom và dịch vụ. Người phân tích không tự lấy một số đo từ hướng dẫn của hãng khác rồi biến thành tiêu chuẩn bắt buộc của doanh nghiệp.

Ví dụ, UPS mô tả vai trò của hộp phù hợp, vật liệu bảo vệ và bảo vệ chai/lọ khỏi tràn trong hướng dẫn chung của mình. DHL cũng nhấn mạnh việc chọn bao gói theo tính chất hàng và điều kiện vận chuyển. Các nguồn này giúp nhận diện nhóm yêu cầu cần hỏi, nhưng không thay thế cấu hình đã được chấp thuận của đúng dịch vụ. [UPS Packaging Tips](https://www.ups.com/vn/en/support/shipping-support/packaging-tips), [DHL Packaging Guidelines](https://www.dhl.com/discover/en-vn/logistics-advice/import-export-advice/packing-shipping-label-guidelines).

Một hồ sơ quy cách nên diễn đạt tối thiểu:

| Thành phần | Câu hỏi cần trả lời | Ví dụ giả định |
|---|---|---|
| Mã và phiên bản | Dùng bộ điều kiện nào? | `QC-COC-v2` |
| Phạm vi hàng | Được áp dụng cho loại nào, cấu hình nào? | Cốc gốm của nhóm sản phẩm đã được duyệt |
| Phạm vi dịch vụ | Áp cho tuyến hoặc cách xử lý nào? | Dịch vụ kiện tiêu chuẩn trong phạm vi đã xác nhận |
| Điều kiện đầu vào | Lượng, khối lượng, kích thước và trạng thái hàng nào nằm trong hồ sơ? | Cấu hình hộp hai cốc đúng mẫu được duyệt |
| Điều kiện kiểm | Ngoại quan, hồ sơ hay mở kiểm? | Ngoại quan tại quầy; mở kiểm tại bàn chuyên trách có chấp thuận |
| Điểm không đạt | Dấu hiệu nào buộc chờ hoặc từ chối? | Vỏ ướt, đường đóng hở, thiếu xác nhận cấu hình bắt buộc |
| Cách khắc phục | Ai được thực hiện và ai kiểm lại? | Chủ hàng đóng lại, nhân viên có quyền nghiệm thu lại |
| Hiệu lực | Từ khi nào, thay bản nào, áp cho kiện đã nhận ra sao? | Không hồi tố kết quả đã có; kiểm lại theo quy tắc thay đổi |

Quy cách không chỉ là tệp PDF đính kèm khách hàng. Nếu người nhận gửi không biết nó có áp dụng cho số món hiện tại hay không, trạng thái “đã có tài liệu” chưa đủ để nhận kiện.

Phân biệt **phiên bản quy cách** với **lần đóng gói**. Quy cách `QC-COC-v2` có thể được dùng ở hai lần đóng của cùng kiện. Lần đầu không đạt, lần sau khắc phục đạt. Không đổi mã quy cách chỉ vì đã thay hộp, cũng không xóa kết quả lần đầu để thể hiện lần sau đẹp hơn.

Khi kiện thay đổi nội dung, số món hoặc khối lượng sau mở kiểm, phải đánh giá lại phạm vi quy cách. Nếu một kiện được tách thành hai kiện, đó là thay đổi cấu trúc hàng cần định danh và kiểm riêng, không phải chỉ tăng “số hộp đóng lại”.

## 3. Nhóm kiểm chống rò rỉ: kiểm điều kiện, không hứa kết quả tuyệt đối

Với chất lỏng thông thường nằm trong phạm vi dịch vụ, cần phân tích riêng vật chứa sản phẩm, lớp bảo vệ trung gian và vỏ vận chuyển. Một thùng ngoài mới không khắc phục được vật chứa đang hở; một chai còn nguyên nhãn cũng không chứng minh bao gói vận chuyển đã phù hợp.

Các nhóm thông tin cần chuyển thành yêu cầu:

- **Nhận diện đúng hàng:** tên sản phẩm, trạng thái vật lý, số lượng, loại vật chứa và căn cứ xác nhận thuộc luồng hàng thông thường. Không suy thành phần chỉ từ hình chai.
- **Tình trạng quan sát:** dấu ẩm, giọt, vết bám, biến dạng hoặc hở tại phạm vi được kiểm. Ghi vị trí và thời điểm, không chỉ ghi “lỏng”.
- **Cấu hình được yêu cầu:** vật chứa, đóng kín và bảo vệ bổ sung phải theo hồ sơ đã được bên có thẩm quyền duyệt. Nhân viên không tự thay vật liệu hoặc sửa cấu hình vượt quyền.
- **Mức bằng chứng:** đã nhìn bên ngoài, có ảnh lần đóng, có xác nhận người đóng hay đã mở kiểm có chấp thuận. Các mức này không được gộp thành một ô “đã kiểm”.
- **Ảnh hưởng đến hàng khác:** một kiện có dấu rò không được gom vào cùng lồng/chuyến bình thường chỉ vì hai kiện còn lại đạt. Quy trình an toàn tại điểm nhận quyết định cách kiểm soát, do người có thẩm quyền thực hiện.
- **Quyết định và người xử lý:** chờ bổ sung, chờ đóng lại, không nhận trong lần bàn giao, hoặc chuyển chuyên trách. “Báo khách” chưa chỉ ra ai đang giữ và hàng có được phép di chuyển tiếp không.

Ví dụ yêu cầu quá mơ hồ:

> Nếu hàng là chất lỏng thì chọn “đóng gói tốt”.

Yêu cầu có thể kiểm:

> Với kiện nước uống thuộc cấu hình được dịch vụ chấp thuận, khi chưa thấy dấu rò ở phạm vi ngoại quan nhưng thiếu bằng chứng cấu hình bắt buộc, nhân viên ghi “chờ căn cứ quy cách”; không xác nhận nhận vận chuyển chỉ từ tình trạng khô bên ngoài. Khi có dấu rò, kết quả ngoại quan là không đạt và kiện không đi vào luồng nhận thông thường; quyết định tiếp theo phải có chủ thể theo quy trình.

Không yêu cầu nhân viên lắc, nén, thả rơi hoặc thử kín theo cách tự nghĩ ra. Nếu dịch vụ yêu cầu một phương pháp kiểm chuyên môn, mô tả trong quy trình phải dẫn tới phương pháp đã duyệt, phạm vi mẫu, người đủ năng lực và kết quả được phép kết luận. Bài học không thiết kế phép thử đó.

## 4. Nhóm kiểm chống va đập: cấu hình phù hợp khác nhãn “dễ vỡ”

Với cốc gốm thông thường, rủi ro không chỉ là vỡ ngay khi nhận. Hàng có thể xê dịch, chạm nhau, bị tải ép hoặc không còn giữ đúng cấu hình khi đi qua nhiều lần bàn giao. Người phân tích cần xác định điều kiện đã được quy trình kỹ thuật phê duyệt, thay vì mặc định thêm nhãn cảnh báo là đủ.

| Nhóm kiểm | Dữ kiện nghiệp vụ cần có | Kết luận cần tránh |
|---|---|---|
| Vỏ ngoài | Loại/cấu hình vỏ trong phạm vi quy cách; tình trạng rách, móp, ướt và đường đóng | Thùng còn hình dạng là chắc chắn bảo vệ tốt |
| Bảo vệ từng món | Căn cứ về việc ngăn tiếp xúc hoặc bảo vệ bộ phận nhạy theo cấu hình đã duyệt | Một ảnh ngoài thùng xác nhận được lớp bảo vệ từng cốc |
| Giữ ổn định | Căn cứ thực hiện biện pháp hạn chế dịch chuyển theo hồ sơ | Càng nhồi nhiều vật liệu bất kỳ càng an toàn |
| Sự phù hợp với tải hàng | Số món, tổng khối lượng và kích thước thuộc phạm vi đã duyệt | Cấu hình hai món dùng được cho sáu món chỉ vì vừa hộp |
| Nhãn và định danh | Nhãn đọc được, đúng kiện, không lẫn mã cũ; cảnh báo đúng phạm vi | Dán “dễ vỡ” thay thế cho bao gói đạt |
| Điều kiện dịch vụ | Mạng nhận loại kiện/cấu hình đó và các công đoạn có thể xử lý | Bao gói đẹp cho phép đưa vào mọi tuyến hoặc mọi thiết bị |

Điều kiện “không móp” cũng cần cách diễn đạt có ích. Một vết xước ngoài bề mặt có thể được ghi nhận nhưng không tự đồng nghĩa không nhận; một đường gấp sụp tại vị trí chịu tải có thể cần người đánh giá. Bảng quy tắc phải chỉ rõ dấu hiệu nào nhân viên được tự kết luận và dấu hiệu nào phải chuyển cấp. Không để mỗi điểm nhận tự hiểu “móp nhẹ” theo kinh nghiệm riêng.

Khi không có quyền mở kiện, có thể ghi nhận “ngoại quan đạt; chưa kiểm nội dung” và kiểm tiếp điều kiện hồ sơ. Không được chuyển câu này thành “hàng bên trong nguyên vẹn”. Nếu dịch vụ chấp thuận nhận dựa vào hồ sơ kết hợp ngoại quan, quyết định phải ghi đúng căn cứ đó.

Việc bảo lưu ngoại quan khi bàn giao cũng không tự là kết luận miễn trách nhiệm hoặc bồi thường. Nó là bằng chứng về tình trạng được ghi nhận. Phân định trách nhiệm pháp lý phải dựa vào điều kiện áp dụng và hồ sơ riêng, không suy từ một ô kiểm.

## 5. Quy trình từ kiểm đến nhận giữ và khắc phục

```mermaid
flowchart TD
    A["Đối chiếu kiện, hàng khai và dịch vụ"] --> B["Chọn quy cách cùng phiên bản hiệu lực"]
    B --> C["Xác định mức kiểm và người có quyền"]
    C --> D["Quan sát, đối chiếu hồ sơ và lưu bằng chứng"]
    D --> E{"Có dấu hiệu không an toàn hoặc chưa rõ hàng?"}
    E -->|Có| F["Dừng luồng thường, chuyển người chuyên trách"]
    E -->|Không| G{"Đủ điều kiện theo quy cách?"}
    G -->|Chưa| H["Ghi không đạt hoặc chờ căn cứ đúng phạm vi"]
    H --> I["Chốt người giữ, người khắc phục và quyền kiểm lại"]
    I --> J["Kiểm lại lần đóng mới, giữ lịch sử cũ"]
    J --> G
    G -->|Đủ| K["Chấp nhận kết quả kiểm của đúng kiện"]
    K --> L["Xác nhận bàn giao và nhận giữ thực tế"]
    L --> M["Theo dõi kho, giao, hoàn và COD riêng"]
```

Năm điểm kiểm soát đáng chú ý:

1. **Mã quét mở hồ sơ không tự là nhận giữ.** Hệ thống có thể phải quét mã để tìm yêu cầu và ghi lỗi. Khi đó quét là hành động tra cứu/kiểm, không phải xác nhận đã nhận vận chuyển.
2. **Kết quả chờ phải có lý do và chủ thể.** “Chờ” không đủ nếu không biết chờ khách gửi ảnh, chờ người duyệt cấu hình hay chờ lịch đóng lại.
3. **Nhận một phần là quyết định theo kiện.** Nếu chính sách cho phép, kiện đạt được tiếp nhận và kiện không đạt có kết quả riêng. Chữ ký trên bảng kê phải thể hiện phần thật sự chấp nhận.
4. **Đóng lại không tự làm hết lỗi.** Hồ sơ cần nối với lần đóng mới, bằng chứng khắc phục và người kiểm lại. Không bật lại nút nhận chỉ vì khách báo “đã xử lý”.
5. **Sau nhận giữ là một luồng khác.** Nếu kho phát hiện vỏ ướt ở chặng sau, phải mở ngoại lệ cho hàng đang được giữ, xác định nơi giữ và tác vụ tiếp theo. Không sửa lùi thành “chưa từng nhận” để xóa chênh lệch.

Nếu khách tự mang kiện không đạt về trước khi bên vận chuyển chấp nhận giữ, phải có bằng chứng kết thúc lần kiểm/bàn giao dự kiến. Nếu doanh nghiệp nhận giữ tạm để khắc phục, đó là nhận giữ có phạm vi và vị trí riêng; không gọi chung là từ chối rồi để kiện nằm vô chủ trong kho.

## 6. Hồ sơ kiểm và quy tắc cập nhật trạng thái

Hồ sơ kiểm cần nối được với **kiện**, không chỉ với đơn hay vận đơn. Một đơn thương mại có thể chứa hàng của nhiều nhóm; một vận đơn có nhiều kiện có thể có ba kết quả bao gói khác nhau. Lần giao cuối cũng không phải lần kiểm bao gói ở đầu vào.

Một bộ thông tin tối thiểu có thể gồm:

| Nhóm | Nội dung cần lưu |
|---|---|
| Định danh | Mã hồ sơ kiểm, mã kiện, đơn/vận đơn liên quan, mã đối tác nếu có |
| Phạm vi | Loại hàng khai, số món theo căn cứ hiện có, cấu hình đóng và phiên bản |
| Lần thực hiện | Lần kiểm, lần đóng liên quan, nơi kiểm, người kiểm và quyền đang có |
| Mốc thời gian | Thời điểm sự việc, thời điểm tiếp nhận dữ liệu, thời điểm chấp nhận kết luận |
| Quan sát | Loại dấu hiệu, vị trí trên kiện, tình trạng vỏ, phạm vi đã nhìn/mở |
| Bằng chứng | Ảnh hoặc hồ sơ gốc, người cung cấp, đối tượng được chứng minh |
| Quyết định | Đạt, không đạt, chờ căn cứ, chuyển chuyên trách; lý do và người quyết định |
| Hành động | Không vào luồng thường, chờ đóng lại, kiểm lại, nhận một phần hay xử lý khác được duyệt |
| Nhận giữ | Bên đang giữ, vị trí được xác nhận, căn cứ bàn giao; tách khỏi kết quả kiểm |
| Lịch sử | Kết quả trước, căn cứ thay đổi, tác vụ khắc phục và kết quả kiểm lại |

Bằng chứng điện tử cần đủ rõ để nhận diện kiện và nội dung đang được chứng minh. Không yêu cầu thu thập thông tin cá nhân ngoài phạm vi cần thiết. Quyền xem ảnh, thời gian lưu và quyền sửa phải theo chính sách của đơn vị.

Sự kiện nghiệp vụ nên được đọc theo các chiều đối tượng, thời điểm, địa điểm và bối cảnh. EPCIS của GS1 là một nguồn tham khảo về dữ liệu sự kiện chia sẻ giữa các bên; nó không tự quy định rằng quét một mã tương đương chấp nhận bao gói hoặc nhận trách nhiệm. [GS1 EPCIS Standard](https://ref.gs1.org/standards/epcis/).

### Bảng quyết định trạng thái mẫu

| Tình huống | Kết quả được ghi | Việc bị chặn hoặc còn mở |
|---|---|---|
| Đủ căn cứ theo quy cách, chưa bàn giao vật lý | Kiểm bao gói đạt | Chưa ghi bên vận chuyển đã nhận giữ |
| Thiếu ảnh đóng trong khi hồ sơ dịch vụ bắt buộc ảnh đó | Chờ căn cứ quy cách | Chưa cho nhận vận chuyển theo cổng này |
| Có dấu rò ngoài vỏ lúc kiểm đầu vào | Không đạt ngoại quan, xử lý theo quy trình | Không gom vào luồng nhận thường |
| Đã khắc phục nhưng chưa kiểm lại | Chờ kiểm lại, liên kết lần đóng mới | Không lấy thông báo khách làm kết quả đạt |
| Chỉ một phần kiện đạt và cho phép nhận tách | Kết quả từng kiện, danh sách nhận thật | Không kéo mọi kiện trên vận đơn sang đã nhận |
| Kho sau phát hiện hỏng bao gói của kiện đã nhận | Ngoại lệ trong nhận giữ, có người xử lý | Không xóa lần nhận đầu hoặc tự kết luận ai gây hỏng |
| Cùng kết quả được gửi lại | Lưu dấu gửi lại, giữ một quyết định hiệu lực | Không tạo thêm lần kiểm độc lập hoặc thêm kiện |
| Kết quả không đạt cũ đến sau kết quả kiểm lại đạt | Bổ sung lịch sử đúng lần kiểm | Không tự hạ kết quả lần đóng mới theo thứ tự đến |

Khi cùng mã kết quả nhưng nội dung khác nhau, đó không phải bản gửi lại vô hại. Cần ghi xung đột, giữ dấu nguồn và giao người kiểm tra; không âm thầm ghi đè ảnh hoặc lý do. Cũng không tự lấy thời điểm thiết bị làm căn cứ cuối nếu đồng hồ hoặc liên kết lần kiểm chưa được xác minh.

## 7. Ví dụ hoàn chỉnh: ba kiện, một lần đóng lại và một phần không nhận

### 7.1. Dữ kiện và quy tắc đã chốt

Chủ hàng `CH-54` tạo đơn `DH-5404`, vận đơn dự kiến `VD-5404`, gồm:

| Kiện | Nội dung | COD kế hoạch đã phân bổ |
|---|---|---:|
| `K-S` | Sách, đóng một kiện | 300.000 đồng |
| `K-C` | Hai cốc gốm, đóng một kiện | 500.000 đồng |
| `K-N` | Nước uống đóng chai thông thường, đóng một kiện | 400.000 đồng |
| Tổng | Ba kiện dự kiến | 1.200.000 đồng |

Dịch vụ giả định đã chấp thuận các loại hàng này trong cấu hình quy định. Cho phép nhận từng kiện và giao tách; COD chỉ thu cho kiện được giao. Phí vận chuyển không nằm trong COD. Khách không được tự đổi số tiền của phần hàng đã giao.

Quy trình tại điểm `DN-01` quy định:

- Sách dùng cấu hình `QC-SACH-v1`, kiểm ngoại quan và đối chiếu hồ sơ.
- Cốc dùng cấu hình `QC-COC-v2`; nếu chưa có bằng chứng bắt buộc của lần đóng thì chờ bổ sung/đóng lại. Khi được chủ hàng cho phép, bàn kiểm chuyên trách đối chiếu phạm vi bên trong theo quy trình, không tự tổ chức thử va đập.
- Nước dùng cấu hình `QC-NUOC-v1`; có dấu rò tại nhận đầu vào thì không nhận vào luồng thường. Ví dụ đã xác định là nước uống không nguy hiểm; quy trình đối với chất không rõ không được suy ra từ ca này.
- Chỉ người có quyền tiếp nhận mới xác nhận nhận giữ; lần quét tìm yêu cầu hoặc lần kiểm không tự chuyển trạng thái đó.
- Nhãn mới do thay vỏ ngoài của cùng kiện chỉ được kích hoạt sau đối chiếu mã, giữ nguyên liên kết gốc. Nếu số kiện hoặc nội dung thay đổi, phải dùng quy trình thay cấu trúc riêng.

### 7.2. Nhật ký và kết quả đúng phạm vi

Các mốc thuộc một ngày minh họa, trừ dòng ghi ngày tiếp theo.

| Mốc | Sự việc và căn cứ | Kết luận được phép |
|---|---|---|
| 08:00 | Nhân viên quét ba mã để mở hồ sơ kiểm, bảng kê vẫn là dự kiến | Chưa xác nhận nhận giữ ba kiện |
| 08:05 | `K-S` ngoại quan khô, đường đóng không thấy hở; hồ sơ đúng `QC-SACH-v1`; kết quả `KT-S-01` đạt | Đủ điều kiện bao gói theo mức kiểm đã chốt, chưa chứng minh nội dung từng cuốn |
| 08:08 | `K-C` ngoài vỏ chưa thấy hỏng nhưng thiếu căn cứ cấu hình lần đóng `DG-C-01` | `KT-C-01` chờ căn cứ; không ghi đệm đạt chỉ từ ảnh ngoài |
| 08:10 | `K-N` có vệt ướt mới và giọt ở phạm vi quan sát; người kiểm lưu bằng chứng `ANH-N-01` | `KT-N-01` không đạt ngoại quan; không vào luồng thường |
| 08:15 | Chủ hàng và bên nhận xác nhận bàn giao riêng `K-S`, chứng từ `BG-01` | `K-S` đã nhận giữ; hai kiện còn lại không được đánh dấu nhận theo vận đơn |
| 08:20 | Chủ hàng nhận lại `K-N` theo `TRA-N-01`; chưa có lần nhận giữ vận chuyển trước đó | Lần kiểm kết thúc với kết quả không nhận trong đợt này; không ghi là hoàn từ mạng vận chuyển |
| 08:25 | Chủ hàng cho phép bàn kiểm chuyên trách kiểm cấu hình `K-C`; phần quan sát không đủ căn cứ nghiệm thu, yêu cầu đóng lại | Ghi phạm vi kiểm và yêu cầu khắc phục; không tự kết luận hai cốc đã vỡ |
| 09:00 | Chủ hàng đóng lại `K-C`, lần `DG-C-02`, không thay nội dung/số kiện; có hồ sơ khắc phục | Chờ kiểm lại, chưa tự đạt |
| 09:10 | Người có quyền kiểm lại theo `QC-COC-v2`, ghi `KT-C-02` đạt, giữ cả `KT-C-01` | Kết quả đạt của lần đóng mới có căn cứ; lịch sử lần cũ còn nguyên |
| 09:15 | Bên nhận đối chiếu nhãn thay vỏ với cùng `K-C`, xác nhận `BG-02` | `K-C` đã nhận giữ, không tạo kiện thứ tư |
| 10:00 | Thiết bị gửi lại `KT-C-02` vì trước đó mất mạng; cùng định danh và nội dung | Một kết quả kiểm lại hiệu lực, không tăng số lần thực kiểm |
| 10:05 | `KT-C-01` đồng bộ muộn, chỉ rõ thuộc `DG-C-01` | Bổ sung lịch sử, không hạ kết quả `DG-C-02` hoặc xóa nhận giữ |
| 15:00 | `K-S` giao trong `LG-S-01`, POD xác nhận đúng kiện và thu 300.000 đồng | Một kiện giao thành công, thực thu 300.000 |
| Ngày tiếp theo | `K-C` giao trong `LG-C-01`, POD xác nhận đúng kiện và thu 500.000 đồng | Hai kiện được nhận vận chuyển đã giao; thực thu cộng dồn 800.000 |
| Kỳ nộp tiền | Quỹ xác nhận bảng kê thực nhận 790.000 đồng cho hai khoản thu trên | Thiếu nộp 10.000 đồng đang cần xử lý, không sửa POD hoặc COD kế hoạch để cân |

### 7.3. Sản phẩm đầu ra sau tình huống

| Phạm vi | Kết quả đóng gói và nhận giữ | Kết quả giao/tiền |
|---|---|---|
| `K-S` | Đạt theo mức kiểm; nhận giữ tại `BG-01` | Đã giao, thực thu 300.000 |
| `K-C` | Lần cũ chờ/khắc phục; lần mới đạt; nhận giữ tại `BG-02` | Đã giao, thực thu 500.000 |
| `K-N` | Không đạt; chủ hàng nhận lại trước nhận vận chuyển | Không có lần giao trong mạng, không phát sinh khoản thực thu 400.000 |
| `VD-5404` | Dự kiến ba kiện, thực nhận hai kiện; phần `K-N` có kết quả riêng | Hai kiện thực nhận đã giao, không được hiển thị “ba kiện đã giao” |
| `DH-5404` | Phần sách/cốc được thực hiện; phần nước xử lý thương mại hoặc yêu cầu gửi mới theo chỉ dẫn | Thực thu 800.000, không gọi 400.000 chưa thu là thiếu nộp |
| Đối soát | Hai khoản thu liên kết POD và bảng kê | 800.000 − 790.000 = 10.000 đồng chênh nộp chưa xử lý |

Bốn quyết định thiết kế đáng giữ:

1. **Bám mã kiện và lần đóng.** Nhờ vậy một kết quả cũ đến muộn không áp lên vỏ mới; nhãn thay không làm tăng hàng hoặc COD.
2. **Tách mức kiểm khỏi chất lượng nội dung.** `KT-S-01` không xác nhận từng cuốn, còn kết quả `K-C` không vượt phạm vi đã mở/đối chiếu.
3. **Tách kiểm đạt khỏi nhận giữ.** Giữa 09:10 và 09:15, cốc đã qua cổng bao gói nhưng chưa có bằng chứng bên nhận tiếp nhận. Không suy điểm chuyển trách nhiệm từ đồng hồ quét.
4. **Tách chênh nộp khỏi phần không nhận.** 400.000 đồng của nước chưa được thu không thuộc khoản thiếu nộp. Chỉ đối chiếu 800.000 đã thu với 790.000 thực nhận quỹ.

Nhánh biên độc lập: nếu `K-C` sau khi đã vào kho lại xuất hiện vỏ ướt trước xuất chuyến, phải mở hồ sơ tình trạng mới, xác định người giữ và chặn theo quyền. Không xóa `KT-C-02` hoặc `BG-02`, không quay về “chủ hàng chưa bàn giao” chỉ vì kiện đang có lỗi. Chưa đủ dữ kiện để kết luận nguyên nhân vỏ ướt hoặc người phải bồi thường; cần giữ bằng chứng và xử lý theo quy trình riêng. Nhánh này không cộng thêm hàng hay tiền vào kết quả bình thường ở bảng trên.

## 8. Quy tắc nghiệm thu có thể kiểm bằng dữ liệu thực tế

Các tiêu chí dưới đây là yêu cầu của dịch vụ giả định, không phải quy định bắt buộc của mọi hãng:

| Mã | Điều kiện kiểm thử | Kết quả đạt |
|---|---|---|
| AC-01 | Quét mở hồ sơ ba kiện khi chưa có xác nhận bàn giao | Không kiện nào tự thành đã nhận giữ |
| AC-02 | Người chỉ có quyền ngoại quan xem hồ sơ cốc thiếu căn cứ bên trong | Không được xác nhận mức kiểm không thực hiện; phải chọn chờ đúng lý do |
| AC-03 | Kết quả chỉ rõ dấu rò đầu vào | Kiện không vào luồng nhận thường; có người xử lý, nơi giữ và phạm vi quyết định |
| AC-04 | Bảng kê ba kiện nhưng chứng từ chỉ chấp nhận một kiện | Nhận giữ đúng một kiện, phần còn lại vẫn có kết quả riêng |
| AC-05 | Khách khai đã đóng lại nhưng chưa có kiểm lại | Chưa chuyển kết quả sang đạt |
| AC-06 | Kiểm lại đạt của lần đóng mới | Lưu kết quả mới liên kết lỗi/lần đóng cũ, không xóa lịch sử |
| AC-07 | Đổi nhãn cùng kiện sau thay vỏ đúng phạm vi | Tập mã kiện nội bộ không tăng; mã cũ/mới truy được theo hiệu lực |
| AC-08 | Gửi lại cùng định danh kết quả | Không thêm lần kiểm thực tế, kiện hoặc khoản tiền |
| AC-09 | Kết quả cũ đến sau khi lần đóng mới đã đạt | Lưu đúng lịch sử; không ghi đè kết luận hiện tại chỉ vì nhận sau |
| AC-10 | Kho sau phát hiện lỗi của kiện đã tiếp nhận | Có ngoại lệ nhận giữ, không xóa bằng chứng nhận đầu |
| AC-11 | Hai kiện giao, kiện thứ ba chưa từng được nhận vận chuyển | Tổng hợp nêu đúng phạm vi; không ghi giao thành công cả ba |
| AC-12 | COD thực thu 800.000, quỹ nhận 790.000 | Mở chênh nộp 10.000; phần 400.000 chưa thu không bị cộng vào thiếu nộp |

Ngoài kết quả trên màn hình, nghiệm thu cần kiểm lịch sử và khả năng truy nguyên: từ quyết định đạt tìm được quy cách/lần đóng/người kiểm, từ nhận giữ tìm được phạm vi bàn giao, từ khoản thu tìm được kiện và POD. Một màn hình chỉ hiện “Đạt” nhưng không thể truy căn cứ vẫn chưa đáp ứng bài toán vận hành.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Nhìn thùng mới và xác nhận cả bảo vệ bên trong | Tạo bằng chứng vượt mức kiểm, tranh chấp không truy được người thật sự kiểm | Tách ngoại quan/hồ sơ/mở kiểm; chỉ cho chọn kết quả phù hợp quyền và thao tác đã làm |
| Coi nhãn “dễ vỡ” là đạt chống va đập | Kiện không phù hợp vẫn vào mạng, người nhận sau tưởng đã được kiểm | Đòi căn cứ cấu hình theo hàng/dịch vụ; nhãn chỉ là thông tin bổ sung |
| Dùng một ô kết quả cho cả vận đơn nhiều kiện | Kiện rò hoặc chờ đóng lại bị kéo sang đã nhận | Ghi từng kiện, tổng hợp có số lượng và phạm vi rõ |
| Xóa kết quả lỗi sau đóng lại | Không biết lỗi cũ đã được xử lý thế nào, dữ liệu muộn dễ phục hồi kết luận sai | Giữ lần đóng/lần kiểm, liên kết khắc phục và người kiểm lại |
| Thay vỏ, in nhãn mới rồi tạo thêm kiện | Đếm gấp đôi hàng, lượt xử lý và COD | Đối chiếu cùng danh tính; thay đổi cấu trúc chỉ qua quy trình tách/gộp có bảo toàn |
| Ghi “từ chối” nhưng để hàng trong kho không có nhận giữ tạm | Không rõ ai giữ và ai được phép di chuyển hoặc trả hàng | Ghi bên/vị trí đang giữ và căn cứ giữ tạm hoặc trả lại theo đúng thực tế |
| Nhận bản ghi sau cùng làm kết quả mới nhất | Kết quả không đạt của lần cũ làm hạ lần kiểm lại đã đạt | Xác minh lần đóng, quan hệ khắc phục và mốc phát sinh; bản ghi muộn bổ sung lịch sử |
| Gộp tiền chưa thu với tiền đã thu thiếu nộp | Người vận hành đòi sai khoản tiền và không tập trung chênh thật | Đối chiếu riêng COD kế hoạch, khoản thực thu, quỹ nhận và việc trả chủ hàng |

## Bài thực hành

Bốn tình huống độc lập, tăng từ kiểm phạm vi đến thiết kế xử lý phiên bản; không cộng số kiện hoặc tiền giữa các bài.

### Bài 1 — Ngoại quan đạt nhưng thiếu căn cứ cấu hình

Điểm nhận có hai kiện `A1` sách và `A2` hai cốc. `A1` đủ hồ sơ và ngoại quan đạt. `A2` có vỏ mới, nhãn dễ vỡ, không thấy móp; dịch vụ yêu cầu bằng chứng cấu hình bên trong nhưng khách chưa cung cấp. Nhân viên điểm nhận chỉ có quyền ngoại quan. Khách đề nghị ký một lần để xác nhận cả hai kiện đã được nhận vận chuyển. Dịch vụ cho phép nhận riêng từng kiện.

Yêu cầu: lập bảng kết quả kiểm, điều kiện nhận giữ và việc tiếp theo cho từng kiện; nêu hai kết luận mà nhân viên không được ký.


### Bài 2 — Kết quả cũ tới sau khi đóng lại

Kiện nước uống không nguy hiểm `B1` có kết quả `KT-B1-01` lúc 08:00 là không đạt ngoại quan do vỏ ướt. Chủ hàng khắc phục theo quy trình, lần đóng `DG-B1-02`. Người đủ quyền ghi kết quả đạt `KT-B1-02` lúc 09:00; hai bên nhận giữ lúc 09:10. Đến 10:00 thiết bị gửi hai bản giống nhau của `KT-B1-02`; 10:05 mới gửi kết quả `KT-B1-01` thuộc lần đóng cũ. Không có dấu hiệu mới sau nhận giữ.

Yêu cầu: dựng lịch sử đúng, số lần kiểm thực sự, kết quả hiện tại và điều kiện không được tự hạ trạng thái; bổ sung cách xử lý nếu cùng mã `KT-B1-02` lại mang nội dung không đạt.


### Bài 3 — Nhận một phần và COD

Đơn `DH-C` có `C1` COD 250.000, `C2` COD 350.000, `C3` COD 450.000 đồng. `C1` đạt và được nhận. `C2` cần đóng lại, sau kiểm lại đạt mới được nhận. `C3` không đạt, chủ hàng nhận lại trước khi bên vận chuyển chấp nhận giữ. Hai kiện `C1`, `C2` sau đó được giao đúng phạm vi POD và thu đủ; quỹ chỉ xác nhận 590.000 đồng. Mỗi lần kiểm và mỗi lần nhận đã có định danh riêng. Không có phí khấu trừ được duyệt.

Yêu cầu: lập bảng cuối cho số kiện dự kiến/thực nhận/giao, COD kế hoạch/thực thu/quỹ nhận, chênh nộp; viết hai tiêu chí nghiệm thu chống đếm kép và một tiêu chí chống xóa lịch sử.

### Bài 4 — Quy cách mới và kết quả kiểm từ thiết bị ngoại tuyến

Điểm nhận có hai kiện cốc thông thường `D1` và `D2`, mỗi kiện giữ nguyên nội dung và danh tính trong toàn bộ tình huống. Quy cách `QC-COC-v3` có hiệu lực từ 11:00 cho **lần kiểm bắt đầu từ 11:00 trở đi**, thay `v2`; không tự thu hồi các kết quả kiểm và nhận giữ hợp lệ trước đó. Bản v3 yêu cầu thêm hồ sơ xác nhận cấu hình bắt buộc do bàn chuyên trách kiểm; nhân viên quầy chỉ có quyền ngoại quan và không được tự bỏ qua yêu cầu này.

| Mốc | Dữ kiện đã xác minh |
|---|---|
| 10:50 | `D1` qua lần kiểm `KT-D1-01` theo v2; đủ căn cứ theo v2 và đúng quyền |
| 10:55 | Hai bên xác nhận bàn giao `D1` bằng `BG-D1`; chưa có POD hay thu tiền |
| 11:05 | Nhân viên quầy dùng thiết bị ngoại tuyến còn v2 bắt đầu kiểm `D2`; ngoại quan chưa thấy hỏng nhưng thiếu hồ sơ mới bắt buộc của v3 |
| 11:15 | Chủ hàng thay vỏ ngoài `D2`, không đổi hàng hoặc số kiện, dán nhãn thay thế nhưng chưa đối chiếu kích hoạt nhãn; chủ hàng vẫn giữ kiện |
| 11:20 | Máy chủ nhận hai bản giống nhau của kết quả `KT-D2-01` ghi “đạt v2”, cùng mã và cùng lần kiểm; ảnh chỉ chụp vỏ trước 11:15 |
| 11:30 | Chưa có kết quả của bàn chuyên trách, chưa kiểm lại vỏ mới và chưa có xác nhận bên vận chuyển nhận `D2` |

Yêu cầu: lập bảng quyết định tại 11:30 cho từng kiện, gồm quy cách dùng để đánh giá lần kiểm, hiệu lực kết quả, bên giữ đã xác nhận và bước tiếp theo. Nêu số kiện thực nhận, số lần kiểm thực tế theo dữ kiện, ba tiêu chí nghiệm thu về phiên bản/nhãn/bản gửi lại và cách lưu kết quả “đạt v2” không đúng căn cứ của D2. Không tự đề xuất cấu hình bao bì hoặc khẳng định hàng bên trong nguyên vẹn.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1 — Phạm vi kiểm và nhận giữ:** `A1` có thể qua cổng bao gói nhưng chỉ được ghi nhận giữ khi thật sự bàn giao và bên nhận chấp nhận. `A2` chờ căn cứ cấu hình, chưa xác nhận nhận vận chuyển; giao chủ hồ sơ bổ sung hoặc chuyển người có quyền kiểm. Không ký rằng bảo vệ bên trong đã đạt khi chưa kiểm/có đủ căn cứ, không ký đã nhận giữ cả hai chỉ từ danh sách. Nếu khách giữ `A2`, phải thể hiện phần chưa giao; nếu doanh nghiệp giữ tạm, phải có phạm vi giữ tạm và vị trí, không ngầm coi đã nhận dịch vụ.

   | Kiện | Kết quả kiểm tại mốc đề bài | Điều kiện nhận giữ và bước tiếp theo |
   |---|---|---|
   | A1 | Ngoại quan và hồ sơ đạt theo dữ kiện | Chỉ xác nhận nhận giữ sau bàn giao thật và chấp nhận đúng phạm vi |
   | A2 | Chờ căn cứ cấu hình, chưa xác nhận bảo vệ bên trong | Giao chủ hồ sơ bổ sung hoặc chuyển người đủ quyền; ghi rõ bên giữ/vị trí nếu có giữ tạm |

2. **Bài 2 — Lịch sử kiểm và xung đột:** có hai lần kiểm theo dữ kiện, không phải bốn. Kết quả hiện tại cho lần đóng mới là đạt, nhận giữ từ 09:10 vẫn còn căn cứ. Kết quả 08:00 lưu trong lịch sử lỗi/khắc phục, không áp lên lần đóng 02 chỉ vì tải sau. Nếu cùng mã kết quả nhưng nội dung khác, ghi xung đột có nguồn, không đếm như bản gửi lại giống hệt; giao người xác minh ảnh gốc, người thực hiện và lần đóng. Không tự kết luận hàng hỏng mới hoặc âm thầm sửa lịch sử nhận giữ.

3. **Bài 3 — Phạm vi hàng và đối chiếu COD:** dự kiến ba, thực nhận hai, đã giao hai trong phạm vi được nhận; `C3` có kết quả không nhận riêng, không được ghi “hoàn thành giao ba kiện”. COD kế hoạch 1.050.000, thực thu 600.000, quỹ nhận 590.000, chênh nộp 10.000. Khoản 450.000 chưa thu của `C3` không phải thiếu nộp. Gửi lại kết quả kiểm lại `C2` không tạo thêm kiện/lần kiểm; gửi lại POD không tạo thêm khoản thu. Sau kiểm lại đạt phải truy được lần không đạt và hành động đóng lại, không thay dòng cũ bằng “đạt”.

   | Chỉ tiêu của DH-C | Kết quả cuối theo dữ kiện |
   |---|---|
   | Kiện dự kiến / thực nhận / giao có POD | 3 / 2 / 2 |
   | COD kế hoạch / thực thu | 1.050.000 / 600.000 đồng |
   | Quỹ thực nhận / chênh nộp | 590.000 / 10.000 đồng |
   | COD của C3 chưa thu | 450.000 đồng, không cộng vào chênh nộp |

   Hai tiêu chí chống đếm kép lần lượt chặn bản gửi lại kết quả kiểm C2 tạo thêm lần kiểm/kiện và chặn POD gửi lại tạo khoản thu thứ hai. Tiêu chí bảo toàn lịch sử yêu cầu từ kết quả kiểm lại đạt C2 truy được kết quả trước khắc phục, người thực hiện và căn cứ đóng lại; không thay dòng cũ bằng “đạt”.

4. **Bài 4 — Quy cách, lần đóng và hiệu lực kết quả:** tại 11:30, bảng quyết định là:

   | Kiện | Căn cứ của lần kiểm | Kết quả có hiệu lực | Bên giữ đã xác nhận | Việc tiếp theo |
   |---|---|---|---|---|
   | D1 | KT-D1-01 bắt đầu 10:50, dùng v2 đúng quy tắc thời gian | Kết quả đạt v2 vẫn giữ; v3 không tự hồi tố | Bên vận chuyển từ BG-D1 lúc 10:55 | Tiếp tục quy trình đã được chấp thuận nếu không có ngoại lệ mới; chưa ghi đã giao hoặc thu tiền |
   | D2 | KT-D2-01 bắt đầu 11:05 phải xét v3; kết quả từ cấu hình v2 không đủ căn cứ | Chờ hồ sơ bắt buộc và kiểm lại đúng quyền/lần đóng; chưa chấp nhận “đạt” của thiết bị | Chủ hàng, chưa có bàn giao cho vận chuyển | Giao người phụ trách bổ sung/chuyển bàn chuyên trách; đối chiếu nhãn với cùng D2 và kiểm vỏ mới trước cổng nhận |

   Có **một kiện thực nhận** là D1. Theo dữ kiện có **hai lần kiểm đã diễn ra**, KT-D1-01 và KT-D2-01; hai bản gửi lại không tạo lần kiểm thứ ba. KT-D2-01 vẫn là một lần kiểm thực tế dù kết luận “đạt v2” chưa được chấp nhận cho cổng v3. Không xóa bản ghi này: giữ mã nguồn, thời điểm 11:05, phiên bản v2 đã dùng và lý do không chấp nhận; hồ sơ kiểm lại phải liên kết với lần đóng sau 11:15 và dùng v3. Ảnh cũ không chứng minh vỏ mới, nhãn mới không làm tăng kiện, và chưa có dữ kiện để kết luận hai cốc nguyên vẹn.

   Ba tiêu chí nghiệm thu: (a) kết quả bắt đầu 11:05 không được vượt cổng v3 chỉ vì thiết bị ghi đạt v2; kết quả D1 trước 11:00 không bị thu hồi tự động; (b) thay vỏ và nhãn D2 chỉ được gắn lại với cùng danh tính sau đối chiếu có căn cứ, chưa đối chiếu thì chưa kích hoạt nhãn; (c) nhận hai bản cùng mã/nội dung giữ một lần kiểm D2 và không tăng số kiện thực nhận hoặc tạo khoản COD. Nếu sau đó có dấu hiệu tình trạng mới thì mở hồ sơ mới theo phạm vi và quyền, không viết lại lần kiểm cũ để làm mất dấu.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao ngoại quan “không thấy rò” không đồng nghĩa cấu hình chống rò đã được xác nhận đầy đủ?
2. Phiên bản quy cách khác lần đóng và lần kiểm của cùng kiện ở điểm nào?
3. Vì sao kết quả kiểm “đạt” chưa phải bằng chứng bên vận chuyển đã nhận giữ kiện?
4. Một kiện đã nhận xuất hiện vỏ ướt ở kho sau: có được xóa lần nhận đầu để chuyển thành chưa từng nhận không? Vì sao?
5. Khi hai bản có cùng mã kết quả nhưng nội dung khác nhau, tại sao không được xử lý như hai bản gửi lại giống hệt?
6. Kiện chưa được nhận vận chuyển có COD kế hoạch nhưng chưa thu: khoản đó ảnh hưởng thế nào đến phép tính thiếu nộp của các kiện đã giao?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. **Phạm vi bằng chứng khác nhau.** Quan sát chỉ xác nhận tình trạng thấy được tại thời điểm và bề mặt đã kiểm. Cấu hình còn có điều kiện về hàng, vật chứa, bảo vệ và hồ sơ mà nhân viên có thể chưa đủ quyền hoặc căn cứ xác nhận.
2. **Quy cách là bộ điều kiện, lần đóng là một cấu hình được thực hiện, lần kiểm là một hoạt động đối chiếu.** Cùng v2 có thể dùng ở hai lần đóng; mỗi lần cần kết quả gắn đúng phạm vi. Tách ba mã giúp dữ liệu cũ không bị áp lên vỏ mới.
3. **Đạt là cổng điều kiện; nhận giữ là sự việc bàn giao.** Chỉ khi đúng bên chấp nhận đúng kiện theo quy trình và có bằng chứng mới đổi bên giữ. Khách có thể vẫn giữ một kiện đã kiểm đạt nhưng chưa bàn giao.
4. **Không.** Ngoại lệ mới phát sinh khi kiện đang được giữ phải có hồ sơ tình trạng, người giữ và hành động bị chặn. Xóa lần nhận đầu làm mất căn cứ chuỗi bàn giao và không chứng minh nguyên nhân hỏng hay trách nhiệm bồi thường.
5. **Đây là xung đột về điều được khẳng định, không chỉ là truyền lại.** Cần giữ cả nội dung nguồn và căn cứ xác minh, không ghi đè theo thứ tự đến hoặc tạo hai kết luận hiệu lực. Việc đếm lần thực kiểm vẫn dựa trên sự việc đã xác minh.
6. **Không cộng phần chưa thu vào thiếu nộp.** Thiếu nộp đối chiếu khoản thực thu trong cùng phạm vi với tiền quỹ thực nhận và điều chỉnh được duyệt. COD kế hoạch của phần không nhận thuộc nghĩa vụ chưa thực hiện, không phải tiền đã thất thoát.

</details>

## Checklist nghiệm thu

- [ ] Mỗi kết quả kiểm gắn đúng mã kiện, lần đóng và phiên bản quy cách có hiệu lực cho mốc xét.
- [ ] Phân biệt ngoại quan, hồ sơ và mở kiểm; không xác nhận phần chưa được quan sát hoặc vượt quyền.
- [ ] Tách kết quả đạt, nhận giữ thực tế, kết quả giao và các mốc tiền; không dùng một ô trạng thái thay cả bốn.
- [ ] Mọi kết quả chờ/không đạt có lý do, bên đang giữ, người quyết định và bước tiếp theo kiểm được.
- [ ] Hàng chưa rõ hoặc có dấu hiệu không an toàn không vào luồng thường; có chuyển người chuyên trách theo quy trình, không tự mở/thử.
- [ ] Nhận từng phần thể hiện đúng tập kiện trên chứng từ, không lấy chữ ký của một kiện cho toàn vận đơn.
- [ ] Đóng lại/kiểm lại có liên kết với lỗi và kết quả cũ; không xóa hoặc ghi đè lịch sử.
- [ ] Nhãn thay vỏ đã được đối chiếu với cùng danh tính; thay cấu trúc hàng phải qua quy trình riêng.
- [ ] Bản gửi lại, dữ liệu muộn và xung đột cùng mã được xử lý riêng, không tăng giả số kiện/lần kiểm hoặc hạ kết quả mới theo thứ tự nhận.
- [ ] Đối chiếu COD theo khoản thực thu/POD/bảng kê; tách phần chưa thu và giữ hồ sơ chênh nộp còn mở.

## 9. Ghi nhớ khi bàn giao yêu cầu cho đội triển khai

Một yêu cầu kiểm bao gói dùng được phải nối được **quy cách có hiệu lực → mức kiểm → kết quả từng kiện → khắc phục/kiểm lại → nhận giữ thực tế**. Thiếu một mắt xích, hệ thống dễ biến ảnh ngoài thùng thành chứng nhận chất lượng, lần quét thành nhận trách nhiệm hoặc bản ghi gửi lại thành lần thao tác mới.

Khi xuất hiện dấu rò, va đập hoặc thiếu căn cứ, điều quan trọng không chỉ là đổi màu trạng thái. Cần biết phần nào đang bị chặn, ai đang giữ kiện, ai được quyết định và bằng chứng nào mở lại cổng xử lý. Kết quả bao gói tốt không thay thế POD, không đóng đối soát COD và không tự kết luận trách nhiệm bồi thường.

## Tài liệu tham khảo

- [UPS — Packaging Tips, Việt Nam](https://www.ups.com/vn/en/support/shipping-support/packaging-tips): tra cứu các nhóm yêu cầu chung về vỏ, vật liệu bảo vệ, chai/lọ và nhãn khi xây dựng câu hỏi đối chiếu quy cách. Không lấy hướng dẫn này làm tiêu chuẩn của dịch vụ giả định.
- [DHL — Packaging Guidelines for International Express Delivery](https://www.dhl.com/discover/en-vn/logistics-advice/import-export-advice/packing-shipping-label-guidelines): tham khảo quan hệ giữa tính chất hàng, vật liệu và điều kiện vận chuyển; cấu hình cụ thể vẫn phải được đơn vị phụ trách phê duyệt.
- [GS1 — EPCIS Standard](https://ref.gs1.org/standards/epcis/): tham khảo cách diễn đạt dữ liệu sự kiện theo đối tượng, thời gian, địa điểm và bối cảnh khi nối hồ sơ kiểm, đóng lại và bàn giao; không phải tiêu chuẩn nghiệm thu bao bì.
