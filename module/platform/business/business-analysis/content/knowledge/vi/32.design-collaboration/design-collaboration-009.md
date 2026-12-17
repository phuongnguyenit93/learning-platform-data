# Giải đáp câu hỏi trong triển khai và quản lý quyết định phát sinh

Khi một yêu cầu đi vào triển khai, câu hỏi thường xuất hiện ở những điểm mà bản mô tả chưa làm rõ: dữ liệu bất thường, trường hợp biên, thao tác đồng thời, tích hợp chậm hoặc trách nhiệm giữa các nhóm. Một câu trả lời nhanh có thể giúp công việc tiếp tục, nhưng nếu thiếu căn cứ và phạm vi, nó cũng có thể trở thành một thay đổi nghiệp vụ không được nhận diện.

BA cần giúp nhóm đi từ **câu hỏi cụ thể đến câu trả lời có căn cứ**, hoặc đến **một quyết định đúng thẩm quyền khi chưa có câu trả lời sẵn**. Kết quả cần được nối lại với yêu cầu, thiết kế, bộ kiểm tra và những người đang thực hiện. Bài học này hướng dẫn cách thực hiện chuỗi công việc đó và giữ lịch sử của các quyết định phát sinh.

Trong BUSINESS_ANALYSIS, hoạt động này nối khảo sát nhu cầu, quy trình và bảng quy tắc với đặc tả, triển khai, đối soát và nghiệm thu. BA có thể giải thích yêu cầu đã được xác nhận, điều phối làm rõ và ghi nhận ảnh hưởng; quyền thay đổi quy tắc, chấp nhận sai lệch hay cho phép đưa hệ thống vào sử dụng cần được xác định riêng.

Các mã hồ sơ, vai trò, thời điểm, phương án và tình huống bổ sung dưới đây là **giả lập phục vụ học tập**. Bài không ghi nhận một dự án, cuộc họp, kết quả kiểm thử hay phê duyệt đã diễn ra trong thực tế.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Tiếp nhận một câu hỏi đủ ngữ cảnh để người khác phân tích mà không phải đoán lại vấn đề.
- Phân biệt giải thích yêu cầu, bổ sung điều còn thiếu, lựa chọn thiết kế, sửa lỗi và đề nghị thay đổi.
- Biết khi nào có thể trả lời từ cơ sở đã xác nhận và khi nào cần đưa đến người có thẩm quyền.
- Viết câu trả lời nêu kết luận, căn cứ, phạm vi, ảnh hưởng và việc cần làm tiếp.
- Ghi quyết định phát sinh cùng phương án, giả định, người quyết định và điều kiện có hiệu lực.
- Cập nhật các tài liệu và bộ kiểm tra liên quan, theo dõi đến khi câu trả lời được áp dụng và vấn đề được xác nhận đóng.

## 2. Vì sao một câu hỏi nhỏ có thể tạo ra thay đổi lớn?

Một lập trình viên hỏi: “Đúng 20 triệu đồng chọn trưởng bộ phận được không?” Nếu quy tắc đã xác nhận là từ 20 triệu đồng chọn giám đốc, câu trả lời có thể dựa trực tiếp vào quy tắc và không cần mở một cuộc lựa chọn nghiệp vụ mới.

Một câu khác: “Không tìm thấy giám đốc đang có hiệu lực thì chuyển cho trưởng bộ phận được không?” lại đặt ra một ngoại lệ chưa được dữ kiện ban đầu cho phép. Trả lời “cứ chuyển để phiếu không bị tắc” làm thay đổi trách nhiệm và quyền quyết định. Câu hỏi cần được phân tích, xác định người có thẩm quyền và có quyết định trước khi áp dụng đường xử lý đó.

Cả hai câu đều nhắc đến cấp duyệt, nhưng bản chất khác nhau. Nếu BA coi mọi câu hỏi đều là thay đổi, nhóm bị chậm không cần thiết. Nếu coi mọi câu hỏi đều chỉ là giải thích, nhóm có thể triển khai thêm quy tắc chưa được xác nhận.

Câu hỏi cũng có thể bộc lộ một lỗi thực thi thay vì lỗi yêu cầu. Ví dụ quy tắc đã rõ nhưng bản xây dựng chọn sai tại ranh giới. Khi đó cần sửa và kiểm chứng sản phẩm; không đổi câu chữ yêu cầu chỉ để làm cho hành vi hiện tại trở nên “đúng”.

## 3. Phân loại trước khi quyết định cách xử lý

Một câu hỏi có thể chứa nhiều phần. Hãy tách các phần có nguồn và thẩm quyền khác nhau, thay vì ép toàn bộ vào một nhãn.

| Loại | Dấu hiệu | Cách xử lý chính |
|---|---|---|
| Giải thích cơ sở hiện có | Câu trả lời đã nằm trong yêu cầu/quy tắc có hiệu lực, chỉ cần chỉ rõ nghĩa hoặc cách áp dụng | Dẫn phiên bản, giải thích và bổ sung ví dụ nếu cần; đồng bộ tài liệu diễn đạt còn khó hiểu |
| Làm rõ phần còn thiếu | Chưa có đủ dữ kiện hoặc có nhiều cách hiểu hợp lý | Ghi điểm chưa biết, tác động và người cần xác nhận; không tự biến giả định thành quy tắc |
| Lựa chọn thiết kế | Nhiều cách đáp ứng cùng nghĩa vụ trong các ràng buộc đã chốt | Đưa đến vai trò có quyền thiết kế; kiểm tra đánh đổi và ảnh hưởng nghiệp vụ |
| Lỗi thực thi hoặc tài liệu không nhất quán | Hành vi hoặc bản mô tả mâu thuẫn với cơ sở đã có | Ghi phát hiện, sửa phần sai và kiểm chứng; đánh giá xem có ảnh hưởng các bản khác không |
| Đề nghị thay đổi | Muốn thêm, bỏ, nới hoặc đổi nghĩa vụ/phạm vi đã xác nhận | Phân tích ảnh hưởng, trình đúng người có quyền, giữ phiên bản và thời điểm có hiệu lực |
| Chưa xác định được loại | Thiếu tình huống, không rõ nguồn yêu cầu hoặc không tái hiện được | Thu thập thông tin tối thiểu; ghi trạng thái đang phân tích cùng người phụ trách |

“Chỉ là làm rõ” không có nghĩa không có ảnh hưởng. Việc bổ sung một trường hợp chưa được mô tả có thể tạo thêm công việc, thay đổi dữ liệu hoặc tiêu chí nghiệm thu. Cần xem nội dung và hậu quả thực tế, không dùng tên phân loại để tránh ghi nhận phạm vi.

Một điều chỉnh diễn đạt không làm thay đổi nghĩa có thể được quản lý gọn hơn một thay đổi quy tắc. Tuy nhiên, phải giữ được căn cứ rằng nghĩa không đổi và người có trách nhiệm đã xác nhận đúng phạm vi khi cơ chế quản trị yêu cầu.

## 4. Xác định người trả lời, người quyết định và người áp dụng

Ba vai trò này có thể trùng người trong một phạm vi, nhưng không tự trùng nhau.

| Vai trò | Trách nhiệm | Cần tránh hiểu nhầm |
|---|---|---|
| Người hỏi | Nêu tình huống, trở ngại, phiên bản và quyết định đang cần | Chỉ đưa một giải pháp rồi yêu cầu xác nhận mà không có bối cảnh |
| BA/đầu mối phân tích | Tìm cơ sở, phân loại, làm rõ hậu quả, tổ chức câu trả lời và giữ truy vết | Tự nhận quyền thay đổi mọi quy tắc hoặc cam kết mọi thời hạn kỹ thuật |
| Chủ quy tắc/quy trình | Giải thích và quyết định nghiệp vụ trong phạm vi được giao | Mặc định quyền phê duyệt kiến trúc hoặc đưa sản phẩm vào vận hành |
| Vai trò thiết kế/kỹ thuật | Đề xuất và quyết định cách thực hiện trong quyền hạn, giải thích giới hạn | Âm thầm đổi điều bắt buộc vì một phương án dễ thực hiện hơn |
| Kiểm thử/người kiểm chứng | Kiểm tra tiêu chí, kịch bản, bằng chứng và giới hạn | Dùng bộ ca đang có làm nguồn duy nhất để tự đặt lại quy tắc |
| Người quyết định phạm vi/ngoại lệ | Chấp thuận đánh đổi, thay đổi hoặc ngoại lệ thuộc thẩm quyền | Chấp thuận thay cho người chịu hậu quả nhưng chưa được giao quyền |
| Người áp dụng/cập nhật | Sửa thiết kế, sản phẩm, dữ liệu, tài liệu hoặc bộ ca theo quyết định | Chỉ đọc câu trả lời rồi không cập nhật những nơi liên quan |

