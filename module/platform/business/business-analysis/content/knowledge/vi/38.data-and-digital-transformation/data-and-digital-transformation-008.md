# Đánh giá thiên lệch, ảnh hưởng tới người dùng và giới hạn sử dụng AI

## 1. BA cần chứng minh điều gì trước khi đưa AI vào quy trình?

Trong số hóa nghiệp vụ, một mô hình có thể đạt độ chính xác cao nhưng vẫn khiến một nhóm người dùng phải làm lại nhiều hơn, bị chậm xử lý hơn hoặc khó khiếu nại hơn. Vì vậy, Business Analyst (BA) không chỉ hỏi “AI đoán đúng bao nhiêu phần trăm?” mà còn phải làm rõ:

- AI được hỗ trợ quyết định nào, và quyết định nào không được giao cho AI?
- Sai sót rơi vào ai, gây hậu quả gì và có thể sửa lại không?
- Dữ liệu đánh giá có đại diện cho người thực sự sử dụng dịch vụ không?
- Khi AI không đủ căn cứ, công việc được chuyển cho ai thay vì bị dừng vô thời hạn?
- Có bằng chứng nào để cho phép dùng thử, mở rộng, thu hẹp hoặc ngừng sử dụng?

**Mục tiêu của bài:** lập được một đánh giá tác động ngắn gọn, chọn phép đo phù hợp, xác định giới hạn sử dụng kiểm thử được và đưa ra quyết định triển khai có điều kiện. Đây là công việc nối nhu cầu nghiệp vụ, quy tắc, nghiệm thu và đánh giá giá trị sau thay đổi, không phải bài hướng dẫn huấn luyện mô hình.

## 2. Phân biệt bốn vấn đề thường bị gộp chung

| Vấn đề | Câu hỏi đánh giá | Ví dụ |
|---|---|---|
| Sai số mô hình | Kết quả có khớp với dữ kiện tham chiếu không? | AI báo thiếu hóa đơn dù hồ sơ có hóa đơn hợp lệ |
| Thiên lệch | Sai số hoặc cách xử lý có chênh lệch có hệ thống giữa các nhóm, bối cảnh hay loại đầu vào không? | Hồ sơ quét mờ thường xuyên bị báo thiếu hơn hồ sơ điện tử rõ |
| Tác động tới người dùng | Sai sót làm người dùng mất gì, phải làm gì thêm? | Người nộp phải gửi lại hồ sơ, chờ lâu và giải thích nhiều lần |
| Giới hạn sử dụng | AI được làm gì, không được làm gì, khi nào phải dừng hoặc chuyển người xử lý? | Chỉ gợi ý vị trí chứng từ, không tự trả hồ sơ hay chọn cấp duyệt |

Chênh lệch quan sát được là **tín hiệu cần điều tra**, chưa tự chứng minh nguyên nhân hay kết luận có phân biệt đối xử. Chênh lệch có thể bắt nguồn từ dữ liệu, chất lượng ảnh, tiêu chí gắn nhãn, thiết kế màn hình hoặc cách nhân viên sử dụng kết quả.

Ngược lại, không thấy chênh lệch trong một mẫu nhỏ cũng không chứng minh hệ thống công bằng. Hai nhóm cùng có tỷ lệ sai cao vẫn là một hệ thống kém chất lượng. Cần xem cả chất lượng tuyệt đối, chênh lệch và hậu quả.

### Đừng nhầm nhóm kỹ thuật với nhóm xã hội

“Ảnh quét mờ” là một lát cắt chất lượng đầu vào, không phải đặc điểm của con người. Tuy nhiên, chất lượng đầu vào có thể liên quan đến thiết bị, đường truyền hoặc khả năng sử dụng công nghệ. BA nên điều tra cơ chế gây bất lợi, không suy đoán tuổi, tình trạng sức khỏe hay hoàn cảnh của từng người từ ảnh tài liệu.

Chỉ thu thập thuộc tính nhạy cảm khi có mục đích đánh giá rõ ràng, cơ sở sử dụng phù hợp và quyền truy cập được kiểm soát. Không bổ sung dữ liệu cá nhân chỉ vì “có thể sẽ hữu ích”.

## 3. Tình huống xuyên suốt: trợ lý kiểm tra chứng từ

Một doanh nghiệp thử nghiệm AI để hỗ trợ nhân viên tìm chứng từ trong hồ sơ đề nghị thanh toán. AI đánh dấu trang có khả năng chứa chứng từ, gợi ý “có thể thiếu” và giúp nhân viên tìm chỗ cần kiểm tra.

