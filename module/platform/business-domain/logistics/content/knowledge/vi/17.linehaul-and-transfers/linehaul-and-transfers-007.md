# Theo dõi hàng cần kiểm soát nhiệt độ trong hành trình

> **Trọng tâm bài học:** Thiết kế chuỗi bằng chứng nối kiện hàng với phạm vi đo, người giữ hàng và quyết định xử lý qua từng chặng vận tải, trung chuyển. **Nguyên tắc cốt lõi:** Đánh giá mẫu theo thời điểm đo và liên kết có hiệu lực, nhưng giao hành động kiểm soát cho người đang giữ hàng hiện tại; đủ mẫu hoặc mẫu mới trong dải không tự chứng minh chất lượng hay cho phép xuất tiếp.

## Mục tiêu học tập

- Phân biệt trạng thái đơn hàng, kiện hàng, vận đơn và lần giao khi chỉ một phần hàng có ngoại lệ nhiệt độ.
- Lập liên kết kiện–vật chứa–nguồn đo theo khoảng hiệu lực để gán đúng cả mẫu đến muộn và mẫu tại mốc bàn giao.
- Áp dụng chính sách giả lập để xác định cần kiểm tra, yêu cầu giữ và điều kiện chặn chuyển tiếp.
- Tính độ đầy đủ mẫu trong cửa sổ đã định, loại bản phát lại và giải thích giới hạn của chỉ số này.
- Viết tiêu chí nghiệm thu cho mất kết nối, cập nhật sai thứ tự, nhận có điều kiện và giao một phần có COD.

## 1. Bối cảnh và phạm vi: theo dõi được để quyết định đúng

Với hàng cần kiểm soát nhiệt độ, biết xe đang ở đâu chưa đủ. Đơn vị vận hành còn phải biết hàng đang thuộc phạm vi đo nào, có bằng chứng gì trong mỗi chặng, ai đang giữ hàng và ai được quyết định khi có bất thường. Một điểm đo nhiệt độ vượt dải không tự trả lời được hàng đã hỏng, bên nào chịu trách nhiệm hay kiện nào phải dừng đi tiếp.

Bài học tập trung vào việc phân tích luồng vận tải và trung chuyển của hàng hóa thông thường có yêu cầu nhiệt độ theo thỏa thuận. Ví dụ sử dụng bút sáp màu đóng hộp, là hàng hóa thông thường không có thành phần sinh học và không nguy hại trong tình huống giả định này. Các ngưỡng và thời hạn trong bài là **chính sách giả lập để thiết kế nghiệp vụ**, không phải điều kiện bảo quản khuyến nghị cho một sản phẩm thực tế, quy chuẩn bắt buộc hay hướng dẫn kết luận chất lượng hàng.

BA cần làm rõ bốn câu hỏi:

1. **Đang kiểm soát cái gì?** Kiện nào, trong lồng hoặc thùng nào, trên chặng nào; cảm biến đo môi trường nào?
2. **Bằng chứng có đủ không?** Mẫu đo có đúng nguồn, đúng thời điểm, đủ tin cậy và bao phủ đúng hàng không?
3. **Phải làm gì?** Tiếp tục vận chuyển, kiểm tra, tách kiện, giữ tại khu vực phù hợp hay xin quyết định xử lý?
4. **Ai chịu trách nhiệm thực hiện và phê duyệt?** Người đang giữ hàng không nhất thiết là người được kết luận hàng đạt yêu cầu.

Sau bài học, người học có thể xác định dữ liệu cần ghi nhận, thiết kế quy tắc cảnh báo và chặn chuyển tiếp, mô tả xử lý dữ liệu đến muộn, đồng thời viết tiêu chí nghiệm thu cho các điểm bàn giao có kiểm soát nhiệt độ.

## 2. Xác định đúng đối tượng và ranh giới theo dõi

### 2.1. Không dùng một trạng thái chung cho mọi đối tượng

| Đối tượng | Ý nghĩa trong hành trình | Điều không được suy diễn |
|---|---|---|
| Đơn hàng | Nhu cầu thương mại của khách hàng; có thể được thực hiện bằng nhiều kiện, nhiều đợt | Một kiện bị giữ không đồng nghĩa toàn bộ đơn đã giao thất bại |
| Kiện hàng | Đơn vị vật lý được quét mã, lưu giữ, bàn giao, có thể phải giữ riêng | Cùng đơn hàng không có nghĩa cùng điều kiện nhiệt độ |
| Vận đơn | Hồ sơ vận chuyển liên kết hàng, các bên và dịch vụ; phạm vi liên kết kiện theo mô hình doanh nghiệp | Một vận đơn không mặc nhiên tương ứng một xe, một cảm biến hoặc một lần giao |
| Lần giao | Một lần nỗ lực giao cho người nhận, với kết quả và bằng chứng riêng | Đến kho trung chuyển hoặc hết chặng đường dài không phải đã giao cho người nhận |
| Chặng vận tải | Đoạn di chuyển giữa hai điểm giao nhận, có phương tiện và người chịu trách nhiệm vận hành | Hết chặng không làm mất lịch sử ngoại lệ của kiện |
| Đơn vị gom hàng | Lồng, thùng, pallet hoặc khoang chứa tập hợp một số kiện trong một khoảng thời gian | Nhiệt độ của một lồng không tự đại diện cho lồng khác trên cùng xe |
| Nguồn đo | Cảm biến hoặc thiết bị ghi dữ liệu gắn với một phạm vi đo đã khai báo | Nhiệt độ không khí trong khoang không tự chứng minh nhiệt độ bên trong sản phẩm |

Ví dụ: đơn `DH-51` có ba kiện `K1`, `K2`, `K3` liên kết vận đơn `VD-51`. `K1`, `K2` đi trong lồng `L1`; `K3` đi trong `L2` có nguồn đo riêng. Nếu `L1` có ngoại lệ, phải xác định tác động tới `K1`, `K2` trước. Không tự giữ `K3` chỉ vì cùng vận đơn, cũng không tự chuyển cả vận đơn sang “giao thành công” khi `K3` được giao trước.

### 2.2. Ba chiều thông tin phải liên kết nhưng không nhập làm một

- **Luồng vật lý:** hàng đang ở đâu, trong vật chứa nào, trên xe nào.
- **Luồng trách nhiệm giữ hàng:** bên giao, bên nhận, thời điểm xác nhận, chênh lệch hoặc ngoại lệ được ghi nhận.
- **Luồng kiểm soát điều kiện:** phạm vi đo, tính đầy đủ dữ liệu, sự kiện vượt ngưỡng, quyết định giữ hoặc cho phép tiếp tục.

Một kho có thể đã nhận giữ kiện và đặt kiện trong khu vực chờ xử lý, nhưng chưa chấp nhận điều kiện hàng đạt yêu cầu. Màn hình “đã nhận tại kho B” phải hiển thị đồng thời “đang giữ kiểm tra”, thay vì để trạng thái nhận hàng che mất ngoại lệ.

## 3. Chuyển yêu cầu dịch vụ thành hồ sơ kiểm soát có thể thực hiện

Không nên khởi đầu bằng câu “gắn cảm biến cho xe”. Trước hết phải thống nhất hồ sơ kiểm soát áp dụng cho loại hàng và dịch vụ.

| Nội dung cần chốt | Câu hỏi nghiệp vụ phải trả lời |
|---|---|
| Phạm vi | Áp dụng từ lúc nhận hàng nào đến mốc kết thúc nào? Có bao gồm chờ bốc dỡ, trung chuyển và giao chặng cuối không? |
| Dải nhiệt độ | Hai biên có được tính là đạt không? Đơn vị đo và quy tắc chuyển đổi là gì? |
| Cách đánh giá | Cảnh báo từ một mẫu hay nhiều mẫu? Có phân biệt vượt cao và vượt thấp không? Có yêu cầu đánh giá thời gian phơi nhiễm không? |
| Bằng chứng | Nguồn đo nào được chấp nhận? Một nguồn đo đại diện cho kiện, lồng hay khoang? Khi nào cần kiểm tra bổ sung? |
| Độ đầy đủ | Chu kỳ lấy mẫu, khoảng trống cho phép, độ trễ cập nhật và cách xử lý mất kết nối là gì? |
| Bàn giao | Ai kiểm tra liên kết kiện–nguồn đo, ai ký nhận, khi thiếu dữ liệu có được nhận giữ hay chuyển tiếp không? |
| Xử lý ngoại lệ | Ai xác minh, ai được giữ hàng, ai có quyền cho tiếp tục hoặc chấp thuận ngoại lệ? |
| Thông báo | Người nào cần biết để ngăn tác động ở chặng sau? Khi nào phải báo khách hàng theo thỏa thuận? |
| Kết thúc và lưu bằng chứng | Mốc đóng theo dõi, dữ liệu đến muộn, thời hạn lưu và quyền truy cập được quy định ra sao? |

Hồ sơ phải có phiên bản và thời điểm hiệu lực. Chuyến đã xuất phát áp dụng phiên bản nào phải truy xuất được; không đổi ngưỡng toàn hệ thống rồi tính lại lịch sử mà không ghi nhận lý do và thẩm quyền.

### Chính sách giả lập dùng xuyên suốt ví dụ

