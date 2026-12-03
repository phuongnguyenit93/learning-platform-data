# Risk trong an ninh thông tin

Trong an ninh thông tin, tổ chức luôn phải đưa ra quyết định khi chưa thể biết chắc điều gì sẽ xảy ra: dữ liệu có bị lộ hay không, dịch vụ có ngừng hoạt động hay không, một thay đổi hệ thống có tạo ra lỗ hổng hay không. **Risk (rủi ro)** mô tả khả năng sự không chắc chắn đó ảnh hưởng đến mục tiêu của tổ chức. Hiểu đúng rủi ro giúp đội ngũ ưu tiên nguồn lực, chọn biện pháp bảo vệ phù hợp và giải thích vì sao một quyết định an toàn thông tin cần được thực hiện.

Bài học tập trung vào ý nghĩa của rủi ro trong an ninh thông tin, các thành phần tạo nên một tình huống rủi ro và cách diễn đạt rủi ro đủ rõ để có thể đánh giá, giao trách nhiệm và theo dõi.

## 1. Rủi ro là gì?

Theo cách tiếp cận quản trị rủi ro phổ biến trong ISO 31000, rủi ro là **tác động của sự không chắc chắn đối với mục tiêu**. Tác động có thể là tích cực hoặc tiêu cực tùy bối cảnh. Trong quản trị an ninh thông tin, ta thường quan tâm đến khả năng một sự kiện làm suy giảm việc bảo vệ thông tin, hệ thống hoặc hoạt động kinh doanh.

Một rủi ro an ninh thông tin thường mô tả một tình huống có thể xảy ra, cùng khả năng xảy ra và hậu quả nếu tình huống đó xảy ra. Ví dụ:

- Một tài khoản quản trị bị chiếm quyền có thể khiến kẻ tấn công thay đổi cấu hình hệ thống.
- Một bản sao lưu không được kiểm tra có thể không khôi phục được khi hệ thống gặp sự cố.
- Một nhân viên gửi nhầm bảng dữ liệu khách hàng có thể làm lộ thông tin cá nhân và tạo ra nghĩa vụ xử lý theo quy định.

Rủi ro không phải là sự kiện chắc chắn sẽ xảy ra. Nó thể hiện điều **có thể** xảy ra trong một khoảng thời gian và trong một bối cảnh nhất định. Khi sự kiện đã xảy ra, tổ chức đang xử lý một sự cố hoặc vấn đề thực tế; khi sự kiện chưa xảy ra nhưng có khả năng ảnh hưởng đến mục tiêu, tổ chức đang quản lý rủi ro.

Rủi ro luôn gắn với mục tiêu. Cùng một sự kiện có thể có mức độ quan trọng khác nhau đối với các tổ chức hoặc hệ thống khác nhau. Một giờ gián đoạn có thể chỉ gây bất tiện cho trang thông tin nội bộ, nhưng có thể gây thiệt hại lớn đối với hệ thống thanh toán hoặc dịch vụ y tế. Vì vậy, không thể đánh giá rủi ro chỉ bằng tên mối đe dọa hay tên lỗ hổng; cần hiểu tài sản, hoạt động và mục tiêu bị ảnh hưởng.

## 2. Các thành phần của một rủi ro an ninh thông tin

Một tình huống rủi ro có thể được phân tích qua các thành phần sau:

| Thành phần | Ý nghĩa | Câu hỏi cần đặt ra |
|---|---|---|
| Tài sản và mục tiêu | Thông tin, hệ thống, dịch vụ hoặc hoạt động cần bảo vệ; mục tiêu mà tài sản hỗ trợ | Điều gì có giá trị và tổ chức cần duy trì điều gì? |
| Nguồn đe dọa | Tác nhân hoặc hoàn cảnh có khả năng gây ra sự kiện bất lợi | Ai hoặc điều gì có thể gây ra sự kiện? |
| Sự kiện rủi ro | Điều có thể xảy ra và làm ảnh hưởng đến tài sản hoặc mục tiêu | Cụ thể chuyện gì có thể xảy ra? |
| Điểm yếu hoặc điều kiện góp phần | Lỗ hổng kỹ thuật, sai cấu hình, quy trình yếu, thiếu giám sát hoặc điều kiện khác làm sự kiện dễ xảy ra hơn | Vì sao sự kiện có thể xảy ra? |
| Khả năng xảy ra | Mức độ có thể xảy ra trong khoảng thời gian và bối cảnh xác định | Có bằng chứng nào cho thấy khả năng này? |
| Tác động | Hậu quả đối với thông tin, dịch vụ, con người và mục tiêu kinh doanh | Nếu xảy ra, tổ chức sẽ chịu ảnh hưởng gì? |
| Biện pháp kiểm soát | Cách phòng ngừa, phát hiện, ứng phó hoặc khôi phục đang được áp dụng | Điều gì đang làm giảm khả năng hoặc tác động? |
| Chủ sở hữu rủi ro | Người có trách nhiệm theo dõi và đưa ra quyết định xử lý rủi ro trong phạm vi được giao | Ai chịu trách nhiệm bảo đảm rủi ro được quản lý? |

Không phải bản ghi rủi ro nào cũng cần trình bày tất cả thành phần ở mức chi tiết như nhau. Tuy nhiên, nếu thiếu tài sản, sự kiện có thể xảy ra hoặc hậu quả, mô tả thường quá chung để hỗ trợ quyết định.

Có thể dùng cấu trúc sau để viết một phát biểu rủi ro:

> Do [nguyên nhân hoặc điều kiện], [nguồn đe dọa] có thể [sự kiện rủi ro], dẫn đến [hậu quả] đối với [tài sản hoặc mục tiêu].

Ví dụ:

> Do quyền truy cập kho lưu trữ đám mây được cấu hình quá rộng, người không được phép có thể truy cập bản sao dữ liệu khách hàng, dẫn đến lộ thông tin cá nhân, chi phí xử lý sự cố và suy giảm niềm tin của khách hàng.

Cấu trúc này giúp người đọc nhận ra nguyên nhân, sự kiện và hậu quả. Nó cũng giúp nhóm phụ trách xác định biện pháp kiểm soát phù hợp: thu hẹp quyền truy cập xử lý điều kiện cấu hình; giám sát truy cập hỗ trợ phát hiện; quy trình ứng phó giúp hạn chế hậu quả khi sự kiện xảy ra.

## 3. Phân biệt rủi ro, mối đe dọa, lỗ hổng, sự kiện và tác động

Các khái niệm này liên quan chặt chẽ nhưng không thể dùng thay thế cho nhau.

| Khái niệm | Cách hiểu | Ví dụ trong hệ thống lưu trữ dữ liệu |
|---|---|---|
| Tài sản | Thứ có giá trị cần bảo vệ | Cơ sở dữ liệu chứa thông tin khách hàng |
| Mối đe dọa | Tác nhân hoặc hoàn cảnh có khả năng gây hại | Kẻ tấn công tìm cách truy cập trái phép |
| Lỗ hổng/điểm yếu | Điều kiện có thể bị khai thác hoặc làm tăng khả năng xảy ra sự kiện | Quyền truy cập kho dữ liệu được cấp công khai |
| Sự kiện rủi ro | Tình huống có thể xảy ra | Người ngoài tổ chức tải được dữ liệu |
| Tác động | Hậu quả nếu sự kiện xảy ra | Lộ dữ liệu, phát sinh nghĩa vụ thông báo, mất niềm tin |
| Rủi ro | Khả năng và mức độ hậu quả của tình huống đối với mục tiêu | Khả năng dữ liệu khách hàng bị truy cập trái phép và hậu quả tương ứng |

