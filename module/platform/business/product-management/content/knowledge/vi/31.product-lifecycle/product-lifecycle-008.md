# Lập kế hoạch ngừng tính năng, hết hỗ trợ và thay thế sản phẩm

> **Trọng tâm bài học:** Lập kế hoạch kết thúc giải pháp cũ như một chương trình chuyển đổi công việc, dữ liệu và cam kết với người dùng, không chỉ là một ngày tắt hệ thống. **Nguyên tắc cốt lõi:** Chỉ đi qua mốc khó đảo ngược khi có bằng chứng đáp ứng điều kiện đã duyệt; tỷ lệ chuyển đổi cao không bù được một phụ thuộc trọng yếu hay sự cố quyền truy cập chưa xử lý.

## Mục tiêu học tập

- Phân biệt ngừng đầu tư, ngừng cấp mới, hết hỗ trợ, ngừng vận hành và xử lý dữ liệu sau ngừng bằng hành vi cụ thể.
- Lập bản đồ đối tượng và phụ thuộc, kể cả tích hợp tự động, người dùng ít hoạt động và dữ liệu lịch sử.
- Thiết kế điều kiện chuyển giai đoạn, kiểm chứng giải pháp thay thế và cơ chế dừng hoặc phục hồi có giới hạn.
- Tính tỷ lệ chuyển đổi đã kiểm chứng với đúng đơn vị, tử số và mẫu số; phát hiện cách báo cáo che khuất nhóm rủi ro.
- Soạn bản quyết định ngừng có trách nhiệm, kế hoạch truyền thông và tiêu chí nghiệm thu sau chuyển đổi.

Một sản phẩm không chỉ cần kế hoạch xây dựng và ra mắt. Khi một tính năng không còn phù hợp, chi phí duy trì vượt giá trị tạo ra hoặc một giải pháp mới đã sẵn sàng, nhóm sản phẩm cần biết cách kết thúc trách nhiệm với giải pháp cũ. Làm tốt việc này giúp giải phóng nguồn lực mà không đẩy chi phí chuyển đổi, mất dữ liệu và gián đoạn công việc sang khách hàng một cách bất ngờ.

Trong quản lý sản phẩm, quyết định ngừng không đồng nghĩa với “xóa phần ít người dùng”. Đó là một thay đổi trong cam kết giá trị: ai sẽ không còn được phục vụ theo cách cũ, họ sẽ hoàn thành công việc bằng cách nào, nhóm phải thực hiện nghĩa vụ nào và bằng chứng gì cho phép đóng hệ thống an toàn.

## 1. Phân biệt những mốc thường bị gộp làm một

| Khái niệm | Điều thực sự thay đổi | Điều không nên tự suy ra |
|---|---|---|
| Ngừng đầu tư phát triển | Không thêm năng lực mới cho phạm vi đã công bố | Không có nghĩa là ngừng sửa lỗi, hỗ trợ hay vận hành ngay |
| Thông báo ngừng dần, hay deprecation | Giải pháp cũ được xác định sẽ rút khỏi sử dụng; người dùng cần chuẩn bị chuyển đổi | Chưa nhất thiết bị khóa truy cập hoặc xóa dữ liệu |
| Ngừng bán, ngừng cấp mới | Không nhận thêm khách hàng hoặc nhu cầu mới vào giải pháp cũ | Khách hàng hiện hữu có thể vẫn được dùng theo điều kiện chuyển tiếp |
| Hết hỗ trợ, hay end of support | Một số hoặc toàn bộ hình thức hỗ trợ đã được định nghĩa kết thúc | Không nhất thiết trùng ngày ngừng vận hành; phạm vi hỗ trợ còn lại phải nói rõ |
| Ngừng vận hành, hay end of life trong kế hoạch này | Giải pháp cũ không còn thực hiện chức năng đã công bố | Không tự động có nghĩa là được xóa toàn bộ dữ liệu |
| Thay thế sản phẩm | Chuyển công việc của khách hàng sang sản phẩm khác, nội bộ hoặc bên ngoài | Không bảo đảm tương đương tính năng, giá, dữ liệu hay quy trình |

Thuật ngữ giữa các tổ chức có thể khác nhau. Vì vậy, kế hoạch phải định nghĩa bằng hành vi cụ thể thay vì chỉ ghi “EOL ngày X”. Ví dụ: từ ngày nào không thể tạo mới, ngày nào chỉ được đọc, ngày nào API ngừng xử lý, khi nào kênh hỗ trợ đóng và dữ liệu được xử lý ra sao.

Một tính năng nhỏ vẫn có thể nằm trên đường đi quan trọng của khách hàng. Ngược lại, một sản phẩm có nhiều người đăng ký nhưng hầu như không tạo ra giá trị có thể không đáng được tiếp tục đầu tư. Đơn vị ra quyết định phải là công việc và sự phụ thuộc bị ảnh hưởng, không chỉ là số lượng màn hình hoặc tài khoản.

## 2. Bắt đầu từ lý do kinh doanh và vấn đề của người dùng

### 2.1. Những lý do có thể dẫn đến ngừng

- **Giá trị không còn đủ:** nhu cầu đã thay đổi, giải pháp không giải quyết được vấn đề cốt lõi hoặc khách hàng đã chuyển sang cách khác.
- **Danh mục chồng lấn:** hai sản phẩm cùng phục vụ một công việc, khiến nguồn lực và trải nghiệm bị phân tán.
- **Chi phí và rủi ro duy trì lớn:** hạ tầng, hỗ trợ, tích hợp hoặc kiến trúc cũ đòi hỏi nguồn lực vượt giá trị còn lại.
- **Thay đổi định vị:** doanh nghiệp chủ động chọn phân khúc hoặc mô hình phục vụ khác.
- **Có giải pháp thay thế tốt hơn:** giải pháp mới tạo ra giá trị đủ lớn để biện minh cho chi phí chuyển đổi.

Các lý do này là giả thuyết cần được kiểm tra. “Đội kỹ thuật muốn viết lại”, “ban lãnh đạo thích sản phẩm mới” hoặc “tính năng chỉ chiếm 2% lượt nhấp” chưa đủ để kết luận nên ngừng.

### 2.2. So sánh các phương án, không chỉ cũ với mới

Ít nhất nên cân nhắc bốn lựa chọn:

1. Giữ nguyên và tiếp tục đầu tư.
2. Thu hẹp phạm vi, đóng băng phát triển hoặc giữ một năng lực tối thiểu.
3. Hợp nhất và chuyển khách hàng sang giải pháp thay thế.
4. Ngừng hoàn toàn, có hoặc không có lựa chọn thay thế trực tiếp.

Với mỗi phương án, xem xét giá trị khách hàng còn giữ được, chi phí vận hành, chi phí chuyển đổi một lần, rủi ro doanh thu và chi phí cơ hội. Không ghi nhận toàn bộ chi phí hệ thống cũ là khoản tiết kiệm nếu một phần hạ tầng hoặc nhân sự vẫn phải tồn tại cho các sản phẩm khác.

Có thể dùng biểu thức định hướng:

> Lợi ích ròng dự kiến = chi phí thực sự tránh được + giá trị cơ hội nguồn lực được giải phóng − chi phí chuyển đổi − thiệt hại dự kiến do gián đoạn hoặc mất khách.

Đây là khung suy nghĩ, không phải phép tính chính xác tuyệt đối. Cần ghi khoảng ước lượng, thời hạn đánh giá, giả định và phần chưa biết. Chi phí chuyển đổi của khách hàng cũng phải được thể hiện, ngay cả khi không đi qua ngân sách của doanh nghiệp.

### 2.3. Bản ghi quyết định tối thiểu

Một bản ghi ngắn nên trả lời được:

- Phạm vi nào sẽ kết thúc và phạm vi nào không thay đổi?
- Vì sao việc giữ nguyên không còn là lựa chọn ưu tiên?
- Người dùng nào chịu ảnh hưởng trực tiếp hoặc gián tiếp?
- Phương án thay thế có đáp ứng công việc bắt buộc không?
- Những điều kiện nào phải đạt trước khi công bố và trước khi ngắt hệ thống?
- Ai phê duyệt, ai điều phối và ai được quyền yêu cầu dừng chuyển đổi?
- Nếu bằng chứng mới phủ nhận giả định ban đầu, nhóm sẽ điều chỉnh gì?

Tránh tạo một “quyết định đã rồi” rồi dùng nghiên cứu người dùng để hợp thức hóa. Nếu chưa xác minh được một phụ thuộc quan trọng, ghi rõ đó là rủi ro mở có người xử lý.

## 3. Lập bản đồ ảnh hưởng và sự phụ thuộc

### 3.1. Đếm theo hành vi, không chỉ theo đăng nhập

Nguồn kiểm tra có thể gồm dữ liệu sử dụng, lịch sử hỗ trợ, hợp đồng, cấu hình tích hợp và phỏng vấn các nhóm khách hàng liên quan. Chỉ thu thập dữ liệu cần thiết cho đánh giá ảnh hưởng và hạn chế quyền truy cập theo vai trò.

Một tài khoản không mở giao diện vẫn có thể chạy tác vụ tự động, nhận báo cáo định kỳ hoặc dùng dữ liệu xuất sang hệ thống khác. Số liệu không ghi nhận hoạt động cũng có thể do thiếu đo lường. Vì vậy:

> Không quan sát thấy sử dụng khác với đã xác minh không còn phụ thuộc.

Cửa sổ quan sát phải phù hợp với nhịp công việc. Tính năng phục vụ quyết toán theo quý không thể được đánh giá chỉ bằng hoạt động trong bảy ngày. Với tác vụ theo mùa, cần kiểm tra lịch vận hành và hỏi người phụ trách, không chỉ kéo dài một báo cáo lượt nhấp.

### 3.2. Lập danh sách đối tượng bị ảnh hưởng

| Nhóm cần kiểm tra | Câu hỏi trọng tâm | Hệ quả đối với kế hoạch |
|---|---|---|
| Người dùng trực tiếp | Họ hoàn thành công việc gì và thường dùng khi nào? | Thiết kế luồng thay thế và hướng dẫn đúng tình huống |
| Quản trị viên, người mua | Ai quyết định chuyển, quản lý quyền và ngân sách? | Cần đầu mối xác nhận và thời gian phê duyệt |
| Hệ thống tích hợp | Có API, lịch chạy, webhook hoặc báo cáo phụ thuộc không? | Cần kiểm thử đầu cuối, không chỉ chuyển giao diện |
| Bộ phận nội bộ | Bán hàng, hỗ trợ, tài chính và vận hành còn dùng gì? | Cập nhật công cụ, quy trình, cam kết và tài liệu |
| Đối tác liên quan | Có bên thứ ba cần tự thay đổi hệ thống không? | Thời gian chuyển đổi phụ thuộc ngoài quyền kiểm soát |
| Người ít hoạt động | Họ có dữ liệu cũ hoặc quyền lợi còn hiệu lực không? | Vẫn cần thông báo và đường lấy dữ liệu phù hợp |

Theo dõi cả khách hàng trả phí và miễn phí nếu họ có quyền truy cập, dữ liệu hoặc quy trình bị tác động. Mức doanh thu giúp ưu tiên nguồn lực, nhưng không thay thế đánh giá mức độ thiệt hại.

### 3.3. Phân nhóm theo rủi ro chuyển đổi

Thay vì chỉ chia khách hàng lớn và nhỏ, có thể dùng các thuộc tính:

- Mức độ quan trọng của công việc bị ảnh hưởng.
- Độ phức tạp dữ liệu và số lượng tích hợp.
- Khoảng cách năng lực giữa giải pháp cũ và mới.
- Khả năng tự chuyển đổi và nguồn lực sẵn có.
- Ràng buộc thương mại hoặc cam kết hỗ trợ cần được rà soát.

Một khách hàng nhỏ nhưng có tác vụ tự động quan trọng có thể cần được xử lý trước một khách hàng lớn chỉ lưu dữ liệu tham khảo.

## 4. Chứng minh giải pháp thay thế thực sự dùng được

Giải pháp mới không cần sao chép mọi tính năng cũ. Nó cần đáp ứng các công việc thiết yếu của nhóm khách hàng mà doanh nghiệp quyết định tiếp tục phục vụ. Nếu một công việc không còn được phục vụ, phải nói thẳng thay vì gọi đó là “trải nghiệm được nâng cấp”.

### 4.1. Ma trận công việc và khoảng trống

| Công việc cần giữ | Giải pháp cũ | Giải pháp thay thế | Bằng chứng cần có |
|---|---|---|---|
| Tạo và phân công lịch nhóm | Đã có | Đã có, luồng thao tác khác | Người dùng đại diện hoàn thành được tác vụ |
| Nhận nhắc việc tự động | Đã có | Có cơ chế mới | Kiểm tra đúng người nhận, thời điểm và quyền |
| Tra cứu lịch sử | Lưu đầy đủ trong giao diện cũ | Chuyển được một phần, phần còn lại xuất tệp | Đối chiếu dữ liệu và khả năng đọc lại |
| Đồng bộ công cụ nội bộ | API cũ | API mới không tương thích trực tiếp | Kiểm thử đầu cuối với tích hợp thực tế đã được phép dùng |

“Có mục tương ứng trong danh sách tính năng” chỉ là một mức bằng chứng yếu. Cần kiểm tra kết quả công việc, quyền truy cập, hiệu năng, khả năng tiếp cận và các trường hợp lỗi quan trọng.

### 4.2. Những loại chênh lệch cần công bố

- Tính năng hoặc loại dữ liệu không được chuyển sang.
- Quyền, vai trò và quy trình duyệt khác trước.
- Giá, giới hạn sử dụng, gói dịch vụ hoặc điều kiện mua thay đổi.
- Công sức cấu hình lại tích hợp và đào tạo người dùng.
- Thay đổi về xuất dữ liệu, lưu trữ hoặc cách truy cập lịch sử.

Đừng đánh đồng cài được sản phẩm mới với thay thế thành công. Một khách hàng chỉ thực sự chuyển đổi khi hoàn thành được công việc cần thiết và không còn phụ thuộc ngoài dự kiến vào hệ thống cũ.

## 5. Thiết kế lộ trình kết thúc bằng mốc và điều kiện

Một lộ trình rõ ràng thường đi qua các trạng thái sau:

```mermaid
flowchart TD
    A["Xác minh lý do và ảnh hưởng"] --> B["Chuẩn bị thay thế, công cụ và hỗ trợ"]
    B --> C["Công bố thay đổi và ngừng cấp mới"]
    C --> D["Chuyển thử nhóm đại diện"]
    D --> E{"Đạt kiểm tra tác vụ, dữ liệu và quyền?"}
    E -->|Chưa đạt| F["Dừng đợt chuyển, sửa hoặc phục hồi trong giới hạn"]
    F --> D
    E -->|Đạt| G["Mở rộng theo nhóm có kiểm soát"]
    G --> H{"Đủ điều kiện ngừng trong phạm vi?"}
    H -->|Chưa đủ| I["Giữ phạm vi chưa đạt và xử lý ngoại lệ"]
    I --> G
    H -->|Đủ và đã duyệt| J["Ngừng ghi hoặc chỉ đọc nếu phù hợp"]
    J --> K["Ngừng vận hành và thực hiện nghĩa vụ dữ liệu"]
    K --> L["Kiểm tra sau ngừng, đóng hạ tầng và đo kết quả"]
```

