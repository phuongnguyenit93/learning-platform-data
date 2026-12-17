# Xây dựng hướng dẫn gán nhãn và xử lý trường hợp không rõ ràng

## 1. Vì sao cần hướng dẫn gán nhãn?

Một nhóm gán nhãn dữ liệu cho bài toán phân loại yêu cầu hỗ trợ khách hàng. Cùng một câu:

> “Tôi đã thanh toán nhưng đơn hàng vẫn báo chưa trả tiền. Nhờ kiểm tra giúp.”

Người gán nhãn thứ nhất có thể chọn **Thanh toán**, người thứ hai chọn **Lỗi kỹ thuật**, người thứ ba chọn cả hai. Nếu không có quy tắc chung, dữ liệu tạo ra sẽ phản ánh cách hiểu cá nhân của từng người thay vì phản ánh cùng một khái niệm nghiệp vụ.

**Hướng dẫn gán nhãn (annotation guidelines)** mô tả rõ đơn vị cần gán nhãn, tập nhãn, định nghĩa, điều kiện áp dụng, quy tắc phân xử và cách xử lý trường hợp thiếu hoặc mơ hồ. Mục tiêu là để nhiều người có thể gán nhãn nhất quán, có căn cứ và có thể kiểm tra lại.

Trong module **AI_MACHINE_LEARNING**, dữ liệu và nhãn là đầu vào quan trọng cho quá trình xây dựng đặc trưng, huấn luyện, so sánh mô hình và phân tích sai số. Một mô hình tốt không thể được đánh giá đúng nếu nhãn mục tiêu thiếu nhất quán hoặc không phản ánh câu hỏi thực tế. Hướng dẫn gán nhãn vì thế là một phần của **định nghĩa bài toán học máy**, không chỉ là tài liệu thao tác cho người nhập liệu.

Sau bài học, người học có thể:

1. Xác định **đơn vị gán nhãn**, mục tiêu, ngữ cảnh và thời điểm thông tin được phép sử dụng.
2. Thiết kế bộ nhãn có định nghĩa, điều kiện bao gồm/loại trừ và quy tắc phân biệt rõ ràng.
3. Phân biệt **nhãn nội dung** với **trạng thái không chắc chắn** như mơ hồ, thiếu ngữ cảnh và ngoài phạm vi.
4. Viết quy trình xử lý trường hợp biên, gán nhãn kép, phân xử và cập nhật hướng dẫn.
5. Đánh giá mức độ nhất quán giữa người gán nhãn bằng tỷ lệ đồng thuận và các chỉ số phù hợp.
6. Kiểm soát chất lượng, lưu dấu vết, lấy mẫu kiểm tra và tránh rò rỉ dữ liệu trong quy trình xây dựng tập huấn luyện.

## 2. Gán nhãn là biến yêu cầu nghiệp vụ thành mục tiêu đo được

Trước khi tạo bộ nhãn, cần trả lời ba câu hỏi:

- **Hệ thống sẽ dự đoán điều gì?** Ví dụ, loại yêu cầu chính của một phiếu hỗ trợ.
- **Dự đoán dựa trên thông tin nào?** Ví dụ, nội dung khách gửi tại thời điểm tạo phiếu, không sử dụng kết quả xử lý về sau.
- **Nhãn được dùng để ra quyết định nào?** Ví dụ, chuyển phiếu tới nhóm phù hợp hoặc ưu tiên hàng đợi.

Một mục tiêu mơ hồ như “gán nhãn chất lượng ticket” không đủ để hai người tạo ra cùng loại dữ liệu. Cần cụ thể hóa thành những thuộc tính quan sát được, chẳng hạn **intent** (ý định/yêu cầu chính), **urgency** (mức khẩn cấp) và **annotation_status** (trạng thái đủ rõ của bản ghi).

### 2.1. Chọn đơn vị gán nhãn

**Đơn vị gán nhãn (annotation unit)** là đối tượng nhỏ nhất mà mỗi nhãn áp dụng lên. Ví dụ:

| Đơn vị | Ví dụ | Điểm cần quyết định |
| --- | --- | --- |
| Một câu | “Tôi không đăng nhập được.” | Có đủ ngữ cảnh để phân loại câu độc lập không? |
| Một tin nhắn | Một tin trong cuộc hội thoại | Có cần đọc tin trước/sau để hiểu đại từ hoặc ngữ cảnh không? |
| Một cuộc hội thoại | Toàn bộ trao đổi giữa khách và hỗ trợ | Nhãn áp dụng cho toàn hội thoại hay từng lượt? |
| Một ticket | Phiếu hỗ trợ gồm tiêu đề, mô tả và bình luận ban đầu | Có tính cả bình luận sau khi xử lý không? |
| Một đoạn văn bản | Một đoạn trong tài liệu dài | Quy tắc tách đoạn và liên kết ngữ cảnh là gì? |

Trong ví dụ xuyên suốt của bài, **một ticket tại thời điểm tiếp nhận** là một đơn vị. Người gán nhãn được đọc tiêu đề và nội dung khách cung cấp lúc mở ticket; không đọc kết quả điều tra, nhóm đã xử lý hay trạng thái đóng ticket. Quy tắc này giúp nhãn phản ánh thông tin mà mô hình sẽ có khi dự đoán trong thực tế.

Nếu một cuộc hội thoại có nhiều yêu cầu độc lập, có thể cần gán nhãn từng lượt hoặc cho phép nhiều nhãn. Không được tự chuyển đơn vị từ ticket sang câu giữa chừng vì định nghĩa nhãn và cách đánh giá sẽ thay đổi.

### 2.2. Xác định ngữ cảnh được phép dùng

Hướng dẫn cần nói rõ:

- Những trường nào được đọc: tiêu đề, nội dung, tệp đính kèm đã được phê duyệt, thông tin đơn hàng có sẵn tại thời điểm tạo.
- Những trường nào không được đọc: kết quả giải quyết, nhãn cũ, dự đoán của mô hình, phản hồi khách hàng sau thời điểm dự đoán.
- Có được dùng lịch sử trao đổi trước đó hay không.
- Cách xử lý khi nội dung tham chiếu tới một sự kiện không nằm trong phần ngữ cảnh được cung cấp.

Ví dụ, nội dung “vẫn lỗi như lần trước” không đủ để xác định loại lỗi nếu lần trước không có trong ngữ cảnh được phép. Người gán nhãn không nên đoán dựa trên kinh nghiệm cá nhân; cần chọn trạng thái thiếu ngữ cảnh theo quy định.

### 2.3. Chọn loại nhãn và cấu trúc nhãn

Có ba kiểu phổ biến:

- **Single-label:** mỗi đơn vị chỉ có một nhãn trong một nhóm phân loại. Ví dụ một intent chính.
- **Multi-label:** một đơn vị có thể có nhiều nhãn cùng lúc. Ví dụ một ticket vừa yêu cầu hoàn tiền vừa báo lỗi thanh toán.
- **Multi-task:** một đơn vị có nhiều trường nhãn độc lập. Ví dụ intent, urgency và sentiment là ba mục tiêu khác nhau.

Không nên dùng một nhãn duy nhất để trộn những khái niệm khác nhau. Một ticket có thể mang intent “Thanh toán”, urgency “Cao” và sentiment “Bực bội”; ba thuộc tính này trả lời ba câu hỏi khác nhau.

