# Theo dõi tiến độ qua dòng chảy công việc và trở ngại thực tế

> **Trọng tâm bài học:** Đọc tiến độ qua công việc thực sự đi tới người dùng, hàng đợi và điều kiện đang cản trở việc hoàn tất, thay vì phần trăm hoạt động của từng người. **Nguyên tắc cốt lõi:** Giữ rõ ranh giới bắt đầu–hoàn tất, không loại việc bị chặn khỏi phép đo và biến tín hiệu dòng chảy thành quyết định có đầu mối, bằng chứng cùng mốc kiểm tra lại.

## Mục tiêu học tập

Trong quản lý sản phẩm, theo dõi tiến độ nhằm trả lời ba câu hỏi: giá trị nào đang tiến gần hơn tới người dùng, điều gì đang cản trở việc đó, và nhóm cần quyết định gì tiếp theo. Một danh sách mọi người đã làm gì chưa đủ để trả lời ba câu hỏi này.

Sau bài học, bạn có thể:

- Mô tả dòng chảy từ khi nhận một nhu cầu đến khi một thay đổi thực sự đến được với người dùng.
- Đọc bảng công việc theo tuổi việc, hàng đợi, lượng việc đang làm và trở ngại, thay vì chỉ nhìn phần trăm hoàn thành.
- Phân biệt dữ kiện, dự báo và cam kết khi trao đổi tiến độ.
- Đề xuất hành động gỡ nút thắt và phân định vai trò phối hợp giữa PM, kỹ thuật, thiết kế, kiểm thử mà không biến việc theo dõi thành kiểm soát cá nhân.
- Liên kết thông tin giao hàng với giả thuyết sản phẩm, phạm vi ra mắt và quyết định điều chỉnh lộ trình.

Các số liệu, ngưỡng và tình huống trong bài đều là ví dụ giả định để thực hành. Chúng không phải định mức áp dụng cho mọi nhóm.

## 1. Tiến độ sản phẩm cần được nhìn ở nhiều tầng

Một nhóm có thể hoàn thành nhiều đầu việc nhưng vẫn chưa giúp người dùng giải quyết vấn đề. Ngược lại, nhóm có thể giảm phạm vi, phát hành ít chức năng hơn và kiểm chứng được giả thuyết quan trọng sớm hơn. Vì vậy, người quản lý sản phẩm cần phân biệt những tầng thông tin sau.

| Tầng quan sát | Câu hỏi chính | Bằng chứng phù hợp |
|---|---|---|
| Vấn đề và giả thuyết | Ta có hiểu đúng nhu cầu và cách tạo giá trị không? | Quan sát, phản hồi, kết quả thử nghiệm, giả định đã được xác nhận hoặc bác bỏ |
| Dòng chảy thực hiện | Công việc có đi từ bắt đầu đến hoàn tất một cách ổn định không? | Lịch sử chuyển trạng thái, tuổi việc, hàng đợi, thời gian chờ, trở ngại |
| Khả năng ra mắt | Người dùng mục tiêu đã tiếp cận được phần thay đổi chưa? | Kết quả nghiệm thu, phạm vi triển khai, khả năng hỗ trợ và theo dõi sau phát hành |
| Kết quả sản phẩm | Hành vi hoặc trải nghiệm cần cải thiện đã thay đổi chưa? | Chỉ số kết quả, chỉ số bảo vệ chất lượng và phản hồi trong thời gian quan sát đã định |

Bài học tập trung vào dòng chảy thực hiện và trở ngại. Tuy nhiên, dữ liệu ở tầng này chỉ hữu ích khi nối được với các tầng còn lại. “Đã phát hành 8 hạng mục” là thông tin về đầu ra; nó chưa chứng minh giả thuyết sản phẩm đúng.

### Ví dụ xuyên suốt

Giả sử một ứng dụng đặt lịch lớp học muốn giảm nhu cầu nhờ nhân viên hỗ trợ đổi lịch. Giả thuyết là: nếu học viên tự chọn được một lịch thay thế còn chỗ và nhận xác nhận rõ ràng, một phần yêu cầu hỗ trợ sẽ được thay bằng thao tác tự phục vụ.

Nhóm dự định ra mắt cho một nhóm học viên đủ điều kiện trước. Những phần việc gồm luồng đổi lịch, xử lý khi lịch vừa hết chỗ, thông báo xác nhận và ghi nhận sự kiện để đo lường. Khi xem tiến độ, PM cần biết không chỉ giao diện đã xong chưa, mà cả luồng có đổi lịch đúng hay không, có còn phụ thuộc dữ liệu giả không và có đo được kết quả sau phát hành không.

## 2. Thiết kế bảng theo dòng chảy thật

### 2.1. Bắt đầu bằng điểm vào và điểm ra

Trước khi chọn công cụ, nhóm cần thống nhất:

1. Một yêu cầu được ghi nhận lúc nào?
2. Điều kiện nào khiến nó đủ rõ để được chọn làm?
3. Sự kiện nào đánh dấu bắt đầu thực hiện?
4. Điều kiện nào cho phép đi qua từng bước?
5. “Hoàn tất” có nghĩa là xong mã nguồn, đã nghiệm thu hay đã phát hành?
6. Trường hợp hủy, mở lại hoặc thay đổi phạm vi được ghi thế nào?

Không có một mốc “hoàn tất” duy nhất phù hợp cho mọi phép đo. Điều quan trọng là định nghĩa rõ và giữ nhất quán. Nếu chỉ đo tới lúc gộp mã nguồn, hãy đặt tên phép đo tương ứng, đồng thời giữ khả năng nhìn thấy hàng đợi kiểm thử và phát hành phía sau.

Trong ví dụ của bài, dòng chảy là:

> Ghi nhận → Sẵn sàng → Phát triển → Rà soát → Xác nhận → Chờ phát hành → Đã phát hành

```mermaid
flowchart LR
    A["Ghi nhận nhu cầu"] --> B["Sẵn sàng"]
    B -->|Bắt đầu thực hiện| C["Phát triển"]
    C --> D["Rà soát"]
    D --> E["Xác nhận tích hợp"]
    E -->|Đạt điều kiện| F["Chờ phát hành"]
    F -->|Đến đúng nhóm người dùng| G["Đã phát hành"]
    E -->|Thiếu phản hồi dịch vụ lịch| H["Ghi chặn: đầu mối và mốc kiểm tra"]
    H -->|Đủ điều kiện kiểm tra lại| E
```

Nhánh ghi chặn là thông tin gắn với thẻ ở bước xác nhận, không phải cột để đưa thẻ ra ngoài WIP. Ranh giới WIP của ví dụ kéo từ lúc vào “Phát triển” tới lúc đạt “Đã phát hành”; thời gian chờ phát hành vẫn được tính.

- **Ghi nhận:** có nhu cầu hoặc vấn đề, chưa có nghĩa nhóm đã nhận làm.
- **Sẵn sàng:** đủ thông tin để bắt đầu, đã xác định phạm vi nhỏ và điều kiện chấp nhận cần thiết.
- **Phát triển:** nhóm đã thực sự bắt đầu xây dựng hoặc thay đổi giải pháp.
- **Rà soát:** chờ hoặc đang được kiểm tra cách triển khai theo chính sách của nhóm.
- **Xác nhận:** kiểm tra hành vi tích hợp, điều kiện chấp nhận và các trường hợp rủi ro đã chọn.
- **Chờ phát hành:** đạt điều kiện kỹ thuật và sản phẩm đã thống nhất nhưng chưa đến được nhóm người dùng mục tiêu.
- **Đã phát hành:** phần thay đổi đã đến nhóm người dùng mục tiêu đã định, đã kiểm tra hoạt động ban đầu và có cách theo dõi, xử lý sự cố phù hợp.

Với quy ước này, việc nằm ở “Chờ phát hành” vẫn đang dở dang. Nếu chỉ đếm những thẻ ở “Phát triển”, nhóm sẽ bỏ sót thời gian chờ quan trọng nhất đối với người dùng.

