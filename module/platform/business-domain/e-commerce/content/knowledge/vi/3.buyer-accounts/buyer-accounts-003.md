# Liên kết đơn mua trước đó khi khách tạo tài khoản

> Trọng tâm là đưa đúng giao dịch khách đã mua vào đúng tài khoản mà không thay đổi cam kết gốc về hàng, tiền và hậu mãi. Nguyên tắc cốt lõi: tạo tài khoản không chứng minh quyền sở hữu mọi đơn có cùng email, và liên kết lịch sử không phải một lần đặt hàng, thanh toán hay cấp ưu đãi mới.

## Mục tiêu học tập

- Phân biệt liên kết quyền truy cập lịch sử đơn với thay đổi người mua, người nhận hàng và thông tin liên hệ của giao dịch.
- Xác định bằng chứng, phạm vi quyền và các điều kiện cần kiểm tra trước khi gắn một đơn mua vãng lai vào tài khoản.
- Đặc tả kết quả khi liên kết bị gửi lại, hai tài khoản cùng yêu cầu nhận một đơn hoặc trạng thái hàng và tiền thay đổi trong lúc xác minh.
- Tính quyền trả và tiền hoàn của từng dòng sau liên kết theo bản chốt gốc, không theo giá, giỏ hay ưu đãi hiện tại của tài khoản.
- Viết tiêu chí nghiệm thu bảo toàn một đơn, một lần giữ hàng và một nghĩa vụ tiền khi khách chuyển từ vãng lai sang có tài khoản.

## 1. Liên kết lịch sử là bổ sung quan hệ, không tạo lại giao dịch

Khách có thể mua vãng lai, nhận xác nhận đặt hàng rồi mới tạo tài khoản. Mong muốn thông thường của họ là xem lại tiến độ, tải chứng từ phù hợp, tiếp tục yêu cầu trả hàng hoặc nhận hỗ trợ tại một nơi. Đó không phải yêu cầu mua lại những hàng đã mua.

Một đặc tả chỉ viết “sau đăng ký, lấy các đơn có email trùng đưa vào tài khoản” đã bỏ qua ít nhất ba quyết định nghiệp vụ: người đang đăng ký có quyền đối với đơn nào, việc đưa vào tài khoản cấp những quyền gì, và dữ liệu lịch sử nào tuyệt đối không được thay đổi. BA cần làm rõ những quyết định này trước khi chọn cách hiển thị lịch sử.

Trong bài học, **liên kết đơn** là tạo một quan hệ đã được xác minh giữa mã tài khoản và mã đơn đã tồn tại, với phạm vi quyền cụ thể. Không thay mã đơn, không tạo dòng đơn mới, không biến đơn vãng lai thành giao dịch mới chỉ vì giờ đã có hồ sơ đăng nhập.

| Thao tác | Ý nghĩa | Không được tự suy ra |
|---|---|---|
| Tạo tài khoản | Hình thành hồ sơ để khách đăng nhập và sử dụng chức năng theo chính sách | Tài khoản được quyền xem mọi đơn trùng thông tin liên hệ |
| Xác minh thông tin liên hệ của tài khoản | Xác nhận khả năng sử dụng kênh liên hệ trong phạm vi cơ chế đã chọn | Người xác minh là người mua của mọi giao dịch quá khứ có kênh đó |
| Liên kết đơn O với tài khoản A | A được quyền truy cập O theo quan hệ và phạm vi được duyệt | O được tạo lại, được đổi giá hoặc được nhận ưu đãi mới |
| Sửa địa chỉ trong hồ sơ | Thay thông tin mặc định cho những lần sử dụng tiếp theo | Tự đổi địa chỉ của kiện hàng đang giao |
| Gộp hai tài khoản | Xử lý quan hệ giữa hai hồ sơ theo quy trình riêng | Tự chuyển mọi đơn hoặc cấp quyền cho tài khoản còn lại chỉ vì tên giống nhau |
| Mua lại từ lịch sử | Khách bắt đầu một giỏ hoặc yêu cầu mua mới, phải xác nhận điều kiện hiện tại | Giữ nguyên tồn, giá và quyền ưu đãi của đơn cũ |

Quy tắc đầu tiên cần chốt là **đơn nào thuộc phạm vi được liên kết**. Có hệ thống cho phép lịch sử đơn đã hoàn tất; có hệ thống cho cả đơn đang chờ trả tiền hoặc đang hậu mãi. Dù chọn phạm vi nào, liên kết chỉ bổ sung cách truy cập. Việc xử lý tiếp từng đơn vẫn tuân theo trạng thái nghiệp vụ hiện có.

## 2. Tách các chủ thể và dấu thông tin trong đơn

### 2.1. Một email hoặc một tên không đại diện cho mọi vai trò

Người mua có thể đặt quà cho người khác, dùng email gia đình để nhận thông báo hoặc nhờ một người thanh toán. Người nhận hàng, chủ tài khoản đang đăng nhập và người đã trả tiền không mặc nhiên là cùng người. Bản phân tích cần ghi rõ vai trò nào được xác nhận bởi bằng chứng nào.

| Đối tượng | Câu hỏi cần trả lời | Sai lầm khi gộp chung |
|---|---|---|
| Người giao dịch mua | Ai chấp nhận điều kiện mua của đơn? | Gán người nhận quà thành người được quản lý mọi quyền của đơn |
| Người nhận hàng | Ai được nhận phần hàng tại địa chỉ đã chốt? | Dùng thông tin trên nhãn giao làm căn cứ duy nhất để cấp toàn bộ lịch sử |
| Thông tin liên hệ của đơn | Kênh nào đã được dùng cho giao dịch này? | Đổi hồ sơ hiện tại rồi coi lịch sử cũng thay theo |
| Tài khoản | Hồ sơ nào đang xin quyền truy cập đơn? | Dùng email thay cho mã tài khoản ổn định của quan hệ |
| Giao dịch tiền | Khoản thu hoặc hoàn nào gắn với đơn? | Đổi tài khoản xem đơn rồi đổi luôn nơi nhận hoàn |
| Quan hệ liên kết | Ai có quyền gì, được thiết lập khi nào, theo cơ sở nào? | Không phân biệt xem lịch sử với thực hiện tác vụ hậu mãi |

Ví dụ, con gái đặt đơn cho mẹ và ghi số điện thoại của mẹ để giao hàng. Mẹ tạo tài khoản bằng số đó không đủ để hệ thống tự đưa toàn bộ chứng từ thanh toán, địa chỉ thanh toán hoặc các đơn khác của con gái vào tài khoản mẹ. Nếu cửa hàng muốn hỗ trợ người nhận quà xem tiến độ một phần, cần đặc tả **quyền riêng có giới hạn**; không gọi đó là chuyển quyền sở hữu đầy đủ của giao dịch.

### 2.2. Giữ dấu giao dịch gốc và quan hệ hiện tại ở hai lớp khác nhau

Sau liên kết, lịch sử phải còn giải thích được vì sao đơn đã được chấp nhận. Những dữ kiện như chào bán, biến thể, lượng đặt, giá chốt, ưu đãi phân bổ, địa chỉ giao đã xác nhận và bằng chứng thu tiền không được thay bằng giá trị đang có trong hồ sơ tài khoản.

