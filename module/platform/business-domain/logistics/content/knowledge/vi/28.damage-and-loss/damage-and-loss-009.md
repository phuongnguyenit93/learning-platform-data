# Khôi phục hành trình khi tìm thấy kiện sau khi đã kết luận mất

> **Trọng tâm bài học:** Khôi phục đúng kiện đã tìm thấy bằng một hồ sơ và hành trình mới được phê duyệt, đồng thời đối soát hàng, chứng từ, COD và bồi thường. **Nguyên tắc cốt lõi:** Sự kiện tìm thấy bổ sung lịch sử chứ không xóa kết luận mất; một lần quét không tự cấp quyền tái giao hay đảo giao dịch tiền.

## Mục tiêu học tập

- Phân biệt phạm vi khôi phục của đơn hàng, vận đơn, kiện hàng và lần giao để không mở lại phần hàng đã hoàn tất.
- Thiết kế điều kiện chuyển từ báo phát hiện đến xác minh, phê duyệt, tái giao hoặc hoàn và đóng hồ sơ.
- Kiểm chứng nhật ký quét mã khi có gửi lại, mâu thuẫn vị trí, cập nhật sai thứ tự hoặc mất kết nối.
- Đối soát số COD được phép thu, tiền thực thu, tiền thực nộp và tình trạng bồi thường mà không tự bù trừ.
- Viết tiêu chí nghiệm thu kiểm tra được cả kết quả đúng và tác động bị cấm trong khôi phục hành trình.

Một kiện đã được kết luận mất không trở thành “chưa từng mất” chỉ vì có người quét lại mã. Khi kiện xuất hiện, doanh nghiệp phải xác minh đúng kiện, ghi nhận ai đang giữ, đánh giá tình trạng hàng, xác định người có quyền quyết định và chọn bước vận hành tiếp theo. Đồng thời, khoản bồi thường, tiền thu hộ và số liệu chất lượng dịch vụ phải được xử lý mà không bị ghi nhận hai lần.

Bài học tập trung vào cách BA mô tả quá trình đó trong logistics: từ phát hiện tại kho hoặc điểm giao nhận, đối soát dấu vết đến tái giao, hoàn trả hoặc xử lý theo quyết định được phê duyệt. Phạm vi là hàng hóa thông thường, không nguy hại, không có yếu tố sinh học; nhân sự chỉ thao tác trong phạm vi được giao quyền. Các trạng thái, thời hạn và số tiền minh họa dưới đây là giả định thiết kế, không phải quy định chung của ngành hay kết luận về quyền sở hữu hàng.

## 1. Vì sao không thể đơn giản bỏ trạng thái “mất”

Kết luận mất thường đã tạo ra nhiều hệ quả ngoài hành trình vật lý:

- Đóng tra soát và ghi nhận một sự cố chất lượng.
- Thông báo kết quả cho bên gửi hoặc bên thuê dịch vụ.
- Dừng phân tuyến và hủy các nhiệm vụ giao chưa thực hiện.
- Mở, duyệt hoặc chi bồi thường.
- Hủy hoặc điều chỉnh yêu cầu thu hộ.
- Tạo một đơn hàng thay thế, một vận đơn mới hoặc một lần hoàn tiền bán hàng.

Vì vậy, việc tìm thấy kiện là **một sự kiện mới cần khôi phục có kiểm soát**, không phải quyền xóa các sự kiện cũ.

Ví dụ, nếu một kiện đã được bồi thường và bên bán đã gửi hàng thay thế, việc tự đưa kiện cũ lên tuyến giao có thể khiến người nhận nhận hai bộ hàng. Nếu yêu cầu COD cũ được bật lại không kiểm tra, người nhận còn có thể bị thu tiền hai lần.

BA cần tách ba câu hỏi:

1. **Vật lý:** Có đúng kiện đó không, đang ở đâu, ai giữ và tình trạng ra sao?
2. **Quyền xử lý:** Sau các quyết định đã có, ai được phép cho giao lại, hoàn lại hoặc xử lý khác?
3. **Nghĩa vụ và tiền:** Dịch vụ cũ, bồi thường, COD và dịch vụ thay thế còn nghĩa vụ nào chưa hoàn tất?

Không có câu trả lời cho câu hỏi thứ hai thì chỉ được đưa kiện vào khu vực chờ xác minh, không được tự khôi phục giao hàng.

## 2. Đơn vị nghiệp vụ phải được phân biệt

| Đối tượng | Ý nghĩa trong khôi phục | Sai lầm cần tránh |
|---|---|---|
| Đơn hàng | Nhu cầu mua bán hoặc yêu cầu dịch vụ ở cấp nghiệp vụ | Tìm thấy một kiện rồi đánh dấu toàn bộ đơn hàng “chưa giao” |
| Kiện hàng | Đơn vị vật lý được nhận diện và bàn giao | Dùng kết quả của một kiện để mở lại tất cả kiện cùng đơn |
| Vận đơn | Hồ sơ vận chuyển liên kết các kiện và nghĩa vụ dịch vụ | Mặc định mọi vận đơn chỉ có một kiện hoặc tạo vận đơn mới mà không liên kết vận đơn cũ |
| Lần giao | Một lần thực hiện nhiệm vụ giao, có kết quả và bằng chứng riêng | Sửa kết quả lần giao đã đóng để dùng làm lần giao mới |
| Hồ sơ thất lạc | Kết luận tra soát, căn cứ và trách nhiệm xử lý sự cố | Xóa hồ sơ mất sau khi kiện được tìm thấy |
| Hồ sơ khôi phục | Quyết định và công việc phát sinh từ việc tìm thấy kiện | Coi đây chỉ là một lần chỉnh trạng thái thủ công |

Quan hệ giữa đơn hàng, vận đơn và kiện cần được xác nhận theo hệ thống thực tế. Quy tắc bài học áp dụng ở **cấp kiện được tìm thấy**; các trạng thái tổng hợp ở cấp vận đơn hoặc đơn hàng phải được tính lại từ trạng thái các phần tử và nghĩa vụ liên quan.

Nếu phải cấp vận đơn mới vì quy tắc khai thác, cần giữ liên kết nguồn–đích: kiện gốc, vận đơn cũ, vận đơn phục hồi và quyết định cho phép. Không sinh một kiện vật lý thứ hai chỉ để biểu diễn vận đơn mới.

## 3. Tách trạng thái thay vì nhồi tất cả vào một nhãn

Một nhãn duy nhất như `FOUND` không thể hiện đủ tình trạng kiện, quyết định và tiền. Có thể thiết kế các chiều độc lập sau:

| Chiều theo dõi | Một số giá trị minh họa | Ý nghĩa |
|---|---|---|
| Vị trí và quyền giữ kiện | Chưa xác minh, đang giữ tại kho, bàn giao lên tuyến, đã giao người nhận, đã hoàn bên gửi | Phản ánh tình trạng vật lý có bằng chứng |
| Hồ sơ thất lạc | Đã kết luận mất, phát sinh phục hồi, đóng phần việc bổ sung | Lưu kết luận cũ và liên kết kết quả mới |
| Hồ sơ khôi phục | Chờ xác minh, chờ quyết định, được tái giao, được hoàn, bị giữ xử lý, hoàn tất | Điều khiển công việc khôi phục |
| Bồi thường | Chưa lập, đang duyệt, đã duyệt, đã chi, đang đối soát, đã có kết quả xử lý | Không suy ra từ việc quét thấy kiện |
| COD | Không áp dụng, tạm khóa thu, được phép thu, đã thu chờ nộp, đã đối soát, có chênh lệch | Tách nghĩa vụ thu khỏi tiền thực thu và tiền đã nộp |

