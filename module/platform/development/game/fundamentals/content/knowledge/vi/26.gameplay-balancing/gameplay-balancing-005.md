# Phân tích chiến thuật vượt trội và lựa chọn ít được dùng

> **Trọng tâm bài học:** Phân tích chứng cứ vượt trội theo từng ngữ cảnh và chẩn đoán một lựa chọn ít dùng trước khi thay thông số. **Nguyên tắc cốt lõi:** So sánh cùng hợp đồng đầu vào, giữ cột phản ví dụ và mẫu số cơ hội; một giá trị trung bình hay tỷ lệ sử dụng không tự chứng minh lựa chọn mạnh, yếu hoặc có tác động nhân quả.

## Mục tiêu học tập

Sau khi hoàn thành bài, bạn có thể:

1. Phân biệt lựa chọn phổ biến, lựa chọn tốt trước một phân phối cụ thể, lựa chọn vượt trội từng cặp và lựa chọn vượt trội toàn bộ tập.
2. Chỉ ra một cột phản ví dụ để bác bỏ nhận định “A luôn tốt hơn B”, thay vì tranh luận bằng một giá trị trung bình.
3. Tính kết quả kỳ vọng, kết quả xấu nhất và mức tiếc nuối lớn nhất trên cùng bảng số liệu, đồng thời giải thích vì sao chúng có thể chọn những phương án khác nhau.
4. Nhận ra giới hạn của kiểm tra phương án thuần: không tìm thấy phương án thuần lấn át chưa chứng minh lựa chọn có một vai trò tối ưu.
5. Tách rào cản xuất hiện, lựa chọn, thực thi và kết quả khi đánh giá một phương án ít dùng.
6. Viết báo cáo có chứng cứ, phạm vi, dữ liệu còn thiếu và một thay đổi kiểm thử được, không suy diễn rằng tỷ lệ sử dụng thấp đồng nghĩa với sức mạnh thấp.

Trong một trò chơi chăm vườn, phần lớn người chơi dùng bình tưới quét. Có người kết luận bình tưới đó quá mạnh; người khác đề nghị tăng điểm của vòi tưới chính xác vì ít ai chọn nó. Cả hai kết luận đều có thể sai. Bình quét có thể chỉ thuận lợi trên loại luống xuất hiện nhiều nhất. Vòi chính xác có thể cần một thao tác mà giao diện chưa giải thích, hoặc chỉ mở khóa ở cuối phiên. Một lựa chọn cũng có thể thực sự thua lựa chọn khác trong mọi tình huống đã mô hình hóa, dù tỷ lệ sử dụng hiện tại chưa phản ánh điều đó.

Bài học này xây dựng một cách phân tích có thể kiểm tra lại: xác định tập lựa chọn hợp lệ, lập bảng kết quả theo ngữ cảnh, tìm chứng cứ vượt trội, đọc đúng mẫu số sử dụng và chọn phép thử tiếp theo. Các ví dụ đều là trò chơi vườn giả tưởng, không có chiến đấu. Bảng điểm, dữ liệu quan sát và ngưỡng quyết định được tạo riêng cho bài học; chúng không mô tả một sản phẩm hay cộng đồng người chơi có thật.

## 1. Bối cảnh và điều kiện chuẩn bị

Bạn cần biết mảng, vòng lặp, hàm thuần và phép tính tỷ lệ. Ví dụ chạy bằng JavaScript độc lập, không yêu cầu engine, thư viện hay tài nguyên hình ảnh. Biết sơ bộ vòng lặp gameplay sẽ giúp phân biệt quyết định của người chơi, hành động được luật chơi chấp nhận và phản hồi do giao diện hiển thị.

Trong bài, “chiến thuật” là một kế hoạch chọn công cụ hoặc cách phân phối lượt chăm vườn trong một vòng. Nếu đang phân tích trò chơi có các quyết định nối tiếp nhau, một chiến thuật thực sự còn bao gồm cách phản ứng trước thông tin mới. Không được lấy kết quả của một nút bấm đơn lẻ rồi gọi đó là lời giải cho toàn bộ hành vi nhiều bước.

## 2. Chốt hợp đồng so sánh trước khi mở bảng thống kê

### 2.1. Cùng tên công cụ chưa có nghĩa là cùng lựa chọn

Giả sử hai công cụ đều tưới được mười luống. Công cụ A yêu cầu mở khóa bằng một nhiệm vụ phụ; công cụ B có sẵn ngay từ đầu. So sánh số lần bấm A với số lần bấm B trên toàn bộ tài khoản sẽ trộn lẫn khả năng tiếp cận với sở thích. Ngược lại, nếu A chỉ được chọn khi người chơi còn đủ năng lượng, không thể dùng lượt thiếu năng lượng để chứng minh người chơi “từ chối” A.

Trước một phép so sánh, ghi rõ:

| Thành phần | Câu hỏi phải trả lời | Ví dụ của bài |
|---|---|---|
| Đơn vị quyết định | Một vòng, một lượt hay một đoạn hành động? | Một vòng chăm vườn 60 giây |
| Trạng thái ban đầu | Tài nguyên, vị trí, mở khóa có tương đương không? | Đủ năng lượng; mọi công cụ trong bảng đều hợp lệ |
| Thông tin sẵn có | Được biết loại luống trước hay sau khi chọn? | Phải nêu riêng trong mỗi phép tính |
| Mức thành thạo | Cách dùng đã được biết, có thực thi đúng không? | Bảng cơ học giả định thực thi theo hợp đồng |
| Đại lượng kết quả | Điểm, thời gian, độ ổn định hay cảm nhận? | Điểm hợp lệ sau đúng 60 giây |
| Chi phí đã tính | Chuẩn bị, di chuyển, nạp lại, sai thao tác? | Đã gộp vào điểm của từng ô trong mô hình |
| Hành vi có thể đổi | Chọn một lần hay thay công cụ trong vòng? | Mô hình chính cam kết một phương án cho cả vòng |
| Phiên bản | Luật, nội dung, màn và hỗ trợ nào? | Fixture cố định; thay luật tạo một fixture mới |

Đây không phải thủ tục hành chính. Nếu được đổi miễn phí sau khi thấy loại luống, người chơi có một chính sách điều kiện khác hẳn người phải cam kết trước khi biết luống. Nếu được phối hợp hai công cụ trong cùng vòng, kết quả không nhất thiết bằng trung bình hai hàng: thời gian chuyển công cụ, tài nguyên chia sẻ và thứ tự công việc có thể làm xuất hiện tương tác.

### 2.2. Chọn mục tiêu nhưng không giấu các giới hạn

Có thể chọn “điểm sau 60 giây” làm đại lượng chính để tính. Tuy nhiên, người thiết kế vẫn nên giữ riêng các giới hạn như số lần nhấn liên tục, yêu cầu quan sát, độ rõ của phản hồi hoặc độ khó thao tác. Không có công thức tự động đáng tin để đổi mọi rào cản này thành một số điểm nhỏ rồi coi chúng đã được giải quyết.

Một cách làm rõ ràng là:

- Dùng điểm để so sánh kết quả cơ học trong một điều kiện điều khiển đã mô tả.
- Dùng tiêu chí riêng để loại một cách triển khai không đáp ứng yêu cầu thao tác hoặc không truyền đạt đủ thông tin.
- Kiểm tra lại với các phương án điều khiển được hỗ trợ.
- Không coi một lựa chọn dễ tiếp cận hơn là “quá mạnh” chỉ vì nó giảm một rào cản không cần thiết.

Nếu chưa đủ dữ liệu cho một tiêu chí quan trọng, ghi “chưa biết”, không tự gán số 0. Một mô hình chính xác với mục tiêu sai vẫn có thể đưa người thiết kế tới thay đổi sai.

### 2.3. Các kiểu so sánh không được tráo cho nhau

**Tương đương đầu vào:** hai phương án có thể được chọn trong cùng trạng thái, cùng ngân sách và cùng giai đoạn. Nếu không, hãy so sánh cả gói chi phí hoặc giới hạn phạm vi.

**Tương đương cách đo:** mọi ô dùng cùng thời hạn, quy tắc ghi điểm và chính sách xử lý lượt chưa có kết quả.

**Tương đương thông tin:** không cho một bot biết trước luống của vòng sau trong khi bot còn lại chỉ biết luống hiện tại.

**Tương đương chất lượng thực thi:** nếu muốn đo trần cơ học, dùng bộ thực thi theo hợp đồng. Nếu muốn đo khả năng học của người mới, đó là một nghiên cứu khác và cần quan sát thực tế.

**Tương đương tập ngữ cảnh:** không được bỏ một loại luống chỉ vì nó làm phương án yêu thích mất vị trí dẫn đầu. Có thể tạo một chế độ chơi không có loại luống đó, nhưng kết luận chỉ áp dụng cho chế độ mới.

## 3. Những nghĩa khác nhau của “vượt trội”

### 3.1. Vượt trội từng cặp trong bảng hữu hạn

Ký hiệu \(U(s,c)\) là điểm của phương án \(s\) trong ngữ cảnh \(c\), với điểm lớn hơn là tốt hơn. Trong phạm vi một tập ngữ cảnh đã chốt:

- A **vượt trội nghiêm ngặt** B nếu điểm A lớn hơn B ở mọi cột.
- A **vượt trội yếu** B nếu A không thấp hơn B ở cột nào và cao hơn ở ít nhất một cột.
- Hai hàng giống hệt là **tương đương theo đại lượng đang đo**, không được gọi là vượt trội yếu trong quy ước của bài.
- Nếu có một cột A thấp hơn B, A không vượt trội B.

