# Control population

Quần thể kiểm soát (control population) là tập hợp có phạm vi xác định gồm các kiểm soát hoặc các lần thực hiện kiểm soát mà tổ chức cần quản lý, theo dõi hay đánh giá. Khái niệm này quan trọng khi thiết kế hệ thống kiểm soát, lập kế hoạch kiểm tra và chứng minh rằng các rủi ro trọng yếu được bao phủ. Nếu quần thể không đầy đủ, tổ chức có thể bỏ sót kiểm soát quan trọng, chọn mẫu từ dữ liệu thiếu hoặc kết luận sai về hiệu lực vận hành.

Trong thực tế, thuật ngữ này có thể được dùng theo hai nghĩa gần nhau nhưng khác đơn vị phân tích. **Quần thể kiểm soát ở cấp thiết kế** là toàn bộ các kiểm soát thuộc phạm vi quản trị, thường được lưu trong control inventory hoặc control register. **Quần thể thực hiện kiểm soát** là toàn bộ các lần kiểm soát được thực hiện trong một khoảng thời gian, hoặc toàn bộ đối tượng mà kiểm soát áp dụng; đây thường là cơ sở để kiểm tra mẫu. Khi lập hồ sơ, cần ghi rõ đang nói đến loại quần thể nào để tránh nhầm danh sách kiểm soát với danh sách giao dịch hoặc lần thực hiện kiểm soát.

Ví dụ, kiểm soát “quản lý phê duyệt quyền truy cập” là một mục trong control inventory. Nếu kiểm soát được thực hiện cho từng yêu cầu cấp quyền, quần thể thực hiện trong quý có thể là tất cả yêu cầu cấp quyền được xử lý trong quý đó. Nếu kiểm soát là rà soát quyền hằng quý, quần thể thực hiện có thể là tất cả các kỳ rà soát đến hạn trong phạm vi, hoặc tất cả hệ thống/tài khoản phải được rà soát, tùy mục tiêu kiểm tra. Xác định đúng đơn vị là bước đầu để thiết kế, vận hành và đánh giá kiểm soát có thể kiểm chứng.

## Quần thể kiểm soát phục vụ điều gì?

Quần thể được xác định rõ giúp tổ chức trả lời:

- Những kiểm soát nào đang tồn tại để xử lý các rủi ro và nghĩa vụ trong phạm vi?
- Kiểm soát áp dụng cho hệ thống, dữ liệu, quy trình, đơn vị và nhà cung cấp nào?
- Có bao nhiêu lần kiểm soát phải được thực hiện trong một kỳ?
- Nguồn dữ liệu nào chứng minh danh sách đầy đủ và chính xác?
- Có đối tượng nào bị bỏ sót, trùng lặp hoặc nằm ngoài phạm vi không?
- Mẫu kiểm tra được chọn từ đâu và có đại diện cho quần thể cần đánh giá không?
- Khi phạm vi hoặc tần suất thay đổi, quần thể được cập nhật như thế nào?

Quần thể là cơ sở để xác định phạm vi kiểm soát, phân công chủ sở hữu, ước lượng nguồn lực, theo dõi mức bao phủ, lập kế hoạch kiểm tra và giải thích kết quả. Một control register đầy đủ không tự chứng minh kiểm soát đã vận hành; tương tự, một tập log có nhiều bản ghi không tự chứng minh quần thể thực hiện đã đầy đủ. Cần xác định rõ mục đích và bằng chứng cần có cho từng loại quần thể.

## Phân biệt control inventory và population of control executions

Hai khái niệm thường bị gộp làm một:

| Khía cạnh | Control inventory / control universe | Population of control executions |
|---|---|---|
| Đơn vị | Một kiểm soát được định nghĩa | Một lần thực hiện, giao dịch hoặc đối tượng chịu kiểm soát |
| Câu hỏi | Tổ chức có những kiểm soát nào? | Kiểm soát đã được thực hiện trên những trường hợp nào trong kỳ? |
| Ví dụ | Kiểm soát phê duyệt quyền đặc quyền | Tất cả yêu cầu cấp quyền đặc quyền trong quý |
| Nguồn | Control register, ma trận rủi ro–kiểm soát, chính sách và quy trình | Ticket, workflow, log, báo cáo thực hiện, lịch rà soát, hồ sơ phê duyệt |
| Mục đích | Thiết kế, phân công, quản lý bao phủ và thay đổi kiểm soát | Kiểm tra tính đầy đủ, chọn mẫu và đánh giá hiệu lực vận hành |