Ví dụ, một kiện có thể đồng thời có:

```text
Vật lý: đang giữ tại kho K02
Thất lạc: đã kết luận mất; có hồ sơ khôi phục liên kết
Khôi phục: chờ quyết định
Bồi thường: đã chi
COD: tạm khóa thu
```

Đây không phải trạng thái mâu thuẫn. Nó nói rằng kiện đã quay lại hệ thống nhưng chưa đủ điều kiện đưa vào dịch vụ tiếp.

Một thiết kế khác có thể bổ sung trạng thái kết quả “đã tìm thấy sau kết luận mất” ngay trên hồ sơ sự cố. Dù chọn tên gì, phải giữ được kết luận trước đó, thời điểm và căn cứ ra quyết định. Không ghi đè khiến báo cáo lịch sử tưởng như sự cố mất chưa từng xảy ra.

## 4. Luồng xử lý từ tìm thấy đến kết thúc

```mermaid
flowchart TD
    A["Phát hiện kiện nghi là kiện đã kết luận mất"] --> B["Tiếp nhận vào vị trí chờ xác minh"]
    B --> C{"Xác minh được danh tính và quyền giữ?"}
    C -->|Chưa| D[Giữ kiện và bổ sung bằng chứng]
    D --> C
    C -->|Được| E[Đánh giá tình trạng và đối soát nghĩa vụ]
    E --> F{"Có quyết định được phê duyệt?"}
    F -->|Chưa| G[Chờ quyết định, không đưa lên tuyến]
    G --> F
    F -->|Tái giao| H[Tạo nhiệm vụ giao mới và quy tắc COD]
    F -->|Hoàn trả| I[Tạo hành trình hoàn được phép]
    F -->|Xử lý khác| J[Thực hiện đúng phương án được duyệt]
    H --> K["Theo dõi bàn giao và kết quả"]
    I --> K
    J --> K
    K --> L["Đối soát hàng, chứng từ và tiền"]
    L --> M{"Đủ điều kiện đóng?"}
    M -->|Chưa| N[Giữ mở phần việc còn thiếu]
    N --> L
    M -->|Đủ| O[Đóng hồ sơ khôi phục, giữ lịch sử sự cố]
```

### 4.1. Ghi nhận phát hiện, chưa tự xác nhận đã phục hồi

Người phát hiện ghi mã quét được, địa điểm thực tế, thời điểm, ca làm việc và thông tin bao bì. Nếu nhãn khó đọc, có thể chụp bằng chứng theo quyền truy cập của doanh nghiệp; không tự cấp mã kiện mới để hợp thức hóa việc nhập kho.

Nếu chưa xác định được kiện, dùng mã tiếp nhận tạm cho vật phẩm đang giữ và hồ sơ xác minh. Mã này không được tự đồng nhất với mã vận đơn khách hàng.

Tại bước này:

- Đưa kiện vào vị trí chờ xác minh, có người hoặc bộ phận chịu trách nhiệm giữ.
- Ghi biên nhận tiếp nhận hoặc sự kiện giữ kiện. Một lần quét mã không mặc nhiên thay thế được bằng chứng bàn giao.
- Kiểm tra xem kiện đã có hồ sơ khôi phục đang mở chưa để tránh tạo nhiều luồng song song.
- Khóa việc phân tuyến tự động và hướng dẫn người vận hành bước tiếp theo.

### 4.2. Xác minh danh tính và chuỗi bàn giao

Đối chiếu ít nhất các yếu tố phù hợp với thực tế: mã kiện, mã vận đơn, nhãn phụ, ảnh bao bì, khối lượng đã ghi, địa điểm, túi hoặc chuyến liên quan và lần bàn giao cuối được xác nhận. Không yêu cầu mở hàng mặc định; kiểm tra bên trong chỉ theo quy trình và thẩm quyền được phép.

Một mã vạch hợp lệ nhưng hình ảnh và khối lượng khác đáng kể phải được giữ ở diện nghi vấn. Nguyên nhân có thể là dán nhầm nhãn, nhãn trùng hoặc dữ liệu cũ; chưa đủ căn cứ để kết luận đây là kiện đã mất.

Nhật ký bàn giao cần trả lời:

- Lần cuối có bằng chứng giữ kiện là ở đâu và do ai xác nhận?
- Điểm phát hiện hiện tại có bằng chứng tiếp nhận thực tế không?
- Khoảng trống giữa hai điểm đã được xác minh đến mức nào?
- Có sự kiện quét hoặc bằng chứng giao hàng đến muộn đang mâu thuẫn không?

Được phép xác nhận “đang giữ tại K02” khi có bằng chứng hiện tại, nhưng không được tự bịa các chặng trung gian để làm hành trình trông liên tục. Phần chưa rõ tiếp tục là nội dung tra soát.

### 4.3. Đánh giá khả năng tiếp tục khai thác

Sau khi xác minh, kho ghi nhận tình trạng ngoài bao bì, số lượng đơn vị được phép kiểm tra và các bất thường. “Đã tìm thấy” không đồng nghĩa “nguyên vẹn” hoặc “đủ số lượng”.

BA cần mô tả nhánh riêng cho:

- Kiện nguyên vẹn, đủ điều kiện xem xét tái giao.
- Bao bì hư hỏng, phải đánh giá hoặc đóng gói lại theo quyền được giao.
- Thiếu một phần hàng trong kiện, cần làm rõ phạm vi thiếu và phương án xử lý.
- Nhãn không thể dùng tiếp, cần tái gắn nhãn có liên kết với mã gốc.
- Chưa chứng minh được người có quyền nhận hoặc quyết định xử lý.

Không tự chuyển từ thất lạc sang hư hỏng để đóng hồ sơ cũ. Nếu có hư hỏng hoặc thiếu hàng, tạo ghi nhận liên quan và phối hợp xử lý, tránh ghi nhận hai khoản tổn thất cho cùng một phần hàng mà không đối soát.

### 4.4. Đối soát nghĩa vụ trước khi ra quyết định

Người phụ trách hồ sơ cần xem xét đồng thời:

| Nội dung kiểm tra | Câu hỏi cần trả lời | Hệ quả khi chưa rõ |
|---|---|---|
| Yêu cầu dịch vụ | Bên có quyền yêu cầu còn muốn nhận hàng không? | Không tự giao theo yêu cầu cũ |
| Hàng thay thế | Đã có kiện hoặc vận đơn thay thế được giao chưa? | Kiểm tra nguy cơ giao trùng |
| Bồi thường | Đã duyệt hay đã chi, chi cho ai, xử lý sau thu hồi theo chính sách nào? | Chuyển người có thẩm quyền quyết định, không tự thu hồi tiền |
| COD | Còn phải thu bao nhiêu, đã thu ở lần giao hoặc kênh nào? | Giữ khóa thu cho đến khi xác định số được thu |
| Người nhận và địa chỉ | Thông tin cũ còn hiệu lực và được phép sử dụng không? | Xác minh theo luồng liên hệ được phép |
| Phí và cam kết mới | Tái giao/hoàn có phát sinh phí, mốc xử lý mới không? | Cần quyết định theo chính sách được duyệt |

Các liên hệ với bên gửi hoặc người nhận trong quy trình phải do vai trò được phân công thực hiện qua kênh được phép. Hệ thống ghi nhận kết quả, người xác nhận, thời điểm và phạm vi đồng ý; không coi một ghi chú mơ hồ là quyết định cho mọi thay đổi.

