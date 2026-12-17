# Thu hồi quyền tải, in và xuất dữ liệu khi ủy quyền hết hiệu lực

> **Trọng tâm bài học:** xác định và kiểm chứng việc ngừng tải, in, xuất dữ liệu y tế khi nguồn ủy quyền không còn hiệu lực, kể cả tác vụ đã được tạo trước đó. **Nguyên tắc cốt lõi:** chặn các lần phát hành tương lai theo đúng phạm vi quyền, đồng thời quản lý riêng bản sao đã giao; không xóa hồ sơ gốc hoặc tuyên bố đã thu hồi mọi bản ngoài hệ thống.

## Mục tiêu học tập

- Phân biệt quyền xem, tải, in, xuất với việc lưu giữ bản sao đã phát hành.
- Lập quy tắc quyết định theo chủ thể, nguồn quyền, mục đích, đối tượng, phiên bản và khoảng hiệu lực.
- Mô tả cách xử lý tác vụ đang chờ, lệnh in chưa phản hồi và liên kết được tạo trước khi hết hạn.
- Kiểm chứng rằng đặt trùng lịch, gộp hồ sơ và điều chỉnh kết quả không tự mở rộng ủy quyền.
- Đối soát phần viện phí từng bên chịu mà không suy diễn quyền nhận kết quả hoặc nhận tiền thay.
- Lập bằng chứng nghiệm thu phân biệt phần đã chặn, bản sao đã giao và phần chưa xác minh.

## 1. Bối cảnh nghiệp vụ và giới hạn của việc thu hồi

Trong cơ sở y tế, người được xem một thông tin không nhất thiết được tải, in hoặc xuất thông tin đó. Một nhân viên đối chiếu viện phí có thể cần xem số tiền thuộc trách nhiệm của doanh nghiệp nhưng không cần nhận toàn bộ hồ sơ người bệnh. Người đại diện được ủy quyền nhận kết quả trong một khoảng thời gian cũng không mặc nhiên được giữ quyền xuất dữ liệu sau khi ủy quyền hết hiệu lực.

Bài học tập trung vào phân tích nghiệp vụ y tế: xác định đúng đối tượng dữ liệu, nguồn cấp quyền, thời điểm hết hiệu lực, hành vi đầu ra cần chặn, cách xử lý tác vụ đang chạy và bằng chứng kiểm tra. Không bàn về chẩn đoán, lựa chọn dịch vụ chuyên môn hoặc điều trị. Các chính sách và số liệu dưới đây là giả định học tập, không phải kết luận pháp lý áp dụng cho mọi cơ sở.

Cần phân biệt hai mục tiêu:

- **Ngăn truy cập và phát hành tiếp theo:** không cho tạo thêm bản in, tải lại tệp hoặc xuất thêm dữ liệu dựa trên ủy quyền đã hết hiệu lực.
- **Quản lý các bản đã phát hành:** xác định ai đã nhận gì, yêu cầu xử lý bản sao theo chính sách và thỏa thuận thích hợp, theo dõi xác nhận và đánh giá sự cố nếu có.

Thu hồi quyền trên hệ thống không đồng nghĩa thu lại mọi bản sao. Tệp đã tải về máy bên ngoài, bản giấy đã ra khỏi máy in hoặc dữ liệu đã được bên nhận nhập vào hệ thống khác không thể được coi là đã biến mất chỉ vì một quyền bị tắt.

> Tiêu chí thành công phải nêu rõ phần nào đã chặn được, phần nào đã phát hành và phần nào chưa xác minh. Không dùng một nhãn “đã thu hồi” để che cả ba tình trạng.

## 2. Phân biệt các đối tượng dữ liệu và quyền đầu ra

### 2.1. Đối tượng nghiệp vụ không thể thay thế cho nhau

| Đối tượng | Ý nghĩa trong quy trình cơ sở y tế | Hệ quả đối với phạm vi ủy quyền |
|---|---|---|
| Hồ sơ người bệnh | Định danh người bệnh và liên kết các dữ liệu liên quan qua nhiều lần sử dụng dịch vụ | Quyền đối với một lượt khám không tự mở thành quyền đối với toàn bộ lịch sử |
| Lịch hẹn | Dự kiến thời gian, nơi tiếp nhận, nguồn lực và loại lịch | Được xác nhận lịch không có nghĩa được xuất kết quả khám |
| Lượt khám | Một lần tiếp nhận và xử lý nghiệp vụ thực tế | Phạm vi có thể giới hạn ở một lượt, không bao gồm các lượt trước hoặc sau |
| Chỉ định dịch vụ | Yêu cầu thực hiện một dịch vụ trong lượt khám, có vòng đời riêng | Chỉ định bị hủy vẫn cần lưu trạng thái và liên kết chứng từ, không xóa lịch sử để “thu hồi” |
| Kết quả | Thông tin đầu ra của dịch vụ, có trạng thái và phiên bản | Cần ghi nhận phiên bản được phát hành; quyền nhận bản trước không mặc nhiên cho nhận bản điều chỉnh |
| Chứng từ viện phí, đối chiếu quyền lợi | Khoản phải trả, đã thu, điều chỉnh và trách nhiệm từng bên | Người chi trả không mặc nhiên có quyền nhận dữ liệu chuyên môn không cần cho đối chiếu |

Ủy quyền phải liên kết đến đúng đối tượng, không chỉ ghi “hồ sơ bệnh nhân”. Ví dụ: “được tải kết quả đã duyệt của dịch vụ DV-31 thuộc lượt LK-031, đến 14:30 ngày 18/04/2031” rõ hơn “được lấy hồ sơ”.

### 2.2. Các hành vi cần quản lý riêng

| Hành vi | Đầu ra hoặc tác động | Điểm phải kiểm soát khi ủy quyền hết hiệu lực |
|---|---|---|
| Xem | Hiển thị dữ liệu trong ứng dụng | Đánh giá quyền xem riêng; không suy ra từ quyền tải |
| Tải | Cấp tệp cho người nhận | Kiểm tra trước khi cấp dữ liệu, kể cả tải lại qua liên kết cũ |
| In | Tạo bản in hoặc chuyển lệnh sang hệ thống in | Kiểm tra khi tạo bản có thể in và khi chuyển giao cho hàng đợi in do cơ sở kiểm soát |
| Xuất | Tập hợp dữ liệu thành báo cáo hoặc gói dữ liệu | Kiểm tra lúc yêu cầu, lúc xử lý và trước khi cung cấp kết quả xuất |
| Gửi/chia sẻ | Chuyển dữ liệu đến người hoặc hệ thống khác | Quản lý như một kênh phát hành độc lập, không coi là hệ quả mặc nhiên của quyền tải |

Ẩn nút “Tải” chỉ giúp giao diện nhất quán, không phải bằng chứng quyền đã bị thu hồi. Các kênh được cơ sở cho phép như cổng người bệnh, quầy tiếp nhận, công cụ báo cáo, thiết bị in và tích hợp trao đổi dữ liệu đều phải áp dụng cùng quyết định quyền cho cùng hành vi và phạm vi.

Ứng dụng cũng không thể bảo đảm một người từng được xem dữ liệu sẽ không ghi chép hoặc chụp lại nội dung. Nếu không được phép phát hành bản sao, cơ sở cần hạn chế dữ liệu hiển thị ngay từ đầu, đặt điều kiện sử dụng và có quy trình giám sát phù hợp. Không hứa khả năng thu hồi tuyệt đối đối với nội dung đã được người khác nhìn thấy.