Không phải sản phẩm nào cũng cần chế độ chỉ đọc. Với tác vụ tự động, một chế độ nửa hoạt động có thể tạo cảm giác an toàn giả. Mỗi trạng thái phải mô tả chính xác hành vi của giao diện, API, thông báo và tác vụ nền.

### 5.1. Tách ngày mục tiêu khỏi điều kiện cho phép thực hiện

Ngày mục tiêu giúp các bên phối hợp. Điều kiện chuyển giai đoạn giúp tránh việc “đến ngày thì cứ tắt”. Ví dụ:

| Mốc | Điều kiện tối thiểu để đi tiếp |
|---|---|
| Công bố kế hoạch | Phạm vi, thông điệp, đầu mối hỗ trợ và đường chuyển đổi đã sẵn sàng; các cam kết liên quan đã được rà soát |
| Mở chuyển đổi đại trà | Nhóm thử hoàn thành được tác vụ chính; đối chiếu dữ liệu đạt tiêu chí; không còn lỗi nghiêm trọng chưa kiểm soát |
| Dừng khả năng ghi ở hệ thống cũ | Các nhóm thuộc phạm vi đã có cách làm việc tiếp theo; ngoại lệ có quyết định và chủ sở hữu |
| Ngừng vận hành | Không còn phụ thuộc trọng yếu chưa xử lý; kế hoạch dữ liệu và hỗ trợ sau ngừng đã được duyệt; người có thẩm quyền cho phép |
| Đóng hạ tầng | Các kiểm tra sau ngừng đạt yêu cầu và thời hạn phục hồi đã kết thúc theo kế hoạch |

Điều kiện cần được xác định trước khi xem kết quả. Không hạ tiêu chí phút cuối chỉ để giữ lịch. Khi một điều kiện không đạt, lựa chọn có thể là sửa lỗi, thu hẹp phạm vi, hoãn một nhóm hoặc thay đổi phương án, chứ không mặc định trì hoãn vô hạn toàn bộ chương trình.

### 5.2. Chọn thời gian chuyển tiếp dựa trên thực tế

Không có một thời hạn thông báo đúng cho mọi sản phẩm. Thời gian cần thiết phụ thuộc cam kết hiện hữu, chu kỳ mua sắm, tần suất sử dụng, khối lượng dữ liệu và công sức tích hợp. Một nhóm có thể cần chờ hết kỳ vận hành quan trọng mới chuyển được.

Nếu sản phẩm cũ có rủi ro không thể tiếp tục chấp nhận, cần quy trình xử lý riêng với người phụ trách phù hợp. Không dùng một lịch trình ngừng thông thường để che giấu vấn đề khẩn cấp, cũng không hứa tiếp tục vận hành một hệ thống mà doanh nghiệp không thể bảo đảm an toàn.

## 6. Xây dựng kế hoạch chuyển đổi có thể kiểm chứng

### 6.1. Chuyển đổi là chuỗi công việc

Một kế hoạch chuyển đổi nên mô tả được:

1. Xác định tài khoản, dữ liệu, quyền và tích hợp trong phạm vi.
2. Kiểm tra điều kiện trước khi chuyển, gồm quyền thực hiện và dung lượng cần thiết.
3. Sao lưu hoặc tạo điểm phục hồi theo thiết kế đã được kiểm chứng.
4. Chuyển thử và đối chiếu kết quả.
5. Cho người phụ trách hoàn thành công việc mẫu trên giải pháp mới.
6. Chuyển nguồn sử dụng chính và xử lý thay đổi phát sinh trong thời gian chuyển.
7. Theo dõi sau chuyển trước khi xác nhận hoàn tất.
8. Gỡ phụ thuộc cũ và đóng ngoại lệ.

Nếu cho phép hai hệ thống cùng ghi, phải giải thích nguồn dữ liệu nào là chuẩn, cách xử lý xung đột và thời điểm kết thúc chạy song song. Nếu không giải quyết được, phương án dừng ghi trong khoảng chuyển đổi được công bố rõ có thể ít rủi ro hơn.

### 6.2. Xác minh dữ liệu bằng ý nghĩa, không chỉ số lượng

Bằng nhau về số bản ghi chưa chứng minh chuyển đúng. Kiểm tra cần bao gồm các thuộc tính quan trọng đối với sản phẩm, chẳng hạn:

- Nội dung chính và quan hệ giữa các bản ghi.
- Quyền truy cập, chủ sở hữu và khả năng thu hồi quyền.
- Mốc thời gian, múi giờ và trạng thái tác vụ.
- Tệp đính kèm, lịch sử hoặc thuộc tính không thể chuyển.
- Các bản ghi lỗi, trùng lặp và cách người dùng nhận biết ngoại lệ.

Lưu bằng chứng đối chiếu ở mức cần thiết và đúng quyền truy cập. Tránh tạo thêm một kho dữ liệu nhạy cảm chỉ để làm báo cáo chuyển đổi.

### 6.3. Phục hồi phải có giới hạn rõ

Kế hoạch cần phân biệt:

- **Tạm dừng:** không đưa thêm khách hàng vào đợt chuyển tiếp theo.
- **Quay lại:** khôi phục cách làm việc cũ trong phạm vi và thời hạn còn cho phép.
- **Khắc phục tiến:** sửa hoặc chuyển bổ sung trên hệ thống mới khi quay lại không còn an toàn.

Không hứa “luôn quay lại được” nếu đã có dữ liệu mới chỉ tồn tại trên hệ thống mới. Trước khi chuyển, xác định điều kiện kích hoạt, người ra quyết định, giới hạn mất dữ liệu chấp nhận được và thời gian phục hồi mục tiêu. Thử quy trình phục hồi trước khi cần dùng đến nó.

### 6.4. Quản lý ngoại lệ có điểm kết thúc

Sổ ngoại lệ nên có: đối tượng, công việc đang bị chặn, mức độ ảnh hưởng, người xử lý, biện pháp tạm thời, hạn xử lý, chi phí và người duyệt. Không biến “ngoại lệ” thành một sản phẩm thứ hai được vận hành mãi mà không có quyết định đầu tư.

Gia hạn cho một khách hàng có thể cần thiết, nhưng phải kiểm tra khả năng tách biệt phạm vi và hệ quả đối với các nhóm khác. Không cam kết ngày gia hạn khi chưa biết hạ tầng, nhân lực và điều kiện liên quan có đáp ứng được không.

## 7. Truyền thông theo điều người nhận cần làm

### 7.1. Một thông báo hữu ích trả lời sáu câu hỏi

1. Điều gì thay đổi và có áp dụng cho người nhận không?
2. Vì sao thay đổi, ở mức đủ minh bạch và không đổ lỗi?
3. Các mốc có ý nghĩa hành động là gì?
4. Người nhận cần làm gì, ai có quyền thực hiện và mất khoảng bao lâu?
5. Dữ liệu, chi phí và công việc nào bị ảnh hưởng?
6. Nếu không chuyển được hoặc không đồng ý với lựa chọn thay thế, họ cần liên hệ đâu?

Phải tách rõ mốc ngừng chức năng với mốc lấy dữ liệu. Nếu ngày hoặc phạm vi chưa được duyệt, không gửi chúng như cam kết chắc chắn. Tài liệu hướng dẫn, trang trợ giúp và câu trả lời của hỗ trợ cần dùng cùng một phiên bản thông tin.

### 7.2. Phối hợp nhiều điểm chạm

Có thể kết hợp thông báo trong sản phẩm, email tới quản trị viên, tài liệu kỹ thuật và liên hệ trực tiếp với nhóm có rủi ro cao. Không mặc định người đăng nhập nhiều nhất là người có quyền quyết định chuyển đổi. Với tích hợp, cần chạm được tới người chịu trách nhiệm vận hành kỹ thuật.

