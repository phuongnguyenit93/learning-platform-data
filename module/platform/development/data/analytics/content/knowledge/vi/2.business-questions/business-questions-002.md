# Chuyển yêu cầu mơ hồ thành câu hỏi phân tích cụ thể

## Mục tiêu học tập

Trong công việc Data Analytics, người phân tích không bắt đầu bằng việc chọn biểu đồ, viết Python/R hay thử mô hình. Bước đầu tiên là chuyển một nhu cầu kinh doanh chưa rõ thành **câu hỏi có thể đo lường, kiểm chứng và dùng để ra quyết định**.

Sau bài này, bạn có thể:

1. Nhận diện phần còn thiếu trong những yêu cầu như “người dùng giảm”, “marketing không hiệu quả” hoặc “hãy tìm insight”.
2. Đặt câu hỏi làm rõ về **quyết định, đối tượng, chỉ số, thời gian, nhóm so sánh, dữ liệu và ràng buộc**.
3. Viết câu hỏi phân tích có định nghĩa đo lường, phạm vi và mức bằng chứng phù hợp.
4. Tách câu hỏi mô tả, chẩn đoán, đánh giá tác động, dự báo và đề xuất hành động để không hứa quá mức dữ liệu có thể chứng minh.
5. Tạo một bản đặc tả ngắn để người yêu cầu và nhóm phân tích thống nhất trước khi bắt tay vào khám phá dữ liệu, kiểm định giả thuyết hoặc phân tích thử nghiệm.

## 1. Vì sao yêu cầu kinh doanh thường mơ hồ?

Người yêu cầu thường nói bằng **ngôn ngữ của vấn đề**: “Khách hàng ít quay lại”, “Tăng chuyển đổi”, “Tìm lý do doanh thu giảm”, “Dự đoán người dùng nào sẽ rời bỏ”. Đó là điểm khởi đầu hợp lý, nhưng chưa đủ để triển khai một phân tích đáng tin cậy.

Xét câu “Tỷ lệ giữ chân đang kém, hãy tìm nguyên nhân”. Ít nhất sáu phần chưa rõ:

- **Giữ chân là gì?** Mở ứng dụng, tìm kiếm, đặt chỗ hay hoàn tất giao dịch?
- **Kém so với đâu?** Tuần trước, tháng trước, một mục tiêu hay nhóm đối chứng?
- **Người dùng nào?** Tất cả tài khoản, người đăng ký mới hay người đã từng giao dịch?
- **Khoảng thời gian nào?** Một ngày, 7 ngày, 30 ngày hay một nhóm đăng ký cụ thể?
- **“Nguyên nhân” cần bằng chứng đến mức nào?** Khảo sát xu hướng, kiểm tra giả thuyết hay ước lượng tác động nhân quả?
- **Kết quả phục vụ quyết định gì?** Sửa luồng đăng ký, điều chỉnh ngân sách quảng cáo, gửi thông báo hay ưu tiên kiểm tra lỗi?

Nếu tự đoán câu trả lời, hai người có thể cùng nói “retention” nhưng tính hai mẫu số khác nhau và đi đến kết luận mâu thuẫn. **Một biểu đồ chính xác theo công thức sai mục tiêu vẫn có thể dẫn tới quyết định sai.**

Mục tiêu của bước làm rõ không phải viết lại một câu cho nghe chuyên nghiệp hơn. Mục tiêu là xây dựng **hợp đồng phân tích**: người dùng kết quả, quyết định cần hỗ trợ, chỉ số được chấp thuận, phương pháp và giới hạn của kết luận.

## 2. Phân biệt vấn đề, mục tiêu, câu hỏi và giả thuyết

| Thành phần | Vai trò | Ví dụ trên nền tảng cho thuê |
|---|---|---|
| **Vấn đề kinh doanh** | Tín hiệu hoặc nỗi lo cần giải quyết | “Người đăng ký mới ít quay lại ứng dụng.” |
| **Mục tiêu kinh doanh** | Kết quả tổ chức muốn cải thiện | “Tăng tỷ lệ người mới quay lại để tìm tài sản phù hợp.” |
| **Quyết định** | Hành động cần chọn sau khi xem bằng chứng | “Ưu tiên sửa onboarding hay điều chỉnh nguồn thu hút?” |
| **Câu hỏi phân tích** | Điều có thể trả lời bằng phép đo hoặc kiểm định | “Tỷ lệ người mới có hoạt động vào ngày thứ 7 sau đăng ký thay đổi thế nào giữa hai nhóm tháng?” |
| **Giả thuyết** | Lời giải thích hoặc dự đoán **chưa được chứng minh** | “Tỷ trọng người đăng ký từ quảng cáo tăng nên tỷ lệ D7 toàn bộ giảm.” |
| **Chỉ số** | Quy tắc định lượng để trả lời câu hỏi | “Số người có hoạt động D7 / số người đăng ký đủ điều kiện.” |
| **Khuyến nghị** | Hành động đề xuất theo kết quả và mức chắc chắn | “Kiểm tra chất lượng kênh quảng cáo trước khi thay onboarding.” |

