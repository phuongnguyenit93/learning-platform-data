# Máy in nhãn, chất lượng mã và ảnh hưởng của nhãn lỗi đến chia chọn

> **Trọng tâm bài học:** Phân tích máy in nhãn và chất lượng mã như một điểm kiểm soát để đúng kiện được đưa vào đúng luồng chia chọn. **Nguyên tắc cốt lõi:** Đọc được mã chưa chứng minh nhãn đúng kiện hoặc nghiệp vụ được chấp nhận; sửa và in lại nhãn phải giữ định danh, lịch sử, trách nhiệm và dữ liệu COD đã xác thực.

## Mục tiêu học tập

- Phân biệt mã kiện, mã vận đơn, mã công việc in và phiên bản nhãn trong một đơn nhiều kiện.
- Thiết kế điều kiện giải phóng kiện sau khi kiểm tra nội dung, bản in, cách dán và hiệu lực vận hành của nhãn.
- Xác định quy tắc cho in lại có quyền, công việc in chưa rõ kết quả và hai kiện vật lý cùng mang một mã.
- Viết tiêu chí nghiệm thu cho quét trùng, sự kiện đến muộn và mất kết nối mà không làm sai số kiện hoặc trạng thái.
- Đối chiếu nhật ký quét, bằng chứng giao hàng và bảng kê COD để tách lỗi nhãn khỏi giao một phần và chênh tiền nộp.

Trong một trung tâm chia chọn, kiện hàng có thể còn nguyên vẹn nhưng vẫn không đi tiếp được vì nhãn nhòe, thiếu mã, dán qua mép gấp hoặc mang thông tin tuyến đã hết hiệu lực. Ngược lại, máy quét có thể đọc được một mã rất rõ nhưng mã đó lại thuộc kiện khác. Vì vậy, “in được nhãn” không đồng nghĩa với “kiện đủ điều kiện chia chọn”.

Bài học xem máy in nhãn và mã trên nhãn như một phần của luồng kiểm soát hàng hóa: nhận đúng đối tượng, xác định đúng hướng xử lý, lưu đúng bằng chứng và chuyển trách nhiệm có kiểm soát. Mục tiêu không phải lựa chọn thông số phần cứng, mà là phân tích nhãn lỗi tác động thế nào đến vận hành kho, chia kiện, trung chuyển, giao nhận, thu hộ và hoàn hàng; từ đó xác định yêu cầu và tiêu chí nghiệm thu có thể kiểm chứng.

Các tình huống và số liệu trong bài là giả định học tập cho hàng hóa thông thường, không nguy hiểm. Việc sửa hoặc in lại nhãn chỉ được thực hiện theo quyền hạn và thông tin đã xác thực; không dùng nhãn mới để che giấu sai lệch hoặc vượt qua điểm kiểm soát.

## 1. Nhãn đang đại diện cho đối tượng nào?

### 1.1. Phân biệt bốn đối tượng trước khi thiết kế nhãn

| Đối tượng | Ý nghĩa trong nghiệp vụ | Quan hệ cần làm rõ khi quét nhãn |
|---|---|---|
| Đơn hàng | Yêu cầu thương mại của người mua hoặc người gửi, gồm hàng hóa và điều kiện thực hiện | Một đơn có thể được đóng thành nhiều kiện; chưa thể suy ra cả đơn đã xong từ một kiện |
| Kiện hàng | Đơn vị vật lý được đóng gói, nhận diện và xử lý trong kho hoặc mạng lưới vận chuyển | Một kiện có thể qua nhiều điểm quét; in lại nhãn không tạo thêm một kiện |
| Vận đơn | Hồ sơ/yêu cầu vận chuyển theo mô hình của đơn vị vận hành | Một vận đơn có thể liên kết một hoặc nhiều kiện tùy quy ước; cần công bố rõ, không mặc định mã vận đơn là mã kiện |
| Lần giao | Một lần thực hiện giao cho người nhận của kiện hoặc nhóm kiện được giao cùng nhau | Giao lại phải có nhận diện lần giao; in lại nhãn không tạo bằng chứng giao thành công hay tự tạo lần giao mới |

Ví dụ, đơn `DH-482` được đóng thành hai kiện `K-482-A`, `K-482-B` dưới vận đơn `VD-482`. Nếu hai nhãn cùng chỉ chứa mã `VD-482`, điểm chia chọn có thể biết hồ sơ vận chuyển nhưng chưa biết kiện vật lý nào đã qua cửa. Đếm hai lượt quét mã vận đơn cũng không chứng minh đã nhận đủ hai kiện: đó có thể là cùng một kiện được quét hai lần.

Trong mô hình giả định của bài, mã dùng để chia chọn nhận diện từng kiện. Hệ thống tra cứu từ mã kiện sang vận đơn, đơn hàng và tuyến hiện hành. Nếu thực tế doanh nghiệp dùng cách khác, BA cần ghi rõ quy tắc phân biệt các kiện con và cách đối soát đủ/thiếu kiện trước khi chốt yêu cầu.

### 1.2. Ba lớp thông tin không nên bị trộn lẫn

Một nhãn thường hỗ trợ đồng thời ba nhu cầu:

- **Định danh:** kiện nào đang được xử lý. Phần này phải ổn định trong suốt vòng đời của cùng kiện.
- **Chỉ dẫn vận hành:** đi điểm nào, vào luồng nào, xử lý thường hay ngoại lệ. Phần này có thể thay đổi theo việc điều tuyến được phê duyệt.
- **Thông tin cho người thao tác:** mã dạng chữ/số, địa chỉ hoặc chỉ dẫn cần thiết để xác minh khi mã không đọc được.

Nhãn không thay thế hồ sơ nguồn. Thông tin người nhận, tiền COD và tuyến in trên giấy có thể cũ sau một thay đổi hợp lệ. Cần xác định tại từng công đoạn dữ liệu nào là nguồn quyết định, khi nào nhãn phải được thay và khi nào phải giữ kiện lại để xác minh. Không cho phép người thao tác chọn tùy ý giữa thông tin trên nhãn và màn hình để đạt trạng thái mong muốn.

Mã định danh kiện nên được phân biệt với mã yêu cầu in và phiên bản nhãn. Nếu hệ thống cần nhận diện lần phát hành nhãn, nó phải có cách liên kết các thông tin này mà không biến mỗi bản in thành một kiện mới. Không phải mọi loại máy quét đều đọc được mọi trường; khả năng lấy phiên bản nhãn cần được kiểm chứng trong thiết kế thiết bị và luồng thực tế.

## 2. Luồng in nhãn là một quy trình vận hành

### 2.1. Từ yêu cầu in đến kiện được phép đi tiếp

Luồng điển hình có thể diễn đạt như sau:

```mermaid
flowchart TD
    A["Xác nhận kiện và dữ liệu nguồn"] --> B["Tạo yêu cầu in gắn kiện và phiên bản dữ liệu"]
    B --> C["Gửi máy in đúng trạm và đối chiếu nhãn thực nhận"]
    C --> D{"Nhãn đúng và kết quả in xác định?"}
    D -->|Có| E["Gắn nhãn vào đúng kiện"]
    E --> F["Quét kiểm tra và đối chiếu hiệu lực"]
    F --> G{"Đạt điều kiện giải phóng?"}
    G -->|Có| H["Ghi kết quả kiểm tra rồi đưa vào chia chọn"]
    D -->|Không| I["Giữ kiện tại vị trí ngoại lệ có người phụ trách"]
    G -->|Không| I
    I --> J["Xác minh hồ sơ và phân loại lỗi"]
    J --> K{"Đủ quyền và điều kiện in lại?"}
    K -->|Có| B
    K -->|Không| L["Chờ xử lý có thẩm quyền và giữ dấu vết"]
```

Nhánh quay lại yêu cầu in chỉ áp dụng sau xác minh và xử lý công việc cũ/nhãn cũ theo quy trình; không phải lệnh tự động in lại khi chưa rõ kết quả. Sau khi qua kiểm tra nhãn, kiện vẫn cần sự kiện chia chọn và bàn giao hợp lệ riêng để chuyển trách nhiệm.

Một lệnh in có thể bị treo, in thiếu, ra nhiều bản hoặc ra sau khi nhân viên đã chuyển sang kiện khác. Vì vậy, phân tích phải đi tới hành động gắn nhãn lên kiện, không dừng ở thông báo “đã gửi máy in”.

Các trạng thái dưới đây là gợi ý mô hình hóa, không phải tên trạng thái bắt buộc cho mọi doanh nghiệp:

| Mốc | Điều đã biết | Điều chưa thể khẳng định |
|---|---|---|
| Đã tạo yêu cầu in | Hệ thống có yêu cầu liên kết với kiện và dữ liệu nguồn | Máy in đã nhận hoặc đã in ra giấy |
| Đã gửi yêu cầu | Yêu cầu đã đi đến thành phần tiếp nhận theo khả năng tích hợp | Nhãn đã ra đủ, đúng chiều, không nhòe |
| Thiết bị phản hồi hoàn tất, nếu có | Thiết bị báo đã xử lý công việc in | Nhãn đã được gắn vào đúng kiện và đọc được tại điểm chia chọn |
| Đã kiểm tra nhãn trên kiện | Có kết quả kiểm tra theo quy trình đã định | Kiện đã rời kho hoặc bên nhận đã tiếp nhận trách nhiệm |
| Đã quét vào điểm chia chọn hợp lệ | Có sự kiện nhận diện kiện tại điểm kiểm soát | Đã bàn giao chuyến, đã giao thành công hoặc đã thu COD |

Nếu thiết bị không có phản hồi đáng tin cậy, phải ghi là chưa xác định kết quả vật lý, thay vì tự điền “in thành công”. Kiểm tra tại trạm có thể gồm quét nhãn sau khi dán và đối chiếu đúng kiện. Tùy mức rủi ro, doanh nghiệp có thể kiểm tra mọi kiện hoặc áp dụng phương án kiểm soát khác được phê duyệt; phải nêu rõ phần rủi ro còn lại.

### 2.2. Những gì BA cần quan sát tại trạm

Không chỉ hỏi “máy in có lỗi không”, hãy quan sát:

- Nhân viên xử lý từng kiện hay nhiều kiện song song? Nhãn chờ dán có bị xếp thành chồng không?
- Hai trạm có dùng chung máy in không? Ai chịu trách nhiệm nhãn ra sai thứ tự?
- Khi đổi ca hoặc chuyển máy dự phòng, công việc in đang chờ được nhận diện thế nào?
- Nhãn in ra nhưng không sử dụng được thu hồi và hủy theo quy trình nào để không bị gắn nhầm?
- Kiện mất mã được đặt ở đâu? Có tách khỏi luồng đã đủ điều kiện chia chọn không?
- Điểm quét có xác nhận bằng âm thanh, màn hình hay cả hai? Nhân viên có phân biệt được “đọc được mã” với “nghiệp vụ được chấp nhận” không?
- Nếu nhãn chứa thông tin cá nhân, khu vực chờ in, ảnh minh chứng và nhãn loại bỏ được kiểm soát ra sao?

Kết quả quan sát phải trở thành yêu cầu cụ thể. Ví dụ: chuyển máy dự phòng không được làm các lệnh chưa rõ kết quả tự động in lại hàng loạt; phải đối chiếu công việc, kiện và nhãn thực tế trước khi xử lý tiếp.

## 3. Chất lượng nhãn: đọc được mới chỉ là điều kiện đầu tiên

### 3.1. Bốn lớp chất lượng

| Lớp kiểm tra | Câu hỏi cần trả lời | Ví dụ lỗi |
|---|---|---|
| Đúng nội dung | Nhãn có được tạo từ dữ liệu đúng và đủ cho kiện này không? | Mã kiện A nhưng chỉ dẫn của kiện B; số tiền COD lấy từ dữ liệu cũ |
| Đúng bản in | Các thành phần cần đọc có đầy đủ và rõ ràng không? | Mã bị cắt mép, mất vùng trống xung quanh, vệt trắng cắt qua mã |
| Đúng cách gắn | Nhãn có gắn lên đúng kiện và giữ được khả năng đọc trên luồng thực tế không? | Dán qua nếp gấp, trên bề mặt cong, dưới lớp phủ gây phản sáng; nhiều mã cũ còn nhìn thấy |
| Đúng hiệu lực vận hành | Nhãn có phù hợp tuyến và phiên bản dữ liệu đang được phép áp dụng không? | Kiện đã đổi điểm đến hợp lệ nhưng nhãn chỉ dẫn tuyến cũ vẫn được dùng |

Một mã được đọc bằng máy quét cầm tay tại bàn chưa bảo đảm sẽ đọc tốt khi kiện đi qua vị trí quét khác. Góc đặt, bề mặt, ánh sáng, khoảng cách và chuyển động trong luồng thật đều có thể ảnh hưởng kết quả. BA cần yêu cầu kiểm chứng tại các điểm vận hành liên quan, không tự đặt thông số máy in hoặc kết luận chất lượng chỉ từ màn hình xem trước.

Nếu doanh nghiệp có yêu cầu chấm chất lượng mã bằng thiết bị chuyên dụng hoặc theo tiêu chuẩn hợp đồng, yêu cầu đó phải được tham chiếu đúng tài liệu đã phê duyệt và nêu rõ cách đo. Không dùng tỷ lệ quét thành công của một ca để thay thế toàn bộ yêu cầu chất lượng đã cam kết.

### 3.2. Nhóm lỗi và tác động đến chia chọn

| Nhóm lỗi | Biểu hiện tại kho | Nguy cơ nghiệp vụ | Phản ứng kiểm soát |
|---|---|---|---|
| Không đọc được | Nhãn mờ, nhòe, rách, mất một phần mã | Kiện không nhận diện được, tồn tại khu vực ngoại lệ | Giữ riêng, xác minh định danh bằng nguồn được phép, sửa/in lại có ghi nhận |
| Đọc được nhưng sai kiện | Mã hợp lệ nhưng gắn nhầm | Ghi nhận sai kiện qua điểm, chia sai hướng, có thể bàn giao nhầm | Dừng xử lý, đối chiếu kiện vật lý và hồ sơ; không sửa bằng cách đổi mã tùy ý |
| Đọc được nhiều mã mâu thuẫn | Nhãn cũ và mới cùng hiện diện | Máy hoặc người thao tác chọn mã khác nhau | Đưa về bước xử lý nhãn theo quy trình, loại bỏ hiệu lực nhãn cũ một cách được kiểm soát |
| Đúng mã nhưng chỉ dẫn cũ | Mã kiện tra cứu được, tuyến chữ in đã lỗi thời | Người chia thủ công và hệ thống định tuyến không thống nhất | Tra quy tắc hiệu lực, xác minh thay đổi và thay nhãn trước khi đi tiếp nếu bắt buộc |
| Nhãn dễ bong/hỏng khi vận chuyển | Đọc được lúc đóng gói, mất mã khi đến hub | Không đối soát được bàn giao, phát sinh nhãn thay thế ở điểm sau | Kiểm tra điều kiện dùng vật tư, bề mặt dán và trách nhiệm chất lượng theo công đoạn |
| Số liệu chữ và mã không khớp | Mã một kiện nhưng chữ hiển thị mã khác | Nhập tay hoặc đối chiếu bằng mắt dẫn đến hồ sơ sai | Coi là nhãn không hợp lệ; truy nguyên mẫu in và dữ liệu sinh nhãn |

Tên nhóm lỗi nên hướng người thao tác đến hành động tiếp theo. “Không đọc được” khác “không tìm thấy hồ sơ”: trường hợp thứ hai có thể do dữ liệu chưa đồng bộ, mã không thuộc phạm vi xử lý hoặc nhập sai, không thể kết luận máy in hỏng.

### 3.3. Phân biệt nguyên nhân với triệu chứng

Cùng biểu hiện “không đọc được” có thể xuất phát từ vật tư không phù hợp, cấu hình bản in, tình trạng máy in, mẫu nhãn, cách dán hoặc điều kiện ở điểm quét. Ngược lại, sai tuyến có thể do dữ liệu tuyến hoặc quyết định vận hành, dù nhãn vẫn rất rõ.

BA không cần tự sửa đầu in hay chọn thông số kỹ thuật. Cần xác định ai kiểm tra từng giả thuyết, cần bằng chứng gì và ảnh hưởng phạm vi nào. Ví dụ, nếu nhiều kiện của cùng trạm cùng mẫu in phát sinh lỗi trong một khoảng ca, phải cho phép truy danh sách kiện liên quan để kiểm tra có mục tiêu. Đây là kiểm soát chất lượng minh bạch, không phải thay lịch sử các kiện đã đi qua.

## 4. Từ lỗi nhãn đến quy tắc chuyển trạng thái

### 4.1. Tách ba vòng đời

Nên mô hình hóa riêng:

1. **Vòng đời kiện:** đã đóng gói, sẵn sàng chia chọn, đã nhận tại hub, đã bàn giao, đang giao, đã giao hoặc đang hoàn theo mô hình nghiệp vụ.
2. **Vòng đời công việc in:** đã tạo, đang chờ, đã gửi, chưa xác định kết quả, đã kết thúc hoặc đã hủy theo khả năng thực tế.
3. **Vòng đời xử lý ngoại lệ nhãn:** phát hiện, chờ xác minh, được phép sửa/in lại, chờ kiểm tra, đã xử lý xong hoặc chuyển cấp giải quyết.

In lại nhãn chỉ thay đổi thông tin về nhãn/công việc in và hồ sơ ngoại lệ liên quan. Nó không tự chuyển kiện sang “đã bàn giao”, không tạo lần giao và không sửa số tiền đã thu. Nếu hệ thống có cờ “tạm giữ do nhãn”, chỉ được gỡ cờ khi đáp ứng điều kiện giải phóng đã định.

### 4.2. Một bảng quy tắc nghiệp vụ mẫu

| Sự kiện | Điều kiện chấp nhận | Kết quả được phép | Khi điều kiện không đạt |
|---|---|---|---|
| Yêu cầu in lần đầu | Kiện đã được nhận diện, dữ liệu cần thiết hợp lệ, người thao tác có quyền | Tạo yêu cầu in gắn đúng kiện và phiên bản dữ liệu | Báo trường thiếu hoặc lỗi xác minh; không cấp trạng thái sẵn sàng chỉ vì đã bấm in |
| Quét kiểm tra sau dán | Mã giải được, tồn tại, khớp kiện tại trạm và thỏa yêu cầu hiệu lực | Ghi kết quả kiểm tra nhãn | Giữ kiện, chỉ rõ lý do không đạt |
| Quét vào chia chọn | Đúng kiện, đúng điểm xử lý, không còn ngoại lệ chặn, trạng thái nguồn cho phép | Ghi nhận kiện qua điểm kiểm soát và xác định hướng xử lý | Chuyển ngoại lệ phù hợp; không tự ép sang tuyến bất kỳ |
| Nhận lặp sự kiện quét | Xác định được là cùng sự kiện được gửi lại | Ghi nhận đã tiếp nhận trước đó, không đếm thêm kiện hay tạo chuyển trạng thái lặp | Nếu chưa đủ cơ sở xác định trùng, giữ dấu vết và xử lý theo quy tắc riêng |
| Nhận sự kiện cũ đến muộn | Có thời điểm phát sinh và bối cảnh công đoạn đủ để đối chiếu | Bổ sung lịch sử theo quy tắc, không tự làm lùi trạng thái hiện tại | Đưa vào đối soát nếu mâu thuẫn hoặc thiếu căn cứ |
| Yêu cầu in lại | Xác minh được kiện gốc, lý do hợp lệ, quyền/phê duyệt đúng mức | Tạo lần phát hành nhãn thay thế và quan hệ với nhãn cũ | Không tạo kiện mới để giải quyết thiếu thông tin |
| Ghi nhận giao hoặc thu tiền | Có bằng chứng giao/lần giao và nghiệp vụ thu tiền hợp lệ | Cập nhật giao nhận, COD theo quy tắc tương ứng | Không lấy việc đọc nhãn làm bằng chứng giao hàng hoặc thanh toán |

Một sự kiện quét nên có kết quả tách bạch: đọc mã thành công, đối chiếu hồ sơ thành công và hành động nghiệp vụ được chấp nhận hay từ chối. Nếu giao diện chỉ hiện dấu xanh cho “máy đã đọc mã”, nhân viên dễ hiểu nhầm rằng kiện đã được đưa vào danh sách bàn giao.

### 4.3. Quét trùng không phải lúc nào cũng giống nhau

Có ít nhất ba tình huống:

- **Gửi lại cùng sự kiện:** thiết bị gửi lại do chưa nhận phản hồi. Dùng định danh sự kiện để xử lý lặp mà không nhân số kiện, doanh thu hoặc số lần giao.
- **Quét vật lý lại cùng kiện tại cùng điểm:** có thể là kiểm tra lại sau lỗi hoặc quay lại khu vực. Cần lưu lượt quan sát mới nhưng không mặc nhiên tính là kiện mới; việc có cho phép kiện quay lại luồng hay không theo quy trình.
- **Hai kiện vật lý cùng mang một mã:** đây là xung đột định danh nghiêm trọng hơn quét lặp. Cần giữ các kiện liên quan để xác minh, không tự gộp lịch sử như thể chỉ có một kiện.

Không nên loại mọi lượt quét cùng mã trong một khoảng thời gian cố định mà không xét trạm, công đoạn và định danh sự kiện. Cách đó có thể làm mất dấu việc cùng kiện qua hai điểm kiểm soát hợp lệ, hoặc bỏ qua dấu hiệu nhãn bị gắn trùng.

### 4.4. Mất kết nối và cập nhật sai thứ tự

Thiết bị cầm tay có thể ghi nhận tại chỗ rồi gửi lên sau. Nhật ký nên phân biệt **thời điểm phát sinh trên thiết bị** và **thời điểm hệ thống nhận được**, kèm độ tin cậy thời gian nếu cần. Không mặc định thời gian trên mọi thiết bị đều chính xác.

Ví dụ: kiện đã được ghi nhận ở hub đích, sau đó hệ thống mới nhận lượt quét rời hub nguồn do thiết bị nguồn mất kết nối. Sự kiện đến muộn có thể bổ sung lịch sử, nhưng không được tự đổi hiện trạng kiện thành “đang chờ rời hub nguồn”. Nếu hai sự kiện mâu thuẫn về kiện, điểm quét hoặc thời gian, phải đối soát thay vì chỉ sắp xếp theo giờ đến.

Với in nhãn khi mất kết nối, BA cần chốt riêng:

- Những dữ liệu nào có thể sử dụng từ bản lưu cục bộ, còn hiệu lực đến khi nào?
- Công đoạn nào được phép tiếp tục và công đoạn nào bắt buộc chờ kết nối?
- Cách quản lý định danh công việc in và lần in lại để không cấp trùng hoặc sinh thêm kiện khi kết nối trở lại?
- Nếu thiết bị không xác định được kết quả in, ai kiểm tra nhãn vật lý trước khi phát hành thêm?
- Khi đồng bộ, xử lý ra sao nếu tuyến, tiền COD hoặc trạng thái kiện trên nguồn đã thay đổi?

Nếu không thể xác minh thông tin cần thiết, phản ứng an toàn là giữ kiện tại khu vực có kiểm soát. Không cho rằng “đã có bản nhãn trên giấy” là đủ căn cứ tiếp tục mọi công đoạn.

## 5. In lại nhãn: sửa vật mang tin, giữ nguyên trách nhiệm

### 5.1. Phân biệt ba loại yêu cầu

| Yêu cầu | Điều thay đổi | Điều không được tự thay đổi |
|---|---|---|
| In lại vì rách/mờ | Bản nhãn vật lý, lần phát hành nhãn | Định danh kiện, lịch sử quét, giá trị COD nguồn |
| In lại sau thay đổi vận hành được phê duyệt | Thông tin chỉ dẫn hoặc phiên bản dữ liệu cần thể hiện | Không xóa dấu vết tuyến cũ, không coi thay nhãn là đã vận chuyển qua tuyến mới |
| Đóng gói lại, tách hoặc gộp kiện | Có thể thay đổi cấu trúc đơn vị vật lý theo quy trình riêng | Không xử lý như in lại đơn giản; cần quan hệ kiện cũ/mới, kiểm đếm và trách nhiệm bàn giao |

Một nhãn bị rách không phải lý do cấp vận đơn mới. Ngược lại, nếu thực tế đã tách một kiện thành hai kiện thì chỉ in hai bản cùng mã gốc là sai mô hình nhận diện. Quyết định về định danh khi đóng gói lại phải được quy định riêng và truy vết được.

### 5.2. Quy trình in lại được kiểm soát