## 3. Mô hình ủy quyền đủ để ra quyết định

Một bản ghi ủy quyền nên biểu diễn được ít nhất các thông tin sau:

| Nhóm thông tin | Nội dung cần làm rõ |
|---|---|
| Định danh và nguồn | Mã ủy quyền, người cấp, căn cứ hoặc hồ sơ xác nhận, phiên bản |
| Chủ thể nhận quyền | Cá nhân hoặc tổ chức được nhận; tài khoản đại diện được xác minh; có được ủy quyền tiếp hay không |
| Người bệnh liên quan | Định danh chuẩn, quan hệ đại diện và cách xử lý khi gộp hồ sơ trùng |
| Mục đích | Nhận kết quả, hỗ trợ người bệnh hoặc đối chiếu chi trả; không gộp mọi mục đích thành một quyền |
| Phạm vi dữ liệu | Lượt khám, dịch vụ, loại tài liệu, phiên bản hoặc điều kiện nhận phiên bản mới, trường dữ liệu được cấp |
| Phạm vi hành vi | Xem, tải, in, xuất, gửi/chia sẻ; kênh và nơi nhận được phép |
| Thời gian | Bắt đầu có hiệu lực, thời điểm kết thúc, múi giờ và nguồn thời gian dùng để quyết định |
| Trạng thái | Chưa hiệu lực, đang hiệu lực, hết hiệu lực, bị thu hồi trước hạn hoặc bị thay thế |
| Quản trị | Người chịu trách nhiệm, lý do thay đổi, liên kết đến tác vụ phát hành và nhật ký |

### 3.1. Quy tắc quyết định

Với chính sách minh họa của bài, hành vi chỉ được cho phép khi **đồng thời** thỏa mãn:

1. Chủ thể đã được xác minh và khớp người được nhận quyền.
2. Có nguồn cấp quyền đang hiệu lực, phù hợp với mục đích đang thực hiện.
3. Hành vi, đối tượng dữ liệu, phạm vi trường thông tin và kênh nhận đều nằm trong phạm vi quyền.
4. Không có điều kiện chặn đang áp dụng cho chính lần phát hành này.
5. Thời điểm quyết định thuộc khoảng hiệu lực.

Quy ước khoảng thời gian là `[bắt đầu, kết thúc)`: đúng thời điểm kết thúc thì quyền không còn hiệu lực. Cần ghi rõ quy ước này trong yêu cầu để không có cách hiểu “hết ngày” hoặc “đã bắt đầu trước thì cứ làm xong”.

Không lấy đồng hồ trên máy của người nhận làm căn cứ. Nếu hệ thống không xác minh được quyền hiện hành, chính sách minh họa là tạm dừng tải, in và xuất, ghi nhận sự cố và chuyển người có trách nhiệm xử lý. Đây không phải lệnh xóa dữ liệu hay ngăn mọi hoạt động tiếp nhận người bệnh.

### 3.2. Một người có thể có nhiều nguồn quyền

Người đại diện vừa có ủy quyền nhận kết quả, vừa là nhân viên được phân công thu viện phí là hai ngữ cảnh khác nhau. Khi ủy quyền nhận kết quả hết hạn:

- Chặn quyền phát hành dựa trên ủy quyền đó.
- Đánh giá riêng quyền thực hiện công việc thu viện phí còn hợp lệ, với dữ liệu tối thiểu cần thiết.
- Không âm thầm chuyển một yêu cầu nhận kết quả sang quyền nhân viên hoặc quyền của tổ chức khác.
- Không thu hồi toàn bộ tài khoản nếu phạm vi cần thu hồi chỉ là một ủy quyền.

Quy trình khẩn cấp, nếu cơ sở có, phải là một nguồn thẩm quyền riêng với mục đích, phạm vi, người duyệt và kiểm tra sau sử dụng. Không dùng nó làm cơ chế tự kéo dài một ủy quyền đã hết hạn.

## 4. Luồng thu hồi khi đến hạn

### 4.1. Thời gian hiệu lực và trạng thái vận hành là hai lớp khác nhau

Một tác vụ cập nhật trạng thái có thể chạy chậm. Vì vậy, quyền hết hiệu lực phải được xác định từ thời gian và điều kiện của quyền ngay tại điểm ra quyết định, không chờ một công việc nền đổi nhãn sang “hết hạn”. Công việc nền phục vụ dọn các tác vụ tồn đọng, vô hiệu hóa đầu ra chưa giao và kiểm tra đối soát.

Ví dụ, đến 14:30 một ủy quyền đã hết hiệu lực dù màn hình quản trị chưa kịp cập nhật. Một lần tải lúc 14:31 vẫn phải bị từ chối.

### 4.2. Các bước nghiệp vụ

1. **Xác định phạm vi:** nhận diện mã ủy quyền, chủ thể, người bệnh, các tài liệu, hành vi và kênh liên quan.
2. **Chặn quyết định phát hành mới:** không nhận yêu cầu tải, in, xuất hoặc gửi dựa trên ủy quyền đã hết hiệu lực.
3. **Xử lý phần đang chờ:** rà soát tác vụ xuất, tệp tạm, liên kết tải, bản xem trước phục vụ in và lệnh in liên quan trong phạm vi kiểm soát của cơ sở.
4. **Phân loại phần đang thực hiện:** chưa giao dữ liệu, đang giao một phần hay đã giao xong; áp dụng chính sách đã thống nhất cho từng loại.
5. **Kiểm tra các điểm kiểm soát:** xác nhận các kênh đã nhận và áp dụng quyết định; xử lý kênh lỗi hoặc chưa phản hồi.
6. **Lập bằng chứng:** ghi trạng thái thực tế, số lượng đầu ra bị hủy, đầu ra đã phát hành và trường hợp cần theo dõi.
7. **Thông báo phù hợp:** hiển thị lý do ngắn gọn cho người thao tác; thông báo cho bộ phận chịu trách nhiệm khi có tác vụ chưa xác minh hoặc bản sao ngoài hệ thống cần xử lý.

```mermaid
flowchart TD
    A["Ủy quyền đến hạn hoặc bị thu hồi"] --> B["Xác định đối tượng, hành vi và kênh"]
    B --> C["Chặn phát hành mới theo nguồn quyền này"]
    C --> D["Đối soát tác vụ chờ và phần đã giao"]
    D --> E{"Đầu ra còn trong kiểm soát?"}
    E -->|Có| F["Hủy phát hành và lấy xác nhận từng kênh"]
    E -->|Không| G["Ghi nhận bản sao đã giao và trách nhiệm xử lý"]
    F --> H{"Đủ bằng chứng kết luận phạm vi?"}
    G --> H
    H -->|Chưa| I["Giữ việc mở và giao đầu mối xác minh"]
    I --> D
    H -->|Đủ| J["Báo phần đã chặn, bản đã giao và giới hạn"]
```

Nhánh “đủ bằng chứng” không đòi hỏi chứng minh mọi bản sao ngoài hệ thống đã biến mất. Nó đòi hỏi kết luận đúng điều đã xác nhận và giữ riêng việc xử lý bản sao còn tồn đọng.

Thông báo cho người nhận không nên lộ thêm thông tin sức khỏe. Ví dụ: “Ủy quyền này đã hết hiệu lực. Không thể tải tài liệu. Vui lòng sử dụng quy trình xác nhận quyền mới tại cơ sở.” Thông báo không tự tạo hoặc phê duyệt một ủy quyền mới.

