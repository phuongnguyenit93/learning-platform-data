# Phân biệt thời gian dự kiến với thời hạn đã cam kết

> **Trọng tâm bài học:** Tách dự báo, kế hoạch, hạn cam kết và kết quả giao có bằng chứng để đánh giá đúng từng kiện và từng phiên bản dịch vụ. **Nguyên tắc cốt lõi:** Cập nhật dự kiến không được tự dời hạn đã chấp thuận; dữ liệu đến muộn phải được xác minh và giữ lịch sử thay vì làm mất kết quả giao, phạm vi POD hoặc nghĩa vụ COD.

Một màn hình ghi “dự kiến giao ngày mai” có thể giúp khách bố trí người nhận, nhưng chưa đủ để kết luận doanh nghiệp đã cam kết giao chậm nhất vào ngày mai. Ngược lại, kiện vẫn nằm trong khoảng dự kiến mới nhất không có nghĩa đã đáp ứng thời hạn ban đầu. Nếu trộn hai khái niệm vào một trường “ngày giao”, hệ thống có thể liên tục dời mốc theo thực tế rồi báo mọi kiện đều đúng hạn.

Bài học tập trung vào cách phân tích yêu cầu logistics: xác định mốc đang nói về đối tượng nào, dự báo cho công đoạn nào, cam kết nào đã có hiệu lực và bằng chứng nào chứng minh đã đạt mốc. Các mã, số tiền, mốc D0–D2 và quy tắc dưới đây là dữ liệu giả định để học, không phải điều kiện dịch vụ của một hãng vận chuyển hay kết luận pháp lý về bồi thường.

## Mục tiêu học tập

- Phân biệt dự báo giao, kế hoạch tuyến, hạn cam kết và thời điểm giao thực tế trong một nhật ký logistics.
- Xác định đối tượng, kết quả đích, phiên bản và bằng chứng cần có để đánh giá một hạn giao.
- Tính kết quả đúng/trễ hạn cho từng kiện rồi tổng hợp lên vận đơn mà không che giao một phần.
- Xử lý POD đến muộn, bản quét trùng hoặc sai thứ tự mà vẫn giải thích được báo cáo tại từng mốc chốt dữ liệu.
- Thiết kế quy tắc chấp thuận sửa cam kết và thông báo khách hàng, tách biệt kết quả giao với đối soát COD.

## 1. Bốn lớp thời gian cần tách riêng

| Lớp thông tin | Câu hỏi nó trả lời | Ví dụ minh họa | Điều không được tự suy ra |
| --- | --- | --- | --- |
| Thời gian dự kiến | Với thông tin hiện có, công đoạn có khả năng diễn ra khi nào? | Kiện K-B dự kiến giao D1 trong khoảng 14:00–17:00 | Đã có nghĩa vụ giao chậm nhất 17:00 |
| Kế hoạch thực hiện | Đội vận hành định bố trí chuyến hoặc lần giao nào? | Phân K-B cho tuyến T-08, dự kiến xuất lúc 13:00 | Tuyến đã thực sự xuất; khách đã chấp nhận thay đổi cam kết |
| Thời hạn đã cam kết | Đến mốc nào, bên cung cấp phải đạt kết quả đã được chấp thuận trong phạm vi và điều kiện nào? | Giao thành công từng kiện của VD-240 chậm nhất D1 18:00 | Mọi khoản COD cũng phải nộp xong vào mốc này |
| Thời điểm thực tế có bằng chứng | Sự việc nào đã diễn ra, vào lúc nào, được xác minh bằng gì? | POD-A xác nhận nhận K-A lúc D1 17:40 | Toàn bộ VD-240 đã giao hoặc tiền đã đối soát |

“Thời gian dự kiến” có thể là một khoảng, một thời điểm hoặc một ngày. “Thời hạn” có thể là mốc chậm nhất, một khung hẹn hay tập hợp mốc cho nhiều chặng. Hình thức hiển thị không quyết định bản chất: cùng dòng “D1 18:00” có thể là dự báo, giờ kế hoạch hoặc hạn phải đạt. Cần biết nguồn, cách xác lập và quyền thay đổi.

Trong bài này, dùng các nhãn nghiệp vụ:

- **Dự kiến giao:** dự báo kết quả giao cho đúng kiện hoặc phần hàng.
- **Hạn giao cam kết:** hạn cuối để đạt định nghĩa kết quả giao đã được chấp thuận.
- **Đã giao thực tế:** kết quả được chấp nhận theo bằng chứng và quy tắc của dịch vụ.
- **Chưa xác nhận:** hệ thống chưa có bằng chứng đủ để chốt kết quả, không khẳng định chắc chắn sự việc chưa xảy ra.

