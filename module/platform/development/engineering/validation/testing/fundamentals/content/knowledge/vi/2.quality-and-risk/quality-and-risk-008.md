# Rủi ro còn lại sau kiểm thử và cách trình bày sự không chắc chắn

> **Chương:** Chất lượng và rủi ro  
> **Module:** VALIDATION_TESTING_FUNDAMENTALS — nền tảng kiểm thử phần mềm, từ phân biệt error, defect, failure đến verification, validation, thiết kế test case, dữ liệu và môi trường kiểm thử, kiểm thử thủ công/tự động, quản lý lỗi và mức bao phủ theo rủi ro.

## 1. Vì sao phải nói về rủi ro ngay cả khi đã kiểm thử?

Một nhóm chuẩn bị phát hành tính năng **giữ hàng khi khách đặt mua** trên nền tảng thương mại điện tử. Bộ kiểm thử tự động báo “xanh”; 34 test case đạt, 4 thất bại, 2 bị chặn và 8 chưa chạy. Tuy nhiên, kịch bản nhiều khách đồng thời đặt sản phẩm chỉ còn một món trong kho chưa được kiểm tra ở mức tải thực tế.

Người phụ trách phát hành hỏi: **“Hệ thống đã đủ an toàn để đưa vào sử dụng chưa?”**

Người kiểm thử không nên trả lời “an toàn 100%” hoặc chỉ đọc tỷ lệ pass. Cần nói rõ:

- Những hành vi quan trọng nào đã được kiểm tra và bằng chứng cho thấy gì?
- Lỗi nào đang tồn tại, hậu quả có thể xảy ra và biện pháp giảm thiểu đã hoạt động đến đâu?
- Các kịch bản nào **chưa được thử**, được thử trong điều kiện khác thực tế hoặc có kết quả chưa đáng tin?
- Rủi ro nào vẫn tồn tại **sau các biện pháp đã thực hiện** và ai có thẩm quyền chấp nhận?
- Quyết định tiếp theo nên là sửa rồi kiểm thử lại, kiểm tra bổ sung, phát hành giới hạn hay hoãn phát hành?

Kiểm thử là hoạt động cung cấp bằng chứng để **giảm sự không chắc chắn** về chất lượng, chứ không thể chứng minh tuyệt đối rằng hệ thống không có lỗi. Phần rủi ro còn lại phải được nhận diện, diễn đạt và quản lý công khai.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **rủi ro vốn có**, **rủi ro tồn dư** và vai trò thực sự của kiểm thử trong kiểm soát rủi ro.
2. Phân biệt **rủi ro đã quan sát**, **rủi ro có thể xảy ra**, **thiếu bằng chứng** và **mức tin cậy của kết luận**.
3. Phân tích rủi ro theo hậu quả, khả năng/phạm vi phơi nhiễm, biện pháp kiểm soát và chất lượng bằng chứng.
4. Nhận ra giới hạn của tỷ lệ test pass, độ bao phủ, kết quả từ môi trường thử nghiệm và các phép ước lượng xác suất.
5. Viết báo cáo rủi ro ngắn, có thể truy vết, đủ rõ để hỗ trợ quyết định phát hành.
6. Đề xuất hành động tiếp theo theo mức độ rủi ro, theo dõi sau phát hành và phân định trách nhiệm chấp nhận rủi ro.

## 2. Từ nguy cơ đến rủi ro tồn dư

### 2.1. Phân biệt các khái niệm cốt lõi

**Rủi ro (risk)** là khả năng một sự kiện hoặc điều kiện bất lợi xảy ra, kèm theo hậu quả nếu nó xảy ra. Trong phát triển phần mềm, rủi ro có thể liên quan đến sai chức năng, mất dữ liệu, lộ thông tin, gián đoạn dịch vụ, trải nghiệm kém hoặc không đáp ứng nghĩa vụ kinh doanh.

| Thuật ngữ | Ý nghĩa | Ví dụ với tính năng giữ hàng |
|---|---|---|
| **Nguy cơ / kịch bản rủi ro** | Điều có thể diễn ra sai và dẫn đến hậu quả. | Hai yêu cầu đặt hàng đồng thời đều được xác nhận khi chỉ còn một sản phẩm. |
| **Hậu quả (impact)** | Tổn thất nếu sự kiện xảy ra. | Bán vượt tồn kho, hủy đơn, hoàn tiền, mất uy tín. |
| **Khả năng xảy ra / phơi nhiễm** | Điều kiện và tần suất mà hệ thống hoặc người dùng có thể gặp kịch bản đó. | Nhiều khách mua cùng lúc khi sản phẩm sắp hết hàng. |
| **Rủi ro vốn có (inherent risk)** | Mức rủi ro trước khi xét các biện pháp kiểm soát cụ thể. | Tranh chấp cập nhật tồn kho khi xử lý song song. |
| **Biện pháp kiểm soát (control)** | Cơ chế làm giảm khả năng, phạm vi hoặc tác động của sự cố. | Giao dịch nguyên tử, kiểm tra phiên bản bản ghi, giới hạn đặt hàng, cảnh báo và bù trừ. |
| **Rủi ro tồn dư (residual risk)** | Phần rủi ro còn lại sau các kiểm soát **đã được áp dụng và có bằng chứng về hiệu lực**. | Còn nguy cơ lỗi ở tình huống tải đột biến, tích hợp kho ngoài hoặc hồi phục sau mất kết nối. |
| **Chấp nhận rủi ro (risk acceptance)** | Quyết định có trách nhiệm rằng rủi ro tồn dư nằm trong ngưỡng có thể chịu đựng, có ghi rõ điều kiện. | Chủ sở hữu sản phẩm chấp thuận triển khai cho 5% người dùng sau khi kiểm soát và giám sát được xác nhận. |

**Không nên đồng nhất “không tìm thấy lỗi” với “rủi ro bằng không”.** Kết quả kiểm thử chỉ hỗ trợ đánh giá trong những điều kiện được kiểm tra.

### 2.2. Kiểm thử làm giảm rủi ro bằng cách nào?

Hoạt động kiểm thử có thể:

1. **Phát hiện failure:** quan sát hệ thống thực thi khác với hành vi mong đợi; tạo căn cứ để điều tra defect.
2. **Ngăn vấn đề đến production thông qua phản hồi:** nhóm sửa defect, chạy lại test và kiểm tra hồi quy.
3. **Kiểm tra hiệu lực của biện pháp kiểm soát:** xác minh khóa giao dịch, phân quyền, retry, rollback hoặc cảnh báo hoạt động như thiết kế.
4. **Thu hẹp vùng chưa biết:** kiểm tra các trạng thái, đầu vào, tích hợp và điều kiện vận hành đại diện cho nguy cơ lớn.
5. **Làm rõ giới hạn bằng chứng:** chỉ ra nơi chưa thử, test bị chặn, môi trường khác production hoặc độ tin cậy thấp.

**Bản thân việc chạy test không sửa defect.** Rủi ro được giảm nhờ các thay đổi, kiểm soát và hành động đã thực hiện; test giúp xác nhận chúng có hiệu quả đến đâu. Một test fail vừa có thể báo rủi ro đáng kể, vừa giúp nhóm có cơ hội loại bỏ nguyên nhân trước khi phát hành.

