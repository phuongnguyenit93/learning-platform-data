# Phạm vi vận hành và các quyết định chuyên môn do người có thẩm quyền xác nhận

> **Trọng tâm bài học:** Phân định điểm hệ thống được điều phối, ghi nhận và chuyển giao với điểm bắt buộc người có thẩm quyền xác nhận chuyên môn hoặc tài chính. **Nguyên tắc cốt lõi:** Mỗi chuyển trạng thái phải gắn đúng đối tượng, phiên bản, người có quyền đang hiệu lực và bằng chứng; xác nhận ở một đối tượng không tự cho phép thay đổi đối tượng khác.

## Mục tiêu học tập

- Tách hoạt động điều phối, ghi nhận và thanh toán khỏi quyết định chuyên môn.
- Xác định đúng đối tượng chịu tác động: hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định, kết quả hay khoản phải thu.
- Thiết kế điểm xác nhận có người chịu trách nhiệm, phạm vi quyền và bằng chứng đi kèm.
- Mô tả đường xử lý ngoại lệ mà không trao quyền chuyên môn cho lễ tân, thu ngân, BA hoặc quản trị viên kỹ thuật.
- Kiểm chứng bằng dữ liệu giả lập bốn tình huống: đặt trùng lịch, gộp hồ sơ trùng, hủy dịch vụ đã thu tiền và điều chỉnh kết quả có lưu vết.
- Tách phần viện phí dự kiến với phần đã được xác nhận, đồng thời thể hiện rõ từng bên chịu trách nhiệm chi trả.

## 1. Bài học này giải quyết điều gì?

Một hệ thống vận hành cơ sở y tế có thể đặt lịch, tiếp nhận, chuyển lượt, ghi nhận chỉ định, chuyển kết quả, cấp phát thuốc, thu tiền và đối chiếu quyền lợi bảo hiểm. Tuy nhiên, khả năng thao tác trên phần mềm không đồng nghĩa với quyền quyết định về chuyên môn.

Trong module **BUSINESS_DOMAIN_HEALTHCARE**, BA cần mô tả chính xác hệ thống được làm gì, ai được quyết định, ai được ghi nhận quyết định và điều kiện nào phải được xác nhận trước khi quy trình đi tiếp. Bài này tập trung vào ranh giới đó, không nhắc lại các kỹ thuật BA cơ bản đã có trong module BUSINESS_ANALYSIS.

> **Giới hạn sử dụng:** Đây là tài liệu phân tích nghiệp vụ, không phải quy trình chẩn đoán, điều trị, lựa chọn thuốc hay diễn giải kết quả. Mọi tên vai trò, trạng thái và hạn mức dưới đây là mô hình học tập. Cơ sở y tế phải xác nhận ma trận thẩm quyền và quy trình áp dụng trước khi đưa vào sử dụng thực tế. Không suy ra thẩm quyền hành nghề hay nghĩa vụ pháp lý từ ví dụ trong bài.

## 2. Đặt đúng ranh giới giữa vận hành và chuyên môn

### 2.1. Ba loại công việc thường nằm trong cùng một màn hình

| Loại công việc | Hệ thống có thể hỗ trợ | Điều không được suy diễn |
|---|---|---|
| Điều phối vận hành | Kiểm tra khung giờ, tạo hàng chờ, phân tuyến xử lý theo quy tắc đã phê duyệt | Một lịch còn chỗ không có nghĩa là dịch vụ phù hợp với người bệnh |
| Ghi nhận và chuyển giao | Lưu chỉ định đã xác nhận, chuyển yêu cầu, quản lý phiên bản kết quả, ghi nhận giao nhận | Người nhập dữ liệu không tự nhiên trở thành người ra quyết định chuyên môn |
| Quyết định và xác nhận chuyên môn | Cung cấp hồ sơ cần thiết, thu nhận xác nhận của người có thẩm quyền, kiểm tra quyền trước chuyển trạng thái | Phần mềm, BA hoặc nhân viên hành chính không thay người có thẩm quyền xác nhận chỉ định, kết quả hay nội dung điều chỉnh |

Ngoài ba loại trên còn có **quyết định tài chính**: xác nhận khoản phải thu, duyệt hoàn tiền, phân bổ trách nhiệm thanh toán hoặc chấp nhận kết quả đối chiếu. Đây không phải quyết định chuyên môn, nhưng cũng cần người được phân quyền riêng. Một người có quyền xác nhận chỉ định không mặc nhiên có quyền duyệt hoàn tiền.

### 2.2. Tự động hóa hợp lệ cần một quy tắc đã được phê duyệt

BA có thể đặc tả hệ thống tự kiểm tra trùng lịch, xác định bản ghi thiếu trường bắt buộc, tính số tiền theo bảng giá hoặc đưa hồ sơ vào hàng chờ xác minh. BA không nên biến một kiểm tra kỹ thuật thành kết luận chuyên môn.

Ví dụ:

- **Có thể tự động:** phát hiện hai yêu cầu đặt cùng một tài nguyên trong khoảng thời gian bị chồng lấn theo quy tắc lịch đã được cơ sở phê duyệt.
- **Cần người có quyền quyết định:** cho phép vượt công suất hoặc thay đổi cách phân bổ tài nguyên theo quy trình ngoại lệ của cơ sở.
- **Không thuộc phạm vi bài:** xác định người bệnh nào cần được ưu tiên dựa trên tình trạng sức khỏe. Hệ thống chỉ tiếp nhận và thể hiện mức ưu tiên đã được người hoặc quy trình chuyên môn có thẩm quyền xác nhận.

Một cấu hình đã lưu trong hệ thống chưa chắc là cấu hình đã được phê duyệt. Đặc tả phải chỉ rõ chủ sở hữu quy tắc, phiên bản áp dụng và người cho phép đưa quy tắc vào vận hành.

### 2.3. Bốn câu hỏi cho mỗi điểm chuyển giao

1. **Quyết định gì?** Ví dụ xác nhận một chỉ định, không phải chỉ “bấm nút duyệt”.
2. **Trên đối tượng và phiên bản nào?** Ví dụ `ORD-009-A`, phiên bản 2, thuộc lượt `ENC-009-A`.
3. **Ai có quyền trong bối cảnh này?** Quyền phải phù hợp vai trò, cơ sở, đơn vị, loại dịch vụ và phân công đang hiệu lực.
4. **Sau quyết định thì bên nào được làm gì?** Ví dụ chuyển chỉ định sang hàng chờ thực hiện; không đồng thời tự xác nhận đã thực hiện hoặc đã thu đủ tiền.

## 3. Bản đồ đối tượng: không gộp mọi thứ thành “hồ sơ khám”

| Đối tượng | Ý nghĩa vận hành | Quan hệ cần giữ rõ | Không được đánh đồng với |
|---|---|---|---|
| Hồ sơ người bệnh | Định danh và liên kết thông tin của một người trong phạm vi quản lý | Một hồ sơ có thể liên quan nhiều lịch hẹn và lượt khám | Một lần đến cơ sở hoặc một tài khoản thanh toán |
| Lịch hẹn | Cam kết hoặc yêu cầu phân bổ thời gian, nhân sự, phòng hay thiết bị | Có thể chưa phát sinh lượt khám; phải xác định quy tắc liên kết khi tiếp nhận | Lượt khám đã bắt đầu hoặc chỉ định đã có hiệu lực |
| Lượt khám | Một đơn vị quản lý lần tiếp nhận và quá trình phục vụ theo quy ước của cơ sở | Gắn với hồ sơ người bệnh; có thể phát sinh từ lịch hẹn hoặc tiếp nhận trực tiếp | Toàn bộ lịch sử của người bệnh |
| Chỉ định dịch vụ | Yêu cầu chuyên môn được ghi nhận, gắn với lượt và người có thẩm quyền xác nhận | Có trạng thái riêng; có thể sinh yêu cầu thực hiện, khoản phí và kết quả | Phiếu thu hoặc kết quả dịch vụ |
| Kết quả dịch vụ | Nội dung đầu ra được ghi nhận và quản lý phiên bản theo quy trình | Phải truy được chỉ định liên quan, trạng thái xác nhận và lịch sử thay đổi | Dấu hiệu đã thu tiền hay xác nhận trách nhiệm bảo hiểm |
| Yêu cầu/phiếu cấp phát thuốc | Bản ghi điều phối và thực hiện cấp phát theo đầu vào hợp lệ của cơ sở | Phân biệt yêu cầu, phê duyệt cần thiết, thực cấp và hoàn trả | Quyền tự lựa chọn hoặc thay đổi nội dung chuyên môn về thuốc |
| Khoản phí, thanh toán, hoàn tiền | Các đối tượng tài chính liên quan nhưng độc lập | Một khoản phí có thể có nhiều giao dịch; mỗi giao dịch có trạng thái riêng | Chỉ định đã được thực hiện hoặc hồ sơ đã đủ điều kiện quyết toán |
| Hồ sơ quyền lợi bảo hiểm | Dữ liệu và trạng thái kiểm tra, yêu cầu thanh toán, phản hồi của bên chi trả | Liên kết từng khoản thuộc phạm vi xem xét, không chỉ tổng tiền lượt khám | Cam kết cuối cùng rằng bảo hiểm chắc chắn thanh toán |

