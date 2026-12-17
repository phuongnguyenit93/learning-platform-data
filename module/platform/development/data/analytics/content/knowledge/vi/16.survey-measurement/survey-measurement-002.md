# Viết câu hỏi trung lập và kiểm tra cách người trả lời hiểu câu hỏi

Một nhóm sản phẩm muốn biết khách đặt thuê có hiểu số tiền hiển thị trước khi xác nhận đơn hay không. Nếu hỏi **“Bạn có đồng ý rằng ứng dụng đã hiển thị phí rất minh bạch và dễ hiểu không?”**, nhiều người có thể chọn “Đồng ý” vì câu hỏi đã gợi sẵn đánh giá tích cực, gộp hai thuộc tính vào một câu và khiến việc trả lời trái ý người hỏi trở nên khó khăn. Kết quả khảo sát có thể trông đẹp nhưng **không đo đúng điều nhóm cần biết**.

Bài thuộc chương **Đo lường trong khảo sát** của học phần **DATA_ANALYTICS**. Học phần hướng tới việc chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Ở đây, trọng tâm là hai kỹ năng trước khi thu thập dữ liệu khảo sát quy mô lớn: **soạn câu hỏi trung lập, có thể trả lời** và **kiểm tra bằng quan sát thực tế xem người tham gia hiểu câu hỏi theo cách nào**.

**Nguyên tắc cốt lõi:** người nghiên cứu biết mình muốn đo điều gì **không có nghĩa** người trả lời sẽ đọc câu hỏi theo cách đó. Câu hỏi tốt cần tránh áp đặt, quy định rõ đối tượng và khoảng thời gian, cho phép trả lời thành thật, sau đó được kiểm tra bằng **phỏng vấn nhận thức (cognitive interviewing)** và thử nghiệm nhỏ.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Chuyển một câu hỏi kinh doanh thành **khái niệm cần đo (construct)**, đơn vị quan sát và tập người được hỏi.
2. Nhận diện câu hỏi **dẫn dắt, có định kiến, hàm ý giả định, hai ý trong một câu**, từ ngữ cảm tính hoặc không có mốc thời gian.
3. Viết câu hỏi trung lập bằng ngôn ngữ dễ hiểu, có **một trọng tâm**, khoảng hồi tưởng cụ thể và lựa chọn trả lời cân đối.
4. Phân biệt **ý kiến chủ quan**, **ký ức về hành vi** và **hành vi thực tế trong log**; biết giới hạn của từng nguồn.
5. Thiết kế buổi **cognitive interview** gồm nhiệm vụ trả lời, *think-aloud* và câu hỏi gợi mở trung lập để kiểm tra cách hiểu.
6. Nhận diện lỗi ở bốn bước: **hiểu câu hỏi**, **truy xuất ký ức**, **hình thành phán đoán**, **ánh xạ ý nghĩ sang phương án trả lời**.
7. Mã hóa vấn đề theo từng người/câu hỏi, sửa bản thảo theo vòng lặp và **không suy diễn tỷ lệ lỗi từ mẫu thử nhỏ**.
8. Thiết kế checklist kiểm tra chất lượng trước khi phát hành khảo sát phục vụ phân tích và ra quyết định.

## 2. Vì sao câu hỏi không trung lập làm sai dữ liệu?

Khảo sát không trực tiếp quan sát suy nghĩ người trả lời. Nhà nghiên cứu đưa ra câu chữ và lựa chọn, người tham gia tự giải thích rồi chuyển suy nghĩ thành câu trả lời. Chỉ một từ như **“minh bạch”**, **“hợp lý”**, **“thường xuyên”** hoặc **“gần đây”** có thể được hiểu khác nhau giữa hai người.

Ví dụ:

| Cách hỏi | Vấn đề | Thông tin dễ bị sai lệch |
|---|---|---|
| “Bạn có hài lòng với quy trình đặt thuê **nhanh chóng và tiện lợi** của chúng tôi không?” | Gợi đánh giá tốt, hai thuộc tính | Sự hài lòng bị pha với tốc độ và sự tiện lợi |
| “Bạn thấy ứng dụng **quá khó sử dụng** ở mức nào?” | Giả định ứng dụng khó | Người chưa gặp khó khăn vẫn bị đặt trong khung tiêu cực |
| “Bạn có **thường xuyên** kiểm tra phí trước khi đặt không?” | Không xác định “thường xuyên” | Mỗi người dùng một ngưỡng tần suất |
| “Phí giao **có rõ ràng và hợp lý** không?” | Hai tiêu chí trong một câu | Không biết người trả lời đánh giá tiêu chí nào |
| “Bạn đã đọc **tất cả điều khoản** trước khi đặt, đúng không?” | Dễ kích hoạt mong muốn trả lời theo chuẩn mực | Tự báo cáo vượt quá hành vi thật |
| “Bạn đánh giá thế nào về **phí ẩn** của hệ thống?” | Mặc định có phí ẩn trước khi đo | Trả lời bị dẫn theo giả định chưa xác thực |

**Trung lập không có nghĩa là vô nghĩa hoặc mơ hồ.** Một câu hỏi cụ thể, thẳng thắn về trải nghiệm xấu vẫn có thể trung lập. Ví dụ: “Trong lần đặt thuê gần nhất, bạn có gặp bước nào khó hiểu không?” không cần thêm “hẳn là rất khó chịu” hoặc “ứng dụng đã hoạt động tốt”.

### 2.1. Câu hỏi trung lập khác câu hỏi “không có cảm xúc” thế nào?

Có những khái niệm cần đo chính cảm xúc hoặc đánh giá: mức hài lòng, mức tin tưởng, cảm nhận về khó/dễ. Khi đó câu hỏi **có thể chứa từ “hài lòng” hoặc “khó hiểu”**, miễn là:

- Không **định sẵn** câu trả lời tích cực hoặc tiêu cực.
- Không dùng từ khen/chê làm người trả lời ngại bất đồng.
- Có hai phía cân đối trong câu hỏi và thang trả lời khi phù hợp.
- Đo **một** khái niệm được xác định rõ, trong một **bối cảnh** có thể nhớ lại.
- Người tham gia có cách nói **không biết, không nhớ, chưa trải nghiệm** khi đó là câu trả lời thật.

Không có câu chữ nào bảo đảm triệt tiêu mọi thiên lệch. “Trung lập” là **tiêu chí cần đánh giá và kiểm tra**, không phải chứng chỉ đạt được chỉ vì bỏ vài tính từ.

## 3. Trước khi viết: chuyển câu hỏi kinh doanh thành cấu trúc đo lường

Một câu hỏi quản lý thường rộng: “Khách có hiểu giá không?”. Nếu hỏi thẳng “Giá có minh bạch không?”, ta chưa biết “giá” là giá thuê mỗi ngày, phí giao, tiền đặt cọc hay tổng số tiền dự kiến ở bước xác nhận.

Cần thống nhất **năm thành phần**:

| Thành phần | Câu hỏi cần trả lời | Ví dụ minh họa |
|---|---|---|
| **Mục tiêu quyết định** | Kết quả sẽ giúp quyết định gì? | Có cần điều chỉnh cách trình bày tổng tiền ở bước xác nhận? |
| **Construct** | Đo khái niệm nào, không đo nhầm cái gì? | Mức độ **dễ hiểu của thông tin tổng tiền dự kiến** theo cảm nhận |
| **Đơn vị quan sát** | Một người, một lượt đặt hay một màn hình? | Một người đánh giá **lần đặt thuê gần nhất** trong kỳ |
| **Khung tham chiếu** | Hành vi/đánh giá ở lúc nào, kênh nào? | Lần đặt thuê đã xác nhận **trong 30 ngày trước ngày trả lời** |
| **Nguồn dữ liệu bổ trợ** | Điều gì phải kiểm tra ngoài khảo sát? | Màn hình thực tế theo phiên bản, log luồng đặt, dữ liệu phí hiển thị |

**Không đồng nhất ba chỉ số sau:**

- **Đã thấy thông tin:** người trả lời **nhớ rằng có nhìn thấy** phần tổng tiền.
- **Hiểu thông tin:** người trả lời **tự đánh giá** dễ/khó hiểu hoặc **diễn giải đúng** thông tin theo một tiêu chí độc lập.
- **Đã thanh toán đúng số tiền:** cần bằng chứng từ giao dịch thanh toán và quy tắc đối soát, **không thể xác nhận chỉ từ một câu khảo sát**.

Nếu mục tiêu là kiểm tra **tính đúng đắn của phép cộng phí** trên giao diện, khảo sát cảm nhận **không thay được** kiểm thử chức năng hay đối soát tiền. Nếu mục tiêu là hiểu tại sao khách bối rối, khảo sát và phỏng vấn nhận thức có thể giúp phát hiện chỗ cần nghiên cứu sâu.

### 3.1. Đặt lại bài toán bằng một câu đo lường

Ví dụ mục tiêu cụ thể:

> “Trong số những người **tự xác nhận ít nhất một đơn thuê** trên kênh số của nền tảng trong **30 ngày qua**, đo mức **dễ/khó hiểu tự báo cáo** về **thông tin tổng tiền dự kiến tại bước ngay trước khi xác nhận** của **lần đặt thuê gần nhất**.”

Từ đó đã rõ một số điều, nhưng vẫn cần xác nhận với nhóm sản phẩm: màn hình có bước xác nhận đó ở **mọi phiên bản app/web** hay không; tên gọi “tổng tiền dự kiến” có thực sự xuất hiện không; con số có bao gồm đặt cọc/chiết khấu/phí giao hay chưa. **Không được tự tạo ra định nghĩa phí của sản phẩm**.

### 3.2. Khung thời gian là lựa chọn đo lường

“Gần đây” có thể nghĩa là hôm qua đối với người này, ba tháng trước đối với người khác. “Trong 30 ngày” tạo mốc rõ hơn nhưng **không bảo đảm trí nhớ chính xác**, đặc biệt nếu người dùng đã có nhiều đơn hoặc thông tin phí không nổi bật.

Khi cần hỏi sự kiện gần nhất, ghi rõ:

- **Loại sự kiện:** đơn đã **xác nhận**, không phải giỏ hàng chưa đặt.
- **Cách chọn:** **đơn gần nhất** nếu có nhiều đơn, tránh tự chọn đơn đáng nhớ nhất.
- **Khoảng thời gian:** 30 ngày trước thời điểm trả lời; khi khảo sát kéo dài nhiều ngày, khoảng này **trượt theo ngày của từng người**.
- **Mốc quy trình:** ngay trước khi nhấn nút xác nhận; tên nút có thể khác giữa các phiên bản và cần được kiểm tra.
- **Người thao tác:** đã **tự thực hiện** bước này; người đặt qua điện thoại/hỗ trợ có thể thuộc nhóm khác.