Tài liệu FedEx về theo dõi có mô tả khung thời gian giao ước tính phục vụ việc lên kế hoạch của người nhận. Đây là ví dụ cho thấy một khoảng dự báo là loại thông tin riêng; không lấy tên trường của một nhà vận chuyển làm quy tắc chung cho mọi dịch vụ. [FedEx: Basic Integrated Visibility](https://developer.fedex.com/api/en-vn/catalog/track/docs.html).

## 2. Cam kết chỉ dùng được khi đủ phạm vi và điều kiện

Một giá trị ngày giờ đứng một mình không tạo thành một yêu cầu có thể nghiệm thu. Hồ sơ cam kết tối thiểu cần trả lời sáu nhóm câu hỏi:

| Nhóm cần xác định | Nội dung phải chốt trong dịch vụ | Ví dụ trong mô hình học tập |
| --- | --- | --- |
| Phạm vi | Đơn, vận đơn, kiện, chặng hay lần giao nào? | Hai kiện K-A, K-B của VD-240 |
| Kết quả đích | Giao thành công, có lần giao hợp lệ, đến điểm phát hay sẵn sàng nhận tại điểm? | Bàn giao cho người nhận có quyền nhận, có POD đúng kiện |
| Mốc tính | Thời điểm bắt đầu và cách xác định hạn | Nhận thực tế đủ kiện trước giờ chốt D0; hạn D1 18:00 |
| Điều kiện | Dịch vụ, địa chỉ, loại hàng, lịch làm việc và giới hạn liên quan | Phạm vi địa chỉ đã xác nhận, không phát sinh đổi địa chỉ |
| Nguồn chấp thuận | Phiên bản thỏa thuận hoặc xác nhận nào làm mốc có hiệu lực? | Xác nhận dịch vụ CK-240-v1 được bên có quyền chấp nhận |
| Bằng chứng đạt mốc | Tài liệu và quy tắc xác minh kết quả | POD có mã kiện, lần giao, người nhận và thời điểm hợp lệ |

Cần làm rõ mốc chốt là **bao gồm đúng thời điểm đó hay không**. Với quy tắc giả định “chậm nhất 18:00, bao gồm 18:00”, kết quả 18:00 đạt; 18:01 không đạt. Không tự thêm khoảng dung sai năm phút nếu dịch vụ chưa quy định.

Cũng cần ghi múi giờ và lịch tham chiếu. “Ngày mai” trên thiết bị ở múi giờ khác, “hết ngày” theo giờ trụ sở và “ngày làm việc tiếp theo” theo địa bàn phát có thể dẫn đến các mốc khác nhau. Bài này dùng UTC+07:00 và coi D0, D1, D2 là ba ngày vận hành liên tiếp; không suy ra lịch ngày nghỉ thật.

### Không dùng cùng một hạn cho mọi dòng nghiệp vụ

Trong một vận đơn COD, có thể tồn tại đồng thời:

- Hạn xác nhận lấy hàng của đơn vị lấy.
- Hạn hoàn tất chặng trung chuyển.
- Hạn giao thành công cho người nhận.
- Hạn bổ sung chứng từ giao.
- Hạn nhân viên nộp COD về quỹ.
- Hạn chuyển trả tiền cho chủ hàng.

Một kiện giao đúng hạn nhưng nộp tiền trễ là hai kết quả khác nhau. Một kiện giao trễ nhưng tiền nộp đúng hạn tính từ lúc thực thu cũng không được đổi thành “dịch vụ đúng hạn” nếu tiêu chí đang đo là giao hàng.

## 3. Dự kiến được cập nhật mà cam kết không tự thay đổi

Dự kiến có thể thay đổi do hàng đến điểm chia chọn muộn, lỡ chuyến, thay tài xế, thời gian xử lý thực tế dài hơn hoặc dữ kiện mới. Việc vận hành dự báo lại là cần thiết: giữ một dự báo đã rõ không còn khả thi cũng gây hại cho người nhận.

Nhưng cập nhật dự kiến cần được xem là **một sự kiện thông tin**, không phải mặc nhiên là thay thỏa thuận dịch vụ.

| Tình huống | Dự kiến hiện hành | Hạn cam kết hiện hành | Xử lý phù hợp |
| --- | --- | --- | --- |
| Dự kiến sớm hơn hạn | D1 14:00–16:00 | D1 18:00 | Hiển thị khoảng dự kiến; không đổi hạn thành 16:00 |
| Dự kiến chạm sát hạn | D1 17:30–18:00 | D1 18:00 | Cảnh báo rủi ro theo quy tắc vận hành; không tự thêm dung sai |
| Dự kiến muộn hơn hạn | D2 10:00–12:00 | D1 18:00 | Cảnh báo khả năng không đạt; giữ mốc cam kết để theo dõi |
| Chưa có dự kiến đủ tin cậy | Chưa xác định | D1 18:00 | Hiển thị thiếu dự báo và giao người xử lý; không xóa hạn |
| Có đề nghị đổi ngày nhưng chưa được duyệt | D2 10:00–12:00 | D1 18:00 | Ghi đề nghị đang chờ; không coi đề nghị là sửa đổi có hiệu lực |

Không nên diễn giải dự báo thành lời chắc chắn. Nhãn “dự kiến”, thời điểm cập nhật và phạm vi cần đi cùng nhau. Nếu một nguồn chỉ cung cấp ngày, không tạo thêm giờ giả “18:00” rồi trình bày như dữ kiện nguồn. Nếu cần quy ước hiển thị nội bộ, đánh dấu đó là quy ước và không dùng để đánh giá nghĩa vụ.

Hai chỉ số sau cũng độc lập:

- **Độ chính xác dự báo:** thực tế có nằm trong khoảng dự kiến được chọn để đánh giá không?
- **Mức đáp ứng cam kết:** thực tế có đạt điều kiện và hạn của cam kết có hiệu lực không?

Một kiện có thể nằm đúng khoảng dự kiến mới nhất nhưng trễ hạn cam kết. Ngược lại, kiện có thể được giao trước khoảng dự kiến nhưng vẫn đúng hạn. Không chọn hồi cứu khoảng dự kiến thuận lợi nhất để làm kết quả dự báo đẹp hơn; phải xác định phiên bản dự báo nào được dùng, chẳng hạn bản phát hành đầu ngày giao.

## 4. Dữ liệu phải giải thích được ai biết điều gì vào lúc nào

Đối với dự kiến, nên mô tả được nguồn và căn cứ cập nhật. Đối với cam kết, cần mô tả được việc hình thành, hiệu lực và lịch sử sửa đổi. Đối với thực tế, cần liên kết bằng chứng với đúng phạm vi.

| Hồ sơ | Trường nghiệp vụ minh họa | Ý nghĩa vận hành |
| --- | --- | --- |
| Bản dự kiến | Mã bản dự kiến; phạm vi kiện; mốc đích; từ/đến; thời điểm phát hành; nguồn; dữ kiện căn cứ | Biết dự báo nào từng được thông báo và vì sao thay đổi |
| Cam kết | Mã/phiên bản; phạm vi; kết quả đích; hạn; múi giờ; điều kiện áp dụng; căn cứ chấp thuận | Biết mốc nào được dùng khi nghiệm thu |
| Đề nghị sửa đổi | Phạm vi đề nghị; mốc cũ/mới; người đề nghị; lý do; bên có quyền quyết định; kết quả | Không đồng nhất người yêu cầu với người có quyền sửa |
| Thực tế | Mã sự kiện; mã kiện; mã lần giao; thời điểm xảy ra; thời điểm tiếp nhận; POD; mức xác minh | Đánh giá bằng sự việc đã được xác nhận, không chỉ thứ tự tải lên |
| Kết quả đánh giá | Phiên bản cam kết; mốc chốt dữ liệu; sự kiện dùng; kết quả; lý do chưa chốt | Giải thích vì sao báo cáo hôm nay khác báo cáo hôm qua |

Đây là mô hình yêu cầu nghiệp vụ, không bắt buộc một schema kỹ thuật cụ thể. Một doanh nghiệp có thể triển khai thành nhiều bảng hoặc hồ sơ khác nhau, miễn truy được các quan hệ trên.

### Phân biệt thời điểm xảy ra với thời điểm nhận tin

POD được lập lúc 17:40 nhưng thiết bị mất mạng đến 19:10 mới tải lên. Hai mốc không thay thế nhau:

- **17:40:** thời điểm giao được khai báo trong sự kiện, cần có căn cứ và được kiểm tra theo quy tắc dịch vụ.
- **19:10:** thời điểm hệ thống tiếp nhận hoặc ghi nhận dữ kiện.
- **Thời điểm xác minh:** khi bằng chứng đủ điều kiện được công nhận để chốt báo cáo; có thể muộn hơn cả hai mốc trên.

GS1 EPCIS tách `eventTime` với `recordTime`, giúp tham khảo sự khác nhau giữa thời điểm sự kiện và thời điểm ghi nhận vào kho dữ liệu. Bài học không mặc định mọi thời gian do thiết bị gửi đều đáng tin, cũng không xem các trường mẫu nội bộ là một bản triển khai EPCIS đầy đủ. [GS1: ObjectEvent và các trường thời gian](https://ref.gs1.org/epcis/ObjectEvent).

Thiết bị sai giờ, POD không có phạm vi kiện hoặc bằng chứng mâu thuẫn phải tạo nhánh xác minh. Không chọn mốc sớm nhất chỉ để đạt hạn, cũng không buộc dùng mốc tải lên cho mọi dịch vụ. Cách chọn mốc phải được chốt trước và lưu cùng căn cứ đánh giá.

## 5. Quy trình cập nhật dự báo và đánh giá hạn

```mermaid
flowchart TD
    A["Nhận dữ kiện mới của đúng kiện"] --> B["Kiểm mã, thời điểm và phạm vi bằng chứng"]
    B --> C["Lập hoặc cập nhật dự kiến có nguồn"]
    C --> D["Đọc cam kết đang có hiệu lực"]
    D --> E{"Dự kiến có nguy cơ vượt hạn?"}
    E -->|Có| F["Cảnh báo và giao người xử lý"]
    E -->|Không| G["Tiếp tục theo dõi"]
    F --> H["Đề nghị điều chỉnh nếu cần"]
    H --> I{"Sửa đổi đủ thẩm quyền và căn cứ?"}
    I -->|Có| J["Lưu phiên bản cam kết mới cùng bản cũ"]
    I -->|Không| K["Giữ cam kết cũ, lưu đề nghị chờ"]
    G --> L["Thu thập kết quả giao và POD"]
    J --> L
    K --> L
    L --> M["Đánh giá theo phạm vi và phiên bản đã chọn"]
```

Sơ đồ không hàm ý mọi cảnh báo đều phải xin gia hạn. Có thể tăng năng lực, đổi tuyến hoặc chuyển người thực hiện mà vẫn giữ cam kết với khách. Đây là điều chỉnh kế hoạch nội bộ, không phải lý do làm thay đổi mốc nghĩa vụ.

### Trước hạn, quá hạn và chưa đủ bằng chứng

Cần ít nhất hai trục để tránh kết luận quá sớm:

| Trạng thái kết quả giao | So với mốc cam kết | Diễn giải nên dùng |
| --- | --- | --- |
| Chưa có kết quả đạt, còn trước hạn | Chưa đến hạn | Đang thực hiện; có thể thêm cờ rủi ro theo dự báo |
| Chưa có bằng chứng đủ, đã qua hạn | Hạn đã qua | Quá hạn chưa xác nhận kết quả; cần tra soát |
| Có bằng chứng đạt, thời điểm hợp lệ không sau hạn | Đạt mốc | Giao đúng hạn theo phiên bản cam kết được nêu |
| Có bằng chứng đạt, thời điểm hợp lệ sau hạn | Không đạt mốc | Giao trễ; tính độ trễ theo cách đo đã chốt |
| Bằng chứng xung đột hoặc không hợp lệ | Chưa thể đánh giá | Chờ xác minh; giữ hạn và hồ sơ ngoại lệ |

“Quá hạn chưa xác nhận” cần hành động ngay, nhưng không tương đương với kết luận chắc chắn khách chưa nhận. Khi POD hợp lệ đến muộn, đánh giá vận hành có thể được bổ sung theo sự kiện thực tế. Đồng thời vẫn giữ được việc hệ thống thiếu thông tin ở mốc báo cáo trước đó và, nếu có quy định, đo riêng sự chậm trễ cập nhật chứng từ.

## 6. Sửa đổi cam kết phải có lịch sử và phạm vi

Một tin nhắn “khách hẹn mai” chưa đủ để thay hạn giao của cả vận đơn. Người nhận có thể có quyền chọn khung nhận nhưng không có quyền thay điều kiện của chủ hàng; nhân viên điều phối có thể đổi tuyến nhưng không có quyền đổi cam kết thương mại. Quyền cụ thể phụ thuộc dịch vụ đã được thống nhất.

Hồ sơ sửa đổi cần trả lời:

1. Đề nghị thay đổi cho kiện nào và mốc nào, không mặc định áp dụng cả đơn.
2. Lý do là yêu cầu người nhận, thay địa chỉ, lỗi vận hành hay tình huống khác.
3. Người đề nghị và bên chấp thuận có đủ quyền theo quy tắc của dịch vụ không.
4. Mốc mới, điều kiện mới, thời điểm chấp thuận và thời điểm có hiệu lực là gì.
5. Những nghĩa vụ nào vẫn giữ nguyên, bao gồm hàng đang giữ, COD đã thu và chứng từ.
6. Báo cáo sẽ trình bày kết quả theo mốc gốc, mốc sửa đổi hay cả hai, với nhãn nào.

Không xóa bản cũ. Một cam kết sửa đổi có hiệu lực cho chặng giao lại không làm biến mất việc lần giao trước đã trễ. Nếu chính sách yêu cầu báo cáo theo mốc ban đầu, việc có lịch hẹn mới không tự loại kiện khỏi chỉ số. Nếu có chỉ số theo mốc sửa đổi, phải gắn rõ phiên bản và không trộn mẫu đánh giá.

Điều kiện hoàn cước, miễn trừ hay xử lý vi phạm cũng là một lớp riêng. Tài liệu UPS tại thị trường Anh minh họa rằng bảo đảm dịch vụ có phạm vi và điều kiện áp dụng; không suy từ việc giao trễ ra khoản bồi thường cụ thể, cũng không áp điều khoản của thị trường đó vào tình huống học tập này. [UPS: Money-Back Guarantee](https://www.ups.com/gb/en/support/shipping-support/legal-terms-conditions/ups-service-guarantee).

## 7. Ví dụ hoàn chỉnh: đúng dự kiến mới nhưng trễ cam kết gốc

### 7.1. Dữ kiện và quy tắc đã chốt

Đơn `DH-240` có vận đơn `VD-240`, gồm hai kiện:

| Kiện | Phần hàng quy ước | COD đã được chủ hàng phân bổ |
| --- | --- | ---: |
| `K-A` | Nhóm hàng A | 400.000 đồng |
| `K-B` | Nhóm hàng B | 600.000 đồng |
| Tổng | Hai kiện được phép giao riêng | 1.000.000 đồng |

D0 là ngày nhận hàng; D1 và D2 là hai ngày vận hành kế tiếp. Tất cả giờ dùng UTC+07:00. Tình huống có chính sách được xác nhận như sau:

- Hai kiện được nhận thực tế đầy đủ lúc D0 11:00, đáp ứng điều kiện vào dịch vụ.
- Cam kết `CK-240-v1`: giao thành công **từng kiện** chậm nhất D1 18:00, bao gồm đúng mốc 18:00.
- Kết quả đích là người nhận hợp lệ chấp nhận đúng kiện và có POD được xác minh. Lần đến địa chỉ hoặc gọi điện không tự thay thế kết quả này.
- Được giao một phần theo kiện; chỉ thu COD phân bổ của kiện được người nhận chấp nhận.
- Thời điểm dùng đánh giá là thời điểm giao trên POD sau khi được kiểm tra hợp lệ. Thời điểm tải lên phục vụ theo dõi dữ liệu và chứng từ riêng.
- Dự báo mới không sửa `CK-240-v1`. Trong nhánh chính dưới đây **không có cam kết sửa đổi** và không có điều kiện miễn trừ nào đã được xác nhận.
- Việc nộp và chuyển trả COD có hồ sơ riêng; chưa có dữ kiện để đánh giá các hạn tài chính.

### 7.2. Nhật ký và quyết định theo thời gian

| Mã/mốc | Dữ kiện phát sinh hoặc được tiếp nhận | Kết quả nghiệp vụ được phép ghi |
| --- | --- | --- |
| `EV-01`, D0 11:00 | Nhận đủ K-A, K-B; chấp thuận CK-240-v1 | Hai kiện vào phạm vi cam kết D1 18:00 |
| `DU-01`, D1 08:00 | Dự kiến cả hai kiện giao D1 14:00–17:00 | Có bản dự báo đầu ngày; hạn vẫn D1 18:00 |
| `EV-02`, D1 13:00 | K-B lỡ chuyến nối; chưa có xác nhận đến điểm phát | K-B có ngoại lệ vận hành, chưa giao |
| `DU-02`, D1 13:30 | Dự kiến K-B chuyển thành D2 10:00–12:00 | Cảnh báo vượt hạn; không thay cam kết |
| `LG-A-01`, xảy ra D1 17:40 | K-A được nhận, POD-A đầy đủ; thực thu 400.000; thiết bị mất mạng | Có sự việc giao nhưng máy chủ chưa đủ dữ liệu để biết ngay |
| Mốc báo cáo D1 18:05 | Máy chủ chưa nhận POD-A; K-B chưa giao, không có sửa đổi | K-A quá hạn chưa xác nhận; K-B quá hạn chưa hoàn tất |
| Tiếp nhận D1 19:10 | POD-A tải lên, kiểm tra hợp lệ, thời điểm giao là D1 17:40 | K-A đúng hạn v1; giữ dấu vết chứng từ đến muộn |
| Tiếp nhận lại D1 19:12 | Cùng mã sự kiện của POD-A được gửi lại | Không tạo lần giao, POD hoặc khoản thu thứ hai |
| Tiếp nhận D1 19:15 | Bản quét “đang giao” của K-A xảy ra D1 17:00 mới đến | Bổ sung lịch sử; không hạ kết quả đã giao |
| `LG-B-01`, D2 10:15 | K-B được người nhận chấp nhận, POD-B hợp lệ; thu 600.000 | K-B giao trễ v1 nhưng nằm trong khoảng DU-02 |
| D2 16:00 | Quỹ nhận 400.000 từ A và 580.000 từ B theo hai khoản nộp có liên kết | Tổng thực thu khách 1.000.000; thực nhận quỹ 980.000; chênh 20.000 cần xử lý |

Trường hợp K-A cho thấy **kết quả của sự việc** và **độ trễ quan sát được sự việc** khác nhau. Báo cáo tại 18:05 không được bịa POD chưa có; sau 19:10 cũng không nên tiếp tục coi 19:10 là thời điểm khách nhận nếu quy tắc và bằng chứng đã xác nhận 17:40. Hai bản báo cáo khác mốc dữ liệu phải còn giải thích được.

### 7.3. Sản phẩm đầu ra: bảng đánh giá tách ba lớp

Bảng sau được lập sau khi POD-B đã xác minh, không phải ảnh chụp hệ thống lúc D1 18:05:

| Phạm vi | Hạn dùng đánh giá | Kết quả giao thực tế | Dự báo DU-02 | Kết quả cam kết v1 | Kết quả tiền |
| --- | --- | --- | --- | --- | --- |
| K-A | D1 18:00 | D1 17:40, POD-A | Không cập nhật cho A | Đúng hạn; sớm hơn hạn 20 phút | Thu 400.000; quỹ nhận đủ 400.000 |
| K-B | D1 18:00 | D2 10:15, POD-B | D2 10:00–12:00 | Trễ 16 giờ 15 phút | Thu 600.000; quỹ nhận 580.000; chênh 20.000 |
| VD-240 | Đủ cả hai kiện chậm nhất D1 18:00 | Hai kiện đều giao, cuối cùng D2 10:15 | Không suy một khoảng mới chung cho toàn bộ | Không đạt điều kiện giao đủ đúng hạn | Tổng thu 1.000.000; quỹ 980.000; chưa khép đối soát |
| DH-240 | Theo liên kết hàng của đơn | Đã giao hai phần hàng trong ví dụ | Không tự sinh dự báo thương mại mới | Cần trình bày kết quả theo dịch vụ; không gọi cả đơn “đúng hạn” | Không suy tiền đã chuyển cho chủ hàng |

Độ trễ K-B được tính từ D1 18:00 đến D2 10:15: sáu giờ đến hết D1 và mười giờ mười lăm phút của D2, tổng **16 giờ 15 phút**. Đây là độ trễ theo giờ liên tục trong quy tắc ví dụ; không tự đổi thành giờ làm việc hay áp lịch loại trừ.

Bảng tiền xác định một chênh lệch cần tra soát, không kết luận nguyên nhân là phí, lỗi nhập, tiền chưa nộp hay gian lận. Thiếu 20.000 không làm POD-B mất hiệu lực và không được sửa khoản thực thu 600.000 thành 580.000 để cân bảng kê.

### 7.4. Bộ quy tắc và tiêu chí nghiệm thu mẫu

| Mã | Điều kiện kiểm tra | Kết quả phải có | Kết quả bị chặn |
| --- | --- | --- | --- |
| QT-01 | DU-02 dời dự kiến K-B sang D2 | Ghi dự báo mới, giữ hạn v1 và phát cờ rủi ro | Ghi đè hạn D1 thành D2 |
| QT-02 | Chỉ K-A có POD hợp lệ trước hạn | K-A đạt; trạng thái tổng hợp vận đơn vẫn còn K-B | Đóng cả vận đơn đúng hạn theo một POD |
| QT-03 | POD-A đến muộn nhưng đủ căn cứ thời điểm 17:40 | Bổ sung K-A đúng hạn theo v1; giữ mốc nhận tin 19:10 | Xóa bản báo cáo thiếu dữ liệu hoặc đổi thời điểm giao thành 19:10 |
| QT-04 | Gửi lại cùng sự kiện POD-A | Giữ một sự việc hiệu lực, lưu dấu vết bản gửi lại | Nhân đôi lần giao hoặc thực thu |
| QT-05 | Bản “đang giao” của K-A đến sau POD-A | Xem xét thứ tự sự việc và bằng chứng | Lấy bản nhận cuối làm trạng thái đúng nhất |
| QT-06 | K-B giao D2 10:15, nằm trong DU-02 | Dự báo DU-02 phù hợp thực tế; cam kết v1 không đạt | Gọi “đúng hẹn” mà không nói theo mốc nào |
| QT-07 | Nộp COD B thiếu 20.000 | Mở sai lệch tiền có chủ thể; giữ kết quả giao | Đổi hạn hoặc đảo giao thành công để che sai lệch |
| QT-08 | Có đề nghị gia hạn nhưng chưa có chấp thuận hợp lệ | Lưu đề nghị và theo dõi v1 | Xem trạng thái “đã gửi đề nghị” như “đã sửa cam kết” |

Ví dụ mô tả theo dạng điều kiện nghiệm thu:

- **Cho trước** K-B có v1 hạn D1 18:00 và DU-02 dự báo D2 10:00–12:00; **khi** DU-02 được công bố; **thì** màn hình phải giữ hai loại mốc với hai nhãn, không gọi dự báo mới là hạn cam kết.
- **Cho trước** POD-A hợp lệ cho K-A lúc 17:40 nhưng đến 19:10; **khi** báo cáo sau xác minh; **thì** đánh giá K-A dựa trên 17:40 theo quy tắc ví dụ, đồng thời có thể truy được trạng thái chưa xác nhận ở mốc 18:05.
- **Cho trước** cả hai kiện đã giao và quỹ mới nhận 980.000; **khi** đóng kết quả giao; **thì** hồ sơ chênh 20.000 vẫn còn mở, không tự coi đối soát tiền hoàn tất.

### 7.5. Vì sao chọn cách thiết kế này?

1. **Tách dự báo khỏi cam kết để không tự dịch đích.** Đội điều hành vẫn cập nhật được thông tin hữu ích cho khách, nhưng không làm mất mốc dùng đánh giá chất lượng dịch vụ.
2. **Đánh giá theo kiện rồi mới tổng hợp.** Một POD chỉ xác nhận phạm vi hàng đã nhận; giao một phần không che khuất kiện còn mở.
3. **Giữ thời điểm sự việc và tiếp nhận để xử lý mất mạng.** Có thể giải thích cả trạng thái mà người vận hành từng nhìn thấy và kết quả cuối sau xác minh.
4. **Tách giao hàng khỏi tiền để giữ trách nhiệm xử lý.** K-B đã đến khách nhưng phần nộp COD chưa khớp; hai đội nghiệp vụ có công việc khác nhau.

### 7.6. Nhánh độc lập: có sửa đổi được chấp thuận

Xét một **biến thể độc lập**, không cộng vào nhật ký nhánh chính: D1 15:00, bên có quyền theo dịch vụ chấp thuận `CK-240-v2`, đổi riêng hạn K-B thành D2 12:00; K-A không thay đổi. Hồ sơ lưu lý do, bên chấp thuận, phạm vi B, mốc có hiệu lực và v1 trước đó. Chính sách báo cáo của biến thể yêu cầu hiển thị cả mốc gốc lẫn mốc sửa đổi.

Nếu K-B vẫn giao D2 10:15:

- Theo mốc gốc v1: trễ 16 giờ 15 phút.
- Theo mốc sửa đổi v2: đạt, trước hạn mới một giờ 45 phút.
- Theo dự báo DU-02: nằm trong khoảng dự kiến.

Ba nhận xét đều có thể đúng vì đang trả lời ba câu hỏi khác nhau. Không thay bằng một nhãn “đúng hẹn” chung. Nếu hồ sơ v2 chưa đủ quyền hoặc chỉ là đề nghị, biến thể này không được áp dụng; tiếp tục đánh giá theo v1 cho đến khi có căn cứ hợp lệ khác.

## 8. Các trường hợp biên dễ làm sai kết quả

### Khung hẹn không phải lúc nào cũng chỉ có hạn cuối

Nếu dịch vụ là nhận hàng trong khoảng D1 14:00–16:00, đến 13:30 có thể chưa đáp ứng cuộc hẹn dù sớm hơn 16:00. Cần biết đang đo “giao chậm nhất” hay “giao trong khung đã hẹn”. Không biến mọi khung hẹn thành chỉ một phép so sánh với đầu trên.

### Có lần giao nhưng chưa giao thành công

Nhân viên đến địa chỉ lúc 17:20, người nhận vắng; lần sau giao lúc D2 10:15. Nếu cam kết là **giao thành công**, không tự dùng lần đến 17:20 để đạt hạn. Nếu dịch vụ thực sự đo **lần giao hợp lệ đầu tiên**, cần định nghĩa đủ điều kiện thế nào là lần giao hợp lệ, bằng chứng và lý do thất bại; đó là cam kết khác, không phải cách đổi tên sau khi kết quả xấu.

### Đổi địa chỉ hoặc chuyển sang điểm nhận

Yêu cầu thay địa chỉ có thể làm thay phạm vi, điều kiện dịch vụ và dự kiến. Phải ghi nhận ai yêu cầu, quyền chấp thuận và kết quả; không phải cứ thay địa chỉ là tự xóa nghĩa vụ trước đó. “Đã đến điểm nhận” cũng không phải “người nhận đã lấy hàng” nếu cam kết đích là nhận thực tế.

### Dữ liệu sai giờ hoặc mâu thuẫn

POD ghi 17:40 nhưng nhật ký thiết bị và chứng từ khác cho thấy thời gian chưa đáng tin phải tạo hồ sơ xác minh. Báo cáo cần trạng thái chưa kết luận và người xử lý. Không suy ra giờ đúng bằng cách chọn số làm kết quả đạt hạn. Khi sửa dữ kiện sai, giữ dấu vết giá trị gốc và căn cứ sửa.

### Dự báo của đối tác thiếu phạm vi

Đối tác trả “dự kiến D2” ở cấp một vận đơn chứa nhiều kiện. Không mặc định từng kiện đều có cùng dự báo nếu chưa rõ nghĩa. Giữ nguồn và độ chi tiết thực có; nêu phạm vi chưa xác định hoặc yêu cầu bổ sung, thay vì tạo giờ/kiện giả. Điều này đặc biệt quan trọng khi một kiện đã giao còn kiện kia chưa đến điểm phát.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả trong vận hành | Cách sửa cụ thể |
| --- | --- | --- |
| Dùng một trường ngày giao cho dự kiến, cam kết và thực tế | Không biết số đang hiển thị là dự báo hay kết quả; không kiểm toán được việc đổi mốc | Tách ba loại hồ sơ và gắn nhãn, nguồn, phạm vi, phiên bản |
| Mỗi lần dự báo muộn lại cập nhật hạn | Tự làm tỷ lệ đúng hạn đẹp lên, không thấy nguy cơ vi phạm | Giữ hạn có hiệu lực, lưu bản dự kiến mới và cờ rủi ro |
| Dùng thời điểm tải POD lên làm thời điểm giao trong mọi trường hợp | Giao trước hạn bị tính trễ do mất mạng, hoặc không phát hiện sai giờ thiết bị | Chốt quy tắc thời điểm đánh giá, xác minh POD, lưu cả thời điểm sự việc và tiếp nhận |
| Một kiện đạt thì đánh dấu cả vận đơn đúng hạn | Che kiện thiếu hoặc giao muộn; khách nhìn thông tin sai phạm vi | Đánh giá từng kiện theo cùng điều kiện rồi tổng hợp trên tập phạm vi bắt buộc |
| Gọi điện hoặc đến địa chỉ là giao thành công | Trộn lần thực hiện với kết quả nhận hàng | Xác định mốc đích của dịch vụ; yêu cầu POD đúng phạm vi nếu đích là giao thành công |
| Khách xin dời ngày thì sửa đè mốc gốc ngay | Nhầm yêu cầu với chấp thuận, mất dấu nguyên nhân và phạm vi | Lưu đề nghị, xác nhận quyền, tạo sửa đổi có hiệu lực và giữ bản cũ |
| Tiền chưa nộp thì lùi ngày giao hoặc đảo POD | Làm sai cả chất lượng giao nhận lẫn trách nhiệm tài chính | Giữ hai chuỗi; mở sai lệch COD liên kết kiện/lần giao và khoản thu |

## Bài thực hành

Các tình huống sau độc lập với ví dụ chính và với nhau. Mỗi bài dùng giờ UTC+07:00; mọi thời điểm và quy tắc đều là dữ liệu học tập.

### Bài 1. Bốn nhãn cho bốn loại mốc

Một kiện có kế hoạch lên tuyến D1 12:30. Dự kiến giao D1 15:00–17:00. Cam kết có hiệu lực là giao thành công chậm nhất D1 18:00, bao gồm 18:00. POD hợp lệ xác nhận giao lúc D1 17:20.

**Yêu cầu:** Lập bảng gắn loại cho bốn mốc, xác định việc đáp ứng cam kết và việc nằm trong khoảng dự kiến. Viết một câu thông báo không nhập hai kết quả thành “đúng hẹn”.

### Bài 2. Giao một phần và chứng từ tải lên muộn

Vận đơn VD-B2 gồm K-1 và K-2, được giao riêng; cả hai phải giao thành công trước hoặc đúng D1 18:00. K-1 giao D1 17:55, POD đến D1 18:25 và sau đó được xác minh hợp lệ; K-2 giao D1 18:10, POD đến 18:12. Quy tắc dùng thời điểm giao đã xác minh, không dùng thời điểm tiếp nhận để đánh giá hạn. COD phân bổ K-1 là 300.000, K-2 là 200.000; hai khoản thực thu đúng theo phân bổ, chưa có xác nhận nộp.

**Yêu cầu:** Lập báo cáo theo dữ liệu biết lúc D1 18:05 và báo cáo sau D1 18:25. Tách kết quả từng kiện, kết quả tổng vận đơn và kết quả tiền. Nêu bằng chứng nào còn thiếu tại mốc đầu.

### Bài 3. Phân biệt đề nghị gia hạn với sửa đổi có hiệu lực

Kiện K-C có hạn gốc D1 18:00. D1 14:00, đội điều phối cập nhật dự kiến D2 09:00–11:00 và tạo đề nghị đổi hạn thành D2 12:00. Người nhận nhắn “mai nhận được”, nhưng quy tắc dịch vụ trong đề bài yêu cầu chủ hàng chấp thuận sửa hạn; chưa có xác nhận đó. K-C giao D2 10:30. Sau đó xuất hiện một hồ sơ nói chủ hàng đã đồng ý lúc D1 16:00, nhưng chưa xác minh được tính xác thực.

**Yêu cầu:** Viết quyết định đánh giá với dữ kiện đã được xác nhận; tách cách xử lý hồ sơ bổ sung chưa rõ; liệt kê nội dung cần xác minh trước khi đánh giá theo mốc mới. Không tự tính khoản bồi thường.

### Bài 4. Thiết kế bảng báo cáo khi dự báo đối tác thiếu phạm vi

VD-D4 có K-X và K-Y. Cam kết v1 là giao thành công từng kiện chậm nhất D1 18:00, bao gồm thời điểm biên, dùng thời điểm POD đã xác minh. Không có sửa đổi đã được chấp thuận. D1 15:00, đối tác gửi một bản dự kiến cấp vận đơn ghi duy nhất “D2”, không có khoảng giờ hoặc diễn giải áp cho kiện nào. D1 17:50, K-X được giao, thu 250.000 đồng; POD-X hợp lệ nhưng chỉ đến máy chủ D1 18:20 do mất mạng. K-Y chưa giao tại mốc D1 18:05; D2 09:30 mới có POD-Y hợp lệ và thực thu 150.000 đồng. POD-X được gửi lại cùng mã sự kiện lúc D1 18:21, sau đó một bản quét “đang giao” của X phát sinh lúc 17:00 đến máy chủ lúc 18:22. Quỹ xác nhận nhận đúng 250.000 từ X và 140.000 từ Y; chưa có khoản chuyển chủ hàng. Không có dữ kiện khác xác nhận khách đã nhận trước khi POD đến.

**Yêu cầu:** Lập bảng kết quả tại D1 18:05 và sau D2 09:30, gồm mỗi kiện và vận đơn; ghi rõ mốc dữ liệu, hạn dùng đánh giá, kết quả và phần chưa kết luận. Viết quy tắc tiếp nhận dự báo “D2” và hai bản tin sau POD-X; tính độ trễ K-Y và chênh lệch COD. Soạn một câu thông báo cho khách không đánh đồng “dự kiến” với “cam kết”, không tự tạo giờ giao từ nguồn chỉ có ngày.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bốn nhãn, hai phép đánh giá.** D1 12:30 thuộc kế hoạch lên tuyến; D1 15:00–17:00 là dự kiến giao; D1 18:00 là hạn cam kết; D1 17:20 là thực tế đã có POD hợp lệ. Kế hoạch lên tuyến không chứng minh tuyến đã xuất. 17:20 sau đầu trên dự kiến 20 phút nhưng vẫn trước hạn cam kết 40 phút. Có thể thông báo: “Kiện đã giao lúc 17:20, ngoài khoảng dự kiến 15:00–17:00 nhưng vẫn trước hạn cam kết 18:00”. Một dự báo không phù hợp thực tế không nhất thiết đồng nghĩa vi phạm cam kết.

2. **Hai báo cáo khác mốc dữ liệu.** Tại 18:05, chưa có POD để xác nhận K-1 trên máy chủ; K-2 chưa giao, hạn đã qua. Sau xác minh, K-1 đạt trước hạn năm phút; K-2 trễ mười phút; vận đơn không đạt điều kiện đủ hai kiện đúng hạn. Bảng sau phân biệt điều đã biết với kết quả sau xác minh:

   | Mốc báo cáo | K-1 | K-2 | Vận đơn và tiền |
   | --- | --- | --- | --- |
   | D1 18:05 | Quá hạn chưa xác nhận; POD chưa tới | Quá hạn chưa có kết quả giao; sự việc giao 18:10 chưa xảy ra | Chưa thể xác nhận giao đủ đúng hạn; không bịa khoản đã thu từ dữ liệu chưa có |
   | Sau D1 18:25, hai POD đã xác minh | Giao 17:55, đúng hạn | Giao 18:10, trễ 10 phút | Đã giao đủ nhưng không giao đủ đúng hạn; thực thu 500.000, nộp/chuyển tiền chưa xác nhận |

   Tổng thực thu 500.000 không chứng minh đã nộp hay đã chuyển chủ hàng. Giữ bản báo cáo 18:05 và dấu vết bổ sung; không sửa ngược ảnh chụp dữ liệu cũ thành đã biết POD lúc đó.

3. **Không dùng hồ sơ chưa xác minh để thay mốc.** Dự kiến D2 09:00–11:00 được đáp ứng, nhưng đề nghị và lời nhắn chưa tạo sửa đổi đúng quyền theo chính sách của bài. Với dữ kiện chắc chắn hiện có, hạn gốc vẫn được dùng; giao D2 10:30 trễ v1 là 16 giờ 30 phút. Cần xác minh danh tính/quyền chủ hàng, nội dung chấp thuận, phạm vi K-C, mốc mới, thời điểm có hiệu lực và chính sách báo cáo theo v1/v2. Giữ hồ sơ bổ sung ở trạng thái xác minh riêng. Nếu sau đó đủ căn cứ hợp lệ và quy tắc cho phép áp dụng, bổ sung đánh giá theo phiên bản tương ứng, không âm thầm xóa đánh giá hay căn cứ trước đó. Không đủ thông tin để tính bồi thường.

4. **Giữ phạm vi nguồn, kết quả theo kiện và các dòng tiền riêng.** Bảng kết quả có thể là:

   | Mốc dữ liệu | Phạm vi | Hạn dùng đánh giá | Kết quả được phép ghi |
   | --- | --- | --- | --- |
   | D1 18:05 | K-X | v1, D1 18:00 | Quá hạn chưa xác nhận; máy chủ chưa có POD-X |
   | D1 18:05 | K-Y | v1, D1 18:00 | Quá hạn chưa có kết quả giao |
   | D1 18:05 | VD-D4 | Đủ X và Y trước/đúng D1 18:00 | Chưa xác nhận giao đủ; không chuyển dự báo “D2” thành hạn mới |
   | Sau D2 09:30, POD đã xác minh | K-X | v1, D1 18:00 | Giao D1 17:50, đúng hạn 10 phút; giữ dấu vết POD đến muộn |
   | Sau D2 09:30, POD đã xác minh | K-Y | v1, D1 18:00 | Giao D2 09:30, trễ 15 giờ 30 phút |
   | Sau D2 09:30, POD đã xác minh | VD-D4 | Đủ X và Y trước/đúng D1 18:00 | Đã giao đủ nhưng không giao đủ đúng hạn |

   Bản dự kiến “D2” được giữ đúng nguồn, thời điểm và phạm vi cấp vận đơn; ghi rằng phạm vi từng kiện chưa rõ, không tự gán giờ 18:00 hay khẳng định X cũng sẽ giao D2. Giao người xử lý xác minh với đối tác; trong lúc đó vẫn giữ v1. Cùng mã POD-X chỉ tạo một kết quả và một khoản thu; bản quét phát sinh trước POD chỉ bổ sung lịch sử, không hạ X về đang giao. K-Y trễ sáu giờ đến hết D1 cộng chín giờ ba mươi phút của D2. Tổng thực thu là 400.000, quỹ nhận 390.000, chênh 10.000 ở khoản Y; chưa kết luận nguyên nhân hoặc đã chuyển tiền cho chủ hàng. Có thể thông báo tại mốc đầu: “Hạn cam kết của hai kiện vẫn là D1 18:00. Đối tác mới cung cấp dự kiến D2 ở cấp vận đơn, chưa rõ phạm vi từng kiện; kết quả giao đang được xác minh”.

</details>

## 9. Các câu hỏi cần chốt với đơn vị vận hành

Trước khi nghiệm thu yêu cầu về thời gian, người phân tích cần có câu trả lời cụ thể:

- Mốc nào chỉ để thông báo và mốc nào là căn cứ đánh giá dịch vụ?
- “Giao” là giao thành công, có lần giao hợp lệ hay đến điểm lưu giữ?
- Phạm vi cam kết là từng kiện, toàn bộ vận đơn hay một phần hàng được chỉ định?
- Dịch vụ dùng mốc chậm nhất hay khung hẹn hai đầu? Có tính đúng thời điểm biên không?
- Khi thiếu dự báo, ứng dụng hiển thị gì mà không làm mất mốc cam kết?
- Ai được đề nghị, ai được chấp thuận và sửa đổi có hiệu lực cho phạm vi nào?
- Mất mạng, sai giờ và POD đến muộn được xác minh bằng cách nào? Ai chịu trách nhiệm xử lý?
- Báo cáo theo mốc gốc, mốc sửa đổi và mốc chốt dữ liệu được phân biệt thế nào?
- Trường hợp nào chỉ là chênh lệch chứng từ hoặc tiền, không phải chênh lệch kết quả giao?

Không thay câu trả lời bằng một trường chung “ngoại lệ”. Mỗi ngoại lệ cần phạm vi, bằng chứng, bên xử lý và ảnh hưởng rõ lên loại mốc nào; trường hợp chưa có quyết định phải còn nhìn thấy được.

## Câu hỏi tự kiểm tra

1. Cùng hiển thị “D1 18:00”, vì sao một mốc vẫn có thể chỉ là dự kiến chứ chưa phải cam kết?
2. Một cập nhật ETA chuyển sang D2 có làm kiện giao D2 trở thành đúng hạn gốc không? Điều gì có thể tạo mốc cam kết mới?
3. Vì sao POD hợp lệ phát sinh trước hạn nhưng tải lên sau hạn cần hai kiểu báo cáo thay vì chỉ đổi thời điểm giao thành giờ máy chủ nhận?
4. Nếu một lần giao thất bại xảy ra trước hạn, có thể dùng lần đó để kết luận đã đạt cam kết giao thành công không?
5. Khi chỉ một trong hai kiện đã có POD đúng hạn, phép tổng hợp vận đơn phải kiểm điều gì trước khi gọi toàn vận đơn đúng hạn?
6. Khách đã nhận đủ hàng nhưng bảng kê nộp COD thiếu tiền. Vì sao không được lùi ngày giao hoặc đảo kết quả POD để phản ánh việc chưa đóng hồ sơ?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. **Bản chất do căn cứ hình thành, không do cách hiển thị.** Cần kiểm nguồn, phạm vi, kết quả đích, điều kiện và chấp thuận. Một con số ngày giờ do thuật toán dự báo cung cấp chưa tự chứng minh có cam kết được bên đủ quyền chấp nhận.
2. **Không tự thay hạn.** ETA là bản dự báo mới và có thể cảnh báo nguy cơ không đạt v1. Mốc mới chỉ được dùng theo hồ sơ sửa đổi đủ quyền, phạm vi, căn cứ và hiệu lực đã chốt; vẫn giữ v1 và quy tắc báo cáo liên quan.
3. **Hai báo cáo trả lời hai câu hỏi.** Báo cáo tại mốc cũ chỉ nói điều hệ thống đã có căn cứ biết lúc đó; báo cáo sau xác minh dùng thời điểm sự việc theo chính sách. Giữ cả hai tránh bịa biết trước dữ kiện và tránh tính giao trễ giả do mất mạng.
4. **Không nếu đích là giao thành công.** Lần đến địa chỉ hay gọi điện chưa chứng minh người nhận chấp nhận kiện. Chỉ khi dịch vụ đã định nghĩa trước một cam kết khác về lần giao hợp lệ mới đánh giá theo đích đó, không đổi định nghĩa sau kết quả xấu.
5. **Kiểm toàn bộ tập kiện trong phạm vi cam kết.** Mỗi kiện cần bằng chứng đạt đúng đích và hạn áp dụng. POD của một kiện không đại diện kiện còn lại; kết quả phải giữ phần đã đạt, phần còn mở hoặc giao trễ trước khi tổng hợp.
6. **Vì hàng, chứng từ và tiền là những kết quả khác nhau.** POD đúng phạm vi vẫn chứng minh việc giao. Mở sai lệch tiền theo khoản thu, bảng kê và chủ thể phải nộp giúp theo dõi trách nhiệm mà không làm sai lịch sử hàng hoặc chỉ số thời gian giao.

</details>

## Checklist nghiệm thu

- [ ] Mỗi mốc được gắn nhãn dự kiến, kế hoạch, cam kết hoặc thực tế, không dùng một trường chung thiếu nghĩa.
- [ ] Cam kết xác định đúng kiện/phần hàng, kết quả đích, hạn, múi giờ và điều kiện áp dụng.
- [ ] Quy tắc biên của hạn hoặc khung hẹn được ghi rõ và có trường hợp kiểm tại đúng biên.
- [ ] Cập nhật dự báo lưu nguồn, thời điểm và phiên bản, không ghi đè hạn có hiệu lực.
- [ ] Hồ sơ sửa cam kết phân biệt đề nghị với chấp thuận, có quyền, phạm vi và lịch sử v1/v2.
- [ ] POD nối đúng kiện và lần giao; quy tắc chọn thời điểm đánh giá có căn cứ xác minh.
- [ ] Báo cáo ghi mốc chốt dữ liệu, giữ được kết quả trước và sau khi tiếp nhận chứng từ muộn.
- [ ] Bản gửi lại cùng sự kiện không tạo thêm lần giao, kết quả hoặc khoản thu; bản tin cũ không làm lùi trạng thái.
- [ ] Kết quả vận đơn được tổng hợp từ đủ các kiện thuộc phạm vi, vẫn hiển thị phần chưa đạt hoặc chưa đủ bằng chứng.
- [ ] Giao hàng và COD được kết luận riêng; sai lệch tiền có khoản liên kết, chủ thể xử lý và phần chưa xác minh.

## 10. Ghi nhớ

**Dự kiến** là nhận định về điều có khả năng xảy ra; **cam kết** là mốc cần đạt theo phạm vi, điều kiện và căn cứ đã được chấp thuận; **thực tế** là sự việc được chứng minh. Cập nhật dự kiến giúp vận hành chủ động, nhưng không tự sửa cam kết. Sửa đổi được chấp thuận cũng cần giữ mốc gốc và phạm vi, thay vì viết lại quá khứ.

Luôn đi từ đúng kiện và đúng bằng chứng rồi mới tổng hợp lên vận đơn hoặc đơn hàng. Khi quét bị trùng, dữ liệu đến muộn hay thiết bị mất mạng, phải giải thích được cả điều hệ thống đã biết ở mốc cũ và kết quả sau xác minh. Giao hàng, hoàn tất chứng từ và đối soát COD là các trục liên quan nhưng không thay thế nhau.

## Tài liệu tham khảo

- [FedEx: Basic Integrated Visibility Documentation](https://developer.fedex.com/api/en-vn/catalog/track/docs.html): tham khảo khung thời gian giao ước tính, cập nhật lịch giao và bằng chứng giao trong một hệ thống cụ thể; không dùng tên trường làm quy tắc dịch vụ chung.
- [UPS: Money-Back Guarantee, thị trường Anh](https://www.ups.com/gb/en/support/shipping-support/legal-terms-conditions/ups-service-guarantee): minh họa việc bảo đảm dịch vụ có điều kiện và phạm vi áp dụng; cần đọc đúng thị trường/dịch vụ khi làm việc thực tế, không áp điều khoản đó cho dữ liệu giả định trong bài.
- [GS1: EPCIS and CBV Linked Data Model — ObjectEvent](https://ref.gs1.org/epcis/ObjectEvent): tra cứu sự kiện, phạm vi đối tượng và sự khác nhau giữa thời điểm sự việc với thời điểm ghi nhận để phân tích dữ liệu đến muộn.