**Giả thuyết không phải kết luận**, và **mục tiêu không phải chỉ số**. “Tăng giữ chân” là một mục tiêu; “D7 retention” là một cách đo cụ thể; “cải thiện onboarding sẽ làm tăng D7” là giả thuyết về tác động cần kiểm chứng.

Một câu hỏi đủ rõ thường có cấu trúc:

> Trong **[đối tượng và phạm vi]**, **[chỉ số/hiện tượng được định nghĩa]** đã **[thay đổi hoặc khác biệt]** như thế nào giữa **[các kỳ/nhóm so sánh]**, khi **[điều kiện và ràng buộc]**, để giúp quyết định **[hành động cụ thể]**?

Không cần nhét mọi điều kiện vào một câu dài. Có thể viết **câu hỏi chính một dòng** rồi ghi định nghĩa và phạm vi thành các trường riêng, miễn là không để các cách hiểu quan trọng bị bỏ ngỏ.

## 3. Quy trình chuyển yêu cầu mơ hồ thành đề bài phân tích

### Bước 1. Xác định quyết định và người sử dụng kết quả

Hỏi trước khi chọn chỉ số:

- “Ai cần kết quả, để quyết định điều gì và vào thời điểm nào?”
- “Những phương án nào thực sự có thể chọn sau phân tích?”
- “Nếu biết câu trả lời là A hoặc B, hành động sẽ khác nhau ra sao?”
- “Có giới hạn nào về ngân sách, thời gian, pháp lý, quyền riêng tư hoặc khả năng triển khai?”

Ví dụ, nếu quản lý chỉ cần biết lượng người mới quay lại để họp tuần, **dashboard** có thể đủ. Nếu họ cần chọn giữa sửa onboarding và đổi cơ cấu quảng cáo, phải có **phân tích phân khúc và kiểm tra giả thuyết**. Nếu họ yêu cầu chứng minh phiên bản onboarding mới tốt hơn, cần **thiết kế đánh giá tác động** phù hợp, thường là thử nghiệm ngẫu nhiên nếu khả thi.

Một câu hỏi hay về mặt thống kê nhưng không thay đổi được quyết định nào thường chưa phải ưu tiên phân tích tốt.

### Bước 2. Xác định đối tượng và đơn vị quan sát

Hãy chốt **ai/cái gì được đếm** và **mỗi dòng dữ liệu đại diện cho điều gì**.

| Khía cạnh | Cần quyết định | Rủi ro nếu bỏ qua |
|---|---|---|
| **Đối tượng** | Người dùng, phiên truy cập, đơn hàng, tài sản hay chủ nhà? | Lẫn tỷ lệ theo phiên với tỷ lệ theo người. |
| **Điều kiện tham gia** | Người mới, thị trường Việt Nam, nền tảng di động, tài khoản hợp lệ? | Đưa bot, tài khoản thử nghiệm hoặc nhóm không liên quan vào mẫu. |
| **Cấp quan sát (grain)** | Một dòng/người, một dòng/người-ngày, một dòng/đơn? | Phép JOIN nhân bản dòng và đếm lặp. |
| **Phân khúc** | Thiết bị, kênh, khu vực, nhóm người mới/cũ? | Tỷ lệ tổng che giấu khác biệt giữa các nhóm. |
| **Loại trừ** | Dữ liệu chưa đầy đủ, tài khoản nội bộ, sự kiện tự động? | Mẫu số hoặc tử số bị lệch. |

Nếu cùng một người có mười phiên, **mười phiên không tương đương mười người dùng**. Chỉ số phải nói rõ đơn vị nào được tính một lần và định danh nào dùng để khử trùng lặp.

### Bước 3. Định nghĩa chỉ số theo cách có thể thực thi

Một chỉ số nên có **tên, tử số, mẫu số, điều kiện, cửa sổ thời gian và quy tắc xử lý trường hợp biên**.

Ví dụ, “tỷ lệ quay lại ngày thứ 7 (D7 retention)” có thể định nghĩa là:

\[
\text{D7 retention} = \frac{\text{Số người mới có ít nhất một hoạt động hợp lệ vào D7}}{\text{Số người đăng ký mới đủ điều kiện trong cohort}} \times 100\%.
\]

Quy ước kèm theo:

- **D0** là ngày lịch đăng ký theo múi giờ `Asia/Ho_Chi_Minh`; **D7** là **ngày lịch thứ 7** sau D0, không phải bất kỳ hoạt động nào trong bảy ngày đầu.
- “Hoạt động hợp lệ” là một trong các sự kiện `search_submitted`, `listing_viewed`, `booking_submitted` do người dùng chủ động tạo; loại sự kiện nền và sự kiện thử nghiệm.
- Mỗi người chỉ tính **một lần trong tử số** nếu có ít nhất một sự kiện hợp lệ trên D7.
- Mẫu số gồm các tài khoản đăng ký lần đầu, đủ điều kiện theo phạm vi đã chọn; người không quay lại vẫn ở trong mẫu số.
- Chỉ tính những cohort đã có đủ dữ liệu đến hết D7; không coi người **chưa đến D7** là người không quay lại.