Một mối đe dọa không tự động đồng nghĩa với rủi ro cao. Kẻ tấn công có thể tồn tại, nhưng nếu tài sản không thể truy cập từ bên ngoài, quyền được kiểm soát chặt và hoạt động được giám sát tốt thì khả năng một kịch bản cụ thể thành công có thể thấp hơn. Ngược lại, một lỗi cấu hình tưởng như nhỏ có thể tạo ra rủi ro đáng kể nếu nó mở đường đến tài sản có giá trị cao.

Tương tự, lỗ hổng không phải là rủi ro hoàn chỉnh. Danh sách lỗ hổng cho biết hệ thống có điểm yếu nào; đánh giá rủi ro cần bổ sung bối cảnh khai thác, tài sản bị ảnh hưởng, khả năng xảy ra và hậu quả. Một lỗ hổng có điểm kỹ thuật cao nhưng nằm trên hệ thống thử nghiệm không chứa dữ liệu quan trọng có thể cần ưu tiên khác với một điểm yếu ít nghiêm trọng hơn trên hệ thống thanh toán đang vận hành.

## 4. Rủi ro liên quan đến mục tiêu và thuộc tính an ninh thông tin

An ninh thông tin thường xem xét ba thuộc tính nền tảng:

- **Tính bí mật (Confidentiality):** thông tin chỉ được xem hoặc sử dụng bởi đối tượng được phép. Rủi ro có thể dẫn đến lộ dữ liệu khách hàng, bí mật kinh doanh hoặc thông tin xác thực.
- **Tính toàn vẹn (Integrity):** thông tin và cấu hình không bị sửa đổi trái phép hoặc sai lệch. Rủi ro có thể dẫn đến giao dịch sai, dữ liệu bị thay đổi hoặc kết quả báo cáo không đáng tin cậy.
- **Tính sẵn sàng (Availability):** thông tin và dịch vụ có thể được truy cập khi cần. Rủi ro có thể dẫn đến gián đoạn dịch vụ, mất khả năng xử lý đơn hàng hoặc không truy cập được hồ sơ cần thiết.

Một tình huống có thể ảnh hưởng đến nhiều thuộc tính cùng lúc. Ví dụ, mã độc mã hóa máy chủ tệp có thể làm mất tính sẵn sàng; nếu kẻ tấn công đồng thời đánh cắp dữ liệu trước khi mã hóa, tính bí mật cũng bị ảnh hưởng. Vì vậy, khi đánh giá tác động, cần xem xét từng thuộc tính liên quan thay vì gán một nhãn chung như “rủi ro bảo mật”.

Ngoài ba thuộc tính trên, tổ chức có thể cần đánh giá tính xác thực, khả năng truy vết, trách nhiệm giải trình, quyền riêng tư, an toàn con người và nghĩa vụ pháp lý. Việc lựa chọn tiêu chí phụ thuộc vào lĩnh vực hoạt động và yêu cầu của tổ chức.

Tác động cũng cần được diễn đạt bằng ngôn ngữ kinh doanh. “Máy chủ bị ảnh hưởng” chưa cho biết mức độ quan trọng. “Không thể xử lý giao dịch trong giờ cao điểm, làm chậm giao hàng và vi phạm cam kết dịch vụ” giúp người ra quyết định hiểu hậu quả cụ thể hơn.

## 5. Khả năng xảy ra và mức độ tác động

Đánh giá rủi ro thường xem xét hai yếu tố chính:

- **Khả năng xảy ra (likelihood):** mức độ có thể xảy ra của kịch bản trong một khoảng thời gian và điều kiện xác định.
- **Mức độ tác động (impact):** mức độ hậu quả đối với mục tiêu nếu kịch bản xảy ra.

Một mô hình đơn giản thường được dùng để sàng lọc và xếp hạng là:

**Mức rủi ro ≈ Khả năng xảy ra × Mức độ tác động**

