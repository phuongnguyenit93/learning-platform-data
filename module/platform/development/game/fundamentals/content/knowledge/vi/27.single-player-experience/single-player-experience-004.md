# Thiết kế thất bại có thể hiểu và cơ hội thử lại

> **Trọng tâm bài học:** Thiết kế vòng thất bại–xem lại–phục hồi để người chơi biết điều gì đã được xác nhận, có lựa chọn sửa cách làm hoặc dừng, và chỉ bắt đầu lượt mới khi đã sẵn sàng.
> **Nguyên tắc cốt lõi:** Tách kết quả gameplay khỏi lỗi kỹ thuật, tách chuẩn bị khỏi công bố, và khôi phục một checkpoint nhất quán thay vì reset từng biến rời rạc.

## Mục tiêu học tập

1. Phân biệt một hành động bị từ chối, thất bại của lượt chơi, lỗi kỹ thuật và quyết định tự dừng.
2. Biến điều kiện thất bại thành lời giải thích có bằng chứng, chỉ ra điều người chơi có thể điều chỉnh.
3. Đặc tả rõ điều gì được giữ, đặt lại hoặc thay đổi khi chọn sửa cách làm, thử lại, nhận gợi ý hay bỏ qua.
4. Tính và phân rã chi phí quay lại một quyết định có ý nghĩa thay vì chỉ đếm thời gian hiện nút “Thử lại”.
5. Tách việc chuẩn bị lượt mới khỏi xác nhận lượt mới đã sẵn sàng; loại bỏ callback và đầu vào thuộc lượt cũ.
6. Viết kiểm thử xác định cho các biên thành công/thất bại, hủy phục hồi, lỗi chuẩn bị và phần thưởng không được cấp hai lần.


Một màn chơi có thể cho phép thử lại ngay mà vẫn khiến người chơi không biết phải đổi điều gì. Ngược lại, một lời giải thích rất rõ cũng không giúp được nếu mỗi lần thử phải xem lại một đoạn giới thiệu dài, mất các thiết lập hỗ trợ vừa chọn, hoặc bị đưa về checkpoint không còn tài nguyên để tiếp tục.

Bài này xem thất bại như một phần của **vòng học và phục hồi trong trải nghiệm chơi đơn**. Mục tiêu không phải loại bỏ mọi thử thách, cũng không phải thuyết phục người chơi thử mãi. Ta thiết kế sao cho hệ thống nói đúng điều đã xảy ra, đưa ra những lựa chọn có ý nghĩa, và đưa thế giới trò chơi về một trạng thái nhất quán khi người chơi chủ động chọn thử lại.

Ví dụ xuyên suốt là một khu vườn hư cấu: gieo hai khay hạt trong một số lượt hữu hạn. Không có mô phỏng tổn thương hay tình huống nguy hiểm thực tế. Luật, số liệu, chương trình và phép đo minh họa trong bài đều được tự xây dựng để học thiết kế trò chơi.

## 1. Bối cảnh và kiến thức chuẩn bị

Bạn nên đã hiểu biến trạng thái, điều kiện, sự kiện đầu vào và khái niệm checkpoint. Chương trình sử dụng JavaScript chạy trên Node.js, nhưng không yêu cầu biết một engine cụ thể. Khi nhắc Godot, bài chỉ chỉ ra nơi tích hợp và hợp đồng cần kiểm tra, không xem chương trình Node là kiểm thử engine.

### Sản phẩm học tập

Tạo một bản mô tả ngắn cho một thử thách:

- Điều kiện thành công và điều kiện kết thúc không thành công.
- Thông tin người chơi có trước khi đưa ra quyết định.
- Một thông báo thất bại đúng nguyên nhân đã biết.
- Các lựa chọn phục hồi và tác động chính xác lên state.
- Một bộ kiểm thử tái hiện được.
- Danh sách bằng chứng còn thiếu trước khi kết luận về trải nghiệm người chơi thật.

Một thông báo đẹp nhưng không có hợp đồng phục hồi chưa phải sản phẩm hoàn chỉnh. Một hàm reset đúng nhưng không cho người chơi hiểu chuyện gì xảy ra cũng vậy.

## 2. Đừng gom mọi kết quả không mong muốn vào “Bạn đã thua”

### 2.1. Bốn loại kết quả cần các cách phản hồi khác nhau

| Loại | Ví dụ trong khu vườn | State có kết thúc không? | Cách xử lý phù hợp |
| --- | --- | --- | --- |
| Hành động chưa hợp lệ | Chọn gieo vào khay A đã có hạt | Không | Nêu điều kiện đang chặn, cho sửa ngay |
| Kết thúc lượt theo luật | Hết lượt mà vẫn thiếu khay B | Có | Chốt bằng chứng, mở xem lại và lựa chọn phục hồi |
| Trở ngại kỹ thuật | Không dựng được cảnh thử lại | Chưa thể xác nhận lượt mới | Giữ state có thẩm quyền, báo lỗi kỹ thuật và cho hủy/thử chuẩn bị lại |
| Người chơi tự dừng | Chọn ra menu hoặc nghỉ | Theo ý định đã xác nhận | Tôn trọng lựa chọn, không ghi nhầm thành thất bại kỹ năng |

Một ví dụ thường gặp: nhấn tương tác khi đứng hơi xa. Nếu game tự kết thúc lượt, người chơi phải chịu chi phí lớn vì một điều kiện có thể sửa tại chỗ. Có thể cho gợi ý “Đến gần bàn gieo để tương tác”, giữ nguyên tiến trình và không tiêu tài nguyên.

Ngược lại, nếu luật đã công bố là chỉ có bốn lượt hành động, sau lượt thứ tư cần giải quyết kết quả dứt khoát. Đừng để người chơi tiếp tục tiêu đầu vào vào một thế giới thực chất đã kết thúc nhưng UI chưa cập nhật.

### 2.2. Lỗi kỹ thuật không phải lỗi của người chơi

“Không tải được bản đồ” không chứng minh “bạn đi sai đường”. “Không nhận được xác nhận” cũng không chứng minh thao tác thất bại.

Tách các trường dữ liệu:

- **Kết quả gameplay**: điều luật nào đã được xác nhận.
- **Tình trạng phục hồi**: đang chuẩn bị, đã sẵn sàng hay bị từ chối.
- **Tình trạng bằng chứng**: biết chắc, chưa đủ dữ liệu hoặc mất liên hệ với nguồn xác nhận.

Trong ví dụ của bài, khâu chuẩn bị chỉ tạo một candidate tách biệt trong bộ nhớ. Nếu chuẩn bị bị từ chối, thế giới đang được xem lại chưa bị thay. Đây là hợp đồng của mô hình, không phải một bảo đảm chung cho mọi hệ thống tải cảnh, lưu đĩa hoặc backend.

Nếu hệ thống thật đã có thể công bố một state mới bên ngoài coordinator rồi mất ACK, cần một giao thức đối chiếu riêng. Không được lấy quy tắc “từ chối chuẩn bị thì chưa thay state” của bài để xử lý một giao dịch bên ngoài không biết kết quả.

### 2.3. Một hành động bị chặn có thể báo một vấn đề thiết kế

Không nên mặc định rằng thông báo “không hợp lệ” là đủ:

- Nếu một nút được trình bày như đang khả dụng nhưng luôn bị chặn, hãy sửa trạng thái khả dụng hoặc lời nhắc.
- Nếu vùng tương tác khó dự đoán, có thể cần sửa hình ảnh, vùng nhận hoặc camera.
- Nếu thao tác được engine nhận nhưng game không xử lý vì UI đang giữ focus, nguyên nhân nằm ở hợp đồng đầu vào.
- Nếu người chơi không biết đang điều khiển vật nào, việc thêm một dòng chữ lỗi có thể chỉ che triệu chứng.

Ghi nhận lỗi ở đúng tầng giúp bạn không “cân bằng độ khó” bằng cách tăng tài nguyên để bù cho một nút bấm không hoạt động.

## 3. Làm cho nguyên nhân thất bại có thể đọc được

### 3.1. Chuỗi trước, trong và sau quyết định

Một vòng phản hồi dễ hiểu có thể được kiểm tra theo chuỗi:

**Mục tiêu → luật và dấu hiệu → quyết định → sự kiện đã xác nhận → hệ quả → cách điều chỉnh → lựa chọn tiếp theo.**

Nếu chuỗi bị đứt ở đâu, thông báo cuối lượt thường phải gánh quá nhiều:

- Không công bố luật: “Hết lượt” trở thành bất ngờ, dù con số hoàn toàn chính xác.
- Không hiển thị tài nguyên: người chơi không biết hành động nào làm bộ đếm giảm.
- Hoạt ảnh báo thành công trước commit: người chơi nhìn thấy A đã gieo, rồi nhận thông báo A chưa được ghi nhận.
- Chỉ báo kết quả: người chơi biết chưa đạt nhưng không biết thay đổi nào có thể giúp lần sau.
- Không có lựa chọn phục hồi phù hợp: lời khuyên “hãy thử cách khác” không thể thực hiện trong trạng thái hiện tại.

Không cần giải thích toàn bộ nội bộ engine. Cần cung cấp thông tin quyết định mà người chơi có quyền biết: luật nào áp dụng, phần nào đã ghi nhận và một bước tiếp theo rõ ràng.

### 3.2. Dữ liệu nguyên nhân nên được chốt cùng kết quả

Khi kết thúc lượt, tạo một bản ghi nhỏ, bất biến đối với UI:

- ID cảnh và ID lượt.
- Mã nguyên nhân ổn định, chẳng hạn `TURN_BUDGET_EXHAUSTED`.
- Dữ kiện được xác nhận: lượt còn lại, khay đã gieo, khay còn thiếu.
- Các lựa chọn hợp lệ và bản tóm tắt tác động.
- Thời điểm theo miền đồng hồ đã định nghĩa, nếu dùng để chẩn đoán.

Đừng xây thông báo bằng cách đọc ngẫu nhiên một node đang bị xóa sau khi reset. Đừng hỏi một hiệu ứng đang chạy “đã thành công chưa”. Nguồn sự thật là state của luật chơi hoặc biên bản kết quả có thẩm quyền.