- Dải đạt: `16°C ≤ T ≤ 22°C`, tính cả hai biên.
- Mỗi nguồn đo dự kiến tạo một mẫu sau mỗi 5 phút.
- Một mẫu hợp lệ ngoài dải tạo cờ **cần kiểm tra** cho các kiện thuộc phạm vi đo tại thời điểm lấy mẫu.
- Hai mẫu hợp lệ liền nhau theo thời điểm đo, cùng vượt phía trên hoặc cùng vượt phía dưới dải, cách nhau không quá 7 phút, tạo yêu cầu **giữ hàng**. Chỉ xét khi hai mẫu đều áp dụng cho kiện đó trong cùng chuỗi theo dõi đã xác định.
- Quá 7 phút chưa có mẫu mới để theo dõi trực tuyến tạo cảnh báo **mất tính cập nhật**. Đây chưa phải kết luận thiết bị không lấy mẫu hay nhiệt độ đã vượt dải.
- Khi xuất hiện khoảng trống giữa các mẫu lớn hơn 7 phút, đánh dấu **chưa đủ dữ liệu cho khoảng đó** cho đến khi xác minh hoặc có dữ liệu bù hợp lệ.
- Một mẫu trở về dải không tự giải phóng hàng đang bị giữ. Người có thẩm quyền phải ghi quyết định dựa trên hồ sơ và quy trình được duyệt.
- Kho được nhận giữ có điều kiện để bảo quản và xử lý. Không cho chuyển tiếp các kiện có yêu cầu giữ hoặc hồ sơ nhiệt độ chưa được giải quyết theo quy định của dịch vụ.

Hai mẫu vượt dải là điều kiện kích hoạt hành động của ví dụ, **không chứng minh nhiệt độ đã liên tục vượt dải giữa hai lần đo**, cũng không tự chứng minh hàng hỏng. Nếu hợp đồng dùng “vượt quá X phút”, BA phải yêu cầu định nghĩa cách tính từ dữ liệu rời rạc, cách xử lý khoảng trống và giới hạn của phép ước tính; không tự lấy số mẫu nhân chu kỳ để coi là thời gian phơi nhiễm thực tế.

## 4. Gắn nguồn đo với hàng theo khoảng thời gian

### 4.1. Liên kết phải có điểm bắt đầu và kết thúc

Một cảm biến có thể được sử dụng lại cho nhiều chuyến. Một kiện có thể qua nhiều khoang, xe và nguồn đo. Vì vậy cần lưu các liên kết có hiệu lực theo thời gian, chẳng hạn:

```text
Kiện K1, K2 thuộc lồng L1:     [07:55, 08:22)
Lồng L1 nằm trên chuyến C01:  [07:55, 08:22)
Nguồn đo S12 đại diện L1:     [07:55, 08:22)
Kiện K1, K2 tại khu B-HOLD:   [08:22, thời điểm rời khu)
Nguồn đo B06 đại diện khu này theo phạm vi đã xác nhận.
```

Ký hiệu `[bắt đầu, kết thúc)` nghĩa là tính mốc bắt đầu, không tính mốc kết thúc. Mẫu tại đúng `08:22` cần được gán theo liên kết mới, nếu quy tắc đo và mốc chuyển giao đã được xác nhận như trên. Doanh nghiệp có thể dùng quy ước khác nhưng phải thống nhất để không có hai nơi cùng nhận một mẫu hoặc không nơi nào nhận.

Mẫu đo lúc `08:15` của `S12` vẫn liên quan `K1`, `K2` dù tới hệ thống lúc `08:23`, sau khi hai kiện đã dỡ khỏi lồng. Ngược lại, mẫu `08:25` của `S12` không tiếp tục đại diện cho hai kiện chỉ vì lịch sử từng gắn với chúng.

### 4.2. Các điểm dễ mất liên kết

- Sang xe, đổi đầu kéo hoặc đổi khoang nhưng không cập nhật phạm vi đo.
- Tách một phần kiện khỏi pallet rồi tiếp tục dùng nhiệt độ pallet cho toàn bộ kiện cũ.
- Ghép kiện mới vào lồng mà không quét thời điểm nhập lồng.
- Tháo nguồn đo để nạp pin hoặc thay thiết bị nhưng vẫn hiển thị mẫu cũ như đang theo dõi.
- Dỡ hàng tại bãi chờ, chưa gán nguồn đo mới, trong khi màn hình vẫn chỉ hiện nguồn đo trên xe đã rời đi.

Mỗi lần chia tách hoặc gom hàng cần làm rõ tập kiện trước và sau, mốc hiệu lực, người thực hiện và bằng chứng xác nhận. Nếu không xác định được phạm vi, đánh dấu **chưa xác định phạm vi ảnh hưởng** và chuyển xử lý. Không tùy tiện áp số đo của nguồn gần nhất cho kiện thiếu dữ liệu.

Một nguồn đo đại diện cho một khu vực chỉ có ý nghĩa khi cách bố trí, phạm vi và tiêu chí chấp nhận đã được đơn vị chịu trách nhiệm quy định. Phần mềm không thể bù cho việc đặt thiết bị không đại diện đúng vị trí hàng.

## 5. Nhật ký cần lưu và ý nghĩa đối với vận hành

### 5.1. Nhóm dữ liệu tối thiểu

| Nhóm | Dữ liệu chính | Mục đích sử dụng |
|---|---|---|
| Định danh | Mã kiện, vận đơn liên quan, chuyến, chặng, lồng/khoang, nguồn đo | Tìm đúng hàng bị ảnh hưởng và chặng cần can thiệp |
| Mẫu đo | Mã sự kiện nguồn, số thứ tự nếu có, giá trị gốc, đơn vị, thời điểm đo, thời điểm hệ thống nhận | Phân biệt diễn biến thực tế với độ trễ truyền tin |
| Chất lượng dữ liệu | Trạng thái kiểm tra nguồn đo theo yêu cầu dịch vụ, cờ đồng hồ bất thường, dữ liệu không hợp lệ | Không dùng bằng chứng đáng ngờ để kết luận “đạt” |
| Liên kết theo thời gian | Đối tượng được đo, phạm vi, thời gian hiệu lực, người xác nhận | Gán mẫu đến muộn vào đúng tập kiện |
| Nhật ký quét | Kiện, thao tác, địa điểm, người/thiết bị quét, thời điểm thao tác và thời điểm đồng bộ | Xác minh nhận, xuất, tách, nhập lồng và tình trạng làm việc ngoại tuyến |
| Bàn giao | Bên giao, bên nhận, danh sách kiện thực nhận, thời điểm, ngoại lệ, tham chiếu biên bản/ảnh | Xác lập trách nhiệm giữ hàng và điều kiện nhận |
| Hồ sơ ngoại lệ | Quy tắc kích hoạt, phiên bản, phạm vi kiện, thời điểm xảy ra và phát hiện, người xử lý | Theo dõi hành động và ngăn lỗi lặp lại |
| Quyết định | Giữ, tiếp tục, chuyển khu phù hợp, trả về hoặc hướng xử lý được phép; người duyệt và căn cứ | Phân biệt dữ liệu quan sát với quyền ra quyết định |

Không cần đưa mọi trường lên màn hình tài xế. Người lái hoặc nhân viên trung chuyển cần thấy rõ: kiện nào bị tác động, điểm đến hoặc khu nhận nào được phép, thao tác nào bị chặn và liên hệ vai trò nào để xử lý.

### 5.2. Bốn loại thời điểm không được trộn lẫn

1. **Thời điểm đo:** điều kiện môi trường được ghi nhận khi nào.
2. **Thời điểm nhận dữ liệu:** trung tâm biết thông tin đó khi nào.
3. **Thời điểm thao tác thực tế:** dỡ kiện, nhận giữ, tách lồng xảy ra khi nào.
4. **Thời điểm xác nhận hoặc quyết định:** ai chấp thuận hành động và lúc nào.

Lưu múi giờ hoặc độ lệch giờ nhất quán. Nếu đồng hồ thiết bị sai, cần giữ nguyên dấu thời gian gốc, ghi nhận cách hiệu chỉnh và ai xác nhận; không âm thầm sửa thời điểm để dữ liệu trông khớp. Khi chưa xác định được thứ tự đáng tin cậy, hồ sơ phải nêu hạn chế thay vì kết luận khoảng thời gian đã đạt điều kiện.

### 5.3. Dữ liệu quan sát không bị xóa bởi quyết định xử lý

Nếu người có thẩm quyền cho tiếp tục sau khi xem xét ngoại lệ, lịch sử vẫn phải ghi “đã có mẫu vượt dải, đã xử lý theo quyết định Q”. Không biến các mẫu đó thành mẫu đạt hoặc đổi lý do thành “không có sự cố”. Tương tự, đóng cảnh báo chỉ là đóng công việc theo dõi; việc giải phóng hàng là quyết định riêng.

## 6. Tổ chức kiểm soát theo các điểm vận hành

### 6.1. Trước khi nhận và xếp hàng

