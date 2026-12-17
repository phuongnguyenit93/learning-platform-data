# Truyền đạt sunset plan và bảo vệ quyền lợi khách hàng trong chuyển đổi

> **Trọng tâm bài học:** Thiết kế sunset plan để khách hàng biết chính xác điều gì ngừng, có đường chuyển đổi hoặc rời dịch vụ khả thi, và được xử lý các quyền lợi còn tồn tại. **Nguyên tắc cốt lõi:** Chỉ coi chuyển đổi hoàn tất khi có bằng chứng về công việc, dữ liệu và các cam kết liên quan; số thông báo đã gửi hay tỷ lệ chuyển gói không thay thế được bằng chứng đó.

## Mục tiêu học tập

- Phân biệt mốc kết thúc hỗ trợ, ngừng chức năng và đóng quyền xuất dữ liệu trong một kế hoạch cụ thể.
- Lập ma trận nhóm khách hàng, vai trò nhận tin và quyền lợi cần xử lý trước khi công bố.
- Soạn thông báo có phạm vi, mốc kèm múi giờ, lựa chọn, giới hạn và hành động tiếp theo rõ ràng.
- Thiết kế cổng quyết định ngừng vận hành có chủ sở hữu, bằng chứng nghiệm thu và nhánh xử lý ngoại lệ.
- Tính đúng tỷ lệ đường ra an toàn, phân biệt với tỷ lệ chuyển sang sản phẩm mới và phát hiện mẫu số bị làm sai.

Ngừng một sản phẩm không kết thúc trách nhiệm của đội ngũ sản phẩm với khách hàng. Khách hàng có thể đang dùng sản phẩm trong quy trình hằng ngày, đã trả trước, lưu dữ liệu quan trọng hoặc xây tích hợp phụ thuộc vào nó. Một thông báo rõ ngày đóng cửa nhưng không có đường chuyển đổi khả thi vẫn là một kế hoạch chưa hoàn chỉnh.

Trong quản lý sản phẩm, **sunset plan** là kế hoạch kết thúc việc cung cấp một sản phẩm, gói dịch vụ hoặc tính năng theo các mốc có kiểm soát. Kế hoạch tốt kết nối quyết định kinh doanh với ba việc: khách hàng hiểu điều gì thay đổi, họ có khả năng hành động trước thay đổi, và những quyền lợi còn tồn tại được xử lý có trách nhiệm. Chất lượng kế hoạch không chỉ nằm ở số email đã gửi mà ở mức độ giảm gián đoạn, thất thoát dữ liệu và bất ngờ về chi phí.

## 1. Phân biệt các mốc để khách hàng không hiểu sai

“Ngừng sản phẩm” thường bị dùng để chỉ nhiều trạng thái khác nhau. Product Manager cần làm rõ trạng thái nào áp dụng cho ai và vào lúc nào.

| Mốc | Ý nghĩa vận hành | Điều phải nói rõ với khách hàng |
|---|---|---|
| Dừng bán mới | Không nhận thêm khách hàng hoặc đơn hàng mới trong phạm vi xác định | Khách hàng hiện tại có được dùng tiếp, gia hạn hay tăng số lượng không? |
| Thông báo ngừng khuyến nghị sử dụng, hay deprecation | Khách hàng được khuyên không bắt đầu phụ thuộc mới; chức năng có thể vẫn chạy | Còn hỗ trợ gì, khi nào cần chuyển, có thay đổi khả năng tương thích không? |
| Dừng phát triển | Không bổ sung tính năng mới cho phần sắp ngừng | Sửa lỗi, bảo mật và hỗ trợ còn được duy trì đến đâu? |
| Kết thúc hỗ trợ | Kết thúc phạm vi hỗ trợ đã công bố | Sản phẩm còn truy cập được không; rủi ro và lựa chọn tiếp theo là gì? |
| Ngừng vận hành, hay shutdown | Chức năng hoặc dịch vụ trong phạm vi ngừng không còn hoạt động | Chính xác chức năng nào dừng; khách hàng còn đăng nhập, tải dữ liệu được không? |
| Đóng quyền truy xuất và xử lý dữ liệu sau cùng | Kết thúc cửa sổ lấy dữ liệu, thực hiện việc lưu giữ hoặc xóa theo phương án được duyệt | Dữ liệu nào còn, đến khi nào, ai yêu cầu được và cách xác nhận hoàn tất? |

Các mốc này có thể trùng nhau nhưng không mặc nhiên là một. Đặc biệt, **ngừng vận hành không đồng nghĩa dữ liệu được xóa ngay**, và “vẫn còn tài khoản” không đồng nghĩa người dùng vẫn có thể sử dụng nghiệp vụ chính.

Phạm vi cũng phải đủ cụ thể. Nếu chỉ ngừng phiên bản API cũ, thông báo cần phân biệt với việc đóng toàn bộ sản phẩm. Nếu chỉ dừng bán một gói, không được viết khiến khách hàng nghĩ toàn bộ dữ liệu của họ sắp biến mất. Những từ như “sắp tới”, “cuối quý” hay “chuyển đổi liền mạch” không thay thế được ngày giờ, hành động và giới hạn thực tế.

### Vì sao truyền đạt là một phần của thiết kế sản phẩm?

Sunset làm thay đổi đề xuất giá trị: một khả năng mà khách hàng từng dựa vào sẽ không còn tồn tại. Đội ngũ phải kiểm chứng lại các giả định tương tự khi ra mắt sản phẩm:

- Khách hàng hiểu ảnh hưởng đến công việc của họ chưa?
- Phương án thay thế có giải quyết được nhu cầu cốt lõi hay chỉ giống tên tính năng?
- Người nhận thông báo có đủ quyền truy cập, thời gian và ngân sách để chuyển không?
- Đội hỗ trợ có khả năng xử lý số yêu cầu dự kiến không?

Vì vậy, kế hoạch truyền đạt phải đi cùng roadmap chuyển đổi và dữ liệu theo dõi. Nó không phải nhiệm vụ “viết email cuối cùng” được giao sau khi mọi quyết định kỹ thuật đã chốt.

## 2. Xác định quyền lợi cần bảo vệ trước khi viết thông báo

Không thể bảo vệ khách hàng bằng những cam kết chưa được kiểm tra. Trước khi công bố, Product Manager phối hợp với các bên phụ trách hợp đồng, tài chính, hỗ trợ, kỹ thuật, bảo mật và dữ liệu để lập **bảng quyền lợi theo nhóm khách hàng**. Đây là công cụ quản trị thực thi, không thay thế đánh giá pháp lý hoặc hợp đồng cụ thể.

| Nhóm quyền lợi | Câu hỏi cần giải quyết | Bằng chứng cần có trước khi cam kết |
|---|---|---|
| Sử dụng dịch vụ đã mua | Có khách hàng trả trước vượt quá ngày ngừng không? | Danh sách hợp đồng/gói còn hiệu lực và phương án xử lý được duyệt |
| Thanh toán | Có tiếp tục thu định kỳ sau khi chức năng dừng không? Phần chưa sử dụng xử lý thế nào? | Quy tắc dừng thu, đối soát, hoàn tiền hoặc lựa chọn tín dụng được duyệt |
| Dữ liệu | Khách hàng có lấy được dữ liệu cần thiết ở định dạng dùng được không? | Thử xuất và kiểm tra dữ liệu thực tế, tài liệu cấu trúc, thời gian thực hiện |
| Liên tục công việc | Quy trình nào sẽ dừng nếu chuyển không kịp? | Danh sách phụ thuộc, khoảng gián đoạn dự kiến và phương án dự phòng |
| Hỗ trợ | Ai hỗ trợ, qua kênh nào, trong khoảng thời gian nào? | Lịch trực, phạm vi hỗ trợ, đầu mối xử lý ca khó |
| Khả năng lựa chọn | Khách hàng có thể không dùng sản phẩm thay thế không? | Lối xuất dữ liệu, kết thúc dịch vụ và xử lý quyền lợi không ép chuyển |
| Tiếp cận thông tin | Người dùng có ngôn ngữ, khả năng tiếp cận hoặc quyền tài khoản khác nhau không? | Mẫu thông báo dễ đọc, kênh phù hợp, đầu mối thay thế được phép liên hệ |