1. **Giữ và nhận diện kiện:** đưa khỏi luồng tự động nếu chưa đủ điều kiện xử lý; đặt tại vị trí ngoại lệ có người chịu trách nhiệm.
2. **Xác minh hồ sơ gốc:** dùng nguồn và bằng chứng được phép, chẳng hạn thông tin tiếp nhận, bảng kê bàn giao và dữ kiện đóng gói. Không đoán chỉ từ tên người nhận hoặc vị trí trên băng chuyền.
3. **Phân loại yêu cầu:** hỏng vật lý, gắn sai, dữ liệu cần điều chỉnh hay thay đổi đơn vị đóng gói. Nếu là sai dữ liệu, hoàn tất luồng sửa dữ liệu được phê duyệt trước khi sinh nhãn thay thế.
4. **Kiểm tra quyền:** ghi người yêu cầu, người thực hiện và người phê duyệt khi quy định yêu cầu. Quyền in lại không đồng nghĩa quyền đổi người nhận hoặc số tiền COD.
5. **Tạo nhãn thay thế:** liên kết kiện gốc, công việc in trước, lý do và phiên bản dữ liệu. Nếu kết quả in trước chưa rõ, kiểm tra nhãn vật lý và công việc chờ trước khi tiếp tục.
6. **Xử lý nhãn cũ:** thu hồi, gỡ hoặc xử lý theo quy trình được phép để tránh quét nhầm, không làm hỏng kiện hoặc che thông tin bắt buộc phải giữ. Nhãn không dùng được phải được quản lý để không tái sử dụng; bảo vệ dữ liệu người nhận khi loại bỏ.
7. **Kiểm tra và giải phóng:** đối chiếu nhãn mới trên đúng kiện, kiểm tra hiệu lực tại điểm xử lý, ghi kết quả rồi mới cho kiện trở lại luồng.

Nếu không xác minh được kiện thuộc hồ sơ nào, giữ trạng thái chưa xác định và chuyển người có thẩm quyền. Không “mượn” mã của kiện khác để giải tỏa ùn tắc.

### 5.3. Xử lý nhãn cũ ở phía hệ thống

Việc vô hiệu hóa một lần phát hành nhãn có tác dụng tới đâu phụ thuộc dữ liệu máy quét nhận được. Nếu mọi bản in chỉ chứa cùng mã kiện và không chứa thông tin phân biệt phiên bản, hệ thống không thể biết chắc người thao tác vừa quét tờ nhãn cũ hay tờ nhãn mới chỉ từ mã đó.

Khi đó, không viết yêu cầu nghiệm thu “tự động phát hiện mọi bản nhãn cũ” như một khả năng sẵn có. Cần kết hợp kiểm soát vật lý, kiểm tra ở trạm, tra nguồn hiện hành và thiết kế bổ sung nếu có yêu cầu nhận diện phiên bản. Dù thiết kế nào, vẫn phải giữ lịch sử in lại và xử lý nhãn cũ minh bạch.

## 6. Dữ liệu và bằng chứng để truy vết sai lệch

### 6.1. Dấu vết tối thiểu theo từng loại hồ sơ

| Hồ sơ | Dữ liệu cần cân nhắc lưu | Mục đích |
|---|---|---|
| Công việc in | Mã công việc, mã kiện, trạm, máy in, mẫu nhãn/phiên bản, phiên bản dữ liệu, người yêu cầu, thời gian và kết quả biết được | Phân biệt yêu cầu in với nhãn đã xác nhận trên kiện; khoanh vùng sự cố |
| Lần in lại | Liên kết lần trước, lý do, người thực hiện/phê duyệt khi cần, kết quả xử lý nhãn cũ | Chứng minh không tạo thêm kiện hoặc thay dữ liệu trái quyền |
| Nhật ký quét | Định danh sự kiện, mã đọc được, loại sự kiện, điểm quét, thiết bị/người thao tác, thời điểm phát sinh và tiếp nhận, kết quả nghiệp vụ | Xác định trùng lặp, đến muộn, sai điểm và hành trình thực tế |
| Ngoại lệ nhãn | Mã ngoại lệ, kiện liên quan nếu xác định được, loại lỗi, vị trí giữ, chủ sở hữu xử lý, bằng chứng, thời điểm mở/đóng | Không để kiện mất trách nhiệm trong thời gian chờ xác minh |
| Bàn giao | Bảng kê, danh sách kiện thực nhận, thiếu/thừa, bên giao/nhận và bằng chứng xác nhận theo quy trình | Xác định kiện bị kẹt trước hay sau mốc chuyển trách nhiệm |
| Giao nhận và COD | Mã lần giao, kiện giao được/chưa giao, bằng chứng giao hàng, số phải thu, số thực thu, dòng bảng kê nộp/đối soát | Tránh dùng nhãn hoặc lượt quét làm căn cứ duy nhất kết luận giao thành công, đã thu hoặc đã nộp tiền |

Không nhất thiết mọi dữ liệu đều nằm trên nhãn. Chỉ in những trường cần cho vận hành đã được cho phép; thông tin chi tiết có thể được tra trong hệ thống theo quyền. Ảnh minh chứng nên giới hạn vào phần cần xác minh, với quyền xem và thời hạn lưu phù hợp, thay vì chụp công khai toàn bộ thông tin người nhận.

### 6.2. Cách dựng lại một sự cố chia sai

Giả sử kiện được ghi nhận đi sai điểm trung chuyển. Chuỗi đối chiếu nên trả lời:

1. Kiện vật lý được xác định bằng bằng chứng nào? Có khả năng gắn nhầm nhãn không?
2. Nhãn được sinh từ dữ liệu nào, vào thời điểm nào, tại trạm nào? Có in lại hoặc công việc in chưa rõ kết quả không?
3. Tại điểm chia chọn, mã nào được đọc, tra ra kiện nào, và hệ thống đã trả hướng xử lý gì?
4. Nhân viên hoặc cơ cấu chia chọn đã đưa kiện vào đâu? Có sự kiện hoặc bằng chứng bàn giao tương ứng không?
5. Khi có thay đổi tuyến, hiệu lực thay đổi và yêu cầu thay nhãn đã được áp dụng trước hay sau mốc quét?
6. Kiện đang thuộc trách nhiệm của ai và cần giữ/xử lý tiếp thế nào?

Từ đó phân biệt sai dữ liệu nguồn, sai sinh nhãn, sai gắn nhãn, sai đọc mã, sai quyết định định tuyến và sai thao tác sau quyết định. Gộp tất cả vào “lỗi máy in” sẽ khiến biện pháp khắc phục không trúng nguyên nhân.

## 7. Sản phẩm mẫu: một đơn hai kiện, nhãn lỗi và giao một phần

### 7.1. Dữ kiện và quy tắc giả định

Đơn `DH-482` có vận đơn `VD-482`, gồm hai kiện `K-482-A` và `K-482-B`. Hai kiện được quản lý riêng khi quét và bàn giao. Tổng COD của đơn là **900.000 đồng**. Theo thỏa thuận đã được xác nhận trong tình huống này, được phép giao một phần và phân bổ phải thu trước như sau:

| Kiện | COD phải thu khi giao kiện đó |
|---|---:|
| K-482-A | 540.000 đồng |
| K-482-B | 360.000 đồng |
| Tổng | 900.000 đồng |

Kho nhận đúng hai kiện vật lý. Nhãn của A bình thường; nhãn của B bị nhòe. B được chuyển sang khu ngoại lệ và in lại sau khi đối chiếu đủ hồ sơ. Khi nhãn mới đã được kiểm tra trên B, cả hai kiện mới đủ điều kiện vào luồng chia chọn theo quy tắc giả định.

Trong quá trình xử lý:

- A có một sự kiện quét hợp lệ `EV-A-01`. Thiết bị gửi lại đúng sự kiện này do chưa nhận được phản hồi.
- B có sự kiện `EV-B-01` tại hub nguồn khi thiết bị mất kết nối. Sự kiện này được gửi lên sau khi B đã có một sự kiện hợp lệ ở hub đích.
- A được giao thành công trong lần giao `LG-482-1`, có bằng chứng giao hàng và dòng ghi nhận thu **540.000 đồng**.
- B chưa giao được, nên chưa phát sinh khoản thực thu cho B. Việc xử lý lần giao tiếp theo hoặc hoàn hàng phải theo quy trình riêng.
- Bảng kê nộp COD của nhân viên cho dòng tiền A chỉ ghi **530.000 đồng**. Giả định bài tập không có khoản khấu trừ hợp lệ nào khác.

### 7.2. Bộ quy tắc đầu ra cho ca mẫu

