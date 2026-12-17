# Điều phối nhóm có chuyên môn, quyền lực và lợi ích khác nhau

## Mục tiêu bài học

Trong phân tích nghiệp vụ (Business Analysis, BA), một cuộc họp có đủ người tham dự vẫn có thể thiếu thông tin quan trọng: người biết ngoại lệ không dám nói, người có quyền chốt lại không có mặt, hoặc các bên cùng dùng từ “nhanh” nhưng muốn tối ưu những việc khác nhau.

Sau bài này, bạn có thể:

- Nhận diện sự khác nhau giữa chuyên môn, quyền quyết định và lợi ích của người tham gia.
- Thiết kế cách tham gia để ý kiến có bằng chứng không bị lấn át bởi chức danh.
- Chuyển tranh luận giữa các phòng ban thành câu hỏi, phương án và quyết định có chủ sở hữu.
- Ghi lại bất đồng, điều kiện chấp thuận và việc còn mở mà không tạo đồng thuận giả.

Bài học thuộc chương **Giao tiếp và điều phối** của BUSINESS_ANALYSIS. Tình huống xuyên suốt là một buổi làm việc về luồng duyệt đề nghị chi. Sản phẩm của buổi làm việc có thể trở thành đầu vào cho BPMN, bảng quyết định DMN, đặc tả và nghiệm thu yêu cầu. Trọng tâm ở đây là cách điều phối con người để các sản phẩm đó phản ánh đúng nghiệp vụ.

## 1. Ba khác biệt cần nhìn riêng

Không nên gom mọi người vào hai nhóm “ủng hộ” và “phản đối”. Một người có thể ủng hộ mục tiêu chung, phản đối một phương án, đồng thời nắm một phần thông tin không ai khác có.

| Khía cạnh | Câu hỏi BA cần trả lời | Ví dụ trong luồng duyệt chi | Sai lầm dễ gặp |
|---|---|---|---|
| Chuyên môn | Ai biết việc gì, dựa trên trải nghiệm hoặc bằng chứng nào? | Kế toán tiếp nhận biết các lý do trả hồ sơ; kỹ sư biết hệ thống ghi được mốc thời gian nào | Cho rằng chức danh cao hơn đồng nghĩa hiểu mọi ngoại lệ |
| Quyền lực và thẩm quyền | Ai ảnh hưởng cuộc trao đổi? Ai thực sự được chốt quyết định đang bàn? | Nhà tài trợ có ảnh hưởng lớn; chủ quy trình được giao xác nhận quy tắc; người vận hành có thể ảnh hưởng việc áp dụng | Mời người có tiếng nói nhưng thiếu người có quyền phê duyệt |
| Lợi ích và rủi ro | Mỗi bên được gì, mất gì hoặc phải chịu trách nhiệm gì? | Bộ phận đề nghị chi muốn ít chờ; tài chính muốn đủ chứng từ; kỹ thuật muốn phạm vi có thể kiểm thử | Gắn nhãn người nêu rủi ro là cản trở thay đổi |

Quyền lực còn đến từ quyền giữ dữ liệu, khả năng cấp nguồn lực, quan hệ hoặc việc người đó sẽ vận hành quy trình sau triển khai. BA nên nhìn cả ảnh hưởng chính thức lẫn ảnh hưởng thực tế, nhưng không suy đoán động cơ cá nhân khi chưa hỏi.

Một cách hỏi ít gây phòng vệ là: “Nếu áp dụng phương án này, nhóm anh/chị sẽ phải chịu thêm trách nhiệm hoặc rủi ro nào?” Câu hỏi đó hữu ích hơn “Tại sao bên anh/chị không hợp tác?”.

### Trung lập về cách điều phối, rõ ràng về sự thật

BA phải dành cơ hội để các bên đưa thông tin và chất vấn phương án. Điều đó không yêu cầu BA coi một quy tắc đã được xác nhận ngang với một ý kiến chưa có căn cứ.

Cần tách rõ:

- **Sự kiện:** điều có thể kiểm chứng, chẳng hạn một phiếu đã bị chuyển sai cấp.
- **Cách diễn giải:** lời giải thích cho sự kiện, chẳng hạn “vì màn hình gợi ý khó hiểu”.
- **Đề xuất:** điều muốn thay đổi, chẳng hạn “hiển thị tên cấp duyệt trước khi gửi”.
- **Quyết định:** lựa chọn do người có thẩm quyền chốt, trong phạm vi được giao.
- **Giả định:** điều tạm coi là đúng để tiếp tục phân tích, còn cần kiểm tra.