Một số nguyên tắc thực hành:

- Không coi “chúng tôi tặng ba tháng gói mới” là đã tự động giải quyết phần dịch vụ cũ chưa cung cấp. Tín dụng, hoàn tiền và chuyển gói là các phương án khác nhau; việc áp dụng phải phù hợp thỏa thuận và yêu cầu liên quan đã được kiểm tra.
- Không tự chuyển sang gói trả phí cao hơn hoặc gia hạn mới chỉ vì khách hàng không phản hồi. Thay đổi tính phí phải qua quy trình thông báo và chấp thuận phù hợp.
- Không hứa hoàn tiền, mức bồi hoàn, thời hạn trả tiền hoặc xóa mọi dữ liệu nếu các bên chịu trách nhiệm chưa xác nhận thực hiện được.
- Không ép khách hàng đồng ý nhận tiếp thị để có thể tải dữ liệu hoặc yêu cầu hỗ trợ chuyển đổi.
- Không đưa dữ liệu sang nhà cung cấp thay thế chỉ vì hai bên đã ký hợp tác. Cần có cơ sở, thẩm quyền và quy trình phù hợp cho việc chuyển dữ liệu.
- Không biến khách hàng ít doanh thu thành nhóm được bảo vệ kém hơn về dữ liệu hoặc quyền lợi đã cam kết. Mức hỗ trợ cá nhân có thể khác nhau, nhưng đường ra cơ bản phải rõ và sử dụng được.

Thời gian báo trước, điều kiện hoàn tiền, cách lưu giữ dữ liệu và nội dung bắt buộc có thể khác theo hợp đồng, thị trường và loại sản phẩm. Không dùng một con số mặc định cho mọi trường hợp. Khi chưa xác định được nghĩa vụ quan trọng, đó là điểm chặn công bố hoặc điểm cần xử lý có chủ sở hữu, không phải chỗ điền bằng một câu chữ trấn an.

## 3. Phân nhóm khách hàng theo mức ảnh hưởng và khả năng hành động

Một chiến dịch gửi cùng nội dung cho toàn bộ danh sách thường bỏ sót người thực sự chịu ảnh hưởng. Phân nhóm nên dựa trên mức phụ thuộc và trở ngại chuyển đổi, thay vì chỉ dựa trên giá trị hợp đồng.

### 3.1. Xác định đúng đơn vị và người liên quan

Trong sản phẩm doanh nghiệp, một tài khoản có thể có nhiều vai trò:

- Người ký hoặc chủ hợp đồng quyết định về điều khoản.
- Quản trị viên có quyền xuất dữ liệu và cấp quyền.
- Người phụ trách tích hợp phải sửa kết nối kỹ thuật.
- Người dùng cuối cần học quy trình mới.
- Người phụ trách thanh toán cần biết thời điểm dừng thu và cách đối soát.

Gửi cho người trả tiền chưa chắc giúp kỹ sư biết API sắp ngừng. Ngược lại, báo cho người dùng cuối không có nghĩa quản trị viên đã biết cần xuất dữ liệu. Danh sách thông báo phải ánh xạ được vai trò, kênh đã xác minh, ngôn ngữ và người thay thế trong trường hợp liên hệ chính không còn hoạt động. Chỉ sử dụng thông tin liên hệ cần thiết và các kênh phù hợp với mục đích thông báo.

### 3.2. Ma trận tác động và mức sẵn sàng

| Nhóm | Dấu hiệu | Cách hỗ trợ ưu tiên |
|---|---|---|
| Phụ thuộc cao, chưa có lối chuyển | Nghiệp vụ quan trọng; tính năng thay thế còn thiếu; dữ liệu lớn hoặc tích hợp riêng | Làm rõ khoảng trống, kiểm thử chuyển thử, lập kế hoạch theo tài khoản; trình quyết định ngoại lệ nếu cần |
| Phụ thuộc cao, có lối chuyển | Đích đáp ứng nhu cầu nhưng cần phối hợp nhiều bộ phận | Lịch chuyển được thống nhất, người chịu trách nhiệm hai bên, phương án quay lại trong cửa sổ cho phép |
| Phụ thuộc thấp, có thể tự phục vụ | Ít dữ liệu; quy trình đơn giản; không tích hợp phức tạp | Hướng dẫn ngắn, công cụ tự phục vụ, kiểm tra hoàn tất rõ ràng |
| Ít hoạt động nhưng còn quyền lợi hoặc dữ liệu | Không đăng nhập gần đây nhưng còn trả trước, tệp lưu hoặc nhu cầu theo mùa | Thông báo phù hợp, nhắc theo mốc, đường xuất dữ liệu và giải quyết tài chính |

“Không hoạt động” không bằng “không bị ảnh hưởng”. Khách hàng có thể chỉ mở sản phẩm khi quyết toán cuối năm. Mặt khác, không phản hồi email cũng không bằng đồng ý mất dữ liệu hoặc đồng ý chuyển gói.

### 3.3. Kiểm chứng đường chuyển trước khi tuyên bố sẵn sàng

Chọn đại diện cho các nhóm, cho họ thực hiện luồng xuất, nhập, đối chiếu và tiếp tục công việc. Ghi nhận thời gian, lỗi, phần dữ liệu không mang sang và khả năng tự hoàn thành. Nếu đích mới thiếu khả năng quan trọng, phải công bố khoảng trống đó và có phương án riêng. Không dùng tỷ lệ “đã tạo tài khoản ở đích” làm bằng chứng rằng nhu cầu cốt lõi đã được đáp ứng.

## 4. Thiết kế kế hoạch chung: mốc, chủ sở hữu và điều kiện qua cổng

Một sunset plan có thể bắt đầu từ quyết định kinh doanh, nhưng ngày ngừng công khai phải gắn với khả năng chuyển đổi và các nghĩa vụ đã xác minh. Không lấy ngày đội kỹ thuật muốn tắt máy làm đầu vào duy nhất.

Sơ đồ dưới đây nối truyền đạt với điều kiện vận hành. Nhánh chưa đạt quay về xử lý trở ngại và cập nhật kế hoạch; không quay về chỉ để gửi thêm thông báo.

```mermaid
flowchart TD
    A["Kiểm kê khách hàng, quyền lợi và phụ thuộc"] --> B["Thử đường xuất, nhập và tiếp tục công việc"]
    B --> C["Duyệt mốc, phương án tài chính và hỗ trợ"]
    C --> D["Công bố theo vai trò và mở công cụ chuyển"]
    D --> E["Theo dõi bằng chứng ở từng tổ chức"]
    E --> F{"Cổng ngừng đạt điều kiện?"}
    F -->|Chưa đạt| G["Xử lý lỗi hoặc trình ngoại lệ và điều chỉnh mốc"]
    G --> H["Cập nhật nguồn gốc và thông báo nhóm bị ảnh hưởng"]
    H --> E
    F -->|Đạt| I["Ngừng đúng phạm vi, giữ quyền xem và xuất đã hứa"]
    I --> J["Đối soát tiền, hỗ trợ và xử lý dữ liệu sau cùng"]
```

### 4.1. Bộ thông tin gốc

Duy trì một trang thông tin có phiên bản, được các bên phụ trách phê duyệt trước công bố. Tối thiểu gồm:

1. Phạm vi sản phẩm, phiên bản, gói hoặc thị trường bị ảnh hưởng; phần không bị ảnh hưởng.
2. Lý do đủ trung thực để giải thích quyết định, không đổ lỗi cho khách hàng.
3. Các mốc cụ thể kèm múi giờ: dừng bán, dừng chức năng, hạn lấy dữ liệu, kết thúc hỗ trợ.
4. Các đường lựa chọn: chuyển sang đích được hỗ trợ, tự xuất dữ liệu hoặc kết thúc sử dụng.
5. Những gì chuyển được, không chuyển được, chi phí và gián đoạn có thể có.
6. Cách xử lý chu kỳ thu tiền, thời gian đã trả trước và các yêu cầu tài chính.
7. Quy trình liên hệ hỗ trợ, báo vướng mắc, đề nghị xem xét ngoại lệ.
8. Cách xử lý dữ liệu sau hạn, giới hạn của cam kết và đầu mối giải đáp.
9. Ngày cập nhật gần nhất, lịch sử thay đổi có ảnh hưởng và người chịu trách nhiệm nội dung.