### 2.2. Gắn chính sách chuyển trạng thái với bằng chứng

Tên cột không tự tạo ra sự minh bạch. Nhóm cần biết điều gì thực sự đã xảy ra khi một thẻ chuyển cột.

| Chuyển trạng thái | Bằng chứng minh họa |
|---|---|
| Sẵn sàng → Phát triển | Mục tiêu người dùng rõ; phạm vi đã chọn; người thực hiện hiểu điều kiện chấp nhận và phụ thuộc đã biết |
| Phát triển → Rà soát | Có thay đổi có thể xem xét; kiểm tra ban đầu đã chạy; các điểm cần chú ý được ghi lại |
| Rà soát → Xác nhận | Các yêu cầu sửa bắt buộc đã xử lý; có bản tích hợp để kiểm tra hành vi |
| Xác nhận → Chờ phát hành | Đạt điều kiện chấp nhận; lỗi còn lại có quyết định xử lý; cách đo và phạm vi triển khai đã sẵn sàng |
| Chờ phát hành → Đã phát hành | Đúng nhóm người dùng đã tiếp cận được; kiểm tra sau triển khai đạt; người phụ trách theo dõi đã được xác định |

Chính sách cần vừa đủ để giúp ra quyết định, không trở thành thủ tục dài áp dụng cứng cho mọi loại việc. Hạng mục nghiên cứu, lỗi nghiêm trọng và tính năng mới có thể có dòng chảy riêng. Khi đó, giữ định nghĩa riêng và không trộn các số liệu như thể chúng là cùng một loại công việc.

### 2.3. Dùng thẻ đủ nhỏ nhưng vẫn giữ ngữ cảnh giá trị

Một thẻ quá lớn sẽ đứng yên nhiều ngày dù bên trong có nhiều hoạt động. Một thẻ quá vụn có thể làm số lượng hoàn thành tăng lên mà không có phần giá trị sử dụng được.

Ưu tiên lát cắt có thể kiểm tra xuyên suốt, chẳng hạn “học viên đủ điều kiện đổi sang một buổi cùng ngày còn chỗ”, thay vì chỉ tách “làm giao diện”, “làm API”, “làm kiểm thử” rồi xem ba thẻ đó như ba giá trị ngang nhau.

Các việc kỹ thuật nền tảng vẫn cần hiện diện khi chúng tiêu tốn năng lực hoặc là phụ thuộc quan trọng. Hãy gắn chúng với luồng người dùng hoặc rủi ro mà chúng phục vụ. Không bắt buộc mọi công việc đều có giá trị độc lập với người dùng, nhưng cũng không che giấu chúng để bảng trông đơn giản hơn.

## 3. Đọc tiến độ qua các chỉ báo dòng chảy

### 3.1. Lượng việc đang làm: Work in Progress, viết tắt WIP

WIP là số hạng mục đã bắt đầu nhưng chưa đạt điểm hoàn tất đã định. Trong ví dụ, WIP gồm các thẻ từ “Phát triển” đến “Chờ phát hành”, kể cả thẻ đang bị chặn.

WIP cao có thể khiến nhóm phân tán chú ý và tạo thêm hàng đợi. Tuy nhiên, không thể kết luận chỉ từ một con số rằng một nhóm làm việc tốt hay kém. Cần xem loại việc, mức phụ thuộc, năng lực và xu hướng qua thời gian.

Nhóm có thể thử một giới hạn tổng, chẳng hạn tối đa 6 thẻ đang làm, rồi điều chỉnh sau khi quan sát. Khi chạm giới hạn, ưu tiên giúp việc hiện có đi tiếp thay vì mở thêm việc. Giới hạn không phải lý do để bỏ qua sự cố khẩn cấp; ngoại lệ cần được ghi rõ, cùng tác động lên công việc đang làm.

### 3.2. Số hạng mục hoàn tất trong một khoảng: throughput

Throughput trả lời: trong một ngày, tuần hoặc khoảng thời gian đã chọn, có bao nhiêu hạng mục đi qua điểm hoàn tất?

Ví dụ, bốn tuần gần nhất có 2, 3, 2 và 3 hạng mục được phát hành. Đây là dữ liệu về năng lực hoàn tất quan sát được của hệ thống, không phải chỉ tiêu năng suất của từng người.

Khi dùng dữ liệu này, cần giữ rõ:

- Đơn vị đếm là hạng mục gì, có tương đối tương đồng với phần việc sắp tới không.
- Điểm hoàn tất có thay đổi giữa các kỳ không.
- Có phát sinh nhiều lỗi khẩn cấp, nghỉ dài ngày hoặc thay đổi thành phần nhóm không.
- Việc tách thẻ, gộp thẻ hoặc mở lại có làm sai lệch cách so sánh không.

Không cộng hạng mục bị hủy vào throughput giao hàng. Ghi việc hủy riêng để hiểu quyết định dừng và năng lực đã tiêu tốn.

### 3.3. Thời gian từ bắt đầu đến hoàn tất: cycle time

Với ranh giới đã chọn:

> Cycle time = thời điểm hoàn tất − thời điểm bắt đầu thực hiện

Nếu bắt đầu ở đầu ngày 5 và phát hành ở đầu ngày 13, thời gian đã trôi qua là 8 ngày. Bài này dùng ngày lịch đã trôi qua, không đếm gộp cả hai ngày đầu và cuối. Nếu nhóm chọn ngày làm việc hoặc giờ làm việc, cần ghi rõ và dùng cùng quy ước cho mọi phép so sánh.

Cycle time gồm cả thời gian xử lý và thời gian chờ nằm giữa hai mốc. Một việc cần 6 giờ triển khai nhưng chờ xác nhận 5 ngày có thể có cycle time dài. Sự khác biệt này giúp nhóm tìm vấn đề trong hệ thống, thay vì chỉ yêu cầu người triển khai làm nhanh hơn.

Xem phân bố của nhiều hạng mục thay vì chỉ xem trung bình. Một vài việc kéo dài có thể rất quan trọng đối với độ tin cậy giao hàng dù phần lớn việc hoàn thành nhanh.

### 3.4. Thời gian từ nhận yêu cầu đến hoàn tất: lead time

Nếu nhóm muốn theo dõi trải nghiệm chờ đợi từ lúc nhận một yêu cầu:

> Lead time = thời điểm hoàn tất − thời điểm ghi nhận yêu cầu theo quy ước

Ví dụ, yêu cầu được ghi nhận ở đầu ngày 1, bắt đầu thực hiện ở đầu ngày 5 và phát hành ở đầu ngày 13:

- Lead time: 12 ngày.
- Cycle time: 8 ngày.
- Khoảng trước khi bắt đầu: 4 ngày.

Lead time có thể dài vì hàng đợi ưu tiên, chưa đủ bằng chứng để chọn giải pháp, hoặc phụ thuộc chưa sẵn sàng. Không mặc định mọi thời gian trước khi bắt đầu đều là lãng phí. Cần biết nhóm đang chủ động chờ thông tin hay đang bỏ quên một yêu cầu đã nhận.

### 3.5. Tuổi việc đang mở: work item age

Với một thẻ chưa hoàn tất:

> Tuổi việc = thời điểm quan sát hiện tại − thời điểm bắt đầu thực hiện

Tuổi việc không phải cycle time đã hoàn tất và không phải thời gian còn lại. Một thẻ đã mở 8 ngày không có nghĩa là còn 2 ngày để đạt mức 10 ngày thường thấy.

Tuổi việc giúp phát hiện sớm những thẻ đang có nguy cơ kéo dài. Có thể đặt ngưỡng xem xét dựa trên dữ liệu gần đây của loại việc tương tự. Chẳng hạn, nếu trong 10 thẻ tương tự đã hoàn tất, 9 thẻ mất không quá 9 ngày, một thẻ đang mở tới ngày thứ 9 đáng được cùng xem xét. Mẫu nhỏ này chỉ là tín hiệu thảo luận, không chứng minh thẻ hiện tại chắc chắn trễ hoặc sẽ xong trong một ngày cụ thể.