Trong mô hình bài tập, mỗi lịch hẹn liên kết tối đa một lượt khám; lượt tiếp nhận trực tiếp không cần lịch hẹn. Đây là giả định dữ liệu cho bài tập, không phải ràng buộc áp dụng cho mọi cơ sở.

Một lượt có thể có nhiều chỉ định. Một chỉ định có thể chưa có kết quả, có nhiều thành phần kết quả hoặc có các phiên bản điều chỉnh. Không thiết kế một trường `ket_qua` duy nhất trên hồ sơ người bệnh rồi ghi đè qua các lần khám.

**Hệ quả khi xác định phạm vi:** Hủy lịch hẹn không tự động hủy chỉ định; hủy chỉ định không tự động hoàn tiền; gộp hồ sơ không tự động gộp các lượt khám; điều chỉnh kết quả không được ghi đè mất nội dung đã phát hành. Nếu cần tác động liên đới, phải đặc tả thành những hành động riêng với điều kiện và người xác nhận tương ứng.

## 4. Ma trận quyết định và thẩm quyền

### 4.1. Tách năm hành động khác nhau

Với mỗi nghiệp vụ, nên phân biệt:

1. **Đề nghị:** tạo yêu cầu và nêu lý do.
2. **Xác minh:** kiểm tra thông tin đầu vào theo nhiệm vụ được giao.
3. **Quyết định/xác nhận:** chấp thuận hoặc từ chối đúng phạm vi thẩm quyền.
4. **Thực hiện:** triển khai phần việc đã được cho phép.
5. **Đối chiếu:** kiểm tra kết quả thực hiện, sai lệch và bằng chứng.

Không bắt buộc mọi nơi phải có năm người khác nhau. Tuy nhiên, nếu một người kiêm nhiệm nhiều bước, cơ sở phải chấp thuận sự kiêm nhiệm và hệ thống vẫn phải ghi rõ họ đã làm bước nào. Việc tách người đề nghị, người duyệt và người thực hiện hoàn tiền là một phương án kiểm soát cần được cơ sở quyết định, không phải mặc định cho mọi giao dịch.

### 4.2. Ma trận tham khảo cho một cơ sở giả lập

| Nghiệp vụ | Vai trò có thể đề nghị/ghi nhận | Bên phải xác nhận theo quy chế đã ban hành | Ranh giới không được vượt |
|---|---|---|---|
| Đặt, đổi lịch trong công suất cho phép | Lễ tân, bộ phận đặt lịch hoặc người bệnh qua kênh được mở | Quy tắc lịch đã được duyệt; ngoại lệ do người quản lý lịch được giao quyền quyết định | Không tự thay đổi mức ưu tiên chuyên môn hoặc vượt công suất bằng quyền kỹ thuật |
| Sửa định danh, đề nghị gộp hồ sơ | Lễ tân hoặc bộ phận quản lý hồ sơ | Người được giao quyền quản lý định danh; phối hợp đơn vị chuyên môn khi liên kết tài liệu chuyên môn bị ảnh hưởng | Trùng tên hay số điện thoại chưa đủ để kết luận cùng người |
| Tạo, thay đổi, hủy chỉ định | Người được phép nhập theo phân công | Người có thẩm quyền chuyên môn đối với chỉ định đó | Người nhập hộ phải được ghi riêng; không dùng tài khoản người xác nhận |
| Ghi nhận việc thực hiện dịch vụ | Nhân sự thực hiện được phân công | Điểm xác nhận thực hiện theo quy trình dịch vụ đã được duyệt | Có chỉ định hoặc có phiếu thu không đồng nghĩa đã thực hiện |
| Xác nhận/phát hành kết quả | Nhân sự lập kết quả theo phân công | Người được cơ sở giao quyền xác nhận loại kết quả tương ứng | Người chuyển file hoặc hỗ trợ kỹ thuật không được thay người xác nhận nội dung |
| Điều chỉnh kết quả đã phát hành | Người có quyền tạo đề nghị hoặc bản dự thảo điều chỉnh | Người có thẩm quyền xác nhận nội dung điều chỉnh theo quy trình | Không thay phiên bản cũ bằng sửa trực tiếp cơ sở dữ liệu |
| Ghi nhận cấp phát thuốc | Nhân sự được giao công việc cấp phát | Vai trò chuyên môn và điểm kiểm soát được cơ sở quy định | Không để thu ngân, BA hay kỹ thuật viên hệ thống tự đổi nội dung chuyên môn |
| Hủy phí, duyệt hoàn tiền | Bộ phận phục vụ hoặc thu ngân lập yêu cầu | Người có thẩm quyền tài chính theo loại giao dịch và hạn mức | Có quyết định hủy dịch vụ chưa đồng nghĩa được chi hoàn ngay |
| Đối chiếu quyền lợi và bên chịu tiền | Bộ phận bảo hiểm, tài chính thu thập dữ liệu | Bên có thẩm quyền xác nhận theo hợp đồng và quy trình; quyết định của bên chi trả được ghi nhận riêng | Trạng thái kiểm tra hợp lệ không phải chấp thuận thanh toán cuối cùng |
| Cấp quyền và cấu hình quy tắc | Quản trị hệ thống thực hiện yêu cầu | Chủ sở hữu nghiệp vụ hoặc người phê duyệt quyền theo quy chế | Quyền quản trị kỹ thuật không trao quyền xác nhận chuyên môn |

Người bệnh có thể cung cấp, kiểm tra thông tin hành chính và thực hiện các xác nhận thuộc quyền của họ theo quy trình đã được cơ sở xác định. Xác nhận đó không thay thế xác nhận chuyên môn hay phê duyệt tài chính của nhân sự có thẩm quyền.

### 4.3. “Có vai trò” vẫn chưa đủ

Một tài khoản có nhãn vai trò phù hợp nhưng có thể không có quyền cho đối tượng hiện tại. BA cần làm rõ tối thiểu:

- Quyền áp dụng tại cơ sở hoặc đơn vị nào, với loại hồ sơ hay dịch vụ nào?
- Người đó có được phân công xử lý lượt này không?
- Quyền đang hiệu lực hay đã bị thu hồi, hết hạn hoặc thay đổi?
- Có cơ chế ủy quyền không? Nếu có, phạm vi, thời hạn và người cho phép là gì?
- Có hạn mức tài chính, yêu cầu đồng xác nhận hoặc điều kiện không được tự duyệt không?
- Hành động được phép ở trạng thái nào của đối tượng?

Hệ thống phải kiểm tra quyền tại lúc ghi nhận quyết định, không chỉ lúc mở màn hình. Việc người dùng nhìn thấy nút không phải bằng chứng rằng quyết định được chấp thuận hợp lệ.

## 5. Điểm kiểm soát theo luồng vận hành

Luồng dưới đây là bản đồ chuyển giao, không phải một quy trình khám chữa bệnh bắt buộc:

```mermaid
flowchart TD
    A["Đặt lịch hoặc tiếp nhận trực tiếp"] --> B["Xác minh định danh theo quy trình"]
    B --> C["Mở lượt khám đúng hồ sơ"]
    C --> D["Ghi nhận dự thảo chỉ định"]
    D --> E{"Đủ quyền, đúng phiên bản và điều kiện vận hành?"}
    E -->|Không| W["Chờ đúng đầu mối xác minh và xử lý"]
    W --> D
    E -->|Có| F["Người có thẩm quyền xác nhận chỉ định"]
    F --> G["Đơn vị thực hiện tiếp nhận yêu cầu"]
    G --> H["Ghi nhận thực hiện và lập kết quả"]
    H --> I["Người có thẩm quyền xác nhận và phát hành kết quả"]
    I --> J["Theo dõi chuyển giao kết quả"]
    F --> K["Cấp phát nếu có yêu cầu hợp lệ và đúng quy trình"]
    C --> L["Theo dõi viện phí và quyền lợi song song"]
    G --> L
    J --> M["Đối chiếu trạng thái, giao dịch và trách nhiệm từng bên"]
    K --> M
    L --> M
```

Dòng viện phí và bảo hiểm có thể diễn ra song song tại nhiều thời điểm. Sơ đồ không hàm ý mọi dịch vụ phải thanh toán trước, hoặc phải đợi kết thúc toàn bộ lượt mới được kiểm tra quyền lợi. Điều kiện chuyển bước thực tế phải được cơ sở xác nhận; BA không tự đặt điều kiện tài chính để cho phép hay từ chối phục vụ.

### 5.1. Cổng 1: từ đặt lịch sang tiếp nhận