Bộ dữ liệu nghiệp vụ tối thiểu có thể được mô tả như sau; đây là mô hình bàn giao, không phải schema bắt buộc:

| Nhóm dữ liệu | Dữ kiện cần giữ | Khi tài khoản được tạo |
|---|---|---|
| Định danh giao dịch | Mã đơn, mã yêu cầu đặt gốc, mã từng dòng | Giữ nguyên |
| Cam kết tại lúc mua | Hàng, đơn vị bán, giá, giảm giá, phí, điều kiện đã chấp nhận | Giữ nguyên bản chốt; điều chỉnh sau mua có sự kiện riêng |
| Người và liên hệ tại lúc mua | Vai trò và kênh đã ghi nhận trong phạm vi cần thiết | Không ghi đè âm thầm bằng hồ sơ mới |
| Tiền và đáp ứng | Mã thu/hoàn, lượng giữ, lượng giao, lượng trả, tác vụ còn mở | Tiếp tục trên cùng hồ sơ nghiệp vụ |
| Quan hệ tài khoản–đơn | Mã tài khoản, mã đơn, trạng thái liên kết, quyền được cấp | Bổ sung sau khi đủ điều kiện |
| Dấu kiểm chứng | Loại bằng chứng, kết quả, thời điểm, chủ thể xử lý, lý do từ chối hoặc thay đổi | Lưu đủ để giải thích quyết định, không thu thập dư bí mật xác minh |

Liên kết không đòi hỏi lưu nguyên mã xác minh hoặc thông tin nhạy cảm trong lịch sử hiển thị. Cần truy vết **quyết định đã được xác minh**, không biến nhật ký liên kết thành nơi lộ thông tin bảo mật.

## 3. Đặc tả điều kiện nhận đơn vào tài khoản

### 3.1. Tìm ứng viên khác với cấp quyền

Thông tin liên hệ trùng có thể giúp tìm các **ứng viên** cần kiểm tra. Tìm thấy ứng viên chưa phải quyết định cấp quyền. Trước xác minh, không hiển thị toàn bộ tên hàng, địa chỉ, số tiền hoặc thông tin người nhận chỉ để khách chọn “đây là đơn của tôi”. Chính màn hình lựa chọn đó có thể làm lộ lịch sử người khác.

Một luồng phù hợp nên phân biệt:

1. Khách yêu cầu liên kết một giao dịch hoặc một phạm vi lịch sử được hệ thống hỗ trợ.
2. Hệ thống kiểm tra hồ sơ tài khoản có đủ điều kiện dùng chức năng hay chưa.
3. Hệ thống yêu cầu bằng chứng thích hợp cho giao dịch, theo chính sách đã thống nhất.
4. Chỉ khi bằng chứng và quyền phù hợp mới tạo quan hệ và hiển thị dữ liệu theo phạm vi được cấp.

Nếu bằng chứng chỉ áp dụng cho O-301, không dùng nó để nhận thêm O-302 dù hai đơn dùng cùng email. “Liên kết toàn bộ lịch sử” là phạm vi rộng hơn, phải có điều kiện được đặc tả riêng; không được lẩn trong một lần xác nhận đơn lẻ.

### 3.2. Bằng chứng phải trả lời đúng câu hỏi nghiệp vụ

Bài học không quy định một cơ chế xác thực kỹ thuật duy nhất. Nhóm sản phẩm và an toàn cần chọn bằng chứng phù hợp rủi ro. BA phải nêu kết quả cần chứng minh, giới hạn sử dụng và tình huống không đủ bằng chứng.

| Dữ kiện hoặc bằng chứng | Có ích cho việc gì? | Giới hạn cần ghi |
|---|---|---|
| Mã đơn do khách nhập | Xác định giao dịch khách muốn xử lý | Biết mã đơn không tự chứng minh quyền quản lý đơn |
| Tên, số điện thoại hoặc email trùng | Hỗ trợ nhận diện ứng viên | Có thể dùng chung, bị nhập sai hoặc đã thay chủ; không tự cấp quyền |
| Tài khoản đã xác minh kênh liên hệ | Xác định kênh liên hệ hiện tại của tài khoản | Không tự chứng minh quyền với mọi đơn cũ |
| Bằng chứng xác nhận gắn riêng với giao dịch | Xác minh trong phạm vi giao dịch được thiết kế | Phải kiểm tra còn hiệu lực, chưa bị thu hồi và đúng phạm vi; không dùng cho đơn khác |
| Xử lý hỗ trợ khi mất kênh cũ | Giải quyết trường hợp không đi được luồng tự phục vụ | Có quyền xử lý, căn cứ, giới hạn dữ liệu và dấu xét duyệt; không dùng “tên giống” thay chứng cứ |

Thông báo kết quả khi chưa được cấp quyền cần đủ để khách tiếp tục nhưng không tiết lộ dữ liệu của đơn không thuộc họ. Ví dụ: “Chưa đủ căn cứ để liên kết yêu cầu này. Hãy dùng cách xác minh được hỗ trợ hoặc liên hệ bộ phận hỗ trợ.” Không cần cho biết tài khoản cụ thể nào đang quản lý đơn trong thông báo công khai.

### 3.3. Chọn phạm vi quyền ngay khi thiết kế liên kết

Cần trả lời riêng cho từng tác vụ: xem chi tiết, theo dõi giao, đề nghị hủy, yêu cầu trả, theo dõi hoàn, thay thông tin liên hệ hay sửa nơi nhận. Quyền xem lịch sử không làm mất các điều kiện nghiệp vụ của tác vụ tiếp theo.

Ví dụ, tài khoản vừa được nhận liên kết có thể xem một dòng đã giao và gửi yêu cầu trả theo chính sách. Tuy nhiên, yêu cầu đó vẫn phải được kiểm tra thời hạn, lượng được phép trả, lịch sử đang xử lý và thẩm quyền. Liên kết không tự duyệt trả, không hoàn ngay và không cho khách thay khoản hoàn về một phương tiện mới chỉ vì họ vừa thêm phương tiện vào hồ sơ.

## 4. Thiết kế luồng và trạng thái liên kết có thể phục hồi

### 4.1. Trạng thái quan hệ không thay trạng thái đơn

Nên mô tả các kết quả đủ rõ như: chưa yêu cầu, đang xác minh, đã liên kết, bị từ chối, có xung đột cần xử lý hoặc bị thu hồi theo quy trình. Các nhãn này thuộc **quan hệ tài khoản–đơn**, không phải trạng thái thanh toán hoặc giao hàng.

Đơn O-301 có thể đồng thời “đã thu tiền”, “giao một phần”, “đang chờ xác minh liên kết”. Khi liên kết thành công, chỉ chiều thứ ba thay đổi. Nếu màn hình lịch sử chưa cập nhật, không được sửa trạng thái đơn để buộc nó xuất hiện.