### 3.6. Thời gian bị chặn

Một thẻ bị chặn khi không thể tiến qua bước cần thiết tiếp theo do thiếu điều kiện mà người thực hiện hiện tại chưa thể tự giải quyết. Ví dụ: thiếu quyền truy cập môi trường, quy tắc nghiệp vụ chưa có người quyết định hoặc phải chờ một nhóm khác cung cấp đầu vào.

Ghi thời điểm bắt đầu chặn, lý do cụ thể, người điều phối xử lý và lần kiểm tra tiếp theo. Thời gian bị chặn vẫn nằm trong tuổi việc, cycle time và WIP nếu thẻ chưa hoàn tất. Không dừng đồng hồ để làm chỉ số đẹp hơn.

Nếu nhiều nguyên nhân chặn xảy ra đồng thời, không cộng chồng thời gian rồi báo như tổng thời gian thẻ bị chặn. Ví dụ, chặn A kéo dài từ đầu ngày 6 đến đầu ngày 8, chặn B từ đầu ngày 7 đến đầu ngày 9: thẻ bị chặn ít nhất một nguyên nhân trong 3 ngày, không phải 4 ngày. Có thể giữ riêng thời lượng theo nguyên nhân để phân tích, nhưng phải giải thích cách tính.

## 4. Nhìn hàng đợi để nhận biết nút thắt

Một cột đông thẻ tại một thời điểm chưa đủ chứng minh đó là nút thắt ổn định. Nhóm cần nhìn sự tích tụ qua nhiều lần quan sát và kiểm tra nguyên nhân thực tế.

Ví dụ giả định, ảnh chụp vào đầu mỗi ngày cho thấy:

| Ngày | Phát triển | Rà soát | Xác nhận | Chờ phát hành | Tổng WIP |
|---|---:|---:|---:|---:|---:|
| 1 | 3 | 1 | 1 | 0 | 5 |
| 2 | 2 | 1 | 2 | 0 | 5 |
| 3 | 2 | 1 | 3 | 0 | 6 |
| 4 | 1 | 1 | 4 | 0 | 6 |

Tín hiệu cần kiểm tra là hàng đợi ở “Xác nhận” tăng từ 1 lên 4, trong khi việc ở “Phát triển” giảm. Giả thuyết có thể là thiếu môi trường kiểm tra, nhiều lỗi tích hợp hoặc nhóm liên tục đẩy việc vào nhanh hơn khả năng xác nhận.

Chưa nên kết luận “thiếu người kiểm thử”. Một số thẻ có thể chờ PM làm rõ hành vi, chờ dữ liệu thử hoặc chờ sửa lỗi. Giải pháp có thể là làm rõ điều kiện chấp nhận sớm hơn, hỗ trợ tạo dữ liệu, ghép người triển khai với người kiểm thử hoặc giảm việc mới bắt đầu.

Một biểu đồ dòng chảy tích lũy có thể giúp nhìn các dải trạng thái phình ra theo thời gian. Nó hữu ích khi dữ liệu chuyển trạng thái đáng tin cậy. Nếu cả tuần không ai cập nhật rồi cùng chuyển thẻ vào thứ Sáu, biểu đồ có thể phản ánh thói quen cập nhật thay vì dòng chảy thực tế. Luôn đối chiếu tín hiệu tổng hợp với một vài thẻ cụ thể trước khi quyết định.

## 5. Biến một trở ngại thành việc có thể xử lý

Nhãn “blocked” giúp gọi sự chú ý nhưng chưa đủ để gỡ chặn. Một ghi nhận trở ngại nên có sáu thành phần:

1. **Điều kiện đang thiếu:** thiếu cái gì để đi tiếp?
2. **Tác động:** ảnh hưởng thẻ nào, phần giá trị nào, mốc nào?
3. **Bằng chứng và thời điểm:** vấn đề bắt đầu khi nào, đã kiểm tra điều gì?
4. **Người điều phối:** ai chịu trách nhiệm theo sát cho đến khi điều kiện được đáp ứng?
5. **Bước tiếp theo:** hành động hoặc quyết định cụ thể nào sẽ giảm trở ngại?
6. **Mốc kiểm tra hoặc chuyển cấp:** khi nào xem lại, nếu chưa giải quyết thì cần ai quyết định?

Người điều phối không nhất thiết là người tự mình giải quyết toàn bộ vấn đề. Họ bảo đảm trở ngại không biến thành một ghi chú không có ai theo dõi.

### Ví dụ ghi nhận chưa đủ

> Đang chờ backend. Có thể trễ.

Câu này không cho biết ai cần làm gì, phần nào bị ảnh hưởng và lựa chọn thay thế là gì.

### Ví dụ ghi nhận có thể hành động

> Luồng đổi sang ngày khác chưa xác nhận được trên bản tích hợp vì phản hồi đổi lịch chưa có mã phân biệt trường hợp hết chỗ. Trở ngại bắt đầu từ đầu ngày 17. Mai điều phối với đầu mối dịch vụ lịch để thống nhất phản hồi và có bản tích hợp. Đầu ngày 20 kiểm tra lại. Nếu chưa có, PM và trưởng nhóm kỹ thuật quyết định có tách luồng cùng ngày để ra mắt trước hay lùi toàn bộ phạm vi. Không dùng dữ liệu giả để nghiệm thu hành vi hết chỗ.

Mốc “đầu ngày 20 kiểm tra lại” là mốc ra quyết định, không tự động là cam kết đối tác sẽ hoàn tất vào lúc đó. Khi gửi cập nhật, cần nêu rõ đầu mối đã xác nhận điều gì và điều gì còn là đề nghị.

### Phân biệt rủi ro, vấn đề và phụ thuộc

| Loại | Ví dụ | Cách theo dõi |
|---|---|---|
| Rủi ro | Có thể không còn chỗ trong khoảng từ lúc chọn đến lúc xác nhận | Xác định khả năng, tác động, cách giảm rủi ro và dấu hiệu cần hành động |
| Vấn đề đang xảy ra | Bản tích hợp hiện trả lỗi không phân biệt được nguyên nhân | Ghi tác động hiện tại, người điều phối và hành động khắc phục |
| Phụ thuộc | Luồng cần phản hồi từ dịch vụ lịch | Thống nhất đầu vào, đầu ra, đầu mối và thời điểm cần có |
| Phụ thuộc đã gây chặn | Đã đến bước xác nhận nhưng phản hồi cần thiết chưa sẵn sàng | Đánh dấu chặn trên thẻ, theo dõi thời gian chờ và quyết định phạm vi khi cần |

Không đánh dấu tất cả phụ thuộc tương lai là trở ngại hiện tại. Cũng không đợi đến lúc một thẻ đứng yên nhiều ngày mới ghi nhận một phụ thuộc đã biết.

## 6. Tổ chức trao đổi hằng ngày quanh dòng chảy

Một cuộc trao đổi ngắn có thể đi từ phía gần hoàn tất nhất về phía mới bắt đầu. Cách này giữ sự chú ý vào việc hoàn tất giá trị thay vì tạo thêm hoạt động.

Trình tự gợi ý:

1. **Chờ phát hành:** còn thiếu điều kiện gì để đến người dùng? Có quyết định phạm vi hoặc triển khai nào đang chờ không?
2. **Xác nhận và rà soát:** thẻ nào đang đợi, thẻ nào cần người khác giúp ngay?
3. **Thẻ bị chặn và thẻ nhiều tuổi:** điều gì đã thay đổi từ lần kiểm tra trước? Ai sẽ làm bước tiếp theo?
4. **Phát triển:** có thẻ nào lớn hơn dự kiến hoặc có hiểu biết mới làm thay đổi phạm vi không?
5. **Việc mới:** còn năng lực thực sự để nhận thêm không, hay nên hỗ trợ hoàn tất việc hiện có?