Lịch nhắc nên gắn với hành vi: chưa xác nhận, chưa bắt đầu, chuyển lỗi hoặc còn phụ thuộc cũ. Tránh gửi cùng một chuỗi thúc giục cho khách hàng đã hoàn tất.

Ví dụ khung thông báo, chỉ sử dụng sau khi các nội dung trong ngoặc được xác nhận:

> Tính năng [tên cũ] sẽ dừng [hành vi cụ thể] từ [mốc đã duyệt, gồm múi giờ nếu cần]. Thay đổi này áp dụng cho [phạm vi]. Để tiếp tục [công việc chính], quản trị viên cần [hành động] trước [hạn]. [Tên thay thế] đáp ứng [khả năng chính], nhưng [khác biệt quan trọng] sẽ thay đổi. Dữ liệu [loại] có thể được [chuyển/xuất] theo [hướng dẫn]. Nếu bạn gặp trở ngại, liên hệ [kênh và đầu mối] để cùng thống nhất phương án.

Thông báo không phải bằng chứng đã chuyển đổi. Email đã giao, đã mở hoặc nút “đã hiểu” chỉ đo được một phần của hành trình nhận biết.

## 8. Phân công trách nhiệm và quản trị nghĩa vụ còn lại

PM thường điều phối quyết định và kết quả, nhưng không nên tự quyết mọi vấn đề chuyên môn.

| Vai trò | Trách nhiệm chủ yếu |
|---|---|
| PM hoặc người điều phối chương trình | Phạm vi, lý do, phân nhóm ảnh hưởng, điều kiện chuyển giai đoạn và quyết định sản phẩm |
| Kỹ thuật, vận hành | Công cụ chuyển đổi, tính toàn vẹn dữ liệu, phụ thuộc, giám sát và phục hồi |
| Thiết kế, nghiên cứu | Kiểm tra khả năng hoàn thành công việc, hiểu thông báo và tiếp cận hướng dẫn |
| Hỗ trợ, chăm sóc khách hàng | Tiếp nhận trở ngại, theo dõi ngoại lệ, xác minh tình trạng của khách hàng |
| Bán hàng, tài chính | Dừng cam kết mới không phù hợp; xử lý giá, gói, gia hạn và thanh toán theo thẩm quyền |
| Người phụ trách pháp lý, bảo mật, dữ liệu | Rà soát nghĩa vụ và rủi ro thuộc chuyên môn; xác định điều kiện áp dụng cho từng bối cảnh |
| Người phê duyệt cuối | Chấp nhận rủi ro còn lại và cho phép bước ngừng không dễ đảo ngược |

Ngừng một tính năng không tự chấm dứt hợp đồng, hủy thanh toán hay cho phép xóa dữ liệu. Những việc này phải có quyết định và quy trình riêng, phù hợp cam kết cùng yêu cầu áp dụng. Khi có nghi vấn, PM cần đưa câu hỏi và bằng chứng tới người có thẩm quyền thay vì tự suy đoán.

Kế hoạch dữ liệu cần tách ít nhất ba nhóm: dữ liệu tiếp tục dùng ở giải pháp mới, dữ liệu người dùng có thể lấy ra và dữ liệu phải giữ hoặc xóa theo chính sách cùng yêu cầu đã được xác minh. Mỗi nhóm cần thời hạn, người chịu trách nhiệm và cách xác nhận hoàn tất. Không giữ mọi thứ vô thời hạn chỉ vì “phòng khi cần”, cũng không xóa mọi thứ ngay khi tắt giao diện.

## 9. Đo thành công bằng việc duy trì giá trị, không bằng số thứ đã tắt

### 9.1. Phễu chuyển đổi

```text
Thuộc diện bị ảnh hưởng
  → đã được tiếp cận đúng đầu mối
  → đã hiểu và có kế hoạch
  → đã bắt đầu chuyển
  → đã hoàn thành chuyển kỹ thuật
  → đã kiểm chứng công việc chính
  → không còn phụ thuộc cũ ngoài kế hoạch
```

Mỗi trạng thái cần định nghĩa và nguồn bằng chứng. Khi phát hiện thêm người phụ thuộc, cập nhật mẫu số có giải thích. Không loại họ khỏi danh sách chỉ để làm tỷ lệ đẹp hơn.

Ví dụ:

> Tỷ lệ chuyển đổi đã kiểm chứng = số đơn vị đã hoàn thành công việc chính và đạt tiêu chí chuyển đổi / tổng số đơn vị cần chuyển trong phạm vi đang báo cáo.

Phải ghi rõ đơn vị là người dùng, tổ chức hay tích hợp. Không cộng các đơn vị khác loại vào cùng một tỷ lệ. Báo cáo thêm theo nhóm rủi ro để tránh việc nhiều trường hợp dễ che khuất vài trường hợp trọng yếu còn bị kẹt.

### 9.2. Bộ chỉ số cân bằng

| Nhóm chỉ số | Ví dụ | Cách đọc |
|---|---|---|
| Tiến độ | Tỷ lệ xác nhận, bắt đầu, kiểm chứng hoàn tất | Phát hiện nút thắt của hành trình chuyển |
| Bảo vệ giá trị | Tỷ lệ hoàn thành tác vụ chính, lỗi tích hợp, gián đoạn | Không được hy sinh chỉ để đạt ngày tắt |
| Khách hàng | Phiếu hỗ trợ liên quan, phản hồi theo nhóm, khách rời bỏ có lý do liên quan | Cần đối chiếu định tính, không quy mọi biến động cho việc ngừng |
| Dữ liệu | Số sai lệch đối chiếu, sự cố quyền, trường hợp không xuất được | Một sự cố nghiêm trọng có thể chặn cả đợt chuyển |
| Kinh doanh | Doanh thu bị ảnh hưởng, chi phí hỗ trợ, chi phí thực sự loại bỏ | Đo cả chi phí chuyển tiếp và chi phí của sản phẩm thay thế |
| Kết thúc phụ thuộc | Lưu lượng tới hệ thống cũ, tác vụ nền, ngoại lệ còn mở | Lưu lượng bằng không chưa đủ nếu chu kỳ sử dụng chưa được quan sát |

Các ngưỡng là quyết định theo bối cảnh. Không có con số như “95% đã chuyển là đủ” đúng cho mọi tình huống. Một nhóm nhỏ còn lại có thể nắm phần lớn rủi ro hoặc đang bị chặn hoàn toàn trong công việc.

## 10. Sản phẩm mẫu: ngừng tính năng “Lịch nhóm cũ”

Toàn bộ tên gọi, số liệu và thời gian dưới đây là giả định học tập, không phải chuẩn bắt buộc.

### 10.1. Bối cảnh và quyết định

Một sản phẩm cộng tác có 240 tổ chức được cấp quyền dùng “Lịch nhóm cũ”. Nhóm dự kiến chuyển công việc này sang “Lịch nhóm mới” để giảm vận hành hai nền tảng và phục vụ định vị sản phẩm thống nhất.

Qua rà soát trong cửa sổ phù hợp với nhịp sử dụng đã biết:

- 90 tổ chức có thao tác trực tiếp trên giao diện cũ.
- 30 tổ chức khác chỉ dùng tích hợp tự động, không trùng 90 tổ chức trên.
- 120 tổ chức còn lại chưa ghi nhận sử dụng; vẫn cần được thông báo và kiểm tra nhu cầu lấy dữ liệu.
- Trong 120 tổ chức có sử dụng đã quan sát, 12 tổ chức có tích hợp phức tạp; đây là một nhóm con, không cộng thêm vào tổng.