### 2.3. Rủi ro sản phẩm và rủi ro quá trình

| Nhóm | Câu hỏi | Ví dụ |
|---|---|---|
| **Rủi ro sản phẩm (product risk)** | Nếu phần mềm hoạt động sai, người dùng và hệ thống chịu hậu quả gì? | Giữ hàng sai làm bán vượt tồn kho. |
| **Rủi ro dự án/quá trình (project/process risk)** | Điều gì cản trở việc tạo ra và xác minh sản phẩm đạt yêu cầu? | Môi trường tích hợp không sẵn sàng, dữ liệu thử thiếu, thời gian kiểm thử bị rút ngắn. |

Rủi ro quá trình có thể khiến **rủi ro sản phẩm trở nên khó đánh giá hơn**. Ví dụ, môi trường thử bị lỗi không tự chứng minh chức năng giữ hàng có defect, nhưng khiến nhóm thiếu bằng chứng để giảm độ bất định của rủi ro đó.

## 3. “Không chắc chắn” nghĩa là gì trong kiểm thử?

**Sự không chắc chắn (uncertainty)** là mức độ chưa biết hoặc chưa thể khẳng định về hành vi hệ thống, khả năng xảy ra và hậu quả của một sự kiện. Rủi ro và không chắc chắn có liên hệ nhưng không phải một: rủi ro đề cập tới tình huống bất lợi và tác động; không chắc chắn mô tả giới hạn hiểu biết của chúng ta về tình huống ấy.

### 3.1. Hai nguồn không chắc chắn thường gặp

- **Thiếu tri thức/bằng chứng (epistemic uncertainty):** chưa kiểm thử timeout, thiếu log, dữ liệu chưa đại diện, nguyên nhân của failure chưa rõ. Có thể giảm bằng việc đo lường, phân tích, thử nghiệm và thu thập thêm bằng chứng phù hợp.
- **Biến thiên vốn có trong vận hành (aleatory variability):** lưu lượng người dùng, thời điểm callback đến, độ trễ mạng hoặc trùng lặp sự kiện thay đổi theo thực tế. Có thể nghiên cứu phân bố, kiểm tra trong nhiều điều kiện, thiết kế hệ thống có khả năng chịu lỗi; không thể loại bỏ hoàn toàn tính biến thiên chỉ bằng cách chạy thêm test.

Không cần gắn nhãn học thuật cho mọi sự cố. Điều quan trọng là biết **có thể tìm thêm thông tin để hiểu rõ hơn ở đâu** và **nơi nào phải thiết kế/duy trì biện pháp chịu đựng biến thiên**.

### 3.2. Bốn trạng thái bằng chứng không được đánh đồng

| Trạng thái | Điều có thể kết luận | Điều không thể kết luận |
|---|---|---|
| **Pass:** đã chạy, hành vi phù hợp tiêu chí | Test case đạt trong phiên bản, dữ liệu và môi trường đã ghi. | Mọi đầu vào và cấu hình đều đúng; không còn defect. |
| **Fail:** đã chạy, hành vi không phù hợp | Có failure quan sát được; cần đánh giá hậu quả và điều tra nguyên nhân. | Mọi người dùng đều gặp lỗi; nguyên nhân gốc đã chắc chắn biết. |
| **Blocked:** không thể hoàn tất do điều kiện cản trở | Thiếu bằng chứng từ test case này; ghi rõ nguyên nhân và tác động đến mức tin cậy. | Hệ thống pass hay fail. |
| **Not run / out of scope:** chưa chạy hoặc nằm ngoài phạm vi | Chưa có bằng chứng trực tiếp cho trường hợp đó trong đợt này. | Rủi ro thấp hoặc tình huống không bao giờ xảy ra. |

Đặc biệt, **blocked không có nghĩa là pass ngầm định**, và cũng không tự động có nghĩa là hệ thống có defect. Với kịch bản tác động lớn, thiếu bằng chứng có thể là lý do cần trì hoãn quyết định hoặc thu hẹp phát hành.

### 3.3. Các nguồn tạo khoảng trống bằng chứng

Một kết quả “xanh” vẫn có thể để lại sự không chắc chắn vì:

- **Phạm vi:** chưa có test cho chuyển trạng thái hiếm, phân quyền, đồng thời, rollback hoặc khôi phục dữ liệu.
- **Kỹ thuật thiết kế test:** chỉ thử “happy path”, thiếu giá trị biên, phân vùng tương đương hay bảng quyết định.
- **Dữ liệu:** bộ dữ liệu nhỏ, sạch, không có lịch sử, không có giao dịch lặp hoặc dữ liệu phân bố khác thực tế.
- **Môi trường:** sandbox bỏ qua giới hạn của đối tác, staging ít tài nguyên hơn hoặc khác cấu hình production.
- **Công cụ và thực thi:** assertion yếu, test tự động chập chờn (*flaky*), trường hợp bị skip, log không đủ chi tiết.
- **Thời gian và phiên bản:** kiểm thử trên bản dựng cũ, trước khi thay đổi cấu hình, thư viện hoặc logic.
- **Rủi ro mới:** sửa một defect có thể thay đổi luồng khác; cần retest và regression tương ứng.
- **Bản chất ngẫu nhiên:** failure do tranh chấp đồng thời có thể không xuất hiện trong số lần lặp hữu hạn.

Những khoảng trống này là **thông tin cần báo cáo**, không phải điều nên giấu để báo cáo nhìn đẹp hơn.

## 4. Đánh giá rủi ro tồn dư theo kịch bản và bằng chứng

### 4.1. Viết rủi ro như một chuỗi nguyên nhân–sự kiện–hậu quả

Tránh mô tả mơ hồ như “rủi ro database”, “rủi ro hiệu năng”. Thay vào đó, dùng mẫu:

> **Trong điều kiện** [bối cảnh/tác nhân], **nếu** [failure hoặc điều kiện không mong muốn], **thì** [tác động đến người dùng/hệ thống/kinh doanh].

Ví dụ:

> Trong đợt flash sale, nếu hai yêu cầu giữ hàng được xử lý đồng thời nhưng kiểm tra số lượng và trừ kho không nguyên tử, hệ thống có thể xác nhận cả hai đơn dù chỉ còn một món, dẫn đến bán vượt tồn kho và phải hủy đơn.

Việc mô tả theo kịch bản giúp người kiểm thử chọn test đúng, kỹ sư thiết kế control và người quyết định hiểu hậu quả.

### 4.2. Ghi nhận rủi ro theo các chiều đánh giá

Mỗi kịch bản nên có các trường sau:

| Chiều đánh giá | Câu hỏi cần trả lời |
|---|---|
| **Tác động (severity/impact)** | Ai bị ảnh hưởng? Có mất tiền, mất dữ liệu, lộ thông tin, dừng dịch vụ, vi phạm cam kết không? Có hồi phục được không? |
| **Khả năng/phơi nhiễm (likelihood/exposure)** | Điều kiện kích hoạt có phổ biến không? Có đo đạc tần suất hoặc tải thực tế không? |
| **Kiểm soát đang có** | Cơ chế phòng ngừa, phát hiện, giảm hậu quả và phục hồi là gì? Có thật sự được triển khai chưa? |
| **Bằng chứng về hiệu lực** | Test case, log, kết quả đo, phiên bản và môi trường nào chứng minh control hoạt động? |
| **Giới hạn bằng chứng** | Còn test fail/blocked/not run? Điều kiện kiểm tra có tương đồng với production? |
| **Rủi ro tồn dư** | Sau các control đã xác nhận, điều gì vẫn có thể xảy ra, hậu quả và mức phơi nhiễm ra sao? |
| **Mức tin cậy trong đánh giá** | Bằng chứng trực tiếp, đại diện và mới đến đâu; điều gì có thể làm thay đổi kết luận? |
| **Hành động và chủ sở hữu** | Sửa gì, kiểm thử gì, giám sát gì, ai quyết định và bao giờ đánh giá lại? |

**Tác động và mức tin cậy là hai chiều độc lập.** Một rủi ro có hậu quả rất lớn nhưng mức tin cậy thấp vì chưa thể kiểm tra; một failure tái hiện rõ ràng có thể được đánh giá với mức tin cậy cao dù xác suất xuất hiện trong thực tế vẫn chưa biết.

### 4.3. Dùng thang đánh giá phù hợp, tránh độ chính xác giả

Có thể dùng **Cao / Trung bình / Thấp** để thảo luận ưu tiên khi chưa đủ dữ liệu thống kê. Cần thống nhất tiêu chí trước:

| Mức tác động | Ví dụ quy ước minh họa |
|---|---|
| **Cao** | Mất dữ liệu quan trọng, thu tiền sai, lộ dữ liệu cá nhân, mất khả năng phục vụ nghiệp vụ chính. |
| **Trung bình** | Một nhóm người dùng bị gián đoạn có cách phục hồi, thao tác nghiệp vụ bị chậm rõ rệt. |
| **Thấp** | Sai lệch trình bày nhỏ, ít tác động và dễ khắc phục, không ảnh hưởng giao dịch chính. |

| Mức phơi nhiễm | Ví dụ quy ước minh họa |
|---|---|
| **Cao** | Tình huống xảy ra trong luồng thường dùng hoặc ở nhiều khách hàng. |
| **Trung bình** | Chỉ xuất hiện khi một số điều kiện tương đối hiếm hội tụ. |
| **Thấp** | Chỉ có thể gặp trong cấu hình hiếm, đã được kiểm soát rõ và có căn cứ vận hành. |
| **Chưa biết** | Thiếu dữ liệu, kiểm thử hoặc đo đạc để phân loại một cách có trách nhiệm. |

Một số nhóm sử dụng **ma trận rủi ro** kết hợp tác động và khả năng xảy ra để xếp mức ưu tiên. Đây là công cụ điều phối và trao đổi, **không phải công thức chính xác về xác suất**. Đặc biệt, không nên tự ý đổi “Cao = 3, Trung bình = 2” rồi nhân ra con số 6 và gọi đó là “xác suất 60%”.

Nếu có dữ liệu xác suất đáng tin cậy và hậu quả có thể lượng hóa, có thể ước lượng tổn thất kỳ vọng theo:

\[
\text{Tổn thất kỳ vọng} = P(\text{sự cố trong khoảng đánh giá}) \times \text{Tổn thất nếu sự cố xảy ra}
\]

Ví dụ **chỉ để minh họa phép tính**: giả sử có căn cứ cho rằng xác suất một sự cố trong một kỳ là 2% và thiệt hại tương ứng 100 triệu đồng, tổn thất kỳ vọng là 2 triệu đồng/kỳ. Phép tính không thay thế đánh giá tổn thất cực đoan, nghĩa vụ pháp lý, tác động danh tiếng hay rủi ro khó đo. Nếu không có căn cứ cho con số 2%, không nên dựng xác suất từ cảm giác.

### 4.4. Rủi ro tồn dư không chỉ là danh sách bug đang mở

Có ít nhất bốn nhóm cần xem xét đồng thời:

1. **Defect đã biết nhưng chưa xử lý:** ví dụ test quan sát hai đơn cùng giữ một sản phẩm.
2. **Kiểm soát có nhưng chưa đủ hiệu lực:** ví dụ retry có giới hạn nhưng vẫn tạo bản ghi lặp dưới tải cao.
3. **Lỗ hổng bằng chứng:** ví dụ test khôi phục sau mất kết nối bị blocked, hoặc chưa thử phân quyền ở cấp tích hợp.
4. **Giới hạn và tác động của môi trường thực tế:** ví dụ đối tác kho chậm bất thường, lưu lượng thay đổi, bản dựng khác hoặc người dùng thao tác ngoài dự kiến.

Một nguy cơ có thể vừa thuộc nhiều nhóm. Khi phân tích defect, nhắc lại mối liên hệ cơ bản: **error** là sai sót của con người, **defect/fault** là khiếm khuyết trong hiện vật, **failure** là hành vi sai xuất hiện khi vận hành. Không nên suy ra ngay nguyên nhân gốc chỉ từ một failure đã quan sát. Rủi ro tồn dư được mô tả ở mức **sự kiện và hậu quả có thể xảy ra sau các control**, không chỉ ở mã bug.

## 5. Độ tin cậy của kết luận: bằng chứng mạnh đến đâu?

### 5.1. Một tiêu chí đánh giá thực dụng

Để tránh câu “độ tin cậy 95%” không có cơ sở thống kê, có thể sử dụng nhãn định tính kèm giải thích:

| Mức tin cậy trong kết luận | Ví dụ về chất lượng bằng chứng | Cách diễn đạt |
|---|---|---|
| **Cao** | Test có oracle rõ; kết quả tái hiện được; đúng bản dựng và cấu hình tương ứng; dữ liệu đại diện; nhiều kiểm tra độc lập hỗ trợ. | “Đã xác minh trường hợp X trên build Y, môi trường Z; kết quả nhất quán qua các lần chạy đã ghi.” |
| **Trung bình** | Có test và log phù hợp nhưng còn khác biệt đáng kể về dữ liệu, tải hoặc hệ thống đối tác. | “Bằng chứng hiện hỗ trợ kết luận trong staging; chưa xác nhận giới hạn ở tải production.” |
| **Thấp** | Test chưa chạy/bị blocked, assertion yếu, kết quả mâu thuẫn hoặc nguồn dữ liệu không đáng tin. | “Chưa đủ bằng chứng để kết luận; cần kiểm tra A, B trước khi xếp mức rủi ro.” |

Đây là **quy ước giao tiếp của nhóm**, không phải chuẩn xác suất chung. Nếu nói “độ tin cậy cao”, cần chỉ rõ **đáng tin về mệnh đề nào**. Có thể chắc chắn rằng một failure xảy ra trên staging, nhưng vẫn không chắc chắn về tần suất hoặc thiệt hại khi lên production.

### 5.2. Tách ba mức khẳng định