Trong một số phương pháp kiểm toán, “population” còn có thể chỉ tập hợp đối tượng chịu kiểm soát, chẳng hạn toàn bộ tài khoản đang hoạt động cần được rà soát. Vì vậy, hồ sơ phải mô tả đơn vị quần thể cụ thể: tài khoản, yêu cầu, giao dịch, máy chủ, lần chạy tác vụ, kỳ rà soát hay một kiểm soát. Không nên chỉ ghi “quần thể là toàn bộ hệ thống” nếu mục tiêu thực tế là kiểm tra từng lần phê duyệt.

## Xác định phạm vi và đơn vị của quần thể

Trước khi lập danh sách, cần xác định mục tiêu và ranh giới. Các yếu tố cơ bản gồm:

1. **Mục tiêu kiểm soát:** rủi ro, nghĩa vụ hoặc kết quả nào cần được kiểm soát?
2. **Phạm vi tổ chức:** đơn vị, pháp nhân, địa điểm, quy trình và nhà cung cấp nào thuộc phạm vi?
3. **Phạm vi công nghệ:** ứng dụng, môi trường, hạ tầng, tài khoản, dữ liệu và giao diện nào liên quan?
4. **Khoảng thời gian:** quần thể bao phủ ngày bắt đầu và kết thúc nào; dùng ngày tạo, ngày xử lý hay ngày hoàn tất?
5. **Đơn vị phân tích:** một kiểm soát, một tài sản, một giao dịch, một tài khoản, một lần chạy hay một kỳ thực hiện?
6. **Tần suất:** kiểm soát diễn ra liên tục, theo sự kiện, hằng ngày, hằng tháng, hằng quý hay theo yêu cầu?
7. **Tiêu chí đủ điều kiện:** trường hợp nào được đưa vào và trường hợp nào bị loại trừ?

Phạm vi cần nhất quán với mục tiêu đánh giá. Nếu kiểm tra việc phê duyệt cấp quyền, quần thể nên bao gồm các yêu cầu cấp quyền trong kỳ, kể cả yêu cầu bị từ chối nếu mục tiêu là đánh giá quy trình phê duyệt. Nếu chỉ lấy các quyền đã được cấp, người kiểm tra có thể bỏ qua các yêu cầu bị xử lý sai hoặc bị bỏ qua. Nếu kiểm tra việc rà soát tài khoản, cần xác định tài khoản đang hoạt động, tài khoản đặc quyền, tài khoản dịch vụ và tài khoản tạm thời có thuộc phạm vi hay không.

## Xây dựng control inventory

Control inventory là danh mục có cấu trúc về các kiểm soát của tổ chức. Mỗi mục nên có mã định danh ổn định để liên kết với rủi ro, yêu cầu, tài sản, quy trình, chủ sở hữu và bằng chứng.

Các trường thường hữu ích:

| Trường | Nội dung cần ghi |
|---|---|
| Control ID và tên | Mã duy nhất và tên mô tả ngắn |
| Mục tiêu kiểm soát | Kết quả cần đạt hoặc rủi ro cần giảm |
| Mô tả hoạt động | Kiểm soát làm gì, theo điều kiện nào và bằng cách nào |
| Loại kiểm soát | Phòng ngừa, phát hiện, khắc phục; thủ công, tự động hoặc kết hợp |
| Tần suất/kích hoạt | Liên tục, theo giao dịch, theo sự kiện hoặc theo lịch |
| Phạm vi áp dụng | Đơn vị, hệ thống, dữ liệu, quy trình, môi trường và nhà cung cấp |
| Chủ sở hữu và người thực hiện | Người chịu trách nhiệm cuối cùng và vai trò vận hành |
| Rủi ro/yêu cầu liên kết | Mã rủi ro, chính sách, tiêu chuẩn hoặc nghĩa vụ được đáp ứng |
| Bằng chứng | Log, ticket, báo cáo, phê duyệt, cấu hình hoặc kết quả kiểm tra |
| Tiêu chí hiệu lực | Điều kiện xác định kiểm soát được thiết kế và vận hành đạt yêu cầu |
| Trạng thái | Đang thiết kế, đang triển khai, hoạt động, ngoại lệ hoặc ngừng sử dụng |
| Ngày rà soát | Ngày xác nhận gần nhất và lần rà soát tiếp theo |

