# Quản trị ứng dụng di động với phân phối, phiên bản và hành vi theo thiết bị

> **Trọng tâm bài học:** Quản trị ứng dụng di động là quản trị đồng thời kênh phân phối, nhiều phiên bản đang hoạt động và điều kiện thực tế của thiết bị. **Nguyên tắc cốt lõi:** Chỉ mở rộng ra mắt khi nhóm mục tiêu thực sự nhận được giá trị và các nhóm dễ bị ảnh hưởng vẫn đạt yêu cầu an toàn, thay vì xem bản dựng đã phát hành hay chỉ số tổng tăng là đủ.

## Mục tiêu học tập

- Phân biệt phát hành mã, phân phối bản ứng dụng, bật tính năng và hành vi tạo giá trị.
- Xác định điều kiện tiếp cận tính năng theo kênh, phiên bản, tài khoản và năng lực thiết bị.
- Tính tỷ lệ tiếp nhận phiên bản và chênh lệch tỷ lệ hoàn thành với mẫu số, cửa sổ đo rõ ràng.
- Thiết kế tiêu chí chấp nhận cho mất mạng, quyền bị từ chối, gửi lại và nâng cấp bản cũ.
- Lập cổng quyết định mở rộng, giữ nguyên hoặc dừng ra mắt theo chỉ số kết quả và chỉ số bảo vệ.

Ứng dụng di động không vận hành như một trang web mà mọi người cùng truy cập vào một bản triển khai mới nhất. Một người có thể dùng bản ứng dụng vừa cài, người khác vẫn giữ bản cũ nhiều tháng; cùng một tính năng có thể hoạt động khác nhau theo hệ điều hành, bộ nhớ, kích thước màn hình, trạng thái quyền truy cập và chất lượng mạng. Bản sửa đã được đội phát triển hoàn tất cũng chưa đồng nghĩa với việc người dùng đã nhận được nó.

Với người làm quản lý sản phẩm, đây không chỉ là các chi tiết kỹ thuật. Chúng ảnh hưởng trực tiếp đến khả năng kiểm chứng giả thuyết, cách ưu tiên tính năng, lời hứa khi ra mắt và cách diễn giải số liệu. Bài học này xây dựng cách quản trị một sản phẩm di động xuyên suốt ba trục: **phân phối ứng dụng, vòng đời phiên bản và bối cảnh sử dụng theo thiết bị**.

## 1. Xác định đơn vị sản phẩm thực sự đang được quản trị

### 1.1. Từ một ứng dụng đến một tập hợp trải nghiệm đang tồn tại

Tên sản phẩm có thể là một, nhưng trải nghiệm người dùng phụ thuộc vào nhiều lớp:

| Lớp | Ví dụ | Câu hỏi quản trị sản phẩm |
|---|---|---|
| Kênh phân phối | Cửa hàng ứng dụng, kênh thử nghiệm, phân phối nội bộ | Đúng nhóm người dùng có tiếp cận và cài được không? |
| Bản ứng dụng | Phiên bản công khai, số bản dựng, nhánh phát hành | Những ai đã thực sự nhận được thay đổi? |
| Nền tảng và hệ điều hành | Android, iOS, các phiên bản hệ điều hành được hỗ trợ | Tính năng có cùng điều kiện hoạt động không? |
| Thiết bị | Điện thoại cấu hình thấp, màn hình lớn, máy tính bảng | Trải nghiệm cốt lõi có còn sử dụng được không? |
| Dịch vụ phía máy chủ | API, cấu hình từ xa, dịch vụ xác thực | Bản cũ và bản mới có cùng được phục vụ an toàn không? |
| Bối cảnh phiên sử dụng | Mất mạng, quyền bị từ chối, quay lại từ nền | Người dùng có hoàn thành công việc trong hoàn cảnh thật không? |

Vì vậy, một phát biểu như “tính năng đã ra mắt” là chưa đủ rõ. Cần biết đã ra mắt trên nền tảng nào, qua kênh nào, trong phiên bản nào, cho nhóm đủ điều kiện nào và có bao nhiêu người thực sự tiếp xúc với tính năng.

Một cách mô tả khả năng tiếp cận là:

> Được phân phối đúng kênh ∩ đã có phiên bản phù hợp ∩ thiết bị đáp ứng điều kiện ∩ tài khoản đủ điều kiện ∩ tính năng được bật.

Đây là giao của các điều kiện, không phải tổng số người thuộc từng nhóm. Một triệu lượt tải không có nghĩa một triệu người có thể dùng một tính năng mới.

### 1.2. Bắt đầu từ vấn đề, không từ khả năng của điện thoại

Camera, thông báo, vị trí, sinh trắc học và hoạt động nền là phương tiện giải quyết vấn đề. Chúng không tự tạo ra giá trị sản phẩm.

Ví dụ, với ứng dụng ghi nhận công việc hiện trường:

- Vấn đề: nhân viên không gửi được biên bản khi mạng yếu.
- Giả thuyết giá trị: lưu bản nháp cục bộ và đồng bộ khi có mạng giúp giảm việc nhập lại.
- Điều kiện thành công: người dùng biết bản nào đã lưu, bản nào đã gửi và có thể phục hồi sau khi ứng dụng bị đóng.
- Ràng buộc di động: công việc nền và kết nối không luôn sẵn sàng; thao tác gửi có thể bị gián đoạn.
- Chỉ số kết quả: tỷ lệ hoàn thành biên bản, số lần nhập lại, số trường hợp người dùng tưởng đã gửi nhưng hệ thống chưa nhận.

Không nên cam kết “gửi ngay cả khi không có mạng”. Cam kết hợp lý hơn là “lưu an toàn trên máy và thể hiện rõ trạng thái chờ gửi”. Cách diễn đạt giá trị phải phản ánh đúng giới hạn của sản phẩm.

## 2. Quản trị phân phối: từ bản dựng đến người dùng nhận được giá trị

### 2.1. Tách các mốc thường bị gộp thành một ngày ra mắt

Một thay đổi có thể đi qua các mốc sau:

1. Hoàn tất phát triển và kiểm thử nội bộ.
2. Đưa bản dựng đến nhóm kiểm thử hoặc nhóm dùng thử được chọn.
3. Nộp bản để xét duyệt hoặc đáp ứng quy trình của kênh phân phối.
4. Được chấp thuận và sẵn sàng phát hành.
5. Bắt đầu phân phối cho một phần hoặc toàn bộ nhóm đủ điều kiện.
6. Người dùng cài đặt hoặc cập nhật.
7. Người dùng đủ điều kiện được bật tính năng.
8. Người dùng thực hiện hành vi tạo giá trị.

Sơ đồ dưới đây thể hiện hai cổng khác nhau: đủ điều kiện tiếp cận trước khi bật tính năng và đủ bằng chứng chất lượng trước khi mở rộng. Quay lại điều tra không có nghĩa tự động gỡ bản ứng dụng đã cài.

```mermaid
flowchart TD
    A["Xác định vấn đề và nhóm mục tiêu"] --> B["Kiểm thử bản dựng và đường nâng cấp"]
    B --> C["Hoàn tất quy trình của kênh phân phối"]
    C --> D["Người dùng cài hoặc cập nhật"]
    D --> E{"Đủ điều kiện phiên bản, tài khoản và thiết bị?"}
    E -->|Không| F["Giữ luồng được hỗ trợ và hướng dẫn thay thế"]
    E -->|Có| G["Bật tính năng cho nhóm giới hạn"]
    G --> H["Đo giá trị và an toàn theo nhóm thiết bị"]
    H --> I{"Đạt cổng mở rộng đã thống nhất?"}
    I -->|Có| J["Mở rộng và truyền thông đúng đối tượng"]
    I -->|Chưa đủ bằng chứng| K["Giữ quy mô và điều tra"]
    I -->|Vi phạm an toàn| L["Dừng mở rộng và kích hoạt ứng phó"]
    K --> H
    L --> B
```