Với một quy tắc đã rõ, BA có thể trả lời từ cơ sở đã xác nhận trong phạm vi nhiệm vụ được giao. Không cần yêu cầu người có thẩm quyền bỏ phiếu lại cho mọi ca biên. Nếu có mâu thuẫn giữa hai nguồn có hiệu lực hoặc câu hỏi đặt ra ngoại lệ mới, cần chuyển đúng đầu mối quyết định.

Các cấp trưởng bộ phận và giám đốc trong tình huống duyệt phiếu là **cấp xử lý phiếu theo số tiền**. Chúng không tự chỉ định ai có quyền phê duyệt đặc tả, quyết định thay đổi hay cho phép phát hành phần mềm.

## 5. Tiếp nhận câu hỏi đủ để phân tích

Một câu hỏi hữu ích mô tả trở ngại đang gặp, không chỉ yêu cầu người khác đồng ý với cách làm sẵn có.

| Thông tin | Cần ghi | Ví dụ ngắn |
|---|---|---|
| Mã và người hỏi | Định danh để liên kết, đầu mối phản hồi | Q-02, người phụ trách luồng gửi phiếu |
| Đối tượng/phiên bản | Yêu cầu, thiết kế, bản xây dựng hoặc giao tiếp nào | R-02 phiên bản 1.0; thiết kế D-01 0.4 |
| Tình huống | Vai trò, đầu vào, trạng thái và thời điểm liên quan | Số tiền hợp lệ, chứng từ thiếu, chưa phân công |
| Điểm chưa rõ | Điều cần xác định hoặc hai cách hiểu đang mâu thuẫn | Có được chọn cấp tạm rồi trả bổ sung không? |
| Căn cứ đã xem | Điều đã biết và chỗ chưa tìm được câu trả lời | Quy tắc yêu cầu bổ sung trước chọn cấp |
| Ảnh hưởng | Công việc đang bị chặn, đối tượng có thể bị tác động | Thiết kế thứ tự xử lý và ca hồi quy |
| Phương án/giả định | Nếu có, ghi rõ chưa phải quyết định | Đề xuất cấp tạm để tái sử dụng một bước hiện có |
| Mốc cần phản hồi | Ngày giờ, múi giờ và lý do cần | Trước khi chốt thiết kế, không tự đồng nghĩa với hạn phải phê duyệt |

Nếu câu hỏi liên quan lỗi, bổ sung kết quả kỳ vọng, kết quả quan sát, bước tái hiện, dữ liệu mẫu phù hợp và bằng chứng. Tránh đưa thông tin nhạy cảm không cần thiết vào kênh trao đổi; mã hoặc dữ liệu giả có thể đủ để phân tích nhiều trường hợp.

**Câu hỏi chưa đủ:** “Trả bổ sung thế nào cho tiện?”

**Câu hỏi đủ hơn:** “Ở D-01 0.4, tiền 19.999.999 đồng và thiếu chứng từ. Đề xuất tạo cấp trưởng bộ phận rồi trả bổ sung, nhưng R-02 yêu cầu bổ sung trước chọn cấp. Đây có phải xung đột cần sửa thiết kế không? Phần này đang chặn thứ tự xử lý và ca kiểm thử.”

Câu thứ hai đã cung cấp đủ để nhận diện một mâu thuẫn với quy tắc. BA vẫn kiểm tra đúng phiên bản và phạm vi, nhưng không cần đoán trạng thái đầu vào hoặc kết quả đang được đề xuất.

## 6. Điều phối phản hồi theo ảnh hưởng, không theo độ ồn của kênh chat

Nhóm nên thống nhất một cách tiếp nhận và theo dõi câu hỏi. Công cụ có thể là sổ công việc, hệ thống quản lý yêu cầu hoặc một bảng có liên kết ổn định; điều cần thiết là có chủ trách nhiệm và trạng thái nhìn thấy được.

### 6.1. Ba mốc thời gian khác nhau

- **Xác nhận tiếp nhận:** đã hiểu câu hỏi và có người theo dõi.
- **Phản hồi phân tích/định hướng:** câu nào có thể trả lời, câu nào cần thêm dữ liệu hoặc quyết định; phần nào có thể tiếp tục.
- **Quyết định cuối hoặc câu trả lời đủ để áp dụng:** đã có căn cứ, thẩm quyền và điều kiện cần thiết.

Không hứa mọi câu hỏi phải có quyết định cuối trong cùng một khoảng thời gian cố định khi chưa biết độ phức tạp. Có thể thống nhất các mốc theo mức ảnh hưởng; thời hạn cụ thể là lựa chọn quản trị cần có người chịu trách nhiệm, không phải một con số mặc định của bài học.

### 6.2. Ưu tiên theo hậu quả và phụ thuộc

Cần xem câu hỏi có thể làm sai giao dịch, sai quyền, mất dữ liệu, chặn nhiều công việc hay chỉ ảnh hưởng một chi tiết trình bày. Khẩn cấp không tự tạo ra quyền quyết định vượt phạm vi. Nếu cần câu trả lời từ người khác, ghi rõ thông tin cần có và mốc chuyển cấp theo cơ chế đã thống nhất.

Trong lúc chờ, nhóm có thể tiếp tục phần công việc độc lập và có thể đảo ngược, như bổ sung bộ ca hoặc thử phương án trong môi trường kiểm soát. Phải nêu rõ phần chưa được phép áp dụng vào nghiệp vụ. Không dùng nhãn “tạm” để thực hiện một tác động tài chính hoặc chuyển quyền duyệt chưa được cho phép.

Nếu quá mốc cần phản hồi, cập nhật trạng thái, ảnh hưởng và đầu mối có quyền tháo gỡ. Không đổi yêu cầu hoặc tự xem im lặng là đồng ý để giữ tiến độ.

## 7. Viết câu trả lời có thể được sử dụng đúng

Một câu trả lời tốt thường có sáu phần, được viết ngắn hoặc dài tùy vấn đề:

1. **Kết luận trực tiếp:** áp dụng điều gì hoặc chưa thể kết luận điều gì.
2. **Căn cứ:** mã/phiên bản quy tắc, yêu cầu, chính sách hoặc quyết định liên quan.
3. **Phạm vi và điều kiện:** tình huống nào được câu trả lời bao phủ, điểm nào còn thiếu.
4. **Giải thích và ví dụ:** giúp người áp dụng hiểu tại sao, nhất là ở ranh giới.
5. **Ảnh hưởng/cập nhật:** thiết kế, ca kiểm tra, dữ liệu hoặc nhóm nào cần được cập nhật.
6. **Trạng thái và bước tiếp:** đã trả lời từ cơ sở hiện có, đang đề xuất hay chờ người có quyền quyết định; ai thực hiện phần còn lại.

**Ví dụ trả lời từ quy tắc đã rõ:**

> Phiếu đủ điều kiện đúng 20.000.000 đồng chọn cấp giám đốc. Căn cứ R-03 của hồ sơ giả lập phiên bản 1.0: trưởng bộ phận áp dụng dưới ngưỡng, giám đốc áp dụng từ ngưỡng. Bổ sung đúng giá trị biên này vào bảng quy tắc và ca kiểm tra liên quan. Câu trả lời xác nhận cấp theo số tiền, chưa xác định cá nhân hoặc ủy quyền.

**Ví dụ khi chưa đủ căn cứ:**

> Dữ kiện hiện có chưa quy định người thay thế khi không tìm được người duyệt có hiệu lực. Không có căn cứ chuyển mặc định sang cấp thấp hơn. Cần chủ quy trình làm rõ ngoại lệ, đầu mối xử lý và phạm vi quyền; nhóm kỹ thuật cung cấp các trạng thái và ảnh hưởng để trình quyết định. Đường chuyển cấp thay thế chưa được chấp thuận trong thời gian chờ.

Phần “chưa đủ căn cứ” cần kèm bước xử lý cụ thể. Chỉ nói “cần hỏi nghiệp vụ” rồi bỏ lại câu hỏi chưa giúp nhóm tiến triển. Ngược lại, một câu trả lời dứt khoát nhưng không có nguồn dễ tạo ra nghĩa vụ sai.

## 8. Tình huống chính: làm rõ khi xây dựng luồng duyệt phiếu

### 8.1. Cơ sở nghiệp vụ bắt buộc

Tình huống sử dụng đồng Việt Nam, theo thứ tự:

1. Kiểm tra số tiền là **số nguyên dương**. Không tự làm tròn số thập phân để trở thành hợp lệ.
2. Số tiền hợp lệ nhưng thiếu chứng từ thì trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Chỉ với số tiền hợp lệ và đủ chứng từ: dưới 20.000.000 đồng chọn trưởng bộ phận; từ 20.000.000 đồng chọn giám đốc.

