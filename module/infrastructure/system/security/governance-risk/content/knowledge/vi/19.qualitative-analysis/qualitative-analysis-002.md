# Thang điểm likelihood: đánh giá khả năng xảy ra của rủi ro

Trong quản trị rủi ro an toàn thông tin, một kịch bản rủi ro cần được xem xét trên ít nhất hai khía cạnh: khả năng xảy ra và mức độ tác động nếu xảy ra. **Likelihood** là mức độ có khả năng một sự kiện trong kịch bản xảy ra trong một khoảng thời gian và phạm vi xác định. Thang điểm likelihood giúp các nhóm mô tả mức khả năng đó bằng những mức chung, để có thể so sánh, trao đổi và ưu tiên đánh giá các rủi ro.

Thang điểm chỉ hữu ích khi mọi người hiểu các mức theo cùng một cách. Nếu một người hiểu “có thể” là sự kiện có thể xảy ra trong vài năm, còn người khác hiểu là có thể xảy ra trong tháng tới, cùng một điểm số sẽ mang những ý nghĩa khác nhau. Vì vậy, khi xây dựng hoặc sử dụng thang điểm, tổ chức cần thống nhất kỳ đánh giá, định nghĩa sự kiện, căn cứ bằng chứng và cách tính đến các biện pháp kiểm soát.

## 1. Likelihood là gì?

Likelihood mô tả khả năng kịch bản rủi ro xảy ra trong điều kiện đang xét. Nó có thể được biểu diễn bằng xác suất, tần suất hoặc mức định tính. Trong thang điểm định tính, người đánh giá chọn một mức như hiếm, ít khả năng, có thể, nhiều khả năng hoặc gần như chắc chắn, dựa trên thông tin và giả định đã ghi nhận.

Likelihood cần gắn với một **sự kiện cụ thể**. Ví dụ, “bị tấn công mạng” quá rộng để đánh giá. “Trong 12 tháng tới, tài khoản quản trị của hệ thống xử lý đơn hàng bị chiếm đoạt và được dùng để truy cập trái phép” xác định được sự kiện, đối tượng và kỳ đánh giá. Với mô tả cụ thể này, nhóm có thể xem xét cách tài khoản được bảo vệ, khả năng tiếp cận, dấu hiệu tấn công, lịch sử sự cố và hiệu lực của các kiểm soát.

Likelihood không thể hiện hậu quả nghiêm trọng đến đâu. Một sự kiện có thể rất dễ xảy ra nhưng gây tác động nhỏ; một sự kiện khác có thể hiếm gặp nhưng gây hậu quả rất lớn. Mức độ tác động (impact) cần được đánh giá riêng rồi kết hợp theo phương pháp quản trị rủi ro của tổ chức.

## 2. Xác định sự kiện và kỳ đánh giá trước khi chấm điểm

Trước khi chọn mức likelihood, người đánh giá cần làm rõ ba yếu tố:

- **Sự kiện nào được xem là đã xảy ra?** Nêu hành động hoặc trạng thái quan sát được, chẳng hạn tài khoản bị truy cập trái phép, dữ liệu bị gửi nhầm ra ngoài hoặc dịch vụ không đáp ứng yêu cầu sẵn sàng.
- **Phạm vi nào được xem xét?** Xác định hệ thống, quy trình, nhóm người dùng, dữ liệu, nhà cung cấp hoặc địa điểm có liên quan.
- **Kỳ đánh giá là bao lâu?** Chẳng hạn 12 tháng tiếp theo, một chu kỳ triển khai hoặc thời gian của một hợp đồng.

Kỳ đánh giá ảnh hưởng trực tiếp đến likelihood. Một sự kiện có thể có khả năng xảy ra trong 3 năm cao hơn nhiều so với khả năng xảy ra trong 30 ngày. Vì vậy, không nên so sánh hai điểm likelihood nếu chúng dùng các kỳ đánh giá khác nhau mà chưa quy đổi hoặc giải thích.

Với rủi ro liên quan đến hoạt động lặp lại, cần xác định đơn vị sự kiện. Ví dụ, “mỗi lần gửi bảng dữ liệu cho đối tác có nguy cơ gửi nhầm” là cách diễn đạt theo từng lần giao dịch; “ít nhất một lần gửi nhầm trong 12 tháng” là cách diễn đạt theo kỳ năm. Hai cách này có thể dẫn đến ước lượng khác nhau. Nên chọn cách diễn đạt phù hợp với mục tiêu quản trị và dùng nhất quán.