Email, thông báo trong sản phẩm, kịch bản hỗ trợ và tài liệu bán hàng phải thống nhất với nguồn này. Không để một nhân viên hỗ trợ hứa gia hạn trong khi hệ thống tự động đóng quyền truy cập theo lịch cũ.

### 4.2. Lộ trình theo cổng sẵn sàng

| Giai đoạn | Việc phải hoàn tất | Điều kiện để qua giai đoạn |
|---|---|---|
| Chuẩn bị | Kiểm kê khách hàng, quyền lợi, dữ liệu, phụ thuộc; thử xuất/nhập; duyệt phương án tài chính | Không còn cam kết trọng yếu chưa có người chịu trách nhiệm; đường ra cơ bản dùng được |
| Công bố | Mở trang thông tin, thông báo các vai trò liên quan, kích hoạt hỗ trợ | Khách hàng có thể biết tác động và bắt đầu hành động ngay |
| Chuyển đổi | Theo dõi tiến độ theo nhóm; xử lý lỗi, khoảng trống tính năng, yêu cầu tiền và dữ liệu | Những trường hợp rủi ro cao có phương án rõ, không chỉ có email nhắc |
| Trước ngừng | Đối soát tài khoản còn kẹt, lịch thu, tích hợp, lịch trực và phương án hoãn | Người có thẩm quyền xác nhận đủ điều kiện ngừng hoặc quyết định điều chỉnh |
| Ngừng vận hành | Thực thi đúng phạm vi, theo dõi gián đoạn và hỗ trợ còn lại | Không tắt nhầm lối tải dữ liệu hoặc lối yêu cầu quyền lợi vẫn được hứa duy trì |
| Kết thúc | Đối soát cuối, xử lý dữ liệu theo phương án được duyệt, thông báo các bước đã hoàn tất | Có bằng chứng hoàn thành, ca tồn đọng có chủ sở hữu và lịch giải quyết |

Đặt người chịu trách nhiệm chính cho từng phần: Product Manager điều phối; kỹ thuật chịu trách nhiệm luồng chuyển và ngừng vận hành; hỗ trợ phụ trách xử lý yêu cầu; tài chính phụ trách thu và hoàn; bên phụ trách pháp lý, hợp đồng, bảo mật và dữ liệu kiểm tra phần thuộc thẩm quyền. Một người phê duyệt quyết định qua cổng phải được nêu đích danh trong kế hoạch nội bộ, thay vì ghi chung “cả nhóm đồng ý”.

### 4.3. Ngoại lệ không được nằm ngoài hệ thống

Ngoại lệ có thể là thêm thời gian lấy dữ liệu, hỗ trợ chuyển thủ công hoặc duy trì tạm một trường hợp cụ thể. Mỗi ngoại lệ cần có lý do, phạm vi, người duyệt, ngày hết hạn, cách cung cấp hỗ trợ và thay đổi vận hành tương ứng. Chấp thuận qua lời nói nhưng không cập nhật lịch đóng hệ thống không phải ngoại lệ có thể thực hiện.

Không hứa “ai cần cũng được gia hạn” nếu nền tảng không thể duy trì an toàn. Nếu không thể gia hạn, cần trình bày giới hạn và cung cấp phương án giảm thiệt hại khả thi. Khi thay đổi mốc công khai, phải cập nhật nguồn thông tin gốc và thông báo lại những nhóm bị ảnh hưởng, không chỉ sửa thầm một trang.

## 5. Thiết kế thông điệp và chuỗi liên lạc

### 5.1. Trình tự thông tin trong một thông báo

Khách hàng nên tìm được câu trả lời cho sáu câu hỏi mà không phải đọc một bài giải thích dài:

1. **Điều gì thay đổi?** Nêu tên, phạm vi, đối tượng.
2. **Khi nào?** Ghi ngày giờ, múi giờ và phân biệt các hạn.
3. **Ảnh hưởng đến tôi thế nào?** Nói theo công việc, dữ liệu, thanh toán, không chỉ theo cấu phần nội bộ.
4. **Tôi cần làm gì?** Đưa lựa chọn và bước tiếp theo cụ thể.
5. **Quyền lợi của tôi được xử lý ra sao?** Chỉ dẫn rõ đến phương án đã duyệt, không giấu trong câu chữ chung chung.
6. **Nếu tôi không chuyển được thì sao?** Nêu kênh, hạn và cách báo vướng mắc; không hứa kết quả chưa được duyệt.

Lý do có thể viết ngắn: sản phẩm không còn đáp ứng định hướng hoặc đội ngũ không thể tiếp tục duy trì chất lượng phù hợp. Không cần công khai mọi thông tin nội bộ, nhưng không nên che việc ngừng bằng tên gọi “nâng cấp bắt buộc” nếu khách hàng sẽ mất tính năng hoặc tăng chi phí.

### 5.2. Mẫu thông báo đầu tiên

Mẫu dưới đây dùng biến để tránh vô tình biến một phương án chưa duyệt thành cam kết với khách hàng. Chỉ gửi sau khi mọi biến được thay bằng thông tin đã xác nhận.

> **Tiêu đề:** [Tên sản phẩm/phạm vi] sẽ ngừng hoạt động vào [ngày giờ, múi giờ]
>
> Chào [tên/nhóm],
>
> [Phạm vi cụ thể] sẽ ngừng hoạt động từ [ngày giờ, múi giờ]. Quyết định này được đưa ra vì [lý do ngắn, trung thực]. [Phần không bị ảnh hưởng, nếu có] vẫn tiếp tục hoạt động.
>
> Với tài khoản của bạn, thay đổi này có nghĩa là [tác động đã xác minh]. Bạn có thể [lựa chọn chuyển đổi] hoặc [lựa chọn xuất dữ liệu/kết thúc sử dụng]. [Giới hạn tính năng, dữ liệu, chi phí hoặc gián đoạn cần biết].
>
> Vui lòng [hành động ưu tiên] trước [mốc]. Quyền tải dữ liệu được duy trì đến [mốc riêng nếu có]. Sau mốc đó, [phương án dữ liệu đã được duyệt, cùng giới hạn cần công bố].
>
> Về khoản đã thanh toán và các kỳ thu tiếp theo: [phương án áp dụng cho nhóm này]. Hướng dẫn và các mốc đầy đủ ở [trang thông tin].
>
> Nếu bạn gặp trở ngại, hãy [cách liên hệ] và cung cấp [thông tin tối thiểu, không nhạy cảm]. [Phạm vi và thời gian hỗ trợ đã được xác nhận].
>
> Chúng tôi hiểu thay đổi này tạo thêm công việc cho bạn và sẽ hỗ trợ theo kế hoạch trên.

Không dùng nút “Tìm hiểu thêm” làm hành động duy nhất nếu khách hàng đang cần “Xuất dữ liệu” hoặc “Đặt lịch hỗ trợ chuyển đổi”. Hành động phải dẫn đến nơi có thể thực hiện việc đó, không chỉ quay lại một trang quảng bá sản phẩm mới.

### 5.3. Lịch liên lạc dựa trên trạng thái

- **Trước công bố:** huấn luyện người trực tiếp trả lời khách hàng, thử kịch bản phản đối, kiểm tra link và quyền truy cập. Việc thông báo trước cho một nhóm phải được quản lý để tránh các nhóm còn lại nhận thông tin mâu thuẫn.
- **Lần công bố đầu:** đưa phạm vi, mốc, lựa chọn và hỗ trợ. Khách hàng có thể bắt đầu ngay, không phải đợi công cụ “sẽ sớm ra mắt”.
- **Trong chuyển đổi:** gửi nội dung theo bước còn thiếu. Người chưa xuất dữ liệu cần hướng dẫn khác người đã xuất nhưng nhập lỗi.
- **Trước từng hạn quan trọng:** nhắc rõ hậu quả của việc chưa hành động, khoảng thời gian còn lại và đường trợ giúp thực tế.
- **Sau ngừng:** xác nhận trạng thái, những gì vẫn còn truy cập được, quyền lợi còn đang xử lý và mốc cuối còn liên quan.