- Kiểm tra trạng thái lịch và tài nguyên, không chỉ tên người đặt.
- Ghi nhận kết quả xác minh định danh; thông tin còn nghi vấn phải có trạng thái chờ xử lý theo quy trình.
- Tạo hoặc liên kết lượt khám đúng hồ sơ, không coi thao tác “đã đến” là xác nhận một chỉ định.
- Khi phát hiện trùng lịch, hệ thống không tự chọn ai cần phục vụ trước dựa trên suy đoán sức khỏe.

### 5.2. Cổng 2: từ dự thảo chỉ định sang chỉ định có hiệu lực

- Gắn đúng người bệnh, lượt khám, loại dịch vụ và phiên bản.
- Phân biệt người lập dự thảo với người xác nhận.
- Chỉ cho phép chuyển trạng thái khi quyền xác nhận và dữ liệu bắt buộc đáp ứng quy tắc đã phê duyệt.
- Nếu chỉ định thay đổi sau khi đã chuyển xuống đơn vị thực hiện, phải có đường gửi yêu cầu thay đổi, tiếp nhận phản hồi và lưu dấu vết, không âm thầm sửa bản đã gửi.

Bài học không quy định khi nào nên chỉ định hay hủy một dịch vụ. Đó là nội dung do người có thẩm quyền chuyên môn quyết định.

### 5.3. Cổng 3: từ bản nháp kết quả sang bản được phát hành

- Kiểm tra liên kết chỉ định và lượt, không dùng tên người bệnh làm khóa liên kết duy nhất.
- Lưu trạng thái bản nháp, đã xác nhận và đã phát hành riêng nếu quy trình phân biệt các mốc này.
- Xác nhận phải gắn đúng phiên bản nội dung. Một xác nhận cho phiên bản 1 không tự có hiệu lực với phiên bản 2.
- Ghi nhận kênh và trạng thái chuyển kết quả. “Đã phát hành”, “đã gửi”, “đã nhận” và “đã đọc” là các sự kiện khác nhau; chỉ ghi sự kiện có bằng chứng tương ứng.

### 5.4. Cổng 4: từ thay đổi dịch vụ sang xử lý tiền

Đơn vị chuyên môn xác nhận điều gì được thay đổi ở dịch vụ; bộ phận tài chính xác nhận tác động tiền theo quy chế. Hệ thống cần nối hai quá trình bằng mã yêu cầu, nhưng không nhập chúng thành một nút “hủy tất cả”.

Một chỉ định bị hủy có thể liên quan khoản đã thu, khoản chưa thu, khoản đang gửi bảo hiểm hoặc giao dịch đang xử lý. Trước khi điều chỉnh phải xác định từng khoản, trạng thái thực hiện dịch vụ và các giao dịch đã phát sinh. Không suy ra số tiền hoàn chỉ từ trạng thái chỉ định.

## 6. Thiết kế bản ghi xác nhận có thể kiểm chứng

### 6.1. Nội dung tối thiểu của một quyết định

| Nhóm thông tin | Ví dụ trường nghiệp vụ | Mục đích |
|---|---|---|
| Đối tượng | Loại đối tượng, mã, phiên bản, mã lượt liên quan | Biết quyết định tác động lên đúng bản nào |
| Nội dung quyết định | Hành động, chấp thuận/từ chối, lý do, phạm vi tác động | Không phải đoán ý nghĩa từ một cột `approved=true` |
| Người và quyền | Người đề nghị, người xác nhận, vai trò, đơn vị, căn cứ phân công/ủy quyền nếu có | Phân biệt nhập hộ, phê duyệt và thực hiện |
| Thời gian | Thời điểm đề nghị, xác nhận, có hiệu lực và thực hiện nếu khác nhau | Dựng lại trình tự mà không chỉ dựa vào thời gian sửa cuối |
| Bằng chứng | Tham chiếu tài liệu, bản nội dung được xác nhận, phiên bản quy tắc | Xác minh quyết định không bị tách khỏi dữ kiện ban đầu |
| Liên kết xử lý | Mã yêu cầu, sự kiện trước/sau, trạng thái gửi và phản hồi | Truy vết giữa bộ phận và hệ thống |

Không sao chép toàn bộ nội dung nhạy cảm vào nhật ký kỹ thuật nếu chỉ cần mã tham chiếu. Quyền xem nhật ký và bằng chứng phải được thiết kế riêng, với phạm vi tối thiểu cần cho nhiệm vụ. Thời hạn lưu, hình thức ký hoặc xác thực cần áp dụng là đầu vào phải được cơ sở xác nhận, không tự đặt trong bài này.

### 6.2. Một “hợp đồng chuyển trạng thái” mẫu

Ví dụ nghiệp vụ cho hành động xác nhận một bản dự thảo kết quả:

```text
Hành động: Xác nhận bản kết quả RES-009-A, phiên bản 1

Trước hành động:
- Bản đang ở trạng thái cho phép xác nhận theo quy trình được duyệt.
- Bản liên kết đúng ORD-009-A và ENC-009-A.
- Người thao tác có quyền đang hiệu lực cho loại kết quả và đơn vị này.
- Phiên bản hiển thị vẫn là phiên bản hiện hành tại thời điểm ghi nhận.

Khi thành công:
- Lưu người xác nhận, thời điểm, phiên bản nội dung và trạng thái mới.
- Bản đã xác nhận không được sửa trực tiếp bằng quyền sửa bản nháp.
- Chỉ phát sinh công việc phát hành nếu quy trình cho phép ở trạng thái mới.

Khi không đạt điều kiện:
- Không đổi trạng thái và không gửi thông báo thành công.
- Trả lý do phù hợp với quyền được xem của người thao tác.
- Đưa về đúng hàng chờ xử lý; không tự dùng tài khoản khác để xác nhận.
```

Đây là điều kiện quản lý dữ liệu và quyền, không phải tiêu chuẩn đánh giá nội dung kết quả. Nội dung chuyên môn vẫn do người có thẩm quyền xem xét.

### 6.3. Ngoại lệ phải có đường đi, không có “cửa hậu”

Khi thiếu người xác nhận, sai liên kết hoặc dữ liệu chưa đủ, hệ thống cần ghi nhận trạng thái chờ, người/bộ phận nhận xử lý và cách theo dõi tiến độ. Không thiết kế “bỏ qua duyệt” chỉ vì cuối ngày còn nhiều hồ sơ.

Nếu cơ sở có quy trình truy cập hoặc xử lý ngoại lệ đặc biệt, phải xác nhận rõ người cho phép, phạm vi, lý do, bằng chứng và bước rà soát sau đó. Cơ chế ngoại lệ kỹ thuật không tự trao quyền chuyên môn, cũng không cho phép BA đánh giá tình trạng người bệnh. Khi có tình huống cần đánh giá chuyên môn, giao cho đầu mối có thẩm quyền theo quy trình của cơ sở.

## 7. Quyền truy cập: quyền thấy khác quyền sửa và quyền xác nhận

### 7.1. Phân quyền theo hành động và dữ liệu

Không nên chỉ có hai nhóm “nhân viên” và “quản trị”. Một ma trận quyền cần chỉ rõ:

- Xem định danh, thông tin liên hệ, lịch hẹn, nội dung lượt, kết quả, giao dịch và hồ sơ bảo hiểm có cùng phạm vi hay không.
- Được tạo, sửa bản nháp, đề nghị hủy, xác nhận, phát hành, in, tải xuống và xuất hàng loạt những gì.
- Quyền áp dụng với hồ sơ đang phụ trách, đơn vị đang làm việc hay toàn cơ sở.
- Khi hết phân công hoặc chuyển đơn vị, quyền truy cập đối tượng cũ được xử lý thế nào.
- Màn hình, API, chức năng xuất và tác vụ nền có cùng kiểm tra quyền hay không.

Ví dụ trong mô hình giả lập: lễ tân cần dữ liệu đặt lịch và định danh theo nhiệm vụ nhưng không mặc nhiên được đọc toàn bộ nội dung kết quả; thu ngân cần thông tin phí, đối tượng thanh toán và trạng thái dịch vụ cần thiết, không mặc nhiên cần diễn giải chuyên môn. Cơ sở phải duyệt phạm vi cụ thể, tránh dùng “tiện cho công việc” làm lý do cấp toàn quyền.

### 7.2. Nhật ký không thay thế kiểm soát

Ghi nhận rằng một quản trị viên đã sửa kết quả trái quyền không làm cho thao tác đó hợp lệ. Thiết kế cần đồng thời:

1. Chặn hành động không đúng quyền hoặc sai trạng thái.
2. Lưu bằng chứng cho hành động được phép và các sự kiện truy cập cần giám sát theo chính sách.
3. Bảo vệ lịch sử khỏi chỉnh sửa bởi chính quyền sửa dữ liệu thường ngày.
4. Cho người được giao nhiệm vụ kiểm tra truy được chuỗi trước/sau mà không mở rộng quyền đọc cho tất cả nhân viên.

Tài khoản dùng chung làm mất khả năng quy trách nhiệm cá nhân. Trường hợp nhập hộ cần ghi riêng người nhập và người xác nhận thực tế, không giải quyết bằng chia sẻ thông tin đăng nhập.

