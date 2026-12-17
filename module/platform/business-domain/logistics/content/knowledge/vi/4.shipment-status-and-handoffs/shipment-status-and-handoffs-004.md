# Nhật ký quét mã gắn với địa điểm, thời điểm, thiết bị và người thao tác

> **Trọng tâm bài học:** Nối từng bản quét với đúng kiện, công đoạn, địa điểm, thời điểm, thiết bị và người thực hiện để giải thích kết quả vận hành. **Nguyên tắc cốt lõi:** Dữ liệu được lưu chưa có nghĩa đã nhận giữ, đã giao hay đã đối soát tiền; chỉ áp dụng kết quả trong phạm vi có bằng chứng và giữ được dấu vết nguồn khi sửa sai.

## Mục tiêu học tập

- Phân biệt quan sát đọc mã, xác nhận nghiệp vụ và quyết định có hiệu lực đối với từng kiện.
- Lập phiếu nhật ký có nguồn địa điểm, các mốc thời gian và quan hệ thiết bị–người theo đúng ca thực hiện.
- Phân loại bản gửi lại, xung đột cùng khóa và trùng hiệu lực khác khóa để không tăng giả lần giao hoặc khoản thu.
- Kiểm chứng dữ liệu ngoại tuyến và bản tin đến muộn bằng nhiệm vụ, POD, bằng chứng nhận giữ và bảng kê COD.
- Thiết kế kết quả tra soát cùng tiêu chí nghiệm thu bảo toàn lịch sử, mốc báo cáo và quyền xem phù hợp.

Một dòng “đã quét” chỉ cho biết đã có một lần thu nhận dữ liệu. Muốn dùng dòng đó để điều hành logistics, phải trả lời thêm: đã quét **đối tượng nào**, ở **công đoạn và điểm nào**, **khi nào sự việc xảy ra**, bằng **thiết bị nào**, do **ai thực hiện**, và bằng chứng nào cho phép suy ra **kết quả nghiệp vụ**. Không có những ranh giới này, nhật ký rất dễ biến một lần đọc nhãn thành một lần nhận hàng, một bản tin gửi lại thành một lần giao, hoặc một POD thành xác nhận đã đối soát COD.

Bài học tập trung vào yêu cầu nghiệp vụ của nhật ký quét trong kho và giao nhận. Các tên trường, mã, thời điểm và chính sách minh họa dưới đây thuộc một dịch vụ giả định để học tập; chúng không phải schema tích hợp bắt buộc hay điều kiện chung của một doanh nghiệp vận chuyển. Chuẩn GS1 ở cuối bài được dùng để tham khảo cách mô tả sự kiện và vị trí, không dùng để suy ra các quy tắc COD hay quyền của nhân viên trong tình huống.

## 1. Nhật ký phải mô tả sự việc, không chỉ lưu chuỗi mã

### Một thao tác có thể tạo nhiều loại dữ liệu

Người nhận kho dùng máy cầm tay đọc mã `K-A`. Hoạt động đó có thể tạo ra:

- Một **quan sát đọc nhãn**: thiết bị giải mã được chuỗi `K-A`.
- Một **yêu cầu nghiệp vụ**: nhân viên đề nghị nhận `K-A` vào kho theo bảng kê `BG-01`.
- Một **kết quả kiểm tra**: nhãn thuộc đúng kiện, đúng chặng, người thực hiện có quyền, kiện có hoặc không có bất thường.
- Một **xác nhận tiếp nhận**: bên nhận chấp nhận giữ kiện trong phạm vi quy tắc bàn giao.
- Một **quyết định cập nhật**: hệ thống áp dụng kết quả để đổi bên giữ hoặc trạng thái được phép.

Không nên gộp cả năm thành một giá trị “scan thành công”. Thiết bị đọc đúng mã nhưng kiện ngoài bảng kê vẫn cần xử lý; bản tin hợp lệ về định dạng nhưng người dùng không có quyền nhận chặng vẫn chưa phải xác nhận nhận hàng. Một bên đã quét xuất cũng chưa chứng minh bên kia đã chấp nhận nhận.

### Xác định đúng đơn vị đang được quét

| Đối tượng | Nhật ký có thể ghi điều gì? | Không được suy ra chỉ từ việc đọc mã |
|---|---|---|
| Đơn hàng | Tra cứu yêu cầu thương mại, tìm danh sách phần hàng phải thực hiện | Toàn bộ phần hàng đã được đóng, bàn giao hoặc giao thành công |
| Kiện hàng | Quan sát hoặc xác nhận thao tác đối với một đơn vị vật lý xác định | Các kiện khác cùng vận đơn đã trải qua thao tác tương tự |
| Vận đơn | Tra cứu phạm vi dịch vụ, lựa chọn bảng kê hoặc nhóm kiện | Một vật thể duy nhất đã được kiểm đếm thay cho toàn bộ nhóm |
| Lần giao | Liên kết nhiệm vụ thực hiện, người giao, kết quả từng kiện và POD | Mỗi lượt quét hoặc mỗi lần gửi lại là một lần giao mới |

Nếu công đoạn cho phép quét mã vận đơn để chọn toàn bộ kiện, nhật ký cần ghi **tập kiện được chọn, tập kiện thực tế được kiểm và mức bằng chứng**. Khi chỉ kiểm niêm phong của bao chứa, phải giữ rõ “nhận theo niêm phong” thay vì báo đã mở kiểm từng kiện con. Tên mã trên màn hình không được làm mất mức kiểm nhận thực tế.

Một lịch sử tốt cho phép đi từ dòng quét đến đúng kiện, lần giao, chứng từ và bên giữ; đồng thời phân biệt được dữ kiện gốc với kết luận được tạo sau khi kiểm tra. Nó không nhất thiết phải công khai toàn bộ lịch sử kỹ thuật cho mọi người dùng.

## 2. Hợp đồng dữ liệu của một bản ghi quét

Người phân tích cần chốt ý nghĩa, nguồn cấp, điều kiện bắt buộc và cách xử lý thiếu của từng nhóm dữ liệu. Chỉ đặt tên trường mà chưa thống nhất thời điểm nó được xác lập thì chưa đủ.

### Những nhóm thông tin cần liên kết