Thông báo trong sản phẩm giúp tiếp cận người dùng đang hoạt động; email có thể tiếp cận quản trị viên không thường đăng nhập; tài liệu API cần tới người vận hành tích hợp. Không giả định một kênh là đủ. Tuy nhiên, việc dùng thêm kênh không có nghĩa được gửi tràn lan tới mọi liên hệ. Nội dung giao dịch về ngừng dịch vụ cần tách với khuyến mãi và tuân theo quy trình liên hệ phù hợp.

Nên dùng câu ngắn, ngày tháng không mơ hồ, tiêu đề mô tả và đường dẫn có tên rõ. Không đặt toàn bộ thông tin trong ảnh; bảo đảm thông báo và công cụ chuyển đổi có thể dùng bằng bàn phím và công nghệ hỗ trợ. Nếu có nhiều ngôn ngữ, kiểm tra sự nhất quán của mốc và quyền lợi giữa các bản, không chỉ dịch phần lời chào.

## 6. Bảo vệ khách hàng trong quá trình chuyển đổi thực tế

### 6.1. Dữ liệu: tải được chưa chắc đã dùng được

Một tệp xuất tồn tại không chứng minh việc chuyển đổi thành công. Luồng xuất cần làm rõ:

- Dữ liệu nào được xuất: nội dung chính, tệp đính kèm, lịch sử, quyền chia sẻ, quan hệ giữa bản ghi, cấu hình.
- Dữ liệu nào không được xuất và ảnh hưởng của thiếu hụt đó.
- Định dạng, đơn vị thời gian, mã hóa, mã định danh và tài liệu mô tả cấu trúc.
- Ai được phép yêu cầu; cách xác thực; nơi nhận; thời gian chuẩn bị dự kiến.
- Cách kiểm tra tệp đầy đủ và cách đối chiếu dữ liệu ở đích.
- Thời hạn hiệu lực của đường tải, cách tạo lại và cách hỗ trợ nếu tệp quá lớn.

Không yêu cầu khách hàng gửi tệp xuất nhạy cảm vào hộp thư hỗ trợ thông thường. Chỉ cấp quyền tải cho chủ thể được phép, giới hạn truy cập theo nhu cầu và dùng quy trình bảo vệ phù hợp. Nếu chuyển sang bên thứ ba, cần nói rõ bên nhận và phần trách nhiệm của từng bên.

Sau khi nhập, kiểm tra theo nghiệp vụ, không chỉ đếm bản ghi: liên kết có còn đúng không, quyền truy cập có vô tình mở rộng không, báo cáo có tính ra cùng kết quả không? Các chênh lệch được chấp nhận phải được giải thích; không gắn nhãn “đã chuyển đủ” cho dữ liệu mất quan hệ hoặc mất tệp quan trọng.

### 6.2. Vận hành: tránh khoảng trống giữa hai hệ thống

Với khách hàng cần chuyển dữ liệu đang thay đổi liên tục, kế hoạch phải xác định thời điểm chốt dữ liệu, dữ liệu phát sinh trong lúc chuyển, người quyết định hệ thống nào là nguồn đúng và cách đối soát sau chuyển. Có thể cần cửa sổ chỉ đọc, khoảng bảo trì hoặc đồng bộ phần phát sinh, tùy khả năng thực tế.

Nếu có phương án quay lại, phải xác định giới hạn: còn quay lại được tới mốc nào, dữ liệu mới ở đích xử lý thế nào, ai có quyền quyết định. “Có backup” không đồng nghĩa có thể khôi phục toàn bộ nghiệp vụ trong thời gian khách hàng chịu được. Không hứa chuyển đổi không gián đoạn nếu chưa kiểm chứng ở tình huống đại diện.

### 6.3. Tài chính và hỗ trợ: đóng đúng cả hai đầu

Trước ngày ngừng, đối soát cấu hình thanh toán với phương án đã công bố. Kiểm tra cả hợp đồng trực tiếp và các kênh bán khác trong phạm vi quản lý. Không chỉ tắt nút mua mới mà bỏ quên lịch gia hạn hoặc hóa đơn chờ xử lý.

Với yêu cầu hoàn tiền hoặc điều chỉnh, ghi nhận trạng thái rõ: đã nhận, cần bổ sung thông tin, đã duyệt, đã thực hiện, đã đối soát. “Đã duyệt” chưa phải “khách hàng đã nhận được”. Nếu cần khách hàng thực hiện một bước ở kênh thanh toán khác, hướng dẫn phải cụ thể và có đường xử lý khi bước đó thất bại.

Đội hỗ trợ cần có quyền chuyển cấp cho ca mất dữ liệu, sai quyền truy cập, thu tiền sai hoặc ảnh hưởng nghiệp vụ nghiêm trọng. Không yêu cầu khách hàng kể lại toàn bộ sự việc cho mỗi nhóm. Theo dõi một mã yêu cầu, một người phụ trách và hành động tiếp theo; chỉ lưu thông tin cần thiết.

## 7. Sản phẩm mẫu: kế hoạch chuyển đổi Lịch Nhóm Cũ

Tình huống dưới đây hoàn toàn giả định để thực hành thiết kế kế hoạch, không phải thời hạn hay chính sách chung cho mọi sản phẩm.

Sản phẩm **Lịch Nhóm Cũ** có 100 tổ chức bị ảnh hưởng tại thời điểm chốt danh sách ban đầu. Công ty đã quyết định ngừng chức năng tạo và sửa kế hoạch. Phương án giả định đã được các bên có thẩm quyền duyệt:

- Công bố ngày **01/03/2027**.
- Ngừng chức năng tạo và sửa lúc **18:00 ngày 01/06/2027, giờ Việt Nam (UTC+7)**.
- Khách hàng vẫn được xem và xuất dữ liệu đến **18:00 ngày 15/06/2027, UTC+7**.
- Có 20 tổ chức đã trả trước cho thời gian sau mốc ngừng. Phần thời gian tương ứng chưa được cung cấp sẽ được xử lý theo phương án hoàn tiền đã duyệt cho tình huống này; không tự chuyển thành tín dụng gói mới.
- Sản phẩm thay thế nhập được kế hoạch và tệp đính kèm nhưng không nhập được lịch sử bình luận. Công cụ xuất vẫn có thể xuất bình luận để lưu riêng cùng mã kế hoạch liên quan.
- Có 10 tổ chức đang dùng tích hợp riêng; việc chuyển không thể chỉ dựa vào nhập tệp.

### 7.1. Quyết định truyền đạt cần có

Thông báo phải nói rõ hai hạn khác nhau. Ngày 15/06 không được trình bày như “sản phẩm tiếp tục hoạt động đến ngày 15/06” vì khách hàng không còn tạo và sửa được từ ngày 01/06.

Với phần bình luận, cần nói thẳng rằng lịch sử không xuất hiện trong giao diện đích. Đề nghị tải gói lưu riêng là một phương án giảm mất mát thông tin, không phải bằng chứng đích có đầy đủ tính năng. Khách hàng cần dựa vào bình luận cho công việc có thể chọn phương án khác; không được đánh dấu họ là đã chuyển thành công chỉ vì tệp kế hoạch được nhập.

Nhóm có tích hợp riêng cần nhận thông báo đến đúng người vận hành. Một tổ chức có thể vừa thuộc nhóm trả trước vừa thuộc nhóm tích hợp. Hai nhóm này **không phải hai tập rời nhau**; không cộng 20 và 10 để kết luận có 30 tổ chức cần hỗ trợ đặc biệt nếu chưa biết phần giao nhau.

### 7.2. Kiểm tra giữa kỳ

Tại một thời điểm kiểm tra giả định, theo tiêu chí hoàn tất đã thống nhất ở cấp tổ chức:

| Trạng thái loại trừ nhau | Số tổ chức |
|---|---:|
| Đã chuyển và kiểm tra được công việc cốt lõi ở đích | 55 |
| Đã chọn rời dịch vụ, lấy và kiểm tra được dữ liệu cần giữ | 15 |
| Đang chuyển nhưng còn lỗi hoặc bước chưa hoàn tất | 20 |
| Chưa xác nhận được đường xử lý | 10 |
| **Tổng** | **100** |

