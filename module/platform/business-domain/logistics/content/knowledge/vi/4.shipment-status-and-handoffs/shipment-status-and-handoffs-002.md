# Phân biệt sự kiện đã xảy ra, trạng thái hiện tại và dự báo vận hành

> **Trọng tâm bài học:** Phân biệt điều nguồn báo đã xảy ra, kết luận có căn cứ tại mốc dữ liệu và ước lượng cho công việc tiếp theo của đúng kiện. **Nguyên tắc cốt lõi:** Bản quét, POD đến muộn hoặc dự báo mới chỉ được tác động đến đúng lớp thông tin và phạm vi được xác minh; không dùng thứ tự nhận bản tin để tạo giao thành công, chuyển nhận giữ hay ghi thu COD lần nữa.

## Mục tiêu học tập

- Phân loại một bản tin vận hành thành sự việc được báo, kết luận trạng thái, dự báo hoặc chỉ dẫn mà không gộp các nghĩa thời gian.
- Lập trạng thái của kiện và tổng hợp lên vận đơn, đơn hàng theo phạm vi bằng chứng cùng mốc dữ liệu chốt.
- Tái dựng hai báo cáo khác nhau: những gì đã biết tại một thời điểm và sự việc tại thời điểm đó theo dữ liệu biết sau.
- Xử lý bản gửi lặp, quét đến muộn và POD bị rút chấp nhận mà vẫn giữ lịch sử, bên xử lý và nghĩa vụ tiền riêng.
- Thiết kế điều kiện phát hành, thay thế và ngừng dự báo cùng tiêu chí nghiệm thu để ngăn kết quả hàng hoặc COD giả.

## Bối cảnh và phạm vi

Một nhân viên nói “kiện đã giao lúc 10:10”, màn hình điều hành vẫn hiện “đang giao”, còn khách hàng nhận được thông báo “dự kiến giao trước 12:00”. Ba thông tin có thể cùng xuất hiện mà chưa đủ để kết luận hệ thống sai: thiết bị có thể đang mất mạng, bằng chứng giao chưa được kiểm tra và dự báo được phát hành từ đầu buổi. Vấn đề nghiệp vụ là xác định mỗi thông tin đang nói về điều gì, dựa trên căn cứ nào và có giá trị tại thời điểm nào.

Bài học xây dựng cách tách **lịch sử sự việc**, **kết luận hiện tại có căn cứ** và **ước lượng tương lai** trong vận hành logistics. Mọi mã, nhãn trạng thái, mốc thời gian và quy tắc trong ví dụ đều thuộc một dịch vụ giả định để học; không đại diện quy trình bắt buộc của một hãng vận chuyển.

## 1. Ba lớp thông tin trả lời ba câu hỏi khác nhau

| Lớp thông tin | Câu hỏi chính | Ví dụ | Căn cứ cần có | Không được suy ra chỉ từ thông tin này |
| --- | --- | --- | --- | --- |
| Sự kiện đã xảy ra | Việc gì đã được ghi nhận là xảy ra, với đối tượng nào, ở đâu và khi nào? | Kho H nhận giữ kiện K-A lúc 06:50, có xác nhận bàn giao | Định danh đối tượng, thời điểm sự việc, bên thực hiện và bằng chứng phù hợp | Mọi kiện của vận đơn đều đã được nhận; kiện vẫn ở kho sau mọi sự việc tiếp theo |
| Trạng thái hiện tại | Từ dữ liệu đã được chấp nhận đến mốc chốt, ta có thể kết luận gì về đối tượng? | K-A đã giao; K-B đang ở kho chờ giao lại | Các sự kiện liên quan, phạm vi bằng chứng, quy tắc tổng hợp và mốc dữ liệu | Vị trí vật lý liên tục theo thời gian thực; mọi nghĩa vụ tiền đã kết thúc |
| Dự báo vận hành | Với dữ liệu và giả định đang có, điều gì có khả năng xảy ra tiếp theo? | K-B dự kiến giao ngày sau trong khung 09:00–11:00 | Thời điểm phát hành, phạm vi dự báo, cơ sở tính, điều kiện và hạn sử dụng | K-B đã được phân công thực tế, đã lên xe hoặc sẽ chắc chắn giao thành công |

“Sự kiện đã xảy ra” trong hồ sơ không có nghĩa mọi thông báo đầu vào đều là sự thật đã được xác minh. Cần phân biệt **nguồn đã báo một sự việc** với **nghiệp vụ đã chấp nhận kết luận về sự việc đó**. Một bản quét nhầm kiện, một chữ ký sai phạm vi hoặc một đồng hồ thiết bị lệch phải đi vào nhánh xác minh, không tự trở thành bằng chứng hoàn tất.

Trạng thái cũng không phải bản sao của dòng nhật ký vừa tới cuối cùng. Ví dụ, kho nhận dữ liệu “rời kho lúc 08:02” vào 13:10, sau khi đã chấp nhận bằng chứng giao hàng (POD) lúc 10:10; sự kiện rời kho bổ sung lịch sử nhưng không làm kiện trở lại trạng thái đang giao.

Dự báo có thể thay đổi nhiều lần mà lịch sử bàn giao không thay đổi. Việc phát hành dự báo mới là một hoạt động đã xảy ra của bộ phận điều hành; **nội dung dự báo về việc giao hàng vẫn là ước lượng**, không trở thành bằng chứng giao. Tương tự, một giờ hẹn hoặc hạn cam kết cần được theo dõi riêng: có dự báo 15:00 không tự sửa hạn đã chấp thuận 12:00.

## 2. Đặt đúng đối tượng trước khi gắn thời gian và trạng thái

Để không dùng một chữ “đơn” cho mọi cấp, mô hình bài học phân biệt bốn đối tượng:

| Đối tượng | Ý nghĩa trong luồng vận hành | Ví dụ thông tin phù hợp |
| --- | --- | --- |
| Đơn hàng | Yêu cầu thương mại, có các dòng hàng và phạm vi phải thực hiện | Dòng hàng nào đã giao, còn thiếu, bị hủy hoặc đang chờ quyết định |
| Kiện hàng | Đơn vị vật lý được nhận giữ, bàn giao, quét và giao theo phạm vi dịch vụ | Bên giữ được xác nhận; kết quả giao của đúng kiện; liên kết phần hàng bên trong |
| Vận đơn | Hồ sơ dịch vụ vận chuyển với phạm vi kiện được xác định | Đã giao một phần hay toàn bộ; các ngoại lệ còn mở của phạm vi đó |
| Lần giao | Một lượt thực hiện giao được phân biệt với lượt khác | Đã phân công, đã thực hiện, kết quả và bằng chứng của lượt cụ thể |

Một lần giao có thể gồm nhiều kiện và kết quả từng kiện không giống nhau. Do đó khi cần, phải lưu **chi tiết lần giao–kiện**; không bắt cả các kiện theo một kết quả chung của đầu lần giao.