Khung thời gian dài hơn có thể tăng số người đủ điều kiện nhưng giảm chất lượng hồi tưởng. Cần chọn theo hành vi được hỏi và thử nghiệm, không coi 30 ngày là công thức chung.

## 4. Bảy nguyên tắc viết câu hỏi trung lập

### 4.1. Không gợi sẵn câu trả lời

**Dẫn dắt:**

> “Bạn có đồng ý rằng việc hiển thị tổng tiền mới **rõ ràng hơn nhiều** không?”

**Trung lập hơn:**

> “So với lần đặt thuê trước đó, bạn thấy thông tin tổng tiền ở lần gần nhất **dễ hiểu hơn, khó hiểu hơn hay không khác**?”

Câu sửa chỉ phù hợp khi người tham gia **đã trải nghiệm cả hai phiên bản và có thể nhớ lại**. Nếu chưa từng dùng bản cũ, phải có lựa chọn “Chưa trải nghiệm cả hai/không thể so sánh”. Nếu mục tiêu chỉ đo trải nghiệm hiện tại, **không cần đặt câu so sánh**.

### 4.2. Một câu hỏi đo một ý

**Hai ý trong một câu (double-barreled):**

> “Phí giao và tiền đặt cọc có **rõ ràng và hợp lý** không?”

Có thể có tới **bốn** yếu tố: phí giao, tiền cọc, sự rõ ràng, tính hợp lý. Một người thấy cọc rõ nhưng cao, phí giao thấp nhưng khó hiểu sẽ không biết chọn đáp án gì.

Tách theo nhu cầu thực tế, ví dụ:

- “Bạn thấy cách hiển thị **phí giao** ở lần đặt đó dễ hay khó hiểu?”
- “Bạn thấy cách hiển thị **tiền đặt cọc** ở lần đặt đó dễ hay khó hiểu?”

**Chỉ hỏi khi khoản đó có áp dụng và người dùng đã thấy**. Đừng thêm hai câu chỉ vì đã có hai trường dữ liệu: khảo sát dài hơn có thể làm người tham gia mệt và trả lời qua loa.

### 4.3. Tránh giả định chưa được xác minh

**Hàm ý sai:**

> “Điều gì làm bạn khó chịu nhất vì **phí bị ẩn**?”

Câu này giả định có phí bị ẩn và người trả lời khó chịu.

**Trung lập hơn:**

> “Trong lần đặt gần nhất, có khoản tiền nào bạn **không biết đến trước khi xác nhận** không?”

Lựa chọn có thể là **Có**, **Không**, **Không nhớ**. Nếu người tham gia chọn “Có”, mới hỏi tiếp **“Nếu muốn, bạn có thể mô tả khoản đó?”**. Kết quả vẫn là **tự báo cáo**, chưa xác nhận khoản phí thật sự bị ẩn.

### 4.4. Dùng từ thông dụng, giải thích thuật ngữ nghiệp vụ

Tránh yêu cầu khách phải hiểu các khái niệm nội bộ như **GMV, preauthorization, settlement, chargeback, funnel, take rate**.

Thay vì: “Bạn có hiểu khoản **preauth** không?”, có thể viết:

> “Trước khi xác nhận, bạn có nhìn thấy thông tin về **khoản tiền được giữ tạm thời trên phương thức thanh toán**, nếu đơn của bạn có khoản này, không?”

Tuy nhiên, câu này **chỉ đúng** nếu sản phẩm thực sự có cơ chế giữ tiền như vậy. Khi thuật ngữ có ý nghĩa pháp lý/tài chính, cần xác nhận với đội phụ trách trước khi định nghĩa lại bằng ngôn ngữ đời thường. Ngôn ngữ dễ hiểu **không được làm sai nội dung**.

### 4.5. Dùng mốc cụ thể thay cho từ mơ hồ

| Từ dễ hiểu khác nhau | Cách cải thiện khi có thể |
|---|---|
| “Thường xuyên” | “Trong **5 lần đặt thuê gần nhất**, có bao nhiêu lần…” nếu người dùng nhớ được; hoặc dùng một khoảng thời gian cụ thể |
| “Gần đây” | “Trong **30 ngày qua**” |
| “Nhanh” | “Bạn chờ từ lúc gửi yêu cầu đến khi nhận phản hồi khoảng bao lâu?” nếu có thể ước lượng |
| “Phí cao” | “Bạn đánh giá **mức phí** như thế nào?” với thang cân đối và đơn vị/bối cảnh rõ |
| “Dễ dùng” | Xác định **tác vụ**: tìm thiết bị, nhập địa chỉ hay xác nhận đơn |

**Độ cụ thể phải phù hợp khả năng nhớ.** Việc hỏi “chính xác bao nhiêu phút” khi người dùng không có đồng hồ ghi nhận có thể tạo **độ chính xác giả**. Nếu cần con số chính xác, cân nhắc dùng log và hỏi cảm nhận riêng.

### 4.6. Tránh tạo áp lực “trả lời đẹp”

**Dễ gây mong muốn xã hội (social desirability):**

> “Là một khách hàng cẩn thận, bạn có luôn đọc kỹ tất cả điều khoản không?”

Trung lập hơn:

> “Trong lần đặt gần nhất, trước khi xác nhận, bạn đã xem phần điều khoản ở mức nào?”

Các phương án nếu phù hợp: **Không mở**, **Mở nhưng chỉ xem lướt**, **Đọc một phần**, **Đọc toàn bộ**, **Không nhớ**.

Không dùng phần mở đầu phán xét hành vi nào tốt/xấu. Với chủ đề nhạy cảm, có thể cân nhắc hình thức **tự điền riêng tư**, không yêu cầu giải thích công khai và giảm dữ liệu định danh không cần thiết.

### 4.7. Không đưa thông tin giải thích vào câu hỏi theo cách làm thay đổi ký ức

Nếu muốn biết người dùng **đã tự hiểu** tổng tiền thế nào, việc vừa giải thích “tổng tiền gồm tiền thuê, phí giao và đặt cọc” rồi hỏi họ có hiểu không sẽ **gợi sẵn đáp án**. Trong phỏng vấn nhận thức, nên hỏi **cách hiểu tự phát trước**, sau đó mới dùng định nghĩa nếu mục đích là kiểm tra câu chữ hoặc phương án thay thế.

Khi khảo sát chính thức cần định nghĩa thống nhất, hãy hiển thị định nghĩa **trước mọi người cùng điều kiện**, nhưng nhận biết rằng câu trả lời khi đã có định nghĩa khác với **khả năng hiểu giao diện ban đầu**.

## 5. Lựa chọn trả lời có thể dẫn dắt dù câu hỏi trung lập

Một câu hỏi nghe bình thường vẫn có thể gây sai lệch nếu các lựa chọn **không bao quát hoặc không cân đối**.

### 5.1. Thang cân đối, một chiều

Ví dụ câu hỏi:

> “Trong lần đặt thuê gần nhất, bạn thấy thông tin tổng tiền dự kiến dễ hay khó hiểu?”

Một thang năm mức có thể là:

1. Rất khó hiểu.
2. Khó hiểu.
3. Không dễ cũng không khó.
4. Dễ hiểu.
5. Rất dễ hiểu.

Thang này có hai phía cân đối quanh điểm giữa. Nếu chỉ có “Tương đối dễ”, “Dễ”, “Rất dễ”, “Cực kỳ dễ”, người trả lời **không có chỗ diễn đạt khó hiểu**.

**Điểm giữa không giống “Không biết/Không nhớ”.** Người trả lời có thể đã đọc và đánh giá trung tính; một người khác có thể không nhớ nội dung đã đọc. Không được ép hai trạng thái này vào cùng một đáp án.

### 5.2. Phương án “không áp dụng”, “không nhớ”, “không đủ thông tin”

Có thể cần các lựa chọn bổ sung, tùy câu hỏi:

- **Không nhớ**: đã trải nghiệm nhưng không nhớ chi tiết.
- **Không nhìn thấy thông tin**: người trả lời khẳng định không thấy, khác với không nhớ.
- **Có thấy nhưng không đọc đủ để đánh giá**: không thể cho điểm dễ/khó.
- **Không áp dụng**: ví dụ đơn không có khoản đặt cọc; không nên buộc người trả lời đánh giá khoản cọc.
- **Không muốn trả lời**: cần cân nhắc với câu hỏi nhạy cảm hoặc yêu cầu riêng tư.

Các phương án này không nhất thiết phải thêm cho **mọi** câu hỏi. Thừa lựa chọn có thể tăng tải nhận thức. Nên kiểm tra xem người tham gia có hiểu **sự khác nhau** giữa các phương án không.

### 5.3. Một lựa chọn có thể bị hiểu theo nhiều nghĩa

“Bình thường” có thể mang nghĩa **không tốt cũng không xấu**, **giống như mọi lần** hoặc **không nhớ**. Nếu muốn điểm giữa trên thang dễ/khó, “**Không dễ cũng không khó**” rõ hơn.

Các mức thời gian hoặc số tiền phải:

- **Không chồng lấn** (ví dụ 0–5, trên 5–10, trên 10–20 phút).
- **Bao trùm trường hợp thực tế** hoặc có “Khác/Không biết” hợp lý.
- Giữ cùng đơn vị, tránh trộn phút với giờ hoặc VND với nghìn VND.
- Có số mức vừa đủ với độ chính xác người trả lời có thể nhớ.

### 5.4. Không lạm dụng câu hỏi đồng ý/không đồng ý

“Bạn đồng ý ứng dụng minh bạch không?” dễ chịu tác động của xu hướng **đồng ý với phát biểu (acquiescence)** và không đo được mức độ cụ thể của trải nghiệm.

Khi có thể, hỏi trực tiếp đối tượng cần đo: “**Bạn thấy phần thông tin đó dễ hay khó hiểu?**” thay vì đặt một nhận định có sẵn rồi yêu cầu đồng ý. Nhưng một số thang chuẩn hóa có thiết kế riêng và bằng chứng đo lường; không tự thay đổi nội dung của thang đã được kiểm định nếu còn muốn so sánh kết quả.