Danh mục cần phân biệt kiểm soát chung và kiểm soát ở cấp hệ thống. Một chính sách quản lý truy cập có thể áp dụng toàn tổ chức, trong khi một quy tắc phân quyền cụ thể chỉ áp dụng cho một ứng dụng. Nếu chỉ ghi kiểm soát ở cấp chính sách, tổ chức có thể không nhìn thấy khoảng trống triển khai tại hệ thống cụ thể.

## Xác định quần thể thực hiện kiểm soát

Khi kiểm tra hiệu lực vận hành, quần thể thường là toàn bộ các trường hợp mà kiểm soát phải được thực hiện trong khoảng thời gian xác định. Cần xác định nguồn dữ liệu chính thức và quy tắc tạo danh sách.

Ví dụ theo loại kiểm soát:

- **Phê duyệt quyền truy cập:** tất cả yêu cầu cấp, thay đổi hoặc nâng quyền được tạo hoặc xử lý trong kỳ; có thể tách theo loại quyền và hệ thống.
- **Rà soát quyền định kỳ:** tất cả tài khoản hoặc nhóm quyền nằm trong phạm vi cần rà soát tại ngày chốt, cùng tất cả các kỳ rà soát đến hạn trong thời gian kiểm tra.
- **Quản lý bản vá:** tất cả tài sản và bản vá thuộc phạm vi, hoặc tất cả ticket xử lý lỗ hổng đến hạn trong kỳ; cần quy định cách xử lý tài sản không nhận bản vá.
- **Sao lưu:** tất cả lần chạy tác vụ sao lưu phải thực hiện theo lịch và tất cả tác vụ thất bại cần xử lý.
- **Phê duyệt thay đổi:** tất cả thay đổi thuộc phạm vi phải được đánh giá và phê duyệt trước khi triển khai, bao gồm thay đổi khẩn cấp theo quy trình riêng.
- **Giám sát cảnh báo:** tất cả cảnh báo thuộc quy tắc và nguồn log trong phạm vi, hoặc toàn bộ trường hợp được phân loại cần điều tra.

Một kiểm soát liên tục có thể không có danh sách “lần thực hiện” riêng biệt nếu được thực thi tự động trên mọi giao dịch. Khi đó, đơn vị quần thể có thể là giao dịch, sự kiện, tài khoản, đối tượng cấu hình hoặc khoảng thời gian mà hệ thống kiểm soát hoạt động. Phải mô tả cách đếm và cách xử lý trường hợp hệ thống ngừng hoạt động.

## Nguồn dữ liệu và tính đầy đủ

Quần thể cần được lấy từ nguồn có thể chứng minh tính đầy đủ. Nguồn có thể gồm:

- hệ thống quản lý dịch vụ và ticket;
- nền tảng IAM, HR và danh sách tài khoản;
- hệ thống workflow phê duyệt;
- CMDB, công cụ kiểm kê tài sản và nền tảng cloud;
- log ứng dụng, SIEM và hệ thống giám sát;
- công cụ quản lý cấu hình, lỗ hổng và bản vá;
- hệ thống sao lưu và báo cáo tác vụ;
- hồ sơ mua sắm, hợp đồng và danh mục nhà cung cấp;
- báo cáo vận hành do chủ sở hữu kiểm soát cung cấp.

Người lập quần thể cần xác định nguồn nào là hệ thống ghi nhận chính thức, dữ liệu có thể bị xóa hoặc sửa không, có phân trang hoặc giới hạn truy xuất không, và dữ liệu có bao phủ tất cả đơn vị trong phạm vi không. Nếu nhiều nguồn được kết hợp, cần loại bản ghi trùng theo khóa phù hợp và lưu quy tắc hợp nhất.

Các kiểm tra tính đầy đủ có thể gồm:

1. Đối chiếu tổng số với báo cáo độc lập hoặc hệ thống nguồn khác.
2. Kiểm tra dải ngày, bộ lọc, trạng thái và múi giờ của truy vấn.
3. Tìm khoảng trống trong mã định danh, số thứ tự hoặc chu kỳ thực hiện.
4. Kiểm tra mẫu bản ghi từ nguồn gốc đến danh sách quần thể và ngược lại.
5. Xác nhận các đơn vị, hệ thống và loại trường hợp đã được bao phủ.
6. Xác định bản ghi bị loại, lý do loại và người phê duyệt nếu cần.

Không nên coi số lượng bản ghi khớp giữa hai báo cáo là bằng chứng duy nhất về tính đầy đủ nếu cả hai báo cáo cùng dựa trên một nguồn thiếu. Cần hiểu nguồn gốc dữ liệu và có đối chiếu độc lập phù hợp.