Dấu chấm trong các giá trị tiền là dấu tách hàng nghìn; 1,5 trong ví dụ sau là số thập phân. Quy tắc chuỗi nhập và chuẩn hóa giá trị cần được làm rõ riêng, không dùng sự mơ hồ định dạng để tự làm tròn hoặc đổi giá trị nghiệp vụ.

### 8.2. Hồ sơ giả lập dùng trong bài

Giả định nhóm đã ghi các quy tắc trên thành **RQ-PH 1.0**, với R-01 kiểm tra tiền, R-02 kiểm tra chứng từ trước cấp và R-03 xác định cấp theo ngưỡng. Đây là mã và phiên bản giả lập để thực hành truy vết; không khẳng định một tài liệu dự án thật đang tồn tại.

Để thực hiện yêu cầu đo thời gian chờ và tỷ lệ sai cấp, hồ sơ học tập còn làm rõ:

| Mã | Nghĩa cần giữ |
|---|---|
| M-01 | Chờ từ phân công ban đầu vào hàng đợi đến lúc người duyệt thực sự bắt đầu xem xét |
| M-02 | Tỷ lệ sai cấp ban đầu tính trên mã phiếu đủ điều kiện đã được phân công lần đầu |
| M-03 | Giữ lịch sử sửa; tách phiếu chưa bắt đầu và phiếu đã bắt đầu nhưng thiếu mốc |

Các định nghĩa M-01 đến M-03 là phần đặc tả giả lập của nhu cầu đo lường. Chúng cần được người có trách nhiệm xác nhận trong một dự án thực, thay vì chỉ tồn tại như một suy luận riêng của người làm báo cáo.

Công thức:

    Thời gian chờ = thời điểm thực sự bắt đầu xem xét
                     − thời điểm phân công ban đầu vào hàng đợi

    Tỷ lệ sai cấp ban đầu = số phiếu đủ điều kiện chọn sai cấp lần đầu
                            / số phiếu đủ điều kiện đã được phân công lần đầu

Phiếu chưa bắt đầu tại thời điểm chốt được báo số lượng và tuổi chờ. Phiếu đã bắt đầu nhưng mất mốc là dữ liệu thiếu, không phải chưa bắt đầu hoặc không phút. Không dùng thời điểm hoàn tất thay cho bắt đầu. Sửa cấp không đặt lại mốc đầu và không xóa lỗi ban đầu.

Đếm mã phiếu duy nhất trong cùng nhóm/cửa sổ quan sát. Phiếu không hợp lệ về tiền hoặc thiếu chứng từ mà vẫn được phân công là lỗi đầu vào, báo riêng. Mẫu số bằng không làm tỷ lệ chưa xác định, không phải 0%. Thời gian bổ sung trước khi đủ điều kiện vào hàng đợi được đo riêng nếu cần đánh giá cả hành trình.

### 8.3. Sổ câu hỏi giả lập

| Mã | Câu hỏi nhận được | Phân loại ban đầu | Định hướng trả lời/xử lý |
|---|---|---|---|
| Q-01 | Đúng 20.000.000 đồng chọn ai? | Giải thích quy tắc hiện có | Chọn cấp giám đốc theo R-03; thêm ca đúng biên nếu còn thiếu |
| Q-02 | Tiền 19.999.999 đồng, thiếu chứng từ; được tạo cấp tạm rồi trả bổ sung không? | Phương án mâu thuẫn quy tắc | Không phù hợp R-02; sửa thứ tự, kiểm tra cả tác động tạo cấp/phân công |
| Q-03 | Tiền 1,5 đồng có thể làm tròn thành 2 đồng để tiếp tục không? | Đề xuất đổi điều kiện đầu vào | Không phù hợp R-01; giá trị này không phải số nguyên. Không tự làm tròn |
| Q-04 | Không tìm được người duyệt có hiệu lực thì tự chuyển xuống cấp dưới được không? | Ngoại lệ chưa được xác định | Chưa có căn cứ; trình chủ quy trình làm rõ quyền và đường xử lý |
| Q-05 | Sửa phân công thì đặt lại mốc chờ được không? | Giải thích nghĩa phép đo | Không theo M-01/M-03; giữ mốc đầu, có thể lưu thêm mốc sửa |
| Q-06 | Để giảm chờ, gửi email nhắc mỗi 15 phút được không? | Giả thuyết giải pháp, có thể phát sinh phạm vi | Làm rõ nhu cầu, người nhận, điều kiện và tác động; chưa có bằng chứng giảm chờ |
| Q-07 | Bản xây dựng chọn trưởng bộ phận tại đúng 20.000.000 đồng; sửa yêu cầu để khớp được không? | Lỗi thực thi kèm đề nghị thay quy tắc | Giữ R-03, sửa/kiểm chứng sản phẩm. Không đổi quy tắc bắt buộc để hợp hành vi sai |

Sổ trên ghi định hướng theo dữ kiện, chưa phải kết quả triển khai hoặc phê duyệt phương án mới. Q-04 và Q-06 không thể được đóng chỉ bằng một câu “BA đồng ý”. Cần đầu ra phân tích và người có quyền xác nhận phần thuộc trách nhiệm của họ.

### 8.4. Một câu hỏi có thể tách thành nhiều hồ sơ

Q-06 có ít nhất ba phần: ai đang không nhận biết phiếu, khi nào cần thông tin và gửi email theo chu kỳ có phù hợp không. Phần thứ nhất có thể làm lộ nhu cầu; phần thứ hai cần tiêu chí; phần thứ ba là phương án.

Nếu yêu cầu hiện tại đã bao phủ việc thông báo nhưng chưa chọn kênh, một phần có thể là thiết kế. Nếu thêm thông báo ngoài phạm vi, ảnh hưởng quyền nhận tin, vận hành và chi phí, cần ghi đề nghị thay đổi tương ứng. Không tự phân loại mọi thông báo là ngoài phạm vi; kiểm tra cơ sở hiện có trước.

Giữ liên kết từ Q-06 đến các đầu việc/đề nghị được tách ra. Khi một nhánh đã trả lời nhưng nhánh khác còn chờ quyết định, ghi trạng thái từng phần. Không đóng toàn bộ câu hỏi để làm sổ trông gọn.

## 9. Quản lý quyết định phát sinh bằng hồ sơ ngắn

Không phải mọi lời giải thích đều cần một hồ sơ quyết định dài. Tuy nhiên, một lựa chọn thay đổi nghĩa vụ, ảnh hưởng nhiều nhóm, tạo phụ thuộc hoặc có chi phí đảo ngược lớn cần được ghi đủ để người sau hiểu vì sao nó được chọn.

| Trường | Nội dung cần có |
|---|---|
| Mã và trạng thái | Đề xuất, đang phân tích, chờ quyết định, đã xác nhận, bị thay thế hoặc không chấp thuận |
| Câu hỏi/phát hiện nguồn | Liên kết từ đâu phát sinh và trở ngại cụ thể |
| Đối tượng/phạm vi | Yêu cầu, thiết kế, giao tiếp, dữ liệu và phiên bản bị ảnh hưởng |
| Cơ sở | Quy tắc, mục tiêu và ràng buộc có hiệu lực |
| Phương án | Lựa chọn khả thi, gồm hậu quả của việc chưa thay đổi khi có ý nghĩa |
| Giả định/phụ thuộc | Điều chưa biết, người xác nhận và ảnh hưởng nếu sai |
| Phân tích ảnh hưởng | Chức năng, dữ liệu, quyền, chất lượng, vận hành, kiểm thử, kế hoạch và chi phí liên quan |
| Quyết định và căn cứ | Chọn hoặc loại điều gì, vì sao; không trộn với một khuyến nghị chưa được xác nhận |
| Thẩm quyền/xác nhận | Người quyết định, phạm vi, kênh và thời điểm xác nhận |
| Hiệu lực/điều kiện | Áp dụng từ bản nào, cho nhóm/dữ liệu nào, cần xong điều gì trước |
| Thực hiện/kiểm chứng | Người cập nhật, tiêu chí, bằng chứng, người kiểm chứng và điều kiện đóng |
| Xem xét lại | Sự kiện/giả định thay đổi nào cần đánh giá lại; quyết định cũ bị thay thế phần nào |

Nếu chưa có người quyết định hoặc chưa có xác nhận, ghi trạng thái đó. Một ngày trong kế hoạch không thay thế ngày có hiệu lực; một người có mặt trong cuộc họp không tự được ghi là người phê duyệt tất cả nội dung.

### Ví dụ DR-04: đường xử lý khi không tìm được người duyệt

Đây là **hồ sơ đề xuất giả lập**, chưa phải ngoại lệ đã được duyệt:

- **Nguồn:** Q-04; quy tắc chọn cấp đã rõ nhưng không có dữ kiện về người nhận có hiệu lực trong một số trường hợp.
- **Phần bắt buộc:** không tự chuyển từ cấp giám đốc xuống trưởng bộ phận để xử lý phiếu từ 20.000.000 đồng; không coi chọn cấp là đã có người đủ quyền.
- **Cần làm rõ:** quyền quản trị danh sách, điều kiện ủy quyền, trạng thái khi chưa có người nhận, thông điệp cho người lập và đầu mối xử lý ngoại lệ.
- **Hướng đề xuất để đánh giá:** giữ phiếu ở trạng thái ngoại lệ chưa được phân công thành công, hiển thị kết quả rõ ràng và đưa đến đầu mối được chỉ định. Tên trạng thái, quyền thao tác và luồng xử lý cụ thể cần được xác nhận; chưa coi đây là quy tắc sẵn có.
- **Phương án không có căn cứ để áp dụng:** chuyển mặc định cho cấp thấp hơn hoặc đánh dấu đã phân công dù chưa có người có hiệu lực.
- **Ảnh hưởng:** quy trình, danh mục người duyệt, giao diện, thông báo, theo dõi phiếu chưa phân công và định nghĩa điểm vào hàng đợi.
- **Người cần quyết định:** chủ quy trình hoặc người được giao quyền đối với ngoại lệ và quản lý người duyệt; nhóm kỹ thuật đánh giá khả thi trong phạm vi của mình.
- **Trạng thái:** chờ làm rõ và xác nhận; chưa có quyền áp dụng đường ngoại lệ mới vào nghiệp vụ.

Câu “điểm vào hàng đợi” cần được xem xét vì nếu phiếu chưa phân công thành công, không nên âm thầm tính nó như đã có mốc phân công hợp lệ. Có thể cần chỉ số riêng về thời gian chờ xử lý ngoại lệ. Giữ định nghĩa M-01 cho các phiếu thuộc phạm vi của nó, và ghi rõ phần mới thay vì làm biến mất thời gian người dùng đã chờ.

Hồ sơ giúp nhóm tiến triển: biết điều nào đã rõ, điều nào không được tự suy ra và thông tin nào phải bổ sung. Nó không dùng một phương án có vẻ hợp lý để lấp chỗ trống thẩm quyền.

## 10. Phân tích ảnh hưởng trước khi câu trả lời trở thành thay đổi

Có thể dùng sáu hướng kiểm tra. Không nhất thiết mỗi câu hỏi đều cần cùng độ sâu, nhưng cần xem những hướng có liên quan.

### 10.1. Quy tắc và hành trình

Câu trả lời có thêm/bỏ điều kiện, đổi thứ tự hoặc chuyển trách nhiệm không? Q-02 nếu được trả lời đồng ý sẽ đổi trình tự bắt buộc, không chỉ đổi màn hình. Q-04 nếu được cho phép chuyển xuống cấp dưới sẽ đổi quyền quyết định, không chỉ đổi một người nhận.

### 10.2. Trạng thái và dữ liệu

Có thêm trạng thái, trường bắt buộc, lịch sử hoặc chuyển đổi dữ liệu không? Cần phân biệt dữ liệu mới, dữ liệu cũ chưa đầy đủ và dữ liệu suy diễn. Không dùng giá trị mặc định để tạo cảm giác dữ liệu lịch sử đã được xác nhận.

### 10.3. Giao tiếp và hệ thống liên quan

Một bên thay đổi tên trường hoặc nghĩa trạng thái có thể làm bên khác xử lý sai. Cần xác định người sở hữu giao tiếp, khả năng tương thích và thời điểm áp dụng. Trả lời một nhóm trong chat chưa bảo đảm các bên tích hợp đã biết và đồng bộ.

### 10.4. Chất lượng, quyền và vận hành

Một tính năng thông báo thêm có thể ảnh hưởng tải, người nhận, quyền xem nội dung và việc xử lý phản hồi. Một phương án tự gửi lại có thể tạo trùng hoặc giấu trạng thái chưa biết. Cần đưa các hậu quả vào phân tích, thay vì đánh giá duy nhất số dòng mã.

### 10.5. Kiểm thử và nghiệm thu

Bổ sung/sửa ca nào, dữ liệu nào, kết quả kỳ vọng nào? Nếu yêu cầu không đổi nhưng sản phẩm sai, giữ tiêu chí đúng và sửa sản phẩm. Nếu có quyết định thay yêu cầu hợp lệ, cập nhật bộ ca theo phiên bản mới và giữ lịch sử của kết quả cũ.

### 10.6. Kế hoạch, phạm vi và quyết định đã có

Câu trả lời có ảnh hưởng công việc đang làm, cam kết hoặc điều kiện phê duyệt không? Người có quyền cần thấy đánh đổi trước khi quyết định. Ước tính chưa có thì ghi cần cung cấp; không tự đặt một mức chi phí hoặc thời hạn chính xác mà chưa có căn cứ.

Nếu thay đổi liên quan quy tắc bắt buộc của dữ kiện bài học, không tự cho phép đổi dữ kiện để làm ví dụ thuận tiện. Trong thực tế, việc thay đổi còn phải theo phạm vi thẩm quyền và các ràng buộc có hiệu lực.

## 11. Cập nhật và truyền đạt để quyết định được áp dụng

Một câu trả lời đúng nằm riêng trong đoạn hội thoại vẫn có thể không đến được người viết bộ ca, người làm giao diện hoặc người duy trì báo cáo. Cần một nơi quản lý chính thức được nhóm thống nhất và liên kết đến các trao đổi nguồn.

### 11.1. Những nơi có thể cần cập nhật

| Loại quyết định | Nơi cần xem ảnh hưởng |
|---|---|
| Làm rõ đúng ranh giới tiền | Quy tắc, mô hình, ví dụ, thiết kế, ca đúng biên, tài liệu nghiệm thu |
| Sửa luồng thiếu chứng từ | Quy trình, chuyển trạng thái, giao diện, đường xử lý, lịch sử, ca kiểm chứng tác động |
| Bổ sung ngoại lệ người duyệt | Quy trình ngoại lệ, quyền, danh mục người nhận, thông báo, báo cáo và hướng dẫn vận hành |
| Làm rõ mốc đo | Nguồn sự kiện, mô hình dữ liệu, trích xuất, công thức, báo cáo, chất lượng dữ liệu |
| Quyết định kênh/chu kỳ nhắc | Hành vi, quyền nhận tin, thiết lập, tải, theo dõi và hỗ trợ người dùng |

Không phải bảng nào cũng phải có một bản sao đầy đủ của quyết định. Có thể dẫn cùng một nguồn chuẩn, với phiên bản và quyền truy cập phù hợp. Mục tiêu là nhất quán, không tạo nhiều bản sao khó biết bản nào có hiệu lực.

### 11.2. Nội dung truyền đạt ngắn cần đủ ý

Một cập nhật nên cho biết mã câu hỏi/quyết định, điều đã xác nhận, đối tượng/phiên bản áp dụng, hiệu lực, phần cần sửa và người chịu trách nhiệm. Với điểm còn mở, nêu trạng thái và phần còn bị chặn.

Nếu quyết định ảnh hưởng nhóm khác, xác định đầu mối nhận và cách kiểm tra đã hiểu nội dung quan trọng. Việc đã gửi hoặc đã xem thông báo không tự chứng minh công việc liên quan đã được cập nhật hay người nhận đã phê duyệt.

Lời giải thích có thể được trao đổi miệng để tháo gỡ nhanh, sau đó ghi lại mã và kết luận trước khi nó trở thành căn cứ triển khai. Khi văn bản xác nhận khác lời trao đổi ban đầu, cần làm rõ khác biệt và phiên bản, không giữ hai cách hiểu song song.

## 12. Theo dõi câu hỏi và quyết định đến khi đóng

Một sổ có thể dùng các trạng thái dưới đây; tên cụ thể tùy công cụ, nhưng ý nghĩa cần được thống nhất.

| Trạng thái | Ý nghĩa | Chưa được suy ra |
|---|---|---|
| Đã tiếp nhận | Có câu hỏi và đầu mối theo dõi | Đã đủ dữ liệu để trả lời |
| Cần bổ sung/đang phân tích | Đang làm rõ căn cứ, loại vấn đề hoặc ảnh hưởng | Người được hỏi đã quyết định |
| Chờ quyết định | Hồ sơ đã đến đúng người có quyền, còn chờ xác nhận | Đề xuất được mặc định chấp thuận |
| Đã trả lời/đã quyết định | Có nội dung, căn cứ và xác nhận phù hợp | Mọi tài liệu và sản phẩm đã được cập nhật |
| Đang áp dụng | Các nơi bị ảnh hưởng đang được sửa | Đã kiểm chứng đúng |
| Chờ kiểm chứng/xác nhận đóng | Có đầu ra nhưng cần đối chiếu tiêu chí | Người xử lý tự báo xong nghĩa là đã đóng |
| Đã đóng | Đã đủ điều kiện đóng của hồ sơ, có bằng chứng và người xác nhận | Quyết định không bao giờ cần xem xét lại |
| Bị thay thế/hủy | Có quyết định khác hoặc lý do có thẩm quyền | Lịch sử cũ được xóa khỏi hồ sơ |