Không nhất thiết yêu cầu từng người đọc lại mọi hoạt động hôm qua. Những chi tiết phân tích dài có thể trao đổi riêng sau khi xác định đúng người cần tham gia.

### Những câu hỏi PM nên hỏi

- Bằng chứng nào cho thấy thẻ này đã qua được bước hiện tại?
- Phần chưa rõ là giá trị người dùng, quy tắc sản phẩm, cách triển khai hay cách xác nhận?
- Quyết định nào đang chờ PM hoặc bên liên quan?
- Có thể tách một lát cắt vẫn dùng được mà không làm sai trải nghiệm không?
- Nếu có người hỗ trợ hôm nay, họ giúp thẻ nào đi tiếp thay vì tạo thêm việc mới?

### Những câu hỏi dễ làm lệch mục tiêu

- “Ai đang chậm nhất?” khi chưa xem hàng đợi và phụ thuộc.
- “Sao chưa được 90%?” khi chưa có cách xác nhận phần còn lại.
- “Cứ mở thêm việc trong lúc chờ được không?” mà không xét WIP và chi phí quay lại việc cũ.
- “Có thể đánh dấu xong trước, kiểm thử sau không?” chỉ để bảo vệ báo cáo.

PM chịu trách nhiệm làm rõ giá trị, ưu tiên và quyết định sản phẩm trong phạm vi quyền hạn. Nhóm kỹ thuật chịu trách nhiệm về cách triển khai và các ràng buộc kỹ thuật. Việc gỡ chặn cần hợp tác giữa các vai trò, không phải PM tự phân công mọi thao tác kỹ thuật.

## 7. Dự báo tiến độ mà không biến giả định thành lời hứa

### 7.1. Phân biệt dữ kiện, dự báo và cam kết

- **Dữ kiện:** bốn tuần gần đây đã phát hành 2, 3, 2 và 3 hạng mục mỗi tuần; hiện còn 6 hạng mục trong phạm vi được chọn.
- **Dự báo:** nếu loại việc, năng lực và điều kiện tương tự, khoảng 2–3 tuần là phạm vi tham chiếu thô cho 6 hạng mục đó.
- **Cam kết:** lời hứa với người nhận về phạm vi, thời hạn và điều kiện; cần người có thẩm quyền cùng các bên liên quan thống nhất.

Phép chia 6 cho mức 2–3 hạng mục mỗi tuần tạo ra khoảng 2–3 tuần, nhưng không cung cấp xác suất tin cậy. Dữ liệu bốn tuần ít, các hạng mục có thể không tương đồng và một phụ thuộc quan trọng có thể khiến thời gian dài hơn. Vì vậy, đây chỉ là dự báo sơ bộ có điều kiện, không phải đảm bảo sẽ xong muộn nhất sau ba tuần.

Không suy ngày xong bằng cách lấy một cycle time trung bình nhân với số thẻ nếu hệ thống đang xử lý song song. Cũng không giả định mọi thẻ có thể làm đồng thời để chia đều thời gian. Cần xét khả năng hoàn tất quan sát được, quan hệ phụ thuộc và giới hạn WIP.

### 7.2. Dùng dữ liệu lịch sử đúng phạm vi

Trước khi dùng một tập dữ liệu để dự báo, kiểm tra:

- Cùng ranh giới bắt đầu và hoàn tất chưa?
- Công việc có kích cỡ, loại và cách tách tương đối phù hợp với phần còn lại không?
- Có thay đổi quan trọng về năng lực, chất lượng đầu vào hoặc phụ thuộc không?
- Phạm vi còn lại có bao gồm các việc tích hợp, xác nhận và phát hành không?
- Những thẻ đang mở lâu có bị bỏ quên chỉ vì chưa có cycle time hoàn tất không?

Những thẻ đã hoàn tất giúp hiểu lịch sử; những thẻ còn mở cho biết rủi ro hiện tại. Cần nhìn cả hai. Nếu chỉ xem các thẻ xong nhanh trong khi một số thẻ lâu nhất vẫn đang bị chặn, báo cáo có thể lạc quan quá mức.

### 7.3. Khi dự báo thay đổi, trình bày lựa chọn

Ví dụ, phụ thuộc dịch vụ lịch chưa sẵn sàng có thể dẫn đến ba lựa chọn:

| Lựa chọn | Điều giữ được | Đánh đổi cần nêu |
|---|---|---|
| Giữ toàn bộ phạm vi, lùi mốc | Trải nghiệm đầy đủ như đã chọn | Học chậm hơn; cần cập nhật các kế hoạch phụ thuộc |
| Ra mắt trước luồng cùng ngày đã xác nhận độc lập | Kiểm chứng được một phần nhu cầu tự đổi lịch sớm hơn | Chưa phục vụ người cần đổi sang ngày khác; cần giới hạn và thông báo rõ |
| Giảm phần ít quan trọng trong luồng | Có thể giảm lượng việc còn lại | Chỉ hợp lệ nếu vẫn giữ tính đúng đắn, khả năng sử dụng và điều kiện an toàn đã thống nhất |

Không cắt kiểm tra tính đúng đắn của đổi lịch hoặc âm thầm bỏ xử lý hết chỗ để giữ mốc. Nếu không còn lát cắt có thể sử dụng đúng, cần nói rõ rằng chưa có phương án ra mắt sớm hợp lệ.

## 8. Báo cáo tiến độ theo quyết định người nhận cần đưa ra

Một cập nhật tốt nên ngắn nhưng đủ để người nhận hiểu: điều gì đã chắc chắn, nguy cơ nào đang tăng và cần quyết định gì.

Mẫu có thể dùng:

> **Mục tiêu:** Giá trị hoặc giả thuyết đang hướng tới.
>
> **Đã xác nhận:** Phần đã qua được điều kiện chấp nhận hoặc đến người dùng; nêu rõ ranh giới.
>
> **Dòng chảy hiện tại:** WIP, việc nhiều tuổi và hàng đợi đáng chú ý so với dữ liệu gần đây.
>
> **Trở ngại và tác động:** Điều kiện thiếu, phần phạm vi bị ảnh hưởng, đầu mối xử lý.
>
> **Dự báo:** Khoảng thời gian có điều kiện, ngày cập nhật và các giả định quan trọng.
>
> **Quyết định tiếp theo:** Ai cần quyết định điều gì, trước mốc nào, nếu chưa đủ thông tin thì kiểm tra lại khi nào.

### Cập nhật minh họa

> Mục tiêu đợt đầu là cho học viên đủ điều kiện tự đổi lịch thay vì nhờ hỗ trợ. Luồng cùng ngày đã đạt điều kiện chấp nhận trên bản tích hợp, chưa phát hành. Luồng sang ngày khác đang bị chặn ở bước xác nhận vì chưa có phản hồi phân biệt hết chỗ. Hiện có 6 việc đang làm, trong đó 2 việc ở bước xác nhận và 1 việc chờ phát hành; nhóm tạm chưa nhận thêm việc mới. Mai điều phối giải quyết phản hồi dịch vụ lịch. Đầu ngày 20, PM và trưởng nhóm kỹ thuật sẽ kiểm tra lại khả năng tách luồng cùng ngày để phát hành trước. Chưa có cơ sở xác nhận ngày phát hành cho toàn bộ phạm vi.

Báo cáo này nói rõ phần đã kiểm tra nhưng chưa đến người dùng, không dùng “gần xong” để che việc còn chờ. Màu xanh, vàng, đỏ nếu được dùng chỉ là ký hiệu tóm tắt; phải có tiêu chí đi kèm và không thay thế nội dung cần quyết định.

## 9. Sản phẩm mẫu: từ ảnh chụp công việc đến quyết định và kiểm chứng

### Dữ kiện đầu vào của ví dụ hoàn chỉnh

Tiếp tục tình huống ứng dụng đặt lịch lớp học. Đầu ngày 20 của chu kỳ, bảng có các dữ kiện dưới đây. Tuổi việc tính bằng ngày lịch đã trôi qua từ khi bắt đầu; thời gian bị chặn là tổng thời gian đã ghi nhận của từng thẻ tới lúc chụp. Các khoảng chặn trong một thẻ không chồng nhau.