## Tính chính xác và tiêu chí đưa vào/loại trừ

Quần thể chính xác khi mỗi phần tử phản ánh đúng đơn vị cần đánh giá, có thuộc tính cần thiết và không bị trùng hoặc phân loại sai. Quy tắc đưa vào và loại trừ cần được xác định trước khi chọn mẫu.

Ví dụ, với kiểm soát phê duyệt quyền:

- đưa vào tất cả yêu cầu cấp mới, thay đổi quyền, nâng quyền và quyền khẩn cấp thuộc phạm vi;
- quyết định có đưa yêu cầu bị hủy hoặc từ chối vào quần thể dựa trên mục tiêu kiểm tra;
- không loại yêu cầu khẩn cấp chỉ vì quy trình khác; cần xác định kiểm soát bù trừ tương ứng;
- xử lý yêu cầu tạo trước kỳ nhưng phê duyệt hoặc triển khai trong kỳ theo quy tắc ngày đã xác định;
- loại bản ghi kiểm thử hoặc trùng lặp chỉ khi có bằng chứng và quy tắc rõ.

Tiêu chí loại trừ không được dùng để loại các trường hợp bất thường chỉ vì chúng làm giảm kết quả kiểm soát. Nếu một loại trường hợp thuộc phạm vi nhưng không có dữ liệu, cần ghi nhận là thiếu quần thể hoặc giới hạn đánh giá, không âm thầm bỏ qua.

## Phân tầng quần thể

Khi quần thể có các nhóm khác nhau đáng kể, có thể phân tầng để đánh giá và lấy mẫu phù hợp. Các tiêu chí phân tầng thường gồm:

- mức độ quan trọng của hệ thống hoặc dữ liệu;
- quyền thông thường và quyền đặc quyền;
- đơn vị, địa điểm hoặc nhà cung cấp;
- mức rủi ro hoặc mức độ nhạy cảm;
- loại giao dịch, thay đổi hoặc yêu cầu;
- kiểm soát tự động và kiểm soát thủ công;
- kỳ thực hiện, mức ngoại lệ hoặc trạng thái xử lý.

Ví dụ, yêu cầu cấp quyền đặc quyền có thể được tách khỏi yêu cầu cấp quyền đọc thông thường vì mức tác động và tiêu chí phê duyệt khác nhau. Nếu gộp tất cả vào một quần thể lớn, mẫu ngẫu nhiên có thể không chọn đủ trường hợp đặc quyền để đánh giá.

Phân tầng không có nghĩa là tùy ý bỏ các nhóm nhỏ. Những trường hợp ít nhưng có rủi ro cao có thể cần kiểm tra toàn bộ hoặc lấy mẫu riêng. Cần ghi số lượng từng tầng, cách xác định tầng và cách kết hợp kết quả khi báo cáo.

## Từ quần thể đến chọn mẫu và kết luận

Quần thể là cơ sở để chọn mẫu, nhưng chất lượng mẫu phụ thuộc vào mục tiêu kiểm tra, rủi ro, tần suất, mức độ tự động hóa và mức tin cậy mong muốn. Trước khi chọn mẫu, cần:

- xác nhận quần thể đầy đủ và chính xác;
- xác định đơn vị lấy mẫu và kỳ kiểm tra;
- phân tầng nếu có nhóm khác biệt trọng yếu;
- xác định phương pháp chọn mẫu: ngẫu nhiên, hệ thống, theo rủi ro hoặc kiểm tra toàn bộ;
- ghi cách chọn, kích thước mẫu, tiêu chí ngoại lệ và cách mở rộng khi phát hiện sai lệch.

Không nên chọn mẫu từ danh sách do chủ sở hữu tự lựa chọn nếu mục tiêu là đánh giá khách quan toàn bộ quần thể. Mẫu thuận tiện hoặc mẫu chỉ gồm các trường hợp có đủ bằng chứng có thể tạo thiên lệch tích cực. Nếu không thể chứng minh quần thể đầy đủ, cần ghi rõ giới hạn và không đưa ra kết luận bao phủ toàn bộ phạm vi.

Một ngoại lệ trong mẫu có thể là dấu hiệu của vấn đề hệ thống hoặc trường hợp đơn lẻ. Người kiểm tra cần xác định nguyên nhân, phạm vi có thể bị ảnh hưởng, kiểm soát bù trừ và liệu có cần mở rộng mẫu hoặc kiểm tra toàn bộ nhóm liên quan không. Không nên suy rộng tỷ lệ sai lệch từ mẫu nhỏ nếu phương pháp chọn mẫu và giả định không hỗ trợ.