### 12.1. Điều kiện đóng tùy loại câu hỏi

Với Q-01, nếu cơ sở đã rõ và không có lỗi sản phẩm liên quan, có thể chỉ cần câu trả lời được liên kết, người hỏi hiểu đúng và tài liệu ví dụ/ca cần bổ sung đã được cập nhật theo phân công. Không cần dựng một vòng phê duyệt thay đổi chỉ để nhắc lại quy tắc.

Với Q-02 hoặc Q-07 có thiết kế/bản xây dựng sai, câu trả lời đúng chưa đóng phần sửa. Cần bản sửa, bằng chứng đối chiếu/hồi quy và xác nhận của vai trò đã được giao. Có thể đóng nhánh giải thích và giữ nhánh lỗi mở nếu các hồ sơ được liên kết rõ.

Với Q-04, cần có quyết định về điểm còn thiếu và hoàn tất điều kiện áp dụng theo phạm vi. Nếu vẫn thiếu người có quyền hoặc chưa xác nhận cơ chế ngoại lệ, hồ sơ còn mở; không đóng vì BA đã gửi danh sách câu hỏi.

### 12.2. Không xóa lịch sử và không tự sửa dữ liệu cũ

Khi một ca sai được sửa, giữ kết quả cũ, phiên bản, lý do và kết quả kiểm chứng mới. Tỷ lệ sai cấp trong một nhóm quan sát cũ không được viết lại thành 0% chỉ vì cấp hiện tại đã đúng.

Nếu dữ liệu cũ không đủ tính chờ, ghi phạm vi thiếu. Có thể khôi phục bằng một nguồn đáng tin cậy nếu có và được đối soát, nhưng không tự lấy mốc hoàn tất hoặc một con số trung bình để giả làm mốc bắt đầu thật.

### 12.3. Quyết định có thể cần xem xét lại

Một giả định thay đổi, năng lực tích hợp khác dự kiến hoặc bằng chứng mới có thể làm quyết định cũ không còn phù hợp. Hồ sơ mới cần dẫn quyết định bị thay thế, lý do, phạm vi và thời điểm hiệu lực. Không sửa quyết định cũ để tạo cảm giác kết luận mới đã tồn tại từ đầu.

Một việc quá hạn vẫn giữ hạn gốc và ngày hoàn tất thực tế. Nếu có quyết định gia hạn, ghi người quyết định, lý do và mốc mới; không chỉ thay ngày để mọi việc trông đúng hạn.

## 13. Ca độc lập: trả lời câu hỏi về hoàn tiền gửi trùng

### 13.1. Dữ kiện và giả định để tự tính

Dữ kiện được cung cấp: đơn hàng **900.000 đồng**, có hai lần hoàn **300.000 đồng** và **200.000 đồng**; yêu cầu thứ hai được gửi trùng.

Bổ sung các **giả định học tập**:

- RF-01 là ý định hoàn 300.000 đồng; RF-02 là ý định hoàn 200.000 đồng. Bản gửi trùng là cùng RF-02, cùng nội dung, không phải một ý định thứ ba.
- Hai ý định này hợp lệ và mỗi ý định thực sự hoàn thành thành công đúng một lần.
- Không có phí, đổi tiền, giao dịch hoàn hoặc điều chỉnh khác trong phép tính.
- Các mã là dữ liệu giả lập để phân tích; không giả định một API thực tế đã dùng hoặc hỗ trợ chúng.

Theo các điều kiện này, tổng hoàn đúng là **500.000 đồng**, giá trị còn lại **400.000 đồng**. Nếu cộng bản trùng thêm 200.000 đồng, tổng sai là **700.000 đồng**, còn lại **200.000 đồng**. Tổng sai vẫn dưới 900.000 đồng, nên kiểm tra không vượt giá trị đơn hàng chưa đủ ngăn trùng.

Ca này độc lập với phiếu duyệt. Không áp dụng ngưỡng chọn cấp 20.000.000 đồng vào hoàn tiền và không đưa các lần gửi vào mẫu số tỷ lệ sai cấp.

### 13.2. Câu hỏi “bản trùng có thể coi là lần hoàn mới không?”

Có thể trả lời theo dữ kiện: không, vì lần nhận lại đã được xác định là cùng RF-02. Cần giữ riêng hai ý định hợp lệ và các lần gửi của từng ý định, không cộng thêm tác động tài chính cho một bản gửi lại.

Câu trả lời này xác nhận kết quả nghiệp vụ cần bảo vệ. Nó chưa chọn cơ chế kỹ thuật. Khóa nút, ràng buộc duy nhất, giao dịch, khóa xử lý hoặc hỗ trợ từ bên thanh toán đều cần được đánh giá trong toàn bộ luồng; chỉ nêu tên cơ chế chưa chứng minh kết quả bên ngoài đúng một lần.

Nếu chưa có định nghĩa nhận dạng trong dự án thật, cần hỏi ai tạo mã, mã có giữ ổn định khi gửi lại không, phạm vi duy nhất và vòng đời là gì, cùng mã khác nội dung xử lý ra sao. Cùng số tiền và cùng đơn hàng không tự chứng minh bản trùng: có thể có hai ý định riêng bằng nhau nếu nghiệp vụ cho phép. Trong bài đã biết lần sau là cùng RF-02, nên không cần đoán lại điều đó.

### 13.3. Câu hỏi “timeout thì tạo mã mới và gửi tiếp được không?”

Timeout chỉ cho biết bên gọi chưa nhận đủ kết quả trong thời hạn; chưa chứng minh bên ngoài chưa hoàn tiền. Tự đổi mã và gửi tiếp có thể tạo tác động thứ hai cho cùng nhu cầu.

Một câu trả lời đủ căn cứ cần tách:

- **Điều đã rõ:** chưa được coi timeout là bằng chứng giao dịch chắc chắn không xảy ra; giữ liên kết với ý định gốc và dấu vết các lần gửi.
- **Điều cần xác nhận:** năng lực nhận dạng yêu cầu gửi lại, truy vấn, thông báo và đối soát của bên tích hợp; trạng thái hiển thị khi kết quả chưa biết; ai có quyền thực hiện bước tiếp.
- **Quyết định thiết kế cần có:** quản lý đồng thời, thứ tự lưu trạng thái/gửi lệnh, khôi phục sau lỗi và cách tránh tạo thêm tác động trong các tình huống đã xác định.
- **Bằng chứng cần có:** từ ý định qua các lần gửi đến giao dịch cuối; đối chiếu cả trạng thái nội bộ và tác động bên ngoài trong phạm vi thử có kiểm soát.

BA giúp làm rõ nghĩa vụ và trách nhiệm; kỹ thuật phân tích cơ chế; bên sở hữu giao tiếp xác nhận năng lực và hợp đồng. Nếu chưa có thông tin bắt buộc từ bên ngoài, ghi quyết định còn chờ phụ thuộc và phần chưa được phép áp dụng. Không cam kết một API cụ thể có mọi khả năng chỉ vì phương án cần đến chúng.

### 13.4. Hồ sơ phát sinh có thể tách thế nào?

Câu hỏi hoàn trùng có thể tạo một câu trả lời nghiệp vụ, một điểm mở về nhận dạng, một quyết định thiết kế và các ca kiểm chứng. Liên kết chúng thay vì gộp vào “đã xử lý hoàn tiền”.

Một ca RF-02 gửi lại, hai bản đến đồng thời, kết quả đến muộn hoặc ứng dụng khởi động lại giữa các bước cần tiêu chí và bằng chứng riêng phù hợp. Kết quả cộng 500.000 đồng trên giấy không phải bằng chứng phần mềm đã đáp ứng các ca đó.

## 14. Ca độc lập: sự kiện giao hàng đến khác thứ tự, trùng hoặc còn thiếu

### 14.1. Bộ dữ liệu EVT-01 giả lập

Bối cảnh yêu cầu đối soát theo **mã vận đơn và mã sự kiện**. Để người học phân tích câu hỏi triển khai, giả định hợp đồng giao tiếp của ca này quy định:

- Mã sự kiện ổn định khi gửi lại và duy nhất trong phạm vi một vận đơn. Khóa đối soát là cặp mã vận đơn, mã sự kiện; không coi cùng mã ở hai vận đơn chắc chắn là cùng sự kiện.
- Nguồn gửi cung cấp số thứ tự nghiệp vụ đáng tin cậy cho từng vận đơn. Số thứ tự này được cho trong bảng; không suy từ hình thức tên mã hoặc thứ tự nhận.
- Mọi thời điểm cùng ngày, cùng múi giờ. Nguồn công bố đủ ba sự kiện S1, S2, S3 cho vận đơn VN-01 trong danh mục kỳ vọng của cửa sổ đối soát. Đây là căn cứ độc lập để biết cần tìm S2.
- Quy tắc hiển thị trạng thái vận đơn, cách xử lý sự kiện xung đột và trách nhiệm sửa dữ liệu chưa được cung cấp; chúng là điểm cần làm rõ, không được tự bịa thành chính sách.