```mermaid
flowchart TD
    A["Khách tạo hoặc đăng nhập tài khoản"] --> B["Yêu cầu nhận một đơn đã mua"]
    B --> C["Kiểm tra điều kiện và phạm vi tài khoản"]
    C --> D["Xác minh bằng chứng cho đúng đơn"]
    D --> E{"Bằng chứng đủ và còn hiệu lực?"}
    E -->|Không| F["Không cấp quyền và hướng dẫn bước phù hợp"]
    E -->|Có| G["Kiểm tra quan hệ hiện tại của đơn"]
    G --> H{"Đã thuộc đúng tài khoản này?"}
    H -->|Có| I["Trả lại quan hệ và kết quả hiện có"]
    H -->|Chưa| J{"Có quan hệ xung đột?"}
    J -->|Có| K["Giữ nguyên quyền hiện có và mở xử lý xung đột"]
    J -->|Không| L["Ghi quan hệ đã xác minh và quyền được cấp"]
    L --> M["Hiển thị trạng thái hiện tại từ hồ sơ đơn gốc"]
    I --> M
```

### 4.2. Gửi lại yêu cầu phải nối về cùng kết quả

Mất phản hồi sau liên kết có hai khả năng: chưa ghi quan hệ, hoặc đã ghi nhưng khách chưa thấy. Đặc tả cần cho phép tra kết quả hoặc tiếp tục cùng yêu cầu, thay vì gọi lại luồng tạo đơn.

- Cùng tài khoản, cùng đơn và cùng phạm vi đã liên kết: trả về quan hệ hiện có; không thêm một bản đơn vào lịch sử lần thứ hai.
- Cùng mã yêu cầu liên kết nhưng đổi sang đơn khác hoặc tài khoản khác: phát hiện xung đột nội dung, không âm thầm áp kết quả cũ cho mục tiêu mới.
- Khách gửi một yêu cầu mới cho quan hệ đã tồn tại: vẫn không tạo quan hệ trùng hoặc tác động tiền/hàng.
- Hai yêu cầu hợp lệ chạy đồng thời: kiểm tra và chốt quan hệ như một quyết định nhất quán, không để hai kết quả mâu thuẫn cùng được công nhận.

Chính sách trong bài là mỗi đơn có **một tài khoản quản lý chính**. Nếu sản phẩm hỗ trợ chia sẻ quyền theo vai trò, phải mô tả một quan hệ ủy quyền riêng, không tạo hai “chủ sở hữu chính” do chạy đua. Khi hai tài khoản cùng đưa bằng chứng cho một đơn, không dùng “ai bấm sau thì được” để chuyển quyền.

### 4.3. Việc đang diễn ra không chờ màn hình liên kết

Kho có thể tiếp tục giao hàng, cổng thanh toán có thể trả kết quả hoặc nhân viên có thể duyệt trả trong khi liên kết đang xác minh. Sau liên kết, tài khoản phải đọc trạng thái hiện tại của đúng đơn, không đưa bản chụp cũ lúc bắt đầu xác minh thành nguồn chuẩn mới.

Nếu tại lúc mở yêu cầu đơn chưa thu nhưng trước lúc liên kết xong khoản thu đã được xác nhận, trang tài khoản phải thể hiện kết quả đã thu có bằng chứng. Không yêu cầu khách thanh toán lần nữa do quá trình liên kết còn giữ nhãn “chờ thanh toán”. Ngược lại, nếu tiền vẫn chưa rõ, tài khoản nhìn thấy việc đang xác minh chứ không được coi tạo tài khoản là xác nhận thành công tiền.

## 5. Bảo toàn giá, ưu đãi, giữ hàng và quyền hoàn

### 5.1. Giá đã chốt không đổi theo hạng tài khoản mới

Một khách mua vãng lai giá thường rồi tạo tài khoản hạng thành viên không tự được tính lại đơn cũ theo giá thành viên. Nếu doanh nghiệp có chính sách bù chênh lệch hoặc cộng quyền lợi sau mua, đó là một nghiệp vụ điều chỉnh độc lập với điều kiện, số tiền, người duyệt và lịch sử riêng.

Tương tự, liên kết không mặc nhiên dùng mã chào mừng cho đơn đã trả tiền. Phải phân biệt “được tạo tài khoản”, “đủ điều kiện hưởng ưu đãi”, “đã giữ lượt ưu đãi” và “đã tiêu thụ lượt”. Nếu cùng người được đổi trạng thái từ khách vãng lai sang tài khoản mà lượt đã dùng bị bỏ quên, hệ thống có thể cấp lợi ích lặp. Quy tắc xác định đủ điều kiện phải được xác nhận trước, không tự suy từ email hoặc từ việc tìm thấy đơn cũ.

### 5.2. Liên kết không giữ thêm chiếc cuối và không gia hạn giữ cũ

Giả định đơn đang giữ một sản phẩm cuối đến 10:15. Khách bắt đầu liên kết lúc 10:14, hoàn tất lúc 10:16. Sự kiện liên kết không tự kéo thời hạn giữ sang 10:30. Phải đọc kết quả xử lý hết hạn thực tế của đơn. Nếu hàng đã được giải phóng và người khác giữ hợp lệ, tài khoản mới không có quyền lấy lại hàng chỉ vì đơn cũ đã xuất hiện trong lịch sử.

Đối với đơn đã giao, liên kết không đi lại qua bước giữ hàng. Tổng lượng giữ chỉ thay đổi theo nghiệp vụ nguồn hàng, không theo số lần khách đăng nhập hay số thiết bị hiển thị đơn.

### 5.3. Hoàn một phần nối về dòng và giao dịch tiền gốc

Sau liên kết, số được hoàn vẫn dựa trên giá thực trả của phần hàng đủ điều kiện, các thành phần phí được hoàn theo chính sách, lượng và tiền đã hoàn hoặc đang dành cho yêu cầu hợp lệ khác. Không lấy giỏ hiện tại của tài khoản hay giá niêm yết hiện tại để tính.

Có thể biểu diễn ở mức nghiệp vụ:

**Lượng còn có thể yêu cầu trả = lượng thuộc phạm vi được trả − lượng đã giải quyết − lượng đang được dành cho các yêu cầu chưa kết thúc.**

Cách xác định từng lượng phải được chốt theo quy trình thực tế, không trừ hai lần phần đã được chuyển từ đang xử lý sang hoàn tất. Mục đích là tránh cho khách vừa yêu cầu qua trang vãng lai vừa yêu cầu qua tài khoản để nhận hai khoản hoàn cho cùng một chiếc.

Liên kết cũng không chuyển nơi hoàn từ khoản thu gốc sang tài khoản thanh toán mới thêm vào hồ sơ. Nếu có nhu cầu đổi cách hoàn, phải đi theo luồng xử lý tiền được cho phép; không gắn nó như hiệu ứng phụ của việc nhận lịch sử.

## 6. Ví dụ hoàn chỉnh: từ đơn vãng lai đến tài khoản và hoàn một phần

### 6.1. Dữ kiện và chính sách giả định

Cửa hàng Mây cho khách mua vãng lai và nhận đơn vào tài khoản sau khi xác minh. Các mã và số tiền sau chỉ phục vụ học tập, không mô tả quy định bắt buộc cho mọi cửa hàng.