BA có thể nói: “Mẫu này cho thấy một trường hợp chuyển sai cấp. Chúng ta chưa có bằng chứng rằng lỗi luôn do màn hình. Tôi ghi nhận đó là giả thuyết cần kiểm tra.”

## 2. Chuẩn bị trước khi đưa mọi người vào cùng phòng

### 2.1. Viết câu hỏi quyết định, không chỉ đặt tên chủ đề

“Trao đổi về quy trình chi” quá rộng. Một đầu bài có thể điều phối được là:

> Trong phạm vi chính sách duyệt chi hiện hành, nhóm cần thống nhất các bước kiểm tra đầu vào, cách xác định cấp duyệt và dữ liệu đo thử nghiệm; xác định ai xác nhận nội dung, ai chuẩn bị dữ liệu và ai quyết định có triển khai thử hay chưa.

Đầu bài nên có:

1. **Kết quả mong đợi:** một luồng xử lý, danh sách điểm chưa rõ, tiêu chí đo và người chịu trách nhiệm.
2. **Phạm vi:** nội dung có thể chốt trong buổi này.
3. **Ràng buộc:** chính sách nào đã có hiệu lực, nội dung nào cần quy trình thay đổi riêng.
4. **Quyền quyết định:** ai chốt phần nào, người nào chỉ tư vấn hoặc thực hiện.
5. **Dữ liệu đầu vào:** ví dụ, hồ sơ mẫu và giới hạn của dữ liệu.
6. **Điều kiện chưa được chốt:** thiếu người có quyền hoặc thiếu bằng chứng thì phải để mở.

Một bản vẽ BPMN đẹp nhưng chưa ai có thẩm quyền xác nhận vẫn là bản dự thảo. Nhãn trạng thái phải thể hiện điều đó.

### 2.2. Lập bản đồ tham gia tối thiểu

Đây là ví dụ phân vai cho buổi làm việc giả lập, không phải cấu trúc bắt buộc của mọi doanh nghiệp.

| Vai trò | Đóng góp cần có | Quyền trong tình huống này | Nguy cơ cần điều phối |
|---|---|---|---|
| Nhà tài trợ | Mục tiêu, nguồn lực, chấp nhận đánh đổi triển khai | Chốt phạm vi thử nghiệm trong chính sách hiện hành | Ý kiến mở đầu trở thành kết luận trước khi nghe dữ liệu |
| Chủ quy trình tài chính | Quy tắc đang áp dụng, cách kiểm soát | Xác nhận nội dung nghiệp vụ trong phạm vi được ủy quyền | Dùng thuật ngữ mà các nhóm khác hiểu khác |
| Nhân viên tiếp nhận | Các bước thực tế, hồ sơ thiếu, thao tác làm lại | Cung cấp bằng chứng và xác minh mô tả hiện trạng | Ngại nói khi người quản lý hiện diện |
| Đại diện bộ phận đề nghị chi | Tác động tới người gửi và cấp duyệt | Góp ý tính khả dụng, khối lượng công việc | Chỉ nhìn phần chờ của bộ phận mình |
| Đại diện kỹ thuật | Khả năng ghi log, ràng buộc triển khai | Xác nhận khả thi kỹ thuật; không tự sửa chính sách | Chuyển quá sớm từ vấn đề sang giải pháp |
| BA điều phối | Cấu trúc trao đổi, mô hình, sổ quyết định | Điều phối và tổng hợp; không thay người có quyền chốt | Vô tình biến phần tóm tắt thành quyết định |

Trước buổi họp, BA cần xác nhận người được mời có thể đại diện đến đâu. “Đại diện tài chính” chưa chắc được quyền chấp thuận một thay đổi kiểm soát. Nếu người có quyền vắng mặt, thống nhất trước rằng kết quả chỉ là khuyến nghị và ai sẽ xác nhận sau.

Có thể hỏi riêng người vận hành để hiểu ví dụ cụ thể và rào cản phát biểu. Nói rõ thông tin nào sẽ được mang vào cuộc họp và cách ẩn danh nếu cần; không hứa giữ kín rồi nêu tên họ trước cả nhóm.

### 2.3. Tạo mặt bằng hiểu biết chung

Gửi trước một trang ngắn gồm câu hỏi quyết định, thuật ngữ, dữ liệu mẫu và quy tắc hiện hành. Tránh gửi một đặc tả dài rồi coi việc không phản hồi là đã đọc và đồng ý.

Chuẩn bị cách giải thích theo hai lớp:

- Lớp nghiệp vụ: “Hồ sơ đã đủ điều kiện nhưng chờ bao lâu mới bắt đầu được xử lý?”
- Lớp dữ liệu: “Cần hai mốc nào, do hệ thống hoặc người nào ghi, có đáng tin không?”