### 4.5. Phê duyệt phương án và tạo công việc mới

Quyết định tối thiểu phải chỉ rõ:

- Kiện và hồ sơ khôi phục áp dụng.
- Phương án: tái giao, hoàn bên gửi hoặc phương án khác trong phạm vi cho phép.
- Căn cứ và người có quyền phê duyệt.
- Đích bàn giao, số COD được thu hoặc xác nhận không thu.
- Tác động tới bồi thường, phí và các hồ sơ liên quan; phần nào còn chờ tài chính xử lý.
- Điều kiện bắt đầu, người chịu trách nhiệm và hạn xử lý.

Nếu tái giao, tạo **nhiệm vụ hoặc lần giao mới**. Lần giao cũ đã kết thúc phải giữ nguyên. Nếu hoàn, tạo hành trình hoàn có từng lần bàn giao và bằng chứng nhận hoàn. Nếu người nhận không còn nhu cầu và bên gửi chưa cho quyết định, kiện tiếp tục được giữ có trách nhiệm, không tự chuyển sang tiêu hủy hay nhập hàng bán được.

## 5. Quy tắc chuyển trạng thái và bảo vệ tính đúng của dữ liệu

### 5.1. Bảng chuyển trạng thái khôi phục minh họa

| Trạng thái hiện tại | Sự kiện hoặc lệnh | Điều kiện | Kết quả được phép |
|---|---|---|---|
| Chưa có hồ sơ khôi phục | Báo phát hiện | Kiện liên quan đã có kết luận mất; chưa có hồ sơ mở cùng phạm vi | Tạo hồ sơ chờ xác minh |
| Chờ xác minh | Xác nhận đúng kiện | Có bằng chứng định danh và giữ kiện hợp lệ | Chờ quyết định |
| Chờ xác minh | Xác nhận không phải kiện đó | Có kết quả đối chiếu, người có quyền xác nhận | Đóng báo phát hiện sai, không mở hành trình kiện gốc |
| Chờ quyết định | Duyệt tái giao | Đủ điều kiện vận hành, quyền quyết định và COD đã rõ | Được tái giao |
| Chờ quyết định | Duyệt hoàn | Xác định đúng bên nhận hoàn và điều kiện hoàn | Được hoàn |
| Được tái giao | Bàn giao lên tuyến | Có nhiệm vụ mới và xác nhận hai bên theo quy trình | Đang thực hiện tái giao |
| Đang thực hiện tái giao | Có POD hợp lệ | Đúng kiện, đúng lần giao, đúng phạm vi giao và thu tiền | Ghi kết quả lần giao mới; chờ đối soát nếu còn tiền hoặc chứng từ |
| Được hoàn | Bên gửi nhận hoàn | Bằng chứng nhận hoàn hợp lệ | Đã hoàn vật lý; chờ đối soát nếu còn nghĩa vụ |
| Đã xong phần vật lý | Yêu cầu đóng hồ sơ | Các phần việc bắt buộc đã đối soát hoặc có cơ chế chuyển giao trách nhiệm được duyệt | Hoàn tất khôi phục |

POD là bằng chứng giao hàng, không phải chỉ tên của một trạng thái. BA cần xác định dữ liệu nào đủ làm POD theo từng dịch vụ: người nhận được phép, thời gian, số kiện nhận, xác nhận giao và thông tin thu hộ khi áp dụng. Không có một trường “đã ký” đơn lẻ nào tự chứng minh mọi nghĩa vụ đều hoàn thành.

Nếu bằng chứng cũ cho thấy trước kết luận mất kiện đã được giao thật, đó là **tranh chấp hoặc điều chỉnh kết luận tra soát**, không phải tái giao mặc định. Cần người có thẩm quyền đánh giá; hệ thống không được tự chọn sự kiện có thời gian mới nhất để giải quyết mâu thuẫn.

### 5.2. Bất biến cần đưa vào yêu cầu hệ thống

1. Một kiện vật lý chỉ có một vị trí giữ hiện hành đã được xác nhận; dữ liệu mâu thuẫn phải sinh ngoại lệ chứ không âm thầm ghi đè.
2. Một kiện chỉ có một phương án khôi phục đang có hiệu lực tại một thời điểm. Muốn đổi phải hủy hoặc thay thế có dấu vết phương án cũ.
3. Chưa xác minh và chưa duyệt phương án thì không được đưa kiện vào phân tuyến giao/hoàn thông thường.
4. Sự kiện mất, các lần giao cũ và giao dịch tiền cũ không bị xóa khi kiện được tìm thấy.
5. Thu hộ phải tham chiếu đúng nghĩa vụ được duyệt; không tự lấy số COD gốc nếu nghĩa vụ đã đổi.
6. Không đóng hồ sơ chỉ vì đã có một mã quét “tìm thấy”. Phải có kết quả xử lý và trách nhiệm cho phần việc còn lại.
7. Chỉ vai trò được phân quyền mới có thể quyết định phương án, thay số tiền được thu hoặc sửa kết luận; người quét thấy không mặc nhiên có các quyền này.

## 6. Quét trùng, sai thứ tự và mất kết nối

Các tình huống kỹ thuật này quan trọng vì chúng có thể tạo ra hai lệnh giao, hai lượt thu hộ hoặc làm sai trách nhiệm giữ kiện. BA chỉ cần đặc tả tác động nghiệp vụ và kết quả mong đợi, không cần sa vào lựa chọn công nghệ đồng bộ.

### Quét trùng do gửi lại

Thiết bị ghi sự kiện `F-301`, sau đó gửi lại cùng sự kiện ba lần vì chưa nhận phản hồi. Hệ thống phải nhận ra cùng định danh sự kiện, chỉ ghi một tác động nghiệp vụ, trả cùng kết quả xử lý và không tạo thêm hồ sơ hoặc nhiệm vụ.

Tuy nhiên, hai người quét cùng mã ở hai kho khác nhau không được mặc định là trùng chỉ vì cùng mã kiện. Đó có thể là mâu thuẫn nhãn hoặc vị trí. Cần giữ cả hai bản ghi, nhận diện xung đột và chờ xác minh. Chống xử lý lặp không có nghĩa là xóa mọi sự kiện giống nhau.

### Sự kiện đến sai thứ tự

Cần lưu riêng:

- Thời điểm nghiệp vụ được thiết bị ghi nhận.
- Thời điểm máy chủ tiếp nhận.
- Người, thiết bị và vị trí phát sinh.
- Loại sự kiện, mã sự kiện và hồ sơ/nhiệm vụ được tham chiếu.

Một bản ghi xuất kho được đồng bộ sau bản ghi tìm thấy không được tự làm kiện quay về trạng thái đang trung chuyển. Hệ thống kiểm tra nó thuộc nhiệm vụ nào, thời điểm nào và có còn hiệu lực không. Bản ghi được lưu để tra soát, nhưng ảnh hưởng lên trạng thái hiện hành phải qua quy tắc nghiệp vụ.

Không dùng duy nhất thời gian máy chủ nhận hay giờ trên thiết bị làm thứ tự đúng tuyệt đối. Nếu lệch giờ hoặc thiếu dữ liệu khiến không xác định được chuỗi, tạo ngoại lệ với người chịu trách nhiệm xử lý.

### Mất kết nối khi phát hiện