| Vận đơn | Mã sự kiện | Thứ tự nghiệp vụ từ nguồn | Loại sự kiện | Thời điểm nghiệp vụ | Thời điểm bên nhận có bản này |
|---|---|---:|---|---|---|
| VN-01 | S1 | 1 | Tiếp nhận | 08:00 | 08:02 |
| VN-01 | S3 | 3 | Giao thành công | 08:30 | 08:31 |
| VN-01 | S3 | 3 | Giao thành công, cùng nội dung | 08:30 | 08:34 |
| VN-01 | S2 | 2 | Đang giao | 08:15 | 08:40 |

Thời điểm chốt lượt đối soát đầu là **08:35**. Dòng S2 lúc 08:40 thuộc một lượt nhận sau thời điểm chốt. Nó được đưa vào bộ đề để phân tích cập nhật sau đó, không được coi đã tồn tại ở 08:35.

Các giả định này chỉ có hiệu lực cho EVT-01. Với giao tiếp thực tế, phải xác nhận khả năng, nghĩa của mã, thứ tự và nguồn đối soát; không mặc định mọi nhà cung cấp có số thứ tự nghiệp vụ hoặc danh mục kỳ vọng.

### 14.2. Câu hỏi “mỗi callback mới nhất ghi đè trạng thái là được không?”

Bộ dữ liệu cho thấy thời điểm nhận không phản ánh thứ tự nghiệp vụ: S3 đến trước S2. Nếu chỉ lấy bản đến cuối, S2 có thể đẩy hiển thị lùi về “đang giao” sau khi đã nhận “giao thành công”.

Có thể kết luận phương án dựa duy nhất vào thứ tự nhận chưa đủ căn cứ để phản ánh đúng chuỗi nghiệp vụ của ca này. Tuy nhiên, chưa nên tự chọn toàn bộ quy tắc cập nhật trạng thái chỉ từ một bảng. Cần làm rõ cách xử lý sự kiện muộn, sửa trạng thái, xung đột và sự kiện bù theo hợp đồng cùng chủ nghiệp vụ.

Câu trả lời nên nêu dữ kiện, yêu cầu giữ lịch sử/đối soát và điểm cần quyết định, thay vì nói “luôn lấy thời gian lớn nhất” mà chưa biết độ tin cậy đồng hồ hoặc khả năng có sự kiện điều chỉnh.

### 14.3. Câu hỏi “S3 gửi hai lần có đếm hai lần giao thành công không?”

Theo giả định đã cho, hai bản cùng cặp VN-01/S3, cùng nội dung là hai lần nhận của một sự kiện. Khi thống kê số sự kiện nghiệp vụ duy nhất, không đếm thành hai sự kiện giao thành công. Có thể và nên giữ thông tin số lần nhận để điều tra gửi lại theo nhu cầu vận hành.

Nếu cùng cặp khóa nhưng nội dung khác, đó không còn là trường hợp trùng cùng nội dung đã cho. Cần một quy tắc xung đột được xác nhận; không âm thầm bỏ một bản hoặc sửa dữ liệu mà không có dấu vết.

### 14.4. Câu hỏi “không thấy S2 lúc 08:35 là mất vĩnh viễn phải không?”

Lúc 08:35, nguồn kỳ vọng có S1/S2/S3 nhưng bên nhận mới có hai sự kiện duy nhất S1 và S3, kèm một bản nhận lại S3. Có thể ghi **S2 chưa tìm thấy ở bên nhận tại thời điểm chốt**, cần đối soát/tra cứu hoặc yêu cầu gửi lại theo quy trình đã thống nhất.

Chưa có căn cứ kết luận mất vĩnh viễn, chưa xác định lỗi ở nguồn, mạng, xử lý nhận hay trích xuất. Trong nhánh dữ liệu đã cho, S2 đến lúc 08:40; lượt đối soát sau có thể cập nhật thành đã nhận muộn, giữ lịch sử lần trước chứ không viết lại rằng 08:35 đã đủ.

Như vậy, một câu hỏi triển khai dẫn đến ba hồ sơ liên quan nhưng khác nhau: nhận trùng, thứ tự cập nhật và xử lý phần còn thiếu. BA cần ghi rõ mỗi hồ sơ dựa vào điều đã xác nhận nào và quyết định nào còn mở.

## 15. Những cách xử lý dễ làm quyết định bị thất lạc

### 15.1. Trả lời chỉ trong một cuộc trò chuyện riêng

Người hỏi hiểu nhưng người viết ca kiểm thử hoặc bên tích hợp không nhận được thay đổi. Cần đưa kết luận vào nguồn quản lý đã thống nhất, giữ liên kết đến ngữ cảnh và xác định các đầu mối bị ảnh hưởng.

### 15.2. Dùng “tạm thời” để bỏ qua nghĩa vụ

Một giả định trong mô hình thử có thể được chấp nhận khi phạm vi và giới hạn rõ. Một lần hoàn tiền thật hoặc một cấp duyệt sai không trở nên vô hại chỉ vì được gọi là tạm thời. Cần đúng thẩm quyền, ràng buộc và điều kiện trước khi áp dụng.

### 15.3. Chỉ ghi “đã thống nhất”

Không biết thống nhất phương án nghiên cứu, nội dung yêu cầu hay quyền đưa vào sử dụng. Ghi đối tượng, phiên bản, quyết định cụ thể và người có quyền; phần chưa có xác nhận vẫn còn mở.

### 15.4. Biến ca kiểm thử hiện có thành nguồn đặt lại quy tắc

Nếu ca hiện có thiếu đúng 20.000.000 đồng, bổ sung ca theo quy tắc; không suy ra rằng biên chưa được kiểm tra thì được tùy ý chọn. Nếu ca đang kỳ vọng sai, sửa kỳ vọng với căn cứ và giữ lịch sử.

### 15.5. Đóng khi có câu trả lời nhưng chưa áp dụng

Với một lỗi triển khai hoặc thay đổi đã được xác nhận, cần theo dõi cập nhật và kiểm chứng. Có thể tách trạng thái “đã trả lời” khỏi “đã đóng”, thay vì ép mọi việc vào một cờ hoàn thành.

### 15.6. Gán nguyên nhân từ dữ kiện chưa đủ

Một timeout không chứng minh chưa hoàn tiền. Một sự kiện chưa thấy không chứng minh nhà cung cấp làm mất. Một lần chọn sai cấp không chứng minh người triển khai cố ý bỏ quy tắc. Ghi quan sát, giả thuyết và bằng chứng cần bổ sung thành các phần riêng.

## 16. Bài tập thực hành

Phần này chỉ nêu đề bài. Phần tự đối chiếu ở mục 17. WAIT-EX, ca hoàn tiền và EVT-01 là các bộ dữ liệu độc lập, không cộng đối tượng hoặc mẫu số với nhau.

### A. Phân loại và chọn cách phản hồi

Dùng RQ-PH 1.0 và các quy tắc ở mục 8. Với từng câu, xác định loại vấn đề chính, phần có thể trả lời ngay, phần cần quyết định và nơi cần cập nhật.

| Mã bài | Câu hỏi/tình huống |
|---|---|
| A1 | Bảng quy tắc hiện ghi từ 20.000.000 đồng là giám đốc. Người hỏi muốn xác nhận đúng 20.000.000 đồng |
| A2 | Bản xây dựng chọn trưởng bộ phận cho đúng 20.000.000 đồng; đề nghị sửa ca kiểm thử để coi là đạt |
| A3 | Tiền 1,5 đồng được đề nghị tự làm tròn thành 2 đồng cho thuận nhập liệu |
| A4 | Phiếu thiếu chứng từ nhưng muốn tạo cấp tạm trong dữ liệu, không hiển thị lên màn hình |
| A5 | Không có người duyệt có hiệu lực; muốn chuyển tự động xuống cấp thấp hơn, chưa có quy tắc ngoại lệ |
| A6 | Hai cấu trúc lưu dữ liệu đều được nhóm kỹ thuật chứng minh đáp ứng lịch sử và các ràng buộc đã chốt; cần chọn theo phạm vi ủy quyền thiết kế |
| A7 | Muốn nhắc email mỗi 15 phút vì cho rằng sẽ giảm chờ; chưa có dữ liệu hành vi hoặc căn cứ phạm vi |
| A8 | Đã có câu trả lời đúng về biên tiền trong chat nhưng thiết kế và bộ ca vẫn dùng điều kiện cũ |