Khi dùng BPMN hoặc DMN, giải thích ký hiệu cần thiết ngay trên ví dụ. Không biến khả năng đọc ký hiệu thành điều kiện được tham gia cuộc trao đổi.

## 3. Thiết kế cơ chế ra quyết định trước khi tranh luận

### 3.1. Chọn cách chốt phù hợp với từng loại việc

| Loại việc | Cách xử lý phù hợp | Giới hạn |
|---|---|---|
| Làm rõ hiện trạng | So sánh ví dụ, log và xác nhận của người làm việc | Không lấy số đông thay cho bằng chứng |
| Xác nhận quy tắc đang có hiệu lực | Người có thẩm quyền xác nhận dựa trên nguồn được kiểm soát | Không biểu quyết để bỏ qua quy tắc |
| Chọn giữa các phương án hợp lệ | Dùng tiêu chí thống nhất và người quyết định đã xác định | Điểm số hỗ trợ quyết định, không che giấu giả định |
| Thiết kế thử nghiệm có thể đảo ngược | Chốt phạm vi, người phụ trách, chỉ số và điều kiện dừng | Không gọi mọi thay đổi là thử nghiệm để né phê duyệt |
| Đề xuất thay đổi chính sách | Ghi đề xuất, tác động và chuyển đúng cấp xem xét | Buổi điều phối không tự có thêm thẩm quyền |

Bỏ phiếu có thể giúp nhìn phân bố sở thích, nhưng số phiếu không chứng minh một quy tắc đúng hoặc một giải pháp an toàn. Người có quyền quyết định cũng cần thấy ý kiến thiểu số và hệ quả còn lại.

### 3.2. Phân biệt bốn trạng thái kết quả

- **Đồng ý:** người có thẩm quyền chấp thuận nội dung được ghi rõ.
- **Chấp nhận có điều kiện:** chỉ có hiệu lực khi điều kiện cụ thể được đáp ứng và xác minh.
- **Còn phản đối:** nêu rõ phản đối phần nào, dựa trên điều gì, tác động ra sao.
- **Chưa quyết định:** chưa đủ thông tin hoặc chưa đủ thẩm quyền.

Im lặng không phải đồng ý. “Không có ý kiến” có thể là chưa hiểu, chưa có dữ liệu hoặc không thấy an toàn để lên tiếng. Cuối buổi nên hỏi từng vai trò về phần ảnh hưởng tới họ thay vì chỉ hỏi chung “Mọi người thống nhất nhé?”.

## 4. Điều phối trong buổi làm việc

### 4.1. Mở đầu bằng ranh giới và luật trao đổi

Một lời mở đầu có thể dùng:

> Hôm nay chúng ta làm rõ luồng hiện hành và cách đo thử nghiệm, chưa thay đổi chính sách duyệt. Mỗi nhận xét cần gắn với ví dụ hoặc được ghi là giả định. Tôi sẽ dành một lượt cho từng vai trò trước khi thảo luận phương án. Phần nào thiếu người có quyền xác nhận sẽ được giữ ở trạng thái mở.

Thống nhất không ngắt lời, phản biện nội dung thay vì con người, và giải thích thuật ngữ khi có người cần. BA phải thực hiện các nguyên tắc này cả khi người ngắt lời là nhà tài trợ.

### 4.2. Tách giai đoạn tạo thông tin khỏi giai đoạn chọn phương án

Một trình tự hữu ích:

1. Mọi người viết riêng trong vài phút: một vấn đề quan sát được, ví dụ và tác động.
2. Lần lượt từng vai trò trình bày; cho phép xin thêm thời gian hoặc bổ sung sau.
3. BA gom các ý trùng nhưng không xóa khác biệt.
4. Nhóm làm rõ dữ kiện và chỗ chưa biết.
5. Chỉ sau đó mới tạo và so sánh phương án.

Viết riêng giúp giảm việc cả nhóm bám theo ý kiến đầu tiên. Luân phiên phát biểu tạo cơ hội, nhưng không nên ép một nhân viên phải công khai phản bác quản lý của mình. Có thể nhận bổ sung bằng văn bản, qua một cuộc trao đổi riêng hoặc dưới dạng ví dụ không gắn tên.

Trong họp trực tuyến, cho người tham gia từ xa cùng một cách gửi ý kiến và đọc lại nội dung trên bảng chung. Không để phần trao đổi tại phòng họp trở thành nơi ra quyết định mà người ở xa không nghe được.

### 4.3. Dùng vật thể chung để kiểm tra cách hiểu

Vẽ cùng một luồng đơn giản hoặc đặt cùng một hồ sơ lên màn hình. Hỏi:

- “Ở bước này, ai có thông tin để làm tiếp?”
- “Điều kiện nào khiến hồ sơ quay lại?”
- “Mốc thời gian này được ghi khi nào?”
- “Nếu hồ sơ thiếu chứng từ thì có đến bước chọn cấp duyệt không?”
- “Có trường hợp nào bản vẽ này mô tả sai việc đang xảy ra?”

Vật thể chung có thể là sơ đồ BPMN, một bảng quy tắc, bộ ví dụ nghiệm thu hoặc bảng dữ liệu. Trong buổi điều phối, bản phác thảo dễ hiểu thường có ích hơn mô hình quá chi tiết. Khi chuyển sang tài liệu chính thức, cần chuẩn hóa ký hiệu và liên kết lại nguồn quyết định.

### 4.4. Chặn việc lấn át bằng hành động cụ thể

| Tình huống | Cách can thiệp của BA |
|---|---|
| Một người nói thay cả nhóm | “Tôi đã ghi quan điểm đó. Trước khi đánh giá, xin nghe người đang trực tiếp tiếp nhận hồ sơ.” |
| Cấp trên yêu cầu chốt ngay | “Có thể chốt hướng thử nghiệm. Phần cấp duyệt đang bị ràng buộc bởi chính sách; cần tách hai quyết định.” |
| Thuật ngữ kỹ thuật làm người khác im lặng | “Anh/chị có thể giải thích bằng một hồ sơ cụ thể và ảnh hưởng tới người dùng không?” |
| Hai bên đổ lỗi | “Ta ghi bước bàn giao, thông tin nhận được và kết quả mong đợi trước, rồi mới xem nguyên nhân.” |
| Một bên viện dẫn ý kiến của người vắng mặt | “Tôi ghi là nội dung cần người đó xác nhận, chưa phải chấp thuận.” |
| Người tham dự nói “gì cũng được” | “Có điều kiện nào khiến phương án này không dùng được với nhóm anh/chị không?” |

Nếu có công kích cá nhân hoặc người tham dự không thể phát biểu an toàn, BA nên dừng phần thảo luận đó, nhắc ranh giới và đổi cách thu thập thông tin. Hoàn thành lịch họp không quan trọng hơn chất lượng và độ tin cậy của thông tin.

## 5. Xử lý bất đồng mà không che mất xung đột

### 5.1. Chuyển lập trường thành lợi ích có thể kiểm tra

Ví dụ:

- Bộ phận đề nghị chi: “Bỏ bước kiểm chứng từ.”
- Tài chính: “Không được bỏ bất kỳ bước nào.”
- Kỹ thuật: “Tự động hóa hết là xong.”

BA chưa chọn một trong ba câu này. Trước tiên hỏi:

- Bộ phận đề nghị chi đang mất thời gian ở thao tác gửi, ở vòng bổ sung hay ở hàng đợi?
- Tài chính cần kiểm soát cụ thể điều gì, và bằng chứng đạt kiểm soát là gì?
- Tự động hóa bước nào, dựa vào dữ liệu nào, xử lý trường hợp chưa đủ dữ liệu ra sao?

Lợi ích có thể là giảm gửi lại, giữ điều kiện đủ chứng từ và hạn chế thao tác thủ công. Từ đó nhóm mới cân nhắc những phương án vẫn tuân thủ chính sách, chẳng hạn kiểm tra trường bắt buộc trước khi gửi hoặc hiển thị lý do trả lại rõ hơn.

Không nên tự hứa rằng một phương án giải quyết được mọi lợi ích. Nếu chưa có bằng chứng, ghi đó là giả thuyết thử nghiệm.

### 5.2. Chẩn đoán loại bất đồng

| Bất đồng về | Việc nên làm tiếp |
|---|---|
| Sự kiện hoặc hiện trạng | Chọn một ví dụ cụ thể, xem dữ liệu và xác nhận nguồn |
| Định nghĩa | Viết thuật ngữ, điều kiện bắt đầu/kết thúc và ví dụ biên |
| Mục tiêu hoặc ưu tiên | Đưa các tác động lên cùng bảng tiêu chí |
| Khả thi hoặc nguồn lực | Nhờ người phụ trách xác minh, nêu giới hạn và phương án nhỏ hơn |
| Chính sách hoặc thẩm quyền | Xác định nguồn chính thức và người có quyền xử lý |
| Phân bổ trách nhiệm | Ghi ai làm, ai chịu trách nhiệm cuối, ai được hỏi và ai nhận thông tin |

Không phải xung đột nào cũng cần thêm một cuộc họp. Nếu chỉ thiếu log, hãy giao việc lấy log. Nếu thiếu thẩm quyền, mời đúng người hoặc chuyển hồ sơ quyết định. Nếu còn khác biệt về ưu tiên sau khi dữ liệu đã rõ, người có quyền cần chọn và nhận trách nhiệm về đánh đổi.