### 5.5. Bỏ qua câu hỏi bằng nhánh logic

Nếu người tham gia chưa từng nhìn thấy thông tin tổng tiền, không nên buộc họ đánh giá thông tin đó **rất dễ hiểu hay rất khó hiểu**.

Ví dụ:

~~~mermaid
flowchart TD
    A["Người đủ điều kiện: tự xác nhận đơn gần nhất trong 30 ngày"] --> B["Q1. Có nhớ nhìn thấy tổng tiền dự kiến không?"]
    B -- "Có" --> C["Q2. Mức dễ/khó hiểu của thông tin"]
    B -- "Không / Không nhớ" --> D["Không hỏi Q2 về mức dễ hiểu"]
    C --> E["Ghi Q2 hợp lệ, không nhớ hoặc chưa đọc đủ"]
    D --> F["Kết thúc phần này hoặc hỏi câu phù hợp khác"]
    E --> F
~~~

**Nhánh logic ảnh hưởng mẫu số**: tỷ lệ “dễ hiểu” tính trên những người đủ điều kiện **đã báo rằng có thấy** phần thông tin và **đã đưa ra đánh giá hợp lệ**, không phải mặc nhiên trên toàn bộ người nhận khảo sát.

## 6. Thiết kế bảng hỏi mẫu: từ câu dẫn dắt tới câu hỏi có thể kiểm tra

**Tình huống minh họa hoàn toàn giả định:** nền tảng cho thuê muốn hiểu cách khách cảm nhận thông tin tổng tiền trước khi xác nhận đơn. Không giả định ứng dụng thực tế đã có nhãn nút, cấu trúc phí hay hành trình giao diện giống hệt ví dụ.

### 6.1. Bản nháp A chưa đạt

| Mã | Câu hỏi bản A | Vấn đề dự kiến |
|---|---|---|
| A1 | “**Gần đây**, bạn có thấy bảng giá của chúng tôi **minh bạch và hợp lý** không?” | “Gần đây” mơ hồ; “minh bạch và hợp lý” hai ý; gợi câu trả lời |
| A2 | “**Tại sao** bạn không đọc kỹ các khoản phí?” | Giả định đã không đọc; giọng trách móc |
| A3 | “Bạn có **luôn** xem đầy đủ thông tin ở bước thanh toán không?” | “Luôn”, “đầy đủ”, “bước thanh toán” không được định nghĩa; dễ trả lời theo chuẩn mực |

Nếu chỉ sửa “minh bạch” thành “rõ ràng” mà vẫn giữ hai ý, mẫu sẽ còn lỗi. Cần quay lại **construct và đối tượng tham chiếu**.

### 6.2. Bản B được đề xuất để đem đi thử nhận thức

**Lời dẫn:**

> “Các câu tiếp theo nói về **lần đặt thuê gần nhất mà bạn tự xác nhận trên ứng dụng hoặc website trong 30 ngày qua**. Khi nhắc đến *bước xác nhận*, chúng tôi nói đến **màn hình ngay trước khi bạn gửi yêu cầu đặt thuê**. Nếu không nhớ rõ, bạn có thể chọn ‘Không nhớ’.”

Lời dẫn này cần được đối chiếu với **quy trình thật của từng phiên bản**. Nếu giao diện không có màn hình tương ứng, phải sửa trước khi khảo sát; không được giả định tên bước bằng nhau giữa app và web.

**Câu Q1 – Khả năng nhớ việc nhìn thấy thông tin**

> “Trong lần đặt thuê đó, ngay trước khi xác nhận, bạn có nhìn thấy **thông tin về tổng số tiền dự kiến** trên màn hình không?”

Phương án: **Có**, **Không**, **Không nhớ**.

Q1 đo **ký ức tự báo cáo về việc nhìn thấy**, không xác minh log hiển thị hay chứng minh thông tin thực sự đã có/không có. Nếu người dùng không tự thao tác bước xác nhận, người đó **không thuộc tập đích của khối câu này**; cần có bước sàng lọc phù hợp.

**Câu Q2 – Cảm nhận về mức dễ hiểu, chỉ hỏi nếu Q1 = Có**

> “Bạn thấy **thông tin tổng số tiền dự kiến** trong lần đặt đó **dễ hay khó hiểu**?”

Phương án: **Rất khó hiểu**, **Khó hiểu**, **Không dễ cũng không khó**, **Dễ hiểu**, **Rất dễ hiểu**, **Có thấy nhưng không đọc đủ để đánh giá**, **Không nhớ**.

Năm mức đầu là thang đánh giá. Hai phương án cuối **không được quy thành điểm 3 hoặc điểm 0**. Tỷ lệ chọn “Dễ hiểu/Rất dễ hiểu” cần nêu cả số đã trả lời hợp lệ và số chọn hai phương án ngoài thang.

**Câu Q3 – Gợi ý thu thập mô tả tự do, không bắt buộc**

> “Nếu còn nhớ, bạn có thể mô tả bằng lời của mình **‘tổng số tiền dự kiến’** trong lần đặt đó có nghĩa là gì?”

Q3 có thể dùng trong **phỏng vấn nhận thức** để kiểm tra cách hiểu. Nếu đưa vào khảo sát chính thức, cần cân nhắc độ dài, tính riêng tư, khả năng trả lời và kế hoạch mã hóa câu trả lời mở. Không dùng câu này như một “bài kiểm tra đúng/sai” nếu định nghĩa tổng tiền tại nguồn còn chưa được xác nhận.

### 6.3. Cần đo tách biệt điều gì?

| Ý định nghiên cứu | Câu phù hợp | Điều không được kết luận |
|---|---|---|
| Người dùng **nhớ có thấy** tổng tiền không? | Q1 | Không thể chứng minh giao diện đã/không hiển thị |
| Người dùng **cảm thấy** thông tin dễ hiểu ra sao? | Q2 | Chưa chứng minh họ tính đúng tổng tiền |
| Người dùng **diễn giải** “tổng tiền dự kiến” thế nào? | Q3 và phỏng vấn nhận thức | Không tự biết họ có đọc đúng con số thật |
| Số tiền hiển thị có **đúng** không? | Log/screenshot kiểm thử có quyền và đối soát nghiệp vụ | Không thể xác nhận chỉ bằng Q1–Q3 |
| Người dùng có **bị thu phí bất ngờ** không? | Câu hỏi sự kiện riêng và dữ liệu giao dịch nếu cần | Không suy từ đánh giá dễ/khó hiểu |

Điều quan trọng là **mỗi câu chỉ đo một lát cắt**, không cố dùng một câu để đồng thời đo khả năng nhớ, sự hài lòng, độ rõ ràng, tính hợp lý và tính đúng của phí.

## 7. Kiểm tra người trả lời hiểu câu hỏi: phỏng vấn nhận thức là gì?

**Cognitive interviewing** là kỹ thuật cho một số người thuộc tập đích thử trả lời câu hỏi, rồi dùng quan sát và câu gợi mở để hiểu **họ đọc, nhớ, suy nghĩ và chọn đáp án như thế nào**.

Mục đích khác với phỏng vấn khám phá nhu cầu:

- **Phỏng vấn nhu cầu:** tìm hiểu vấn đề/động cơ/tình huống của người dùng, có thể phát sinh chủ đề mới.
- **Phỏng vấn nhận thức:** thử **một câu hỏi cụ thể**, xem nó có đo đúng construct dự định không và phát hiện chỗ người tham gia hiểu khác.
- **Thử nghiệm khả dụng của giao diện:** xem người dùng thao tác trên sản phẩm thực tế; có thể bổ trợ nhưng không thay thế kiểm tra câu chữ khảo sát.
- **Pilot survey:** chạy toàn bộ bảng hỏi ở điều kiện gần thực tế để kiểm tra logic, thiết bị, thời gian, tỷ lệ bỏ giữa chừng và dữ liệu trả về.

Trong thực hành thường xem bốn công đoạn xử lý câu hỏi. Một câu có thể thất bại ở nhiều công đoạn.

### 7.1. Bốn công đoạn nhận thức khi trả lời

| Công đoạn | Người trả lời cần làm | Dấu hiệu vấn đề | Gợi ý kiểm tra trung lập |
|---|---|---|---|
| **Comprehension – hiểu** | Giải thích ý của từ, câu, phạm vi | Hiểu “lần gần nhất” là lần mở giỏ hàng chưa xác nhận | “Bạn nghĩ câu này đang hỏi về lần nào?” |
| **Retrieval – nhớ lại** | Tìm trải nghiệm/ký ức liên quan | Trộn nhiều đơn, nhớ theo màn hình hiện tại | “Bạn đã nhớ lại trải nghiệm đó như thế nào?” |
| **Judgment – đánh giá** | Hình thành nhận định từ thông tin có được | Dựa vào giá cao để đánh giá “khó hiểu” thay vì cách hiển thị | “Bạn dựa vào điều gì khi chọn mức này?” |
| **Response mapping – chọn đáp án** | Chọn phương án tương ứng với suy nghĩ | Muốn nói “không đọc” nhưng chỉ có Có/Không | “Bạn đã cân nhắc những lựa chọn nào trước khi chọn?” |

Một lời đáp “Có” **không chứng minh** cả bốn công đoạn đều diễn ra đúng. Người tham gia có thể chọn “Có” vì nhớ tổng tiền ở **màn hình khác**, hoặc cho rằng “tổng tiền” chỉ là giá thuê chưa gồm phí giao.

### 7.2. Hai kỹ thuật bổ sung: think-aloud và probing

**Think-aloud**: đề nghị người tham gia nói suy nghĩ của họ trong lúc đọc và chọn đáp án.

Ví dụ lời mời:

> “Khi đọc câu hỏi, bạn hãy nói những điều bạn đang nghĩ: bạn hiểu cụm từ nào, nhớ tới trải nghiệm nào và vì sao cân nhắc phương án đó. Không có đáp án đúng hay sai; mục tiêu là kiểm tra **câu hỏi**, không đánh giá bạn.”

**Probing**: người phỏng vấn đặt câu gợi mở **sau khi người tham gia đã trả lời hoặc sau một đoạn think-aloud**, để hiểu rõ chỗ chưa sáng tỏ.

Hai kỹ thuật có thể kết hợp, nhưng think-aloud có thể **làm thay đổi quá trình trả lời** so với khảo sát tự điền. Vì vậy cần quan sát cả lần trả lời tự nhiên ban đầu và cách họ giải thích về sau, không coi mọi câu giải thích sau probing là bằng chứng họ đã nghĩ vậy ngay từ đầu.