## 8. Viện phí và quyền lợi: từng bên chịu bao nhiêu, ở trạng thái nào?

### 8.1. Tách bốn lớp số tiền

1. **Giá và khoản phí ghi nhận:** được tính theo danh mục, số lượng và chính sách đã phê duyệt.
2. **Phân bổ trách nhiệm dự kiến:** ước tính theo dữ liệu quyền lợi đang có.
3. **Phân bổ đã được xác nhận:** có căn cứ chấp thuận theo quy trình của bên có thẩm quyền.
4. **Dòng tiền thực tế:** đã thu, đã nhận từ bên chi trả, đang xử lý, đã hoàn hoặc hoàn thất bại.

“Bảo hiểm dự kiến chịu” không đồng nghĩa “đã nhận tiền bảo hiểm”. “Người bệnh dự kiến chịu” không đồng nghĩa “đã thu của người bệnh”. Không đưa một khoản chưa rõ trách nhiệm sang cột người bệnh chỉ để tổng hai cột bằng tổng phí.

Nếu có doanh nghiệp bảo lãnh hoặc bên thứ ba, thêm một bên chịu riêng. Nếu chưa chốt được trách nhiệm, giữ khoản **chờ xác nhận/phân bổ** kèm lý do và đầu mối xử lý. Không mặc định bảo hiểm từ chối thì lập tức thu thêm của người bệnh; phải đối chiếu căn cứ và xác nhận phân bổ mới theo quy trình áp dụng.

### 8.2. Ví dụ tính tiền độc lập

Giả sử một hợp đồng mô phỏng quy định rõ cho ca này:

- Tổng phí sau các điều chỉnh đã được duyệt: **1.200.000 đồng**.
- Cơ sở tính quyền lợi trong ví dụ: **1.000.000 đồng**.
- Bên bảo hiểm dự kiến chịu **80% của 1.000.000 đồng**.
- Người bệnh dự kiến chịu phần 20% còn lại của cơ sở tính quyền lợi và 200.000 đồng ngoài cơ sở đó.
- Không có giảm trừ khác, bên thứ ba hay khoản tiền chưa phân bổ.

| Bên | Cách tính theo giả định của ví dụ | Trách nhiệm dự kiến |
|---|---|---:|
| Bảo hiểm | 1.000.000 × 80% | 800.000 đồng |
| Người bệnh | 1.000.000 × 20% + 200.000 | 400.000 đồng |
| Tổng phân bổ | 800.000 + 400.000 | 1.200.000 đồng |

Các tỷ lệ và cơ sở tính ở đây chỉ là tham số giả lập, không mô tả chính sách bảo hiểm thực tế. Nếu người bệnh đã nộp 300.000 đồng thì chênh lệch dự kiến của phần người bệnh là 100.000 đồng. Số này vẫn cần trạng thái “dự kiến” nếu phân bổ chưa được xác nhận. Phần bảo hiểm 800.000 đồng cần theo dõi riêng là dự kiến, được chấp thuận, bị yêu cầu bổ sung hay đã nhận tiền.

### 8.3. Các điểm BA phải làm rõ

- Đối chiếu quyền lợi dựa trên thông tin nào, do ai cung cấp và có hiệu lực tại thời điểm nào?
- Kết quả kiểm tra là tham khảo, tạm xác nhận hay chấp thuận thanh toán cho phạm vi cụ thể?
- Phản hồi liên kết được từng khoản phí hay chỉ tổng hồ sơ? Ai xử lý khi không khớp?
- Khi dịch vụ thay đổi, yêu cầu gửi bên chi trả đang ở trạng thái nào và có cần điều chỉnh riêng không?
- Ai có quyền xác nhận lại trách nhiệm từng bên, và người bệnh được thông báo/xác nhận thế nào theo quy trình?
- Khoản đã thu hoặc đã hoàn có được ghi nhận từ nguồn giao dịch đáng tin cậy, thay vì chỉ từ thao tác trên màn hình?

## 9. Từ phạm vi đến yêu cầu có thể nghiệm thu

### 9.1. Những câu hỏi cần đưa đến đúng đầu mối

| Đầu mối | Câu hỏi trọng tâm | Đầu ra BA cần chốt |
|---|---|---|
| Quản lý vận hành/lịch | Thế nào là trùng lịch, giữ chỗ hết hạn ra sao, ai duyệt ngoại lệ? | Quy tắc công suất, trạng thái lịch, đường xử lý ngoại lệ |
| Quản lý hồ sơ | Căn cứ nào đủ để xác nhận cùng người; ai quyết định gộp và khắc phục gộp sai? | Quy trình định danh và tác động lên liên kết dữ liệu |
| Đầu mối chuyên môn từng đơn vị | Ai được xác nhận từng loại chỉ định/kết quả; nhập hộ và điều chỉnh xử lý thế nào? | Ma trận thẩm quyền, trạng thái, phạm vi xác nhận |
| Bộ phận cấp phát | Đầu vào nào hợp lệ, điểm nào ghi nhận thực cấp và xử lý chênh lệch? | Luồng yêu cầu, xác nhận cần thiết, thực cấp và đối chiếu |
| Tài chính và bảo hiểm | Khi thay đổi dịch vụ, ai chốt phí, hoàn tiền và trách nhiệm các bên? | Phân bổ tiền, luồng phê duyệt, nguồn đối chiếu giao dịch |
| Quản trị quyền và phụ trách bảo vệ dữ liệu | Ai được xem, sửa, xuất, cấp quyền; khi nào quyền hết hiệu lực? | Ma trận dữ liệu–hành động–phạm vi và yêu cầu nhật ký |

Không để một người đại diện hành chính trả lời thay toàn bộ thẩm quyền chuyên môn. Điểm chưa được đúng chủ sở hữu xác nhận cần được ghi rõ là **chưa chốt**, kèm người cần phản hồi, thay vì biến thành giả định im lặng trong đặc tả.

### 9.2. Ví dụ tiêu chí nghiệm thu vận hành

Các tiêu chí sau kiểm tra quyền và dữ liệu, không kiểm tra tính đúng đắn của quyết định chuyên môn:

| Mã | Điều kiện và hành động kiểm thử | Kết quả mong đợi |
|---|---|---|
| AC-01 | Hai yêu cầu mới cùng chiếm khung công suất 1 | Không vượt công suất; yêu cầu không thành công nhận trạng thái rõ ràng; không lộ dữ liệu lịch người khác |
| AC-02 | Lễ tân thử xác nhận chỉ định bằng giao diện hoặc API | Bị từ chối; chỉ định không đổi trạng thái; không sinh sự kiện xác nhận thành công |
| AC-03 | Tài khoản bị thu hồi quyền sau khi mở bản nháp rồi mới bấm xác nhận | Kiểm tra quyền tại thời điểm ghi nhận và từ chối hành động nếu không còn quyền |
| AC-04 | Người dùng đề nghị gộp hai hồ sơ chỉ vì trùng tên, số liên hệ | Chỉ tạo yêu cầu kiểm tra; không tự gộp hoặc chuyển các lượt sang hồ sơ khác |
| AC-05 | Gộp được phê duyệt và hoàn thành theo quy trình giả lập | Giữ được mã nguồn, liên kết trước/sau, các lượt riêng và người chịu trách nhiệm |
| AC-06 | Hủy chỉ định đã thu tiền nhưng chưa có phê duyệt hoàn | Không tạo trạng thái “đã hoàn tiền”; yêu cầu tài chính được theo dõi riêng |
| AC-07 | Gửi lại mã yêu cầu hoàn sau khi mất phản hồi | Trả/đối chiếu giao dịch cũ, không tạo thêm lần chi; không vượt tổng được duyệt |
| AC-08 | Thu ngân hoặc quản trị kỹ thuật thử sửa kết quả đã phát hành | Không sửa được nội dung bằng quyền vận hành thông thường; hướng đến quy trình điều chỉnh phù hợp |
| AC-09 | Phiên bản dự thảo thay đổi trong khi người xác nhận đang xem bản cũ | Không xác nhận nhầm nội dung mới; yêu cầu tải và xem lại phiên bản hiện hành |
| AC-10 | Phát hành bản điều chỉnh nhưng kênh chuyển giao báo lỗi | Bản có trạng thái phát hành riêng với trạng thái chuyển giao; không đánh dấu đã nhận, có hàng chờ xử lý lỗi |
| AC-11 | Quyền lợi bảo hiểm mới chỉ có kết quả dự kiến | Hiển thị phần tiền dự kiến và trạng thái; không đổi thành đã được chấp thuận hoặc đã nhận tiền |
| AC-12 | Nhân viên chỉ có quyền xem một phần dữ liệu xuất danh sách | Kết quả xuất vẫn tuân thủ cùng phạm vi dữ liệu; không cấp thêm trường nhạy cảm qua chức năng xuất |

### 9.3. Bộ đầu ra tối thiểu của BA cho chủ đề này

Một đặc tả đủ dùng cần nối được các tài liệu sau, không chỉ có sơ đồ luồng tổng quát:

- Danh sách đối tượng và các quan hệ định danh, lịch, lượt, chỉ định, kết quả, giao dịch, quyền lợi.
- Ma trận quyết định: ai đề nghị, xác minh, xác nhận, thực hiện và đối chiếu; ai phê duyệt chính ma trận đó.
- Mô hình trạng thái riêng cho từng đối tượng, điều kiện chuyển và tác động liên quan.
- Ma trận quyền xem–sửa–xác nhận–phát hành–xuất theo phạm vi dữ liệu.
- Yêu cầu lịch sử, phiên bản, xử lý đồng thời và gửi lại yêu cầu không gây lặp giao dịch.
- Quy tắc viện phí và phân bổ trách nhiệm từng bên, tách dự kiến, xác nhận và dòng tiền.
- Bộ dữ liệu giả lập và tiêu chí nghiệm thu cho các đường thuận, sai quyền, thiếu dữ kiện và ngoại lệ.

## Sản phẩm mẫu: đặc tả đầu-cuối hủy dịch vụ đã thu tiền

### Bối cảnh và đầu vào đã chốt trong mô hình

Đây là diễn tiến hoàn chỉnh của **ca C**, không phải ca mới để cộng tiền. `ORD-C1` thuộc `ENC-C1` và đúng hồ sơ giả lập `PAT-C1`; phí `FEE-C1` là 300.000 đồng, đã thu đủ qua `PAY-C1`; không có bảo hiểm hoặc bên bảo lãnh. Trạng thái trước hủy là chờ thực hiện. Quy tắc mô phỏng `POL-C1-v1` cho phép điều chỉnh toàn bộ phí và hoàn toàn bộ tiền khi trạng thái chưa thực hiện được kiểm tra lại và hai phê duyệt cần thiết đã có hiệu lực.

Vai trò giả lập: `NV-TN` lập yêu cầu; `NV-CM` được phân công xác nhận hủy dịch vụ; `NV-TC` duyệt tác động tài chính; `NV-THU` thực hiện hoàn trong hạn mức được duyệt. Đây là phân công riêng của bài tập, không xác lập thẩm quyền hành nghề ngoài thực tế. Không đưa nội dung chỉ định hay lý do chuyên môn vào ví dụ.

### Bộ đầu ra hoàn chỉnh cho bàn giao thiết kế

**1. Quy tắc nghiệp vụ và điểm kiểm soát**

| Mã | Quy tắc được đặc tả | Dữ kiện/bằng chứng phải giữ |
|---|---|---|
| BR-C1 | `NV-TN` được tạo `CAN-C1`, nhưng không được tự xác nhận hủy hoặc duyệt hoàn | Người lập, lý do vận hành, mã chỉ định/lượt và phiên bản đang xem |
| BR-C2 | Trước khi `NV-CM` xác nhận, kiểm tra lại quyền, liên kết và trạng thái thực hiện; chỉ áp dụng luồng giả lập khi vẫn chưa thực hiện | Phiên bản chỉ định, xác nhận trạng thái từ đơn vị thực hiện, người xác nhận và thời điểm |
| BR-C3 | Hủy chỉ định không tự tạo giao dịch hoàn. `NV-TC` phải duyệt `FIN-C1` liên kết `CAN-C1`: điều chỉnh phí −300.000 đồng và hạn mức hoàn 300.000 đồng | Căn cứ chính sách `POL-C1-v1`, khoản phí gốc, người duyệt, tổng được duyệt |
| BR-C4 | Hạn mức có thể lập hoàn mới = 300.000 − tổng hoàn thành công − tổng đang xử lý/chưa rõ kết quả; cùng một giao dịch không bị đếm vào hai nhóm | Mã yêu cầu duy nhất, tham chiếu giao dịch và trạng thái đối chiếu |
| BR-C5 | Gửi lại cùng mã yêu cầu và cùng nội dung trả về giao dịch đã có; cùng mã nhưng đổi số tiền phải bị từ chối để đối chiếu | Mã yêu cầu, số tiền, giao dịch đích và phản hồi đã lưu |
| BR-C6 | Chỉ đánh dấu hoàn thành khi nguồn đối chiếu được duyệt xác nhận; không xóa `PAY-C1`, phí gốc hoặc phê duyệt trước đó | Bằng chứng giao dịch, người đối chiếu, lịch sử chuyển trạng thái |

**2. Sổ diễn tiến và kết quả mong đợi**

| Bước | Người/hệ thống ghi nhận | Đầu ra trạng thái và số tiền |
|---|---|---|
| 1 | `NV-TN` tạo `CAN-C1` | Chỉ định vẫn chờ thực hiện; phí 300.000; đã thu 300.000; hoàn 0 |
| 2 | Đơn vị thực hiện xác nhận chưa bắt đầu; `NV-CM` kiểm tra lại và chấp thuận hủy đúng phiên bản | `ORD-C1` đã hủy; `CAN-C1` có xác nhận; tài chính còn chờ xử lý, chưa ghi đã hoàn |
| 3 | `NV-TC` duyệt `FIN-C1`, hệ thống ghi điều chỉnh `ADJ-C1` | Phí gốc 300.000 và điều chỉnh −300.000 cùng còn truy được; phí ròng 0; hạn mức hoàn 300.000; thực hoàn vẫn 0 |
| 4 | `NV-THU` gửi `REF-C1-A` số tiền 100.000 | Nếu mất phản hồi: giữ đang xác minh, giữ chỗ hạn mức 100.000, phần có thể lập hoàn mới tối đa 200.000 |
| 5 | Gửi lại `REF-C1-A` cùng nội dung, rồi đối chiếu nguồn giao dịch | Chỉ có một lần chi 100.000; khi xác nhận thành công: thực hoàn 100.000, phần còn lại 200.000, không cộng lại lần gửi lặp |
| 6 | `NV-THU` lập `REF-C1-B` 200.000; nhận bằng chứng thành công và đối chiếu | Tổng hoàn thành công 300.000; không còn giao dịch chờ; hạn mức còn 0; tiền thực giữ lại từ người bệnh = 300.000 − 300.000 = 0 |
| 7 | Tài chính đối chiếu và đóng yêu cầu | Phí ròng 0; người bệnh chịu 0; bảo hiểm chịu 0 do không có trong ca; `CAN-C1` và `FIN-C1` hoàn tất, mọi bản ghi gốc còn nguyên |

Mỗi bước có mã sự kiện, đối tượng/phiên bản, người thao tác, quyền được kiểm tra, trạng thái trước/sau, thời điểm và tham chiếu bằng chứng. Chỉ người được giao việc tương ứng mới xem phần bằng chứng cần thiết; nhật ký vận hành không chứa toàn bộ nội dung kết quả của người bệnh.

**3. Tiêu chí nghiệm thu Given–When–Then**

| Mã | Given: đã có | When: thao tác | Then: quan sát được |
|---|---|---|---|
| SC-01 | `NV-TN` chỉ có quyền lập yêu cầu | Gọi chức năng xác nhận hủy bằng giao diện hoặc API | Từ chối; chỉ định không đổi; ghi sự kiện bị từ chối theo chính sách |
| SC-02 | `CAN-C1` được xác nhận hủy nhưng chưa có `FIN-C1` được duyệt | Thử gửi hoàn 300.000 | Không phát sinh lệnh chi; yêu cầu tài chính vẫn chờ đúng người duyệt |
| SC-03 | `FIN-C1` được duyệt 300.000, `REF-C1-A` 100.000 chưa rõ kết quả | Gửi lại đúng mã và nội dung | Trả trạng thái giao dịch cũ; không chi thêm và không trừ hạn mức thêm lần nữa |
| SC-04 | Đã hoàn 100.000, không còn giao dịch chờ | Lập hoàn mới 200.001 | Từ chối vượt mức vì chỉ còn 200.000; khoản đã hoàn và phê duyệt không bị sửa |
| SC-05 | Chỉ định vừa được đơn vị thực hiện cập nhật sang đã bắt đầu | Người xác nhận dùng màn hình cũ để chấp thuận theo điều kiện chưa thực hiện | Không áp dụng luồng hoàn toàn bộ dựa trên dữ kiện cũ; chuyển đầu mối có thẩm quyền đánh giá lại |
| SC-06 | Hai khoản hoàn 100.000 và 200.000 đã thành công | Đóng yêu cầu và truy vết `PAY-C1` | Phí ròng 0, thực hoàn 300.000, không tạo khoản phải thu người bệnh/bảo hiểm; truy đủ phí gốc, điều chỉnh và hai giao dịch hoàn |

### Vì sao chọn thiết kế này và xử lý ngoại lệ ra sao?