### 5.3. Chuyển cấp với một gói thông tin nhỏ

Một vấn đề cần chuyển cấp nên có:

- Câu hỏi cần quyết định và hạn chót cần câu trả lời.
- Các phương án hợp lệ đã xem xét.
- Bằng chứng, tác động và giới hạn dữ liệu.
- Khuyến nghị của nhóm hoặc của BA, có gắn nhãn.
- Ý kiến phản đối còn lại.
- Ai có thẩm quyền nhận quyết định và phần nào đang bị chặn.

Không viết “hai phòng ban chưa thống nhất” rồi chuyển toàn bộ tranh luận lên cấp trên. Người nhận cần thấy chính xác họ phải chốt điều gì.

## 6. Ví dụ xuyên suốt: buổi làm rõ luồng duyệt chi

### 6.1. Dữ kiện đã cố định

Trong tình huống học tập này, quy tắc hiện hành là:

1. Kiểm tra số tiền trước: phải là **số nguyên dương**, đơn vị đồng.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, **trả lại để bổ sung trước khi chọn cấp duyệt**.
3. Chỉ với phiếu hợp lệ và đủ chứng từ:
   - Dưới 20.000.000 đồng: trưởng bộ phận duyệt.
   - Từ 20.000.000 đồng: giám đốc duyệt.
4. Nhóm cần đo **thời gian chờ** và **tỷ lệ sai cấp duyệt**.

Phiếu có số tiền không hợp lệ dừng ở bước kiểm tra đầu vào để sửa; chưa đi đến bước chọn cấp duyệt. Nhóm không được biểu quyết để bỏ qua thứ tự này.

Giả sử trước buổi họp, nhà tài trợ muốn giảm chờ, nhân viên tiếp nhận lo bị quy trách nhiệm khi trả hồ sơ, còn đại diện kỹ thuật muốn biết dữ liệu nào phải lưu. Đây là những mối quan tâm cần làm rõ, chưa phải bằng chứng về nguyên nhân của vấn đề.

### 6.2. Kịch bản điều phối 55 phút

| Thời lượng | Hoạt động | Sản phẩm cần có |
|---|---|---|
| 5 phút | Nêu câu hỏi, phạm vi và quyền chốt | Ranh giới buổi họp |
| 7 phút | Viết riêng rồi nghe từng vai trò | Vấn đề, ví dụ, tác động |
| 12 phút | Đi qua phiếu thường, phiếu thiếu và phiếu tại ngưỡng | Luồng xử lý đã kiểm tra bằng ví dụ |
| 10 phút | Làm rõ định nghĩa chỉ số và mốc dữ liệu | Bản nháp cách đo |
| 13 phút | So sánh cách thử nghiệm trong phạm vi cho phép | Phương án, đánh đổi, nội dung cần xác minh |
| 8 phút | Đọc lại kết luận và ý kiến còn mở | Sổ quyết định và đầu việc có chủ sở hữu |

Thời lượng là thiết kế tham khảo. Nếu phát hiện mâu thuẫn chính sách, BA có thể dừng việc chốt phương án để xác minh thay vì ép buổi họp hoàn thành đủ mọi mục.

### 6.3. Một đoạn đối thoại có điều phối

**Nhà tài trợ:** “Cứ đưa tất cả lên giám đốc để tránh chuyển sai cấp.”

**BA:** “Anh/chị đang muốn giảm rủi ro chuyển sai. Theo quy tắc hiện hành, phiếu hợp lệ, đủ chứng từ và dưới 20 triệu thuộc trưởng bộ phận. Tôi ghi phương án thay đổi chính sách thành một đề xuất riêng, chưa áp dụng vào luồng hôm nay. Ta có thể kiểm tra cách ngăn chuyển sai ngay trong quy tắc hiện tại không?”

**Nhân viên tiếp nhận:** “Tôi thường nhận phiếu chưa có đủ chứng từ, rồi bị hỏi vì sao chưa trình ký.”

**BA:** “Với một phiếu thiếu chứng từ, chị đang gửi thông báo gì và người gửi có nhìn thấy lý do trả lại không? Ta dùng một ví dụ, không cần gắn tên người gửi.”

**Kỹ thuật:** “Hệ thống có thể lưu thời điểm gửi phiếu, nhưng chưa lưu lúc hồ sơ đủ chứng từ.”

**BA:** “Vậy thời điểm gửi ban đầu chưa đủ để đo riêng hàng đợi duyệt. Tôi ghi một khoảng trống dữ liệu cần xử lý trước khi báo cáo chỉ số chờ duyệt.”

