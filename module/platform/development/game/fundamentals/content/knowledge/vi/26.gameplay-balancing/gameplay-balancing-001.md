# Xác định mục tiêu cân bằng theo thể loại và chế độ chơi

> **Trọng tâm bài học:** Xác định mục tiêu cân bằng riêng cho thể loại, chế độ và nhóm đang xét, rồi kiểm tra bằng thước đo có đơn vị, mẫu số và bối cảnh rõ ràng. **Nguyên tắc cốt lõi:** Chốt lời hứa trải nghiệm, mục tiêu và rào chắn trước đợt đánh giá; đạt hợp đồng số học không đồng nghĩa đã chứng minh công bằng, mức tiếp cận hay trải nghiệm của người chơi thật.

## Mục tiêu học tập

1. Chuyển một mong muốn như “thư giãn nhưng vẫn có lựa chọn” thành mục tiêu có đối tượng, bối cảnh, thước đo và giới hạn.
2. Phân biệt cân bằng lựa chọn, độ khó, nhịp độ, đóng góp hợp tác và cơ hội thi đua; không dùng một tỷ lệ chung thay cho tất cả.
3. Viết riêng hợp đồng cho từng chế độ, phiên bản luật, nhóm trải nghiệm, thiết bị và thiết lập đang đánh giá.
4. Định nghĩa đúng đơn vị quan sát, tử số, mẫu số, khoảng thời gian và cách xử lý phiên chưa có kết quả.
5. Phát hiện trường hợp đạt mục tiêu số học nhưng vi phạm rào chắn, hoặc chưa đủ dữ liệu để kết luận.
6. Chạy chương trình JavaScript tự chứa, giải thích kết quả của ba chế độ và đề xuất bước thử trong bản game thật.

## 1. Bối cảnh, phạm vi và kiến thức đầu vào

Một trò chơi có thể quá khó với người mới nhưng quá dễ với nhóm quen luật; một bản đồ có thể cho hai phía cơ hội tương đương nhưng khiến một vai trò trong đội không có việc hữu ích để làm. Vì vậy, “cân bằng hơn” chưa phải một yêu cầu có thể triển khai. Trước khi đổi tốc độ, phần thưởng hay số lượng nhiệm vụ, cần biết **đang bảo vệ trải nghiệm nào, của ai, trong chế độ nào và bằng bằng chứng gì**.

Bài học xây dựng ba bản yêu cầu cân bằng cho cùng một trò chơi làm vườn: chơi đơn, hợp tác hai người và thi đua hai phía. Các số liệu, mục tiêu, mã và phiên mẫu đều được tự tạo để học cách kiểm tra hợp đồng thiết kế. Chúng không phải dữ liệu của người chơi thật, tiêu chuẩn của một thể loại, chứng nhận công bằng hay khuyến nghị giữ chân người chơi bằng áp lực.

Cần hiểu biến, mảng, hàm, điều kiện, số hữu hạn và khái niệm trạng thái gameplay đã xác nhận. Không cần engine, dịch vụ phân tích hay thuật toán xếp hạng. Chạy ví dụ bằng Node.js hỗ trợ `structuredClone` và thư viện chuẩn `node:assert/strict`. Mã không cài gói ngoài, không kết nối mạng, không ghi tệp và không đọc dữ liệu cá nhân.

Sản phẩm cuối của bài không phải một bảng “thông số chuẩn”. Đó là một **bản cam kết điều tra** đủ rõ để hai người đọc cùng dữ liệu, tính cùng kết quả và biết cùng giới hạn.

## 2. Bắt đầu từ lời hứa trải nghiệm, không bắt đầu từ con số

### 2.1. Một thông số chỉ có nghĩa trong hệ thống

Giả sử bình tưới chứa 10 đơn vị nước thay vì 8. Thay đổi ấy có thể:

- Giảm chuyến đi lặp lại trong chế độ thư giãn.
- Làm mất quyết định chọn cây nào trong thử thách quản lý tài nguyên.
- Khiến người chạy việc tiếp nước ít có vai trò trong chế độ hợp tác.
- Thay đổi lợi thế của vị trí gần trạm nước trong thi đua.
- Không giải quyết vấn đề gì nếu người mới chưa nhìn thấy trạm nước.

Không có kết luận chung rằng 10 tốt hơn 8. Cùng một sửa đổi có thể đúng cho một lời hứa và sai cho lời hứa khác.