PM không kết luận chỉ có 90 tổ chức bị ảnh hưởng. Nhóm lập danh sách 240 tổ chức cần được thông báo về thay đổi quyền sử dụng, đồng thời theo dõi 120 tổ chức có nhu cầu chuyển đổi đã được xác định. Các phát hiện mới sẽ được bổ sung vào danh sách và mẫu số tương ứng.

Ma trận thay thế phát hiện “Lịch nhóm mới” chưa chuyển được toàn bộ lịch sử nhắc việc. Nhóm chọn giữ khả năng tra cứu lịch sử qua tệp xuất có cấu trúc và kiểm tra người dùng có thực hiện được công việc cần thiết hay không. Nếu cách này không đáp ứng một trường hợp quan trọng, trường hợp đó trở thành trở ngại cần giải quyết, không được đánh dấu hoàn tất theo mặc định.

### 10.2. Lộ trình minh họa

| Giai đoạn | Công việc chính | Điều kiện kết thúc |
|---|---|---|
| Tuần 1–2 | Hoàn thiện bản đồ phụ thuộc, rà soát cam kết và giải pháp thay thế | Có chủ sở hữu cho mọi rủi ro lớn đã biết |
| Tuần 3–4 | Chuẩn bị hướng dẫn, công cụ xuất/chuyển và thử nghiệm phục hồi | Các tình huống quan trọng đạt kiểm tra; hỗ trợ sẵn sàng |
| Tuần 5 | Công bố kế hoạch đã duyệt; ngừng cấp mới tính năng cũ | Đúng đầu mối được tiếp cận, có kênh xử lý phản hồi |
| Tuần 6–7 | Chuyển thử một nhóm nhỏ đại diện, có cả trường hợp tích hợp | Không còn lỗi nghiêm trọng chưa kiểm soát; tác vụ chính được xác minh |
| Tuần 8–11 | Chuyển theo nhóm, theo dõi ngoại lệ và nhắc đúng trạng thái | Nhóm đạt điều kiện mới đi tiếp |
| Tuần 12 trở đi | Xem xét ngừng ghi rồi ngừng vận hành | Chỉ thực hiện nếu điều kiện ngừng đã đạt và được phê duyệt |

Lịch này chỉ phục vụ ví dụ. Trong thực tế, kết quả rà soát có thể yêu cầu thời gian dài hơn; ngày công bố cho khách hàng phải phản ánh điều đó. Mốc mục tiêu tuần 12 không thay thế điều kiện ngừng.

### 10.3. Đọc kết quả và ra quyết định

Đến cuối tuần 11, trong 120 tổ chức cần chuyển đã biết:

- 96 đã chuyển và kiểm chứng được công việc chính.
- 18 đang chuyển, chưa đủ bằng chứng hoàn tất.
- 6 đang bị chặn bởi khoảng trống tích hợp trọng yếu.

Tổng cộng là 120. Tỷ lệ chuyển đã kiểm chứng là `96 / 120 = 80%`. Nếu báo cáo `114 / 120 = 95%` vì cộng cả 18 tổ chức đang chuyển thì sẽ làm sai ý nghĩa của chỉ số.

Ngay cả khi 6 tổ chức bị chặn chỉ chiếm 5%, nhóm vẫn chưa đạt điều kiện ngừng toàn bộ vì còn phụ thuộc trọng yếu chưa được xử lý. Các lựa chọn cần cân nhắc gồm sửa khoảng trống, hỗ trợ cách thay thế được kiểm chứng hoặc tách phạm vi gia hạn nếu khả thi và được duyệt. Không âm thầm bỏ 6 tổ chức khỏi mẫu số.

Một sự cố quyền truy cập trong đợt tiếp theo phải kích hoạt quy trình dừng hoặc phục hồi đã định nghĩa. Việc đã đạt tỷ lệ chuyển cao không vô hiệu hóa ngưỡng bảo vệ dữ liệu.

### 10.4. Khi nào ví dụ được coi là kết thúc?

Không chỉ khi màn hình cũ biến mất. Nhóm còn phải xác minh:

- Các tổ chức trong phạm vi có kết quả cuối rõ ràng: chuyển thành công, rời dịch vụ theo quy trình phù hợp hoặc có ngoại lệ được duyệt và còn người chịu trách nhiệm.
- Không còn phụ thuộc kỹ thuật ngoài kế hoạch; đã kiểm tra các tác vụ chạy theo chu kỳ liên quan.
- Các khả năng truy cập hoặc lấy dữ liệu được thực hiện đúng phạm vi và thời hạn đã công bố.
- Tài liệu, đào tạo, bán hàng và thanh toán không tiếp tục hứa điều đã ngừng.
- Hạ tầng, quyền truy cập và chi phí cũ thực sự được đóng theo kế hoạch.
- Có đánh giá sau chuyển đổi về chất lượng công việc, phản hồi và lợi ích ròng.

Nếu còn ngoại lệ vận hành, chỉ phần đã đóng được coi là hoàn tất. Chương trình vẫn phải theo dõi phần chưa kết thúc thay vì ghi “đã xong toàn bộ”.

### 10.5. Đầu ra hoàn chỉnh: phiếu quyết định tại cổng ngừng vận hành

Phiếu dưới đây là sản phẩm PM có thể trình duyệt ở cuối tuần 11 của ví dụ. Nó kết thúc một vòng ra quyết định bằng kết quả **chưa cho phép ngừng toàn bộ**, không biến những điều kiện dự kiến thành bằng chứng đã đạt.

| Trường quyết định | Nội dung đã xác định trong ví dụ |
|---|---|
| Mã và mục đích | LC-008: chuyển công việc lịch nhóm sang nền tảng mới để giảm vận hành trùng lặp |
| Phạm vi thông báo | 240 tổ chức có quyền dùng tính năng cũ; 120 tổ chức chưa ghi nhận sử dụng vẫn có đường phản hồi và yêu cầu dữ liệu |
| Phạm vi tiến độ chuyển đổi | 120 tổ chức đã xác định cần chuyển; nhóm 12 tích hợp phức tạp là tập con, không cộng thêm |
| Bằng chứng tại cổng | 96 đã kiểm chứng, 18 đang chuyển, 6 bị chặn; tỷ lệ đã kiểm chứng 80% |
| Quyết định đề xuất | Chưa cho phép ngừng toàn bộ vào mốc mục tiêu tuần 12; không đưa tổ chức chưa đạt sang trạng thái hoàn tất |
| Hành động tiếp theo | Kỹ thuật làm rõ khoảng trống của 6 tổ chức; hỗ trợ theo dõi 18 tổ chức đang chuyển; PM tổng hợp bằng chứng để trình lại cổng |
| Giới hạn gia hạn | Chỉ tách một nhóm để gia hạn nếu vận hành xác nhận cách ly được, có người duyệt, chủ sở hữu và hạn xem xét lại; nếu không thì chưa tắt phạm vi chung |
| Lịch sử nhắc việc | Tệp xuất phải giữ được ý nghĩa cần tra cứu và được người có quyền mở thử; nếu không đáp ứng công việc quan trọng thì còn là trở ngại |
| Quyền quyết định | PM điều phối; kỹ thuật xác nhận chuyển đổi và phục hồi; đầu mối dữ liệu rà soát xử lý dữ liệu; người phê duyệt cuối cho phép ngừng |
| Hồ sơ đóng | Biên bản xác nhận kết quả từng tổ chức, kiểm tra tác vụ theo chu kỳ, xử lý dữ liệu, tài liệu và chi phí; phần còn ngoại lệ vẫn mở |

**Bảng quyết định vận hành đi kèm:** đọc từ trên xuống, dòng đầu khớp được ưu tiên. “Được chuyển tiếp” không đồng nghĩa “được ngừng toàn bộ”.