| Mức | Ví dụ | Diễn giải phù hợp |
|---|---|---|
| **Quan sát trực tiếp** | “Trên build `rc-7`, hai yêu cầu song song cùng nhận trạng thái giữ hàng thành công khi tồn kho bằng 1.” | Một failure đã quan sát dưới điều kiện cụ thể. |
| **Suy luận có hỗ trợ** | “Thiết kế hiện tại có nguy cơ bán vượt tồn kho khi tranh chấp đồng thời.” | Kết luận về rủi ro dựa trên failure và phân tích cơ chế; cần xác minh phạm vi. |
| **Giả thuyết/chưa biết** | “Ở tải 5.000 đơn/phút, tỷ lệ bán vượt kho có thể tăng.” | Chưa có số đo để khẳng định tần suất hoặc độ lớn; đề xuất kiểm thử tải hoặc theo dõi. |

Nên dùng các động từ **“đã quan sát”, “đã xác minh”, “bằng chứng hiện hỗ trợ”, “chưa đủ dữ liệu”, “cần kiểm tra thêm”**. Hạn chế từ tuyệt đối như “chắc chắn không có lỗi”, “hoàn toàn an toàn”, “đã kiểm tra mọi trường hợp”.

### 5.3. Thông tin tối thiểu để truy vết một kết luận

Một nhận định quan trọng trong báo cáo phải liên kết được tới:

- **Yêu cầu và tiêu chí mong đợi:** mã yêu cầu, quy tắc nghiệp vụ, thuộc tính chất lượng.
- **Test case và kết quả:** test ID, các bước, expected/actual, pass/fail/blocked/not run.
- **Phiên bản:** build hoặc commit, cờ tính năng, các thành phần liên quan.
- **Môi trường và dữ liệu:** staging/sandbox, cấu hình tài nguyên, tích hợp thật/mock, dữ liệu đầu vào.
- **Chứng cứ:** log, transaction/request ID, ảnh hoặc video phù hợp, trace, kết quả đo và thời điểm.
- **Tác động và điều kiện áp dụng:** nhóm người dùng, tải, trình duyệt, vùng triển khai và giới hạn.
- **Lỗi và hành động:** defect ID, trạng thái sửa, kết quả retest/regression, chủ sở hữu.

Đảm bảo log và dữ liệu chia sẻ được **ẩn danh/che bí mật**. Chứng cứ không nên làm lộ thông tin đăng nhập, token, dữ liệu cá nhân hoặc dữ liệu thanh toán thật.

## 6. Ví dụ xuyên suốt: Báo cáo trước phát hành tính năng giữ hàng

Giả định nhóm chuẩn bị phát hành `inventory-reservation rc-7`, thử trên staging với cơ sở dữ liệu và hệ thống kho giả lập. Đây là **dữ liệu dạy học giả định**, không phải phép đo của một sản phẩm đang vận hành.

### 6.1. Kết quả tổng hợp

| Chỉ số | Số liệu giả định | Cách đọc chính xác |
|---|---:|---|
| Test case trong kế hoạch | **48** | Tập các trường hợp đã lên kế hoạch cho đợt kiểm thử. |
| Pass | **34** | Có kết quả phù hợp với tiêu chí kiểm tra. |
| Fail | **4** | Có hành vi không phù hợp; cần xem từng failure và tác động. |
| Blocked | **2** | Không thể hoàn tất do điều kiện cản trở. |
| Not run | **8** | Chưa chạy tại thời điểm báo cáo. |
| Đã hoàn tất thực thi (pass + fail) | **38/48 = 79,2%** | Chỉ phản ánh tiến độ thực thi có kết quả, không phải độ phủ toàn bộ hệ thống. |
| Tỷ lệ pass trên test đã hoàn tất | **34/38 = 89,5%** | Quy ước mẫu số là pass + fail, không bao gồm blocked/not run. |

Nếu công cụ quản lý test dùng quy ước đếm khác, phải **ghi rõ mẫu số**. Không được công bố “89,5% chất lượng” vì tỷ lệ pass không đại diện trực tiếp cho mức độ an toàn hoặc chất lượng sản phẩm.

Nhóm xác định riêng **12 kịch bản ưu tiên cao**: 8 pass, 2 fail, 1 blocked và 1 not run. Số lượng pass là 8/12, nhưng điều đáng quan tâm hơn là **hai kịch bản fail thuộc tác động nào, tình huống blocked/not run ảnh hưởng gì và các kiểm soát đã được xác minh chưa**.

### 6.2. Sổ rủi ro tồn dư (risk register) rút gọn

| ID, kịch bản và tác động | Bằng chứng hiện có | Giới hạn / không chắc chắn | Đánh giá và hành động |
|---|---|---|---|
| **R-01:** Tranh chấp giữ hàng làm xác nhận hai đơn cho một món; phải hủy đơn, hoàn tiền. | `RES-11` fail và tái hiện 2 lần trên staging `rc-7`; log cho thấy cả hai request nhận trạng thái thành công. | Chưa đo tần suất trên production; nguyên nhân kỹ thuật đang điều tra. | **Tác động cao; rủi ro tồn dư cao; tin cậy cao rằng failure tồn tại trong điều kiện đã thử.** Cần sửa cơ chế cập nhật nguyên tử, retest và regression. |
| **R-02:** Mất kết nối kho ngoài khiến đơn ở trạng thái không rõ ràng; khách đặt lại gây trùng. | `RES-18` blocked vì sandbox không mô phỏng được lỗi kết nối. | Chưa biết hệ thống có tự phục hồi hoặc chống lặp đúng hay không. | **Tác động có thể cao; khả năng/phơi nhiễm chưa biết; tin cậy thấp.** Cần dựng lỗi mạng có kiểm soát, chạy test và kiểm tra khôi phục. |
| **R-03:** Giao diện hiện sai số lượng còn lại trên một trình duyệt. | `UI-09` fail trên trình duyệt thuộc danh sách hỗ trợ, có ảnh và bước tái hiện. | Chưa xác định số người bị ảnh hưởng; dữ liệu kho thực tế vẫn đúng trong lần thử. | **Tác động trung bình theo giả định hiện tại; tin cậy cao về failure đã quan sát.** Sửa UI và đánh giá tác động trải nghiệm. |
| **R-04:** Độ trễ xác nhận đơn tăng mạnh trong đợt flash sale. | Kiểm thử tải đạt mục tiêu p95 trên staging ở 200 đơn/phút. | Chưa thử mức tải dự kiến có thể đạt 1.000 đơn/phút; hạ tầng production khác. | **Rủi ro ở tải cao chưa kết luận; tin cậy trung bình cho mức tải đã thử, thấp khi ngoại suy.** Cần test tải đại diện, đánh giá giới hạn và giám sát. |
| **R-05:** Người không có quyền truy cập lịch sử giữ hàng của khách khác. | Kiểm thử đơn vị cho phân quyền pass. | Chưa chạy kiểm thử tích hợp với token, cache và API thực tế. | **Tác động tiềm năng cao; hiệu lực phân quyền end-to-end chưa có bằng chứng.** Ưu tiên kiểm thử truy cập trái phép trước phát hành. |