### 4.3. Tình trạng quyền và tình trạng xử lý thu hồi

| Tình trạng | Ý nghĩa | Không được suy diễn |
|---|---|---|
| Quyền hết hiệu lực | Không còn căn cứ cho hành vi theo quyền này | Không có nghĩa mọi kênh đã đối soát xong |
| Chặn phát hành đã xác nhận | Các điểm kiểm soát bắt buộc đã xác nhận chặn | Không chứng minh bản đã giao bên ngoài đã bị xóa |
| Còn điểm chưa xác minh | Có tác vụ, kênh hoặc thiết bị chưa rõ kết quả | Không báo “thu hồi hoàn tất” |
| Bản sao đã phát hành đang theo dõi | Đã nhận diện bản ngoài phạm vi kiểm soát trực tiếp | Không tự coi bên nhận đã thực hiện yêu cầu xử lý |

Nếu một kênh chưa xác minh, quyền vẫn hết hiệu lực. Bộ phận vận hành phải cô lập đường phát hành bị lỗi theo quy trình, lập việc xử lý và ghi rõ phạm vi chưa bảo đảm. Không khôi phục quyền chỉ để làm mất cảnh báo vận hành.

## 5. Quyết định cho tác vụ tải, in và xuất đang chạy

### 5.1. Ma trận tại mốc hết hiệu lực

Giả sử ủy quyền kết thúc lúc 14:30, giờ Việt Nam. Các quy tắc dưới đây là chính sách giả định, cần được nghiệp vụ và kỹ thuật thống nhất về khả năng thực hiện trước khi nghiệm thu.

| Tình huống | Xử lý mong đợi | Bằng chứng cần giữ |
|---|---|---|
| Yêu cầu xuất mới lúc 14:30 | Từ chối | Thời điểm quyết định, mã quyền và lý do |
| Xuất đã được xếp hàng lúc 14:29, chưa xử lý | Hủy tác vụ dựa trên quyền hết hiệu lực | Mã tác vụ, trạng thái hủy và không có đầu ra được cấp |
| Đang tạo báo cáo, chưa giao tệp | Dừng phát hành; xử lý tệp tạm theo chính sách lưu trữ nội bộ | Kết quả dừng, vị trí quản lý đầu ra và trạng thái xử lý |
| Tệp đã tạo trước 14:30 nhưng chưa tải | Không cho tải sau 14:30; liên kết không được vượt thời hạn quyền | Quyết định kiểm tra lại lúc cấp tệp |
| Lệnh in còn trong hàng đợi do cơ sở kiểm soát | Yêu cầu hủy và xác nhận có hủy được hay không | Phản hồi của hệ thống in, số trang đã phát hành nếu biết |
| Bản in đã ra khay trước thời điểm hết hạn | Quản lý như bản sao đã phát hành; thu gom khi còn kiểm soát được theo quy trình | Người nhận hoặc người giữ, cách xử lý và xác nhận |
| Đã tải trọn tệp trước thời điểm hết hạn | Không cho tải lại sau hạn; quản lý bản đã nhận theo điều kiện sử dụng | Nhật ký phát hành, nơi nhận và nghĩa vụ xử lý bản sao |
| Đang chuyển tệp qua mốc hết hạn | Theo chính sách minh họa, ngừng chuyển phần còn lại khi điểm kiểm soát phát hiện hết hiệu lực | Thời điểm ngừng, phần đã chuyển nếu xác định được, trạng thái chưa thu hồi được |

Không cam kết “không có byte nào đi qua sau đúng 14:30” chỉ bằng một dòng yêu cầu. Độ trễ truyền, bộ đệm và hệ thống in có thể khiến việc dừng không tức thời. BA cần nêu mức bảo đảm đo được, giới hạn của từng kênh và cách ghi nhận phần đã chuyển. Nếu mức bảo đảm cần thiết không đạt, không cho dùng kênh đó cho loại dữ liệu tương ứng; không đổi nghĩa “thu hồi” để coi kiểm thử là đạt.

### 5.2. Chính sách không cho phép tác vụ “giữ chỗ quyền”

Việc người nhận bấm “Xuất” trước thời điểm hết hạn không làm quyền được giữ vô thời hạn. Quyền cần được đánh giá lại trước các bước có thể giao dữ liệu. Nếu hệ thống sinh báo cáo định kỳ cho người nhận, từng lần phát hành cũng cần nguồn quyền hiện hành; lịch chạy báo cáo không phải một ủy quyền thay thế.

Khi người nhận được cấp ủy quyền mới, đó là một bản ghi hoặc phiên bản mới có căn cứ riêng. Không tự khởi động lại tác vụ cũ hoặc khôi phục liên kết cũ, vì phạm vi dữ liệu và mục đích của quyền mới có thể khác.

## 6. Bản sao đã phát hành và dữ liệu gốc

### 6.1. Phân nhóm theo mức kiểm soát

| Loại bản | Điều cơ sở có thể quản lý | Giới hạn phải công khai trong yêu cầu |
|---|---|---|
| Tệp tạm hoặc tệp xuất chưa giao trong kho của cơ sở | Ngăn cấp tiếp, giới hạn người truy cập và xử lý theo thời hạn lưu | Xử lý tệp xuất không đồng nghĩa xóa hồ sơ gốc |
| Liên kết đến tài liệu trong cổng dữ liệu | Vô hiệu hóa quyền mở hoặc tải tại hệ thống nguồn | Không thu lại bản đã tải qua liên kết trước đó |
| Tệp đã tải về bên nhận | Truy vết việc giao; áp dụng nghĩa vụ sử dụng, lưu giữ hoặc hủy theo thỏa thuận và chính sách | Không mặc nhiên có khả năng xóa từ xa |
| Bản giấy | Kiểm soát phát hành, bàn giao, lưu giữ, thu gom hoặc tiêu hủy phù hợp | Không thể bảo đảm thu hồi mọi bản chụp hoặc bản sao |
| Dữ liệu đã chuyển cho hệ thống đối tác | Dừng các lần chuyển tiếp theo; theo dõi yêu cầu xử lý và phản hồi được phép | Xác nhận “đã nhận yêu cầu” không bằng xác nhận “đã xử lý xong” |

Cần tách **hết quyền nhận thêm** khỏi **căn cứ giữ bản đã nhận**. Một bên có thể còn nghĩa vụ giữ một chứng từ đã nhận hợp lệ để đối chiếu hoặc lưu hồ sơ. Bài học không quy định một thời hạn hủy chung. Cơ sở phải xác định căn cứ lưu, phạm vi sử dụng, trách nhiệm bên giữ và quy trình xử lý thích hợp với từng loại tài liệu.

### 6.2. Không xóa lịch sử để chứng minh thu hồi

Không xóa lịch hẹn, lượt khám, chỉ định, kết quả cũ hoặc chứng từ đã thu tiền chỉ vì người đại diện hết quyền nhận. Cần duy trì tính toàn vẹn nghiệp vụ:

- Hồ sơ trùng được gộp có dấu vết ánh xạ và quyết định gộp.
- Chỉ định bị hủy có trạng thái, lý do, người thực hiện và liên kết xử lý viện phí.
- Kết quả được điều chỉnh có phiên bản, người duyệt, lý do và liên hệ với bản đã phát hành.
- Chứng từ điều chỉnh không làm mất số đã thu và nghĩa vụ hoàn hoặc đối trừ.