## 3. Thiết kế bộ nhãn và định nghĩa vận hành

Một bộ nhãn tốt cần **bao phủ đủ trường hợp trong phạm vi**, giảm chồng lấn và có thể áp dụng bằng bằng chứng quan sát được. Mỗi nhãn nên có:

1. **Tên ổn định:** dùng nhất quán trong dữ liệu và mã nguồn.
2. **Định nghĩa:** mô tả ngắn gọn nhãn đại diện cho điều gì.
3. **Điều kiện bao gồm:** trường hợp nào phải chọn nhãn.
4. **Điều kiện loại trừ:** trường hợp gần giống nhưng không thuộc nhãn.
5. **Ví dụ dương và ví dụ âm:** ví dụ được gán và ví dụ không được gán.
6. **Quy tắc ưu tiên:** xử lý khi một đơn vị có nhiều chủ đề.
7. **Hướng dẫn bất định:** khi nào không được ép chọn nhãn.

### 3.1. Ví dụ bộ nhãn intent cho ticket

Giả sử mục tiêu là **dự đoán nhóm yêu cầu chính** từ nội dung ticket. Dùng các nhãn minh họa sau:

| Mã nhãn | Tên hiển thị | Định nghĩa vận hành |
| --- | --- | --- |
| BILLING | Thanh toán và hóa đơn | Khách hỏi về giao dịch, số tiền, hóa đơn, khoản bị trừ hoặc xác nhận thanh toán |
| ACCOUNT_ACCESS | Truy cập tài khoản | Khách không đăng nhập được, quên mật khẩu, tài khoản bị khóa hoặc không nhận mã xác thực |
| DELIVERY | Giao nhận | Khách hỏi vị trí, thời gian giao, tình trạng vận chuyển hoặc thất lạc hàng |
| REFUND_RETURN | Hoàn tiền và trả hàng | Yêu cầu hoàn tiền, hủy giao dịch có hoàn tiền hoặc trả hàng |
| TECH_SUPPORT | Hỗ trợ kỹ thuật | Báo lỗi ứng dụng, website, thiết bị hoặc chức năng không hoạt động, khi yêu cầu chính là xử lý lỗi kỹ thuật |
| OTHER | Khác trong phạm vi | Yêu cầu thuộc phạm vi hỗ trợ nhưng không khớp bất kỳ nhãn chuyên biệt nào đã định nghĩa |

Đây là bộ nhãn **ví dụ**. Khi triển khai, tổ chức cần điều chỉnh theo sản phẩm, quy trình và mục tiêu dự đoán. Không nên mặc định mọi trung tâm hỗ trợ đều cần đúng sáu nhãn này.

**OTHER** chỉ dùng khi nội dung đủ rõ, nằm trong phạm vi hỗ trợ, nhưng không thuộc nhãn cụ thể nào. Không dùng OTHER để che giấu nội dung mơ hồ, thiếu dữ liệu hoặc ngoài phạm vi.

### 3.2. Nhãn chính và nhãn phụ

Trong bài, intent chính là **single-label**. Nếu ticket có nhiều yêu cầu, chọn nhãn phản ánh **kết quả chính khách muốn đạt được**. Có thể lưu thêm danh sách intent phụ trong một trường multi-label nếu mục tiêu sản phẩm cần.

Quy tắc chọn intent chính:

1. Nếu khách nêu rõ một yêu cầu hành động cuối cùng, chọn nhãn tương ứng với hành động đó.
2. Nếu khách mô tả một vấn đề và yêu cầu xử lý vấn đề ấy, chọn nhãn theo loại vấn đề.
3. Nếu có nhiều yêu cầu độc lập, chọn yêu cầu được nhấn mạnh rõ nhất hoặc là lý do trực tiếp khiến ticket được mở; ghi intent phụ nếu schema cho phép.
4. Nếu hai yêu cầu ngang nhau và không có quy tắc nghiệp vụ để chọn một yêu cầu chính, không tự suy đoán; đánh dấu AMBIGUOUS.
5. Không dùng mức độ cảm xúc hoặc mức độ khẩn cấp để thay thế intent.

Ví dụ:

- “Đơn bị trễ, tôi muốn hoàn tiền.” Nếu kết quả mong muốn được nêu rõ là hoàn tiền, intent chính là **REFUND_RETURN**, intent phụ có thể là **DELIVERY**.
- “Đơn bị trễ, cho tôi biết khi nào giao.” Intent chính là **DELIVERY**.
- “Tôi bị trừ tiền hai lần và muốn kiểm tra giao dịch.” Intent chính là **BILLING**.

### 3.3. Nhãn urgency là một trục riêng

Nếu sản phẩm cần ưu tiên xử lý, định nghĩa urgency độc lập với intent. Ví dụ:

| Mã | Tên | Tiêu chí minh họa |
| --- | --- | --- |
| U0 | Thông thường | Hỏi thông tin, yêu cầu không gây gián đoạn đáng kể hoặc đã có cách xử lý tạm thời |
| U1 | Cao | Một người dùng bị chặn công việc chính, chưa có cách thay thế phù hợp hoặc có thời hạn gần cần xử lý |
| U2 | Khẩn cấp | Sự cố diện rộng, nghi ngờ xâm phạm bảo mật, nguy cơ gây hại đang tiếp diễn hoặc hệ thống trọng yếu ngừng hoạt động |

Các tiêu chí trên chỉ là ví dụ. **SLA, phạm vi ảnh hưởng và tiêu chí bảo mật của tổ chức phải được định nghĩa chính thức** trước khi gán nhãn. Người gán nhãn không tự đặt thời hạn “trong 24 giờ” nếu chính sách chưa quy định.

Không suy urgency chỉ từ từ ngữ cảm xúc. “Tôi rất thất vọng” không tự động là U2; “toàn bộ nhân viên không thể truy cập hệ thống đang vận hành” có thể là U2 dù người viết diễn đạt bình tĩnh.

## 4. Quy tắc quyết định và xử lý trường hợp không rõ ràng

Đây là phần quan trọng nhất của hướng dẫn. Không chỉ liệt kê nhãn, mà cần chỉ rõ **khi nào dùng nhãn nào và khi nào không nên ép gán nhãn**.

### 4.1. Phân biệt bốn trạng thái dễ nhầm

Trong schema minh họa, trường **annotation_status** độc lập với trường intent:

| Trạng thái | Khi sử dụng | Có gán intent không? |
| --- | --- | --- |
| CLEAR | Bằng chứng đủ rõ, áp dụng được quy tắc | Có |
| AMBIGUOUS | Có đủ nội dung nhưng từ hai cách hiểu trở lên đều hợp lý, không có quy tắc phân xử | Không ép chọn một intent chính |
| INSUFFICIENT_CONTEXT | Thiếu thông tin thiết yếu để xác định ý định | Để trống intent hoặc dùng giá trị thiếu theo schema |
| OUT_OF_SCOPE | Nội dung nằm ngoài phạm vi tác vụ đã định nghĩa | Không gán intent thuộc taxonomy này |

Phân biệt thêm:

- **OTHER:** nội dung rõ và thuộc phạm vi, nhưng không nằm trong các nhãn chuyên biệt.
- **INSUFFICIENT_CONTEXT:** không đủ thông tin để biết yêu cầu thuộc nhóm nào.
- **OUT_OF_SCOPE:** nội dung rõ nhưng không thuộc bài toán được giao.
- **AMBIGUOUS:** có nhiều cách phân loại hợp lý sau khi đã áp dụng mọi quy tắc.

Không gộp bốn trạng thái này thành một nhãn “Unknown”. Chúng đại diện cho những vấn đề khác nhau và cần hành động khắc phục khác nhau.

### 4.2. Cây quyết định gán nhãn

Có thể dùng trình tự sau cho mỗi ticket:

~~~text
Bắt đầu từ ticket và ngữ cảnh được phép
                  |
                  v
       Nội dung có thuộc phạm vi?
          /                 \
       Không                 Có
        |                    |
        v                    v
   OUT_OF_SCOPE       Có đủ thông tin để hiểu?
                         /          \
                       Không         Có
                        |             |
                        v             v
             INSUFFICIENT_CONTEXT  Có một cách hiểu
                                   rõ theo guideline?
                                    /          \
                                  Có            Không
                                   |              |
                                   v              v
                              Gán intent       Có nhiều cách
                              + urgency        hiểu ngang nhau?
                                               /         \
                                             Có           Không
                                              |             |
                                              v             v
                                          AMBIGUOUS    Áp dụng quy tắc
                                                       ưu tiên/ngoại lệ
~~~

Nếu có quy tắc ưu tiên giải quyết được xung đột, phải áp dụng quy tắc đó trước khi đánh dấu AMBIGUOUS. Không được dùng AMBIGUOUS chỉ vì người gán nhãn chưa đọc hết hướng dẫn hoặc chưa quen taxonomy.

### 4.3. Không đoán thông tin không xuất hiện

Ví dụ:

- “Tôi muốn được hỗ trợ.” Không đủ để biết cần BILLING, ACCOUNT_ACCESS hay TECH_SUPPORT → **INSUFFICIENT_CONTEXT**.
- “Tôi muốn biết giờ làm việc của cửa hàng.” Nếu phạm vi hỗ trợ có cả câu hỏi thông tin nhưng không có nhãn phù hợp, có thể là **OTHER**.
- “Hãy viết một bài thơ về mùa thu.” Nếu bài toán chỉ gán nhãn ticket dịch vụ, đây là **OUT_OF_SCOPE**.
- “Đơn giao trễ. Tôi muốn hoàn tiền hoặc gửi lại, cách nào cũng được.” Nếu cả hai kết quả đều được chấp nhận và guideline không có quy tắc chọn chính → **AMBIGUOUS** hoặc gán multi-label theo schema đã quy định.

**Không được biến dữ liệu thiếu thành dữ kiện phủ định.** Không thấy thông tin “đã thanh toán” không đồng nghĩa “chưa thanh toán”; không thấy đề cập tới lỗi kỹ thuật không đồng nghĩa chắc chắn ứng dụng hoạt động bình thường.

### 4.4. Xử lý nội dung mâu thuẫn hoặc cập nhật theo thời gian

Giả sử tiêu đề ticket ghi “Không nhận được hàng”, nhưng phần mô tả sau đó ghi “Tôi đã nhận đủ, chỉ cần hóa đơn”. Nếu cả hai trường được phép dùng, hướng dẫn cần chỉ rõ trường nào có ưu tiên hoặc dùng yêu cầu cuối cùng làm ý định hiện tại.

Nếu ticket chứa các cập nhật ở nhiều thời điểm, không tự chọn thông tin mới nhất nếu bài toán dự đoán **tại thời điểm mở ticket**. Chỉ dùng phần nội dung có sẵn ở snapshot được quy định. Nếu mâu thuẫn nằm ngay trong snapshot và không có quy tắc giải quyết, đánh dấu AMBIGUOUS và ghi bằng chứng.

### 4.5. Tách bằng chứng khỏi diễn giải

Người gán nhãn nên lưu một đoạn văn bản ngắn làm **evidence span** để chứng minh lựa chọn.

Ví dụ:

~~~text
Ticket:
"Đơn 881 đã bị trừ tiền hai lần. Nhờ kiểm tra và hoàn lại khoản thừa."

intent_primary: BILLING
intent_secondary: [REFUND_RETURN]
annotation_status: CLEAR
evidence_span: "đã bị trừ tiền hai lần"
rationale_code: DUPLICATE_CHARGE
~~~

Đoạn bằng chứng là phần văn bản quan sát được. Rationale code là lý do theo taxonomy. Tránh viết nhận xét như “khách chắc đã thao tác sai” nếu nội dung không cung cấp bằng chứng đó.

## 5. Bộ ví dụ biên và cách phân xử

Một hướng dẫn hiệu quả cần nhiều ví dụ gần ranh giới giữa các nhãn. Ví dụ dễ thường không bộc lộ được điểm bất đồng.

| Nội dung ticket | Intent chính | Trạng thái | Lý do |
| --- | --- | --- | --- |
| “Tôi bị trừ tiền hai lần cho cùng một đơn.” | BILLING | CLEAR | Vấn đề trực tiếp là giao dịch bị tính tiền trùng |
| “Tôi muốn hoàn tiền đơn đã hủy.” | REFUND_RETURN | CLEAR | Kết quả mong muốn là hoàn tiền |
| “Đơn hàng đang ở đâu? Đã ba ngày chưa tới.” | DELIVERY | CLEAR | Truy vấn vị trí và thời gian giao |
| “Tôi quên mật khẩu, không vào được tài khoản.” | ACCOUNT_ACCESS | CLEAR | Vấn đề truy cập tài khoản |
| “Ứng dụng đóng ngay khi tôi mở trang thanh toán.” | TECH_SUPPORT | CLEAR | Yêu cầu chính là xử lý lỗi ứng dụng |
| “Tôi đã thanh toán nhưng đơn vẫn báo chưa thanh toán.” | BILLING | CLEAR | Trạng thái giao dịch/ghi nhận thanh toán là vấn đề chính |
| “Đơn trễ, xin hoàn tiền.” | REFUND_RETURN | CLEAR | Yêu cầu hành động rõ là hoàn tiền; DELIVERY có thể là intent phụ |
| “Xin kiểm tra giúp tôi.” | — | INSUFFICIENT_CONTEXT | Không có đối tượng hoặc vấn đề cụ thể |
| “Tôi muốn hỏi về đơn hàng.” | — | INSUFFICIENT_CONTEXT | Chưa biết khách hỏi giao hàng, thanh toán hay hoàn tiền |
| “Hãy kể chuyện cười.” | — | OUT_OF_SCOPE | Không thuộc tác vụ ticket hỗ trợ |
| “Tài khoản bị khóa hay do hệ thống lỗi, tôi không rõ.” | — | AMBIGUOUS | Hai cách giải thích được nêu nhưng chưa đủ bằng chứng để chọn |
| “Tôi muốn đổi địa chỉ giao hàng và hỏi cách thanh toán.” | DELIVERY hoặc theo quy tắc chính/phụ | CLEAR nếu quy tắc xác định được | Nếu yêu cầu đổi địa chỉ là hành động chính, chọn DELIVERY; BILLING là phụ nếu schema cho phép |