Trong mô hình minh họa, thiết bị được phép lưu tạm báo phát hiện và biên nhận giữ kiện tại chỗ. Tuy nhiên, nó **không được tự cấp quyền tái giao khi ngoại tuyến** vì chưa biết bồi thường, COD hoặc hàng thay thế đã thay đổi trên hệ thống trung tâm hay chưa.

Khi có mạng:

1. Đồng bộ các sự kiện với định danh ổn định.
2. Đối chiếu trạng thái hiện hành và hồ sơ đang mở.
3. Xác nhận kết quả tiếp nhận hoặc hiển thị ngoại lệ cần giải quyết.
4. Chỉ mở thao tác vận hành tiếp khi quyết định hợp lệ đã được xác nhận.

Nếu doanh nghiệp muốn cho phép một số thao tác ngoại tuyến khác, BA phải làm rõ phạm vi ủy quyền, giới hạn rủi ro và cách giải quyết xung đột, thay vì mặc định rằng mọi thao tác trực tuyến đều có thể chạy ngoại tuyến.

## 7. COD và bồi thường: không tự bù trừ

**Số COD trên vận đơn, tiền thực thu và tiền thực nộp là ba dữ kiện khác nhau.** Sau khi tìm thấy kiện, cần đối soát cả ba cùng các điều chỉnh được duyệt.

Ví dụ, số COD gốc là 180.000 đồng. Nếu chưa thu tiền và yêu cầu giao vẫn còn hiệu lực, người có quyền có thể phê duyệt lần giao mới thu 180.000 đồng. Nhưng nếu bên bán đã thu trực tiếp hoặc đã giao hàng thay thế có thu tiền, không thể tự thu thêm 180.000 đồng chỉ vì mã vận đơn cũ còn số tiền đó.

Một bảng đối soát đơn giản cần có:

| Trường | Câu hỏi nghiệp vụ |
|---|---|
| Mã nghĩa vụ thu hộ | Khoản phải thu nào đang được thực hiện? |
| Số phải thu đang có hiệu lực | Theo quyết định nào, có hiệu lực từ khi nào? |
| Lần giao thực hiện thu | Tiền được thu cùng kết quả giao nào? |
| Tiền đã thu | Ai thu, có bằng chứng nào? |
| Tiền đã nộp và bảng kê | Ai nộp, nộp ở đâu, được đối soát vào bảng kê nào? |
| Chênh lệch | Thiếu/thừa bao nhiêu, ai đang xử lý? |
| Liên kết bồi thường | Có ảnh hưởng tài chính cần phê duyệt riêng không? |

Trong ví dụ giả định không có phí được trừ vào tiền thu hộ, nếu nhân viên đã thu 180.000 đồng nhưng chỉ nộp 170.000 đồng thì chênh lệch thiếu là 10.000 đồng. Kết quả giao vật lý có thể vẫn hợp lệ nếu POD đầy đủ, nhưng hồ sơ tiền còn mở. Không sửa số “đã thu” thành 170.000 đồng để ép bảng kê cân.

Tương tự, “đã chi bồi thường” không mặc nhiên dẫn tới một trong hai kết luận “phải thu lại tiền” hay “được giữ kiện”. Cách xử lý phải dựa trên hợp đồng/chính sách đã được doanh nghiệp xác nhận và quyết định đúng thẩm quyền. Hệ thống ghi nhận khoản điều chỉnh hoặc hoàn trả nếu được duyệt; không tự đảo giao dịch đã chi chỉ vì nhận sự kiện tìm thấy kiện.

Khi tiền phải xử lý ở hệ thống khác, hồ sơ khôi phục cần lưu mã tham chiếu, người nhận việc và kết quả xác nhận, không chỉ một ghi chú “đã báo kế toán”.

## 8. Sản phẩm mẫu: tìm thấy một kiện của vận đơn giao một phần

### Dữ kiện giả định

- Đơn hàng `DH-482` có vận đơn `VD-482`, gồm hai kiện `K-A` và `K-B`.
- Dịch vụ trong ví dụ cho phép giao từng kiện. COD đã được phê duyệt phân bổ: `K-A` là 120.000 đồng, `K-B` là 180.000 đồng, tổng 300.000 đồng.
- Ngày 04/06, lần giao `LG-01` đã giao `K-A`, có POD; 120.000 đồng đã thu và đối soát đủ. `K-B` không được ghi nhận giao trong lần này.
- Ngày 06/06, `K-B` được kết luận mất trong hồ sơ `ML-29`. Khoản bồi thường giả định 400.000 đồng đã được duyệt nhưng **chưa chi**. COD 180.000 đồng của `K-B` bị tạm khóa.
- Ngày 07/06, kho `K02` phát hiện kiện có nhãn `K-B`. Chưa có vận đơn hàng thay thế theo kết quả đối chiếu tại thời điểm xử lý.
- Ví dụ dùng ngày/tháng trong cùng một năm và cùng múi giờ vận hành. Số tiền bồi thường không được suy ra từ COD.

### Nhật ký liên quan

| Mã bản ghi | Thời điểm nghiệp vụ | Thời điểm nhận | Nội dung |
|---|---|---|---|
| `S-210` | 05/06 16:40 | 07/06 09:10 | Quét dỡ chuyến cũ của `K-B` tại `K02`, lưu trên thiết bị bị mất mạng |
| `F-301` | 07/06 08:45 | 07/06 08:46 | Báo tìm thấy `K-B` tại vị trí hàng lệch tuyến, tiếp nhận giữ kiện |
| `F-301` gửi lại | 07/06 08:45 | 07/06 08:47 | Cùng định danh, cùng nội dung do thiết bị gửi lại |
| `V-302` | 07/06 09:30 | 07/06 09:30 | Xác minh đúng kiện, bao bì đủ điều kiện xử lý tiếp; xác nhận người giữ tại `K02` |

`S-210` bổ sung dấu vết trước kết luận mất nhưng không tự tạo một lần nhập kho mới ở ngày 07/06. Bản gửi lại `F-301` không tạo hồ sơ thứ hai. `V-302` là căn cứ xác minh hiện trạng, không phải bằng chứng để tự dựng lại toàn bộ trách nhiệm của khoảng thất lạc.

### Phương án được duyệt trong ví dụ

Sau đối chiếu, bên có quyền yêu cầu vẫn muốn giao `K-B`; người có thẩm quyền duyệt tái giao và bộ phận tài chính ghi nhận hủy khoản bồi thường đã duyệt nhưng chưa chi theo chính sách giả định của ca này. Việc hủy phải được xác nhận, có tham chiếu, không chỉ dừng ở gửi yêu cầu.

Quyết định `QD-58` cho phép:

- Giữ nguyên kết quả `K-A` và lần giao `LG-01`.
- Tạo lần giao mới `LG-02`, phạm vi chỉ có `K-B`.
- Cho phép thu đúng 180.000 đồng của nghĩa vụ còn lại; không thu lại 120.000 đồng của `K-A`.
- Bàn giao `K-B` từ `K02` lên tuyến theo bảng kê mới, có xác nhận nhận kiện.
- Giữ liên kết `ML-29` với hồ sơ khôi phục, ghi nhận kết quả “tìm thấy sau kết luận mất”.

Nếu `LG-02` giao thành công, POD phải xác nhận đúng `K-B`. Báo cáo có thể thể hiện vận đơn đã hoàn tất giao sau khôi phục, nhưng không được biến `LG-01` thành một lần giao đủ cả hai kiện. Việc đã từng giao một phần và từng kết luận mất vẫn tra cứu được.

### Sản phẩm đầu ra hoàn chỉnh của nhánh giao thành công