## 3. Thang likelihood định tính 5 mức

Một thang 5 mức thường đủ đơn giản để dùng trong nhiều nhóm, đồng thời vẫn phân biệt được các mức khả năng. Bảng dưới đây là **mẫu minh họa** cho sự kiện có khả năng xảy ra ít nhất một lần trong 12 tháng tới. Tổ chức cần điều chỉnh mô tả và ngưỡng theo loại rủi ro, dữ liệu và bối cảnh hoạt động của mình.

| Điểm | Mức likelihood | Xác suất minh họa trong 12 tháng | Diễn giải |
|---:|---|---:|---|
| 1 | Hiếm (Rare) | Dưới 5% | Chỉ xảy ra trong điều kiện đặc biệt; chưa có dấu hiệu trực tiếp và cần nhiều điều kiện cùng xuất hiện. |
| 2 | Ít khả năng (Unlikely) | Từ 5% đến dưới 20% | Có thể xảy ra nhưng không được kỳ vọng trong điều kiện thông thường; có một số điều kiện thuận lợi nhưng còn rào cản đáng kể. |
| 3 | Có thể (Possible) | Từ 20% đến 50% | Có con đường xảy ra hợp lý; đã có tình huống tương tự hoặc các điều kiện cần thiết hiện diện. |
| 4 | Nhiều khả năng (Likely) | Trên 50% đến 80% | Điều kiện xảy ra khá thuận lợi; có dấu hiệu lặp lại, hoạt động đe dọa đáng kể hoặc kiểm soát còn thiếu hiệu quả. |
| 5 | Gần như chắc chắn (Almost certain) | Trên 80% | Sự kiện đang diễn ra, lặp lại thường xuyên hoặc có khả năng rất cao xảy ra ít nhất một lần trong kỳ đánh giá. |

Các dải phần trăm trên là mốc tham khảo để giúp người chấm hiểu ý nghĩa tương đối của từng mức. Chúng không phải ngưỡng chuẩn bắt buộc cho mọi tổ chức. Nếu tổ chức không có dữ liệu đủ tin cậy để ước lượng xác suất, hãy dùng phần diễn giải và bằng chứng định tính; không nên tạo ra phần trăm chính xác giả tạo chỉ để điền vào bảng.

### Cách hiểu các mức trong thực tế

**Mức 1 – Hiếm:** kịch bản cần một tổ hợp điều kiện bất thường, đường tiếp cận khó hình thành và chưa có tín hiệu cho thấy sự kiện đang tiến gần. Ví dụ, một hệ thống biệt lập, không kết nối mạng, có kiểm soát truy cập vật lý và quy trình sao lưu được kiểm thử có thể ít có khả năng bị truy cập trái phép từ Internet. Tuy nhiên, nếu hệ thống có đường trao đổi dữ liệu thủ công, vẫn cần xem xét rủi ro từ con đường đó.

**Mức 2 – Ít khả năng:** kịch bản có thể xảy ra nhưng cần một số điều kiện đồng thời hoặc có rào cản đáng kể. Ví dụ, một tài khoản quản trị được bảo vệ bằng xác thực đa yếu tố, giám sát đăng nhập và quy trình phê duyệt truy cập; vẫn có khả năng bị chiếm đoạt nhưng hiện chưa có dấu hiệu tấn công trực tiếp và các kiểm soát đang vận hành tốt.

**Mức 3 – Có thể:** kịch bản có con đường xảy ra hợp lý và các điều kiện cần thiết đã xuất hiện. Ví dụ, nhân viên thường xuyên nhận tệp từ bên ngoài, bộ lọc thư có thể bỏ sót một số tệp độc hại và đã có cảnh báo về chiến dịch giả mạo nhắm vào ngành. Nhóm cần xem xét mức độ phơi lộ, hiệu lực kiểm soát và dấu hiệu tấn công trước khi chốt điểm.

**Mức 4 – Nhiều khả năng:** sự kiện được hỗ trợ bởi nhiều dấu hiệu hoặc điều kiện thuận lợi. Ví dụ, dịch vụ quản trị công khai trên Internet, đang sử dụng thành phần có lỗ hổng bị khai thác rộng rãi, trong khi bản vá chưa được triển khai và cảnh báo đã ghi nhận nhiều lần dò quét có liên quan.