Với dòng cuối, guideline phải chỉ rõ cách chọn intent chính dựa trên **yêu cầu hành động chính**. Nếu hai yêu cầu độc lập có mức độ ngang nhau và schema chỉ cho một nhãn, đánh dấu AMBIGUOUS thay vì chọn ngẫu nhiên.

### 5.1. Ví dụ âm quan trọng

Một ví dụ âm cho biết **vì sao một nhãn gần giống không được chọn**:

- “Tôi muốn hoàn tiền” không tự động là BILLING chỉ vì có nhắc đến tiền; mục tiêu là hoàn tiền nên chọn REFUND_RETURN.
- “Tôi không nhận mã OTP” không mặc định là TECH_SUPPORT; nếu yêu cầu chính là đăng nhập/xác thực, chọn ACCOUNT_ACCESS.
- “Tôi không thấy hóa đơn” có thể là BILLING nếu cần hóa đơn; chỉ chọn TECH_SUPPORT khi nội dung chủ yếu yêu cầu xử lý lỗi chức năng hoặc ứng dụng.
- “Đơn bị trễ và tôi rất bực” vẫn là DELIVERY nếu mục tiêu là hỏi tình trạng giao; cảm xúc không thay thế intent.

Ví dụ âm giúp người gán nhãn không mở rộng nhãn theo từ khóa đơn lẻ. Một từ như “tiền”, “lỗi” hay “tài khoản” không đủ để quyết định nếu ngữ cảnh nói về một mục tiêu khác.

## 6. Mẫu hướng dẫn gán nhãn có thể tái sử dụng

Một tài liệu hướng dẫn nên có cấu trúc ổn định:

| Mục | Nội dung bắt buộc |
| --- | --- |
| Mục tiêu tác vụ | Nhãn được dùng để dự đoán hoặc quyết định điều gì |
| Đơn vị gán nhãn | Câu, tin nhắn, ticket, đoạn hay tài liệu |
| Ngữ cảnh được phép | Trường dữ liệu và mốc thời gian được đọc |
| Taxonomy | Mã nhãn, tên và định nghĩa |
| Điều kiện bao gồm | Dấu hiệu đủ để gán nhãn |
| Điều kiện loại trừ | Trường hợp gần giống nhưng không thuộc nhãn |
| Quy tắc ưu tiên | Chọn nhãn chính khi có nhiều yêu cầu |
| Trường hợp không rõ | Ambiguous, insufficient context, out of scope |
| Ví dụ | Dương tính, âm tính và trường hợp biên |
| Cách ghi kết quả | Schema, trường bắt buộc, giá trị thiếu hợp lệ |
| Phân xử | Ai xử lý bất đồng, lưu kết quả thế nào |
| Kiểm soát chất lượng | Gán kép, mẫu chuẩn, lấy mẫu kiểm tra |
| Phiên bản | Mã phiên bản và lịch sử thay đổi |

Ví dụ một mục nhãn hoàn chỉnh:

~~~text
LABEL: REFUND_RETURN
Tên: Hoàn tiền và trả hàng

Định nghĩa:
Ticket có yêu cầu hoàn lại tiền, trả hàng hoặc hủy giao dịch
với mục tiêu nhận lại khoản thanh toán.

Bao gồm:
- Yêu cầu hoàn tiền cho đơn đã hủy.
- Yêu cầu trả hàng và nhận lại tiền.
- Yêu cầu hoàn khoản bị thu sai nếu mục tiêu chính là hoàn tiền.

Không bao gồm:
- Hỏi khoản tiền đã bị trừ hay chưa: BILLING.
- Hỏi hóa đơn hoặc biên nhận: BILLING.
- Hỏi đơn đang vận chuyển ở đâu: DELIVERY.

Quy tắc khi nhiều intent:
- Nếu khách nêu rõ yêu cầu hoàn tiền là kết quả mong muốn,
  chọn REFUND_RETURN làm intent chính.
- Có thể ghi DELIVERY hoặc BILLING ở intent phụ nếu schema hỗ trợ.

Trường hợp chưa rõ:
- Không biết khách muốn tra cứu hay yêu cầu hoàn tiền:
  INSUFFICIENT_CONTEXT hoặc AMBIGUOUS theo bằng chứng.
~~~

Một nhãn có định nghĩa tốt giúp hai người hiểu cùng một ranh giới, thay vì chỉ học thuộc tên.

## 7. Quy trình gán nhãn và phân xử bất đồng

### 7.1. Các vai trò

Một quy trình thông thường có:

- **Người gán nhãn (annotator):** áp dụng hướng dẫn độc lập trên từng đơn vị.
- **Người phân xử (adjudicator):** xem các trường hợp bất đồng, xác định cách áp dụng quy tắc hoặc đề xuất sửa hướng dẫn.
- **Người quản lý taxonomy/hướng dẫn:** phê duyệt định nghĩa, phiên bản và thay đổi ảnh hưởng tới dữ liệu.
- **Người kiểm soát chất lượng:** lấy mẫu, phân tích sai lệch và theo dõi chỉ số theo từng nhãn/nhóm.

Một người có thể đảm nhiệm nhiều vai trò trong nhóm nhỏ, nhưng cần phân biệt **người gán ban đầu** với **người ra quyết định cuối cùng** để giữ được dấu vết.

### 7.2. Gán nhãn độc lập trước khi thảo luận

Đối với một phần dữ liệu, nên có ít nhất hai người gán nhãn **độc lập**, không xem kết quả của nhau và không xem dự đoán mô hình. Điều này giúp đo bất đồng thực sự, giảm ảnh hưởng tâm lý “đồng ý với người trước”.

Một quy trình có thể gồm:

1. Đọc và hiệu chỉnh hướng dẫn trên một tập pilot.
2. Gán nhãn độc lập trên cùng tập dữ liệu.
3. So sánh nhãn và gom nhóm nguyên nhân bất đồng.
4. Phân xử theo định nghĩa hiện hành hoặc cập nhật hướng dẫn nếu có lỗ hổng.
5. Gán lại các mẫu bị ảnh hưởng bởi thay đổi quy tắc.
6. Mở rộng sang dữ liệu còn lại khi mức nhất quán và hướng dẫn đạt yêu cầu đã đặt ra.

Không nên chỉ yêu cầu hai người “thống nhất với nhau” rồi ghi một nhãn chung ngay từ đầu; như vậy mất khả năng đo độ đồng thuận độc lập.

### 7.3. Phân xử theo bằng chứng và quy tắc

Khi hai người bất đồng, adjudicator nên:

- Xem lại **snapshot dữ liệu** mà người gán nhãn được phép sử dụng.
- Xác định mỗi nhãn được chọn dựa trên câu hoặc trường nào.
- Đối chiếu định nghĩa, ví dụ âm/dương và quy tắc ưu tiên.
- Phân loại nguyên nhân: thiếu định nghĩa, chồng lấn nhãn, dữ liệu thiếu, lỗi thao tác hay khác biệt ngữ cảnh.
- Ghi nhãn cuối cùng, lý do và việc có cần sửa guideline hay không.

Nếu guideline chưa giải quyết được tình huống, không nên giải quyết bằng “ý kiến chuyên gia” không có ghi nhận. Cần quyết định rõ đó là một quy tắc mới, một ngoại lệ được chấp nhận hay một trường hợp phải để trạng thái không chắc chắn.