Trong bảng, **“chưa biết” là kết quả đánh giá hợp lệ**. Không ép mọi dòng phải có nhãn “thấp/trung bình/cao” nếu dữ liệu chưa đủ. Rủi ro có hậu quả tiềm năng cao và bằng chứng yếu thường đáng ưu tiên nghiên cứu, kiểm soát hoặc cô lập.

### 6.3. Mẫu test case tạo bằng chứng cho rủi ro R-01

```gherkin
Feature: Không giữ vượt số lượng tồn kho

  Scenario: Hai khách đặt món hàng cuối cùng cùng lúc
    Given sản phẩm SKU-001 có tồn kho khả dụng là 1
    And khách A và khách B có phiên mua hàng riêng
    When hai khách yêu cầu giữ 1 sản phẩm gần như đồng thời
    Then tối đa một yêu cầu được xác nhận giữ hàng thành công
    And số lượng tồn kho khả dụng không âm
    And tổng số lượng giữ thành công không vượt quá 1
    And yêu cầu thất bại trả về trạng thái cho phép khách hiểu đúng kết quả
```

Để kết luận đáng tin, cần kiểm tra cả **phản hồi API** lẫn **trạng thái lưu trữ có thể đối soát**. Một response “success” không chứng minh kho đúng; một truy vấn database đơn lẻ cũng có thể không cho thấy hành vi với hệ thống kho ngoài. Bài kiểm tra nên ghi thời gian, hai request ID, transaction ID, số lượng trước/sau và bản dựng chạy. Với lỗi đồng thời, nên chạy nhiều lần dưới điều kiện kiểm soát và kết hợp phân tích cơ chế cập nhật; không thấy failure trong vài lần chạy **không đủ** khẳng định rủi ro đã biến mất.

### 6.4. Đánh giá lại sau khi sửa

Giả sử nhóm sửa `R-01` bằng cách cập nhật tồn kho có điều kiện trong một giao dịch. Quy trình xác minh cần phân biệt:

1. **Retest:** chạy lại `RES-11` để xem failure đã được sửa trong điều kiện tái hiện ban đầu.
2. **Regression testing:** kiểm tra các luồng liên quan, chẳng hạn đặt nhiều món, hủy giữ hàng, hết hạn giữ, thanh toán thất bại, retry và xử lý lỗi database.
3. **Kiểm tra hiệu lực của control:** xác nhận database không bán vượt tồn, thông báo lỗi đúng, không có giao dịch bị kẹt hoặc mất khả năng phục hồi.
4. **Cập nhật giới hạn:** nếu chỉ chạy ở 10 luồng đồng thời trên staging, ghi rõ chưa có bằng chứng tại tải production cao hơn.
5. **Cập nhật sổ rủi ro:** điều chỉnh mức tồn dư và độ tin cậy **trên cơ sở bằng chứng mới**; không tự động hạ về “không còn rủi ro” chỉ vì ticket chuyển trạng thái Done.

## 7. Cách trình bày sự không chắc chắn để người đọc có thể hành động

### 7.1. Một tuyên bố tốt gồm năm phần

> **[Nhận định]** về **[rủi ro/kịch bản]**, dựa trên **[bằng chứng + điều kiện]**; **[giới hạn hoặc điều chưa biết]**; vì vậy **[hành động hoặc điều kiện quyết định tiếp theo]**.

Ví dụ mơ hồ:

> “Tính năng giữ hàng cơ bản ổn, chỉ còn một vài rủi ro nhỏ.”

Ví dụ có thể kiểm chứng:

> “Luồng đặt một đơn trên `rc-7` đạt 12/12 test chức năng đã thực thi trong staging. Tuy nhiên, `RES-11` tái hiện failure khi hai khách giữ món hàng cuối cùng cùng lúc; môi trường thử tải cao chưa đại diện cho production. Đề nghị chưa mở tính năng cho toàn bộ người dùng cho đến khi sửa, retest tình huống đồng thời và chạy kiểm tra tải đã thống nhất.”

Vế đầu mô tả **đã kiểm tra và có kết quả**; vế thứ hai chỉ ra **vấn đề/giới hạn**; vế cuối đưa ra **điều kiện hành động**. Báo cáo nên làm như vậy cả khi kết quả nhìn chung tích cực.

### 7.2. Trình bày hai chiều: mức rủi ro và mức tin cậy

| Rủi ro tồn dư | Độ tin cậy | Cách xử lý/thông điệp phù hợp |
|---|---|---|
| Cao | Cao | Có bằng chứng mạnh về nguy cơ; ưu tiên kiểm soát hoặc hoãn phạm vi chịu ảnh hưởng. |
| Cao hoặc có thể cao | Thấp | Chưa đủ thông tin; cần thử nghiệm bổ sung, giảm phơi nhiễm hoặc chặn phát hành có nguy cơ nghiêm trọng. |
| Thấp theo bằng chứng hiện có | Cao | Có thể cân nhắc chấp nhận theo ngưỡng đã thống nhất, duy trì giám sát và ghi rõ phạm vi. |
| Thấp theo ước lượng sơ bộ | Thấp | Chưa nên xem là “an toàn”; kiểm tra giả định, tác động và giới hạn trước khi chấp thuận. |

Không nên tô cùng một màu “xanh” cho **rủi ro thấp** và **thiếu thông tin**. Nếu dùng dashboard, có thể thêm cột riêng `Evidence confidence` hoặc `Open uncertainty` để người đọc không nhầm lẫn.

### 7.3. Nói rõ những điều chưa được xác minh

Một đoạn báo cáo đầy đủ có thể viết:

> “Đã kiểm thử luồng giữ hàng ở 200 đơn/phút trong 20 phút trên staging, p95 phản hồi đạt mục tiêu đã đặt. **Chưa có dữ liệu** tại 1.000 đơn/phút và chưa thử khi hệ thống kho đối tác mất kết nối; vì thế chưa thể khẳng định mục tiêu hiệu năng và phục hồi được đáp ứng trong các điều kiện này. Ưu tiên chạy load test và fault-injection tương ứng trước khi mở rộng cho tất cả khách hàng.”

Phân biệt **điểm mù về coverage** với **sự cố đã phát hiện**. Điểm mù không chứng minh có failure, nhưng có thể khiến mức tin cậy thấp. Ngược lại, failure quan sát được cần được báo dù chưa biết xác suất xảy ra trên production.

### 7.4. Ghi điều kiện và thời hạn hiệu lực của nhận định

Kết luận nên đi kèm:

- **Phiên bản và thời điểm:** build/commit, ngày giờ chốt kết quả, thay đổi sau thời điểm đó.
- **Môi trường:** staging/production-like, dịch vụ thật hay giả lập, cấu hình, mức tải và dữ liệu.
- **Phạm vi:** module, hành trình, nhóm người dùng, thị trường/trình duyệt được kiểm tra.
- **Điều kiện áp dụng:** tính năng bật/tắt, giới hạn rollout, lịch bảo trì hoặc phụ thuộc bên ngoài.
- **Tác nhân làm thay đổi kết luận:** sửa mã, thay cấu hình, đổi hạ tầng, cập nhật thư viện, tăng tải, thay đổi hợp đồng API.