Cả 15 tổ chức rời dịch vụ an toàn đều là kết quả cần được ghi nhận tích cực trong sunset, dù họ không chuyển sang sản phẩm mới của công ty. Ngược lại, 20 tổ chức đang chuyển chưa thể tính là đã hoàn tất.

Thông điệp tiếp theo nên khác nhau:

- Với 55 tổ chức đã chuyển: xác nhận hoàn tất, nhắc việc còn lại nếu có và cách truy cập dữ liệu cũ trong cửa sổ đã hứa. Không tiếp tục gửi chuỗi “bạn chưa bắt đầu”.
- Với 15 tổ chức rời dịch vụ: xác nhận đường kết thúc, các mốc dữ liệu và quyền lợi tài chính còn liên quan; không ép quay lại luồng chuyển gói.
- Với 20 tổ chức còn vướng: gửi trạng thái lỗi cụ thể, người phụ trách và bước tiếp theo.
- Với 10 tổ chức chưa rõ hướng: kiểm tra liên hệ đã tới đúng vai trò chưa, tìm trở ngại và chuyển cấp theo mức ảnh hưởng. Không coi im lặng là đã sẵn sàng.

Nếu phát hiện một nhóm không thể xuất tệp đính kèm vì lỗi hệ thống, việc cần làm là sửa lối xuất, đánh giá lại hạn và thông báo phương án xử lý cho nhóm bị ảnh hưởng. Gửi thêm ba email nhắc không giải quyết được trở ngại đó.

### 7.3. Sản phẩm đầu ra: bảng điều hành và quy tắc nghiệm thu

Từ dữ kiện trên, đội ngũ tạo **hồ sơ sunset phiên bản 1 cho 100 tổ chức** dưới đây. Đây là sản phẩm quản trị nội bộ hoàn chỉnh ở phạm vi phân luồng, mốc và tiêu chí nghiệm thu, không phải thông báo đã đủ điều kiện gửi. Các thông tin chưa có như kênh hỗ trợ cụ thể, lịch hoàn tiền từng tổ chức và phương án dữ liệu sau hạn phải được xác minh trong cổng chuẩn bị ở mục 4; hồ sơ không tự tạo các cam kết đó.

| Mốc hoặc nhóm xử lý | Hành động đã xác định | Chủ sở hữu thực thi | Bằng chứng để đóng việc |
|---|---|---|---|
| Công bố 01/03/2027 | Giải thích hai hạn, giới hạn bình luận và các lựa chọn cho đúng vai trò | PM cùng hỗ trợ | Nội dung đã duyệt, danh sách người nhận theo vai trò và ca lỗi liên hệ có người xử lý |
| 55 tổ chức đã chuyển đạt | Xác nhận kết quả; bỏ khỏi chuỗi nhắc chưa bắt đầu; giữ quyền truy xuất cũ trong cửa sổ đã hứa | Hỗ trợ cùng kỹ thuật | Biên bản kiểm tra công việc cốt lõi và dữ liệu ở đích theo từng tổ chức |
| 15 tổ chức rời an toàn | Ghi nhận lựa chọn rời; không bắt mua gói mới; theo dõi riêng khoản tiền còn tồn | Hỗ trợ cùng tài chính | Dữ liệu cần giữ đã được kiểm tra; hồ sơ tài chính không bị đóng theo trạng thái chuyển đổi |
| 20 tổ chức đang chuyển lỗi | Ghi lỗi, mức ảnh hưởng, người phụ trách và bước tiếp theo; thử lại khi đã sửa | Kỹ thuật cùng hỗ trợ | Xuất/nhập và kiểm tra nghiệp vụ đạt; nếu chưa đạt thì vẫn giữ trạng thái chưa hoàn tất |
| 10 tổ chức chưa rõ hướng | Kiểm tra liên hệ đúng vai trò, hỏi trở ngại qua kênh phù hợp; trình ca rủi ro cao | Hỗ trợ, PM điều phối | Có đường xử lý được xác nhận hoặc ngoại lệ đã duyệt; im lặng không phải bằng chứng hoàn tất |
| 20 tổ chức trả trước và 10 tổ chức tích hợp | Theo dõi hai cờ độc lập trên cùng mã tổ chức; rà phương án tiền và thử tích hợp tương ứng | Tài chính và kỹ thuật | Tiền được thực hiện, đối soát theo phương án đã duyệt; tích hợp có kiểm thử công việc thực tế |
| 18:00 ngày 01/06/2027, UTC+7 | Chỉ ngừng tạo/sửa sau quyết định qua cổng; giữ xem/xuất theo kế hoạch | Kỹ thuật; người có thẩm quyền duyệt cổng | Kết quả kiểm tra quyền, lối xuất, lịch thu và quyết định cổng được lưu |
| 18:00 ngày 15/06/2027, UTC+7 | Đóng quyền xem/xuất theo phương án đã duyệt; đối soát ngoại lệ trước khi thực thi | Kỹ thuật cùng bên phụ trách dữ liệu | Không cắt quyền đang được gia hạn hợp lệ; việc lưu/xóa sau cùng có bằng chứng riêng, không mặc định xóa ngay |

Bộ tiêu chí chấp nhận dùng để kiểm thử hồ sơ và cách thực thi:

| Mã | Given: điều kiện ban đầu | When: hành động hoặc mốc | Then: kết quả phải quan sát được |
|---|---|---|---|
| AC-01 | Đã qua cổng ngừng; tổ chức có quản trị viên hợp lệ; không có ngoại lệ thay đổi quyền | Đến 18:00 ngày 01/06/2027, UTC+7 | Tạo/sửa bị dừng; xem/xuất vẫn dùng được đến hạn riêng, không bị khóa theo chức năng tạo/sửa |
| AC-02 | Một tổ chức chọn đích mới và cần giữ lịch sử bình luận | Thực hiện xuất, nhập và đối chiếu | Kế hoạch cùng tệp đính kèm được kiểm tra ở đích; bình luận được lưu riêng với mã kế hoạch; giới hạn này được giải thích trước khi xác nhận kết quả |
| AC-03 | Một tổ chức thuộc nhóm trả trước chọn rời thay vì mua gói mới | Hoàn tất lấy dữ liệu cần giữ | Trạng thái rời an toàn được ghi nhận; yêu cầu tiền tiếp tục được xử lý độc lập theo phương án đã duyệt, không bị đổi sang tín dụng vì khách không chuyển gói |
| AC-04 | Một tổ chức còn lỗi xuất tệp đính kèm chưa khắc phục trước cổng ngừng | Đội ngũ rà điều kiện ngừng | Không đánh dấu ca đó hoàn tất; người có thẩm quyền quyết định hoãn hoặc phương án thay thế khả thi, ghi phạm vi và đồng bộ lịch thực thi với thông tin khách hàng |

**Nhánh ngoại lệ đầu-cuối:** Một tổ chức có tích hợp riêng xuất được kế hoạch nhưng gói xuất thiếu tệp đính kèm. Hỗ trợ giữ nguyên trạng thái chưa hoàn tất, ghi mã ca và chuyển kỹ thuật xác minh, không nhận tệp nhạy cảm qua email thông thường. PM trình tác động và các lựa chọn cho người duyệt cổng; chỉ thông báo mốc mới khi đã được duyệt và vận hành xác nhận làm được. Sau khi sửa hoặc có đường thay thế, kỹ thuật cùng quản trị viên kiểm tra lại tệp và nghiệp vụ tích hợp. Chỉ đóng phần chuyển đổi khi đạt kiểm tra; phần hoàn tiền nếu có vẫn được theo dõi tới đối soát.

### 7.4. Phân tích các lựa chọn thiết kế

