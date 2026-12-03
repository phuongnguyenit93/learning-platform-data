# Quan hệ giữa risk và security

Trong quản trị, rủi ro và an toàn thông tin luôn gắn với nhau, nhưng chúng trả lời hai câu hỏi khác nhau. **Risk (rủi ro)** cho biết điều gì có thể xảy ra trong điều kiện không chắc chắn và việc đó ảnh hưởng thế nào đến mục tiêu của tổ chức. **Security (an toàn thông tin)** là tập hợp nguyên tắc, năng lực, quy trình và biện pháp giúp bảo vệ thông tin, hệ thống và hoạt động trước những sự kiện có thể gây hại.

Có thể hình dung: quản trị rủi ro giúp tổ chức quyết định điều gì cần được bảo vệ, mức rủi ro nào có thể chấp nhận và nên ưu tiên nguồn lực ở đâu; an toàn thông tin biến các quyết định đó thành cách bảo vệ cụ thể. Khi triển khai tốt, các biện pháp an toàn thông tin làm thay đổi mức rủi ro. Khi đánh giá rủi ro tốt, tổ chức có cơ sở để chọn biện pháp phù hợp thay vì đầu tư dàn trải.

Trong module **SECURITY_GOVERNANCE_RISK**, mối quan hệ này là nền tảng để đi từ nhận diện tài sản, xác định khẩu vị rủi ro và đánh giá tác động đến lựa chọn cách ứng phó, theo dõi rủi ro còn lại. Chính sách, trách nhiệm và bằng chứng giúp những quyết định đó có người chịu trách nhiệm, có thể giải thích và có thể kiểm tra.

## 1. Phân biệt risk và security

### Risk là khả năng sự không chắc chắn ảnh hưởng đến mục tiêu

Rủi ro không đơn thuần là một mối đe dọa, một lỗ hổng hay một sự cố đã xảy ra. Rủi ro mô tả khả năng một sự kiện hoặc một điều kiện bất định ảnh hưởng đến mục tiêu. Trong an toàn thông tin, ảnh hưởng thường là bất lợi, chẳng hạn dữ liệu bị tiết lộ, bị sửa sai, không thể truy cập đúng lúc hoặc dịch vụ ngừng hoạt động.

Khi mô tả một rủi ro, cần làm rõ ít nhất:

- **Tài sản và mục tiêu liên quan:** tổ chức đang bảo vệ dữ liệu, hệ thống, quy trình hay dịch vụ nào; tài sản đó hỗ trợ mục tiêu kinh doanh hoặc nghĩa vụ nào.
- **Kịch bản có thể xảy ra:** sự kiện nào có thể xảy ra, do tác nhân hoặc điều kiện nào, trong hoàn cảnh nào.
- **Khả năng xảy ra:** kịch bản có thể xảy ra thường xuyên hay hiếm gặp, và có những yếu tố nào làm thay đổi khả năng đó.
- **Tác động:** nếu kịch bản xảy ra, tổ chức có thể chịu thiệt hại gì về vận hành, tài chính, pháp lý, hợp đồng, khách hàng hoặc uy tín.

Một điểm yếu kỹ thuật tự nó chưa mô tả đầy đủ rủi ro. Ví dụ, một máy chủ chưa được cập nhật có thể là điểm yếu; rủi ro cần nêu được hệ thống nào bị ảnh hưởng, ai hoặc điều gì có thể khai thác điểm yếu, sự kiện nào có thể xảy ra và hậu quả đối với hoạt động của tổ chức.

### Security là năng lực bảo vệ tài sản và mục tiêu

An toàn thông tin bao gồm con người, quy trình, công nghệ và cơ chế quản trị. Mục tiêu thường được diễn đạt qua ba thuộc tính cơ bản:

- **Bí mật (confidentiality):** thông tin chỉ được truy cập hoặc tiết lộ cho chủ thể có thẩm quyền.
- **Toàn vẹn (integrity):** thông tin và cấu hình không bị thay đổi trái phép hoặc sai lệch ngoài kiểm soát.
- **Sẵn sàng (availability):** thông tin và dịch vụ có thể được sử dụng khi người dùng hợp lệ cần đến.