- Kiểm tra hồ sơ dịch vụ và phạm vi áp dụng cho từng kiện hoặc nhóm kiện.
- Xác nhận nguồn đo thuộc phạm vi sử dụng được chấp nhận, có thể nhận diện và có dữ liệu đầu kỳ theo yêu cầu.
- Quét kiện vào lồng/khoang, xác nhận người chịu trách nhiệm và các trường hợp ghép hàng không tương thích với dịch vụ.
- Ghi nhận điều kiện lúc nhận theo quy trình. Nếu có ngoại lệ tồn tại trước khi nhà vận chuyển nhận giữ, lưu bằng chứng và điều kiện chấp nhận; không quy mọi sự cố phát hiện sau cho chặng vận tải.

### 6.2. Khi xuất phát và trong chặng đường dài

Cổng xuất hàng kiểm tra danh sách kiện thực xếp, liên kết nguồn đo, yêu cầu giữ và dữ liệu bắt buộc. Thông báo “cảm biến đang hoạt động” không thay thế việc kiểm tra đúng cảm biến đang đại diện cho đúng hàng.

Trong hành trình, bộ phận điều hành nhận cảnh báo cùng chuyến, tập kiện và điểm bàn giao sắp tới. Hành động phải nằm trong quy trình vận hành được duyệt: liên hệ người đang giữ hàng, xác minh trạng thái thiết bị, phối hợp điểm nhận có khả năng tiếp nhận, hoặc thực hiện phương án đã được phân quyền. Không để cảnh báo chỉ nằm trong bảng điều khiển mà không có người nhận việc.

### 6.3. Tại trung chuyển

Đây là điểm rủi ro cao về **đứt bằng chứng**, kể cả khi xe và kho đều có nguồn đo riêng. Bài toán nằm ở khoảng hàng chờ dỡ, chờ phân loại, chuyển giữa hai vùng và việc thay đổi tập kiện trong từng lồng.

Tại bước nhận, nên phân biệt:

- Số kiện dự kiến theo bảng kê với số kiện quét nhận thực tế.
- Đã nhận giữ vật lý với đã chấp nhận điều kiện hàng.
- Ngoại lệ đã biết, khoảng dữ liệu chưa được xác minh và bằng chứng chưa đồng bộ.
- Tập kiện được đưa tiếp vào chuyến sau với tập kiện giữ lại.

Khi kho nhận có điều kiện, biên bản phải cho thấy bên nào đang giữ hàng, vị trí giữ và yêu cầu chưa giải quyết. Không để hai bên cùng cho rằng bên kia chịu trách nhiệm vì ký nhận chỉ ghi chung “đủ hàng”.

### 6.4. Chặng cuối và kết thúc theo dõi

Hết chặng đường dài chưa phải hết trách nhiệm kiểm soát nếu dịch vụ còn bao gồm kho đích và giao cuối. Nguồn đo và phạm vi cần được nối tiếp đến mốc kết thúc đã thỏa thuận.

Bằng chứng giao hàng, nếu có, phải gắn với đúng lần giao và đúng kiện thực giao. Ảnh nhận hàng hoặc chữ ký không tự chứng minh toàn bộ hành trình đạt nhiệt độ. Báo cáo hành trình cũng không thay bằng chứng người nhận đã nhận hàng. Nếu giao một phần, các kiện còn giữ lại vẫn cần hồ sơ riêng; chỉ những kiện thực giao mới được ghi nhận trong kết quả lần giao đó.

## 7. Thiết kế trạng thái để không che mất ngoại lệ

Không nên gom mọi thứ vào các trạng thái “bình thường”, “cảnh báo”, “xong”. Có thể tách thành bốn nhóm độc lập:

| Nhóm | Ví dụ giá trị | Quy tắc quan trọng |
|---|---|---|
| Tiến độ vận chuyển | Đang vận chuyển; đến điểm trung chuyển; đã nhận giữ; đã xếp chặng sau | Chỉ thay đổi theo sự kiện vận hành phù hợp |
| Tính đầy đủ và cập nhật dữ liệu | Đủ theo quy tắc; mất tính cập nhật; còn khoảng trống; nguồn chưa xác minh | Không có dữ liệu không được coi là nhiệt độ đạt |
| Ngoại lệ nhiệt độ | Chưa ghi nhận vượt dải; cần kiểm tra; đã thỏa điều kiện giữ | “Chưa ghi nhận” không đồng nghĩa được chứng nhận chất lượng |
| Quyết định xử lý | Chưa có quyết định; đang giữ; cho tiếp tục theo phê duyệt; xử lý khác được duyệt | Trở lại dải không tự chuyển từ giữ sang cho đi |

Một kiện có thể đồng thời ở trạng thái: **đã nhận tại kho B / đủ mẫu sau đồng bộ / đã phát hiện vượt dải / đang giữ**. Đây là thông tin nhất quán, không phải lỗi trạng thái.

Các chặn nghiệp vụ nên áp dụng tại thao tác có hậu quả: đóng bảng kê xuất, xác nhận xếp xe, cho xuất cổng hoặc giao cho bên tiếp theo. Nếu chỉ hiển thị màu đỏ nhưng vẫn cho xuất như thường, hệ thống mới dừng ở việc thông báo, chưa thực hiện kiểm soát đã thỏa thuận.

Nếu được phép ngoại lệ, hành động vượt chặn phải có quyền cụ thể, lý do, phạm vi kiện, căn cứ và dấu vết phê duyệt. Không dùng nút “xác nhận đã xem” để ngầm cấp quyền tiếp tục vận chuyển.


### Luồng bằng chứng đến quyết định chuyển tiếp

```mermaid
flowchart TD
    A["Tiếp nhận mẫu và giữ dấu thời gian gốc"] --> B{"Nguồn, giờ và nội dung hợp lệ?"}
    B -->|Không hoặc chưa rõ| X["Mở xác minh, không dùng mẫu để xác nhận đạt"]
    B -->|Có| C{"Bản phát lại cùng sự kiện và nội dung?"}
    C -->|Có| D["Ghi dấu gửi lại, chỉ tính một mẫu"]
    C -->|Không| E["Gán kiện theo phạm vi tại thời điểm đo"]
    E --> F["Sắp theo thời điểm đo và đánh giá quy tắc"]
    F --> G{"Có yêu cầu giữ hoặc hồ sơ chưa giải quyết?"}
    X --> H["Tìm người giữ hiện tại, giao việc xử lý"]
    G -->|Có| H
    H --> I["Nhận giữ có điều kiện và chặn xuất đúng kiện"]
    I --> J["Người có thẩm quyền xem hồ sơ và ghi quyết định"]
    J --> K{"Đủ căn cứ và được phép tiếp tục?"}
    K -->|Chưa| I
    K -->|Có| L["Kiểm tra lại điều kiện xuất và bảng kê thực xếp"]
    G -->|Không| L
    L --> M["Bàn giao chặng sau, nối tiếp phạm vi đo"]
```

Sơ đồ mô tả cổng kiểm soát vận hành, không phải cơ chế tự kết luận chất lượng. Nhánh bản phát lại kết thúc ở ghi nhận dấu vết vì không có mẫu độc lập mới; xung đột cùng mã nhưng khác nội dung đi nhánh xác minh, không bị loại như bản gửi lại thông thường.

## 8. Mất kết nối, quét trùng và cập nhật sai thứ tự

### 8.1. Phân biệt ba tình huống thiếu thông tin

| Tình huống | Điều có thể nói | Điều chưa được kết luận |
|---|---|---|
| Chưa nhận được mẫu mới ở trung tâm | Theo dõi trực tuyến bị gián đoạn hoặc dữ liệu đang trễ | Thiết bị đã ngừng đo, hàng đã vượt dải hoặc hàng vẫn đạt |
| Đã có dữ liệu sau đó nhưng còn khoảng trống theo thời điểm đo | Hồ sơ chưa đủ cho khoảng trống; cần tìm dữ liệu bù hoặc xử lý theo quy định | Nội suy ra một đường nhiệt độ đẹp để coi như có bằng chứng |
| Có mẫu nhưng sai nguồn, sai đồng hồ hoặc không đáng tin | Bằng chứng cần xác minh | Coi mẫu hợp lệ chỉ vì giá trị nằm trong dải |

Khi kết nối trở lại, thiết bị có thể gửi bù. Hệ thống cần đánh giá lại hồ sơ theo **thời điểm đo**, nhưng vẫn giữ lịch sử trung tâm đã thiếu thông tin trong khoảng nào. Đủ dữ liệu sau chuyến và theo dõi được kịp thời trong chuyến là hai kết quả khác nhau.

### 8.2. Xử lý trùng không làm mất hành động có thật

- Mẫu đo cùng nguồn, cùng mã sự kiện và cùng nội dung được gửi lại là bản phát lại; chỉ tính một lần cho quy tắc hai mẫu.
- Cùng mã sự kiện nhưng nội dung khác là xung đột cần xác minh, không tùy tiện dùng bản đến cuối.
- Hai mẫu có mã khác nhau chưa chắc độc lập nếu thiết bị có lỗi phát trùng. Cần dùng quy tắc định danh và chất lượng dữ liệu đã thống nhất, không tùy tiện coi hai giá trị giống nhau là trùng vì nhiệt độ có thể thực sự không đổi.
- Hai lượt quét cùng kiện có thể là quét lại một thao tác, nhưng cũng có thể là nhận hàng rồi xếp hàng. Khử trùng phải xét loại thao tác và mã sự kiện, không chỉ mã kiện.