Không phải mọi kênh đều có cùng quy trình hay thời gian xử lý. Yêu cầu và cơ chế phân phối của từng nền tảng cần được kiểm tra tại thời điểm lập kế hoạch. Về mặt sản phẩm, điều quan trọng là không coi một thời điểm dự kiến được chấp thuận như một cam kết chắc chắn đối với khách hàng.

Phân biệt ba quyết định:

- **Triển khai phía máy chủ:** thay đổi dịch vụ hoặc cấu hình phục vụ ứng dụng.
- **Phát hành bản ứng dụng:** đưa mã mới đến thiết bị qua kênh phân phối.
- **Ra mắt tính năng:** mở khả năng sử dụng và truyền thông cho nhóm người dùng mục tiêu.

Có thể phát hành mã trước, giữ tính năng chưa bật, sau đó mở dần bằng cấu hình từ xa. Cách này chỉ hiệu quả khi cơ chế bật/tắt và phương án mặc định đã được xây dựng, kiểm thử trước; nó không thể tạo ra chức năng mà bản ứng dụng chưa có.

### 2.2. Chọn kênh phân phối theo mục tiêu học hỏi và khách hàng

| Hướng phân phối | Khi phù hợp | Điều cần quản trị |
|---|---|---|
| Công khai trên cửa hàng ứng dụng | Tiếp cận đại chúng, người dùng tự cài | Nội dung trang ứng dụng, khả năng tìm thấy, tỷ lệ cài và kích hoạt, đánh giá |
| Nhóm thử nghiệm giới hạn | Kiểm chứng trải nghiệm hoặc độ ổn định trước khi mở rộng | Tuyển đúng nhóm, hướng dẫn phản hồi, giới hạn việc khái quát kết quả |
| Phân phối nội bộ hoặc thiết bị được tổ chức quản lý | Nhân viên, thiết bị chuyên dụng, triển khai doanh nghiệp | Quyền cài đặt, quản trị thiết bị, lịch cập nhật của khách hàng, hỗ trợ tại hiện trường |

Phương án triển khai cụ thể phụ thuộc vào điều khoản, công cụ và quyền phân phối của nền tảng. PM cần xác nhận khả năng thực hiện cùng kỹ thuật và bộ phận phụ trách chính sách, thay vì coi mọi phương án là thay thế trực tiếp cho nhau.

Nhóm thử nghiệm nội bộ thường có máy mới, mạng tốt và hiểu sản phẩm. Tỷ lệ hoàn thành cao ở nhóm này chưa chứng minh trải nghiệm tốt với người dùng phổ thông. Kế hoạch thử nghiệm cần có người và điều kiện đại diện cho phân khúc mục tiêu.

### 2.3. Quản trị phễu phân phối đến kích hoạt

Một phễu hữu ích là:

**Xem trang ứng dụng → cài đặt → mở lần đầu → hoàn tất thiết lập → đạt hành vi giá trị đầu tiên.**

Với mỗi bước, cần quy định đơn vị đếm, cửa sổ thời gian và nguồn dữ liệu. Lượt tải từ báo cáo cửa hàng, lượt mở từ hệ thống đo lường và tài khoản kích hoạt từ máy chủ không mặc nhiên có cùng mẫu số. Cài lại ứng dụng, dùng nhiều thiết bị và giới hạn thu thập dữ liệu có thể làm các số này khác nhau.

Ví dụ: nếu nhiều người cài nhưng ít người tạo được bản ghi đầu tiên, đổi ảnh chụp trên trang ứng dụng có thể không giải quyết được vấn đề. Cần xem người dùng bị chặn ở đăng nhập, cấp quyền, tải dữ liệu hay thao tác tạo bản ghi. Ngược lại, kích hoạt tốt nhưng ít lượt cài có thể là vấn đề định vị hoặc phân phối, không phải thiếu tính năng.

## 3. Quản trị phiên bản như một danh mục đang cùng hoạt động

### 3.1. Số phiên bản không đồng nghĩa với mức độ sử dụng

Nên phân biệt:

- **Phiên bản hiển thị:** nhãn để người dùng và hỗ trợ nhận diện, chẳng hạn 3.2.
- **Số bản dựng:** định danh kỹ thuật để phân biệt các bản đóng gói cụ thể.
- **Phiên bản API hoặc hợp đồng dữ liệu:** khả năng giao tiếp giữa ứng dụng và dịch vụ.
- **Phiên bản lược đồ lưu trữ:** cấu trúc dữ liệu trên thiết bị và đường chuyển đổi khi nâng cấp.
- **Trạng thái tính năng:** bật, tắt, thuộc nhóm thử nghiệm hay bị giới hạn theo tài khoản.

Đây là các khái niệm khác nhau. Hai thiết bị cùng nhãn 3.2 vẫn có thể khác trạng thái tính năng; một bản ứng dụng có thể làm việc với nhiều thay đổi tương thích của máy chủ. Số phiên bản hiển thị không phải hợp đồng tương thích đầy đủ.

Một bảng theo dõi phát hành nên có tối thiểu: nền tảng, phiên bản, bản dựng, ngày bắt đầu phân phối, đối tượng, thay đổi chính, rủi ro, điều kiện bật tính năng, người quyết định mở rộng và phương án khi xảy ra sự cố.

### 3.2. Theo dõi mức tiếp nhận cập nhật bằng mẫu số rõ ràng

Ví dụ định nghĩa:

> Tỷ lệ tiếp nhận phiên bản 3.2 trong tuần = số thiết bị hoạt động đủ điều kiện đã dùng bản 3.2 ít nhất một lần trong tuần / số thiết bị hoạt động đủ điều kiện trong tuần.

Nếu một thiết bị dùng cả bản cũ và bản mới trong cùng tuần, định nghĩa trên tính thiết bị đó vào nhóm đã tiếp nhận bản mới. Nó không mô tả tỷ trọng phiên sử dụng chạy bản mới. Muốn đo mức tải vận hành hoặc độ ổn định, cần thêm tỷ trọng phiên theo bản dựng.

Không trộn tỷ lệ tính theo thiết bị với tỷ lệ tính theo tài khoản. Một tài khoản có thể sử dụng cả điện thoại đã cập nhật và máy tính bảng chưa cập nhật.

Tỷ lệ cập nhật thấp có thể do:

- Người dùng không bật cập nhật tự động hoặc lâu không mở cửa hàng.
- Thiết bị không còn đáp ứng yêu cầu của bản mới.
- Thiếu dung lượng, giới hạn kết nối hoặc cài đặt quản trị doanh nghiệp.
- Người dùng chưa thấy lý do cập nhật.
- Bản phát hành chưa thực sự khả dụng cho toàn bộ nhóm mục tiêu.

Cần xác định nguyên nhân trước khi thêm lời nhắc cập nhật. Không thể giải quyết thiết bị không tương thích chỉ bằng một hộp thoại mạnh hơn.

### 3.3. Xây dựng chính sách hỗ trợ có lối thoát cho người dùng

Một chính sách có thể chia thành:

| Trạng thái | Trải nghiệm dự kiến | Quyết định cần chuẩn bị |
|---|---|---|
| Hỗ trợ đầy đủ | Hoạt động bình thường, nhận các khả năng phù hợp | Tiếp tục quan sát chất lượng và mức sử dụng |
| Khuyến nghị cập nhật | Vẫn dùng được, có thông báo phù hợp | Nêu lợi ích, tránh cản trở công việc đang làm |
| Hỗ trợ giới hạn | Một số chức năng cũ bị giới hạn có thông báo | Công bố phần còn dùng được, hỗ trợ chuyển đổi |
| Bắt buộc cập nhật hoặc ngừng hỗ trợ | Không thể tiếp tục một số hoặc toàn bộ luồng | Giải thích lý do, bảo vệ dữ liệu, có đường hỗ trợ |