Với nhánh chính, giả định ngày 08/06 bộ phận giao nhận giao đúng kiện, thu và nộp đủ tiền; tài chính xác nhận đã hủy khoản bồi thường chưa chi. Bảng sau là bản ghi kết quả yêu cầu BA có thể bàn giao cho vận hành và kiểm thử. Các mã bổ sung chỉ dùng trong ví dụ này.

| Thành phần | Kết quả phải lưu và quan sát được |
|---|---|
| Phạm vi | Hồ sơ khôi phục `KP-29` chỉ áp dụng `K-B`, liên kết `DH-482`, `VD-482` và `ML-29`; `K-A` không được mở lại |
| Phát hiện và xác minh | `F-301` có một tác động nghiệp vụ dù gửi lại; `V-302` xác nhận đúng kiện, tình trạng và người giữ tại `K02`; `S-210` chỉ bổ sung dấu vết cũ |
| Quyết định | `QD-58` cho tái giao `K-B`, thu 180.000 đồng, có người duyệt và thời điểm hiệu lực; quyết định chưa hiệu lực thì chưa được xuất |
| Bàn giao mới | Bảng kê hàng `BG-58` ghi `K-B`, bên giao `K02`, nhân viên nhận tuyến và xác nhận nhận; nhiệm vụ `LG-02` liên kết quyết định này |
| Kết quả vật lý | POD `POD-02` của `LG-02` xác nhận ngày 08/06 đã giao đúng `K-B` cho người được phép nhận, có bằng chứng và thông tin thu tiền hợp lệ |
| COD | Nghĩa vụ của `K-B`: được thu 180.000 đồng, thực thu 180.000 đồng tại `LG-02`, thực nộp 180.000 đồng trong bảng kê tiền `BK-08`, chênh lệch 0 đồng; 120.000 đồng của `K-A` giữ nguyên |
| Bồi thường | Khoản 400.000 đồng của `ML-29` được xác nhận hủy trước chi theo `QD-58`; lưu tham chiếu xác nhận tài chính, không ghi một khoản thu hồi tiền vì chưa từng chi |
| Đóng và báo cáo | Khi bằng chứng, tiền và các phần việc bắt buộc đều đủ, `KP-29` hoàn tất; vận đơn hoàn tất giao hai kiện; `LG-01` vẫn chỉ ghi giao `K-A`, lịch sử `ML-29` vẫn thể hiện đã từng kết luận mất `K-B` |

Ba lựa chọn thiết kế quan trọng:

1. **Phạm vi theo kiện, không theo cả đơn:** bảo vệ POD và 120.000 đồng đã đối soát của `K-A`, đồng thời cho phép tổng hợp vận đơn đủ hai kiện sau `LG-02`.
2. **Quyết định và lần giao mới có liên kết:** xác định được căn cứ xuất kho, người chịu trách nhiệm và POD của lần khôi phục, không sửa ngược lần giao cũ.
3. **Đóng theo nhiều nghĩa vụ:** bảng kê hàng chứng minh chuyển quyền giữ kiện, bảng kê tiền chứng minh nộp COD; xác nhận hủy bồi thường giải quyết một phần việc khác. Không một chứng từ nào thay thế toàn bộ ba nhóm bằng chứng.

Tiêu chí nghiệm thu gắn trực tiếp với sản phẩm:

- **Cho trước** `K-B` mới được xác minh nhưng `QD-58` chưa hiệu lực, **khi** yêu cầu xuất lên tuyến, **thì** bị chặn và không tạo bàn giao hợp lệ; hệ thống chỉ rõ điều kiện phê duyệt còn thiếu.
- **Cho trước** `QD-58` đã hiệu lực và `K-A` đã hoàn tất, **khi** tạo `LG-02`, **thì** chỉ có `K-B` với COD 180.000 đồng; không sửa `LG-01` hoặc tạo lại khoản thu 120.000 đồng.
- **Cho trước** đã có `POD-02`, `BK-08` cân đủ và xác nhận hủy bồi thường, **khi** đóng `KP-29`, **thì** hồ sơ hoàn tất và tra cứu vẫn thấy cả kết luận mất lẫn chuỗi khôi phục.

### Nếu xảy ra chênh lệch tiền

Giả sử `LG-02` thu đủ 180.000 đồng nhưng bảng kê nộp tiền xác nhận 170.000 đồng, chênh lệch thiếu 10.000 đồng phải có hồ sơ xử lý riêng. Trạng thái vật lý của `K-B` là đã giao; không kéo lùi kiện về “đang giao” để giữ việc tiền mở.

Hồ sơ khôi phục chỉ được đóng hoàn toàn khi phần việc bắt buộc đã xong. Nếu doanh nghiệp cho phép đóng phần vận hành trước phần tài chính, phải thể hiện rõ hai trạng thái đóng khác nhau và trách nhiệm đang tiếp tục ở đâu. Không được báo “hoàn tất toàn bộ” khi 10.000 đồng còn chưa xử lý.

## 9. Thông tin BA cần đặc tả và quyền thao tác

### Hồ sơ khôi phục tối thiểu

- Mã hồ sơ, mã kiện, vận đơn, đơn hàng và hồ sơ mất liên quan.
- Sự kiện phát hiện; thời điểm nghiệp vụ/tiếp nhận; người, thiết bị và vị trí.
- Bằng chứng định danh, tình trạng và giữ kiện; kết quả xác minh.
- Phương án hiện hành, phiên bản quyết định, căn cứ, người duyệt và hiệu lực.
- Nhiệm vụ giao/hoàn mới; từng lần bàn giao; POD hoặc bằng chứng nhận hoàn.
- Nghĩa vụ COD, các giao dịch thu/nộp, bảng kê và chênh lệch.
- Trạng thái bồi thường và xác nhận xử lý ở hệ thống liên quan.
- Chủ việc hiện tại, hạn xử lý, lý do chờ và lịch sử thay đổi.

Dữ liệu ảnh, thông tin người nhận và tiền chỉ hiển thị cho vai trò có nhu cầu công việc. Không cần công khai toàn bộ hồ sơ bồi thường trên màn hình quét kho; nhân viên kho cần biết kiện được giữ hay được xuất, phương án hiện hành và nhiệm vụ tiếp theo.

### Phân công minh họa

| Vai trò | Được làm | Không được tự làm |
|---|---|---|
| Nhân viên kho | Báo phát hiện, tiếp nhận giữ, ghi tình trạng và bàn giao được giao | Sửa kết luận mất, quyết định bồi thường hoặc tự cho tái giao |
| Điều phối/tra soát | Đối chiếu hành trình, tổng hợp bằng chứng, đề xuất phương án | Tự sửa tiền đã thu để khớp bảng kê |
| Người duyệt nghiệp vụ | Chọn phương án trong hạn mức thẩm quyền | Bỏ qua điều kiện quyền xử lý hàng hoặc phê duyệt ngoài hạn mức |
| Nhân viên giao nhận | Nhận nhiệm vụ mới, thực hiện giao/hoàn, ghi POD và tiền thực thu | Dùng nhiệm vụ cũ đã hủy hoặc tự đổi COD |
| Tài chính/đối soát | Xác nhận tiền, điều chỉnh/bồi thường theo phê duyệt | Thay thế bằng chứng bàn giao vật lý bằng một bút toán |

Nếu một người kiêm nhiều vai trò, hệ thống vẫn phải lưu người thao tác và quyền đã dùng. Việc phân tách người đề xuất/người duyệt, nếu là yêu cầu kiểm soát của doanh nghiệp, cần trở thành điều kiện thực thi chứ không chỉ là mô tả trong tài liệu.