| Điều kiện quan sát | Hành động | Bằng chứng để ra khỏi trạng thái |
|---|---|---|
| Có sự cố quyền truy cập hoặc sai lệch dữ liệu nghiêm trọng | Dừng đợt bị ảnh hưởng; kích hoạt xử lý sự cố và chọn phục hồi hoặc khắc phục tiến theo giới hạn đã thử | Đối chiếu lại đạt, sự cố được xử lý theo thẩm quyền trước khi mở đợt mới |
| Không có sự cố trên nhưng công việc chính chưa hoàn tất | Giữ trạng thái đang chuyển hoặc bị chặn; giải quyết khoảng trống, không tăng tử số | Người phụ trách hoàn thành tác vụ và kiểm tra dữ liệu, quyền đạt yêu cầu |
| Tổ chức đạt nhưng cổng ngừng chung chưa đạt | Xác nhận riêng tổ chức đã chuyển; tiếp tục quan sát và xử lý phần còn lại | Bản đồ phụ thuộc cùng sổ ngoại lệ cập nhật, không còn điểm chặn trong phạm vi xin ngừng |
| Tất cả điều kiện của phạm vi xin ngừng đạt, dữ liệu và hỗ trợ sau ngừng được duyệt | Trình người có thẩm quyền cho phép ngừng theo phạm vi; thông tin lại mốc hành động đã xác nhận | Phê duyệt có phạm vi rõ và kiểm tra trước ngừng đạt |
| Đã ngừng nhưng còn tác vụ chu kỳ, thời hạn lấy dữ liệu hoặc cửa sổ phục hồi | Chưa đóng hạ tầng liên quan hay đóng hồ sơ toàn bộ | Đạt kiểm tra sau ngừng, hết cửa sổ phục hồi đã duyệt và không còn nghĩa vụ vận hành phụ thuộc hạ tầng này |

**Tiêu chí nghiệm thu có thể kiểm tra:**

- **AC1:** Cho trước một tổ chức chỉ nhập xong dữ liệu nhưng chưa chạy tác vụ lịch nhóm, khi tổng hợp báo cáo thì tổ chức đó vẫn thuộc “đang chuyển”, vì chưa chứng minh được giá trị sử dụng.
- **AC2:** Cho trước 6 tổ chức còn bị chặn, khi đến tuần 12 thì quyết định ngừng toàn bộ vẫn bị chặn; chỉ được xét ngừng một phạm vi nhỏ hơn khi cách ly và gia hạn đã được duyệt rõ ràng.
- **AC3:** Cho trước tệp lịch sử đã xuất, khi quản trị viên được cấp quyền tra cứu một nhắc việc cũ thì phải tìm đúng nội dung và quan hệ cần thiết; người ngoài phạm vi không được xem tệp. Kiểm tra số dòng đơn thuần không đủ.
- **AC4:** Cho trước hệ thống đã ngừng, khi xem xét đóng hồ sơ thì phải có kết quả kiểm tra tác vụ chu kỳ và đường lấy dữ liệu theo cam kết; việc giao diện đã biến mất không đủ để nghiệm thu.

**Ba lựa chọn thiết kế và lý do:**

1. Tách mẫu số thông báo khỏi mẫu số chuyển đổi để không bỏ quên quyền lợi của 120 tổ chức chưa ghi nhận sử dụng, đồng thời tránh báo tiến độ sai trên 240 tổ chức.
2. Dùng cổng điều kiện có quyền dừng thay vì một ngày tắt cứng vì 6 trường hợp bị chặn vẫn chứa rủi ro trọng yếu dù chỉ chiếm 5% nhóm chuyển đổi.
3. Tách hoàn tất kỹ thuật, kiểm chứng công việc và đóng hạ tầng để việc tiết kiệm chi phí không đến trước khả năng tra cứu lịch sử và phục hồi an toàn.

**Nhánh ngoại lệ:** Nếu hệ thống mới đã phát sinh lịch chỉ có ở đó, không khôi phục bản cũ một cách mù quáng. Kỹ thuật phải xác định dữ liệu phát sinh, khả năng đối chiếu và đường khắc phục tiến; PM giữ trạng thái chưa đạt cho phạm vi bị ảnh hưởng. Ngoại lệ không cho phép bỏ qua bảo vệ quyền hoặc hứa giữ hệ thống cũ vô hạn.

## Lỗi thường gặp và cách sửa

| Sai lầm | Vì sao gây hại | Cách sửa |
|---|---|---|
| Dùng lượng truy cập thấp làm lý do duy nhất | Bỏ sót giá trị lớn nhưng tần suất thấp hoặc tích hợp không có lượt nhấp | Lập danh sách tác vụ theo chu kỳ, đối chiếu lịch chạy tích hợp và xác nhận công việc với đầu mối trước khi kết luận ít giá trị |
| Chốt ngày rồi mới tìm giải pháp thay thế | Đẩy khách hàng vào lịch không khả thi | Hoàn thành ma trận khoảng trống, ước lượng công sức chuyển và thử với nhóm đại diện trước khi duyệt mốc công bố |
| Đánh dấu chuyển xong khi nhập dữ liệu xong | Dữ liệu có thể đúng số lượng nhưng sai quyền hoặc không dùng được | Giữ trạng thái “đang chuyển” cho tới khi kiểm tra quyền, dữ liệu và tác vụ đầu cuối đạt; không cộng vào tử số chỉ vì nhập thành công |
| Coi khách hàng im lặng là đồng ý | Thông báo có thể chưa đến đúng người | Ghi đầu mối có quyền thực hiện, trạng thái xác nhận và trở ngại; chuyển trường hợp chưa tiếp cận đúng người cho hỗ trợ theo dõi |
| Ép chuyển sang gói đắt hơn mà không nói rõ | Làm mất niềm tin và tạo bất ngờ về chi phí | Ghi riêng giá và giới hạn thay đổi trong thông điệp; nêu lựa chọn cùng phương án thương mại đã được người có thẩm quyền duyệt |
| Dùng tỷ lệ tổng để bỏ qua nhóm rủi ro cao | Một nhóm nhỏ vẫn có thể bị gián đoạn nghiêm trọng | Tách báo cáo nhóm tích hợp trọng yếu, liệt kê điểm chặn và giữ cổng ngừng ở trạng thái chưa đạt khi điểm chặn còn mở |
| Để đường cũ sống mãi dưới tên “tạm thời” | Không đạt mục tiêu chi phí, làm phát sinh cam kết ngầm | Mỗi gia hạn phải có phạm vi, chủ sở hữu, chi phí, người duyệt và hạn xem xét lại; đến hạn phải có quyết định mới chứ không tự kéo dài |
| Tắt dịch vụ rồi coi dữ liệu là chuyện khác | Người dùng có thể mất đường lấy dữ liệu và hỗ trợ | Trước ngừng phải duyệt đường xuất/tra cứu, kiểm tra người dùng mở được tệp và xác định trách nhiệm hỗ trợ cùng thời hạn sau ngừng |

## Bài thực hành

Mỗi bài dưới đây là một tình huống độc lập; không gộp số liệu giữa các bài hoặc với sản phẩm mẫu.

### Bài 1. Tách các mốc kết thúc

**Đầu vào:** Một nhóm dự kiến ngừng nhận khách mới từ ngày 1/4, dừng hỗ trợ qua điện thoại từ ngày 1/6 nhưng giữ hỗ trợ qua cổng yêu cầu, khóa ghi từ ngày 1/7 và vẫn cho đọc dữ liệu cũ. Chưa có quyết định ngày dừng đọc, chính sách lưu giữ hay ngày đóng hạ tầng. Các ngày chỉ là giả định học tập.

**Đầu ra:** Lập bảng bốn cột gồm mốc, hành vi dừng, hành vi còn giữ và điều chưa được phép hứa. Giải thích vì sao câu “sản phẩm EOL ngày 1/6 và xóa hết dữ liệu” không được dữ kiện hỗ trợ.