Tùy bối cảnh, tổ chức còn quan tâm đến xác thực, khả năng truy vết, tính không chối bỏ và quyền riêng tư. Một hệ thống có thể bảo vệ bí mật rất tốt nhưng vẫn không đáp ứng yêu cầu an toàn nếu người dùng hợp lệ không thể truy cập khi cần. Vì vậy, security không đồng nghĩa với việc cài càng nhiều công cụ càng tốt; biện pháp bảo vệ phải phù hợp với mục tiêu và cách hệ thống được sử dụng.

| Góc nhìn | Risk (rủi ro) | Security (an toàn thông tin) |
|---|---|---|
| Câu hỏi chính | Điều gì có thể xảy ra và ảnh hưởng đến mục tiêu ra sao? | Cần bảo vệ điều gì và bảo vệ bằng cách nào? |
| Trọng tâm | Bất định, kịch bản, khả năng xảy ra và tác động | Thuộc tính cần bảo vệ, biện pháp kiểm soát và năng lực vận hành |
| Kết quả mong đợi | Có cơ sở để ưu tiên và ra quyết định về rủi ro | Tài sản, thông tin và dịch vụ được bảo vệ theo yêu cầu |
| Ví dụ | Tài khoản quản trị bị chiếm có thể làm lộ dữ liệu khách hàng | Xác thực mạnh, phân quyền tối thiểu và giám sát đăng nhập |

Hai góc nhìn bổ sung cho nhau. Đánh giá rủi ro mà không hiểu yêu cầu an toàn thông tin sẽ khó xác định biện pháp phù hợp. Triển khai security mà không dựa trên rủi ro dễ dẫn đến việc bảo vệ quá mức ở nơi ít quan trọng, trong khi tài sản thiết yếu lại thiếu kiểm soát.

## 2. Từ tài sản đến rủi ro an toàn thông tin

Để kết nối risk với security, hãy bắt đầu từ mục tiêu và tài sản. Tài sản không chỉ là máy tính hay máy chủ. Tài sản có thể là dữ liệu khách hàng, thông tin nhân sự, khóa mã hóa, tài khoản, ứng dụng, hạ tầng mạng, nhà cung cấp, quy trình thanh toán hoặc khả năng cung cấp một dịch vụ.

Một kịch bản rủi ro thường được phân tích qua các thành phần sau:

1. **Tài sản:** thứ có giá trị hoặc cần thiết cho hoạt động, cùng chủ sở hữu hoặc người chịu trách nhiệm.
2. **Mối đe dọa (threat):** tác nhân hoặc sự kiện có khả năng gây hại, chẳng hạn kẻ tấn công, mã độc, lỗi con người, mất điện hoặc sự cố tại nhà cung cấp.
3. **Điểm yếu hay điều kiện dễ bị tác động (vulnerability):** điều kiện khiến mối đe dọa có thể dẫn đến sự cố, chẳng hạn mật khẩu yếu, quyền truy cập quá rộng, thiếu bản sao lưu đã kiểm tra hoặc phụ thuộc vào một đường truyền duy nhất.
4. **Sự kiện rủi ro:** điều thực tế có thể xảy ra, chẳng hạn tài khoản bị chiếm, dữ liệu bị tải xuống trái phép hoặc dịch vụ không thể xử lý yêu cầu.
5. **Hậu quả:** tác động đến mục tiêu, người dùng, khách hàng, nghĩa vụ hợp đồng hoặc hoạt động của tổ chức.

Có thể viết một phát biểu rủi ro theo mẫu:

> Do **[tác nhân hoặc điều kiện]**, **[sự kiện]** có thể xảy ra đối với **[tài sản hoặc quy trình]**, dẫn đến **[hậu quả đối với mục tiêu]**.

Ví dụ: “Do tài khoản quản trị dùng mật khẩu yếu và chưa bật xác thực đa yếu tố, kẻ tấn công có thể chiếm quyền truy cập hệ thống quản lý khách hàng, dẫn đến việc dữ liệu cá nhân bị xem hoặc xuất trái phép và làm gián đoạn hoạt động chăm sóc khách hàng.” Cách viết này cho thấy tài sản, điều kiện, sự kiện và hậu quả; từ đó nhóm phụ trách có thể chọn biện pháp bảo vệ đúng điểm cần tác động.

### Đánh giá khả năng xảy ra và tác động

Nhiều tổ chức dùng thang định tính như thấp, trung bình, cao hoặc thang điểm để đánh giá rủi ro. Một mô hình đơn giản thường biểu diễn mức rủi ro bằng sự kết hợp giữa khả năng xảy ra và mức độ tác động:

\[
\text{Mức rủi ro} \approx \text{Khả năng xảy ra} \times \text{Mức độ tác động}
\]

Đây là cách hỗ trợ so sánh và ưu tiên, không phải công thức chính xác áp dụng cho mọi trường hợp. Điểm số chỉ có ý nghĩa khi tổ chức định nghĩa rõ từng mức, khoảng thời gian đánh giá, dữ liệu đầu vào và cách xử lý bất định. Hai rủi ro có cùng điểm tổng vẫn có thể cần quyết định khác nhau nếu một rủi ro ảnh hưởng đến dữ liệu nhạy cảm, nghĩa vụ pháp lý hoặc dịch vụ thiết yếu.

Khi đánh giá tác động, không nên chỉ tính chi phí khắc phục kỹ thuật. Cần xem xét thời gian gián đoạn, khả năng phục hồi, số người bị ảnh hưởng, nghĩa vụ thông báo, tổn thất hợp đồng, tác động đến an toàn của con người và niềm tin của khách hàng. Cùng một sự kiện có thể tạo ra nhiều loại tác động đồng thời.

## 3. Security tác động đến risk như thế nào?

Biện pháp an toàn thông tin có thể làm thay đổi rủi ro bằng cách giảm khả năng xảy ra sự kiện, giảm mức độ tác động khi sự kiện xảy ra hoặc giúp tổ chức phát hiện và phục hồi sớm hơn.

| Cách tác động | Ví dụ biện pháp | Thay đổi kỳ vọng đối với rủi ro |
|---|---|---|
| Giảm khả năng xảy ra | Xác thực mạnh, vá lỗi, phân quyền tối thiểu, đào tạo nhận biết lừa đảo | Khó khai thác điểm yếu hoặc chiếm quyền truy cập hơn |
| Giảm tác động | Mã hóa, phân đoạn mạng, giới hạn dữ liệu được truy cập, tách biệt môi trường | Sự cố ở một thành phần ít có khả năng lan rộng hoặc làm lộ toàn bộ dữ liệu |
| Phát hiện sớm | Nhật ký tập trung, cảnh báo hành vi bất thường, giám sát tính toàn vẹn | Rút ngắn thời gian kẻ tấn công hoạt động và giảm phạm vi thiệt hại |
| Ứng phó và phục hồi | Quy trình xử lý sự cố, bản sao lưu đã kiểm tra, kế hoạch khôi phục | Giảm thời gian gián đoạn và tăng khả năng đưa dịch vụ về trạng thái an toàn |

Không có biện pháp nào bảo đảm loại bỏ hoàn toàn rủi ro. Xác thực đa yếu tố có thể giảm nguy cơ chiếm tài khoản nhưng không ngăn được mọi hình thức lừa đảo hoặc lạm dụng phiên đăng nhập. Mã hóa có thể bảo vệ dữ liệu khi bị lấy cắp, nhưng không ngăn người dùng có quyền hợp lệ xuất dữ liệu sai mục đích. Bản sao lưu chỉ hữu ích khi được bảo vệ khỏi cùng sự cố và có thể khôi phục trong thời gian đáp ứng yêu cầu hoạt động.

Do đó, cần đánh giá hiệu quả của một biện pháp trong bối cảnh cụ thể: biện pháp có được cấu hình đúng không, ai vận hành, có được giám sát không, bằng chứng nào cho thấy nó hoạt động và có phụ thuộc vào biện pháp khác không. Một kiểm soát chỉ tồn tại trên tài liệu nhưng không được thực hiện đều đặn sẽ không tạo ra mức giảm rủi ro như kỳ vọng.

## 4. Risk định hướng quyết định security

Quản trị rủi ro giúp tổ chức quyết định mức bảo vệ cần thiết và thứ tự ưu tiên. Nguồn lực luôn có giới hạn; không thể đầu tư cùng một mức cho mọi tài sản và mọi kịch bản. Tổ chức cần cân nhắc giá trị tài sản, mức độ quan trọng đối với hoạt động, nghĩa vụ phải tuân thủ, khả năng xảy ra, tác động và chi phí của biện pháp.