## 10. Tiêu chí nghiệm thu theo rủi ro vận hành

Các tiêu chí dưới đây dùng mô hình giả định trong bài. Khi đưa vào dự án, BA phải thống nhất tên trạng thái, quyền và căn cứ tương ứng với quy trình thực tế.

| Tình huống | Khi thực hiện | Kết quả phải quan sát được |
|---|---|---|
| Phát hiện kiện đã kết luận mất | Nhân viên hợp lệ gửi `F-301` | Có hồ sơ chờ xác minh và vị trí giữ; không có lệnh giao tự động |
| Gửi lại cùng sự kiện | Hệ thống nhận thêm `F-301` với cùng nội dung | Không thêm tác động nghiệp vụ hoặc hồ sơ; trả kết quả đã tiếp nhận |
| Cùng mã sự kiện nhưng nội dung khác | Bản gửi lại thay đổi vị trí hoặc mã kiện | Không âm thầm ghi đè; báo xung đột và giữ dấu vết để xử lý |
| Hai kho cùng báo đang giữ một kiện | Nhận hai báo phát hiện độc lập | Gắn ngoại lệ vị trí; không cấp hai phương án xuất kho song song |
| Chưa xác minh danh tính | Người dùng yêu cầu đưa lên tuyến | Bị chặn, nêu điều kiện thiếu và nơi xử lý |
| Sự kiện cũ đến muộn | Nhận `S-210` sau `F-301` | Lưu dấu vết đúng thời điểm; không làm mất vị trí giữ hiện tại hoặc tự tạo nhiệm vụ |
| Thiết bị ngoại tuyến | Nhân viên lưu báo phát hiện | Lưu tạm theo phạm vi cho phép; không tự mở quyền tái giao; khi đồng bộ có kết quả xác nhận |
| Kiện thuộc vận đơn giao một phần | Duyệt tái giao `K-B` | Chỉ tạo nhiệm vụ cho `K-B`, giữ nguyên POD và tiền của `K-A` |
| Bồi thường đã chi | Nhân viên quét tìm thấy | Không tự đảo khoản chi, không tự giải phóng kiện; chuyển quyết định đúng thẩm quyền |
| Đổi phương án sau phê duyệt | Chuyển từ tái giao sang hoàn | Vô hiệu hóa nhiệm vụ cũ chưa thực hiện; nếu kiện đã bàn giao lên tuyến thì mở xử lý thu hồi/đổi hướng có xác nhận, không chỉ đổi nhãn trạng thái |
| Thu đúng nhưng nộp thiếu | Thu 180.000 đồng, nộp 170.000 đồng | Ghi thiếu 10.000 đồng, giữ nguyên chứng từ thực thu và trạng thái đã giao hợp lệ |
| Giao lại không thành công | `LG-02` không giao được | Ghi kết quả đúng lần giao mới, tiếp tục phương án xử lý; không tự kết luận mất lần nữa |
| Đóng hồ sơ | Còn thiếu bằng chứng nhận hoàn hoặc xử lý tiền bắt buộc | Chặn đóng toàn bộ, chỉ rõ việc còn thiếu và người chịu trách nhiệm |
| Tra cứu lịch sử | Mở vận đơn sau hoàn tất | Thấy kết luận mất, sự kiện tìm thấy, quyết định, lần giao mới và kết quả tiền; không mất dấu vết cũ |

Một ca kiểm thử chỉ kiểm tra nhãn cuối “đã giao” là chưa đủ. Cần kiểm tra cả tác động không được xảy ra: không tạo thêm nhiệm vụ, không thu hai lần, không đảo tiền và không xóa kết luận cũ.

## 11. Theo dõi hiệu quả mà không làm đẹp số liệu

Có thể theo dõi các khoảng thời gian riêng:

- Từ phát hiện đến xác minh đúng kiện.
- Từ xác minh đến có quyết định được duyệt.
- Từ phê duyệt đến bàn giao vào hành trình mới.
- Từ phát hiện đến kết quả vật lý cuối cùng.
- Từ kết quả vật lý đến hoàn tất đối soát tiền/chứng từ.

Mỗi chỉ số phải có định nghĩa mốc đầu, mốc cuối, cách xử lý chờ khách hàng và dữ liệu đến muộn. Không tự đặt lại thời gian tiếp nhận ban đầu để làm cam kết giao cũ trông như chưa vi phạm. Nếu có cam kết tái giao mới, lưu riêng để đo được cả chất lượng dịch vụ ban đầu và hiệu quả khôi phục.

Báo cáo nên tách:

- Số kiện từng được kết luận mất trong kỳ.
- Số kiện trong nhóm đó được tìm thấy, theo thời điểm phát hiện hoặc kỳ kết luận đã xác định rõ.
- Số kiện đã tái giao, đã hoàn và còn chờ quyết định.
- Số hồ sơ còn tiền hoặc chứng từ chưa đối soát.

Không trừ lùi một kiện khỏi số sự cố mất lịch sử chỉ vì đã khôi phục, trừ khi có quy trình điều chỉnh báo cáo được duyệt và giải thích rõ. Tìm thấy kiện không tự chứng minh ai đã gây mất hoặc ai phải chịu tiền; trách nhiệm cần căn cứ chuỗi bàn giao và kết quả tra soát.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Quét thấy kiện rồi xóa kết luận mất | Nhầm sự kiện mới với sửa sai dữ liệu cũ; làm mất căn cứ bồi thường và sai báo cáo sự cố | Sai: xóa `ML-29` → Đúng: giữ kết luận, liên kết hồ sơ khôi phục và kết quả tìm thấy |
| Mở lại cả đơn hoặc sửa lần giao cũ | Gộp phạm vi đơn, vận đơn, kiện và lần giao; có thể giao và thu lại phần đã xong | Sai: đưa cả `K-A`, `K-B` vào `LG-01` → Đúng: chỉ tạo `LG-02` cho `K-B`, tính lại trạng thái tổng hợp |
| Chọn bản nhận muộn nhất làm vị trí hiện tại | Thời điểm máy chủ nhận không chứng minh quyền giữ; hai báo độc lập có thể là nhãn trùng | Sai: bỏ bản báo ở kho trước → Đúng: lưu cả hai, kiểm tra bằng chứng, mở ngoại lệ và chặn xuất song song; chỉ khử tác động lặp khi đúng cùng định danh sự kiện và nội dung |
| Cho tái giao ngay từ thiết bị mất mạng | Chưa kiểm tra quyết định, hàng thay thế và nghĩa vụ hiện hành; có nguy cơ giao trùng | Sai: lưu tạm rồi tự sinh quyền xuất → Đúng: chỉ ghi phát hiện/giữ kiện trong phạm vi cho phép, đồng bộ và nhận quyết định hợp lệ trước khi xuất |
| Bật lại COD gốc của toàn vận đơn | Nhầm tiền trên nhãn với nghĩa vụ còn hiệu lực; thu lại tiền đã thu hoặc đã thanh toán kênh khác | Sai: thu 300.000 đồng của `VD-482` → Đúng: dùng khoản 180.000 đồng của `K-B` được duyệt cho `LG-02` |
| Tự đảo bồi thường khi tìm thấy hoặc bù vào COD | Điều kiện tiền và quyền xử lý hàng không suy ra từ vị trí vật lý; đối soát mất dấu giao dịch thực | Sai: giảm COD bằng tiền bồi thường → Đúng: giữ nguyên thu/nộp, yêu cầu quyết định tài chính riêng và lưu xác nhận thực hiện |
| Đóng toàn bộ chỉ vì có POD | Giao vật lý không chứng minh đã nộp đủ tiền hoặc xử lý xong bồi thường | Sai: sửa thực thu thành 170.000 đồng cho cân → Đúng: giữ thực thu 180.000 đồng, nộp 170.000 đồng, mở thiếu 10.000 đồng và chặn đóng toàn bộ khi còn nghĩa vụ bắt buộc |