Bằng chứng cũ không tự vô hiệu chỉ vì thời gian trôi qua, nhưng **tính thích hợp của nó phải được đánh giá lại** khi điều kiện hoặc hệ thống thay đổi.

## 8. Từ rủi ro tồn dư đến quyết định phát hành

### 8.1. Thiết lập tiêu chí trước khi nhìn kết quả

Một **release gate** là điều kiện được các bên có trách nhiệm thống nhất trước, ví dụ:

- Không có failure chưa được giải quyết ở luồng có thể làm thất thoát tiền hoặc dữ liệu quan trọng, trừ khi đã có kiểm soát thay thế được xác minh và phê duyệt rủi ro cụ thể.
- Các kịch bản rủi ro cao trong phạm vi phát hành đã có bằng chứng kiểm thử đủ tin cậy; các trường hợp blocked/not run được xem xét riêng.
- Các kiểm thử phù hợp như smoke, regression, tích hợp, bảo mật hoặc tải đã đạt điều kiện được định nghĩa cho bản dựng dự kiến triển khai.
- Có kế hoạch giám sát, ứng phó, tắt tính năng/rollback và khôi phục dữ liệu khi áp dụng.

Đây là **ví dụ về tiêu chí**, không phải một chuẩn cứng cho mọi tổ chức. Ngưỡng phụ thuộc lĩnh vực, tác động đến người dùng, hợp đồng, quy định và khẩu vị rủi ro của đơn vị. Người kiểm thử cung cấp đánh giá và bằng chứng; người được ủy quyền quyết định chấp nhận rủi ro.

### 8.2. Những phương án xử lý rủi ro

| Phương án | Khi phù hợp | Điều kiện cần chứng minh |
|---|---|---|
| **Tránh hoặc hoãn** | Chức năng có nguy cơ hậu quả lớn chưa kiểm soát, vượt ngưỡng chấp nhận. | Xác định chính xác phần không được phát hành và điều kiện để xét lại. |
| **Giảm thiểu** | Có thể sửa defect, cải thiện control, thêm kiểm thử hoặc giám sát. | Thay đổi đã triển khai, retest/regression và bằng chứng hiệu lực. |
| **Phát hành giới hạn** | Có thể cô lập đối tượng/tính năng/luồng chứa nguy cơ. | Feature flag hoặc giới hạn đã được kiểm thử, quan sát và khả năng dừng phát hành hoạt động. |
| **Chấp nhận có ghi nhận** | Rủi ro tồn dư trong ngưỡng đã thống nhất, có cơ sở và người chịu trách nhiệm. | Nêu kịch bản, hậu quả, giả định, chủ sở hữu, thời hạn xem xét lại. |
| **Chia sẻ/chuyển giao một phần** | Có hợp đồng, bảo hiểm, đối tác hoặc cơ chế vận hành hỗ trợ xử lý hậu quả. | Ranh giới trách nhiệm rõ ràng; nghĩa vụ của nhóm sản phẩm và rủi ro thực tế vẫn được theo dõi. |

**Rollback không hoàn tác được mọi hậu quả**: đơn đã tạo, tiền đã thu hoặc dữ liệu đã lộ có thể cần đối soát, phục hồi hoặc xử lý riêng. Vì vậy không nên gọi một nút rollback chưa được thử là “đã loại bỏ hoàn toàn rủi ro”.

### 8.3. Quy trình ra quyết định theo rủi ro

```mermaid
flowchart TD
    A["Tập hợp yêu cầu, rủi ro và release gates"] --> B["Tổng hợp bằng chứng theo build và môi trường"]
    B --> C["Đánh giá hậu quả, phơi nhiễm, kiểm soát và giới hạn"]
    C --> D{"Đủ bằng chứng cho các rủi ro trọng yếu?"}
    D -->|Chưa| E["Bổ sung test/đo đạc hoặc giảm phạm vi triển khai"]
    E --> B
    D -->|Có| F{"Rủi ro tồn dư trong ngưỡng?"}
    F -->|Không| G["Sửa, kiểm soát thêm hoặc hoãn phát hành"]
    G --> B
    F -->|Có| H["Trình khuyến nghị và ghi nhận phê duyệt"]
    H --> I["Phát hành theo phạm vi được chấp thuận"]
    I --> J["Theo dõi chỉ báo, ứng phó và đánh giá lại"]
```

Lưu ý: nhánh “đủ bằng chứng” không đồng nghĩa “mọi test đều pass”. Nó có nghĩa các bên hiểu **trạng thái và giới hạn** của bằng chứng cần cho quyết định; có thể vẫn còn các rủi ro được xử lý bằng biện pháp phù hợp hoặc chấp nhận có điều kiện.

### 8.4. Ví dụ kết luận từ báo cáo ở mục 6

Với `R-01` đã tái hiện bán vượt tồn kho và `R-02` chưa được kiểm tra do bị blocked, khuyến nghị hợp lý là **hoãn mở tính năng giữ hàng cho toàn bộ người dùng**. Cần sửa cơ chế tranh chấp đồng thời, retest và hồi quy; bổ sung test mất kết nối, kiểm thử phân quyền tích hợp và kiểm tra tải đại diện. Chỉ cân nhắc rollout giới hạn nếu đã có biện pháp cô lập được xác minh và người có thẩm quyền chấp nhận bằng văn bản rủi ro còn lại.

Khuyến nghị phải gắn với **điều kiện đánh giá lại** thay vì kết thúc ở câu “không được phát hành”. Ví dụ: “Đánh giá lại sau khi `RES-11` pass trên bản dựng mới, test khôi phục sau mất kết nối hoàn tất, không còn sai lệch tồn kho qua các thử nghiệm đồng thời đã thống nhất.”

## 9. Mẫu báo cáo một trang về rủi ro và sự không chắc chắn

Có thể sử dụng khung sau trong cuộc họp quyết định phát hành:

```text
BÁO CÁO RỦI RO TỒN DƯ / RELEASE READINESS
Tính năng và phạm vi: [ ... ]
Bản dựng / cấu hình / môi trường: [ ... ]
Thời điểm chốt bằng chứng: [ ... ]
Người lập / người phê duyệt: [ ... ]

1. CÂU HỎI QUYẾT ĐỊNH VÀ RELEASE GATES
   [Phát hành cho ai, ở phạm vi nào, điều kiện phải đạt?]

2. BẰNG CHỨNG ĐÃ CÓ
   [Test ID, kết quả, mức bao phủ theo rủi ro, phép đo, đường dẫn log]
   [Kết quả áp dụng trong phiên bản, tải, dữ liệu và môi trường nào?]

3. RỦI RO TỒN DƯ ƯU TIÊN
   [Risk ID] [Sự kiện -> hậu quả] [Kiểm soát đã chứng minh hiệu lực]
   [Mức tác động / phơi nhiễm / mức tin cậy]

4. CHƯA BIẾT / GIỚI HẠN BẰNG CHỨNG
   [Fail, blocked, not run, giả lập, khác production, dữ liệu thiếu]
   [Kịch bản nào có thể làm thay đổi kết luận?]

5. KHUYẾN NGHỊ VÀ PHƯƠNG ÁN
   [Phát hành / hoãn / giới hạn]
   [Điều kiện trước khi làm, người phụ trách, mốc đánh giá lại]

6. GIÁM SÁT VÀ XỬ LÝ SAU PHÁT HÀNH
   [Tín hiệu cảnh báo, ngưỡng kích hoạt, người trực, biện pháp ứng phó]

7. CHẤP NHẬN RỦI RO
   [Ai quyết định, những giả định được chấp nhận, ngày cần xem lại]
```