### 8.3. Dữ liệu đến muộn phải kích hoạt việc cần làm ở hiện tại

Giả sử mẫu đến muộn chứng minh điều kiện giữ đã xuất hiện ở chặng trước. Hệ thống không “quay ngược” việc bàn giao vật lý đã xảy ra. Nó cần:

1. Gắn mẫu vào đúng chặng và đúng tập kiện tại thời điểm đo.
2. Tính lại quy tắc, ghi thời điểm điều kiện được thỏa và thời điểm mới phát hiện.
3. Xác định vị trí, người giữ và bảng kê hiện tại của các kiện liên quan.
4. Tạo hoặc cập nhật hồ sơ ngoại lệ, ngăn thao tác tiếp theo nếu còn trong quyền kiểm soát.
5. Thông báo cho người cần xử lý theo quy trình; nếu kiện đã ra khỏi mạng lưới, chuyển cấp có thẩm quyền xử lý theo thỏa thuận, không tự sửa lịch sử thành “chưa giao”.

Chỉ sửa một con số trên biểu đồ là không đủ. Giá trị nghiệp vụ nằm ở khả năng tìm đúng hàng và hành động khi phát hiện muộn.

### 8.4. Khi điểm trung chuyển làm việc ngoại tuyến

Nhật ký quét ngoại tuyến phải lưu thời điểm thao tác, người thực hiện, thiết bị và thứ tự sự kiện để đồng bộ sau. Trước khi xuất hàng, cần có quy tắc rõ: được dùng bằng chứng cục bộ nào, ai được xác nhận và trường hợp nào phải giữ lại chờ xác minh.

Không tự coi mọi thao tác ngoại tuyến là hợp lệ để cho xuất, cũng không để người dùng lách bằng cách đổi giờ thiết bị. Khi hai điểm đều ghi nhận đang giữ cùng kiện, tạo chênh lệch bàn giao để xử lý; không chọn bản cập nhật mới nhất theo thời điểm gửi lên làm sự thật duy nhất.

## 9. Sản phẩm mẫu: mẫu nóng đến sau khi đã bàn giao

### 9.1. Dữ kiện

Áp dụng chính sách giả lập ở mục 3. Tất cả thời điểm trong ví dụ cùng múi giờ. `K1`, `K2` thuộc `L1` và được `S12` đại diện từ `07:55` đến trước `08:22`. `K3` thuộc lồng khác, có hồ sơ đầy đủ, không có cảnh báo và không bị ảnh hưởng bởi `S12`.

Chặng xe từ kho A đến kho B bắt đầu `08:00`. Kho B nhận giữ `K1`, `K2` lúc `08:22` vào khu chờ xử lý, từ đó nguồn đo `B06` được xác nhận đại diện cho khu chứa hai kiện. Việc nhận này không phải phê duyệt giải phóng hàng.

| Hệ thống nhận hoặc ghi nhận lúc | Sự kiện thực tế | Cách hiểu nghiệp vụ |
|---|---|---|
| 08:00 | `S12` đo lúc 08:00, `20°C` | Mẫu hợp lệ trong dải |
| 08:05 | `S12` đo lúc 08:05, `20,5°C` | Mẫu hợp lệ trong dải |
| 08:10 | `S12` đo lúc 08:10, `23°C` | Một mẫu vượt phía trên; mở yêu cầu kiểm tra cho `K1`, `K2` |
| 08:18 | Chưa nhận thêm mẫu sau 08:10 | Đã quá 7 phút; cảnh báo mất tính cập nhật |
| 08:20 | `S12` đo lúc 08:20, `21,5°C` | Có thông tin mới nhưng còn khoảng 08:10–08:20 chưa đủ mẫu; không xóa yêu cầu kiểm tra |
| 08:21 | Xe đến kho B | Mốc đến không tự xác nhận đã nhận đủ hoặc điều kiện hàng đạt |
| 08:22 | Kho B quét nhận `K1`, `K2`, lập nhận có điều kiện | B đang giữ hàng; hai kiện chưa được chuyển tiếp vì hồ sơ chưa giải quyết |
| 08:23 | Nhận bù mẫu `S12` đo lúc 08:15, `23,5°C` | Mẫu thuộc hành trình trước khi dỡ; hai mẫu 08:10 và 08:15 thỏa điều kiện giữ |
| 08:25 | `B06` đo lúc 08:25, `20°C` | Điều kiện hiện tại trong dải không tự giải phóng hai kiện |

### 9.2. Kết quả phải thể hiện

Sau khi có mẫu bù, thứ tự theo thời điểm đo là: `20 → 20,5 → 23 → 23,5 → 21,5°C`. Mẫu cuối nằm trong dải nhưng trước đó đã có hai mẫu vượt phía trên liên tiếp, cách nhau 5 phút.

- **Thời điểm điều kiện giữ được thỏa:** `08:15`.
- **Thời điểm trung tâm phát hiện đủ bằng chứng:** `08:23`.
- **Phạm vi:** `K1`, `K2`, theo liên kết có hiệu lực tại `08:10` và `08:15`.
- **Nơi cần thực hiện giữ lúc phát hiện:** kho B, không phải xe đã kết thúc việc giữ hai kiện.
- **Đơn vị không bị giữ theo sự cố này:** `K3`. Nếu có vấn đề khác thì đánh giá bằng hồ sơ riêng.

Trong cửa sổ đo từ `08:00` đến `08:20`, tính cả hai đầu mốc, kỳ vọng 5 mẫu. Ngay sau `08:20` mới có 4/5 mẫu, tương đương 80% độ đầy đủ theo lịch mẫu. Sau `08:23` có 5/5, tương đương 100%. Tuy nhiên vẫn phải ghi nhận đã có gián đoạn khả năng theo dõi trực tuyến và phát hiện muộn. Hai mẫu vượt dải trên năm mẫu không có nghĩa hàng đã ở ngoài dải 40% thời gian.

Bảng kê chuyến tiếp theo chỉ được đưa các kiện đủ điều kiện xuất vào danh sách thực xếp. Nếu trước đó đã dự kiến `K1`, `K2` trên bảng kê, ghi nhận việc rút hoặc không xếp với lý do và liên kết hồ sơ ngoại lệ; không xóa dấu vết dự kiến để che chênh lệch. `K3` có thể đi tiếp nếu đáp ứng đầy đủ các điều kiện độc lập của nó.

### 9.3. Hồ sơ đầu ra hoàn chỉnh của ca kiểm soát

Các mã hồ sơ dưới đây là mã giả định nội bộ của ví dụ, không phải đường dẫn tới chứng từ thực. Điểm kết thúc ca là **kho B xác nhận đã giữ đúng hàng và bảng kê tiếp theo không chứa hàng bị chặn**; quyết định chất lượng cuối cùng nằm ngoài phạm vi ca này.

| Sản phẩm | Nội dung phải ghi tại cuối ca |
|---|---|
| Liên kết phạm vi | `K1,K2 → L1 → S12` trong `[07:55,08:22)`; sau đó `K1,K2 → B-HOLD → B06` từ `08:22`, theo phạm vi đã xác nhận |
| Biên bản `BB-51` | A giao, B nhận giữ `K1,K2` lúc `08:22`; đủ hai kiện vật lý, nhận có điều kiện vì hồ sơ chưa giải quyết; không có nội dung chứng nhận đạt nhiệt độ |
| Hồ sơ `EX-51` | Mở kiểm tra theo mẫu `08:10`; cập nhật yêu cầu giữ phát hiện `08:23`, điều kiện thỏa từ `08:15`; phạm vi `K1,K2`, nguồn `S12`, tham chiếu hai sự kiện đo gốc và phiên bản chính sách mục 3 |
| Trạng thái hiển thị | `K1,K2`: đã nhận tại B / đủ 5 mẫu S12 sau đồng bộ / đã thỏa điều kiện giữ / chưa được giải phóng. `K3` có trạng thái và hồ sơ độc lập |
| Xác nhận hành động | Bổ sung sự kiện giả định lúc `08:26`: nhân viên B quét xác nhận `K1,K2` tại `B-HOLD`, nhận việc `EX-51`; hệ thống lưu người thực hiện, thời điểm và tham chiếu biên bản. Đây là xác nhận thực thi giữ, không phải quyết định cho tiếp tục |
| Bảng kê chuyến sau | Lưu dòng dự kiến của `K1,K2` với kết quả không xếp, lý do `EX-51`; chỉ `K3` được ghi thực xếp sau kiểm tra điều kiện riêng. Không xóa dòng dự kiến để làm khớp số lượng |
| Trách nhiệm tiếp theo | Kho B tiếp tục giữ và duy trì nguồn đo; vai trò có thẩm quyền về hàng/chất lượng nhận hồ sơ để quyết định. Mẫu `20°C` lúc `08:25` không đóng hồ sơ hay mở khóa xuất |

**Bộ quy tắc bàn giao đi kèm hồ sơ:**