Một cách phân tích hữu ích là tách luật/dữ liệu, hành vi sinh ra khi chơi và trải nghiệm mong muốn. Khung MDA đưa ra ba góc nhìn này để hỗ trợ phân tích và lặp thiết kế; nó không cung cấp bộ ngưỡng cân bằng cho mọi trò chơi. Trong bài, ta vận dụng sự phân biệt ấy: thay số nước là can thiệp vào luật, giảm số chuyến là hành vi có thể quan sát, còn “bớt mệt và vẫn được lựa chọn” cần được kiểm tra thêm với người chơi. [MDA, Hunicke, LeBlanc và Zubek](https://aaai.org/papers/ws04-04-001-mda-a-formal-approach-to-game-design-and-game-research/)

### 2.2. Mẫu câu cho một mục tiêu có thể làm việc

Dùng cấu trúc:

> Trong [chế độ và phiên bản], đối với [nhóm người chơi và điều kiện], chúng ta muốn [hành vi hoặc khả năng], được theo dõi bằng [thước đo đã định nghĩa], trong khi không làm xấu [rào chắn]; sẽ kiểm tra lại bằng [bằng chứng và phạm vi].

Ví dụ tự xây dựng:

> Trong màn giới thiệu chơi đơn, với người chưa biết luật dùng bàn phím và thiết lập tiêu chuẩn, muốn phần lớn người tham gia hoàn thành chuỗi trồng–tưới–thu hoạch sau khi hiểu hướng dẫn; theo dõi hoàn thành, thời gian của lượt hoàn thành và lý do dừng; không đánh đổi bằng lỗi điều khiển hoặc mất tiến trình; kiểm tra mô hình trước, rồi quan sát phiên chơi có sự đồng ý.

Câu này vẫn cần chốt các con số trước một đợt đánh giá định lượng. Tuy nhiên, nó đã ngăn được ba sai hướng: gộp người mới với người quen, tối ưu thời gian mà quên hiểu luật, và coi mọi phiên dừng là do độ khó.

### 2.3. Mục tiêu khác với giả thuyết và núm chỉnh

| Thành phần | Ví dụ trong vườn ảo | Vai trò |
|---|---|---|
| Lời hứa | Được lập kế hoạch ngắn, không bị vội vì thao tác lặp | Định hướng trải nghiệm |
| Mục tiêu | Hoàn thành chuỗi việc trong nhóm và điều kiện được khai báo | Định nghĩa điều muốn đạt |
| Thước đo | Số lượt hoàn thành chia số lượt đã bắt đầu hợp lệ | Cách quan sát một phần mục tiêu |
| Giả thuyết | Quãng đường tiếp nước đang lấn át quyết định chọn cây | Điều cần kiểm tra |
| Can thiệp | Di chuyển một trạm nước, giữ các luật khác | Thay đổi có thể so sánh |
| Rào chắn | Không làm một vai trò hợp tác trở nên vô nghĩa | Điều không được đánh đổi |
| Bằng chứng bổ sung | Quan sát đường đi và hỏi lý do chọn tuyến | Phần con số chưa trả lời |

Đừng viết “tăng nước lên 10” vào ô mục tiêu. Đó là một phương án có thể thất bại. Nếu nó là mục tiêu ngay từ đầu, nhóm dễ chỉ tìm lý do để giữ phương án.

## 3. Thể loại gợi câu hỏi, chế độ quyết định hợp đồng

### 3.1. Không suy mục tiêu chỉ từ nhãn thể loại

“Giải đố”, “đi cảnh”, “quản lý”, “thi đua” hay “thư giãn” là các nhãn tóm tắt. Một game có thể dùng nhiều nhãn, còn hai game cùng nhãn có thể hứa trải nghiệm khác nhau.

| Kiểu trải nghiệm | Điều thường đáng tìm hiểu | Một mục tiêu sai dễ mắc |
|---|---|---|
| Giải đố suy luận | Người chơi có đủ thông tin để lập giả thuyết và thử lại? | Mọi người phải giải trong cùng số giây |
| Đi cảnh không bạo lực | Nhìn thấy đích, đọc chuyển động và học từ lần thử? | Mọi khoảng nhảy có cùng độ khó |
| Quản lý tài nguyên | Có nhiều kế hoạch khả thi, chi phí có hậu quả dễ hiểu? | Mọi hành động cho cùng sản lượng |
| Xây dựng sáng tạo | Công cụ phản hồi đúng ý định, ít cản trở biểu đạt? | Phải có tỷ lệ thất bại tối thiểu |
| Phiêu lưu khám phá | Nhánh phụ có đáng tìm, không lạc vì tín hiệu thiếu? | Mọi người đi tuyến ngắn nhất |
| Đua thời gian | Kỹ năng và tuyến đường tạo khác biệt, so sánh có cùng điều kiện? | Mọi người đạt cùng thời gian |
| Hợp tác | Thành công nhóm đi cùng cơ hội đóng góp? | Hai người phải nhấn cùng số nút |
| Thi đua đối xứng | Vị trí, thông tin và luật không tạo lợi thế ngoài ý muốn? | Mỗi người phải thắng đúng nửa số trận |

Đây là danh sách câu hỏi thiết kế, không phải định nghĩa bắt buộc của các thể loại. Chọn điều phù hợp với game cụ thể rồi viết lại bằng ngôn ngữ của chính trò chơi.

### 3.2. Chơi đơn: khó với ai, ở giai đoạn nào?

Chơi đơn không có một đối thủ người thật cần chia xác suất thắng. Thường cần xem:

- Đường học cơ chế và mức thông tin người chơi đã nhận.
- Chi phí một lần thử lại.
- Tài nguyên có đủ để hiểu sai một lần rồi sửa không.
- Mức thách thức giữa phần bắt buộc và phần tùy chọn.
- Khác biệt giữa màn đầu và giai đoạn người chơi đã thành thạo.
- Ý nghĩa của các thiết lập tốc độ, trợ giúp, cỡ chữ hay điều khiển.

Người mới hoàn thành 70% số lượt không tự chứng minh phần còn lại là thách thức “đúng”. Có thể họ dừng vì mất focus, không đọc được gợi ý, hoặc tự chọn khám phá. Phải xem các loại kết quả và quan sát bổ sung.

Ngược lại, 100% hoàn thành không nhất thiết là lỗi. Với lời hứa xây dựng thư giãn, không yêu cầu tỷ lệ thất bại để tạo cảm giác giá trị. Dễ hay khó chỉ có ý nghĩa khi đối chiếu mục tiêu đã chọn.

### 3.3. Hợp tác: kết quả đội không thay thế trải nghiệm từng người

Hai người hoàn thành nhiều hơn một người có thể là điều mong muốn. Không nên tự động coi sức mạnh cộng thêm là mất cân bằng.

Câu hỏi khó hơn là: người thứ hai có quyết định hữu ích không? Có phải một người điều khiển toàn bộ tuyến việc còn người kia chỉ chờ? Vai trò ít điểm có tạo thông tin hoặc hỗ trợ thiết yếu mà bộ đếm chưa ghi nhận?

Ba kiểu đóng góp cần phân biệt:

1. **Sản lượng trực tiếp:** tưới cây, chuyển hạt, mở cổng ảo.
2. **Hỗ trợ:** tiếp nước, chỉ đường, duy trì thiết bị.
3. **Điều phối:** chia việc, quyết định ưu tiên, thông báo một thay đổi.

Bộ đếm chỉ ghi sản lượng trực tiếp có thể đánh giá thấp hai kiểu còn lại. Trong mã, `contributions` là các đơn vị hữu ích do mô hình tự định nghĩa để minh họa. Nó không đo được toàn bộ quyền chủ động, cảm giác được tham gia hay giá trị của giao tiếp.

Đừng “sửa” chênh lệch bằng cách ép mỗi người làm đúng 50% mọi thao tác. Một cặp có thể thích vai trò bất đối xứng. Mục tiêu nên là có lựa chọn, có tác dụng được nhìn nhận và không bị buộc vào khoảng chờ không mong muốn, chứ không phải đối xứng mọi bộ đếm.

### 3.4. Thi đua: công bằng cơ hội không có nghĩa kết quả bằng nhau

Trong vườn thi đua, hai phía thu hoạch hạt và nộp vào kho riêng. Các yếu tố cần tách:

- Kỹ năng và kinh nghiệm.
- Vị trí xuất phát.
- Luật chọn vai hoặc dụng cụ.
- Bố cục và seed.
- Thứ tự hành động.
- Độ trễ, thiết bị và cách nhập lệnh.
- Luật tính điểm, hòa và kết thúc.
- Ghép người có trình độ tương đương, nếu đó là lời hứa của chế độ.

Sửa cân bằng luật và sửa chất lượng ghép cặp là hai việc khác. Tài liệu TrueSkill mô tả một mô hình ước lượng kỹ năng có độ bất định và hỗ trợ kết quả đội/hòa. Điều đó nhắc ta rằng nhãn “cùng trình độ” không phải một sự thật hiển nhiên chỉ vì điểm hiển thị gần nhau; bài này không triển khai hay kiểm định TrueSkill. [Microsoft Research: TrueSkill](https://www.microsoft.com/en-us/research/publication/trueskilltm-a-bayesian-skill-rating-system/)

Một người giỏi hơn thắng nhiều không tự chứng minh dụng cụ của họ mạnh hơn. Một nhóm được ghép ngang trình độ có tỷ lệ thắng gần nhau cũng không tự chứng minh mọi lựa chọn dụng cụ hữu ích.

## 4. Viết mục tiêu thành một vector có thứ tự ưu tiên

### 4.1. Đừng ép mọi thứ vào một điểm tổng

Giả sử chấm điểm một bản dựng bằng:

`điểm tổng = 10 × hoàn thành + 3 × tốc độ - 2 × lỗi`

Một bản có nhiều lỗi hơn vẫn có thể thắng nếu hệ số hoàn thành đủ lớn. Điều này có thể che một điều đáng ra không được đánh đổi.

Trong bài, tách hai nhóm:

- **Mục tiêu:** khoảng kết quả đang muốn kiểm tra, chẳng hạn tỷ lệ hoàn thành và thời lượng.
- **Rào chắn:** điều kiện ngăn chấp nhận một phương án, chẳng hạn tỷ lệ lỗi kỹ thuật hoặc thiếu cơ hội đóng góp.

Áp dụng thứ tự:

1. Dữ liệu sai cấu trúc/bối cảnh: từ chối tính.
2. Rào chắn bị vượt: đánh dấu bị chặn.
3. Cửa sổ chưa có đủ kết quả: chưa kết luận.
4. Chưa đủ số quan sát đã khai báo: chưa đủ dữ liệu.
5. Có thước đo ngoài khoảng mục tiêu: cần điều tra.
6. Tất cả điều kiện số học đang khai báo đều đạt: chỉ nói đạt hợp đồng mô hình.

Không dùng bước 6 để nhảy đến “game đã cân bằng”.

### 4.2. Rào chắn sản phẩm và rào chắn của bài toán số học

Rào chắn có thể gồm bảo toàn dữ liệu, không khóa người chơi vì lỗi, có đường quay lại menu, giữ thiết lập hỗ trợ và khả năng hoàn thành của trạng thái hợp lệ.

Mã chỉ minh họa ba tỷ lệ: kỹ thuật, dừng tự nguyện và đóng góp hợp tác. Đây không phải toàn bộ rào chắn cần có khi phát hành. Nếu xảy ra một lỗi nghiêm trọng như mất dữ liệu, không nên đợi đủ mẫu hoặc để tỷ lệ nhỏ làm nó trở thành chấp nhận được. Hãy có đường xử lý lỗi riêng.

Tương tự, việc dừng tự nguyện không phải hành vi xấu của người tham gia. Chương trình dùng ngưỡng dừng như tín hiệu đợt đánh giá thiếu khả năng diễn giải, không phải chỉ thị gây áp lực để họ tiếp tục.

### 4.3. Lựa chọn hỗ trợ không phải phần thưởng cho việc chịu khó

Khi phân nhóm, ghi thiết lập người chơi chọn để hiểu bối cảnh. Không từ đó suy rằng họ có ít quyền tiếp cận nội dung hơn.

Hướng dẫn Xbox về độ khó đề nghị nhiều mức và điều chỉnh riêng từng cơ chế, nhãn mô tả tôn trọng người chơi và khả năng đổi lựa chọn mà không mất tiến trình. Vận dụng vào vườn ảo: có thể cho giảm tốc độ trong lúc vẫn giữ độ sâu lập kế hoạch. Việc đánh giá từng cấu hình vẫn cần kiểm tra với người dùng và bản dựng thật. [Xbox XAG 108: Difficulty options](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-108-difficulty-options)

Với bảng thành tích thi đua, khai báo rõ tập luật so sánh ngay từ đầu. “So sánh cùng bộ luật” không có nghĩa tùy tiện tắt cỡ chữ, đổi phím hay phương án điều khiển không thay đổi luật chấm điểm. Tách tính năng tiếp cận khỏi trợ giúp thay đổi thông tin hoặc hành vi gameplay, rồi xem phạm vi nào thực sự cần phân bảng.

## 5. Thước đo: mẫu số quyết định câu chuyện

### 5.1. Định nghĩa một lượt trước khi đọc kết quả

Ví dụ đợt thử quy định:

- Mỗi lượt có ID duy nhất.
- Lượt bắt đầu khi bản dựng xác nhận đã vào tình huống chơi và cho phép thao tác theo tiêu chí đăng ký trước.
- Danh sách lượt bắt đầu hợp lệ được giữ độc lập với danh sách kết quả.
- Mỗi lượt kết thúc tối đa một lần: hoàn thành, hết thời gian, dừng tự nguyện hoặc lỗi kỹ thuật.
- Nếu đến thời điểm chốt chưa có kết quả, lượt ở trạng thái chờ; không tự đổi thành thất bại hoặc xóa.
- Một người chơi lại nhiều lần tạo dữ liệu phụ thuộc nhau; không được coi mỗi lượt là một người độc lập khi suy luận về dân số.

Mã nhận `expectedIds` để biểu diễn danh sách bắt đầu đó. Nó không tự biết lượt nào đã thật sự bắt đầu, thời điểm ghi log có đúng không hay người tham gia có đủ điều kiện không. Adapter và quy trình thu thập phải bảo đảm phần ấy.

### 5.2. Tỷ lệ hoàn thành trong ví dụ

Với chơi đơn/hợp tác:

`tỷ lệ hoàn thành quan sát = số lượt complete / số lượt bắt đầu trong expectedIds`

Mẫu số có cả lượt hết giờ, dừng, kỹ thuật và chưa có kết quả. Bản báo cáo đồng thời giữ các loại ấy riêng. Khi còn lượt chưa có kết quả, số đang tính không được dùng như ước lượng cuối cùng: trạng thái báo cáo là `INCOMPLETE_WINDOW`, trừ khi rào chắn đã chặn trước.

Đây là định nghĩa cho bài học, không phải mẫu số đúng duy nhất cho mọi nghiên cứu. Một thử nghiệm có thể cần phân tích theo người được phân nhóm, lượt đủ điều kiện hoặc thời gian tiếp xúc khác. Điều quan trọng là khai báo trước và không thay đổi sau khi thấy kết quả.

### 5.3. Thời gian chỉ của lượt hoàn thành là đại lượng có điều kiện

Mã tính trung vị `durationSec` của các lượt hoàn thành. Nếu 14 lượt hoàn thành, trung vị lấy từ 14 giá trị ấy, không coi sáu lượt còn lại có thời gian bằng 0.

Tên chính xác phải là:

> Trung vị thời gian chơi chủ động **trong các lượt hoàn thành đã quan sát**.

Nó không phải thời gian mà một người mới bất kỳ cần để hoàn thành. Chẳng hạn, một phương án loại khỏi tập hoàn thành những người chậm có thể làm trung vị thấp hơn nhưng trải nghiệm chung tệ hơn. Đó là lý do phải xem tỷ lệ hoàn thành, lý do dừng và thời gian cùng nhau.

`durationSec` trong mã là tổng thời gian chơi chủ động do adapter cung cấp, đã loại khoảng tạm dừng theo một quy tắc thống nhất. Mã chỉ kiểm tra giá trị nằm trong miền số học 0–3600, không xác minh được log đồng hồ, pause hay độ trễ thiết bị. Không trộn thời gian active với thời gian thực trôi qua.

### 5.4. Cái bẫy “toàn bộ người chơi thắng 50%”

Nếu một trận hai phía có đúng một người thắng, tổng lượt thắng bằng số trận, tổng lượt tham gia bằng hai lần số trận. Tỷ lệ thắng gộp của mọi lượt tham gia luôn là 1/2. Bên trái có thể thắng mọi trận mà con số gộp vẫn là 50%.

Nếu chấm hòa nửa điểm cho mỗi phía, tổng điểm kết quả vẫn là 1 trên hai lượt tham gia mỗi trận. Trung bình điểm kết quả toàn bộ cũng bằng 0,5.

Vì vậy, câu “người chơi có tỷ lệ thắng trung bình 50%, game cân bằng” không có giá trị chẩn đoán trong cấu trúc ấy.

Trong bài, đo riêng **điểm kết quả của phía trái** trên các cặp đổi bên đầy đủ:

`q_trái = (thắng_trái + 0,5 × hòa) / số trận đủ điều kiện`

Vẫn chưa đủ để chứng minh công bằng. Cùng một người có thể thắng cả hai lượt sau khi đổi bên; tỷ lệ phía trái bằng 0,5 chỉ cho thấy thước đo vị trí không phát hiện chênh lệch trong mẫu này.

### 5.5. Đóng góp hợp tác: một dấu hiệu, không phải định nghĩa con người

Với hai người, một lượt không có lỗi kỹ thuật:

`share_nhỏ = min(c1,c2) / (c1+c2)`

Nếu cả hai bằng 0, quy ước `share_nhỏ = 0`, không xóa lượt để làm đẹp kết quả.

Mã coi lượt đạt dấu hiệu tham gia nếu `share_nhỏ ≥ 0,25`. Sau đó:

`participationRate = số lượt đạt dấu hiệu / số lượt không lỗi kỹ thuật`

Lượt hết giờ và dừng vẫn nằm trong mẫu số này. Các con số 0,25 và 0,80 dùng ở ví dụ được nhóm thiết kế tưởng tượng chọn trước; chúng không phải ngưỡng đạo đức, chuẩn hợp tác hay định nghĩa của sự công bằng.

Nếu nhiệm vụ có giá trị khác nhau, trước hết phải chứng minh cách chuyển thành đơn vị hữu ích không bóp méo vai trò. Nếu chưa có bằng chứng, báo rõ hạn chế, dùng quan sát/phỏng vấn bổ sung và đừng biến bộ đếm thành xếp hạng đóng góp cá nhân.

## 6. Ví dụ hoàn chỉnh: cùng khu vườn, ba hợp đồng

**Sản phẩm bàn giao:** Một chương trình JavaScript hoàn chỉnh ở mục 8, kèm ba hợp đồng và ba bộ dữ liệu đầu vào được đặc tả dưới đây. Khi chạy nguyên trạng, chương trình xuất ba báo cáo JSON chứa số bắt đầu/nhận được/chờ, thước đo, cảnh báo và trạng thái; bảng mục 8.2 là đầu ra nghiệm thu, không phải dữ liệu cần tự điền. Sáu quyết định thiết kế ở mục 6.4 giải thích cách bảo vệ phép so sánh. Nhánh thiếu kết quả phải trả `INCOMPLETE_WINDOW`; nhánh rào chắn bị vượt phải trả `BLOCKED_GUARDRAIL`; dữ liệu sai hình dạng hoặc trộn bối cảnh phải bị từ chối thay vì được ép cho vừa mục tiêu.

### 6.1. Bối cảnh và đầu vào

“Khu Vườn Nhỏ” có ba thao tác: trồng hạt, tưới cây, đưa giỏ đến kho. Không có mua bán bằng tiền thật, cơ chế may rủi ăn tiền hoặc gây áp lực quay lại.

Ba chế độ cùng dùng thế giới đồ họa, nhưng không chia chung hợp đồng:

| Chế độ | Lời hứa của bản thử | Đơn vị quan sát |
|---|---|---|
| Chơi đơn giới thiệu | Hiểu chuỗi việc, có thử thách vừa đủ để phải chọn tuyến | Một lượt bắt đầu |
| Hợp tác hai người | Đội hoàn thành và cả hai có cơ hội làm việc có tác dụng | Một lượt của đội hai người |
| Thi đua hai phía | Thi đua ngắn theo cùng luật; kiểm tra thiên lệch vị trí | Hai lượt đổi bên cùng cặp/seed |

Cấu hình dùng `build = garden-b1`, `rules = garden-r1`, `preset = standard`, `device = keyboard`. Hai chế độ đầu dùng nhãn nhóm `newcomer`. Thi đua dùng `matched-pairs` để biểu diễn điều kiện ghép mẫu dự định.

**Nhãn matched-pairs không được mã xác minh.** Hai chuỗi ID không chứa ước lượng kỹ năng, cũng không chứng minh người thật ngang trình độ. Fixture sau chỉ tạo sẵn kết quả, không mô phỏng học tập, phối hợp hay kỹ năng.

### 6.2. Hợp đồng số học được đặt riêng

Các khoảng sau được đặt cho bài tập, không được rút ra từ tài liệu tham khảo:

| Thành phần | Chơi đơn | Hợp tác | Thi đua |
|---|---:|---:|---:|
| Số lượt bắt đầu tối thiểu | 20 | 20 đội | 20 trận |
| Số quan sát thời gian tối thiểu | 8 complete | 8 complete | 20 trận thuộc cặp đổi bên có kết quả đầy đủ |
| Khoảng outcomeRate | 0,60–0,85 complete/bắt đầu | 0,70–0,90 complete/bắt đầu | 0,45–0,55 điểm kết quả phía trái |
| Khoảng trung vị thời gian | 150–240 giây | 150–240 giây | 180–300 giây |
| Tỷ lệ lỗi kỹ thuật tối đa | 0,05 | 0,05 | 0,05 |
| Tỷ lệ dừng tối đa | 0,10 | 0,10 | 0,10 |
| Dấu hiệu tham gia tối thiểu | Không dùng | 0,80 lượt có share nhỏ ≥ 0,25 | Không dùng |

Các biên được tính bao gồm: bằng 0,05 kỹ thuật chưa vượt rào chắn; bằng 0,80 tham gia vẫn đạt. Khoảng mục tiêu có cả hai đầu mút.

Số lượng 20 và 8 chỉ giúp bài có quy tắc tối thiểu xác định. Nó không được tính từ mức sai số, sức mạnh kiểm định hoặc một nghiên cứu người chơi. Không thể lấy “đủ 20” làm bảo đảm thống kê khi áp dụng thật.

### 6.3. Dữ liệu tổng hợp của fixture

**Chơi đơn:** 20 lượt đã bắt đầu. Lượt 0–13 hoàn thành ở `160 + 5i` giây. Lượt 14–17 hết giờ ở 300 giây. Lượt 18 dừng ở 90 giây. Lượt 19 lỗi kỹ thuật ở 10 giây.

Kết quả:

- Hoàn thành `14/20 = 0,70`.
- Trung vị của 14 thời gian hoàn thành là `(190 + 195)/2 = 192,5` giây.
- Kỹ thuật `1/20 = 0,05`; dừng `1/20 = 0,05`.

**Hợp tác:** 20 lượt đội. Lượt 0–15 hoàn thành ở `170 + 4i` giây, bốn lượt còn lại hết giờ ở 300 giây. Trong 18 lượt đầu, đóng góp là `[6,4]`, hai lượt cuối `[10,0]`.

Kết quả:

- Hoàn thành `16/20 = 0,80`.
- Trung vị thời gian complete `(198 + 202)/2 = 200` giây.
- Dấu hiệu tham gia `18/20 = 0,90`.
- Không có lỗi kỹ thuật hoặc dừng trong fixture này.

**Thi đua:** 12 cặp đổi bên, tổng 24 trận. Trong cặp `i`, thời gian là `200 + 2i` và `202 + 2i`. Hai lượt có cùng seed, hai ID `ivy` và `moss` đổi phía. Fixture tạo kết quả đảo thắng trái/phải giữa hai lượt, hoặc hòa cả hai.

Kết quả:

- Mỗi cặp cho phía trái tổng 1 điểm kết quả trên hai trận, nên `q_trái = 12/24 = 0,50`.
- Trung vị thời gian của 24 trận là `212` giây.
- Cả 12 cặp đầy đủ.

Không cộng 20 lượt đơn, 20 lượt đội và 24 trận thành “64 người chơi”. Đơn vị khác nhau và tất cả đều là dữ liệu tự tạo.

### 6.4. Vì sao chọn kiến trúc này?

**Một hợp đồng cho một lát dữ liệu.** `mode/build/rules/cohort/preset/device` phải khớp mọi bản ghi. Nhờ đó không vô tình trộn thiết lập có trợ giúp với cấu hình chuẩn, hoặc so bản trước với bản sau như một tập đồng nhất.

**Danh sách bắt đầu độc lập.** Nếu bỏ một kết quả, `expectedIds` vẫn giữ lượt ấy. Chương trình phát hiện cửa sổ chưa đóng, thay vì tự làm tỷ lệ đẹp hơn.

**Mỗi ID có một kết quả.** Bản ghi trùng bị từ chối. Bộ phân tích không đoán đó là gửi lại giống nhau hay một kết quả mới.

**Đổi bên có kiểm tra dữ liệu cặp.** Cùng `pair` phải có đúng hai lượt, cùng seed và đảo hai ID. Thiếu một lượt hoặc một lượt dừng/kỹ thuật không được ghép với một lượt thắng khác để tính thiên lệch phía trái.

**Rào chắn trước mục tiêu.** Đội đạt 80% hoàn thành nhưng người thứ hai luôn có đóng góp bằng 0 sẽ bị chặn bởi rào chắn đang khai báo.

**Tên kết quả giữ giới hạn.** `MODEL_TARGETS_MET` có nghĩa các phép tính và điều kiện trong mô hình đạt; không phải chứng nhận game dễ hiểu, công bằng hay hấp dẫn.

## 7. Từ hợp đồng đến một đợt thử có thể diễn giải

Sơ đồ sau là quy trình suy nghĩ, không phải dịch vụ tự động thay thông số trên tài khoản người chơi:

```mermaid
flowchart TD
    A["Lời hứa trải nghiệm của chế độ"] --> B["Xác định nhóm và điều kiện"]
    B --> C["Chốt mục tiêu và rào chắn"]
    C --> D["Định nghĩa lượt, mẫu số, đồng hồ"]
    D --> E["Khóa phiên bản luật và dữ liệu"]
    E --> F["Kiểm tra dữ liệu tổng hợp"]
    F --> G{"Cấu trúc và phép tính đúng?"}
    G -->|"Không"| D
    G -->|"Có"| H["Thử trong bản game với sự đồng ý"]
    H --> I["Tách lỗi, dừng, thiếu và kết quả"]
    I --> J{"Đủ bằng chứng cho quyết định?"}
    J -->|"Chưa"| K["Báo hạn chế và thiết kế lại phép thử"]
    K --> B
    J -->|"Có"| L["Đổi một giả thuyết và thử lại"]
    L --> C
```

### 7.1. Giữ các yếu tố cần so sánh tương thích

Khi thử một trạm nước mới, đừng đồng thời đổi sức chứa, tốc độ, gợi ý, phần thưởng và cách chọn mẫu rồi quy toàn bộ thay đổi cho trạm nước.

Với người tham gia thật, kinh nghiệm, thiết bị, độ quen bản đồ, cách chia đội và thứ tự thử có thể ảnh hưởng kết quả. Có thể lập kế hoạch so sánh trong các nhóm đồng nhất về một yếu tố quan trọng, rồi ngẫu nhiên hóa phù hợp trong nhóm. NIST mô tả thiết kế khối để xử lý các nguồn biến thiên như vậy; đây là nguyên tắc thiết kế thí nghiệm, không phải bằng chứng mẫu tổng hợp trong bài có quan hệ nhân quả. [NIST: Randomized block designs](https://www.itl.nist.gov/div898/handbook/pri/section3/pri332.htm)

Nếu một người chơi cả A rồi B, B có thể hưởng lợi từ việc họ đã học. Đổi thứ tự hoặc dùng nhóm phù hợp tùy câu hỏi; dù làm gì cũng lưu thứ tự và không gọi mọi lượt là độc lập. Không dùng một seed lặp lại quá quen để đại diện mọi bố cục.

### 7.2. Không quan sát mà gây thêm rào cản

Giải thích mục đích, xin sự đồng ý với dữ liệu cần thiết và cho phép dừng. Hỏi về trải nghiệm cụ thể sau một tình huống, thay vì chỉ hỏi “có cân bằng không?”. Ví dụ:

- “Ở đây bạn muốn làm gì tiếp?”
- “Bạn biết điều gì khiến đội chưa hoàn thành?”
- “Bạn có thấy mình có một quyết định hữu ích không?”
- “Bạn nghĩ phía xuất phát ảnh hưởng kết quả ở chỗ nào?”

Câu trả lời giúp tìm giả thuyết, không phải số đo khách quan thay thế mọi log. Không thu thông tin nhạy cảm không cần thiết chỉ để điền một nhãn nhóm.

Hướng dẫn playtest của Unity nhấn mạnh bản có thể chơi được, quan sát người không làm ra game, chuyển phát hiện thành thay đổi cụ thể và thử lại. Trong bài ta chỉ thực thi phần mô hình số, chưa tổ chức các phiên ấy. [Unity: How to playtest your first video game](https://unity.com/blog/how-to-playtest-your-first-video-game)

## 8. Ví dụ tự chứa: bộ kiểm tra ba hợp đồng

### 8.1. Cách chạy và phạm vi

Lưu nguyên khối JavaScript sau thành `balance-goals.cjs` trên máy học tập rồi chạy `node balance-goals.cjs`. Không cần tệp dữ liệu ngoài.

Mã có bốn lớp:

1. Kiểm tra hình dạng, miền số và bối cảnh.
2. Gom các kết quả theo định nghĩa của chế độ.
3. Áp thứ tự rào chắn/cửa sổ/đủ mẫu/mục tiêu.
4. Tạo fixture và chạy kiểm tra hồi quy.

`shape` cố ý từ chối cả field lạ. Đây là hợp đồng dữ liệu học tập, không phải trình phân tích an toàn cho đầu vào tùy ý có getter/proxy hoặc một biên bảo mật. Nếu nhận dữ liệu bên ngoài, cần lớp giải mã/giới hạn tài nguyên đúng cho môi trường trước khi gọi.

```javascript
"use strict";
const assert = require("node:assert/strict");

const MODES = new Set(["solo", "coop", "competitive"]);
const COMMON = ["mode", "build", "rules", "cohort", "preset", "device"];
const OUTCOMES = {
  solo: new Set(["complete", "timeout", "stopped", "technical"]),
  coop: new Set(["complete", "timeout", "stopped", "technical"]),
  competitive: new Set(["leftWin", "rightWin", "draw", "stopped", "technical"])
};
function fail(message) { throw new Error(message); }
function text(x, label) {
  if (typeof x !== "string" || !/^[a-zA-Z0-9._:-]{1,80}$/.test(x))
    fail("invalid " + label);
  return x;
}
function finite(x, lo, hi, label) {
  if (typeof x !== "number" || !Number.isFinite(x) || x < lo || x > hi)
    fail("invalid " + label);
  return x;
}
function integer(x, lo, hi, label) {
  finite(x, lo, hi, label);
  if (!Number.isSafeInteger(x)) fail("invalid integer " + label);
  return x;
}
function shape(x, keys, label) {
  if (x === null || typeof x !== "object" || Array.isArray(x))
    fail("invalid object " + label);
  const got = Object.keys(x).sort();
  const want = [...keys].sort();
  if (got.length !== want.length || got.some((k, i) => k !== want[i]))
    fail("invalid fields " + label);
}
function median(xs) {
  if (!xs.length) return null;
  const a = [...xs].sort((x, y) => x - y);
  const i = Math.floor(a.length / 2);
  return a.length % 2 ? a[i] : (a[i - 1] + a[i]) / 2;
}
function rate(a, b) { return b === 0 ? null : a / b; }
function inBand(x, band) { return x !== null && x >= band[0] && x <= band[1]; }
function validateBand(a, lo, hi, label) {
  if (!Array.isArray(a) || a.length !== 2) fail("invalid band " + label);
  finite(a[0], lo, hi, label); finite(a[1], lo, hi, label);
  if (a[0] > a[1]) fail("reversed band " + label);
}
function validateContract(c) {
  shape(c, ["id", ...COMMON, "minRuns", "minMeasured", "target", "guard"], "contract");
  text(c.id, "contract.id");
  if (!MODES.has(c.mode)) fail("invalid mode");
  for (const k of COMMON) text(c[k], "contract." + k);
  integer(c.minRuns, 1, 10000, "minRuns");
  integer(c.minMeasured, 1, c.minRuns, "minMeasured");
  shape(c.target, ["outcomeRate", "durationSec"], "target");
  validateBand(c.target.outcomeRate, 0, 1, "outcomeRate");
  validateBand(c.target.durationSec, 0, 3600, "durationSec");
  shape(c.guard, ["maxTechnical", "maxStopped", "minParticipation"], "guard");
  finite(c.guard.maxTechnical, 0, 1, "maxTechnical");
  finite(c.guard.maxStopped, 0, 1, "maxStopped");
  if (c.mode === "coop") finite(c.guard.minParticipation, 0, 1, "minParticipation");
  else if (c.guard.minParticipation !== null) fail("participation only for coop");
}
function assess(contract, expectedIds, records) {
  validateContract(contract);
  if (!Array.isArray(expectedIds) || !Array.isArray(records) ||
      expectedIds.length > 10000 || records.length > 10000) fail("invalid batch size");
  const expected = new Set();
  for (const id of expectedIds) {
    text(id, "expected id");
    if (expected.has(id)) fail("duplicate expected id");
    expected.add(id);
  }
  const seen = new Set(), pairs = new Map(), times = [];
  let complete = 0, technical = 0, stopped = 0;
  let teamEvaluable = 0, teamParticipated = 0;
  let seatPoints = 0, measuredMatches = 0, incompletePairs = 0;
  for (const r of records) {
    shape(r, ["id", ...COMMON, "outcome", "durationSec", "contributions", "mirror"], "record");
    text(r.id, "record.id");
    if (!expected.has(r.id)) fail("record outside enrollment");
    if (seen.has(r.id)) fail("duplicate record");
    seen.add(r.id);
    for (const k of COMMON) if (r[k] !== contract[k]) fail("context mismatch " + k);
    if (!OUTCOMES[r.mode].has(r.outcome)) fail("invalid outcome");
    finite(r.durationSec, 0, 3600, "durationSec");
    if (r.outcome === "technical") technical++;
    if (r.outcome === "stopped") stopped++;
    if (r.mode === "coop") {
      if (!Array.isArray(r.contributions) || r.contributions.length !== 2)
        fail("two contribution counts required");
      r.contributions.forEach(x => integer(x, 0, 1000000, "contribution"));
      if (r.outcome !== "technical") {
        teamEvaluable++;
        const sum = r.contributions[0] + r.contributions[1];
        const share = sum === 0 ? 0 : Math.min(...r.contributions) / sum;
        if (share >= 0.25) teamParticipated++;
      }
    } else if (r.contributions !== null) fail("contributions only for coop");
    if (r.mode === "competitive") {
      shape(r.mirror, ["pair", "seed", "left", "right"], "mirror");
      for (const k of ["pair", "left", "right"]) text(r.mirror[k], "mirror." + k);
      integer(r.mirror.seed, 0, 4294967295, "seed");
      if (r.mirror.left === r.mirror.right) fail("same competitor");
      const p = pairs.get(r.mirror.pair) || [];
      p.push(r); pairs.set(r.mirror.pair, p);
      if (p.length > 2) fail("more than two mirror legs");
    } else {
      if (r.mirror !== null) fail("mirror only for competition");
      if (r.outcome === "complete") { complete++; times.push(r.durationSec); }
    }
  }
  const decided = r => ["leftWin", "rightWin", "draw"].includes(r.outcome);
  for (const p of pairs.values()) {
    if (p.length !== 2) { incompletePairs++; continue; }
    const [a, b] = p;
    if (a.mirror.seed !== b.mirror.seed ||
        a.mirror.left !== b.mirror.right || a.mirror.right !== b.mirror.left)
      fail("mirror mismatch");
    if (!p.every(decided)) { incompletePairs++; continue; }
    for (const r of p) {
      measuredMatches++;
      seatPoints += r.outcome === "leftWin" ? 1 : r.outcome === "draw" ? 0.5 : 0;
      times.push(r.durationSec);
    }
  }
  const n = expected.size, pending = n - seen.size;
  const measured = contract.mode === "competitive" ? measuredMatches : complete;
  const outcomeRate = contract.mode === "competitive"
    ? rate(seatPoints, measuredMatches) : rate(complete, n);
  const durationMedianSec = median(times);
  const participationRate = contract.mode === "coop"
    ? rate(teamParticipated, teamEvaluable) : null;
  const technicalRate = rate(technical, n), stoppedRate = rate(stopped, n);
  const breaches = [];
  if (technicalRate !== null && technicalRate > contract.guard.maxTechnical)
    breaches.push("technical");
  if (stoppedRate !== null && stoppedRate > contract.guard.maxStopped)
    breaches.push("stopped");
  if (contract.mode === "coop" && teamEvaluable > 0 &&
      participationRate < contract.guard.minParticipation)
    breaches.push("participation");
  const enough = n >= contract.minRuns && measured >= contract.minMeasured;
  const outside = [];
  if (!inBand(outcomeRate, contract.target.outcomeRate)) outside.push("outcomeRate");
  if (!inBand(durationMedianSec, contract.target.durationSec)) outside.push("durationMedianSec");
  let status;
  if (breaches.length) status = "BLOCKED_GUARDRAIL";
  else if (pending > 0 || incompletePairs > 0) status = "INCOMPLETE_WINDOW";
  else if (!enough) status = "INSUFFICIENT_DATA";
  else if (outside.length) status = "OUTSIDE_TARGET";
  else status = "MODEL_TARGETS_MET";
  return {
    contract: contract.id, mode: contract.mode, expected: n, received: seen.size,
    pending, measured, outcomeRate, durationMedianSec,
    technicalRate, stoppedRate, teamEvaluable, participationRate,
    incompletePairs, breaches, outside, status
  };
}
function makeContract(mode) {
  return {
    id: "garden-contract-1-" + mode, mode, build: "garden-b1",
    rules: "garden-r1", cohort: mode === "competitive" ? "matched-pairs" : "newcomer",
    preset: "standard", device: "keyboard",
    minRuns: 20, minMeasured: mode === "competitive" ? 20 : 8,
    target: {
      outcomeRate: mode === "solo" ? [0.60, 0.85] :
        mode === "coop" ? [0.70, 0.90] : [0.45, 0.55],
      durationSec: mode === "competitive" ? [180, 300] : [150, 240]
    },
    guard: {maxTechnical: 0.05, maxStopped: 0.10,
      minParticipation: mode === "coop" ? 0.80 : null}
  };
}
function record(c, id, outcome, durationSec, contributions = null, mirror = null) {
  return Object.assign({id, outcome, durationSec, contributions, mirror},
    Object.fromEntries(COMMON.map(k => [k, c[k]])));
}
function fixture(mode) {
  const c = makeContract(mode), rows = [];
  if (mode === "solo") {
    for (let i = 0; i < 20; i++) rows.push(record(c, "solo-" + i,
      i < 14 ? "complete" : i < 18 ? "timeout" : i === 18 ? "stopped" : "technical",
      i < 14 ? 160 + i * 5 : i < 18 ? 300 : i === 18 ? 90 : 10));
  } else if (mode === "coop") {
    for (let i = 0; i < 20; i++) rows.push(record(c, "coop-" + i,
      i < 16 ? "complete" : "timeout", i < 16 ? 170 + i * 4 : 300,
      i < 18 ? [6, 4] : [10, 0]));
  } else {
    for (let i = 0; i < 12; i++) {
      const first = i % 3 === 0 ? "draw" : i % 2 === 0 ? "leftWin" : "rightWin";
      const second = first === "leftWin" ? "rightWin" : first === "rightWin" ? "leftWin" : "draw";
      const common = {pair: "pair-" + i, seed: i};
      rows.push(record(c, "match-" + i + "-a", first, 200 + i * 2, null,
        {...common, left: "ivy", right: "moss"}));
      rows.push(record(c, "match-" + i + "-b", second, 202 + i * 2, null,
        {...common, left: "moss", right: "ivy"}));
    }
  }
  return {c, rows, ids: rows.map(r => r.id)};
}
const clone = x => structuredClone(x);
const run = f => assess(f.c, f.ids, f.rows);
let checks = 0;
function ok(x) { assert.ok(x); checks++; }
function eq(a, b) { assert.deepEqual(a, b); checks++; }
function near(a, b) { ok(Math.abs(a - b) < 1e-12); }
function throws(f) { assert.throws(f); checks++; }

const solo = fixture("solo"), coop = fixture("coop"), comp = fixture("competitive");
const s = run(solo), c = run(coop), v = run(comp);
eq(s.status, "MODEL_TARGETS_MET"); near(s.outcomeRate, 0.7);
eq(s.durationMedianSec, 192.5); near(s.technicalRate, 0.05);
near(s.stoppedRate, 0.05); eq(s.pending, 0); eq(s.measured, 14);
eq(c.status, "MODEL_TARGETS_MET"); near(c.outcomeRate, 0.8);
eq(c.durationMedianSec, 200); near(c.participationRate, 0.9);
eq(c.teamEvaluable, 20);
eq(v.status, "MODEL_TARGETS_MET"); near(v.outcomeRate, 0.5);
eq(v.durationMedianSec, 212); eq(v.measured, 24); eq(v.incompletePairs, 0);

const tooEasy = clone(solo);
tooEasy.rows.forEach(r => { r.outcome = "complete"; r.durationSec = 100; });
eq(run(tooEasy).status, "OUTSIDE_TARGET");
eq(run(tooEasy).outside, ["outcomeRate", "durationMedianSec"]);

const idle = clone(coop);
idle.rows.forEach(r => r.contributions = [10, 0]);
eq(run(idle).status, "BLOCKED_GUARDRAIL");
eq(run(idle).breaches, ["participation"]);
near(run(idle).outcomeRate, 0.8);

const leftFavored = clone(comp);
leftFavored.rows.forEach(r => r.outcome = "leftWin");
eq(run(leftFavored).status, "OUTSIDE_TARGET"); near(run(leftFavored).outcomeRate, 1);

const incomplete = clone(solo); incomplete.rows.pop();
eq(run(incomplete).status, "INCOMPLETE_WINDOW"); eq(run(incomplete).pending, 1);
near(run(incomplete).outcomeRate, 0.7);
const oneLeg = clone(comp); oneLeg.rows.pop();
eq(run(oneLeg).status, "INCOMPLETE_WINDOW");
eq(run(oneLeg).incompletePairs, 1); eq(run(oneLeg).measured, 22);
const small = clone(solo); small.rows = small.rows.slice(0, 5); small.ids = small.ids.slice(0, 5);
eq(run(small).status, "INSUFFICIENT_DATA");
const empty = {c: makeContract("solo"), ids: [], rows: []};
eq(run(empty).status, "INSUFFICIENT_DATA"); eq(run(empty).outcomeRate, null);
eq(run(empty).durationMedianSec, null);

const errors = clone(solo); errors.rows[17].outcome = "technical";
eq(run(errors).status, "BLOCKED_GUARDRAIL"); near(run(errors).technicalRate, 0.1);
const zeroTeam = clone(coop); zeroTeam.rows[0].contributions = [0, 0];
near(run(zeroTeam).participationRate, 0.85);
const quarterTeam = clone(coop); quarterTeam.rows[0].contributions = [3, 1];
near(run(quarterTeam).participationRate, 0.9);

for (const k of COMMON) {
  const bad = clone(solo); bad.rows[0][k] = "other";
  throws(() => run(bad));
}
for (const badValue of [NaN, Infinity, -1, "180", null, 3601]) {
  const bad = clone(solo); bad.rows[0].durationSec = badValue; throws(() => run(bad));
}
const duplicate = clone(solo); duplicate.rows.push(clone(duplicate.rows[0])); throws(() => run(duplicate));
const duplicateId = clone(solo); duplicateId.ids.push(duplicateId.ids[0]); throws(() => run(duplicateId));
const extra = clone(solo); extra.rows[0].debug = true; throws(() => run(extra));
const outsideEnrollment = clone(solo); outsideEnrollment.rows[0].id = "unknown"; throws(() => run(outsideEnrollment));
const wrongOutcome = clone(solo); wrongOutcome.rows[0].outcome = "leftWin"; throws(() => run(wrongOutcome));
const badMirror = clone(comp); badMirror.rows[1].mirror.seed = 999; throws(() => run(badMirror));
const noSwap = clone(comp); noSwap.rows[1].mirror.left = "ivy"; noSwap.rows[1].mirror.right = "moss";
throws(() => run(noSwap));
const thirdLeg = clone(comp);
thirdLeg.rows.push({...clone(thirdLeg.rows[0]), id: "third"});
thirdLeg.ids.push("third"); throws(() => run(thirdLeg));
const badContribution = clone(coop); badContribution.rows[0].contributions = [2.5, 4];
throws(() => run(badContribution));
const badContract = clone(solo); badContract.c.target.outcomeRate = [0.9, 0.8];
throws(() => run(badContract));
const ivyAlwaysWins = clone(comp);
ivyAlwaysWins.rows.forEach(r => {
  r.outcome = r.mirror.left === "ivy" ? "leftWin" : "rightWin";
});
near(run(ivyAlwaysWins).outcomeRate, 0.5);
eq(run(ivyAlwaysWins).status, "MODEL_TARGETS_MET");
const before = JSON.stringify(coop); run(coop); eq(JSON.stringify(coop), before);
const medInput = [9, 1, 5, 3]; eq(median(medInput), 4); eq(medInput, [9, 1, 5, 3]);

// A finite enumerated arithmetic regression, not simulated human behavior.
for (let n = 20; n <= 60; n++) {
  let previous = -1;
  for (let wins = 0; wins <= n; wins++) {
    const cfg = makeContract("solo");
    const rows = Array.from({length: n}, (_, i) =>
      record(cfg, "r-" + i, i < wins ? "complete" : "timeout", 180));
    const report = assess(cfg, rows.map(r => r.id), rows);
    near(report.outcomeRate, wins / n); ok(report.outcomeRate >= previous);
    ok(report.outcomeRate >= 0 && report.outcomeRate <= 1);
    eq(report.measured, wins);
    eq(report.durationMedianSec, wins === 0 ? null : 180);
    previous = report.outcomeRate;
  }
}
console.log(JSON.stringify({solo: s, coop: c, competitive: v}, null, 2));
console.log("checks=" + checks);

```

### 8.2. Đầu ra quan trọng để đối chiếu

Chương trình in JSON đầy đủ cho ba chế độ. Các trường chính phải tương ứng:

| Báo cáo | expected | received | measured | outcomeRate | Trung vị giây | participationRate | status |
|---|---:|---:|---:|---:|---:|---:|---|
| solo | 20 | 20 | 14 | 0,70 | 192,5 | null | MODEL_TARGETS_MET |
| coop | 20 | 20 | 16 | 0,80 | 200 | 0,90 | MODEL_TARGETS_MET |
| competitive | 24 | 24 | 24 | 0,50 | 212 | null | MODEL_TARGETS_MET |

Dòng cuối của mã nguyên trạng:

```text
checks=8470
```

Số kiểm tra gồm các assertion của fixture, dữ liệu sai/bị thiếu, biên và vòng liệt kê số học. Nó không phải số lượt người chơi được mô phỏng. Vòng cuối chỉ duyệt các cặp `(n,wins)` để xác minh phép chia, tính đơn điệu và trung vị; không mô hình hóa chiến lược của con người.

### 8.3. Ý nghĩa của từng trạng thái

| Trạng thái | Điều mã đã biết | Không được suy ra |
|---|---|---|
| Ném lỗi dữ liệu | Hình dạng, ID hoặc ngữ cảnh không phù hợp | Cấu hình game quá khó |
| BLOCKED_GUARDRAIL | Có tỷ lệ đang vượt giới hạn khai báo | Phải ép người dừng quay lại |
| INCOMPLETE_WINDOW | Thiếu kết quả hoặc cặp đổi bên chưa dùng được | Cứ tính những lượt đẹp còn lại là đủ |
| INSUFFICIENT_DATA | Chưa đạt các số quan sát tối thiểu của hợp đồng | Có thể tự đổi ngưỡng cho vừa |
| OUTSIDE_TARGET | Có giá trị ngoài khoảng đã chốt | Đã biết nguyên nhân hoặc biết nên tăng/giảm thông số nào |
| MODEL_TARGETS_MET | Các điều kiện số học đã khai báo đều qua | Bản game đã cân bằng, công bằng, dễ tiếp cận hoặc sẵn sàng phát hành |

Thứ tự quan trọng. Nếu vừa thiếu kết quả vừa có tỷ lệ lỗi vượt rào chắn, mã báo bị chặn; trường `pending` vẫn hiện phần thiếu. Không nên dùng một chuỗi trạng thái duy nhất làm mất các trường chẩn đoán đi kèm.

### 8.4. Những phép thử giới hạn có chủ ý

- `tooEasy` cho tất cả complete trong 100 giây: ngoài mục tiêu của màn giới thiệu **này**, không chứng minh mọi game 100% complete là sai.
- `idle` giữ đội complete 80% nhưng đóng góp luôn `[10,0]`: bị chặn dù mục tiêu đội đạt.
- `leftFavored` cho phía trái thắng hết: phát hiện bởi điểm phía trái, không bởi tỷ lệ thắng gộp mọi người.
- `ivyAlwaysWins` cho một ID thắng cả hai lượt: điểm phía trái vẫn 0,5 và hợp đồng hiện tại vẫn qua. Đây là kiểm tra ghi nhận **giới hạn của phép đo**, không phải tiêu chí được mong muốn trong game.
- `incomplete` thiếu một kết quả nhưng vẫn giữ ID bắt đầu: không cho chấp nhận cửa sổ.
- `oneLeg` thiếu một lượt đổi bên: chỉ các cặp có đủ hai kết quả được đo; trạng thái vẫn chưa đầy đủ.
- `zeroTeam` giữ lượt `[0,0]` trong mẫu số, không lặng lẽ loại bỏ.
- Dữ liệu `NaN`, vô cực, thời gian chuỗi, field lạ, ID trùng, context trộn và seed đổi bên khác nhau đều bị từ chối.

Có thể thêm kiểm tra thuộc tính cho quy tắc mới, nhưng nhiều assertion không tự mở rộng mô hình. Chạy một triệu phép chia vẫn không trả lời người chơi có hiểu vì sao họ thua.

## 9. Đọc kết quả mà không đánh mất thiết kế

### 9.1. Vì sao hoàn thành quá nhanh có thể là vấn đề hoặc không?

Trong hợp đồng giới thiệu, muốn có thời gian để nhìn cây, chọn tuyến và thử một ý định. 100% complete trong 100 giây nằm ngoài cả hai khoảng. Phát hiện hợp lý đầu tiên là điều tra:

- Người chơi thật hiểu nhanh hơn dự định?
- Tập người tham gia không phải người mới?
- Clock chỉ bắt đầu sau khi họ đã làm một phần việc?
- Mục tiêu gameplay bị hoàn thành tự động?
- Khoảng 150–240 giây ban đầu không phù hợp?

Không kết luận ngay phải làm họ chậm bằng thêm việc lặp. Nếu người chơi đạt trải nghiệm tốt hơn dự tính, có thể thay đổi mục tiêu trong một **phiên bản hợp đồng mới** với lý do rõ ràng, rồi kiểm tra lại. Đừng sửa ngưỡng của đợt cũ và xóa dấu vết.

### 9.2. Hợp tác: sửa cơ hội trước khi sửa điểm

Nếu rào chắn đóng góp không đạt, các hướng điều tra khác nhau sẽ dẫn tới sửa khác nhau:

| Phát hiện cần xác minh | Hướng thử nhỏ | Rủi ro cần theo dõi |
|---|---|---|
| Một người không hiểu nhiệm vụ phụ | Làm rõ tín hiệu mục tiêu và phản hồi hoàn tất | Thêm quá nhiều HUD |
| Hai người tranh cùng một dụng cụ | Cho lựa chọn việc song song có giá trị | Mất lý do phối hợp |
| Vai hỗ trợ ít được đếm | Sửa định nghĩa/log, giữ sự khác biệt vai trò | Gán trọng số tùy tiện để làm đẹp |
| Người giỏi có thể làm mọi thứ nhanh hơn | Đổi cấu trúc phụ thuộc/khả năng chia việc | Ép hai người chờ nhau máy móc |
| Một người tự chọn vai quan sát | Hỏi họ có quyền chọn/đổi vai và thấy hữu ích không | Suy ý thích từ một bộ đếm |
| Có khoảng chờ do độ trễ hoặc focus | Sửa vấn đề kỹ thuật trước | Dùng thông số để che lỗi |

Một đội không phải hai nhân vật phải dùng cùng animation và nhận cùng lượng điểm. Cân bằng hợp tác có thể giữ vai bất đối xứng nhưng cần hiểu chúng đem lại điều gì.

### 9.3. Thi đua: đổi bên chưa loại hết yếu tố nhiễu

Cặp đổi bên giúp kiểm tra vị trí trong điều kiện hẹp. Nó không tự loại:

- Kỹ năng khác nhau.
- Học bản đồ sau lượt đầu.
- Thay đổi thiết bị hoặc trạng thái mệt.
- Seed thiên về một dụng cụ cụ thể.
- Một chiến lược mạnh ở cả hai phía.
- Người đang thua dừng nhiều hơn.
- Sai số trong nhãn ghép trình độ.

Mã cố ý không tính lượt còn lại của một cặp hỏng vào điểm phía trái. Điều này tránh so cặp thiếu, nhưng tập cặp đầy đủ vẫn có thể là mẫu chọn lọc. Báo cả tỷ lệ dừng/kỹ thuật và phần cặp không dùng được. Đừng coi việc loại khỏi phép tính là đã loại bỏ thiên lệch.

Nếu cần phân biệt kỹ năng, vị trí và dụng cụ, thiết kế điều kiện so sánh tương ứng. Không triển khai một thuật toán xếp hạng rồi cho rằng nó sửa được luật trò chơi. Cũng không sửa luật để mọi cá nhân giữ tỷ lệ thắng 50% bất kể kỹ năng nếu đó không phải lời hứa minh bạch của chế độ.

## 10. Đưa hợp đồng vào quy trình phát triển

### 10.1. Tách dữ liệu chỉnh số khỏi quy tắc đánh giá

Nên có ít nhất ba lớp:

1. **Cấu hình gameplay:** dung tích bình, thời gian tác vụ, sơ đồ trạm.
2. **Hợp đồng thử:** đối tượng, cửa sổ, mục tiêu, rào chắn, phiên bản.
3. **Bản ghi quan sát:** sự kiện và kết quả của từng lượt, có bối cảnh.

Nếu sửa dung tích bình, không tự động sửa cả ngưỡng mục tiêu để bản ấy luôn đạt. Nếu đổi cách tính một “đơn vị đóng góp”, phải tăng phiên bản định nghĩa thước đo, không so trực tiếp với số cũ như cùng nghĩa.

Trong Godot, Resource là dạng chứa dữ liệu để node sử dụng, phù hợp làm một lựa chọn lưu cấu hình có kiểu. Resource có thể được chia sẻ khi tải, vì vậy cần tránh để state của một lượt làm thay đổi cấu hình dùng chung. Đây là gợi ý tổ chức dữ liệu, không phải đoạn tích hợp đã chạy trong engine. [Godot: Resources](https://docs.godotengine.org/en/stable/tutorials/scripting/resources.html)

Các engine khác có công cụ dữ liệu khác; không cần đổi engine để áp dụng sự phân biệt. Quan trọng là nhận diện chính xác nội dung đã chạy và snapshot cấu hình, thay vì chỉ ghi “Normal”.

### 10.2. Phiên bản và điểm chốt

Một bản báo cáo có thể ghi:

- Build và phiên bản luật.
- ID/phiên bản hợp đồng.
- Phiên bản định nghĩa thước đo.
- Bộ thiết lập đã xác nhận.
- Quy tắc chọn lượt bắt đầu và thời điểm chốt.
- Số bắt đầu, nhận đủ, chờ, loại kỹ thuật, dừng và lý do.
- Các thước đo kèm tử số/mẫu số.
- Những trường chưa đo, giới hạn lấy mẫu và nhiệm vụ thử tiếp.
- Người chịu trách nhiệm quyết định thay đổi.

Đây là dữ liệu kỹ thuật tối thiểu của phép so sánh, không phải lý do thu mọi hoạt động cá nhân. Khi dữ liệu thật liên quan quyền riêng tư, phải theo chính sách đồng ý, lưu giữ và truy cập phù hợp của dự án.

### 10.3. Từ cảnh báo đến sửa có kiểm soát

Quy trình một vòng:

1. Tái hiện cảnh báo bằng cùng đầu vào.
2. Kiểm tra lỗi đo trước lỗi cân bằng.
3. Viết một giải thích có thể bị bác bỏ.
4. Chọn can thiệp nhỏ phù hợp lời hứa.
5. Nêu trước điều dự kiến thay đổi và rào chắn nào có thể xấu.
6. Chạy lại fixture hồi quy.
7. Thử bản dựng thật với điều kiện thích hợp.
8. Giữ, sửa hoặc bỏ giả thuyết; không chỉ săn một chỉ số đẹp.

Ví dụ: “Tăng khoảng xuất hiện nước sẽ làm kế hoạch đa dạng hơn” phải kèm định nghĩa đa dạng, chi phí đi lại và khả năng hiểu. Nếu chỉ tăng thời gian mà không có lựa chọn mới, can thiệp không đạt mục tiêu dù mức hoàn thành nằm trong khoảng.

### 10.4. Phần chương trình chưa làm

Ví dụ không:

- Mô phỏng người chơi, kỹ năng, học tập hoặc phối hợp.
- Kiểm định giả thuyết, ước lượng sai số hoặc tạo khoảng tin cậy.
- Chứng minh quan hệ nhân quả.
- Xác minh nhãn cohort, active time, seed tương đương hay tính đúng của log gốc.
- Đo sự hấp dẫn, công bằng cảm nhận, khả năng đọc hoặc mức tiếp cận.
- Triển khai mạng, ghép cặp, engine hoặc tự động đưa chỉnh số tới người dùng.
- Xử lý thiết kế thử có đo lặp phức tạp, nhiều đội hoặc vai thay đổi giữa chừng.
- Chứng minh rằng các khoảng mục tiêu ban đầu đáng dùng.

Một hệ thống tốt báo rõ phần chưa biết thay vì để trạng thái màu xanh gánh tất cả.

## 11. Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân có thể có | Việc kiểm tra/sửa cụ thể |
|---|---|---|
| “Game cân bằng vì mọi người thắng trung bình 50%” | Mẫu số chứa cả hai phía mỗi trận | Tính riêng yếu tố cần kiểm tra như vị trí, cặp kỹ năng và vai; giữ kết quả hòa rõ ràng |
| Chơi đơn đạt, hợp tác lại chán | Dùng chung một mục tiêu tỷ lệ hoàn thành | Viết hợp đồng đội và cơ hội từng vai, xem nhiệm vụ hỗ trợ |
| Trung vị nhanh hơn sau sửa nhưng người mới bỏ nhiều hơn | Chỉ nhìn các lượt complete | Báo complete/bắt đầu và từng loại dừng; không coi thời gian có điều kiện là dân số |
| Báo cáo đẹp sau khi mất log | Tự lấy số nhận được làm số bắt đầu | Đối chiếu danh sách bắt đầu độc lập, giữ trạng thái chờ |
| 19/20 lượt hiện đủ vì một lượt gửi lại | Không kiểm tra ID trùng | Duy nhất một kết quả cho mỗi ID hoặc xác minh giao thức dedup rõ ràng trước phân tích |
| Kỹ thuật bị tính là độ khó | Chỉ có nhãn win/lose | Phân loại lỗi riêng, xử lý nguyên nhân kỹ thuật trước chỉnh luật |
| Nhóm mới và cũ cho kết quả khó hiểu | Trộn cohort hoặc thiết bị | Giữ lát dữ liệu đúng câu hỏi; ghi số lượng từng nhóm |
| Hai phía đổi bên vẫn có kết luận quá mạnh | Tưởng đổi bên kiểm soát mọi thứ | Ghi thứ tự, kỹ năng, dụng cụ và loại cặp bị thiếu; giới hạn kết luận về vị trí |
| Người hỗ trợ luôn “đóng góp thấp” | Thước đo chỉ đếm sản lượng thấy được | Kiểm tra vai hỗ trợ và quyền quyết định, không tùy tiện nhân điểm |
| Mục tiêu đều đạt nhưng game có lỗi mất tiến trình | Rào chắn chỉ là trọng số trong điểm tổng | Có đường chặn cho bất biến nghiêm trọng; không bù lỗi bằng tỷ lệ complete |
| Tập mẫu qua vì đổi ngưỡng cuối cùng | Điều chỉnh mục tiêu theo dữ liệu vừa thấy | Giữ bản cũ, ghi lý do và tạo hợp đồng mới trước đợt tiếp |
| Cấu hình trợ giúp bị tắt để “công bằng” | Không phân biệt luật thi đua với tiếp cận | Xác định tính năng nào thay đổi luật so sánh, kiểm tra lựa chọn tiếp cận độc lập |
| Sau một đợt tốt thì bản khác xấu bất ngờ | Không khóa phiên bản luật/thước đo | Lưu phiên bản và snapshot đã xác nhận, không chỉ tên preset |
| Đạt đủ 20 được gọi là “đã chứng minh” | Nhầm kiểm tra cỡ mẫu tối thiểu với suy luận | Nêu đây là ngưỡng bài tập; thiết kế nghiên cứu và độ bất định riêng khi cần |

Lỗi nào cũng cần bằng chứng phù hợp. Bảng đưa hướng điều tra, không khẳng định nguyên nhân của một game thật chưa quan sát.

## 12. Bài thực hành

Mỗi bài dưới đây độc lập. Dùng cấu hình từ `makeContract` nếu không có thay đổi được nêu. Không lấy trạng thái sau một bài làm đầu vào bài tiếp.

### Bài 1: Màn chơi đơn có đúng hợp đồng không?

Tạo hợp đồng `solo`, giữ nguyên build/rules/cohort/preset/device. Đăng ký 24 ID duy nhất:

- 18 lượt complete, lượt thứ `i` có thời gian `150 + 10i` giây với `i = 0–17` (từ 150 đến 320 giây).
- 4 lượt timeout ở 360 giây.
- 1 lượt stopped ở 100 giây.
- 1 lượt technical ở 5 giây.
- Mọi `contributions` và `mirror` đều `null`.

Tính outcomeRate, trung vị có điều kiện, hai tỷ lệ rào chắn và status. Nêu một kết luận **không** được phép rút ra dù status tốt.

### Bài 2: Đạt đúng biên tham gia

Tạo 20 lượt `coop`: 16 complete ở 200 giây, 4 timeout ở 300 giây. Không dừng/kỹ thuật. Trong 16 lượt đầu, contributions là `[7,3]`; 4 lượt cuối là `[10,0]`.

1. Tính participationRate và status.
2. Chỉ thay contributions của lượt 0 thành `[8,2]`. Tính lại.
3. Giải thích vì sao bài không yêu cầu hai người luôn có số đóng góp bằng nhau.

### Bài 3: Hai nghĩa khác nhau của 50%

Tạo 10 cặp đổi bên hợp lệ của `competitive`, 20 ID trận duy nhất, mỗi trận 200 giây, cùng seed trong cặp. Hai ID `ivy` và `moss` đổi phía đúng quy tắc, không dừng/kỹ thuật.

- Tập A: phía trái thắng cả 20 trận.
- Tập B: `ivy` thắng mọi trận, bất kể đang ở phía nào.

Tính điểm phía trái và status của từng tập. Giải thích tại sao tỷ lệ thắng gộp mọi lượt tham gia vẫn bằng 50% ở cả A và B, và tại sao B chưa chứng minh hai ID ngang trình độ.

### Bài 4: Một kết quả chưa về

Bắt đầu từ fixture `solo` gốc 20 lượt của mã.

1. Xóa bản ghi `solo-17`, nhưng giữ ID trong danh sách bắt đầu.
2. Tính expected, received, pending, outcomeRate và status.
3. Sau đó khôi phục bản ghi đó nhưng outcome là `technical` thay vì `timeout`, thời gian vẫn 300 giây. Tính tỷ lệ kỹ thuật và status.
4. Có được xóa ID khỏi danh sách bắt đầu chỉ để cửa sổ trở nên “đầy đủ” không?

### Bài 5: Báo cáo nhầm bối cảnh

Tạo bốn bản sao độc lập A, B, C và D của fixture `solo` gốc. Mỗi bản đều bắt đầu từ dữ liệu nguyên trạng; không cộng dồn các thay đổi.

- Tập A: chỉ đổi `rows[0].build` thành `garden-b2`.
- Tập B: chỉ đổi `rows[0].durationSec` thành chuỗi `"160"`.
- Tập C độc lập: chỉ thêm một bản sao của `rows[0]` vào cuối mảng rows, không đổi ID.
- Tập D độc lập: giữ nguyên dữ liệu rồi gọi `assess` hai lần; đối chiếu JSON đầu vào trước/sau.

Với mỗi tập, nêu có trả báo cáo không, nhóm lỗi hoặc tính chất cần chứng minh và vì sao không tự sửa dữ liệu theo phỏng đoán.

### Bài 6: Một lời hứa khác, không phải làm đẹp kết quả cũ

Hai bản yêu cầu được viết **trước** hai đợt thử riêng:

- Hợp đồng A là `solo/standard` gốc.
- Hợp đồng B là `solo` nhưng `id = garden-cozy-1`, `preset = cozy`, target outcomeRate `[0.95,1]`, target durationSec `[240,420]`. Các điều kiện tối thiểu/rào chắn khác giữ nguyên.

Với mỗi hợp đồng, tạo 20 lượt cùng metadata tương ứng, tất cả complete ở 300 giây. Tính status. Viết một giả thuyết quan sát cho B mà mã không thể tự kiểm tra. Sau đó giải thích sự khác biệt giữa so hai brief khai báo trước và đổi ngưỡng A sau khi thấy nó không đạt.

## 13. Đáp án gợi ý cho bài thực hành

<details>
<summary>Mở lời giải sau khi đã tính và chạy thử</summary>

### Đáp án bài 1

- outcomeRate `18/24 = 0,75`.
- Hai giá trị giữa dãy 18 thời gian là 230 và 240, nên trung vị `235` giây.
- technicalRate `1/24 ≈ 0,0416667`.
- stoppedRate `1/24 ≈ 0,0416667`.
- expected 24, received 24, measured 18, pending 0; đủ ngưỡng.
- Không có rào chắn vượt; hai mục tiêu đều trong khoảng; `MODEL_TARGETS_MET`.

Không được kết luận tất cả người mới sẽ hoàn thành khoảng 235 giây: sáu lượt không complete không nằm trong trung vị, dữ liệu còn là tổng hợp và không có sai số dân số được ước lượng. Cũng không được kết luận game hấp dẫn chỉ nhờ các tỷ lệ này.

### Đáp án bài 2

`[7,3]` có share nhỏ `3/10 = 0,30` nên đạt dấu hiệu. `[10,0]` không đạt. Ban đầu `16/20 = 0,80`, đúng biên tối thiểu nên không bị chặn. Complete `16/20 = 0,80`, trung vị 200 giây, đủ mẫu và không có lỗi/dừng: `MODEL_TARGETS_MET`.

Sau sửa một lượt thành `[8,2]`, share nhỏ 0,20 nên chỉ 15 lượt đạt: `15/20 = 0,75`. OutcomeRate vẫn 0,80 nhưng `BLOCKED_GUARDRAIL` với `breaches = ["participation"]`.

Đây là rào chắn minh họa về cơ hội tham gia bằng một bộ đếm. Nó chấp nhận vai trò khác nhau trong phạm vi đang khai báo, không đòi đóng góp bằng nhau và không đo được mọi hỗ trợ/giao tiếp.

### Đáp án bài 3

Tập A: 20 thắng trái trên 20, `outcomeRate = 1`. Trung vị 200 giây đạt, số trận đo đủ 20, nhưng tỷ lệ ngoài `[0.45,0.55]` nên `OUTSIDE_TARGET`.

Tập B: ivy ở trái 10 lần, ở phải 10 lần; trái thắng 10, phải thắng 10. `outcomeRate = 0,5` và `MODEL_TARGETS_MET`.

Mỗi trận ở cả hai tập có một thắng trên hai lượt tham gia, nên tỷ lệ gộp vẫn `20/40 = 0,5`. Ở B, cùng ID thắng cả 20; phép thử vị trí không tách được khác biệt kỹ năng hoặc một lựa chọn khác đi cùng ID ấy. Nhãn matched-pairs không phải phép đo trong chương trình.

### Đáp án bài 4

Khi thiếu `solo-17`:

- expected 20, received 19, pending 1.
- Số complete vẫn 14, outcomeRate `14/20 = 0,70`.
- Không có tỷ lệ rào chắn vượt.
- `INCOMPLETE_WINDOW`, dù hai giá trị mục tiêu có thể đang nằm trong khoảng.

Khi bản ghi trở lại với technical: có hai lượt technical là 17 và 19, tỷ lệ `2/20 = 0,10` vượt 0,05. Status `BLOCKED_GUARDRAIL`; không chỉnh “độ khó” trước khi điều tra lỗi.

Không xóa ID đã bắt đầu chỉ vì kết quả không thuận lợi hoặc chưa về. Nếu tiêu chí thu thập ban đầu sai, phải nêu lý do, phạm vi sửa và phiên bản phân tích; không xóa âm thầm.

### Đáp án bài 5

| Tập | Kết quả | Lý do |
|---|---|---|
| A | Ném lỗi `context mismatch build` | Không trộn build b1 và b2 trong một hợp đồng |
| B | Ném lỗi `invalid durationSec` | Chuỗi không phải số đo có kiểu đúng |
| C | Ném lỗi `duplicate record` | Một ID không được biến thành hai lượt |
| D | Hai báo cáo bằng nhau, JSON đầu vào không đổi | Bộ phân tích không sửa mảng thời gian/record khi tính |

Không đổi build về b1, ép kiểu chuỗi hoặc xóa trùng chỉ theo phỏng đoán. Cần đối chiếu quy trình xuất dữ liệu và bằng chứng nguồn. Từ chối đầu vào không có nghĩa game quá khó hay quá dễ.

### Đáp án bài 6

A: outcomeRate 1 ngoài `[0.60,0.85]`; trung vị 300 ngoài `[150,240]`. `OUTSIDE_TARGET`, với hai mục tiêu bị cảnh báo.

B: outcomeRate 1 trong `[0.95,1]`; trung vị 300 trong `[240,420]`. Không có rào chắn, đủ mẫu: `MODEL_TARGETS_MET`.

Một giả thuyết cần quan sát ở B: người tham gia vẫn chủ động chọn thứ tự chăm cây thay vì đợi game tự làm, và việc không bị hết giờ giúp họ diễn đạt ý định dễ hơn. Cần tình huống chơi thật, quan sát/phản hồi có sự đồng ý, không chỉ tỷ lệ hoàn thành.

Hai brief khai báo trước có lời hứa khác nhau nên có thể có mục tiêu khác. Đổi ngưỡng A để xóa cảnh báo sau khi thấy kết quả là thay câu hỏi sau dữ liệu. Có thể học rằng brief cũ không hợp lý, nhưng phải giữ báo cáo cũ, ghi lý do, tạo phiên bản mới và thử tiếp; không gọi đợt A cũ là đã được xác nhận theo brief mới.

</details>

## 14. Câu hỏi tự kiểm tra

1. Một thông số “mạnh hơn” có nhất thiết làm cân bằng tốt hơn ở cả chơi đơn và hợp tác không?
2. Vì sao không thể dùng tỷ lệ thắng gộp tất cả phía để kiểm tra thiên lệch vị trí?
3. Trung vị thời gian chỉ của lượt hoàn thành bỏ sót điều gì?
4. `expectedIds` bảo vệ cách diễn giải nào khi kết quả chưa về?
5. Rào chắn khác một trọng số phạt trong điểm tổng ra sao?
6. Mã có xác minh được nhãn matched-pairs và cơ hội tham gia thật của mỗi người không?
7. Cần làm gì nếu mục tiêu đã chốt không còn phù hợp sau khi quan sát?
8. `MODEL_TARGETS_MET` cho phép nói điều gì và chưa cho phép nói điều gì?

<details>
<summary>Mở gợi ý trả lời tự kiểm tra</summary>

1. Không. Giảm chi phí tiếp nước có thể giảm việc lặp ở solo nhưng xóa vai trò tiếp nước trong đội. Phải đối chiếu lời hứa và rào chắn của từng chế độ.
2. Mỗi trận hai phía cung cấp một thắng trên hai lượt tham gia, nên trung bình gộp bị cấu trúc quyết định là 50% dù bên trái thắng hết. Cần đo theo yếu tố đang điều tra.
3. Nó không chứa lượt không complete và không mô tả thời gian của người tham gia bất kỳ. Sự chọn lọc ai còn complete có thể làm trung vị thay đổi.
4. Danh sách lượt bắt đầu không co lại theo số kết quả nhận được. Thiếu terminal outcome giữ trạng thái chưa đầy đủ thay vì âm thầm thay mẫu số.
5. Rào chắn chặn chấp nhận theo điều kiện đã khai báo, không cho một mục tiêu khác bù lại bằng trọng số lớn. Bất biến nghiêm trọng còn cần đường xử lý riêng, không chỉ tỷ lệ.
6. Không. Nó chỉ kiểm tra nhãn/bối cảnh khớp và tính các số đóng góp được cấp. Kỹ năng, ý nghĩa của vai trò và sự tự nguyện cần bằng chứng khác.
7. Giữ kết quả/hợp đồng cũ, ghi điều đã học và lý do thay đổi, tạo hợp đồng phiên bản mới trước lần thử sau. Không hồi tố tuyên bố đợt cũ chứng minh mục tiêu mới.
8. Được nói các điều kiện số học đang khai báo đã qua trên đầu vào này. Chưa được nói đã chứng minh nhân quả, công bằng cảm nhận, chất lượng ghép cặp, hấp dẫn, tiếp cận hay sẵn sàng phát hành.

</details>

## 15. Checklist nghiệm thu

- [ ] Tôi mô tả được lời hứa trải nghiệm mà không chỉ nêu một thông số muốn sửa.
- [ ] Chế độ, build, luật, nhóm, thiết lập và thiết bị của câu hỏi đã rõ.
- [ ] Đơn vị quan sát là lượt, đội, cặp hay người được nêu chính xác.
- [ ] Mọi tỷ lệ có tử số, mẫu số và cửa sổ; số liệu thiếu không bị xóa.
- [ ] Thời gian chủ động và thời gian thực không bị trộn.
- [ ] Thời gian có điều kiện được ghi đúng tên, không thay cho kết quả toàn nhóm.
- [ ] Mục tiêu và rào chắn tách nhau; lỗi nghiêm trọng có đường chặn riêng.
- [ ] Hợp tác được xem theo cơ hội/ý nghĩa vai trò, không chỉ tổng thắng.
- [ ] Thi đua phân biệt vị trí, kỹ năng, vai, seed và chất lượng ghép cặp.
- [ ] Mục tiêu được chốt trước đợt đánh giá; sửa mục tiêu có phiên bản và lý do.
- [ ] Kết quả tổng hợp, bot, bản engine và người chơi thật được phân biệt.
- [ ] Bước tiếp theo là một giả thuyết có thể kiểm tra, không phải thay nhiều thứ để săn tỷ lệ đẹp.

## 16. Tài liệu tham khảo

Các nguồn sau được đối chiếu khi biên soạn. Chúng hỗ trợ khung thiết kế, phạm vi đo hoặc điểm tích hợp được nêu, không xác nhận các ngưỡng, fixture và thuật toán đánh giá của Khu Vườn Nhỏ. Tài liệu trực tuyến có thể đổi; chọn phiên bản phù hợp dự án.

1. [Hunicke, LeBlanc, Zubek: MDA, AAAI](https://aaai.org/papers/ws04-04-001-mda-a-formal-approach-to-game-design-and-game-research/). Góc nhìn luật, hành vi hệ thống và trải nghiệm; không phải bảng giá trị cân bằng phổ quát.
2. [Microsoft Research: TrueSkill, A Bayesian Skill Rating System](https://www.microsoft.com/en-us/research/publication/trueskilltm-a-bayesian-skill-rating-system/). Kỹ năng có độ bất định, kết quả hòa và đội; không được triển khai trong ví dụ.
3. [NIST/SEMATECH: Randomized block designs](https://www.itl.nist.gov/div898/handbook/pri/section3/pri332.htm). Kiểm soát nguồn biến thiên trong thiết kế so sánh; ví dụ tổng hợp không phải thí nghiệm nhân quả.
4. [Xbox XAG 108: Difficulty options](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-108-difficulty-options). Lựa chọn độ khó, điều chỉnh riêng và cách diễn đạt tôn trọng; không phải chứng nhận tiếp cận cho bài học.
5. [Unity: How to playtest your first video game](https://unity.com/blog/how-to-playtest-your-first-video-game). Lặp bản chơi được, quan sát và sửa có câu hỏi rõ; chưa có playtest thật trong bài.
6. [Godot: Resources](https://docs.godotengine.org/en/stable/tutorials/scripting/resources.html). Lựa chọn chứa cấu hình và lưu ý chia sẻ dữ liệu; bộ JavaScript không chạy engine.