### Bài 2. Kiểm tra tiến độ và mẫu số

**Đầu vào:** Có 80 tổ chức có quyền dùng công cụ cũ. 20 tổ chức dùng giao diện và 12 tổ chức khác chỉ dùng tích hợp; hai nhóm không trùng nhau. Trong 32 tổ chức này, 24 đã kiểm chứng công việc, 5 đang chuyển và 3 bị chặn. 48 tổ chức còn lại chưa ghi nhận sử dụng. Báo cáo hiện ghi “29/32 đã chuyển thành công; 48 không cần thông báo”.

**Đầu ra:** Sửa hai phát biểu sai, tính tỷ lệ đã kiểm chứng và tỷ lệ bị chặn trong nhóm cần chuyển đã biết, đồng thời nêu cách cập nhật nếu phát hiện thêm một tổ chức trong nhóm 48 vẫn có tích hợp.

### Bài 3. Chọn cách xử lý ngoại lệ có dữ liệu mới

**Đầu vào:** Một tổ chức đã chuyển lịch hẹn sang hệ thống mới. Bản phục hồi của hệ thống cũ tạo trước đợt chuyển. Sau chuyển, có 7 lịch hẹn mới chỉ ở hệ thống mới; một lỗi phân quyền khiến thành viên đọc được lịch ngoài nhóm. Vận hành chưa xác minh cách đưa 7 lịch hẹn về hệ thống cũ mà không mất hoặc trùng dữ liệu. Chưa có bằng chứng hoàn tất xử lý sự cố.

**Đầu ra:** Viết quy trình 5 bước đầu tiên gồm hành động bảo vệ, phạm vi tạm dừng, điều kiện chọn quay lại hoặc khắc phục tiến, bằng chứng mở lại và người quyết định. Nêu rõ vì sao không được coi bản sao lưu cũ là phương án quay lại an toàn sẵn có.

### Bài 4. Lập đề xuất ngừng tính năng xuất báo cáo

Bạn là PM phụ trách một tính năng xuất báo cáo cũ. Đây là tình huống độc lập với ví dụ “Lịch nhóm cũ”; không cộng gộp số liệu hai tình huống.

Có 150 tổ chức được cấp quyền. Trong cửa sổ quan sát phù hợp với báo cáo theo tháng, 45 tổ chức xuất báo cáo trực tiếp và 15 tổ chức khác chỉ chạy tác vụ tự động. Hai nhóm không trùng nhau. Giải pháp mới xuất được các trường chính, nhưng chưa có một định dạng mà 4 trong 15 tổ chức tự động đang dùng. Chưa có quyết định về thời gian tiếp tục lấy báo cáo lịch sử.

Sau một đợt thử, 36 trong 60 tổ chức có sử dụng đã hoàn thành công việc trên giải pháp mới; 20 đang chuyển; 4 còn bị chặn bởi định dạng thiếu. Không có dữ kiện cho thấy 90 tổ chức còn lại chắc chắn không có nhu cầu lịch sử.

Hãy thực hiện:

1. Xác định các mẫu số cần dùng khi báo cáo phạm vi thông báo và tiến độ chuyển đổi.
2. Tính tỷ lệ chuyển đổi đã kiểm chứng, nêu rõ tử số và mẫu số.
3. Đề xuất ba điều kiện phải đạt trước khi ngừng xuất báo cáo cũ.
4. Liệt kê thông tin còn thiếu trước khi công bố lịch kết thúc đầy đủ.
5. Đề xuất một cách xử lý 4 tổ chức bị chặn mà không giả định họ có thể đổi quy trình ngay.

### Đáp án gợi ý

<details>
<summary>Xem đáp án Bài 1–4</summary>

**Bài 1.**

| Mốc | Hành vi dừng | Hành vi còn giữ | Điều chưa được phép hứa |
|---|---|---|---|
| 1/4 | Nhận khách mới vào sản phẩm cũ | Phục vụ khách hiện hữu theo kế hoạch | Không được gọi là ngày ngừng vận hành |
| 1/6 | Hỗ trợ qua điện thoại | Hỗ trợ qua cổng yêu cầu, chức năng hiện có | Không được nói hết mọi hỗ trợ hoặc xóa dữ liệu |
| 1/7 | Khả năng ghi | Đọc dữ liệu cũ | Không được hứa ngày ngừng đọc hay đóng hạ tầng |

Ngày ngừng đọc, giữ/xóa dữ liệu và đóng hạ tầng đều chưa quyết định. Câu “EOL ngày 1/6” che giấu phạm vi hỗ trợ còn giữ, còn việc xóa dữ liệu không có cơ sở nên phải bỏ khỏi cam kết.

**Bài 2.** Đã kiểm chứng là `24/32 = 75%`, không phải `29/32`, vì 5 tổ chức đang chuyển chưa đủ bằng chứng. Tỷ lệ bị chặn là `3/32 = 9,375%`; tỷ lệ này mô tả tiến độ, không tự quyết định được có được tắt hay không. Cả 80 tổ chức có quyền đều thuộc phạm vi thông báo; chưa ghi nhận sử dụng không chứng minh 48 tổ chức hết quyền lợi. Nếu xác nhận thêm một tổ chức cần chuyển, mẫu số chuyển đổi thành 33 và số đã kiểm chứng vẫn 24 nếu chưa có bằng chứng mới, tức khoảng `72,73%`; giữ phạm vi thông báo 80, ghi ngày và lý do thay đổi mẫu số để so sánh báo cáo đúng.

**Bài 3.** Một trình tự hợp lý:

1. Đầu mối vận hành/bảo mật khoanh vùng và ngăn truy cập sai theo quy trình sự cố; bảo vệ dữ liệu cần thiết để điều tra, không sao chép rộng rãi nội dung lịch hẹn.
2. Tạm dừng mở đợt chuyển mới trong phạm vi có cùng lỗi; xác định tổ chức và quyền bị ảnh hưởng thay vì mặc định chỉ có một trường hợp.
3. Kỹ thuật đánh giá 7 lịch hẹn mới, nguồn chuẩn, khả năng đối chiếu, trùng lặp và giới hạn mất dữ liệu đã được duyệt. Chỉ chọn quay lại khi chứng minh giữ được dữ liệu và quyền; nếu không, lập phương án khắc phục tiến trên hệ thống mới.
4. Kiểm tra lại quyền bằng tài khoản đúng vai trò, đối chiếu lịch hẹn và cho người phụ trách hoàn thành công việc; lưu bằng chứng tối thiểu cần thiết. Chỉ sửa cấu hình mà chưa kiểm tra không đủ mở lại.
5. Đầu mối sự cố xác nhận xử lý thuộc thẩm quyền; người phê duyệt chuyển đổi cho phép tiếp tục dựa trên xác nhận kỹ thuật và dữ liệu. PM cập nhật kế hoạch, trạng thái và thông tin cần truyền đạt.

Bản sao lưu trước chuyển không chứa 7 lịch hẹn mới và chưa chứng minh sửa được quyền. Quay lại mù quáng có thể vừa làm mất dữ liệu vừa tái tạo rủi ro.

**Bài 4.**