Thu hồi quyền chỉ thay đổi ai được thực hiện hành vi nào trong tương lai. Việc lưu trữ dữ liệu gốc thuộc một chính sách quản lý hồ sơ riêng.

## 7. Sản phẩm mẫu: hồ sơ thu hồi tại cơ sở y tế An Bình

Toàn bộ mã, con người, tên cơ sở, ngày giờ và số tiền trong phần này là dữ liệu giả lập. Không dùng hồ sơ thật để diễn tập.

### 7.1. Dữ kiện

- Người bệnh giả lập NB-041 có thêm hồ sơ trùng NB-042 do nhập nhầm. Hồ sơ chuẩn sau khi được người có thẩm quyền xác minh và gộp là NB-041.
- LH-501 và LH-502 cùng đặt cho một người bệnh, cùng nguồn lực, cùng khung 09:00 ngày 18/04/2031. LH-502 là bản đặt trùng cần xử lý theo quy tắc lịch; đây không phải hai lượt khám độc lập.
- Lượt thực tế LK-031 liên kết với lịch hẹn hợp lệ LH-501. Hai chỉ định DV-31 và DV-32 thuộc LK-031.
- Kết quả KQ-31 của DV-31 có phiên bản 1 đã duyệt lúc 12:00. Phiên bản 2 được duyệt lúc 14:40, có lý do điều chỉnh và dấu vết người duyệt. Không cần đưa nội dung chuyên môn của kết quả vào bài thử.
- Người đại diện ND-09 có ủy quyền UQ-017, hiệu lực từ 13:00 đến 14:30 ngày 18/04/2031, múi giờ `Asia/Ho_Chi_Minh`.
- UQ-017 cho ND-09 tải và yêu cầu in kết quả đã duyệt của DV-31 trong LK-031 cùng bản kê **phần người bệnh chịu**. Không cấp quyền xuất hàng loạt, gửi tiếp cho tổ chức khác hoặc xem toàn bộ hồ sơ qua nhiều lượt.
- Yêu cầu XUAT-81 được ND-09 tạo lúc 14:29 để tải gói tài liệu đúng phạm vi; đến 14:30 vẫn đang chờ. Tên mã tác vụ không làm phát sinh quyền xuất hàng loạt.
- ND-09 đã tải KQ-31 phiên bản 1 lúc 14:10. Một lệnh in IN-52 lúc 14:29 vẫn chờ phản hồi xác nhận hủy tại thời điểm kiểm tra 14:31.

Mọi quyết định dưới đây dùng giờ của hệ thống cơ sở. UQ-017 không được tự gia hạn khi hồ sơ gộp, viện phí điều chỉnh hoặc xuất hiện phiên bản kết quả mới.

### 7.2. Phần viện phí từng bên chịu

Giả định cơ sở đã xác định và thu đủ các phần chi trả trong bảng sau. Tỷ lệ chỉ phục vụ kiểm thử, không phải quy tắc bảo hiểm hoặc chính sách chi trả thực tế.

| Chỉ định | Tổng tiền | Bảo hiểm chịu | Người bệnh chịu | Doanh nghiệp tài trợ chịu |
|---|---:|---:|---:|---:|
| DV-31 | 400.000 đồng | 240.000 đồng | 120.000 đồng | 40.000 đồng |
| DV-32 | 200.000 đồng | 120.000 đồng | 60.000 đồng | 20.000 đồng |
| Tổng ban đầu | 600.000 đồng | 360.000 đồng | 180.000 đồng | 60.000 đồng |

DV-32 bị hủy hợp lệ lúc 13:50, sau khi thu tiền. Trong bài thử, toàn bộ 200.000 đồng của DV-32 phải được ghi nhận để hoàn hoặc đối trừ theo đúng bên đã chi trả:

| Bên chịu chi phí | Trước điều chỉnh | Giảm nghĩa vụ | Sau điều chỉnh |
|---|---:|---:|---:|
| Bảo hiểm | 360.000 đồng | 120.000 đồng | 240.000 đồng |
| Người bệnh | 180.000 đồng | 60.000 đồng | 120.000 đồng |
| Doanh nghiệp tài trợ | 60.000 đồng | 20.000 đồng | 40.000 đồng |
| Tổng | 600.000 đồng | 200.000 đồng | 400.000 đồng |

Ghi nhận nghĩa vụ hoàn hoặc đối trừ không đồng nghĩa tiền đã hoàn thành công. Trạng thái thanh toán cần được kiểm chứng riêng. Việc ND-09 hết quyền nhận tài liệu không hủy nghĩa vụ xử lý khoản giảm 60.000 đồng của người bệnh và không làm phát sinh quyền nhận tiền thay cho người bệnh.

Về quyền dữ liệu:

- ND-09 chỉ được nhận bản kê phần người bệnh chịu trong phạm vi UQ-017. Bản kê không tự kèm bảng chi tiết tài trợ, quyền lợi bảo hiểm hoặc kết quả ngoài DV-31.
- Bên bảo hiểm nhận thông tin cần thiết để đối chiếu phần 240.000 đồng sau điều chỉnh theo nguồn quyền và quy trình riêng, không dựa vào UQ-017.
- Doanh nghiệp tài trợ chỉ được nhận phạm vi đã được xác định cho phần 40.000 đồng của mình, không mặc nhiên nhận kết quả.
- Kế toán nội bộ được phân công có thể cần bảng tổng hợp đầy đủ theo quyền công việc riêng. Việc có thể xem bảng này không có nghĩa được xuất gửi cho mọi bên.

### 7.3. Diễn giải các biến động liên quan

**Đặt trùng lịch:** chặn hoặc xử lý LH-502 theo quy tắc lịch của cơ sở; không lấy lịch trùng làm căn cứ cho ND-09 nhận thêm một lượt dữ liệu. Giữ dấu vết lý do xử lý lịch.

**Gộp hồ sơ trùng:** xác minh NB-041 và NB-042 là cùng người trước khi gộp. Sau gộp, UQ-017 vẫn chỉ giới hạn LK-031 và DV-31. Không mở quyền ra mọi lượt trước đây của NB-042. Nếu quan hệ giữa ủy quyền và đối tượng sau gộp chưa rõ, tạm dừng phát hành để kiểm tra; không đoán phạm vi rộng hơn.

**Hủy dịch vụ đã thu tiền:** DV-32 chuyển trạng thái hủy, giữ dấu vết chứng từ điều chỉnh và nghĩa vụ hoàn hoặc đối trừ. UQ-017 không bao gồm kết quả DV-32; bản kê người bệnh có thể phản ánh khoản giảm đúng phạm vi trước thời điểm hết hạn.

**Điều chỉnh kết quả:** KQ-31 phiên bản 2 không ghi đè mất phiên bản 1. ND-09 từng nhận phiên bản 1 không có quyền tự động tải phiên bản 2 lúc 14:40, vì UQ-017 đã hết hiệu lực. Nếu cơ sở có quy trình thông báo kết quả điều chỉnh, phải xác minh đúng người nhận và căn cứ phát hành hiện hành; không tự gửi bản mới đến người đã hết quyền. Nhật ký vẫn cần cho thấy phiên bản 1 từng được giao cho ND-09 để bộ phận có thẩm quyền xử lý phù hợp.

### 7.4. Sản phẩm đầu ra hoàn chỉnh

Bộ hồ sơ nghiệp vụ minh họa gồm bảng quyết định dưới đây, nhật ký ở mục 8.1 và việc theo dõi TH-017. Đây là đầu ra để các bên duyệt quy tắc và làm căn cứ kiểm thử, không phải một cấu hình phần mềm tự thực thi.