### 7.4. Phân biệt lỗi người gán và lỗi hướng dẫn

| Mẫu bất đồng | Nguyên nhân có thể | Hành động |
| --- | --- | --- |
| Một người bỏ sót câu yêu cầu hoàn tiền | Lỗi đọc hoặc thao tác | Nhắc lại hướng dẫn, kiểm tra quy trình |
| Nhiều người chia đều giữa BILLING và REFUND_RETURN | Định nghĩa chồng lấn | Bổ sung tiêu chí theo kết quả khách muốn đạt |
| Nhiều người chọn OTHER cho cùng nhóm yêu cầu | Taxonomy thiếu nhãn hoặc định nghĩa chưa đủ | Xem xét bổ sung nhãn hoặc làm rõ phạm vi |
| Nhiều người không đồng ý về urgency | Tiêu chí mức độ ảnh hưởng/SLA mơ hồ | Đưa tiêu chí vận hành và ví dụ định lượng |
| Bất đồng tập trung ở ticket thiếu lịch sử | Thiếu ngữ cảnh | Bổ sung context được phép hoặc dùng INSUFFICIENT_CONTEXT |
| Nhãn đổi nhiều sau khi biết kết quả xử lý | Người gán đã dùng thông tin tương lai | Khóa snapshot và đào tạo lại về thời điểm dự đoán |

Không phải mọi bất đồng đều là lỗi của annotator. Nếu hai người đều áp dụng hợp lý theo tài liệu nhưng tài liệu cho phép hai cách hiểu, cần sửa **hướng dẫn** trước khi đổ lỗi cho người thực hiện.

## 8. Đo độ nhất quán giữa người gán nhãn

### 8.1. Tỷ lệ đồng thuận thô

Với hai người gán nhãn cùng N đơn vị, tỷ lệ đồng thuận:

**Pₒ = số đơn vị có nhãn trùng / N**.

Ví dụ hai người cùng gán 100 ticket và thống nhất 88 ticket:

**Pₒ = 88/100 = 88%**.

Chỉ số này dễ hiểu, nhưng không điều chỉnh mức trùng khớp có thể xuất hiện do ngẫu nhiên hoặc do một nhãn chiếm áp đảo.

### 8.2. Cohen’s kappa cho hai người, một nhãn danh nghĩa

Với hai người gán nhãn và nhãn nominal, có thể dùng **Cohen’s kappa**:

**κ = (Pₒ − Pₑ) / (1 − Pₑ)**,

trong đó:

- Pₒ: tỷ lệ đồng thuận quan sát.
- Pₑ: tỷ lệ đồng thuận kỳ vọng nếu hai người chọn nhãn độc lập theo phân phối nhãn biên của họ.

Giá trị κ càng cao thường cho thấy mức đồng thuận vượt ngẫu nhiên càng lớn, nhưng **không có một ngưỡng phổ quát áp dụng cho mọi bài toán**. Ngưỡng chấp nhận cần gắn với mức rủi ro và mục tiêu ứng dụng.

Kappa có thể thấp dù tỷ lệ đồng thuận thô cao khi một nhãn cực kỳ phổ biến hoặc phân phối nhãn lệch mạnh (**prevalence effect / kappa paradox**). Vì vậy, nên báo cáo đồng thời:

- Số mẫu và tỷ lệ đồng thuận thô.
- Kappa và phân phối nhãn của từng annotator.
- Ma trận nhầm lẫn giữa người gán.
- Bất đồng theo từng nhãn và nhóm dữ liệu.

### 8.3. Nhãn có thứ tự và nhiều người gán

- Với nhãn **ordinal** như U0 < U1 < U2, có thể dùng **weighted Cohen’s kappa** để bất đồng U0/U2 bị phạt nặng hơn U0/U1, theo trọng số được công bố.
- Với nhiều hơn hai annotator, dữ liệu thiếu hoặc thiết kế phức tạp, có thể cân nhắc **Krippendorff’s alpha** với mức đo phù hợp (nominal, ordinal, interval, ratio).
- Với **multi-label**, cần xác định cách tính theo từng nhãn (như đồng thuận nhị phân cho mỗi nhãn) hoặc chỉ số tập hợp; không áp dụng một kappa nominal đơn giản cho toàn bộ danh sách nhãn mà không nêu cách mã hóa.

**Độ đồng thuận không phải độ chính xác.** Hai người có thể nhất quán với nhau nhưng cùng hiểu sai định nghĩa nghiệp vụ. Để đánh giá độ đúng, cần mẫu chuẩn được chuyên gia xác nhận, tiêu chí nghiệp vụ và kiểm tra chất lượng độc lập.

## 9. Kiểm soát chất lượng trong quá trình gán nhãn

### 9.1. Pilot và hiệu chỉnh

Không nên bắt đầu gán hàng chục nghìn mẫu ngay khi taxonomy vừa viết. Nên chọn một **tập pilot** bao gồm:

- Các nhãn phổ biến.
- Các nhãn hiếm.
- Trường hợp gần ranh giới giữa hai nhãn.
- Trường hợp thiếu ngữ cảnh, ngoài phạm vi và mâu thuẫn.
- Dữ liệu từ nhiều nguồn hoặc nhiều nhóm người dùng nếu có.

Sau pilot, xem xét tỷ lệ bất đồng, nhãn bị lạm dụng, câu hỏi người gán thường phải hỏi và những trường hợp chưa có quy tắc. Sửa guideline, thử lại một tập mới hoặc tập có mẫu đã được làm rõ, rồi mới mở rộng.

### 9.2. Mẫu chuẩn và kiểm tra định kỳ

Có thể duy trì một tập **gold set** đã được chuyên gia phân xử. Trộn một phần mẫu chuẩn vào công việc để kiểm tra:

- Người gán có hiểu hướng dẫn và áp dụng ổn định không.
- Có nhãn nào thường bị nhầm với nhãn khác không.
- Chất lượng có giảm theo thời gian, tốc độ hoặc độ khó không.

Không nên dùng một bộ câu hỏi chuẩn quá dễ hoặc công khai đáp án cho tất cả annotator nếu mục tiêu là đo độc lập. Gold set cần được cập nhật khi guideline đổi; mẫu chuẩn theo phiên bản cũ có thể không còn phù hợp.

### 9.3. Kiểm tra tự động

Một số lỗi có thể bắt bằng validator:

- Mã nhãn không thuộc danh sách cho phép.
- Trường bắt buộc bị bỏ trống.
- annotation_status là INSUFFICIENT_CONTEXT nhưng intent_primary lại có giá trị không phù hợp với schema.
- intent_secondary trùng intent_primary.
- Evidence span không nằm trong văn bản nguồn.
- Mã phiên bản guideline bị thiếu.
- Giá trị urgency không thuộc tập U0/U1/U2.

Kiểm tra tự động không thay thế phân xử ngữ nghĩa. Nó chỉ phát hiện vi phạm cấu trúc và một số quy tắc có thể kiểm chứng bằng máy.

### 9.4. Lấy mẫu kiểm tra sau gán nhãn

Không chỉ kiểm tra ngẫu nhiên toàn bộ dữ liệu. Có thể kết hợp:

- **Random sample:** kiểm tra tổng thể.
- **Stratified sample:** lấy đủ mẫu ở từng nhãn, nhất là nhãn hiếm.
- **Disagreement sample:** ưu tiên các mẫu mà annotator bất đồng.
- **Boundary sample:** lấy các trường hợp gần ranh giới nhãn.
- **Drift sample:** lấy mẫu từ nguồn hoặc giai đoạn mới.

Khi báo cáo, ghi rõ cách lấy mẫu và tỷ trọng từng nhóm. Một mẫu kiểm tra thiên về ca khó không đại diện cho tỷ lệ lỗi trung bình của toàn bộ dataset; ngược lại, chỉ lấy mẫu ngẫu nhiên có thể bỏ sót nhãn hiếm nhưng rủi ro cao.

## 10. Schema lưu nhãn và dấu vết kiểm toán

Nhãn không nên chỉ là một cột văn bản không có lịch sử. Một bản ghi minh họa:

~~~json
{
  "item_id": "T42",
  "text_snapshot_id": "T42-v1",
  "intent_primary": "BILLING",
  "intent_secondary": ["REFUND_RETURN"],
  "urgency": "U1",
  "annotation_status": "CLEAR",
  "evidence_span": "đã bị trừ tiền hai lần",
  "rationale_code": "DUPLICATE_CHARGE",
  "annotator_id": "A017",
  "guideline_version": "1.2",
  "adjudication_status": "NOT_REQUIRED"
}
~~~

Đây là schema minh họa; khi triển khai cần xác định rõ kiểu dữ liệu, giá trị thiếu và quyền truy cập. Các trường quan trọng:

| Trường | Vai trò |
| --- | --- |
| item_id | Định danh ổn định của đơn vị |
| text_snapshot_id | Phiên bản nội dung được dùng khi gán |
| intent_primary | Nhãn chính theo taxonomy |
| intent_secondary | Danh sách nhãn phụ nếu bài toán cho phép |
| urgency | Nhãn mức độ khẩn cấp độc lập |
| annotation_status | CLEAR, AMBIGUOUS, INSUFFICIENT_CONTEXT hoặc OUT_OF_SCOPE |
| evidence_span | Phần văn bản làm căn cứ |
| rationale_code | Mã lý do theo guideline |
| annotator_id | Ai thực hiện lần gán |
| guideline_version | Phiên bản hướng dẫn được áp dụng |
| adjudication_status | Trạng thái phân xử |

Cần lưu cả **nhãn ban đầu**, **nhãn phân xử** và **lý do thay đổi** nếu muốn truy vết. Không ghi đè kết quả cũ mà không có lịch sử, vì khi thay taxonomy sẽ khó biết những bản ghi nào cần gán lại.

Thông tin định danh annotator và nội dung ticket có thể nhạy cảm; chỉ lưu trường cần thiết, giới hạn quyền truy cập và tuân thủ chính sách dữ liệu của tổ chức.

## 11. Ví dụ kiểm tra đồng thuận bằng Python

Đoạn mã sau minh họa cách tính tỷ lệ đồng thuận, Cohen’s kappa và ma trận nhầm lẫn giữa hai người gán nhãn cho **một trường intent nominal**. Đây là cách đo **mức đồng thuận**, không xác định ai đúng.

~~~python
from sklearn.metrics import cohen_kappa_score, confusion_matrix

# Hai người đã gán độc lập trên cùng các ticket.
annotator_a = [
    "BILLING",
    "DELIVERY",
    "ACCOUNT_ACCESS",
    "BILLING",
    "TECH_SUPPORT",
    "REFUND_RETURN",
    "BILLING",
    "OTHER",
]

annotator_b = [
    "BILLING",
    "DELIVERY",
    "TECH_SUPPORT",
    "BILLING",
    "TECH_SUPPORT",
    "REFUND_RETURN",
    "REFUND_RETURN",
    "OTHER",
]

labels = [
    "BILLING",
    "DELIVERY",
    "ACCOUNT_ACCESS",
    "REFUND_RETURN",
    "TECH_SUPPORT",
    "OTHER",
]

if len(annotator_a) != len(annotator_b):
    raise ValueError("Hai danh sách phải cùng số đơn vị")

if not annotator_a:
    raise ValueError("Không có mẫu để tính")

n = len(annotator_a)
agreements = sum(
    a == b for a, b in zip(annotator_a, annotator_b)
)
observed_agreement = agreements / n

kappa = cohen_kappa_score(
    annotator_a,
    annotator_b,
    labels=labels,
)

matrix = confusion_matrix(
    annotator_a,
    annotator_b,
    labels=labels,
)

print("Số mẫu:", n)
print("Đồng thuận thô:", observed_agreement)
print("Cohen's kappa:", kappa)
print("Thứ tự hàng/cột:", labels)
print("Ma trận nhầm lẫn:")
for row in matrix:
    print(row)
~~~

**Cách đọc:**

- Đường chéo của ma trận là số ticket hai người chọn cùng nhãn.
- Ô ngoài đường chéo chỉ ra cặp nhãn thường bị nhầm.
- Nếu ACCOUNT_ACCESS thường bị nhầm với TECH_SUPPORT, cần xem lại ví dụ phân biệt “không đăng nhập được” với “chức năng ứng dụng bị lỗi”.
- Nếu BILLING thường bị nhầm với REFUND_RETURN, cần bổ sung quy tắc dựa trên **mục tiêu khách muốn đạt**.

Trong thực tế, cần loại hoặc xử lý riêng những đơn vị **chưa được cả hai người gán**, theo quy tắc dữ liệu thiếu đã xác định. Không tự mã hóa thiếu thành OTHER. Với urgency có thứ tự, có thể tính weighted kappa; với nhiều annotator hoặc nhiều mức đo, cân nhắc Krippendorff’s alpha. Việc chọn chỉ số phải khớp với cấu trúc nhãn.

## 12. Từ nhãn người gán đến tập dữ liệu học máy

### 12.1. Không trộn nhãn chưa phân xử vào tập chuẩn

Một bản ghi AMBIGUOUS hoặc INSUFFICIENT_CONTEXT không nên bị ép thành nhãn thường chỉ để đủ số dòng. Tùy mục tiêu, có thể:

- Loại khỏi tập huấn luyện nhãn chính.
- Giữ riêng thành tập đánh giá khả năng từ chối (abstention).
- Dùng để thiết kế nhãn mới hoặc mở rộng taxonomy.
- Gán nhãn lại sau khi bổ sung ngữ cảnh được phép.

Cần báo cáo số lượng và tỷ lệ của từng trạng thái; nếu loại mẫu mà không báo, người đọc có thể hiểu sai phạm vi dữ liệu.

### 12.2. Chia tập để tránh rò rỉ

Nếu nhiều ticket đến từ cùng một khách hàng, cùng một cuộc hội thoại hoặc cùng một mẫu câu tự động, chia ngẫu nhiên từng dòng có thể khiến thông tin gần trùng xuất hiện ở cả train và test.

Một quy trình hợp lý cần xem xét:

- Chia theo **customer_id**, **conversation_id** hoặc nhóm liên quan để tránh cùng nguồn lọt qua hai tập.
- Nếu dự đoán dữ liệu tương lai, dùng **time-based split** để train trước và test sau.
- Phát hiện bản sao và near-duplicate trước khi chia.
- Chỉ dùng tập test sau khi đã chốt taxonomy, hướng dẫn và mô hình; không liên tục sửa quy tắc dựa trên kết quả test.

Nếu annotator nhìn thấy nhãn dự đoán của mô hình trong lúc gán, có thể xuất hiện **anchoring bias**. Trong giai đoạn tạo nhãn chuẩn, nên ẩn dự đoán hoặc có quy trình đánh giá riêng cho tác vụ human-in-the-loop.

### 12.3. Nhãn có thể thay đổi theo thời gian

Một taxonomy có thể thay đổi khi sản phẩm thêm tính năng, chính sách hỗ trợ đổi hoặc một nhãn quá rộng được tách thành hai nhãn. Cần:

1. Tăng phiên bản guideline.
2. Ghi ngày hiệu lực và lý do thay đổi.
3. Xác định những nhãn/mẫu bị ảnh hưởng.
4. Gán lại tập dữ liệu liên quan hoặc cung cấp mapping có kiểm chứng.
5. Đánh giá mô hình trên nhãn đã thống nhất phiên bản.

Không ghép nhãn của nhiều phiên bản rồi coi chúng tương đương nếu định nghĩa đã đổi. Nếu không thể gán lại toàn bộ dữ liệu, phải mô tả rõ phạm vi và giới hạn của tập huấn luyện.

## 13. Những lỗi thường gặp khi viết guideline

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ ghi tên nhãn, không định nghĩa | Mỗi người tự diễn giải | Viết định nghĩa, bao gồm/loại trừ và ví dụ |
| Nhãn chồng lấn nhưng không có ưu tiên | Tỷ lệ bất đồng cao | Định nghĩa intent chính, intent phụ hoặc quy tắc ưu tiên |
| Dùng OTHER cho mọi trường hợp khó | Mất thông tin về lý do không gán được | Tách OTHER, AMBIGUOUS, INSUFFICIENT_CONTEXT và OUT_OF_SCOPE |
| Không xác định đơn vị gán nhãn | Người đọc câu, người đọc cả hội thoại | Quy định rõ item và context |
| Cho phép xem thông tin tương lai | Nhãn không phù hợp thời điểm dự đoán | Dùng snapshot và khóa mốc thời gian |
| Chọn urgency theo cảm xúc | Ưu tiên sai sự cố | Dùng tiêu chí ảnh hưởng, phạm vi, workaround và SLA |
| Bỏ qua nhãn phụ trong yêu cầu nhiều ý | Mất thông tin cần thiết | Quy định single-label hay multi-label từ đầu |
| Không lưu evidence span | Khó phân xử và kiểm tra | Lưu đoạn bằng chứng ngắn và rationale code |
| Chỉ báo accuracy giữa hai annotator | Không thấy nhãn hiếm và dạng bất đồng | Báo raw agreement, kappa, ma trận và phân phối |
| Xem kappa là độ đúng | Hai người cùng sai vẫn có thể đồng thuận cao | Dùng gold set và đánh giá chuyên gia |
| Không version hóa hướng dẫn | Không tái lập được nhãn cũ | Lưu guideline_version và lịch sử thay đổi |
| Gán lại dữ liệu nhưng ghi đè lịch sử | Mất khả năng kiểm toán | Lưu phiên bản nhãn và adjudication |
| Chỉ lấy mẫu ngẫu nhiên | Có thể bỏ sót nhãn hiếm/rủi ro cao | Kết hợp random, stratified và disagreement sampling |
| Ép nhãn thiếu thành lớp âm | Mô hình học sai bản chất dữ liệu | Giữ missing/abstain riêng theo schema |

## 14. Quy trình xây dựng và vận hành guideline

Có thể triển khai theo các bước sau:

1. **Xác định quyết định mà mô hình hỗ trợ.** Viết câu hỏi dự đoán và thời điểm dự đoán.
2. **Chọn đơn vị và ngữ cảnh.** Quy định item, snapshot, trường được phép xem và dữ liệu bị cấm.
3. **Thiết kế taxonomy.** Đặt tên, định nghĩa, quan hệ loại trừ/chồng lấn, single-label/multi-label.
4. **Viết quy tắc quyết định.** Bao gồm thứ tự ưu tiên, ví dụ âm/dương, trường hợp mơ hồ và thiếu ngữ cảnh.
5. **Định nghĩa schema và dấu vết.** Quy định trường nhãn, evidence, annotator, phiên bản guideline và trạng thái phân xử.
6. **Đào tạo và pilot.** Cho nhiều người gán độc lập trên mẫu có đủ trường hợp phổ biến, hiếm và biên.
7. **Đo và phân tích bất đồng.** Dùng chỉ số phù hợp, đọc confusion matrix và tìm nguyên nhân gốc.
8. **Phân xử và hiệu chỉnh.** Chốt quy tắc, cập nhật guideline, tăng phiên bản và gán lại mẫu bị ảnh hưởng.
9. **Mở rộng gán nhãn và kiểm soát định kỳ.** Dùng gold set, lấy mẫu phân tầng, kiểm tra validator và theo dõi drift.
10. **Chuẩn bị dữ liệu ML.** Xử lý nhãn chưa rõ theo chính sách, chia tập tránh leakage và báo cáo chất lượng nhãn.

Một guideline không phải tài liệu viết một lần rồi để nguyên. Nó là **đặc tả vận hành có phiên bản**, được cập nhật khi xuất hiện trường hợp mới hoặc khi phân tích sai số cho thấy nhãn chưa đủ rõ.

## 15. Bài tập tự luyện

### Bài 1 — Xác định trạng thái gán nhãn

Với taxonomy ticket ở mục 3, hãy phân loại trạng thái cho các tình huống:

1. “Tôi muốn kiểm tra khoản thanh toán hôm qua.”
2. “Giúp tôi với.”
3. “Hãy dịch câu này sang tiếng Anh.”
4. “Đơn giao chậm. Tôi muốn hoàn tiền hoặc gửi lại, cách nào cũng được.”
5. “Tôi không đăng nhập được vì không nhận OTP.”

Với mỗi tình huống, nêu intent chính nếu có và lý do.

### Bài 2 — Viết quy tắc ranh giới

Hai người gán nhãn thường bất đồng giữa BILLING và REFUND_RETURN. Hãy viết một quy tắc ngắn dựa trên **kết quả khách muốn đạt**, kèm hai ví dụ dương và hai ví dụ âm.

### Bài 3 — Đọc tỷ lệ đồng thuận

Hai annotator cùng gán 200 ticket, đồng thuận 170 ticket.

1. Tính tỷ lệ đồng thuận thô.
2. Vì sao chưa thể suy ra Cohen’s kappa chỉ từ con số này?
3. Cần biết thêm thông tin gì để tính kappa?

### Bài 4 — Phân biệt lỗi guideline và lỗi thao tác

Trong pilot, nhiều người gán “không nhận OTP” thành TECH_SUPPORT, trong khi một nhóm khác chọn ACCOUNT_ACCESS.

1. Nêu một nguyên nhân có thể nằm trong guideline.
2. Viết cách sửa định nghĩa hoặc ví dụ để giảm bất đồng.
3. Đề xuất cách kiểm tra sau khi sửa.