Không tự bổ sung một phê duyệt hoặc kết quả thử nghiệm không được đề bài cung cấp.

### B. Viết câu trả lời và hồ sơ quyết định còn mở

Một người hỏi:

> Không tìm thấy người duyệt có hiệu lực cho một phiếu đủ chứng từ 25.000.000 đồng. Để kịp tiến độ, chuyển trưởng bộ phận và đặt trạng thái đã phân công được không? Nếu không trả lời trước giờ chốt thiết kế thì chúng tôi hiểu là đồng ý.

Giả định có phân vai học tập:

- Lan là chủ quy trình, có quyền quyết định nội dung ngoại lệ nghiệp vụ trong phạm vi này.
- Minh có quyền quyết định kỹ thuật trong các ràng buộc đã chốt, không có quyền đổi cấp duyệt.
- Hạnh kiểm chứng tiêu chí và bằng chứng, không thay Lan phê duyệt ngoại lệ.
- Thảo là BA điều phối và quản lý sổ câu hỏi.
- Chưa có ý kiến xác nhận của Lan, chưa có quy tắc về người thay thế và chưa có quyết định cho phép đường xử lý mới.

Hãy:

1. Viết câu trả lời ngắn nêu phần đã rõ và phần chưa có căn cứ.
2. Ghi một hồ sơ đề xuất gồm vấn đề, cơ sở, phương án cần đánh giá, tác động, người quyết định và trạng thái.
3. Nêu thông tin cần bổ sung cùng người nên cung cấp; không tự đặt Lan đã đồng ý.
4. Xác định có được hiểu im lặng là chấp thuận không và phần nào của công việc có thể tiếp tục mà không áp dụng ngoại lệ.
5. Nêu điều kiện cần để hồ sơ được chuyển từ “chờ quyết định” sang “đã áp dụng và đóng”.

### C. Trả lời câu hỏi về đo lường bằng WAIT-EX

Tập WAIT-EX độc lập với mọi ca trước. Mọi thời điểm cùng ngày/cùng múi giờ; chốt lúc **09:00**, tính phút lịch. Mỗi dòng là một mã phiếu duy nhất, không có gửi trùng hoặc thay đổi tiền/chứng từ trong cửa sổ quan sát. W1–W4 có số tiền nguyên dương và đủ chứng từ ngay từ đầu. W5 có số tiền hợp lệ nhưng thiếu chứng từ trong toàn bộ cửa sổ.

| Mã | Số tiền, đồng | Phân công ban đầu | Thay đổi | Bắt đầu xem xét/tình trạng |
|---|---:|---|---|---|
| W1 | 19.999.999 | Trưởng bộ phận, 08:00 | Không | 08:10 |
| W2 | 20.000.000 | Trưởng bộ phận, 08:05 | Sửa sang giám đốc 08:15 | 08:25 |
| W3 | 25.000.000 | Giám đốc, 08:30 | Không | Chưa bắt đầu |
| W4 | 8.000.000 | Trưởng bộ phận, 08:35 | Không | Đã bắt đầu, thiếu mốc; trạng thái được xác nhận từ nguồn riêng |
| W5 | 9.000.000, thiếu chứng từ | Trưởng bộ phận, 08:40 | Không | Chưa bắt đầu |

Người làm báo cáo hỏi:

> W2 hiện đúng cấp rồi thì bỏ khỏi lỗi nhé? Tính chờ từ lúc sửa 08:15; W3 và W4 cho bằng không để khỏi trống; W5 cũng đưa vào mẫu số vì đã có phân công. Báo cáo sẽ thể hiện kết quả đẹp hơn.

Hãy viết phản hồi kèm phép tính:

1. Nhóm đủ điều kiện và tỷ lệ sai cấp ban đầu.
2. Thời gian chờ W1/W2 và số trung bình của đúng nhóm có đủ mốc.
3. Cách trình bày W3, W4 và W5.
4. Có thể kết luận đạt mục tiêu chờ hoặc đã cải thiện không khi chưa có ngưỡng, hiện trạng trước thay đổi hoặc điều kiện so sánh?
5. Những phần nào phải cập nhật để câu trả lời được áp dụng nhất quán?

### D. Câu hỏi tích hợp và giới hạn kết luận

Dùng riêng từng ca ở mục 13 và 14.

**D1 — hoàn tiền:** người triển khai nói khóa nút là đủ; RF-02 gửi trùng vẫn có thể cộng thêm vì tổng hoàn 700.000 đồng chưa vượt đơn 900.000 đồng. Khi timeout sẽ tự tạo mã mới để gửi lại.

- Viết câu trả lời phân biệt điều sai với kết quả cần bảo vệ và phần cơ chế còn phải phân tích.
- Nêu tổng hoàn/giá trị còn lại đúng theo giả định và giá trị sai nếu tính thêm bản trùng.
- Liệt kê ít nhất ba thông tin hoặc kịch bản phải làm rõ/kiểm chứng trước khi chốt giải pháp.

**D2 — sự kiện giao hàng:** dùng EVT-01 đúng thời điểm chốt 08:35.

- Có bao nhiêu bản nhận, bao nhiêu sự kiện nghiệp vụ duy nhất và bao nhiêu bản nhận lại cùng nội dung của S3?
- Sự kiện nào chưa tìm thấy ở bên nhận theo danh mục kỳ vọng? Có được kết luận mất vĩnh viễn không?
- Khi S2 đến 08:40, có thể viết lại báo cáo rằng 08:35 đã đủ không? Có được mặc định lấy bản đến cuối để đổi trạng thái không?
- Ghi một câu trả lời có phần dữ kiện đã rõ, điểm cần quyết định và bước xử lý tiếp.

## 17. Gợi ý tự đối chiếu

### A. Loại vấn đề và hành động

| Mã | Gợi ý |
|---|---|
| A1 | Giải thích cơ sở đã rõ: chọn giám đốc tại đúng ngưỡng. Dẫn R-03/phiên bản, bổ sung ví dụ hoặc ca biên nếu cần |
| A2 | Lỗi thực thi và ca đang đề nghị bị đổi sai. Giữ kỳ vọng theo R-03, sửa sản phẩm, kiểm chứng lại; không thay quy tắc để hợp hành vi sai |
| A3 | Đề xuất thay điều kiện đầu vào, trái R-01. Số thập phân không được tự làm tròn. Nếu có vấn đề định dạng chuỗi thì phân tích riêng mà không đổi giá trị |
| A4 | Thiết kế mâu thuẫn R-02, dù gọi là tạm hoặc ẩn. Sửa thứ tự và kiểm tra cả bản ghi/tác động, không chỉ màn hình cuối |
| A5 | Ngoại lệ chưa xác định, cần người có quyền về nghiệp vụ; chưa có căn cứ chuyển xuống cấp thấp hoặc báo phân công thành công |
| A6 | Lựa chọn thiết kế trong thẩm quyền đã cho; ghi căn cứ/đánh đổi phù hợp, không bắt chủ quy trình quyết định cấu trúc dữ liệu nếu không thuộc trách nhiệm |
| A7 | Giả thuyết giải pháp; làm rõ người cần thông tin, thời điểm, phạm vi, quyền nhận tin và tác động. Chưa kết luận email 15 phút sẽ giảm chờ |
| A8 | Câu trả lời chưa được áp dụng đầy đủ. Liên kết chat với nguồn quản lý, cập nhật các nơi còn sai và theo dõi kiểm chứng; không coi mọi việc đã đóng |

Không phải mọi trường hợp đều cần một thủ tục thay đổi giống nhau. Mức xử lý phải tương xứng ảnh hưởng, nhưng các phần bắt buộc và quyền quyết định vẫn cần được giữ.

### B. Không tự tạo ngoại lệ hoặc cơ chế im lặng là đồng ý

Một câu trả lời có thể ghi:

> Phiếu đủ điều kiện 25.000.000 đồng phải chọn cấp giám đốc theo R-03. Dữ kiện hiện có chưa quy định người thay thế khi không tìm được người có hiệu lực; chưa có căn cứ chuyển cho trưởng bộ phận hoặc báo đã phân công thành công. Thảo sẽ ghi Q-B và điều phối Lan làm rõ ngoại lệ, cùng Minh cung cấp trạng thái/phương án và ảnh hưởng. Trong thời gian chờ, đường chuyển xuống cấp dưới chưa được chấp thuận; không coi hết giờ chốt là đồng ý.

Hồ sơ đề xuất cần giữ rõ: quy tắc cấp không đổi, thông tin người có hiệu lực còn thiếu, phương án quản lý ngoại lệ cần đánh giá, ảnh hưởng quy trình/quyền/dữ liệu/mốc đo và Lan là người có quyền quyết định nghiệp vụ trong phân vai giả lập. Trạng thái phù hợp là chờ bổ sung/chờ quyết định, tùy hồ sơ đã đủ để trình hay chưa.