- **Phạm vi thông báo:** 150 tổ chức có quyền bị ảnh hưởng. **Nhóm chuyển đổi đã xác định:** `45 + 15 = 60` tổ chức. Nhóm 4 tổ chức bị chặn nằm trong 60, không cộng thêm.
- **Tỷ lệ đã kiểm chứng:** `36 / 60 = 60%`. Không cộng 20 tổ chức đang chuyển vào tử số. Có thể báo cáo riêng trạng thái của 20 tổ chức này.
- **Điều kiện ngừng:** chẳng hạn giải quyết khoảng trống định dạng hoặc có phương án thay thế đã được kiểm chứng; xác nhận các tác vụ tự động và công việc chính hoạt động đúng; hoàn tất kế hoạch truy cập lịch sử và các nghĩa vụ liên quan. Điều kiện cụ thể cần người có thẩm quyền phê duyệt.
- **Thông tin còn thiếu:** nhu cầu lịch sử, quy tắc giữ/xóa và đường lấy dữ liệu; công sức đổi tích hợp; đầu mối từng tổ chức; cam kết hỗ trợ hoặc thương mại; tiêu chí đối chiếu và khả năng phục hồi. Chưa đủ cơ sở để hứa một ngày kết thúc toàn bộ.
- **Xử lý nhóm bị chặn:** kiểm tra mức độ thiết yếu của định dạng, chi phí cung cấp bộ chuyển đổi hoặc hỗ trợ định dạng ở sản phẩm mới. Nếu cần gia hạn, phải xác minh khả năng vận hành, người chịu trách nhiệm và hạn xử lý. Không tự kết luận rằng xuất ra một tệp khác là giải pháp tương đương.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “hết hỗ trợ” không tự xác định được thời điểm khóa truy cập hay xóa dữ liệu?
2. Thông báo đã giao và chuyển đổi đã kiểm chứng khác nhau ở loại bằng chứng nào?
3. Khi nào một tổ chức ít sử dụng vẫn phải được xếp vào nhóm rủi ro cao?
4. Vì sao đếm bằng nhau số bản ghi trước và sau chuyển chưa đủ để nghiệm thu?
5. Điều gì có thể xảy ra nếu báo cáo tỷ lệ chuyển đổi bỏ qua các đối tượng mới phát hiện?
6. Phân biệt tạm dừng đợt chuyển, quay lại và khắc phục tiến; điều kiện nào khiến quay lại không còn an toàn?

<details>
<summary>Xem đáp án câu hỏi tự kiểm tra 1–6</summary>

1. Hết hỗ trợ chỉ thay đổi loại hoặc mức dịch vụ hỗ trợ được công bố. Quyền dùng, ngừng vận hành và xử lý dữ liệu là các quyết định khác, chịu điều kiện và cam kết riêng nên không suy diễn từ một nhãn.
2. Thông báo đã giao chứng minh một điểm chạm truyền thông, chưa chắc đúng người đã hành động. Chuyển đổi đã kiểm chứng cần bằng chứng người có trách nhiệm hoàn thành công việc trên giải pháp mới, dữ liệu và quyền đạt yêu cầu, không còn phụ thuộc ngoài dự kiến.
3. Khi công việc của họ quan trọng, chạy theo chu kỳ dài, có tích hợp phức tạp hoặc chưa có thay thế đáp ứng. Tần suất thấp không làm giảm hậu quả của việc bị chặn đúng thời điểm cần dùng.
4. Hai tập dữ liệu có cùng số dòng vẫn có thể sai chủ sở hữu, quan hệ, múi giờ, tệp đính kèm hoặc quyền truy cập. Phải kiểm tra ý nghĩa dữ liệu và tác vụ đầu cuối theo tiêu chí đã chọn.
5. Mẫu số bị thấp hơn phạm vi thật làm tỷ lệ đẹp giả và che khuất trở ngại. Cần cập nhật danh sách, giải thích biến động theo thời điểm và không sửa ngược lịch sử báo cáo một cách im lặng.
6. Tạm dừng là chưa đưa thêm đối tượng vào đợt mới; quay lại là trở về cách làm cũ trong giới hạn; khắc phục tiến là sửa tiếp trên giải pháp mới. Quay lại có thể không an toàn khi dữ liệu mới chỉ tồn tại ở hệ thống mới hoặc không thể đối chiếu xung đột và quyền theo yêu cầu.

</details>

## Checklist nghiệm thu

- [ ] Mỗi mốc ghi rõ hành vi thay đổi, phạm vi, hỗ trợ còn giữ và người phê duyệt; không chỉ dùng nhãn “EOL”.
- [ ] Lý do ngừng đã được đối chiếu với phương án giữ, thu hẹp và thay thế; chi phí tránh được không gồm chi phí vẫn tồn tại.
- [ ] Danh sách ảnh hưởng gồm người dùng trực tiếp, tích hợp tự động, nhóm ít hoạt động và nhu cầu dữ liệu lịch sử; cửa sổ quan sát phù hợp chu kỳ.
- [ ] Ma trận công việc chỉ rõ khoảng trống của giải pháp thay thế, bằng chứng kiểm tra và cách xử lý từng trở ngại trọng yếu.
- [ ] Công cụ chuyển đã được kiểm tra về nội dung, quan hệ, quyền, mốc thời gian và khả năng thực hiện tác vụ, không chỉ số dòng.
- [ ] Cổng mở rộng, ngừng ghi và ngừng vận hành có điều kiện đạt, quyền dừng và người cho phép đi tiếp; ngày mục tiêu không thay thế cổng.
- [ ] Phương án phục hồi nêu giới hạn, cách giữ dữ liệu mới, nguồn dữ liệu chuẩn và kết quả thử; không hứa luôn quay lại được.
- [ ] Thông điệp đã xác nhận các mốc, chi phí, khác biệt và việc cần làm; đúng đầu mối có đường hỗ trợ, nhóm đã chuyển không bị nhắc sai trạng thái.
- [ ] Báo cáo tách phạm vi thông báo với phạm vi chuyển, chỉ tính hoàn tất đã kiểm chứng và giải thích mọi thay đổi mẫu số.
- [ ] Mọi ngoại lệ có chủ sở hữu, phạm vi cách ly, hạn xem xét và người duyệt; không còn phụ thuộc trọng yếu ngoài phương án đã được chấp thuận.
- [ ] Kế hoạch xuất, truy cập, giữ và xóa dữ liệu cùng hỗ trợ sau ngừng đã được người có thẩm quyền rà soát; không suy ra từ việc tắt giao diện.
- [ ] Hồ sơ đóng có kết quả kiểm tra tác vụ theo chu kỳ, hết cửa sổ phục hồi và xác nhận hạ tầng/chi phí đã đóng; phần còn vận hành được báo cáo là chưa hoàn tất.

## Kết luận

Kế hoạch ngừng tốt bảo vệ được ba điều: công việc quan trọng của người dùng, các cam kết mà tổ chức phải thực hiện và lợi ích thực sự của việc kết thúc giải pháp cũ. PM cần làm rõ lý do, nhìn đủ phụ thuộc, kiểm chứng thay thế, truyền thông bằng hành động cụ thể và chỉ đi qua các bước khó đảo ngược khi đủ điều kiện. Thành công không phải là tắt đúng một ngày đã chọn, mà là kết thúc có trách nhiệm và chứng minh được giá trị sau chuyển đổi.

## Tài liệu tham khảo

- [IETF RFC 8594 — The Sunset HTTP Header Field](https://www.rfc-editor.org/rfc/rfc8594): Tra cách biểu đạt thời điểm một tài nguyên HTTP dự kiến không còn đáp ứng; hữu ích khi kế hoạch ngừng có API, không thay thế kế hoạch hỗ trợ hay chuyển đổi khách hàng.
- [Microsoft Lifecycle](https://learn.microsoft.com/en-us/lifecycle/): Tra chính sách vòng đời và các trang sản phẩm chính thức để phân biệt thời hạn hỗ trợ, thay đổi dịch vụ và thông tin kết thúc theo từng sản phẩm.
- [Google Cloud — Terms](https://cloud.google.com/terms/): Tra các điều khoản và chính sách ngừng dịch vụ được liên kết cho dịch vụ liên quan khi rà soát cam kết nhà cung cấp; phải kiểm tra phạm vi áp dụng, không lấy thời hạn của một nhà cung cấp làm chuẩn chung.