Một POD xác nhận K-A trong lần LG-A-01 chỉ hỗ trợ kết luận trong phạm vi đó. Khi vận đơn VD-620 có K-A và K-B, chưa có kết quả K-B thì không được hiển thị “VD-620 đã giao toàn bộ”. Nếu đơn hàng còn phần hàng chưa đóng kiện hoặc có vận đơn khác, cũng không thể suy đơn hoàn tất chỉ từ VD-620.

Cần nói rõ trạng thái đang thuộc **khía cạnh nào**:

- **Dịch chuyển và nhận giữ:** bên nào được xác nhận đã nhận kiện gần nhất; điểm bàn giao nào là căn cứ.
- **Kết quả dịch vụ:** từng kiện đã giao, chờ giao lại hay đang có yêu cầu hoàn chưa thực hiện.
- **Bằng chứng:** POD đã có, còn chờ xác minh hay đã bị kết luận không dùng được.
- **Tiền thu hộ (COD):** số phải thu theo phân bổ, số thực thu có căn cứ, số được xác nhận nộp và chênh lệch cần xử lý.

Bốn khía cạnh liên quan nhưng không thay thế nhau. “POD hợp lệ” không phải “đã nộp đủ COD”; “nhân viên nhận tuyến” không phải “đã nhận giữ mọi kiện trên tuyến”; “chờ nhận thêm bằng chứng” không nhất thiết là một vị trí vật lý mới.

## 3. Một hồ sơ sự kiện cần diễn đạt đủ điều gì?

Một dòng “10:10, giao thành công” không đủ để phân giải quét trùng hoặc tìm trách nhiệm. Với dịch vụ giả định, hồ sơ nghiệp vụ cần nêu được ít nhất các nhóm dữ kiện sau:

| Nhóm | Nội dung cần xác định | Tác dụng khi tra soát |
| --- | --- | --- |
| Định danh | Mã sự kiện trong phạm vi nguồn cấp; mã kiện; mã vận đơn tham chiếu; mã lần giao nếu có | Tránh đếm lại bản gửi và tránh gắn POD vào lần giao khác |
| Nội dung sự việc | Loại hoạt động, kết quả theo phạm vi, lý do và lượng liên quan nếu có | Phân biệt “đọc mã”, “nhận giữ”, “thử giao” và “người nhận chấp nhận kiện” |
| Chủ thể và địa điểm | Bên báo, bên thực hiện, bên giao/nhận và địa điểm được xác nhận | Tìm người cần xử lý khi có thiếu kiện hoặc hai bên khai khác nhau |
| Thời gian | Lúc sự việc xảy ra, múi giờ, lúc hệ thống tiếp nhận và lúc chấp nhận nghiệp vụ | Giải thích vì sao lịch sử vật lý khác thứ tự dữ liệu đến |
| Bằng chứng | Mã biên bản, POD, khoản thu hoặc hồ sơ đối chiếu đúng phạm vi | Kiểm được kết luận nào được phép tạo từ sự kiện |
| Kết quả kiểm tra | Đã chấp nhận, trùng bản gửi, chờ xác minh hoặc không được áp dụng, cùng lý do | Không biến bản tin lỗi thành một bước tiến giả |
| Quan hệ sửa sai | Tham chiếu hồ sơ cần điều chỉnh và quyết định có thẩm quyền | Giữ lại được điều từng được báo và căn cứ thay đổi kết luận |