| Mã quy tắc | Điều kiện đầu vào | Kết quả và bằng chứng bắt buộc |
|---|---|---|
| R-01 | Kho xác nhận A và B là hai kiện của `VD-482` | Danh sách kiện có đúng A và B; bản in và lượt gửi lại không tăng số kiện |
| R-02 | B nhòe, đã xác minh hồ sơ và người thực hiện đủ quyền | Lần phát hành nhãn thay thế liên kết B và lần trước; giữ COD B 360.000 đồng; lưu lý do, xử lý nhãn cũ và kiểm tra sau dán trước khi gỡ giữ |
| R-03 | Hệ thống nhận lại `EV-A-01` | Trả kết quả sự kiện gốc, lưu dấu vết gửi lại; không phát sinh chuyển trạng thái, lần giao hoặc khoản thu mới |
| R-04 | `EV-B-01` từ hub nguồn đến sau sự kiện hợp lệ ở hub đích | Đối chiếu bối cảnh rồi bổ sung lịch sử; giữ hiện trạng hub đích; mở đối soát nếu dữ kiện mâu thuẫn |
| R-05 | `LG-482-1` chỉ có A được giao với bằng chứng và thu 540.000 đồng | A đã giao; B chưa giao; đơn giao một phần; không ghi đã thu đủ 900.000 đồng |
| R-06 | Dòng bảng kê nộp A là 530.000 đồng, không có khấu trừ hợp lệ | Mở chênh lệch 10.000 đồng gắn đúng dòng thu/nộp A; không bù bằng COD B hoặc sửa dữ liệu nhãn |

### 7.3. Kết quả đầu-cuối và đối chiếu

Có **hai kiện vật lý**. Ba sự kiện quét duy nhất được mô tả gồm `EV-A-01`, `EV-B-01` và sự kiện tại hub đích của B. Bản gửi lại `EV-A-01` không phải sự kiện nghiệp vụ mới và không tạo kiện thứ ba. Nhật ký vẫn cần đủ dấu vết tiếp nhận/xử lý lặp theo thiết kế.

B được phát hành nhãn thay thế, giữ nguyên mã kiện và liên kết với `VD-482`, `DH-482`. Yêu cầu in lại có lý do, người xử lý và kết quả kiểm tra. Nó không sinh kiện mới, không coi B đã giao và không thay đổi phân bổ COD **360.000 đồng** của B.

Sự kiện nguồn của B bổ sung lịch sử sau khi kiểm tra bối cảnh; trạng thái hiện tại không tự quay về hub nguồn. Nếu có mâu thuẫn không giải thích được, mở đối soát thay vì lặng lẽ bỏ sự kiện hoặc ghi đè trạng thái.

Toàn đơn mới **giao một phần**. Khoản thực thu được ghi nhận theo bằng chứng là **540.000 đồng** cho A, không phải toàn bộ **900.000 đồng** trên đơn. **360.000 đồng** phân bổ cho B là khoản chưa thu của phần chưa giao, không phải thiếu tiền nộp của A.

Chênh lệch cần đối soát của dòng A là:

```text
Thực thu có bằng chứng của A − Số ghi trên bảng kê nộp của A
= 540.000 − 530.000
= 10.000 đồng
```

Đối chiếu mã lần giao, bằng chứng giao hàng, chứng từ thu và dòng bảng kê nộp tiền trước khi kết luận nguyên nhân. Không tự quy khoản chênh cho lỗi nhãn hoặc khấu trừ vào B. Cũng không tự đổi COD trên nhãn để làm cho các con số khớp.

Tình huống chỉ cho biết số trên bảng kê, không tự chứng minh thực tế tiền đã được nộp và xác nhận đủ. Việc chốt đối soát cần bằng chứng thu/nộp tương ứng. Đây là lý do nhãn, sự kiện quét, bằng chứng giao hàng và bảng kê COD phải liên kết được nhưng không thay thế cho nhau.

### 7.4. Vì sao chọn thiết kế này?

1. **Giữ định danh kiện ổn định, quản lý lần phát hành riêng:** nhãn B thay đổi nhưng hàng vật lý không đổi. Cách này giữ được chuỗi bàn giao và giúp truy lần in lại mà không sinh thêm kiện hoặc vận đơn.
2. **Tách tiếp nhận sự kiện khỏi chuyển trạng thái:** gửi lại của A và sự kiện đến muộn của B vẫn có dấu vết để điều tra, nhưng không nhân kết quả nghiệp vụ hoặc kéo kiện về công đoạn cũ. Nếu mất kết nối làm thiếu dữ liệu xác minh, kiện tiếp tục được giữ thay vì được báo thành công giả.
3. **Tách nhãn, bằng chứng giao và dòng tiền:** chỉ POD cùng hồ sơ lần giao hợp lệ mới hỗ trợ xác nhận A đã giao; chỉ chứng từ thu/nộp mới giải thích chênh COD. Vì vậy 360.000 đồng chưa thu của B không bị nhập nhầm vào 10.000 đồng chênh nộp của A.
4. **Không giả định mã kiện phân biệt được mọi bản nhãn:** nếu nhãn cũ và mới chỉ chứa cùng mã B, phải kiểm soát nhãn vật lý và kiểm tra tại trạm. Khi phát hiện hai kiện cùng mang mã B, giữ cả hai để xác minh, không áp dụng R-03 như thể là một sự kiện gửi lại.

## 8. Viết yêu cầu và tiêu chí nghiệm thu cho luồng nhãn

Yêu cầu tốt mô tả được điều kiện trước, hành động, kết quả và điều không được phát sinh. Tránh các câu không đo được như “nhãn rõ đẹp”, “in lại nhanh” hoặc “hệ thống chống trùng tốt”. Dưới đây là các ví dụ cho mô hình giả định đã nêu.

| Mã | Tình huống kiểm tra | Kết quả chấp nhận |
|---|---|---|
| NH-01 | In lần đầu cho một kiện có dữ liệu hợp lệ | Công việc in liên kết đúng một kiện; nhãn thể hiện đúng các trường bắt buộc của mẫu đã duyệt; trạng thái vận chuyển chưa đổi chỉ do gửi lệnh in |
| NH-02 | Công việc đã gửi nhưng chưa rõ nhãn đã ra hay chưa | Giao diện thể hiện kết quả chưa xác định; hướng dẫn kiểm tra theo quy trình; không báo đã gắn nhãn thành công và không tự tạo kiện mới |
| NH-03 | Nhãn bị cắt mất một phần mã tại trạm kiểm tra | Kiện không được giải phóng theo quy tắc kiểm tra nhãn; có lý do ngoại lệ và vị trí/người chịu trách nhiệm xử lý |
| NH-04 | Quét được mã nhưng mã không khớp kiện đang xử lý | Không chấp nhận như nhãn đúng; giữ dấu vết và đưa vào xác minh; không tự đổi liên kết giữa hai kiện |
| NH-05 | In lại nhãn B vì nhòe, người thao tác đủ quyền | Giữ nguyên mã kiện, vận đơn, đơn và COD; ghi lý do, lần phát hành và kiểm tra nhãn mới trên kiện; xử lý nhãn cũ theo quy trình |
| NH-06 | Người có quyền in lại yêu cầu đổi COD trong cùng thao tác | Quyền in lại không cho phép sửa COD; thay đổi phải đi luồng được phép riêng, không có sửa ngầm ở dữ liệu nguồn |
| NH-07 | Nhận lại đúng sự kiện quét `EV-A-01` | Không tăng số kiện duy nhất, không thêm lần giao, không phát sinh khoản thu; có thể tra kết quả xử lý sự kiện gốc |
| NH-08 | Cùng mã kiện được phát hiện trên hai kiện vật lý | Không giải quyết như gửi lại cùng sự kiện; mở ngoại lệ xung đột để xác minh các kiện liên quan |
| NH-09 | Nhận sự kiện ở hub nguồn sau sự kiện hub đích hợp lệ | Không tự lùi trạng thái hiện tại; lịch sử lưu được thời điểm phát sinh/tiếp nhận và kết quả đối chiếu |
| NH-10 | Quét nhãn khi mất kết nối, dữ liệu cục bộ không đủ để kiểm tra hiệu lực | Thực hiện đúng chính sách dừng/giữ đã duyệt; không báo nghiệp vụ thành công như khi đã xác thực trực tuyến |
| NH-11 | A đã giao, B chưa giao theo tình huống | Đơn hiển thị giao một phần; lần giao và bằng chứng gắn đúng A; không tự hoàn tất toàn đơn từ một lượt quét mã vận đơn |
| NH-12 | Đối chiếu dòng COD A: thu 540.000, bảng kê nộp 530.000 | Hiển thị chênh 10.000 đồng cần đối soát; không coi 360.000 đồng của B là thiếu tiền nộp A; không sửa nhãn để cân tiền |
| NH-13 | Thông tin tuyến thay đổi hợp lệ sau lần in trước | Kiểm tra theo chính sách hiệu lực đã chốt; chỉ dẫn cũ không được dùng tùy ý; giữ lịch sử thay đổi và quyết định xử lý |