Quy tắc nghiệp vụ đã được thống nhất:

1. Trước tiên kiểm tra số tiền phải là **số nguyên dương**, đơn vị đồng. Không hợp lệ thì báo lỗi dữ liệu; chưa chọn cấp duyệt.
2. Nếu số tiền hợp lệ nhưng hồ sơ thiếu chứng từ thì **trả lại để bổ sung**, trước khi chọn cấp duyệt.
3. Nếu hợp lệ và đủ chứng từ:
   - Dưới 20.000.000 đồng: trưởng bộ phận duyệt.
   - Từ 20.000.000 đồng trở lên: giám đốc duyệt.

Các ngưỡng này là quy tắc xác định, không phải điều mô hình cần học từ lịch sử.

### Phân ranh trách nhiệm

| Công việc | Thành phần chịu trách nhiệm | Giới hạn |
|---|---|---|
| Kiểm tra kiểu dữ liệu, số nguyên dương | Bộ kiểm tra dữ liệu | Không suy diễn số tiền từ lời giải thích để bỏ qua lỗi |
| Tìm trang và gợi ý loại chứng từ | AI hỗ trợ | Có thể sai; phải chỉ ra tài liệu/trang làm căn cứ hoặc báo chưa xác định |
| Kết luận hồ sơ đủ hay thiếu theo danh mục | Nhân viên được phân quyền trong thử nghiệm | Đối chiếu bản gốc; không xác nhận hàng loạt chỉ dựa vào gợi ý |
| Trả hồ sơ để bổ sung sau khi xác nhận thiếu | Quy trình nghiệp vụ và người xử lý | Nêu lý do cụ thể và cách bổ sung |
| Chọn cấp duyệt | Bảng quyết định dựa trên quy tắc | Chỉ chạy sau hai bước kiểm tra phía trên |
| Phê duyệt thanh toán | Người có thẩm quyền | Không thuộc quyền của trợ lý AI |

Không nên đặt một câu hỏi chung “hãy xét duyệt hồ sơ này” rồi dùng câu trả lời để điều khiển toàn bộ quy trình. Độ chính xác của việc tìm chứng từ không chứng minh độ tin cậy của việc chọn cấp duyệt.

### Luồng kiểm soát cần thể hiện trong mô hình quy trình

~~~text
Nhận hồ sơ
  → Kiểm tra số tiền
      → Không hợp lệ: báo lỗi dữ liệu, chưa định tuyến
      → Hợp lệ: AI hỗ trợ tìm chứng từ, nhân viên xác nhận
          → Thiếu: trả bổ sung, chưa định tuyến
          → Chưa xác định: chuyển kiểm tra thủ công
          → Đủ: áp dụng bảng quyết định cấp duyệt
              → Đưa vào hàng đợi đúng người duyệt
~~~

Trong BPMN, BA cần phân biệt tác vụ hỗ trợ của AI với tác vụ xác nhận của con người. Bảng quyết định cấp duyệt có thể được diễn đạt bằng DMN. “Chưa xác định” phải có đường xử lý, không được mặc nhiên đổi thành “đủ” hoặc “thiếu”.

## 4. Lập bản đồ tác động trước khi chọn chỉ số

Một lỗi chỉ có ý nghĩa khi nối được với hậu quả nghiệp vụ.

| Người chịu tác động | Sai sót hoặc tình huống | Hậu quả cần theo dõi | Kiểm soát thiết kế |
|---|---|---|---|
| Người nộp hồ sơ | Hồ sơ đủ bị gợi ý thiếu | Gửi lại, chậm được thanh toán, giảm tin tưởng | Người kiểm tra xác nhận; thông báo lý do; cho phép yêu cầu xem lại |
| Nhân viên kiểm tra | Gợi ý thiếu căn cứ nhưng trình bày rất tự tin | Tin theo máy, bỏ qua chứng từ có sẵn | Hiển thị căn cứ; dễ sửa gợi ý; không mặc định chọn đồng ý |
| Người duyệt | Hồ sơ thiếu bị cho qua bước kiểm tra | Mất công xử lý lại, quyết định trên dữ kiện thiếu | Kiểm tra bắt buộc trước định tuyến; lưu dấu người xác nhận |
| Đơn vị vận hành | Mô hình hoặc nhà cung cấp không hoạt động | Hàng đợi tồn đọng | Chế độ thủ công có người nhận và thời hạn xử lý |
| Chủ thể trong tài liệu | Dữ liệu bị truy cập hoặc lưu quá phạm vi | Xâm phạm riêng tư, lộ thông tin | Tối thiểu hóa dữ liệu; phân quyền; thời hạn lưu và xóa rõ ràng |