Ngay cả trong cùng một doanh nghiệp, D7 có thể được định nghĩa là **đúng ngày thứ 7**, **trong bảy ngày đầu**, hoặc **bảy khoảng 24 giờ kể từ đăng ký**. Những định nghĩa này không tương đương; cần chọn một và công bố rõ.

Các câu hỏi khác cũng phải chốt công thức: doanh thu gộp hay ròng, người mua hay đơn hàng, tỷ lệ trên người được hiển thị hay người bấm, đơn thành công theo ngày tạo hay ngày hoàn tất. Nếu chưa chốt được, ghi rõ **quyết định định nghĩa đang chờ xác nhận**, không tự đặt một con số chính thức.

### Bước 4. Chọn kỳ, mốc so sánh và độ chi tiết

Làm rõ:

1. **Kỳ quan sát:** Từ ngày nào đến trước ngày nào, ở múi giờ nào?
2. **Kỳ tham chiếu:** So sánh với trước đó, cùng kỳ năm trước, mục tiêu, một nhóm khác hay nhóm đối chứng ngẫu nhiên?
3. **Độ chi tiết:** Theo ngày, tuần, tháng hoặc cohort đăng ký?
4. **Độ trễ dữ liệu:** Dữ liệu hoàn tất đơn hoặc sự kiện có thể đến muộn bao lâu?
5. **Mùa vụ và khác biệt nền:** Có lễ, chiến dịch, thay đổi giá, thiết bị hoặc cơ cấu kênh không?

“Tăng 5%” cũng phải làm rõ là **tăng 5 điểm phần trăm** hay **tăng tương đối 5%**. Từ 20% lên 25% là tăng **5 điểm phần trăm**, tương đương **25% tương đối** so với mức ban đầu.

### Bước 5. Chọn loại câu hỏi và mức bằng chứng cần thiết

| Loại câu hỏi | Ví dụ câu hỏi cụ thể | Cách tiếp cận ban đầu | Cần tránh |
|---|---|---|---|
| **Mô tả** | “D7 tháng 11 là bao nhiêu?” | KPI, thống kê tổng hợp, biểu đồ | Gán nguyên nhân từ một con số. |
| **So sánh/phân khúc** | “D7 thay đổi thế nào theo kênh và thiết bị?” | Phân tổ, so sánh tỷ trọng và tỷ lệ, chuẩn hóa khi phù hợp | Bỏ qua cỡ mẫu nhỏ và cơ cấu mẫu khác nhau. |
| **Chẩn đoán** | “Những yếu tố nào đi cùng mức giảm D7?” | EDA, giả thuyết, kiểm tra tracking, hồi quy/thống kê khi cần | Xem tương quan là nguyên nhân chắc chắn. |
| **Đánh giá tác động** | “Onboarding mới có làm D7 tăng không?” | A/B test nếu khả thi; thiết kế quan sát có kiểm soát khi không thể thử nghiệm | So sánh trước/sau mà không xét yếu tố gây nhiễu. |
| **Dự báo** | “Tuần tới có bao nhiêu người dùng quay lại?” | Mô hình cơ sở, chuỗi thời gian, đánh giá ngoài mẫu | Dùng thông tin tương lai, chỉ báo sai độ chắc chắn. |
| **Ra quyết định/tối ưu** | “Nên dành ngân sách cho kênh nào?” | Kết hợp hiệu quả gia tăng, chi phí, ràng buộc và kịch bản | Đồng nhất tương quan với lợi ích tăng thêm khi chi tiền. |

Trong module **DATA_ANALYTICS**, phân tích có thể dùng SQL, Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo. **Chọn phương pháp sau khi đã phân loại câu hỏi**; thuật toán phức tạp không thay thế được một định nghĩa đúng.

### Bước 6. Kiểm tra dữ liệu có trả lời nổi câu hỏi không

Đối chiếu từng thành phần với nguồn dữ liệu dự kiến:

- Có định danh ổn định để liên kết người dùng, sự kiện, đơn hàng và kênh không?
- Có lưu **thời điểm sự kiện thật** hay chỉ thời điểm tải dữ liệu lên kho?
- Event đã được ghi ở cả iOS và Android theo cùng định nghĩa chưa?
- Có biết cách gắn người dùng với kênh đầu tiên, và kênh `unknown` được xử lý ra sao?
- Có lịch sử thay đổi tracking, sản phẩm hoặc chính sách ảnh hưởng đến so sánh không?
- Khoảng thời gian có đủ dài để quan sát kết quả và kiểm tra sự biến động không?
- Có thể đánh giá tác động nhân quả hay chỉ có dữ liệu quan sát?

Phân loại tính khả thi thành **trả lời được ngay**, **trả lời có điều kiện/giới hạn**, hoặc **chưa trả lời được vì thiếu dữ liệu**. Nếu không đo được “sự hài lòng”, đừng tự thay bằng “số lần mở app” rồi coi như cùng một khái niệm. Có thể đề xuất proxy, nhưng phải giải thích proxy đo gì và không đo gì.

### Bước 7. Chốt đầu ra và tiêu chí hoàn thành