| Nhóm | Ví dụ dữ liệu nghiệp vụ | Câu hỏi phải giải quyết |
|---|---|---|
| Danh tính sự kiện | Bên phát `NET-A`, mã sự kiện `EV-105`, loại thao tác | Một sự việc hay một bản gửi lại? Mã có duy nhất trong phạm vi nào? |
| Đối tượng | Mã gốc đã đọc, loại mã, mã kiện nội bộ, vận đơn liên quan | Đã phân giải được đúng một đích chưa? Mã có bị thay nhãn không? |
| Nhiệm vụ | Bảng kê `BG-01`, chặng `C-02`, lần giao `LG-01` | Sự việc được thực hiện trong nhiệm vụ nào và với phần hàng nào? |
| Địa điểm | Điểm thao tác `HUB-01/CUA-02`, cơ sở nghiệp vụ, nơi giữ sau sự việc | Đọc tại cửa nào? Kiện được chấp nhận lưu ở đâu sau thao tác? |
| Thời gian | Thời điểm sự việc, thời điểm thiết bị ghi, thời điểm máy chủ nhận | Sự việc xảy ra trước hay sau, hay chỉ bản tin tới trước/tới sau? |
| Nguồn thu nhận | Mã thiết bị, ứng dụng, phiên cài đặt hoặc đầu nối đối tác | Thiết bị nào gửi? Có bị thay hoặc cấp lại mã trong kỳ không? |
| Người và tổ chức | Người thao tác, tổ chức, vai trò, phiên đăng nhập, người xác nhận | Ai thực hiện, ai chấp thuận, quyền nào còn hiệu lực tại lúc đó? |
| Kết quả và bằng chứng | Số kiện được nhận, lý do từ chối, POD, biên bản sai lệch | Sự kiện chứng minh điều gì và phần nào vẫn chưa được xác minh? |
| Xử lý | Đã tiếp nhận dữ liệu, chờ đối chiếu, được áp dụng, không áp dụng, cần sửa | Dòng đã được lưu hay đã làm thay đổi kết quả vận hành? |
| Dấu vết sửa đổi | Sự kiện gốc, yêu cầu sửa, người duyệt, căn cứ, kết quả trước/sau | Ai sửa kết luận, vì sao sửa và những báo cáo nào bị ảnh hưởng? |

Không phải mọi trường đều do người quét nhập tay. Chẳng hạn, thời điểm máy chủ nhận phải do bên nhận dữ liệu xác lập; điểm làm việc có thể lấy từ cấu hình của trạm đã được kiểm soát; danh sách kiện có thể được chọn từ nhiệm vụ hợp lệ. Mỗi giá trị tự động vẫn cần nguồn gốc và cách phản ánh khi nguồn đó không còn đáng tin.

### Tách mã sự kiện với mã lần truyền

Một thiết bị mất mạng có thể lưu sự kiện `EV-105`, gửi thất bại, rồi thử gửi ba lần. Dịch vụ giả định của bài sử dụng:

- `source + eventId` để nhận diện sự kiện trong phạm vi bên phát.
- `transmissionId` để theo dõi mỗi lần truyền khi có nhu cầu tra soát.
- `deliveryAttemptId` để nhận diện lần thực hiện giao.
- `podId` hoặc `collectionId` để nhận diện bằng chứng giao hoặc khoản thu liên quan.

Một sự kiện có thể có nhiều lần truyền; một lần giao có thể chứa nhiều sự kiện; một bản ghi POD có thể tham chiếu nhiều kiện nếu chính sách và bằng chứng nêu rõ phạm vi. Những quan hệ này không được suy bằng cách đếm dòng nhật ký.

Hai gói có cùng khóa sự kiện và cùng nội dung nghiệp vụ được coi là gửi lại trong tình huống minh họa. Cùng khóa nhưng nội dung thay đổi, như số tiền từ 400.000 thành 300.000 đồng, là **xung đột**, không được chấp nhận im lặng theo quy tắc “gói đến sau thắng”. Ngược lại, hai mã sự kiện khác nhau vẫn có thể mô tả trùng một POD hoặc một khoản thu; đây là kiểm tra trùng hiệu lực nghiệp vụ, không chỉ kiểm mã bản tin.

## 3. Địa điểm: nơi đọc mã khác nơi hàng được xác nhận đang giữ

### Mô tả đủ cấp nhưng không tạo độ chính xác giả

Một cây địa điểm có thể gồm mạng, cơ sở, khu vực và điểm thao tác. Ví dụ: `MANG-A / HUB-01 / KHU-NHAN / CUA-02`. Cấp được yêu cầu phụ thuộc công đoạn:

- Nhận chuyến tại kho có thể cần cửa nhận và bảng kê chặng.
- Chia chọn có thể cần vị trí băng chuyền hoặc cửa ra theo cấu hình đã chấp thuận.
- Giao tận nơi cần gắn điểm giao với nhiệm vụ và bằng chứng thực tế; tọa độ chỉ là một nguồn đối chiếu.
- Nộp COD cần điểm nhận tiền, người giao/nộp và người xác nhận, không dùng vị trí giao kiện thay cho nơi nhận tiền.