## Quần thể cho kiểm soát thủ công và tự động

**Kiểm soát thủ công** thường tạo bằng chứng theo từng lần thực hiện, chẳng hạn chữ ký phê duyệt, biên bản rà soát hoặc checklist. Quần thể có thể được trích xuất từ workflow, ticket hoặc danh sách công việc đến hạn. Rủi ro thường gặp là thực hiện ngoài hệ thống, hồ sơ không được ghi nhận hoặc người vận hành tự chọn các trường hợp để báo cáo.

**Kiểm soát tự động** có thể thực thi trên số lượng lớn giao dịch hoặc liên tục. Quần thể có thể là toàn bộ giao dịch được xử lý, sự kiện hệ thống, đối tượng cấu hình hoặc chu kỳ chạy. Cần xác minh logic kiểm soát, phạm vi cấu hình, phiên bản mã, quyền thay đổi, thời gian hoạt động và log. Nếu một job tự động chạy hằng ngày, chỉ có log của các lần chạy thành công chưa đủ; cần kiểm tra cả lần chạy thất bại, lần bị bỏ qua và thời gian hệ thống không hoạt động.

**Kiểm soát kết hợp** có thể dùng hệ thống tự động phát hiện nhưng cần người xem xét và quyết định. Quần thể nên bao gồm cả các cảnh báo được tạo và các cảnh báo cần xử lý, đồng thời liên kết đến bằng chứng điều tra và phê duyệt.

## Quần thể thay đổi theo thời gian

Quần thể không cố định. Tài sản mới, hệ thống ngừng hoạt động, nhân sự thay đổi, nhà cung cấp được bổ sung hoặc tần suất kiểm soát được sửa đổi đều có thể làm thay đổi số lượng phần tử.

Tổ chức cần xác định cách xử lý:

- tài sản được đưa vào hoặc rời khỏi phạm vi giữa kỳ;
- yêu cầu tạo ở kỳ trước nhưng hoàn tất ở kỳ hiện tại;
- lần kiểm soát bị hoãn, bỏ qua hoặc thực hiện lại;
- bản ghi bị hủy, trùng hoặc sửa sau khi báo cáo;
- thay đổi quy trình làm thay đổi đơn vị hoặc tần suất thực hiện;
- hệ thống nguồn bị gián đoạn hoặc không lưu đủ lịch sử.

Đối với báo cáo theo kỳ, cần chụp hoặc lưu bản quần thể tại thời điểm lập để có thể tái lập kết quả. Khi có sửa đổi sau đó, lưu lịch sử thay đổi và giải thích ảnh hưởng đến kết luận đã phát hành. Không nên ghi đè danh sách cũ mà không giữ dấu vết.

## Quy trình quản lý quần thể kiểm soát

```mermaid
flowchart TD
    A[Xác định mục tiêu và phạm vi] --> B[Chọn đơn vị quần thể và khoảng thời gian]
    B --> C[Xác định nguồn dữ liệu và tiêu chí lọc]
    C --> D[Trích xuất và chuẩn hóa dữ liệu]
    D --> E[Kiểm tra tính đầy đủ, chính xác và trùng lặp]
    E --> F{Quần thể đạt yêu cầu?}
    F -->|Chưa| G[Điều tra khoảng trống và bổ sung dữ liệu]
    G --> D
    F -->|Đạt| H[Phân tầng và xác nhận quần thể]
    H --> I[Chọn mẫu hoặc kiểm tra toàn bộ]
    I --> J[Đánh giá ngoại lệ và kết luận]
    J --> K[Lưu phiên bản, bằng chứng và cập nhật kỳ sau]
```

Quy trình này áp dụng cho quần thể thực hiện kiểm soát. Với control inventory, chu trình tương tự nhưng nguồn dữ liệu là chính sách, ma trận rủi ro–kiểm soát, danh mục hệ thống và xác nhận của chủ sở hữu; kết quả là danh sách kiểm soát được phê duyệt và cập nhật.

## Ví dụ: quần thể rà soát quyền truy cập hằng quý