Một quyết định hợp lý thường bắt đầu từ **khẩu vị rủi ro (risk appetite)**: mức và loại rủi ro mà tổ chức sẵn sàng theo đuổi hoặc chấp nhận để đạt mục tiêu. Khẩu vị rủi ro cần được chuyển thành tiêu chí vận hành cụ thể, thường được diễn đạt bằng **ngưỡng chấp nhận hoặc dung sai rủi ro (risk tolerance)**. Cách dùng hai thuật ngữ có thể khác nhau giữa các tổ chức; điều quan trọng là phải định nghĩa rõ và áp dụng nhất quán.

Sau khi đánh giá, tổ chức có thể chọn một hoặc kết hợp các cách ứng phó:

- **Tránh rủi ro:** dừng hoặc thay đổi hoạt động tạo ra rủi ro khi lợi ích không đủ bù đắp hoặc rủi ro vượt quá giới hạn.
- **Giảm thiểu rủi ro:** triển khai biện pháp an toàn thông tin hoặc thay đổi quy trình để giảm khả năng xảy ra hay tác động.
- **Chia sẻ hoặc chuyển giao rủi ro:** phân bổ một phần trách nhiệm hoặc tổn thất thông qua hợp đồng, dịch vụ bảo hiểm hay thỏa thuận với bên khác. Việc này không tự động loại bỏ trách nhiệm cuối cùng của tổ chức đối với dữ liệu và hoạt động của mình.
- **Chấp nhận rủi ro:** giữ lại rủi ro sau khi người có thẩm quyền hiểu và chấp thuận mức rủi ro còn lại, cùng lý do và điều kiện theo dõi.

Chọn biện pháp giảm thiểu không có nghĩa là phải mua thêm công cụ. Có thể cần thay đổi quy trình phê duyệt, thu hẹp quyền truy cập, phân tách nhiệm vụ, quy định thời hạn lưu trữ, bổ sung điều khoản với nhà cung cấp hoặc huấn luyện nhân viên. Biện pháp phù hợp là biện pháp làm rủi ro giảm đến mức tổ chức mong muốn và có thể duy trì trong thực tế.

## 5. Rủi ro còn lại và vòng lặp quản trị

**Rủi ro vốn có (inherent risk)** là mức rủi ro được xem xét trước khi tính đến các biện pháp kiểm soát hiện có. **Rủi ro còn lại (residual risk)** là phần rủi ro vẫn tồn tại sau khi đã tính đến các biện pháp đang vận hành. Phân biệt hai mức này giúp tổ chức thấy biện pháp đã làm thay đổi rủi ro ra sao và còn cần quyết định gì.

Rủi ro còn lại không mặc nhiên là thất bại. Trong thực tế, không thể loại bỏ mọi bất định với chi phí hợp lý. Vấn đề là rủi ro còn lại có nằm trong khẩu vị và ngưỡng chấp nhận đã thống nhất hay không. Nếu vượt ngưỡng, tổ chức cần bổ sung biện pháp, thay đổi hoạt động, chia sẻ rủi ro hoặc đưa ra quyết định khác có thẩm quyền.

Chu trình quản trị có thể diễn đạt như sau:

```mermaid
flowchart TD
    A[Nhận diện mục tiêu và tài sản] --> B[Xây dựng kịch bản rủi ro]
    B --> C[Đánh giá khả năng xảy ra và tác động]
    C --> D[So sánh với khẩu vị và ngưỡng chấp nhận]
    D --> E[Chọn cách ứng phó và biện pháp security]
    E --> F[Triển khai, phân công và thu thập bằng chứng]
    F --> G[Đánh giá rủi ro còn lại]
    G --> H[Giám sát và xem xét lại]
    H --> B
```

Chu trình này cần được xem xét lại khi có thay đổi đáng kể: hệ thống mới được đưa vào sử dụng, dữ liệu mới được thu thập, nhà cung cấp thay đổi, quyền truy cập được mở rộng, xuất hiện lỗ hổng nghiêm trọng, xảy ra sự cố hoặc yêu cầu pháp lý và hợp đồng thay đổi. Rủi ro là vấn đề động; đánh giá một lần rồi lưu hồ sơ sẽ không phản ánh được môi trường vận hành hiện tại.

## 6. Ví dụ: bảo vệ tài khoản truy cập hệ thống tính lương

Giả sử một tổ chức sử dụng hệ thống trực tuyến để quản lý thông tin nhân viên và xử lý bảng lương. Tài sản cần bảo vệ gồm dữ liệu cá nhân, thông tin tài khoản ngân hàng, dữ liệu tiền lương và khả năng thanh toán đúng hạn.