1. **Hai mốc chức năng và dữ liệu được kiểm thử tách biệt:** tránh lỗi kỹ thuật khóa toàn bộ tài khoản ngày 01/06 dù khách còn quyền xem/xuất đến 15/06. Điều này biến câu chữ trong thông báo thành kiểm tra vận hành được.
2. **Bốn trạng thái chuyển đổi loại trừ nhau nhưng cờ tiền và tích hợp độc lập:** giúp tính tỷ lệ đúng, đồng thời không bỏ sót một tổ chức vừa cần hoàn tiền vừa có tích hợp. Không dùng một nhãn “hoàn tất” để đóng mọi loại quyền lợi.
3. **Chấp nhận rời dịch vụ an toàn như một kết quả tốt:** bảo vệ lựa chọn thực chất và ngăn đội ngũ dùng điều kiện mua gói mới để đổi lấy dữ liệu hoặc hoàn tiền.
4. **Ngoại lệ gắn với cổng quyết định và lịch thực thi:** một lời hứa gia hạn không có thay đổi quyền hệ thống sẽ thất bại đúng lúc khách cần lấy dữ liệu. Quyết định phải có phạm vi, bằng chứng và chủ sở hữu vận hành.

## 8. Theo dõi kết quả bằng số liệu nhưng không che khuất tổn hại

Chỉ số chính nên mô tả kết quả an toàn cho khách hàng, không chỉ chi phí hạ tầng đã tiết kiệm hoặc doanh thu sản phẩm mới.

### 8.1. Xác định mẫu số và tiêu chí trước khi báo cáo

Trong ví dụ, có thể dùng:

```text
Tỷ lệ hoàn tất đường ra an toàn
= (Tổ chức đã chuyển và kiểm tra đạt
   + Tổ chức đã rời dịch vụ và kiểm tra dữ liệu cần giữ)
  / Tổng tổ chức bị ảnh hưởng trong danh sách theo dõi

= (55 + 15) / 100 = 70%
```

Tỷ lệ chuyển sang đích mới trong cùng danh sách là `55 / 100 = 55%`, không phải 70%. Hai chỉ số trả lời hai câu hỏi khác nhau. Không đổi tên chỉ số để làm kết quả đẹp hơn.

Tiêu chí “đường ra an toàn” cần xác định theo sản phẩm: có thể bao gồm kiểm tra nghiệp vụ, dữ liệu và quyền truy cập; quyền lợi tài chính phải được theo dõi thêm nếu chưa hoàn tất. Đạt 70% ở chỉ số trên không có nghĩa 70% khách hàng đã được giải quyết mọi khoản tiền.

Danh sách theo dõi phải có phiên bản và quy tắc thêm bớt. Không loại khách hàng chưa liên lạc được hoặc khách hàng chọn rời dịch vụ khỏi mẫu số để nâng tỷ lệ. Nếu thay đổi phạm vi, giải thích vì sao và báo cả tác động của thay đổi.

### 8.2. Bộ chỉ số có thể hành động

| Chỉ số | Cách hiểu đúng | Hành động khi xấu đi |
|---|---|---|
| Độ phủ thông báo theo vai trò | Đã gửi/đã nhận qua kênh không lỗi tới ai; không đồng nhất với đã đọc hiểu | Xử lý liên hệ lỗi, bổ sung vai trò còn thiếu, dùng kênh phù hợp |
| Số tổ chức chưa có đường xử lý | Chưa xác định được chuyển, xuất và rời, hoặc ngoại lệ được duyệt | Phân loại nguyên nhân, người phụ trách, mức ảnh hưởng |
| Thành công của xuất/nhập | Hoàn thành kỹ thuật và kiểm tra dữ liệu/nghiệp vụ theo tiêu chí | Sửa công cụ, hướng dẫn hoặc bổ sung hỗ trợ |
| Thời gian chuyển theo nhóm | Nhìn cả phân bố và các ca kéo dài, không chỉ trung bình | Điều chỉnh lịch, năng lực hỗ trợ, đường chuyển phức tạp |
| Thu sai hoặc quyền lợi tiền còn tồn | Theo dõi từ yêu cầu đến thực hiện và đối soát | Chặn luồng gây thu sai, giải quyết từng ca, thông báo đúng người |
| Mất dữ liệu, mở sai quyền, gián đoạn quan trọng | Theo mức nghiêm trọng và tài khoản ảnh hưởng | Kích hoạt xử lý sự cố, đánh giá dừng chuyển/ngừng vận hành |
| Khối lượng hỗ trợ và ca quá hạn xử lý nội bộ | Cho biết năng lực có theo kịp nhu cầu không | Bổ sung người, giảm trở ngại tự phục vụ, ưu tiên theo tác động |

Lượt mở email không chứng minh khách hàng hiểu và đã có khả năng chuyển. Số lượt tải tệp không chứng minh tệp đầy đủ. “Không có khiếu nại” cũng không chứng minh không có thiệt hại, nhất là khi khách hàng không còn truy cập được kênh hỗ trợ.

### 8.3. Ngưỡng quyết định phải có người thực thi

Kế hoạch nên quy định trước tình huống nào cần xem xét hoãn một đợt chuyển, gia hạn cửa sổ xuất hoặc dừng bước ngừng vận hành. Ví dụ: lỗi xuất có thể gây mất dữ liệu chưa được khắc phục, thanh toán vẫn tiếp tục thu trái phương án đã duyệt, hoặc nhóm nghiệp vụ quan trọng chưa có lối chuyển khả thi.

Ngưỡng số cụ thể phụ thuộc sản phẩm, mức ảnh hưởng và khả năng khắc phục. Không đặt một ngưỡng tổng kiểu “95% đã chuyển thì cứ tắt” rồi bỏ qua 5% còn lại. Cần kết hợp tỷ lệ toàn bộ với rủi ro của từng nhóm và những quyền lợi chưa được xử lý. Người có thẩm quyền phải xem bằng chứng, quyết định và ghi lại lý do; dashboard không tự thay thế quyết định đó.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Chỉ công bố lý do kinh doanh, không có hành động | Viết từ góc nhìn nội bộ khiến khách biết tin nhưng không biết làm gì | Nêu bước theo từng lựa chọn: quản trị viên xuất và kiểm tra dữ liệu; người vận hành thử tích hợp; ghi rõ nơi thực hiện đã xác minh |
| Bảo rằng đích “tương đương” khi còn thiếu tính năng | Đồng nhất nhập được tệp với đáp ứng nghiệp vụ; khách phát hiện mất lịch sử sau khi chuyển | Công bố bảng chuyển được/không chuyển được; ví dụ bình luận chỉ lưu riêng, kiểm chứng khách có chấp nhận giới hạn này không |
| Gửi một email rồi đánh dấu đã hoàn tất | Sai người nhận, email lỗi hoặc thiếu khả năng hành động vẫn tồn tại | Theo dõi theo vai trò và trạng thái: gửi thành công → có đường xử lý → kiểm tra đầu ra, không gộp ba bước |
| Gộp hạn ngừng chức năng với hạn tải dữ liệu | Mô tả “đến 15/06” khiến khách tưởng còn sửa được, hoặc hệ thống khóa xuất quá sớm | Ghi riêng 01/06 dừng tạo/sửa và 15/06 dừng xem/xuất, đều 18:00 UTC+7; kiểm thử đúng quyền ở từng mốc |
| Đánh dấu hoàn tất sau lần đăng nhập đầu ở đích | Chỉ đo kích hoạt tài khoản, chưa xác minh dữ liệu, quyền và công việc | Dùng tiêu chí đầu ra theo nghiệp vụ: nhập đúng quan hệ, mở được tệp và thực hiện được tác vụ cốt lõi |
| Hứa hoàn tiền hoặc gia hạn bằng lời | Người tiếp xúc khách không đồng bộ với tài chính và vận hành; khách vẫn bị thu hoặc khóa quyền | Duyệt phương án; ghi mã ngoại lệ, phạm vi, hạn và người duyệt; kiểm tra lịch thu/quyền truy cập đã thay đổi trước khi xác nhận |
| Xóa dữ liệu trước hạn đã hứa để giảm chi phí | Gộp shutdown với xóa dữ liệu, làm mất đường phục hồi và quyền truy xuất còn hiệu lực | Tách hai quy trình; đối chiếu hạn, ngoại lệ và phương án lưu/xóa được duyệt trước thao tác không thể đảo ngược |
| Ép mua gói mới để nhận hỗ trợ hoặc hoàn tiền | Mục tiêu doanh thu lấn quyền lợi tồn tại; khách không có lựa chọn rời thực chất | Tách luồng xử lý quyền lợi khỏi lời mời nâng cấp, cung cấp đường xuất và kết thúc không bắt buộc chuyển gói |