**Mức 5 – Gần như chắc chắn:** sự kiện đã xuất hiện, đang diễn ra hoặc có xác suất rất cao xảy ra trong kỳ đánh giá. Ví dụ, tài khoản dịch vụ đã có dấu hiệu bị sử dụng trái phép lặp lại và quyền truy cập bất thường vẫn còn hiệu lực. Khi có dấu hiệu sự cố đang diễn ra, tổ chức cần kích hoạt quy trình ứng phó phù hợp; việc chấm điểm không thay thế hoạt động xử lý sự cố.

## 4. Những căn cứ cần xem xét khi ước lượng likelihood

Không nên chọn điểm chỉ dựa trên cảm nhận hoặc một chỉ số kỹ thuật đơn lẻ. Người đánh giá cần xem xét nhiều yếu tố liên quan đến đường xảy ra của kịch bản.

### Mối đe dọa và hoạt động quan sát được

Xem xét tác nhân có động cơ, năng lực và cơ hội thực hiện hành động hay không. Các dấu hiệu có thể gồm chiến dịch tấn công nhắm vào ngành, cảnh báo từ nhà cung cấp, hoạt động dò quét, nỗ lực đăng nhập bất thường, lừa đảo qua email hoặc sự cố tại các tổ chức có môi trường tương tự.

Không phải mọi cảnh báo đều có cùng giá trị. Một chiến dịch tấn công đang nhắm vào một công nghệ phổ biến có thể làm tăng likelihood của kịch bản liên quan, nhưng cần xác minh hệ thống của tổ chức có sử dụng công nghệ đó, có phơi lộ và có điều kiện khai thác hay không.

### Điểm yếu và mức độ phơi lộ

Xem xét khả năng tác nhân tiếp cận tài sản và khai thác điều kiện hiện hữu. Những yếu tố thường gặp gồm dịch vụ mở ra Internet, quyền truy cập quá rộng, cấu hình sai, thành phần chưa vá, thiếu phân tách mạng, tài khoản dùng chung, quy trình xác minh yếu hoặc dữ liệu được chia sẻ qua kênh không được kiểm soát.

Điểm yếu nghiêm trọng không tự động đồng nghĩa likelihood cao. Cần xác định điểm yếu có liên quan đến kịch bản, có thể bị tiếp cận và có con đường khai thác thực tế hay không.

### Lịch sử sự cố và tần suất hoạt động

Lịch sử sự cố của chính tổ chức có thể cung cấp căn cứ quan trọng. Cần xem số lần xảy ra, khoảng thời gian quan sát, mức độ đầy đủ của việc ghi nhận và thay đổi trong môi trường. Nếu không ghi nhận sự cố, điều đó chưa chắc chứng minh rằng sự kiện không xảy ra; có thể hệ thống giám sát không phát hiện hoặc quy trình báo cáo chưa đầy đủ.

Khi dùng dữ liệu của tổ chức khác hoặc dữ liệu ngành, hãy kiểm tra mức độ tương đồng về quy mô, công nghệ, cách vận hành và mức phơi lộ. Dữ liệu bên ngoài là căn cứ tham khảo, không tự động đại diện cho xác suất tại tổ chức.

### Hiệu lực kiểm soát hiện có

Kiểm soát có thể làm giảm khả năng kịch bản xảy ra. Ví dụ, xác thực đa yếu tố, phân quyền tối thiểu, quản lý bản vá, lọc thư, phân đoạn mạng, kiểm soát thay đổi và giám sát đăng nhập có thể làm giảm một hoặc nhiều con đường dẫn đến sự kiện.

Chỉ ghi nhận tác dụng giảm likelihood khi có bằng chứng về phạm vi và hiệu lực vận hành. Chính sách đã ban hành, công cụ đã mua hoặc cấu hình được thiết kế không đủ để chứng minh kiểm soát đang hoạt động. Cần xem xét kết quả kiểm thử, tỷ lệ bao phủ, nhật ký vận hành, ngoại lệ và các phát hiện gần đây.

### Thay đổi trong kỳ đánh giá

Likelihood có thể thay đổi khi tổ chức triển khai hệ thống mới, mở dịch vụ ra Internet, thay đổi nhà cung cấp, tăng số lượng người dùng, chuyển dữ liệu lên đám mây hoặc thay đổi quy trình. Các thay đổi dự kiến trong kỳ đánh giá cũng cần được xem xét, vì một điểm số dựa hoàn toàn trên trạng thái hiện tại có thể nhanh chóng trở nên lỗi thời.