- Đơn O-301 có người mua là khách Linh, người nhận hàng là một người thân. Email nhận thông tin đơn do Linh cung cấp không được dùng làm bằng chứng duy nhất để liên kết.
- Mỗi đơn có một tài khoản quản lý chính. Luồng tự phục vụ phải xác minh tài khoản đủ điều kiện và bằng chứng còn hiệu lực cho riêng đơn, sau đó khách xác nhận phạm vi liên kết.
- Liên kết cho phép xem, theo dõi và đề nghị tác vụ theo quyền; không tự duyệt trả hoặc đổi địa chỉ giao.
- Giảm 10% từng dòng, đã chốt khi đặt. Không có mức tối thiểu phải tính lại khi trả bớt; phí giao không được hoàn trong nhánh trả một cốc sau giao.
- Đơn đã thu đủ qua giao dịch P-301, hàng được giao đầy đủ trước khi yêu cầu trả bên dưới được chấp nhận. Không có khoản tiền khác, thuế hoặc phí bổ sung trong ví dụ.

| Dòng | Hàng | Số lượng | Đơn giá | Trước giảm | Giảm đã chốt | Tiền hàng thực trả |
|---|---|---:|---:|---:|---:|---:|
| L1 | Cốc xanh, đúng biến thể đã mua | 2 | 250.000 | 500.000 | 50.000 | 450.000 |
| L2 | Bình giữ nhiệt | 1 | 400.000 | 400.000 | 40.000 | 360.000 |
| **Tổng** | | **3** | | **900.000** | **90.000** | **810.000** |

Phí giao là **30.000 đồng**, tổng thu P-301 là **840.000 đồng**. Tiền hàng thực trả mỗi cốc bằng `450.000 / 2 = 225.000 đồng`. Các cốc có cùng điều kiện, nên phép chia này không tạo chênh lệch làm tròn.

### 6.2. Nhật ký đầu-cuối và đầu ra cần giữ

| Mốc | Sự kiện | Quan hệ và quyền | Hàng, tiền và kết quả khách được thấy |
|---|---|---|---|
| E1 | Linh mua vãng lai theo yêu cầu R-301 | Chưa có tài khoản liên kết | Một đơn O-301, ba đơn vị hàng, tổng phải trả 840.000 |
| E2 | Có xác nhận thu P-301 và giao đủ | Vẫn có thể quản lý qua cách truy cập vãng lai được phép | Đã thu 840.000; L1 giao 2, L2 giao 1; không còn giữ hàng để tạo lại |
| E3 | Linh tạo tài khoản A-17 và xin nhận O-301 | Yêu cầu C-301 đang xác minh | Chưa hiển thị dữ liệu đơn vượt quyền; không tạo khoản thu hoặc giữ mới |
| E4 | Tài khoản và bằng chứng riêng O-301 đạt điều kiện | Chờ quyết định liên kết nhất quán | Cam kết và trạng thái gốc của O-301 vẫn giữ nguyên |
| E5 | Ghi thành công quan hệ O-301 → A-17 | Một tài khoản quản lý chính, phạm vi đã duyệt | A-17 xem đúng O-301, dữ liệu hiện tại lấy từ đơn gốc |
| E6 | Linh gửi lại C-301 vì mất phản hồi | Trả lại quan hệ hiện có | Vẫn một O-301 trong lịch sử; không liên kết thêm các đơn khác cùng email |
| E7 | Linh yêu cầu trả 1 cốc bằng T-301, được chấp nhận theo chính sách | Quyền gửi yêu cầu được kiểm tra trên quan hệ hiện tại | L1 dành 1 cốc cho T-301; L2 không đổi; nghĩa vụ hoàn 225.000 |
| E8 | Yêu cầu hoàn F-301 đã gửi, chưa có kết quả cuối | Tài khoản theo dõi đúng T-301 | Hiện “đang hoàn 225.000”, không nói tiền đã về |
| E9 | Linh mở lại cách tra cứu vãng lai và gửi lại T-301 | Cùng yêu cầu, không tạo một tác vụ trả mới | Không dành thêm 1 cốc, không phát sinh F-302 cho cùng nghĩa vụ |
| E10 | Xác nhận hoàn F-301 thành công | Quan hệ tài khoản không đổi | Đã hoàn 225.000 một lần; thu ròng sau hoàn 615.000 |

Bảng đối soát sau E10:

| Phạm vi | Đã giao | Đã chấp nhận trả | Hàng khách giữ trong nhánh này | Tiền còn lại sau hoàn |
|---|---:|---:|---:|---:|
| L1: cốc | 2 | 1 | 1 | 225.000 |
| L2: bình | 1 | 0 | 1 | 360.000 |
| Phí giao | Không áp dụng | Không hoàn theo giả định | Không áp dụng | 30.000 |
| **Tổng** | **3 đơn vị** | **1 đơn vị** | **2 đơn vị** | **615.000** |

Kiểm tra độc lập: `840.000 − 225.000 = 615.000 = 225.000 + 360.000 + 30.000`. Đây là đối soát tiền của giao dịch sau hoàn, không phải phép xác định doanh thu kế toán. Một cốc đã trả cũng không được tự coi là cốc sẵn bán; điều kiện kiểm nhận hàng trả thuộc luồng kho riêng.

### 6.3. Bộ quy tắc bàn giao từ ví dụ

1. **BR-01 — Giữ giao dịch duy nhất:** liên kết C-301 chỉ tạo quan hệ tới O-301. Không tạo đơn theo mã A-17, không sao chép các dòng thành một giao dịch mới.
2. **BR-02 — Xác minh đúng phạm vi:** bằng chứng của O-301 không nhận toàn bộ lịch sử cùng email. Trước khi được cấp quyền, kết quả tra cứu không tiết lộ chi tiết vượt phạm vi.
3. **BR-03 — Giữ dấu giá và lượng:** giá, giảm, lượng đặt và lượng đã giao vẫn theo O-301. Thay email hoặc hạng thành viên A-17 không sửa bảng tiền gốc.
4. **BR-04 — Chốt quan hệ không mâu thuẫn:** nếu đã liên kết A-17 thì lần gửi lại trả cùng kết quả. Nếu đang thuộc tài khoản khác, không tự chuyển quyền; mở xử lý xung đột thích hợp.
5. **BR-05 — Hậu mãi dùng cùng hồ sơ:** yêu cầu qua tài khoản và cách truy cập vãng lai phải nối về cùng dòng, phần lượng và lịch sử tiền; cùng T-301 không tạo thêm tác động.
6. **BR-06 — Tách thông báo khỏi kết quả tiền:** gửi yêu cầu hoàn không phải hoàn thành. Chỉ ghi đã hoàn khi có kết quả phù hợp của F-301.

### 6.4. Vì sao chọn các quyết định này?

- **Quan hệ riêng thay vì sửa người mua trong đơn:** giữ được bằng chứng giao dịch đã xảy ra khi khách chưa có tài khoản; hỗ trợ truy vết vì sao A-17 có quyền mà không viết lại lịch sử.
- **Chứng minh riêng cho đơn:** tránh việc người nhận quà hoặc người dùng lại kênh liên hệ được xem toàn bộ lịch sử không thuộc họ.
- **Một nguồn lượng và tiền:** ngăn hai lối truy cập khách hàng trở thành hai hệ thống trả hàng. Kiểm soát số còn được trả và tiền còn được hoàn trên cùng hồ sơ.
- **Giữ giá đã phân bổ:** giải thích được 225.000 đồng cho một cốc, thay vì 250.000 theo niêm yết hoặc một tỷ lệ của toàn đơn gồm phí giao.