Đây là thiết kế minh họa, không phải chu kỳ hỗ trợ chung cho mọi ứng dụng. Ngưỡng hỗ trợ phải xét mức sử dụng, chi phí duy trì, rủi ro bảo mật, nghĩa vụ với khách hàng và khả năng nâng cấp thiết bị.

Ép cập nhật chỉ để làm đẹp biểu đồ tiếp nhận phiên bản thường là đánh đổi xấu. Trước khi áp dụng, cần biết ai sẽ không thể cập nhật, liệu bản nháp có bị mắc kẹt và có cách hoàn thành công việc hoặc xuất dữ liệu hay không. Với rủi ro nghiêm trọng, việc chặn sử dụng có thể cần thiết; PM phải phối hợp với bảo mật và kỹ thuật để giới hạn thiệt hại, không tự hứa rằng mọi bản cũ sẽ tiếp tục hoạt động.

### 3.4. Không phá vỡ hợp đồng trong khi người dùng chưa thể cập nhật

Máy chủ thường phải phục vụ đồng thời nhiều thế hệ ứng dụng. Một thay đổi tên trường dữ liệu, yêu cầu xác thực hoặc quy tắc nghiệp vụ có thể làm bản cũ ngừng hoạt động dù cửa hàng đã có bản mới.

PM không cần tự thiết kế giao thức, nhưng phải làm rõ các yêu cầu sản phẩm:

- Bản nào còn được hỗ trợ và đến khi nào?
- Tính năng mới có thể được thêm mà không phá luồng cũ không?
- Nếu dữ liệu mới xuất hiện trên thiết bị cũ, người dùng thấy gì?
- Nâng cấp có giữ nguyên bản nháp và trạng thái đăng nhập cần thiết không?
- Thiết bị quay lại sau một thời gian dài ngoại tuyến được xử lý thế nào?
- Ai có quyền ngừng một hợp đồng cũ và cần bằng chứng gì trước khi ngừng?

Đường nâng cấp và chuyển đổi dữ liệu là một phần trải nghiệm sản phẩm, không phải việc “dọn dẹp kỹ thuật” có thể bỏ khỏi phạm vi ra mắt.

## 4. Thiết kế trải nghiệm theo năng lực thiết bị và trạng thái sử dụng

### 4.1. Phân nhóm theo rủi ro đối với công việc người dùng

Không cần biến mọi model điện thoại thành một dòng ưu tiên riêng. Hãy bắt đầu bằng các đặc điểm có khả năng làm thay đổi kết quả:

- Năng lực xử lý và bộ nhớ: có mở được màn hình chính, chụp ảnh và gửi biểu mẫu ổn định không?
- Dung lượng lưu trữ: có lưu được bản nháp, tải tệp hoặc hoàn tất cập nhật không?
- Kích thước màn hình, cỡ chữ, công nghệ hỗ trợ: có đọc và thao tác được không?
- Phiên bản hệ điều hành và năng lực phần cứng: có hỗ trợ phương thức xác thực hoặc tính năng cần dùng không?
- Mạng: mất mạng, mạng chậm, thay đổi mạng giữa chừng có làm mất tiến trình không?
- Trạng thái ứng dụng: mở lạnh, quay lại từ nền, bị hệ điều hành kết thúc rồi mở lại.
- Quyền: chưa hỏi, đã cho phép, từ chối hoặc bị thu hồi sau một lần dùng trước.

Sau đó đối chiếu với phân khúc người dùng và nhiệm vụ cốt lõi. Nếu khách hàng mục tiêu chủ yếu làm việc trên điện thoại cấu hình thấp, đây là điều kiện thiết kế chính chứ không phải trường hợp ngoại lệ.

### 4.2. Dùng năng lực thực tế thay cho suy đoán từ tên thiết bị

Tên model chỉ là tín hiệu gián tiếp. Ngay trên cùng một thiết bị, trải nghiệm có thể thay đổi khi dung lượng gần đầy, nhiều ứng dụng chạy, pin yếu hoặc mạng không ổn định.

Thay vì quy định “máy cao cấp được dùng tính năng A”, nên đặt câu hỏi “thiết bị có đáp ứng điều kiện cần cho A không, và khi không đáp ứng thì người dùng còn làm được gì?”. Kỹ thuật xác định cách phát hiện năng lực; PM xác định mức dịch vụ tối thiểu và phương án thay thế chấp nhận được.

Ví dụ:

| Khả năng chính | Trường hợp không sẵn sàng | Trải nghiệm thay thế cần cân nhắc |
|---|---|---|
| Chụp tài liệu bằng camera | Camera không truy cập được hoặc quyền bị từ chối | Chọn tệp có sẵn hoặc nhập tay nếu nghiệp vụ cho phép |
| Định vị tự động | Không có quyền hoặc không lấy được vị trí | Cho chọn địa điểm và đánh dấu nguồn nhập |
| Gửi tệp lớn | Mạng yếu hoặc bị gián đoạn | Lưu hàng chờ, hiển thị tiến trình và cho thử lại |
| Sinh trắc học để mở nhanh | Không hỗ trợ hoặc xác thực không thành công | Quay về phương thức đăng nhập đã được phê duyệt |

Phương án thay thế phải tuân thủ yêu cầu bảo mật và nghiệp vụ. Không bỏ bước xác minh bắt buộc chỉ để tăng tỷ lệ hoàn thành.

### 4.3. Quyền truy cập là một phần của hành trình giá trị

Không nên hỏi mọi quyền ngay khi mở ứng dụng chỉ vì có thể sẽ dùng đến. Một lời yêu cầu quyền cần gắn với thao tác mà người dùng hiểu được, giải thích lợi ích cụ thể và có cách xử lý khi bị từ chối.

Với mỗi quyền cần thiết, mô tả bốn trạng thái: chưa yêu cầu, được chấp thuận, bị từ chối, thay đổi sau đó. Tiêu chí chấp nhận phải bao gồm cả việc tiếp tục dùng các phần không cần quyền đó. Không đánh đồng đồng ý quyền hệ điều hành với mọi dạng đồng ý thu thập hay sử dụng dữ liệu.

Thông báo đẩy cũng không phải một kênh giao nhận chắc chắn. Người dùng có thể tắt thông báo, thiết bị không kết nối hoặc việc hiển thị bị trì hoãn. Nếu một thông tin quan trọng cần được nhìn thấy, sản phẩm nên có trạng thái hoặc hộp thư trong ứng dụng phù hợp, thay vì coi “đã gửi thông báo” là “người dùng đã biết”.

### 4.4. Ngoại tuyến và gián đoạn phải có ngôn ngữ trạng thái rõ ràng

Những trạng thái như “đã lưu trên thiết bị”, “đang chờ gửi”, “đang gửi”, “đã được máy chủ ghi nhận” và “cần xử lý xung đột” mang ý nghĩa khác nhau. Nếu giao diện chỉ hiện một dấu tích cho tất cả, người dùng có thể tin công việc đã xong trong khi dữ liệu chưa rời thiết bị.

PM nên xác định:

- Khi nào một thao tác được coi là hoàn tất từ góc nhìn người dùng và hệ thống?
- Người dùng có thể rời ứng dụng ở bước nào mà không mất dữ liệu?
- Thao tác gửi lại có tạo bản ghi trùng hoặc giao dịch trùng không?
- Nếu nhiều thiết bị sửa cùng nội dung, ai được quyết định phiên bản cuối?
- Lỗi nào có thể tự thử lại và lỗi nào cần người dùng hành động?