Yêu cầu đầu ra nên nêu **người nhận, thời hạn, sản phẩm, điều kiện tin cậy và quyết định được hỗ trợ**. Ví dụ:

> “Báo cáo phân tích D7 cho hai cohort tháng 10–11/2026, gồm công thức chỉ số, bảng quy mô mẫu theo kênh/thiết bị, phần phân rã biến động, kiểm tra tracking, các giả thuyết còn mở và hai phương án hành động cần xác minh. Nếu dữ liệu không đủ để kết luận nguyên nhân, ghi rõ giới hạn.”

Các tiêu chí nghiệm thu hữu ích gồm: định nghĩa chỉ số đã được người yêu cầu xác nhận; số liệu khớp nguồn theo quy tắc đối soát thống nhất; mỗi biểu đồ ghi rõ mẫu số và kỳ; kết luận phân biệt **quan sát** với **suy luận nhân quả**; khuyến nghị liên kết với một quyết định và cách đo sau hành động.

## 4. Ví dụ xuyên suốt: “Người dùng dạo này ít quay lại”

Giả sử một nhóm sản phẩm của ứng dụng cho thuê gửi tin nhắn:

> “Dạo này người mới không quay lại. Phân tích giúp nguyên nhân và đề xuất cách cải thiện.”

Đây là một **tình huống và bộ số liệu giả định dùng để học**, không phải dữ liệu thực của một doanh nghiệp. Yêu cầu ban đầu chứa cả vấn đề mô tả (“ít quay lại”), mong muốn tìm nguyên nhân và mong muốn chọn hành động. Để làm đúng, ta chia thành những câu hỏi có mức bằng chứng khác nhau.

### 4.1. Làm rõ cùng người yêu cầu

| Điều cần hỏi | Câu trả lời giả định đã thống nhất | Ý nghĩa cho phân tích |
|---|---|---|
| **Dùng kết quả để làm gì?** | Chọn xem nên ưu tiên cải tiến onboarding hay rà soát chất lượng kênh thu hút. | Đầu ra phải phân biệt biến động theo nguồn thu hút và dấu hiệu liên quan đến trải nghiệm ban đầu. |
| **Người dùng nào?** | Tài khoản mới đăng ký lần đầu tại Việt Nam qua app iOS/Android; loại bot và tài khoản thử nghiệm. | Có một cohort mới rõ ràng, tránh trộn người cũ. |
| **“Quay lại” nghĩa là gì?** | Có ít nhất một hoạt động tìm kiếm/xem tin/gửi yêu cầu đặt chỗ hợp lệ đúng ngày D7. | Định nghĩa D7 có tử số và mẫu số triển khai được. |
| **So sánh khi nào?** | Cohort đăng ký tháng 10 và tháng 11 năm 2026; dùng ngày Việt Nam. | So sánh hai tập đăng ký cùng cửa sổ quan sát. |
| **Cần phân tích theo đâu?** | Kênh thu hút, hệ điều hành, phiên bản ứng dụng. | Kiểm tra biến động cơ cấu và các nhóm có khả năng gặp lỗi. |
| **Giới hạn bằng chứng?** | Chưa có thử nghiệm ngẫu nhiên cho onboarding trong hai tháng này. | Chỉ nêu dấu hiệu và giả thuyết, chưa tuyên bố tác động nhân quả. |
| **Mốc dữ liệu?** | Kho sự kiện đầy đủ đến hết ngày 07/12/2026. | Người đăng ký ngày 30/11 đã có thể quan sát ngày D7 là 07/12. |

Không phải lúc nào bên kinh doanh cũng biết mọi câu trả lời. Với các quyết định chưa chốt như “sự kiện nào là hoạt động hợp lệ”, người phân tích cần đề xuất một định nghĩa, ghi lại để xác nhận và giữ nhất quán trong suốt phân tích.

### 4.2. Viết câu hỏi chính và câu hỏi phụ

**Câu hỏi mô tả chính:**

> “Trong các tài khoản mới đủ điều kiện đăng ký qua app tại Việt Nam, tỷ lệ có hoạt động hợp lệ đúng ngày thứ 7 sau đăng ký (D7) thay đổi bao nhiêu **điểm phần trăm** giữa cohort 01–31/10/2026 và cohort 01–30/11/2026?”

**Câu hỏi chẩn đoán tiếp theo:**

> “Mức thay đổi D7 toàn bộ đến từ thay đổi **tỷ trọng** các kênh/thiết bị hay từ thay đổi **D7 trong từng phân khúc**? Những kiểm tra nào của dữ liệu tracking và trải nghiệm có thể ủng hộ hoặc bác bỏ các giả thuyết liên quan?”

**Câu hỏi đánh giá tác động cho bước sau, nếu cần:**

> “Với người đăng ký mới đủ điều kiện, việc dùng onboarding B thay cho A có làm tăng D7 không, và có gây ảnh hưởng bất lợi lên tỷ lệ gửi yêu cầu đặt chỗ hoặc hiệu năng ứng dụng không?”