Với yêu cầu đọc mã, cần bổ sung điều kiện thử đã thống nhất: loại kiện/bề mặt, vật tư nhãn, mẫu, điểm quét và điều kiện vận hành đại diện. Nếu đặt mục tiêu tỷ lệ đọc lần đầu hoặc thời gian xử lý ngoại lệ, phải quy định mẫu đo, cách tính, mức mục tiêu và ngoại lệ được loại trừ. Không mặc nhiên coi một lần thử thành công là nghiệm thu toàn luồng.

Việc kiểm thử thông báo cũng quan trọng: “Đã đọc mã, kiện đang bị giữ do ngoại lệ nhãn” rõ hơn một tiếng báo thành công chung. Người thao tác phải biết có được đưa kiện đi tiếp hay không và ai nhận xử lý nếu không được.

## 9. Đo tác động vận hành thay vì chỉ đếm số nhãn in

### 9.1. Những chỉ số có ích

| Chỉ số | Cách diễn giải cần thống nhất | Điều dễ hiểu sai |
|---|---|---|
| Tỷ lệ đọc được ngay lần đầu | Số kiện đọc được mã tại lần kiểm tra đầu trên số kiện được kiểm tra ở cùng phạm vi | Không đồng nghĩa tỷ lệ định tuyến đúng; mã nhầm kiện vẫn có thể đọc tốt |
| Tỷ lệ đọc và được chấp nhận ngay | Số kiện vừa đọc được vừa qua điều kiện nghiệp vụ ở lần đầu trên số kiện thuộc phạm vi | Cần tách lỗi dữ liệu, nhãn và trạng thái để không đổ hết lỗi cho máy in |
| Tỷ lệ kiện cần in lại do nhãn | Số kiện duy nhất cần in lại vì nguyên nhân nhãn trên số kiện phát hành nhãn trong phạm vi | Không dùng tổng số bản nhãn in lại thay cho số kiện nếu có kiện in lại nhiều lần |
| Thời gian chờ ngoại lệ nhãn | Từ lúc mở ngoại lệ đến khi được giải phóng hoặc chuyển xử lý khác; phân tích cả các ca còn mở | Chỉ nhìn ca đã đóng có thể che các kiện đang tồn lâu |
| Tỷ lệ chia sai xác nhận liên quan nhãn | Số kiện có nguyên nhân nhãn được xác minh trên tổng kiện chia chọn cùng phạm vi | Phải tách nguyên nhân đã xác minh với nghi ngờ; không gán mọi chia sai cho nhãn |
| Tuổi tồn ngoại lệ theo bên giữ kiện | Khoảng chờ và người/đơn vị đang chịu trách nhiệm | Đóng ngoại lệ trên màn hình chưa chứng minh đã bàn giao kiện thực tế |

Ví dụ trong một ca giả định, **1.000 kiện** được kiểm tra lần đầu tại cùng điểm. Có **970 kiện** đọc được mã ngay, trong đó **5 kiện** đọc được nhưng không được chấp nhận do sai hiệu lực hoặc không khớp hồ sơ. Khi đó:

- Tỷ lệ đọc được lần đầu là `970 / 1.000 = 97%`.
- Tỷ lệ vừa đọc được vừa được chấp nhận ngay là `(970 − 5) / 1.000 = 96,5%`.
- Có **35 kiện** cần xử lý tiếp, gồm **30 kiện** không đọc được và **5 kiện** lỗi đối chiếu; chưa thể kết luận cả 35 kiện đều cần in lại.

Nếu chỉ báo cáo 97%, người đọc có thể bỏ sót nhóm “mã đọc tốt nhưng sai nghiệp vụ”. Nếu đếm số lượt quét làm mẫu số, việc quét lặp nhiều lần còn có thể bóp méo chỉ số. Vì vậy cần xác định rõ đơn vị là kiện duy nhất, lần kiểm tra đầu hay lượt quét.

### 9.2. Cân bằng tốc độ với khả năng kiểm soát

Bỏ kiểm tra nhãn có thể làm trạm in nhanh hơn nhưng đẩy lỗi sang hub sau, nơi phải tìm lại hồ sơ, kiểm đếm và bàn giao bổ sung. Ngược lại, yêu cầu phê duyệt cấp cao cho mọi nhãn hơi nhòe có thể khiến luồng ngoại lệ bị nghẽn không cần thiết.

Có thể phân mức xử lý theo rủi ro: in lại đúng dữ liệu đã xác minh khác với sửa người nhận, đổi COD hoặc xử lý hai kiện trùng mã. Mỗi mức phải có quyền, bằng chứng và điều kiện giải phóng rõ ràng. Mục đích là đưa đúng kiện trở lại đúng luồng, không phải làm đẹp chỉ số bằng cách đóng ngoại lệ trước khi việc thực tế hoàn tất.

## Lỗi thường gặp và cách sửa

Các lỗi dưới đây là lỗi phân tích hoặc thiết kế kiểm soát, khác với triệu chứng vật lý của nhãn ở mục 3.

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Lấy phản hồi “đã gửi lệnh in” làm điều kiện xuất kiện | Nhầm kết quả tích hợp với việc nhãn đã nằm trên đúng kiện; lệnh treo vẫn khiến kiện lọt luồng | Sai: gửi lệnh là sẵn sàng. Đúng: ghi kết quả in biết được, kiểm tra nhãn trên kiện rồi mới xét giải phóng; kết quả chưa rõ phải có người kiểm tra |
| Dùng hai lượt quét cùng mã vận đơn để kết luận đã đủ hai kiện | Không phân biệt hồ sơ vận chuyển với đơn vị vật lý; có thể nhận thiếu kiện mà bảng kê báo đủ | Lập danh sách mã kiện phải nhận dưới vận đơn, đối chiếu tập kiện duy nhất thực nhận; lượt gửi lại không tăng số kiện |
| Gộp hai kiện cùng mã vào quy tắc chống quét trùng | Chỉ nhìn chuỗi mã mà không xét bằng chứng vật lý; lịch sử hai kiện bị trộn, khó xác định bên chịu trách nhiệm | Tách gửi lại cùng sự kiện, quét lại cùng kiện và xung đột hai kiện; xung đột phải giữ các kiện liên quan và mở xác minh |
| Cho quyền in lại đồng thời sửa COD hoặc người nhận ngay trên mẫu | Trộn sửa vật mang tin với quyền sửa dữ liệu nguồn; phát sinh nhãn hợp lệ hình thức nhưng sai nghĩa vụ | Giữ nguyên dữ liệu nguồn khi in lại vì hỏng; thay đổi dữ liệu phải qua luồng riêng được phép, có lịch sử và phiên bản liên quan |
| Xử lý trạng thái theo thứ tự máy chủ nhận tin | Thiết bị mất kết nối gửi sự kiện cũ sau sự kiện mới; kiện có thể bị kéo từ hub đích về hub nguồn | Lưu cả thời điểm phát sinh/tiếp nhận và công đoạn; sự kiện cũ phù hợp chỉ bổ sung lịch sử, mâu thuẫn thì đối soát, không ghi đè mù quáng |
| Đặt nghiệm thu “máy luôn nhận biết nhãn cũ” trong khi mã chỉ chứa mã kiện | Không kiểm tra dữ liệu thực sự đi từ máy quét vào hệ thống; yêu cầu không thể kiểm chứng bằng dữ liệu hiện có | Kiểm tra trường máy đọc được; nếu không có nhận diện phiên bản, quy định kiểm soát nhãn vật lý và tra hiệu lực nguồn, không hứa tự động phân biệt mọi bản in |
| Gán mọi chênh COD cho nhãn sai rồi đổi số trên nhãn để cân tiền | Nhầm thông tin hướng dẫn thu với chứng từ giao/thu/nộp; xóa dấu vết thiếu tiền hoặc giao một phần | Đối chiếu theo kiện và lần giao qua POD, chứng từ thu, dòng bảng kê nộp; mở chênh lệch riêng, không sửa nhãn để làm khớp sổ |

## Bài thực hành

Bốn bài độc lập dưới đây đều dùng dữ liệu giả định, không cộng dồn kết quả giữa các bài. Chỉ áp dụng quy tắc đã nêu trong từng đề, không tự bổ sung khấu trừ COD hoặc quyền sửa dữ liệu.

### Bài 1 — Đếm đúng đối tượng và điểm kiểm soát

Đơn `DH-710` gồm hai kiện vật lý `K-710-A`, `K-710-B` dưới vận đơn `VD-710`. A có công việc in `IN-01`; B có `IN-02` và một công việc in lại `IN-03` do nhãn rách, không đóng gói lại. Máy in báo đã xử lý cả ba công việc nhưng nhân viên mới xác nhận kiểm tra nhãn trên A. Chưa có bàn giao hoặc lần giao nào.