## Bài thực hành

Bốn bài độc lập dưới đây tăng dần từ viết thông báo đến thiết kế quyết định khi có rủi ro. Mọi dữ kiện đều giả định cho việc học, không phải chính sách mặc định.

### Bài 1. Viết thông báo không gộp mốc

**Đầu vào:** Lịch Nhóm Cũ dừng tạo/sửa lúc 18:00 ngày 01/06/2027; vẫn xem/xuất đến 18:00 ngày 15/06/2027, đều UTC+7. Đích nhập được kế hoạch, tệp đính kèm, nhưng bình luận phải xuất để lưu riêng cùng mã kế hoạch. Phần trả trước sau mốc ngừng có phương án hoàn tiền đã duyệt; đề chưa cho kênh hỗ trợ, hạn thực hiện hoàn tiền hoặc lý do kinh doanh cụ thể.

**Đầu ra:** Soạn thông báo ngắn cho quản trị viên, có hành động, lựa chọn chuyển hoặc rời và cách xử lý phần trả trước. Ghi riêng ba thông tin còn thiếu cần xác minh trước khi gửi; không tự tạo địa chỉ hỗ trợ hay thời hạn trả tiền.

### Bài 2. Ưu tiên theo tổn hại thay vì mức phản hồi

**Đầu vào:** Danh sách 100 tổ chức có 55 đã chuyển đạt, 15 rời an toàn, 20 đang chuyển lỗi và 10 chưa rõ hướng; bốn nhóm loại trừ nhau. Trong 20 ca đang lỗi, một ca không xuất được tệp cần cho công việc hằng ngày. Trong 10 ca chưa rõ hướng, một ca email quản trị viên bị trả lại. Chưa biết mức quan trọng của 28 ca còn lại hoặc quyền lợi tài chính của từng ca.

**Đầu ra:** Tính tỷ lệ đường ra an toàn và tỷ lệ chuyển sang đích mới. Đề xuất ba việc ưu tiên với thông tin cần bổ sung để xếp thứ tự; không tuyên bố 70 tổ chức đã hoàn tất mọi khoản tiền.

### Bài 3. Xử lý phần giao và quyền tải dữ liệu

**Đầu vào:** Có 20 tổ chức trả trước, 10 có tích hợp riêng; 6 tổ chức thuộc cả hai nhóm. Tổ chức K thuộc phần giao; nhân viên K không có quyền xuất yêu cầu hỗ trợ gửi toàn bộ dữ liệu vào hộp thư cá nhân, nói quản trị viên đã nghỉ việc. Chưa có xác minh ủy quyền thay thế.

**Đầu ra:** Tính số tổ chức thuộc ít nhất một trong hai nhóm. Viết quy trình xử lý yêu cầu K trong bốn bước, vừa bảo vệ quyền truy cập vừa duy trì đường trợ giúp. Giải thích vì sao con số hợp hai nhóm không phải số tổ chức chưa hoàn tất chuyển đổi.

### Bài 4. Quyết định cổng ngừng khi còn lỗi

**Đầu vào:** Trước mốc ngừng, ba tổ chức còn lỗi xuất tệp đính kèm; hai trong ba tổ chức đó còn khoản trả trước chưa đối soát. Một tác vụ gia hạn dự kiến vẫn thu tiền trái phương án đã công bố. Chưa có phương án xuất thay thế đã được kiểm thử. Người duyệt cổng có thẩm quyền điều chỉnh mốc, kỹ thuật thực thi quyền hệ thống, tài chính xử lý tiền và hỗ trợ liên hệ khách hàng.

**Đầu ra:** Lập quyết định cổng gồm kết luận hiện tại, hành động theo bốn vai trò, ít nhất bốn điều kiện kiểm tra lại và cách cập nhật khách hàng nếu mốc thay đổi. Không coi năm tổ chức là tổng ảnh hưởng và không tự hứa gia hạn vô thời hạn.

## Đáp án gợi ý

<details>
<summary>Đáp án bài thực hành 1–4</summary>

### Bài 1

Mẫu nội dung làm việc, **chưa gửi vì còn thông tin cần xác minh**:

> Chào quản trị viên,
>
> Lịch Nhóm Cũ sẽ dừng tạo và sửa kế hoạch lúc 18:00 ngày 01/06/2027, giờ Việt Nam (UTC+7). Bạn vẫn xem và xuất dữ liệu đến 18:00 ngày 15/06/2027, UTC+7; sau đó quyền xem/xuất theo kế hoạch này kết thúc.
>
> Bạn có thể chuyển sang sản phẩm thay thế hoặc xuất dữ liệu để rời dịch vụ. Hãy bắt đầu sớm và kiểm tra dữ liệu cần giữ trước hạn. Đích nhập được kế hoạch và tệp đính kèm, nhưng không hiển thị lại lịch sử bình luận; hãy xuất bình luận để lưu riêng cùng mã kế hoạch.
>
> Phần thời gian trả trước sau mốc ngừng sẽ được xử lý theo phương án hoàn tiền đã duyệt, không tự đổi thành tín dụng gói mới. Việc chọn rời dịch vụ không làm mất bước xử lý khoản này.

Cần xác minh và bổ sung **kênh hỗ trợ có thể dùng được**, **hạn thực hiện hoàn tiền áp dụng** và **lý do kinh doanh được xác nhận** trước khi gửi. Mẫu tách hai hạn và nêu đúng giới hạn bình luận để khách không lập lịch chuyển dựa trên khả năng không tồn tại; không dùng nội dung còn thiếu để bịa cam kết. Bản gửi thực tế phải bổ sung đường hành động và thông tin bắt buộc đã duyệt theo mục 4–5.

### Bài 2

Đường ra an toàn là `(55 + 15) / 100 = 70%`; chuyển sang đích mới là `55 / 100 = 55%`. Còn `20 + 10 = 30` tổ chức chưa hoàn tất đường ra. Trạng thái tiền phải có trường theo dõi riêng vì các số trên chỉ đo kết quả chuyển/rời.

Ba việc: (1) kỹ thuật cùng hỗ trợ xác minh và gỡ lỗi xuất tệp của ca nghiệp vụ hằng ngày, thu thập mức gián đoạn và hạn công việc; (2) hỗ trợ xác minh liên hệ thay thế được phép cho ca email lỗi, tránh coi im lặng là đã sẵn sàng; (3) PM phân loại cả 30 ca theo mức quan trọng của nghiệp vụ, dữ liệu/tích hợp, thời gian cần chuyển và tiền còn tồn rồi giao chủ sở hữu. Đây là ba hành động khởi đầu; chưa đủ dữ kiện để khẳng định ca nào trong 28 ca còn lại ít rủi ro hơn.

### Bài 3

Số thuộc ít nhất một nhóm là `20 + 10 - 6 = 24` tổ chức; trừ phần giao vì sáu tổ chức bị đếm hai lần. Quy trình K: (1) ghi mã yêu cầu và thông tin nhận diện tối thiểu, không thu toàn bộ dữ liệu; (2) chưa cung cấp tệp hoặc mở quyền xuất cho người chưa được xác minh, giải thích đây là bước bảo vệ dữ liệu tổ chức; (3) hướng dẫn quy trình xác minh chủ thể/ủy quyền thay thế được phê duyệt và chuyển hỗ trợ phụ trách, có bước tiếp theo rõ; (4) sau khi xác minh đúng quyền, cung cấp đường xuất bảo vệ phù hợp rồi kiểm tra đầy đủ dữ liệu, đồng thời xử lý riêng tích hợp và khoản trả trước. Không gửi tệp nhạy cảm vào email cá nhân chỉ theo lời nói. Con số 24 đo đặc điểm hợp đồng/tích hợp, không đo trạng thái chuyển đổi; muốn biết số chưa xong phải đối chiếu từng mã tổ chức với trạng thái hiện tại.

### Bài 4