| Mã | Hạng mục | Trạng thái | Bắt đầu ở đầu ngày | Tuổi việc | Thời gian bị chặn | Thông tin cần chú ý |
|---|---|---|---:|---:|---:|---|
| L1 | Đổi sang buổi cùng ngày còn chỗ | Chờ phát hành | 11 | 9 | 0 | Đã xác nhận, đang chờ quyết định nhóm triển khai đầu tiên |
| L2 | Đổi sang ngày khác còn chỗ | Xác nhận | 13 | 7 | 3 | Đang chờ phản hồi phân biệt hết chỗ từ dịch vụ lịch, chặn từ đầu ngày 17 |
| L3 | Hiển thị kết quả khi lịch vừa hết chỗ | Xác nhận | 14 | 6 | 2 | Cùng bị chặn bởi phản hồi dịch vụ lịch, chặn từ đầu ngày 18 |
| L4 | Xem lịch mới sau khi đổi | Rà soát | 16 | 4 | 0 | Chờ người rà soát xác nhận hành vi cập nhật |
| L5 | Gửi xác nhận sau khi đổi thành công | Phát triển | 17 | 3 | 0 | Chưa xác nhận tích hợp với kết quả đổi lịch thật |
| L6 | Ghi nhận sự kiện để đánh giá luồng tự phục vụ | Phát triển | 18 | 2 | 0 | Điều kiện chấp nhận đã rõ, chưa hoàn tất |

Nhóm đã thống nhất giới hạn tổng WIP là 6. Các việc trong “Sẵn sàng” chưa được bắt đầu không có trong bảng. Không có hạng mục khác đang làm. Hai hạng mục bị chặn vẫn được tính trong WIP.

Dữ liệu bổ sung:

- Bốn tuần gần nhất, số hạng mục phát hành mỗi tuần lần lượt là 2, 3, 2 và 3.
- Phạm vi đang được xem xét gồm đúng 6 hạng mục L1–L6. Chưa có hạng mục nào trong số này phát hành.
- L1 chỉ có thể phát hành độc lập nếu nhóm xác nhận đủ điều kiện xử lý đúng các tình huống hết chỗ trong phạm vi cùng ngày, có cách gửi xác nhận và có cách đo tối thiểu phù hợp. Chưa có kết luận rằng các điều kiện đó đều đã đủ.
- Việc các hạng mục L1–L6 có thể phát hành cùng nhau không đồng nghĩa chúng là sáu phần giá trị độc lập.

Các câu hỏi định hướng để đọc ảnh chụp:

1. Tổng WIP là bao nhiêu? Có nên tự động bắt đầu việc mới khi người ở bước phát triển rảnh không?
2. Thẻ nào nhiều tuổi nhất? Có thể suy ra thẻ nào chắc chắn trễ chỉ từ bảng này không?
3. Những hành động hoặc quyết định nào nên được ưu tiên trong lần trao đổi tiếp theo?
4. Nếu nói “đã hoàn thành gần hết vì các thẻ đều đang làm”, báo cáo đã bỏ sót điều gì?
5. Có thể dùng dữ liệu throughput để đưa ra dự báo thô nào? Cần nói rõ những giới hạn gì?
6. Viết một cập nhật khoảng 5 câu, phân biệt dữ kiện và quyết định còn chờ.

<details>
<summary>Lời giải diễn giải cho sáu câu hỏi định hướng của sản phẩm mẫu</summary>

**1. Về WIP:** có 6 hạng mục đã bắt đầu và chưa phát hành, bằng giới hạn đã thống nhất. Không tự động kéo việc mới chỉ vì một người rảnh. Trước hết xem họ có thể hỗ trợ rà soát, xác nhận, làm rõ phụ thuộc hoặc hoàn tất đo lường hay không. Nếu thực sự cần ngoại lệ, nhóm thống nhất và ghi tác động thay vì âm thầm bỏ giới hạn.

**2. Về tuổi việc:** L1 nhiều tuổi nhất, 9 ngày. L2 và L3 có bằng chứng bị chặn hiện tại. Không có mốc cam kết hay phân bố cycle time phù hợp trong đề, nên chưa thể kết luận một thẻ chắc chắn trễ. Tuổi cao và thời gian chặn giúp ưu tiên xem xét, không thay thế bằng chứng về hạn giao hàng.

**3. Về việc cần ưu tiên:** PM cần làm rõ nhóm người dùng triển khai đầu tiên cho L1, nhưng chưa được coi việc này là điều kiện còn thiếu duy nhất. Cùng kỹ thuật xác nhận khả năng phát hành lát cắt đúng, bao gồm xử lý hết chỗ, xác nhận cho học viên và đo lường. Song song, cần một đầu mối điều phối phụ thuộc dịch vụ lịch đang chặn cả L2 lẫn L3; sắp xếp rà soát L4 và giúp L5, L6 đi tới khả năng xác nhận. Ưu tiên cụ thể có thể thay đổi khi nhóm kiểm tra quan hệ phụ thuộc.

**4. Về phần trăm:** 6/6 thẻ đã bắt đầu chỉ cho biết tất cả thẻ trong phạm vi đang dở dang. Số hạng mục đã phát hành là 0/6. Ngay cả tỷ lệ phát hành theo số thẻ cũng không đo trực tiếp phần trăm giá trị vì các thẻ có kích cỡ và vai trò khác nhau. Chưa có bằng chứng người dùng đã được tự đổi lịch hoặc số yêu cầu hỗ trợ đã giảm.

**5. Về dự báo:** nếu số lượng và loại hạng mục tương đồng, năng lực không đổi và phụ thuộc được giải quyết, mức 2–3 hạng mục mỗi tuần gợi ý khoảng 2–3 tuần cho 6 hạng mục. Đây là tham chiếu thô cho phạm vi, không phải dự báo xác suất hay cam kết. Sáu việc đã bắt đầu không có nghĩa có thể trừ một tỷ lệ thời gian tùy ý khỏi khoảng này. Việc bị chặn và khả năng phát hành chung có thể làm dự báo cần thay đổi.

**6. Một cập nhật tham khảo:**

> Đầu ngày 20, cả 6 hạng mục của phạm vi tự đổi lịch đã bắt đầu nhưng chưa hạng mục nào phát hành. WIP đang bằng giới hạn 6; L1 có tuổi việc cao nhất là 9 ngày. L2 và L3 cùng bị chặn bởi phản hồi dịch vụ lịch, cần một đầu mối điều phối để giải quyết và cập nhật mốc kiểm tra tiếp theo. PM và kỹ thuật cần xác nhận liệu một lát cắt cùng ngày có đủ xử lý hết chỗ, xác nhận kết quả và đo lường trước khi quyết định triển khai. Dữ liệu gần đây chỉ cho tham chiếu thô 2–3 tuần dưới điều kiện tương đồng, chưa đủ để cam kết ngày phát hành toàn bộ phạm vi.

</details>

### Bộ quyết định đầu ra có thể đưa vào cuộc trao đổi đầu ngày 20

| Mã quyết định | Điều kiện quan sát | Hành động và đầu mối | Bằng chứng để đóng / kiểm tra lại |
|---|---|---|---|
| QD1 | WIP = 6, bằng giới hạn | Nhóm chưa kéo việc thường lệ mới; người có năng lực phù hợp hỗ trợ L4–L6 | Cuối ngày xem lại việc đã đi tiếp; chỉ nhận thêm khi có năng lực theo chính sách WIP |
| QD2 | Một phản hồi dịch vụ đang chặn L2 và L3 | Mai điều phối với đầu mối dịch vụ lịch, ghi rõ hai thẻ chịu ảnh hưởng | Đầu ngày 21 kiểm tra phản hồi trên bản tích hợp thật; không đóng chặn chỉ vì có lời hứa |
| QD3 | Chưa đủ bằng chứng L1 phát hành độc lập | PM chọn nhóm triển khai dự kiến; cùng kỹ thuật và kiểm thử xác nhận toàn bộ điều kiện lát cắt | Chỉ đề nghị ra mắt sớm khi đã đủ xử lý hết chỗ, xác nhận kết quả và đo lường; nếu thiếu thì giữ chờ |
| QD4 | Chỉ có bốn tuần throughput, phụ thuộc còn mở | PM báo phạm vi tham chiếu thô 2–3 tuần có điều kiện, không chốt ngày toàn bộ | Cập nhật sau kiểm tra đầu ngày 21 hoặc sớm hơn nếu phụ thuộc thay đổi |