## Bài thực hành

Bốn bài độc lập, không cộng dồn dữ kiện. Với bài 2–4, dùng tình huống `DH-482` ở mục 8 và chỉ thay đổi đúng dữ kiện đã nêu trong từng bài. Mọi quyền và chính sách đều là giả định của bài, không phải quy định pháp lý chung.

### Bài 1 — Khoanh phạm vi khôi phục

Đơn `DH-610` có vận đơn `VD-610` gồm `K-C` và `K-D`; dịch vụ cho phép giao từng kiện, COD lần lượt 100.000 và 200.000 đồng. `LG-10` đã giao `K-C`, POD hợp lệ và 100.000 đồng đã đối soát đủ. `K-D` đã kết luận mất, nay xác minh đúng kiện tại kho, chưa có hàng thay thế và chưa có bồi thường. Quyết định `QD-61` có hiệu lực cho tái giao riêng `K-D`, thu 200.000 đồng; lần giao mới chưa được tạo.

**Đầu ra:** Viết bảng bốn dòng theo đơn hàng, vận đơn, kiện và lần giao, nêu phần giữ nguyên/phần được thay đổi; chỉ rõ phạm vi và COD của nhiệm vụ mới, cùng một điều kiện để vận đơn được tổng hợp hoàn tất giao.

### Bài 2 — Hai kho báo cùng mã kiện

Khi đồng bộ báo phát hiện `F-301` tại `K02`, một thiết bị khác gửi sự kiện độc lập `F-410` báo đang giữ `K-B` tại `K03`, có ảnh bao bì khác. `F-410` được máy chủ nhận muộn hơn; chưa xác minh kiện thực tế ở cả hai điểm. Điều phối muốn chọn bản nhận muộn hơn làm vị trí hiện tại.

**Đầu ra:** Nêu có được chọn như vậy không; liệt kê bằng chứng cần giữ/bổ sung; viết quyết định vận hành, trạng thái cần giữ, vai trò nhận xử lý và một tiêu chí nghiệm thu kiểm tra được việc không tạo hai hành trình.

### Bài 3 — Bồi thường đã chi trước khi ra quyết định

Trước khi duyệt `QD-58`, tài chính xác nhận khoản bồi thường 400.000 đồng của `ML-29` thực tế đã chi, thay cho dữ kiện chưa chi ở mục 8. `K-B` đã xác minh nguyên vẹn tại `K02`, nhưng chưa có phương án được duyệt cho hàng thu hồi. Người kho muốn xuất tái giao ngay.

**Đầu ra:** Phân loại các thao tác được làm và phải chặn; ghi trạng thái vật lý, khôi phục, bồi thường và COD cần giữ; chỉ rõ vai trò xử lý tiếp cùng một tiêu chí nghiệm thu không cho tự đảo tiền hoặc tự xuất hàng.

### Bài 4 — Đóng phần giao nhưng còn chênh lệch COD

Trong một nhánh độc lập, `QD-58` đã hiệu lực, khoản bồi thường chưa chi đã được hủy và có xác nhận. `LG-02` đã giao đúng `K-B`, POD hợp lệ, thu 180.000 đồng nhưng bảng kê tiền xác nhận nộp 170.000 đồng; không có phí được trừ hoặc khoản điều chỉnh khác. `K-A` giữ kết quả hoàn tất như mục 8. Chính sách giả định cho phép đánh dấu xong phần giao nhưng không cho đóng toàn bộ hồ sơ khi thiếu tiền chưa xử lý.

**Đầu ra:** Tính chênh lệch và chiều thiếu/thừa; quyết định trạng thái giao của vận đơn và trạng thái toàn bộ hồ sơ; liệt kê chứng từ cần liên kết, vai trò xử lý tiếp và một tiêu chí nghiệm thu khi người dùng yêu cầu đóng hồ sơ.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Bảng phạm vi có thể viết như sau:

| Đối tượng | Kết quả đúng |
|---|---|
| Đơn `DH-610` | Giữ nguyên định danh và kết quả phần đã giao; không tạo lại toàn bộ nhu cầu mua bán |
| Vận đơn `VD-610` | Còn phần `K-D` cần giao; chỉ tổng hợp hoàn tất giao khi cả `K-C`, `K-D` có kết quả giao hợp lệ |
| Kiện | `K-C` và 100.000 đồng giữ nguyên; `K-D` được triển khai phương án tái giao theo `QD-61` |
| Lần giao | `LG-10` không sửa; tạo lần giao mới chỉ có `K-D`, COD 200.000 đồng, liên kết `QD-61` |

Không thu 300.000 đồng lần nữa vì 100.000 đồng của `K-C` đã hoàn tất. Quyết định có hiệu lực mới cho phép bắt đầu hành trình tiếp, chưa chứng minh đã giao xong `K-D`.

**Bài 2.** Không chọn theo bản nhận muộn hơn. Giữ cả hai báo phát hiện với định danh riêng, ảnh, thời điểm nghiệp vụ/tiếp nhận, người, thiết bị và địa điểm; bổ sung đối chiếu nhãn, tình trạng, biên nhận giữ kiện và xác nhận thực tế ở hai kho. Điều phối/tra soát phối hợp người giữ tại `K02` và `K03` giải quyết mâu thuẫn định danh/vị trí. Giữ hồ sơ ở diện chờ xác minh có ngoại lệ, không tự kết luận một vị trí duy nhất khi chưa đủ căn cứ. Trong lúc chưa giải quyết, chặn xuất tuyến tự động để không tạo hai hành trình cho một mã kiện. Tiêu chí: cho trước ngoại lệ còn mở, khi nhận `F-410` hoặc yêu cầu phân tuyến, không có nhiệm vụ giao được sinh từ hai báo này. Đây không phải gửi lại cùng sự kiện nên không được xóa một bản như quét trùng.

**Bài 3.** Được tiếp nhận giữ, xác minh danh tính và tình trạng, cập nhật bằng chứng và chuyển người phụ trách quyết định cùng tài chính. Chặn tự tái giao và tự đảo bồi thường. Vật lý vẫn là đang giữ tại `K02`; khôi phục chờ quyết định; bồi thường đã chi chờ phương án được duyệt; COD tạm khóa. Cần phương án đúng thẩm quyền về quyền xử lý kiện, nghĩa vụ dịch vụ và ảnh hưởng tài chính trước khi mở hành trình. Tình trạng nguyên vẹn chỉ giải quyết điều kiện vật lý, không giải quyết điều kiện quyền xử lý. Tiêu chí: khi người kho yêu cầu xuất mà chưa có quyết định, bị chặn với lý do rõ ràng, khoản đã chi không thay đổi và yêu cầu được chuyển người duyệt nghiệp vụ/tài chính.