Đây là các quy tắc nghiệp vụ cần được thống nhất trước khi viết thông báo lỗi hoặc đo tỷ lệ thành công.

## 5. Lập lộ trình và phát hành theo mức độ rủi ro

### 5.1. Ưu tiên cả giá trị mới và khả năng duy trì giá trị hiện có

Nếu chỉ xếp ưu tiên theo số người yêu cầu tính năng mới, những cải thiện như giảm lỗi trên máy yếu, giữ bản nháp sau gián đoạn hay tương thích bản cũ rất dễ bị đẩy lùi. Nhưng chúng có thể là điều kiện để người dùng nhận được giá trị đã được quảng bá.

Một cách so sánh công việc là xem đồng thời:

1. Quy mô và tầm quan trọng của nhóm bị ảnh hưởng.
2. Mức độ cản trở nhiệm vụ cốt lõi hoặc gây mất dữ liệu.
3. Bằng chứng và độ chắc chắn của nguyên nhân.
4. Chi phí triển khai, kiểm thử và hỗ trợ nhiều phiên bản.
5. Khả năng khôi phục khi triển khai sai.

Không ép mọi rủi ro vào một điểm số duy nhất. Sự cố mất dữ liệu hoặc rủi ro bảo mật có thể cần xử lý theo mức nghiêm trọng, kể cả khi nhóm bị ảnh hưởng nhỏ.

### 5.2. Thiết kế phát hành từng phần bằng cổng quyết định

Kế hoạch mở dần không nên chỉ là “ngày đầu 5%, ngày sau 50%, rồi 100%”. Mỗi bước cần trả lời:

- Nhóm nào được nhận bản hoặc được bật tính năng?
- Chỉ số nào phải đạt và chỉ số bảo vệ nào không được xấu đi?
- Cần bao nhiêu quan sát và bao lâu để nhìn thấy hành vi liên quan?
- Dấu hiệu nào yêu cầu giữ nguyên, tạm dừng hay tắt tính năng?
- Ai ra quyết định và ai trực hỗ trợ khi mở rộng?

Tỷ lệ phân phối do kênh cung cấp không nhất thiết bằng tỷ lệ thiết bị đang hoạt động đã cập nhật. Nhóm nhận bản sớm cũng có thể không đại diện cho toàn bộ người dùng. Cần quan sát thành phần thực tế của nhóm đã nhận và đã sử dụng, thay vì chỉ nhìn mức phần trăm cấu hình.