| Mốc hoặc đối tượng | Quyết định và trạng thái phải ghi | Bằng chứng hoặc việc tiếp theo |
|---|---|---|
| 13:00, UQ-017 bắt đầu | Chỉ tải/in kết quả DV-31 đã duyệt thuộc LK-031 và bản kê người bệnh | Ghi ND-09, khoảng hiệu lực, kênh và phạm vi; không cấp xuất hàng loạt |
| 13:50, hủy DV-32 | Giữ chỉ định ở trạng thái hủy và điều chỉnh 200.000 đồng | Ghi giảm cho bảo hiểm 120.000, người bệnh 60.000, tài trợ 20.000 đồng; chưa suy ra đã hoàn tiền |
| 14:10, giao KQ-31 phiên bản 1 | Bản sao đã phát hành hợp lệ theo dữ kiện | Ghi phiên bản, người nhận và thời điểm; không đưa bản này vào số “đã xóa từ xa” |
| 14:29, XUAT-81 và IN-52 | Kiểm tra quyền khi yêu cầu; chưa coi việc tạo tác vụ là đã giao | Giữ liên kết tác vụ với UQ-017, phân biệt tệp chờ và lệnh in |
| 14:30, UQ-017 kết thúc | Từ chối phát hành mới; hủy phát hành XUAT-81 đang chờ | Quyết định theo giờ hệ thống dù nhãn quản trị cập nhật chậm; lấy xác nhận xử lý đầu ra chưa giao |
| 14:31, IN-52 chưa phản hồi | Quyền đã hết; kết quả hủy lệnh in vẫn chưa xác minh | Giao vận hành in xác minh; TH-017 chưa đủ điều kiện đóng toàn bộ |
| 14:40, KQ-31 phiên bản 2 | Không giao cho ND-09 theo UQ-017 | Giữ lịch sử hai phiên bản, người duyệt và người từng nhận; chỉ phát hành lại khi có căn cứ hiện hành |
| Đối chiếu sau điều chỉnh | Còn 400.000 đồng: bảo hiểm 240.000, người bệnh 120.000, tài trợ 40.000 | Kế toán dùng quyền công việc riêng; bản gửi từng bên chỉ có dữ liệu được phép |

**Phiếu kết luận TH-017 tại 14:31:** UQ-017 hết hiệu lực từ 14:30. Quy tắc phải chặn tải/in/xuất tiếp theo; kết quả đối soát từng kênh cần có bằng chứng riêng trước khi đánh dấu đã xác nhận. KQ-31 phiên bản 1 đã giao lúc 14:10 vẫn là bản sao đã phát hành. IN-52 chưa xác minh được tình trạng bản giấy, nên đầu mối vận hành in tiếp tục xử lý và đầu mối quản lý dữ liệu chưa đóng phần việc này. Không ghi “thu hồi hoàn tất” hoặc “đã xóa mọi bản sao”.

Các tiêu chí chấp nhận đi kèm sản phẩm:

| Mã | Given — Điều kiện | When — Hành động | Then — Kết quả có thể kiểm chứng |
|---|---|---|---|
| AC-01 | UQ-017 kết thúc 14:30; người nhận đã xác minh | ND-09 yêu cầu tải lúc 14:30:00 | Từ chối, ghi giờ và lý do; không cấp dữ liệu từ yêu cầu này |
| AC-02 | XUAT-81 tạo 14:29 nhưng chưa giao | Đến điểm kiểm tra trước phát hành sau 14:30 | Không cấp tệp; ghi hủy phát hành và kết quả xử lý đầu ra chưa giao |
| AC-03 | IN-52 chưa có xác nhận hủy | Người kiểm tra lập báo cáo lúc 14:31 | Ghi “chưa xác minh”, có người phụ trách; không đánh dấu mọi bản giấy đã thu hồi |
| AC-04 | NB-042 đã được gộp; KQ-31 có bản điều chỉnh | Xét yêu cầu nhận dữ liệu sau gộp hoặc phiên bản mới | Phạm vi LK-031/DV-31 không tự mở rộng; tại 14:40 phải từ chối theo UQ-017 |

### 7.5. Vì sao chọn thiết kế này?

1. **Gắn quyền đến lượt, dịch vụ và tài liệu:** giúp gộp định danh đúng người mà không mở quyền sang toàn bộ lịch sử. Lịch hẹn trùng vẫn được xử lý như lịch hẹn, không biến thành lượt khám và không nhân đôi dữ liệu xuất.
2. **Tách quyết định quyền khỏi tình trạng xử lý:** bảo đảm hết quyền đúng mốc dù công việc đối soát còn mở. Một nhãn “hết hiệu lực” không đủ chứng minh máy in đã hủy lệnh.
3. **Tách sổ phát hành khỏi sổ viện phí:** bảo toàn khoản đã thu và phần giảm từng bên; người nhận bản kê không mặc nhiên được nhận kết quả, tiền hoàn hoặc chứng từ của bên khác.
4. **Theo dõi phiên bản và bản sao đã giao:** hỗ trợ xử lý kết quả điều chỉnh mà không ghi đè bản cũ hoặc tự gửi bản mới cho người hết quyền. Nhánh ngoại lệ IN-52 buộc giữ việc mở; nếu không xác minh được phạm vi sau gộp, tạm dừng phát hành thay vì đoán rộng quyền.

## 8. Nhật ký, đối soát và phân công trách nhiệm

### 8.1. Những câu hỏi nhật ký phải trả lời được

Một sự kiện phát hành hoặc từ chối cần đủ để trả lời: ai yêu cầu, dựa trên nguồn quyền nào, cho mục đích gì, liên quan đối tượng và phiên bản nào, qua kênh nào, vào thời điểm nào và đã giao đến mức nào.

Ví dụ bản ghi nghiệp vụ tối giản:

```text
Sự kiện: EV-20310418-091
Thời điểm quyết định: 18/04/2031 14:30:00 +07:00
Chủ thể: ND-09
Nguồn quyền: UQ-017, phiên bản 1
Phạm vi: LK-031 / DV-31 / KQ-31 phiên bản 1
Hành vi: Cấp tải gói tài liệu
Tác vụ: XUAT-81
Kết quả: Từ chối phát hành
Lý do: Ủy quyền hết hiệu lực
Đã giao dữ liệu từ tác vụ này: Chưa
Mã liên kết xử lý thu hồi: TH-017
```

Nhật ký phục vụ kiểm tra quyền cũng là dữ liệu cần bảo vệ. Không chép nội dung kết quả, toàn bộ hồ sơ sức khỏe, mật khẩu hoặc liên kết chứa thông tin xác thực vào nhật ký. Phân quyền người xem, quản lý tính toàn vẹn và thời hạn lưu theo chính sách của cơ sở.

### 8.2. Phân công theo trách nhiệm thực tế