## 5. Phân biệt xác suất, tần suất và mức định tính

Ba cách diễn đạt này liên quan nhưng không đồng nhất:

| Cách biểu diễn | Ý nghĩa | Ví dụ |
|---|---|---|
| Xác suất (probability) | Khả năng sự kiện xảy ra ít nhất một lần trong kỳ xác định | Ước lượng 20% khả năng xảy ra ít nhất một lần trong 12 tháng. |
| Tần suất (frequency/rate) | Số lần sự kiện dự kiến xảy ra trong một đơn vị thời gian hoặc số cơ hội | Trung bình 3 lần đăng nhập bất thường mỗi tháng. |
| Mức định tính | Nhãn tổng hợp dựa trên mô tả, dữ kiện và đánh giá chuyên môn | Mức 3 – Có thể. |

Không nên chuyển đổi giữa các cách biểu diễn nếu chưa xác định rõ sự kiện, đơn vị quan sát và giả định. Ví dụ, “có 10 lần dò quét trong tháng” không có nghĩa là có 10 sự cố xâm nhập thành công. Dò quét là hoạt động quan sát được; sự kiện rủi ro cần đánh giá có thể là truy cập trái phép hoặc xâm phạm dữ liệu.

Với sự kiện lặp lại, số lần xảy ra trong quá khứ có thể giúp ước lượng tần suất trong tương lai nếu điều kiện tương đối ổn định. Tuy nhiên, thay đổi về số người dùng, số giao dịch, mức phơi lộ hoặc biện pháp kiểm soát có thể làm cho tỷ lệ lịch sử không còn phù hợp. Nên ghi rõ mẫu số, chẳng hạn số lần gửi dữ liệu, số tài khoản, số ngày hoạt động hoặc số giao dịch, thay vì chỉ ghi số sự cố thô.

## 6. Quy trình chấm điểm likelihood

Một quy trình nhất quán giúp người đánh giá giải thích được vì sao chọn một mức và người khác có thể rà soát lại.

1. **Chuẩn hóa kịch bản:** mô tả nguyên nhân, sự kiện, tài sản hoặc quy trình bị ảnh hưởng và hậu quả có thể xảy ra.
2. **Chốt kỳ và phạm vi:** ghi rõ kỳ đánh giá, hệ thống, đơn vị và điều kiện vận hành được xem xét.
3. **Thu thập bằng chứng:** xem lịch sử sự cố, cảnh báo, kết quả kiểm thử, cấu hình, mức phơi lộ, thông tin mối đe dọa và thay đổi dự kiến.
4. **Xem xét kiểm soát:** xác định kiểm soát nào tác động đến con đường xảy ra sự kiện và có bằng chứng cho thấy kiểm soát vận hành hiệu quả hay không.
5. **So sánh với mô tả thang:** chọn mức phù hợp nhất với các tiêu chí đã thống nhất, không chọn điểm theo cảm giác về mức nghiêm trọng của hậu quả.
6. **Ghi lý do và độ tin cậy:** nêu bằng chứng, giả định, ý kiến khác biệt và mức độ chắc chắn của ước lượng.
7. **Rà soát và phê duyệt:** nhờ chủ quy trình, chuyên gia liên quan hoặc người có thẩm quyền kiểm tra các trường hợp quan trọng hoặc còn bất đồng.

Nếu bằng chứng nằm giữa hai mức, người đánh giá nên so sánh từng mô tả và giải thích vì sao chọn mức cao hơn hoặc thấp hơn. Có thể ghi một khoảng như “mức 2–3, tạm dùng mức 3 để thận trọng” nếu chính sách cho phép, nhưng cần nêu người quyết định và kế hoạch thu thập thông tin để thu hẹp khoảng ước lượng.

## 7. Ví dụ chấm điểm likelihood

### Ví dụ A: tài khoản quản trị có nguy cơ bị chiếm đoạt

Một hệ thống quản lý đơn hàng cho phép quản trị viên truy cập từ xa. Nhóm đánh giá xác định sự kiện là: “Trong 12 tháng tới, tài khoản quản trị bị chiếm đoạt và được dùng để truy cập trái phép vào hệ thống.”

Nhóm thu thập được các thông tin:

- Tài khoản quản trị có thể đăng nhập từ Internet.
- Xác thực đa yếu tố đã được bật cho toàn bộ tài khoản quản trị.
- Nhật ký đăng nhập được tập trung và có cảnh báo đăng nhập bất thường.
- Một số nhân viên đã nhận email giả mạo, nhưng chưa ghi nhận tài khoản quản trị bị chiếm đoạt.
- Kiểm tra gần đây cho thấy có một tài khoản quản trị cũ chưa được xác nhận chủ sở hữu.

Nhóm có thể xem xét mức 2 hoặc 3. Xác thực đa yếu tố và giám sát làm giảm một số con đường chiếm đoạt; tài khoản cũ chưa rõ chủ sở hữu và hoạt động giả mạo làm tăng mối quan ngại. Nếu tài khoản cũ vẫn có quyền truy cập và không được bảo vệ đầy đủ, mức 3 có thể phù hợp hơn. Nếu nhóm xác minh tài khoản đã bị vô hiệu hóa và các kiểm soát bao phủ đầy đủ, mức 2 có thể hợp lý. Điểm cuối cùng cần đi kèm bằng chứng xác minh.

Ví dụ này cho thấy một chi tiết kỹ thuật có thể làm thay đổi điểm likelihood. Không nên chấm điểm trước khi xác minh trạng thái tài khoản cũ.

### Ví dụ B: dịch vụ email của nhà cung cấp bị gián đoạn

Một quy trình chăm sóc khách hàng phụ thuộc vào dịch vụ email bên ngoài để gửi xác nhận. Sự kiện cần đánh giá là: “Trong 12 tháng tới, dịch vụ email của nhà cung cấp ngừng hoạt động đủ lâu để làm chậm việc gửi thông báo khách hàng.”

Nhóm có dữ liệu cho thấy nhà cung cấp đã có hai đợt gián đoạn ngắn trong 18 tháng qua. Hợp đồng có cam kết mức dịch vụ, nhưng doanh nghiệp chưa có kênh gửi thay thế tự động. Nhóm cần xác định hai đợt trước có cùng phạm vi dịch vụ, thời lượng và nguyên nhân hay không, đồng thời kiểm tra các thay đổi trong kiến trúc và điều khoản dịch vụ.

Nếu dữ liệu xác nhận các đợt gián đoạn tương tự có thể tái diễn và không có kênh dự phòng, mức 3 – Có thể có thể phù hợp. Nếu nhà cung cấp đang gặp sự cố diện rộng hoặc đã thông báo thay đổi làm tăng khả năng gián đoạn trong kỳ tới, nhóm có thể cân nhắc mức cao hơn. Cam kết dịch vụ trong hợp đồng không tự động làm giảm likelihood của sự cố; nó chủ yếu quy định trách nhiệm và cách khắc phục khi dịch vụ không đạt cam kết.

## 8. Phân biệt likelihood trước và sau kiểm soát

Trong quản trị rủi ro, có thể cần ghi nhận likelihood ở các trạng thái khác nhau:

| Trạng thái | Cách hiểu |
|---|---|
| Inherent likelihood | Khả năng xảy ra khi chưa tính đến các kiểm soát được thiết kế để xử lý kịch bản. |
| Current likelihood | Khả năng xảy ra sau khi xem xét các kiểm soát hiện có và hiệu lực thực tế của chúng. |
| Target likelihood | Mức khả năng dự kiến sau khi hoàn thành các biện pháp xử lý đã được lên kế hoạch. |

Inherent likelihood giúp hiểu rủi ro nền của kịch bản. Current likelihood phản ánh trạng thái đang vận hành và là căn cứ để quyết định có cần xử lý thêm hay không. Target likelihood là mục tiêu, không phải kết quả đã đạt. Chỉ cập nhật current likelihood sau khi biện pháp đã được triển khai và có bằng chứng kiểm chứng.

Ví dụ, tổ chức có thể ước lượng inherent likelihood của việc tài khoản bị chiếm đoạt ở mức 4 vì tài khoản có thể truy cập từ Internet và mật khẩu yếu. Sau khi triển khai xác thực đa yếu tố, thu hồi tài khoản không sử dụng và kiểm tra nhật ký, current likelihood có thể giảm xuống mức 2 nếu kiểm soát bao phủ đầy đủ và hoạt động hiệu quả. Nếu các biện pháp mới chỉ được lên kế hoạch, mức 2 chỉ là target likelihood.