1. **Tách phê duyệt chuyên môn và tài chính:** Giữ quan hệ `CAN-C1` → `FIN-C1` nhưng không cho một nút hủy vượt hai phạm vi quyền. Quyết định hủy dịch vụ và cho phép chi tiền có căn cứ, người chịu trách nhiệm khác nhau.
2. **Giữ phí gốc và giao dịch gốc:** Một khoản điều chỉnh liên kết rõ ràng giải thích được vì sao đã thu 300.000 nhưng phí cuối cùng bằng 0; xóa phiếu thu sẽ làm mất đối chiếu.
3. **Giữ hạn mức cho giao dịch chưa rõ kết quả:** Tránh khoản hoàn đang đi trên kênh thanh toán bị hiểu nhầm là chưa chi. Hệ thống chỉ giải phóng phần giữ khi có bằng chứng kết quả cuối phù hợp, không tự đặt lại về 0 sau hết thời gian chờ.
4. **Kiểm tra lại phiên bản và quyền lúc ghi:** Khi trạng thái thực hiện đổi hoặc quyền người duyệt bị thu hồi, dữ kiện màn hình cũ không đủ để chấp thuận. Ngoại lệ là một hồ sơ chờ đánh giá lại, không phải lời khuyên có nên hủy dịch vụ hay số tiền phải hoàn trong thực tế.

## Lỗi thường gặp và cách sửa

| Biểu hiện/cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Cho quản trị viên xác nhận mọi kết quả vì có quyền sửa dữ liệu | Gộp quyền kỹ thuật với thẩm quyền nội dung; không xác định được người chịu trách nhiệm | Sai: quyền quản trị ⇒ xác nhận. Đúng: người được phân công xác nhận loại kết quả trong đơn vị; kiểm tra lại quyền khi ghi |
| Dùng chung tài khoản khi người nhập hộ ghi chỉ định | Mất dấu người nhập và người xác nhận; không chứng minh ai đã quyết định | Lưu hai danh tính riêng; chỉ người có quyền xác nhận đăng nhập và xác nhận bản họ đã xem |
| Thấy tên và số liên hệ giống nhau là tự gộp hồ sơ, gộp luôn lượt | Nhầm dấu hiệu nghi trùng với bằng chứng cùng người; mất liên kết từng lần phục vụ | Tạo hàng chờ xác minh, có người duyệt và phương án liên kết; giữ `ENC-B1` và `ENC-B2` là hai lượt riêng |
| Xác nhận chỉ định bằng phiên bản mới nhất dù người duyệt đang xem bản cũ | Không kiểm tra phiên bản đã xem; xác nhận bị gắn vào nội dung chưa xem | Gửi phiên bản mong đợi và đối chiếu lúc ghi; khác phiên bản thì yêu cầu tải, xem và xác nhận lại |
| Hủy dịch vụ là xóa khoản thu hoặc lập hoàn ngay | Gộp trạng thái dịch vụ, phí và dòng tiền; dễ hoàn sai hoặc vượt số được duyệt | Giữ thu gốc, tạo điều chỉnh phí và yêu cầu hoàn riêng; kiểm tra hạn mức gồm cả khoản chưa rõ kết quả |
| Sửa trực tiếp kết quả đã phát hành rồi báo đã gửi lại | Mất bản cũ và không biết bên nhận đã có phiên bản nào | Tạo phiên bản điều chỉnh liên kết bản gốc, xác nhận đúng người; theo dõi riêng phát hành, gửi, nhận và đọc |
| Cộng bảo hiểm dự kiến 800.000 vào cột đã thu hoặc chuyển mọi khoản từ chối sang người bệnh | Nhầm ước tính trách nhiệm với tiền thực nhận; phát sinh yêu cầu thu không có căn cứ | Tách dự kiến, xác nhận và giao dịch; khoản chưa rõ giữ chờ phân bổ có đầu mối, không tự gán người bệnh |

## Bài thực hành

### Dữ kiện chung

Mọi mã và dữ liệu dưới đây đều là giả lập. **Bốn ca độc lập, không cộng dồn tiền hoặc trạng thái giữa các ca.** Chỉ dùng thông tin vận hành, không có chỉ số kết quả, tên thuốc hay nội dung chẩn đoán.

| Ca | Đối tượng và dữ kiện | Quy tắc giả định đã được cơ sở trong bài tập duyệt |
|---|---|---|
| A: Trùng lịch | Tài nguyên `ROOM-09`; khung 09:00–09:20 ngày 15/04/2030. Hai yêu cầu `REQ-A1`, `REQ-A2` cùng đặt khung này | Công suất của khung là 1. Không tự cho phép vượt công suất. Giữ chỗ còn hiệu lực phải được tính vào công suất |
| B: Hồ sơ nghi trùng | `PAT-B1`, `PAT-B2` có cùng tên hiển thị “Người bệnh mô phỏng B”, cùng số liên hệ giả lập; `ENC-B1` thuộc hồ sơ thứ nhất, `ENC-B2` thuộc hồ sơ thứ hai | Trùng tên và số liên hệ chỉ tạo ứng viên kiểm tra. Người quản lý định danh được giao quyền mới được xác nhận gộp sau khi đủ bằng chứng theo quy trình |
| C: Hủy dịch vụ đã thu tiền | `ORD-C1` thuộc `ENC-C1`; phí `FEE-C1` là 300.000 đồng; đã thu đúng 300.000 đồng qua `PAY-C1`; không có bên bảo hiểm trong ca | Dịch vụ chưa bắt đầu thực hiện theo trạng thái đã được đơn vị thực hiện xác nhận. Nếu người có quyền xác nhận hủy dịch vụ và người có quyền tài chính duyệt hoàn toàn bộ thì khoản hoàn được phép là 300.000 đồng |
| D: Điều chỉnh kết quả | `RES-D1` phiên bản 1 thuộc `ORD-D1`, đã được xác nhận và phát hành; có yêu cầu điều chỉnh `COR-D1` | Bản đã phát hành không được ghi đè. Nội dung điều chỉnh chỉ có hiệu lực sau xác nhận đúng thẩm quyền; phải giữ được lịch sử và các trạng thái chuyển giao |

### Bài 1: Ca A, giới hạn điều phối lịch

Hai nhân viên đồng thời mở màn hình và đều thấy khung `ROOM-09` còn trống. Dùng đúng công suất, ngày và khung giờ ở bảng dữ kiện.

**Đầu ra:** Viết ba tiêu chí nghiệm thu: (1) hai yêu cầu đồng thời chỉ tạo được một giữ chỗ/xác nhận hợp lệ; (2) thông điệp và lựa chọn cho yêu cầu không thành công, không lộ danh tính người khác; (3) gửi lại cùng mã yêu cầu không tạo lịch mới. Chỉ ra đầu mối xử lý yêu cầu vượt công suất. Không dùng thanh toán hay suy đoán chuyên môn để tự chọn người được ưu tiên.

### Bài 2: Ca B, gộp hồ sơ nhưng không nhập nhầm quyết định

Dùng `PAT-B1`, `PAT-B2`, `ENC-B1`, `ENC-B2` trong bảng. Trong lúc một người đề nghị gộp, người khác đang chuẩn bị xác nhận chỉ định thuộc hồ sơ nguồn.

**Đầu ra:** Lập bảng tối thiểu bốn dòng gồm dữ kiện cần xác minh, người xác nhận, liên kết trước/sau và bằng chứng cần giữ. Thêm một quy tắc xử lý hai thao tác đồng thời để không gắn xác nhận vào hồ sơ đích mà người xác nhận chưa xem. Không tự kết luận hai hồ sơ cùng người từ tên và số liên hệ.

### Bài 3: Ca C, hủy đã thu tiền và ngăn hoàn lặp

Dùng riêng `ORD-C1`, `FEE-C1`, `PAY-C1` với 300.000 đồng đã thu, không có bảo hiểm. Trong nhánh này đã đủ phê duyệt cho phép hoàn toàn bộ. Đã hoàn thành công 100.000 đồng; ở thời điểm tính không còn giao dịch hoàn nào khác đang xử lý.

**Đầu ra:** Vẽ/lập bảng riêng bốn trạng thái của dịch vụ, khoản phí, tiền đã thu và yêu cầu hoàn. Tính phần còn có thể lập hoàn. Viết quy tắc nếu yêu cầu hoàn 100.000 đồng trước đó được gửi lại vì mất phản hồi. Thêm trường hợp một khoản hoàn mới 100.000 đồng đang xử lý: phần hạn mức còn lại bao nhiêu và cần bằng chứng gì trước khi ghi đã hoàn? Không đưa số tiền của ví dụ bảo hiểm vào ca này.

### Bài 4: Ca D, thiết kế điều chỉnh và chuyển giao có lưu vết

`RES-D1` phiên bản 1 thuộc `ORD-D1` đã phát hành; `COR-D1` là yêu cầu điều chỉnh. Người có thẩm quyền đang mở bản dự thảo phiên bản 2, nhưng một người khác vừa sửa chính bản nháp đó. Kênh chuyển giao bản mới sau này có thể báo đã gửi mà chưa có xác nhận nhận.