Trong mô hình sự kiện GS1, `readPoint` và `bizLocation` là hai khái niệm khác nhau: điểm sự kiện được quan sát và vị trí nghiệp vụ gắn với đối tượng sau sự kiện. Cách phân biệt này hữu ích khi thiết kế trường nội bộ, nhưng không có nghĩa mọi bản quét đều phải tạo một vị trí giữ mới. [GS1: ObjectEvent](https://ref.gs1.org/epcis/ObjectEvent)

Trong bài, `điểm thao tác` là nơi nhân viên thực hiện hành động, còn `nơi giữ được xác nhận sau thao tác` chỉ được thiết lập khi quy tắc nhận giữ cho phép. Quét tại cửa ra để kiểm danh sách không tự chuyển kiện sang kho đích. Quét nhãn tại bàn tra soát cũng không chứng minh kiện đã nằm tại bàn đó nếu người thao tác đang nhập một ảnh nhãn từ xa.

### Dữ liệu vị trí cần có nguồn và giới hạn sử dụng

| Nguồn vị trí | Có ích cho việc gì? | Kiểm soát cần chốt |
|---|---|---|
| Trạm đọc cố định | Xác định điểm nhận hoặc cửa ra đã cấu hình | Lịch sử gán trạm–điểm; cách xử lý trạm chuyển chỗ |
| Người dùng chọn kho/khu | Đặt bối cảnh thao tác trên máy di động | Chỉ chọn trong phạm vi công việc; hiển thị rõ để tránh giữ cấu hình ca trước |
| Tọa độ thiết bị | Hỗ trợ đối chiếu nơi thực hiện | Nguồn đo, độ chính xác, thời điểm đo, trường hợp không lấy được |
| Nhiệm vụ giao | Cung cấp địa chỉ dự kiến | Không coi điểm dự kiến là vị trí thực tế đã được chứng minh |
| Đối tác truyền đến | Nối lịch sử xuyên mạng | Bảng ánh xạ mã điểm, hiệu lực và mức chi tiết của đối tác |

Khoảng cách lớn giữa hai sự kiện trong thời gian ngắn có thể là tín hiệu cần kiểm tra. Nó có thể do sai đồng hồ, sai ánh xạ điểm, đồng bộ muộn hoặc một bản ghi sai, không tự chứng minh hành vi gian lận. Địa điểm “không xác định” có đầu mối xử lý còn trung thực hơn một vị trí được điền mặc định nhưng sai.

## 4. Thời điểm: giữ được sự việc và thời điểm hệ thống biết sự việc

### Không dùng một cột giờ cho mọi mục đích

| Mốc | Ý nghĩa trong mô hình của bài | Không thay thế được |
|---|---|---|
| Thời điểm sự việc | Khi công đoạn thực tế được thực hiện theo bằng chứng | Thời điểm máy chủ nhận dữ liệu |
| Thời điểm thiết bị ghi | Khi ứng dụng ghi nhận vào nhật ký trên thiết bị | Sự thật tuyệt đối nếu đồng hồ thiết bị sai hoặc nhập bổ sung |
| Thời điểm máy chủ nhận | Khi bên nhận nhận được bản tin | Thời điểm giao kiện ngoài thực tế |
| Thời điểm ra quyết định xử lý | Khi sự kiện được áp dụng hoặc đưa vào ngoại lệ | Thời điểm sự việc gốc |
| Thời điểm sửa/xác minh | Khi có căn cứ mới và kết luận được điều chỉnh | Lịch sử kết luận trước đó |

Thời điểm cần đủ ngày, giờ và múi giờ hoặc độ lệch được thống nhất. “15:30” không đủ cho dữ liệu đi qua nhiều ngày, nhiều vùng hoặc báo cáo qua đêm. Ví dụ trong bài dùng cùng ngày học tập `D` và cùng múi giờ `UTC+07:00`; không suy ra lịch làm việc hay cam kết thời gian của một hãng thực tế.

Tài liệu GS1 phân biệt thời điểm sự kiện với thời điểm bản ghi được lưu ở kho sự kiện. Khi đưa ý tưởng đó vào quy trình nội bộ, phải ghi rõ `receivedAt` là lúc cổng nhận dữ liệu nhận gói hay là lúc kho lưu sự kiện; không gắn hai ý nghĩa cho cùng tên. [GS1: EPCIS and CBV Implementation Guideline](https://ref.gs1.org/guidelines/epcis-cbv/)

### Đồng bộ muộn không phải lý do được phép viết lại quá khứ

Nếu POD cho `K-A` có sự việc đã được xác minh lúc 15:00 nhưng gửi lên 17:00, có thể cần bổ sung lịch sử và cập nhật đánh giá sau 17:00. Báo cáo “theo dữ liệu hệ thống biết tại 16:00” và báo cáo “sự việc đã xác minh sau cùng” có thể khác nhau. Cả hai cần nhãn rõ, không sửa đè để làm như hệ thống đã biết POD từ trước.

Một sự kiện cấp phát lúc 14:20 tới sau POD không được kéo kiện về “đang giao” chỉ vì nhận sau. Tuy nhiên, cũng không được bỏ qua mọi sự kiện muộn: bản tin có thể phát hiện một bàn giao sai, một nhãn gắn nhầm hoặc kết quả giao cần được xác minh lại. Quy tắc phải xét quan hệ nhiệm vụ, phạm vi kiện, căn cứ và hiệu lực, không chỉ sắp xếp theo đồng hồ.

Khi đồng hồ thiết bị có nghi vấn, giữ nguyên giờ nguồn, ghi cảnh báo và mở xác minh. Nếu có giờ được hiệu chỉnh, lưu giá trị hiệu chỉnh, người/căn cứ và quan hệ với giá trị gốc. Không cộng hoặc trừ một khoảng thời gian tùy ý vào mọi bản tin để làm hành trình “đẹp hơn”.

## 5. Thiết bị và người thao tác: hai danh tính cần tách biệt

### Mã máy không chứng minh ai đang cầm máy

Máy `D-07` có thể dùng qua nhiều ca; tài khoản `U-11` có thể hoạt động trên máy thay thế. Nhật ký cần phân biệt:

1. **Thiết bị hoặc đầu nối phát dữ liệu:** máy cầm tay, cổng đọc, ứng dụng giao hàng, đầu nối đối tác.
2. **Người thao tác được ghi nhận:** tài khoản, tổ chức và phiên làm việc tại thời điểm hành động.
3. **Người thực hiện vật lý nếu khác người nhập:** trường hợp nhập thay có lý do và căn cứ được cho phép.
4. **Người xác nhận hoặc phê duyệt:** người có quyền chấp nhận bàn giao, xác minh POD, xử lý chênh lệch.

Không dùng tài khoản chung để thay cả tổ giao nhận rồi kết luận từng người đã nhận giữ. Nếu quy trình cho phép nhập thay, phải biểu diễn rõ “người nhập dữ liệu” khác “người được xác nhận đã thực hiện”, kèm nguồn chứng từ; không sửa `operatorId` để trông giống như người thực hiện đã trực tiếp đăng nhập.

### Kiểm tra theo hiệu lực lúc thao tác, không theo trạng thái hiện tại

Lịch cấp thiết bị và phân công người dùng cần trả lời: tại thời điểm sự việc, thiết bị thuộc đơn vị nào, phiên nào đang hoạt động, người đó có quyền với công đoạn/kiện/chặng hay không? Việc `D-07` được giao cho `U-12` lúc 12:00 không làm sự kiện hợp lệ của `U-11` lúc 08:00 trở thành sai. Ngược lại, một sự kiện tự khai xảy ra lúc 14:00 dưới phiên của `U-11` đã kết thúc cần được kiểm tra, dù máy từng thuộc người đó vào buổi sáng.

Thiết bị mất mạng tạo ra vấn đề riêng: quyền hoặc phân công có thể đã đổi nhưng thiết bị chưa nhận được. Yêu cầu nghiệp vụ cần nêu công đoạn nào được ghi tạm, công đoạn nào phải dừng khi không xác minh được quyền, bằng chứng nào được nhận bổ sung và ai giải quyết tranh chấp. “Được lưu ngoại tuyến” không đồng nghĩa “được tự động có hiệu lực”.

Với điểm quét cố định không có người cầm máy, ghi nguồn tự động đúng bản chất; người giám sát cấu hình không mặc nhiên là người đã bốc xếp hay nhận giữ từng kiện. Không tạo danh tính con người giả để lấp trường bắt buộc.

### Truy vết vừa đủ cho vận hành

Lưu quan hệ giữa mã nội bộ và hồ sơ người dùng để người có quyền có thể tra soát. Không đưa số giấy tờ, thông tin liên hệ cá nhân hoặc dữ liệu vị trí chi tiết vào mọi màn hình tracking khách hàng. Màn hình công khai có thể chỉ hiển thị mốc dịch vụ; màn hình điều tra nội bộ mới xem nguồn và người thao tác theo thẩm quyền. Thời hạn lưu, mức che thông tin và quyền xem cần được doanh nghiệp xác định, không tự đặt một con số chung trong bài học.

## 6. Luồng xử lý: lưu dữ liệu trước, áp dụng kết quả có điều kiện

```mermaid
flowchart TD
    A["Đọc mã trong bối cảnh nhiệm vụ"] --> B["Ghi sự kiện gốc, nguồn và thời điểm"]
    B --> C["Lưu tạm nếu chưa có kết nối"]
    B --> D["Truyền dữ liệu khi có kết nối"]
    C --> D
    D --> E["Tiếp nhận bản tin và ghi giờ nhận"]
    E --> F["Đối chiếu khóa sự kiện và trùng hiệu lực"]
    F --> G["Kiểm đối tượng, điểm, thời gian, máy và người"]
    G --> H{"Đủ căn cứ áp dụng?"}
    H -->|Có| I["Áp dụng kết quả đúng phạm vi kiện"]
    H -->|Không| J["Giữ dữ kiện, mở ngoại lệ có người xử lý"]
    J --> K["Xác minh hoặc lập yêu cầu sửa có căn cứ"]
    K --> H
    I --> L["Lưu quyết định và chứng từ liên kết"]
    J --> L
```

Bảng xử lý bên dưới là mô hình nội bộ minh họa, không phải các trạng thái di chuyển của kiện:

| Kết quả xử lý dữ liệu | Ý nghĩa | Hệ quả nghiệp vụ |
|---|---|---|
| Đã nhận dữ liệu | Gói được lưu với thời điểm tiếp nhận | Chưa bảo đảm sự kiện hợp lệ hoặc hàng đã được nhận |
| Gửi lại đã nhận diện | Cùng sự kiện, nội dung nhất quán | Có thể xác nhận lại cho nguồn; không áp dụng lần hai |
| Chờ phân giải | Chưa xác định được kiện hoặc mã điểm | Không tự chọn một đích gần giống để cập nhật |
| Chờ xác minh | Có xung đột quyền, thời gian, bằng chứng hoặc nhiệm vụ | Giao người xử lý và nêu phần việc bị chặn |
| Được áp dụng | Đủ quy tắc và bằng chứng cho kết quả cụ thể | Chỉ đổi kết quả trong phạm vi đã được chấp nhận |
| Không được áp dụng | Đã có căn cứ rằng yêu cầu không được dùng để đổi kết quả | Giữ lý do và dữ kiện nguồn phục vụ tra soát |
| Kết luận đã được điều chỉnh | Có quyết định sửa tham chiếu sự kiện hoặc xử lý trước | Giữ lịch sử trước/sau và tác động liên quan |

Không nên dùng cột `status` của bảng này chung với `trạng thái kiện`. “Sự kiện đã xử lý” có thể nghĩa là đã xác định gửi trùng, không phải kiện đã được giao. “Không áp dụng” cũng không có nghĩa được xóa bản ghi hay chứng từ đã phát sinh.

### Bộ điều kiện theo công đoạn

| Công đoạn | Căn cứ cần có trước khi đổi kết quả | Điều kiện chưa đủ |
|---|---|---|
| Nhận tại kho | Đúng kiện/chặng, đúng bên nhận, xác nhận chấp nhận và mức kiểm theo quy tắc | Chỉ có mã kiện trong bảng kê dự kiến |
| Xuất chuyến | Kiện nằm trong phạm vi xếp thực tế được xác nhận; bên giao và chặng rõ | Chỉ đọc nhãn ở khu chờ |
| Nhận từ đối tác | Ánh xạ mã, phạm vi bàn giao, nguồn và quyền xác nhận được chấp thuận | Mọi mã “received” đều được dịch thành nhận giữ nội bộ |
| Giao người nhận | Đúng kiện/lần giao, kết quả thực tế và POD đủ điều kiện dịch vụ | Chỉ có tọa độ gần địa chỉ hoặc bản quét tại điểm giao |
| Thu COD | Giao dịch thu, phạm vi kiện, số thực thu và người thu xác định | Đổi kiện sang đã giao rồi tự sinh số đã thu bằng số kế hoạch |
| Nộp COD | Bảng kê nộp và xác nhận số tiền thực nhận đúng đợt | Người giao tiền tự báo đã nộp, chưa có bên nhận xác nhận |

Cùng một người có thể được giao nhiều vai trò nếu quy trình cho phép, nhưng yêu cầu phải nêu rõ vai trò ở từng hành động. Không tự thêm một cấp phê duyệt không có trong quy trình, cũng không gộp xác nhận hai bên thành một sự kiện quét chỉ để giảm thao tác.

## 7. Ví dụ hoàn chỉnh: quét tại kho, giao ngoại tuyến và nộp COD thiếu

### 7.1. Dữ kiện và chính sách được chốt

Dịch vụ giả định `NET-A` tiếp nhận đơn `DH-504`, vận đơn `VD-504`, gồm hai kiện độc lập:

| Kiện | COD phân bổ đã được chấp thuận | Quy tắc giao |
|---|---:|---|
| `K-A` | 400.000 đồng | Được giao riêng nếu có POD đúng kiện/lần giao |
| `K-B` | 300.000 đồng | Được giao riêng, khi thất bại phải ghi lý do và bên tiếp tục giữ |
| Tổng | 700.000 đồng | Không suy tổng đã thu từ số trên vận đơn |

Tại `HUB-01`, máy `D-07` được cấp cho `U-11` từ 07:00 đến 12:00; từ 12:00, máy giao cho `U-12`. Lịch cấp được lưu theo hiệu lực. Điểm nhận của ca sáng là `HUB-01/CUA-02`. `U-11` có quyền xác nhận nhận kho theo bảng kê `BG-504`.

Nhân viên giao `U-31` sử dụng `D-31`, được phân công lần `LG-504-01` cho A và B. Có thể ghi kết quả khi ngoại tuyến; hệ thống chỉ chấp nhận sau đối chiếu quyền, nhiệm vụ, POD và khoản thu. Bản tin cấp phát, POD, khoản thu và nộp tiền có định danh riêng, không dùng số thứ tự dòng làm khóa.

Toàn bộ sự việc chính diễn ra trong ngày học tập `D`, múi giờ `UTC+07:00`. Chỉ các bảng ghi dưới đây mới được dùng để kết luận; các nhánh kiểm tra khác được nêu riêng, không cộng vào số liệu của ca chính.

### 7.2. Nhật ký nguồn và quyết định xử lý

| Sự kiện | Sự việc xảy ra / máy chủ nhận | Đối tượng, địa điểm, nguồn | Dữ kiện và quyết định |
|---|---|---|---|
| `EV-101` | 08:00 / 08:00 | A và B; `HUB-01/CUA-02`; `D-07`, `U-11` | Đối chiếu và chấp nhận đủ hai kiện theo `BG-504`; xác nhận nhận giữ tại HUB |
| `EV-102` | 08:04 / 08:04 | B; khai điểm `HUB-CU/CUA-01`; `D-07`, `U-11` | Thiết bị giữ cấu hình điểm cũ; đưa vào xác minh, không chuyển B sang HUB-CU |
| `XC-102` | Xác minh 08:15 | Tham chiếu `EV-102` và biên bản ca nhận | Xác nhận quan sát xảy ra ở HUB-01; giữ điểm gốc đã khai và bổ sung kết luận được duyệt, không tạo lần nhận thứ hai |
| `EV-103` | 09:00 / 09:01 | A và B; cửa xuất HUB-01; bảng kê `BG-TRUC-01` | Có xác nhận thực xuất và nhận của chặng tiếp theo; áp dụng chuyển nhận giữ đúng hai kiện |
| `EV-104` | 13:30 / 13:31 | A và B; `BC-05`; người nhận kho `U-21` | Bên nhận chấp nhận đủ hai kiện; ghi nhận giữ tại điểm phát, chưa phải giao khách |
| `EV-105` | 14:20 / 17:05 | A và B; `BC-05`; nhiệm vụ `LG-504-01`, người giao U-31 | Cấp phát hợp lệ có xác nhận nhận; dữ liệu đến muộn, bổ sung lịch sử theo quan hệ nhiệm vụ |
| `EV-106` | 15:00 / 17:00 | A; điểm giao `DG-504`; `D-31`, `U-31` | POD `POD-A-01` đúng A/LG-504-01; khoản thu `THU-A-01` 400.000 được ghi và đối chiếu; chấp nhận giao A |
| `EV-107` | 15:07 / 17:01 | B; điểm giao; `D-31`, `U-31` | Người nhận chưa bố trí nhận B, không bàn giao B và không thu 300.000; kết thúc chi tiết giao B bằng lý do thất bại |
| `EV-108` | 16:00 / 16:05 | B; `BC-05`; U-31 bàn giao, U-21 nhận lại | Xác nhận nhận lại B tại điểm phát; theo dõi chờ quyết định giao tiếp, không ghi hoàn về chủ hàng |
| Gửi lại `EV-106` | Cùng sự việc 15:00 / 17:10 | Cùng nguồn, khóa, POD, khoản thu và nội dung | Nhận diện gửi lại; không tạo POD, khoản thu hoặc lần giao mới |
| `EV-109` | Khai sự việc 15:00 / 17:12 | A, cùng POD-A-01 nhưng mã sự kiện mới | Nhận diện dấu hiệu trùng hiệu lực; không tạo giao hoặc thu thêm; giữ quan hệ để tra soát |
| `EV-110` | 18:00 / 18:01 | `THU-A-01`, bảng kê `NOP-504`; điểm thu quỹ `BC-05/QUY` | Quỹ xác nhận thực nhận 390.000; mở chênh lệch 10.000 với khoản phải nộp 400.000 |

Thời điểm máy chủ biết B đã được nhận lại ở `BC-05` là 16:05, trong khi kết quả thất bại của lần giao tới 17:01 mới đến. Không được vì vậy xóa sự kiện nhận lại hoặc ép B quay về người giao khi xử lý bản tin đến muộn. Quan hệ `LG-504-01`, bản giao trả và căn cứ của hai bên giải thích thứ tự sự việc thực tế.

### 7.3. Hồ sơ đầu ra cần bàn giao cho vận hành

**Phiếu đối chiếu `EV-102`:** mã gốc B, điểm nguồn khai `HUB-CU/CUA-01`, giờ nguồn 08:04, máy D-07, phiên U-11; lý do chặn là điểm chưa phù hợp ca nhận; người xác minh, biên bản và kết luận tại 08:15 được liên kết. Nhật ký không bị sửa thành như máy đã gửi đúng điểm ngay từ đầu. Vì đã có `EV-101` nhận B hợp lệ, việc xác minh quan sát trùng không tạo thêm kiện nhận hoặc nghĩa vụ nhận giữ.

**Bảng kết quả sau 18:01:**

| Phạm vi | Kết quả được chấp nhận | Phần chưa được kết luận |
|---|---|---|
| A | Đã giao trong LG-504-01, có POD-A-01; thực thu 400.000 | Chưa coi đã đối soát/nộp đủ vì quỹ mới nhận 390.000 |
| B | Chưa giao; lần giao có kết quả thất bại; BC-05 đang nhận giữ | Chưa có lần giao mới, quyết định hoàn hoặc bằng chứng nhận hoàn |
| VD-504 | Giao một phần: A thành công, B còn mở | Không báo toàn vận đơn đã giao hoặc toàn bộ COD đã thu |
| THU-A-01 | Một khoản thu 400.000, đã nộp được xác nhận 390.000 | Chênh 10.000 chưa có căn cứ giải thích |
| EV-106 và các bản trùng | Một hiệu lực giao và một khoản thu | Không cộng các bản tin thành ba lần giao hoặc 1.200.000 thực thu |

Tiền khách chưa trả cho B là **300.000 chưa phát sinh thực thu**, không gộp vào chênh lệch nộp 10.000. Không tự gọi phần thiếu 10.000 là phí, tiền tip, khoản được khấu trừ hoặc thất thoát có lỗi của một người khi chưa có chứng từ và quyết định phù hợp. Hàng đã giao của A vẫn giữ nguyên trong lúc xử lý tiền.

Tại mốc 16:30 theo dữ liệu hệ thống biết lúc đó, chưa có POD A; báo cáo phải nêu giới hạn này. Sau 17:00, hồ sơ có thể xác minh rằng A đã được giao lúc 15:00. Hai cách nhìn phải được đặt tên và ghi mốc dữ liệu, không bí mật thay bản báo cáo cũ bằng bản mới.

### 7.4. Vì sao thiết kế như vậy và cách xử lý biên

- **Giữ điểm nguồn và kết luận riêng:** phát hiện được cấu hình ca cũ, biết sự cố ảnh hưởng những bản nào; không làm mất chứng cứ rằng cần sửa quy trình chọn điểm.
- **Kiểm máy–người theo thời điểm:** EV-101 của U-11 vẫn hợp lệ dù đến chiều D-07 được giao cho U-12. Dùng người đang giữ máy hiện tại sẽ gán sai lịch sử.
- **Tách sự việc với truyền và hiệu lực:** EV-106 gửi lại được trả lời nhất quán, còn EV-109 có khóa khác vẫn bị đối chiếu theo cùng POD/khoản thu. Không dựa duy nhất vào một cột mã.
- **Tách trạng thái giao, nhận giữ và tiền:** B có thể đã quay lại điểm phát trong khi bản tin thất bại chưa tới; A có thể đã giao trong khi nộp tiền chưa đủ. Mỗi lớp có căn cứ và người xử lý riêng.

**Nhánh biên độc lập:** một gói khác tự khai `D-07/U-11` lúc 14:00, sau khi phiên U-11 kết thúc, nhưng chỉ đến máy chủ vào 17:20. Không được dùng lịch cấp máy lúc 08:00 để chấp nhận gói này. Gói được lưu chờ xác minh người thực hiện và thời điểm; nếu thực tế là U-12 nhập nhầm phiên, lập hồ sơ sửa có căn cứ, không sửa đè danh tính gốc. Nếu không xác minh được, không cho nó thay kết quả nhận giữ hay giao. Nhánh này không tạo thêm khoản thu và không thay các số của ca chính.

## 8. Quy tắc nghiệm thu có thể kiểm thử bằng hồ sơ nghiệp vụ

1. **Đúng phạm vi:** khi quét một kiện thuộc vận đơn nhiều kiện, chỉ kiện có bằng chứng được cập nhật; các kiện còn lại không tự đi theo.
2. **Địa điểm còn hiệu lực:** khi máy giữ điểm ca cũ, hệ thống nêu mâu thuẫn, giữ giá trị nguồn và chặn hiệu lực liên quan cho tới khi xác minh.
3. **Giữ hai lớp thời gian:** khi sự việc xảy ra trước lúc truyền nhiều giờ, cả giờ sự việc và giờ nhận vẫn truy xuất được, báo cáo thể hiện mốc dữ liệu.
4. **Bảo toàn quá trình xử lý:** bản tin cấp phát tới sau POD không làm lùi kết quả đã chấp nhận chỉ vì nó mới đến; nếu có xung đột thật phải mở hồ sơ xác minh.
5. **Người không suy từ máy:** lịch sử cấp máy thay đổi không viết lại người thao tác của sự kiện cũ; tài khoản nguồn và người xác minh được tách.
6. **Không nhận quyền cũ vô điều kiện:** thao tác ngoại tuyến sau khi quyền/phân công thay đổi được kiểm theo chính sách đã chốt và bằng chứng, không tự bỏ qua do mất mạng.
7. **Gửi lại không tăng kết quả:** cùng sự kiện và cùng dữ kiện chỉ có một hiệu lực; nguồn được biết gói đã nhận mà không phải tạo mã mới.
8. **Khóa trùng nhưng dữ kiện khác:** cùng eventId thay số tiền hoặc phạm vi kiện tạo xung đột và người xử lý; không ghi đè âm thầm.
9. **Trùng hiệu lực khác khóa:** hai mã sự kiện cùng POD/khoản thu không làm tăng số giao/thu; các quan hệ vẫn có thể tra soát.
10. **Không đóng sớm nghĩa vụ tiền:** giao A và thu 400.000, quỹ xác nhận 390.000 thì hiện chênh 10.000; B chưa thu không bị biến thành thiếu nộp.
11. **Sửa có căn cứ:** hiệu chỉnh điểm, người hoặc giờ phải liên kết được gốc, lý do, người duyệt, thời điểm và kết quả trước/sau; báo cáo chịu ảnh hưởng được nhận diện.
12. **Phân quyền xem:** người tra cứu công khai không nhìn thấy toàn bộ tài khoản, vị trí chi tiết và hồ sơ điều tra; người xử lý có quyền tìm được nguồn phục vụ nhiệm vụ.

Khi nghiệm thu, cần đối chiếu cả màn hình vận hành, tập sự kiện được lưu và kết quả tổng hợp. Chỉ nhìn số dòng nhận thành công ở cổng dữ liệu không đủ để kết luận các quy tắc trên đã được thực hiện.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Lưu mã nhãn và một dấu giờ, bỏ bối cảnh công đoạn | Không biết tra cứu, xuất hay nhận; không xác định được thay đổi nào có căn cứ | Chốt loại thao tác, nhiệm vụ và phạm vi đối tượng; tách quan sát với xác nhận nghiệp vụ |
| Lấy địa chỉ dự kiến làm điểm quét thực tế | Tracking trông đúng dù nhân viên chưa tới điểm hoặc chọn nhầm địa bàn | Lưu nguồn vị trí và mức xác minh; địa chỉ kế hoạch không thay bằng chứng thực hiện |
| Gán người thao tác bằng người đang giữ máy hiện tại | Chuyển máy giữa ca làm thay danh tính của lịch sử | Lưu danh tính/phiên nguồn và lịch cấp theo hiệu lực; xử lý nhập thay rõ ràng |
| Dùng giờ nhận bản tin làm giờ giao | Sự cố mất mạng tạo giao trễ giả; lịch sử bàn giao sai thứ tự | Giữ giờ sự việc và giờ nhận, đánh giá theo bằng chứng cùng mốc báo cáo |
| Mỗi lần gửi tạo eventId mới và áp dụng lại | Tăng giả số kiện nhận, lần giao hoặc tiền đã thu | Phân biệt mã sự việc và mã truyền, bổ sung kiểm trùng POD/khoản thu |
| Cùng khóa mà nội dung khác thì lấy gói sau | Chứng từ và số tiền bị thay không dấu vết | Giữ bản nguồn, nêu xung đột và dùng quy trình sửa có người/căn cứ |
| Bản tin được xác thực thì coi mọi kết luận là đúng | Người có tài khoản vẫn có thể quét sai kiện, chọn sai điểm hoặc khai nhầm | Kiểm phạm vi, nhiệm vụ, bằng chứng và điều kiện công đoạn bên cạnh danh tính nguồn |
| Xóa dòng sai sau khi nhân viên giải thích | Mất khả năng truy ra lỗi cấu hình, người sửa và báo cáo bị ảnh hưởng | Liên kết sửa đổi với gốc; giữ lịch sử xử lý và kết luận có hiệu lực |

## Bài thực hành

### Bài 1. Ghi nhận đủ bối cảnh tại cửa nhận

Tại kho `WH-02`, bảng kê `BG-20` dự kiến ba kiện P, Q, R. U-08 dùng máy D-02 tại cửa C1, kiểm thực tế thấy P và Q; R chưa có. Lần đọc P xảy ra lúc 09:00 cùng ngày học tập D, giờ thiết bị đáng tin theo cấu hình ca; máy chủ nhận lúc 09:02. Bên nhận chỉ chấp nhận giữ P và Q theo biên bản `BB-20`.

Hãy lập một phiếu dữ liệu sự kiện phù hợp cho lần nhận P, nêu dữ liệu nào do nguồn cung cấp và dữ liệu nào bên nhận xác lập. Viết kết quả được phép tổng hợp lên bảng kê, đồng thời nêu hai kết luận bị chặn đối với R. Không bổ sung một sự kiện xác nhận R chưa xảy ra.

### Bài 2. Tách gửi lại với xung đột nội dung

Nguồn `PARTNER-X` gửi `EV-80`, kiện Q, POD `POD-Q`, lần giao `LG-Q-01`, thực thu 250.000 đồng. Sau khi được xác nhận đã nhận, nguồn gửi lại đúng mã và cùng nội dung. Gói thứ ba vẫn dùng EV-80 nhưng khai 200.000; gói thứ tư có mã EV-81, cùng POD-Q, LG-Q-01 và khoản thu `THU-Q`, số 250.000. Trong tình huống, chỉ có một lần giao thực tế và một lần thu 250.000.

Hãy phân loại bốn gói, số hiệu lực giao/thu được phép và hồ sơ cần mở. Giải thích vì sao chỉ kiểm eventId không đủ, cũng như vì sao không được lấy 200.000 làm “số mới nhất đúng”.

### Bài 3. Lịch cấp máy, bản tin muộn và báo cáo

Máy D-09 thuộc ca U-01 từ 07:00 đến 11:00, sau đó thuộc ca U-02. Sự kiện A khai xảy ra 10:30 với U-01, nhận ở máy chủ 12:30; bằng chứng ca nhận xác nhận A. Sự kiện B khai xảy ra 12:00 với U-01, nhận 12:31; chưa có giải thích về tài khoản và người thực hiện. Báo cáo đã được phát hành lúc 12:15 theo dữ liệu biết lúc đó, chưa chứa hai gói.

Hãy lập bảng quyết định cho A và B, nêu cách thể hiện trên báo cáo hiện tại và dấu vết cần giữ đối với báo cáo 12:15. Không tự suy rằng cả hai đều do U-02 làm vì đó là người giữ máy lúc nhận bản tin.

### Bài 4. Sửa điểm quét nhưng không làm lùi hành trình

Ca này độc lập với các ví dụ khác. Mọi mốc cùng ngày D, UTC+07:00. Tại WH-09, thiết bị D-12 được cấp cho U-18 trong khoảng từ 13:00 đến trước 14:00; điểm làm việc được duyệt là CUA-02, nhưng máy còn bộ nhớ cấu hình CUA-01. Dịch vụ cho phép giao riêng hai kiện X, Y; COD phân bổ X 180.000 đồng, Y 120.000 đồng, không có khoản khấu trừ nào được chấp thuận.

| Mốc / hồ sơ | Dữ kiện đã được xác minh |
|---|---|
| EV-RX: sự việc 13:10, máy chủ nhận 15:00 | NET-Z phát bản nhận X và Y, khai WH-09/CUA-01, D-12/U-18. Biên bản BB-90 xác nhận việc nhận thực tế diễn ra tại CUA-02; người xử lý chưa chốt hiệu chỉnh lúc gói tới. |
| BG-91: sự việc 14:00, nhận 14:01 | U-32 nhận giữ đủ X và Y tại WH-09/CUA-02 để thực hiện LG-90; bàn giao được hai bên xác nhận, đủ căn cứ độc lập để áp dụng. |
| POD-X: sự việc 14:30, nhận 14:31 | Giao X trong LG-90, bằng chứng đúng phạm vi; THU-X xác nhận một khoản thực thu 180.000 đồng. |
| Kết quả Y: sự việc 14:35, nhận 14:36 | Không giao được vì người nhận vắng; không thu tiền, U-32 vẫn giữ Y chờ chỉ dẫn. |
| XC-90: quyết định 15:05 | Người có quyền xác nhận điểm đúng của EV-RX là CUA-02 bằng BB-90; chỉ sửa kết luận về điểm, liên kết giá trị nguồn và lịch sử xử lý. |
| NOP-90: sự việc 16:00, nhận 16:02 | Quỹ xác nhận nhận 170.000 đồng đối với THU-X; chưa có giải thích cho chênh lệch. |

Hãy bàn giao ba sản phẩm: (a) phiếu xử lý EV-RX và XC-90, tách nguồn gốc với kết luận; (b) bảng kết quả tại 16:10 cho X, Y và tiền; (c) ba tiêu chí nghiệm thu cho cấu hình điểm, bản tin muộn và COD. Nêu cách xử lý báo cáo đã phát hành lúc 14:45 theo dữ liệu biết khi đó, vốn có BG-91/POD-X/kết quả Y nhưng chưa có EV-RX. Không tự tạo một lần nhận mới lúc 15:05 hoặc một lần giao mới khi bổ sung lịch sử.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1.** Phiếu P cần các nhóm sau; mã sự kiện, mã nguồn hoặc phiên chưa có trong đề phải lấy từ hồ sơ thực, không tự bịa:

   | Nhóm dữ liệu | Giá trị / phạm vi | Nguồn xác lập |
   |---|---|---|
   | Sự việc và đối tượng | Nhận P, mã gốc và mã kiện đã phân giải; BG-20/BB-20 | Nguồn ghi thao tác và hồ sơ kiểm nhận; không điền R như đã nhận |
   | Điểm, máy và người | WH-02/C1, D-02, U-08 cùng phiên đúng ca | Nguồn thiết bị/phiên; được đối chiếu với ca nhận |
   | Giờ sự việc | D 09:00, múi giờ theo cấu hình đã chốt | Thiết bị/bằng chứng công đoạn; đề xác nhận đồng hồ đáng tin |
   | Giờ máy chủ nhận | D 09:02 theo cùng quy ước thời gian | Bên nhận dữ liệu, không cho thiết bị viết thay |
   | Kết quả áp dụng | Nhận giữ P trong phạm vi BB-20, thời điểm ra quyết định và người có quyền | Bên nhận xác lập sau kiểm điều kiện; thời điểm quyết định chưa được đề cho số cụ thể |

   Bảng kê ghi nhận giữ hai trong ba kiện, P và Q, với ngoại lệ R. Chặn hai kết luận “R đã vào kho” và “bên nhận đã mở kiểm R”, vì chưa có bằng chứng cho cả hai; việc R nằm trong danh sách dự kiến không thay thế nhận thực tế.

2. **Bài 2.** Gói đầu có thể được áp dụng một lần sau kiểm điều kiện; gói hai là gửi lại nhất quán; gói ba là xung đột cùng khóa và phải xác minh; gói bốn là dấu hiệu trùng hiệu lực khác khóa, không cộng giao hoặc thu. Kết quả thực tế vẫn một lần giao và một khoản 250.000, gắn THU-Q; nguồn phải giải thích gói 200.000 bằng hồ sơ sửa nếu có căn cứ, không bằng quy tắc ghi đè.

3. **Bài 3.** Quyết định phải xét giờ sự việc và bằng chứng, không xét người đang cầm máy lúc gói tới:

   | Sự kiện | Kiểm ca tại giờ khai | Quyết định và báo cáo hiện tại |
   |---|---|---|
   | A | 10:30 thuộc ca U-01; có bằng chứng ca nhận | Có thể áp dụng sau khi nhận lúc 12:30 và kiểm điều kiện; thêm A vào báo cáo có mốc dữ liệu mới, giữ giờ sự việc 10:30 và giờ nhận 12:30 |
   | B | 12:00 nằm ngoài ca U-01, chưa có giải thích | Lưu chờ xác minh; không gán cho U-02 chỉ vì người này giữ D-09 lúc 12:31, không tự tạo kết quả nhận/giao |

   Bản đã phát hành 12:15 vẫn phản ánh dữ liệu biết tại 12:15, chưa chứa A và B. Giữ bản đó và liên kết bản bổ sung/đính chính nếu cần; báo cáo mới ghi mốc mới, A đã được xác minh và B còn ngoại lệ. Đổi ca không được viết lại người cũ hoặc làm như hệ thống đã biết các gói từ trước.

4. **Bài 4.** Phiếu xử lý giữ nguồn NET-Z/EV-RX, hai kiện X/Y, điểm gốc WH-09/CUA-01, giờ sự việc 13:10, giờ nhận 15:00, D-12/U-18 và BB-90. Ghi kết quả ban đầu là chờ xác minh điểm; XC-90 bổ sung điểm được chấp thuận CUA-02 lúc 15:05, kèm người có quyền, căn cứ và liên kết trước/sau. Khoảng cấp máy bao phủ 13:10 nên không gán người thao tác thành người giữ máy lúc 15:00; chưa có mã người duyệt cụ thể trong đề thì tra hồ sơ XC-90, không bịa mã.

   | Phạm vi tại 16:10 | Kết quả được phép | Kết luận bị chặn |
   |---|---|---|
   | X | Đã giao trong LG-90, có POD-X; một khoản thực thu 180.000 đồng | Không kéo X về kho khi áp dụng EV-RX đến muộn |
   | Y | Chưa giao; U-32 đang giữ, chờ chỉ dẫn; chưa thu 120.000 đồng | Không suy Y vẫn ở cửa nhận hay đã hoàn chỉ từ một bản quét cũ |
   | THU-X / NOP-90 | Phải đối chiếu nộp 180.000, thực nhận 170.000; chênh lệch 10.000 đồng cần người xử lý | Không cộng 120.000 chưa thu của Y vào thiếu nộp, không tự khấu trừ phần thiếu |
   | EV-RX / XC-90 | Một sự việc nhận tại 13:10 và một quyết định hiệu chỉnh điểm; lịch sử có thêm căn cứ | Không tạo thêm kiện nhận hoặc thêm kết quả bàn giao tại 15:05 |

   Ba tiêu chí nghiệm thu: **cấu hình điểm** phải phát hiện CUA-01 không phù hợp ca và giữ nguyên nguồn khi bổ sung CUA-02; **bản tin muộn** được nối trước BG-91 trong lịch sử đã xác minh nhưng không thay kết quả giao X/bên giữ Y; **COD** vẫn hiện một khoản 180.000, một khoản nộp 170.000 và sai lệch 10.000 với người xử lý. Báo cáo 14:45 được giữ nguyên cùng mốc dữ liệu; báo cáo mới tại 16:10 bổ sung nhận kho và hiệu chỉnh, nếu cần đính chính thì liên kết phiên bản. Hai kết quả hiện tại của X/Y không bị đảo chỉ vì hệ thống biết thêm một sự việc cũ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao điểm đọc nhãn và nơi hàng được xác nhận đang giữ cần là hai khái niệm riêng?
2. Thời điểm cổng nhận bản tin có luôn đồng nghĩa với thời điểm kho sự kiện lưu bản ghi không?
3. Khi cổng đọc tự động ghi nhận kiện, có nên gán người giám sát thành người trực tiếp nhận giữ không?
4. Vì sao xác thực được nguồn gửi vẫn chưa đủ để chấp nhận một bàn giao hoặc kết quả giao?
5. Cùng eventId nhưng số tiền khác, và hai eventId cùng một POD, cần được phân loại khác nhau ra sao?
6. Khi hiệu chỉnh dữ liệu nguồn, cần giữ những gì để báo cáo theo mốc cũ và quyền xem nội bộ vẫn được kiểm chứng?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Điểm đọc mô tả nơi sự kiện quan sát diễn ra, còn nơi giữ là kết luận sau thao tác có điều kiện. Ví dụ đọc nhãn ở cửa xuất chưa chứng minh kho đích đã nhận; tách hai khái niệm tránh tạo vị trí nhận giữ không có bằng chứng.
2. Không. Cổng có thể nhận trước khi bản ghi được kiểm tra và lưu tại kho sự kiện. Phải định nghĩa riêng mốc đang dùng, nguồn xác lập và độ lệch múi giờ; nếu dùng một trường cho cả hai thì không giải thích được độ trễ xử lý.
3. Không tự gán như vậy. Nhật ký nên thể hiện nguồn tự động; người giám sát có thể chịu trách nhiệm cấu hình nhưng không mặc nhiên đã bốc xếp hay chấp nhận giữ từng kiện. Quyết định nhận giữ cần đúng vai trò cùng bằng chứng riêng.
4. Xác thực nguồn cho biết ai hoặc đầu nối nào gửi, không chứng minh kiện đúng nhiệm vụ, điểm đúng ca hay POD đủ điều kiện. Kiểm tra các ràng buộc đó mới xác định kết quả được phép áp dụng.
5. Cùng khóa khác nội dung là xung đột cần xác minh, không chọn gói tới sau. Khác khóa nhưng cùng POD là dấu hiệu trùng hiệu lực cần đối chiếu để không tạo giao/thu thêm; cả hai vẫn phải giữ dấu vết gốc và kết quả xử lý.
6. Giữ bản nguồn, lý do sửa, căn cứ, người có quyền, thời điểm và kết quả trước/sau, cùng các báo cáo chịu ảnh hưởng. Báo cáo đã phát hành vẫn gắn mốc dữ liệu cũ hoặc có đính chính liên kết; chi tiết người/vị trí chỉ hiển thị cho vai trò được phép, không đưa toàn bộ lên tracking công khai.

</details>

## Checklist nghiệm thu

- [ ] Mỗi bản ghi phân giải được đối tượng và phạm vi kiện; mã đơn, vận đơn và lần giao không bị dùng thay nhau.
- [ ] Quan sát đọc mã, xác nhận công đoạn và quyết định áp dụng được phân biệt trong hồ sơ.
- [ ] Điểm nguồn, nơi giữ được xác nhận và nguồn vị trí có thể đối chiếu; cấu hình ca cũ tạo ngoại lệ thay vì vị trí mặc định sai.
- [ ] Giờ sự việc, giờ nhận và giờ xử lý có ngày/múi giờ cùng nguồn xác lập; dữ liệu đồng hồ nghi vấn được giữ và giao người xác minh.
- [ ] Lịch cấp máy, người/phiên thao tác và người xác nhận được kiểm theo thời điểm; đổi ca không viết lại danh tính lịch sử.
- [ ] Cổng đọc tự động và nhập thay có cách thể hiện đúng nguồn; không tạo một người thực hiện giả để lấp dữ liệu.
- [ ] Thử gửi lại, xung đột cùng khóa và trùng POD khác khóa không làm tăng kiện nhận, lần giao hoặc tiền thu.
- [ ] Dữ liệu ngoại tuyến và cấp phát tới sau POD không tự làm lùi hành trình; ngoại lệ thật vẫn có chủ thể xử lý.
- [ ] Hồ sơ giao từng kiện nối được POD, khoản thực thu, bảng kê nộp và thực nhận; tiền chưa thu không bị gộp vào thiếu nộp.
- [ ] Mọi hiệu chỉnh giữ đủ gốc/căn cứ/người/thời điểm/trước–sau; báo cáo theo mốc cũ và quyền xem chi tiết được kiểm thử riêng.

## 9. Ghi nhớ khi phân tích nhật ký quét

Giá trị của nhật ký không nằm ở số lượng lượt đọc, mà ở khả năng giải thích **đúng đối tượng, đúng sự việc, đúng nguồn và đúng quyết định**. Bốn trục địa điểm, thời điểm, thiết bị và người thao tác phải gắn với công đoạn cùng phạm vi bằng chứng; không trục nào tự chứng minh toàn bộ giao nhận.

Khi gặp dữ liệu trùng, muộn hoặc sai, hãy giữ được nguồn và nêu phần kết quả nào bị ảnh hưởng, ai phải xác minh và điều kiện nào cho phép áp dụng. Lịch sử hàng, POD và COD cần nối được với nhau nhưng phải giữ ý nghĩa riêng. Đó là cơ sở để không đếm nhận trùng, giao trùng, thu trùng hoặc đóng sớm nghĩa vụ khi thiết bị mất mạng và các bên cùng gửi dữ liệu.

## Tài liệu tham khảo

- [GS1: EPCIS Standard](https://ref.gs1.org/standards/epcis/2.0.1/): tra cứu mô hình sự kiện và định nghĩa readPoint, bizLocation, eventTime, recordTime; tên trường nội bộ trong bài không được coi là bản triển khai đầy đủ chuẩn.
- [GS1: EPCIS and CBV Implementation Guideline](https://ref.gs1.org/guidelines/epcis-cbv/): đối chiếu ví dụ tổ chức dữ liệu sự kiện theo đối tượng, thời gian, địa điểm và ngữ cảnh nghiệp vụ; quy tắc ca máy, quyền nhận và COD phải được thống nhất riêng.
- [GS1: Core Business Vocabulary Standard](https://ref.gs1.org/standards/cbv/): tra cứu từ vựng Business Step khi hai hệ thống trao đổi sự kiện; cần thống nhất ngữ nghĩa công đoạn thay vì dịch mọi bản quét thành một trạng thái chung.