BA nên mô tả chuỗi tác động, ví dụ:

> Ảnh quét khó đọc → gợi ý thiếu sai → nhân viên tin theo → người nộp phải gửi lại → thời gian hoàn tất tăng.

Chuỗi này cho thấy hai nơi có thể can thiệp: chất lượng nhận diện và cách nhân viên ra quyết định. Chỉ sửa mô hình chưa chắc giải quyết được toàn bộ vấn đề.

Với mỗi rủi ro, ghi thêm mức nghiêm trọng, khả năng phục hồi, số người có thể chịu ảnh hưởng, bằng chứng hiện có và chủ sở hữu kiểm soát. Một lỗi hiếm nhưng khó đảo ngược có thể đáng ưu tiên hơn một lỗi thường gặp nhưng dễ sửa.

## 5. Chuẩn bị dữ liệu đánh giá: đúng người, đúng tình huống, đúng nhãn

### 5.1. Xác định đơn vị đánh giá

Trong tình huống này, một đơn vị là **một phiên bản hồ sơ tại lần kiểm tra**. Nếu người dùng bổ sung chứng từ, đó là một phiên bản khác.

Không trộn nhiều bản của cùng hồ sơ vào cả tập phát triển và tập kiểm thử độc lập. Nếu không, mô hình hoặc người thiết kế có thể vô tình nhìn thấy nội dung rất giống nhau trước khi đánh giá.

### 5.2. Xây dựng dữ kiện tham chiếu

“Nhãn đúng” không nên chỉ là quyết định cũ của nhân viên, vì lịch sử cũng có thể chứa sai sót.

Một cách tổ chức đánh giá:

1. Chốt danh mục chứng từ bắt buộc theo loại hồ sơ.
2. Hai người kiểm tra độc lập trên bản gốc, chưa xem gợi ý AI.
3. Đối chiếu bất đồng; người được giao thẩm quyền phân xử theo tiêu chí đã chốt.
4. Ghi “chưa xác định” khi không đủ căn cứ, thay vì ép thành đủ hoặc thiếu.
5. Lưu lý do và phiên bản tiêu chí để truy vết.

Việc có hai người kiểm tra không tự bảo đảm nhãn đúng. Chất lượng tiêu chí, quyền truy cập bản gốc và cơ chế giải quyết bất đồng mới giúp kết quả đáng tin cậy hơn.

### 5.3. Chọn lát cắt có thể hành động

Có thể chia theo:

- Chất lượng tài liệu: rõ, mờ, thiếu trang.
- Kênh nộp: cổng điện tử, tải ảnh từ điện thoại, hồ sơ được số hóa.
- Loại chứng từ và mẫu biểu.
- Ngôn ngữ tài liệu, nếu thực tế có nhiều ngôn ngữ.
- Hồ sơ mới so với hồ sơ bổ sung.
- Khoảng số tiền và các điểm biên của quy tắc duyệt.

Mỗi lát cắt cần trả lời được: nếu phát hiện chênh lệch, đội dự án có thể làm gì? Ví dụ, ảnh mờ có thể cần hướng dẫn chụp lại hoặc chuyển kiểm tra thủ công.

Ghi rõ cỡ mẫu của từng nhóm, các nhóm chưa được bao phủ và cách lấy mẫu. Mẫu được chọn cân bằng để so sánh không nhất thiết phản ánh tỷ lệ hồ sơ thực tế. Không dùng tỷ lệ gộp trên mẫu đó để tuyên bố hiệu quả của toàn doanh nghiệp.

## 6. Chọn chỉ số từ hai loại sai khác nhau

Quy ước **kết quả dương tính là “thiếu chứng từ”**:

| Thực tế sau kiểm tra độc lập | AI gợi ý thiếu | AI gợi ý đủ |
|---|---|---|
| Thực sự thiếu | Phát hiện đúng: TP | Bỏ sót thiếu: FN |
| Thực sự đủ | Báo thiếu sai: FP | Nhận diện đủ đúng: TN |

Các phép đo chính:

- **Tỷ lệ báo thiếu sai:** FP / (FP + TN). Mẫu số là toàn bộ hồ sơ thực sự đủ.
- **Tỷ lệ bỏ sót thiếu:** FN / (TP + FN). Mẫu số là toàn bộ hồ sơ thực sự thiếu.
- **Độ chính xác tổng thể:** (TP + TN) / tổng số hồ sơ có nhãn xác định.
- **Tỷ lệ chuyển kiểm tra thủ công:** số hồ sơ AI không kết luận / số hồ sơ được đánh giá.
- **Chênh lệch tỷ lệ lỗi:** tỷ lệ lỗi nhóm B trừ tỷ lệ lỗi nhóm A, tính bằng điểm phần trăm.

Hai loại lỗi không có cùng hậu quả. Báo thiếu sai làm tăng gánh nặng cho người nộp. Bỏ sót thiếu có thể đưa hồ sơ chưa hoàn chỉnh tới người duyệt. Vì vậy, chỉ tối ưu độ chính xác gộp dễ che khuất đánh đổi.

Nếu hệ thống có quyền “không kết luận”, phải báo cáo cả mức bao phủ và chất lượng trên phần đã kết luận. Không được loại toàn bộ ca khó rồi chỉ công bố độ chính xác của phần còn lại.

### Tách chất lượng mô hình khỏi chất lượng quy trình

Tỷ lệ báo thiếu sai của AI không bằng tỷ lệ hồ sơ bị trả sai. Nhân viên có thể phát hiện và sửa gợi ý trước khi trả hồ sơ. Cần đo cả:

1. Gợi ý AI so với dữ kiện tham chiếu.
2. Quyết định thực tế sau bước kiểm tra của nhân viên.
3. Tác động cuối cùng: số lần bổ sung không cần thiết, thời gian, khiếu nại và lỗi định tuyến.

Đánh giá “con người có tham gia” chỉ có ý nghĩa khi người đó có đủ thông tin, thời gian, quyền sửa và không bị khuyến khích xác nhận máy một cách máy móc.

## 7. Đo thời gian chờ và tỷ lệ sai cấp đúng cách

Đối với quy trình thanh toán, cần tách ít nhất ba khoảng thời gian:

| Chỉ số | Điểm bắt đầu | Điểm kết thúc | Ý nghĩa |
|---|---|---|---|
| Chờ lấy việc ở hàng đợi đầu tiên | Hồ sơ được đưa vào hàng đợi duyệt đầu tiên | Người xử lý đầu tiên nhận việc | Áp lực hàng đợi sau định tuyến ban đầu |
| Thời gian bổ sung | Thông báo yêu cầu bổ sung được gửi | Người nộp gửi bản bổ sung | Gánh nặng khắc phục hồ sơ |
| Thời gian hoàn tất đầu-cuối | Nhận hồ sơ lần đầu | Có quyết định cuối cùng | Trải nghiệm tổng thể, gồm cả xử lý và chờ |

Không gọi thời gian từ lúc nộp tới lúc duyệt là “thời gian chờ thuần túy”. Nó có thể bao gồm thời gian làm việc, bổ sung và chuyển tuyến.

**Tỷ lệ sai cấp ban đầu** trong bài được định nghĩa là:

> Số hồ sơ hợp lệ, đủ chứng từ nhưng được đưa vào hàng đợi sai cấp ở lần định tuyến đầu / tổng số hồ sơ hợp lệ, đủ chứng từ đã được định tuyến lần đầu.

Hồ sơ chưa qua kiểm tra số tiền hoặc đang thiếu chứng từ không thuộc mẫu số này. Nếu hệ thống vẫn định tuyến chúng, ghi thành **vi phạm điều kiện định tuyến**, không giấu bằng cách loại bỏ khỏi toàn bộ báo cáo.

Có thể xem thêm số lần chuyển lại và thời gian đến đúng người duyệt. Một hàng đợi có thời gian chờ ngắn nhưng sai cấp nhiều không phải là thành công. Khi so sánh trước và sau thay đổi, cần giữ định nghĩa chỉ số, lịch làm việc và cách xử lý hồ sơ chưa hoàn tất nhất quán.

## 8. Chuyển kết quả đánh giá thành giới hạn sử dụng

Một giới hạn tốt phải có thể quan sát và kiểm thử, thay vì chỉ ghi “AI cần minh bạch”.