### 6.5. Những nhánh ngoại lệ không cộng dồn với luồng thành công

| Nhánh độc lập | Quyết định cần đặc tả | Điều không được làm |
|---|---|---|
| Người thân tạo tài khoản dùng thông tin nhận hàng của O-301 | Chưa đủ căn cứ quản lý toàn bộ đơn; nếu hỗ trợ quyền người nhận thì xét phạm vi riêng | Tự chuyển O-301 khỏi A-17 vì số điện thoại trùng |
| Linh không còn cách sử dụng kênh cũ | Chuyển sang quy trình hỗ trợ có căn cứ, không cấp quyền trong khi chưa đủ bằng chứng | Tự sửa email đơn cũ cho trùng tài khoản rồi coi đã xác minh |
| Liên kết hoàn tất khi khoản hoàn T-301 đã được tạo qua lối vãng lai | Hiển thị và tiếp tục T-301/F-301 đang có | Cấp thêm một lượt trả mới cho cùng cốc |
| Đơn khác chỉ còn giữ chiếc cuối, hết hạn trước khi liên kết xong | Đọc kết quả hết hạn và khả năng đáp ứng hiện tại của đơn đó | Gia hạn hoặc lấy chiếc đã được giữ hợp lệ cho khách khác |
| Khách được cấp mã thành viên mới sau liên kết | Áp dụng điều kiện mã cho giao dịch đủ điều kiện theo chính sách | Tính lại O-301 rồi tự sinh thêm khoản hoàn giảm giá |

## 7. Các tình huống ranh giới cần chốt trước khi triển khai

**Đổi email sau liên kết.** Quyền của A-17 cần dựa vào quan hệ đã được xác lập và trạng thái an toàn của tài khoản, không dựa vào việc email hiện tại còn trùng email đơn. Khi kênh liên hệ thay đổi, các yêu cầu xác minh hoặc hạn chế quyền phải có quy trình; không truy vấn lại rồi cho một tài khoản khác nhận đơn chỉ vì đang dùng email cũ.

**Tài khoản bị khóa hoặc quan hệ bị thu hồi.** Có thể hạn chế truy cập theo quyết định hợp lệ, nhưng nghĩa vụ giao, hoàn hoặc giải quyết khiếu nại vẫn tồn tại. Phải còn đầu mối được phép tiếp tục công việc. Thu hồi liên kết không xóa giao dịch và không hoàn tác tự động các khoản đã thu.

**Đơn thuộc phạm vi nhạy cảm hoặc có nhiều bên.** Không suy từ một quan hệ người mua rằng tài khoản được xem toàn bộ thông tin mọi nhà bán hoặc người nhận ngoài phần cần thiết. Đối với đơn tổ chức, mua hộ hoặc quà tặng, cần đặc tả quyền phù hợp thay vì ép về một mẫu cá nhân duy nhất.

**Lịch sử hiển thị cập nhật chậm.** Có thể trả kết quả “đã liên kết, đang cập nhật danh sách” nếu quan hệ đã ghi thành công nhưng danh sách đọc chưa phản ánh ngay. Không cho khách chạy lại đặt hàng để làm đơn xuất hiện. Khi đọc chi tiết, vẫn kiểm tra quyền hiện tại.

**Yêu cầu liên kết nhiều đơn.** Mỗi đơn cần kết quả riêng theo phạm vi được phép: thành công, đã có, cần xác minh thêm hoặc xung đột. Không báo “đã nhận toàn bộ lịch sử” khi chỉ một phần đạt điều kiện; cũng không làm mất các liên kết đã hợp lệ vì một ứng viên bị từ chối.

## 8. Tiêu chí nghiệm thu theo hành vi quan sát được

### AC1 — Email trùng chỉ tạo ứng viên, không tự cấp quyền

**Given** A-17 vừa tạo tài khoản với email trùng thông tin nhận đơn O-301 nhưng chưa đủ bằng chứng của giao dịch, **When** khách mở lịch sử, **Then** hệ thống không tự cấp quyền quản lý O-301 hoặc lộ chi tiết đơn vượt phạm vi. Khách được hướng dẫn đi tiếp theo luồng xác minh được hỗ trợ.

### AC2 — Liên kết không tạo tác động mua mới

**Given** O-301 đã thu 840.000 đồng và giao đủ ba đơn vị, **When** xác minh và liên kết A-17 thành công, **Then** vẫn chỉ có O-301, khoản thu P-301 và lịch sử đáp ứng cũ. Không giữ thêm hàng, không tạo khoản thu và không sinh thêm lượt ưu đãi do sự kiện liên kết.

### AC3 — Gửi lại sau mất phản hồi không nhân lịch sử

**Given** C-301 đã ghi thành công quan hệ O-301 → A-17 nhưng khách chưa nhận phản hồi, **When** cùng yêu cầu được gửi lại, **Then** trả về quan hệ hiện có. Lịch sử chỉ có một biểu diễn của O-301 và không cấp thêm quyền ngoài phạm vi đã duyệt.

### AC4 — Cùng mã yêu cầu nhưng khác mục tiêu phải được phát hiện

**Given** C-301 gắn A-17 với yêu cầu nhận O-301, **When** có lần gửi lại C-301 nhưng đổi mục tiêu thành O-302, **Then** không lấy kết quả xác minh của O-301 áp cho O-302. Hệ thống yêu cầu xử lý xung đột hoặc một yêu cầu mới theo quy tắc, không âm thầm chuyển phạm vi.

### AC5 — Hai tài khoản không tự giành một đơn

**Given** chính sách một tài khoản quản lý chính và O-301 đã thuộc A-17, **When** A-29 yêu cầu nhận O-301, **Then** hệ thống không thay A-17 bằng A-29 theo thứ tự bấm. Giữ quyền hiện tại và xử lý yêu cầu theo cơ chế xung đột; phản hồi không tiết lộ dữ liệu A-17 cho người chưa được phép.

### AC6 — Bản chốt không đổi theo hồ sơ mới

**Given** một cốc L1 của O-301 có tiền thực trả 225.000 đồng, tài khoản mới có hạng giảm 15% và danh mục đã tăng giá, **When** xét trả một cốc đủ điều kiện trong nhánh ví dụ, **Then** căn cứ tiền hàng hoàn vẫn là 225.000 đồng theo bản chốt, không tính lại bằng giá hoặc hạng hiện tại. Phí giao 30.000 không hoàn theo giả định.

### AC7 — Hai lối truy cập không tạo hai nghĩa vụ hoàn

**Given** T-301 đã dành một cốc và F-301 đang hoàn 225.000 đồng, **When** khách tiếp tục cùng yêu cầu qua lối vãng lai hoặc tài khoản, **Then** theo dõi cùng T-301/F-301. Không hoàn thêm 225.000 cho cùng nghĩa vụ; nếu yêu cầu trả cốc còn lại thì xét riêng lượng và tiền còn đủ điều kiện, không chặn mọi hậu mãi chỉ vì dòng đã có một yêu cầu.

### AC8 — Liên kết không tái chiếm chiếc cuối