Một doanh nghiệp yêu cầu chủ sở hữu ứng dụng rà soát quyền truy cập mỗi quý. Để đánh giá kiểm soát trong quý 2, nhóm cần xác định tất cả ứng dụng thuộc phạm vi và toàn bộ tài khoản phải được rà soát tại ngày chốt. Danh sách tài khoản được lấy từ IAM và hệ thống ứng dụng; danh sách ứng dụng được đối chiếu với CMDB và danh mục dịch vụ.

Nhóm xác định đơn vị quần thể là từng tài khoản trong từng ứng dụng, vì mỗi tài khoản cần được chủ sở hữu xem xét. Tài khoản nhân viên, tài khoản dịch vụ và tài khoản đặc quyền được phân tầng. Tài khoản đã khóa trước ngày chốt có thể được xử lý theo tiêu chí riêng; tài khoản được tạo trong kỳ vẫn phải được xem xét nếu thuộc phạm vi và còn hoạt động tại ngày chốt. Các tài khoản không xuất hiện trong IAM nhưng tồn tại trực tiếp trong ứng dụng được đưa vào danh sách sai lệch cần điều tra, không tự động loại bỏ.

Sau khi trích xuất, nhóm đối chiếu tổng số tài khoản với báo cáo ứng dụng, kiểm tra bản ghi trùng, xác nhận khoảng thời gian và lưu truy vấn. Quần thể được xác nhận trước khi chọn mẫu. Mẫu được chọn riêng cho tài khoản đặc quyền và tài khoản dịch vụ vì mức rủi ro cao; các nhóm còn lại được lấy mẫu theo phương pháp đã phê duyệt. Người kiểm tra xác minh chủ sở hữu đã quyết định giữ hoặc thu hồi quyền, hành động thu hồi hoàn tất và bằng chứng được lưu.

Nếu phát hiện một ứng dụng không có trong danh mục hoặc tài khoản không được đưa vào báo cáo IAM, đây là dấu hiệu quần thể chưa đầy đủ. Nhóm cần đánh giá ảnh hưởng, mở rộng đối chiếu và điều chỉnh kết luận. Việc lấy mẫu từ một danh sách thiếu không thể chứng minh toàn bộ hoạt động rà soát đã hiệu quả.

## Những sai lầm thường gặp

- **Nhầm control inventory với quần thể thực hiện:** dùng danh sách kiểm soát để kết luận về các lần kiểm soát đã vận hành.
- **Không xác định đơn vị phân tích:** không rõ đang đếm tài khoản, giao dịch, hệ thống, lần chạy hay kỳ thực hiện.
- **Lấy danh sách từ một nguồn thiếu:** bỏ sót tài sản hoặc giao dịch ngoài hệ thống chính.
- **Không quy định ngày và bộ lọc:** quần thể thay đổi theo người trích xuất hoặc thời điểm chạy báo cáo.
- **Loại trường hợp ngoại lệ không có căn cứ:** làm kết quả có vẻ tốt hơn thực tế.
- **Chọn mẫu trước khi xác nhận quần thể:** mẫu không đại diện cho phạm vi cần kiểm tra.
- **Không phân tầng trường hợp trọng yếu:** mẫu bỏ qua tài khoản đặc quyền hoặc giao dịch có tác động lớn.
- **Chỉ xem log thành công của kiểm soát tự động:** bỏ qua lần chạy thất bại hoặc khoảng thời gian kiểm soát ngừng hoạt động.
- **Không lưu phiên bản quần thể:** không thể tái lập kết quả hoặc giải thích thay đổi giữa các kỳ.
- **Coi danh sách đầy đủ là kiểm soát hiệu quả:** quần thể đúng chỉ là điều kiện đầu vào, vẫn cần kiểm tra thiết kế và vận hành.

## Tự kiểm tra quần thể kiểm soát

Trước khi dùng một quần thể cho quản lý hoặc kiểm tra kiểm soát, hãy xác nhận mục tiêu và phạm vi rõ; phân biệt control inventory với quần thể thực hiện; đơn vị phân tích và khoảng thời gian được định nghĩa; tiêu chí đưa vào/loại trừ được ghi trước; nguồn dữ liệu có thể truy xuất và được đối chiếu; tính đầy đủ, chính xác và trùng lặp đã được kiểm tra; nhóm trọng yếu được phân tầng; mẫu được chọn sau khi quần thể được xác nhận; ngoại lệ và giới hạn được ghi nhận; và phiên bản quần thể được lưu để tái lập. Nếu không thể giải thích một phần tử được đưa vào hoặc loại khỏi quần thể vì lý do gì, kết quả kiểm tra dựa trên quần thể đó chưa đủ tin cậy.