Một bản ghi “thiếu B” không chứng minh rằng người chơi không biết B ở đâu. Đó chỉ là bằng chứng B chưa được ghi nhận tại thời điểm kết thúc. Nguyên nhân như không thấy lời nhắc, chọn khám phá, hiểu nhầm điều khiển hay bị gián đoạn cần thêm bằng chứng.

### 3.3. Viết thông báo bằng dữ kiện và hành động

So sánh:

- “Thất bại! Thử lại đi.”
- “Đã hết 4 lượt. Khay A đã gieo; khay B còn trống. Thử lại từ bàn gieo sẽ khôi phục 2 hạt và 4 lượt.”

Bản thứ hai không cần kết luận người chơi “chậm” hay “kém”. Nó xác định trạng thái và chi phí của lựa chọn.

Có thể thêm một lời gợi ý theo yêu cầu: “Mỗi lần gieo một khay dùng 1 lượt. Thao tác chờ cũng dùng 1 lượt.” Không tự đổi lời gợi ý thành khẳng định rằng đó chính là lý do người chơi không hoàn thành.

Cách thiết kế này phù hợp với việc giữ mục tiêu có thể xem lại và mô tả thao tác rõ trong [Xbox XAG 109](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-109-objective-clarity). Các câu chữ và luật khu vườn ở đây là đề xuất của bài, không phải ngưỡng hoặc nội dung mẫu bắt buộc của hướng dẫn.

### 3.4. Chỉ giải thích điều bạn thực sự biết

Một hệ thống có ba mức chắc chắn:

| Bằng chứng | Thông báo phù hợp | Điều không nên nói |
| --- | --- | --- |
| Luật đã xác nhận thiếu B khi bộ đếm về 0 | “Hết lượt; còn thiếu B” | “Bạn không nhìn thấy B” |
| Chuẩn bị cảnh mới trả lỗi trước công bố | “Chưa chuẩn bị được lượt mới” | “Bạn đã mất checkpoint” |
| Chưa biết một thao tác ngoài mô hình có commit hay chưa | “Chưa xác nhận được kết quả; cần đối chiếu” | “Chắc chắn chưa xảy ra, hãy làm lại ngay” |

Câu trung thực có thể ít kịch tính hơn, nhưng giúp người chơi biết phải thử lại, chờ hay chọn đường khác.

## 4. Đo chi phí thất bại bằng khoảng cách tới quyết định tiếp theo

### 4.1. “Nút thử lại hiện sau một giây” chưa nói hết trải nghiệm

Một lần phục hồi có thể gồm:

\[
T_{\text{phục hồi}} =
T_{\text{hiểu kết quả}} +
T_{\text{chọn}} +
T_{\text{chuẩn bị}} +
T_{\text{lặp lại}} +
T_{\text{định hướng lại}}
\]

- **Hiểu kết quả**: đọc hoặc nghe điều đã xảy ra.
- **Chọn**: di chuyển focus, xem tác động, xác nhận.
- **Chuẩn bị**: tải hoặc dựng lại state.
- **Lặp lại**: thực hiện phần đã thành thạo chỉ để quay về điểm cần thử.
- **Định hướng lại**: nhận ra vị trí, mục tiêu và điều khiển sau phục hồi.

Năm đại lượng phải dùng cùng đơn vị và không chồng khoảng thời gian nếu muốn cộng. Nếu narration chạy trong lúc tải, đo hợp thời gian hoặc xác định rõ đây chỉ là một phép phân rã công việc, không cộng hai lần phần giao nhau.

Ví dụ thiết kế, chưa đo người chơi thật:

| Thành phần | Phương án A | Phương án B |
| --- | ---: | ---: |
| Hiểu kết quả | 2 s | 2 s |
| Chọn | 1 s | 1 s |
| Chuẩn bị | 3 s | 3 s |
| Lặp phần đã biết | 18 s | 6 s |
| Định hướng lại | 4 s | 2 s |
| Tổng không chồng nhau | 28 s | 14 s |

Nếu có ba lần phục hồi như vậy, phần chi phí này là 84 s hoặc 42 s. Đây không phải toàn bộ thời gian chơi: chưa cộng thời gian của từng lần thử trước thất bại. Cũng không thể kết luận B vui hơn chỉ từ 14 < 28. Một đoạn lặp lại có thể là phần đáng chơi, và checkpoint quá sát có thể làm mất ý nghĩa quyết định trước đó.

### 4.2. Chi phí không chỉ là thời gian

Lập một vector thay vì nhét mọi thứ vào một con số:

- Tiến trình đã xác nhận bị mất.
- Tài nguyên phải kiếm lại.
- Số thao tác lặp hoặc sức tải điều khiển.
- Thông tin phải ghi nhớ lại.
- Thời gian chờ không có quyền quyết định.
- Mức độ khó dự đoán kết quả phục hồi.
- Khả năng dừng và quay lại sau.

Hai lượt đều “mất 10 giây” có thể khác hẳn: một lượt cho người chơi xem lại nguyên nhân và tự chọn; lượt còn lại khóa điều khiển trong hoạt ảnh không thể bỏ qua.

### 4.3. Chọn phạm vi retry theo điều cần học

| Phạm vi | Hữu ích khi | Rủi ro cần kiểm tra |
| --- | --- | --- |
| Sửa tại chỗ | Hành động chỉ thiếu một điều kiện nhỏ | Có làm vô hiệu hóa luật tài nguyên không? |
| Thử lại từ checkpoint gần | Cần thực hành một kỹ năng cụ thể | Checkpoint có khôi phục đủ dữ kiện để thực hiện không? |
| Thử lại một chuỗi quyết định | Các quyết định trước đó là phần cốt lõi | Có lặp quá nhiều thao tác không còn ý nghĩa không? |
| Lùi về đoạn trước | Cần thay một lựa chọn ban đầu | Người chơi có biết sẽ mất gì trước xác nhận không? |
| Bỏ qua thử thách tùy chọn | Người chơi ưu tiên hành trình khác | Có ghi sai là hoàn thành hoặc cấp thưởng không? |
| Ra menu/nghỉ | Người chơi muốn dừng | Trạng thái lưu và lúc quay lại có được mô tả trung thực không? |

Không có một khoảng cách checkpoint đúng cho mọi thể loại. Hãy xác định quyết định nào cần được kiểm tra và phần nào chỉ là phí lặp.

## 5. Sản phẩm mẫu: hai khay hạt và bốn lượt

**Hợp đồng đầu-cuối:** sản phẩm là đặc tả luật và lựa chọn phục hồi ở mục 5–6, chương trình Node tự chứa ở mục 7, cùng lời nhắc UI ở mục 9. Với đầu vào demo là ba lượt chờ rồi gieo A, hệ thống phải chốt thiếu B; từ chối một lần chuẩn bị, hủy một operation rồi nhận ready hợp lệ chỉ tạo attempt 2. Sau hai lần gieo mới, đầu ra phải là `SUCCEEDED`, 2 điểm, 1 thất bại cũ, 2 lượt còn lại và preferences không đổi; JSON đầy đủ ở mục 7.1 là mẫu đối chiếu.

Nghiệm thu cả trạng thái trung gian, không chỉ JSON cuối: chuẩn bị bị từ chối chưa thay world; callback đã hủy không công bố; token lượt cũ không dùng lượt mới; bỏ qua nhánh tùy chọn không phát `completed`. Mục 7.2 giải thích từng lựa chọn thiết kế và lý do, từ ưu tiên success đến tách miền reset và danh tính operation. Đây là sản phẩm logic chạy được trong bộ nhớ, không phải bản dựng engine hay bằng chứng về khả năng hiểu của người chơi.

### 5.1. Dữ kiện đầy đủ

Khu vườn có hai khay cố định, tên **A** và **B**. Đây là mô hình theo lượt, không mô phỏng di chuyển hay vật lý:

- Một checkpoint hợp lệ có 2 hạt, cả hai khay trống và ngân sách 4 lượt.
- Hành động `plant(A)` hoặc `plant(B)` gieo 1 hạt vào khay còn trống, dùng 1 lượt.
- Hành động `wait` dùng 1 lượt và không gieo hạt.
- Gieo lại vào khay đã có hạt bị chặn, không mất hạt hay lượt.
- Đầu vào cũ, đầu vào khi không ở state chơi và lặp phím giữ không tạo hành động mới.
- Sau **mỗi hành động hợp lệ**, trước tiên kiểm tra cả hai khay đã gieo chưa. Nếu có, thành công.
- Nếu chưa thành công và lượt còn lại bằng 0, kết thúc lượt không thành công.
- Không có đếm ngược trên hộp thoại xem lại.
- Thử thách này có thể là tùy chọn; nếu không tùy chọn, lựa chọn bỏ qua không xuất hiện.

Thứ tự “thành công trước hết lượt” là một phần của luật: gieo khay cuối cùng bằng lượt cuối vẫn được ghi nhận. Không để thứ tự callback của UI quyết định biên này.

### 5.2. Trace dẫn tới thất bại

| Bước đã commit | Hành động | Hạt còn | Khay đã gieo | Lượt còn | Kết quả |
| --- | --- | ---: | --- | ---: | --- |
| Checkpoint | Chưa có | 2 | Không | 4 | Chơi |
| 1 | Chờ | 2 | Không | 3 | Chơi |
| 2 | Chờ | 2 | Không | 2 | Chơi |
| 3 | Chờ | 2 | Không | 1 | Chơi |
| 4 | Gieo A | 1 | A | 0 | Kết thúc, thiếu B |

Thông báo đúng là “Khay B còn trống khi hết lượt”. Không phải “không gieo được A”: A đã được commit ở hành động cuối.

### 5.3. Các lựa chọn sau kết thúc

1. **Xem lại**: giữ nguyên thế giới thất bại để đọc dữ kiện; không chạy lượt ngầm.
2. **Thử lại**: khôi phục đúng checkpoint, không tự bật hướng dẫn.
3. **Có gợi ý rồi thử lại**: khôi phục cùng checkpoint, bật cờ hướng dẫn cho lượt mới.
4. **Bỏ qua thử thách tùy chọn**: đánh dấu nhánh đã được giải quyết bằng bỏ qua, không gắn nhãn đã gieo thành công, không thưởng điểm hoàn thành.
5. **Ra menu**: hủy yêu cầu phục hồi chưa công bố và vô hiệu hóa callback của cảnh cũ.