**Given** giữ hàng của một đơn đã hết hạn, chiếc cuối sau đó được khách khác giữ hợp lệ, **When** tài khoản nhận liên kết đơn cũ, **Then** quan hệ không gia hạn giữ cũ, không giữ mới và không lấy phần của khách khác. Trạng thái hàng và tiền được hiển thị theo kết quả thật, có luồng xử lý khoản thu muộn nếu phát sinh.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả nghiệp vụ | Hướng sửa |
|---|---|---|
| Tự liên kết mọi đơn trùng email ngay sau đăng ký | Có thể cấp sai lịch sử và quyền hậu mãi | Phân biệt tìm ứng viên với xác minh, cấp quyền theo đúng phạm vi |
| Ghi đè người mua hoặc liên hệ gốc bằng hồ sơ mới | Mất dấu ai đã chấp nhận điều kiện và vì sao liên kết được cấp | Giữ dấu giao dịch và bổ sung quan hệ có truy vết |
| Sao chép đơn cũ thành một đơn có mã tài khoản | Trùng đơn, trùng lượng giữ hoặc trùng thu tiền | Tham chiếu đúng mã đơn đã tồn tại; mua lại là một ý định mới riêng |
| Coi tạo tài khoản là đủ điều kiện dùng mã chào mừng cho đơn cũ | Giảm hoặc hoàn ngoài chính sách, có thể cấp lợi ích lặp | Chốt điều kiện ưu đãi theo giao dịch và lịch sử sử dụng, không dựa riêng vào sự kiện liên kết |
| Tách hậu mãi vãng lai khỏi hậu mãi tài khoản | Một chiếc có thể được yêu cầu trả hai lần | Dùng chung dòng, phần lượng, nghĩa vụ và mã tác vụ tiền |
| Tự đổi nơi hoàn sang phương tiện vừa thêm vào tài khoản | Thay đổi dòng tiền không được xác minh theo giao dịch gốc | Tách nghiệp vụ thay cách hoàn khỏi quyền xem hoặc liên kết lịch sử |
| Liên kết xong thì hiển thị bản chụp tiền từ lúc bắt đầu | Khách thanh toán lại hoặc hiểu sai khoản hoàn đã có | Đọc trạng thái hiện tại và bằng chứng từ hồ sơ gốc |
| Thu hồi quan hệ đồng nghĩa xóa đơn | Mất dấu nghĩa vụ đang mở và căn cứ hỗ trợ | Tách quyền truy cập khỏi lưu trữ giao dịch, tiếp tục xử lý nghĩa vụ theo thẩm quyền |

## Bài thực hành

### Bài 1 — Phân biệt ứng viên và quyền quản lý

Cửa hàng có O-410 do Mai mua vãng lai để tặng An. Email nhận xác nhận thuộc Mai; số điện thoại và địa chỉ nhận hàng thuộc An. Sau giao hàng, An tạo tài khoản bằng số nhận hàng, Mai tạo tài khoản bằng email đã dùng. Chính sách yêu cầu xác minh riêng quyền của người mua đối với từng đơn; không tự cấp quyền đầy đủ chỉ từ thông tin liên hệ trùng.

Hãy lập bảng cho hai yêu cầu: có thể suy ra điều gì, còn thiếu bằng chứng gì và có được xem toàn bộ hoặc gửi yêu cầu hoàn ngay không. Nêu cách hỗ trợ An theo dõi kiện nếu sản phẩm muốn cho người nhận quà có quyền giới hạn, mà không chuyển toàn bộ đơn của Mai.

### Bài 2 — Liên kết rồi trả một phần

Một đơn vãng lai O-520 có 3 cốc cùng loại giá 200.000 đồng/chiếc, giảm 60.000 đồng cho cả dòng, chia đều; phí giao 25.000 đồng. Đã thu đủ và giao đủ. Chính sách của bài: không tính lại ưu đãi hàng giữ lại, không hoàn phí giao khi trả một phần. Khách xác minh và liên kết đơn vào tài khoản, sau đó một cốc được chấp nhận trả. Khoản hoàn đã khởi tạo nhưng chưa có kết quả cuối; khách gửi lại cùng yêu cầu qua trang tra cứu vãng lai.

Tính tổng đã thu, tiền hoàn một cốc và tiền thu ròng sau khi hoàn thành. Mô tả số đơn, số nghĩa vụ hoàn và trạng thái trước khi có bằng chứng hoàn thành. Giải thích vì sao chưa thể dùng số thu ròng sau hoàn làm số tiền thực tế hiện có ngay khi vừa gửi yêu cầu hoàn.

### Bài 3 — Chiếc cuối, liên kết chậm và tiền đến muộn

Đơn vãng lai O-630 giữ một sản phẩm giá 500.000 đồng đến 14:10, không giảm giá hay phí giao. Lúc 14:09 khách bắt đầu liên kết vào A-63. Đến 14:10 chưa có xác nhận đã thu; hệ thống hết giữ theo chính sách. Lúc 14:11 khách khác giữ hợp lệ chiếc cuối. Lúc 14:12 liên kết O-630 thành công, đồng thời có xác nhận thu 500.000 đồng của giao dịch tiền cũ đến muộn. Chính sách ca này không có nguồn bổ sung, không giao thay thế; nếu không đáp ứng thì hoàn đủ khoản đã thu, theo dõi đến kết quả.

Hãy mô tả: quan hệ tài khoản, lượng được giữ cho O-630 tại 14:12, việc phải xử lý với tiền và thông tin khách nên thấy. Viết ba điều kiện nghiệm thu để việc gửi lại liên kết và thông báo tiền không tạo trùng đơn, trùng giữ hoặc trùng nghĩa vụ hoàn.

### Bài 4 — Thiết kế liên kết khi quyền và hậu mãi cùng thay đổi

Đơn vãng lai O-710 đã giao đủ hai quyển sổ, giá 120.000 đồng/quyển, giảm 24.000 đồng cho cả dòng và phân bổ đều; phí giao 20.000 đồng. Đã thu đủ, không có phí khác. Chính sách: không tính lại ưu đãi của hàng giữ lại; phí giao không hoàn trong ca trả một phần; mỗi đơn có một tài khoản quản lý chính. Đánh dấu hai phần lượng là U1 và U2 để đối chiếu, không yêu cầu sản phẩm thực tế phải có số sê-ri.

Tại mốc t1, A-71 đã được xác minh và liên kết thành công với O-710. Yêu cầu trả T-71 cho U1 đã được chấp nhận, khoản hoàn F-71 đã gửi nhưng chưa có kết quả cuối. Tại t2, xảy ra ba việc độc lập: A-72 đưa bằng chứng để xin nhận O-710; cùng yêu cầu liên kết của A-71 bị gửi lại do mất phản hồi; một yêu cầu mới T-72 từ trang tra cứu vãng lai cũng chọn đúng U1 đã thuộc T-71. Giả định quyền sử dụng trang tra cứu vãng lai vẫn hợp lệ, nhưng không cho hai yêu cầu cùng dành một phần lượng. Không có yêu cầu nào chọn U2.

Hãy bàn giao: (a) bảng quyết định cho ba việc ở t2; (b) bảng lượng và tiền ngay trước khi F-71 có kết quả, rồi sau khi hoàn thành thành công; (c) ba tiêu chí nghiệm thu về xung đột liên kết, gửi lại và trùng phần lượng. Cuối cùng, xét nhánh riêng: nếu quyền truy cập tài khoản A-71 bị thu hồi theo quy trình sau t2, điều gì phải dừng ở kênh tài khoản và điều gì vẫn phải tiếp tục đối với F-71? Không giả định yêu cầu A-72 tự động thắng chỉ vì có bằng chứng mới hơn.