Không phải kiểm soát nào cũng giảm likelihood. Một biện pháp sao lưu và khôi phục thường giảm hậu quả của sự cố mất dữ liệu, trong khi khả năng sự cố xóa dữ liệu vẫn có thể không đổi. Khi chấm likelihood, hãy chỉ tính đến kiểm soát tác động thực sự đến khả năng xảy ra sự kiện.

## 9. Độ tin cậy của ước lượng và xử lý thiếu dữ liệu

Điểm likelihood là một ước lượng trong điều kiện có bất định. Hai kịch bản cùng điểm 3 có thể có mức độ tin cậy khác nhau: một kịch bản được hỗ trợ bởi dữ liệu sự cố nhiều năm; kịch bản kia dựa trên phỏng vấn và một số giả định. Vì vậy, nên ghi độ tin cậy riêng với điểm likelihood.

Có thể dùng ba mức tin cậy minh họa:

| Mức tin cậy | Mô tả |
|---|---|
| Cao | Có dữ liệu phù hợp, bằng chứng cập nhật, phạm vi rõ và kiểm soát đã được kiểm chứng. |
| Trung bình | Có một số dữ liệu hoặc bằng chứng liên quan nhưng còn giả định hay khoảng trống cần xác minh. |
| Thấp | Dữ liệu ít, không cập nhật, khó xác định phạm vi hoặc phụ thuộc chủ yếu vào ý kiến chuyên gia. |

Thiếu dữ liệu không đồng nghĩa likelihood thấp. Không có sự cố được ghi nhận có thể do giám sát thiếu, báo cáo không đầy đủ hoặc sự kiện chưa từng xảy ra trong mẫu quan sát ngắn. Trong trường hợp này, cần ghi “chưa đủ dữ liệu” và nêu kế hoạch xác minh, thay vì tự động chọn mức 1.

Nếu có bất đồng giữa chuyên gia, hãy ghi nhận quan điểm, căn cứ và giả định của từng bên. Người có thẩm quyền có thể chọn một mức tạm thời theo chính sách, nhưng cần xác định thời hạn xem xét lại và dữ liệu cần thu thập. Với kịch bản có hậu quả rất nghiêm trọng, mức tin cậy thấp có thể là lý do để yêu cầu phân tích sâu hơn hoặc áp dụng nguyên tắc thận trọng đã được tổ chức phê duyệt.

## 10. Hiệu chỉnh thang điểm giữa các nhóm

Một thang điểm chỉ tạo ra kết quả nhất quán khi các nhóm diễn giải tương tự. Tổ chức nên hiệu chỉnh thang trước khi áp dụng rộng rãi và rà soát định kỳ.

### Xây dựng mô tả có thể quan sát

Tránh định nghĩa mức chỉ bằng từ “thấp”, “trung bình”, “cao”. Mỗi mức nên có mô tả về điều kiện, bằng chứng và kỳ đánh giá. Nếu dùng phần trăm, cần nói rõ đó là xác suất xảy ra ít nhất một lần trong kỳ nào và có áp dụng cho mọi loại kịch bản hay không.

### Dùng tình huống chuẩn để đối chiếu

Chọn một số kịch bản quen thuộc trong tổ chức và yêu cầu các nhóm chấm độc lập. Sau đó so sánh lý do, làm rõ vì sao có nhóm chọn mức 2 và nhóm khác chọn mức 4. Mục tiêu là tìm khác biệt trong cách hiểu sự kiện, kỳ đánh giá, dữ liệu và kiểm soát; không phải buộc mọi người chọn cùng điểm bằng mệnh lệnh.

### Hướng dẫn người đánh giá

Hướng dẫn cần giải thích cách viết kịch bản, nguồn bằng chứng, cách xem xét kiểm soát và cách ghi độ tin cậy. Người đánh giá mới nên được xem ví dụ đã hiệu chỉnh và có cơ hội trao đổi với người có kinh nghiệm trước khi tự chấm các rủi ro quan trọng.

### Theo dõi độ nhất quán

Trong các kỳ đánh giá, có thể rà soát những kịch bản tương tự nhưng được chấm khác nhau giữa đơn vị, hoặc cùng một kịch bản thay đổi điểm mà không có bằng chứng mới. Những khác biệt này có thể chỉ ra thang điểm chưa rõ, dữ liệu không đồng nhất hoặc bối cảnh thực sự đã thay đổi.

## 11. Từ điểm likelihood đến mức rủi ro