Tùy chọn cỡ chữ/phụ đề thuộc thiết lập người dùng; retry không trả chúng về mặc định. “Có gợi ý” trong mô hình là trợ giúp nội dung riêng của lượt, không đại diện cho mọi tùy chọn tiếp cận.

### 5.4. Tại sao phải khôi phục hạt và khay cùng nhau?

Nếu retry đặt lại hạt thành 2 nhưng giữ A đã gieo, bạn đã tạo thêm tài nguyên so với checkpoint. Nếu đặt A về trống nhưng giữ 1 hạt, lượt mới có thể không còn đủ hạt cho hai khay.

Một checkpoint là **một tập dữ kiện tương thích**, không phải một danh sách biến để reset tùy ý. Trong trường hợp này:

\[
\text{số hạt còn} + \text{số khay đã gieo} = 2
\]

Bất biến này chỉ đúng cho mô hình không có nhặt, vứt hoặc tiêu hạt theo cách khác. Khi thêm cơ chế mới, phải mở rộng sổ tài nguyên, không ép mọi thế giới vào phương trình cũ.

## 6. Giao thức phục hồi: chuẩn bị không đồng nghĩa đã bắt đầu lại

### 6.1. Các state có trách nhiệm khác nhau

| State | Được làm gì | Không được suy ra |
| --- | --- | --- |
| `ACTIVE` | Nhận cạnh đầu vào mới, áp dụng luật | Mọi lần nhấn đều hợp lệ |
| `REVIEW` | Đọc biên bản, chọn phục hồi, đổi thiết lập | Thế giới đã reset |
| `PREPARING` | Chuẩn bị candidate riêng, hiển thị tác động, có thể hủy | Lượt mới đã sẵn sàng để điều khiển |
| `RECOVERY_ERROR` | Giữ dữ kiện cũ, báo không chuẩn bị được, cho chọn lại | Thất bại gameplay tăng thêm |
| `SUCCEEDED` | Hiển thị hoàn thành đã xác nhận | Có thể tiếp tục cấp thưởng khi UI mở lại |
| `BYPASSED` | Đi tiếp theo chính sách nhánh tùy chọn | Người chơi đã hoàn thành thử thách |
| `MENU` | Không còn điều khiển thử thách này | Callback cũ còn quyền công bố |

```mermaid
flowchart TD
    A["Chơi: hành động hợp lệ"] --> B{"Đủ hai khay?"}
    B -- "Có" --> C["Xác nhận thành công một lần"]
    B -- "Chưa" --> D{"Còn lượt?"}
    D -- "Có" --> A
    D -- "Không" --> E["Chốt dữ kiện và mở xem lại"]
    E --> F["Chọn retry, có gợi ý hoặc bỏ qua"]
    F --> G["Chuẩn bị candidate tách biệt"]
    G --> H{"Đúng ticket và đã sẵn sàng?"}
    H -- "Có: retry" --> I["Công bố checkpoint và ID lượt mới"]
    I --> J["Chờ trả đầu vào về trung tính"]
    J --> A
    H -- "Có: bỏ qua" --> K["Bỏ qua, không thưởng hoàn thành"]
    H -- "Bị từ chối" --> L["Giữ thế giới cũ và báo lỗi"]
    L --> F
    G -- "Hủy" --> E
    E -- "Ra menu" --> M["Đổi epoch, vô hiệu callback cũ"]
    G -- "Ra menu" --> M
```

Sơ đồ biểu diễn hợp đồng, không khẳng định engine đã triển khai mọi chuyển trạng thái.

### 6.2. Ba loại danh tính cần tách

- **Epoch cảnh/phiên**: thay khi rời ngữ cảnh. Callback cảnh đã bỏ không được khôi phục state.
- **Attempt**: thay khi một lượt mới được công bố. Đầu vào thuộc lượt trước không được áp lên lượt sau.
- **Operation**: thay cho từng yêu cầu chuẩn bị. Hai yêu cầu retry trong cùng một lượt thất bại không được coi là một.

Một tuple có thể là `{epoch:1, attempt:1, op:3, kind:"retry"}`. Không dùng riêng chuỗi “đang tải” hay riêng ID tài nguyên làm danh tính yêu cầu.

Các số này trong ví dụ là định danh nội bộ một instance chương trình, không phải token bảo mật hay xác thực người dùng.

### 6.3. Candidate phải tách khỏi live state

Một quy trình tốt:

1. Xác nhận lựa chọn đang hợp lệ với biên bản thất bại hiện tại.
2. Tạo candidate từ checkpoint hoặc kế hoạch bỏ qua.
3. Chuẩn bị tài nguyên/kiểm tra phụ thuộc mà chưa nhận gameplay input.
4. Xác nhận đúng operation và chưa bị hủy/rời cảnh.
5. Công bố một lần.
6. Gán ID lượt mới, làm sạch đầu vào đang giữ và yêu cầu một lần về trung tính.

Nếu chuẩn bị lỗi, lựa chọn “thử chuẩn bị lại” không được tự động trừ thêm tài nguyên gameplay. Nếu retry có chi phí theo luật riêng của một trò chơi, chi phí đó cần được công bố và đặt ở giao dịch có thẩm quyền, không gắn vô tình vào mỗi callback thử tải.

### 6.4. Vì sao cần thả rồi nhấn lại?

Giả sử người chơi đang giữ nút gieo khi hết lượt. Cùng nút đó cũng xác nhận retry. Nếu vẫn coi trạng thái giữ là một lần nhấn mới khi lượt bắt đầu, game có thể tự tiêu lượt đầu mà người chơi chưa quyết định.

Giải pháp trong ví dụ là một hàng rào **release-to-rearm**:

- Lượt mới bắt đầu với `armed=false`.
- Cạnh trả về `down=false` của **token lượt mới** mới mở khóa.
- Một cạnh nhấn mới sau đó mới được xử lý.

Trong engine thật còn cần xử lý trục analog, nhiều binding, touch cancel, mất focus và input được xếp hàng trước retry. “Không còn phím nào đang giữ” phải có định nghĩa ở tầng action/input, không chỉ là đặt một biến trong controller về `false`.

## 7. Chương trình tự chứa: luật thất bại và vòng phục hồi

Dán toàn bộ khối sau vào một tệp JavaScript riêng để học, rồi chạy bằng Node.js. Chương trình không đọc/ghi đĩa, không tạo cửa sổ và không phát âm thanh. API mô hình cố tình nhỏ để quan sát ranh giới trạng thái.

- `input` nhận token chụp tại lúc đầu vào được tạo, không tự gắn token mới khi xử lý hàng đợi.
- `prepare` trả ticket và bản tóm tắt; chỉ candidate riêng được tạo.
- `settle(ticket,"ready")` mô phỏng adapter báo candidate đã sẵn sàng, không phải chứng minh một engine thật đã dựng xong.
- `settle(ticket,"rejected")` chỉ là từ chối trước công bố theo hợp đồng này.
- `cancel` hoặc `leave` khiến xác nhận đến muộn không còn hiệu lực.
- Các bản `view()` trả về là bản sao dữ liệu, không phải tham chiếu sửa live state.