Đây là mô hình hỗ trợ tư duy, không phải công thức đúng cho mọi tổ chức. Các thang đo có thể là định tính, bán định lượng hoặc định lượng; cách kết hợp điểm số cần được quy định nhất quán. Không nên coi phép nhân hai điểm số chủ quan là xác suất hay giá trị thiệt hại chính xác.

### Đánh giá khả năng xảy ra

Khi xem xét khả năng, cần xác định:

1. Khoảng thời gian đánh giá, chẳng hạn trong 12 tháng tới.
2. Điều kiện để sự kiện xảy ra, bao gồm khả năng tiếp cận, mức độ phơi lộ và các bước cần thiết để khai thác.
3. Bằng chứng hiện có, như lịch sử sự cố, kết quả kiểm thử, cảnh báo, thông tin về mối đe dọa và mức độ hiệu quả của kiểm soát.
4. Những thay đổi có thể làm khả năng tăng hoặc giảm, như triển khai hệ thống mới, thay đổi nhà cung cấp hoặc thay đổi quyền truy cập.

“Có thể xảy ra” cần được giải thích bằng bối cảnh. Một hệ thống có giao diện quản trị công khai, mật khẩu yếu và không có xác thực đa yếu tố có thể có khả năng bị chiếm quyền cao hơn hệ thống giới hạn truy cập qua mạng quản trị và áp dụng xác thực mạnh.

### Đánh giá tác động

Tác động có thể được xem xét theo nhiều chiều:

- Tài chính: mất doanh thu, chi phí khôi phục, bồi thường hoặc xử lý pháp lý.
- Hoạt động: thời gian gián đoạn, số quy trình bị dừng và khả năng cung cấp dịch vụ.
- Pháp lý và tuân thủ: nghĩa vụ thông báo, điều tra, lưu giữ bằng chứng hoặc xử lý vi phạm.
- Khách hàng và uy tín: mất niềm tin, khiếu nại, rời bỏ dịch vụ hoặc ảnh hưởng quan hệ đối tác.
- Con người và an toàn: nguy cơ đối với nhân viên, khách hàng hoặc cộng đồng trong các hệ thống có liên quan.

Nên dùng ngưỡng và mô tả cụ thể cho từng mức tác động. Ví dụ, mức “cao” có thể được định nghĩa bằng thời gian gián đoạn vượt ngưỡng đã thống nhất, số lượng hồ sơ bị ảnh hưởng hoặc nghĩa vụ pháp lý phát sinh. Định nghĩa rõ giúp các nhóm đánh giá nhất quán hơn.

### Các cách biểu diễn mức rủi ro

- **Định tính:** dùng các mức như thấp, trung bình, cao, rất cao. Cách này dễ trao đổi khi dữ liệu còn hạn chế, nhưng cần mô tả tiêu chí cho từng mức.
- **Bán định lượng:** gán điểm cho khả năng và tác động rồi kết hợp theo ma trận. Cách này hỗ trợ sắp xếp ưu tiên, nhưng điểm số vẫn phụ thuộc vào giả định và thang đo.
- **Định lượng:** ước tính xác suất, tần suất hoặc tổn thất bằng số liệu và mô hình. Cách này có thể hỗ trợ quyết định tài chính, nhưng đòi hỏi dữ liệu, giả định và năng lực phân tích phù hợp.

Không nên tạo cảm giác chính xác giả tạo. Nếu dữ liệu chưa đủ để ước lượng xác suất hoặc thiệt hại đáng tin cậy, hãy ghi rõ giả định, mức độ tin cậy và phần chưa biết. Một đánh giá minh bạch về bất định có giá trị hơn một con số có vẻ chính xác nhưng không có cơ sở.

## 6. Rủi ro trước kiểm soát, rủi ro hiện tại và rủi ro còn lại

Biện pháp kiểm soát làm thay đổi khả năng xảy ra hoặc mức độ tác động của kịch bản. Khi trao đổi về hiệu quả kiểm soát, cần phân biệt các trạng thái đánh giá:

- **Rủi ro vốn có (inherent risk):** mức rủi ro khi chưa tính đến các biện pháp kiểm soát đang áp dụng. Khái niệm này giúp nhìn thấy mức phơi lộ ban đầu của hoạt động.
- **Rủi ro hiện tại (current risk):** mức rủi ro khi tính đến các biện pháp kiểm soát thực sự đang vận hành tại thời điểm đánh giá.
- **Rủi ro còn lại (residual risk):** phần rủi ro vẫn tồn tại sau khi đã áp dụng biện pháp xử lý được lựa chọn.

Cách dùng thuật ngữ có thể khác nhau giữa các phương pháp. Vì vậy, quy trình nội bộ cần định nghĩa rõ mỗi trạng thái được tính ở thời điểm nào và đã bao gồm kiểm soát nào.

Ví dụ, một ứng dụng quản lý khách hàng có rủi ro vốn có đáng kể vì lưu trữ dữ liệu cá nhân và được truy cập qua Internet. Tổ chức triển khai xác thực đa yếu tố, phân quyền theo vai trò, mã hóa và giám sát truy cập. Những kiểm soát này có thể làm giảm rủi ro hiện tại. Tuy nhiên, tài khoản hợp lệ vẫn có thể bị lạm dụng hoặc lỗi phân quyền vẫn có thể xảy ra; phần rủi ro sau kiểm soát là rủi ro còn lại cần được chấp nhận, xử lý thêm hoặc theo dõi.

Không nên mặc định rằng có kiểm soát nghĩa là rủi ro đã được loại bỏ. Kiểm soát có thể thiết kế chưa phù hợp, triển khai thiếu, không được vận hành đều đặn hoặc không bao phủ toàn bộ kịch bản. Khi đánh giá rủi ro hiện tại, cần dựa trên bằng chứng về việc kiểm soát thực sự hoạt động, chẳng hạn kết quả rà soát quyền, nhật ký giám sát, kiểm thử khôi phục và hồ sơ xử lý cảnh báo.

## 7. Ví dụ phân tích một tình huống rủi ro

Một doanh nghiệp lưu hồ sơ khách hàng trong kho dữ liệu đám mây. Nhóm vận hành tạo kho lưu trữ để chia sẻ tệp với đối tác nhưng cấu hình quyền truy cập quá rộng. Một người bên ngoài có thể tìm thấy và tải dữ liệu.

| Nội dung | Phân tích |
|---|---|
| Tài sản | Hồ sơ khách hàng và dữ liệu định danh |
| Mục tiêu | Bảo vệ thông tin khách hàng, duy trì niềm tin và đáp ứng nghĩa vụ pháp lý |
| Nguồn đe dọa | Người ngoài tổ chức tìm kiếm hoặc truy cập tài nguyên công khai |
| Điều kiện góp phần | Quyền chia sẻ rộng, thiếu bước rà soát cấu hình và cảnh báo chưa đầy đủ |
| Sự kiện rủi ro | Người không được phép truy cập và tải dữ liệu khách hàng |
| Tác động có thể có | Lộ thông tin cá nhân, chi phí điều tra và thông báo, khiếu nại, ảnh hưởng uy tín |
| Kiểm soát cần xem xét | Quyền truy cập tối thiểu, chính sách chặn chia sẻ công khai, rà soát cấu hình, cảnh báo truy cập bất thường và quy trình ứng phó |

**Bước 1 – Viết kịch bản:** Do cấu hình chia sẻ kho dữ liệu quá rộng, người không được phép có thể tải hồ sơ khách hàng, dẫn đến lộ dữ liệu cá nhân và ảnh hưởng đến nghĩa vụ tuân thủ cũng như niềm tin của khách hàng.