| Quy tắc | Điều kiện | Kết quả bắt buộc |
|---|---|---|
| R1 | Đúng kiện, nguồn hợp lệ, khoảng hiệu lực bao phủ thời điểm đo | Mẫu được xét cho kiện; không dùng thời điểm đồng bộ để đổi phạm vi |
| R2 | Bản gửi lại cùng nguồn, mã sự kiện và nội dung | Chỉ tính một lần; giữ dấu vết tiếp nhận lặp |
| R3 | Hai mẫu cao liên tiếp `08:10`, `08:15` được xác nhận | `EX-51` yêu cầu giữ đúng `K1,K2`, tìm B là người giữ hiện tại và chặn xuất |
| R4 | Kho nhận hàng khi hồ sơ chưa đủ, sau đó đủ mẫu nhưng đã thỏa giữ | B được nhận giữ có điều kiện; trạng thái đủ mẫu không thay quyết định giải phóng |
| R5 | Chuyến sau chỉ xếp `K3` | Đối soát dự kiến với thực xếp theo từng kiện, không cập nhật cả `VD-51` thành đã giao |

### 9.4. Vì sao chọn thiết kế này?

1. **Tách hai trục thời gian:** `08:15` dùng để xác định điều kiện đã xảy ra, còn `08:23` dùng để đánh giá khả năng phản ứng. Nếu gộp chúng, báo cáo sẽ che độ trễ hoặc gán sai chặng gây ngoại lệ.
2. **Tách phạm vi bằng chứng khỏi nơi hành động:** hai mẫu thuộc S12 ở chặng cũ nhưng B đang giữ hàng. Giữ lịch sử A–B và giao việc cho B vừa bảo toàn chứng cứ vừa ngăn hàng tiếp tục đi nhầm.
3. **Tách nhận giữ, chất lượng và quyền xuất:** biên bản đủ hai kiện chỉ xác nhận trách nhiệm vật lý. Quyền xuất phải dựa trên hồ sơ ngoại lệ được giải quyết đúng thẩm quyền, không dựa vào màu xanh hiện tại.
4. **Giữ dấu vết dự kiến–thực xếp:** K3 đi tiếp mà K1, K2 ở lại không làm mất chênh lệch bảng kê hoặc kéo sai kết quả giao và COD của cả vận đơn.

**Nhánh biên:** nếu lúc `08:23` phát hiện K2 đã được xếp lên phương tiện khác, không sửa `BB-51` thành chưa từng nhận. Tìm người giữ hiện tại của riêng K2, chặn bước kế tiếp trong quyền kiểm soát và yêu cầu xác nhận thực thi giữ ở vị trí đó; K1 vẫn giữ tại B. Nếu chưa xác định được vị trí hoặc hàng đã ngoài mạng lưới, hồ sơ chuyển cấp theo thỏa thuận và không được đánh dấu “đã thực thi giữ” chỉ vì đã phát cảnh báo.

## 10. Trách nhiệm, bằng chứng và xử lý các hệ quả liên quan

| Vai trò | Trách nhiệm cần xác định | Không mặc nhiên có quyền |
|---|---|---|
| Nhân viên xuất/nhận | Quét đúng kiện, xác nhận vật chứa và phạm vi đo, ghi tình trạng bàn giao | Đổi ngưỡng hoặc tự xóa yêu cầu giữ |
| Người giữ hàng trong chặng | Thực hiện yêu cầu bảo quản, báo sự cố, ghi nhận hành động trong quyền hạn | Kết luận hàng đạt chất lượng chỉ từ màn hình nhiệt độ |
| Điều hành vận tải | Theo dõi cảnh báo, tìm hàng, phối hợp điểm nhận và chuyến sau, chuyển cấp | Phê duyệt bỏ qua chặn nếu chưa được phân quyền |
| Kho trung chuyển | Nhận giữ, tách đúng tập kiện, bố trí khu được phép, kiểm soát xuất tiếp | Dùng ký nhận số lượng thay phê duyệt điều kiện hàng |
| Người có thẩm quyền về hàng/chất lượng theo thỏa thuận | Đánh giá hồ sơ, yêu cầu bằng chứng bổ sung, quyết định hướng xử lý | Xóa hoặc sửa bằng chứng gốc để phù hợp với quyết định |
| Bộ phận hỗ trợ dữ liệu/thiết bị | Xác minh mất kết nối, nguồn đo, đồng hồ, dữ liệu trùng hoặc xung đột | Tự quyết định chất lượng hàng hoặc trách nhiệm bồi thường |

Thời hạn nhận việc, phản hồi và chuyển cấp cần bám vào mốc chuyến tiếp theo, khả năng lưu giữ và thỏa thuận dịch vụ. Một cảnh báo đã gửi nhưng chưa có người nhận xử lý chưa được coi là đã xử lý xong. Việc gửi thông báo cho khách hàng hoặc đối tác phải theo trách nhiệm và mẫu thông tin đã được doanh nghiệp cho phép.

### Trách nhiệm giữ hàng khác với trách nhiệm gây sự cố

Mẫu nóng được đo trong chặng A–B giúp khoanh vùng điều kiện quan sát, nhưng không tự chứng minh lỗi của tài xế hay đơn vị vận tải. Cần đối chiếu điều kiện khi nhận, nguồn đo, phạm vi đại diện, thời gian chờ và các bằng chứng khác. Trong khi xác minh nguyên nhân, bên đang giữ hàng vẫn phải thực hiện biện pháp kiểm soát được giao.

### Liên hệ với giao một phần, bằng chứng giao và COD

Nếu sau đó chỉ `K3` được phép giao, lần giao phải ghi rõ một kiện thực giao và hai kiện chưa giao do giữ xử lý. Vận đơn và đơn hàng được tổng hợp theo quy tắc giao một phần, không lấy trạng thái của kiện cuối vừa cập nhật để ghi đè cả đơn.

Số tiền thu hộ không được tự chia đều theo số kiện hoặc tự chuyển thành “đã thu” vì có người ký nhận một phần. Cần căn cứ phương án COD được duyệt cho phần giao, bằng chứng giao của đúng lần giao và bảng kê thu hộ. Nếu người nhận từ chối hoặc tiền thực thu lệch mức được phép, mở ngoại lệ tài chính riêng, liên kết với lần giao; không gộp lệch tiền thành ngoại lệ nhiệt độ hoặc dùng tiền thu được để đóng hồ sơ hàng đang giữ.

## 11. Tiêu chí nghiệm thu theo tình huống vận hành

Các tiêu chí dưới đây dùng chính sách giả lập của bài. Khi áp dụng thực tế phải thay bằng hồ sơ dịch vụ đã được phê duyệt.

| Tình huống | Cho trước / Khi | Kết quả cần nghiệm thu |
|---|---|---|
| Đúng biên | Nguồn đo hợp lệ, đúng phạm vi; nhận mẫu `16°C` hoặc `22°C` | Mẫu nằm trong dải, không tạo cảnh báo vượt nhiệt độ chỉ từ giá trị đó |
| Một mẫu vượt | Một mẫu `23°C` hợp lệ áp dụng cho hai kiện | Mở cần kiểm tra đúng hai kiện; chưa ghi đã thỏa quy tắc hai mẫu; không kết luận hàng hỏng |
| Hai mẫu hợp lệ | Hai mẫu riêng biệt cùng vượt cao, cách nhau 5 phút, áp dụng cùng kiện | Tạo yêu cầu giữ, gắn quy tắc và phạm vi; chặn thao tác xuất theo chính sách |
| Bản gửi lại | Mẫu `23°C` có cùng mã sự kiện được gửi ba lần | Chỉ một mẫu được tính; không biến thành ba mẫu vượt liên tiếp |
| Mã sự kiện xung đột | Cùng nguồn và mã sự kiện nhưng hai giá trị khác nhau | Gắn cờ xác minh; giữ bằng chứng; không tự ghi đè bằng bản đến cuối |
| Mất tính cập nhật | Quá 7 phút chưa có mẫu mới | Cảnh báo mất tính cập nhật, không tự kết luận nhiệt độ đạt hoặc vượt |
| Dữ liệu bù về đủ | Mẫu đến muộn lấp được khoảng trống hợp lệ | Cập nhật độ đầy đủ nhưng vẫn lưu lần gián đoạn theo dõi trực tuyến và độ trễ phát hiện |
| Mẫu nóng đến muộn | Mẫu `08:15` về lúc `08:23` như tình huống mục 9 | Tính theo thời điểm đo; yêu cầu giữ gửi đến người giữ hiện tại; không làm sai lịch sử bàn giao |
| Đổi nguồn đo | Kiện rời phạm vi `S12` lúc `08:22` | Mẫu `S12` đo sau mốc chuyển không tự áp vào kiện; mẫu cũ đến muộn vẫn xét đúng khoảng hiệu lực |
| Tách một phần | Chỉ một trong hai kiện rời lồng | Cập nhật phạm vi cho từng kiện; không kéo kiện đã rời lồng vào cảnh báo phát sinh sau đó của lồng cũ |
| Quét nhận lặp | Một thao tác nhận kiện được đồng bộ lại | Không tăng số kiện nhận; giữ tham chiếu sự kiện; không làm mất thao tác xếp hàng hợp lệ khác loại |
| Nhận có điều kiện | Kho nhận đủ kiện nhưng dữ liệu còn khoảng trống | Ghi nhận trách nhiệm giữ và vị trí; không tự xác nhận đạt điều kiện hoặc cho xuất |
| Trở về dải | Kiện đang giữ nhận mẫu mới trong dải | Cập nhật điều kiện hiện tại; yêu cầu giữ chỉ được giải quyết bằng quyết định đúng thẩm quyền |
| Giao một phần | Chỉ `K3` được giải phóng và giao | Bằng chứng giao chỉ ghi `K3`; `K1`, `K2` còn hồ sơ giữ; COD theo phương án đã duyệt |
| Quyết định cho tiếp tục | Người có thẩm quyền duyệt cho hai kiện đi tiếp | Lưu người, thời điểm, căn cứ và tập kiện; lịch sử mẫu vượt không đổi; bảng kê xuất mới kiểm tra đúng quyết định |