Ba câu hỏi không nên bị gộp thành một kết luận duy nhất. **Quan sát D7 giảm** là một kết quả mô tả; **tìm nhóm đóng góp vào mức giảm** là phân tích chẩn đoán; **chứng minh onboarding B làm D7 tăng** đòi hỏi thiết kế đánh giá tác động.

### 4.3. Đặc tả đo lường cho câu hỏi chính

**Đơn vị:** Một `user_id` hợp lệ, có một ngày đăng ký đầu tiên (`signup_date`) theo giờ Việt Nam.

**Cohort:** Tháng lịch chứa `signup_date`: từ 01/10 đến hết 31/10/2026, hoặc 01/11 đến hết 30/11/2026. Khi viết điều kiện truy vấn thời gian, nên dùng khoảng nửa mở `[ngày bắt đầu, ngày đầu kỳ sau)` để tránh trùng biên.

**Tử số:** Số `user_id` có **ít nhất một** event `search_submitted`, `listing_viewed` hoặc `booking_submitted` do người dùng chủ động tạo, với `event_date = signup_date + 7 ngày lịch`.

**Mẫu số:** Số tài khoản đăng ký lần đầu trong cohort, thuộc thị trường và nền tảng nêu trên, sau khi loại bot và tài khoản thử nghiệm; tài khoản không quay lại vẫn được tính. Mỗi `user_id` xuất hiện một lần trong mẫu số.

**Điều kiện dữ liệu:** Ngày D7 của từng người đã kết thúc và log không thiếu theo chính sách độ trễ đã được xác minh. Trong ví dụ, dữ liệu đến hết 07/12/2026 đủ cửa sổ ngày D7 của người đăng ký 30/11, với giả định log đã nạp đầy đủ.

**Nhóm so sánh:** Hai cohort đăng ký độc lập; phân khúc kênh thu hút được gán từ nguồn tại thời điểm đăng ký. Nếu kênh thiếu, giữ nhóm `unknown` và thống kê riêng, không tự gán vào kênh khác.

**Thước đo thay đổi:** D7 tháng 11 trừ D7 tháng 10, báo theo **điểm phần trăm**; có thể kèm mức thay đổi tương đối và khoảng tin cậy nếu cần đánh giá độ bất định.

### 4.4. Số liệu minh họa và lý do phải xét cơ cấu phân khúc

Giả sử số liệu **giả định** được đối soát như sau:

| Cohort | Kênh thu hút | Người đăng ký đủ điều kiện | Người hoạt động D7 | D7 retention |
|---|---|---:|---:|---:|
| Tháng 10/2026 | Tự nhiên | 1.500 | 600 | 40,0% |
| Tháng 10/2026 | Quảng cáo trả phí | 500 | 100 | 20,0% |
| **Tổng tháng 10** | **Tất cả** | **2.000** | **700** | **35,0%** |
| Tháng 11/2026 | Tự nhiên | 1.200 | 480 | 40,0% |
| Tháng 11/2026 | Quảng cáo trả phí | 1.200 | 240 | 20,0% |
| **Tổng tháng 11** | **Tất cả** | **2.400** | **720** | **30,0%** |

Ta có:

\[
\text{D7}_{10}=700/2000=35\%,\quad \text{D7}_{11}=720/2400=30\%.
\]

Tỷ lệ tổng giảm **5 điểm phần trăm**, tương đương giảm **khoảng 14,3% tương đối** so với 35%. Nhưng D7 **trong mỗi kênh giữ nguyên**: tự nhiên 40%, quảng cáo 20%. Tỷ trọng đăng ký từ quảng cáo tăng từ `500/2.000 = 25%` lên `1.200/2.400 = 50%`. Trong bộ số giả định này, khác biệt tỷ lệ tổng được giải thích bằng **thay đổi cơ cấu kênh**, không phải giảm tỷ lệ giữ chân nội bộ của hai kênh.

Phép cộng theo kênh còn là kiểm tra nhất quán: tháng 10 có `1.500 + 500 = 2.000` người; tháng 11 có `1.200 + 1.200 = 2.400` người. Nếu tổng các nhóm không khớp tổng cohort, cần điều tra nhóm thiếu, trùng hoặc cách gán kênh trước khi kết luận.

Không thể từ bảng này kết luận **quảng cáo gây ra** retention thấp, vì đặc điểm người đến từ các kênh có thể khác nhau. Cũng không thể kết luận chắc chắn **onboarding không có vấn đề**. Ta chỉ biết trong ví dụ rằng tỷ lệ theo hai nhóm kênh không đổi và thay đổi tỷ trọng đủ giải thích mức giảm tổng.

### 4.5. Kiểm tra nhanh số liệu bằng Python

Khi đặc tả chỉ số đã chốt, Python hoặc R có thể dùng để kiểm tra phép tính và phân rã. Đoạn Python dưới đây **chỉ xử lý số liệu giả định trong bảng**, không thay cho bước truy xuất và làm sạch event thực tế:

```python
import pandas as pd

data = pd.DataFrame([
    {"cohort": "2026-10", "channel": "organic", "users": 1500, "d7": 600},
    {"cohort": "2026-10", "channel": "paid",    "users":  500, "d7": 100},
    {"cohort": "2026-11", "channel": "organic", "users": 1200, "d7": 480},
    {"cohort": "2026-11", "channel": "paid",    "users": 1200, "d7": 240},
])

assert (data["d7"] <= data["users"]).all()
data["d7_rate"] = data["d7"] / data["users"]

overall = data.groupby("cohort")[["users", "d7"]].sum()
overall["d7_rate"] = overall["d7"] / overall["users"]
overall["d7_rate_pct"] = 100 * overall["d7_rate"]

change_pp = (
    overall.loc["2026-11", "d7_rate"]
    - overall.loc["2026-10", "d7_rate"]
) * 100

print(data[["cohort", "channel", "users", "d7", "d7_rate"]])
print(overall)
print(f"Thay đổi D7: {change_pp:.1f} điểm phần trăm")  # -5.0
```

Nếu thay bằng dữ liệu thực, cần bổ sung **kiểm tra khử trùng lặp `user_id`, sự kiện hợp lệ, cửa sổ D7, sự kiện trễ và tính chính xác của kênh** trước khi tạo bảng tổng hợp này. Kiểu mã hay thư viện dùng không giải quyết được sai lệch của định nghĩa.

### 4.6. Từ kết quả đến hành động có thể kiểm chứng

Với bộ số liệu giả định, phát biểu thận trọng là:

> “D7 tổng tháng 11 thấp hơn tháng 10 là 5 điểm phần trăm. Hai kênh có D7 giữ nguyên; sự khác biệt tổng đến từ tỷ trọng người đăng ký qua quảng cáo tăng từ 25% lên 50%. Cần kiểm tra chất lượng đo lường, mục tiêu thu hút và kết quả kinh doanh dài hạn của từng kênh trước khi điều chỉnh ngân sách.”

Các hành động tiếp theo có thể là rà soát thay đổi phân bổ chiến dịch, chi phí thu hút người có hoạt động D7, đặc điểm người dùng theo kênh và khả năng chuyển đổi sang đặt chỗ. Nếu muốn đánh giá onboarding mới, lập kế hoạch thử nghiệm A/B với đơn vị ngẫu nhiên hóa là **người đăng ký đủ điều kiện**, D7 là chỉ số chính và chỉ số bảo vệ liên quan đến lỗi ứng dụng hoặc giao dịch; chốt trước cỡ mẫu, thời gian quan sát và nguyên tắc phân tích. Không dùng số liệu trước/sau trong bảng này để tuyên bố onboarding có tác động.

## 5. Các ví dụ chuyển từ yêu cầu chung sang câu hỏi đo được

| Yêu cầu mơ hồ | Câu hỏi phân tích cụ thể hơn | Quyết định có thể hỗ trợ |
|---|---|---|
| “Marketing đắt quá.” | “Chi phí cho mỗi **người dùng có đơn hoàn tất đầu tiên** theo từng kênh của 4 tuần gần nhất thay đổi thế nào so với 4 tuần trước, với cùng quy tắc phân bổ chi phí và cửa sổ ghi nhận?” | Kênh nào cần rà soát hoặc kiểm tra hiệu quả gia tăng trước khi đổi ngân sách? |
| “Người dùng không thích tìm kiếm.” | “Trong các phiên tìm kiếm hợp lệ, tỷ lệ có ít nhất một lượt xem chi tiết tin trong 10 phút sau tìm kiếm là bao nhiêu, phân theo thiết bị và loại truy vấn, so với kỳ trước?” | Ưu tiên kiểm tra chất lượng kết quả tìm kiếm ở phân khúc nào? |
| “Có nên giảm giá?” | “Trong thử nghiệm phân nhóm ngẫu nhiên, ưu đãi X so với không ưu đãi thay đổi **biên lợi nhuận đóng góp trên người dùng đủ điều kiện** trong 14 ngày thế nào?” | Có triển khai ưu đãi X rộng hơn không, với ràng buộc lợi nhuận nào? |
| “Dự báo doanh thu đi.” | “Giá trị đặt chỗ ròng theo tuần trong **4 tuần tới** được dự báo trong khoảng nào, với định nghĩa hủy/hoàn tiền nhất quán và sai số dự báo được kiểm tra trên các tuần quá khứ?” | Bố trí đội vận hành và ngân sách trong bốn tuần tới thế nào? |
| “Tìm nhóm khách tốt nhất.” | “Trong các cohort mới của quý trước, nhóm nào có **biên lợi nhuận đóng góp/người dùng trong 60 ngày** cao hơn sau khi bảo đảm đủ thời gian theo dõi, và quy mô từng nhóm là bao nhiêu?” | Nên thiết kế chương trình chăm sóc cho nhóm nào? |

Các câu hỏi trên là **mẫu cách diễn đạt**, chưa mặc định dữ liệu cần thiết tồn tại hoặc thiết kế nhân quả đã khả thi. Nếu mục tiêu thực tế khác, định nghĩa “tốt”, “đắt”, “hiệu quả” hoặc “doanh thu” phải thay theo quyết định tương ứng.

## 6. Mẫu brief phân tích một trang