```javascript
"use strict";
const assert = require("node:assert/strict");
const copy = x => JSON.parse(JSON.stringify(x));
const MAX_ID = 1000000;
const inc = n => {
  if (!Number.isSafeInteger(n) || n >= MAX_ID) throw Error("counter_limit");
  return n + 1;
};
function makeSession({budget = 4, optional = true} = {}) {
  if (!Number.isSafeInteger(budget) || budget < 2 || budget > 20)
    throw Error("bad_budget");
  if (typeof optional !== "boolean") throw Error("bad_optional");
  const checkpoint = Object.freeze({
    layout: "garden-v1", seeds: 2, planted: Object.freeze([]), left: budget
  });
  let world = copy(checkpoint);
  let phase = "ACTIVE", epoch = 1, attempt = 1, op = 0;
  let held = false, armed = false, guided = false;
  let failure = null, pending = null, error = null;
  let points = 0, completed = false, resolved = false, failures = 0;
  let prefs = {captions: true, textScale: 1.5};
  const events = [];
  const emit = e => {
    events.push(copy(e));
    if (events.length > 16) events.shift();
  };
  const token = () => ({epoch, attempt});
  const sameInput = t =>
    !!t && t.epoch === epoch && t.attempt === attempt;
  const sameTicket = t => !!pending && !!t &&
    t.epoch === pending.epoch && t.attempt === pending.attempt &&
    t.op === pending.op && t.kind === pending.kind;
  const snapshot = () => copy({
    phase, epoch, attempt, op, world, failure, error,
    held, armed, guided, points, completed, resolved, failures,
    preferences: prefs, pending: pending ? {
      ticket: pending.ticket, summary: pending.summary
    } : null, events
  });
  const fail = () => {
    const nextFailures = inc(failures);
    failure = {
      id: epoch + ":" + attempt,
      cause: "TURN_BUDGET_EXHAUSTED",
      planted: [...world.planted],
      missing: ["A", "B"].filter(x => !world.planted.includes(x)),
      left: world.left
    };
    failures = nextFailures;
    phase = "REVIEW";
    armed = false;
    emit({type: "failed", id: failure.id, cause: failure.cause});
  };
  function input(t, down, action = null) {
    if (typeof down !== "boolean") throw Error("bad_edge");
    if (!sameInput(t) || phase !== "ACTIVE") return "ignored";
    if (!down) { held = false; armed = true; return "released"; }
    if (held || !armed) return "ignored";
    if (!action || !["wait", "plant"].includes(action.type))
      throw Error("bad_action");
    if (action.type === "plant" && !["A", "B"].includes(action.bed))
      throw Error("bad_bed");
    held = true;
    if (action.type === "plant" && world.planted.includes(action.bed))
      return "blocked_already_planted";
    // Tất cả dữ liệu ở đây đã hợp lệ; tạo state mới trước khi công bố.
    const next = copy(world);
    next.left -= 1;
    if (action.type === "plant") {
      next.seeds -= 1;
      next.planted.push(action.bed);
      next.planted.sort();
    }
    const wins = next.planted.length === 2;
    if (!wins && next.left === 0) inc(failures);
    world = next;
    if (wins) {
      phase = "SUCCEEDED";
      points = 2;
      completed = true;
      resolved = true;
      armed = false;
      emit({type: "completed", id: epoch + ":" + attempt, points: 2});
      return "completed";
    }
    if (world.left === 0) { fail(); return "failed"; }
    return "committed";
  }
  function prepare(kind, failureId) {
    if (!["REVIEW", "RECOVERY_ERROR"].includes(phase)) return null;
    if (!failure || failure.id !== failureId) return null;
    if (!["retry", "guided_retry", "skip"].includes(kind))
      throw Error("bad_recovery_kind");
    if (kind === "skip" && !optional) return null;
    const nextOp = inc(op);
    const ticket = {epoch, attempt, op: nextOp, kind};
    const candidate = kind === "skip" ? null : copy(checkpoint);
    const summary = kind === "skip"
      ? {action: "skip", retained: "preferences", completion: false,
         points: 0, next: "optional_route"}
      : {action: kind, restoreSeeds: 2, restoreBeds: [],
         restoreTurns: budget, retainPreferences: true,
         guided: kind === "guided_retry"};
    pending = {epoch, attempt, op: nextOp, kind,
               ticket: copy(ticket), summary, candidate};
    op = nextOp;
    phase = "PREPARING";
    error = null;
    return copy({ticket, summary});
  }
  function settle(t, outcome) {
    if (phase !== "PREPARING" || !sameTicket(t)) return false;
    if (!["ready", "rejected"].includes(outcome))
      throw Error("bad_prepare_outcome");
    if (outcome === "rejected") {
      pending = null;
      phase = "RECOVERY_ERROR";
      error = "Không chuẩn bị được lượt mới; lượt cũ chưa bị thay.";
      return true;
    }
    const p = pending;
    if (p.kind === "skip") {
      pending = null;
      phase = "BYPASSED";
      resolved = true;
      // Không tạo sự kiện completed và không thưởng điểm.
      emit({type: "bypassed", id: failure.id, points: 0});
      return true;
    }
    const nextAttempt = inc(attempt);
    const candidate = copy(p.candidate);
    // Trong mô hình đồng bộ, đây là ranh giới công bố duy nhất.
    world = candidate;
    attempt = nextAttempt;
    guided = p.kind === "guided_retry";
    pending = null;
    failure = null;
    error = null;
    phase = "ACTIVE";
    held = false;
    armed = false;
    emit({type: "restarted", attempt, guided});
    return true;
  }
  function cancel(t) {
    if (phase !== "PREPARING" || !sameTicket(t)) return false;
    pending = null;
    phase = "REVIEW";
    error = null;
    return true;
  }
  function setPreferences(next) {
    if (!next || typeof next.captions !== "boolean" ||
        ![1, 1.5, 2].includes(next.textScale))
      throw Error("bad_preferences");
    prefs = {captions: next.captions, textScale: next.textScale};
  }
  function leave() {
    const nextEpoch = inc(epoch);
    epoch = nextEpoch;
    pending = null;
    held = false;
    armed = false;
    phase = "MENU";
  }
  return {token, view: snapshot, input, prepare, settle, cancel,
          setPreferences, leave};
}
function act(s, action) {
  const t = s.token();
  s.input(t, false);
  return s.input(t, true, action);
}
function exhaust(s, n) {
  for (let i = 0; i < n; i++) act(s, {type: "wait"});
}
let checks = 0;
const eq = (a, b) => { assert.deepEqual(a, b); checks++; };
const ok = a => { assert.ok(a); checks++; };
const throws = fn => { assert.throws(fn); checks++; };
function tests() {
  for (const budget of [0, 1, 21, NaN, 2.5, "4"])
    throws(() => makeSession({budget}));
  throws(() => makeSession({optional: 1}));
  for (let budget = 2; budget <= 20; budget++) {
    for (let waits = 0; waits <= budget + 1; waits++) {
      for (const order of [["A", "B"], ["B", "A"]]) {
        const s = makeSession({budget});
        exhaust(s, waits);
        for (const bed of order) act(s, {type: "plant", bed});
        const v = s.view();
        const success = waits <= budget - 2;
        eq(v.phase, success ? "SUCCEEDED" : "REVIEW");
        eq(v.points, success ? 2 : 0);
        eq(v.completed, success);
        eq(v.failures, success ? 0 : 1);
        eq(v.world.seeds + v.world.planted.length, 2);
        ok(v.world.left >= 0 && v.world.left <= budget);
        const frozen = s.view();
        for (let i = 0; i < 3; i++) act(s, {type: "wait"});
        eq(s.view(), frozen);
        if (!success) {
          const old = s.token(), f = v.failure.id, before = copy(v.world);
          eq(s.prepare("retry", "stale-failure"), null);
          const plan = s.prepare("retry", f);
          eq(s.view().world, before);
          eq(s.view().attempt, 1);
          const tampered = {...plan.ticket, op: plan.ticket.op + 1};
          eq(s.settle(tampered, "ready"), false);
          eq(s.cancel(plan.ticket), true);
          eq(s.settle(plan.ticket, "ready"), false);
          const second = s.prepare("guided_retry", f);
          eq(s.settle(second.ticket, "ready"), true);
          eq(s.view().attempt, 2);
          eq(s.view().world, {layout: "garden-v1",
            seeds: 2, planted: [], left: budget});
          eq(s.view().guided, true);
          eq(s.input(old, false), "ignored");
          eq(s.input(old, true, {type: "wait"}), "ignored");
          eq(s.input(s.token(), true, {type: "wait"}), "ignored");
          eq(s.view().world.left, budget);
          act(s, {type: "plant", bed: "A"});
          act(s, {type: "plant", bed: "B"});
          eq(s.view().phase, "SUCCEEDED");
          eq(s.view().points, 2);
          eq(s.view().failures, 1);
        }
      }
    }
  }
  const s = makeSession();
  eq(s.input(s.token(), true, {type:"wait"}), "ignored");
  eq(act(s, {type:"plant", bed:"A"}), "committed");
  const left = s.view().world.left;
  eq(act(s, {type:"plant", bed:"A"}), "blocked_already_planted");
  eq(s.view().world.left, left);
  const before = s.view();
  s.input(s.token(), false);
  const afterRelease = s.view();
  throws(() => s.input(s.token(), true, {type:"plant", bed:"Z"}));
  eq(s.view(), afterRelease);
  exhaust(s, 3);
  eq(s.view().phase, "REVIEW");
  eq(s.view().world.planted, ["A"]);
  const failedWorld = s.view().world;
  s.setPreferences({captions:false, textScale:2});
  const id = s.view().failure.id;
  const first = s.prepare("retry", id);
  first.summary.restoreSeeds = 100;
  first.ticket.op = -1;
  const official = s.view().pending.ticket;
  eq(s.settle(first.ticket, "ready"), false);
  eq(s.settle(official, "rejected"), true);
  eq(s.view().phase, "RECOVERY_ERROR");
  eq(s.view().world, failedWorld);
  eq(s.view().failures, 1);
  const retry = s.prepare("retry", id);
  eq(s.settle(retry.ticket, "ready"), true);
  eq(s.view().preferences, {captions:false, textScale:2});
  eq(s.settle(retry.ticket, "ready"), false);
  const leak = s.view();
  leak.world.seeds = 999;
  eq(s.view().world.seeds, 2);
  const fixed = makeSession({optional:false});
  exhaust(fixed, 4);
  eq(fixed.prepare("skip", fixed.view().failure.id), null);
  const opt = makeSession();
  exhaust(opt, 4);
  const skip = opt.prepare("skip", opt.view().failure.id);
  eq(opt.view().resolved, false);
  eq(opt.settle(skip.ticket, "ready"), true);
  eq(opt.view().phase, "BYPASSED");
  eq(opt.view().resolved, true);
  eq(opt.view().completed, false);
  eq(opt.view().points, 0);
  eq(opt.view().events.some(e => e.type === "completed"), false);
  const gone = makeSession();
  exhaust(gone, 4);
  const abandoned = gone.prepare("retry", gone.view().failure.id);
  const oldEpoch = gone.token();
  gone.leave();
  eq(gone.settle(abandoned.ticket, "ready"), false);
  eq(gone.input(oldEpoch, false), "ignored");
  eq(gone.view().phase, "MENU");
  // Nhiều lượt: bộ nhớ sự kiện vẫn có giới hạn, không tăng điểm do retry.
  const many = makeSession();
  for (let i=0; i<100; i++) {
    exhaust(many, 4);
    const p = many.prepare("retry", many.view().failure.id);
    ok(many.settle(p.ticket, "ready"));
    eq(many.view().points, 0);
    ok(many.view().events.length <= 16);
  }
  eq(many.view().attempt, 101);
  eq(many.view().failures, 100);
  eq(many.view().world.left, 4);
  return checks;
}
function demo() {
  const s = makeSession();
  const oldToken = s.token();
  exhaust(s, 3);
  act(s, {type:"plant", bed:"A"});
  const f = s.view().failure.id;
  const rejected = s.prepare("retry", f);
  s.settle(rejected.ticket, "rejected");
  const canceled = s.prepare("guided_retry", f);
  s.cancel(canceled.ticket);
  eq(s.settle(canceled.ticket, "ready"), false);
  const confirmed = s.prepare("guided_retry", f);
  s.settle(confirmed.ticket, "ready");
  eq(s.input(oldToken, true, {type:"wait"}), "ignored");
  act(s, {type:"plant", bed:"A"});
  act(s, {type:"plant", bed:"B"});
  const v = s.view();
  return {phase:v.phase, attempt:v.attempt, failures:v.failures,
    points:v.points, planted:v.world.planted, turnsLeft:v.world.left,
    guided:v.guided, preferences:v.preferences};
}
tests();
const result = demo();
console.log(JSON.stringify({checks, demo:result}, null, 2));

```