**Điều kiện chấp nhận cho bộ theo dõi và quyết định:**

| Mã | Given – bối cảnh | When – sự kiện | Then – kết quả kiểm chứng được |
|---|---|---|---|
| AC1 | L2 đang ở xác nhận và thiếu phản hồi thật | Nhận bản tích hợp mới | Giữ chặn cho tới khi kiểm tra được cả thành công và hết chỗ; ghi bằng chứng, thời điểm kết thúc chặn nếu đạt |
| AC2 | L2, L3 cùng chờ một đầu vào | Ghi nhận trở ngại | Liên kết hai thẻ tới cùng một việc điều phối; mỗi thẻ vẫn giữ tuổi việc, thời gian chặn và WIP của nó |
| AC3 | L1 đã qua xác nhận ban đầu nhưng chưa rõ khả năng tách | Xét phát hành cùng ngày trước | Không chuyển sang đã phát hành khi thiếu một điều kiện của lát cắt hoặc người dùng chưa truy cập được |
| AC4 | Một nhóm thẻ đã phát hành | Cập nhật bảng và báo cáo | Ghi đúng mốc hoàn tất, kiểm tra sau triển khai và tách số thẻ phát hành khỏi kết luận về giảm yêu cầu hỗ trợ |

### Diễn biến đến cuối kịch bản

Để khép kín ví dụ, giả định thêm các sự kiện sau; chúng **chưa phải dữ kiện có sẵn ở ảnh chụp đầu ngày 20**. Không có thẻ mới bắt đầu trong quãng này:

1. **Ngày 20:** Nhóm áp dụng QD1–QD4. Sau rà soát phụ thuộc, L1 chưa có đủ bằng chứng gửi xác nhận và đo tối thiểu khi tách riêng, nên không ra mắt độc lập chỉ để có một thẻ hoàn tất.
2. **Đầu ngày 21:** Dịch vụ lịch cung cấp bản tích hợp. Nhóm kiểm tra được phản hồi thành công và hết chỗ; ghi kết thúc chặn L2, L3 ở đầu ngày 21. Tổng thời gian chặn lần lượt là 4 ngày và 3 ngày, vẫn nằm trong tuổi việc của mỗi thẻ.
3. **Ngày 22:** L4–L6 được rà soát, kiểm tra tích hợp và đạt điều kiện chấp nhận. Luồng đổi lịch, kết quả khi hết chỗ, xác nhận và sự kiện đo được kiểm tra cùng nhau; sáu thẻ ở trạng thái chờ phát hành. PM và nhóm thống nhất phạm vi học viên đủ điều kiện, đầu mối theo dõi cùng cách dừng triển khai nếu có sai lệch nghiêm trọng.
4. **Đầu ngày 23:** Sau triển khai và kiểm tra ban đầu cho nhóm đã chọn, cả L1–L6 đạt điểm hoàn tất. WIP của phạm vi này giảm từ 6 xuống 0; throughput của khoảng quan sát chứa lần phát hành này là 6 thẻ, không phải sáu kết quả sản phẩm độc lập. Cycle time của L1 là 23 − 11 = 12 ngày, kể cả thời gian chờ phát hành.

**Bản cập nhật cuối kịch bản:** “Đầu ngày 23, sáu hạng mục L1–L6 đã phát hành cho nhóm học viên đủ điều kiện và kiểm tra ban đầu đạt. Trở ngại dịch vụ lịch được đóng bằng bằng chứng tích hợp ở đầu ngày 21; L2 và L3 có tổng thời gian chặn tương ứng 4 và 3 ngày. WIP của phạm vi là 0; luồng tự đổi lịch đã dùng được nhưng chưa có kết luận rằng nhu cầu hỗ trợ đã giảm. PM cùng đầu mối phân tích sẽ đối chiếu sự kiện tự phục vụ, yêu cầu hỗ trợ và lỗi đổi lịch sau bảy ngày quan sát, vào ngày 30; nếu phát hiện sai lịch thì kiểm tra ngay, không đợi hết kỳ.”

**Vì sao chọn thiết kế này:**

- **Đếm theo một ranh giới:** Giữ chờ phát hành trong WIP làm lộ khoảng chờ của L1. Nếu coi gộp mã là hoàn tất, quyết định tổ chức ra mắt có thể bị bỏ quên.
- **Điều phối theo nguyên nhân chung:** Một đầu mối cho phản hồi dịch vụ tránh hai cuộc leo thang mâu thuẫn, nhưng không xóa hai thẻ hoặc cộng thời gian chặn của chúng thành độ trễ lịch chung của cả dự án.
- **Cổng quyết định dựa trên bằng chứng:** L1 chưa được tách khi thiếu xác nhận và đo lường. Điều này bảo vệ trải nghiệm đầu-cuối thay vì tối ưu số thẻ xong.
- **Tách giao hàng khỏi kết quả:** Ngày 23 đóng công việc giao hàng; ngày 30 là mốc xem bằng chứng về giả thuyết sản phẩm. Có sự kiện đo không đồng nghĩa đã chứng minh hiệu quả.

**Nhánh ngoại lệ:** Nếu đầu ngày 21 dịch vụ lịch vẫn chưa cung cấp phản hồi kiểm tra được, L2 và L3 tiếp tục bị chặn, đồng hồ không dừng. Mai ghi lần xác nhận gần nhất và mốc kiểm tra mới; PM cùng kỹ thuật xem lại QD3. Với bằng chứng L1 còn thiếu ở ngày 20, lựa chọn hiện tại là chưa phát hành, thông báo thay đổi dự báo và đánh đổi phạm vi, không dùng phản hồi giả để tuyên bố đã gỡ chặn. Chỉ khi chứng minh được một lát cắt độc lập đầy đủ mới ra quyết định khác.

## Lỗi thường gặp và cách sửa

| Sai lệch | Vì sao gây hại | Cách điều chỉnh |
|---|---|---|
| Báo “90% xong” nhiều ngày liên tiếp | Không lộ phần còn thiếu và điều kiện để hoàn tất | Nêu rõ trạng thái, bằng chứng đã có, bước còn lại và điều kiện đang chờ |
| Chuyển thẻ sang xong ngay khi gộp mã | Giấu hàng đợi phía sau nếu người nhận hiểu xong là dùng được | Định nghĩa lại ranh giới hoặc tách rõ xong mã, xong xác nhận và đã phát hành |
| Đưa việc bị chặn ra khỏi WIP | Làm bảng đẹp hơn nhưng không giảm thời gian người dùng chờ | Giữ thẻ trong dòng chảy, gắn nhãn và theo dõi thời gian chặn |
| Dùng throughput để xếp hạng cá nhân | Khuyến khích chọn việc nhỏ, bỏ qua hỗ trợ và phụ thuộc | Dùng dữ liệu ở mức hệ thống để điều chỉnh cách làm việc |
| Tách thẻ chỉ để tăng số hoàn thành | Phá khả năng so sánh và che phần giá trị chưa dùng được | Tách theo điều kiện kiểm tra hoặc lát cắt hợp lý, giữ liên kết với kết quả cần đạt |
| Chỉ xem trung bình của việc đã xong | Dễ bỏ qua việc mở lâu và các trường hợp kéo dài | Xem tuổi việc đang mở, phân bố thời gian và thẻ ngoại lệ |
| Giải quyết hàng đợi bằng cách mở thêm việc | Tăng lượng dở dang và công việc quay lại | Giảm việc bắt đầu mới, hỗ trợ bước đang hạn chế dòng chảy |
| Sửa ngày bắt đầu sau khi thẻ bị đứng | Xóa mất thời gian chờ cần được cải thiện | Giữ lịch sử; ghi lý do đổi phạm vi, tách hoặc mở lại một cách minh bạch |
| Giữ màu báo cáo đẹp cho đến sát mốc | Tước cơ hội chọn phạm vi và điều phối phụ thuộc sớm | Cập nhật ngay khi giả định quan trọng thay đổi, kèm lựa chọn và đánh đổi |