### Bài 5 — Thiết kế schema

Hãy đề xuất schema tối thiểu cho một bản ghi ticket có thể lưu:

- intent chính;
- intent phụ;
- urgency;
- annotation_status;
- evidence span;
- annotator;
- phiên bản guideline.

Giải thích vì sao annotation_status không nên dùng chung trường với intent_primary.

### Bài 6 — Chất lượng tập dữ liệu

Một nhóm có 50.000 ticket. Họ chia ngẫu nhiên theo từng dòng, nhưng nhiều ticket của cùng một khách hàng xuất hiện ở cả train và test. Đồng thời, người gán nhãn được xem trạng thái giải quyết cuối cùng.

1. Nêu hai rủi ro đối với đánh giá mô hình.
2. Đề xuất cách chia dữ liệu phù hợp.
3. Giải thích vì sao phải khóa thời điểm thông tin được phép dùng khi gán nhãn.

---

## 16. Đáp án tự đối chiếu

**Bài 1.**

1. “Kiểm tra khoản thanh toán hôm qua”: **BILLING / CLEAR**, vì khách hỏi về giao dịch.
2. “Giúp tôi với”: **INSUFFICIENT_CONTEXT**, chưa có đối tượng hoặc mục đích cụ thể.
3. “Hãy dịch câu này sang tiếng Anh”: **OUT_OF_SCOPE**, nếu tác vụ chỉ phân loại ticket hỗ trợ.
4. “Đơn giao chậm. Tôi muốn hoàn tiền hoặc gửi lại, cách nào cũng được”: **AMBIGUOUS** nếu hai kết quả ngang nhau và schema chỉ cho một intent chính; nếu schema cho phép multi-label thì gán cả DELIVERY và REFUND_RETURN theo quy tắc đã công bố.
5. “Không đăng nhập được vì không nhận OTP”: **ACCOUNT_ACCESS / CLEAR**, vì mục tiêu chính là truy cập tài khoản; TECH_SUPPORT chỉ là nhãn phụ nếu schema và guideline cho phép.

**Bài 2.**

Một quy tắc hợp lý: “Chọn REFUND_RETURN khi khách yêu cầu nhận lại tiền hoặc trả hàng; chọn BILLING khi khách tra cứu, xác nhận, khiếu nại số tiền/giao dịch/hóa đơn nhưng chưa yêu cầu hoàn trả.”

Ví dụ dương REFUND_RETURN: “Đơn bị hủy, hãy hoàn lại tiền”; “Tôi muốn trả sản phẩm và nhận lại khoản đã thanh toán”. Ví dụ âm: “Tôi đã bị trừ tiền chưa?”; “Gửi lại hóa đơn thanh toán cho tôi”. Hai ví dụ âm thuộc BILLING nếu không có yêu cầu hoàn tiền.

**Bài 3.**

1. Tỷ lệ đồng thuận thô = **170/200 = 85%**.
2. Cohen’s kappa cần ước lượng đồng thuận kỳ vọng do phân phối nhãn biên của hai annotator; cùng 85% có thể cho κ khác nhau khi phân phối nhãn khác.
3. Cần biết mỗi annotator đã gán bao nhiêu mẫu vào từng nhãn, hoặc toàn bộ cặp nhãn theo từng ticket để lập bảng chéo.

**Bài 4.**

1. Guideline có thể chưa phân biệt yêu cầu truy cập tài khoản với lỗi kỹ thuật của hệ thống gửi OTP.
2. Bổ sung quy tắc: “Nếu kết quả khách muốn đạt là đăng nhập/xác thực tài khoản, chọn ACCOUNT_ACCESS; chỉ chọn TECH_SUPPORT khi yêu cầu chính là xử lý lỗi kỹ thuật của chức năng gửi/nhận OTP và không phải yêu cầu hỗ trợ truy cập.” Thêm ví dụ dương và âm cho cả hai nhãn.
3. Cho annotator gán độc lập một tập pilot mới có cả trường hợp OTP không đến, OTP sai, hệ thống gửi OTP bị lỗi diện rộng; đo bất đồng theo cặp nhãn và phân xử các ca còn lại.

**Bài 5.**

Schema tối thiểu có thể gồm:

~~~json
{
  "item_id": "T42",
  "intent_primary": "BILLING",
  "intent_secondary": ["REFUND_RETURN"],
  "urgency": "U1",
  "annotation_status": "CLEAR",
  "evidence_span": "đã bị trừ tiền hai lần",
  "annotator_id": "A017",
  "guideline_version": "1.2"
}
~~~

annotation_status mô tả **độ rõ và khả năng gán nhãn của bản ghi**, còn intent_primary mô tả **loại yêu cầu**. Nếu gộp chúng, các giá trị như AMBIGUOUS và BILLING trở thành các lớp cùng một trục, khiến mô hình và thống kê không còn diễn giải đúng.

**Bài 6.**

1. Chia ngẫu nhiên từng dòng có thể tạo **rò rỉ theo khách hàng/cuộc hội thoại**: mô hình nhìn thấy mẫu rất giống trong train và test. Cho annotator xem trạng thái cuối có thể tạo **rò rỉ tương lai** nếu mục tiêu là dự đoán từ ticket lúc mới mở.
2. Chia theo customer_id hoặc conversation_id để các nhóm liên quan chỉ thuộc một tập; nếu mục tiêu dự báo tương lai, dùng thêm time-based split.
3. Khóa snapshot giúp nhãn và đặc trưng phản ánh đúng thông tin có sẵn ở thời điểm dự đoán, tránh gán nhãn dựa trên kết quả xử lý xảy ra sau đó.

## 17. Ghi nhớ

- Hướng dẫn gán nhãn là **đặc tả vận hành** cho mục tiêu học máy; phải xác định đơn vị, ngữ cảnh và thời điểm dữ liệu.
- Mỗi nhãn cần có **định nghĩa, điều kiện bao gồm/loại trừ, ví dụ và quy tắc ưu tiên**.
- **OTHER**, **AMBIGUOUS**, **INSUFFICIENT_CONTEXT** và **OUT_OF_SCOPE** không thay thế cho nhau.
- Intent, urgency và sentiment là các trục khác nhau; không trộn vào một nhãn nếu bài toán cần dự đoán riêng.
- Gán nhãn độc lập, phân xử dựa trên bằng chứng, lưu evidence và phiên bản guideline để có thể kiểm tra lại.
- **Raw agreement, Cohen’s kappa, weighted kappa và Krippendorff’s alpha** có điều kiện sử dụng khác nhau; đồng thuận không đồng nghĩa với độ đúng.
- Chất lượng dữ liệu cần được kiểm soát xuyên suốt bằng pilot, gold set, lấy mẫu phân tầng, validator và kiểm tra thay đổi theo thời gian.
- Chỉ dùng thông tin có sẵn tại thời điểm dự đoán, giữ lịch sử nhãn và chia tập để tránh rò rỉ.

Một bộ dữ liệu có nhiều dòng chưa chắc là một bộ dữ liệu tốt. Điều quyết định là **mỗi nhãn có cùng ý nghĩa với mọi người gán, có bằng chứng để kiểm tra và phù hợp với quyết định mà mô hình sẽ hỗ trợ hay không**.