### 7.1. Kết quả chạy mẫu

```json
{
  "checks": 5736,
  "demo": {
    "phase": "SUCCEEDED",
    "attempt": 2,
    "failures": 1,
    "points": 2,
    "planted": ["A", "B"],
    "turnsLeft": 2,
    "guided": true,
    "preferences": {
      "captions": true,
      "textScale": 1.5
    }
  }
}
```

Đầu ra trên đã được kiểm tra bằng runtime Node. Số assertion bao gồm bộ tình huống biên và hai kiểm tra trong demo; không phải số người chơi, số lượt playtest hay một phép đo hiệu năng.

### 7.2. Đọc các quyết định thiết kế trong mã

**Thành công giải quyết trước hết ngân sách.** `wins` được tính từ candidate sau hành động. Hai khay đầy ở lượt cuối cho `SUCCEEDED`, không cho `REVIEW`. Đảo thứ tự này là đổi luật, không chỉ refactor.

**Một khay chỉ nhận một hạt.** Lần gieo trùng trả về `blocked_already_planted`, không tiêu lượt. Cạnh nhấn đó vẫn được xem là đã dùng: giữ phím không trở thành một chuỗi thử tự động. Một lần nhấn khác cần release mới.

**Biên bản thất bại giữ kết quả trước reset.** `failure.planted` và `failure.missing` là dữ kiện đã chốt. Candidate retry không sửa chúng trước công bố.

**Retry là một operation có thể hủy.** Sau `cancel`, `pending=null`; `settle` cũ trả `false`. Lần chuẩn bị kế tiếp có `op` mới ngay cả khi epoch và attempt chưa đổi.

**Số lượt chơi chỉ tăng khi retry đã sẵn sàng.** Bấm “Thử lại” không lập tức tăng attempt. Một lần chuẩn bị bị từ chối không được báo thành một lần thất bại gameplay mới.

**Bỏ qua không giả thành công.** `BYPASSED` có `resolved=true` vì nhánh tùy chọn đã có quyết định, nhưng `completed=false`, `points=0` và không có sự kiện `completed`. Một màn tiếp theo được mở bởi `resolved` cần biết chính sách này; thành tích chỉ đọc `completed` không bị cấp nhầm.

**Dữ liệu và thiết lập được phân tầng.** Hạt/khay/lượt thuộc checkpoint; phụ đề/cỡ chữ thuộc preferences; hướng dẫn nội dung thuộc lượt mới. Không có một lệnh “reset tất cả” gom ba miền lại.

**Giới hạn bộ nhớ và miền số được ghi rõ.** Nhật ký chỉ giữ 16 sự kiện gần nhất, không phải biên bản lưu bền. Bộ đếm ID có giới hạn; vượt miền sẽ báo lỗi thay vì wrap về ID cũ. Dự án dài hạn cần một chính sách vòng đời khác trước khi chạm giới hạn, không được bỏ guard chỉ vì khó tái hiện.

### 7.3. Trace quan trọng hơn một dòng “PASS”

Demo thực hiện:

1. Ba hành động chờ, rồi gieo A bằng lượt cuối.
2. Chốt một thất bại với A đã gieo và B còn thiếu.
3. Chuẩn bị retry thường nhưng bị từ chối; chưa reset thế giới.
4. Chuẩn bị retry có gợi ý rồi hủy; callback ready cũ bị bỏ.
5. Chuẩn bị lại, nhận ready hợp lệ và công bố attempt 2.
6. Bỏ đầu vào mang token attempt 1.
7. Người chơi trả đầu vào về trung tính rồi gieo A và B bằng hai lần nhấn mới.
8. Xác nhận 2 điểm một lần, còn 2 lượt, giữ phụ đề và cỡ chữ.

Nếu bạn chỉ kiểm tra state cuối, một lỗi “tự gieo A do phím giữ khi retry” có thể vẫn tạo đúng hai khay ở cuối. Bởi vậy bài kiểm tra cả state trung gian, token và số lượt đã dùng.

### 7.4. Phạm vi mà các phép thử thực sự bao phủ

Các kiểm thử trong mã bao gồm:

- Ngân sách từ 2 đến 20 và các vị trí hành động chờ khác nhau.
- Hai thứ tự gieo A/B và biên hoàn thành đúng lượt cuối.
- Bảo toàn tổng hạt cộng số khay đã gieo.
- Không nhận thêm hành động sau kết thúc.
- Không thay thế giới trong khi chỉ chuẩn bị.
- Ticket sửa sai, đã hủy hoặc thuộc cảnh cũ không công bố.
- Chuẩn bị bị từ chối giữ đúng state.
- Đầu vào cũ và phím giữ chưa rearm không dùng lượt.
- Bỏ qua nhánh tùy chọn không cấp điểm hoàn thành.
- 100 lần retry không làm nhật ký tăng vô hạn.

Chúng **không** bao phủ:

- Thứ tự thực tế giữa callback thiết bị, UI và engine.
- Tính sẵn sàng vật lý của cảnh hoặc collider sau khôi phục.
- Độ dễ đọc của phông chữ, narration, hit target, focus thật.
- Khả năng tìm thấy nút, hiểu thông báo, cảm giác công bằng.
- Ghi đĩa, tải save, crash, rollback mạng hoặc đồng bộ đám mây.
- Một proof cho mọi thiết kế checkpoint hoặc mọi engine.

Các kết luận như “không gian checkpoint này đủ tài nguyên” chỉ đúng trong mô hình hai khay đơn giản và giả định không có hành động tiêu hạt khác.

## 8. Từ mô hình sang engine mà không đánh đồng các tầng

### 8.1. Một coordinator có thẩm quyền

Một cấu trúc có thể dùng:

- **Rule controller**: nhận action, commit thay đổi và kết quả.
- **Recovery coordinator**: giữ failure record, checkpoint, token và quyền công bố.
- **Scene adapter**: chuẩn bị node/tài nguyên tách biệt hoặc dùng quy trình thay cảnh đã thiết kế.
- **Feedback presenter**: biến state thành chữ, icon, narration và focus.
- **Input router**: chuyển quyền gameplay ↔ UI, chụp token vào event lúc xếp hàng.

Presenter không quyết định thành công từ lúc hoạt ảnh kết thúc. Adapter không được tự tặng điểm sau khi dựng node. Input router không được lấy action cũ rồi “hợp thức hóa” bằng token mới.

Một callback cần mang identity do operation đang khởi chạy chụp lại. Gọi `currentAttempt()` ở cuối callback chỉ cho bạn attempt hiện tại, không chứng minh công việc đó được tạo cho attempt ấy.

### 8.2. Tải lại scene không tự khôi phục đúng chính sách