## 8. Cách đặt câu gợi mở không dẫn dắt

### 8.1. Bộ probe theo từng công đoạn

| Mục đích | Probe nên thử | Probe cần tránh |
|---|---|---|
| Hiểu từ | “Bạn hiểu cụm ‘tổng tiền dự kiến’ như thế nào?” | “Bạn hiểu là **đã gồm phí giao và cọc**, đúng không?” |
| Xác định đơn tham chiếu | “Khi đọc ‘lần gần nhất’, bạn nghĩ đến lần nào?” | “Bạn đã nhớ **đơn hoàn tất mới nhất**, đúng chứ?” |
| Khung thời gian | “Bạn xác định ‘30 ngày qua’ từ mốc nào?” | “30 ngày là từ hôm nay lùi lại mà, đúng không?” |
| Truy xuất ký ức | “Điều gì giúp bạn nhớ thông tin ở lần đó?” | “Chắc bạn đã nhìn thấy tổng tiền nhỉ?” |
| Tiêu chí đánh giá | “Bạn dựa vào chi tiết nào để chọn ‘Khó hiểu’?” | “Phần chữ nhỏ có làm bạn khó hiểu không?” khi chưa có chi tiết đó |
| Chọn đáp án | “Có phương án nào bạn muốn chọn nhưng chưa có không?” | “Bạn thấy ‘Không nhớ’ là lựa chọn hợp lý nhất phải không?” |
| Khó khăn khi đọc | “Có từ hoặc phần nào khiến bạn phải dừng lại không?” | “Câu này khá rõ ràng, đúng không?” |
| Giải thích thay đổi | “Nếu dùng cách viết này thay cách cũ, bạn hiểu khác gì?” | “Bản mới tốt hơn chứ?” |

Người phỏng vấn có thể hỏi lại cùng một ý bằng nhiều cách, nhưng **không gợi đáp án đúng** trước khi thu được diễn giải ban đầu. Nếu cần thử một **định nghĩa mới**, hãy đánh dấu đó là giai đoạn **sau** khi quan sát phản ứng tự phát.

### 8.2. Câu hỏi của người phỏng vấn cũng có thể dẫn dắt

Những câu như “Câu hỏi này dễ chứ?”, “Bạn không bị nhầm đâu nhỉ?” làm người tham gia có thể ngại nói mình không hiểu. Dùng thái độ trung lập:

> “Cảm ơn bạn. Bạn có thể kể thêm bạn đã hiểu đoạn đó như thế nào không?”

Không tranh luận rằng người tham gia “hiểu sai”. Nếu họ diễn giải khác định nghĩa dự kiến, đó là **bằng chứng cần xem lại thiết kế câu hỏi, khung tham chiếu hoặc dữ liệu nguồn**.

### 8.3. Ghi lại câu trả lời ban đầu trước khi giải thích

Một quy trình hữu ích:

1. Người tham gia **tự đọc và tự chọn** đáp án ban đầu.
2. Người điều phối **ghi đúng** lựa chọn, thời gian do dự và câu hỏi tự phát (nếu được phép).
3. Hỏi các probe **không đưa thông tin mới**.
4. Ghi cách diễn giải bằng **lời của người tham gia**, không sửa thành thuật ngữ nhóm nghiên cứu.
5. Chỉ khi đã hoàn tất thử bản hiện tại, giới thiệu **phương án câu chữ khác** nếu kế hoạch có kiểm tra bản thay thế.
6. Ghi rõ câu trả lời nào là **ban đầu** và câu trả lời nào là **sau gợi mở**.

Nếu người tham gia hỏi “Tổng tiền ở đây có gồm tiền đặt cọc không?”, đừng trả lời ngay “Có” trước khi hiểu vì sao họ băn khoăn. Có thể nói: “Đó là điều chúng tôi muốn kiểm tra. Trước khi tôi giải thích, bạn hiểu cụm này ra sao?” Sau lượt thử, cần cung cấp thông tin đúng nếu có nghĩa vụ hỗ trợ người tham gia và tránh để họ giữ hiểu lầm gây hại.

## 9. Lập kế hoạch cognitive interview: ai, bao nhiêu và thử theo vòng?

Không có một cỡ mẫu cố định bảo đảm phát hiện mọi lỗi diễn giải. Cognitive interview thường dùng **mẫu chọn có chủ đích**, ưu tiên những người có cách trải nghiệm và nền tảng khác nhau. **Không sử dụng n nhỏ như khảo sát đại diện** để ước lượng tỷ lệ “mọi người hiểu sai”.

### 9.1. Tiêu chí tuyển người

Với ví dụ tổng tiền dự kiến, có thể tuyển những người:

- Thực sự **đã tự xác nhận** đơn gần đây.
- Có trải nghiệm **app** và **web** (nếu hai kênh nằm trong phạm vi nghiên cứu).
- Có người **đặt lần đầu** và người đã đặt nhiều lần.
- Có mức độ quen thuộc kỹ thuật khác nhau, thiết bị và khả năng đọc khác nhau.
- Có trường hợp áp dụng/không áp dụng một số khoản phí nếu câu hỏi nhắc đến khoản đó.

Không tuyển **chỉ** người hài lòng hoặc khách rất tích cực, vì họ có thể quen thuật ngữ hơn nhóm người dùng mới. Không lấy người hoàn toàn không có trải nghiệm vào bài kiểm tra chính rồi trách họ không thể nhớ: trường hợp đó phản ánh **lỗi sàng lọc đối tượng**, không phải lỗi diễn giải của người đủ điều kiện.

### 9.2. Chia vòng và thiết kế thay đổi

Ví dụ minh họa **hai vòng, mỗi vòng bốn người**:

- **Vòng 1 (R1):** thử bản A hoặc bản B đầu tiên, ghi vấn đề.
- **Sửa câu hỏi:** chỉnh mốc “lần gần nhất”, giải thích bước xác nhận, thêm lựa chọn phản ánh không nhớ/không đủ thông tin.
- **Vòng 2 (R2):** thử bản đã sửa với **người mới**, xem lỗi cũ còn xuất hiện không và có lỗi mới nào không.
- **Kết thúc thử nhỏ:** quyết định sửa tiếp, thử trên nhóm còn thiếu, hoặc chuyển sang pilot kỹ thuật.

Hai vòng **không phải thử nghiệm nhân quả**: người tham gia khác nhau, cách hỏi probe có thể khác, quy mô nhỏ. Không dùng “tỷ lệ lỗi giảm” để tuyên bố câu sửa **chắc chắn** đã cải thiện chất lượng cho toàn bộ khách.

### 9.3. Trước buổi phỏng vấn

Chuẩn bị một **research brief**:

| Mục | Quy định đề xuất |
|---|---|
| Mục tiêu | Kiểm tra người tham gia hiểu đúng “lần gần nhất”, “tổng tiền dự kiến” và lựa chọn trả lời |
| Tập đích | Người tự xác nhận đơn trên app/web trong 30 ngày trước lúc phỏng vấn |
| Dữ liệu bổ trợ | Mô tả luồng đặt đã được chủ sản phẩm xác minh; không tự giả định thành phần phí |
| Tài liệu | Bảng hỏi có mã phiên bản, kịch bản điều phối, biểu mẫu ghi vấn đề |
| Thiết bị | Thử đúng hình thức sẽ dùng: điện thoại, desktop, trợ năng nếu có |
| Quyền riêng tư | Không yêu cầu đọc mã đơn thật, số tiền cá nhân, dữ liệu thanh toán nhạy cảm |
| Ghi âm | Chỉ khi có đồng ý riêng; có thể tham gia mà không bị ép ghi âm nếu quy trình cho phép |
| Tiêu chí đánh giá | Người tham gia tự xác định đúng lần tham chiếu, hiểu đúng khái niệm, có đáp án phù hợp |
| Phương án xử lý | Mã hóa lỗi, thảo luận với owner, sửa và thử vòng tiếp theo |

Định nghĩa “**hiểu đúng**” phải được thống nhất trước khi phỏng vấn, dựa trên construct và dữ liệu nghiệp vụ. Ví dụ, muốn biết người ta nghĩ **tổng tiền** gồm những gì thì phải có định nghĩa được đội sản phẩm xác minh; nếu chưa có, chỉ có thể ghi **các cách hiểu khác nhau**, không kết luận ai “sai”.

## 10. Kịch bản buổi phỏng vấn nhận thức (ví dụ tự chứa)

Quy trình dưới đây minh họa cho **một người tham gia**. Thời lượng thực tế tùy số câu hỏi, mức chi tiết và đặc điểm nhóm; không nên buộc người tham gia trả lời nhanh để đạt thời gian tùy ý.

### 10.1. Mở đầu và xin phép

> “Cảm ơn bạn đã tham gia. Hôm nay chúng tôi muốn thử **cách viết câu hỏi khảo sát**, không kiểm tra kiến thức hay đánh giá câu trả lời của bạn. Bạn có thể bỏ qua bất kỳ câu hỏi nào hoặc dừng buổi tham gia. Chúng tôi sẽ ghi chép ý kiến để sửa bảng hỏi. [Nếu có ghi âm:] Bạn có đồng ý cho ghi âm không? Việc này là tùy chọn theo thông tin đồng ý tham gia đã cung cấp.”

Không xin phép chung chung để rồi mặc định được lưu **bản ghi có thông tin cá nhân**. Việc thu thập, lưu trữ, dùng lại và xóa dữ liệu cần theo chính sách quyền riêng tư được áp dụng; thu thập tối thiểu và chỉ cho phép nhóm nghiên cứu có quyền truy cập.

### 10.2. Làm quen với think-aloud

> “Bạn có thể nói những gì nảy ra khi đọc và chọn đáp án. Không cần tìm câu trả lời ‘đúng’. Nếu bạn dừng lâu, tôi có thể hỏi bạn đang cân nhắc điều gì.”

Có thể thử bằng một câu trung tính không liên quan tiền, ví dụ chọn thời điểm thường dùng một thiết bị. Không sử dụng câu luyện tập để áp sẵn cách hiểu về **phí thuê**.

### 10.3. Người tham gia đọc và trả lời Q1

Ghi nhận:

- Người tham gia có tự nhắc đến **đơn gần nhất đã xác nhận** không?
- Có nhầm với **giỏ hàng bỏ dở**, đơn mới nhất được giao hay lần mở màn hình gần nhất không?
- Có hỏi “tổng tiền” bao gồm phí nào không?
- Có phân biệt **“Không”** với **“Không nhớ”** không?
- Có cần được giải thích thêm ngoài câu hỏi in trên màn hình không?