### 9.1. Một đoạn tổng hợp mẫu

> “Ở `rc-7`, 38/48 test đã hoàn tất thực thi và 34/38 đạt. Hai test blocked, tám test chưa chạy. Test `RES-11` cho thấy hai yêu cầu giữ hàng đồng thời có thể cùng thành công khi chỉ còn một món; đây là nguy cơ cao đối với nghiệp vụ. Khả năng xảy ra dưới tải production chưa được đo; kiểm thử phục hồi mất kết nối cũng chưa có bằng chứng. Chúng tôi đề nghị chưa mở toàn bộ tính năng, sửa và kiểm thử lại tranh chấp đồng thời, hoàn tất fault-injection, kiểm thử tải và đánh giá lại trên bản dựng triển khai.”

Đoạn này thể hiện **số liệu, failure quan sát, điểm chưa biết và hành động cụ thể**. Không gộp “blocked” vào pass, không tuyên bố tỷ lệ phần trăm chất lượng, không biến ước lượng chủ quan thành xác suất.

### 9.2. Mỗi rủi ro cần một câu hỏi tiếp theo

| Phần chưa rõ | Câu hỏi hành động |
|---|---|
| Chưa biết xác suất failure khi tải tăng | Cần dữ liệu vận hành hay thử tải nào để ước lượng tốt hơn? |
| Test blocked do sandbox | Có thể tạo lỗi bằng fault injection hoặc dùng môi trường tích hợp phù hợp không? |
| Kết quả pass trên build cũ | Thay đổi nào khiến test cần chạy lại trên build mới? |
| Đã có control nhưng chưa đo hiệu lực | Test case nào trực tiếp chứng minh control giảm hậu quả/phơi nhiễm? |
| Defect còn mở | Hậu quả của defect là gì, có thể cô lập phạm vi bị ảnh hưởng không? |
| Muốn rollout giới hạn | Cơ chế giới hạn, cảnh báo, tắt tính năng và khôi phục đã được thử chưa? |

Việc biến “chưa biết” thành **câu hỏi kiểm chứng được và có người phụ trách** giúp nhóm sử dụng thời gian kiểm thử hiệu quả.

## 10. Ưu tiên công việc kiểm thử theo rủi ro khi thời gian hạn chế

Không thể thử hết mọi đầu vào, trạng thái, trình duyệt, thiết bị, chuỗi thời gian và tích hợp. Thay vì chạy tùy ý các test dễ nhất để nâng tỷ lệ pass, nhóm nên:

1. **Lập bản đồ rủi ro quan trọng:** luồng tiền, tính toàn vẹn dữ liệu, quyền truy cập, khả năng phục hồi, đường đi người dùng chính.
2. **Gắn kịch bản với yêu cầu và test:** dùng ID truy vết để thấy rủi ro nào có bằng chứng, rủi ro nào chưa.
3. **Ưu tiên trường hợp có tác động lớn và thông tin còn thiếu:** ví dụ lỗi đồng thời, mất kết nối, kiểm soát truy cập và dữ liệu biên.
4. **Chọn cấp độ và loại kiểm thử thích hợp:** unit để kiểm tra logic; integration để đánh giá giao tiếp; system/end-to-end để kiểm tra luồng; acceptance để kiểm chứng yêu cầu nghiệp vụ; test phi chức năng cho tải, bảo mật và độ tin cậy.
5. **Chọn thủ công hay tự động theo mục tiêu:** tự động hóa trường hợp lặp lại có expected result rõ; dùng kiểm thử thủ công/khám phá khi cần quan sát hành vi và trải nghiệm khó tiên liệu.
6. **Chuẩn bị dữ liệu và môi trường đại diện:** kiểm tra trạng thái ban đầu, dữ liệu trùng/biên, lỗi mạng, tài khoản khác quyền và khả năng làm sạch sau test.
7. **Cập nhật rủi ro sau mỗi bằng chứng mới:** kết quả fail dẫn đến điều tra và sửa; pass giúp tăng tin cậy trong phạm vi đã thử; blocked/not run thành công việc tồn đọng hoặc ngoại lệ cần duyệt.

### Chọn test bằng giá trị thông tin

Giả sử chỉ còn thời gian cho một trong hai hoạt động:

- Chạy lại 50 test giao diện đều đã pass và không có thay đổi liên quan.
- Thử 5 kịch bản retry, đồng thời và khôi phục dữ liệu chưa kiểm tra cho luồng giữ hàng có tác động cao.

Nếu không có tín hiệu rủi ro hồi quy giao diện đặc biệt, hoạt động thứ hai thường mang lại **giá trị thông tin về quyết định** lớn hơn, dù ít test hơn. Quyết định ưu tiên phải dựa vào độ mới của thay đổi, mức tác động, tính đại diện của bằng chứng hiện có và mục tiêu của lần phát hành.

## 11. Sau phát hành: rủi ro tồn dư phải tiếp tục được quản lý

Phê duyệt phát hành không làm rủi ro biến mất. Với rollout có kiểm soát, cần xác định:

| Nội dung | Ví dụ với giữ hàng |
|---|---|
| **Tín hiệu cần theo dõi** | Số đơn bị hủy do hết hàng, sai lệch tồn kho, độ trễ giữ hàng, lỗi gọi hệ thống kho, hàng đợi retry. |
| **Ngưỡng hành động** | Ngưỡng được nhóm vận hành và chủ sản phẩm thống nhất dựa trên mức bình thường và tác động nghiệp vụ; không tự bịa một con số chung. |
| **Hành động khi vượt ngưỡng** | Tạm dừng tính năng, giảm lưu lượng, khoanh vùng đơn bị ảnh hưởng, kích hoạt đối soát hoặc quy trình phục hồi. |
| **Khả năng truy vết** | Correlation/request ID và log được bảo vệ, liên kết sự kiện giữ hàng với đơn hàng. |
| **Người chịu trách nhiệm** | Người trực vận hành, kỹ sư xử lý, chủ sản phẩm quyết định tiếp tục hoặc dừng rollout. |
| **Mốc đánh giá lại** | Sau thay đổi bản dựng, tăng tỷ lệ rollout, phát hiện incident hoặc thay đổi dữ liệu/tải. |

Không nên chỉ đếm lỗi phát sinh sau rollout. Cần xem **mức phơi nhiễm** (bao nhiêu đơn hàng, bao nhiêu phiên sử dụng, bao nhiêu yêu cầu) khi diễn giải tỷ lệ sự cố. Một sự cố trong 100 yêu cầu có hàm ý khác một sự cố trong một triệu yêu cầu, nhưng cũng cần xét mức độ nghiêm trọng và chất lượng dữ liệu.