Cần nghiệm thu cả hai mặt: hệ thống đã tạo đúng cảnh báo và nhân viên có thực hiện được thao tác cần thiết hay không. Một hồ sơ giữ không chỉ có trên báo cáo cuối ngày mà phải hiện ở màn hình hoặc bước kiểm soát trước khi hàng rời điểm đang giữ.

## 12. Báo cáo giúp điều hành, không chỉ vẽ đường nhiệt độ

Một màn hình điều hành hữu ích nên trả lời ngay:

- Chuyến nào sắp đến điểm nhận, kiện nào còn ngoại lệ và ai đang phụ trách?
- Giá trị gần nhất được đo lúc nào, nhận lúc nào, đã cũ bao lâu?
- Có khoảng trống hoặc nguồn đo chưa xác minh không?
- Kiện đang ở đâu, người nào đang giữ, bước nào đang bị chặn?
- Đã có quyết định hay mới chỉ có người bấm xác nhận đã xem?

Biểu đồ nên thể hiện các lần đổi phạm vi đo, bàn giao, khoảng thiếu dữ liệu và mẫu đến muộn. Không nối đường qua khoảng trống mà không đánh dấu, vì đường nối có thể khiến người xem hiểu nhầm điều kiện đã được quan sát liên tục.

Các chỉ số cần định nghĩa mẫu số và cửa sổ tính:

| Chỉ số | Cách hiểu phù hợp | Bẫy thường gặp |
|---|---|---|
| Độ đầy đủ mẫu | Số mẫu hợp lệ nhận được / số mẫu kỳ vọng trong cửa sổ theo lịch đo đã thống nhất | Tính cả bản trùng, mẫu sai nguồn; nhầm đủ mẫu với hàng đạt |
| Độ trễ truyền dữ liệu | Thời điểm nhận trừ thời điểm đo, chỉ khi đồng hồ đủ tin cậy | Dùng thời điểm nhận làm thời điểm xảy ra vượt dải |
| Thời gian nhận xử lý | Từ khi phát hiện ngoại lệ đến khi người phụ trách nhận việc | Coi gửi thông báo là đã có người xử lý |
| Thời gian áp dụng giữ | Từ khi phát hiện cần giữ đến khi vị trí hiện tại xác nhận thực hiện | Chỉ đo trạng thái phần mềm, không xác nhận hàng đã được giữ |
| Tỷ lệ bàn giao đủ bằng chứng | Số lần bàn giao đáp ứng bộ bằng chứng yêu cầu / số lần bàn giao thuộc phạm vi kiểm soát | Dùng số chuyến làm mẫu số cho chỉ số bàn giao |
| Số kiện bị tác động | Đếm kiện duy nhất trong từng sự cố và thời kỳ báo cáo | Đếm lại cùng kiện qua mỗi cảnh báo hoặc mỗi chặng |

Khi đánh giá nhiều chuyến, cần tách chất lượng theo dõi dữ liệu, mức tuân thủ thao tác và kết quả xử lý hàng. Một chuyến không có cảnh báo vì mất toàn bộ dữ liệu không được xếp tốt hơn chuyến có dữ liệu đầy đủ và phát hiện đúng ngoại lệ.

## Lỗi thường gặp và cách sửa

| # | Biểu hiện hoặc cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|---|
| 1 | Chỉ gắn yêu cầu nhiệt độ vào vận đơn | Khi tách lồng không xác định được kiện nào chịu ảnh hưởng | Gắn yêu cầu xuống kiện và vật chứa theo khoảng hiệu lực; S12 tác động K1,K2, không tự kéo K3 vào |
| 2 | Chỉ lưu số đo mới nhất | Mất đoạn vượt dải đã kết thúc và không đánh giá lại được mẫu đến muộn | Giữ chuỗi mẫu gốc, thời điểm đo/nhận và liên kết lịch sử; thêm mẫu 08:15 vào đúng thứ tự thay vì thay thế mẫu 08:20 |
| 3 | Mất mạng được coi là hàng hỏng hoặc mặc nhiên vẫn đạt | Nhầm thiếu quan sát với điều kiện thực tế của hàng | Tạo cờ mất tính cập nhật, tìm dữ liệu bù và xử lý khoảng trống; không đổi thành kết luận chất lượng |
| 4 | Dùng lúc đồng bộ để xác lập chặng và trách nhiệm gây sự cố | Mẫu cũ bị gán cho kho hiện tại, có thể quy trách nhiệm sai | Gán theo thời điểm đo và phạm vi hiệu lực; giao hành động cho người giữ hiện tại nhưng xác minh nguyên nhân bằng hồ sơ chặng |
| 5 | Ký nhận đủ kiện đồng nghĩa chấp nhận chất lượng | Quyền giữ hàng bị trộn với quyền kết luận và cho xuất | Tách xác nhận số lượng, nhận có điều kiện và phê duyệt xử lý; BB-51 nhận hai kiện nhưng vẫn chặn xuất |
| 6 | Mẫu hoặc quét đồng bộ lại được tính là sự kiện mới | Tăng số kiện, tạo giả hai mẫu vượt và cảnh báo giả | Khử trùng theo nguồn, mã và nội dung với loại thao tác; bản nhận lại không tăng số kiện, còn thao tác xếp khác loại vẫn được xét riêng |
| 7 | Giá trị hiện tại trong dải tự xóa ngoại lệ | Bỏ mất quyết định cần có trước khi giải phóng hàng | Lưu trạng thái giữ độc lập với giá trị đo; chỉ cho tiếp tục khi đúng thẩm quyền, tập kiện và căn cứ được duyệt |
| 8 | Kết luận nguyên nhân hoặc bồi thường chỉ từ biểu đồ | Thiếu điều kiện lúc nhận, chất lượng nguồn đo và bằng chứng bàn giao | Đối chiếu hồ sơ đầu kỳ, khoảng đại diện và biên bản; đánh dấu phần chưa biết, chuyển vai trò được giao xác minh thay vì quy lỗi tự động |
| 9 | Chỉ ghi đã gửi cảnh báo, không kiểm tra ai làm | Cảnh báo đúng nhưng hàng vẫn lên chuyến sau | Ghi người nhận việc, vị trí giữ, quét xác nhận thực thi và chặn tại bước xếp/xuất; chưa xác nhận thì chưa tính là đã giữ vật lý |
| 10 | Ngoại lệ nhiệt độ tự đổi cả đơn thành giao thất bại hoặc tự điều chỉnh COD | Trộn nghiệp vụ giao hàng, tiền và điều kiện hàng khiến đối soát sai | Tổng hợp theo kiện thực giao và lần giao; đối chiếu POD cùng bảng kê COD, mở lệch tiền riêng, không dùng tiền để đóng hồ sơ giữ |

## Bài thực hành

Bốn bài độc lập dưới đây đều sử dụng hàng hóa thông thường không có thành phần sinh học, không nguy hại. Áp dụng chính sách giả lập mục 3 khi bài không nêu bổ sung; các đồng hồ và nguồn đo đều hợp lệ nếu không có dữ kiện ngược lại.

### Bài 1. Đánh giá đúng biên và phạm vi

**Đầu vào:** đơn `DH-A`, vận đơn `VD-A` gồm `A1,A2` trong lồng `LA` với nguồn `SA` từ trước `09:00`. `A3` ở lồng khác có hồ sơ độc lập đầy đủ. SA có ba sự kiện khác mã, nhận ngay khi đo: `09:00=16°C`, `09:05=22°C`, `09:10=22,5°C`. Không có mẫu khác, không có phê duyệt ngoại lệ và chưa có lần giao cho người nhận.

**Yêu cầu đầu ra Bài 1:** Lập bảng phân loại ba mẫu và phạm vi ảnh hưởng; kết luận A1,A2 đã thỏa quy tắc giữ hai mẫu hay chưa, có được xuất tự động không; ghi rõ điều không được suy diễn về A3, đơn hàng và vận đơn.

### Bài 2. Quét ngoại tuyến và sự kiện xung đột

**Đầu vào:** `B1` thuộc `LB/SB` suốt `11:00–11:15`; B là người giữ hàng tại cuối cửa sổ. Trung tâm nhận `M01:11:00=20°C` ngay lúc đo; đến `11:09` chưa có mẫu mới. Sau khi kết nối lại lúc `11:13`, trung tâm nhận `M02:11:05=23°C` và `M03:11:10=23,5°C`, đồng thời nhận thêm bản sao M02 cùng nội dung. Lúc `11:14`, lại có bản mang cùng mã M03 nhưng giá trị `21°C`. Kho B đã quét nhận B1 ngoại tuyến lúc `11:11`, mã thao tác `N01`, đồng bộ N01 hai lần lúc `11:13` và `11:14`. Có một sự kiện khác loại `X01` đề nghị xếp B1 đi tiếp lúc `11:15`; chưa có quyết định giải phóng.