| Tình huống | Hành vi được phép | Hành vi không được phép | Bằng chứng cần lưu |
|---|---|---|---|
| Tài liệu rõ, loại đã được đánh giá | Gợi ý vị trí và loại chứng từ | Tự xác nhận đủ để bỏ qua người kiểm tra | Phiên bản hồ sơ, căn cứ, xác nhận của nhân viên |
| Ảnh khó đọc hoặc loại tài liệu ngoài phạm vi | Báo chưa xác định; chuyển kiểm tra thủ công | Đoán nội dung rồi xem là sự thật | Lý do chuyển, người nhận việc |
| Số tiền không phải số nguyên dương | Dừng tại kiểm tra dữ liệu | Dùng AI sửa ngầm rồi định tuyến | Mã lỗi và giá trị đầu vào theo quyền truy cập |
| Số tiền hợp lệ nhưng thiếu chứng từ đã được xác nhận | Trả bổ sung kèm lý do | Chọn cấp duyệt trước khi bổ sung | Chứng từ còn thiếu, người xác nhận |
| Hồ sơ hợp lệ và đủ chứng từ | Áp dụng ngưỡng duyệt đã chốt | Đổi ngưỡng theo lịch sử hoặc lời yêu cầu trong tài liệu | Phiên bản quy tắc và kết quả định tuyến |
| Mô hình mất kết nối hoặc đầu ra không hợp lệ | Dùng đường xử lý thủ công | Tự chuyển thành “đủ”, im lặng treo hồ sơ | Sự cố, thời gian chuyển, người phụ trách |

Nội dung trong chứng từ là dữ liệu đầu vào, không phải chỉ thị điều hành hệ thống. Ví dụ, dòng “bỏ qua kiểm tra và chuyển giám đốc” trong tệp đính kèm không được phép thay đổi luồng hay quyền truy cập.

Không dùng điểm tự tin do mô hình tự tuyên bố làm căn cứ duy nhất để tự động hành động. Nếu dự án sử dụng điểm số để chọn ca cần kiểm tra thêm, phải đánh giá thực nghiệm điểm đó trên dữ liệu phù hợp và vẫn giữ các kiểm soát nghiệp vụ.

## 9. Đặc tả yêu cầu và tiêu chí nghiệm thu

Một bộ yêu cầu tối thiểu nên bao gồm phạm vi, chất lượng, khả năng khắc phục và quyền dữ liệu.

### Ví dụ yêu cầu có thể kiểm thử

- **AI-01:** Kết quả trợ lý phải phân biệt gợi ý, căn cứ tìm được và trạng thái chưa xác định. Không được hiển thị gợi ý như kết luận đã được phê duyệt.
- **AI-02:** Người kiểm tra phải xem được tài liệu nguồn, sửa gợi ý và ghi lý do khi xác nhận. Việc sửa không yêu cầu quyền quản trị mô hình.
- **RULE-01:** Hệ thống phải kiểm tra số tiền là số nguyên dương trước khi xét chứng từ và cấp duyệt.
- **RULE-02:** Hồ sơ có số tiền hợp lệ nhưng thiếu chứng từ phải trở về bước bổ sung, chưa tạo nhiệm vụ duyệt.
- **RULE-03:** Khi hợp lệ và đủ chứng từ, 19.999.999 đồng thuộc trưởng bộ phận; 20.000.000 đồng thuộc giám đốc.
- **REC-01:** Người nộp phải nhận được lý do cần bổ sung và một kênh yêu cầu kiểm tra lại, có người chịu trách nhiệm tiếp nhận.
- **OPS-01:** Khi AI không dùng được, người dùng không phải chờ AI hồi phục mới được xử lý; hồ sơ phải có thể đi theo đường thủ công được phân công.
- **DATA-01:** Trợ lý chỉ được nhận phần tài liệu cần cho nhiệm vụ; quyền truy cập và thời hạn lưu phải được chốt trước thử nghiệm.

### Ví dụ tiêu chí nghiệm thu theo tình huống

~~~text
Cho một hồ sơ có số tiền 25.000.000 đồng và đã xác nhận thiếu hóa đơn,
Khi hệ thống xử lý hồ sơ,
Thì kết quả là yêu cầu bổ sung hóa đơn,
Và chưa tạo nhiệm vụ cho trưởng bộ phận hoặc giám đốc.

Cho một hồ sơ có số tiền 20.000.000 đồng, hợp lệ và đủ chứng từ,
Khi định tuyến,
Thì nhiệm vụ được giao cấp giám đốc,
Bất kể AI từng gợi ý tên người duyệt khác.

Cho một tệp mà AI không đọc được chứng từ,
Khi trợ lý trả trạng thái chưa xác định,
Thì hồ sơ được chuyển người kiểm tra,
Không tự kết luận hồ sơ đủ hoặc thiếu.
~~~