**Thời điểm xảy ra** và **thời điểm hệ thống biết đến** không đồng nhất. EPCIS có phân biệt `eventTime` với `recordTime`; trong chuẩn, `recordTime` là mốc ghi ở kho dữ liệu EPCIS, không phải mô tả thời điểm sự việc vật lý. Bài học lấy đó làm điểm tham chiếu khái niệm, không coi các cột tự đặt dưới đây là một bản triển khai EPCIS. [GS1 EPCIS Standard](https://ref.gs1.org/standards/epcis/2.0.1/).

Trong quy trình minh họa, “tiếp nhận” là nhận được bản gửi, còn “chấp nhận” là kiểm đủ căn cứ để dùng kết luận nghiệp vụ. Hai mốc phải tách khi việc xác minh có độ trễ. Nguồn gửi lại một bản tin có thể tạo thêm một lần tiếp nhận kỹ thuật nhưng không tạo thêm một lần giao, một POD hay một khoản thu.

Một cặp dữ kiện đơn giản có thể được đọc như sau:

```text
Sự kiện nghiệp vụ: EV-03 trong nguồn TB-G07
Phạm vi: K-A, VD-620, LG-A-01
Sự việc được báo: người nhận chấp nhận K-A
Xảy ra: ngày D, 10:10, UTC+07:00
Tiếp nhận đầu tiên: ngày D, 13:00, UTC+07:00
Chấp nhận nghiệp vụ: ngày D, 13:05, UTC+07:00
Căn cứ: POD-A-01; khoản thu THU-A-01 = 300.000 đồng
Bản gửi lại lúc 13:02: cùng sự kiện, không cộng lần giao/tiền
```

Đây là phiếu mô tả để thống nhất yêu cầu, không phải đặc tả giao tiếp hoặc chứng nhận dữ liệu chuẩn. Việc người nhận thực sự nhận hàng, bằng chứng có hợp lệ và ai chịu trách nhiệm kiểm phải được quy định trong dịch vụ.

Một bản đọc mã có thể là đầu vào hữu ích nhưng phạm vi bằng chứng của nó hẹp hơn xác nhận hai bên. Quét một bao chỉ xác nhận thao tác ở cấp bao; muốn suy đến kiện con phải biết quan hệ chứa có hiệu lực, mức kiểm và quy tắc tiếp nhận được chấp thuận. Không ghi “kiện đã nhận đủ” chỉ vì mã vận đơn được đọc một lần.

## 4. Trạng thái hiện tại là một kết luận có phạm vi và mốc chốt

Một câu trạng thái dùng được cần trả lời: **đối tượng nào, khía cạnh nào, theo dữ liệu đã biết đến lúc nào, căn cứ nào, còn điều gì chưa xác minh**. “Đang ở kho” cũng nên được hiểu là kho là bên giữ được xác nhận gần nhất, trừ khi có nguồn đủ tin cậy để khẳng định vị trí hiện thời cụ thể hơn.

Khi xác định trạng thái cho một kiện, cách phân tích trong bài gồm:

1. Chọn đúng kiện và phạm vi dịch vụ; giải liên kết mã nội bộ/đối tác trước khi áp kết quả.
2. Lấy dữ liệu đã được chấp nhận đến mốc chốt; giữ riêng dữ liệu chờ kiểm.
3. Nhận diện bản gửi lặp và sự việc thật sự khác nhau; không chỉ so tên trạng thái.
4. Đặt sự kiện vào quan hệ nghiệp vụ: nhận kho, xuất bàn giao, thực hiện giao, nhận hoàn; kiểm thời điểm và bằng chứng liên quan.
5. Áp quy tắc chuyển trạng thái, kể cả điều kiện sửa sai; nếu có mâu thuẫn chưa giải thì thể hiện ngoại lệ thay vì chọn bừa một bên.
6. Lập kết quả cùng căn cứ, thời điểm tính và phần việc còn mở; tổng hợp lên vận đơn hoặc đơn hàng sau đó.

Không có thứ tự trạng thái tăng đều dùng chung cho mọi dịch vụ. Kiện có thể giao thất bại rồi chờ giao lại; chuyển hoàn có một chuỗi tiếp nhận riêng. Một thông báo “đã giao” sau đó bị chứng minh gắn nhầm kiện cần quy trình sửa sai, không phải cấm mọi thay đổi chỉ vì nhãn “đã giao” thường được xem là cuối luồng.

Cũng không đủ nếu chỉ sắp xếp mọi dòng theo giờ xảy ra rồi chọn dòng cuối. Đồng hồ nguồn có thể sai; hai nguồn có thể khai xung đột; một dòng cuối có thể chỉ là đọc mã hoặc sửa thuộc tính. Cần kết hợp **loại sự kiện, quan hệ bằng chứng, thẩm quyền và hiệu lực của điều chỉnh**, không để một phép sắp xếp quyết định nghiệp vụ.

Hai kiểu câu hỏi lịch sử cần được tách rõ:

- **Theo những gì đã biết lúc 11:00:** dùng dữ liệu đã được chấp nhận đến 11:00 để giải thích màn hình khi đó.
- **Tái dựng sự việc lúc 11:00 bằng dữ liệu biết đến 13:20:** có thể dùng POD đến muộn để kết luận K-A đã được giao từ 10:10, nhưng phải ghi rằng kết luận này được biết sau.

Bản báo cáo đã gửi lúc 11:00 không nên bị thay âm thầm thành kết quả mới rồi gọi đó là “báo cáo gốc”. Có thể phát hành bản hiệu chỉnh, liên kết mốc dữ liệu và lý do thay đổi để người vận hành hiểu vì sao số liệu khác nhau.

## 5. Dự báo cần cơ sở, hạn sử dụng và giới hạn diễn giải

Dự báo hữu ích khi giúp chọn hành động tiếp theo: gọi xác nhận, chuyển tài nguyên, theo dõi kiện có nguy cơ muộn hoặc báo khoảng giao phù hợp. Nó không xác nhận việc đã thực hiện. Trong mô hình eCMR MMT của UN/CEFACT, mốc thực tế, ước tính và theo lịch của một sự kiện vận tải được biểu diễn tách biệt; đây là một cách tham chiếu để tránh gộp các nghĩa thời gian vào một cột. [UNECE eCMR MMT: Transport Event](https://service.unece.org/trade/uncefact/publication/Transport-Logistics/eCMR/HTML/04224.htm).

Phiếu dự báo minh họa cần có:

| Thành phần | Ví dụ | Ý nghĩa nghiệp vụ |
| --- | --- | --- |
| Mục tiêu và đối tượng | Giao K-B cho người nhận cuối | Không dùng dự báo đến kho để nói khách sắp nhận |
| Khoảng dự báo | D+1, 09:00–11:00, UTC+07:00 | Thể hiện độ chính xác mà dữ liệu cho phép |
| Thời điểm phát hành | D, 11:30 | Biết đây là dự báo mới hay thông tin đã cũ |
| Dữ liệu cơ sở | Xác nhận K-B về kho EV-05, chỉ dẫn giao lại đã được chấp thuận | Không dùng một kế hoạch chưa được duyệt làm căn cứ duy nhất |
| Điều kiện | Kiện được bàn giao ca sáng; người nhận giữ lịch đã xác nhận | Nêu điều gì có thể làm dự báo mất giá trị |
| Hiệu lực và thay thế | Dùng đến D+1 11:00 hoặc khi có dự báo mới/kết quả giao/một điều kiện bị vi phạm | Hạn chế hiển thị ước lượng cũ như thông tin hiện hành |
| Nguồn và người xử lý | Điều phối điểm phát; cần đánh giá lại nếu chưa có bàn giao ca sáng | Giúp cập nhật có chủ thể, không để cảnh báo treo |

Một khoảng dự báo hết hạn mà chưa có kết quả giao phải được gắn “cần cập nhật”, không tự chuyển thành “đã giao” hoặc tự gia hạn thêm một khoảng bằng đúng giá trị cũ. Nếu không đủ dữ kiện thì hiển thị **chưa có dự báo đủ căn cứ**, kèm lý do và bước xác minh; không tạo một giờ chính xác giả tạo.

Nếu dự báo dựa trên kết quả đến kho lúc 06:50, sau đó có sự kiện kiểm giữ kiện vì bất thường, phải đánh giá lại điều kiện dự báo. Nếu POD hợp lệ xuất hiện, không giữ nguyên một dự báo giao tương lai cho kiện đó: phần giao đã có kết quả thực tế. Nếu vẫn còn dự báo chuyển tiền hoặc xử lý hồ sơ, phải gắn nó với công việc tương ứng, không gọi chung là dự báo giao hàng.

Dự báo của vận đơn nhiều kiện cần nói rõ “kiện sớm nhất”, “kiện còn lại” hay “giao toàn bộ”. Một giờ dự kiến cho K-A không được trình bày thành dự kiến hoàn tất cả VD-620. Điểm số tin cậy nếu có phải được định nghĩa và kiểm chứng trong bối cảnh sử dụng; một con số như 90 tự đặt không đủ để gọi là xác suất giao đúng hẹn 90%.

## 6. Luồng xử lý: dữ liệu đến không đi thẳng thành kết quả giao

```mermaid
flowchart TD
    A["Nhận bản quét, POD hoặc thông báo đối tác"] --> B["Giải định danh và phạm vi đối tượng"]
    B --> C["Kiểm bản gửi lặp, thời gian và bằng chứng"]
    C --> D{"Đủ căn cứ chấp nhận?"}
    D -->|Chưa| E["Giữ hồ sơ chờ xác minh và giao người xử lý"]
    D -->|Đủ| F["Lưu sự kiện nghiệp vụ cùng quan hệ lịch sử"]
    F --> G["Áp quy tắc để lập trạng thái tại mốc chốt"]
    G --> H["Tổng hợp đúng phạm vi kiện, vận đơn và đơn"]
    F --> I["Kiểm lại dữ liệu và điều kiện dự báo"]
    I --> J["Phát hành, thay thế hoặc ngừng dự báo"]
    H --> K["Hiển thị sự việc, kết luận và dự báo tách biệt"]
    J --> K
    E --> L["Bổ sung căn cứ đã được yêu cầu"]
    L --> C
    E --> M["Đóng hồ sơ không áp dụng, giữ dấu vết và lý do"]
```

Sơ đồ không yêu cầu dùng một kiến trúc công nghệ cụ thể. Giá trị vận hành là ba đường không bị nhập làm một: **chấp nhận bằng chứng**, **suy ra trạng thái**, **đánh giá tương lai**. Một đầu vào có thể làm thay đổi cả trạng thái và dự báo, chỉ thay đổi một lớp, hoặc chỉ bổ sung lịch sử mà không đổi kết luận hiện hành.

Ví dụ, thông báo kho dự kiến nhận lúc 18:00 có thể sửa dự báo nhưng không chứng minh kho đã nhận giữ. Một biên bản kho nhận kiện lúc 17:40 đã kiểm hợp lệ có thể tạo trạng thái mới và làm dự báo cũ hết giá trị. Bản gửi lại nguyên biên bản đó không làm phát sinh bàn giao lần hai.

## 7. Ví dụ hoàn chỉnh: hai kiện, POD đồng bộ muộn và dự báo giao lại

### 7.1. Dữ kiện và quy tắc đã được chấp thuận

Đơn hàng `DH-620` chỉ gồm hai dòng hàng, mỗi dòng nằm trọn trong một kiện: `K-A` tương ứng COD **300.000 đồng**, `K-B` tương ứng COD **500.000 đồng**. Cả hai thuộc vận đơn `VD-620`; không có phần hàng khác, phí vận chuyển được chủ hàng trả riêng. Dịch vụ cho phép giao riêng từng kiện, thu COD theo phần được người nhận chấp nhận.

Quy tắc của tình huống:

- Nhận giữ chỉ chuyển khi có xác nhận bên nhận theo đúng danh sách kiện; mã quét riêng lẻ không thay biên bản.
- Mỗi kiện có mã lần giao và POD riêng. Gửi lặp cùng mã sự kiện trong cùng nguồn không tạo lần giao hay khoản thu mới.
- Kết quả giao chỉ được chấp nhận sau kiểm đúng kiện, lần giao và POD; có thể đồng bộ muộn do mất mạng.
- Báo cáo “theo dữ liệu biết đến T” dùng những kết luận đã được chấp nhận đến T. Khi biết thêm dữ liệu, tái dựng lịch sử được ghi là bản hiệu chỉnh.
- Tiền thực thu, tiền được xác nhận nộp và kết quả giao được theo dõi tách biệt.

Ngày `D` là ngày minh họa; `D+1` là ngày tiếp theo. Tất cả giờ dưới đây dùng UTC+07:00. Số dự báo và các điều kiện hiệu lực được lập riêng cho ví dụ, không phải lời hứa giao của hãng thực tế.

### 7.2. Nhật ký sự việc và việc hệ thống biết đến

| Mã/nguồn | Sự việc thực tế được báo | Thời điểm xảy ra | Tiếp nhận/chấp nhận | Kết quả được phép ghi |
| --- | --- | --- | --- | --- |
| EV-01 / KHO-H | Kho H nhận giữ đủ K-A, K-B, có BG-01 | D 06:50 | Nhận 06:51; chấp nhận 06:52 | Kho là bên giữ được xác nhận cho hai kiện |
| EV-02 / KHO-H | Nhân viên G nhận hai kiện theo BG-02; phân công LG-A-01 và LG-B-01 | D 08:00 | Nhận 08:01; chấp nhận 08:02 | Hai kiện đang do G nhận giữ để thực hiện giao, chưa có kết quả giao |
| EV-03 / TB-G07 | Người nhận chấp nhận K-A trong LG-A-01; POD-A-01 và THU-A-01 xác nhận 300.000 đồng; thiết bị mất mạng | D 10:10 | Nhận đầu 13:00; chấp nhận 13:05 | Từ mốc biết 13:05, chấp nhận K-A đã giao lúc 10:10 và thực thu 300.000 đồng |
| EV-04 / DIEU-PHOI-H | LG-B-01 không giao được K-B vì người nhận vắng; chưa thu tiền; điều phối xác minh báo cáo của G qua kênh liên lạc khác với thiết bị mất mạng | D 10:25 | Nhận 10:26; chấp nhận 10:27 | Lần giao thất bại; K-B còn do G giữ, chờ hướng xử lý |
| EV-05 / KHO-H | Kho H nhận lại K-B theo BG-05, không có chênh lệch bàn giao | D 11:15 | Nhận 11:16; chấp nhận 11:17 | K-B ở kho chờ giao lại; không dùng kết quả thất bại để suy hàng đã về kho trước mốc này |
| Gửi lại EV-03 / TB-G07 | Cùng mã sự kiện và nội dung, do thiết bị gửi lại | Vẫn là D 10:10 | Nhận thêm 13:02; đối chiếu với bản đầu khi chấp nhận 13:05 | Giữ dấu vết lần tiếp nhận; một kết quả K-A, một khoản thu 300.000 đồng |
| EV-06 / CONG-KHO | Dữ liệu đọc mã K-A tại cửa ra, tham chiếu xuất giao đầu ca; bản gửi đến muộn | D 08:02 | Nhận 13:10; chấp nhận làm lịch sử 13:11 | Bổ sung bước ra cửa; không làm K-A trở lại trạng thái đang giao, không thay BG-02 |
| EV-07 / QUY-H | G nộp 290.000 đồng cho THU-A-01, quỹ xác nhận BK-TIEN-07 | D 16:00 | Nhận 16:01; chấp nhận 16:03 | Đã nộp 290.000; chênh 10.000 so với thực thu, cần xử lý riêng |
| EV-08 / KHO-H | G nhận K-B theo BG-08 để thực hiện LG-B-02 | D+1 09:00 | Nhận 09:01; chấp nhận 09:02 | Một lần giao thực tế mới; bản dự báo ngày trước không tạo ra lần này |
| EV-09 / TB-G07 | Người nhận chấp nhận K-B, có POD-B-02 và khoản THU-B-02 là 500.000 đồng | D+1 09:45 | Nhận 09:46; chấp nhận 09:48 | K-B đã giao lúc 09:45; VD-620 đã giao đủ phần hàng; nghĩa vụ nộp tiền vẫn tách riêng |

Bảng được sắp theo nhóm diễn biến để dễ đọc, không phải thứ tự hệ thống nhận dữ liệu. Đặc biệt, EV-04 và EV-05 đã được chấp nhận trước EV-03 dù xảy ra sau sự việc giao K-A. Một bản báo cáo phải dùng mốc nhận/chấp nhận thực tế, không dùng thứ tự dòng bảng.

Hai dự báo của tình huống:

| Mã | Phát hành | Đối tượng/mục tiêu | Khoảng dự báo | Cơ sở và hiệu lực |
| --- | --- | --- | --- | --- |
| F-01 | D 08:05 | Giao cuối của từng K-A và K-B, trình bày riêng từng kiện | D 10:00–12:00 | Dựa trên EV-02 và kế hoạch ca; hết hiệu lực lúc 12:00, hoặc sớm hơn đối với kiện có kết quả/điều kiện thay đổi |
| F-02 | D 11:30 | Giao lại K-B cho người nhận | D+1 09:00–11:00 | Dựa trên EV-05 và chỉ dẫn giao lại đã được chấp thuận; cần bàn giao ca sáng, hết hiệu lực nếu có kết quả giao, điều kiện bị phá vỡ hoặc đến D+1 11:00 |

Sau khi LG-B-01 thất bại, F-01 của K-B không còn thích hợp; điều phối đánh giá lại và phát hành F-02. F-02 không áp dụng ngược cho K-A và không thay đổi việc K-B chưa giao vào cuối ngày D.

### 7.3. Sản phẩm đầu ra: bản trạng thái và dự báo theo mốc dữ liệu

| Mốc chốt dữ liệu đã chấp nhận | K-A | K-B | VD-620 và DH-620 | Cách hiển thị dự báo |
| --- | --- | --- | --- | --- |
| D 11:00 | Bên giữ gần nhất được xác nhận là G; đang chờ kết quả LG-A-01 | LG-B-01 thất bại, G còn giữ kiện; chưa có xác nhận về kho | Chưa đủ căn cứ kết luận có kiện đã giao | F-01 của K-A còn trong khoảng sử dụng; K-B cần cập nhật sau thất bại, không tiếp tục trình bày F-01 như bình thường |
| D 11:40 | Chưa biết POD của K-A | Kho H đã nhận lại K-B; chờ giao lại | Chưa có kết quả giao được chấp nhận của hai kiện | K-A có F-01 đến 12:00; K-B có F-02 ngày sau |
| D 13:20 | Đã giao lúc 10:10, tham chiếu EV-03/POD-A-01; thực thu 300.000 đồng | Kho H đang giữ được xác nhận, chờ LG-B-02 | Giao một phần; còn K-B mở | Ngừng hiển thị dự báo giao cho K-A; chỉ hiển thị F-02 của K-B, không biến dự báo riêng kiện thành dự báo hoàn tất cả đơn |
| D 16:10 | Kết quả hàng giữ nguyên; thực thu 300.000, nộp được xác nhận 290.000 | Chưa giao, chưa thu 500.000 đồng | Hàng vẫn giao một phần; có chênh tiền 10.000 ở phần K-A | Dự báo K-B không giải quyết chênh tiền; bên đối soát nhận việc xử lý riêng |
| D+1 10:00 | Đã giao, hồ sơ tiền K-A còn chênh 10.000 nếu chưa có chứng từ bổ sung | Đã giao lúc 09:45, thực thu 500.000; chưa có bằng chứng nộp khoản này trong dữ kiện | Hai phần hàng đã giao đủ; không gắn “mọi nghĩa vụ đã hoàn tất” | Ngừng F-02, hiển thị kết quả thực tế từ EV-09/POD-B-02; không tiếp tục hẹn giao cho kiện đã có POD |

Đến D 13:20, nếu tái dựng **tình trạng thực tế lúc D 11:00 theo dữ liệu biết đến 13:20**, có thể kết luận K-A đã giao từ 10:10. Tuy nhiên báo cáo “những gì đã biết lúc 11:00” vẫn chưa có kết luận đó. Hai báo cáo dùng hai câu hỏi khác nhau, không được trộn vào cùng một cột “trạng thái tại 11:00”.

Bảng tiền tại D 16:10 cũng cần diễn đạt đúng:

```text
COD được phân bổ:                 800.000 đồng
Đã thực thu có căn cứ:            300.000 đồng, từ K-A
Đã nộp được quỹ xác nhận:         290.000 đồng
Chênh phần đã thu so với đã nộp:   10.000 đồng, cần đối soát
COD của K-B chưa giao/chưa thu:   500.000 đồng, không gọi là thiếu nộp
```

Không lấy 800.000 trừ 290.000 rồi kết luận thiếu quỹ 510.000 đồng. Đến D+1 10:00, 500.000 đồng của K-B đã trở thành khoản thực thu, nhưng dữ kiện chưa cho biết có đến hạn nộp hay đã có chứng từ nộp; phải theo dõi nghĩa vụ đó theo quy trình riêng, không tự kết luận thất thoát.

### 7.4. Vì sao tách các lớp theo cách này?

1. **Tách hai mốc thời gian để giải thích hành động lúc thiếu dữ liệu:** người điều hành lúc 11:00 chưa có POD K-A; không được dùng dữ liệu biết sau để nói họ đã biết từ trước. Khi dữ liệu đến, vẫn ghi nhận đúng giờ giao 10:10 thay vì đổi giờ thực tế thành 13:05.
2. **Tách phạm vi kiện để tổng hợp kết quả hỗn hợp:** thành công của K-A không che thất bại và quá trình giao lại K-B. Số lần của LG-B-01 và LG-B-02 cũng không tăng theo số lần gửi EV-03.
3. **Tách trạng thái khỏi dự báo để không tạo thực hiện giả:** F-02 giúp điều phối ngày sau, nhưng chỉ EV-08 có xác nhận bàn giao mới chứng minh bắt đầu lần giao mới; chỉ EV-09 đủ căn cứ tạo kết quả giao K-B.
4. **Tách hàng khỏi tiền để giữ đúng đầu mối sai lệch:** thiếu nộp 10.000 thuộc khoản đã thu K-A; 500.000 chưa thu của K-B là nghĩa vụ tương lai có điều kiện ở ngày D. Một nhãn “đang giao” hoặc “đã giao” không thay phiếu đối chiếu tiền.

**Nhánh ngoại lệ độc lập:** giả sử sau D 13:20 bộ phận kiểm tra phát hiện POD-A-01 gắn nhầm K-A, có hồ sơ xác minh và quyết định rút chấp nhận EV-03. Không xóa âm thầm EV-03 rồi suy “K-A chưa từng được báo giao”. Giữ lịch sử thông báo, quyết định sửa sai và mở hồ sơ xác minh lại kết quả hàng/tiền đúng phạm vi. Dự báo liên quan cũng phải được đánh giá lại, không phục hồi F-01 đã hết hạn chỉ vì trạng thái giao bị rút. Đây là biến thể riêng, không cộng vào kết quả chính của bảng trên. Cách sửa dữ liệu khi dùng EPCIS phải theo cơ chế của chuẩn; quy trình hồ sơ minh họa không thay thế quy tắc `ErrorDeclaration` của EPCIS. [GS1 EPCIS Standard, phần Error Declaration](https://ref.gs1.org/standards/epcis/2.0.1/).

## 8. Quy tắc nghiệp vụ và tiêu chí nghiệm thu rút ra từ ví dụ

Các tiêu chí sau kiểm được bằng bộ dữ kiện cụ thể, không phụ thuộc tên trạng thái của phần mềm:

| Mã | Dữ kiện kích hoạt | Kết quả phải có | Điều phải chặn |
| --- | --- | --- | --- |
| AC-01 | EV-02 đã chấp nhận; F-01 được phát hành | Kiện đang do G giữ theo BG-02; dự báo ở vùng thông tin riêng | Biến giờ dự báo thành giờ đã giao |
| AC-02 | Báo cáo tại D 11:00 | K-A chưa có kết quả giao được chấp nhận; K-B có một lần thất bại | Dùng EV-03 nhận lúc 13:00 để thay báo cáo gốc |
| AC-03 | POD K-A và khoản thu đủ căn cứ lúc 13:05 | Ghi đã giao lúc 10:10, biết đến từ 13:05 | Đổi thời điểm sự việc thành giờ đồng bộ |
| AC-04 | Nhận hai bản gửi cùng EV-03 và nguồn, không xung đột nội dung | Một kết quả giao K-A, một khoản 300.000; có dấu vết gửi lặp | Tạo thêm LG-A-02 hoặc thu thêm 300.000 |
| AC-05 | EV-06 đến sau POD nhưng mô tả quét cửa ra đầu ca | Bổ sung lịch sử, giữ kết quả giao K-A | Cho bản tin nhận sau thắng kết quả hiện tại |
| AC-06 | Có EV-04 nhưng chưa có EV-05 | Lần giao K-B thất bại; bên giữ vẫn là G theo xác nhận gần nhất | Tự nhận K-B đã về kho vì “giao thất bại” |
| AC-07 | F-02 đã phát hành, chưa có EV-08 | K-B chờ giao lại, kho là bên giữ đã được xác nhận | Tạo lần giao thực tế mới chỉ từ kế hoạch/dự báo |
| AC-08 | K-A giao, K-B chưa giao | VD/DH giao một phần, nêu kiện còn mở | Đóng toàn bộ đơn/vận đơn từ một POD |
| AC-09 | EV-07 xác nhận nộp 290.000 | Chênh 10.000 của THU-A-01 có đầu mối xử lý | Gọi 500.000 chưa thu K-B là tiền thiếu nộp |
| AC-10 | EV-09 được chấp nhận | K-B chuyển kết quả giao, ngừng F-02; nghĩa vụ nộp tiền giữ riêng | Hiển thị dự báo giao tương lai cho K-B hoặc tự chốt tiền đã nộp đủ |

Nếu các nguồn đưa ra hai POD xung đột hoặc cùng mã sự kiện nhưng nội dung khoản thu khác nhau, AC-04 không còn là trường hợp gửi lặp bình thường. Phải giữ cả dấu vết tiếp nhận, chặn tác dụng kép và mở xác minh xung đột; không chọn bản mới hơn theo giờ nhận, cũng không xóa bản bất tiện.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Đặt “dự kiến giao” cùng danh sách trạng thái như “đã nhận kho”, “đã giao”, không gắn loại thông tin | Điều hành có thể dùng kế hoạch làm bằng chứng hoàn tất | Tách trường trạng thái, sự kiện nguồn và dự báo; ghi đối tượng/mục tiêu của từng trường |
| Chọn bản tin nhận gần nhất làm trạng thái hiện tại | Quét cửa ra đến muộn kéo kiện đã giao về đầu tuyến | Đặt vào lịch sử theo quan hệ nghiệp vụ; kiểm loại sự việc, thời điểm và bằng chứng |
| Gọi mọi bản quét thành một sự kiện bàn giao đã chấp nhận | Che thiếu kiện, đổi sai bên chịu trách nhiệm giữ hàng | Giữ ý nghĩa “đọc mã” và chỉ nhận giữ khi đạt điều kiện xác nhận |
| Xóa mọi dòng trùng nhãn “giao thất bại” trong ngày | Hai lần thực hiện thật bị đếm thành một; quyết định hết lượt sai | Dùng định danh sự kiện/lần giao/phạm vi để phân biệt lặp truyền với thực hiện mới |
| Dùng POD một kiện cập nhật cả vận đơn hoặc cả đơn | Kiện còn lại biến mất khỏi danh sách phải xử lý | Lưu phạm vi POD, tổng hợp từng kiện/dòng hàng theo quy tắc rõ |
| Giữ dự báo giao đã hết hạn hoặc tiếp tục hiển thị sau khi có POD hợp lệ | Khách được hẹn lại cho kiện đã nhận, điều phối phân công thừa | Định nghĩa điều kiện hết hiệu lực/thay thế và thời điểm đánh giá lại |
| Sửa giờ giao bằng giờ máy chủ nhận dữ liệu | Đánh giá đúng hạn sai, lịch sử không khớp chứng từ | Giữ thời điểm sự việc cùng nguồn/múi giờ; lưu riêng tiếp nhận/chấp nhận |
| Gọi “đã giao” là đã thu và nộp đủ mọi khoản | Thiếu nộp không còn người theo dõi; khoản chưa thu bị ghi thất thoát | Liên kết nhưng tách kết quả hàng, khoản thu và bảng kê quỹ; kiểm từng nghĩa vụ |

Không cần tạo nhiều nhãn trạng thái chỉ để biểu diễn mọi chất lượng dữ liệu. Có thể một kiện vẫn “chờ kết quả giao” nhưng có cờ “POD chờ xác minh”, một chủ thể nhận xử lý và mốc dự kiến phản hồi. Điều quan trọng là người vận hành không phải đoán đâu là kết luận chắc chắn và đâu là thông tin còn thiếu.

## Bài thực hành

Các bài dưới đây độc lập, không cộng số tiền, mã hoặc kết quả vào ví dụ DH-620.

1. **Bản tin nhận sau nhưng sự việc xảy ra trước**

Kiện `K-X`, COD 200.000 đồng, có BG-X xác nhận nhân viên nhận giữ lúc 08:00. Kết quả giao/POD-X và khoản thu đủ căn cứ xảy ra 09:20, được hệ thống chấp nhận 09:25. Lúc 10:00 nhận một bản quét “rời cửa kho” xảy ra 08:03; lúc 10:02 nhận lại nguyên bản POD-X với cùng mã sự kiện/nguồn. Dự báo giao 09:00–11:00 được phát hành lúc 08:05.

Yêu cầu: lập kết luận về kết quả hàng, số lần giao được chứng minh, thực thu và cách xử lý dự báo tại 10:10; nêu vai trò của hai bản tin đến sau.

<details>
<summary>Gợi ý đối chiếu Bài 1</summary>

1. **Bài 1:** K-X đã giao lúc 09:20 theo dữ liệu chấp nhận 09:25; có một kết quả của lần giao đã được chứng minh và một khoản thực thu 200.000 đồng. Bản quét cửa ra bổ sung lịch sử, không hạ trạng thái; bản POD gửi lại không tạo lần giao hoặc khoản thu khác. Ngừng dự báo giao tương lai cho K-X sau khi có POD hợp lệ. Chưa có chứng từ nộp tiền trong đề nên không kết luận quỹ đã nhận 200.000 đồng.

</details>

2. **Hai báo cáo cùng nói về một mốc giờ**

Kiện `K-Y` được nhân viên nhận giữ lúc 08:00. Giao thành công với POD hợp lệ xảy ra 10:40, nhưng thiết bị mất mạng; hệ thống nhận POD lúc 12:00 và chấp nhận lúc 12:10. Tại 11:00, hệ thống chỉ có xác nhận nhận giữ 08:00 và một dự báo phát hành 08:10 về khung giao 10:00–12:00. Đến 12:20, dự báo không có giá trị hiện hành vì đã có kết quả giao.

Yêu cầu: viết hai dòng báo cáo: (a) những gì hệ thống đã biết đến 11:00; (b) tái dựng kết quả lúc 11:00 bằng dữ liệu biết đến 12:20. Nêu vì sao không đổi giờ giao thành 12:10.

<details>
<summary>Gợi ý đối chiếu Bài 2</summary>

2. **Bài 2:** (a) Theo dữ liệu biết đến 11:00, bên giữ gần nhất được xác nhận là nhân viên; đang chờ kết quả giao, có dự báo 10:00–12:00. (b) Theo dữ liệu biết đến 12:20, K-Y đã giao từ 10:40, tức trước 11:00, căn cứ POD được chấp nhận sau. Bản (b) phải ghi mốc dữ liệu/hiệu chỉnh, không thay âm thầm nội dung (a). Giờ 12:10 là lúc chấp nhận chứng cứ chứ không phải lúc người nhận nhận kiện.

</details>

3. **Dự báo vận đơn không che phần hàng và tiền còn mở**

Đơn `DH-Z` chỉ có `K-Z1` COD 250.000 đồng và `K-Z2` COD 450.000 đồng trong `VD-Z`. Được giao theo kiện. Tại D 16:00, K-Z1 có POD và thực thu 250.000; quỹ xác nhận nộp 240.000. K-Z2 có một lần giao thất bại, kho đã xác nhận nhận lại; chưa thu tiền. Điều phối phát hành F-Z lúc D 15:00 cho **riêng K-Z2**, dự kiến giao D+1 09:00–10:00 với điều kiện có bàn giao ca sáng. Chưa có xác nhận bàn giao ca sáng trong dữ kiện.

Yêu cầu: lập bảng bốn dòng cho hai kiện, vận đơn và đơn hàng; nêu dự báo được hiển thị và chênh tiền nào cần xử lý. Đề xuất ba tiêu chí nghiệm thu ngăn kết luận sai khi F-Z được phát hành.

<details>
<summary>Gợi ý đối chiếu Bài 3</summary>

3. **Bài 3:** Bảng kết quả và các tiêu chí nghiệm thu:

| Phạm vi | Kết quả tại D 16:00 |
| --- | --- |
| K-Z1 | Đã giao; thực thu 250.000, nộp xác nhận 240.000, chênh cần xử lý 10.000 |
| K-Z2 | Kho giữ theo xác nhận, chờ giao lại; chưa thu 450.000; có F-Z theo điều kiện |
| VD-Z | Giao một phần; chỉ phần còn lại K-Z2 có dự báo giao tương lai |
| DH-Z | Phần hàng K-Z1 đã giao, K-Z2 còn mở; chưa thể đóng mọi nghĩa vụ tiền |

Không gọi 450.000 chưa thu là thiếu nộp; không tính 700.000 trừ 240.000 để báo thiếu quỹ 460.000. Ba tiêu chí có thể là: phát hành F-Z không đổi K-Z2 sang đã nhận phân công/giao thành công; chỉ K-Z2 nhận khoảng dự báo, không ghi cả VD-Z đã có giờ hoàn tất thực tế; khi chưa đủ bàn giao ca sáng hoặc điều kiện dự báo không đạt, có bước đánh giá lại thay vì tiếp tục hiển thị dự báo như chắc chắn. Chênh 10.000 phải có đầu mối đối soát, độc lập với lịch giao K-Z2.

</details>


4. **Rút chấp nhận một POD mà không viết lại lịch sử**

Kiện **K-Q**, COD phân bổ 180.000 đồng, có xác nhận nhân viên M nhận giữ lúc 08:00. Hồ sơ **EV-Q1** báo giao lúc 09:50, liên kết **POD-Q1** và khoản thu **THU-Q1** 180.000 đồng; cả hai kết luận được chấp nhận lúc 10:05. Dự báo **F-Q** phát hành 08:10, khung 09:00–10:00, hết hiệu lực khi có kết quả giao hoặc đến 10:00, tùy mốc nào trước.

Lúc 10:20, kiểm tra xác minh POD-Q1 thuộc kiện khác; người có thẩm quyền rút chấp nhận kết quả giao EV-Q1 và mở hồ sơ **HS-Q1**. Lúc 10:25, biên bản **BG-Q2** được chấp nhận, xác nhận K-Q vẫn do M giữ. Chưa xác minh THU-Q1 là tiền của kiện nào và chưa có chứng từ quỹ nhận tiền. Đến 10:30 chưa có dữ kiện đủ để phát hành dự báo mới. Quy trình giả định giữ dấu vết cũ, không cho suy ngược trạng thái tiền chỉ từ việc rút kết quả giao.

Yêu cầu: lập bảng so sánh báo cáo gốc tại 10:10 với kết luận theo dữ liệu chốt 10:30, gồm kết quả hàng, bên giữ được xác nhận, hiệu lực POD, dự báo và COD. Nêu ba tiêu chí nghiệm thu cho sửa sai và chủ thể xử lý phần còn mở; không cộng tình huống này vào DH-620.

<details>
<summary>Gợi ý đối chiếu Bài 4</summary>

4. **Bài 4:** Cần giữ hai mốc biết dữ liệu và không diễn giải quyết định rút kết quả hàng như bằng chứng tiền tự biến mất.

| Khía cạnh | Báo cáo gốc theo dữ liệu chốt 10:10 | Kết luận theo dữ liệu chốt 10:30 |
| --- | --- | --- |
| Kết quả hàng | Đã giao lúc 09:50 theo EV-Q1 được chấp nhận 10:05 | Kết quả giao cũ bị rút chấp nhận theo HS-Q1; chưa có kết quả giao hợp lệ khác |
| Bên giữ | Báo cáo khi đó dựa trên kết luận giao/POD đã chấp nhận | M đang giữ K-Q theo BG-Q2 được chấp nhận 10:25 |
| POD | POD-Q1 từng được dùng làm căn cứ | POD-Q1 không được dùng xác nhận K-Q; giữ liên kết với quyết định sửa sai, không xóa dấu vết |
| Dự báo | F-Q đã ngừng hiệu lực; không hiện như hẹn tương lai | Không phục hồi F-Q đã hết hạn; hiển thị chưa có dự báo đủ căn cứ và giao điều phối đánh giá lại |
| COD | THU-Q1 từng được ghi nhận 180.000; chưa có căn cứ quỹ đã nhận | THU-Q1 chờ xác minh phạm vi; chưa kết luận K-Q thực thu 180.000, thực thu 0 hay thiếu nộp 180.000 |

Ba tiêu chí nghiệm thu: (a) bản báo cáo 10:10 được giữ nguyên kèm mốc dữ liệu, bản hiệu chỉnh liên kết EV-Q1/HS-Q1 thay vì sửa âm thầm; (b) chỉ kết quả của đúng K-Q bị điều chỉnh, không tạo lần giao mới hoặc xóa lịch sử tiếp nhận; (c) dự báo đã hết hạn không được tự khôi phục và khoản thu không được tự hoàn/xóa theo POD. Bộ phận kiểm bằng chứng xử lý HS-Q1; điều phối cùng M xác minh khả năng giao tiếp; bộ phận đối soát và bên khai khoản thu xác minh THU-Q1. Vì các bằng chứng hàng và tiền có phạm vi khác nhau, từng phần phải được giải quyết bằng căn cứ tương ứng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao bản quét “rời kho” nhận sau POD hợp lệ có thể chỉ bổ sung lịch sử mà không đổi trạng thái hiện tại?
2. Một hoạt động “phát hành dự báo giao” đã xảy ra có chứng minh nội dung dự báo đã thành hiện thực không?
3. Hai báo cáo cùng ghi “trạng thái lúc 11:00” cần công bố thêm những mốc nào để người đọc không hiểu nhầm?
4. Với một vận đơn có hai kiện, POD của một kiện cho phép tổng hợp đến đâu? Khi nào chưa được gọi đơn hàng hoàn tất?
5. Cần phân biệt những dấu hiệu nào trước khi kết luận hai dòng “giao thất bại” là bản gửi lặp?
6. Khi dự báo hết hạn mà chưa có POD, vì sao không được tự ghi giao thất bại hoặc tự kéo dài khoảng hẹn bằng khoảng cũ?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Bản quét mô tả một thao tác xảy ra trước và có phạm vi bằng chứng hẹp hơn kết quả giao đã được xác minh. Cần kiểm định danh, quan hệ nghiệp vụ và thời điểm; thứ tự máy chủ nhận không phải quy tắc “bản cuối thắng”, nên bản quét không tự phủ định POD.
2. Không. Việc phát hành là sự kiện của bộ phận điều hành, còn việc khách sẽ nhận kiện vẫn là ước lượng có điều kiện. Phải có bằng chứng thực hiện riêng để ghi nhận bàn giao hoặc kết quả giao.
3. Cần nêu thời điểm sự việc muốn tái dựng và mốc dữ liệu đã được chấp nhận dùng cho báo cáo; khi có hiệu chỉnh, nêu thời điểm phát hành/lý do và liên kết bản gốc. Báo cáo biết đến 11:00 khác báo cáo tái dựng lúc 11:00 bằng POD biết sau.
4. Chỉ xác nhận kết quả của kiện và chi tiết lần giao mà POD bao phủ; vận đơn có thể được ghi giao một phần. Đơn còn phần hàng chưa đóng kiện, vận đơn khác hoặc kết quả chưa có căn cứ thì chưa hoàn tất toàn bộ phần hàng, càng không suy mọi nghĩa vụ tiền đã xong.
5. Đối chiếu mã sự kiện trong phạm vi nguồn, mã lần giao, phạm vi kiện, thời điểm sự việc, nội dung và bằng chứng. Cùng nhãn kết quả không đủ: hai lần đến địa chỉ thật phải được giữ riêng; cùng mã nhưng nội dung xung đột cũng không phải gửi lặp bình thường.
6. Hết hạn chỉ cho biết dự báo cũ không còn phù hợp, chưa chứng minh khách từ chối hoặc nhân viên đã thực hiện một lần giao. Điều phối phải kiểm điều kiện và dữ liệu mới, rồi phát hành dự báo đủ căn cứ hoặc thể hiện đang chờ cập nhật; kéo dài tự động sẽ tạo độ chắc chắn giả.

</details>

## Checklist nghiệm thu

- [ ] Mỗi thông tin trên màn hình được nhận diện là sự việc được báo, kết luận, dự báo hay chỉ dẫn; không trộn nghĩa thời gian.
- [ ] Mã kiện, vận đơn và lần giao được đối chiếu đúng phạm vi trước khi áp dụng POD hoặc một bản quét.
- [ ] Thời điểm xảy ra, tiếp nhận và chấp nhận nghiệp vụ có ý nghĩa riêng cùng múi giờ; không sửa giờ giao thành giờ đồng bộ.
- [ ] Trạng thái hiện tại có căn cứ và mốc dữ liệu, nêu rõ kết quả còn chờ xác minh và bên cần xử lý.
- [ ] Bản gửi lặp không làm tăng lần giao, POD, lượng đã giao hoặc khoản thu; bản xung đột được giữ để xác minh.
- [ ] Quét đến muộn chỉ tác động đúng quan hệ lịch sử; không làm lùi kết quả giao hợp lệ theo thứ tự nhận.
- [ ] POD một kiện không tự đóng các kiện còn lại, toàn vận đơn hoặc phần hàng khác của đơn.
- [ ] Dự báo ghi mục tiêu, phạm vi, cơ sở, điều kiện và thời điểm hết hiệu lực; có cách ngừng hoặc đánh giá lại khi dữ kiện thay đổi.
- [ ] Báo cáo gốc và bản hiệu chỉnh truy được mốc dữ liệu, quyết định sửa sai và bằng chứng; không âm thầm viết lại kết luận đã phát hành.
- [ ] Thực thu, nộp quỹ được xác nhận và COD chưa thu được tách riêng; mỗi chênh lệch có đầu mối mà không tự suy thất thoát.

## 9. Ghi nhớ khi thiết kế màn hình và báo cáo

Một màn hình điều hành tốt cho phép đọc ba phần tách biệt: **đã có sự việc và bằng chứng nào**, **kết luận hiện tại theo mốc dữ liệu nào**, **dự kiến điều gì tiếp theo với điều kiện nào**. Với từng kiện, cần truy được căn cứ nhận giữ, lần giao và POD; tổng hợp lên vận đơn/đơn chỉ khi biết đủ phạm vi phần hàng.

Khi có bản tin mới, đừng hỏi ngay “ghi trạng thái nào?”. Hãy hỏi trước: bản tin mô tả sự việc, dự báo hay một chỉ dẫn; thuộc đối tượng nào; đã được xác minh đến mức nào; có trùng hoặc xung đột không; nó thay đổi lịch sử, kết luận hiện hành, dự báo hay nhiều lớp cùng lúc. Cách đặt câu hỏi này giúp xử lý đúng giao một phần, mất mạng, quét muộn và lệch COD mà không sửa lịch sử để làm màn hình trông khớp.

## Tài liệu tham khảo

- [GS1 EPCIS Standard](https://ref.gs1.org/standards/epcis/2.0.1/): tra cứu khung dữ liệu sự kiện, ý nghĩa các mốc thời gian và cơ chế Error Declaration; các mã/trạng thái cùng phiếu minh họa trong bài không phải schema EPCIS.
- [GS1 Core Business Vocabulary Standard](https://ref.gs1.org/standards/cbv/2.0.0/): đối chiếu từ vựng hoạt động nghiệp vụ và điều kiện đối tượng khi thống nhất ý nghĩa sự kiện giữa các bên; không lấy tên bước làm bằng chứng mặc định về trách nhiệm hay thu tiền.
- [UNECE UN/CEFACT eCMR MMT D23B: Transport Event](https://service.unece.org/trade/uncefact/publication/Transport-Logistics/eCMR/HTML/04224.htm): tra cứu cách tách mốc ước tính, thực tế và theo lịch trong mô hình sự kiện vận tải; bài học tự xây dựng chính sách chấp nhận, dự báo và nghiệm thu của tình huống.