**Yêu cầu đầu ra Bài 2:** Viết nhật ký kết quả tại 11:09, 11:13, 11:14 và 11:15; nêu số lần nhận kiện được tính, điều kiện giữ lúc đầu phát hiện và cách xử lý xung đột M03 sau đó. Phân biệt việc không xóa thao tác X01 với việc cho phép thực thi xếp hàng.

### Bài 3. Tách kiện trước khi mẫu đến muộn được đồng bộ

Dùng nguyên chính sách giả lập ở mục 3. Các thời điểm cùng múi giờ; các mẫu dưới đây đều hợp lệ và đồng hồ đã được xác nhận.

- Hai kiện `P1`, `P2` cùng thuộc lồng `L9`, nguồn đo `S9`, từ `10:00`.
- Lúc `10:12`, `P2` được quét tách khỏi `L9`, nhận giữ ở khu B và chuyển sang phạm vi nguồn đo `SB`. Liên kết cũ của `P2` kết thúc trước các mẫu từ `10:12` trở đi. `P1` vẫn ở `L9` đến sau `10:25`.
- Không có mẫu đo nào khác trong cửa sổ `10:00–10:20` ngoài các mẫu được liệt kê. Không có quyết định cho tiếp tục hoặc chấp thuận ngoại lệ tính đến `10:25`.

| Nguồn | Thời điểm đo | Nhiệt độ | Hệ thống nhận lúc |
|---|---|---:|---|
| S9 | 10:00 | 19°C | 10:00 |
| S9 | 10:05 | 22°C | 10:05 |
| S9 | 10:10 | 22,4°C | 10:10 |
| S9 | 10:15 | 22,7°C | 10:24 |
| S9 | 10:20 | 21°C | 10:20 |
| SB | 10:15 | 21°C | 10:15 |
| SB | 10:20 | 21°C | 10:20 |

Lúc `10:24`, hệ thống còn nhận lại chính sự kiện `S9` đo lúc `10:10`, cùng mã và cùng nội dung. Nhân viên đề nghị cho cả hai kiện xuất đi lúc `10:25` vì tất cả giá trị mới nhất đều trong dải.

Hãy trả lời đủ sáu ý:

- **3.1.** Mẫu `22°C` có phải ngoại lệ không?
- **3.2.** Trước khi mẫu bù tới, từng kiện đã có bằng chứng vượt dải nào?
- **3.3.** Sau `10:24`, kiện nào thỏa điều kiện hai mẫu vượt liên tiếp? Vì sao không áp cùng kết luận cho cả hai?
- **3.4.** Bản gửi lại có thay đổi số mẫu vượt hợp lệ không?
- **3.5.** Có thể tự cho cả hai kiện xuất lúc `10:25` không? Cần xử lý hồ sơ nào?
- **3.6.** Với riêng `S9` trong cửa sổ `10:00–10:20` gồm cả hai đầu mốc, độ đầy đủ mẫu ngay sau `10:20` và sau `10:24` là bao nhiêu? Chỉ số đó có đủ để kết luận điều kiện của `P2` sau khi tách không?

### Bài 4. Thiết kế bàn giao, giao một phần và đối soát

**Đầu vào:** `DH-C/VD-C` gồm `C1,C2,C3`. C1,C2 đang ở kho T, đã xác nhận giữ theo hồ sơ `EX-C`, không có phê duyệt cho tiếp tục. C3 có đầy đủ bằng chứng, không bị giữ và được giao trong lần `LG-C1`. Phương án COD cho phần giao C3 đã được duyệt là `300.000 đồng`, không áp dụng cho hai kiện còn giữ. POD của LG-C1 ghi người nhận đã nhận riêng C3; nhật ký giao có một bản đồng bộ lại cùng mã. Bảng kê thu hộ LG-C1 ghi thực thu `280.000 đồng`; chưa có phê duyệt giảm tiền. Bảng kê chuyến mới đang dự kiến cả ba kiện và nhân viên đề nghị xếp tất cả vì nguồn đo tại T hiện trong dải.

**Yêu cầu đầu ra Bài 4:** Viết quyết định cho từng kiện, đối soát bảng kê dự kiến–thực xếp, trạng thái tổng hợp DH-C/VD-C và chênh lệch COD. Viết bốn tiêu chí Given–When–Then kiểm chứng chặn xuất, giao một phần, khử trùng kết quả giao và lệch tiền; chỉ rõ bằng chứng và vai trò cần xử lý tiếp.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

### Đáp án Bài 1

| Mẫu | Phân loại | Tác động |
|---|---|---|
| 09:00, 16°C | Trong dải, đúng biên dưới | Không tạo ngoại lệ vượt dải |
| 09:05, 22°C | Trong dải, đúng biên trên | Không tạo ngoại lệ vượt dải |
| 09:10, 22,5°C | Vượt phía trên | Tạo cần kiểm tra cho A1,A2 vì cùng thuộc phạm vi SA |

A1,A2 mới có một mẫu vượt nên chưa thỏa quy tắc hai mẫu; tuy vậy không được tự cho xuất vì yêu cầu kiểm tra chưa giải quyết. A3 không chịu ảnh hưởng chỉ vì cùng đơn/vận đơn và phải được đánh giá bằng hồ sơ riêng. Chưa có bằng chứng giao cho người nhận nên không ghi đơn/vận đơn đã giao; cũng không ghi cả đơn thất bại từ ngoại lệ của A1,A2.

### Đáp án Bài 2

- **11:09:** đã quá 7 phút từ mẫu gần nhất 11:00; tạo cảnh báo mất tính cập nhật, chưa được kết luận vượt dải hoặc đạt chất lượng.
- **11:13:** M02,M03 là hai mẫu riêng, cùng vượt cao và cách nhau 5 phút, nên lúc này phát hiện điều kiện giữ thỏa từ 11:10 cho B1. Bản sao M02 không tạo thêm mẫu. Dữ liệu bù lấp khoảng trống mẫu nhưng không xóa lần gián đoạn theo dõi trực tuyến. Bản N01 được tính một lần nhận vật lý, vì hai lần đồng bộ cùng thao tác không tạo hai kiện.
- **11:14:** M03 khác nội dung trở thành xung đột cần xác minh; giữ cả hai bản và lịch sử đã phát yêu cầu giữ lúc 11:13. Không tiếp tục dùng M03 như bằng chứng đã chắc chắn hợp lệ, cũng không chọn bản 21°C để tự giải phóng. Điều kiện hai mẫu hiện cần xác minh lại; B1 vẫn bị chặn theo hồ sơ chưa giải quyết và yêu cầu giữ chưa có quyết định tháo bỏ.
- **11:15:** X01 khác loại với N01 nên không bị khử trùng mất, nhưng yêu cầu xếp phải bị từ chối hoặc ghi chưa thực hiện vì hồ sơ chưa được giải quyết. Người giữ hiện tại tại B nhận việc và xác nhận giữ; người có thẩm quyền xử lý hồ sơ sau khi vai trò hỗ trợ xác minh M03. Dấu vết yêu cầu xếp không phải bằng chứng hàng đã được xếp hợp lệ.

### Đáp án Bài 3

- **3.1.** `22°C` nằm trong dải vì biên được tính là đạt.
- **3.2.** Trước `10:24`, cả hai kiện có một mẫu vượt áp dụng tại `10:10`. Việc `P2` đổi nguồn đo và có mẫu mới trong dải không xóa yêu cầu kiểm tra đã phát sinh.
- **3.3.** Sau `10:24`, `P1` có hai mẫu `S9` lúc `10:10` và `10:15` cùng vượt cao, cách nhau 5 phút và đều thuộc phạm vi của nó, nên thỏa điều kiện giữ. Với `P2`, mẫu `S9` lúc `10:15` không áp dụng vì kiện đã rời lồng lúc `10:12`; chưa có bằng chứng thỏa quy tắc hai mẫu cho kiện này.
- **3.4.** Bản gửi lại của mẫu `10:10` không tạo một mẫu độc lập. Nếu đếm bản gửi lại thành mẫu thứ hai rồi giữ `P2`, kết luận đó sai.
- **3.5.** Không tự giải phóng cả hai kiện. `P1` phải được giữ theo quy tắc. `P2` vẫn cần giải quyết yêu cầu kiểm tra từ mẫu `10:10` và đáp ứng các điều kiện xuất theo hồ sơ dịch vụ; không được coi “chưa thỏa hai mẫu” là một quyết định cho đi.
- **3.6.** Nguồn `S9` có 4/5 mẫu ngay sau `10:20`, tức 80%; sau `10:24` là 5/5, tức 100%, không cộng bản gửi lại. Chỉ số này mô tả cửa sổ của `S9`, không chứng minh toàn bộ hồ sơ `P2` sau khi tách. Phải xem nguồn `SB` và bằng chứng tại mốc chuyển phạm vi; các khoảng không có bằng chứng phải được đánh giá theo quy định, không tự lấp bằng số liệu từ lồng cũ.

### Đáp án Bài 4