Một thẻ đã phát hành nhưng cần sửa tiếp phải được ghi nhận theo chính sách rõ ràng: có thể là lỗi liên quan hoặc mở lại nếu thực sự chưa đạt điều kiện hoàn tất ban đầu. Không tùy tiện xóa lịch sử để làm thời gian chu kỳ ngắn hơn. Khi đổi cách ghi nhận, cần nêu rõ ảnh hưởng đến so sánh giữa các kỳ.

## 10. Đưa việc theo dõi vào nhịp làm việc của nhóm

Một cách khởi đầu vừa đủ:

1. Chọn một luồng sản phẩm đang thực hiện, gắn mỗi thẻ với mục tiêu hoặc giả thuyết liên quan.
2. Thống nhất điểm bắt đầu, điểm hoàn tất và chính sách cập nhật theo sự kiện thực tế.
3. Làm rõ người điều phối và bước tiếp theo cho mọi trở ngại hiện tại.
4. Trong trao đổi ngắn hằng ngày, xem từ phía gần hoàn tất, ưu tiên thẻ bị chặn và thẻ nhiều tuổi.
5. Theo tuần, xem xu hướng WIP, throughput, thời gian hoàn tất và hàng đợi. Chọn một thay đổi nhỏ có thể kiểm tra, thay vì cùng lúc thay toàn bộ quy trình.
6. Sau phát hành, quay lại giả thuyết: người dùng có dùng luồng tự phục vụ không, kết quả có cải thiện không, có tác động bất lợi nào cần xử lý không?

Ví dụ thay đổi nhỏ là: “Trong hai tuần tới, khi có từ ba thẻ ở bước xác nhận, nhóm dừng nhận thêm việc phát triển mới để cùng xử lý hàng đợi, trừ sự cố đã được thống nhất.” Sau thử nghiệm, xem hàng đợi, thời gian chờ và chất lượng có thay đổi không. Ngưỡng ba thẻ ở đây chỉ là lựa chọn của nhóm giả định, không phải quy tắc chung.

Mục tiêu cuối cùng không phải tối đa số thẻ đi qua bảng. Mục tiêu là giúp nhóm đưa phần giá trị đúng đến người dùng một cách có thể quan sát, phát hiện sớm điều đang cản trở và đưa ra quyết định sản phẩm dựa trên bằng chứng.

## Bài thực hành

Các bài dưới đây là bốn tình huống giả định độc lập, không cộng dữ liệu của chúng với L1–L6.

### Bài 1. Chọn đúng phép đo

Một thẻ được ghi nhận ở đầu ngày 2, bắt đầu phát triển đầu ngày 5, qua xác nhận đầu ngày 10 và phát hành đầu ngày 12. Cả nhóm định nghĩa hoàn tất là đã phát hành và dùng ngày lịch đã trôi qua. Ở đầu ngày 11, thẻ vẫn chờ phát hành; không có khoảng hủy hay mở lại.

**Đầu ra:** Tính lead time, cycle time khi hoàn tất và tuổi việc ở đầu ngày 11; nêu thẻ có nằm trong WIP ở đầu ngày 11 không, kèm một câu giải thích.

### Bài 2. Xử lý thời gian chặn chồng nhau

Thẻ P bắt đầu đầu ngày 3, chưa hoàn tất ở đầu ngày 12. P chờ quyền truy cập từ đầu ngày 5 đến đầu ngày 8 và đồng thời chờ quy tắc nghiệp vụ từ đầu ngày 7 đến đầu ngày 10. Không có nguyên nhân chặn khác; các khoảng là liên tục và không tính gộp hai đầu.

**Đầu ra:** Tính tuổi việc, thời gian theo từng nguyên nhân và tổng thời gian bị chặn ít nhất một nguyên nhân. Nêu còn chặn ở đầu ngày 12 không và viết quy tắc ghi nhận để không đếm trùng.

### Bài 3. Đọc tín hiệu hàng đợi mà không quy lỗi cá nhân

Trong ba ảnh chụp đầu ngày liên tiếp, số thẻ ở Phát triển / Rà soát / Xác nhận / Chờ phát hành lần lượt là `3/1/1/0`, `2/1/3/0`, `1/1/4/0`. Giới hạn tổng WIP là 6. Bước xác nhận có hai thẻ đang chờ dữ liệu thử, một thẻ chờ PM quyết định câu báo lỗi và một thẻ đang kiểm tra. Một người phát triển đề nghị kéo thêm việc thường lệ khi rảnh.

**Đầu ra:** Tính WIP của từng ảnh chụp; viết ba hành động ưu tiên có đầu mối theo vai trò và điều kiện kiểm tra lại. Phân biệt tín hiệu đã thấy với kết luận chưa đủ bằng chứng, rồi trả lời đề nghị kéo việc mới.

### Bài 4. Thiết kế cập nhật phục vụ quyết định

Luồng hoàn tiền có 5 thẻ đã bắt đầu, chưa thẻ nào phát hành; giới hạn WIP là 5. Thẻ nhiều tuổi nhất 11 ngày. Hai thẻ chờ đối tác xác nhận quy tắc từ đầu ngày 7 tới đầu ngày 10 hiện tại; Hạnh điều phối, đối tác chưa xác nhận ngày trả lời. Ba tuần gần đây phát hành `1, 2, 1` thẻ mỗi tuần. Chưa kiểm chứng một phạm vi nhỏ hơn có thể phát hành độc lập.

**Đầu ra:** Soạn một cập nhật tối đa 6 câu gồm dữ kiện, trở ngại, tác động, đầu mối, dự báo có giới hạn và quyết định cần làm. Kèm hai quy tắc Given–When–Then: khi chưa có phản hồi tại mốc xem lại, và khi đề nghị phát hành phạm vi nhỏ hơn. Không tự hứa ngày hoàn tất của đối tác.

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

**Bài 1:** Lead time = 12 − 2 = **10 ngày**; cycle time = 12 − 5 = **7 ngày**; tuổi việc đầu ngày 11 = 11 − 5 = **6 ngày**. Thẻ còn trong WIP vì chưa đến điểm hoàn tất đã thống nhất; qua xác nhận không làm đồng hồ dừng sớm.

**Bài 2:** Tuổi việc = 12 − 3 = **9 ngày**. Chờ quyền truy cập **3 ngày**, chờ quy tắc **3 ngày**; hai khoảng giao nhau từ đầu ngày 7 tới đầu ngày 8, dài **1 ngày**. Tổng bị chặn ít nhất một nguyên nhân = 3 + 3 − 1 = **5 ngày**, tức từ đầu ngày 5 đến đầu ngày 10. Đầu ngày 12 không còn nguyên nhân chặn đang mở, nhưng lịch sử chặn vẫn giữ. Ghi mốc mở/đóng từng nguyên nhân và lấy hợp các khoảng để tính thời gian thẻ bị chặn; cộng 6 ngày sẽ đếm hai lần phần giao nhau.