Sau khi ghi đáp án, hỏi không dẫn dắt: “Khi chọn đáp án đó, bạn đã nhớ lại lần đặt nào?” và “Bạn hiểu ‘tổng tiền dự kiến’ theo cách nào?”.

### 10.4. Người tham gia đọc và trả lời Q2

Chỉ hiển thị Q2 khi Q1 = Có trong thiết kế chính. Ghi:

- Họ đánh giá **cách trình bày** hay **mức giá đắt/rẻ**?
- Có đáp án phản ánh “đã thấy nhưng không đọc kỹ” không?
- Họ chọn điểm giữa vì thấy trung tính hay vì **không nhớ**?
- Thang năm mức có dễ đọc và lựa chọn có rõ trên điện thoại không?

Probe: “Bạn dựa vào điều gì khi chọn ‘Dễ hiểu’?” và “Bạn phân biệt ‘Không dễ cũng không khó’ với ‘Không nhớ’ ra sao?”.

### 10.5. Thử phản ví dụ và kết thúc

Có thể đưa một **tình huống giả định** sau phần trả lời tự phát, ví dụ “Nếu bạn được người khác đặt hộ thì câu này có phù hợp với bạn không?”. Ghi đây là **thử kịch bản**, không nhầm là trải nghiệm thực của người tham gia.

Kết thúc bằng: “Có từ hoặc phương án nào bạn muốn chúng tôi viết khác đi không?”; cảm ơn và không đánh giá người tham gia “đúng/sai”. Nếu hình ảnh hoặc tài liệu khảo sát được chia sẻ, không tự gửi thông tin khách thật hoặc dữ liệu nhạy cảm ngoài phạm vi đã đồng ý.

## 11. Mã hóa vấn đề: từ nhận xét mở đến bằng chứng sửa câu hỏi

Ghi âm và ghi chú dài có ích nhưng khó so sánh giữa người tham gia. Nên tạo **bảng mã lỗi**, trong đó mỗi lỗi gắn với một câu hỏi và **bằng chứng quan sát**.

### 11.1. Mã lỗi gợi ý

| Mã | Tên vấn đề | Khi nào gắn cờ? | Ví dụ bằng chứng |
|---|---|---|---|
| `REF` | Nhầm **đơn/mốc thời gian tham chiếu** | Nghĩ tới giỏ hàng chưa xác nhận thay vì lần tự xác nhận gần nhất | “Mình chỉ thêm vào giỏ tối qua, chưa bấm đặt.” |
| `TERM` | Hiểu khác **thuật ngữ/construct** | Hiểu tổng tiền dự kiến chỉ là giá thuê từng ngày, trong khi nghiên cứu nhắm tới con số tổng ở bước xác nhận | “Tổng tiền ở đây là giá cho một ngày phải không?” |
| `MAP` | Không tìm thấy **phương án phản ánh ý nghĩ** | Phải chọn Không dù thực chất không nhớ hoặc chưa đọc | “Không có lựa chọn nào giống tình huống của mình.” |
| `RECALL` | Không nhớ đủ chi tiết | Không thể nhớ thông tin đã thấy | “Mình nhớ có đặt, nhưng không nhớ màn hình đó.” |
| `JUDGE` | Tiêu chí đánh giá không đúng construct | Đánh giá phí “quá cao” thay cho khả năng hiểu cách hiển thị | “Mình chọn khó hiểu vì giá đắt.” |
| `TECH` | Khó khăn do giao diện khảo sát | Không thấy hết phương án trên màn hình nhỏ | “Không nhìn thấy lựa chọn cuối.” |

Không gán `TERM` chỉ vì câu trả lời khác mong đợi **khi chưa có định nghĩa thuật ngữ được xác nhận**. Một người có thể báo nhiều mã trong cùng cuộc phỏng vấn; **không cộng các mã lỗi rồi coi là số người bị lỗi**.

### 11.2. Biểu mẫu ghi nhận cấp vấn đề

Một dòng trong nhật ký vấn đề có thể gồm:

| Trường | Ý nghĩa |
|---|---|
| `interview_id` | Mã ẩn danh của buổi phỏng vấn |
| `round` và `question_version` | Vòng và phiên bản bản hỏi |
| `question_id` | Q1, Q2... |
| `stage` | Comprehension, retrieval, judgment, mapping |
| `issue_code` | REF, TERM, MAP... |
| `evidence` | Trích dẫn ngắn hoặc hành vi quan sát được đã được phép ghi |
| `severity` | Mức độ ảnh hưởng đến việc đo construct |
| `hypothesized_cause` | Giả thuyết nguyên nhân; chưa phải kết luận |
| `proposed_revision` | Câu chữ/nhánh/đáp án cần sửa |
| `retest_result` | Kết quả thử lại phiên bản tiếp theo |

Nên phân biệt **dữ liệu người tham gia tự nói** với **suy luận của nghiên cứu viên**. Nếu có hai người mã hóa, có thể đối chiếu định nghĩa mã và thảo luận bất đồng; không biến sự đồng thuận của nhóm nghiên cứu thành chân lý về trải nghiệm khách.

### 11.3. Mức độ nghiêm trọng không chỉ dựa trên số lần

Có thể dùng một thang nội bộ:

- **Critical:** người đủ điều kiện hiểu **sai construct hoặc sai đơn tham chiếu**, dẫn đến dữ liệu trả lời không dùng được cho mục tiêu chính.
- **Major:** có phương án còn thiếu, một bộ phận người tham gia phải đoán, hoặc thang làm thay đổi ý nghĩa câu trả lời.
- **Minor:** cách viết khó đọc nhưng chưa thấy làm thay đổi câu trả lời trong buổi thử; vẫn cần cân nhắc khả năng tiếp cận.

Đó là **quy ước triage của dự án**, không phải chuẩn đo lường chung. Một lỗi critical chỉ xuất hiện ở một người dùng thiết bị trợ năng cũng có thể cần sửa trước phát hành; **không chờ đủ tỷ lệ** mới chú ý.

## 12. Ví dụ phân tích hai vòng phỏng vấn nhận thức

### 12.1. Dữ liệu nghiên cứu giả định

Giả sử đã thử câu hỏi với **8 người đủ điều kiện** trong hai vòng; mỗi vòng có **2 người app, 2 người web**. Bảng này là **dữ liệu tạo để minh họa cách mã hóa**, không phải kết quả nghiên cứu thực.

Dùng ba cờ rút gọn, mỗi cờ bằng **1 nếu có ít nhất một vấn đề loại đó** trong buổi phỏng vấn, bằng 0 nếu **không quan sát được vấn đề đó**:

- `ref_issue`: nhầm đơn hoặc thời điểm tham chiếu.
- `term_issue`: hiểu khác thuật ngữ “tổng tiền dự kiến” so với construct đã được xác nhận trong bài.
- `map_issue`: không có hoặc hiểu sai lựa chọn trả lời.

| Người tham gia | Vòng | Kênh | ref_issue | term_issue | map_issue |
|---|---|---|---:|---:|---:|
| P01 | R1 | app | 1 | 1 | 0 |
| P02 | R1 | web | 1 | 0 | 1 |
| P03 | R1 | app | 1 | 1 | 1 |
| P04 | R1 | web | 0 | 0 | 0 |
| P05 | R2 | app | 0 | 0 | 0 |
| P06 | R2 | web | 0 | 1 | 0 |
| P07 | R2 | app | 0 | 0 | 0 |
| P08 | R2 | web | 0 | 0 | 0 |

**Diễn biến dự kiến:** sau R1, nhóm sửa mốc “lần đặt gần nhất đã tự xác nhận”, thêm chú giải thời điểm và phân biệt “Không nhớ” với “Không nhìn thấy”. R2 sử dụng câu chữ đã sửa với **những người khác**. Không dùng cách đếm này để chứng minh bản sửa gây cải thiện theo nghĩa nhân quả.

### 12.2. Tổng hợp đúng mẫu số và không cộng chồng lỗi

| Chỉ số | R1 (n=4) | R2 (n=4) |
|---|---:|---:|
| Có vấn đề về đơn tham chiếu (REF) | **3** | **0** |
| Có vấn đề về thuật ngữ (TERM) | **2** | **1** |
| Có vấn đề về lựa chọn trả lời (MAP) | **2** | **0** |
| **Có ít nhất một trong ba vấn đề** | **3** | **1** |

Ở R1, `3+2+2=7` là **tổng số cờ lỗi**, **không phải bảy người**. Ba người P01–P03 mang nhiều cờ. Ở R2 chỉ có P06 còn cờ `TERM`.

Quan sát có thể viết:

> “Trong bốn buổi R1, ba người gặp ít nhất một vấn đề thuộc ba loại theo dõi. Trong bốn buổi R2 với câu chữ đã sửa, một người còn có vấn đề về thuật ngữ. Các lỗi mốc tham chiếu và ánh xạ đáp án không được quan sát ở R2.”

**Không kết luận:** “Tỷ lệ lỗi đã giảm từ 75% xuống 25% trên toàn bộ khách hàng”. Hai con số 3/4 và 1/4 là **tỷ trọng trong nhóm thử nhỏ chọn có chủ đích**; không có sai số lấy mẫu được kiểm soát hay đủ bằng chứng đại diện.

### 12.3. Phân tích và đề xuất sửa tiếp

- Vấn đề `REF` đã không xuất hiện trong R2: nên tiếp tục thử với **người có nhiều đơn** và người đặt qua các kênh khác nếu thuộc tập đích.
- Vấn đề `MAP` đã không xuất hiện trong R2: cần xác nhận thêm trên **thiết bị nhỏ và cách trả lời tự điền**.
- Vấn đề `TERM` vẫn xuất hiện ở P06: cần xem lại cụm **“tổng tiền dự kiến”** có trùng nhãn trong UI thật và có được hiểu thống nhất về những khoản tiền hay không. Có thể cần **đổi câu chữ hoặc tách câu hỏi**, nhưng không tự đưa định nghĩa tổng tiền khi chủ sản phẩm chưa xác nhận.
- Nếu sửa tiếp phiên bản C, cần **thử lại** thay vì giả định sửa bằng suy đoán là đủ.

### 12.4. Python: mã hóa và kiểm tra tổng một cách tái lập