Có thể dùng cấu trúc sau để thống nhất với người giao việc trước khi thực thi:

```text
Tên yêu cầu:
Người yêu cầu / người quyết định:
Quyết định cần đưa ra và hạn quyết định:
Vấn đề hoặc tín hiệu ban đầu:

Câu hỏi phân tích chính (một câu có thể kiểm chứng):
Loại câu hỏi: mô tả / so sánh / chẩn đoán / tác động / dự báo / tối ưu

Đối tượng, điều kiện vào mẫu, điều kiện loại trừ:
Đơn vị quan sát và quy tắc khử trùng lặp:
Chỉ số chính: tử số / mẫu số / cửa sổ / múi giờ / trường hợp biên:
Kỳ quan sát, kỳ so sánh, thời điểm dữ liệu đủ trưởng thành:
Phân khúc quan trọng và lý do chọn:

Giả thuyết ưu tiên và bằng chứng có thể bác bỏ chúng:
Nguồn dữ liệu dự kiến; kiểm tra chất lượng quan trọng:
Thiết kế/phương pháp dự kiến và mức kết luận cho phép:
Ràng buộc, rủi ro, yếu tố gây nhiễu, dữ liệu còn thiếu:

Đầu ra, người nhận, hạn giao:
Tiêu chí nghiệm thu và quyết định sau khi đọc kết quả:
Các định nghĩa/câu hỏi còn chờ xác nhận:
```

**Ví dụ brief rút gọn** cho tình huống D7:

| Trường | Nội dung đã chốt |
|---|---|
| Quyết định | Ưu tiên kiểm tra hiệu quả kênh thu hút hay luồng onboarding. |
| Câu hỏi chính | D7 của người mới đủ điều kiện thay đổi bao nhiêu giữa cohort T10 và T11/2026? |
| Chỉ số | `distinct user_id có hoạt động hợp lệ đúng D7 / distinct user_id đăng ký đủ điều kiện`. |
| Mẫu và thời gian | Người đăng ký mới trên app ở Việt Nam; dữ liệu đủ D7 đến 07/12/2026. |
| Phân khúc | Kênh thu hút, hệ điều hành, phiên bản ứng dụng. |
| Kiểm tra dữ liệu | Dedupe, event nền, thiếu sự kiện, thay đổi tracking, nhóm kênh `unknown`. |
| Phương pháp | Thống kê cohort, so sánh tỷ lệ, kiểm tra cơ cấu và giả thuyết. |
| Giới hạn | Chưa có dữ liệu thử nghiệm để khẳng định tác động onboarding. |
| Đầu ra | Bảng kết quả, biểu đồ theo nhóm, bằng chứng/giới hạn và đề xuất bước kiểm chứng. |

### Cách rà soát brief trước khi phân tích

Một đồng nghiệp chưa tham gia trao đổi ban đầu phải có thể đọc brief và trả lời được:

1. **Đếm ai và đếm cái gì?** Tử số, mẫu số, đơn vị quan sát và điều kiện loại trừ có rõ không?
2. **So với điều gì?** Có kỳ đối chiếu hoặc nhóm đối chứng phù hợp không?
3. **Có dữ liệu đủ cửa sổ?** Cohort đã trưởng thành và tracking có đáng tin không?
4. **Bằng chứng trả lời loại câu hỏi nào?** Mô tả, tương quan, nhân quả hay dự báo?
5. **Khi kết quả có rồi, ai quyết định làm gì?** Có biết cách đánh giá thành công của hành động tiếp theo không?

Nếu một trong năm câu trên còn thiếu, bổ sung giả định minh bạch hoặc quay lại làm rõ. Đừng tự biến một giả định chưa được xác nhận thành quy tắc chính thức của toàn công ty.

## 7. Lỗi thường gặp khi đặt đề bài phân tích

| Lỗi | Ví dụ | Cách sửa |
|---|---|---|
| **Chọn phương pháp trước câu hỏi** | “Hãy dùng machine learning tìm insight.” | Xác định quyết định và câu hỏi; chỉ dùng mô hình khi tạo thêm giá trị. |
| **Chỉ số không có mẫu số** | “Có 2.000 người quay lại, như vậy tốt chưa?” | Xác định cohort và tỷ lệ hoặc mục tiêu so sánh phù hợp. |
| **Phạm vi thiếu** | “Doanh thu giảm ở đâu?” | Chốt kỳ, thị trường, sản phẩm, loại doanh thu và cách ghi nhận. |
| **Đánh đồng khác biệt với nguyên nhân** | “Nhóm A giữ chân cao hơn nên vào nhóm A sẽ làm tăng giữ chân.” | Kiểm tra sai lệch chọn mẫu và thiết kế đánh giá tác động. |
| **Cohort chưa đủ thời gian** | “D30 của người đăng ký hôm qua bằng 0.” | Chỉ đánh giá người đã đủ 30 ngày, xử lý dữ liệu trễ. |
| **Bỏ qua mẫu nhỏ** | “Một kênh chỉ có 8 người và tỷ lệ tăng gấp đôi.” | Báo quy mô mẫu, độ bất định và tính ổn định theo kỳ. |
| **Không nói rõ hành động** | “Làm 20 dashboard rồi xem.” | Chốt quyết định và hai hoặc ba câu hỏi có thể thay đổi lựa chọn. |
| **Không ghi giới hạn dữ liệu** | “Không có thông tin hủy nên mọi đơn là doanh thu.” | Chốt định nghĩa doanh thu và ghi phần thiếu dữ liệu, không ngầm coi là bằng 0. |