Nếu phát sinh sự cố, dùng bằng chứng vận hành để điều tra, sửa, xác minh và cập nhật mô hình rủi ro cho các phiên bản sau. Báo cáo phải ghi lại điều đã học được, không dùng kết quả trước phát hành làm sự bảo đảm bất biến.

## 12. Những sai lầm thường gặp khi diễn giải rủi ro

| Phát biểu dễ sai | Vấn đề | Cách trình bày tốt hơn |
|---|---|---|
| “100% test pass, nên không còn rủi ro.” | Có thể thiếu test, assertion, dữ liệu và môi trường đại diện. | “Các test trong phạm vi X đều đạt trên build Y; còn giới hạn Z.” |
| “Không test được nên có thể coi là pass.” | Blocked/not run không cung cấp bằng chứng hành vi. | “Chưa xác minh được kịch bản X, rủi ro và bước bổ sung được ghi tại Y.” |
| “Đã tạo bug ticket, coi như đã xử lý rủi ro.” | Ghi nhận không sửa defect hoặc giảm hậu quả. | “Defect đang mở; cần sửa, retest, hồi quy hoặc control thay thế được chứng minh.” |
| “Coverage mã 95% tức là rủi ro chỉ còn 5%.” | Code coverage đo mã được thực thi, không đo trực tiếp xác suất lỗi hoặc tác động. | “Coverage mã 95% theo phép đo đã nêu; thiếu bằng chứng về các rủi ro A, B.” |
| “Staging đạt p95, production chắc chắn đạt.” | Khác tải, dữ liệu, hạ tầng và tích hợp. | “Đạt trong tải/môi trường đã thử; chưa xác minh điều kiện production khác.” |
| “Rủi ro thấp vì chưa thấy sự cố.” | Thiếu dữ liệu có thể khiến rủi ro khó quan sát. | “Chưa thấy failure trong phạm vi test; độ tin cậy của đánh giá là ... vì ...” |
| “Xác suất lỗi 30%” dù không có dữ liệu | Tạo độ chính xác giả, dễ gây hiểu nhầm. | “Khả năng xảy ra chưa xác định; cần đo/kiểm thử bổ sung.” |
| “Rollback được nên hoàn toàn an toàn.” | Một số tác động không đảo ngược, dữ liệu có thể đã sai. | “Rollback đã thử được cho X; vẫn cần đối soát và kế hoạch xử lý Y.” |
| “QA đồng ý thì mọi rủi ro đã được chấp nhận.” | Nhầm vai trò phân tích với thẩm quyền chấp nhận. | “QA cung cấp đánh giá; người có thẩm quyền ghi nhận quyết định và điều kiện.” |

## 13. Bài tập tình huống có hướng dẫn

**Tình huống:** Một API xuất báo cáo dữ liệu khách hàng có 24 test case: 20 pass, 1 fail, 1 blocked, 2 not run. Test fail cho thấy tài khoản vai trò “chỉ xem” đôi khi tải được tệp báo cáo của nhóm khác trên môi trường staging. Test blocked là kiểm tra truy cập sau khi token hết hạn; hai test chưa chạy liên quan tệp dữ liệu lớn. Nhóm sản phẩm muốn phát hành vì “hơn 80% test pass”.

**Yêu cầu thực hành:** Viết một đoạn khuyến nghị gồm:

1. Rủi ro tồn dư quan trọng nhất và hậu quả đối với dữ liệu người dùng.
2. Điều **đã quan sát được**, điều **chưa biết** và mức tin cậy tương ứng.
3. Kiểm thử hoặc kiểm soát cần bổ sung trước quyết định, người có trách nhiệm chấp nhận rủi ro.

**Gợi ý lời giải:**

> “Bản dựng staging có 20 test pass, 1 fail, 1 blocked và 2 chưa chạy; tỷ lệ 20/24 không phản ánh đầy đủ rủi ro. Failure phân quyền đã quan sát cho thấy tài khoản chỉ xem có thể truy cập báo cáo của nhóm khác, tiềm ẩn rò rỉ dữ liệu. Có bằng chứng trực tiếp về failure trong điều kiện thử, nhưng tần suất và phạm vi ảnh hưởng production chưa xác định. Bài kiểm tra token hết hạn bị chặn và các trường hợp dữ liệu lớn chưa được chạy. Đề nghị hoãn phát hành API xuất báo cáo, điều tra và sửa phân quyền, kiểm thử lại theo ma trận vai trò và tài nguyên, hoàn tất test token hết hạn và kiểm tra truy cập trái phép ở cấp tích hợp. Kết quả và giới hạn cần được trình cho chủ sở hữu sản phẩm/bảo mật có thẩm quyền quyết định rủi ro.”

Điểm quan trọng không phải số test nhiều hay ít, mà là **một failure có thể gây hậu quả lớn và các khoảng trống bằng chứng có liên quan**.

## 14. Checklist trước khi gửi báo cáo cho người ra quyết định

- [ ] Đã mô tả kịch bản rủi ro bằng **điều kiện → sự kiện → hậu quả** chưa?
- [ ] Đã phân biệt **failure đã quan sát** với **khả năng suy luận** và **giả thuyết** chưa?
- [ ] Mỗi kết luận quan trọng có test ID, expected/actual, build, môi trường, dữ liệu và chứng cứ truy vết được chưa?
- [ ] Đã trình bày riêng pass, fail, blocked và not run, ghi rõ mẫu số của từng tỷ lệ chưa?
- [ ] Đã giải thích các khoảng trống theo yêu cầu, loại kiểm thử, cấp độ, dữ liệu và môi trường chưa?
- [ ] Đã đánh giá hậu quả, phơi nhiễm, hiệu lực kiểm soát và **độ tin cậy của đánh giá** chưa?
- [ ] Có điều gì chưa biết mà nếu biết thêm sẽ làm thay đổi quyết định không?
- [ ] Đã nêu phương án xử lý, người phụ trách, điều kiện đánh giá lại và tín hiệu giám sát chưa?
- [ ] Người chấp nhận rủi ro có đúng thẩm quyền và đã hiểu các giới hạn chưa?

## 15. Ghi nhớ cốt lõi

**Rủi ro tồn dư là rủi ro còn lại sau các biện pháp kiểm soát đã thực hiện; kiểm thử cung cấp bằng chứng về hiệu lực của các biện pháp đó và về những phần còn chưa biết.** Báo cáo tốt phải tách **mức rủi ro** khỏi **mức tin cậy trong nhận định**, nói rõ kịch bản đã thử và điểm mù, rồi nối chúng với hành động và người ra quyết định.

Khi không đủ dữ liệu, câu trả lời đúng có thể là **“chưa biết, và đây là cách giảm sự không chắc chắn”**. Đó là thông tin có giá trị cho quyết định, miễn là chỉ rõ hậu quả tiềm năng, bước tiếp theo và điều kiện chấp nhận rủi ro.