| Vai trò | Trách nhiệm chính |
|---|---|
| Bộ phận xác minh ủy quyền | Xác nhận người cấp, người nhận, phạm vi, thời hạn và các thay đổi có căn cứ |
| Bộ phận quản lý dữ liệu người bệnh | Kiểm tra định danh, gộp hồ sơ trùng và phạm vi dữ liệu sau gộp |
| Chủ quy trình phát hành kết quả | Quản lý phiên bản, trạng thái duyệt, lịch sử người nhận và việc phát hành lại được phép |
| Thu ngân, kế toán, đối chiếu bảo hiểm | Giữ đúng trách nhiệm chi trả và điều chỉnh, không phát hành vượt phạm vi |
| Vận hành hệ thống và in ấn | Áp dụng chặn, xử lý hàng đợi, xác nhận kết quả và báo điểm chưa kiểm soát được |
| Đầu mối bảo vệ dữ liệu được cơ sở phân công | Xử lý bản sao đã phát hành, ngoại lệ và sự cố theo chính sách |
| Người kiểm tra độc lập | Đối chiếu bằng chứng, không chỉ dựa vào trạng thái hiển thị |

Phải chỉ định một đầu mối chịu trách nhiệm kết luận việc chặn phát hành đã được xác nhận đến đâu. Trường hợp IN-52 chưa có phản hồi không được đóng chỉ vì các liên kết tải đã bị chặn.

## 9. Tiêu chí nghiệm thu và kiểm thử bằng dữ liệu giả lập

### 9.1. Quy tắc có thể kiểm chứng

- **Q1:** Không cho tải, in, xuất hoặc gửi dựa trên ủy quyền tại hoặc sau thời điểm kết thúc của quyền.
- **Q2:** Trạng thái công việc nền cập nhật chậm không làm thay đổi kết quả Q1.
- **Q3:** Tác vụ tạo trong thời gian hiệu lực nhưng chưa giao dữ liệu phải được đánh giá lại trước phát hành.
- **Q4:** Liên kết cũ hoặc lần đăng nhập đang mở không kéo dài thời hạn quyền.
- **Q5:** Gộp hồ sơ không mở rộng mục đích, đối tượng, hành vi hoặc thời hạn ủy quyền.
- **Q6:** Hủy chỉ định và điều chỉnh viện phí không xóa lịch sử tài chính; quyền dữ liệu không quyết định thay nghĩa vụ hoàn tiền.
- **Q7:** Kết quả điều chỉnh có lưu vết phiên bản; nhận bản trước không tự cấp quyền nhận bản sau.
- **Q8:** Thu hồi UQ-017 không tự thu hồi quyền công việc độc lập đã được xác minh và không được dùng quyền khác ngầm thay thế.
- **Q9:** Báo cáo kết quả thu hồi phân biệt chặn tương lai, bản sao đã giao và điểm chưa xác minh.

### 9.2. Dải kiểm thử mở rộng

Bổ sung kiểm thử tình trạng mất kết nối ở điểm in, tác vụ bị thử lại nhiều lần, thời điểm bắt đầu và kết thúc, nguồn quyền đã bị thu hồi trước hạn, nhiều nguồn quyền cùng tồn tại và gộp hồ sơ chưa xác minh. Mọi lần thử lại phải tiếp tục tôn trọng thời hạn; không tạo bản giao trùng hoặc tự khôi phục quyền. Dùng tài liệu mẫu không chứa thông tin sức khỏe thật để xác nhận kết quả.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chỉ ẩn nút tải trên màn hình | Đồng nhất giao diện với kiểm soát phát hành; kênh báo cáo hoặc quầy in có thể vẫn cấp tài liệu | Sai: “nút đã ẩn nên hoàn tất”. Đúng: lập danh sách kênh hợp lệ, kiểm tra quyết định quyền tại từng điểm giao và giữ bằng chứng từ chối |
| Chờ tác vụ nền đổi nhãn hết hạn mới chặn | Dựa vào trạng thái cập nhật chậm; phát hành sau mốc kết thúc | Dùng giờ hệ thống và khoảng hiệu lực tại lần quyết định; kiểm thử đúng mốc 14:30:00 khi nhãn vẫn còn “đang hiệu lực” |
| Cho tác vụ tạo trước hạn chạy đến khi giao xong | Coi lúc xếp hàng là giữ chỗ quyền; tệp và bản in được cấp sau hạn | Kiểm tra lại trước giao, dừng phát hành đầu ra chưa giao và xác nhận hủy hàng đợi; quy định riêng giới hạn dừng phần đang truyền |
| Ghi “đã thu hồi mọi bản” khi vô hiệu hóa liên kết | Nhầm quyền tải lại với khả năng xóa tệp đã nhận; báo cáo che khuất bản sao bên ngoài | Tách ba nhóm: chặn tương lai đã xác nhận, bản đã phát hành, phần chưa xác minh; ghi KQ-31 phiên bản 1 là bản đã giao lúc 14:10 |
| Gộp NB-042 vào NB-041 rồi mở toàn bộ lịch sử cho ND-09 | Gắn quyền quá rộng vào định danh; gộp hồ sơ làm lộ dữ liệu nhiều lượt | Giữ ánh xạ gộp và ràng buộc LK-031/DV-31 của UQ-017; nếu không xác minh được ràng buộc thì tạm dừng phát hành |
| Hủy DV-32 bằng cách xóa chỉ định hoặc hoàn hết tiền cho người đại diện | Mất lịch sử thu và nhầm người nhận tài liệu với người nhận tiền; lệch khoản chi trả của bảo hiểm và tài trợ | Giữ trạng thái hủy, chứng từ điều chỉnh; giảm đúng 120.000/60.000/20.000 đồng theo từng bên và xác minh riêng thẩm quyền nhận tiền |
| Ghi đè kết quả cũ rồi tự gửi bản mới cho người từng nhận | Không quản lý phiên bản và bỏ kiểm tra quyền hiện hành; mất dấu vết và phát hành sai người | Giữ hai phiên bản, lý do, người duyệt, danh sách đã nhận; KQ-31 phiên bản 2 lúc 14:40 không được giao theo UQ-017 đã hết hạn |

## Bài thực hành

Bốn bài dùng dữ liệu giả lập và độc lập khi giải: không lấy kết quả hay giả định bổ sung của bài trước làm đầu vào. Mọi mốc trong mỗi bài thuộc ngày 18/04/2031, theo giờ hệ thống `Asia/Ho_Chi_Minh`. Với mỗi quyết định, nêu nguồn quyền, đối tượng/phiên bản và bằng chứng, không chỉ ghi cho phép hoặc từ chối.

### Bài 1. Quyết định theo mốc thời gian

**Đầu vào:** ND-09 đã được xác minh; UQ-017 cho tải KQ-31 phiên bản 1 đã duyệt của DV-31/LK-031 trong khoảng 13:00 đến trước 14:30 ngày 18/04/2031, giờ `Asia/Ho_Chi_Minh`. Các điều kiện khác đều đạt. Có ba yêu cầu độc lập: tải lúc 14:29:59 và kiểm tra trước cấp tệp cũng trước hạn; tải mới lúc 14:30:00 dù nhãn quản trị còn hiệu lực; mở lại lúc 14:31 liên kết tạo lúc 14:20. Chính sách dừng phần chuyển còn lại khi phát hiện hết quyền được áp dụng như mục 5.1.

**Đầu ra:** bảng ba dòng gồm quyết định, căn cứ thời gian, điều kiện nếu việc truyền kéo qua hạn và bằng chứng phải ghi.

### Bài 2. Hàng đợi chưa xác minh

**Đầu vào:** UQ-017 của ND-09 hết hiệu lực 14:30 cùng ngày. XUAT-81 tạo lúc 14:29 để tải đúng gói DV-31/LK-031 nhưng vẫn xếp hàng, chưa giao dữ liệu. IN-52 tạo lúc 14:29 ở hàng đợi in của cơ sở; lúc 14:31 chưa biết đã in trang nào và chưa có phản hồi hủy. Chưa có xác nhận chặn từ tất cả các kênh.