**Bài 4.** Chênh lệch thiếu là 180.000 − 170.000 = 10.000 đồng. Có thể ghi hoàn tất phần giao vì POD của `K-B` hợp lệ và `K-A` đã giao hợp lệ; không còn phần hàng phải giao trong phạm vi bài. Chưa được đóng toàn bộ hồ sơ do nghĩa vụ tiền bắt buộc còn mở. Liên kết POD, chứng từ thu 180.000 đồng, bảng kê nộp 170.000 đồng, hồ sơ chênh lệch và xác nhận hủy bồi thường. Giao tài chính/đối soát xử lý với người có trách nhiệm nộp, có chủ việc và hạn xử lý. Tiêu chí: khi yêu cầu đóng toàn bộ, hệ thống chặn và nêu thiếu 10.000 đồng cùng người nhận việc, nhưng không kéo lùi trạng thái đã giao hoặc sửa tiền thực thu. Kết quả giao, đối soát và toàn bộ hồ sơ phải trình bày riêng vì chúng chứng minh những nghĩa vụ khác nhau.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tìm thấy kiện không có nghĩa kết luận mất trước đó phải bị xóa?
2. Một lần quét thấy mã và một bằng chứng bàn giao khác nhau ở điểm nào?
3. Vì sao bản gửi lại cùng sự kiện và hai sự kiện độc lập cùng mã kiện cần được xử lý khác nhau?
4. Có POD của lần giao khôi phục thì có thể mặc định bồi thường và COD đều đã xong không? Vì sao?
5. Nếu POD cũ đến muộn cho thấy kiện đã giao trước kết luận mất, có nên tự tạo lần tái giao không?
6. Khi phải cấp vận đơn phục hồi mới, cần giữ những liên kết nào để không biến thành hai kiện vật lý?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Kết luận mất đã có căn cứ và có thể đã tạo bồi thường, hàng thay thế hoặc thay đổi COD. Sự kiện tìm thấy là diễn biến mới; phải nối lịch sử khôi phục để giải thích các quyết định cũ và mới, không làm sai báo cáo lịch sử.
2. Lần quét chứng minh có một thao tác đọc mã ở một thời điểm/vị trí theo dữ liệu ghi nhận; chưa mặc nhiên chứng minh đúng kiện hoặc hai bên đã nhận bàn giao. Bằng chứng bàn giao cần xác định kiện, bên giao/nhận và xác nhận theo quy trình để quy trách nhiệm giữ.
3. Gửi lại đúng cùng định danh và nội dung chỉ được có một tác động nghiệp vụ. Hai sự kiện độc lập phải được giữ và đánh giá riêng vì có thể bộc lộ nhãn trùng hay mâu thuẫn quyền giữ; gộp chúng sẽ che mất ngoại lệ.
4. Không. POD hợp lệ chứng minh phạm vi giao và thông tin thực thu theo dịch vụ; không tự chứng minh tiền đã nộp đủ hoặc khoản bồi thường đã xử lý. Cần đối soát bảng kê và xác nhận tài chính riêng.
5. Không. Đây là bằng chứng mâu thuẫn với kết luận tra soát hoặc định danh kiện; chuyển người có thẩm quyền đánh giá và giữ dấu vết. Tự tái giao có thể gây giao trùng và thu trùng trước khi mâu thuẫn được giải quyết.
6. Giữ mã kiện gốc, vận đơn cũ, vận đơn phục hồi, hồ sơ mất/khôi phục và quyết định cho phép, đồng thời nối nhiệm vụ mới với các liên kết đó. Nhãn hoặc mã khai thác mới phải truy ra cùng một kiện, để kiểm kê và tổng hợp không đếm thành hai đơn vị vật lý.

</details>

## Checklist nghiệm thu

- [ ] Phạm vi khôi phục chỉ rõ mã kiện, vận đơn, đơn hàng và lần giao; thử tìm thấy một kiện không mở lại kiện đã giao cùng đơn.
- [ ] Từ báo phát hiện chưa xác minh, thử yêu cầu phân tuyến và xác nhận bị chặn với điều kiện còn thiếu.
- [ ] Có bằng chứng định danh, vị trí và người giữ; hai kho báo cùng mã phải tạo ngoại lệ thay vì tự chọn bản nhận muộn.
- [ ] Gửi lại cùng mã sự kiện/cùng nội dung không sinh thêm hồ sơ hoặc nhiệm vụ; cùng mã nhưng khác nội dung không âm thầm ghi đè.
- [ ] Sự kiện cũ đến muộn được lưu với hai mốc thời gian và không tự làm lùi vị trí hoặc kích hoạt nhiệm vụ đã hết hiệu lực.
- [ ] Thiết bị ngoại tuyến chỉ ghi trong phạm vi cho phép; thử xuất khi chưa đồng bộ/phê duyệt và xác nhận không được tự tái giao.
- [ ] Quyết định hiện hành xác định phương án, người duyệt, hiệu lực, đích bàn giao và COD; đổi phương án vô hiệu nhiệm vụ cũ có dấu vết.
- [ ] Lần giao khôi phục có nhiệm vụ, bàn giao và POD riêng; kết quả lần giao cũ và hồ sơ mất vẫn tra cứu được.
- [ ] COD được phép thu, thực thu, thực nộp và bảng kê tách biệt; ca nộp thiếu 10.000 đồng không sửa thực thu hay lùi trạng thái giao.
- [ ] Bồi thường đã duyệt/chưa chi và đã chi có nhánh xử lý đúng thẩm quyền; quét tìm thấy không tự đảo hoặc bù trừ tiền.
- [ ] Yêu cầu đóng toàn bộ bị chặn khi còn nghĩa vụ bắt buộc; nếu đóng phần vận hành trước, hiển thị riêng phần tài chính và chủ việc còn mở.
- [ ] Ảnh, thông tin người nhận và chi tiết bồi thường chỉ hiện cho vai trò cần dùng; màn hình kho không lộ hồ sơ tài chính ngoài phạm vi công việc.

## Kết luận

Khôi phục sau kết luận mất là đưa **đúng kiện** trở lại một **hành trình được phép**, có **người chịu trách nhiệm** và **nghĩa vụ tiền rõ ràng**. Thiết kế tốt giữ nguyên lịch sử, xử lý từng kiện và từng lần giao, chống tác động lặp từ dữ liệu đồng bộ, đồng thời buộc các điểm quyết định quan trọng phải có căn cứ. Tìm thấy kiện là điểm bắt đầu của xử lý khôi phục, không phải dấu hiệu mọi việc đã kết thúc.

## Tài liệu tham khảo

Các chuẩn truy xuất dưới đây hỗ trợ thiết kế dấu vết và bằng chứng; chúng không tự quyết định quyền xử lý hàng, thu hồi bồi thường hoặc số COD. Các quyết định đó vẫn phải đối chiếu hợp đồng, chính sách đã được doanh nghiệp xác nhận và thẩm quyền áp dụng.

1. [GS1 — EPCIS Standard](https://ref.gs1.org/standards/epcis/): Tra cứu cấu trúc sự kiện truy xuất, thời điểm sự kiện/ghi nhận và dữ liệu liên quan để mô tả phát hiện, vị trí và lịch sử bàn giao kiện.
2. [GS1 — Core Business Vocabulary (CBV)](https://ref.gs1.org/standards/cbv/): Tra cứu ngữ nghĩa bước nghiệp vụ và tình trạng đối tượng khi chuẩn hóa sự kiện; tránh đồng nhất một mã trạng thái truy xuất với quyết định cho phép tái giao.
3. [GS1 — Global Traceability Standard](https://www.gs1.org/standards/traceability): Tra cứu các sự kiện theo dõi và dữ liệu truy xuất cần trao đổi giữa các bên, làm cơ sở kiểm tra chuỗi giữ kiện, khoảng trống bằng chứng và liên kết khi khôi phục.