**Bước 2 – Xác định khả năng:** Nhóm đánh giá xem kho dữ liệu có thể truy cập từ Internet hay không, cấu hình đã tồn tại bao lâu, có dấu hiệu truy cập bất thường không, ai có quyền thay đổi thiết lập và có cơ chế tự động phát hiện hay không. Kết luận phải dựa trên bằng chứng hiện có.

**Bước 3 – Xác định tác động:** Nhóm xem xét loại dữ liệu, số lượng hồ sơ, mức độ nhạy cảm, khả năng dữ liệu bị sử dụng sai mục đích và nghĩa vụ xử lý khi có lộ lọt. Tác động có thể cao ngay cả khi chưa có bằng chứng dữ liệu đã bị tải xuống, bởi hậu quả tiềm tàng vẫn cần được xem xét.

**Bước 4 – Đánh giá kiểm soát hiện có:** Nhóm kiểm tra chính sách quyền truy cập, nhật ký, cảnh báo, quy trình phê duyệt chia sẻ và kết quả rà soát cấu hình. Chỉ tính đến kiểm soát có bằng chứng vận hành.

**Bước 5 – Xác định phần rủi ro còn lại:** Sau khi thu hẹp quyền, bật cảnh báo và thiết lập rà soát định kỳ, khả năng xảy ra có thể giảm. Tổ chức vẫn cần xem xét nguy cơ cấp nhầm quyền hoặc cấu hình bị thay đổi trong tương lai.

Ví dụ cho thấy việc đặt tên “rủi ro lộ dữ liệu” là chưa đủ. Mô tả tốt phải chỉ ra dữ liệu nào, sự kiện nào, điều kiện nào làm sự kiện có thể xảy ra và mục tiêu nào chịu hậu quả. Nhờ đó, người phụ trách có thể chọn kiểm soát và xác định bằng chứng cần theo dõi.

## 8. Khẩu vị rủi ro, ngưỡng chấp nhận và quyết định quản lý

Tổ chức không thể loại bỏ mọi rủi ro. Việc xử lý cần cân nhắc mục tiêu, nghĩa vụ, nguồn lực và mức độ rủi ro mà tổ chức sẵn sàng chấp nhận.

- **Khẩu vị rủi ro (risk appetite):** mức và loại rủi ro mà tổ chức sẵn sàng theo đuổi hoặc chấp nhận để đạt mục tiêu.
- **Ngưỡng chịu đựng rủi ro (risk tolerance):** giới hạn cụ thể hơn dùng để xác định mức biến động hoặc mức rủi ro có thể chấp nhận trong một hoạt động.
- **Chấp nhận rủi ro:** quyết định có thẩm quyền rằng tổ chức sẽ tiếp tục hoạt động với phần rủi ro đã xác định, trong các điều kiện và giới hạn nhất định.

Khẩu vị rủi ro không có nghĩa là cho phép bỏ qua nghĩa vụ pháp lý hoặc các yêu cầu bắt buộc. Một tổ chức có thể chấp nhận một mức gián đoạn nhỏ của trang thông tin công khai, nhưng không thể tùy ý chấp nhận việc xử lý dữ liệu trái quy định.

Quyết định chấp nhận cần có căn cứ: kịch bản rủi ro, kết quả đánh giá, kiểm soát đang có, lý do lựa chọn, người phê duyệt, thời hạn xem xét và điều kiện khiến quyết định phải được đánh giá lại. Khi rủi ro vượt ngưỡng, tổ chức cần xem xét xử lý thêm, thay đổi hoạt động hoặc chuyển cấp quyết định theo thẩm quyền.

## 9. Chủ sở hữu rủi ro và trách nhiệm liên quan

**Chủ sở hữu rủi ro (risk owner)** là người được giao trách nhiệm bảo đảm một rủi ro được đánh giá, xử lý, theo dõi và báo cáo. Chủ sở hữu rủi ro cần có đủ thẩm quyền hoặc kênh chuyển cấp để đề xuất nguồn lực và đưa ra quyết định trong phạm vi được giao.