**Bài 3:** WIP lần lượt là **5, 6, 6**. Hàng đợi xác nhận tăng từ 1 lên 4 là tín hiệu kiểm tra, chưa chứng minh thiếu người kiểm thử hoặc ai làm chậm. Ba hành động phù hợp: (1) người phụ trách dữ liệu cùng kiểm thử chuẩn bị bộ dữ liệu cho hai thẻ và kiểm tra lại khi chạy được; (2) PM chốt câu báo lỗi theo quy tắc sản phẩm và có xác nhận trước khi kiểm thử lại; (3) nhóm bố trí người có năng lực hỗ trợ xác nhận/rà soát, kiểm tra cuối ngày xem thẻ có đi tiếp và đạt chất lượng không. Chưa kéo việc thường lệ mới vì WIP đang chạm 6; chỉ có người rảnh chưa phải năng lực thông suốt toàn dòng chảy.

**Bài 4:** Một bản cập nhật đạt yêu cầu: “Đầu ngày 10, cả 5 thẻ luồng hoàn tiền đã bắt đầu nhưng chưa phát hành, WIP bằng giới hạn 5 và thẻ nhiều tuổi nhất là 11 ngày. Hai thẻ bị chặn 3 ngày vì thiếu quy tắc từ đối tác; Hạnh điều phối, chưa có ngày phản hồi được xác nhận. Dữ liệu ba tuần chỉ quan sát được 1–2 thẻ mỗi tuần, quá ít để hứa mốc hoàn tất và phụ thuộc hiện tại có thể làm lịch thay đổi. Nhóm chưa kéo thêm việc thường lệ và chưa có bằng chứng phạm vi nhỏ hơn dùng được độc lập. PM cùng kỹ thuật cần xác nhận điều kiện tách phạm vi; Hạnh đề xuất đầu ngày 11 kiểm tra lại phản hồi và cập nhật tác động, đây không phải hạn đối tác đã nhận.” Dự báo định lượng không bắt buộc khi dữ liệu yếu; nói rõ chưa có cơ sở chốt mốc tốt hơn một khoảng có vẻ chính xác giả tạo.

- **Given** hai thẻ vẫn thiếu quy tắc và mốc kiểm tra là đầu ngày 11, **When** tới mốc mà chưa có phản hồi kiểm chứng được, **Then** giữ chặn, tiếp tục tính tuổi việc, Hạnh ghi tình trạng mới và PM/kỹ thuật cập nhật lựa chọn phạm vi cùng mốc xem lại; không tự ghi “sắp xong”. Vì thiếu đầu vào vẫn là điều kiện chặn hiện tại.
- **Given** có đề nghị phát hành phạm vi nhỏ hơn, **When** nhóm chưa chứng minh đủ hành vi tích hợp, xác nhận cho người dùng và đo lường cần thiết, **Then** chưa phê chuẩn phát hành, ghi rõ bằng chứng còn thiếu. Vì ít thẻ hơn không tự bảo đảm có một luồng dùng được và đúng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “đã phát hành nhiều thẻ hơn” chưa chứng minh vấn đề người dùng đã được giải quyết?
2. Tuổi việc và cycle time khác nhau ở điều kiện kết thúc phép đo như thế nào?
3. Nếu một thẻ bị chặn được đưa sang khu vực ngoài các cột làm việc, WIP và thời gian của thẻ nên được ghi ra sao?
4. Vì sao một ảnh chụp có cột xác nhận đông chưa đủ kết luận nơi đó là nút thắt ổn định?
5. Một mốc kiểm tra lại phụ thuộc khác lời hứa hoàn tất của đối tác ở điểm nào?
6. Điều gì sai nếu đổi định nghĩa “hoàn tất” từ phát hành thành gộp mã rồi dùng throughput mới để chứng minh nhóm giao giá trị nhanh hơn?

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra 1–6</summary>

1. Số thẻ phản ánh đầu ra theo đơn vị đếm, không trực tiếp phản ánh mức độ giải quyết vấn đề. Cần kiểm tra hành vi, kết quả mục tiêu và chỉ số bảo vệ sau phát hành; tách thẻ nhỏ hơn cũng có thể làm số đếm tăng mà giá trị không đổi.
2. Tuổi việc đo từ bắt đầu tới thời điểm quan sát khi việc còn mở; cycle time đo từ bắt đầu tới hoàn tất theo ranh giới đã chọn. Tuổi hiện tại không phải thời gian còn lại hoặc cycle time đã chốt.
3. Thẻ vẫn trong WIP nếu đã bắt đầu và chưa hoàn tất, bất kể vị trí hiển thị. Giữ mốc bắt đầu cùng lịch sử chặn để thời gian chờ không biến mất khỏi phép đo.
4. Có thể vừa dồn một lô việc vào cột, chưa cập nhật kịp hoặc có nhiều loại nguyên nhân chờ khác nhau. Cần quan sát xu hướng nhiều lần và xem thẻ cụ thể trước khi xác định biện pháp cải thiện.
5. Mốc kiểm tra là lúc người điều phối xem bằng chứng và quyết định bước tiếp theo; lời hứa hoàn tất là điều bên chịu trách nhiệm đã xác nhận sẽ giao. Không gán lời hứa cho đối tác chỉ vì nhóm tự đặt một ngày xem lại.
6. Hai kỳ đang dùng điểm ra khác nhau nên không thể so trực tiếp như cùng thước đo. Phải ghi thay đổi định nghĩa, tách chuỗi hoặc tính lại trên cùng ranh giới; nếu không, thời gian kiểm thử và ra mắt bị che khỏi kết luận.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ sự kiện bắt đầu, hoàn tất và đơn vị ngày lịch/ngày làm việc dùng trong báo cáo.
- [ ] Mỗi thẻ đang mở có trạng thái khớp bằng chứng thực tế, không chỉ cập nhật hàng loạt cuối tuần.
- [ ] WIP bao gồm cả việc bị chặn và chờ phát hành theo đúng ranh giới đã chọn.
- [ ] Giới hạn WIP và điều kiện xử lý ngoại lệ được nhóm thống nhất, không tự bỏ giới hạn khi có người rảnh.
- [ ] Mỗi trở ngại hiện tại có điều kiện thiếu, tác động, bằng chứng, đầu mối, bước tiếp theo và mốc kiểm tra lại.
- [ ] Các khoảng chặn chồng nhau không bị đếm hai lần khi tính tổng thời gian của một thẻ.
- [ ] Thẻ nhiều tuổi và xu hướng hàng đợi được đối chiếu với nguyên nhân thực tế trước khi chọn cách gỡ.
- [ ] Dự báo có phạm vi, giả định, thời điểm cập nhật và giới hạn dữ liệu; không trình bày như cam kết đã được nhận.
- [ ] Đề nghị giảm phạm vi vẫn giữ luồng đầu-cuối đúng, xử lý ngoại lệ, xác nhận cho người dùng và đo lường cần thiết.
- [ ] Báo cáo tách rõ nghiệm thu, phát hành và kết quả sản phẩm; không quy throughput thành xếp hạng cá nhân.
- [ ] Quyết định tiếp theo có người nhận và mốc xem lại; thay đổi cách tách thẻ hoặc điểm hoàn tất được ghi để tránh so sánh sai.

## Tài liệu tham khảo

1. [The Kanban Guide — Kanban Guides](https://kanbanguides.org/the-kanban-guide/): Tra cứu định nghĩa dòng chảy, kiểm soát WIP, quản lý thẻ bị chặn và bốn chỉ báo WIP, throughput, tuổi việc, cycle time.
2. [The Scrum Guide — Scrum Guides](https://scrumguides.org/scrum-guide.html): Tra cứu tính minh bạch, kiểm tra và thích nghi, Definition of Done và việc không đánh đổi chất lượng để bảo vệ kế hoạch. Bảng minh họa trong bài là chính sách theo dõi riêng, không thay thế định nghĩa Scrum.
3. [View and configure a cumulative flow diagram — Microsoft Learn](https://learn.microsoft.com/en-us/azure/devops/report/dashboards/cumulative-flow?view=azure-devops): Tra cứu biểu đồ dòng chảy tích lũy theo trạng thái và yêu cầu cập nhật trạng thái đúng lúc để dữ liệu phản ánh công việc thật.