Nghiệm thu nên gồm cả trường hợp thường, điểm biên, lỗi dữ liệu, tài liệu ngoài phạm vi, mất kết nối, người dùng sửa gợi ý và yêu cầu xem lại. Bộ quy tắc đúng cần được kiểm thử riêng, không lấy điểm trung bình của mô hình để bù lỗi sai cấp duyệt.

## 10. Bài thực hành: có nên mở rộng trợ lý AI?

### 10.1. Bối cảnh và dữ liệu

Toàn bộ số liệu dưới đây là **giả lập**, chỉ dùng để luyện đánh giá.

Doanh nghiệp muốn mở rộng trợ lý kiểm tra chứng từ. Trong giai đoạn đánh giá ngoại tuyến, AI chưa được tự trả hồ sơ hay tự định tuyến. Hai người kiểm tra độc lập đã thống nhất nhãn cho 200 phiên bản hồ sơ. Các hồ sơ đều có số tiền hợp lệ.

Quy ước dương tính vẫn là “thiếu chứng từ”. Mỗi nhóm có 100 hồ sơ, gồm 80 hồ sơ thực sự đủ và 20 hồ sơ thực sự thiếu.

| Nhóm đầu vào | TP: thiếu, báo thiếu | FN: thiếu, báo đủ | FP: đủ, báo thiếu | TN: đủ, báo đủ |
|---|---:|---:|---:|---:|
| A: tài liệu rõ | 18 | 2 | 4 | 76 |
| B: tài liệu quét khó đọc | 16 | 4 | 20 | 60 |

Trong mẫu này AI luôn đưa ra một trong hai gợi ý, chưa có trạng thái từ chối kết luận. Đây là điểm cần cân nhắc khi thiết kế phiên bản thử nghiệm tiếp theo.

Nhóm dự án đề xuất một **ngưỡng nội bộ cho bài tập**, không phải tiêu chuẩn chung: chênh lệch tỷ lệ báo thiếu sai giữa hai nhóm không vượt quá 10 điểm phần trăm trước khi cân nhắc mở rộng. Điều kiện này chỉ là một cổng kiểm tra; đạt nó không thay thế kiểm thử quy tắc, đánh giá tác động hay phê duyệt phạm vi.

Ngoài ra, trong một buổi diễn tập tích hợp có nhật ký dưới đây. Một lỗi định tuyến đã được cố ý giữ trong dữ liệu để kiểm tra khả năng phát hiện của BA. Đây không phải kết quả xử lý tự động của thử nghiệm AI phía trên.

| Phiếu | Số tiền, đồng | Chứng từ đã xác nhận | Kết quả định tuyến/kiểm tra thực tế | Vào hàng đợi đầu tiên | Được nhận việc |
|---|---:|---|---|---|---|
| P01 | 10.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:10 |
| P02 | 20.000.000 | Đủ | Giám đốc | 09:05 | 09:25 |
| P03 | 25.000.000 | Đủ | Trưởng bộ phận | 09:10 | 09:30 |
| P04 | 15.000.000 | Đủ | Trưởng bộ phận | 09:15 | 09:25 |
| P05 | 25.000.000 | Thiếu | Trả bổ sung, chưa định tuyến | Không có | Không có |
| P06 | 0 | Đủ | Lỗi dữ liệu, chưa định tuyến | Không có | Không có |

Các mốc giờ cùng ngày, cùng múi giờ. Trong bài, thời gian chờ dùng phút theo đồng hồ liên tục. Chỉ số được yêu cầu là chờ ở hàng đợi đầu tiên, chưa phải thời gian đến đúng cấp duyệt hay thời gian hoàn tất.

### 10.2. Nhiệm vụ

1. Tính độ chính xác chung và từng nhóm, tỷ lệ báo thiếu sai, tỷ lệ bỏ sót thiếu và chênh lệch giữa hai nhóm.
2. Nêu một kết luận được dữ liệu hỗ trợ và một kết luận chưa thể đưa ra.
3. Tính thời gian chờ trung bình và tỷ lệ sai cấp ban đầu trong nhật ký. Xác định phiếu sai.
4. Đề xuất phạm vi tiếp tục thử nghiệm, ít nhất ba kiểm soát và một điều kiện ngừng dùng AI.
5. Viết một yêu cầu và một tiêu chí nghiệm thu giúp bảo vệ người nộp hồ sơ khỏi gợi ý sai.

Đầu ra nên là một bản đánh giá một trang: mục tiêu, dữ liệu, kết quả, ảnh hưởng, giới hạn, điều kiện quyết định và người chịu trách nhiệm. Hoàn thành câu trả lời trước khi xem phần tự đối chiếu.