Trong Godot 4.5, `SceneTree.reload_current_scene()` tạo lại scene hiện tại từ PackedScene gốc và trả mã lỗi. Điều này không tự mô tả checkpoint, dữ liệu giữ trong autoload, phần thưởng đã commit hay cài đặt người dùng. Phải đặc tả chúng ở tầng ứng dụng. Xem [SceneTree](https://docs.godotengine.org/en/4.5/classes/class_scenetree.html).

Đối với đổi scene, tài liệu cũng mô tả một khoảng chuyển tiếp khi scene cũ rời cây trước scene mới; `scene_changed` là điểm có thể chờ để truy cập scene mới. Tín hiệu engine không thay thế mọi kiểm tra “sẵn sàng để chơi” riêng của dự án, chẳng hạn dữ liệu checkpoint, camera, quyền input và vùng spawn.

Khi chỉ reset một phần scene, cần xác nhận:

- Node cũ không còn giữ signal/timer có thể tác động lượt mới.
- State mô phỏng được thiết lập trước khi mở input.
- Quan hệ world/player/inventory đồng nhất.
- Camera và UI đọc cùng revision state.
- Vị trí bắt đầu không bị cản hoặc rơi vào một chu kỳ reset ngay lập tức.

### 8.3. Pause có nghĩa cụ thể, không phải một phép thần kỳ

Theo [hướng dẫn pausing của Godot 4.5](https://docs.godotengine.org/en/4.5/tutorials/scripting/pausing_games.html), trạng thái pause và process mode quyết định phần nào ngừng xử lý; signal vẫn có thể gọi hàm đã kết nối ngay cả khi node không process. Do đó, vẫn phải kiểm tra token trong callback. Chỉ tạm dừng gameplay không làm callback bất đồng bộ biến mất.

Thiết lập hộp thoại xem lại để vẫn nhận điều hướng trong lúc gameplay dừng. Kiểm tra riêng các timer nếu dự án dùng chúng: API có các lựa chọn theo pause và time scale, không nên đoán mọi timer đều dừng giống mô phỏng.

Trong chương trình Node của bài không có timer theo thời gian thật; mỗi action hợp lệ là một lượt. Nút UI chờ 30 giây không khiến bộ đếm lượt giảm. Khi chuyển sang real-time game, bạn phải chọn miền đồng hồ, xử lý pause/focus và kiểm thử lại, không thay “lượt” bằng “giây” theo tên biến.

### 8.4. Thứ tự frame, input và lifecycle

[Node của Godot 4.5](https://docs.godotengine.org/en/4.5/classes/class_node.html) phân biệt process theo frame và physics process theo nhịp cố định, đồng thời có đường `_unhandled_input` cho event chưa được UI xử lý. Đây là các điểm tích hợp hữu ích, không phải bảo đảm rằng chỉ cần dùng một callback là loại hết press-through.

Một ca engine tối thiểu nên ghi:

1. ID input đã xếp hàng và token tại lúc nhận.
2. ID failure đã commit.
3. Lần chuyển quyền sang UI.
4. ID chuẩn bị và kết quả.
5. ID lượt được công bố.
6. Lần về trung tính đầu tiên.
7. Action gameplay đầu tiên được chấp nhận.

Không đưa dữ liệu thiết bị hoặc thông tin cá nhân không cần thiết vào log chỉ để chứng minh thứ tự. Có thể dùng ID nội bộ và sự kiện tối thiểu trong môi trường thử nghiệm.

## 9. Trình bày lựa chọn để người chơi thật có thể sử dụng

### 9.1. Câu hỏi đầu tiên không nên là “bạn có muốn chịu lại mọi thứ không?”

Một hộp thoại ví dụ:

**Hết lượt gieo**

“Khay A đã gieo; khay B còn trống. Thử lại từ bàn gieo sẽ trả cả hai khay về trống, khôi phục 2 hạt và 4 lượt.”

- Thử lại.
- Xem gợi ý rồi thử lại.
- Bỏ qua thử thách tùy chọn.
- Ra menu.

Có thể cho một màn xem lại trước khi mở danh sách lựa chọn. Không buộc người chơi xem lại dài hoặc nghe lại một narration không thể ngắt ở mọi lần thất bại.

Mục tiêu là giúp quyết định, không ép một trình tự cảm xúc. Người chơi có thể đã biết nguyên nhân và muốn retry; cũng có thể muốn dừng ngay.

### 9.2. Mô tả thay đổi và phần giữ lại

Với một lựa chọn có thể mất tiến trình, đưa bản xem trước rõ:

- “Thử lại từ bàn gieo: đặt lại các khay của lượt này.”
- “Nhật ký câu chuyện không thay đổi.”
- “Phụ đề và cỡ chữ được giữ.”
- “Bỏ qua nhánh này không nhận 2 điểm hoàn thành.”

Nếu không có nhật ký trong trò chơi, không hiển thị câu mẫu ấy chỉ vì nó xuất hiện trong tài liệu. UI phải sinh từ chính sách thật, không từ một mẫu chung cho mọi màn.

[Xbox XAG 115 về lỗi và thao tác có hậu quả](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-115-error-messages) nhấn mạnh nhận biết/sửa lỗi và cơ hội xem xét, xác nhận hoặc đảo ngược thao tác trước khi gây thay đổi khó khôi phục. Áp dụng vào màn retry: nói rõ mất gì và giữ gì; đừng biến một nút “Tiếp tục” mơ hồ thành lệnh bỏ toàn bộ tiến trình.

Không phải mọi retry nhỏ đều cần thêm một hộp “Bạn chắc chứ?”; xác nhận thừa có chi phí. Cần đặt xác nhận ở lựa chọn có hậu quả khó đoán hoặc khó đảo ngược, thay vì bù cho nhãn nút thiếu rõ ràng.

### 9.3. Không đặt đồng hồ trừng phạt trên quyết định phục hồi

Người chơi cần thời gian để đọc, nghe, định hướng và chọn. Trong ví dụ, không có timer ép retry. [Xbox XAG 116](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-116-time-limits) phân biệt giới hạn thời gian của UI không phải cơ chế gameplay cốt lõi với một giới hạn là bản chất của thử thách.

Ngân sách bốn **lượt gameplay** của khu vườn không cho phép tự suy ra rằng hộp thoại xem lại cũng nên tự hết sau bốn giây. Hai thứ thuộc các hợp đồng khác nhau.

Nếu một ứng dụng có lý do bắt buộc cho thời hạn ngoài gameplay, phải kiểm tra toàn bộ hướng dẫn hiện hành, phương án thay đổi/gia hạn/tắt và điều gì xảy ra khi hết hạn; bài này không đưa ra một thời hạn mặc định an toàn cho mọi trường hợp.

### 9.4. Focus, phương thức và tín hiệu

[Xbox XAG 113](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-113-ui-focus-handling) yêu cầu focus đủ rõ và không đi vào phần tử vô hình/ngoài màn. Với recovery UI của bài:

- Gán focus ban đầu cho lựa chọn không gây mất dữ liệu bất ngờ.
- Cho biết lựa chọn đang focus bằng hơn một dấu hiệu thị giác phù hợp.
- Chặn gameplay input khi dialog có quyền input.
- Giữ một đường ra có thể dùng bằng bàn phím/tay cầm.
- Khi mở cài đặt rồi quay lại, trả focus về một lựa chọn hợp lệ, không về node đã bị hủy.
- Nếu danh sách lựa chọn thay đổi, không giữ index cũ rồi kích hoạt nhầm lựa chọn mới.

“Đã thiết lập focus” trong code không chứng minh indicator thật được render trong vùng an toàn, hay narration thật đọc đúng. Các bằng chứng ấy cần kiểm tra trên build.

Thông tin quan trọng không nên chỉ là viền đỏ hoặc một tiếng chuông. Theo [Xbox XAG 103](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-103-additional-cues), cần đường tín hiệu khác phù hợp với nhu cầu người chơi. Chữ cộng hình dạng giúp không phụ thuộc màu nhưng vẫn là thị giác; muốn hỗ trợ không nhìn màn hình phải có đường không thị giác truyền đủ thông tin, chứ không chỉ thêm icon.

### 9.5. Hỗ trợ không phải lời phán xét

Mô tả cụ thể: “Hiện thứ tự gieo đề xuất”, “Không giới hạn lượt”, “Giảm tốc độ” có ích hơn nhãn đánh giá năng lực người chơi. [Xbox XAG 108](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-108-difficulty-options) là nguồn tham khảo cho tùy chọn độ khó theo cơ chế, đổi tùy chọn mà không mất tiến trình và ngôn ngữ không miệt thị.

Trong sản phẩm thật, không được tự bật/tắt hỗ trợ tiếp cận vì nhìn thấy nhiều thất bại. Một người muốn luyện trong luật cũ, người khác muốn thay một yêu cầu đầu vào, người khác muốn bỏ qua. Hãy để họ biết lựa chọn và hậu quả; không suy diễn tình trạng cá nhân từ số lần thất bại.

## 10. Thiết kế retry có khả năng học, không chỉ lặp

### 10.1. Một lần thử lại hữu ích cho phép thay một quyết định

Hỏi ba câu:

1. Người chơi biết điều gì mới sau lần trước?
2. Họ có thể thay đổi điều gì ở lần tiếp theo?
3. Hệ thống có làm rõ mối liên hệ giữa thay đổi và kết quả không?

Nếu cả ba câu đều không có đáp án, “Thử lại” có thể chỉ là phát lại. Có thể cần:

- Một checkpoint sớm hơn để thay lựa chọn tài nguyên.
- Thực hành một thao tác riêng mà không mất tiến trình chính.
- Một bảng nhắc luật theo yêu cầu.
- Giữ nguyên seed/thời tiết cho lần kiểm tra một chiến lược.
- Hoặc cho thấy rõ rằng thế giới thay đổi và luật mới nào áp dụng.

Không phải retry nào cũng phải tất định giống hệt nhau. Nhưng nếu sự khác biệt của môi trường làm người chơi không thể hiểu thay đổi của mình, cần một công cụ so sánh hoặc một giai đoạn luyện có kiểm soát.

### 10.2. Đừng đồng nhất “thấy thông báo” với “hiểu nguyên nhân”

Các tầng bằng chứng khác nhau:

- Hệ thống đã tạo semantic message.
- Presenter đã nhận message.
- Layout báo vùng chứa có thể hiển thị.
- Thiết bị/narrator đã trình bày.
- Người chơi nhận ra nội dung.
- Người chơi giải thích hoặc dùng được thông tin đó.
- Lần thử tiếp theo cho thấy một điều chỉnh phù hợp.

Một ACK render không đủ cho các kết luận cuối. Một lượt thành công sau bật gợi ý cũng không tự chứng minh gợi ý là nguyên nhân; có thể người chơi chỉ quen thao tác hơn.

### 10.3. Quan sát có giới hạn, tôn trọng quyền dừng

Khi làm playtest thật, có thể giao một nhiệm vụ nhỏ và hỏi sau lượt: “Theo bạn, điều gì khiến lượt vừa rồi kết thúc?” Không hỏi dẫn dắt “Bạn có thấy mình hết lượt vì chờ ba lần không?” nếu đang kiểm tra khả năng hiểu nguyên nhân.

Cần:

- Thông báo cách thử, dữ liệu định thu và quyền dừng/bỏ qua câu hỏi.
- Không cố tình tạo khó chịu để lấy bằng chứng.
- Tách lỗi kỹ thuật và gián đoạn khỏi thất bại gameplay.
- Tách người mới khỏi người đã biết màn khi so sánh.
- Ghi người không retry và lý do họ tự nguyện chia sẻ, không tự gán “không có động lực”.
- Chỉ giữ dữ liệu cần thiết, không suy đoán chẩn đoán sức khỏe.
- Sửa một rào cản rồi kiểm tra lại trên cùng phạm vi điều kiện thích hợp.

Trong bài không có tuyển người, thu dữ liệu thật hoặc phép thử hiệu quả học tập. Những bước trên là quy trình thiết kế để áp dụng khi có sự tham gia tự nguyện.

### 10.4. Một bảng chẩn đoán ví dụ

| Quan sát | Diễn giải có thể cần kiểm tra | Thay đổi nhỏ để thử |
| --- | --- | --- |
| Người chơi đọc “thiếu B” nhưng tìm lại A | Nhãn khay khó phân biệt, hoặc camera đổi góc | Giữ nhãn ổn định và một điểm định hướng |
| Biết thiếu B nhưng retry vẫn tự chờ một lượt | Input giữ hoặc hàng đợi cũ lọt qua | Kiểm thử token và release barrier |
| Không retry sau khi xem mất tiến trình | Có thể chi phí reset quá lớn hoặc người chơi muốn dừng | Nêu chi phí rõ, cung cấp một phạm vi retry khác; không kết luận thay người chơi |
| Hoàn thành ngay sau lỗi kỹ thuật | Backend đã công bố nhưng UI hiểu sai ACK | Đối chiếu state, không tự ghi một thất bại kỹ năng |
| Bỏ qua nhưng bảng thành tích tăng | Lẫn `resolved` với `completed` | Tách hai cờ và nguồn cấp thưởng |

Bảng này nêu giả thuyết, không phải kết luận về một nhóm người cụ thể.

## Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân có thể | Sửa và ca kiểm tra |
| --- | --- | --- |
| “Thất bại” dù gieo khay cuối đúng lượt cuối | Kiểm tra timeout trước success | Chạy budget 2 với A rồi B: phải thành công ở lượt còn 0 |
| Hành động bị chặn vẫn trừ lượt | Trừ chi phí trước validation | Gieo A hai lần: lần hai không đổi hạt/lượt |
| Thông báo nói không gieo được A nhưng A đang đầy | Đọc dữ liệu sai thời điểm hoặc từ hiệu ứng | Chốt record sau action commit, trước reset |
| Retry chuẩn bị lỗi làm thất bại tăng | Trộn lỗi kỹ thuật với kết quả gameplay | Từ chối hai lần chuẩn bị: failure count không tăng |
| Nhấn retry là scene cũ biến mất ngay và không còn đường quay lại | Chưa có kế hoạch rollback/đối chiếu | Thiết kế rõ adapter trước công bố; mô hình candidate riêng giữ thế giới cũ |
| Hủy rồi vẫn bị chuyển cảnh | Callback không gắn operation | Hủy op 1, gửi ready op 1: bị bỏ |
| Callback của cảnh bỏ rồi khôi phục state | Thiếu epoch | Prepare rồi ra menu, gửi ready: giữ menu |
| Lượt mới tự mất một lượt | Input cũ hoặc phím giữ trở thành action mới | Gửi token cũ và một press mới trước release: không action |
| Retry giữ A đầy nhưng cấp lại 2 hạt | Khôi phục một phần checkpoint không nhất quán | Kiểm tra seeds + planted = 2 sau mỗi lần reset |
| Bỏ qua được thưởng như hoàn thành | Một cờ “xong” dùng cho mọi nghĩa | `BYPASSED`: resolved true, completed false, points 0 |
| Cỡ chữ/phụ đề trở về mặc định | Reset preferences cùng state lượt | Đổi textScale=2, retry, kiểm tra vẫn là 2 |
| Focus vẫn trỏ vào nút đã ẩn | Giữ index hoặc reference hết vòng đời | Mở settings, đổi lựa chọn khả dụng, quay lại và kiểm tra focus thật |
| Nhật ký retry tăng không giới hạn | Giữ mọi event như log lưu bền | Lặp 100 lần: bộ đệm vẫn không quá 16 theo chính sách mẫu |
| Kiểm thử xanh nhưng người chơi không hiểu | Mới kiểm logic, chưa kiểm trình bày/người dùng | Phân loại bằng chứng; kiểm build và quan sát tự nguyện |
| Cứ nhiều thất bại là tự giảm độ khó | Suy diễn ý định và làm đổi điều kiện ngoài mong muốn | Đề nghị tùy chọn có mô tả, cho giữ luật cũ |
| “Không biết” bị báo “chắc chắn thua” | Ép bất định vào boolean kết quả | Tách pending/không đủ bằng chứng và đối chiếu trước retry có tác dụng ngoài hệ thống |

## Bài thực hành

Mỗi bài dưới đây bắt đầu từ dữ kiện được nêu riêng; không cộng dồn state giữa các bài. Có thể dùng chương trình mẫu để tự kiểm tra nhưng nên viết dự đoán trước khi chạy.

### Bài 1. Biên lượt cuối và hành động sau kết thúc

Tạo hai session riêng, cùng `budget=3`, checkpoint có 2 hạt và hai khay trống.

- Session X: `wait`, `plant(A)`, `plant(B)`.
- Session Y: `wait`, `wait`, `plant(A)`, `plant(B)`.

Mỗi hành động sử dụng `act`, tức có release và press mới. Tính phase, hạt còn, khay đã gieo, lượt còn, điểm và failure count của hai session. Giải thích tại sao hành động cuối của Y không được ghi nhận.

**Sản phẩm:** hai hàng state cuối và quy tắc ưu tiên success/timeout viết bằng một câu.

### Bài 2. Retry bị từ chối, hủy và đầu vào cũ

Bắt đầu một session `budget=4`. Dùng bốn hành động `wait` để kết thúc attempt 1. Chụp token `old={epoch:1,attempt:1}` và ID failure `"1:1"`.

1. Chuẩn bị `retry`, nhận ticket op 1, rồi `settle(...,"rejected")`.
2. Chuẩn bị `guided_retry`, nhận ticket op 2, rồi hủy.
3. Gửi ready muộn cho op 2.
4. Chuẩn bị `retry`, nhận op 3 và settle ready hợp lệ.
5. Gửi release rồi press `wait` bằng token `old`.
6. Gửi press `wait` bằng token mới, nhưng chưa release bằng token mới.
7. Dùng `act` gieo A bằng token hiện tại.

Tính phase, attempt, failure count, cờ guided và world cuối. Xác định bước nào không được dùng lượt và vì sao.

**Sản phẩm:** bảng thời điểm công bố và một assertion bảo vệ ngân sách lượt mới.

### Bài 3. Ngân sách quay lại quyết định có ý nghĩa

Các khoảng sau đã được đo bằng cùng một đồng hồ, được phân đoạn không chồng nhau trong một nghiên cứu giả lập:

- Hiểu kết quả: 2 s.
- Chọn: 1 s.
- Chuẩn bị: 3 s.
- Lặp phần đã biết: 18 s.
- Định hướng: 4 s.

Phương án sửa chỉ giảm lặp xuống 6 s và định hướng xuống 2 s. Có ba lần phục hồi trước lần hoàn thành.

Tính tổng phục hồi cũ, mới và phần giảm. Sau đó giải thích ba điều **không** thể kết luận từ số này: tổng thời gian phiên, cảm giác vui/công bằng và khả năng áp dụng cho người chơi khác.

**Sản phẩm:** phép tính và ba giới hạn diễn giải, không gọi đây là dữ liệu người chơi thật.

### Bài 4. Reset một nửa checkpoint

Đây là một mô hình riêng có đúng hai hạt, không có nguồn hay sink hạt khác ngoài gieo. Checkpoint ban đầu:

`{seeds:2, planted:[], left:4}`.

Thế giới thất bại:

`{seeds:1, planted:["A"], left:0}`.

Một hàm retry sai trả:

`{seeds:2, planted:["A"], left:4}`.

1. Bất biến nào bị vi phạm?
2. Nếu chọn “reset toàn lượt”, state đúng là gì?
3. Nếu trò chơi cố ý cho “giữ khay A rồi tiếp tục”, số hạt phải là bao nhiêu để bảo toàn tài nguyên? Ngân sách mới nên được xác định như thế nào?
4. Người chơi có preferences `{captions:false,textScale:2}`; nên giữ hay xóa khi retry theo chính sách bài mẫu?

**Sản phẩm:** hai chính sách nhất quán, kèm câu UI phân biệt chúng. Không khẳng định cả hai chính sách tạo cùng độ khó.

### Bài 5. Bỏ qua khác hoàn thành

Tạo session `optional=true`, `budget=4`, rồi chờ bốn lượt. Chuẩn bị `skip` nhưng chưa settle.

Ghi `phase`, `resolved`, `completed`, `points` lúc đang chuẩn bị. Sau settle ready, ghi lại các trường đó và số event `completed`.

Lặp ý tưởng với một session riêng `optional=false`: `prepare("skip",failureId)` nên trả gì? Viết một nhãn hiển thị trung thực cho trạng thái bỏ qua.

**Sản phẩm:** ba snapshot ngắn và một kiểm thử đảm bảo bỏ qua không nhận điểm hoàn thành.

### Bài 6. Giải thích đúng bằng chứng, không tự bịa nguyên nhân

Viết hàm thuần `explain(v)` nhận một view tối giản, trả `{title, detail}`. Dùng bốn input độc lập:

1. `{phase:"REVIEW",failure:{cause:"TURN_BUDGET_EXHAUSTED",missing:["B"],left:0}}`.
2. `{phase:"RECOVERY_ERROR",failure:{cause:"TURN_BUDGET_EXHAUSTED",missing:["A","B"],left:0}}`.
3. `{phase:"REVIEW",failure:{cause:"UNKNOWN_CODE",missing:["B"],left:0}}`.
4. `{phase:"BYPASSED",completed:false,points:0}`.

Quy tắc:

- Chỉ input 1 được giải thích rằng hết lượt và còn thiếu B.
- Input 2 phải nói chưa chuẩn bị được lượt mới, không tăng failure count hay khẳng định checkpoint đã mất.
- Input 3 không được đoán người chơi chậm hoặc không thấy B.
- Input 4 không được dùng nhãn “Hoàn thành thành công”.

**Sản phẩm:** hàm và bốn expected output. Nêu thêm một phép kiểm trên UI thật mà kiểm thử hàm không thay thế được.

<details>
<summary>Tự đối chiếu các bài tập</summary>

### Bài 1

| Session | Phase | Hạt | Khay | Lượt | Điểm | Thất bại |
| --- | --- | ---: | --- | ---: | ---: | ---: |
| X | SUCCEEDED | 0 | A, B | 0 | 2 | 0 |
| Y | REVIEW | 1 | A | 0 | 0 | 1 |

X gieo khay thứ hai ở lượt cuối, nên success được giải quyết trước timeout. Y đã kết thúc ngay sau gieo A; lời gọi gieo B trả ignored, không có quyền thay state.

### Bài 2

- Sau từ chối op 1: RECOVERY_ERROR, attempt 1, world còn 0 lượt và 2 hạt, chưa gieo khay nào.
- Hủy op 2: REVIEW; ready của op 2 trả false.
- Ready của op 3: ACTIVE, attempt 2, guided false, checkpoint 4 lượt/2 hạt/hai khay trống.
- Token old không có quyền release hoặc press cho attempt 2.
- Press mới trước release đúng token vẫn bị chặn bởi armed=false.
- `act plant(A)` tạo release mới hợp lệ rồi gieo: world có 1 hạt, A, 3 lượt; failure count vẫn là 1.

Một assertion hữu ích ngay sau bước 6 là `eq(s.view().world.left,4)`. Cuối bài: ACTIVE, attempt 2, failures 1, guided false, points 0. Lần chuẩn bị bị từ chối không phải một thất bại gameplay khác.

### Bài 3

Cũ: 2 + 1 + 3 + 18 + 4 = 28 s mỗi lần, ba lần là 84 s.

Mới: 2 + 1 + 3 + 6 + 2 = 14 s mỗi lần, ba lần là 42 s.

Giảm: 42 s tổng phần phục hồi được định nghĩa. Chưa có thời gian thực hiện từng lượt thử, nên chưa có tổng phiên. Chưa có quan sát cảm nhận hoặc kết quả học, nên chưa có kết luận vui/công bằng. Đây là số giả lập trong cùng điều kiện; không đại diện người chơi hay thiết bị khác.

### Bài 4

State sai có 2 hạt còn + 1 khay đã gieo = 3, vượt tổng 2.

- Reset toàn lượt: `{seeds:2,planted:[],left:4}`.
- Giữ A: `seeds:1,planted:["A"]`; phải có chính sách ngân sách được công bố, ví dụ cho 2 lượt để gieo B hoặc giữ nguyên ngân sách nếu đó là một thiết kế khác. Không suy ra con số từ phương trình hạt.
- Theo bài mẫu, preferences không đổi.

Nhãn phân biệt có thể là “Thử lại toàn lượt: 2 hạt, hai khay trống, 4 lượt” và “Tiếp tục có hỗ trợ: giữ A, 1 hạt, 2 lượt”. Phương án thứ hai là thay đổi thiết kế, không có trong `makeSession` hiện tại và không được giả định đã kiểm thử.

### Bài 5

- Chuẩn bị: PREPARING, resolved=false, completed=false, points=0.
- Ready: BYPASSED, resolved=true, completed=false, points=0; event completed có 0 phần tử.
- Không tùy chọn: prepare skip trả null, giữ REVIEW.

Nhãn: “Đã bỏ qua thử thách tùy chọn; không nhận điểm hoàn thành.” Nếu hệ thống thành tích của sản phẩm có chính sách khác, cần định nghĩa và thông báo riêng, không tái sử dụng một cờ không rõ nghĩa.

### Bài 6

Một cách triển khai:

```javascript
function explain(v) {
  if (v.phase === "RECOVERY_ERROR") {
    return {
      title: "Chưa thể thử lại",
      detail: "Chưa chuẩn bị được lượt mới. Hãy chọn lại hoặc ra menu."
    };
  }
  if (v.phase === "BYPASSED") {
    return {
      title: "Đã bỏ qua thử thách tùy chọn",
      detail: "Không nhận điểm hoàn thành."
    };
  }
  if (v.phase === "REVIEW" &&
      v.failure?.cause === "TURN_BUDGET_EXHAUSTED" &&
      v.failure.left === 0 &&
      Array.isArray(v.failure.missing) &&
      v.failure.missing.every(x => ["A","B"].includes(x))) {
    return {
      title: "Hết lượt gieo",
      detail: "Khay còn trống: " + v.failure.missing.join(", ") + "."
    };
  }
  return {
    title: "Cần xem lại kết quả",
    detail: "Chưa có giải thích đã xác nhận cho nguyên nhân này."
  };
}
```

Expected output theo thứ tự:

1. Hết lượt gieo / Khay còn trống: B.
2. Chưa thể thử lại / Chưa chuẩn bị được lượt mới. Hãy chọn lại hoặc ra menu.
3. Cần xem lại kết quả / Chưa có giải thích đã xác nhận cho nguyên nhân này.
4. Đã bỏ qua thử thách tùy chọn / Không nhận điểm hoàn thành.

Hàm chỉ làm projection cho input tối giản đã định nghĩa. Trong sản phẩm phải kiểm tra hợp đồng dữ liệu đầu vào, bản địa hóa và không đưa chuỗi tùy ý vào markup. Kiểm thử logic không chứng minh chữ tiếng Việt không bị cắt, focus đã xuất hiện hoặc narration thật truyền đạt được nội dung.

</details>

## Câu hỏi tự kiểm tra

1. Tại sao “không nhận được ACK” không tự động có nghĩa là một hành động đã thất bại?
2. Khác biệt giữa “khay A đã được chuẩn bị để gieo” và “khay A đã được ghi nhận đã gieo” nằm ở đâu?
3. Trong ca mẫu, tại sao một lần gieo trùng không làm giảm lượt?
4. Vì sao chỉ kiểm tra attempt không đủ để loại callback của một retry đã hủy?
5. Điểm nào trong mã là ranh giới công bố lượt mới?
6. Tại sao `resolved=true` không đủ để cấp phần thưởng hoàn thành?
7. Khi cỡ chữ và phụ đề bị reset sau retry, lỗi nằm ở độ khó hay phân tầng state?
8. Để kết luận người chơi hiểu nguyên nhân hơn sau một thay đổi, còn cần bằng chứng gì ngoài 5.736 assertion?

<details>
<summary>Đối chiếu lập luận</summary>

1. ACK có thể đến muộn hoặc bị mất trong một hệ thống ngoài mô hình. Cần biết giao thức công bố và đối chiếu state. Mô hình trong bài chỉ từ chối chuẩn bị trước công bố.
2. Candidate hoặc hiệu ứng là ý định/trình bày. Kết quả chỉ có thẩm quyền sau action commit và kiểm luật.
3. Luật định nghĩa đây là điều kiện không hợp lệ có thể sửa tại chỗ. Nếu game khác muốn thu phí, đó phải là luật được công bố và kiểm thử riêng.
4. Hai operation có thể cùng epoch và attempt. Op ID phân biệt từng lần chuẩn bị; hủy làm pending cũ hết hiệu lực.
5. Nhánh ready hợp lệ tạo bản sao candidate, gán world và tăng attempt trước khi trở lại ACTIVE. Đây là công bố đồng bộ trong bộ nhớ, không phải giao dịch engine hay lưu đĩa.
6. Một nhánh có thể được giải quyết bằng bỏ qua; completed mới biểu diễn hoàn thành, và nguồn cấp thưởng phải theo chính sách đó.
7. Là lỗi phân tầng hoặc chính sách reset, không thể sửa triệt để bằng tăng lượt gameplay.
8. Kiểm tra build, input/focus/narration phù hợp, nhiệm vụ hiểu nguyên nhân không dẫn dắt, sự tham gia tự nguyện, dữ liệu đủ và phân tích giới hạn. Assertion chỉ hỗ trợ logic mô hình.

</details>

## Checklist nghiệm thu

Trước khi coi vòng thất bại–retry đã sẵn sàng cho đánh giá người chơi, xác nhận:

- [ ] Điều kiện thành công/thất bại và thứ tự ưu tiên ở cùng một nơi có thẩm quyền.
- [ ] Hành động bị chặn không bị gắn nhầm với kết thúc lượt.
- [ ] Biên bản cuối lượt đọc đúng state đã commit, không đọc từ hiệu ứng đã reset.
- [ ] Mỗi lựa chọn cho biết phần giữ, phần đặt lại và chi phí.
- [ ] Candidate và live state tách biệt; lỗi chuẩn bị có đường quay lại rõ.
- [ ] Hủy/rời cảnh vô hiệu callback cũ; nhiều operation trong cùng attempt không lẫn nhau.
- [ ] Input cũ, phím giữ và focus không lọt vào action đầu lượt mới.
- [ ] Cài đặt tiếp cận không bị reset theo checkpoint.
- [ ] Bỏ qua không vô tình cấp sự kiện/phần thưởng hoàn thành.
- [ ] Hộp thoại không tự hết giờ ngoài chính sách đã đánh giá.
- [ ] Chữ, focus và phương thức phản hồi đã được kiểm trên build, không chỉ bằng biến boolean.
- [ ] Dữ liệu playtest, nếu có, có sự tham gia tự nguyện và không gán lỗi kỹ thuật thành lỗi người chơi.

Danh sách này là công cụ nghiệm thu nội bộ cho bài học, không phải chứng nhận khả năng tiếp cận hoặc bảo đảm chất lượng cho mọi sản phẩm.

**Kết luận thiết kế:** một thất bại có ích không chỉ nói “chưa đạt”. Nó giữ một bản giải thích đáng tin, chỉ ra lựa chọn có thể thực hiện, và bảo đảm rằng khi người chơi quyết định thử lại, hệ thống thực sự bắt đầu một lượt mới nhất quán.

## Tài liệu tham khảo

Các liên kết dưới đây được mở kiểm tra khi biên soạn. Hướng dẫn và API hỗ trợ các điểm thiết kế được dẫn trong bài; không xác nhận số lượt, điểm, chi phí thời gian, mã nguồn hay kết quả học tập của ví dụ khu vườn. Khóa phiên bản engine trước khi áp dụng API; đường dẫn tài liệu trực tuyến có thể thay đổi.

1. [Xbox XAG 109 — Objective clarity](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-109-objective-clarity): mục tiêu có thể xem lại và chỉ dẫn nhiệm vụ. Bài chỉ dùng phần nguyên tắc liên quan, không triển khai toàn bộ hướng dẫn.
2. [Xbox XAG 115 — Error messages](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-115-error-messages): nhận biết/sửa lỗi và xem xét thao tác có hậu quả.
3. [Xbox XAG 116 — Time limits](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-116-time-limits): phạm vi UI không phải cơ chế gameplay cốt lõi và quyền điều chỉnh thời hạn.
4. [Xbox XAG 113 — UI focus handling](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-113-ui-focus-handling): focus luôn nhận biết được trong giao diện.
5. [Xbox XAG 103 — Additional cues](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-103-additional-cues): tín hiệu khác ngoài một kênh cảm giác hoặc chỉ màu.
6. [Xbox XAG 108 — Difficulty options](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-108-difficulty-options): lựa chọn theo cơ chế, ngôn ngữ tôn trọng và thay đổi hỗ trợ.
7. [Godot 4.5 — SceneTree](https://docs.godotengine.org/en/4.5/classes/class_scenetree.html): đổi/reload scene, mã lỗi, timer và điểm scene mới được thêm vào cây.
8. [Godot 4.5 — Pausing games and process mode](https://docs.godotengine.org/en/4.5/tutorials/scripting/pausing_games.html): process mode và signal trong lúc pause.
9. [Godot 4.5 — Node](https://docs.godotengine.org/en/4.5/classes/class_node.html): vòng đời node, process/physics và đường input chưa được UI nhận.