C1,C2 tiếp tục giữ tại T theo EX-C; mẫu hiện tại trong dải không mở khóa. C3 đã giao trong LG-C1, không được tự ghi lên chuyến mới chỉ vì còn dòng dự kiến. Bảng kê mới phải lưu ba dòng dự kiến với kết quả không xếp và lý do tương ứng: C1,C2 do giữ; C3 do đã giao. Nếu phát hiện C3 thực tế chưa giao thì xử lý xung đột riêng, không âm thầm xóa POD để khớp bảng kê. DH-C/VD-C là giao một phần, không phải tất cả đã giao hay thất bại.

Tiền phải thu theo phương án được duyệt là 300.000 đồng, thực thu 280.000 đồng, thiếu 20.000 đồng. Ghi số thực thu và mở ngoại lệ COD của LG-C1; chưa xác nhận đã thu đủ hoặc đã đối soát xong, không chia tiền theo ba kiện. Vai trò đối soát tài chính kiểm tra bảng kê, chứng từ thu và phương án COD; kho T tiếp tục chịu trách nhiệm giữ C1,C2, còn vai trò được giao về hàng/chất lượng xử lý EX-C độc lập.

1. **Given** C1,C2 có EX-C đang giữ, **When** yêu cầu xếp dù mẫu T trong dải, **Then** chặn xuất hai kiện và lưu lý do, người yêu cầu, hồ sơ liên quan; vì mẫu mới không phải phê duyệt.
2. **Given** POD LG-C1 chỉ xác nhận C3, **When** ghi kết quả giao, **Then** chỉ C3 được ghi đã giao và DH-C/VD-C tổng hợp giao một phần; vì đối tượng thực giao phải khớp bằng chứng.
3. **Given** sự kiện giao LG-C1 đã được xử lý, **When** nhận bản gửi lại cùng mã và nội dung, **Then** không tăng số kiện giao hoặc số tiền ghi nhận; giữ dấu vết đồng bộ vì bản phát lại không phải lần giao mới.
4. **Given** COD duyệt 300.000 đồng và bảng kê thực thu 280.000 đồng, **When** đối soát LG-C1, **Then** ghi thiếu 20.000 đồng, mở hồ sơ lệch và chưa đánh dấu thu đủ; EX-C không được tự đóng vì đây là hai nghiệp vụ khác nhau.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “đủ 100% mẫu theo lịch” không tương đương “hàng đạt chất lượng”?
2. Trách nhiệm giữ hàng hiện tại khác trách nhiệm gây ngoại lệ ở điểm nào?
3. Nếu mẫu được đo đúng lúc kết thúc khoảng liên kết `[bắt đầu,kết thúc)`, cần gán mẫu thế nào?
4. Vì sao hai giá trị giống nhau không đủ để kết luận là bản phát lại?
5. Điều gì xảy ra nếu dùng “đã xem cảnh báo” làm quyền cho xuất?
6. POD và biểu đồ nhiệt độ có thể thay thế nhau trong việc xác nhận giao hàng hay không? Vì sao?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Độ đầy đủ chỉ so số mẫu hợp lệ nhận được với lịch kỳ vọng trong cửa sổ đã định. Các mẫu vẫn có thể vượt dải, nguồn đo có phạm vi hạn chế và khoảng giữa mẫu chưa được quan sát liên tục; kết luận chất lượng cần căn cứ cùng thẩm quyền riêng.
2. Người giữ hiện tại phải thực hiện biện pháp kiểm soát ở vị trí đang giữ, kể cả khi mẫu bất thường thuộc chặng trước. Quy trách nhiệm gây sự cố cần xác minh điều kiện lúc nhận, phạm vi đo, thời điểm và bằng chứng; không suy từ người vừa nhận cảnh báo.
3. Mẫu không thuộc liên kết cũ vì khoảng nửa mở loại mốc kết thúc. Chỉ gán sang liên kết mới nếu phạm vi và mốc bắt đầu đã được xác nhận; nếu chưa có thì ghi khoảng thiếu liên kết, không tự chọn nguồn gần nhất.
4. Nhiệt độ có thể không đổi qua hai lần đo độc lập. Cần xét nguồn, mã sự kiện, thời điểm và nội dung theo quy tắc đã duyệt; ngược lại cùng mã mà nội dung khác là xung đột, không phải bản gửi lại có thể bỏ qua.
5. Nhân viên có thể cho hàng đi dù chưa có đánh giá hay phê duyệt đúng vai trò. Phải tách xác nhận đã xem, nhận việc, xác nhận giữ và quyết định cho tiếp tục, đồng thời kiểm tra quyền tại thao tác xuất.
6. Không. POD chứng minh kết quả của đúng lần giao và đúng kiện, còn hồ sơ nhiệt độ chứng minh phần điều kiện đã quan sát theo nguồn/phạm vi. Có chữ ký không chứng minh cả hành trình đạt điều kiện, và có biểu đồ không chứng minh người nhận đã nhận hàng.

</details>

## Checklist nghiệm thu

- [ ] Mỗi kiện tra được đơn hàng, vận đơn, chặng, vật chứa và người giữ hiện tại; kết quả lần giao không bị suy từ trạng thái trung chuyển.
- [ ] Hồ sơ dịch vụ có phiên bản, dải gồm/không gồm biên, chu kỳ mẫu, khoảng trống cho phép và vai trò phê duyệt rõ ràng.
- [ ] Liên kết kiện–nguồn đo có khoảng hiệu lực, quy ước tại mốc bàn giao và trường hợp tách/gom; mẫu đến muộn thử nghiệm được gán đúng kiện.
- [ ] Nhật ký giữ được thời điểm đo, nhận dữ liệu, thao tác thực tế và quyết định; đồng hồ hoặc phạm vi chưa xác minh không được dùng để xác nhận đạt.
- [ ] Kiểm thử biên 16°C/22°C, một mẫu vượt và hai mẫu cùng phía cách nhau không quá 7 phút cho đúng kết quả theo chính sách giả lập.
- [ ] Mẫu hoặc quét phát lại không tăng số lượng; cùng mã khác nội dung được giữ để xác minh, không bị bản đến cuối ghi đè.
- [ ] Mất tính cập nhật và khoảng trống được hiển thị riêng; gửi bù đủ mẫu không xóa lịch sử gián đoạn hoặc độ trễ phát hiện.
- [ ] Nhận có điều kiện ghi bên đang giữ, vị trí, danh sách thực nhận và ngoại lệ; chữ ký đủ kiện không tự gỡ chặn chất lượng.
- [ ] Yêu cầu giữ tạo chặn tại xếp/xuất đúng tập kiện và có xác nhận thực thi của người giữ hiện tại, kể cả khi mẫu thuộc chặng cũ.
- [ ] Quyết định cho tiếp tục lưu đúng người có quyền, căn cứ, thời điểm và phạm vi; không sửa bằng chứng gốc, không dùng nút đã xem để vượt chặn.
- [ ] Giao một phần khớp POD với kiện và lần giao; bảng kê dự kiến–thực xếp giữ được chênh lệch, COD khớp phương án phần giao và mở lệch tiền riêng.
- [ ] Báo cáo độ đầy đủ nêu rõ cửa sổ và mẫu số, loại bản trùng; biểu đồ không nối qua khoảng thiếu mà không đánh dấu hoặc quy số mẫu thành thời gian phơi nhiễm thực tế.

## Tổng kết

Điểm cốt lõi là duy trì được chuỗi **kiện hàng → phạm vi đo theo thời gian → bằng chứng → ngoại lệ → người giữ hiện tại → quyết định xử lý** qua từng lần bàn giao. Công nghệ chỉ có ích khi chuỗi này giúp đúng người tìm đúng hàng, hiểu đúng giới hạn của dữ liệu và thực hiện đúng hành động trước bước vận hành tiếp theo.

## Tài liệu tham khảo

Các nguồn sau dùng đối chiếu mô hình bằng chứng và thuật ngữ theo dõi hành trình; không phải căn cứ cho các ngưỡng 16–22°C, 5 phút hay 7 phút do bài tự giả lập. Khi áp dụng tiêu chuẩn, cần kiểm tra phiên bản và phạm vi phù hợp với dịch vụ thực tế.

1. [GS1 — EPCIS Standard](https://www.gs1.org/standards/epcis): Tra mô hình sự kiện truy xuất, thời điểm, đối tượng liên quan và dữ liệu cảm biến để thiết kế hồ sơ theo dõi nhiệt độ gắn với hành trình.
2. [GS1 — Core Business Vocabulary (CBV)](https://www.gs1.org/standards): Tra tài liệu CBV để thống nhất từ vựng bước nghiệp vụ và tình trạng đối tượng khi nhận, xuất, giữ và bàn giao; từ vựng không thay quyền phê duyệt chất lượng.
3. [ISO — ISO 23412:2020, dịch vụ giao kiện kiểm soát nhiệt độ gián tiếp bằng đường bộ có trung chuyển](https://www.iso.org/): Tra cứu theo mã tiêu chuẩn trong danh mục chính thức để đối chiếu phạm vi dịch vụ và các điểm kiểm soát giao nhận, trung chuyển; không suy yêu cầu của tiêu chuẩn từ các số liệu minh họa trong bài.