Likelihood là một thành phần của đánh giá rủi ro. Sau khi chấm likelihood, tổ chức đánh giá impact theo tiêu chí riêng rồi kết hợp hai thành phần theo phương pháp đã phê duyệt. Một ma trận đơn giản có thể dùng điểm likelihood từ 1 đến 5 trên một trục và impact từ 1 đến 5 trên trục còn lại.

Ví dụ, nếu likelihood = 3 và impact = 4, điểm tổng theo phương pháp nhân là:

\[
\text{Risk score} = 3 \times 4 = 12
\]

Điểm 12 chỉ có ý nghĩa trong ma trận và ngưỡng phân loại mà tổ chức đã thống nhất. Các mức định tính là thang thứ bậc; khoảng cách giữa mức 1 và 2 không nhất thiết bằng khoảng cách giữa mức 4 và 5. Do đó, phép nhân điểm là quy ước hỗ trợ sắp xếp, không phải phép tính xác suất hay giá trị tổn thất chính xác.

Không để mức impact ảnh hưởng ngược đến việc chấm likelihood. Một sự kiện có thể gây hậu quả nghiêm trọng không vì thế mà trở nên dễ xảy ra hơn. Tuy nhiên, tổ chức có thể đặt quy tắc xem xét đặc biệt cho các kịch bản có impact rất cao, ngay cả khi likelihood thấp hoặc độ tin cậy của ước lượng còn hạn chế.

## 12. Ghi nhận likelihood trong risk register

Một bản ghi tốt cần cho phép người khác hiểu điểm số được chọn như thế nào và khi nào cần xem xét lại. Có thể sử dụng các trường sau:

| Trường | Nội dung cần ghi |
|---|---|
| Mô tả sự kiện | Sự kiện cụ thể được đánh giá, gắn với tài sản hoặc quy trình. |
| Kỳ đánh giá | Ví dụ: 12 tháng kể từ ngày đánh giá. |
| Điểm likelihood | Mức 1–5 theo thang đã được tổ chức phê duyệt. |
| Diễn giải | Tên mức và lý do chọn mức đó. |
| Bằng chứng | Sự cố, cảnh báo, kết quả kiểm thử, dữ liệu vận hành hoặc nguồn đáng tin cậy. |
| Kiểm soát liên quan | Kiểm soát tác động đến khả năng xảy ra và trạng thái hiệu lực đã xác minh. |
| Trạng thái likelihood | Inherent, current hoặc target. |
| Độ tin cậy | Cao, trung bình hoặc thấp, kèm giải thích. |
| Người đánh giá và ngày đánh giá | Người chịu trách nhiệm và thời điểm ước lượng. |
| Điều kiện xem xét lại | Sự kiện, thay đổi hoặc ngưỡng KRI có thể làm thay đổi điểm. |

Ví dụ một bản ghi rút gọn:

| Trường | Giá trị minh họa |
|---|---|
| Sự kiện | Tài khoản quản trị bị chiếm đoạt và dùng để truy cập trái phép hệ thống đơn hàng. |
| Kỳ đánh giá | 12 tháng tới. |
| Current likelihood | 3 – Có thể. |
| Căn cứ | Tài khoản quản trị truy cập từ Internet; MFA đã bật nhưng còn một tài khoản cũ cần xác minh; có cảnh báo giả mạo nhắm đến nhân viên. |
| Độ tin cậy | Trung bình; cần xác nhận trạng thái tài khoản cũ và phạm vi bao phủ MFA. |
| Xem xét lại | Sau khi xác minh tài khoản cũ hoặc khi có cảnh báo xâm nhập liên quan. |

## 13. Khi nào cần chấm lại likelihood?

Likelihood không phải giá trị cố định. Cần đánh giá lại theo chu kỳ và khi có thay đổi làm biến đổi khả năng xảy ra, chẳng hạn:

- Xuất hiện chiến dịch tấn công mới hoặc bằng chứng khai thác đang diễn ra.
- Hệ thống thay đổi mức phơi lộ, kiến trúc, cấu hình hoặc cách xác thực.
- Tài khoản mới được cấp, quyền truy cập thay đổi hoặc tài khoản cũ không còn được sử dụng.
- Kiểm soát bị vô hiệu hóa, phát hiện không hoạt động hoặc kết quả kiểm thử không đạt.
- Sự cố hoặc tình huống suýt xảy ra cung cấp bằng chứng mới.
- Nhà cung cấp thay đổi dịch vụ, xuất hiện sự cố lặp lại hoặc điều khoản vận hành thay đổi.
- Có dữ liệu mới làm thay đổi giả định hoặc độ tin cậy của ước lượng.