Ví dụ dưới đây dùng pandas, tự chứa dữ liệu giả định, không cần tệp ngoài.

~~~python
import pandas as pd

interviews = pd.DataFrame(
    [
        ("P01", "R1", "app", 1, 1, 0),
        ("P02", "R1", "web", 1, 0, 1),
        ("P03", "R1", "app", 1, 1, 1),
        ("P04", "R1", "web", 0, 0, 0),
        ("P05", "R2", "app", 0, 0, 0),
        ("P06", "R2", "web", 0, 1, 0),
        ("P07", "R2", "app", 0, 0, 0),
        ("P08", "R2", "web", 0, 0, 0),
    ],
    columns=[
        "interview_id", "round", "channel",
        "ref_issue", "term_issue", "map_issue",
    ],
)

issue_cols = ["ref_issue", "term_issue", "map_issue"]

# Một người có thể mang nhiều cờ, nhưng any_issue chỉ tính một lần.
interviews["any_issue"] = interviews[issue_cols].any(axis=1)

summary = (
    interviews.groupby("round")
    .agg(
        participants=("interview_id", "size"),
        with_any_issue=("any_issue", "sum"),
        ref=("ref_issue", "sum"),
        term=("term_issue", "sum"),
        mapping=("map_issue", "sum"),
    )
)

summary["share_in_test_group"] = (
    summary["with_any_issue"] / summary["participants"]
)

print(summary)
# R1: 4 người, 3 có lỗi bất kỳ, REF=3, TERM=2, MAP=2
# R2: 4 người, 1 có lỗi bất kỳ, REF=0, TERM=1, MAP=0

assert len(interviews) == 8
assert summary.loc["R1", "with_any_issue"] == 3
assert summary.loc["R2", "with_any_issue"] == 1
assert summary.loc["R1", "ref"] == 3
assert summary.loc["R1", "term"] == 2
assert summary.loc["R1", "mapping"] == 2
assert summary.loc["R2", "term"] == 1
~~~

Cột `share_in_test_group` được tính để **mô tả nhóm thử**, không để báo mức phổ biến trong quần thể người dùng. Với ghi chép thực, nên giữ bảng **vấn đề chi tiết theo câu** song song với bảng tổng hợp cấp người, kèm phiên bản câu chữ và bằng chứng đã được phép lưu.

## 13. Từ cognitive interview sang pilot và khảo sát chính thức

Cognitive interview kiểm tra **cách người dùng hiểu câu**. Trước khi phát hành quy mô lớn, nên tiếp tục bằng **pilot** gần điều kiện thực tế.

### 13.1. Pilot cần kiểm tra gì?

| Hạng mục | Kiểm tra | Vì sao quan trọng |
|---|---|---|
| Sàng lọc | Người không thuộc tập đích có bị loại đúng không? | Tránh ép trả lời về trải nghiệm chưa có |
| Nhánh câu hỏi | Q2 chỉ hiển thị khi Q1 = Có? | Không tạo dữ liệu đánh giá từ người không thấy thông tin |
| Trên điện thoại | Thang dài có bị cắt, phải cuộn khó hiểu? | Lỗi giao diện có thể thành lỗi trả lời |
| Thời gian hoàn thành | Câu nào khiến người tham gia dừng lâu hoặc bỏ cuộc? | Đánh giá tải nhận thức, độ dài |
| Missing và bỏ qua | “Không nhớ”, “Không đọc đủ” có tỷ lệ cao bất thường? | Có thể do câu khó, mẫu không phù hợp hoặc trí nhớ |
| Dữ liệu xuất ra | Mã phương án, thứ tự, dấu thời gian và phiên bản có đúng? | Tránh đảo nhãn/điểm khi phân tích |
| Các nhóm người dùng | App/web, mới/cũ có vướng khác nhau không? | Đảm bảo tiếp cận và cách hiểu nhất quán |
| Quyền riêng tư | Có thu dữ liệu cá nhân không cần thiết không? | Giảm rủi ro và tăng khả năng trả lời thật |

Pilot có thể cho biết một câu **bị bỏ qua nhiều** nhưng không tự giải thích vì sao; khi đó quay lại phỏng vấn nhận thức. Ngược lại, cognitive interview có thể phát hiện lỗi thuật ngữ nhưng không kiểm tra đầy đủ tính ổn định của liên kết, nhánh logic hay hệ thống nhận dữ liệu.

### 13.2. Mẫu số khi báo kết quả khảo sát

Giả sử một đợt pilot khác có:

- **100 người** được mời và đủ điều kiện theo tiêu chí tuyển.
- **80 người** trả lời Q1.
- **50 người** chọn “Có” ở Q1.
- Trong 50 người đó, **40 người** chọn một trong năm mức dễ/khó hiểu ở Q2.
- Trong 40 người đánh giá hợp lệ, **30 người** chọn “Dễ hiểu” hoặc “Rất dễ hiểu”.

Thống kê nên trình bày:

| Chỉ số | Phép tính | Diễn giải |
|---|---|---|
| Tỷ lệ có câu trả lời Q1 trên số mời đủ điều kiện | 80/100 = **80%** | Mức phản hồi Q1 của nhóm được mời |
| Tỷ lệ nhớ đã thấy tổng tiền trong người trả lời Q1 | 50/80 = **62,5%** | Tự báo cáo, không chứng minh UI có/không hiển thị |
| Tỷ lệ có đánh giá thang Q2 trong người chọn Có | 40/50 = **80%** | Phần có thể dùng để phân tích mức dễ/khó |
| Tỷ lệ dễ/rất dễ trong người đánh giá Q2 hợp lệ | 30/40 = **75%** | Kết quả **có điều kiện**, không phải 75% của toàn bộ khách |

Không viết “75% khách hàng thấy phí dễ hiểu” nếu không ghi rõ **mẫu số 40 người đã thấy và có đánh giá hợp lệ**, phương pháp tuyển và tỷ lệ không phản hồi. Những người không trả lời Q1 hoặc không nhớ thông tin có thể khác nhóm trả lời; thống kê có thể bị **response bias**.

**Bộ số 100/80/50/40/30 ở đây là ví dụ riêng về mẫu số**, không cộng hay ghép với tám cuộc phỏng vấn nhận thức ở mục 12.

### 13.3. Đừng coi câu hỏi đã được thử là thang đo đã được kiểm định toàn diện

Cognitive interview giúp đánh giá **tính dễ hiểu và phù hợp nội dung** của câu hỏi. Nó chưa chứng minh:

- **Độ tin cậy** khi đo lại theo thời gian trong điều kiện ổn định.
- **Giá trị cấu trúc/tiêu chuẩn** nếu mục tiêu là một construct phức tạp như niềm tin.
- **Tính tương đương đo lường** giữa ngôn ngữ, thiết bị hoặc nhóm văn hóa.
- **Tính đại diện** và khả năng suy rộng từ mẫu khảo sát.
- **Tác động nhân quả** của thay đổi UI lên mức dễ hiểu hoặc tỷ lệ đặt thuê.

Nếu cần so sánh qua thời gian, theo nhóm hay dùng thang nhiều câu, có thể cần thêm kiểm tra độ tin cậy, tính giá trị, sai lệch không phản hồi, cách lấy mẫu và thiết kế thực nghiệm.

## 14. Sai lệch do thứ tự, chế độ khảo sát và ngữ cảnh

### 14.1. Thứ tự câu có thể tạo mồi (*priming*)

Nếu khảo sát mở đầu bằng một danh sách dài **“phí giao đắt, đặt cọc cao, phí phát sinh”** rồi mới hỏi tổng tiền có dễ hiểu không, người dùng có thể tập trung vào chi phí thay vì cách hiển thị.

Khi cần đo **cách hiểu tự phát**, cân nhắc đặt câu không gợi nội dung trước các câu chi tiết. Nếu thứ tự bắt buộc do nhánh logic, ghi lại và thử trong pilot. **Không xáo ngẫu nhiên bừa bãi** những câu có phụ thuộc ngữ nghĩa hoặc cần theo trình tự sự kiện.

### 14.2. Người phỏng vấn có thể tạo áp lực

Khách có thể không muốn chê sản phẩm khi đang nói chuyện trực tiếp với nhân viên của nhà cung cấp. Nên giới thiệu mục đích nghiên cứu rõ ràng, bảo đảm có thể từ chối và không phản hồi khen/chê theo hướng thể hiện kỳ vọng.

Trong phỏng vấn nhận thức, một câu trả lời dài không nhất thiết tốt hơn câu ngắn; quan trọng là hiểu **quá trình** người tham gia tạo ra đáp án.

### 14.3. Thiết bị và khả năng tiếp cận

Trên điện thoại, lựa chọn cuối trong thang có thể bị đẩy xuống ngoài màn hình; người dùng trình đọc màn hình có thể nghe nhãn thang không theo thứ tự trực quan. Cần thử:

- Cỡ chữ, tương phản, nút chọn, thứ tự điều hướng và hỗ trợ bàn phím/trình đọc màn hình.
- Một phương án chỉ được chọn một lần hay có thể chọn nhiều.
- Các đoạn giải thích quá dài hoặc bắt buộc cuộn nhiều trang.
- Ngôn ngữ dễ đọc với người quen/không quen thuật ngữ sản phẩm.
- Cách trình bày số, tiền và ngày phù hợp ngữ cảnh địa phương.

Một câu có thể trung lập trên giấy nhưng **không công bằng về khả năng trả lời** nếu người dùng bị hạn chế bởi thiết bị hoặc cách trình bày.

### 14.4. Dịch thuật và khác biệt ngôn ngữ

“Reasonable fee”, “fair price”, “clear total” không phải lúc nào cũng dịch một-một sang “phí hợp lý”, “giá công bằng”, “tổng tiền rõ ràng”. Có thể cần **dịch độc lập, đối chiếu, phỏng vấn nhận thức ở ngôn ngữ đích** và cập nhật phiên bản; dịch ngược chỉ là một công cụ kiểm tra, không bảo đảm tương đương nhận thức.

Tránh dùng tiếng lóng của một vùng hoặc thuật ngữ chỉ người dùng lâu năm biết, nếu tập đích rộng hơn.

## 15. Lập nhật ký phiên bản và tiêu chí quyết định trước khi phát hành

Một câu hỏi sau khi sửa cần có **dấu vết vì sao thay đổi**. Nếu cùng mã Q2 nhưng ý nghĩa khác qua hai tháng, so sánh tỷ lệ trực tiếp có thể không còn hợp lệ.