**Kịch bản rủi ro:** nhân viên nhận được email giả mạo bộ phận hỗ trợ và nhập thông tin đăng nhập vào trang web giả. Kẻ tấn công sử dụng thông tin đó để truy cập hệ thống, xem dữ liệu nhân sự hoặc thay đổi thông tin nhận lương. Hậu quả có thể gồm lộ dữ liệu cá nhân, trả lương sai người nhận, gián đoạn kỳ thanh toán, khiếu nại và tổn thất uy tín.

Trước khi có biện pháp phù hợp, khả năng xảy ra có thể tăng do nhân viên thường xuyên nhận email bên ngoài, mật khẩu được tái sử dụng và hệ thống không yêu cầu xác thực bổ sung. Tác động có thể cao vì tài khoản có quyền truy cập dữ liệu nhạy cảm và thực hiện thao tác ảnh hưởng đến tiền lương.

Tổ chức có thể kết hợp các biện pháp sau:

- Yêu cầu xác thực đa yếu tố hoặc phương thức xác thực chống lừa đảo cho tài khoản có quyền truy cập nhạy cảm.
- Chỉ cấp quyền đúng theo nhiệm vụ; tách quyền xem dữ liệu khỏi quyền thay đổi thông tin thanh toán.
- Yêu cầu xác minh độc lập hoặc phê duyệt kép khi thay đổi tài khoản nhận lương.
- Ghi nhật ký và cảnh báo khi đăng nhập bất thường, xuất dữ liệu lớn hoặc thay đổi thông tin thanh toán.
- Đào tạo nhân viên nhận diện email giả mạo và cung cấp kênh báo cáo nhanh.
- Duy trì quy trình khóa tài khoản, điều tra, khôi phục và xử lý các khoản thanh toán sai.

Các biện pháp trên tác động vào những mắt xích khác nhau. Xác thực mạnh làm giảm khả năng truy cập chỉ bằng mật khẩu bị lộ; phân quyền và phê duyệt kép giới hạn hậu quả của một tài khoản bị chiếm; giám sát giúp phát hiện hoạt động bất thường; quy trình ứng phó giúp giảm thời gian xử lý và tổn thất.

Sau triển khai, tổ chức cần kiểm tra xem các biện pháp có hoạt động như thiết kế không: tỷ lệ tài khoản nhạy cảm đã bật xác thực, quyền truy cập có được rà soát, cảnh báo có người xử lý, thay đổi thông tin thanh toán có đủ phê duyệt và quy trình khôi phục có được diễn tập hay không. Nếu vẫn còn khả năng nhân viên bị lừa và tài khoản bị chiếm, rủi ro còn lại vẫn tồn tại. Người có thẩm quyền phải xem xét mức rủi ro đó so với ngưỡng chấp nhận; nếu chưa phù hợp, cần bổ sung hành động và thời hạn xử lý.

Ví dụ cho thấy security tạo ra các biện pháp bảo vệ, còn risk giúp đánh giá các biện pháp đó có giải quyết đúng vấn đề và đưa rủi ro về mức phù hợp hay không.

## 7. Trách nhiệm và bằng chứng kết nối hai góc nhìn

Quyết định về rủi ro và biện pháp an toàn thông tin cần có người chịu trách nhiệm. Nếu không phân định vai trò, tổ chức có thể triển khai kiểm soát nhưng không ai theo dõi, hoặc một rủi ro vượt ngưỡng vẫn tồn tại mà không có người chấp nhận chính thức.

Thông thường, các vai trò cần được xác định gồm:

- **Chủ sở hữu tài sản hoặc quy trình:** xác định giá trị tài sản, yêu cầu bảo vệ và tác động nếu tài sản bị ảnh hưởng.
- **Chủ sở hữu rủi ro:** theo dõi kịch bản rủi ro, đánh giá mức độ, đề xuất ứng phó và chịu trách nhiệm đưa rủi ro đến đúng cấp quyết định.
- **Chủ sở hữu biện pháp kiểm soát:** bảo đảm biện pháp được thiết kế, vận hành, kiểm tra và cải thiện.
- **Lãnh đạo hoặc cấp có thẩm quyền:** phê duyệt khẩu vị, ưu tiên nguồn lực và chấp nhận rủi ro còn lại trong phạm vi được giao.
- **Bộ phận an toàn thông tin, quản trị rủi ro và kiểm toán:** tư vấn phương pháp, theo dõi việc thực hiện và đánh giá độc lập theo trách nhiệm đã phân công.