Không dùng chung một giả định cơ chế cho cả hai cửa hàng. Google Play cho phép tăng tỷ lệ staged rollout và dừng phân phối thêm, nhưng người đã nhận bản vẫn giữ bản đó; xem [hướng dẫn staged rollout của Google Play](https://support.google.com/googleplay/android-developer/answer/6346149?hl=en). Với Apple, phased release áp dụng cho cập nhật tự động theo giai đoạn, trong khi người dùng vẫn có thể tải cập nhật thủ công; xem [hướng dẫn phased release của Apple](https://developer.apple.com/help/app-store-connect/update-your-app/release-a-version-update-in-phases/). Vì vậy, kiểm soát phân phối bản ứng dụng không thay thế việc kiểm soát điều kiện bật tính năng.

Các ngưỡng phải được chọn theo sản phẩm, dữ liệu nền và mức nghiêm trọng. Một chỉ số trung bình ổn không được phép che sự cố mất dữ liệu ở một nhóm nhỏ.

### 5.3. Phân biệt các cách ứng phó khi phát hành gặp lỗi

| Biện pháp | Có thể làm được | Không nên mặc định rằng có thể làm được |
|---|---|---|
| Dừng mở rộng phân phối | Hạn chế thêm người nhận bản lỗi theo cơ chế kênh | Gỡ ngay bản đã cài khỏi mọi thiết bị |
| Tắt tính năng từ xa | Ngừng một luồng đã có cơ chế kiểm soát | Sửa mã lỗi hoặc bảo đảm máy ngoại tuyến nhận lệnh tức thì |
| Điều chỉnh phía máy chủ | Giảm tác động nếu lỗi nằm trong phần có thể kiểm soát | Khôi phục dữ liệu đã mất cục bộ hoặc sửa mọi lỗi giao diện |
| Phát hành bản sửa | Đưa mã sửa đến người dùng qua quy trình phân phối | Khiến tất cả người dùng cập nhật ngay lập tức |

Vì không thể dựa vào một thao tác “quay lui” như trên web, kế hoạch phát hành cần có giới hạn phạm vi ảnh hưởng, khả năng tắt phần rủi ro và hướng dẫn hỗ trợ trước khi mở rộng.

## 6. Đo lường mà không nhầm phiên bản với tác động sản phẩm

### 6.1. Tách kết quả người dùng và sức khỏe vận hành

Hai nhóm chỉ số cần được xem cùng nhau:

| Nhóm | Ví dụ | Câu hỏi |
|---|---|---|
| Kết quả sản phẩm | Hoàn tất nhiệm vụ, thời gian đến giá trị đầu tiên, quay lại làm việc | Người dùng có giải quyết được vấn đề tốt hơn không? |
| Sức khỏe vận hành | Phiên có lỗi nghiêm trọng, thời gian phản hồi, đồng bộ thất bại, mất dữ liệu | Giá trị có được cung cấp ổn định không? |

Cần ghi rõ định nghĩa. “Tỷ lệ phiên không bị crash” khác “tỷ lệ người dùng không gặp crash”. Một người có nhiều phiên có thể tác động mạnh đến chỉ số theo phiên. Chỉ số phản hồi theo phân vị, chẳng hạn p95, giúp nhìn nhóm trải nghiệm chậm hơn thay vì chỉ nhìn trung bình; p95 là ngưỡng mà 95% quan sát không vượt quá trong tập đo đã xác định.

Cũng phải phân biệt thời gian bấm nút đến lúc máy lưu cục bộ với thời gian đến lúc máy chủ xác nhận. Chọn sai điểm kết thúc có thể khiến báo cáo tốt hơn trong khi người dùng vẫn phải chờ.

### 6.2. Chuẩn bị chiều phân tích có mục đích

Đối với một luồng quan trọng, các thuộc tính có thể hữu ích gồm:

- Nền tảng, phiên bản ứng dụng và số bản dựng.
- Nhóm phiên bản hệ điều hành và lớp năng lực thiết bị.
- Trạng thái mạng, quyền liên quan, luồng mới hay luồng cũ.
- Nhóm thử nghiệm, trạng thái bật tính năng, thời điểm tiếp xúc đầu tiên.
- Tài khoản mới hay quay lại; cài mới hay nâng cấp nếu đo được hợp lệ.

Không thu thập mọi dữ liệu thiết bị chỉ vì tiện phân tích. Chỉ giữ dữ liệu cần cho câu hỏi đã xác định, giảm độ chi tiết không cần thiết và áp dụng quy tắc bảo vệ dữ liệu phù hợp. Tránh đưa nội dung nhạy cảm hoặc giá trị người dùng nhập vào sự kiện đo lường.

Cần kiểm tra chất lượng sự kiện trước khi diễn giải kết quả: bản cũ có gửi cùng tên sự kiện không, có gửi lại khi mất mạng không, dữ liệu đến muộn có được xử lý đúng không, và việc thay đổi mã đo có làm thay đổi mẫu số không?

### 6.3. Vì sao so sánh bản mới với bản cũ dễ sai

Người cập nhật sớm có thể dùng thiết bị tốt hơn, sử dụng thường xuyên hơn hoặc thuộc nhóm khách hàng khác. Nếu tỷ lệ hoàn thành của bản mới cao hơn, chưa thể kết luận toàn bộ chênh lệch là do tính năng.

Các cách tăng độ tin cậy gồm:

- So sánh trong cùng nhóm thiết bị và điều kiện sử dụng.
- Quan sát cùng định nghĩa trong cùng cửa sổ thời gian.
- Tách cài mới với nâng cấp khi hai hành trình khác nhau.
- Thử nghiệm ngẫu nhiên trong nhóm đã đủ điều kiện sử dụng tính năng nếu khả thi và phù hợp.
- Đối chiếu hành vi với phản hồi thực tế và dấu vết lỗi đã được phép thu thập.

Khi thử nghiệm, xác định đơn vị phân nhóm là tài khoản hay thiết bị. Nếu một người dùng nhiều thiết bị, việc phân nhóm không nhất quán có thể làm họ tiếp xúc cả hai trải nghiệm. Cấu hình thử nghiệm nên có tính ổn định và phải phân biệt **được phân vào nhóm** với **thực sự tiếp xúc tính năng**. Việc chỉ chọn những người đã tương tác sau phân nhóm để so sánh có thể tạo sai lệch; kế hoạch phân tích cần được thống nhất trước.

## 7. Sản phẩm mẫu: ra mắt luồng gửi biên bản mới

Các dữ kiện và con số dưới đây là giả định học tập độc lập, không phải số liệu thị trường hay tiêu chuẩn phát hành.

### 7.1. Bối cảnh và giả thuyết

Ứng dụng FieldNote phục vụ nhân viên ghi nhận công việc. Nhóm sản phẩm muốn tăng tỷ lệ gửi biên bản bằng cách giảm số bước xác nhận trong bản 3.2. Nhóm giữ nguyên quy tắc nghiệp vụ và triển khai thử nghiệm trong tập tài khoản đủ điều kiện đã có bản ứng dụng phù hợp.

Dữ liệu minh họa ghi nhận trong bảy ngày, trên cùng ba nhóm phân tích. Mỗi tài khoản tham gia đúng một lần gửi đầu tiên, ở một thiết bị được ghi nhận, và được gán ổn định vào một trong hai nhóm. “Thành công” nghĩa là máy chủ xác nhận nhận biên bản trong vòng 24 giờ từ lần bắt đầu; các lần bắt đầu đều đã đủ 24 giờ quan sát trước khi tổng hợp.

| Nhóm thiết bị | Đối chứng: thành công / bắt đầu | Luồng mới: thành công / bắt đầu |
|---|---:|---:|
| Android, nhóm bộ nhớ hạn chế | 360 / 500 | 330 / 500 |
| Android, các thiết bị còn lại trong phạm vi | 820 / 1.000 | 880 / 1.000 |
| iOS, các thiết bị trong phạm vi | 430 / 500 | 450 / 500 |
| Tổng | 1.610 / 2.000 | 1.660 / 2.000 |

Tỷ lệ tổng tăng từ 80,5% lên 83%, tương đương **2,5 điểm phần trăm**. Đây không phải tăng 2,5% tương đối; mức tăng tương đối là khoảng 3,1% so với mức đối chứng.

Nhưng theo nhóm:

- Android bộ nhớ hạn chế: từ 72% xuống 66%, giảm 6 điểm phần trăm.
- Android còn lại: từ 82% lên 88%, tăng 6 điểm phần trăm.
- iOS: từ 86% lên 90%, tăng 4 điểm phần trăm.

Số liệu mô tả cho thấy lợi ích không đồng đều. Chỉ nhìn tổng sẽ bỏ qua nhóm bị ảnh hưởng bất lợi. Các mức chênh lệch này chưa tự chứng minh ý nghĩa thống kê hay cơ chế gây lỗi; cần xem thiết kế thử nghiệm, độ bất định, tính toàn vẹn sự kiện và dữ liệu bổ sung.

### 7.2. Cách ra quyết định sản phẩm

Không nên mở toàn bộ chỉ vì chỉ số tổng tăng. Một quyết định thận trọng là giữ nguyên quy mô thử nghiệm, điều tra nhóm bộ nhớ hạn chế và chỉ cân nhắc mở rộng từng nhóm sau khi đánh giá đủ bằng chứng.

Các câu hỏi cần giải quyết:

1. Mức giảm xảy ra ở bước chọn ảnh, lưu nháp hay gửi lên máy chủ?
2. Luồng mới có giữ nhiều ảnh trong bộ nhớ hoặc làm người dùng rời luồng trước khi lưu không?
3. Sự kiện bắt đầu và thành công có cùng định nghĩa giữa hai nhóm không?
4. Có trường hợp mất dữ liệu, biên bản trùng hoặc chỉ là gửi chậm quá cửa sổ 24 giờ?
5. Kết quả có tập trung ở một số bản dựng, phiên bản hệ điều hành hoặc tình trạng mạng không?

Những câu hỏi này tạo giả thuyết cần kiểm tra, không phải kết luận rằng nguyên nhân chắc chắn là bộ nhớ. Đội sản phẩm phối hợp kỹ thuật xác minh trước khi chốt giải pháp.

Nếu xác nhận luồng mới chưa đáp ứng nhóm máy bộ nhớ hạn chế, phương án có thể là giữ luồng cũ cho nhóm đó trong thời gian cải thiện, miễn là cơ chế phân nhóm đáng tin cậy và không vi phạm yêu cầu nghiệp vụ. Không nên loại nhóm này khỏi báo cáo để làm đẹp tỷ lệ tổng.

### 7.3. Kế hoạch phát hành sau khi sửa

Một kế hoạch có thể gồm:

- Xác nhận luồng nâng cấp giữ nguyên bản nháp đang chờ gửi.
- Kiểm thử đường hoàn thành trên thiết bị đại diện, mạng gián đoạn và quyền camera bị từ chối.
- Mở lại ở quy mô giới hạn với ngưỡng dừng được thống nhất trước.
- Theo dõi cả hoàn thành trong 24 giờ, mất dữ liệu, thời gian gửi và yêu cầu hỗ trợ.
- Đảm bảo những người vẫn dùng bản cũ tiếp tục gửi theo hợp đồng còn được hỗ trợ.
- Chỉ truyền thông tính năng cho nhóm đã đủ điều kiện, kèm hướng dẫn cập nhật khi cần.

Nếu nhận thấy mất dữ liệu thật, việc bảo vệ người dùng và khoanh vùng sự cố phải được ưu tiên hơn việc chờ đủ thời gian thử nghiệm để tối ưu chuyển đổi.

### 7.4. Đầu ra hoàn chỉnh: hồ sơ quyết định FieldNote 3.2

Hồ sơ dưới đây chuyển dữ liệu ở mục 7.1 thành quy tắc thực thi và nghiệm thu. Những quy tắc bổ sung là thiết kế của ca học tập, không phải mô tả một hệ thống đang vận hành.

**Quyết định hiện tại:** Không mở rộng luồng mới trên bất kỳ nhóm nào trong khi điều tra mức giảm ở Android bộ nhớ hạn chế. PM chịu trách nhiệm quyết định mở rộng; phụ trách kỹ thuật xử lý sự cố và cơ chế tắt; phân tích dữ liệu xác nhận định nghĩa sự kiện, phân nhóm và độ bất định. Trường hợp mất dữ liệu được xác nhận kích hoạt xử lý sự cố ngay, không chờ đủ bảy ngày.

**Phạm vi và điều kiện:** Luồng mới chỉ dành cho tài khoản thử nghiệm đã gán ổn định, ứng dụng 3.2 có bản dựng nằm trong danh sách đã kiểm thử và máy chủ xác nhận hỗ trợ hợp đồng gửi tương ứng. Các trường hợp khác tiếp tục luồng cũ nếu còn được hỗ trợ. Không suy ra khả năng tham gia chỉ từ nhãn “3.2”. Trong ca này, nghiệp vụ cho phép chọn ảnh có sẵn thay vì chụp mới; không cho bỏ bằng chứng ảnh bắt buộc.

| Thời điểm hoặc điều kiện | Quy tắc và đầu ra người dùng phải nhận | Bằng chứng nghiệm thu |
|---|---|---|
| Tạo biên bản, chưa có mạng | Chỉ báo “Đã lưu trên thiết bị” sau khi lưu bền vững thành công; cho thấy “Chờ gửi” riêng | Đóng rồi mở ứng dụng vẫn thấy đúng nội dung và trạng thái |
| Hết dung lượng, lưu thất bại | Không báo đã lưu; giữ nội dung trong phiên khi còn có thể và hướng dẫn giải phóng chỗ trống | Thử lưu thất bại không tạo dấu xác nhận thành công giả |
| Từ chối quyền camera | Không hỏi lặp vô hạn; cho chọn ảnh có sẵn nếu truy cập hợp lệ, hoặc giữ nháp chưa đủ bằng chứng | Không thể gửi khi thiếu ảnh bắt buộc; phần nhập văn bản vẫn dùng được |
| Có mạng và người dùng gửi | Dùng một mã thao tác ổn định cho biên bản, chuyển “Đang gửi”; chỉ báo “Đã gửi” khi nhận xác nhận máy chủ | Có mã biên nhận để đối chiếu; không lấy sự kiện bấm gửi làm thành công |
| Máy chủ đã nhận nhưng phản hồi bị mất | Giữ trạng thái chưa xác nhận; lần thử lại dùng cùng mã thao tác, máy chủ trả kết quả đã có | Chỉ tồn tại một biên bản nghiệp vụ dù gửi lại nhiều lần |
| Nâng cấp khi có nháp đang chờ | Giữ nội dung và mã thao tác qua nâng cấp; không tạo lại bản sao nháp như một yêu cầu mới | Nháp vẫn gửi được sau nâng cấp; dù thử lại nhiều lần, máy chủ chỉ ghi nhận một biên bản nghiệp vụ |

**Cổng đo và mở rộng:** Báo cáo chỉ số thành công trong 24 giờ theo đúng tài khoản và lần bắt đầu đầu tiên ở mục 7.1; giữ riêng ba nhóm thiết bị. Ghi nhận trường hợp mất dữ liệu, gửi trùng và tuổi của hàng chờ bên cạnh tỷ lệ hoàn thành. Trước khi thử lại, nhóm phải chốt kế hoạch phân tích, cỡ mẫu và mức suy giảm chấp nhận được theo nhóm, dựa trên dữ liệu nền; chưa chốt được thì không mở lại. Đủ mẫu chỉ là điều kiện cần: thiếu dữ liệu đối chiếu hoặc chưa đóng điều tra chất lượng cũng phải giữ nguyên. Mất dữ liệu hoặc gửi trùng đã xác nhận là điều kiện dừng ngay trong ca này, kể cả chỉ số tổng tăng.

**Đường xử lý ngoại lệ:** Nếu tắt luồng mới, nháp đã tạo vẫn phải mở và gửi được qua đường phục hồi đã kiểm thử; không xóa hàng chờ khi tắt cờ. Máy ngoại tuyến có thể chưa nhận lệnh tắt, nên không xem cấu hình từ xa là biện pháp bảo vệ tức thời cho mọi máy. Hỗ trợ hướng dẫn giữ nháp và tránh gỡ ứng dụng khi dữ liệu chưa được máy chủ xác nhận. Nếu chưa chứng minh được đường phục hồi này, chưa cho ra mắt lại.

Ba lựa chọn thiết kế cần giải thích khi duyệt hồ sơ:

1. **Tách lưu cục bộ khỏi xác nhận máy chủ:** tránh làm người dùng tin đồng nghiệp đã nhận biên bản trong khi dữ liệu vẫn nằm trên máy. Trạng thái lưu phải dựa vào kết quả lưu thật, không chỉ dựa vào thao tác bấm nút.
2. **Giữ mã thao tác qua thử lại và nâng cấp:** một lần mất phản hồi không được biến thành hai biên bản; đây là yêu cầu kết quả nghiệp vụ để kỹ thuật thiết kế chống trùng xuyên suốt.
3. **Giữ nguyên mẫu số và phân nhóm:** không loại người bị lỗi khỏi báo cáo hoặc đổi từ “bắt đầu” sang “bấm gửi” sau khi thấy kết quả xấu. Nhờ vậy đội thấy được mức giảm 6 điểm phần trăm ở nhóm bộ nhớ hạn chế thay vì chỉ nhìn mức tăng tổng.

## 8. Bộ quyết định PM cần chốt trước một lần ra mắt

Thay vì viết “hỗ trợ Android và iOS” rồi chuyển toàn bộ rủi ro sang kiểm thử, hãy tạo một hồ sơ quyết định ngắn, đủ để thiết kế, kỹ thuật, phân tích và hỗ trợ cùng hiểu.

### Phạm vi giá trị và đối tượng

- Công việc người dùng cần hoàn thành và thay đổi kết quả kỳ vọng.
- Nền tảng, thị trường, kênh, nhóm khách hàng và năng lực thiết bị trong phạm vi.
- Những trường hợp chưa hỗ trợ và phương án thay thế được phép.

### Hợp đồng trải nghiệm

- Trạng thái thành công, đang chờ, lỗi có thể phục hồi và lỗi cần hỗ trợ.
- Cách bảo vệ dữ liệu khi mất mạng, thoát ứng dụng hoặc nâng cấp.
- Hành vi khi quyền bị từ chối hoặc phần cứng cần thiết không sẵn sàng.
- Các tiêu chí tiếp cận như cỡ chữ, đọc màn hình và khả năng thao tác trên kích thước màn hình mục tiêu.

### Phân phối và phiên bản

- Bản ứng dụng, bản dựng và điều kiện máy chủ cần có.
- Nhóm nhận trước, cách kiểm tra khả năng nhận bản và điều kiện mở rộng.
- Mốc phát hành mã, bật tính năng và truyền thông được tách riêng.
- Chính sách hỗ trợ bản cũ, nhắc cập nhật và ngừng hỗ trợ.

### Đo lường và an toàn

- Một chỉ số kết quả chính, định nghĩa mẫu số và cửa sổ đo.
- Chỉ số bảo vệ, ngưỡng dừng, mức nghiêm trọng không được chấp nhận.
- Phân nhóm tối thiểu để phát hiện nhóm bị bỏ lại.
- Chủ quyết định, người theo dõi, cách tắt tính năng hoặc phát hành sửa và hướng dẫn cho hỗ trợ.

Một tiêu chí chấp nhận tốt có thể là: “Khi mất mạng sau khi lưu biên bản, mở lại ứng dụng vẫn thấy nội dung và trạng thái chờ gửi; chỉ chuyển sang đã gửi sau xác nhận của máy chủ; thao tác thử lại không tạo biên bản trùng”. Nó kiểm chứng được và gắn trực tiếp với niềm tin của người dùng hơn câu “hỗ trợ offline tốt”.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| “Đã được duyệt nên hôm nay mọi khách hàng đều dùng được” | Gộp xét duyệt, phân phối, cài đặt và bật tính năng; truyền thông trước khả năng tiếp cận | Tách các mốc và kiểm tra một tài khoản, thiết bị mục tiêu từ cài bản đến hoàn thành nhiệm vụ trước khi thông báo |
| Lấy tỷ lệ rollout 20% làm tỷ lệ tiếp nhận 20% | Cấu hình kênh không phải hành vi cập nhật; dự báo mức tiếp xúc và tải hỗ trợ sai | Đo riêng thiết bị hoạt động đã dùng bản mới / thiết bị hoạt động đủ điều kiện trong cùng kỳ |
| Mở toàn bộ vì tổng hoàn thành tăng | Chỉ nhìn trung bình che nhóm Android bộ nhớ hạn chế giảm 72% xuống 66% | Giữ quy mô, kiểm tra chất lượng dữ liệu và nguyên nhân theo nhóm; chỉ mở khi cổng an toàn và bằng chứng đều đạt |
| Hiện “Đã gửi” ngay sau lưu nháp | Nhầm lưu trên máy với máy chủ đã nhận; người dùng ngừng theo dõi công việc chưa đến nơi | Tách “Đã lưu trên thiết bị”, “Chờ gửi”, “Đang gửi”, “Đã gửi”; trạng thái cuối cần biên nhận máy chủ |
| Chặn mọi bản cũ mà chưa kiểm tra thiết bị không nâng cấp được | Coi ép cập nhật là giải pháp chung; người dùng có thể mất đường làm việc và nháp bị mắc kẹt | Phân nhóm khả năng nâng cấp, kiểm thử xuất hoặc đồng bộ dữ liệu, chốt lộ trình hỗ trợ trước khi chặn |
| Dừng rollout rồi coi sự cố đã hết | Nhầm dừng phân phối với thu hồi bản đã cài; lỗi tiếp tục xảy ra trên máy đã nhận | Theo dõi tập đã cài, tắt phần rủi ro khi có thể, bảo vệ nháp và phát hành bản sửa; kiểm chứng tác dụng từng biện pháp |

## Bài thực hành

Các dữ kiện bài tập dưới đây là giả định học tập; mỗi bài độc lập và không cộng dồn người dùng hoặc thiết bị giữa các bài.

### Bài 1. Tính đúng mức tiếp nhận

Trong bảy ngày có 2.400 thiết bị hoạt động đủ điều kiện. Có 840 thiết bị dùng bản 3.2 ít nhất một lần, trong đó 120 thiết bị cũng từng dùng bản 3.1 trong kỳ. Kênh phân phối đang đặt rollout 50%; hệ thống ghi nhận 9.000 phiên hợp lệ, có thông tin phiên bản, nhưng chưa tách theo bản.

**Đầu ra:** Tính tỷ lệ tiếp nhận 3.2 theo thiết bị; giải thích cách tính 120 thiết bị chuyển bản; nêu một chỉ số chưa thể tính và dữ liệu cần thêm. Giải thích vì sao tỷ lệ rollout không thay cho kết quả tính được.

### Bài 2. Quyết định khi hai nhóm đi ngược nhau

Một thử nghiệm dùng lần thực hiện đầu tiên của mỗi tài khoản, gán ngẫu nhiên và ổn định. Mọi lần bắt đầu đã đủ 24 giờ quan sát. Nhóm máy bộ nhớ hạn chế có đối chứng 160/200 thành công và luồng mới 140/200; nhóm còn lại có đối chứng 640/800 và luồng mới 700/800. Chưa có kiểm định độ bất định, xác minh nguyên nhân hoặc kết quả rà soát mất dữ liệu.

**Đầu ra:** Tính tỷ lệ tổng, chênh lệch điểm phần trăm theo nhóm; viết quyết định mở rộng hay giữ nguyên và ba kiểm tra cần làm trước quyết định tiếp theo. Không kết luận nguyên nhân chỉ từ tên nhóm thiết bị.

### Bài 3. Đặc tả tình huống mất xác nhận

Ứng dụng ghi công việc bắt buộc có một ảnh chứng minh. Nghiệp vụ cho phép chọn ảnh có sẵn; người dùng từ chối camera. Sau khi lưu nháp và chọn ảnh hợp lệ, họ gửi: máy chủ đã tạo biên bản nhưng thiết bị mất mạng trước khi nhận phản hồi. Người dùng đóng ứng dụng, nâng cấp rồi thử gửi lại.

**Đầu ra:** Viết bốn tiêu chí Given–When–Then tương ứng quyền bị từ chối, lưu nháp, mất phản hồi, gửi lại sau nâng cấp; nêu bằng chứng xác nhận chỉ có một biên bản. Không bỏ điều kiện ảnh bắt buộc hoặc dùng “bấm gửi” làm thành công.

### Bài 4. Quyết định kết thúc hỗ trợ

Bạn quản lý một ứng dụng mà một nhóm thiết bị cũ không thể cài bản tiếp theo. Nhóm này chiếm 8% thiết bị hoạt động trong 30 ngày; chưa có dữ liệu về giá trị hợp đồng, nhiệm vụ sử dụng hoặc khả năng thay thiết bị. Đội đề nghị chặn toàn bộ bản cũ để giảm chi phí hỗ trợ.

**Đầu ra:** Hãy viết một quyết định tạm thời gồm:

1. Những dữ kiện cần bổ sung trước khi duyệt chặn.
2. Cách duy trì hoặc kết thúc hỗ trợ mà không khiến dữ liệu người dùng bị mắc kẹt.
3. Chỉ số và phân nhóm cần theo dõi trong giai đoạn chuyển đổi.
4. Điều kiện khiến bạn phải đẩy nhanh việc ngừng hỗ trợ thay vì tiếp tục kéo dài.

## Câu hỏi tự kiểm tra

1. Vì sao hai thiết bị cùng nhãn phiên bản 3.2 vẫn có thể không dùng được cùng một tính năng?
2. Phát hành bản ứng dụng khác bật tính năng từ xa ở quyền kiểm soát nào?
3. Vì sao không nên xem “thông báo đẩy đã gửi” là “người dùng đã biết”?
4. Quyền camera bị thu hồi sau lần dùng trước thì sản phẩm cần kiểm chứng điều gì trước lần chụp tiếp theo?
5. Tăng từ 80% lên 84% là tăng bao nhiêu điểm phần trăm và bao nhiêu phần trăm tương đối? Hai cách diễn đạt khác nhau ở đâu?
6. Vì sao chỉ so sánh người chủ động cập nhật bản mới với người giữ bản cũ chưa chứng minh tác động nhân quả?

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–4</summary>

**Bài 1.** Tỷ lệ tiếp nhận là 840 / 2.400 = **35%**. Không trừ hoặc đếm hai lần 120 thiết bị đã chuyển bản vì tiêu chí là “đã dùng 3.2 ít nhất một lần trong kỳ”. Chưa thể tính tỷ trọng phiên chạy 3.2 vì thiếu số phiên theo phiên bản; cần tách 9.000 phiên theo bản bằng cùng quy tắc thu thập. Rollout 50% mô tả phạm vi phân phối cấu hình, không xác nhận 50% thiết bị hoạt động đã cập nhật.

**Bài 2.** Đối chứng tổng = 800/1.000 = **80%**; luồng mới = 840/1.000 = **84%**, tăng 4 điểm phần trăm. Nhóm bộ nhớ hạn chế từ 80% xuống 70%, giảm **10 điểm phần trăm**; nhóm còn lại từ 80% lên 87,5%, tăng **7,5 điểm phần trăm**. Giữ nguyên quy mô thay vì mở rộng vì tổng tăng che nhóm suy giảm và chưa có bằng chứng an toàn. Ba kiểm tra: (1) đối chiếu sự kiện bắt đầu, xác nhận máy chủ, cửa sổ 24 giờ và gán nhóm; (2) truy vết bước thất bại, nháp và gửi trùng trên thiết bị đại diện; (3) đánh giá độ bất định theo kế hoạch phân tích và phản hồi hỗ trợ. Chưa thể quy lỗi cho bộ nhớ chỉ bằng tương quan phân nhóm.

**Bài 3.** Một bộ tiêu chí phù hợp là:

- **Given** camera bị từ chối, **When** người dùng thêm ảnh, **Then** cho chọn ảnh có sẵn bằng cơ chế truy cập hợp lệ; nếu chưa có ảnh thì giữ nháp và không cho gửi, vì bằng chứng vẫn bắt buộc.
- **Given** nội dung và ảnh hợp lệ, **When** lưu nháp thành công rồi đóng ứng dụng, **Then** mở lại vẫn thấy nội dung cùng mã thao tác và trạng thái chưa gửi; lưu trên máy không chứng minh máy chủ đã nhận.
- **Given** máy chủ đã nhận nhưng phản hồi bị mất, **When** thiết bị chưa đối chiếu được kết quả, **Then** không báo thành công giả và không sinh mã thao tác mới; trạng thái phải thể hiện đang chờ xác nhận.
- **Given** nháp còn mã thao tác sau nâng cấp, **When** gửi lại, **Then** máy chủ trả biên nhận của biên bản đã có và ứng dụng mới báo đã gửi. Đối chiếu một mã thao tác với đúng một biên bản nghiệp vụ và một biên nhận, không chỉ đếm sự kiện bấm nút, vì nhiều lần thử có thể cùng một yêu cầu.

**Bài 4.** Quyết định tạm thời: chưa duyệt chặn hàng loạt chỉ từ tỷ trọng 8%; ưu tiên bổ sung bằng chứng và xác minh đường chuyển tiếp trước khi chốt thời hạn.

Một câu trả lời vững không kết luận từ con số 8% đơn lẻ. Cần biết nhóm đó là ai, công việc nào sẽ bị chặn, có khách hàng được cam kết hỗ trợ không, dữ liệu nào chỉ còn trên thiết bị và người dùng có đường nâng cấp khả thi hay không. Đồng thời cần làm rõ chi phí duy trì thật sự và rủi ro của hợp đồng kỹ thuật cũ.

Phương án chuyển tiếp có thể gồm thông báo theo nhóm, thời hạn rõ ràng, hỗ trợ xuất hoặc đồng bộ dữ liệu, một phần chức năng còn dùng được và hướng dẫn liên hệ hỗ trợ. Đây là các lựa chọn cần được xác nhận tính khả thi, không phải lời hứa sẵn có. Nếu có rủi ro bảo mật nghiêm trọng hoặc không còn cách cung cấp an toàn, việc ngừng hỗ trợ có thể phải sớm hơn, đi kèm kế hoạch giảm tác động cụ thể.

Theo dõi không chỉ tỷ lệ cập nhật mà cả tỷ lệ hoàn thành công việc, người bị chặn không thể nâng cấp, bản nháp chưa đồng bộ và số yêu cầu hỗ trợ. Mục tiêu không phải đưa tất cả người dùng lên một số phiên bản đẹp trên báo cáo; mục tiêu là bảo đảm sản phẩm tiếp tục cung cấp giá trị đáng tin cậy trong một hệ sinh thái có nhiều phiên bản và nhiều điều kiện sử dụng.

</details>

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. **Nhãn phiên bản không đủ xác định trải nghiệm.** Bản dựng, hệ điều hành, quyền, năng lực thiết bị, điều kiện tài khoản và cờ tính năng có thể khác; phải kiểm tra giao của các điều kiện này.
2. **Phát hành đưa mã đến thiết bị, còn cờ từ xa chọn hành vi đã có sẵn trong mã.** Cờ không sửa mã chưa cài và máy ngoại tuyến chưa chắc nhận cấu hình mới, nên cần phương án mặc định và phục hồi.
3. **Gửi không bảo đảm được hiển thị hoặc được đọc.** Quyền thông báo, kết nối và trạng thái thiết bị ảnh hưởng việc nhận; thông tin quan trọng cần một nơi tra cứu trạng thái trong ứng dụng, không chỉ dựa vào push.
4. **Kiểm tra quyền hiện tại và đường thay thế được phép.** Quyền từng được cấp không bảo đảm còn hiệu lực; khi thiếu quyền phải giải thích và giữ các phần không cần camera, thay vì làm mất nội dung hoặc hỏi lặp vô hạn.
5. **Tăng 4 điểm phần trăm và 5% tương đối.** Hiệu tỷ lệ là 84% − 80% = 4 điểm phần trăm; mức tăng so với nền là 4/80 = 5%. Dùng lẫn hai cách có thể làm người đọc đánh giá sai quy mô tác động.
6. **Hai nhóm tự chọn có thể khác nhau từ trước.** Người cập nhật sớm có thể dùng máy tốt hoặc dùng thường xuyên hơn; cần thiết kế so sánh phù hợp, chẳng hạn phân nhóm ngẫu nhiên trong tập đủ điều kiện, cùng định nghĩa chỉ số và cửa sổ quan sát.

</details>

## Checklist nghiệm thu

- [ ] Nêu rõ công việc cốt lõi, nhóm người dùng, nền tảng và kênh phân phối trong phạm vi ra mắt.
- [ ] Tách mốc xét duyệt, phân phối, cài đặt, bật tính năng và truyền thông; mỗi mốc có điều kiện xác nhận.
- [ ] Định danh phiên bản, bản dựng và điều kiện máy chủ; kiểm chứng tài khoản, thiết bị đủ điều kiện thay vì chỉ kiểm tra nhãn phiên bản.
- [ ] Có kết quả kiểm thử nâng cấp giữ nguyên nháp và mã thao tác đang chờ, không làm mắc kẹt dữ liệu bản cũ.
- [ ] Có tiêu chí nghiệm thu riêng cho từ chối hoặc thu hồi quyền, mạng gián đoạn, thiếu dung lượng và mở lại ứng dụng.
- [ ] Phân biệt lưu cục bộ, chờ gửi và xác nhận máy chủ; chứng minh thử lại không tạo biên bản trùng.
- [ ] Chỉ số tiếp nhận và hoàn thành có đơn vị đếm, mẫu số, nguồn dữ liệu và cửa sổ đo thống nhất giữa các bản.
- [ ] Báo cáo tách nhóm năng lực thiết bị mục tiêu, không loại nhóm lỗi hoặc người chưa hoàn thành để làm đẹp kết quả.
- [ ] Mỗi cổng mở rộng có kế hoạch bằng chứng, chỉ số bảo vệ, điều kiện giữ hoặc dừng và người chịu trách nhiệm quyết định.
- [ ] Phương án dừng phân phối, tắt tính năng, phục hồi nháp và phát hành sửa đã được diễn tập; nêu rõ giới hạn với máy đã cài hoặc đang ngoại tuyến.

## Tài liệu tham khảo

- [Google Play Console Help: Release app updates with staged rollouts](https://support.google.com/googleplay/android-developer/answer/6346149?hl=en). Tra cứu phạm vi rollout, tăng hoặc dừng phân phối và giới hạn đối với người đã nhận bản.
- [Apple App Store Connect Help: Release a version update in phases](https://developer.apple.com/help/app-store-connect/update-your-app/release-a-version-update-in-phases/). Tra cứu phased release cho cập nhật tự động, tạm dừng và khả năng tải thủ công ngoài nhịp phân phối.
- [Android Developers: Request runtime permissions](https://developer.android.com/training/permissions/requesting). Tra cứu xin quyền theo ngữ cảnh, kiểm tra quyền hiện tại và hành vi khi bị từ chối hoặc thu hồi để viết tiêu chí chấp nhận.
- [Android Developers: Build an offline-first app](https://developer.android.com/topic/architecture/data-layer/offline-first). Tra cứu khả năng hoạt động không có mạng, dữ liệu cục bộ và đồng bộ để thảo luận ranh giới cam kết sản phẩm với kỹ thuật.