Cần thông tin từ Lan hoặc người quản lý quy trình/danh mục được chỉ định về ủy quyền, người thay thế và đầu mối xử lý; Minh cung cấp cách biểu diễn trạng thái, khả năng triển khai và tác động; Hạnh góp ý tiêu chí kiểm chứng. Thảo tổng hợp, không tự xác nhận thay Lan.

Nhóm có thể tiếp tục phân tích, chuẩn bị ca ngoại lệ, kiểm tra dữ liệu danh mục hoặc thử phương án trong phạm vi kiểm soát được cho phép. Chưa được áp dụng một đường chuyển quyền mới vào nghiệp vụ chỉ vì công việc khác đang chờ.

Để chuyển đến đã áp dụng/đóng, cần đúng quyết định có thẩm quyền; nội dung/phiên bản/hiệu lực và điều kiện rõ; các tài liệu và sản phẩm bị ảnh hưởng được cập nhật; có bằng chứng kiểm chứng và người xác nhận theo tiêu chí đóng. Nếu quyết định yêu cầu xem xét lại trước khi sử dụng, đóng công việc sửa chưa tự tạo quyền sử dụng.

### C. Đọc đúng WAIT-EX

Nhóm đủ điều kiện đã phân công gồm **W1, W2, W3, W4**, tổng bốn. W2 chọn trưởng bộ phận tại đúng 20.000.000 đồng là sai cấp ban đầu. Tỷ lệ **1/4 = 25%**. Sửa lúc 08:15 không xóa lỗi.

- W1 chờ 08:10 − 08:00 = **10 phút**.
- W2 chờ 08:25 − 08:05 = **20 phút**, không phải 10 phút từ mốc sửa.
- Trung bình của **hai phiếu đủ điều kiện đã bắt đầu và có đầy đủ mốc** = (10 + 20)/2 = **15 phút**.

W3 chưa bắt đầu, tuổi chờ tại 09:00 là **30 phút**. W4 đã bắt đầu nhưng thiếu mốc, cần báo một trường hợp thiếu dữ liệu; không biến thành chưa bắt đầu hoặc không phút. W5 là một lỗi đầu vào: thiếu chứng từ vẫn được phân công, cần báo riêng và xử lý theo R-02. Không thêm W5 vào mẫu số để làm tỷ lệ thành 20%.

Phản hồi cần nêu kết quả cùng phạm vi: 15 phút không phải chờ của toàn bộ nhóm, không có ngưỡng để nói đạt và không có số liệu/điều kiện so sánh để nói đã cải thiện. “Báo cáo đẹp hơn” không phải căn cứ đổi công thức hoặc sửa dữ liệu.

Cần cập nhật định nghĩa chỉ số, nguồn sự kiện/lịch sử, trích xuất, công thức và nhóm hiển thị, cùng ca kiểm chứng sửa cấp/pending/thiếu mốc/lỗi đầu vào. Nếu dữ liệu cũ không đủ, giữ giới hạn thay vì lấp bằng một giá trị giả.

### D1. Hoàn tiền

Tổng đúng **500.000 đồng**, còn lại **400.000 đồng**. Nếu tính thêm bản trùng RF-02, tổng sai **700.000 đồng**, còn lại **200.000 đồng**. Kiểm tra không vượt giá trị đơn hàng không ngăn được sai lệch này.

Khóa nút không đủ bao phủ gửi lại hoặc đường khác. Theo dữ kiện, RF-02 gửi trùng vẫn là cùng ý định, không được tạo thêm tác động. Timeout không chứng minh chưa hoàn; tự tạo mã mới có thể làm mất liên kết với ý định gốc.

Cần làm rõ mã và vòng đời nhận dạng, cùng mã khác nội dung, hai bản đến đồng thời, trạng thái khi kết quả chưa biết, khả năng truy vấn/nhận trùng/thông báo của bên ngoài, phục hồi sau lỗi và trách nhiệm đối soát. Không mặc định một API thật hỗ trợ đủ các năng lực đó.

Có thể kết luận lập luận cộng bản trùng là không phù hợp dữ kiện và phương án mô tả chưa đủ bảo vệ kết quả. Chưa có bằng chứng thực thi để tuyên bố một hệ thống thật đã hoàn đúng hoặc sai. Cần bổ sung thiết kế và kiểm chứng toàn luồng, không chỉ đưa ra tên một cơ chế.

### D2. Sự kiện giao hàng

Lúc **08:35**, bên nhận đã có **ba bản nhận**: S1 lúc 08:02, S3 lúc 08:31 và bản S3 lại lúc 08:34. Có **hai sự kiện nghiệp vụ duy nhất** theo cặp vận đơn/mã sự kiện, với **một bản nhận lại cùng nội dung** của S3.

Danh mục kỳ vọng có S1, S2, S3 nên **S2 chưa tìm thấy ở bên nhận tại thời điểm chốt**. Đây không phải kết luận mất vĩnh viễn hoặc nguyên nhân ở một thành phần cụ thể. Cần đối soát theo nguồn và quy trình đã thống nhất.

Lúc 08:40, S2 đến làm lượt quan sát mới có đủ ba sự kiện duy nhất. Ghi đã nhận muộn và liên kết cập nhật, không viết lại rằng 08:35 đã đủ. S2 đến cuối nhưng thứ tự nghiệp vụ là 2, sau S1 và trước S3; chỉ dùng thứ tự nhận để ghi đè trạng thái là không đủ căn cứ.

Một câu trả lời có thể nêu:

> Tại 08:35 có ba bản nhận nhưng chỉ hai sự kiện duy nhất của VN-01; S3 đã gửi lại một lần, S2 còn thiếu theo danh mục nguồn. Không kết luận mất vĩnh viễn. Đề nghị đối soát/tra cứu theo quy trình; khi S2 đến lúc 08:40 ghi nhận muộn và giữ lịch sử. Quy tắc cập nhật trạng thái với sự kiện muộn/xung đột chưa được cung cấp, cần chủ nghiệp vụ và bên sở hữu giao tiếp xác nhận; không mặc định lấy bản đến cuối.

## 18. Mẫu sử dụng cho câu hỏi và quyết định phát sinh

### 18.1. Phiếu câu hỏi

| Trường | Nội dung cần điền |
|---|---|
| Mã, người hỏi, đầu mối theo dõi | Ai cần câu trả lời và ai chịu trách nhiệm điều phối? |
| Đối tượng/phiên bản | Cơ sở yêu cầu, thiết kế, sản phẩm hoặc giao tiếp liên quan |
| Tình huống và điểm chưa rõ | Đầu vào, trạng thái, vai trò; điều cần quyết định chính xác |
| Căn cứ đã xem | Nguồn có hiệu lực và mâu thuẫn/thông tin thiếu |
| Ảnh hưởng và mốc cần phản hồi | Công việc bị chặn, hậu quả, ngày giờ/múi giờ |
| Phân loại | Giải thích, làm rõ, thiết kế, lỗi, thay đổi hoặc cần phân tích |
| Câu trả lời | Kết luận, căn cứ, phạm vi, điều kiện, ví dụ khi cần |
| Quyết định liên kết | Mã, người có quyền, trạng thái và xác nhận nếu có |
| Việc phải cập nhật | Thiết kế, yêu cầu, dữ liệu, bộ ca, vận hành hoặc nhóm liên quan |
| Điều kiện đóng | Đầu ra, bằng chứng, người kiểm chứng/xác nhận và hạn |
| Lịch sử | Những lần trao đổi, thay đổi câu trả lời và quyết định bị thay thế |

### 18.2. Câu kiểm tra trước khi áp dụng một quyết định

- Đã biết đây là giải thích từ cơ sở hiện có hay một quyết định mới chưa?
- Nguồn, phạm vi và phiên bản có rõ để người khác áp dụng giống nhau không?
- Đúng người có quyền đã xác nhận phần cần quyết định chưa?
- Giả định và điều kiện chưa hoàn thành có còn được nhìn thấy không?
- Những nơi bị ảnh hưởng đã có chủ trách nhiệm cập nhật và bằng chứng kiểm chứng chưa?
- Khi câu trả lời thay đổi, hồ sơ có giữ được lịch sử, thời điểm hiệu lực và việc cần xem xét lại không?

Một câu hỏi được xử lý tốt không chỉ có một lời đáp. Nhóm cần biết lời đáp dựa vào đâu, được phép áp dụng đến đâu, ai chịu trách nhiệm cho phần còn lại và điều gì chứng minh vấn đề đã được giải quyết. Quản lý được chuỗi đó giúp triển khai tiếp tục với thông tin rõ ràng, đồng thời giữ đúng yêu cầu và các quyết định có thẩm quyền.