BA đã bảo vệ ranh giới chính sách, mời người ít quyền hơn đưa thông tin và chuyển một khẳng định kỹ thuật thành tác động đo lường. BA chưa tự kết luận rằng phải xây tính năng nào.

### 6.4. Chốt định nghĩa chỉ số trước khi so sánh

Để dùng được trong bài tập bên dưới, giả định nhóm thống nhất cách đo cho **một lượt chuyển duyệt** như sau:

- **Thời điểm sẵn sàng duyệt:** lúc số tiền đã được xác nhận hợp lệ và chứng từ đã đầy đủ.
- **Thời điểm bắt đầu xử lý duyệt đầu tiên:** lúc cấp nhận chuyển thực tế bắt đầu xem xét lượt đó.
- **Thời gian chờ:** chênh lệch giữa hai mốc trên. Không bao gồm thời gian bổ sung chứng từ trước khi sẵn sàng và không bao gồm thời gian thực sự xử lý duyệt.
- **Tỷ lệ sai cấp:** số lượt được chuyển khác cấp quy định chia cho tổng lượt đã chuyển có số tiền hợp lệ và đủ chứng từ, nhân 100%.

Cấp đúng được xác định theo quy tắc đã nêu, không theo người nào rảnh hoặc người nào đã duyệt xong. Việc chuyển phiếu thiếu chứng từ là lỗi đi qua điều kiện kiểm tra, cần theo dõi riêng; không làm biến dạng mẫu số của chỉ số sai cấp trong định nghĩa này.

Trong vận hành thật, còn phải thống nhất giờ lịch hay giờ làm việc, múi giờ, cách xử lý chuyển lại nhiều lần, dữ liệu thiếu mốc và kỳ báo cáo. Không mặc định một công thức phù hợp với mọi tổ chức. Với bài tập này, tất cả mốc cùng ngày, cùng múi giờ, tính theo phút lịch và mỗi phiếu hợp lệ, đủ chứng từ chỉ có một lượt chuyển.

## 7. Ghi nhận để cuộc họp tạo ra việc có thể thực hiện

### 7.1. Mẫu sổ quyết định và vấn đề mở

| Mã | Nội dung | Trạng thái | Người có quyền xác nhận | Căn cứ/điều kiện | Việc tiếp theo |
|---|---|---|---|---|---|
| QD-01 | Giữ thứ tự kiểm tra tiền, chứng từ, rồi cấp duyệt | Đã xác nhận trong tình huống | Chủ quy trình | Quy tắc hiện hành | BA cập nhật luồng và ví dụ kiểm thử |
| MO-01 | Có đủ mốc để tính thời gian chờ theo định nghĩa không? | Mở | Người phụ trách dữ liệu phối hợp chủ quy trình | Cần kiểm tra log | Kỹ thuật xác minh nguồn và độ đầy đủ |
| DX-01 | Thay đổi chính sách cấp duyệt | Đề xuất ngoài phạm vi buổi họp | Cấp có thẩm quyền chính sách | Chưa được phê duyệt | Người đề xuất chuẩn bị tác động nếu muốn tiếp tục |

“Đã xác nhận” trong ví dụ chỉ áp dụng cho dữ kiện tình huống. Trong công việc thật, BA cần ghi nguồn, người xác nhận, phiên bản và ngày xác nhận thực tế.

Với mỗi đầu việc, phải có một người chịu trách nhiệm, hạn hoàn thành và dấu hiệu hoàn tất. “Kỹ thuật xem giúp” không đủ rõ. Một đầu việc tốt hơn là: “Đại diện kỹ thuật kiểm tra hai mốc đo trên một mẫu log, báo có/không có dữ liệu và các trường hợp thiếu trước buổi rà soát tiếp theo.” Hạn cụ thể phải được người nhận việc chấp nhận, không do BA tự gán sau cuộc họp.

### 7.2. Đọc lại theo từng phần

Trước khi kết thúc, BA nên kiểm tra:

1. Người vận hành xác nhận luồng có phản ánh công việc thực tế không.
2. Chủ quy trình xác nhận các quy tắc và nội dung còn cần xin ý kiến.
3. Kỹ thuật xác nhận phần nào khả thi, phần nào mới là giả định.
4. Người quyết định xác nhận lựa chọn, đánh đổi và điều kiện kèm theo.
5. Người có ý kiến khác xác nhận ý kiến của họ đã được ghi đúng.

Sau đó gửi bản tóm tắt để sửa sai và xác nhận theo cơ chế đã thống nhất. Việc gửi biên bản hoặc hết hạn phản hồi không tự biến thành phê duyệt nếu chưa có quy định như vậy.