**Kết luận hiện tại: chưa đủ điều kiện qua cổng.** Lỗi xuất chưa có lối thay thế và tác vụ thu trái phương án là hai điểm chặn thực tế; khoản tiền chưa đối soát vẫn phải có người theo tới cùng. Có ba tổ chức lỗi xuất, trong đó hai còn tiền tồn, không phải năm tổ chức khác nhau.

Kỹ thuật xử lý lỗi xuất, chặn tác vụ thu trái phương án bằng quy trình thay đổi được duyệt và kiểm tra quyền theo mốc; tài chính xác định khoản chưa cung cấp, xử lý thu/hoàn và đối soát; hỗ trợ liên hệ đúng người của các tổ chức ảnh hưởng, ghi bước tiếp theo; người duyệt cổng quyết định hoãn/phương án thay thế và phạm vi, PM điều phối ghi nhận quyết định. Không để dashboard tự cấp phép tắt.

Điều kiện kiểm tra lại gồm: xuất đủ tệp và quan hệ đạt kiểm thử; ca ảnh hưởng có đường xử lý kiểm chứng được; tác vụ thu đã phù hợp và được kiểm tra; quyền xem/xuất cùng ngoại lệ đúng lịch; khoản tiền còn tồn có trạng thái và người chịu trách nhiệm; hỗ trợ đủ khả năng tiếp nhận ca còn lại. Nếu mốc thay đổi, cập nhật nguồn thông tin gốc có phiên bản, đồng bộ lịch hệ thống rồi thông báo trực tiếp nhóm ảnh hưởng với mốc đã duyệt, phạm vi và hành động. Không tự hứa gia hạn vô hạn khi chưa đánh giá khả năng vận hành an toàn.

</details>

## Câu hỏi tự kiểm tra

1. Kết thúc hỗ trợ có bắt buộc đồng nghĩa sản phẩm ngừng hoạt động và xóa ngay dữ liệu không? Vì sao?
2. Vì sao gửi thông báo thành công cho người trả tiền vẫn có thể chưa đủ độ phủ?
3. Phân biệt tiêu chí chuyển thành công về kỹ thuật với tiêu chí hoàn tất công việc của khách hàng.
4. Khi nào tín dụng gói mới không thể mặc nhiên thay cho xử lý phần dịch vụ cũ chưa cung cấp?
5. Một dashboard đạt 95% hoàn tất có đủ để tự động ngừng dịch vụ không? Cần xem thêm điều gì?
6. Vì sao một ngoại lệ đã được người hỗ trợ hứa bằng lời vẫn có thể không bảo vệ được khách hàng?

<details>
<summary>Đáp án câu hỏi tự kiểm tra 1–6</summary>

1. **Không.** Đây là các trạng thái khác nhau; sản phẩm có thể còn chạy sau kết thúc hỗ trợ, và cửa sổ truy xuất hoặc nghĩa vụ lưu giữ có thể tiếp tục sau shutdown. Phải mô tả và thực thi từng mốc theo phạm vi đã duyệt, không tự suy ra xóa tức thì.
2. Người trả tiền có thể không có quyền xuất hoặc không vận hành tích hợp. Cần ánh xạ người nhận theo vai trò chịu ảnh hưởng, đồng thời xác minh kênh lỗi; gửi được thư chưa chứng minh đã hiểu hoặc hành động được.
3. Nhập tệp không báo lỗi là một tín hiệu kỹ thuật. Hoàn tất công việc cần kiểm tra dữ liệu, quan hệ, quyền và tác vụ cốt lõi thực hiện được; mất bình luận quan trọng có thể khiến nghiệp vụ chưa đạt dù số bản ghi đúng.
4. Khi quyền lợi theo thỏa thuận và yêu cầu áp dụng chưa được đối chiếu, hoặc khách không chọn phương án tín dụng phù hợp. Tín dụng buộc dùng dịch vụ tương lai khác với trả lại phần chưa cung cấp; PM phải có phương án được duyệt, không tự hoán đổi hai việc.
5. Không đủ. Cần xem mức tổn hại của phần còn lại, lỗi dữ liệu, ca nghiệp vụ quan trọng, thu sai và cam kết chưa giải quyết; người có thẩm quyền phải ra quyết định dựa trên bằng chứng, không chỉ một tỷ lệ tổng.
6. Vì hệ thống có thể vẫn khóa quyền theo lịch cũ hoặc đội vận hành không biết cam kết. Ngoại lệ phải có phạm vi, người duyệt, hạn và thay đổi thực thi được kiểm tra; lời hứa đơn lẻ không tạo được quyền truy cập thực tế.

</details>

## Checklist nghiệm thu

- [ ] Phạm vi ngừng và phần không bị ảnh hưởng được viết rõ cho từng nhóm khách hàng.
- [ ] Mốc kết thúc hỗ trợ, dừng chức năng và đóng quyền xem/xuất được ghi tách biệt hoặc xác nhận trùng nhau, kèm giờ và múi giờ.
- [ ] Danh sách thông báo ánh xạ vai trò cần hành động; mọi liên hệ lỗi có người xử lý và bước tiếp theo.
- [ ] Công cụ xuất/nhập đã được thử với dữ liệu, quyền và tích hợp đại diện; các phần không chuyển được được công bố trước.
- [ ] Khách chọn rời có đường lấy dữ liệu và yêu cầu quyền lợi không bị buộc mua gói mới.
- [ ] Lịch thu, hóa đơn chờ và khoản trả trước được đối chiếu với phương án đã duyệt; trạng thái thực hiện và đối soát phân biệt rõ.
- [ ] Cổng ngừng có bằng chứng, người có thẩm quyền quyết định và quy tắc xử lý khi lỗi dữ liệu hoặc thu sai chưa được khắc phục.
- [ ] Ngoại lệ có mã, phạm vi, ngày hết hạn, người duyệt và xác nhận thay đổi quyền/lịch thực thi tương ứng.
- [ ] Thông báo, trang gốc và kịch bản hỗ trợ thống nhất mốc; có kênh hành động dùng được, ngôn ngữ và khả năng tiếp cận phù hợp.
- [ ] Báo cáo giữ đúng mẫu số, tách rời an toàn với chuyển gói và theo dõi riêng quyền lợi tài chính, sự cố còn tồn.
- [ ] Kế hoạch sau ngừng còn chủ sở hữu cho hỗ trợ, lưu/xóa dữ liệu và đối soát cuối; không xóa trước hạn hoặc bỏ qua ngoại lệ hợp lệ.

## Tổng kết

Một sunset plan có trách nhiệm không cố giữ mọi khách hàng bằng mọi giá. Nó bảo đảm khách hàng biết sự thật, có lựa chọn thực chất, có đủ khả năng thực hiện lựa chọn đó và không bị bỏ lại với các cam kết chưa giải quyết sau khi sản phẩm đã ngừng.

## Tài liệu tham khảo

Các nguồn dưới đây minh họa cách tổ chức cụ thể công bố vòng đời, gửi thông báo và thực thi thanh toán. Chính sách của từng nhà cung cấp không tạo thành thời hạn hay quy định chung cho mọi sản phẩm; cần đối chiếu hợp đồng và yêu cầu áp dụng trước khi cam kết với khách hàng.

1. [Microsoft Learn — Modern Lifecycle Policy](https://learn.microsoft.com/en-us/lifecycle/policies/modern)  
   Tra cứu cách Microsoft phân biệt thông báo thay đổi, tính liên tục và chuyển đổi trong chính sách vòng đời, cùng phạm vi/ngoại lệ của chính sách đó.
2. [Google Cloud — Mandatory Service Announcements](https://docs.cloud.google.com/docs/cloud-msa)  
   Tra cứu cách xác định các vai trò nhận thông báo bị ảnh hưởng và phân loại thông báo ngừng, thay đổi sản phẩm, thanh toán, nhắc và sửa thông tin.
3. [Stripe Documentation — Cancel subscriptions](https://docs.stripe.com/billing/subscriptions/cancel)  
   Tra cứu các thời điểm hủy thuê bao, xử lý hóa đơn cuối, khoản chờ và điều chỉnh/hoàn tiền; dùng để kiểm tra thực thi tài chính chứ không suy ra quyền hoàn tiền mặc định.