### 15.1. Mẫu nhật ký thay đổi

| Phiên bản | Vấn đề quan sát | Thay đổi | Cần thử lại |
|---|---|---|---|
| A | “Gần đây” không cùng mốc; “minh bạch, hợp lý” gộp hai khái niệm | Chọn **lần tự xác nhận gần nhất trong 30 ngày**, tách construct | Người dùng nhiều đơn, app và web |
| B | Một số người hiểu “tổng tiền dự kiến” là giá thuê/ngày | Xác minh nhãn sản phẩm; thử cách diễn đạt gần ngôn ngữ UI hơn | Probe cách hiểu và nhãn thực tế |
| C (nếu có) | “Không nhớ” bị dùng thay cho “Không đọc đủ” | Thử phương án riêng cho thiếu ký ức/thiếu căn cứ đánh giá | Nhánh Q1/Q2 và người tự điền |

Mục C là **ví dụ khả năng sửa tiếp**, không khẳng định đã có bản C hoặc bản C chắc chắn tốt hơn.

### 15.2. Tiêu chí ra quyết định mang tính dự án

Có thể đặt các điều kiện trước khi triển khai:

1. Không còn lỗi **critical đã biết nhưng chưa xử lý** về sai đơn tham chiếu hoặc đo nhầm construct.
2. Mọi từ khóa quan trọng có **định nghĩa chủ sản phẩm xác nhận** hoặc đã được viết lại không cần thuật ngữ khó.
3. Người được thử có thể **chọn một phương án đúng với trạng thái của họ**, kể cả không nhớ/không áp dụng nếu cần.
4. Nhánh câu hỏi hoạt động trên các thiết bị và trường hợp đủ điều kiện/không đủ điều kiện.
5. Có tối thiểu một vòng thử lại sau các sửa đổi đáng kể, với người có thể phát hiện lỗi bị bỏ sót.
6. Có kế hoạch phân tích nêu rõ tử số, mẫu số, mã missing và giới hạn suy rộng.

Các điều kiện trên là **checklist thực hành**, không phải ngưỡng chuẩn quốc tế cố định. Dù không quan sát lỗi trong vài cuộc phỏng vấn, vẫn có thể có lỗi ở người dùng khác. Khi kết quả ảnh hưởng quyết định quan trọng, cần tăng mức kiểm tra phù hợp với rủi ro.

### 15.3. Cần lưu gì để có thể tái lập?

- Phiên bản câu chữ **nguyên văn**, lựa chọn và thứ tự.
- Tập đích, mốc thời gian, kênh, thiết bị và cách tuyển.
- Quy tắc nhánh, logic hiển thị và mã hóa đáp án.
- Kịch bản phỏng vấn, probe và thay đổi giữa các vòng.
- Bảng vấn đề đã ẩn danh, mức độ ảnh hưởng và hành động sửa.
- Kết quả pilot, thời gian khảo sát, missing và tỷ lệ bỏ.
- Người phê duyệt thay đổi định nghĩa nghiệp vụ và ngày có hiệu lực.

Không lưu hồ sơ định danh người tham gia trong bài phân tích khi chỉ cần mã phỏng vấn; dữ liệu nhạy cảm phải được quản lý theo quyền truy cập và thời hạn lưu giữ được duyệt.

## 16. Ứng dụng vào kế hoạch phân tích và ra quyết định

### 16.1. Phân tích theo kênh

Nếu app có tỷ lệ “Dễ hiểu” cao hơn web, trước hết kiểm tra:

- Hai kênh có **cùng câu chữ, cùng phiên bản UI**, cùng quy tắc sàng lọc và thời điểm không?
- Người dùng app/web có đặc điểm hay mức độ quen thuộc khác nhau không?
- Số người chọn “Không nhớ/Không đọc đủ” có khác biệt không?
- Nhánh Q1 → Q2 có làm mẫu số và tỷ lệ tham gia khác nhau không?

Không kết luận **kênh** là nguyên nhân chỉ từ chênh lệch tỷ lệ tự báo cáo. Có thể cần thiết kế thử nghiệm, đối sánh hoặc phương pháp phân tích khác với giả định rõ.

### 16.2. Liên kết khảo sát với dữ liệu hành vi

Khảo sát giúp biết **người dùng nói gì và hiểu gì**; log có thể cho biết **bước nào được hiển thị, đã nhấn gì và ở thời điểm nào**, trong giới hạn tracking.

Một phân tích có căn cứ có thể đối chiếu:

- Phiên bản giao diện và trạng thái hiển thị được ghi nhận.
- Người trả lời nói có thấy thông tin không.
- Cách hiểu họ mô tả trong phỏng vấn.
- Số liệu đơn và khoản tiền thực tế nếu có quyền, định nghĩa đúng và dữ liệu đã đối soát.

Không dùng log làm “chân lý tuyệt đối” khi log có thể thiếu; cũng không bác bỏ lời người dùng chỉ vì log báo một thành phần đã render. **Render trên trang không đồng nghĩa người đó đã chú ý hoặc hiểu nội dung.**

### 16.3. Phân tích thử nghiệm thay đổi câu chữ

Nếu muốn kiểm tra bản câu hỏi A/B **có làm câu trả lời khác không**, có thể thiết kế thử nghiệm ngẫu nhiên về **cách hỏi**, trong đó cùng tập người đủ điều kiện được phân ngẫu nhiên giữa các phiên bản và không nhìn thấy cả hai trước khi trả lời. Nhưng chênh lệch kết quả giữa câu A/B **không tự cho biết câu nào đúng với construct**; vẫn cần bằng chứng nhận thức và tiêu chí đo lường.

Tương tự, thử nghiệm **giao diện tổng tiền** nhằm thay đổi khả năng hiểu của khách là một quyết định sản phẩm khác với thử nghiệm **câu chữ khảo sát**. Cần tách hai biến can thiệp để không nhầm hiệu ứng giao diện và hiệu ứng công cụ đo.

### 16.4. Khi nào cần nghiên cứu định tính thay vì thêm câu đóng?

Nếu trong cognitive interview xuất hiện **nhiều cách hiểu mới** mà các phương án hiện tại không bao quát, việc thêm mười lựa chọn có thể làm bảng hỏi dài và không còn trung lập. Khi đó nên nghiên cứu định tính sâu hơn về cách người dùng nhận biết chi phí, ngôn ngữ họ dùng và từng bước của hành trình, rồi **quay lại xây dựng các câu có phạm vi rõ**.

## 17. Những lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả | Cách làm tốt hơn |
|---|---|---|
| Hỏi “Bạn có đồng ý ứng dụng rất minh bạch?” | Gợi câu trả lời tích cực | Hỏi mức dễ/khó hiểu hoặc trải nghiệm cụ thể, thang cân đối |
| Gộp “dễ hiểu và hợp lý” | Không biết người trả lời đánh giá yếu tố nào | Tách construct, một ý mỗi câu |
| Dùng “gần đây”, “thường xuyên”, “nhanh” không định nghĩa | Mỗi người lấy một mốc khác | Nêu sự kiện, mốc thời gian, đơn vị khi có thể |
| Hỏi “vì sao không đọc kỹ?” | Giả định hành vi đã xảy ra | Sàng lọc trước, hỏi mức độ xem nếu thực sự cần |
| Không có “Không nhớ” | Ép chọn Có/Không ngẫu nhiên | Thử phương án ngoài thang phù hợp |
| Dùng giữa thang để chứa “Không biết” | Trộn đánh giá trung tính với thiếu dữ liệu | Phân biệt midpoint, không nhớ, không áp dụng |
| Hỏi Q2 cả người không thấy thông tin | Tạo đánh giá không có căn cứ | Kiểm tra nhánh Q1 và mẫu số |
| Moderator giải thích thuật ngữ trước khi quan sát | Làm mất bằng chứng cách hiểu tự phát | Thu đáp án và paraphrase trước khi giải thích |
| Probe “Bạn hiểu đúng không?” | Tăng xu hướng đồng ý | Hỏi “Bạn hiểu câu đó theo cách nào?” |
| Xem người trả lời khác kỳ vọng là “không biết” | Có thể chính câu hỏi mơ hồ | Ghi bằng chứng, đối chiếu construct với chủ nguồn |
| Tuyển toàn khách rất quen ứng dụng | Bỏ sót vấn đề ở người mới | Chọn có chủ đích theo trải nghiệm và khả năng tiếp cận |
| Tính 7 cờ thành 7 người bị lỗi | Đếm trùng một người nhiều vấn đề | `any_issue` theo người, lưu lỗi cấp câu riêng |
| Nói “75% khách hiểu sai” từ 3/4 buổi thử | Mẫu không đại diện | Mô tả đúng vòng thử nhỏ, không suy rộng |
| Sửa câu rồi không thử lại | Lỗi mới có thể xuất hiện | Lặp vòng cognitive interview/pilot |
| Đọc pilot như kiểm định toàn bộ tính giá trị | Bỏ qua reliability, đại diện, lệch mẫu | Phân biệt mục đích từng phép kiểm tra |
| Chỉ xem tỷ lệ đánh giá mà bỏ không phản hồi | Mẫu số thay đổi, có thể lệch | Báo số mời, trả lời, nhánh, đánh giá hợp lệ |
| Thay câu chữ giữa các kỳ mà không ghi version | KPI khảo sát mất tính so sánh | Quản lý phiên bản và xem có cần hiệu chỉnh chuỗi |
| Thu dữ liệu tiền/định danh cá nhân không cần thiết | Rủi ro riêng tư và sợ trả lời | Thu tối thiểu, ẩn danh hóa và xin đồng ý phù hợp |
| Xem khảo sát là bằng chứng giao diện hiển thị đúng | Cảm nhận không kiểm tra logic số tiền | Dùng dữ liệu sản phẩm/kiểm thử/đối soát bổ trợ |

## 18. Bài tập thực hành

### Đề bài

Sử dụng **tình huống giả định về tổng tiền dự kiến** và **bộ dữ liệu tám người ở mục 12**. Không cần truy cập sản phẩm hoặc dữ liệu bên ngoài.