Các kết luận đã xác nhận cần liên kết tới tài liệu yêu cầu, sơ đồ, bảng quy tắc và ca nghiệm thu liên quan. Khi thay đổi một quy tắc, nhóm phải biết những sản phẩm nào cần xem lại, thay vì chỉ sửa một câu trong biên bản.

## 8. Bài thực hành: điều phối từ dữ liệu tới quyết định

### Đề bài

Bạn là BA điều phối buổi làm việc theo tình huống ở mục 6. Không có quyền thay đổi chính sách duyệt. Dưới đây là toàn bộ mẫu dữ liệu giả lập, không phải dữ liệu đủ để đánh giá toàn bộ tổ chức.

| Phiếu | Số tiền (đồng) | Chứng từ | Sẵn sàng duyệt | Bắt đầu xử lý duyệt đầu tiên | Cấp được chuyển thực tế |
|---|---:|---|---|---|---|
| P01 | 0 | Đủ | Không áp dụng | Không áp dụng | Chưa chuyển |
| P02 | 1.500,5 | Đủ | Không áp dụng | Không áp dụng | Chưa chuyển |
| P03 | 18.000.000 | Thiếu | Chưa sẵn sàng | Chưa bắt đầu | Chưa chọn cấp |
| P04 | 12.000.000 | Đủ | 09:00 | 09:25 | Trưởng bộ phận |
| P05 | 20.000.000 | Đủ | 09:10 | 09:50 | Trưởng bộ phận |
| P06 | 25.000.000 | Đủ | 09:20 | 10:40 | Giám đốc |

Trong bảng, dấu chấm phân tách hàng nghìn và dấu phẩy là dấu thập phân: P02 có giá trị một nghìn năm trăm phẩy năm đồng, không phải số nguyên. Tất cả mốc thời gian có dữ liệu đều cùng ngày, cùng múi giờ.

Thông tin về người tham dự:

- Nhà tài trợ muốn chốt ngay đề xuất đưa mọi phiếu lên giám đốc.
- Chủ quy trình xác nhận quy tắc hiện hành vẫn có hiệu lực.
- Nhân viên tiếp nhận ít phát biểu trước nhà tài trợ, nhưng biết các trường hợp hồ sơ thiếu.
- Bộ phận đề nghị chi nói thời gian chờ là vấn đề lớn nhất.
- Kỹ thuật chưa xác minh có đủ các mốc đo trên hệ thống thật.

Hãy hoàn thành:

1. Viết câu hỏi quyết định và hai điều ngoài phạm vi buổi họp.
2. Thiết kế ba bước để lấy thông tin từ người ít phát biểu mà không ép họ phản bác cấp trên công khai.
3. Viết lời can thiệp trước đề xuất của nhà tài trợ, thể hiện cả mối quan tâm của họ và ràng buộc nghiệp vụ.
4. Xác định kết quả xử lý đúng cho từng phiếu; tính chỉ số theo định nghĩa ở mục 6.4.
5. Viết một kết luận có thể xác nhận ngay và hai vấn đề phải để mở.
6. Soạn một mục sổ quyết định và một đầu việc có người nhận, đầu ra, thời hạn cần thỏa thuận.
7. Nêu một kết luận mà dữ liệu này chưa cho phép rút ra.

Hãy tự làm trước khi đọc phần đối chiếu.

### Gợi ý tự đối chiếu

**Phạm vi và cách tham gia**

Một câu hỏi phù hợp là: “Trong chính sách hiện hành, luồng kiểm tra và chuyển cấp cần được mô tả thế nào, và nhóm phải chuẩn bị dữ liệu gì để đo thử nghiệm?” Hai điều ngoài phạm vi có thể là đổi ngưỡng duyệt và cam kết giải pháp kỹ thuật trước khi xác minh.

Ba bước hỗ trợ người ít phát biểu có thể gồm: thu ví dụ riêng trước buổi họp với cách sử dụng thông tin minh bạch; cho mọi vai trò viết độc lập và có lượt trình bày trước khi nhà tài trợ nhận xét; cho phép bổ sung bằng văn bản hoặc riêng sau buổi họp. Chỉ “mời mọi người tự do góp ý” chưa xử lý được chênh lệch quyền lực.

**Can thiệp vào đề xuất**

Một lời can thiệp đạt yêu cầu nêu được mục tiêu tránh sai cấp, nhắc quy tắc còn hiệu lực và tách đề xuất đổi chính sách khỏi việc mô tả luồng hiện tại. Không đối đầu bằng “anh/chị sai rồi”, cũng không ghi đề xuất thành quyết định chỉ vì người nói có chức danh cao.