<details>
<summary>Gợi ý đối chiếu bốn bài thực hành</summary>

**Bài 1.**

| Yêu cầu | Có thể kết luận | Chưa được kết luận |
|---|---|---|
| An dùng số nhận hàng | Có dấu thông tin người nhận liên quan đến O-410 | An là người mua hoặc được quyền quản lý toàn bộ tiền và hậu mãi của Mai |
| Mai dùng email xác nhận | Có dấu thông tin liên hệ trùng, phù hợp để tiếp tục kiểm tra | Tự động được nhận mọi đơn cùng email, hoặc được hoàn ngay mà chưa kiểm tra quyền và điều kiện trả |

Cả hai yêu cầu đều cần xử lý đúng bằng chứng và phạm vi mà chính sách đã quy định. Nếu cho An quyền theo dõi, phải là quyền giới hạn với đúng kiện hoặc đơn, có cơ sở cấp quyền, không lộ các dữ kiện không cần thiết và không cấp ngầm quyền đổi địa chỉ, trả hàng hoặc thay nơi hoàn. Không chuyển đơn khỏi Mai chỉ vì An xác minh số điện thoại hiện tại.

**Bài 2.** Tiền trước giảm là `3 × 200.000 = 600.000 đồng`, sau giảm còn `540.000 đồng`; cộng phí giao được **565.000 đồng đã thu**. Mỗi cốc thực trả `540.000 / 3 = 180.000 đồng`; hoàn một cốc là **180.000 đồng**. Khi hoàn thành, tiền thu ròng là **385.000 đồng** = 360.000 cho hai cốc giữ lại + 25.000 phí giao.

Vẫn một O-520 và một nghĩa vụ hoàn cho yêu cầu trả cốc đó. Trước kết quả cuối, thể hiện “đang hoàn 180.000”, không khẳng định đã hoàn. Gửi lại cùng yêu cầu qua kênh khác tiếp tục cùng tác vụ và không dành thêm lượng. Số 385.000 là kết quả đối soát sau hoàn thành; ở thời điểm mới khởi tạo, khoản thu thành công vẫn là 565.000 và nghĩa vụ hoàn 180.000 còn mở. Không nhập nhằng hai mốc quan sát.

**Bài 3.** A-63 có thể có quan hệ đã xác minh với O-630, nhưng O-630 không giữ sản phẩm tại 14:12. Chiếc cuối thuộc giữ hợp lệ của khách khác. Thu muộn 500.000 phải nối đúng giao dịch cũ; vì ca này không thể đáp ứng nên mở **một nghĩa vụ hoàn 500.000 đồng** và theo dõi đến kết quả. Khách thấy đơn không thể đáp ứng, đã xác nhận khoản thu muộn và đang xử lý hoàn hoặc đã hoàn theo bằng chứng; không thấy “đã đặt thành công” chỉ vì đã liên kết.

Ba tiêu chí có thể viết:

1. **Given** O-630 đã được liên kết A-63, **When** cùng yêu cầu liên kết được gửi lại, **Then** trả quan hệ hiện có, không tạo đơn hay một lần giữ hàng mới.
2. **Given** chiếc cuối đã được khách khác giữ hợp lệ, **When** liên kết và kết quả thu muộn của O-630 được xử lý, **Then** không chiếm lại chiếc đó, không gia hạn giữ cũ và không báo đã đáp ứng.
3. **Given** một nghĩa vụ hoàn 500.000 đã gắn với khoản thu muộn, **When** thông báo thu hoặc yêu cầu xử lý được gửi lại, **Then** tiếp tục nghĩa vụ cũ, không phát sinh khoản hoàn độc lập thứ hai; chỉ ghi đã hoàn khi có kết quả phù hợp.

**Bài 4.** Giá thực trả mỗi sổ là `(2 × 120.000 − 24.000) / 2 = 108.000 đồng`. Tổng đã thu là **236.000 đồng**, gồm 216.000 tiền hàng và 20.000 phí giao.

| Việc ở t2 | Quyết định | Căn cứ và tác động bị cấm |
|---|---|---|
| A-72 xin nhận đơn đang thuộc A-71 | Giữ quan hệ quản lý chính hiện có; xử lý xung đột qua quy trình có thẩm quyền | Có bằng chứng không đồng nghĩa được tự chuyển quyền; không lộ dữ liệu riêng của A-71 cho bên chưa được cấp quyền |
| A-71 gửi lại cùng yêu cầu liên kết | Trả kết quả quan hệ đã có sau khi kiểm tra quyền hiện tại | Không tạo bản sao O-710, giữ hàng hoặc thu tiền mới |
| T-72 chọn U1 đã dành cho T-71 | Không dành thêm U1; xử lý như phần lượng đang có tác vụ, không khởi tạo hoàn mới | Mã yêu cầu khác không biến cùng U1 thành quyền trả mới; U2 vẫn được xét riêng nếu sau này có yêu cầu hợp lệ |

| Chỉ tiêu | Trước kết quả cuối của F-71 | Sau F-71 thành công |
|---|---:|---:|
| Lượng đã giao | 2 sổ | 2 sổ, giữ lịch sử |
| Phần lượng có tác vụ trả/hoàn | U1 thuộc T-71 | U1 đã xử lý theo T-71 |
| Phần lượng chưa có tác vụ trả | U2, còn phải kiểm tra điều kiện nếu có yêu cầu mới | U2, không bị trừ lần nữa vì U1 chuyển từ đang xử lý sang hoàn tất |
| Tiền đã thu thành công | 236.000 | 236.000 |
| Tiền đã hoàn thành công | 0 | 108.000 |
| Nghĩa vụ hoàn còn mở của F-71 | 108.000 | 0 |
| Tiền thu ròng theo kết quả thành công | 236.000 | 128.000 |

Số 128.000 bằng 108.000 cho sổ giữ lại cộng 20.000 phí giao. Trước xác nhận cuối, không báo khách đã nhận lại 108.000 và không dùng 128.000 thay cho số thu ròng đã xảy ra. Việc trả hàng đã được chấp nhận không tự chứng minh kho đã kiểm nhận U1 hoặc U1 sẵn bán lại.

Ba tiêu chí có thể viết:

1. **Given** O-710 đã có quan hệ quản lý chính A-71, **When** A-72 gửi yêu cầu nhận đơn, **Then** không tự chuyển quyền hoặc tạo hai chủ thể quản lý chính; có kết quả xung đột được truy vết và không tiết lộ dữ liệu vượt quyền.
2. **Given** yêu cầu liên kết của A-71 đã thành công, **When** cùng nội dung được gửi lại, **Then** trả quan hệ hiện có theo quyền hiện tại, vẫn một O-710 và không tác động lượng hàng hay khoản thu.
3. **Given** U1 đã thuộc T-71 với F-71 đang xử lý 108.000, **When** T-72 chọn lại U1, **Then** không dành thêm lượng và không tạo F-72; không khóa U2 chỉ vì dòng đã có tác vụ trả.