**Đầu ra:** Lập chuỗi trạng thái từ đề nghị, nháp điều chỉnh, xác nhận đến phát hành; nêu tối thiểu các tham chiếu giữ phiên bản 1 và người xác nhận phiên bản mới. Viết điều kiện chặn xác nhận nhầm nội dung mới; phân biệt bằng chứng phát hành, gửi và nhận, cùng đầu mối xử lý chuyển giao lỗi. Không tự soạn nội dung điều chỉnh chuyên môn.

Không tự quyết định nội dung chuyên môn của ca C hoặc D. Đầu ra cần là điều kiện vận hành, trạng thái, người chịu trách nhiệm và dấu vết để kiểm chứng.

## Đáp án gợi ý

<details>
<summary>Mở đáp án Bài 1–4 sau khi tự giải</summary>

### Bài 1, Ca A: kiểm tra tại thời điểm giữ chỗ hoặc xác nhận

Hai màn hình cùng hiển thị “còn trống” không tạo ra hai suất hợp lệ. Hệ thống phải kiểm tra và ghi nhận việc chiếm công suất như một thao tác nhất quán. Với hai yêu cầu mới trong ca này, chỉ một yêu cầu được giữ chỗ hoặc xác nhận thành công trong cùng khung công suất 1.

Yêu cầu còn lại nhận trạng thái không đặt được khung vừa chọn và lựa chọn xử lý như chọn khung khác hoặc vào hàng chờ theo chính sách. Không trả thông báo đặt thành công rồi trông chờ lễ tân phát hiện trùng sau đó. Thông báo không cần tiết lộ danh tính người đang giữ chỗ.

Yêu cầu vượt công suất phải đi đúng đầu mối được giao quyền; không tự bật cấu hình công suất 2. Nếu quy trình không có ngoại lệ được duyệt thì hệ thống không tạo ngoại lệ. Gửi lại cùng yêu cầu sau lỗi kết nối phải trả lại trạng thái đã có, không tự tạo thêm lịch mới.

### Bài 2, Ca B: nghi trùng không phải đã xác nhận cùng người

Dữ liệu đã cho chưa đủ để gộp. Cần đầu mối quản lý định danh xác minh căn cứ cùng người từ nguồn được quy trình cho phép, đối chiếu trường định danh còn thiếu/mâu thuẫn và ghi người đã kiểm tra; không thu thập thêm dữ liệu nhạy cảm ngoài nhu cầu xác minh. Hệ thống có thể tạo yêu cầu kiểm tra kèm hai mã hồ sơ, nhưng không tự chọn hồ sơ đích chỉ vì hồ sơ đó mới hơn.

Sau khi người có quyền xác nhận đủ căn cứ theo quy trình, phương án gộp cần chỉ rõ:

- Hồ sơ nào là hồ sơ chính; mã cũ được lưu và tra cứu/điều hướng thế nào.
- Mỗi lượt, chỉ định, kết quả và giao dịch sẽ liên kết ra sao; giữ được nguồn gốc trước gộp.
- Hai lượt `ENC-B1`, `ENC-B2` vẫn là hai đối tượng riêng, không tự gộp thành một lượt hoặc xóa một lượt.
- Dữ liệu mâu thuẫn được giữ để xử lý theo trường, không âm thầm lấy “giá trị mới nhất”.
- Ai xác nhận, ai thực hiện, thời điểm, căn cứ và các liên kết trước/sau.
- Nếu phát hiện gộp sai, yêu cầu khắc phục do ai tiếp nhận và được xử lý theo quy trình nào; không hứa có thể đảo ngược bằng một nút nếu chưa đánh giá tác động.

Với xử lý đồng thời, cần phát hiện dữ liệu đã thay đổi và kiểm tra lại liên kết trước khi ghi nhận gộp hoặc xác nhận chỉ định. Có thể chặn tạm thao tác bị ảnh hưởng hoặc yêu cầu tải lại theo thiết kế đã duyệt. Không tự gắn một quyết định mới vào hồ sơ đích khác với hồ sơ người xác nhận vừa xem. Quy trình bảo đảm hoạt động phục vụ liên quan vẫn được đầu mối có trách nhiệm điều phối, thay vì khóa tùy tiện toàn bộ hồ sơ vô thời hạn.

### Bài 3, Ca C: hủy chuyên môn và hoàn tiền là hai chuỗi trạng thái

Một luồng phù hợp với giả định của ca:

```mermaid
flowchart TD
    A["Yêu cầu hủy ORD-C1"] --> B["Đơn vị thực hiện xác minh trạng thái hiện tại"]
    B --> C["Người có quyền chuyên môn xác nhận hủy"]
    C --> D["Tài chính lập phương án điều chỉnh FEE-C1"]
    D --> E["Người có quyền tài chính duyệt tiền và phương thức hoàn"]
    E --> F["Thực hiện hoàn và chờ phản hồi giao dịch"]
    F --> G{"Có bằng chứng kết quả cuối?"}
    G -->|Chưa| H["Chờ xác minh, giữ hạn mức, không chi lặp"]
    H --> G
    G -->|Có| I["Đối chiếu và ghi tiền thực hoàn theo kết quả"]
```

Tên trạng thái có thể khác theo cơ sở. Điểm bắt buộc của mô hình là biết hủy điều gì, dựa trên trạng thái nào và ai xác nhận tác động tiền. Nếu dịch vụ bắt đầu trong lúc yêu cầu hủy đang chờ, dữ kiện “chưa thực hiện” đã cũ; không áp dụng máy móc phương án hoàn theo dữ kiện đó.

Theo dữ kiện ca C, sau khi các xác nhận cần thiết cho phép hoàn toàn bộ:

Trạng thái tại mốc đã hoàn 100.000 đồng, không còn khoản chờ:

| Đối tượng | Trạng thái/số tiền riêng | Vì sao cần giữ riêng |
|---|---|---|
| Dịch vụ ORD-C1 | Đã hủy theo xác nhận có thẩm quyền | Không tự chứng minh đã chi hoàn |
| Khoản phí FEE-C1 | Phí gốc 300.000, điều chỉnh được duyệt −300.000, phí ròng 0 | Giữ căn cứ giá trước/sau thay vì xóa phí gốc |
| Giao dịch thu PAY-C1 | Đã thu 300.000, còn truy được | Thu thành công là lịch sử dòng tiền, không đổi thành chưa thu khi hủy |
| Yêu cầu hoàn | Được duyệt tổng 300.000, thực hoàn 100.000, còn 200.000 | Phân biệt hạn mức được duyệt với giao dịch đã hoàn thành |

- Tiền đã thu: **300.000 đồng**.
- Tổng được duyệt hoàn: **300.000 đồng**.
- Nếu đã hoàn thành công 100.000 đồng và không có giao dịch hoàn nào khác đang chờ, phần còn có thể lập hoàn: **200.000 đồng**.
- Nếu sau khoản hoàn thành công 100.000 đồng lại có một khoản hoàn mới 100.000 đồng đang xử lý, phần còn có thể lập hoàn mới là **100.000 đồng**: 300.000 − 100.000 − 100.000. Cần tính khoản đang chờ khi ngăn hoàn vượt mức; không coi “chưa thành công” là chắc chắn chưa chi.

Gửi lại cùng mã yêu cầu hoàn phải liên kết giao dịch cũ để đối chiếu, không tạo lần chi mới. Khi chưa biết kết quả giao dịch, giữ trạng thái cần xác minh; chỉ đánh dấu đã hoàn khi có bằng chứng hoàn thành theo nguồn đối chiếu được duyệt. Lịch sử thu ban đầu không bị xóa để làm số dư bằng không.

Ca này không có bảo hiểm. Không đưa các số 800.000 đồng hoặc 400.000 đồng của ví dụ ở mục 8 vào ca C.

### Bài 4, Ca D: điều chỉnh bằng phiên bản và thông báo có bằng chứng

`RES-D1` phiên bản 1 phải còn truy được với nội dung, người xác nhận và trạng thái phát hành trước đó. `COR-D1` tạo một quy trình điều chỉnh có lý do, phạm vi thay đổi và bản dự thảo mới. Người có thẩm quyền xác nhận nội dung mới trước khi bản này được phát hành theo quy trình.

Sau phát hành, bản hiện hành và bản đã được thay thế phải phân biệt rõ. Nếu phiên bản 2 còn nháp thì không được trình bày nó như kết quả đã được xác nhận. Lịch sử phải nối phiên bản 1, yêu cầu điều chỉnh và phiên bản 2, đồng thời biết phiên bản nào đã được gửi ở mỗi thời điểm.

Nếu bản dự thảo đã đổi kể từ lúc người xác nhận mở màn hình, không gắn xác nhận của họ cho nội dung mới chưa được xem. Yêu cầu kiểm tra lại phiên bản rồi xác nhận lại theo thiết kế.

Cơ sở cần xác nhận các bên phải nhận thông tin điều chỉnh, kênh gửi, nội dung thông báo được phép và cách theo dõi chưa chuyển giao được. Hệ thống ghi trạng thái gửi và nhận theo bằng chứng thực tế. “Gửi thành công” không đủ để ghi “bên nhận đã đọc” hoặc “đã xử lý tác động chuyên môn”. Việc đánh giá tác động chuyên môn thuộc người có thẩm quyền, không do thuật toán thông báo tự kết luận.