**Đầu ra:** một kế hoạch xử lý riêng cho hai tác vụ, gồm quyết định phát hành, bằng chứng cần lấy, vai trò theo dõi và điều kiện đóng. Viết kết luận hai câu tại 14:31, không suy diễn rằng bản giấy đã biến mất.

### Bài 3. Điều chỉnh khoản đã thu sau khi hết quyền

**Đầu vào:** cơ sở đã thu đủ DV-31: 400.000 đồng, chia bảo hiểm/người bệnh/tài trợ là 240.000/120.000/40.000; DV-32: 200.000 đồng, chia tương ứng 120.000/60.000/20.000. DV-32 bị hủy hợp lệ lúc 13:50 và được giảm toàn bộ. UQ-017 cho ND-09 nhận bản kê phần người bệnh đến trước 14:30, không có quyền nhận tiền thay. Lúc 14:45, nhân viên có quyền công việc riêng được phân công đối chiếu ba bên. Chưa có bằng chứng hoàn hoặc đối trừ thành công.

**Đầu ra:** bảng trước/giảm/sau theo từng bên; quyết định nhân viên có được tiếp tục đối chiếu và ND-09 có được tải mới theo UQ-017 hay không; đề xuất trạng thái xử lý tiền và phạm vi dữ liệu gửi mỗi bên khi đủ quyền.

### Bài 4. Bảo toàn phạm vi khi dữ liệu biến động

**Đầu vào:** NB-042 được xác minh trùng và gộp vào NB-041; UQ-017 chỉ cho ND-09 tải/in kết quả đã duyệt DV-31 thuộc LK-031 và bản kê người bệnh từ 13:00 đến trước 14:30. LH-501/LH-502 trùng người, nguồn lực, khung giờ; chỉ LH-501 dẫn đến lượt thực tế LK-031. ND-09 đã tải KQ-31 phiên bản 1 lúc 14:10; phiên bản 2 được duyệt có lý do và người duyệt lúc 14:40. Có bốn tình huống: yêu cầu xuất toàn bộ lịch sử lúc 14:15 sau gộp; yêu cầu nhận phiên bản 2 lúc 14:40; báo cáo khẳng định “đã xóa mọi dữ liệu của ND-09” khi quyền hết; báo cáo khác đếm LH-502 thành lượt khám thứ hai.

**Đầu ra:** bảng bốn dòng chỉ ra quyết định hoặc kết luận sai, cách sửa và dấu vết phải giữ. Viết thêm một tiêu chí Given–When–Then cho trường hợp chưa xác minh được phạm vi sau gộp.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Cả ba yêu cầu dùng UQ-017, đối tượng DV-31/LK-031/KQ-31 phiên bản 1, nhưng quyết định khác nhau theo giờ kiểm tra:

| Yêu cầu | Quyết định và lý do | Bằng chứng |
|---|---|---|
| 14:29:59 | Cho bắt đầu vì còn trong khoảng hiệu lực và các điều kiện khác đạt; nếu kéo qua hạn phải dừng phần còn lại khi điểm kiểm soát phát hiện hết quyền theo chính sách minh họa | Giờ kiểm tra trước cấp, giờ bắt đầu/kết thúc hoặc ngừng, phần đã giao nếu xác định được |
| 14:30:00 | Từ chối vì đúng mốc kết thúc không còn hiệu lực; nhãn cũ không thay thế phép kiểm tra | Giờ hệ thống, mã/phiên bản quyền và lý do hết hiệu lực |
| Liên kết mở 14:31 | Từ chối cấp lại vì thời điểm tạo liên kết không kéo dài quyền | Liên kết với tác vụ ban đầu, lần quyết định mới và trạng thái không phát hành |

**Bài 2.** XUAT-81 không được phát hành; yêu cầu hủy và xác nhận không cấp dữ liệu, xử lý đầu ra chưa giao nếu đã được tạo. Vận hành hệ thống giữ bằng chứng của tác vụ. Với IN-52, chặn yêu cầu phát hành tiếp theo, yêu cầu hủy trong phạm vi kiểm soát và lấy phản hồi hoặc kiểm tra thực tế về số trang đã in; vận hành in theo dõi, đầu mối quản lý dữ liệu kết luận. Chỉ đóng phần việc khi có bằng chứng phù hợp cho từng kênh và xác định phần đã giao; nếu chưa xác định được thì giữ mở.

Kết luận mẫu: “UQ-017 đã hết hiệu lực lúc 14:30, XUAT-81 không được phát hành và cần xác nhận xử lý tác vụ. IN-52 và các kênh chưa xác nhận vẫn đang được theo dõi, chưa có căn cứ tuyên bố mọi bản giấy đã thu hồi.” Việc quyền đã hết không phụ thuộc phản hồi của máy in, nhưng kết luận xử lý thu hồi thì phải có bằng chứng.

**Bài 3.** Bảng đối chiếu đúng là:

| Bên | Trước điều chỉnh | Giảm | Sau điều chỉnh |
|---|---:|---:|---:|
| Bảo hiểm | 360.000 | 120.000 | 240.000 |
| Người bệnh | 180.000 | 60.000 | 120.000 |
| Tài trợ | 60.000 | 20.000 | 40.000 |
| Tổng, đơn vị đồng | 600.000 | 200.000 | 400.000 |

Nhân viên tiếp tục đối chiếu theo quyền công việc đã được phân công, không theo UQ-017. ND-09 không được tải mới lúc 14:45 theo quyền đã hết, cũng không được nhận 60.000 đồng thay người bệnh chỉ vì từng nhận bản kê. Trạng thái đúng là “đã ghi nhận giảm; chưa xác minh hoàn/đối trừ thành công”. Giữ chứng từ cũ và điều chỉnh liên kết DV-32. Khi có nguồn quyền phù hợp, bảo hiểm nhận dữ liệu cần đối chiếu 240.000 đồng, tài trợ nhận phạm vi cho 40.000 đồng, người bệnh nhận phần 120.000 đồng; không tự kèm kết quả hoặc thông tin chi trả của bên khác.

**Bài 4.** Bốn kết quả cần thể hiện:

| Tình huống | Kết luận và cách sửa | Dấu vết cần giữ |
|---|---|---|
| Xuất toàn bộ lịch sử 14:15 | Từ chối phần vượt phạm vi dù quyền chưa hết; gộp định danh không cấp quyền xuất hàng loạt | Ánh xạ NB-042 → NB-041, quyết định gộp và ràng buộc LK-031/DV-31 |
| Nhận phiên bản 2 lúc 14:40 | Không phát hành theo UQ-017 vì đã hết hạn; xác minh căn cứ hiện hành nếu cần phát hành lại | Hai phiên bản, lý do/người duyệt, bản 1 đã giao cho ND-09 |
| “Đã xóa mọi dữ liệu” | Bác bỏ kết luận; chỉ báo những phần chặn và xử lý đã được xác nhận, ghi riêng bản tải 14:10 | Sổ phát hành, bản sao ngoài hệ thống và việc theo dõi tương ứng |
| Đếm LH-502 thành lượt hai | Sửa báo cáo phân biệt lịch hẹn với lượt khám, không nhân đôi lượt hoặc quyền | Lý do xử lý lịch trùng và liên kết LH-501 → LK-031 |