Trong nhánh thu hồi quyền, kênh tài khoản ngừng cung cấp dữ liệu và tác vụ ngoài quyền hiện tại, kể cả qua đường dẫn đã lưu. Quan hệ bị thu hồi không xóa T-71/F-71, không hủy quyền lợi đã được chấp nhận và không làm mất nghĩa vụ hoàn 108.000. Bộ phận có thẩm quyền tiếp tục xử lý qua cùng F-71, thông báo qua kênh còn được phép và chỉ ghi hoàn thành khi có bằng chứng. Không dùng một yêu cầu liên kết mới làm cách né quyết định thu hồi.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao mã đơn và email trùng có thể giúp tìm ứng viên nhưng chưa đủ để quyết định quyền xem toàn bộ đơn?
2. Quan hệ tài khoản–đơn khác dấu thông tin người mua tại thời điểm giao dịch ở điểm nào, và vì sao cần giữ cả hai?
3. Nếu bằng chứng xác minh chỉ dành cho một đơn, vì sao không nên áp kết quả đó cho mọi đơn cùng kênh liên hệ?
4. Vì sao liên kết thành công không làm thời hạn giữ sản phẩm cuối được tính lại từ đầu?
5. Một tài khoản được phép xem đơn có mặc nhiên được đổi phương tiện nhận hoàn hoặc bỏ qua điều kiện trả một phần không?

<details>
<summary>Đáp án gợi ý cho năm câu hỏi tự kiểm tra</summary>

1. **Định vị dữ liệu khác với được cấp quyền trên dữ liệu.** Mã đơn có thể được người khác biết, kênh liên hệ có thể dùng chung hoặc đổi chủ. Cần cơ sở xác minh và phạm vi quyền theo chính sách, đồng thời tránh lộ thông tin trước khi đạt điều kiện.
2. **Quan hệ hiện tại cho biết tài khoản nào được làm gì; dấu giao dịch giải thích ai đã chấp nhận điều kiện lúc mua.** Bổ sung hoặc thu hồi quyền không phải sửa giá, địa chỉ hay người mua trong lịch sử. Tách hai lớp giúp truy vết cả quyết định truy cập lẫn cam kết gốc.
3. **Bằng chứng chỉ có giá trị trong phạm vi đã được thiết kế.** Dùng cho đơn khác biến xác nhận hẹp thành cấp quyền rộng, có thể lộ giao dịch của người khác. Muốn nhận nhiều đơn phải xác minh phạm vi đó và trả kết quả riêng cho các đơn đạt hoặc chưa đạt điều kiện.
4. **Liên kết chỉ đổi cách truy cập, không phải quyết định cấp tài nguyên.** Thời hạn và lượng giữ phải theo hồ sơ nguồn hàng. Nếu giữ cũ đã hết và người khác giữ hợp lệ chiếc cuối, việc hiển thị đơn trong tài khoản không cho phép chiếm lại hàng hoặc tự báo đáp ứng.
5. **Không.** Quyền xem, quyền đề nghị tác vụ và quyền quyết định tiền là các phạm vi riêng. Yêu cầu trả vẫn kiểm tra thời hạn, phần lượng và tiền đã hoặc đang xử lý; thay nơi hoàn phải theo quy trình tiền được phép, không là hiệu ứng phụ của liên kết.

</details>

## Checklist nghiệm thu

- [ ] Xác định riêng người mua, người nhận, người trả tiền và tài khoản xin liên kết; không gộp theo một email hoặc tên.
- [ ] Tách tìm ứng viên khỏi quyết định cấp quyền; trước xác minh không hiển thị chi tiết đơn vượt phạm vi.
- [ ] Bằng chứng có phạm vi đơn, hiệu lực và kết quả rõ; bằng chứng một đơn không nhận ngầm toàn bộ lịch sử.
- [ ] Liệt kê cụ thể quyền xem, theo dõi, đề nghị hủy/trả và xử lý tiền; kiểm tra quyền hiện tại khi thực hiện từng tác vụ.
- [ ] Quan hệ liên kết có truy vết nhưng không ghi lại bí mật xác minh trong lịch sử hiển thị.
- [ ] Gửi lại cùng nội dung trả quan hệ hiện có; cùng mã nhưng khác mục tiêu bị phát hiện xung đột, không tạo đơn hoặc quan hệ trùng.
- [ ] Hai tài khoản tranh một đơn được xử lý theo chính sách quản lý chính; không tự chuyển quyền theo thứ tự yêu cầu đến.
- [ ] Giá, ưu đãi phân bổ, dòng hàng và địa chỉ đã chốt giữ nguyên; liên kết không cấp mã mới cho giao dịch cũ hoặc giữ thêm chiếc cuối.
- [ ] Hậu mãi vãng lai và tài khoản dùng chung phần lượng, lịch sử và nghĩa vụ hoàn; tính cả lượng/tiền đang xử lý để không hoàn trùng.
- [ ] Trạng thái hàng và tiền đọc từ đơn gốc hiện tại; thu hồi quyền không xóa nghĩa vụ đang mở, gửi lệnh hoàn chưa được coi đã hoàn.

## 9. Ghi nhớ khi bàn giao yêu cầu

Liên kết đơn cũ giúp khách tiếp tục giao dịch tại một tài khoản thuận tiện hơn, nhưng không thay thế việc chứng minh quyền và không viết lại việc đã xảy ra. BA cần bàn giao đủ bốn lớp: điều kiện nhận đơn, quan hệ và phạm vi quyền, cam kết lịch sử không được sửa, cùng cách tiếp tục các việc hàng và tiền đang mở.

Một luồng đạt mục đích phải giải thích được vì sao tài khoản này được xem đơn này, tại sao gửi lại không sinh tác động mới và làm thế nào khách vẫn được xử lý đúng phần hàng hoặc khoản hoàn còn lại. Nếu tạo tài khoản làm giá đổi, giữ hàng tăng hoặc sinh thêm một lần hoàn cho cùng chiếc, vấn đề không còn là hiển thị lịch sử: hệ thống đã làm thay đổi giao dịch ngoài ý định được xác nhận.

## Tài liệu tham khảo

1. [Shopify Help Center — Customer accounts](https://help.shopify.com/en/manual/customers/customer-accounts). Tra cứu cách một nền tảng triển khai hồ sơ, đăng nhập và lịch sử đơn; dùng để phân biệt khả năng xem lịch sử với các tác vụ của tài khoản. Cơ chế Shopify là ví dụ sản phẩm, không phải bằng chứng rằng mọi hệ thống phải dùng chính sách xác minh riêng từng đơn trong bài.
2. [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html). Tra cứu quyền tối thiểu, mặc định từ chối và kiểm tra quyền ở từng yêu cầu; dùng để rà điều kiện truy cập đơn và dữ liệu không được lộ khi liên kết chưa đạt hoặc bị thu hồi.
3. [Stripe API — Idempotent requests](https://docs.stripe.com/api/idempotent_requests). Tra cứu nhận diện lần gửi lại và kiểm tra nội dung yêu cầu; dùng để đối chiếu vì sao retry không được tạo tác động tiền lặp. Cơ chế API có phạm vi và thời hạn riêng, không thay thế sổ nghĩa vụ hoặc kiểm soát phần lượng ở cấp nghiệp vụ.