Vai trò này có thể phối hợp với nhiều bên:

- Chủ sở hữu tài sản hiểu giá trị, cách sử dụng và yêu cầu bảo vệ tài sản.
- Chủ sở hữu kiểm soát chịu trách nhiệm thiết kế hoặc vận hành biện pháp kiểm soát.
- Nhóm an ninh thông tin cung cấp phương pháp, tư vấn kỹ thuật, giám sát và hỗ trợ đánh giá.
- Bộ phận pháp chế, quyền riêng tư, tuân thủ hoặc quản lý liên tục kinh doanh làm rõ nghĩa vụ và tác động chuyên môn.
- Lãnh đạo có thẩm quyền quyết định chấp nhận rủi ro vượt giới hạn được giao.

Một người có thể giữ nhiều vai trò tùy quy mô tổ chức, nhưng trách nhiệm cần được ghi rõ. Nếu không xác định chủ sở hữu, rủi ro dễ bị ghi vào danh sách rồi không có ai theo dõi đến khi xảy ra sự cố.

## 10. Những cách hiểu sai thường gặp

**“Có lỗ hổng là có rủi ro cao.”** Lỗ hổng là một điều kiện góp phần. Mức rủi ro còn phụ thuộc vào khả năng khai thác, tài sản, kiểm soát và hậu quả.

**“Chưa từng xảy ra nên khả năng bằng không.”** Việc chưa ghi nhận sự cố không chứng minh sự kiện không thể xảy ra. Có thể tổ chức chưa phát hiện, chưa lưu dữ liệu hoặc chưa trải qua điều kiện cần thiết.

**“Có công cụ bảo mật là đã kiểm soát rủi ro.”** Công cụ chỉ tạo ra giá trị khi được cấu hình đúng, vận hành phù hợp và có người xử lý kết quả. Cần bằng chứng về hiệu quả kiểm soát.

**“Điểm rủi ro là con số khách quan tuyệt đối.”** Điểm số phụ thuộc vào thang đo, dữ liệu và giả định. Cần công bố cách đánh giá và mức độ tin cậy.

**“Rủi ro thấp có thể bỏ qua mãi mãi.”** Bối cảnh thay đổi có thể làm khả năng hoặc tác động tăng lên. Rủi ro cần được xem xét lại khi có thay đổi quan trọng và theo chu kỳ đã quy định.

**“Rủi ro còn lại bằng không sau khi xử lý.”** Phần lớn kiểm soát chỉ giảm khả năng hoặc tác động. Tổ chức cần ghi nhận phần rủi ro vẫn tồn tại và quyết định cách quản lý nó.

## 11. Cách ghi nhận một rủi ro có thể hành động được

Một bản ghi rủi ro nên đủ rõ để người khác hiểu và tiếp tục xử lý. Có thể dùng các trường sau:

| Trường thông tin | Nội dung cần ghi |
|---|---|
| Mã và tên rủi ro | Mã định danh và tên ngắn, phản ánh sự kiện cùng hậu quả |
| Tài sản/mục tiêu | Tài sản hoặc hoạt động bị ảnh hưởng và mục tiêu cần bảo vệ |
| Kịch bản rủi ro | Nguyên nhân, sự kiện có thể xảy ra và hậu quả |
| Khả năng và tác động | Mức đánh giá, thang đo, thời hạn và căn cứ |
| Kiểm soát hiện có | Biện pháp đang vận hành và bằng chứng hiệu quả |
| Mức rủi ro hiện tại | Đánh giá sau khi tính đến kiểm soát hiện có |
| Chủ sở hữu | Người chịu trách nhiệm theo dõi và điều phối xử lý |
| Hướng xử lý | Giảm thiểu, tránh, chuyển giao hoặc chấp nhận theo quy trình |
| Rủi ro còn lại | Mức rủi ro dự kiến sau xử lý và quyết định liên quan |
| Theo dõi | Chỉ số, thời điểm rà soát, điều kiện kích hoạt đánh giá lại |