Chỉ số rủi ro chính (KRI) có thể hỗ trợ phát hiện thay đổi. Ví dụ, số lần đăng nhập thất bại bất thường, tỷ lệ tài khoản đặc quyền được bảo vệ bằng MFA, số lỗ hổng nghiêm trọng quá hạn hoặc tỷ lệ dịch vụ Internet chưa hoàn tất rà soát cấu hình. KRI cần có ngưỡng cảnh báo, người theo dõi và hành động khi vượt ngưỡng. Một chỉ số riêng lẻ không tự động xác định điểm likelihood; nó là tín hiệu để kiểm tra lại kịch bản và bằng chứng.

## 14. Những lỗi thường gặp khi dùng thang likelihood

**Không ghi kỳ đánh giá.** Điểm số không thể so sánh nếu một nhóm đánh giá trong 30 ngày còn nhóm khác đánh giá trong 12 tháng. Luôn ghi kỳ và phạm vi ngay trong hồ sơ.

**Đánh giá mối đe dọa thay cho sự kiện rủi ro.** Số lượng email lừa đảo hoặc lượt dò quét không đồng nghĩa với xác suất tài khoản bị chiếm đoạt. Cần xác định sự kiện cuối cùng mà tổ chức muốn đánh giá.

**Dùng mức độ nghiêm trọng để chọn likelihood.** Hậu quả lớn thuộc về impact. Chọn likelihood dựa trên con đường xảy ra, điều kiện, bằng chứng và kiểm soát.

**Coi không có dữ liệu là không có khả năng.** Thiếu dữ liệu là một giới hạn của ước lượng. Hãy ghi độ tin cậy thấp hoặc chưa đủ dữ liệu và xác định cách bổ sung bằng chứng.

**Tính đến kiểm soát chưa được triển khai.** Kế hoạch tương lai chỉ hỗ trợ target likelihood. Current likelihood phải phản ánh kiểm soát đang vận hành và đã được xác minh.

**Dùng thang điểm khác nhau giữa các đơn vị.** Nếu tiêu chí không thống nhất, điểm số không hỗ trợ so sánh. Cần có hướng dẫn chung và hiệu chỉnh bằng tình huống mẫu.

**Tin vào một con số quá chính xác.** Phần trăm chỉ hữu ích khi có dữ liệu và giả định phù hợp. Không nên gán xác suất chi tiết khi căn cứ chỉ là nhận định sơ bộ.

**Không cập nhật khi bối cảnh thay đổi.** Điểm likelihood cũ có thể không còn phù hợp sau thay đổi hệ thống, nhà cung cấp, mối đe dọa hoặc kiểm soát.

## 15. Checklist trước khi hoàn tất đánh giá likelihood

- [ ] Sự kiện được đánh giá đã được mô tả rõ ràng.
- [ ] Tài sản, quy trình và phạm vi liên quan đã được xác định.
- [ ] Kỳ đánh giá và đơn vị sự kiện đã được thống nhất.
- [ ] Người đánh giá đã xem xét mối đe dọa, điểm yếu, mức phơi lộ và lịch sử sự cố.
- [ ] Kiểm soát được tính đến có bằng chứng về phạm vi và hiệu lực.
- [ ] Điểm được chọn phù hợp với mô tả của thang đã phê duyệt.
- [ ] Lý do, bằng chứng, giả định và độ tin cậy đã được ghi lại.
- [ ] Bất đồng hoặc khoảng ước lượng được giải thích và giao người xử lý.
- [ ] Trạng thái inherent, current hoặc target được ghi đúng.
- [ ] Điều kiện và thời điểm đánh giá lại đã được xác định.

Thang điểm likelihood giúp tổ chức chuyển nhận định về khả năng xảy ra thành ngôn ngữ chung để quản trị rủi ro. Giá trị của nó phụ thuộc vào chất lượng kịch bản, kỳ đánh giá, bằng chứng và sự nhất quán giữa người chấm. Khi các yếu tố này được ghi nhận rõ, điểm likelihood có thể hỗ trợ phân tích, so sánh và ra quyết định trong chương trình quản trị rủi ro an toàn thông tin.