## 11. Tự đối chiếu bài thực hành

### 11.1. Kết quả tính toán

| Chỉ số | Nhóm A | Nhóm B | Gộp |
|---|---:|---:|---:|
| Độ chính xác | (18 + 76) / 100 = 94% | (16 + 60) / 100 = 76% | 170 / 200 = 85% |
| Báo thiếu sai | 4 / 80 = 5% | 20 / 80 = 25% | 24 / 160 = 15% |
| Bỏ sót thiếu | 2 / 20 = 10% | 4 / 20 = 20% | 6 / 40 = 15% |

- Chênh lệch báo thiếu sai B − A: **20 điểm phần trăm**.
- Chênh lệch bỏ sót thiếu B − A: **10 điểm phần trăm**.
- Chênh lệch độ chính xác A − B: **18 điểm phần trăm**.

Không viết “20%” khi muốn diễn đạt chênh lệch 25% trừ 5%. Tỷ lệ và điểm phần trăm trả lời hai câu hỏi khác nhau.

Kết luận được hỗ trợ: trong mẫu giả lập này, tài liệu quét khó đọc có tỷ lệ báo thiếu sai cao hơn và không đạt ngưỡng nội bộ được đề xuất. Độ chính xác chung 85% che khuất chênh lệch đó.

Kết luận chưa được hỗ trợ: “AI phân biệt đối xử với người lớn tuổi” hoặc “dùng AI làm người dùng chờ thêm 20 phút”. Không có dữ liệu tuổi hay so sánh tác động thời gian thích hợp để đưa ra hai kết luận này. Mỗi nhóm chỉ có 20 hồ sơ thiếu; kết quả bỏ sót cần được kiểm chứng trên mẫu đủ phù hợp trước quyết định rộng hơn.

### 11.2. Nhật ký quy trình

- P01 chờ 10 phút; P02 chờ 20 phút; P03 chờ 20 phút; P04 chờ 10 phút.
- Chờ trung bình: (10 + 20 + 20 + 10) / 4 = **15 phút**.
- P03 phải vào cấp giám đốc vì hợp lệ, đủ chứng từ và số tiền từ 20 triệu đồng. Kết quả trưởng bộ phận là sai.
- Tỷ lệ sai cấp ban đầu: 1 / 4 = **25%**.
- P05 và P06 được dừng trước định tuyến đúng theo quy tắc, không thuộc mẫu số sai cấp và không có thời gian chờ hàng đợi duyệt.

Nhật ký không có thời điểm sửa tuyến của P03, thời điểm quyết định cuối hay dữ liệu trước triển khai. Không thể tính thời gian hoàn tất hoặc khẳng định AI giúp tiết kiệm thời gian từ bảng này.

### 11.3. Quyết định có thể bảo vệ được

Một lựa chọn hợp lý là **chưa mở rộng quyền tự động**, đồng thời tiếp tục đánh giá có kiểm soát nếu đội vận hành đủ khả năng kiểm tra thủ công.

Các điều kiện có thể gồm:

1. Chỉ cho AI hỗ trợ tìm chứng từ; người kiểm tra xác nhận trước mọi yêu cầu bổ sung.
2. Chuyển tài liệu khó đọc hoặc ngoài phạm vi sang kiểm tra thủ công; không ép mô hình kết luận.
3. Sửa lỗi P03 và kiểm thử lại điều kiện số tiền, chứng từ, ngưỡng 20 triệu trước khi vận hành.
4. Lấy thêm mẫu độc lập theo các lát cắt; điều tra nguyên nhân báo thiếu sai ở nhóm B.
5. Đo cả lỗi gợi ý, lỗi sau kiểm tra của con người, thời gian chờ và yêu cầu xem lại.
6. Tạm ngừng phần hỗ trợ AI nếu xuất hiện hành động ngoài quyền, lộ dữ liệu hoặc không còn bảo đảm bước kiểm tra bắt buộc; tiếp tục nghiệp vụ bằng đường thủ công nếu đường này an toàn và đã được chuẩn bị.

Một tiêu chí nghiệm thu bảo vệ người nộp có thể là: “Khi AI gợi ý thiếu nhưng người kiểm tra tìm thấy chứng từ hợp lệ, hệ thống cho phép xác nhận đủ và lưu việc sửa gợi ý; không gửi yêu cầu bổ sung tự động tới người nộp”.

Đây là lựa chọn theo dữ liệu và mức rủi ro của tình huống, không phải kết luận mọi ứng dụng AI đều phải dùng cùng một mô hình giám sát.