Một hồ sơ quản trị hữu ích thường liên kết được rủi ro với tài sản, mục tiêu, kịch bản, đánh giá, quyết định ứng phó, biện pháp, người phụ trách, thời hạn, trạng thái rủi ro còn lại và bằng chứng. Bằng chứng có thể là kết quả rà soát quyền, cấu hình hệ thống, nhật ký, biên bản diễn tập, báo cáo kiểm tra, phê duyệt ngoại lệ hoặc kế hoạch khắc phục.

Chính sách quy định nguyên tắc và yêu cầu chung; quy trình chỉ rõ cách thực hiện; hồ sơ và bằng chứng cho thấy việc thực hiện có diễn ra. Ba thành phần này giúp lãnh đạo hiểu cơ sở ra quyết định, người vận hành biết trách nhiệm và kiểm toán có thể kiểm tra tính nhất quán giữa yêu cầu với thực tế.

## 8. Những cách hiểu dễ nhầm

- **“Có lỗ hổng nghĩa là đã có sự cố.”** Lỗ hổng là một điều kiện có thể bị khai thác. Cần phân tích kịch bản, khả năng xảy ra và hậu quả để hiểu rủi ro.
- **“Mua công cụ bảo mật là đã xử lý rủi ro.”** Công cụ chỉ tạo giá trị khi được lựa chọn đúng, cấu hình phù hợp, vận hành liên tục và có bằng chứng hiệu quả.
- **“Đã có kiểm soát thì rủi ro bằng không.”** Kiểm soát có giới hạn, có thể bị lỗi, bị vượt qua hoặc không bao phủ mọi kịch bản. Luôn cần xem xét rủi ro còn lại.
- **“Rủi ro thấp thì không cần người chịu trách nhiệm.”** Rủi ro thấp vẫn cần chủ sở hữu và điều kiện xem xét lại, đặc biệt khi bối cảnh thay đổi.
- **“Chuyển rủi ro cho nhà cung cấp nghĩa là hết trách nhiệm.”** Hợp đồng có thể phân bổ nghĩa vụ và tổn thất, nhưng tổ chức vẫn cần quản lý phụ thuộc, quyền kiểm tra, sự cố và tác động đến khách hàng của mình.
- **“Mọi rủi ro đều phải được giảm thiểu bằng công nghệ.”** Có trường hợp cần dừng hoạt động, thay đổi quy trình, điều chỉnh hợp đồng hoặc chấp nhận rủi ro có điều kiện.

## 9. Cách áp dụng khi xem xét một biện pháp bảo vệ

Khi đề xuất hoặc đánh giá một biện pháp security, hãy lần lượt trả lời các câu hỏi:

1. Biện pháp này bảo vệ tài sản và mục tiêu nào?
2. Kịch bản rủi ro cụ thể nào khiến biện pháp trở nên cần thiết?
3. Biện pháp làm giảm khả năng xảy ra, giảm tác động, tăng khả năng phát hiện hay hỗ trợ phục hồi?
4. Ai chịu trách nhiệm triển khai và vận hành; bằng chứng nào chứng minh biện pháp đang hoạt động?
5. Sau khi áp dụng, rủi ro còn lại là gì và ai có thẩm quyền quyết định về mức rủi ro đó?
6. Khi nào cần đánh giá lại, chẳng hạn sau thay đổi hệ thống, sự cố hoặc thay đổi yêu cầu?

Nếu không trả lời được những câu hỏi này, tổ chức chưa có đủ cơ sở để biết biện pháp đang giải quyết rủi ro nào hoặc liệu nguồn lực có được sử dụng đúng ưu tiên hay không.

Risk và security vì vậy tạo thành một vòng liên kết liên tục. Rủi ro cung cấp căn cứ để xác định yêu cầu bảo vệ và lựa chọn biện pháp; biện pháp an toàn thông tin làm thay đổi mức rủi ro; việc giám sát và đánh giá rủi ro còn lại cung cấp thông tin cho quyết định tiếp theo. Khi gắn vòng liên kết đó với chính sách, vai trò rõ ràng và bằng chứng đáng tin cậy, tổ chức có thể quản trị an toàn thông tin theo mục tiêu và mức chấp nhận rủi ro của mình.