Đặc biệt, hãy phân biệt **phân khúc tạo ra tín hiệu đáng điều tra** với **phân khúc cần can thiệp**. Một nhóm có tỷ lệ chuyển đổi thấp chưa chắc nên nhận ưu đãi; cần xét quy mô, chi phí và khả năng cải thiện do can thiệp.

## 8. Bài tập tự luyện

### Bài tập 1 — Biến yêu cầu thành đề bài

Một quản lý nói: “Tháng này đặt chỗ tệ quá, kiểm tra rồi tăng doanh thu đi.” Hãy viết lại thành **hai câu hỏi phân tích riêng biệt**, một câu mô tả/chẩn đoán và một câu đánh giá tác động. Nêu tối thiểu bốn thông tin cần hỏi thêm trước khi phân tích.

### Bài tập 2 — Tìm lỗi định nghĩa

Nhà phân tích muốn tính D7 của người đăng ký ngày 29/11/2026 vào lúc chỉ có dữ liệu đến hết 02/12/2026. Họ ghi “không thấy sự kiện ngày D7 nên retention bằng 0”. Sai ở đâu? Cần sửa mẫu nghiên cứu hoặc thời điểm đọc dữ liệu thế nào?

### Bài tập 3 — Đọc kết quả có cơ cấu thay đổi

Dựa vào bảng cohort giả định ở mục 4.4, giải thích vì sao tỷ lệ D7 tổng giảm nhưng hai tỷ lệ theo kênh không đổi. Có đủ bằng chứng để kết luận thay đổi onboarding làm giảm D7 không?

### Bài tập 4 — Phân biệt dự báo và tác động

Một mô hình dự đoán người dùng nào ít có khả năng đặt chỗ tiếp theo với độ chính xác cao. Liệu kết quả này có chứng minh việc gửi mã giảm giá cho nhóm đó sẽ tăng số đơn hay không? Nếu không, đề xuất một cách đánh giá.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.** Ví dụ câu mô tả/chẩn đoán: “Tỷ lệ phiên bắt đầu đặt chỗ và hoàn tất đặt chỗ theo thị trường/thiết bị trong tháng này so với tháng trước thay đổi bao nhiêu, theo cùng quy tắc ghi nhận?” Ví dụ câu tác động: “Một thay đổi ở bước thanh toán so với phiên bản cũ có làm tăng tỷ lệ hoàn tất trong thử nghiệm ngẫu nhiên không?” Cần hỏi thêm định nghĩa đơn hoàn tất, phạm vi thị trường/sản phẩm, kỳ so sánh, mẫu số, quyết định và dữ liệu có sẵn. Hai câu hỏi không tự chứng minh mục tiêu “tăng doanh thu”; cần xét giá trị đơn và lợi nhuận.

**Bài 2.** Ngày D7 của người đăng ký 29/11 là 06/12 theo lịch địa phương, nằm sau ngày kết thúc dữ liệu 02/12. Quan sát bị **kiểm duyệt phải do chưa đủ thời gian theo dõi**; người này chưa đủ điều kiện đánh giá D7. Phải chờ dữ liệu đủ ngày D7 hoặc chỉ dùng các cohort đã trưởng thành.

**Bài 3.** Tỷ trọng kênh quảng cáo (D7 = 20%) tăng từ 25% lên 50%, trong khi kênh tự nhiên giữ 40%. Bình quân gia quyền của hai nhóm vì thế giảm từ 35% xuống 30%, dù tỷ lệ trong mỗi nhóm không đổi. Không có bằng chứng từ bảng để kết luận onboarding gây ra giảm.

**Bài 4.** Chưa. Mô hình dự báo rủi ro và tác động của ưu đãi là hai vấn đề khác nhau. Có thể thử nghiệm ngẫu nhiên ưu đãi so với không ưu đãi trong nhóm đủ điều kiện, đo số đơn tăng thêm, chi phí ưu đãi, lợi nhuận và chỉ số bảo vệ; cần chốt trước định nghĩa kết quả và thời gian theo dõi.

</details>

## Ghi nhớ

Một yêu cầu kinh doanh tốt để phân tích phải chỉ ra **quyết định được hỗ trợ**, **đối tượng và đơn vị đo**, **chỉ số có công thức**, **kỳ và nhóm so sánh**, **dữ liệu đủ tin cậy** và **mức kết luận phù hợp**. Hãy viết câu hỏi mà người khác có thể độc lập thực thi và kiểm tra được. Từ đó, Python, R, thống kê, thử nghiệm, phân khúc hoặc dự báo mới trở thành phương tiện tạo bằng chứng cho một hành động cụ thể.