Tên gọi giữa tài liệu có thể khác ở trường hợp buộc hòa. Vì vậy, một báo cáo nên kèm bất đẳng thức hoặc nhãn kiểm tra cụ thể, không chỉ một từ “dominant”. Khái niệm nền của so sánh mọi đối sách được trình bày trong [giáo trình của Cornell](https://www.cs.cornell.edu/~rafael/networks-html/chapter1.html). Ở đây ta dùng một bảng tình huống hữu hạn; đó chưa phải chứng minh đã bao phủ mọi trạng thái của một trò chơi thực.

Một phương án vượt trội một đối thủ chưa chắc vượt trội tất cả các phương án khác. Cũng không được đồng nhất “thắng nhiều cột hơn” với “thắng ở mọi cột”. Chỉ cần một phản ví dụ hợp lệ là đủ bác bỏ phát biểu toàn thể.

### 3.2. Tốt nhất theo trung bình là phát biểu khác

Nếu trước khi chọn công cụ, ta giả định xác suất ngữ cảnh là \(p(c)\), kết quả kỳ vọng là:

\[
E(s)=\sum_c p(c)U(s,c), \qquad \sum_c p(c)=1.
\]

Một hàng có kỳ vọng cao nhất dưới \(p\) có thể thua hàng khác ở một cột hiếm. Thay \(p\) có thể đổi hàng đứng đầu mà không sửa bất kỳ công cụ nào. Vì vậy, cách viết “tốt nhất với tỷ lệ luống mở/gió/dày là 70/20/10” có nghĩa; cách viết “tốt nhất tuyệt đối vì điểm trung bình cao” không có nghĩa tương đương.

Kỳ vọng cũng không mô tả đầy đủ ưu tiên rủi ro của một người chơi. Hai công cụ cùng kỳ vọng nhưng một công cụ có kết quả thấp nhất tệ hơn có thể không thay thế nhau với người muốn bảo đảm đạt ngưỡng nhiệm vụ. Ta không suy ra sở thích người chơi chỉ từ trung bình.

### 3.3. Đường biên không bị lấn át chưa phải bằng chứng về vai trò

Sau khi bỏ những hàng bị hàng khác lấn át, ta được một đường biên phương án thuần trong bảng. Đây là danh sách đáng nghiên cứu tiếp, không phải giấy chứng nhận mọi phương án đều thú vị, dễ hiểu hoặc tối ưu trước một phân phối có ý nghĩa.

Một phương án ở đường biên có thể:

- Chỉ hữu ích khi một tình huống có xác suất thực tế gần bằng không.
- Bị hỗn hợp các phương án khác lấn át theo kỳ vọng.
- Cần độ chính xác thao tác không phù hợp với nhóm người chơi mục tiêu.
- Có kết quả tốt nhưng thiếu tín hiệu để người chơi nhận ra thời điểm dùng.
- Gần như trùng trải nghiệm với một phương án đã có.

Ngược lại, một công cụ có chỉ số thấp hơn có thể là bước hướng dẫn đầu tiên hoặc vật phẩm trước nâng cấp. Khi ấy, đừng giấu việc nó bị thay thế. Hãy ghi đúng vai trò tiến trình, thời gian tồn tại và thời điểm hai vật phẩm còn thực sự cạnh tranh trong cùng tập lựa chọn.

### 3.4. Quan hệ vòng không tự bảo đảm trải nghiệm tốt

Ba phương án có thể thay nhau thuận lợi trước ba cách bố trí khác nhau, thay vì xếp thành một thang duy nhất. Tuy nhiên, việc vẽ ba mũi tên vòng tròn không chứng minh đã có cân bằng. Độ lớn lợi thế, chi phí chuyển đổi, thông tin được cung cấp và tần suất gặp ngữ cảnh vẫn có thể làm một phương án chiếm ưu thế thực dụng.

[Phân tích cơ chế không bắc cầu của Ian Schreiber](https://gamebalanceconcepts.wordpress.com/2010/09/01/level-9-intransitive-mechanics/) là một nguồn gốc hữu ích về cấu trúc này. Ví dụ nhà kính dưới đây không giải cân bằng Nash và không giả định trò chơi là tổng bằng không. Nếu muốn phân tích phản ứng giữa hai người chơi, cần một bảng lợi ích cho từng bên và một mô hình về thông tin, thứ tự quyết định.

## 4. Sản phẩm mẫu: phân tích bốn cách chăm nhà kính

Sản phẩm đầu-cuối của ca này là bảng so sánh ở mục 4.1, chương trình độc lập ở mục 8.2, kết quả JSON ở mục 8.3 và mẫu kết luận có điều kiện ở mục 10.4. Đầu vào cơ học là bốn hàng điểm của vòng 60 giây; phễu và cohort tổng hợp ở mục 7 là hai bộ dữ liệu độc lập để kiểm tra cách diễn giải, không phải lượt chơi được cộng vào bảng điểm.

Bốn lựa chọn thiết kế giữ kết luận có thể phản biện:

1. **Cố định điều kiện vòng và thông tin trước lựa chọn:** tránh so lợi thế biết loại luống trước với một cam kết chưa biết luống.
2. **Giữ riêng cơ học và quan sát sử dụng:** lỗi thực thi, khả năng khám phá và cơ cấu nhóm không bị biến thành điểm sức mạnh trong cùng một ô.
3. **Xuất chứng cứ từng cột và trọng số:** người đọc kiểm được một kết luận bằng bảng gốc, thay vì phải tin nhãn xếp hạng.
4. **Chỉ tạo báo cáo, không tự sửa gameplay:** một chứng cứ lấn át dẫn tới điều tra luật hoặc vai trò, không tự động tăng mọi công cụ còn lại.

Nghiệm thu số học yêu cầu bảng gốc còn ba hàng thuần không bị lấn át và không có phương án nghiêm ngặt toàn tập; bảng lỗi chỉ ra `sweep` là phương án nghiêm ngặt toàn tập. Ngoại lệ cũng có đầu ra cụ thể: duplicate mâu thuẫn hoặc trọng số sai tổng phải bị từ chối; không tìm thấy hỗn hợp chỉ được báo `NOT_FOUND_ON_GRID`; lượt chưa có kết quả vẫn hiện trong cận thành công. Những kết quả này không thay cho kiểm tra engine hay người chơi.

### 4.1. Dữ kiện đầu vào

Một vòng giả tưởng kéo dài đúng 60 giây. Người chơi chọn một trong bốn phương án, đều đã mở khóa và dùng được. Điểm chỉ được tính khi cây được luật của vòng xác nhận là chăm xong. Không tính điểm cho hiệu ứng hình ảnh đang chạy. Điểm trong bảng là dữ kiện thiết kế tất định của mô hình, không phải trung bình từ người chơi.

Ba ngữ cảnh:

- **open:** luống mở, ít cản trở thao tác quét.
- **wind:** luống có quy tắc gió ảo làm thao tác quét kém hiệu quả hơn.
- **dense:** luống dày, cần chăm từng cây chính xác.

Bốn phương án có ID ổn định:

| ID | Tên hiển thị | Vai trò dự kiến |
|---|---|---|
| `steady` | Tưới nhịp đều | Kết quả ổn định ở nhiều loại luống |
| `sweep` | Bình tưới quét | Nhanh ở luống mở, suy giảm ở luống dày |
| `precise` | Vòi tưới chính xác | Đổi tốc độ ở luống mở để làm tốt luống dày |
| `cart` | Xe tưới cũ | Một phương án cần xem lại vì chưa có vai trò rõ |

Bảng điểm:

| Phương án | open | wind | dense |
|---|---:|---:|---:|
| steady | 78 | 78 | 78 |
| sweep | 96 | 68 | 48 |
| precise | 54 | 82 | 96 |
| cart | 72 | 66 | 46 |

Trong bảng này, mọi chi phí cơ học của vòng đã được gộp trong kết quả. Nếu chuyển sang dữ liệu từ engine, cần có một bài kiểm thử riêng chứng minh các ô thực sự bao gồm thời gian di chuyển, chuẩn bị và nạp lại như hợp đồng. Chương trình trong bài chỉ đọc bảng, không tự tái tạo gameplay 60 giây.

### 4.2. Tìm chứng cứ thay vì nhìn một hàng nổi bật

`steady` vượt trội nghiêm ngặt `cart`:

- 78 > 72 ở luống mở.
- 78 > 66 ở luống gió.
- 78 > 46 ở luống dày.

`sweep` cũng vượt trội nghiêm ngặt `cart`: 96 > 72, 68 > 66 và 48 > 46. Hai chứng cứ này không cần biết tỷ lệ xuất hiện của ba ngữ cảnh, miễn là chúng đúng và đầy đủ trong miền đã mô hình hóa.

Nhưng `sweep` không vượt trội `steady`: nó thấp hơn ở `wind` và `dense`. `precise` không vượt trội `sweep` vì thua ở `open`. `steady` cũng không vượt trội `precise` vì thua ở `wind` và `dense`.

Kết luận đúng ở bước này:

- `cart` bị lấn át bởi hai phương án khác trong bảng cơ học.
- Ba phương án còn lại không bị một phương án thuần khác trong bảng lấn át.
- Chưa có một phương án vượt trội nghiêm ngặt toàn bộ tập.
- Chưa kết luận tỷ lệ sử dụng hợp lý, mức độ vui hoặc chất lượng hướng dẫn.

### 4.3. Phát hiện một lỗi có thể làm sụp tập lựa chọn

Giả sử trong một bản thử, quy tắc giảm hiệu quả của `sweep` không được áp dụng sau khi đổi luống. Bảng đo theo hợp đồng trở thành:

| Phương án | open | wind | dense |
|---|---:|---:|---:|
| steady | 78 | 78 | 78 |
| sweep có lỗi | 102 | 84 | 100 |
| precise | 54 | 82 | 96 |
| cart | 72 | 66 | 46 |

Bây giờ `sweep` cao hơn mọi hàng khác ở cả ba cột. Đây là chứng cứ cơ học đáng điều tra, khác với việc “thấy nhiều người cầm bình quét”. Thao tác đầu tiên là tái hiện lỗi và đối chiếu luật dự kiến. Không nên tăng đồng loạt ba công cụ còn lại để đuổi theo một giá trị do lỗi sinh ra.

Sau sửa lỗi, chạy lại cùng fixture và toàn bộ quan hệ từng cặp. Kết quả mong đợi là quay về ba phương án không bị lấn át, không còn phương án vượt trội nghiêm ngặt toàn bộ tập. Vẫn cần kiểm tra các bản đồ, điều khiển và tổ hợp tài nguyên khác trước khi tuyên bố vấn đề đã được xử lý trên toàn sản phẩm.

### 4.4. Quyết định thiết kế nào còn bỏ ngỏ?

Đối với `cart`, có ít nhất bốn cách xử lý khác nhau, nhưng chúng không thay thế nhau một cách tùy ý:

1. **Sửa lỗi hoặc dữ liệu sai:** nếu một ưu điểm dự kiến không hoạt động, khôi phục hợp đồng trước.
2. **Làm rõ vai trò tiến trình:** nếu xe cũ là vật phẩm hướng dẫn được nâng cấp hoàn toàn, giao diện cần truyền đạt điều đó; không kỳ vọng nó giữ tỷ lệ dùng ngang công cụ cuối.
3. **Tạo một lợi thế có ngữ cảnh:** chẳng hạn thêm một loại luống hợp lệ thật sự phù hợp với xe. Phải thiết kế mức xuất hiện và khả năng nhận biết, không chỉ thêm một cột trang trí vào báo cáo.
4. **Hợp nhất hoặc bỏ lựa chọn:** nếu không có vai trò đáng giữ và làm giao diện nhiễu, ít lựa chọn rõ ràng có thể tốt hơn nhiều lựa chọn giả.

Cũng có thể công cụ này giảm gánh thao tác theo một cách bảng điểm chưa biểu diễn. Khi đó, hãy mở rộng hợp đồng đánh giá thay vì tự ý kết luận ưu điểm ấy “không đáng kể”. Câu hỏi cần trả lời là một vai trò cụ thể có tồn tại cho nhóm người chơi mục tiêu hay không, không phải mọi hàng có cùng một trung bình.

## 5. Phân phối ngữ cảnh, độ ổn định và giá trị của thông tin

### 5.1. Hai cơ cấu màn, hai phương án dẫn đầu

Trong cơ cấu thứ nhất, xác suất `open/wind/dense` là 70%/20%/10%. Người chơi chọn trước khi biết ngữ cảnh:

| Phương án | Phép tính điểm kỳ vọng | Kết quả |
|---|---|---:|
| steady | 0,7×78 + 0,2×78 + 0,1×78 | 78 |
| sweep | 0,7×96 + 0,2×68 + 0,1×48 | 85,6 |
| precise | 0,7×54 + 0,2×82 + 0,1×96 | 63,8 |
| cart | 0,7×72 + 0,2×66 + 0,1×46 | 68,2 |

`sweep` dẫn đầu theo kỳ vọng trong cơ cấu này. Điều đó giải thích một giả thuyết về mức sử dụng cao của nó, không chứng minh người chơi thực sự biết phân phối hoặc tối ưu chính đại lượng này.

Trong cơ cấu thứ hai, ba tỷ lệ là 20%/40%/40%:

| Phương án | Điểm kỳ vọng |
|---|---:|
| steady | 78 |
| sweep | 65,6 |
| precise | 82 |
| cart | 59,2 |

`precise` dẫn đầu mà không hề được tăng chỉ số. Nếu một bản cập nhật tăng số luống dày, thay đổi hành vi sử dụng có thể xuất phát từ nội dung, không phải thay đổi sức mạnh công cụ.

Đừng dùng cơ cấu ngữ cảnh quan sát sau khi người chơi chọn để thay cho cơ cấu họ gặp trước khi chọn. Nếu người dùng `precise` tự tìm các màn dày, phân phối có điều kiện ấy đã chịu ảnh hưởng của lựa chọn. Báo cáo cần chỉ rõ đang mô tả một nhóm tự chọn hay đánh giá một cấu hình màn cố định.

### 5.2. Kết quả xấu nhất và tiếc nuối lớn nhất

Kết quả xấu nhất của từng hàng lần lượt là 78, 48, 54 và 46. Người muốn bảo đảm ít nhất 75 điểm trong mọi ngữ cảnh của bảng sẽ chỉ thấy `steady` đáp ứng. Đó là một yêu cầu khác với tối đa hóa kỳ vọng 85,6.

Một thước đo khác là mức tiếc nuối so với phương án tốt nhất của từng cột:

\[
R(s,c)=\max_a U(a,c)-U(s,c).
\]

Tốt nhất từng cột là 96, 82 và 96. Do đó:

| Phương án | Tiếc nuối open | Tiếc nuối wind | Tiếc nuối dense | Lớn nhất |
|---|---:|---:|---:|---:|
| steady | 18 | 4 | 18 | 18 |
| sweep | 0 | 14 | 48 | 48 |
| precise | 42 | 0 | 0 | 42 |
| cart | 24 | 16 | 50 | 50 |

Nếu tiêu chí là giảm mức bỏ lỡ lớn nhất trong bảng, `steady` đứng đầu. Không có mâu thuẫn với kết quả kỳ vọng của `sweep`: ta đã thay tiêu chí. Mức tiếc nuối là thước đo phân tích của bài, không phải khẳng định người chơi chắc chắn có cảm xúc tiếc nuối đúng bằng số điểm này.

### 5.3. Biết ngữ cảnh trước khi chọn làm đổi không gian chiến thuật

Nếu trò chơi công bố loại luống trước lựa chọn, chính sách “`sweep` khi mở, `precise` khi có gió hoặc dày” cho các giá trị 96, 82, 96. Theo cơ cấu 70/20/10, kỳ vọng là:

\[
0,7\times96+0,2\times82+0,1\times96=93,2.
\]

93,2 không phải điểm của một công cụ mới. Nó là kết quả của một chính sách có thông tin mà mô hình cam kết trước không có. Nếu phải trả phí đổi công cụ, chỉ có thể nhìn một tín hiệu không hoàn hảo hoặc bị giới hạn lượt đổi, cần xây dựng chính sách mới với những ràng buộc ấy.

Sự khác biệt này giúp đặt câu hỏi thiết kế: trò chơi muốn thử kỹ năng đọc tình huống hay kỹ năng quản lý một lựa chọn cam kết? Nếu không làm rõ, nhóm thiết kế có thể gọi hành vi thay công cụ thông minh là “lạm dụng”, trong khi chính giao diện và luật đã khuyến khích nó.

## 6. Hai bẫy của chứng cứ số học

### 6.1. Không có hàng thuần lấn át nhưng có hỗn hợp lấn át

Xem một ví dụ độc lập, không cộng các điểm này vào nhà kính ở mục trước:

| Phương án | Ngữ cảnh a | Ngữ cảnh b |
|---|---:|---:|
| left | 10 | 0 |
| right | 0 | 10 |
| middle | 4 | 4 |

Không hàng thuần nào vượt trội `middle`: `left` thua ở b, `right` thua ở a. Tuy nhiên, nếu được ngẫu nhiên chọn `left` hoặc `right` với xác suất 50/50 trước khi biết ngữ cảnh, vector điểm kỳ vọng là [5,5], lớn hơn [4,4] ở cả hai cột.

Đây là một chứng cứ về lợi ích kỳ vọng khi ngẫu nhiên hóa được phép. Nó **không** bảo đảm điểm từng vòng: hỗn hợp vẫn có thể cho 0 trong một vòng, còn `middle` luôn cho 4. Với mục tiêu bảo đảm một ngưỡng trong từng vòng hoặc với chi phí chuyển kế hoạch, kết luận sử dụng thực tế có thể khác.

Không nên hiểu “hỗn hợp” là dùng nửa công cụ A và nửa công cụ B trong cùng vòng. Ví dụ ở đây là chọn một phương án cho mỗi vòng theo một phân phối đã cố định trước ngữ cảnh. Thực hiện đồng thời hai phương án chỉ tương đương phép lấy trung bình khi luật thực sự tuyến tính và không có tương tác.

### 6.2. Tìm trên lưới có thể xác nhận một chứng cứ, không chứng minh vắng mặt

Chương trình sẽ thử hỗn hợp hai phương án ở các trọng số `k/steps`. Với `steps=10`, nó tìm được 50/50 trong ví dụ trên. Với `steps=1`, nó chỉ thử 0/100 và 100/0, nên trả `NOT_FOUND_ON_GRID`.

Một ví dụ hẹp hơn có `middle=[6,3]`. Hỗn hợp `left/right` lấn át nghiêm ngặt khi trọng số của `left` nằm trong khoảng mở (0,6; 0,7). Lưới 0/50/100 bỏ sót hoàn toàn; lưới bước 5% tìm được 65/35 với điểm [6,5;3,5].

Vì vậy:

- Có vector hỗn hợp kiểm tra được: chứng cứ hợp lệ trong mô hình và tiêu chí đã khai báo.
- Không tìm thấy trên lưới: chỉ biết bộ tìm kiếm cụ thể chưa tìm được.
- Muốn kết luận không có hỗn hợp bất kỳ: cần một phương pháp đầy đủ hơn, chẳng hạn một bài toán quy hoạch tuyến tính với các ràng buộc đã mô tả đúng.

Ví dụ không cài bộ giải đó. Cũng không dò các hỗn hợp ba hay nhiều phương án. Việc đặt một giới hạn tìm kiếm rõ ràng tốt hơn để một công cụ nhỏ in nhầm chữ “cân bằng”.

### 6.3. Chênh lệch ước lượng không phải một chứng minh chính xác

Điểm [80,80] cao hơn [78,78] trên hai cột. Nếu mỗi ô chỉ biết nằm trong một khoảng bất định:

- A thuộc [78,82] ở mỗi cột.
- B thuộc [76,80] ở mỗi cột.

Ta chưa có chứng cứ rằng mọi giá trị khả dĩ của A đều hơn B: đáy 78 của A không cao hơn đỉnh 80 của B. Một điều kiện đủ bảo thủ để khẳng định vượt trội nghiêm ngặt dưới các khoảng này là đáy A cao hơn đỉnh B ở mọi cột.

Các khoảng được cho trong bài chỉ là tập giá trị giả định, **không phải khoảng tin cậy thống kê**. Không tự gắn nhãn “95%” vào chúng. Đối với dữ liệu thật, còn phải xét cách lấy mẫu, phụ thuộc giữa lượt chơi, sai số đo và miền chưa được quan sát.

Chương trình dùng điểm nguyên hữu hạn, so sánh đúng theo giá trị đã nhập. Nó không thêm một epsilon tùy ý để biến hòa thành thắng. Khi dữ liệu nguồn là số gần đúng, cần chính sách về độ phân giải hoặc bất định ở tầng dữ liệu, rồi ghi lại chính sách đó cùng báo cáo.

## 7. Vì sao một lựa chọn ít dùng?

### 7.1. Dựng phễu với một đơn vị cơ hội rõ ràng

Cho một công cụ cụ thể, định nghĩa một “cơ hội” là cửa sổ chọn công cụ đầu vòng, khi công cụ đã mở khóa, đủ tài nguyên và hợp lệ theo luật. Mỗi cửa sổ chỉ tính một lần cho công cụ ấy:

1. `eligible`: thỏa điều kiện cơ học để lựa chọn.
2. `offered`: công cụ được đưa vào bề mặt lựa chọn theo hợp đồng trình bày của phiên.
3. `selected`: người chơi phát ra ý định chọn.
4. `started`: luật chơi chấp nhận bắt đầu với công cụ đó.
5. `resolved`: đã có kết quả đạt/không đạt ngưỡng theo cùng cửa sổ thời hạn.
6. `successes`: số kết quả đạt ngưỡng trong các kết quả đã xác định.

Với hợp đồng này, các tập lồng nhau. “Đã mở bảng trợ giúp” không nhất thiết nằm giữa `offered` và `selected`: người có kinh nghiệm có thể chọn mà không mở trợ giúp. Nếu muốn đo trợ giúp, giữ nó làm một nhánh khác, không ép thành giai đoạn bắt buộc của phễu.

Ví dụ tổng hợp riêng của một công cụ:

| Đếm | Giá trị |
|---|---:|
| eligible | 1.000 |
| offered | 200 |
| selected | 40 |
| started | 38 |
| resolved | 35 |
| successes | 21 |

Ta có:

- Được đưa ra lựa chọn: 200/1.000 = 20%.
- Được chọn trong những cơ hội đã đưa ra: 40/200 = 20%.
- Bắt đầu thành công sau ý định chọn: 38/40 = 95%.
- Đạt ngưỡng trong kết quả đã biết: 21/35 = 60%.
- Còn 3 lượt bắt đầu chưa biết kết quả.

Nếu chỉ báo “40/1.000 = 4% nên công cụ yếu”, ta bỏ qua rào cản được đưa ra lựa chọn và chất lượng bắt đầu. Mẫu số `eligible` của từng công cụ cũng không tự động tạo thành một tổng thị phần: cùng một cửa sổ có thể đủ điều kiện cho nhiều công cụ. Muốn tính thị phần lựa chọn, cần tập cửa sổ chung và quy tắc đếm lựa chọn loại trừ nhau.

### 7.2. Đừng giấu kết quả chưa biết

Với 38 lượt đã bắt đầu, 21 lượt đạt ngưỡng và 3 lượt chưa xác định, tỷ lệ đạt trong tất cả lượt bắt đầu có thể nằm từ:

\[
21/38\approx55,26\%
\]

đến:

\[
(21+3)/38\approx63,16\%.
\]

Đây là cận số học trong đó mỗi lượt chưa biết cuối cùng có một kết quả nhị phân. Không phải khoảng tin cậy và không thay thế quy trình thu hồi dữ liệu. Nếu thời hạn đánh giá chưa đóng, phải chờ đóng hoặc báo rõ trạng thái đang chờ; không gọi chúng là thất bại chỉ vì chưa thấy sự kiện.

Nếu lỗi khởi động chỉ xảy ra trên một thiết bị, nên sửa lỗi thực thi hoặc cách hiển thị từ chối, không tăng điểm. Nếu 80% cơ hội chưa đưa công cụ lên bề mặt có thể tìm được, hãy kiểm tra điều hướng, nhãn, trạng thái vô hiệu và quyền mở khóa trước khi chỉnh số liệu sức mạnh.

### 7.3. Tự chọn nhóm có thể đảo dấu kết luận

Dữ liệu tiếp theo là một ví dụ quan sát tổng hợp độc lập. Nó đo “đạt ngưỡng trong lượt đã bắt đầu”, không phải điểm bảng cơ học. Mọi lượt trong ví dụ đã có kết quả:

| Nhóm kinh nghiệm trước lượt | steady đạt/bắt đầu | precise đạt/bắt đầu |
|---|---:|---:|
| Mới | 45/100 = 45% | 8/20 = 40% |
| Quay lại | 19/20 = 95% | 90/100 = 90% |
| Gộp | 64/120 ≈ 53,33% | 98/120 ≈ 81,67% |

Nhìn tổng gộp, `precise` có vẻ tốt hơn rất nhiều. Nhưng trong từng nhóm đã khai báo, nó thấp hơn `steady` 5 điểm phần trăm. Mẫu của `precise` chủ yếu là người quay lại, trong khi mẫu của `steady` chủ yếu là người mới.

Nếu chỉ để minh họa, ta dùng một cơ cấu mục tiêu 50% mới và 50% quay lại:

- `steady`: 0,5×45% + 0,5×95% = 70%.
- `precise`: 0,5×40% + 0,5×90% = 65%.

Đây là chuẩn hóa mô tả về cùng cơ cấu, không chứng minh nguyên nhân. Những người tự chọn hai công cụ trong cùng nhóm kinh nghiệm vẫn có thể khác về bản đồ, kỹ năng cụ thể, thiết bị hoặc mức mệt. Cơ cấu 50/50 ở đây là giả định giảng dạy, không phải lưu lượng của trò chơi có thật.

Một phép thử thực tế có thể chặn theo các yếu tố đã biết trước như kinh nghiệm, rồi phân ngẫu nhiên điều kiện trong mỗi khối nếu phù hợp với câu hỏi và quyền lựa chọn của người tham gia. [Hướng dẫn thiết kế khối ngẫu nhiên của NIST](https://www.itl.nist.gov/div898/handbook/pri/section3/pri332.htm) giải thích nguyên tắc kiểm soát nguồn biến thiên bằng khối. Không lựa chọn nhóm phân tích sau khi nhìn thấy kết quả chỉ để tạo một câu chuyện thuận lợi.

### 7.4. Một cây chẩn đoán hữu ích hơn nút “tăng sức mạnh”

```mermaid
flowchart TD
    A["Tỷ lệ sử dụng thấp"] --> B{"Cơ hội và mẫu số hợp lệ?"}
    B -->|"Không"| C["Sửa hợp đồng hoặc dữ liệu"]
    B -->|"Có"| D{"Đủ điều kiện nhưng không được đưa ra?"}
    D -->|"Có"| E["Kiểm tra mở khóa, trình bày và điều hướng"]
    D -->|"Không"| F{"Chọn nhưng không bắt đầu?"}
    F -->|"Có"| G["Tái hiện lỗi hoặc từ chối của luật"]
    F -->|"Không"| H{"Đã hiểu vai trò và thực thi được?"}
    H -->|"Chưa biết"| I["Thử nhiệm vụ nhận biết và thao tác"]
    H -->|"Có"| J["So sánh cơ học theo ngữ cảnh"]
    J --> K{"Có chứng cứ lấn át?"}
    K -->|"Có"| L["Sửa lỗi hoặc thiết kế lại vai trò"]
    K -->|"Không"| M["Kiểm tra tần suất ngữ cảnh và sở thích"]
    C --> N["Đo lại trên hợp đồng cố định"]
    E --> N
    G --> N
    I --> N
    L --> N
    M --> N
```

“Đã đưa ra” chỉ là chứng cứ trình bày theo hệ thống; nó chưa chứng minh người chơi nhìn, đọc hoặc hiểu. Vì vậy, nhánh nhận biết cần một nhiệm vụ quan sát có giới hạn, không chỉ tăng số lần hiện tooltip rồi kết luận học xong.

## 8. Chương trình phân tích hữu hạn chạy được

### 8.1. Đầu vào, đầu ra và những điều chương trình không làm

Lưu khối JavaScript bên dưới thành `strategy-audit.cjs` trên môi trường học của bạn, rồi chạy `node strategy-audit.cjs`. Không cần cài gói. Mã chỉ tính trong bộ nhớ, không đọc dữ liệu người dùng, không gọi mạng, không điều khiển engine và không ghi tệp.

Chương trình nhận những đối tượng được tạo trong mã:

- Bảng chiến thuật × ngữ cảnh với điểm nguyên.
- Trọng số ngữ cảnh theo phần trên 10.000, tổng đúng 10.000.
- Một phễu tổng hợp của một công cụ trong một cửa sổ đã chốt.
- Các ô tổng hợp riêng theo công cụ và nhóm kinh nghiệm.
- Giới hạn số bước của bộ tìm hỗn hợp hai phương án.

Nó xuất chứng cứ lấn át từng cặp, đường biên thuần, phương án vượt trội nghiêm ngặt toàn tập, điểm kỳ vọng, rủi ro theo bảng, chứng cứ hỗn hợp tìm thấy và các tỷ lệ có mẫu số rõ ràng. Không có hàm tự tăng/giảm chỉ số hoặc tự tuyên bố trò chơi đã cân bằng.

Các giới hạn chủ động:

| Đầu vào | Giới hạn | Lý do |
|---|---:|---|
| Số chiến thuật | 2–12 | Duyệt toàn bộ từng cặp trong bài học |
| Số ngữ cảnh | 1–8 | Giữ được bảng phản ví dụ đọc bằng tay |
| Điểm | Số nguyên từ −1.000.000 đến 1.000.000 | So sánh trực tiếp, không giả vờ xử lý số đo liên tục |
| Trọng số | Số nguyên 0–10.000, tổng 10.000 | Tách kiểm tra phân phối khỏi làm tròn hiển thị |
| Lưới hỗn hợp | 1–100 bước | Có giới hạn rõ ràng, không phải bộ giải đầy đủ |
| Số ô quan sát gửi vào | Tối đa 1.000 | Giới hạn dữ liệu đầu vào minh họa |
| Mỗi bộ đếm | 0–1.000.000 | Giữ tổng và phép nhân trong miền số an toàn |

`Number.isSafeInteger` chỉ xác nhận đặc tính biểu diễn của giá trị, không xác nhận một lượt đã được thu thập đúng. Các phép nhân trong mô hình cũng được giới hạn để không đi ra ngoài miền nguyên an toàn của JavaScript. Khi chuyển sang đơn vị có phần lẻ, phải quyết định độ phân giải cố định hoặc cách xử lý sai số; không chỉ xóa kiểm tra số nguyên.

Mã nhận các đối tượng nhỏ, do chính bài tạo ra và không có getter hay hành vi tùy biến. Nó không phải bộ nhập JSON được gia cố cho nguồn không tin cậy, không kiểm tra mọi thuộc tính lạ và không xử lý toàn bộ rủi ro đồng bộ dữ liệu. Bộ tích hợp thực tế cần lớp nhập liệu và hợp đồng phiên bản của chính nó.

### 8.2. Mã nguồn


```javascript
"use strict";

// node strategy-audit.cjs -- no packages, network, storage or engine.
let checks = 0;
function check(ok, message) {
  checks++;
  if (!ok) throw new Error("CHECK: " + message);
}
function equal(actual, expected, message) {
  check(JSON.stringify(actual) === JSON.stringify(expected), message);
}
function near(actual, expected, message) {
  check(Math.abs(actual - expected) <= 1e-9, message);
}
function mustThrow(fn, message) {
  let failed = false;
  try { fn(); } catch { failed = true; }
  check(failed, message);
}
function requireThat(ok, message) {
  if (!ok) throw new Error(message);
}
function integer(n, min, max, name) {
  requireThat(Number.isSafeInteger(n) && n >= min && n <= max, name);
}
function id(value) {
  requireThat(typeof value === "string" &&
    /^[a-z][a-z0-9-]{0,31}$/.test(value), "invalid id");
  return value;
}
function uniqueIds(values, min, max) {
  requireThat(Array.isArray(values) &&
    values.length >= min && values.length <= max, "id count");
  const copy = values.map(id);
  requireThat(new Set(copy).size === copy.length, "duplicate id");
  return Object.freeze(copy);
}
function model(strategyIds, contextIds, payoffRows) {
  const strategies = uniqueIds(strategyIds, 2, 12);
  const contexts = uniqueIds(contextIds, 1, 8);
  requireThat(Array.isArray(payoffRows) &&
    payoffRows.length === strategies.length, "row count");
  const payoff = payoffRows.map(row => {
    requireThat(Array.isArray(row) &&
      row.length === contexts.length, "column count");
    const copy = row.map(v => {
      integer(v, -1000000, 1000000, "payoff integer");
      return v;
    });
    return Object.freeze(copy);
  });
  return Object.freeze({strategies, contexts, payoff: Object.freeze(payoff)});
}
function relation(a, b) {
  requireThat(Array.isArray(a) && Array.isArray(b) &&
    a.length > 0 && a.length === b.length, "vector shape");
  for (const v of a.concat(b)) integer(v, -2000000000, 2000000000, "vector value");
  let positive = 0, negative = 0;
  for (let i = 0; i < a.length; i++) {
    if (a[i] > b[i]) positive++;
    if (a[i] < b[i]) negative++;
  }
  if (!positive && !negative) return "equal";
  if (negative) return "not-dominating";
  return positive === a.length ? "strict" : "weak";
}
function audit(m) {
  const pairs = [];
  const isDominated = new Set();
  const strictDominants = [];
  for (let i = 0; i < m.strategies.length; i++) {
    let strictAgainstAll = true;
    for (let j = 0; j < m.strategies.length; j++) {
      if (i === j) continue;
      const r = relation(m.payoff[i], m.payoff[j]);
      if (r === "strict" || r === "weak") {
        pairs.push({better: m.strategies[i], worse: m.strategies[j], kind: r});
        isDominated.add(m.strategies[j]);
      }
      if (r !== "strict") strictAgainstAll = false;
    }
    if (strictAgainstAll) strictDominants.push(m.strategies[i]);
  }
  return {
    pairs,
    pureFrontier: m.strategies.filter(s => !isDominated.has(s)),
    strictDominants
  };
}
function weights(ws, count) {
  requireThat(Array.isArray(ws) && ws.length === count, "weight shape");
  const copy = ws.map(w => { integer(w, 0, 10000, "weight"); return w; });
  requireThat(copy.reduce((a, b) => a + b, 0) === 10000, "weight sum");
  return copy;
}
function evaluate(m, rawWeights) {
  const ws = weights(rawWeights, m.contexts.length);
  const oracle = m.contexts.map((_, c) => Math.max(...m.payoff.map(r => r[c])));
  return m.strategies.map((strategy, s) => {
    const row = m.payoff[s];
    const regret = row.map((v, c) => oracle[c] - v);
    return {
      strategy,
      expected: row.reduce((sum, v, c) => sum + v * ws[c], 0) / 10000,
      worst: Math.min(...row),
      maxRegret: Math.max(...regret)
    };
  });
}
// A witness finder, NOT a complete mixed-strategy solver.
// Enumerate mixtures of two alternatives at weights k/steps.
function pairMixtureWitness(m, targetId, steps) {
  id(targetId);
  integer(steps, 1, 100, "steps");
  const target = m.strategies.indexOf(targetId);
  requireThat(target >= 0, "unknown target");
  const others = m.strategies.map((_, i) => i).filter(i => i !== target);
  for (let ai = 0; ai < others.length; ai++) {
    for (let bi = ai + 1; bi < others.length; bi++) {
      const a = others[ai], b = others[bi];
      for (let k = 0; k <= steps; k++) {
        const numerator = m.contexts.map((_, c) =>
          k * m.payoff[a][c] + (steps - k) * m.payoff[b][c]);
        if (numerator.every((v, c) => v > steps * m.payoff[target][c])) {
          return {
            status: "WITNESS",
            a: m.strategies[a], b: m.strategies[b],
            k, steps, payoff: numerator.map(v => v / steps)
          };
        }
      }
    }
  }
  return {status: "NOT_FOUND_ON_GRID"};
}
function intervalStrict(lowerA, upperA, lowerB, upperB) {
  const arrays = [lowerA, upperA, lowerB, upperB];
  requireThat(arrays.every(a => Array.isArray(a) &&
    a.length === lowerA.length) && lowerA.length > 0, "interval shape");
  for (let i = 0; i < lowerA.length; i++) {
    for (const a of arrays) integer(a[i], -1000000, 1000000, "interval value");
    requireThat(lowerA[i] <= upperA[i] && lowerB[i] <= upperB[i],
      "reversed interval");
  }
  return lowerA.every((v, i) => v > upperB[i]);
}
// Each aggregate belongs to ONE option and ONE fixed opportunity window.
function funnel(raw) {
  const fields = ["eligible", "offered", "selected", "started", "resolved", "successes"];
  const x = {};
  for (const field of fields) {
    integer(raw[field], 0, 1000000, "funnel " + field);
    x[field] = raw[field];
  }
  for (let i = 1; i < fields.length; i++) {
    requireThat(x[fields[i]] <= x[fields[i - 1]], "funnel nesting");
  }
  const ratio = (a, b) => b === 0 ? null : a / b;
  return {
    offeredAmongEligible: ratio(x.offered, x.eligible),
    selectedAmongOffered: ratio(x.selected, x.offered),
    startedAmongSelected: ratio(x.started, x.selected),
    successAmongResolved: ratio(x.successes, x.resolved),
    unresolved: x.started - x.resolved,
    successLowerAmongStarted: ratio(x.successes, x.started),
    successUpperAmongStarted: ratio(x.successes + x.started - x.resolved, x.started)
  };
}
function cohortRows(raw) {
  requireThat(Array.isArray(raw) && raw.length <= 1000, "cohort bound");
  const seen = new Map();
  const out = [];
  for (const r of raw) {
    id(r.cellId); id(r.strategy); id(r.stratum);
    integer(r.starts, 0, 1000000, "starts");
    integer(r.resolved, 0, r.starts, "resolved");
    integer(r.successes, 0, r.resolved, "successes");
    const copy = {
      cellId: r.cellId, strategy: r.strategy, stratum: r.stratum,
      starts: r.starts, resolved: r.resolved, successes: r.successes
    };
    const signature = JSON.stringify(copy);
    if (seen.has(r.cellId)) {
      requireThat(seen.get(r.cellId) === signature, "conflicting duplicate");
      continue;
    }
    seen.set(r.cellId, signature);
    out.push(Object.freeze(copy));
  }
  const cells = new Set();
  for (const r of out) {
    const key = r.strategy + "|" + r.stratum;
    requireThat(!cells.has(key), "two aggregates for same cell");
    cells.add(key);
  }
  return Object.freeze(out);
}
function pooled(rows, strategy) {
  id(strategy);
  const chosen = rows.filter(r => r.strategy === strategy);
  requireThat(chosen.length > 0, "missing strategy");
  const starts = chosen.reduce((sum, r) => sum + r.starts, 0);
  const resolved = chosen.reduce((sum, r) => sum + r.resolved, 0);
  const successes = chosen.reduce((sum, r) => sum + r.successes, 0);
  requireThat(resolved === starts, "unresolved cells: report bounds separately");
  return starts === 0 ? null : successes / starts;
}
function standardized(rows, strategy, strata, rawWeights) {
  const ids = uniqueIds(strata, 1, 8);
  const ws = weights(rawWeights, ids.length);
  id(strategy);
  let rate = 0;
  for (let i = 0; i < ids.length; i++) {
    const r = rows.find(x => x.strategy === strategy && x.stratum === ids[i]);
    requireThat(r && r.starts > 0 && r.starts === r.resolved,
      "missing or unresolved stratum");
    rate += ws[i] * r.successes / r.starts / 10000;
  }
  return rate;
}
const base = model(
  ["steady", "sweep", "precise", "cart"],
  ["open", "wind", "dense"],
  [[78,78,78], [96,68,48], [54,82,96], [72,66,46]]
);
const broken = model(
  base.strategies.slice(), base.contexts.slice(),
  [[78,78,78], [102,84,100], [54,82,96], [72,66,46]]
);
const mixed = model(["left", "right", "middle"], ["a", "b"],
  [[10,0], [0,10], [4,4]]);
equal(audit(base).pairs, [
  {better:"steady", worse:"cart", kind:"strict"},
  {better:"sweep", worse:"cart", kind:"strict"}
], "base dominance");
equal(audit(base).pureFrontier, ["steady", "sweep", "precise"], "frontier");
equal(audit(base).strictDominants, [], "no base dominant");
equal(audit(broken).strictDominants, ["sweep"], "bug invalidates options");
equal(relation([78,78,78], [78,78,70]), "weak", "weak requires one gain");
equal(relation([5,5], [5,5]), "equal", "equality not dominance");
equal(relation([10,0], [0,10]), "not-dominating", "tradeoff");
equal(audit(mixed).pairs, [], "no pure certificate");
equal(pairMixtureWitness(mixed, "middle", 10), {
  status:"WITNESS", a:"left", b:"right", k:5, steps:10, payoff:[5,5]
}, "mixture witness");
equal(pairMixtureWitness(mixed, "middle", 1).status,
  "NOT_FOUND_ON_GRID", "missed mixture is not proof");
const narrow = model(["left","right","middle"], ["a","b"],
  [[10,0], [0,10], [6,3]]);
equal(pairMixtureWitness(narrow,"middle",2).status,
  "NOT_FOUND_ON_GRID", "coarse grid misses open interval");
equal(pairMixtureWitness(narrow,"middle",20).payoff,
  [6.5,3.5], "finer grid finds witness");
const dry = evaluate(base, [7000,2000,1000]);
const dense = evaluate(base, [2000,4000,4000]);
near(dry[0].expected,78,"steady expectation");
near(dry[1].expected,85.6,"dry sweep expectation");
near(dry[2].expected,63.8,"dry precise expectation");
near(dry[3].expected,68.2,"dry cart expectation");
near(dense[1].expected,65.6,"dense sweep expectation");
near(dense[2].expected,82,"dense precise expectation");
equal(dry.map(r => r.worst),[78,48,54,46],"worst");
equal(dry.map(r => r.maxRegret),[18,48,42,50],"max regret");
check(!intervalStrict([78,78],[82,82],[76,76],[80,80]),
  "point-estimate gain not robust certificate");
check(intervalStrict([81,81],[83,83],[76,76],[80,80]),
  "separated intervals");
const funnelInput = {
  eligible:1000, offered:200, selected:40, started:38, resolved:35, successes:21
};
const f = funnel(funnelInput);
near(f.offeredAmongEligible,0.2,"availability surface");
near(f.selectedAmongOffered,0.2,"conditional adoption");
near(f.startedAmongSelected,0.95,"startup reliability");
near(f.successAmongResolved,0.6,"resolved denominator");
near(f.successLowerAmongStarted,21/38,"unknown lower");
near(f.successUpperAmongStarted,24/38,"unknown upper");
equal(f.unresolved,3,"unknown count");
const emptyFunnel = funnel({
  eligible:0,offered:0,selected:0,started:0,resolved:0,successes:0
});
equal(emptyFunnel.successAmongResolved,null,"zero not failure");
const rawRows = [
  {cellId:"s-new",strategy:"steady",stratum:"new",starts:100,resolved:100,successes:45},
  {cellId:"s-return",strategy:"steady",stratum:"return",starts:20,resolved:20,successes:19},
  {cellId:"p-new",strategy:"precise",stratum:"new",starts:20,resolved:20,successes:8},
  {cellId:"p-return",strategy:"precise",stratum:"return",starts:100,resolved:100,successes:90}
];
const rows = cohortRows(rawRows);
near(pooled(rows,"steady"),64/120,"pooled steady");
near(pooled(rows,"precise"),98/120,"pooled precise");
near(standardized(rows,"steady",["new","return"],[5000,5000]),0.7,"standard steady");
near(standardized(rows,"precise",["new","return"],[5000,5000]),0.65,"standard precise");
equal(cohortRows(rawRows.concat(rawRows)).length,4,"identical snapshot dedup");
const before = JSON.stringify(rawRows);
cohortRows(rawRows);
equal(JSON.stringify(rawRows),before,"input not mutated");
mustThrow(()=>cohortRows(rawRows.concat([{...rawRows[0],successes:44}])),
  "conflicting duplicate");
mustThrow(()=>cohortRows(rawRows.concat([{...rawRows[0],cellId:"s-new-extra"}])),
  "same cell under second id");
mustThrow(()=>standardized(rows,"steady",["new","missing"],[5000,5000]),
  "no imputed missing stratum");
mustThrow(()=>pooled(cohortRows([{...rawRows[0],resolved:90}]),"steady"),
  "unknown not silently dropped");
mustThrow(()=>model(["a","a"],["c"],[[1],[2]]),"duplicate strategy");
mustThrow(()=>model(["a","b"],["c"],[[NaN],[2]]),"nonfinite payoff");
mustThrow(()=>model(["a","b"],["c"],[[1.5],[2]]),"fractional payoff");
mustThrow(()=>model(["a","b"],["c"],[[1,2],[2]]),"ragged matrix");
mustThrow(()=>evaluate(base,[7000,2000,999]),"weights sum");
mustThrow(()=>evaluate(base,[7000,-1,3001]),"negative weight");
mustThrow(()=>pairMixtureWitness(base,"missing",10),"unknown id");
mustThrow(()=>pairMixtureWitness(base,"cart",101),"unbounded grid");
mustThrow(()=>funnel({...funnelInput,selected:201}),"bad nesting");
mustThrow(()=>funnel({...funnelInput,successes:36}),"bad success count");
mustThrow(()=>intervalStrict([5],[4],[1],[2]),"inverted interval");
const mutable = [[1],[0]];
const frozen = model(["a","b"],["c"],mutable);
mutable[0][0] = -999;
equal(frozen.payoff[0][0],1,"owned copy");
mustThrow(()=>{frozen.payoff[0][0]=999;},"frozen inner row");
// Exhaustive bounded oracle: all two-context vectors with values -2..2.
for(let a=-2;a<=2;a++) for(let b=-2;b<=2;b++)
for(let c=-2;c<=2;c++) for(let d=-2;d<=2;d++){
  const x=[a,b], y=[c,d];
  const expected = a===c && b===d ? "equal" :
    a>c && b>d ? "strict" :
    a>=c && b>=d && (a>c || b>d) ? "weak" : "not-dominating";
  equal(relation(x,y),expected,"relation oracle");
  if(relation(x,y)==="strict"){
    check(relation(y,x)==="not-dominating","no strict reverse");
    for(let w=0;w<=10;w++){
      check(w*a+(10-w)*b > w*c+(10-w)*d,"all sampled mixtures");
    }
  }
}
console.log(JSON.stringify({
  checks,
  pureFrontier:audit(base).pureFrontier,
  brokenDominants:audit(broken).strictDominants,
  dryExpected:dry.map(r=>r.expected),
  denseExpected:dense.map(r=>r.expected),
  maxRegret:dry.map(r=>r.maxRegret),
  mixture:pairMixtureWitness(mixed,"middle",10),
  funnel:{
    offered: f.offeredAmongEligible,
    selectedGivenOffered: f.selectedAmongOffered,
    unresolved:f.unresolved,
    startedSuccessBounds:[
      Number(f.successLowerAmongStarted.toFixed(6)),
      Number(f.successUpperAmongStarted.toFixed(6))
    ]
  },
  observed:{
    steady:Number(pooled(rows,"steady").toFixed(6)),
    precise:Number(pooled(rows,"precise").toFixed(6))
  },
  standardized50:{
    steady:standardized(rows,"steady",["new","return"],[5000,5000]),
    precise:standardized(rows,"precise",["new","return"],[5000,5000])
  }
},null,2));

```

### 8.3. Đọc kết quả đúng phạm vi

Kết quả mong đợi của chương trình:

```json
{
  "checks": 1878,
  "pureFrontier": [
    "steady",
    "sweep",
    "precise"
  ],
  "brokenDominants": [
    "sweep"
  ],
  "dryExpected": [
    78,
    85.6,
    63.8,
    68.2
  ],
  "denseExpected": [
    78,
    65.6,
    82,
    59.2
  ],
  "maxRegret": [
    18,
    48,
    42,
    50
  ],
  "mixture": {
    "status": "WITNESS",
    "a": "left",
    "b": "right",
    "k": 5,
    "steps": 10,
    "payoff": [
      5,
      5
    ]
  },
  "funnel": {
    "offered": 0.2,
    "selectedGivenOffered": 0.2,
    "unresolved": 3,
    "startedSuccessBounds": [
      0.552632,
      0.631579
    ]
  },
  "observed": {
    "steady": 0.533333,
    "precise": 0.816667
  },
  "standardized50": {
    "steady": 0.7,
    "precise": 0.65
  }
}
```

Số `checks` đếm các lời khẳng định được thực thi trong bộ thử của ví dụ. Nó không phải số người chơi, số trận thật, số lỗi đã loại khỏi sản phẩm hay phép đo hiệu năng.

Những dòng quan trọng:

- `pureFrontier` còn `steady/sweep/precise`; `cart` không nằm trên đường biên thuần.
- `brokenDominants` chỉ ra `sweep` của bảng có lỗi vượt trội nghiêm ngặt toàn bộ tập.
- Đổi trọng số ngữ cảnh làm `sweep` và `precise` đổi thứ tự kỳ vọng.
- `maxRegret` cho thấy `steady` giảm được mức bỏ lỡ lớn nhất trong bảng.
- `mixture` cung cấp một vector [5,5] có thể đối chiếu trực tiếp, không chỉ một nhãn “đã tìm thấy”.
- `unresolved=3` được giữ lại trong báo cáo; không âm thầm loại khỏi mẫu số.
- Tỷ lệ quan sát gộp và tỷ lệ chuẩn hóa mô tả hai cơ cấu nhóm khác nhau.

Nếu một điều kiện kiểm tra hỏng, chương trình ném lỗi thay vì tiếp tục in báo cáo trông có vẻ hợp lệ. Vì toàn bộ bộ phân tích là hàm thuần trên dữ liệu nhỏ, lỗi dữ liệu không làm thay đổi một tài khoản hay bảng điểm đang chạy.

### 8.4. Bốn lựa chọn triển khai đáng chú ý

**Sao chép rồi đóng băng bảng điểm.** Nếu mã bên ngoài đổi một hàng sau khi đã xuất kết luận, chứng cứ không còn gắn với đầu vào ban đầu. Hàm `model` giữ bản sao riêng và đóng băng cả các hàng. Đây là cách giữ tính nhất quán trong tiến trình JavaScript, không phải bảo mật hay chữ ký chống gian lận.

**So sánh các cột trực tiếp.** Không sort theo điểm trung bình rồi loại mọi hàng phía dưới. Hàm `relation` phải đi qua tất cả cột; một cột thấp hơn là đủ trả `not-dominating`. Điều này giữ được chứng cứ phản bác mà cách xếp hạng một số thường làm mất.

**Giữ chứng cứ của hỗn hợp.** Bộ tìm trả hai ID, tử số trọng số, số bước và vector kỳ vọng. Người đọc có thể nhân lại từng cột. Khi không tìm thấy, mã dùng nhãn hẹp `NOT_FOUND_ON_GRID`, không dùng “không có cách lấn át”.

**Từ chối ô quan sát mâu thuẫn.** `cohortRows` chấp nhận lặp lại cùng một snapshot ô nếu nội dung giống hệt; cùng `cellId` nhưng số liệu khác bị từ chối. Hai ID khác nhau cho cùng chiến thuật × nhóm cũng bị từ chối vì ví dụ không có hợp đồng cộng nhiều phân vùng. Đây là chống đếm hai lần trong phạm vi một lần gọi, không phải xử lý cập nhật tổng hợp có revision.

Nếu muốn nhận snapshot mới của cùng ô, cần thêm phiên bản và quy tắc thay thế rõ ràng. Không được dùng nhánh “bỏ duplicate” để bỏ một lần sửa số liệu hợp lệ, cũng không cộng snapshot tích lũy mới vào snapshot tích lũy cũ.

### 8.5. Những biên đã được thử và những biên chưa được chứng minh

Bộ thử duyệt tất cả 625 cặp vector hai chiều có thành phần trong −2..2, đối chiếu một oracle điều kiện độc lập. Với các cặp nghiêm ngặt, nó kiểm tra thêm tính bất đối xứng và điểm kỳ vọng ở các trọng số thập phân mẫu. Điều đó giúp phát hiện nhầm `>` với `>=`, lỗi bỏ sót cột hoặc lỗi gọi hai hàng bằng nhau là vượt trội.

Đây không phải chứng minh hình thức cho mọi chương trình. Chứng minh tính chất toán học “nếu A lớn hơn B ở mọi cột thì mọi trung bình có trọng số không âm, tổng bằng một cũng lớn hơn” đến từ việc cộng các số chênh lệch dương. Những kiểm thử hữu hạn giúp phát hiện lỗi triển khai của tính chất ấy.

Mã còn thử bảng rách, ID trùng, điểm không hữu hạn, trọng số âm/sai tổng, bộ đếm sai thứ tự, nhóm bị thiếu, kết quả chưa xác định và duplicate xung đột. Nó không:

- Xác nhận bảng điểm khớp hành vi engine.
- Tìm mọi lỗ hổng của một chiến thuật nhiều bước.
- Tự nhận biết bản đồ chưa có trong tập ngữ cảnh.
- Đưa ra khoảng tin cậy hay kiểm định ý nghĩa thống kê.
- Xác nhận người chơi nhận ra mô tả hoặc thao tác được bằng một thiết bị cụ thể.
- Đo thời gian CPU, tốc độ render hay độ trễ điều khiển.
- Chứng minh mọi hỗn hợp nhiều phương án đều đã được khảo sát.

Một bài kiểm tra số học pass là lý do tin phép tính tương ứng hoạt động, không phải lý do bỏ qua quan sát gameplay.

## 9. Đưa bộ phân tích vào vòng lặp phát triển

### 9.1. Tách nguồn sinh kết quả khỏi bộ kết luận

Trong nguyên mẫu nhỏ, điểm của mỗi ô có thể được tính bằng tay. Khi trò chơi lớn hơn, hãy tạo một bộ chạy các tình huống được xác định trước và xuất snapshot kết quả:

- ID bản build và phiên bản bộ luật.
- ID tình huống, trạng thái đầu, loại luống và seed nếu có ngẫu nhiên.
- ID chính sách của bot hoặc cách thực thi theo hợp đồng.
- Điểm cuối do hệ thống luật xác nhận.
- Thời hạn và đồng hồ được dùng.
- Lượt bị hủy, lỗi kỹ thuật và nguyên nhân không có kết quả.

Bộ phân tích không được đọc trạng thái hình ảnh để tự suy ra điểm đã được ghi. Ngược lại, hệ thống ghi điểm không nên được chỉnh chỉ để làm báo cáo lấn át đẹp hơn. Tách hai tầng giúp phát hiện một bảng đã cũ hoặc một kịch bản thực thi biết trước thông tin mà người chơi không có.

Nếu có ngẫu nhiên, nhiều lần chạy cùng seed không tạo thêm quan sát độc lập. Nếu hai công cụ dùng cùng bộ seed để so sánh có ghép cặp, giữ cặp ấy trong phân tích. Không báo hàng nghìn lượt bot với vài bản đồ giống nhau như hàng nghìn kiểu tình huống khác nhau.

### 9.2. Đăng ký miền cần khảo sát, không chỉ miền dễ đạt

Một ma trận kiểm tra ban đầu có thể chia theo:

| Trục | Giá trị minh họa | Câu hỏi |
|---|---|---|
| Loại luống | Mở, gió, dày | Vai trò cơ học thay đổi ra sao? |
| Ngân sách đầu vòng | Đủ, sát ngưỡng | Công cụ có thực sự hợp lệ? |
| Mục tiêu | Tối đa điểm, bảo đảm ngưỡng | Cùng điểm kỳ vọng có ý nghĩa khác không? |
| Thông tin | Chọn trước/sau loại luống | Chính sách được phép khác nhau thế nào? |
| Điều khiển | Bố cục đã hỗ trợ | Có rào cản thao tác không cần thiết? |
| Mức quen thuộc | Mới, đã học, quay lại | Người chơi có biết khi nào dùng? |
| Tổ hợp | Đơn lẻ, được đổi có phí | Tương tác có làm bảng đơn lẻ mất hiệu lực? |

Không nhất thiết nhân tất cả trục thành một phép thử khổng lồ ngay lập tức. Có thể ưu tiên những tổ hợp thiết kế cần bảo đảm. Nhưng phải lưu những tổ hợp chưa chạy, chứ không đổi “chưa chạy” thành “không có vấn đề”.

Đối với một tuyên bố lấn át, phạm vi nên hiện ngay cạnh kết quả: “trong ba loại luống, mọi công cụ hợp lệ, một lần cam kết, điểm sau 60 giây”. Với dữ liệu khác, chạy lại hoặc hạ mức khẳng định.

### 9.3. Nghiên cứu khả năng khám phá không phải ép sử dụng

Để tìm hiểu một công cụ ít dùng, có thể giao một nhiệm vụ trung lập như: “Chọn cách chăm phù hợp khi các cây mọc sát nhau; bạn có thể mở thông tin nếu muốn.” Quan sát người thử có tìm được công cụ, hiểu mô tả và dự đoán được hệ quả hay không.

Tách các mốc:

1. Họ có tiếp cận được bề mặt lựa chọn bằng cách điều khiển của mình?
2. Họ có nhận ra công cụ đang dùng được?
3. Họ có diễn đạt đúng lợi thế và hạn chế của nó?
4. Họ có bắt đầu được hành động?
5. Kết quả có phù hợp với mô tả?
6. Khi được tự chọn tiếp, họ có lý do rõ ràng để dùng hoặc không dùng?

Một hướng dẫn bắt buộc dùng công cụ trong lượt thử chỉ đo được việc thực hiện nhiệm vụ có chỉ dẫn. Không thể lấy tỷ lệ dùng 100% trong lượt ấy làm bằng chứng sức hấp dẫn tự nhiên. Cũng không nên tự động bật chọn công cụ rồi gọi đó là người chơi “đã lựa chọn”.

Trong nghiên cứu thực tế, cần sự đồng ý, quyền dừng và cách thu dữ liệu phù hợp. Người học có thể phân tích log tổng hợp giả lập trước khi lên kế hoạch quan sát; chương trình ở trên không tuyển người và không tiến hành kiểm thử người thật.

### 9.4. Giữ dấu vết thay đổi và bất biến cần bảo vệ

Một phiếu thay đổi có thể ghi:

- Nhận định ban đầu: `precise` ít được chọn trong các cơ hội đã hiển thị.
- Chứng cứ cơ học: dẫn đầu ở `dense`, không bị hàng thuần nào lấn át trong bảng.
- Khoảng trống: chưa biết người mới hiểu biểu tượng `dense` hay không.
- Thay đổi duy nhất: thêm mô tả ngắn “phù hợp cây mọc sát; chậm ở luống mở”.
- Bất biến: bảng điểm, thời hạn, mở khóa và điều kiện thành công không đổi.
- Đo lại: khả năng nhận biết, bắt đầu, lựa chọn tự do sau đó; giữ riêng nhóm và thiết bị.
- Giới hạn: cải thiện nhận biết không đồng nghĩa tăng mức vui hoặc đạt hiệu quả trong mọi bối cảnh.

Nếu thử tăng điểm và đổi hướng dẫn cùng lúc, ta có thể đánh giá cả gói thay đổi nhưng khó biết thành phần nào tạo kết quả. Nếu điều chỉnh cần thiết vì lỗi nghiêm trọng, vẫn có thể làm cả gói; chỉ cần không kể một câu chuyện nhân quả mà thiết kế thử không hỗ trợ.

## 10. Chuyển kết quả thành một quyết định thiết kế

### 10.1. Một bảng quyết định không tự thay người thiết kế

| Tín hiệu | Giả thuyết cần ưu tiên | Việc tiếp theo | Điều chưa được làm |
|---|---|---|---|
| Có chứng cứ lấn át nghiêm ngặt trong mô hình | Vai trò bị mất hoặc lỗi triển khai | Tái hiện và đối chiếu thiết kế | Tăng mọi lựa chọn khác để đuổi theo lỗi |
| Không bị lấn át, chỉ tốt ở ngữ cảnh hiếm | Cơ cấu nội dung làm vai trò ít xuất hiện | Kiểm tra tần suất và tín hiệu ngữ cảnh | Gọi ngay công cụ yếu |
| Đủ điều kiện nhưng ít được đưa ra | Rào cản mở menu, điều hướng hoặc trình bày | Kiểm tra cách tìm công cụ | Tăng điểm để chữa lỗi tìm kiếm |
| Nhiều ý định nhưng ít bắt đầu | Trạng thái từ chối hoặc thao tác không rõ | Kiểm tra guard, chi phí và phản hồi | Tính mọi ý định thành sử dụng thành công |
| Kết quả gộp cao, từng nhóm không cao | Cơ cấu tự chọn hoặc yếu tố gây nhiễu | Báo riêng nhóm và chuẩn hóa mô tả | Tuyên bố nguyên nhân từ số gộp |
| Nhiều người dùng, kết quả vừa phải | Dễ học, dễ tiếp cận hoặc mặc định tốt | Giữ ưu điểm, kiểm tra mục tiêu thiết kế | Ép hạ dùng chỉ để đều tỷ lệ |
| Thấp ở cả nhận biết lẫn thực thi | Có thể tồn tại nhiều rào cản | Tách thử từng hợp đồng | Tìm một thay đổi điểm duy nhất cho mọi vấn đề |

[Bài viết gốc về chi phí và lợi ích của Ian Schreiber](https://gamebalanceconcepts.wordpress.com/2010/07/21/level-3-transitive-mechanics-and-cost-curves/) nhắc một điểm hữu ích: hạn chế và chi phí không chỉ là giá mua. Trong nguyên mẫu của mình, vẫn phải liệt kê rõ thứ đang được giữ lại. Nếu bản sắc `precise` là thao tác có chủ đích với lợi thế ở luống dày, tăng toàn bộ tốc độ có thể xóa vai trò thay vì làm vai trò rõ hơn.

### 10.2. “Nerf” và “buff” không phải hai đáp án duy nhất

Một thay đổi có thể nằm ở:

- **Luật:** chặn đếm điểm trùng, sửa thời gian hồi hoặc tiêu hao bị bỏ qua.
- **Thông số:** đổi một số có đơn vị và một giả thuyết rõ.
- **Không gian nội dung:** tạo thêm tình huống mà lựa chọn được thiết kế để giải quyết.
- **Thông tin:** mô tả đúng ngữ cảnh, chi phí và điều kiện.
- **Điều khiển:** bỏ thao tác thừa hoặc hỗ trợ cách nhập tương đương.
- **Tổ chức tập lựa chọn:** gộp các phương án trùng hoặc truyền đạt nâng cấp có chủ đích.
- **Dữ liệu đo:** sửa sự kiện và mẫu số trước khi tác động gameplay.

Mỗi loại có phép kiểm tra riêng. Đổi thông số cần kiểm tra lại quan hệ lấn át và các ràng buộc tài nguyên. Đổi điều khiển cần kiểm tra thực thi trên thiết bị hỗ trợ. Đổi nội dung cần xem đường đi, tiến trình và cơ cấu nhiệm vụ. Không dùng một bộ test JavaScript trên bảng điểm để thay tất cả các kiểm tra ấy.

### 10.3. Đừng tối ưu thị phần tới mức xóa lựa chọn

Không có quy luật rằng bốn công cụ phải được dùng đúng 25% mỗi công cụ. Nếu một công cụ là lựa chọn khởi đầu ổn định, thị phần cao có thể phù hợp. Nếu một công cụ dành cho một mục tiêu tự nguyện hiếm, tỷ lệ thấp có thể chấp nhận được. Điều cần theo dõi là người chơi có thể nhận ra và dùng một phương án phù hợp với mục tiêu của họ, không phải bảng tròn có màu đều.

Tăng điểm một công cụ chỉ để kéo thị phần có thể tạo một bắt buộc mới: người chơi dùng nó dù không thích thao tác hoặc phong cách. Một báo cáo cân bằng tốt nên ghi cả chi phí lựa chọn, mức rõ của đánh đổi và chất lượng phương án thay thế. Nó không xem sự đa dạng thẩm mỹ trên số liệu là bằng chứng trải nghiệm đa dạng.

### 10.4. Một mẫu kết luận ngắn nhưng đủ điều kiện

> Trong bảng `garden-v1` với ba loại luống và cam kết một công cụ cho 60 giây, `steady` và `sweep` đều lấn át nghiêm ngặt `cart`. `sweep` dẫn đầu kỳ vọng với cơ cấu 70/20/10 nhưng không vượt trội `precise` ở luống dày. Chưa có dữ liệu thực tế về khả năng nhận biết vai trò `cart` hoặc một ưu điểm ngoài điểm số. Bước tiếp theo là xác nhận hợp đồng công cụ cũ và kiểm tra một tình huống nó được cho là có lợi; chưa tăng điểm toàn bộ tập.

Mẫu trên có phạm vi, chứng cứ, phản ví dụ, khoảng trống và hành động. Nó không hứa một thời điểm hay một chất lượng sản phẩm mà bộ phân tích chưa xác nhận.

## 11. Lỗi thường gặp và cách sửa

| Hiện tượng | Nguyên nhân có thể có | Cách kiểm tra và sửa |
|---|---|---|
| Báo “dominant” vì thắng hai trong ba cột | Nhầm số cột thuận lợi với mọi cột | In chênh lệch từng cột; giữ cột phản ví dụ |
| Hai hàng bằng nhau bị loại lẫn nhau | Định nghĩa vượt trội yếu cho phép toàn hòa | Tách nhãn `equal` và yêu cầu ít nhất một cải thiện |
| Công cụ trung bình cao làm mất mọi vai trò | Đã gộp ngữ cảnh quá sớm | Giữ bảng gốc và ghi trọng số cạnh kết quả kỳ vọng |
| Tỷ lệ dùng thấp làm phát sinh tăng điểm | Không có phễu cơ hội | Đếm riêng eligible/offered/selected/started |
| Công cụ có nhiều lượt chọn nhưng ít lượt chạy | Guard từ chối, đầu vào hoặc trạng thái cũ | So trace ý định và xác nhận bắt đầu; sửa phản hồi |
| Người mới dùng một công cụ như người cũ bị coi là yếu hơn | Lẫn chất lượng học với trần cơ học | Tách câu hỏi và điều kiện thực thi; không so bot hoàn hảo với người mới |
| Thống kê gộp trái với từng nhóm | Cơ cấu nhóm giữa lựa chọn khác nhau | Hiện tử/mẫu từng nhóm; chuẩn hóa về cùng cơ cấu đã chọn |
| Mẫu không có kết quả bị bỏ khỏi báo cáo | Chỉ đếm sự kiện thành công đã đến | Theo dõi cửa sổ đang chờ/lỗi; báo số chưa biết và cận thích hợp |
| Snapshot ô gửi hai lần làm tăng cỡ mẫu | Dùng cộng dồn thay nhận diện bản sao | ID và revision rõ; ví dụ từ chối duplicate mâu thuẫn |
| Không thấy hỗn hợp lấn át nên gọi lựa chọn khả thi | Tìm trên lưới hữu hạn nhưng kết luận toàn miền | Giữ `NOT_FOUND_ON_GRID`; dùng phương pháp đầy đủ nếu cần chứng minh |
| Hỗn hợp [5,5] bị gọi là bảo đảm 5 mỗi vòng | Nhầm kỳ vọng với kết quả từng vòng | Ghi chính sách ngẫu nhiên và phân phối kết quả |
| Mọi điều chỉnh đều làm điểm tăng dần | Đuổi theo một công cụ do lỗi | Sửa luật hoặc dữ liệu trước rồi chạy lại cùng baseline |
| Vai trò tốt trên giấy nhưng không ai nhận ra | Tín hiệu/ngữ cảnh/mô tả không rõ | Nhiệm vụ nhận biết tự nguyện và kiểm tra điều khiển thật |
| Mất dấu kết luận sau một bản cập nhật | Không gắn phiên bản ma trận và phép đo | Lưu ID đầu vào/luật, trọng số, phương pháp và giới hạn |
| Độ chính xác số bị coi là độ chắc của kết luận | Bảng là ước lượng nhưng code so chính xác | Đưa sai số vào hợp đồng nguồn; không gắn xác suất tùy ý |
| Tập lựa chọn “đa dạng” vì có nhiều tên | Các cách chơi trùng về kết quả và cảm giác | Đánh giá vai trò, cách học, thao tác và cơ hội thực sự |

Các nguyên nhân ở bảng là giả thuyết chẩn đoán, không phải lời giải thích tự động cho mọi trò chơi. Nếu một quan sát có nhiều cách giải thích, ghi các giả thuyết cạnh nhau và chọn phép thử có thể phân biệt chúng.

## 12. Bài thực hành

Mỗi bài là một ca độc lập. Không lấy kết quả hoặc trạng thái đã thay đổi của bài trước làm đầu vào nếu đề không nói rõ. Có thể tính tay trước, sau đó thêm kiểm thử vào bản sao chương trình trên môi trường học của bạn.

### Bài 1. Phân loại quan hệ đúng lượng từ

Trong một mô hình ba ngữ cảnh, điểm lớn hơn là tốt hơn:

- A = [10,8,6].
- B = [8,8,4].
- C = [12,6,5].
- D = [10,8,6].

Yêu cầu:

1. Phân loại A so với B, A so với C và A so với D theo quy ước của bài.
2. Chỉ ra phản ví dụ nếu không lấn át.
3. Tính kỳ vọng với trọng số [20%,30%,50%].
4. Giải thích vì sao câu “A có kỳ vọng hơn C nên A lấn át C” sai hay đúng.

Đầu ra nên có nhãn quan hệ, một phép tính kỳ vọng cho mỗi hàng và một câu kết luận có điều kiện.

### Bài 2. Phân phối thay đổi mà công cụ không thay đổi

Hai phương án cam kết trước khi biết loại luống:

- Quét Q = [100,60].
- Đều E = [80,80].

Gọi \(p\) là xác suất ngữ cảnh thứ nhất, ngữ cảnh còn lại có xác suất \(1-p\). Không có chi phí chọn khác nhau, không được đổi công cụ sau công bố.

Yêu cầu:

1. Tìm miền \(p\) khiến Q có kỳ vọng lớn hơn E.
2. Tính kỳ vọng tại \(p=0,25\), \(p=0,5\) và \(p=0,75\).
3. Có phương án vượt trội nghiêm ngặt không?
4. Nếu biết ngữ cảnh trước khi chọn và được chọn tự do, tính điểm kỳ vọng của chính sách chọn tốt nhất tại \(p=0,25\). Nêu sự thay đổi giả định.

### Bài 3. Kiểm tra hỗn hợp nhưng không hứa quá mức

Dùng bảng độc lập:

- L = [12,0].
- R = [0,12].
- M = [5,5].

Một hỗn hợp chọn L với xác suất \(w\), R với xác suất \(1-w\), trước khi biết ngữ cảnh.

Yêu cầu:

1. Tìm khoảng mở của \(w\) để hỗn hợp lấn át nghiêm ngặt M theo kỳ vọng.
2. Với `steps=2`, chỉ xét \(w=0;0,5;1\). Có chứng cứ không?
3. Với `steps=1`, nên trả nhãn gì?
4. M có thể vẫn phù hợp với một người bắt buộc đạt ít nhất 5 điểm trong từng vòng không? Giải thích bằng kết quả có thể xảy ra, không bằng khẩu hiệu “người chơi không hợp lý”.

### Bài 4. Đọc phễu và số chưa biết

Một công cụ có dữ liệu trong một cửa sổ đóng về thời gian, nhưng vài bản ghi kết quả chưa thu hồi được:

- eligible = 600.
- offered = 150.
- selected = 45.
- started = 40.
- resolved = 32.
- successes = 24.

Yêu cầu:

1. Tính offered/eligible, selected/offered và started/selected.
2. Tính tỷ lệ thành công trong kết quả đã biết.
3. Tính số chưa biết và cận thành công trên tất cả lượt bắt đầu.
4. Người thiết kế đề nghị tăng điểm vì “chỉ 45/600 = 7,5% dùng”. Hãy nêu ít nhất hai khoảng trống trước khi làm vậy.
5. Nếu `resolved=0` và `successes=0` trong một nhóm có lượt bắt đầu, tỷ lệ success/resolved nên là 0 hay chưa xác định?

### Bài 5. Cơ cấu nhóm và một thử nghiệm khám phá

Dữ liệu tổng hợp giả tưởng, mọi lượt đều đã có kết quả:

| Nhóm | Bình A đạt/bắt đầu | Bình B đạt/bắt đầu |
|---|---:|---:|
| Mới | 30/60 | 8/20 |
| Quay lại | 18/20 | 48/60 |

Yêu cầu:

1. Tính tỷ lệ gộp của A và B.
2. Tính riêng từng nhóm; phương án nào cao hơn trong mỗi nhóm?
3. Chuẩn hóa về cùng cơ cấu 50/50.
4. Có thể kết luận một công cụ tạo ra mức cải thiện nhân quả không?
5. Viết một thử nghiệm tiếp theo chỉ đổi cách giải thích vai trò công cụ B, giữ luật và điểm không đổi. Nêu cách phân biệt “đã nhìn thấy thẻ”, “hiểu” và “chọn dùng”. Không buộc người tham gia dùng B trong cửa sổ đo lựa chọn tự do.

### Bài 6. Tạo một hồi quy cho báo cáo không được tự sửa gameplay

Trên bản sao chương trình, tạo bộ thử gồm các ca độc lập:

1. Bảng có hai hàng giống hệt; không hàng nào bị hàng kia lấn át.
2. Bảng có A=[8,8], B=[7,7]; A vượt trội nghiêm ngặt B.
3. Snapshot cohort giống hệt gửi hai lần; số ô không tăng.
4. Cùng `cellId` nhưng `successes` khác; từ chối cả lần gọi và đầu vào không đổi.
5. Một nhóm mục tiêu bị thiếu trong `standardized`; không dùng tỷ lệ gộp để lấp.
6. Một lựa chọn có 0 cơ hội được đưa ra; không gọi tỷ lệ chọn có điều kiện là 0%.
7. Bảng suy đoán A=[80,80], B=[78,78] với khoảng A=[78,82], B=[76,80]; không cấp chứng cứ vững theo khoảng.
8. Lưới hỗn hợp thô bỏ sót M=[6,3] trước L=[10,0], R=[0,10]; giữ nhãn không tìm thấy trên lưới.

Đầu ra: ít nhất tám kiểm thử có tên, không có thao tác tăng/giảm điểm tự động, và một đoạn báo cáo phân biệt điều đã xác nhận với điều còn thiếu.

<details>
<summary>Đáp án và hướng tự đối chiếu các bài tập</summary>

**Bài 1**

A vượt trội yếu B: A cao hơn ở cột 1 và 3, hòa ở cột 2. A không vượt trội C vì 10 < 12 ở cột 1; ngược lại C cũng thua A ở cột 2 và 3. A bằng D theo thước đo.

Kỳ vọng:

- A: 0,2×10 + 0,3×8 + 0,5×6 = 7,4.
- B: 0,2×8 + 0,3×8 + 0,5×4 = 6.
- C: 0,2×12 + 0,3×6 + 0,5×5 = 6,7.
- D: 7,4.

A tốt hơn C theo phân phối đã cho, nhưng cột 1 vẫn là phản ví dụ cho lấn át. Đổi tỷ lệ cột 1 đủ cao có thể làm C dẫn đầu kỳ vọng.

**Bài 2**

Q có kỳ vọng \(100p+60(1-p)=60+40p\), E luôn bằng 80. Vì thế Q cao hơn khi \(p>0,5\), hòa ở 0,5 và thấp hơn khi \(p<0,5\).

Tại ba giá trị \(p\), kỳ vọng Q là 70, 80, 90; E đều bằng 80. Không có lấn át nghiêm ngặt vì Q thắng cột 1 và thua cột 2.

Nếu biết ngữ cảnh trước và được chọn tự do, chính sách chọn Q ở cột 1, E ở cột 2 cho kỳ vọng tại \(p=0,25\) là 0,25×100 + 0,75×80 = 85. Đây là chính sách có thông tin trước lựa chọn, không phải hiệu quả mới của một phương án cam kết.

**Bài 3**

Vector kỳ vọng của hỗn hợp là [12w,12(1−w)]. Muốn cả hai thành phần lớn hơn 5:

\[
5/12<w<7/12.
\]

Lưới hai bước chứa 0,5, cho [6,6], nên tìm được chứng cứ. Lưới một bước chỉ có hai phương án thuần và nên báo `NOT_FOUND_ON_GRID`, không phải “M không bị hỗn hợp nào lấn át”.

M bảo đảm 5 trong từng vòng của mô hình; hỗn hợp 50/50 có thể cho 0 trong một vòng. Nếu nhiệm vụ thực sự yêu cầu ngưỡng cứng từng vòng, M còn một vai trò theo tiêu chí ấy. Không được so sự bảo đảm với kỳ vọng như cùng một thứ.

**Bài 4**

| Đại lượng | Kết quả |
|---|---:|
| offered/eligible | 150/600 = 25% |
| selected/offered | 45/150 = 30% |
| started/selected | 40/45 ≈ 88,89% |
| success/resolved | 24/32 = 75% |
| Số chưa biết | 40−32 = 8 |
| Cận dưới theo lượt bắt đầu | 24/40 = 60% |
| Cận trên theo lượt bắt đầu | (24+8)/40 = 80% |

Cần kiểm tra vì sao 75% cơ hội đủ điều kiện không được đưa công cụ ra, và vì sao 5 ý định không bắt đầu. Cũng chưa có so sánh cơ học theo ngữ cảnh hoặc bằng chứng nhận biết vai trò. Cận rộng cho thấy dữ liệu chưa biết có thể làm diễn giải kết quả thay đổi đáng kể.

Nếu mẫu số resolved là 0 thì tỷ lệ trên kết quả đã biết là chưa xác định, biểu diễn bằng `null` hoặc trạng thái riêng. Gán 0% sẽ biến “không có bằng chứng” thành “tất cả thất bại”.

**Bài 5**

A gộp: (30+18)/(60+20) = 48/80 = 60%.

B gộp: (8+48)/(20+60) = 56/80 = 70%.

Trong nhóm mới, A=50%, B=40%; nhóm quay lại, A=90%, B=80%. A cao hơn 10 điểm phần trăm ở cả hai nhóm. Chuẩn hóa 50/50 cho A=70%, B=60%, đảo thứ tự so với gộp.

Không kết luận nhân quả từ những nhóm tự chọn này. Một phép thử tiếp theo có thể so hai cách giải thích vai trò của B trong những nhóm kinh nghiệm đã khai báo trước; luật, điểm, nhiệm vụ, thiết bị và chính sách trợ giúp được giữ tương đương. Ghi nhận hệ thống đã trình bày thẻ, yêu cầu người thử giải thích bằng lời của họ trong một nhiệm vụ riêng, rồi mới có cửa sổ tự chọn. Tránh để phép hỏi gợi ý ngay trước cửa sổ làm sai câu hỏi nghiên cứu; có thể dùng nhóm hoặc thứ tự khác phù hợp với mục tiêu và báo rõ giới hạn.

Không có kết quả thắng bắt buộc cho phép thử chưa thực hiện. Nếu nhận biết tăng nhưng lựa chọn tự do không đổi, đó là một phát hiện cần giải thích, không phải lỗi buộc phải sửa bằng tăng điểm.

**Bài 6**

Các điều kiện nghiệm thu:

- Quan hệ bằng nhau là `equal`, không có cạnh lấn át giữa hai hàng bằng nhau.
- A đối với B=[7,7] là `strict`.
- `cohortRows(rows.concat(rows))` giữ số ô ban đầu.
- Duplicate mâu thuẫn ném lỗi; gọi lại với dữ liệu gốc vẫn ra kết quả cũ.
- Thiếu nhóm mục tiêu khiến `standardized` ném lỗi.
- Phễu với `offered=0` buộc `selected=0`; tỷ lệ selected/offered là `null`.
- `intervalStrict([78,78],[82,82],[76,76],[80,80])` là false.
- `pairMixtureWitness` với M=[6,3], hai bước trả `NOT_FOUND_ON_GRID`; 20 bước tìm [6,5;3,5].

Một báo cáo đạt yêu cầu có thể viết: “Đã xác nhận xử lý bằng nhau, chứng cứ nghiêm ngặt, dữ liệu lặp và mẫu thiếu theo các fixture. Chưa chứng minh tập chiến thuật đầy đủ, chưa đo khả năng nhận biết trong build và không tự thay thông số.” Không cần một nút “tự cân bằng” để hoàn thành bài.

</details>

## 13. Câu hỏi tự kiểm tra

1. Một phương án thắng ở hầu hết bản đồ có bắt buộc vượt trội không? Loại chứng cứ nào bác bỏ khẳng định ấy nhanh nhất?
2. Vì sao không được cộng các mẫu số `eligible` theo từng công cụ để tính tổng số cơ hội duy nhất?
3. Hàng có kỳ vọng cao nhất dưới 70/20/10 có giữ vị trí ấy khi đổi thành 20/40/40 không?
4. Một lựa chọn không bị bất kỳ hàng thuần nào lấn át có chắc tối ưu với một niềm tin về ngữ cảnh không?
5. Kết quả [5,5] của hỗn hợp có nghĩa mỗi vòng đều nhận 5 không?
6. Một công cụ có 80% thành công trong nhóm tự chọn trong khi công cụ khác có 60% có đủ căn cứ để giảm sức mạnh công cụ đầu không?
7. Khi một snapshot tổng hợp được gửi hai lần với số khác nhau, vì sao bỏ bản thứ hai một cách im lặng cũng nguy hiểm như cộng cả hai?
8. Sau khi sửa mô tả công cụ, tỷ lệ nhận biết tăng nhưng thị phần không đổi. Bạn đã thất bại hay đã học được điều gì; bước tiếp theo nào còn thiếu?

Gợi ý tự đánh giá: một câu trả lời tốt phải nêu điều kiện và một hành động kiểm tra được. Các câu “còn tùy”, “cần thêm dữ liệu” chỉ có ích khi nói rõ phụ thuộc gì và dữ liệu nào có thể thay đổi quyết định.

<details>
<summary>Đáp án gợi ý cho tám câu hỏi tự kiểm tra</summary>

1. **Không bắt buộc.** “Hầu hết” cho phép còn cột thua; một cột hợp lệ với điểm A thấp hơn B bác bỏ ngay tuyên bố A luôn hơn B. Giữ cột đó trong báo cáo và kiểm tra tần suất riêng, không xóa nó vì hiếm.

2. **Các cơ hội theo công cụ có thể giao nhau.** Một cửa sổ đủ điều kiện cho cả ba công cụ sẽ xuất hiện ba lần nếu cộng các mẫu số. Muốn đếm cơ hội duy nhất hoặc thị phần, cần ID cửa sổ chung và quy tắc về lựa chọn loại trừ nhau; phễu từng công cụ chỉ trả lời các tỷ lệ điều kiện của nó.

3. **Không có bảo đảm giữ thứ hạng.** Trong bảng nhà kính, cơ cấu 70/20/10 cho `sweep` đạt 85,6 và dẫn đầu; 20/40/40 cho `precise` đạt 82 và dẫn đầu. Các ô không đổi: trọng số đã đổi câu hỏi về phân phối, không tạo sức mạnh mới.

4. **Không chắc.** Một hàng có thể không bị hàng thuần nào lấn át nhưng bị hỗn hợp lấn át nghiêm ngặt theo kỳ vọng, như `middle=[4,4]` trước hai hàng `[10,0]` và `[0,10]`. Khi cho phép hỗn hợp và so kỳ vọng, nó không tối ưu trước bất kỳ phân phối ngữ cảnh nào; nếu chỉ yêu cầu tránh thấp hơn một ngưỡng từng vòng, phải phân tích theo tiêu chí khác.

5. **Không.** `[5,5]` của hỗn hợp là kỳ vọng có điều kiện theo hai ngữ cảnh. Chọn `left` hoặc `right` vẫn có thể cho 0 trong một vòng; muốn bảo đảm ngưỡng cứng cần kiểm tra hỗ trợ kết quả và luật thực hiện, không chỉ lấy trung bình.

6. **Chưa đủ.** Hai nhóm tự chọn có thể khác về kinh nghiệm, thiết bị hoặc màn; kết quả đang chờ cũng làm mẫu số thay đổi. Giữ tử/mẫu và kết quả chưa biết, so trong các nhóm định trước, kiểm tra cơ học rồi thiết kế phép thử phù hợp; tỷ lệ quan sát cao không tự xác nhận hiệu ứng của công cụ.

7. **Bỏ im lặng có thể giấu một bản sửa hợp lệ hoặc xung đột dữ liệu.** Cộng cả hai lại gây đếm đôi. Ví dụ từ chối duplicate khác nội dung trong cùng lần gọi; nếu muốn nhận cập nhật, cần revision và quy tắc thay thế rõ ràng trước khi xuất báo cáo mới.

8. **Đã có một phát hiện hẹp, chưa có kết luận về thị phần hay mức vui.** Cần kiểm tra nhận biết được đo bằng nhiệm vụ nào, có làm lệch cửa sổ tự chọn không, rồi xem người chơi thực thi được và có gặp ngữ cảnh lợi thế không. Giữ nguyên bảng điểm khi kiểm tra mô tả; không tự coi lựa chọn tự do không đổi là lý do tăng điểm.

</details>

## 14. Biên bản phân tích tối thiểu

Trước khi đề nghị thay đổi một lựa chọn, hãy điền được những dòng sau:

- **Phiên bản và phạm vi:** build, luật, ngữ cảnh, thông tin trước chọn, thời hạn.
- **Đơn vị lựa chọn:** vòng/lượt/cơ hội; điều kiện hợp lệ và chi phí.
- **Mục tiêu:** kết quả chính và giới hạn cần giữ, không giấu rào cản điều khiển.
- **Chứng cứ cơ học:** bảng gốc, các cột phản ví dụ, quan hệ từng cặp.
- **Độ phụ thuộc phân phối:** trọng số đã dùng và một cơ cấu so sánh có ý nghĩa.
- **Giới hạn tìm kiếm:** chỉ thuần hay có hỗn hợp; lưới nào; nhãn khi chưa tìm thấy.
- **Chất lượng dữ liệu:** số mẫu, số chưa biết, ID/revision và chính sách duplicate.
- **Phân tầng:** kinh nghiệm, bản đồ hoặc thiết bị liên quan được xác định khi nào.
- **Khả năng khám phá:** đã được đưa ra, được hiểu và thực thi được có phải ba bằng chứng riêng?
- **Giả thuyết thay đổi:** sửa lỗi, thông số, nội dung, điều khiển hay mô tả.
- **Bất biến và hồi quy:** những gì không được đổi; fixture nào sẽ bắt lỗi tái diễn.
- **Bằng chứng còn thiếu:** kiểm thử engine, thiết bị, người chơi hoặc miền ngữ cảnh chưa phủ.

Đừng điền một ô chưa biết bằng một giả định vô hình. Mục tiêu là làm cho một người khác có thể phản biện, chạy lại và biết chính xác khi nào phải thay kết luận.

## 15. Checklist nghiệm thu

- [ ] Ghi đơn vị quyết định, thời hạn, thông tin trước chọn, tài nguyên và tập công cụ hợp lệ cạnh bảng kết quả.
- [ ] So từng cột khi báo nghiêm ngặt/yếu; giữ ít nhất một phản ví dụ cho mọi cặp bị bác bỏ và không loại hai hàng bằng nhau lẫn nhau.
- [ ] Phân biệt chứng cứ lấn át từng cặp với phương án nghiêm ngặt toàn tập; chạy lại bảng lỗi và bảng sửa để thấy kết luận thay đổi đúng.
- [ ] Ghi trọng số cạnh mọi kỳ vọng và chạy một cơ cấu khác; không đánh đồng kỳ vọng, mức xấu nhất và tiếc nuối.
- [ ] Chỉ gọi hỗn hợp là chứng cứ khi có ID, trọng số và vector kiểm lại được; giữ `NOT_FOUND_ON_GRID` khi tìm kiếm hữu hạn bỏ sót.
- [ ] Kiểm tra lồng tập của phễu, mẫu số 0 và lượt chưa biết; báo cận trên/dưới theo số lượt bắt đầu thay vì bỏ mẫu thiếu.
- [ ] Tách `eligible`, `offered`, `selected` và `started`; không cộng mẫu số theo công cụ thành tổng cửa sổ duy nhất.
- [ ] Chạy lại duplicate giống hệt, duplicate xung đột và nhóm bị thiếu; đầu vào gốc phải không đổi sau cả thành công lẫn từ chối.
- [ ] Hiện tử/mẫu trong từng nhóm đã khai báo và trọng số chuẩn hóa; không viết khẳng định nhân quả từ cohort tự chọn.
- [ ] Giữ riêng vai trò tiến trình, tín hiệu nhận biết và khả năng thao tác; không tăng điểm tự động để chữa lỗi trình bày hoặc điều khiển.
- [ ] Gắn phiên bản bảng/luật cùng giới hạn miền và số bước tìm kiếm vào báo cáo, kèm bất biến và fixture tái hiện được.
- [ ] Chạy chương trình và sáu bài thực hành, đối chiếu đầu ra; ghi rõ những kiểm thử engine, thiết bị và người chơi chưa thực hiện.

## 16. Tài liệu tham khảo

Các nguồn dưới đây được mở đối chiếu khi biên soạn. Chúng hỗ trợ khái niệm hoặc ngữ nghĩa ngôn ngữ; nhà kính, bảng điểm, bộ dữ liệu, mã và các bài tập là ví dụ tự xây dựng. Tài liệu trực tuyến có thể thay đổi; kiểm tra lại phiên bản khi tích hợp vào dự án.

1. [Cornell — A Course in Networks and Markets, chương Game Theory](https://www.cs.cornell.edu/~rafael/networks-html/chapter1.html): đối chiếu sự khác nhau giữa một chiến thuật lấn át từng đối thủ và lấn át toàn bộ tập, cùng điều kiện về mọi đối sách. Bảng ngữ cảnh của bài chỉ là một miền mô hình hữu hạn.
2. [Ian Schreiber — Transitive Mechanics and Cost Curves](https://gamebalanceconcepts.wordpress.com/2010/07/21/level-3-transitive-mechanics-and-cost-curves/): góc nhìn tác giả về chi phí, lợi ích và điều cần giữ khi chỉnh một lựa chọn; không cung cấp các giá trị nhà kính trong bài.
3. [Ian Schreiber — Intransitive Mechanics](https://gamebalanceconcepts.wordpress.com/2010/09/01/level-9-intransitive-mechanics/): cấu trúc lựa chọn có lợi thế phụ thuộc đối cảnh. Bài học hiện tại không coi việc có một vòng quan hệ là đủ để xác nhận cân bằng trải nghiệm.
4. [NIST/SEMATECH — Randomized Block Designs](https://www.itl.nist.gov/div898/handbook/pri/section3/pri332.htm): nguyên tắc tổ chức thử nghiệm quanh các nguồn biến thiên đã biết. Chuẩn hóa mô tả một mẫu tự chọn không biến mẫu ấy thành thử nghiệm ngẫu nhiên.
5. [MDN — Number.isSafeInteger](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Number/isSafeInteger): cách dùng và miền biểu diễn số nguyên an toàn cho các bộ đếm/điểm của ví dụ. Kiểm tra số an toàn không xác nhận tính đúng của quy trình thu thập.
6. [ECMA-262 — Number.isSafeInteger](https://tc39.es/ecma262/multipage/numbers-and-dates.html#sec-number.issafeinteger): ngữ nghĩa chuẩn của phép kiểm tra được sử dụng trong mã. Mã còn áp giới hạn miền nhỏ hơn để kiểm soát phép nhân, độ dài mảng và chi phí tìm kiếm.