**Kết quả xử lý và số liệu**

| Phiếu | Kết quả đúng | Giải thích |
|---|---|---|
| P01 | Yêu cầu sửa số tiền; chưa chọn cấp | Không phải số nguyên dương |
| P02 | Yêu cầu sửa số tiền; chưa chọn cấp | Có phần thập phân |
| P03 | Trả lại bổ sung chứng từ; chưa chọn cấp | Số tiền hợp lệ nhưng hồ sơ chưa đủ |
| P04 | Trưởng bộ phận | Hợp lệ, đủ chứng từ, dưới 20 triệu |
| P05 | Giám đốc | Đúng 20 triệu thuộc nhánh từ 20 triệu; thực tế chuyển sai |
| P06 | Giám đốc | Hợp lệ, đủ chứng từ, trên 20 triệu |

Chỉ P04, P05 và P06 thuộc tập đo đã định nghĩa:

- Thời gian chờ lần lượt: 25, 40 và 80 phút.
- Chờ trung bình trong mẫu: (25 + 40 + 80) / 3 = 145 / 3, xấp xỉ **48,33 phút**.
- Sai cấp: 1 trên 3 lượt, xấp xỉ **33,33%**.
- P01, P02, P03 không được gán thời gian chờ bằng 0 để kéo trung bình xuống.

P05 vẫn nằm trong mẫu đo vì nó hợp lệ, đủ chứng từ và đã được chuyển. Sai cấp là điều cần đo, không phải lý do để loại bỏ dòng đó. Trung bình 48,33 phút mô tả thời gian chờ tới lần xử lý đầu tiên trong mẫu, chưa phải thời gian tới khi hoàn tất duyệt.

**Kết luận và việc mở**

Có thể xác nhận ngay cách áp dụng quy tắc vào sáu phiếu và nhận diện P05 bị chuyển sai cấp. Các vấn đề còn mở gồm khả năng ghi mốc sẵn sàng duyệt trên hệ thống thật và nguyên nhân của thời gian chờ hoặc lỗi chuyển cấp.

Ví dụ đầu việc: “Đại diện kỹ thuật xác minh nguồn hai mốc thời gian, báo mức đầy đủ và ngoại lệ; thống nhất hạn báo cáo với chủ quy trình trước khi chốt lịch thử nghiệm.” Chưa có người nhận hoặc hạn được chấp thuận thì đánh dấu cần xác nhận, không ghi là đã cam kết.

Mẫu nhỏ này chưa chứng minh đưa tất cả phiếu lên giám đốc sẽ giảm chờ, chưa xác định lỗi do cá nhân nào và chưa cho phép suy rộng tỷ lệ 33,33% cho toàn bộ hoạt động. Một cuộc họp tốt phải giữ những giới hạn đó trong kết luận.

## 9. Kiểm tra chất lượng điều phối

Không chỉ đếm số người nói hoặc số phút họp. Sau buổi làm việc, dùng các câu hỏi sau:

- Có vai trò quan trọng nào bị thiếu hoặc không có cơ hội đưa thông tin không?
- Mọi người có dùng cùng định nghĩa cho vấn đề và chỉ số không?
- Kết luận có phân biệt dữ kiện, giả định, đề xuất và quyết định không?
- Ý kiến thiểu số và rủi ro còn lại có được ghi đúng không?
- Ai có quyền chốt đã xác nhận điều gì, trong phạm vi nào?
- Vấn đề mở có người xử lý, đầu ra và thời hạn đã được đồng ý chưa?
- Mô hình quy trình, quy tắc và tiêu chí nghiệm thu có nhất quán với kết luận không?
- Người nhận biên bản có thể biết ngay phần nào đã chốt và phần nào chưa được phép triển khai không?

Dấu hiệu đáng lo là mọi người đồng ý rất nhanh nhưng không nói được họ đồng ý với câu nào; người vận hành chỉ bổ sung ngoại lệ sau cuộc họp; hoặc biên bản ghi “đã thống nhất” trong khi người có quyền quyết định chưa tham dự.

## Tóm tắt

Điều phối một nhóm khác nhau về chuyên môn, quyền lực và lợi ích đòi hỏi BA thiết kế cả cách tham gia lẫn cách ra quyết định. Hãy làm rõ câu hỏi, thẩm quyền và ràng buộc trước; thu thông tin độc lập trước khi chọn phương án; dùng ví dụ và dữ liệu để kiểm tra cách hiểu; ghi trung thực bất đồng và điều kiện còn mở.

Kết quả tốt là một quyết định có căn cứ và đúng người chịu trách nhiệm, hoặc một câu hỏi chưa thể chốt nhưng đã có đường giải quyết rõ ràng.