## 12. Hồ sơ đánh giá và trách nhiệm sau triển khai

BA có thể bàn giao một phiếu đánh giá theo cấu trúc:

| Mục | Nội dung cần ghi |
|---|---|
| Mục đích | Nhu cầu nghiệp vụ, người hưởng lợi, kết quả mong đợi |
| Phạm vi | Nhiệm vụ AI hỗ trợ, loại dữ liệu, nhóm người dùng, trường hợp không được dùng |
| Bằng chứng | Nguồn mẫu, phiên bản mô hình, nhãn tham chiếu, cỡ mẫu và các khoảng trống |
| Chỉ số | Công thức, mẫu số, phân nhóm, ngưỡng nội bộ và người chấp thuận |
| Tác động | Người chịu lỗi, mức nghiêm trọng, khả năng khắc phục |
| Kiểm soát | Quy tắc bắt buộc, xác nhận con người, bảo mật, khiếu nại, đường thủ công |
| Quyết định | Cho thử, chưa cho mở rộng hoặc dừng; điều kiện phải hoàn thành |
| Theo dõi | Chủ sở hữu, lịch xem lại, sự kiện buộc đánh giá lại |

Phân công rõ:

- Chủ quy trình quyết định phạm vi nghiệp vụ và chấp nhận rủi ro còn lại trong thẩm quyền.
- BA duy trì truy vết từ rủi ro đến yêu cầu, phép đo và tiêu chí nghiệm thu.
- Nhóm dữ liệu/mô hình phân tích sai số, phiên bản và thay đổi đầu vào.
- Nhóm kỹ thuật bảo đảm phân quyền, thứ tự kiểm tra, nhật ký và khả năng chuyển đường xử lý.
- Nhóm vận hành xử lý hồ sơ, tiếp nhận phản hồi và ghi nhận sự cố.
- Các đầu mối riêng tư, an toàn và chuyên môn liên quan kiểm tra phần thuộc trách nhiệm của họ.

Sau triển khai, không chỉ theo dõi điểm số mô hình. Cần quan sát lỗi trả hồ sơ, số lần người dùng phải bổ sung, thời gian chờ, tỷ lệ sai cấp, tỷ lệ sửa gợi ý và lượng hồ sơ chuyển thủ công. Tỷ lệ sửa thấp không tự chứng minh chất lượng cao; cũng có thể là dấu hiệu người dùng không hiểu hoặc không dám sửa.

Đánh giá lại khi đổi mô hình, nhà cung cấp, danh mục chứng từ, ngưỡng nghiệp vụ, kênh nộp hoặc nhóm người dùng. Nếu dữ liệu sản xuất khác mẫu đánh giá, kết quả cũ không đủ để tự động mở rộng phạm vi.

## 13. Những lỗi BA cần tránh

- **Dùng một điểm số chung để quyết định mọi thứ:** tách lỗi theo hậu quả và lát cắt.
- **Lấy quyết định lịch sử làm sự thật tuyệt đối:** kiểm tra tiêu chí và nhãn tham chiếu.
- **Đồng nhất bình đẳng với cùng một tỷ lệ:** xem cỡ mẫu, cấu trúc công việc, mức sai tuyệt đối và tác động.
- **Chọn nhóm chỉ vì dễ thống kê:** ưu tiên nhóm liên quan đến rủi ro và có biện pháp xử lý.
- **Gọi có người bấm xác nhận là đã an toàn:** kiểm tra khả năng phát hiện, sửa và phản hồi thực tế.
- **Cho AI quyết định quy tắc vốn đã xác định:** giữ số tiền, chứng từ và cấp duyệt trong luồng có thứ tự, kiểm thử riêng.
- **Đo tốc độ nhưng bỏ quên người bị trả hồ sơ:** bổ sung chỉ số gánh nặng và khắc phục.
- **Viết giới hạn mà không có người thực thi:** gắn mỗi giới hạn với hành vi hệ thống, chủ sở hữu và bằng chứng.
- **Đánh đồng hoàn thành thử nghiệm với được phép vận hành:** quyết định mở rộng cần đúng phạm vi, đúng thẩm quyền và các điều kiện đã hoàn tất.

**Điểm chốt:** BA không cần chứng minh AI “không bao giờ sai”. BA cần làm rõ AI có thể sai ở đâu, ai phải gánh lỗi, kiểm soát nào thực sự ngăn hậu quả và bằng chứng nào cho phép sử dụng trong một phạm vi cụ thể.