Một mô tả rủi ro tốt có thể được kiểm tra bằng ba câu hỏi:

1. Người đọc có xác định được điều gì có thể xảy ra và tài sản hoặc mục tiêu nào bị ảnh hưởng không?
2. Có thể giải thích vì sao sự kiện có thể xảy ra và hậu quả sẽ là gì không?
3. Có thể xác định ai chịu trách nhiệm đánh giá, quyết định và theo dõi không?

Nếu câu trả lời còn mơ hồ, hãy làm rõ kịch bản trước khi gán điểm hoặc chọn biện pháp xử lý. Việc ghi nhận chính xác từ đầu giúp tránh tình trạng danh sách rủi ro chỉ chứa các nhãn chung như “rủi ro mạng”, “rủi ro dữ liệu” hoặc “rủi ro con người”.

## 12. Tự kiểm tra kiến thức

**Câu 1.** Phát biểu nào mô tả đúng nhất rủi ro an ninh thông tin?

- A. Một lỗ hổng đã được phát hiện trong phần mềm.
- B. Một tác động tiềm tàng của sự không chắc chắn đối với mục tiêu an ninh thông tin hoặc mục tiêu kinh doanh.
- C. Một sự cố đã gây thiệt hại.
- D. Một công cụ dùng để ngăn chặn tấn công.

Đáp án: **B**. Lỗ hổng, sự cố và công cụ kiểm soát có liên quan đến rủi ro nhưng không phải định nghĩa đầy đủ của rủi ro.

**Câu 2.** Vì sao cần xác định tài sản và mục tiêu trước khi đánh giá rủi ro?

Đáp án gợi ý: Vì hậu quả chỉ có ý nghĩa khi đặt trong bối cảnh tài sản và mục tiêu cụ thể. Cùng một sự kiện có thể gây tác động rất khác nhau đối với các hệ thống và tổ chức khác nhau.

**Câu 3.** Một máy chủ có lỗ hổng nghiêm trọng nhưng không chứa dữ liệu quan trọng và được cô lập khỏi mạng. Có thể kết luận ngay rằng rủi ro cao nhất tổ chức phải xử lý không?

Đáp án gợi ý: Không. Cần xem xét khả năng tiếp cận, khả năng khai thác, kết nối, kiểm soát, tài sản liên quan và hậu quả. Điểm nghiêm trọng của lỗ hổng là một đầu vào, không thay thế đánh giá rủi ro.

**Câu 4.** Hãy viết lại câu “có rủi ro mất dữ liệu” thành một kịch bản có nguyên nhân, sự kiện và hậu quả.

Đáp án gợi ý: “Do bản sao lưu chỉ được lưu trên cùng môi trường với máy chủ chính và không có bản sao ngoại tuyến, sự cố mã hóa hoặc phá hủy môi trường có thể làm tổ chức mất cả dữ liệu vận hành lẫn bản sao lưu, kéo dài thời gian khôi phục dịch vụ.”

**Câu 5.** Vì sao tổ chức vẫn phải theo dõi rủi ro sau khi đã triển khai kiểm soát?

Đáp án gợi ý: Vì kiểm soát có thể suy giảm hiệu lực, cấu hình có thể thay đổi, mối đe dọa và tài sản có thể biến động. Rủi ro còn lại cần được theo dõi để phát hiện khi mức rủi ro vượt ngưỡng hoặc giả định ban đầu không còn đúng.

---

Hiểu rủi ro là hiểu mối liên hệ giữa sự không chắc chắn, tài sản, sự kiện có thể xảy ra và mục tiêu của tổ chức. Khi mô tả được kịch bản rõ ràng, đánh giá có căn cứ và xác định được người chịu trách nhiệm, tổ chức mới có cơ sở để chọn cách xử lý và theo dõi phần rủi ro còn lại.