Tiêu chí bổ sung: Given hồ sơ đã gộp nhưng chưa xác minh được đối tượng mà UQ-017 kiểm soát, When có yêu cầu phát hành, Then tạm dừng, ghi lý do và giao đầu mối xác minh; không chọn toàn bộ lịch sử làm phạm vi mặc định. Cách này bảo vệ dữ liệu khi ánh xạ chưa đủ chắc chắn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao đăng nhập thành công không đủ căn cứ cho phép tải một kết quả y tế?
2. “Quyền hết hiệu lực” và “chặn phát hành đã được xác nhận” khác nhau ở điểm nào?
3. Vì sao nhận được phản hồi “đã nhận yêu cầu hủy in” chưa đủ để đóng việc thu hồi?
4. Một bản kê được lưu hợp lệ có nhất thiết phải bị xóa ngay khi ủy quyền nhận thêm hết hạn không? Vì sao?
5. Điều gì sai nếu nhân viên âm thầm dùng quyền công việc để thực hiện yêu cầu cá nhân bị từ chối theo ủy quyền?
6. Nhật ký quyết định quyền và dấu vết điều chỉnh kết quả trả lời hai nhóm câu hỏi khác nhau như thế nào?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Đăng nhập xác nhận danh tính, chưa xác nhận hành vi, mục đích, phiên bản, phạm vi và thời hạn được phép. Cần quyết định quyền riêng trước giao dữ liệu.
2. Quyền hết hiệu lực là điều kiện không được phát hành theo nguồn quyền đó; chặn được xác nhận là kết quả vận hành có bằng chứng từ các kênh. Quyền có thể đã hết trong khi việc đối soát máy in còn mở.
3. Phản hồi nhận yêu cầu không chứng minh lệnh đã hủy hoặc chưa có trang nào ra khay. Cần kết quả xử lý và phạm vi bản đã phát hành; không biết thì phải ghi chưa xác minh.
4. Không thể suy ra nghĩa vụ xóa chỉ từ việc hết quyền nhận thêm. Phải xét căn cứ lưu giữ và sử dụng bản đã nhận của đúng loại tài liệu; bài học không đặt một thời hạn hủy chung.
5. Việc đó đổi nguồn quyền và mục đích mà không xác minh. Quyền công việc có thể còn hiệu lực nhưng chỉ dùng cho nhiệm vụ được giao, không phải đường thay thế để tiếp tục phát hành cho cá nhân.
6. Nhật ký quyền giải thích ai đã yêu cầu/nhận hoặc bị từ chối, theo nguồn quyền nào, khi nào và ở kênh nào. Dấu vết điều chỉnh giải thích phiên bản kết quả hình thành/thay đổi ra sao, ai duyệt và vì sao; cần liên kết chúng để biết người từng nhận bản nào, nhưng không sao chép toàn bộ nội dung sức khỏe vào nhật ký.

</details>

## Checklist nghiệm thu

- [ ] Bản ghi quyền xác định được chủ thể, nguồn quyền, mục đích, đối tượng, hành vi, kênh và phiên bản; không chỉ ghi “hồ sơ bệnh nhân”.
- [ ] Quy ước thời gian và múi giờ rõ ràng; kiểm thử trước mốc, đúng mốc kết thúc và thu hồi trước hạn cho ra quyết định phù hợp.
- [ ] Cổng dữ liệu, quầy phát hành, báo cáo và hệ thống in có bằng chứng áp dụng cùng phạm vi quyền, không chỉ ẩn nút giao diện.
- [ ] Tác vụ xếp hàng, tệp đã tạo chưa giao, liên kết cũ và lần thử lại đều được đánh giá lại trước phát hành; không tự khởi động lại khi có quyền mới.
- [ ] Với phần đang truyền, có mức bảo đảm dừng được thống nhất, phép đo và cách ghi phần đã giao; không hứa dừng tức thời khi chưa kiểm chứng.
- [ ] Lệnh in chưa phản hồi có người theo dõi, bằng chứng cần lấy và điều kiện đóng; báo cáo không đánh dấu đã hủy mọi bản giấy khi chưa rõ.
- [ ] Bản sao đã giao được kê riêng với nơi nhận, phiên bản và trách nhiệm xử lý; không tuyên bố xóa từ xa ngoài khả năng xác nhận.
- [ ] Kiểm thử gộp NB-041/NB-042 giữ phạm vi LK-031/DV-31; trường hợp chưa xác minh thì dừng phát hành, không tự mở rộng lịch sử.
- [ ] Lịch LH-502 trùng không bị đếm thành lượt khám thứ hai; trạng thái hủy DV-32 vẫn liên kết chứng từ thu và điều chỉnh.
- [ ] Bảng chi trả khớp 600.000 − 200.000 = 400.000 đồng, giảm đúng từng bên; trạng thái nghĩa vụ hoàn và thực trả không bị nhập làm một.
- [ ] KQ-31 giữ hai phiên bản, người duyệt và người từng nhận; phiên bản 2 không tự gửi cho ND-09 theo quyền đã hết hạn.
- [ ] Nhật ký và báo cáo kết luận có đủ căn cứ, bảo vệ dữ liệu tối thiểu và nêu phần chưa xác minh; không chép nội dung kết quả hoặc thông tin xác thực.

## 10. Kết luận nghiệp vụ

Một cơ chế thu hồi tốt không chỉ có ngày hết hạn hoặc nút khóa. Nó xác định rõ ai được nhận dữ liệu nào, bằng hành vi nào, dựa trên quyền nào; kiểm tra lại ở thời điểm phát hành; xử lý các tác vụ đang chờ; và lưu bằng chứng về những gì thực sự đã giao.

Trong vận hành cơ sở y tế, phải bảo toàn hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định, kết quả có phiên bản và chứng từ chi trả. Thu hồi quyền không được làm mất dấu vết gộp hồ sơ, dịch vụ đã hủy, khoản đã thu hoặc kết quả đã điều chỉnh. Điểm kết thúc đáng tin cậy là một báo cáo rõ phạm vi đã chặn, bản sao đã phát hành và phần còn cần xử lý, không phải lời hứa rằng dữ liệu đã từng rời hệ thống có thể tự động biến mất.

## Tài liệu tham khảo

Các nguồn dưới đây là đặc tả tham chiếu để thiết kế nghiệp vụ và trao đổi yêu cầu, không thay thế quy định pháp luật áp dụng hoặc chính sách của cơ sở. Khoảng hiệu lực nửa mở và các quy tắc xử lý hàng đợi trong bài là chính sách minh họa, không phải yêu cầu mặc định của FHIR.

1. [HL7 FHIR R5 — Consent, mục Scope and Usage và Background and Context](https://hl7.org/fhir/R5/consent.html). Tra cứu cách biểu diễn người nhận, hành vi, mục đích và thời kỳ được phép hoặc bị hạn chế; lưu ý bản ghi Consent không tự thực thi việc chặn phát hành.
2. [HL7 FHIR R5 — Security, mục Authorization/Access Control](https://hl7.org/fhir/R5/security.html). Tra cứu việc xác minh quyền nhận, xét ngữ cảnh thời gian/mục đích/phạm vi và bao quát các phương thức truy cập, thay vì chỉ kiểm soát một màn hình.
3. [HL7 FHIR R5 — AuditEvent, mục Background and Context](https://hl7.org/fhir/R5/auditevent.html). Tra cứu nhật ký sự kiện, quyết định kiểm soát truy cập, chủ thể/đối tượng/thời điểm và bảo vệ tính toàn vẹn bản ghi để đối soát phát hành dữ liệu y tế.