**Đầu ra:** lập bảng số lượng đơn, kiện, vận đơn, công việc in và lần giao; nêu B còn thiếu bằng chứng gì trước khi được đánh dấu đủ điều kiện nhãn. Giải thích tại sao không thể dùng ba công việc in làm số kiện xuất kho.

### Bài 2 — Xử lý in chưa rõ kết quả và gắn nhầm

Tại trạm `TR-08`, công việc `IN-820-1` cho kiện `K-820` bị mất phản hồi. Trên khay có một nhãn đọc ra `K-821`, chưa được dán. Hồ sơ của K-820 đã được xác minh; nhân viên `NV-08` có quyền in lại nguyên dữ liệu nhưng không được sửa người nhận hoặc COD. Quy trình của trạm bắt buộc kiểm tra công việc chưa rõ kết quả và nhãn thực tế trước khi phát hành thêm, thu hồi nhãn không dùng và quét kiểm tra sau dán; chưa đủ kiểm tra thì giữ kiện tại `NL-08` do trưởng trạm phụ trách.

**Đầu ra:** viết bốn bước xử lý từ giữ kiện đến giải phóng, mỗi bước có hành động, bằng chứng và điều kiện đi tiếp. Thêm một tiêu chí nghiệm thu khi NV-08 thử đổi COD trong thao tác in lại. Không được giả định nhãn trên khay thuộc K-820 chỉ vì nó ra gần thời điểm gửi lệnh.

### Bài 3 — Đọc nhật ký quét khi mất kết nối

Kiện duy nhất `K-930` có nhật ký sau. Thời gian phát sinh đã được đối chiếu là đáng tin cậy; E-03 là lần quét vật lý mới để kiểm tra lại, không phải chuyển địa điểm. Trước khi nhận E-01, hiện trạng hợp lệ của kiện đã là ở hub đích.

| Bản nhận | Mã sự kiện | Điểm và ý nghĩa | Phát sinh | Hệ thống nhận |
|---|---|---|---|---|
| 1 | E-02 | Nhận tại hub đích | 09:15 | 09:16 |
| 2 | E-02 | Gửi lại đúng sự kiện ở bản nhận 1 | 09:15 | 09:17 |
| 3 | E-03 | Kiểm tra lại tại hub đích | 09:18 | 09:18 |
| 4 | E-01 | Rời hub nguồn, gửi muộn do mất mạng | 09:00 | 09:20 |

**Đầu ra:** xác định số bản nhận, số sự kiện duy nhất và số kiện; lập kết quả xử lý cho từng bản nhận, hiện trạng cuối và các trường cần giữ trong nhật ký. Nêu xử lý thay thế nếu phát hiện bối cảnh E-01 mâu thuẫn, thay vì giả định luôn sắp xếp lại là đủ.

### Bài 4 — Thiết kế nghiệm thu liên kết nhãn, giao một phần và COD

Đơn `DH-1040` có vận đơn `VD-1040`, gồm `K-1040-A` phải thu 120.000 đồng và `K-1040-B` phải thu 80.000 đồng; cho phép giao một phần, không có phí hay khấu trừ khác. B được in lại vì nhãn mờ sau khi xác minh đúng kiện và đủ quyền; mã trên cả bản cũ và mới chỉ chứa mã kiện, không có phiên bản nhãn. A đã giao trong `LG-1040-1` với POD hợp lệ, chứng từ thu A là 120.000 đồng, bảng kê nộp A ghi 115.000 đồng; B chưa giao và chưa thu tiền.

**Đầu ra:** viết sáu tiêu chí Given–When–Then, lần lượt phủ: in lại giữ định danh/COD; xử lý nhãn cũ theo khả năng thực tế; kiểm tra trước giải phóng B; tổng hợp trạng thái đơn; số đã thu so với chưa thu; chênh thu/nộp. Chỉ rõ hồ sơ bằng chứng cần liên kết, không kết luận nhân viên đã nộp đủ chỉ từ bảng kê.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

**Bài 1.** Có 1 đơn, 2 kiện, 1 vận đơn, 3 công việc in, 0 lần giao. B còn thiếu kết quả kiểm tra nhãn thay thế trên đúng kiện và xử lý nhãn cũ theo quy trình; phản hồi thiết bị không chứng minh bước này đã xong. Ba công việc gồm một lần in lại cho cùng B nên không đại diện ba kiện, cũng chưa chứng minh bất kỳ bàn giao xuất kho nào.

**Bài 2.** Một phương án đáp ứng đủ bốn bước:

| Bước | Hành động và bằng chứng | Điều kiện đi tiếp |
|---|---|---|
| 1 | Giữ K-820 tại NL-08, mở ngoại lệ gắn IN-820-1, giao trưởng trạm theo dõi | Có vị trí, chủ sở hữu và lý do; chưa đánh dấu nhãn đạt |
| 2 | Đối chiếu công việc chờ và nhãn vật lý; ghi nhận nhãn trên khay là K-821, thu hồi để xử lý đúng hồ sơ riêng | Đã kiểm tra theo quy trình và xác định cách xử lý công việc cũ; không gắn nhãn K-821 lên K-820 |
| 3 | NV-08 phát hành nhãn thay thế đúng K-820 từ nguồn đã xác minh; lưu lý do, quyền và liên kết công việc trước | Không sửa dữ liệu nguồn; các nhãn dư và nhãn không dùng có kết quả xử lý theo quy trình |
| 4 | Dán đúng K-820, quét/đối chiếu hiệu lực, lưu người và kết quả kiểm tra | Chỉ gỡ giữ khi kiểm tra đạt; nếu không đạt, tiếp tục ngoại lệ có người phụ trách |

Tiêu chí bổ sung: **Given** NV-08 chỉ có quyền in lại nguyên dữ liệu, **When** yêu cầu đổi COD trong thao tác in lại, **Then** thay đổi bị từ chối, COD nguồn giữ nguyên và có dấu vết yêu cầu theo quy định. Phải tách quyền vì quyền sửa nhãn hỏng không cấp quyền đổi nghĩa vụ thu tiền.

**Bài 3.** Có 4 bản nhận, 3 sự kiện duy nhất E-01/E-02/E-03 và 1 kiện. Bản 1 xác nhận nhận hub đích; bản 2 nhận diện gửi lại E-02, không tăng số kiện hay chuyển trạng thái lặp; bản 3 lưu quan sát kiểm tra lại E-03, không biến thành kiện mới; bản 4 đối chiếu rồi bổ sung việc rời nguồn trước đó. Hiện trạng cuối vẫn ở hub đích, vì sự kiện cũ đến muộn không phủ định sự kiện đích hợp lệ. Giữ mã sự kiện, mã kiện, loại sự kiện, điểm, thiết bị/người thao tác, hai thời điểm và kết quả xử lý. Nếu E-01 mâu thuẫn bối cảnh, giữ dữ liệu gốc và mở đối soát, không tự sửa giờ hoặc ghi đè hiện trạng.

**Bài 4.** Sáu tiêu chí mẫu tương ứng sáu yêu cầu:

1. **Given** B đã được xác minh và người thao tác đủ quyền, **When** in lại vì nhãn mờ, **Then** giữ `K-1040-B`, `VD-1040`, `DH-1040` và COD 80.000 đồng; lưu lý do, lần phát hành và liên kết lần trước. Nhãn mới không đại diện hàng mới.
2. **Given** mã không chứa phiên bản nhãn, **When** quét một bản nhãn B, **Then** hệ thống không tuyên bố xác định được bản cũ/mới chỉ từ mã; việc thu hồi/xử lý nhãn cũ có bằng chứng theo quy trình. Đó là giới hạn dữ liệu, không phải lỗi được khắc phục bằng suy đoán.
3. **Given** nhãn mới đã dán lên B, **When** quét kiểm tra và đối chiếu hiệu lực, **Then** chỉ gỡ giữ nếu đúng kiện, đủ điều kiện và có kết quả kiểm tra; không đạt thì giữ B tại vị trí có người phụ trách. Gửi lệnh in chưa đáp ứng điều kiện này.
4. **Given** POD hợp lệ của LG-1040-1 chỉ xác nhận A, **When** tổng hợp đơn, **Then** A đã giao, B chưa giao và đơn giao một phần. Không lấy một POD để hoàn tất hai kiện.
5. **Given** chứng từ thu A là 120.000 đồng và B chưa có khoản thu, **When** tính COD, **Then** đã thu 120.000 đồng, còn 80.000 đồng chưa thu gắn B; không ghi đã thu đủ 200.000 đồng. Phải tách khoản chưa phát sinh khỏi tiền nộp thiếu.
6. **Given** dòng thu A 120.000 đồng, dòng bảng kê nộp A 115.000 đồng và không có khấu trừ, **When** đối chiếu, **Then** mở chênh 5.000 đồng gắn LG-1040-1 và dòng tiền A; không bù từ B hoặc sửa nhãn. Bảng kê chưa tự chứng minh tiền thực nộp đã được xác nhận.