Chuỗi trạng thái đề xuất: COR-D1 được tiếp nhận → phiên bản 2 ở nháp điều chỉnh → đã xác nhận đúng nội dung/phiên bản → đã phát hành; sau đó theo dõi gửi, nhận riêng. Nhân sự phụ trách phát hành theo phân công tiếp nhận lỗi chuyển giao, xác minh kênh và gửi lại đúng phiên bản cho đúng bên được phép; chưa có bằng chứng nhận thì giữ chờ chuyển giao, không tự ghi đã nhận.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao người nhập chỉ định và người xác nhận chỉ định cần được ghi riêng dù dùng cùng màn hình?
2. Một lịch hẹn được đánh dấu đã đến có chứng minh lượt khám đã có chỉ định hợp lệ không? Vì sao?
3. Vì sao người có quyền xem kết quả không mặc nhiên có quyền xác nhận hoặc xuất hàng loạt kết quả?
4. Nhật ký ghi đủ người sửa có làm hợp lệ thao tác sửa trái quyền trên kết quả đã phát hành không?
5. Nếu quyền xác nhận bị thu hồi sau khi mở màn hình, hệ thống cần quyết định ở thời điểm nào và theo dữ kiện nào?
6. Vì sao bảo hiểm dự kiến chịu 800.000 đồng không đồng nghĩa cơ sở đã nhận 800.000 đồng?
7. Nếu thiếu người có thẩm quyền xác nhận, điều kiện nào ngăn cơ chế ngoại lệ trở thành một cửa bỏ qua kiểm soát?

<details>
<summary>Mở đáp án câu hỏi tự kiểm tra 1–7</summary>

1. **Hai hành động có trách nhiệm khác nhau.** Người nhập ghi dữ liệu theo phân công; người xác nhận chấp thuận nội dung trong phạm vi thẩm quyền. Giữ hai danh tính và đúng phiên bản giúp truy lại quyết định thay vì quy trách nhiệm nhầm cho người nhập hộ.
2. **Không.** Đã đến là một trạng thái điều phối của lịch. Lượt khám và chỉ định là đối tượng riêng; chỉ định chỉ có hiệu lực khi thỏa điều kiện và được đúng người xác nhận, không kế thừa xác nhận từ lịch.
3. **Vì phạm vi dữ liệu và hành động khác nhau.** Quyền xem không trao quyền ra quyết định hay sao chép cả tập dữ liệu. Cần kiểm soát riêng loại hành động, đơn vị, đối tượng và phân công đang hiệu lực.
4. **Không.** Nhật ký giúp phát hiện và truy xét, không tạo thẩm quyền. Hệ thống vẫn phải chặn sửa trực tiếp và dùng quy trình điều chỉnh có phiên bản, xác nhận hợp lệ và bằng chứng phát hành.
5. **Tại thời điểm ghi nhận quyết định.** Phải kiểm tra quyền đang hiệu lực, phân công và phiên bản thực tế lúc đó. Nếu không còn quyền, không chuyển trạng thái dù nút vẫn hiện trên màn hình cũ.
6. **Vì ước tính phân bổ không phải giao dịch tiền.** 800.000 đồng là trách nhiệm dự kiến trong ví dụ hợp đồng giả lập; cần trạng thái chấp thuận và nguồn đối chiếu tiền riêng trước khi ghi đã nhận. Phần chưa xác nhận không tự chuyển cho người bệnh.
7. **Ngoại lệ phải được cho phép theo quy trình có chủ sở hữu và phạm vi rõ.** Ghi người duyệt, lý do, thời hạn, đối tượng, bằng chứng và bước rà soát sau đó; không tự trao quyền chuyên môn qua tài khoản kỹ thuật. Nếu chưa có quy trình được duyệt thì giữ chờ đúng đầu mối thay vì bỏ xác nhận.

</details>

## Checklist nghiệm thu

- [ ] Ma trận phân công đã được đúng chủ sở hữu xác nhận; mỗi hành động đề nghị, xác minh, xác nhận, thực hiện và đối chiếu có đầu mối rõ.
- [ ] Hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định và kết quả có mã riêng; kiểm thử hủy/gộp một đối tượng không tự làm biến mất đối tượng liên quan.
- [ ] Hai yêu cầu đồng thời trên khung công suất 1 không tạo hai chỗ hợp lệ; gửi lại yêu cầu không tạo lịch trùng.
- [ ] Trùng tên/số liên hệ chỉ đưa hồ sơ vào hàng chờ kiểm tra; gộp được duyệt giữ mã nguồn, liên kết trước/sau và các lượt riêng.
- [ ] Người nhập hộ và người xác nhận được ghi riêng; không có tài khoản dùng chung để thay bước xác nhận.
- [ ] Giao diện, API, xuất dữ liệu và tác vụ nền kiểm tra cùng phạm vi quyền; thu hồi quyền khi đang mở màn hình vẫn chặn hành động lúc ghi.
- [ ] Xác nhận gắn đúng nội dung và phiên bản đã xem; xung đột phiên bản yêu cầu xem lại, không tự gắn xác nhận sang bản mới.
- [ ] Hủy dịch vụ không tự ghi đã hoàn; khoản phí gốc, khoản điều chỉnh, phê duyệt hoàn và giao dịch thực tế truy được riêng.
- [ ] Hạn mức hoàn tính cả khoản thành công và khoản chưa rõ kết quả; gửi lại cùng mã không phát sinh lần chi thứ hai.
- [ ] Điều chỉnh kết quả giữ bản phát hành cũ, lý do và người xác nhận bản mới; trạng thái gửi/nhận chỉ được ghi theo bằng chứng tương ứng.
- [ ] Phân bổ viện phí thể hiện từng bên và khoản chờ phân bổ; tách dự kiến, đã xác nhận, đã thu/nhận và đã hoàn, không gán khoản chưa rõ sang người bệnh.
- [ ] Nhật ký và bằng chứng có quyền xem riêng, không chứa dữ liệu chuyên môn không cần thiết; kiểm thử ngoại lệ không tự tạo quyền quyết định chuyên môn.

## 10. Điểm cần nhớ

Ranh giới vận hành không được xác định chỉ bằng tên phòng ban hay danh sách màn hình. Nó được xác định bằng **đối tượng, hành động, trạng thái, người có quyền và bằng chứng xác nhận**.

Hồ sơ người bệnh không phải lịch hẹn; lịch hẹn không phải lượt khám; chỉ định không phải kết quả; có khoản thu không chứng minh dịch vụ đã thực hiện. Quyền ghi nhận không phải quyền quyết định chuyên môn, và quyền quản trị hệ thống không thay thế bất kỳ xác nhận nghiệp vụ nào.

BA làm tốt khi hệ thống điều phối đúng, không để thao tác hành chính vượt ranh giới chuyên môn, không mất lịch sử khi điều chỉnh và không che khuất bên nào đang chịu phần viện phí nào. Những nội dung chưa được chủ sở hữu có thẩm quyền xác nhận phải tiếp tục được thể hiện là chưa chốt.

## Tài liệu tham khảo

Các nguồn dưới đây là tài liệu mô hình dữ liệu và bảo mật chính thức của HL7 FHIR R5, dùng đối chiếu cấu trúc nghiệp vụ, không xác lập thẩm quyền hành nghề, mức hưởng bảo hiểm hoặc quy trình điều trị tại Việt Nam. Ma trận vai trò và mọi số tiền trong bài là giả lập; cơ sở cần đối chiếu quy chế và yêu cầu pháp lý áp dụng trước triển khai.

1. [HL7 FHIR R5 – Security](https://hl7.org/fhir/R5/security.html). Tra cứu mục General Considerations và Authorization/Access Control để phân biệt xác thực, quyết định cho phép hành động và nhật ký; FHIR không tự thay hệ thống phân quyền của cơ sở.
2. [HL7 FHIR R5 – Provenance](https://hl7.org/fhir/R5/provenance.html). Tra cứu Scope and Usage, Boundaries and Relationships để mô tả nguồn gốc, người tham gia và hoạt động tạo/sửa/ký gắn với phiên bản tài nguyên.
3. [HL7 FHIR R5 – AuditEvent](https://hl7.org/fhir/R5/auditevent.html). Tra cứu Background and Context về sự kiện kiểm soát truy cập, trách nhiệm tác nhân, tính toàn vẹn và phạm vi tiếp cận nhật ký; phân biệt với nguồn gốc nội dung trong Provenance.
4. [HL7 FHIR R5 – DiagnosticReport](https://hl7.org/fhir/R5/diagnosticreport.html). Tra cứu Boundaries and Relationships cùng các trường `status`, `basedOn`, `resultsInterpreter` để đối chiếu liên kết chỉ định–kết quả, trạng thái và bên chịu trách nhiệm nội dung; không dùng để suy ra ai được hành nghề tại một cơ sở cụ thể.