1. Trong câu “Bạn có đồng ý rằng ứng dụng đã hiển thị mức phí rất minh bạch và hợp lý không?”, hãy chỉ ra **ít nhất ba lỗi thiết kế**.
2. Viết lại câu này thành **hai câu riêng**, mỗi câu có một construct và phù hợp với người **đã tự xác nhận đơn gần nhất trong 30 ngày**.
3. Tại sao “lần đặt gần nhất” vẫn có thể bị hiểu sai nếu không ghi “đã xác nhận”? Nêu hai loại sự kiện dễ bị nhầm.
4. Phân biệt câu “Bạn có thấy tổng tiền không?” với “Bạn có hiểu tổng tiền không?” và “Tổng tiền thực tế được tính đúng không?” về **nguồn bằng chứng**.
5. Thiết kế **thang năm mức cân đối** để đo mức dễ/khó hiểu. Trạng thái “Không nhớ” và “Có thấy nhưng không đọc đủ” nên xử lý thế nào?
6. Viết một câu **probe trung lập** cho mỗi công đoạn comprehension, retrieval, judgment và response mapping.
7. Người tham gia trả lời “Không” ở Q1, nhưng sau probing nói họ **không nhớ có thấy hay không**. Đây là vấn đề thuộc công đoạn nào? Cần sửa điều gì?
8. Nếu một người chọn “Khó hiểu” vì **phí quá cao**, đó là bằng chứng gì về construct được người này sử dụng?
9. Với bảng R1 ở mục 12, tính số người có **ít nhất một vấn đề** và tổng số cờ REF, TERM, MAP. Vì sao hai tổng khác nhau?
10. Với R2, số người còn cờ TERM là bao nhiêu? Có thể tuyên bố bản sửa chắc chắn giảm tỷ lệ hiểu sai trong toàn quần thể không?
11. Nêu bốn đặc điểm cần cân nhắc khi tuyển người để không chỉ phỏng vấn người dùng rất quen thuộc.
12. Từ ví dụ pilot **100/80/50/40/30** ở mục 13, tính tỷ lệ dễ/rất dễ hiểu trên **người có đánh giá hợp lệ**, không phải trên số được mời.
13. Nếu muốn báo tỷ lệ người chọn Q1 = Có, mẫu số trong ví dụ pilot là bao nhiêu? Vì sao không dùng 100 một cách không giải thích?
14. Đề xuất ba lỗi kỹ thuật có thể xảy ra ở bảng khảo sát trên điện thoại dù câu chữ đã khá trung lập.
15. Trong một buổi, moderator giải thích “tổng tiền chắc chắn đã gồm cọc” trước khi hỏi người tham gia hiểu từ này. Điều gì bị mất đi và làm sao sửa quy trình?
16. Nếu kết quả Q2 của app tốt hơn web, nêu **ít nhất ba nguyên nhân khác** ngoài hiệu ứng thực sự của cách hiển thị.
17. Nêu khi nào cần **cognitive interview**, khi nào cần **pilot survey**, khi nào cần **đối soát log sản phẩm**.
18. Viết một đoạn kết luận ngắn gồm **quan sát**, **giới hạn**, **hành động sửa/thử lại** mà không tuyên bố đã chứng minh nhân quả.

### Gợi ý tự đối chiếu

1. Có từ đánh giá tích cực **“rất minh bạch”**; câu dẫn dắt đồng ý; gộp **minh bạch và hợp lý**; không có mốc lần đặt cụ thể.
2. Ví dụ: (a) “Trong lần tự xác nhận đơn gần nhất trong 30 ngày qua, bạn thấy thông tin tổng tiền dự kiến dễ hay khó hiểu?” với thang cân đối và sàng lọc đã thấy; (b) “Trong lần đó, bạn đánh giá mức tiền phải trả phù hợp với mong đợi của mình ở mức nào?” với thang cân đối phù hợp. Câu (b) đo **đánh giá mức tiền**, không thay thế phép kiểm tra số tiền đúng.
3. Có thể nghĩ đến **giỏ hàng chưa xác nhận** hoặc **đơn gần nhất nhận hàng**, không nhất thiết là đơn tự xác nhận gần nhất.
4. Q1 đo **nhớ đã thấy**; Q2 đo **cảm nhận/cách hiểu** (cần probe hoặc phương pháp khác để biết hiểu đúng); độ đúng của con số cần **dữ liệu hiển thị và quy tắc tính tiền/đối soát**.
5. **Rất khó hiểu, Khó hiểu, Không dễ cũng không khó, Dễ hiểu, Rất dễ hiểu**. “Không nhớ” và “Có thấy nhưng không đọc đủ” là lựa chọn **ngoài thang**, không gán vào điểm giữa hoặc số 0.
6. Comprehension: “Bạn hiểu ‘tổng tiền dự kiến’ là gì?”; retrieval: “Bạn nghĩ tới lần đặt nào?”; judgment: “Bạn dựa vào chi tiết nào để chọn mức đó?”; mapping: “Bạn đã cân nhắc những lựa chọn nào?”.
7. Lỗi **response mapping** hoặc nhầm “Không” với “Không nhớ”; cần xem lại và thử phương án để hai trạng thái không bị trộn. Có thể có thêm vấn đề retrieval.
8. Người đó dựa vào **tính đắt/rẻ**, trong khi Q2 dự định đo **khả năng hiểu thông tin**: có nguy cơ **construct contamination**, nên probe tiếp và sửa từ/khung tham chiếu nếu nhiều người hiểu như vậy.
9. **3 người** có ít nhất một vấn đề (P01–P03). Tổng cờ `3+2+2=7` vì một người có thể có nhiều loại vấn đề.
10. **1 người** (P06) có cờ TERM. **Không** suy rộng hoặc khẳng định nhân quả từ hai nhóm rất nhỏ chọn có chủ đích.
11. Ví dụ: app/web; mới/cũ; người nhiều/ít đơn; mức quen kỹ thuật; thiết bị; nhu cầu trợ năng; trường hợp có khoản phí liên quan.
12. `30/40=75%` trong **40 người đánh giá Q2 hợp lệ**. Không phải 75% trong 100 người được mời.
13. `50/80=62,5%` trong những người đã trả lời Q1; dùng 100 mà không giải thích sẽ biến không phản hồi thành “Không”.
14. Ví dụ: phương án cuối bị cắt; nhánh Q1→Q2 sai; nhãn mức thang hiển thị không theo thứ tự; không hỗ trợ trình đọc màn hình; bấm chọn khó.
15. Mất bằng chứng **cách hiểu tự phát** và có thể tạo câu trả lời được gợi ý. Thu đáp án ban đầu + probe trung lập trước, chỉ giải thích/so sánh phiên bản sau.
16. Cơ cấu khách khác; mức quen thuộc khác; phiên bản UI khác; tỷ lệ không nhớ/không phản hồi khác; cách sàng lọc; kênh gắn với loại phí hoặc sản phẩm khác.
17. Cognitive interview để hiểu **quá trình diễn giải câu hỏi**; pilot để kiểm tra **luồng khảo sát thực tế và dữ liệu thu được**; log/đối soát để kiểm tra **sự kiện, trạng thái hiển thị và giá trị hệ thống**.
18. Ví dụ: “Trong R1, 3/4 người được thử gặp ít nhất một vấn đề; R2 có 1/4 người còn cờ TERM”; “hai nhóm nhỏ không đại diện, chưa xác định nguyên nhân”; “xác minh thuật ngữ với nhóm sản phẩm, sửa câu chữ và thử lại với người mới, gồm các trường hợp chưa được bao phủ”.

## 19. Checklist trước khi phát hành bảng hỏi

- [ ] Có **câu hỏi kinh doanh**, construct và quyết định cần hỗ trợ được viết rõ.
- [ ] Xác định **đơn vị quan sát, tập người đủ điều kiện, khung thời gian** và sự kiện tham chiếu.
- [ ] Không dùng từ khen/chê hoặc giả định kết quả mà chưa đo.
- [ ] Mỗi câu hỏi đo **một trọng tâm**, không gộp nhiều đối tượng và thuộc tính.
- [ ] Tránh “gần đây”, “thường xuyên”, “hợp lý”, “minh bạch” không định nghĩa khi chúng gây hiểu khác nhau.
- [ ] Thuật ngữ sản phẩm, giao diện và các khoản tiền đã được **owner xác nhận**.
- [ ] Có lựa chọn **hai phía cân đối**, điểm giữa đúng nghĩa, cùng đơn vị và mức không chồng lấn.
- [ ] Có chính sách **Không nhớ/Không áp dụng/Không đủ thông tin** khi chúng là trạng thái hợp lệ.
- [ ] Nhánh câu hỏi chỉ hiển thị mục **có thể trả lời** cho người đúng điều kiện.
- [ ] Không dùng câu dẫn dắt trong **script của moderator** hoặc probe.
- [ ] Cognitive interview đã thử **cách hiểu tự phát**, khung nhớ, tiêu chí đánh giá và chọn đáp án.
- [ ] Có tuyển người đa dạng theo kênh, mức kinh nghiệm và nhu cầu sử dụng/tiếp cận.
- [ ] Ghi lỗi **cấp câu hỏi, cấp người**, bằng chứng và phiên bản; không cộng trùng người.
- [ ] Vấn đề nghiêm trọng đã được xử lý và **thử lại**; không tuyên bố sạch lỗi chỉ vì vài buổi không thấy lỗi.
- [ ] Pilot đã kiểm **thiết bị, nhánh, mã hóa, thời gian, missing, bỏ dở** và dữ liệu xuất.
- [ ] Phân tích có **tử số, mẫu số, số không phản hồi và giới hạn suy rộng**.
- [ ] Phân biệt **cảm nhận, ký ức, hành vi thực tế và sự đúng đắn của hệ thống**.
- [ ] Có nguyên tắc **đồng ý tham gia, ghi âm tùy chọn, tối thiểu dữ liệu cá nhân và quyền truy cập**.
- [ ] Đã lưu câu chữ và phiên bản để so sánh thời gian một cách có trách nhiệm.
- [ ] Kết luận không suy nhân quả chỉ từ một câu khảo sát hoặc một nhóm thử nhỏ.

**Ghi nhớ:** viết câu hỏi trung lập là **thiết kế phép đo** chứ không chỉ “viết lịch sự”. Cần xác định **đúng người, đúng sự kiện, đúng thời gian, đúng một khái niệm**, đưa ra phương án trả lời cho phép nói thật và kiểm tra bằng **cognitive interviewing** xem người trả lời đã hiểu, nhớ, đánh giá và chọn đáp án như dự kiến hay không. Chỉ sau khi sửa và thử lại, kết quả khảo sát mới có nền tảng tốt hơn để phục vụ phân tích dữ liệu và khuyến nghị kinh doanh có căn cứ.