Chuỗi hồ sơ cần liên kết gồm công việc in/lần in lại B, ngoại lệ và kiểm tra sau dán, nhật ký quét, hồ sơ đơn–vận đơn–kiện, LG-1040-1/POD, chứng từ thu A và dòng bảng kê/chứng từ nộp A. Mỗi loại chứng minh một mốc khác nhau, không thay thế lẫn nhau.

</details>

## Câu hỏi tự kiểm tra

1. “Máy in báo hoàn tất”, “nhãn được kiểm tra trên kiện” và “kiện được chấp nhận vào chia chọn” khác nhau ở bằng chứng nào?
2. Tại sao tỷ lệ đọc được mã cao không chứng minh tỷ lệ chia đúng cao hoặc tự thay thế kết quả đánh giá chất lượng mã theo tiêu chuẩn?
3. Khi nào thay đổi bao gói không còn là một yêu cầu in lại đơn giản?
4. Nếu hai bản nhãn cùng chứa duy nhất một mã kiện, hệ thống có thể kết luận bản nào đang được quét không? Cần bù bằng kiểm soát gì?
5. Một ngoại lệ nhãn được đóng trên màn hình có đồng nghĩa trách nhiệm giữ kiện đã bàn giao cho bên tiếp theo không? Vì sao?
6. Tại sao một lượt quét nhãn thành công không đủ để xác nhận giao toàn đơn, thu đủ COD và nộp đủ tiền?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. Phản hồi máy chỉ chứng minh phần công việc thiết bị có thể báo; kiểm tra trên kiện có kết quả đối chiếu mã/nội dung/cách gắn; chấp nhận chia chọn còn cần đúng điểm, hiệu lực và trạng thái không bị chặn. Ba mốc không thể thay bằng cùng một dấu xanh.
2. Mã rõ nhưng gắn nhầm vẫn có thể được đọc, và quyết định định tuyến còn phụ thuộc hồ sơ/quy tắc. Tỷ lệ đọc là chỉ số vận hành trong phạm vi đo, còn đánh giá theo tiêu chuẩn dùng phương pháp và điều kiện được quy định riêng; không suy ra kết quả này từ chỉ số kia.
3. Khi thực tế tách, gộp hoặc thay cấu trúc đơn vị vật lý cần quản lý khác trước. Khi ấy phải xác định quan hệ kiện cũ/mới, kiểm đếm và trách nhiệm theo quy trình đóng gói lại; in nhiều bản cùng mã cũ không đủ mô tả thay đổi.
4. Không thể phân biệt chắc từ cùng một mã không mang phiên bản. Cần kiểm soát nhãn vật lý, xử lý nhãn cũ có dấu vết, kiểm tra sau dán và tra nguồn hiệu lực; nếu cần tự phân biệt phiên bản thì phải thiết kế và kiểm chứng dữ liệu bổ sung thực sự máy đọc được.
5. Không. Đóng ngoại lệ có thể chỉ xác nhận lỗi nhãn đã giải quyết; chuyển trách nhiệm cần bảng kê/danh sách kiện thực nhận và bằng chứng bên giao–nhận theo quy trình. Nếu chưa có mốc đó, phải xác định rõ ai còn giữ kiện và ở đâu.
6. Quét chỉ cung cấp sự kiện nhận diện tại một điểm. Hoàn tất giao cần lần giao/POD và phạm vi kiện; thu COD cần chứng từ thu; nộp đủ cần đối chiếu dòng nộp và xác nhận tương ứng. Một đơn nhiều kiện còn có thể giao một phần nên không được suy rộng từ một mã.

</details>

## Checklist nghiệm thu

Để yêu cầu về nhãn đủ rõ cho kho, giao nhận và đội hệ thống cùng thực hiện, chỉ đánh dấu khi có quy tắc hoặc bằng chứng kiểm tra tương ứng.

- [ ] Có ánh xạ đơn–kiện–vận đơn–lần giao; ca nhiều kiện không bị đếm đủ chỉ bằng lượt quét cùng mã vận đơn.
- [ ] Mẫu nhãn chỉ rõ trường bắt buộc, nguồn hiện hành và cách xử lý khi thông tin chữ, mã và hồ sơ không khớp; không cho chọn nguồn tùy ý.
- [ ] Điều kiện thử đọc mã ghi rõ mẫu/vật tư, bề mặt, điểm quét và điều kiện vận hành đại diện; ngưỡng chất lượng hoặc chỉ số có cách đo được phê duyệt.
- [ ] Kết quả gửi lệnh, phản hồi thiết bị, kiểm tra nhãn trên kiện và chấp nhận chia chọn được phân biệt trong dữ liệu và thông báo.
- [ ] Mỗi ngoại lệ chặn luồng có lý do, vị trí giữ, người/đơn vị chịu trách nhiệm và điều kiện giải phóng kiểm chứng được.
- [ ] Quyền in lại tách khỏi sửa người nhận/COD; ca in lại lưu liên kết lần trước, lý do, phiên bản dữ liệu và kết quả xử lý nhãn cũ, không sinh thêm kiện.
- [ ] Đã kiểm tra dữ liệu máy quét thực sự trả về; nếu thiếu phiên bản nhãn, tiêu chí không hứa phát hiện mọi bản cũ mà có kiểm soát vật lý thay thế.
- [ ] Ca gửi lại cùng sự kiện không tăng số kiện, lần giao hoặc tiền; ca quét vật lý mới và hai kiện cùng mã được xử lý riêng, có dấu vết.
- [ ] Chính sách mất mạng nêu việc được tiếp tục/phải dừng; sự kiện cũ đến muộn không tự lùi trạng thái, dữ kiện mâu thuẫn được đưa vào đối soát.
- [ ] Bằng chứng bàn giao, POD/lần giao, khoản thu và dòng nộp COD liên kết đúng kiện; ca giao một phần không làm hoàn tất toàn đơn hoặc bù tiền giữa các kiện trái quy tắc.
- [ ] Báo cáo đếm đúng kiện duy nhất/lần kiểm tra đầu, tách lỗi đọc mã khỏi lỗi nghiệp vụ; quyền xem ảnh và xử lý nhãn thải bảo vệ thông tin người nhận.

## Tổng kết

Điểm cốt lõi là giữ được chuỗi **đúng định danh → đúng nhãn trên đúng kiện → đúng sự kiện tại đúng điểm → đúng trách nhiệm và bằng chứng**. Nhãn tốt giúp luồng chạy trơn tru; quy tắc nghiệp vụ tốt giúp một nhãn lỗi không biến thành chia sai, thất lạc trách nhiệm hoặc lệch đối soát COD.

## Tài liệu tham khảo

Tra cứu theo đúng tên tài liệu trên cổng chính thức dưới đây và áp dụng phiên bản được dự án/hợp đồng phê duyệt. Các quy tắc COD và mô hình trạng thái trong bài là giả định nghiệp vụ học tập, không phải quy định chung của các chuẩn nhãn.

1. [GS1 — GS1 Logistic Label Guideline](https://www.gs1.org/)
   Dùng để tra cấu trúc nhãn logistics, định danh đơn vị logistics và cách trình bày thông tin phục vụ nhận diện/bàn giao; đối chiếu phạm vi áp dụng trước khi chọn mã cho mô hình kiện của doanh nghiệp.
2. [GS1 — GS1 General Specifications](https://www.gs1.org/)
   Dùng để tra quy tắc hệ thống GS1, dữ liệu mã hóa và yêu cầu về mã vạch/chất lượng trong ứng dụng liên quan; không tự đặt thông số in từ ví dụ nghiệp vụ.
3. [ISO — ISO/IEC 15416, Bar code print quality test specification — Linear symbols](https://www.iso.org/)
   Dùng để tra phương pháp đánh giá chất lượng bản in mã vạch tuyến tính khi loại mã đó thuộc phạm vi dự án; phân biệt kiểm định chất lượng mã với kết quả đọc tại một điểm chia chọn.
