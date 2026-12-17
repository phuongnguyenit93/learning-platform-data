# Giới hạn số lần sinh lại và dùng bố cục dự phòng khi không tìm được màn hợp lệ

> **Trọng tâm bài học:** Thiết kế bộ điều phối sinh màn có giới hạn số ứng viên, công việc từng lượt, quỹ thường cộng dồn và quỹ xác minh dự phòng riêng. **Nguyên tắc cốt lõi:** Chỉ công bố layout sau kết luận hợp lệ; hết ngân sách là `UNKNOWN`, không phải bằng chứng `INVALID`, và dự phòng cũng phải qua cùng cổng kiểm tra trước khi được dùng.

## Mục tiêu học tập

- Viết điều kiện dừng cho cả số ứng viên lẫn lượng công việc, thay vì chỉ đặt một vòng `for` bên ngoài thuật toán có thể chạy mãi bên trong.
- Tách kết luận `INVALID` khỏi `UNKNOWN`: thiếu ngân sách kiểm tra không phải bằng chứng màn không thể hoàn thành.
- Cấp trước ngân sách xác minh dự phòng, không để các lần thử thông thường tiêu hết phần việc cần cho đường thoát.
- Sinh seed theo chỉ số lần thử để việc thử lại có thể tái lập, không phụ thuộc số lần lấy ngẫu nhiên của ứng viên trước.
- Chỉ trả dữ liệu chơi khi ứng viên hoặc dự phòng đã được kiểm tra dưới cùng hợp đồng quy tắc.
- Phân biệt “dữ liệu hợp lệ trong mô hình” với “scene đã sẵn sàng cho người chơi”, rồi thiết kế hủy yêu cầu và chặn kết quả cũ ở ranh giới tích hợp engine.

Một bộ sinh màn có thể tạo ra nhiều ứng viên không đạt yêu cầu trước khi tìm được bố cục dùng được. Điều đáng lo không chỉ là “màn ngẫu nhiên này xấu”, mà là hệ thống vẫn tiếp tục thử khi người chơi đã chờ quá lâu, bộ kiểm tra chưa kết luận, hoặc cấu hình hiện tại vốn không có lời giải.

Bài này thiết kế **bộ điều phối có điểm kết thúc rõ ràng**: cho phép thử trong ngân sách, chỉ công bố dữ liệu đã được xác minh, chuyển sang bố cục dự phòng có kiểm tra, và trả lỗi có thể xử lý nếu ngay cả dự phòng cũng không đạt. Đó là một phần của nguyên mẫu trò chơi đáng tin cậy, tương tự việc vòng cập nhật, điều khiển, vật lý, đồ họa và âm thanh phải có hợp đồng rõ ràng thay vì tự sửa lỗi hộ nhau.

Ví dụ xuyên suốt là một nhà kính ảo. Người chơi đi trên các ô sàn để đến bàn kiểm tra và lối ra. Không có chiến đấu, vật cản ngoài đời hay cơ chế truy cập hệ thống thật. Bộ sinh và bộ kiểm tra bên dưới chỉ làm việc với dữ liệu số; chưa dựng scene, collider, camera hay giao diện.

## 1. Bối cảnh, kiến thức đầu vào và phạm vi

Cần biết mảng, hàng đợi, duyệt đồ thị theo chiều rộng, hàm thuần và khái niệm seed. Không cần học thuật toán sinh phòng phức tạp: trọng tâm là cách bao bọc bộ sinh và bộ kiểm tra để chúng thất bại có kiểm soát.

**Phạm vi chứng minh của ví dụ:** lưới hữu hạn, đi bốn hướng, liên kết hai chiều, không tiêu hao chìa khóa, không cửa một chiều, không vật cản thay đổi theo thời gian. Các ô sàn phải cùng một thành phần liên thông, bao gồm điểm bắt đầu, checkpoint và lối ra. Checkpoint là điểm có thể đến, **không phải** điểm bắt buộc phải ghé trước khi ra ngoài. Nếu trò chơi yêu cầu checkpoint bắt buộc, khóa–cửa hoặc trạng thái vật phẩm, cần thay bộ kiểm tra và tăng phiên bản quy tắc; không lấy chứng nhận liên thông của bài này làm bằng chứng cho những luật chưa mô hình hóa.

## 2. Vì sao “thử lại tối đa ba lần” vẫn chưa đủ?

### 2.1. Vòng lặp ngoài hữu hạn không làm vòng lặp trong hữu hạn

Giả sử bộ điều phối cho phép ba ứng viên. Trong mỗi ứng viên, bộ sinh cứ chọn ngẫu nhiên một ô trống cho đến khi đặt đủ phòng. Nếu không còn chỗ mà nó vẫn tìm tiếp, ứng viên đầu tiên đã có thể làm treo luồng gọi. Hai lượt còn lại chưa bao giờ được sử dụng.

Một ví dụ khác: bộ sinh kết thúc nhanh nhưng bộ kiểm tra duyệt trạng thái vị trí, chìa khóa, công tắc và đồ vật mà không đặt trần trạng thái. Ba lần gọi kiểm tra vẫn có thể tốn quá nhiều thời gian hoặc bộ nhớ.

Cần kiểm soát ít nhất ba tầng:

| Tầng | Câu hỏi phải trả lời | Cách giới hạn trong bài |
|---|---|---|
| Bộ điều phối | Được khởi động bao nhiêu ứng viên? | `maxAttempts` |
| Một ứng viên | Được sinh và kiểm tra bao nhiêu bước? | `perAttemptWork` |
| Toàn nhánh thông thường | Các ứng viên cộng lại được dùng bao nhiêu bước? | `normalWork` |
| Nhánh dự phòng | Còn đủ bước để xác minh bố cục dự phòng không? | `fallbackWork`, cấp riêng |

Một lượt không được đặt lại `normalWork` về ban đầu. Nếu cứ hết ngân sách toàn cục là tạo một công việc mới với cùng quyền thử, hệ thống vẫn có vòng lặp vô hạn, chỉ nằm ở tầng cao hơn.

### 2.2. Thử lại không sửa được điều kiện bất khả thi

Yêu cầu “mỗi phòng rộng ít nhất bốn ô”, “có sáu phòng không chồng nhau”, “toàn bản đồ chỉ có chín ô” là xung đột về điều kiện. Đổi seed không làm diện tích tăng lên.

Ngay cả khi điều kiện có lời giải, xác suất thành công có thể thấp vì cách đề xuất quá yếu. Tăng số lần thử khi chưa biết tỷ lệ thành công chỉ chuyển chi phí sang thời gian chờ. Nên ghi riêng:

- Lỗi cấu hình trước khi sinh.
- Ứng viên thực sự bị bác bởi quy tắc cụ thể.
- Ứng viên chưa có kết luận vì hết ngân sách.
- Lỗi lập trình bên trong bộ sinh hay bộ kiểm tra.
- Tần suất phải dùng dự phòng.

Đó là các vấn đề khác nhau, cần cách sửa khác nhau. “Không tìm được màn” không đủ chi tiết để quyết định tăng ngân sách, sửa bộ sinh hay sửa cấu hình.

### 2.3. Dự phòng là đường vận hành bình thường

Một bố cục dự phòng đơn giản nhưng hoạt động được có thể giữ trải nghiệm liền mạch hơn màn sinh ngẫu nhiên đã bị nới lỏng luật âm thầm. Người chơi không nên nhận một bản đồ không thể đi tiếp chỉ vì hệ thống rất muốn báo thành công.

Tuy nhiên, dự phòng cũng là nội dung có thể lỗi: sai kích thước, thiếu tài nguyên, dùng checkpoint của phiên bản cũ hoặc không phù hợp cấu hình vận động mới. Vì vậy dự phòng không được đặc cách bỏ qua cổng xác minh.

## 3. Hợp đồng kết quả: thành công, không hợp lệ và chưa biết

### 3.1. Ba kết luận của một phép kiểm tra

Dùng ba ý nghĩa tách biệt:

- **VALID:** đã hoàn thành các kiểm tra bắt buộc trong phạm vi mô hình và tìm được bằng chứng đạt yêu cầu.
- **INVALID:** đã tìm được một phản ví dụ hoặc vi phạm xác định, chẳng hạn một ô sàn tách rời điểm bắt đầu, marker bị chặn, giá trị ô ngoài schema.
- **UNKNOWN:** chưa đủ bằng chứng vì bước sinh hoặc bước kiểm tra bị dừng bởi trần công việc.

Một bộ kiểm tra có thể kết luận `INVALID` sớm khi thấy lỗi schema. Nó không cần duyệt nốt tất cả ô sau khi đã thấy một giá trị bất hợp lệ. Ngược lại, việc chưa tìm thấy đường trong phần đồ thị đã duyệt không tự động chứng minh không có đường trong toàn đồ thị.

Trong mã bên dưới, bộ kiểm tra chỉ trả `VALID` hoặc `INVALID` khi đã kết luận. Bộ điều phối tạo bản ghi `UNKNOWN` nếu phải dừng tác vụ còn dang dở. Cách tách này giúp chính sách ngân sách không lẫn vào quy tắc hình học.

### 3.2. Trạng thái của cả yêu cầu không trùng trạng thái của ứng viên

Cả yêu cầu có ba kết quả cuối:

| Trạng thái | Có trường `layout`? | Ý nghĩa |
|---|---|---|
| `DATA_READY` | Có | Dữ liệu ứng viên hoặc dự phòng đã qua bộ kiểm tra mô hình |
| `FAILED` | Không | Không có dữ liệu được phép bàn giao |
| `CANCELLED` | Không | Bên gọi đã hủy, không bắt đầu dự phòng chỉ để hoàn thành cho đủ |

`DATA_READY` chưa có nghĩa asset đã nạp xong, scene đã được thêm vào cây, input đã gán đúng hay người chơi đã xuất hiện ở vị trí an toàn. Tên trạng thái cố ý nhắc rằng đây mới là kết quả của tầng dữ liệu.

Nguồn dữ liệu thành công cũng cần rõ:

- `GENERATED`: một ứng viên thông thường được chấp nhận.
- `FALLBACK`: nhánh dự phòng được xác minh và chấp nhận.

Cả hai đều có thể chơi được theo cùng luật dữ liệu, nhưng cần tách để theo dõi chất lượng bộ sinh. Nếu báo tất cả là “sinh thành công”, tỷ lệ lỗi của bộ sinh sẽ bị che đi.

### 3.3. Không lấy ứng viên cuối cùng làm dự phòng

Ứng viên cuối có thể là ứng viên chưa kiểm tra xong. Trả nó ra ngoài khi hết ngân sách biến `UNKNOWN` thành “có lẽ dùng được”.

Dự phòng cần là nội dung hoặc mẫu xây dựng riêng với chi phí bị chặn, chẳng hạn hành lang thẳng có điểm bắt đầu, checkpoint và lối ra ở các ô xác định. Nó không nên gọi lại chính vòng tìm kiếm ngẫu nhiên vừa thất bại.

Nếu dự phòng không hợp lệ: trả `FAILED/FALLBACK_INVALID`, không có `layout`. Nếu ngân sách dự phòng quá ngắn để kết luận: trả `FAILED/FALLBACK_UNKNOWN`. Nếu quy trình bị lỗi lập trình: trả `FAILED/INTERNAL_ERROR`. Ba mã này không thể thay thế cho nhau.

## 4. Tính ngân sách bằng công việc, không giả làm thời gian CPU

### 4.1. Định nghĩa một đơn vị trước khi đếm

Trong mô hình của bài, một lần gọi `step()` của tác vụ con tương ứng một đơn vị công việc:

- Sinh giá trị một ô, hoặc ép một marker thành ô sàn.
- Kiểm tra giá trị một ô theo schema.
- Lấy một phần tử khỏi hàng đợi duyệt.
- Xét một láng giềng.
- Kiểm tra một ô trong lượt xác minh liên thông cuối.

Bộ điều phối trừ đúng một đơn vị trước khi gọi tác vụ con. Không có trường hợp nhận một kết quả sau khi đã tiêu vượt trần rồi mới kiểm tra ngân sách.

Đơn vị này không phải nanô giây hay số lệnh máy. Tạo đối tượng, băm seed, kiểm tra cấu hình, sao chép dự phòng có kích thước bị chặn, đóng băng mảng và tạo ticket vẫn có chi phí thật. Chúng không được tính là một bước duyệt trong sổ đơn vị này. Mọi vòng lặp ấy đều bị chặn bởi kích thước đầu vào và giới hạn tĩnh của bài; khi tích hợp phải đo chi phí thực trên thiết bị mục tiêu.

Nói “không vượt 372 bước thông thường” là đúng theo hợp đồng bộ đếm. Nói “chắc chắn xong trong 372 microgiây” là không có cơ sở.

### 4.2. Dành riêng phần việc cho dự phòng

Gọi:

- (A): số lượt khởi động tối đa.
- (B_a): trần công việc cho một ứng viên, gồm cả sinh và kiểm tra.
- (B_n): trần cộng dồn của nhánh thông thường.
- (B_f): trần xác minh dự phòng.

Khi đó số đơn vị tác vụ con dùng cho nhánh thông thường không vượt `min(B_n, A * B_a)`. Tổng đơn vị của hai nhánh không vượt:

`min(B_n, A * B_a) + B_f`.

Đây là trần của mô hình công việc, không phải thời gian hoàn tất của cả trò chơi. Nó cũng không bao gồm một quá trình nạp asset không được kiểm soát bên ngoài công việc này.

Nếu chỉ có một quỹ tổng, phải khóa phần dự phòng trước khi phân phối phần thông thường. Không cho ứng viên thường vay hết phần xác minh dự phòng rồi sau đó hy vọng dự phòng đủ nhanh.

Ngân sách dự phòng lớn hơn hoặc bằng chi phí xác minh đã biết là một điều kiện cấu hình nên kiểm tra trước khi phát hành. Mã vẫn cho phép ngân sách nhỏ để minh họa `UNKNOWN` và kiểm thử fail-closed; nó không âm thầm nâng ngân sách.

### 4.3. Quy ước biên phải được viết trước

Các câu hỏi dễ tạo lỗi lệch một đơn vị:

- Lượt thử bắt đầu từ chỉ số 0 hay 1?
- `maxAttempts=3` có nghĩa ba ứng viên hay ứng viên đầu cộng ba lần thử lại?
- Một kết luận hợp lệ xuất hiện đúng ở bước cuối được phép có được nhận không?
- Nếu hai trần cạn cùng lúc, mã nguyên nhân ưu tiên là gì?
- Hết ngân sách trước khi khởi động có ghi một ứng viên giả không?

Trong bài:

1. `maxAttempts=3` là ba ứng viên, chỉ số 0, 1, 2.
2. Kết quả hợp lệ ở đơn vị cuối cùng **được chấp nhận**.
3. Không còn quỹ thông thường trước khi khởi động thì không tăng số lượt đã khởi động.
4. Khi một ứng viên đang chạy chạm cả trần lượt lẫn trần tổng, kiểm tra trần của ứng viên trước. Ở bước tiếp theo, cổng khởi động ưu tiên hết số lượt trước hết quỹ tổng. Đây là quy ước chẩn đoán, không làm tăng ngân sách.
5. Hủy yêu cầu được ưu tiên trước khi dùng đơn vị tiếp theo.
6. Kết quả đã cuối cùng không bị thay đổi bởi các lần gọi `step()` hay `cancel()` đến muộn.

### 4.4. Thời gian thực và watchdog

Trong bản tích hợp, có thể bổ sung hạn thời gian theo đồng hồ đơn điệu và chia việc thành các lát nhỏ cho mỗi khung hình. Godot cung cấp `Time.get_ticks_usec()` và `get_ticks_msec()` cho khoảng thời gian đơn điệu, khác đồng hồ lịch có thể được điều chỉnh. Trên Web, High Resolution Time định nghĩa đồng hồ dùng cho `performance.now()`; đây không phải cam kết mọi phép đo có độ phân giải vô hạn. [Godot Time 4.5](https://docs.godotengine.org/en/4.5/classes/class_time.html), [W3C High Resolution Time](https://www.w3.org/TR/hr-time-3/).

Một hạn thời gian được kiểm tra giữa các bước chỉ giúp được khi mỗi bước trả quyền điều khiển. Đặt hẹn giờ bên cạnh một hàm đồng bộ không bao giờ trả về không làm hàm ấy tự ngắt. Nếu cần cô lập việc nặng trong Web Worker, thiết kế truyền dữ liệu và xử lý kết thúc worker rõ ràng; cơ chế đó khác hoàn toàn việc chỉ đặt một biến `cancelled` trong vòng lặp đang chiếm luồng. [WHATWG Web workers](https://html.spec.whatwg.org/multipage/workers.html#dom-worker-terminate).

Mẫu chạy dưới đây không dùng thời gian máy làm tiêu chí chọn ứng viên. Nhờ đó, cùng cấu hình và phiên bản cho cùng kết quả, dù một máy cần nhiều khung hình hơn. Nếu bổ sung deadline thực khiến kết quả chuyển sang dự phòng ở các thời điểm khác nhau, phải lưu lý do deadline và chấp nhận rằng kết quả chạy lại có thể khác.

## 5. Seed của lần thử và nội dung cần lưu để tái hiện

### 5.1. Không dùng một luồng ngẫu nhiên toàn cục cho mọi lượt

Nếu ứng viên 0 tiêu thêm 100 số ngẫu nhiên sau khi sửa thuật toán, ứng viên 1 không nên nhận một đoạn ngẫu nhiên khác chỉ vì bị đứng sau nó.

Thiết kế trong bài suy seed từ các thành phần có định danh:

- Phiên bản bộ sinh và bộ tạo số giả ngẫu nhiên.
- Kích thước và ngưỡng ô sàn của cấu hình.
- Seed gốc dạng văn bản.
- Nhãn `attempt` và chỉ số ứng viên.

Sau đó mỗi ứng viên tạo một trạng thái PRNG riêng. Sửa lượng công việc của ứng viên trước không làm thay seed theo chỉ số của ứng viên sau. Các trường được đóng khung bằng độ dài để tránh nhập nhằng giữa những tổ hợp văn bản.

FNV-1a 32 bit và xorshift32 trong ví dụ là mô hình giảng dạy, không phải hàm mật mã và không chứng minh các luồng độc lập thống kê. Không tuyên bố seed 32 bit là không bao giờ va chạm. Cùng seed cũng chưa đủ để tái hiện nếu phiên bản thuật toán, nội dung hoặc thứ tự duyệt thay đổi.

Godot cho phép tạo các instance `RandomNumberGenerator` có seed và state riêng, đồng thời lưu ý thuật toán bên dưới là chi tiết cài đặt. Vì vậy không dựa vào việc cập nhật engine rồi vẫn nhận cùng bố cục chỉ nhờ giữ seed. [Godot RandomNumberGenerator 4.5](https://docs.godotengine.org/en/4.5/classes/class_randomnumbergenerator.html).

### 5.2. Tách seed của nội dung khỏi chính sách dừng

Trong mã, thay `normalWork` không thay seed của ứng viên 0. Điều này thuận tiện để kiểm tra: ứng viên đó có thể đạt khi cấp đủ 124 bước, nhưng thành `UNKNOWN` khi chỉ cấp 123 bước; nội dung đề xuất không bị đổi để che vấn đề.

Ticket kết quả lưu cả nội dung liên quan và chính sách:

| Nhóm | Trường quan trọng |
|---|---|
| Quy tắc | Phiên bản bộ sinh, validator, PRNG, điều phối |
| Cấu hình | Kích thước, ngưỡng sàn, seed, các giới hạn |
| Từng ứng viên | Chỉ số, seed, công việc đã dùng, pha, trạng thái, mã lý do |
| Dự phòng | ID, phiên bản, nguyên nhân chuyển nhánh |
| Kết quả | Nguồn được nhận, biểu diễn cố định của layout nếu có |

Biểu diễn `canonical()` trong bài là chuỗi cố định phục vụ so sánh nội bộ, không phải chữ ký số, hash bảo mật hay chuẩn canonical JSON tổng quát. Để tái hiện đầy đủ trên máy khác vẫn cần đúng mã, đúng nội dung dự phòng theo phiên bản và đúng hợp đồng số học. Khi lưu một ca hỏng, có thể lưu thêm layout chuẩn hóa đã gây lỗi trong kho artifact phát triển có giới hạn dung lượng; đừng chỉ lưu một ID nội dung có thể bị sửa tại chỗ.

Nhật ký runtime ở đây bị chặn bởi số lượt thử, tối đa 12 bản ghi. Không ghi toàn bộ bản đồ mỗi bước và không để hàng triệu lỗi lặp lại làm tràn bộ nhớ.

## 6. Ví dụ hoàn chỉnh: nhà kính 5×3 và một cổng nhận dữ liệu duy nhất

Sản phẩm của case là chương trình Node.js tự chứa ở mục 7: nhận cấu hình `BASE` và asset dự phòng, điều phối đến một kết quả cuối rồi xuất JSON đối chiếu ở mục 7.1. Đầu ra chỉ có `layout` khi `status=DATA_READY`, kèm nguồn `GENERATED/FALLBACK`, sổ công việc và ticket phiên bản; các nhánh `FAILED/CANCELLED` không được công bố dữ liệu chơi. Các ca 124/123 bước thường, 56/55 bước dự phòng và asset sai là tiêu chí nghiệm thu của cùng sản phẩm, không phải các snippet không liên quan.

### 6.1. Đầu vào và quy tắc mô hình

Nhà kính có chiều rộng 5, cao 3, tổng cộng 15 ô. Gốc tọa độ ở góc trên trái, chỉ số tuyến tính bằng `y * width + x`. Đi bốn hướng, không đi chéo.

Ba marker nằm trên hàng giữa:

- Start: chỉ số 5.
- Checkpoint: chỉ số 7.
- Exit: chỉ số 9.

Ô 1 là sàn, ô 0 là phần không đi được. Bộ sinh lấy một byte thấp của PRNG cho mỗi ô; byte nhỏ hơn `openThreshold` tạo sàn. Sau đó ép ba marker thành sàn. Ngưỡng 0 và 256 là hai ca biên chủ động: chỉ có các marker, hoặc toàn bộ là sàn. Đây không phải công thức được suy ra từ một engine.

Bộ kiểm tra đòi:

1. Schema, kích thước và marker khớp cấu hình đã chốt.
2. Mỗi ô chỉ có giá trị 0 hoặc 1.
3. Ba marker đều trên sàn.
4. Tất cả ô sàn thuộc thành phần liên thông của start.

Với luật đi hai chiều không trạng thái, điều kiện 4 làm mọi ô sàn có đường tới exit. Nó mạnh hơn chỉ kiểm start có đường tới exit vì còn bác cả đảo sàn không dùng được. Đây là **lựa chọn thiết kế của mô hình**, không phải yêu cầu đúng cho mọi bộ sinh.

### 6.2. Vì sao các phần được tách như vậy?

- **Chốt cấu hình trước khi cấp tác vụ:** không để width thay giữa sinh và kiểm tra, cũng không cấp phát một mảng khổng lồ rồi mới nhận ra cấu hình sai.
- **Tách generator và validator:** một hàm sinh xong không được tự khẳng định sản phẩm của mình đã hợp lệ.
- **Giấu layout chưa được nhận:** `snapshot()` chỉ cho tiến độ kỹ thuật; người gọi không thể lấy mảng đang điền dở để dựng một phần màn.
- **Dự phòng là hành lang xác định:** không gọi lại quá trình ngẫu nhiên thất bại. Hành lang vẫn phải qua đúng validator.
- **Chấp nhận ở kết luận cuối của validator:** ngân sách điều phối không được sửa kết luận chuyên môn.
- **Không tự retry lỗi lập trình:** exception bên trong trở thành `INTERNAL_ERROR`, không bị ghi thành “layout vô nghiệm”.

Dự phòng có một hàng sàn nối cả ba marker. Các hàng khác bị chặn. Nó đơn giản và có thể kém đa dạng, nhưng phù hợp hợp đồng liên thông đã công bố. Bố cục dự phòng cho một profile kích thước/collider/luật khác phải được thiết kế và xác minh riêng.

### 6.3. Tính chi phí chính xác của ca mẫu

Gọi `N = width * height`, `R` là số ô sàn được BFS thực sự đến.

Bộ sinh dùng:

- N bước điền ô.
- 3 bước ép marker.

Bộ kiểm tra hợp lệ dùng:

- N bước kiểm schema.
- R bước lấy ô khỏi hàng đợi.
- 4R bước xét láng giềng, gồm cả cạnh vượt biên bị bỏ qua.
- 1 bước nhận ra hàng đợi đã rỗng.
- N bước xác minh mọi ô sàn đã được đến.

Tổng kiểm tra hợp lệ là `2N + 5R + 1`. Một ứng viên toàn sàn dùng `N + 3 + 7N + 1 = 8N + 4` bước. Với N = 15, kết luận hợp lệ xuất hiện ở bước 124.

Dự phòng có R = width = 5, nên cần `2*15 + 5*5 + 1 = 56` bước xác minh. Việc xây dựng mảng dự phòng từ mẫu hành lang là vòng lặp bị chặn, không được tính trong sổ bước validator này.

Với ngưỡng 0 của ca 5×3, ba marker không kề nhau. Một ứng viên dùng 18 bước sinh và 29 bước tìm ra sàn tách rời, tổng 47. Ba ứng viên bị bác dùng 141 bước thông thường; sau đó dự phòng dùng 56 bước. Tổng sổ công việc là 197, không phải kết quả đo 197 mili giây.

### 6.4. Luồng quyết định

```mermaid
flowchart TD
    A["Chốt cấu hình và snapshot dự phòng"] --> B{"Còn quyền khởi động ứng viên?"}
    B -- "Có" --> C["Seed theo chỉ số; sinh từng bước"]
    C --> D{"Còn quỹ ứng viên và quỹ thường?"}
    D -- "Có" --> E["Sinh xong thì kiểm tra từng bước"]
    E --> F{"Đã có kết luận?"}
    F -- "Chưa" --> D
    F -- "INVALID" --> B
    F -- "VALID" --> G["DATA_READY: GENERATED"]
    D -- "Không" --> H["Ghi UNKNOWN, không xuất layout"]
    H --> B
    B -- "Không" --> I["Dùng quỹ riêng kiểm dự phòng"]
    I --> J{"Kết luận dự phòng"}
    J -- "VALID" --> K["DATA_READY: FALLBACK"]
    J -- "INVALID hoặc hết quỹ" --> L["FAILED: không có layout"]
    A --> M["Hủy được kiểm trước bước tiếp theo"]
    M --> N["CANCELLED: không tự chạy dự phòng"]
```

Sơ đồ diễn tả chính sách, không phải chứng minh khả năng chơi trên engine. Trường hợp hết tổng quỹ trong lúc một ứng viên đang chạy chuyển thẳng sang dự phòng sau khi ghi `UNKNOWN`; trường hợp chỉ hết quỹ một ứng viên còn có thể khởi động lượt sau.

## 7. Chương trình tự chứa: điều phối có ngân sách và dự phòng

Đoạn JavaScript sau chạy bằng Node.js, không cần package ngoài. Lưu riêng đoạn mã thành một file `.cjs` trong môi trường thực hành của người học rồi chạy bằng `node ten-file.cjs`. Các assertion dùng `node:assert/strict`; cần kiểm tra phiên bản Node đang dùng có hỗ trợ các cú pháp và hàm tiêu chuẩn trong ví dụ. [Node.js Assert](https://nodejs.org/api/assert.html).

Chương trình không truy cập file, mạng, engine, đồng hồ thực hoặc thiết bị đầu vào. Nó kiểm tra logic bằng dữ liệu cố định và nhiều cấu hình seed, không đo thời gian chờ của game.


```javascript
"use strict";
const assert = require("node:assert/strict");
let checks = 0;
function check(ok, label) { checks++; assert.ok(ok, label); }
function same(a, b, label) {
  checks++; assert.deepStrictEqual(a, b, label);
}
const VERSIONS = Object.freeze({
  generator: "garden-grid-v1",
  validator: "connected-floor-v1",
  rng: "xorshift32-v1",
  orchestration: "bounded-job-v1"
});
function integer(v, lo, hi) {
  return Number.isSafeInteger(v) && v >= lo && v <= hi;
}
function compile(raw) {
  const keys = ["seed", "width", "height", "openThreshold",
    "maxAttempts", "perAttemptWork", "normalWork", "fallbackWork"];
  if (!raw || typeof raw !== "object" || Array.isArray(raw)
      || Object.keys(raw).length !== keys.length
      || keys.some(k => !Object.hasOwn(raw, k))
      || typeof raw.seed !== "string"
      || !/^[A-Za-z0-9_-]{1,32}$/.test(raw.seed)
      || !integer(raw.width, 3, 15) || raw.width % 2 !== 1
      || !integer(raw.height, 3, 15) || raw.height % 2 !== 1
      || !integer(raw.openThreshold, 0, 256)
      || !integer(raw.maxAttempts, 0, 12)
      || !integer(raw.perAttemptWork, 1, 100000)
      || !integer(raw.normalWork, 0, 100000)
      || !integer(raw.fallbackWork, 0, 100000)) {
    throw new TypeError("CONFIG_INVALID");
  }
  return Object.freeze(Object.fromEntries(keys.map(k => [k, raw[k]])));
}
function framed(parts) {
  return parts.map(p => {
    const s = String(p);
    return s.length + ":" + s;
  }).join("");
}
function fnv32(text) {
  let h = 2166136261;
  for (let i = 0; i < text.length; i++) {
    h = Math.imul(h ^ text.charCodeAt(i), 16777619) >>> 0;
  }
  return h;
}
function configKey(c) {
  return framed([c.width, c.height, c.openThreshold]);
}
function seedFor(c, attemptIndex) {
  return fnv32(framed([
    VERSIONS.generator, VERSIONS.rng, configKey(c),
    c.seed, "attempt", attemptIndex
  ])) || 0x6d2b79f5;
}
function rng32(seed) {
  let x = seed >>> 0;
  if (x === 0) throw new TypeError("ZERO_RNG_STATE");
  return () => {
    x ^= x << 13; x ^= x >>> 17; x ^= x << 5;
    return x >>> 0;
  };
}
function markers(c) {
  const row = (c.height - 1) / 2;
  return Object.freeze({
    start: row * c.width,
    checkpoint: row * c.width + (c.width - 1) / 2,
    exit: row * c.width + c.width - 1
  });
}
function freezeLayout(c, cells) {
  return Object.freeze({
    width: c.width, height: c.height, ...markers(c),
    cells: Object.freeze(cells)
  });
}
function makeGenerator(c, seed) {
  const n = c.width * c.height;
  const cells = new Array(n);
  const next = rng32(seed);
  const fixed = Object.values(markers(c));
  let i = 0, marked = 0, done = false;
  return {
    step() {
      if (done) throw new Error("GENERATOR_REUSED_AFTER_DONE");
      if (i < n) {
        cells[i++] = (next() & 255) < c.openThreshold ? 1 : 0;
        return { done: false };
      }
      cells[fixed[marked++]] = 1;
      if (marked === fixed.length) {
        done = true;
        return { done: true, layout: freezeLayout(c, cells) };
      }
      return { done: false };
    }
  };
}
function defaultFallback(c) {
  const cells = new Array(c.width * c.height).fill(0);
  const { start, exit } = markers(c);
  for (let i = start; i <= exit; i++) cells[i] = 1;
  return Object.freeze({
    id: "straight-corridor",
    version: "1",
    layout: freezeLayout(c, cells)
  });
}
function snapshotFallback(asset, c) {
  if (asset === undefined) return defaultFallback(c);
  // Only bounded, plain application data is in this teaching contract.
  // Invalid shape becomes a validator failure, never a published level.
  const l = asset && asset.layout;
  const n = c.width * c.height;
  if (!asset || typeof asset.id !== "string"
      || !/^[A-Za-z0-9_-]{1,32}$/.test(asset.id)
      || typeof asset.version !== "string"
      || !/^[A-Za-z0-9._-]{1,32}$/.test(asset.version)
      || !l || !Array.isArray(l.cells) || l.cells.length !== n) {
    return Object.freeze({
      id: "invalid-asset", version: "invalid", layout: null
    });
  }
  return Object.freeze({
    id: asset.id, version: asset.version,
    layout: Object.freeze({
      width: l.width, height: l.height,
      start: l.start, checkpoint: l.checkpoint, exit: l.exit,
      cells: Object.freeze(l.cells.slice())
    })
  });
}
function makeValidator(l, c) {
  const n = c.width * c.height, expected = markers(c);
  const shapeOK = l && l.width === c.width && l.height === c.height
    && l.start === expected.start
    && l.checkpoint === expected.checkpoint && l.exit === expected.exit
    && Array.isArray(l.cells) && l.cells.length === n;
  let phase = "SCHEMA", i = 0, head = 0, current = -1, edge = 0;
  let done = false;
  const seen = new Uint8Array(n), queue = [];
  function end(state, code) {
    done = true;
    return Object.freeze({
      done: true, state, code, reached: queue.length
    });
  }
  return {
    step() {
      if (done) throw new Error("VALIDATOR_REUSED_AFTER_DONE");
      if (!shapeOK) return end("INVALID", "SHAPE");
      if (phase === "SCHEMA") {
        if (l.cells[i] !== 0 && l.cells[i] !== 1)
          return end("INVALID", "CELL_VALUE");
        i++;
        if (i === n) {
          if (![l.start, l.checkpoint, l.exit].every(k => l.cells[k] === 1))
            return end("INVALID", "MARKER_BLOCKED");
          queue.push(l.start); seen[l.start] = 1;
          phase = "POP";
        }
        return { done: false };
      }
      if (phase === "POP") {
        if (head === queue.length) {
          phase = "VERIFY"; i = 0;
        } else {
          current = queue[head++]; edge = 0; phase = "EDGE";
        }
        return { done: false };
      }
      if (phase === "EDGE") {
        const x = current % c.width, y = Math.floor(current / c.width);
        const dx = [1, 0, -1, 0][edge];
        const dy = [0, 1, 0, -1][edge];
        const nx = x + dx, ny = y + dy;
        if (nx >= 0 && nx < c.width && ny >= 0 && ny < c.height) {
          const j = ny * c.width + nx;
          if (l.cells[j] === 1 && seen[j] === 0) {
            seen[j] = 1; queue.push(j);
          }
        }
        if (++edge === 4) phase = "POP";
        return { done: false };
      }
      if (phase === "VERIFY") {
        if (l.cells[i] === 1 && seen[i] === 0)
          return end("INVALID", "DISCONNECTED_FLOOR");
        if (++i === n) return end("VALID", "CONNECTED_ALL_FLOOR");
        return { done: false };
      }
      throw new Error("VALIDATOR_PHASE");
    }
  };
}
function canonical(l) {
  // A fixed-order teaching representation, not a cryptographic signature.
  return l.width + "x" + l.height + "|"
    + [l.start, l.checkpoint, l.exit].join(",") + "|"
    + l.cells.join("");
}
function makeJob(raw, fallbackAsset) {
  const c = compile(raw), fallback = snapshotFallback(fallbackAsset, c);
  let stage = "NORMAL", active = null, fallbackValidator = null;
  let normalUsed = 0, fallbackUsed = 0, started = 0, cancelled = false;
  let fallbackCause = null, terminal = null;
  const log = [];
  function stats() {
    return Object.freeze({
      normalUsed, fallbackUsed, started,
      maxAttempts: c.maxAttempts,
      normalLimit: c.normalWork, fallbackLimit: c.fallbackWork
    });
  }
  function finish(status, code, source = null, layout = null) {
    stage = "TERMINAL";
    const ticket = Object.freeze({
      ...VERSIONS,
      config: c,
      fallback: Object.freeze({ id: fallback.id, version: fallback.version }),
      fallbackCause,
      attempts: Object.freeze(log.slice()),
      acceptedCanonical: layout ? canonical(layout) : null
    });
    const base = { status, code, source, stats: stats(), ticket };
    // An output layout exists only for DATA_READY.
    terminal = Object.freeze(layout
      ? { ...base, layout } : base);
  }
  function record(state, code) {
    log.push(Object.freeze({
      index: active.index, seed: active.seed, work: active.work,
      state, code, phase: active.phase
    }));
  }
  function enterFallback(cause) {
    fallbackCause = cause; stage = "FALLBACK";
    fallbackValidator = makeValidator(fallback.layout, c);
  }
  function snapshot() {
    return Object.freeze({
      stage, running: terminal === null,
      normalUsed, fallbackUsed, started,
      logCount: log.length
    });
  }
  function step() {
    if (terminal) return snapshot();
    if (cancelled) {
      finish("CANCELLED", "REQUEST_CANCELLED");
      return snapshot();
    }
    try {
      if (stage === "NORMAL") {
        if (active === null) {
          if (started === c.maxAttempts) {
            enterFallback("ATTEMPTS_EXHAUSTED"); return snapshot();
          }
          if (normalUsed === c.normalWork) {
            enterFallback("NORMAL_WORK_EXHAUSTED"); return snapshot();
          }
          const index = started++, seed = seedFor(c, index);
          active = {
            index, seed, work: 0, phase: "GENERATE",
            task: makeGenerator(c, seed), layout: null
          };
        }
        if (active.work === c.perAttemptWork) {
          record("UNKNOWN", "ATTEMPT_WORK_EXHAUSTED");
          active = null; return snapshot();
        }
        if (normalUsed === c.normalWork) {
          record("UNKNOWN", "NORMAL_WORK_EXHAUSTED");
          active = null;
          enterFallback("NORMAL_WORK_EXHAUSTED"); return snapshot();
        }
        normalUsed++; active.work++;
        const r = active.task.step();
        if (r.done && active.phase === "GENERATE") {
          active.layout = r.layout; active.phase = "VALIDATE";
          active.task = makeValidator(r.layout, c);
        } else if (r.done) {
          record(r.state, r.code);
          if (r.state === "VALID")
            finish("DATA_READY", "GENERATED_VALID", "GENERATED", active.layout);
          else active = null;
        }
        return snapshot();
      }
      if (stage === "FALLBACK") {
        if (fallbackUsed === c.fallbackWork) {
          finish("FAILED", "FALLBACK_UNKNOWN"); return snapshot();
        }
        fallbackUsed++;
        const r = fallbackValidator.step();
        if (r.done) {
          if (r.state === "VALID")
            finish("DATA_READY", "FALLBACK_VALID", "FALLBACK", fallback.layout);
          else finish("FAILED", "FALLBACK_INVALID");
        }
        return snapshot();
      }
      throw new Error("JOB_PHASE");
    } catch {
      // A programming failure is not proof that this candidate is unsolvable.
      finish("FAILED", "INTERNAL_ERROR");
      return snapshot();
    }
  }
  return Object.freeze({
    step, snapshot,
    cancel() { if (!terminal) cancelled = true; },
    outcome() { return terminal; }
  });
}
function run(job, chunk = 1) {
  let calls = 0;
  while (job.outcome() === null) {
    for (let i = 0; i < chunk && job.outcome() === null; i++) {
      job.step(); calls++;
      if (calls > 200100) throw new Error("TEST_TERMINATION_GUARD");
      const s = job.snapshot();
      check(s.normalUsed >= 0 && s.fallbackUsed >= 0, "nonnegative");
      check(s.logCount <= s.started && s.started <= 12, "bounded log");
    }
  }
  return job.outcome();
}
const BASE = Object.freeze({
  seed: "garden-17", width: 5, height: 3, openThreshold: 256,
  maxAttempts: 3, perAttemptWork: 124, normalWork: 372,
  fallbackWork: 56
});
function cfg(patch = {}) { return { ...BASE, ...patch }; }
function inspect(out, raw) {
  check(out.stats.normalUsed <= raw.normalWork, "normal cap");
  check(out.stats.fallbackUsed <= raw.fallbackWork, "fallback cap");
  check(out.stats.started <= raw.maxAttempts, "attempt cap");
  for (const a of out.ticket.attempts)
    check(a.work <= raw.perAttemptWork, "per-attempt cap");
  if (out.status !== "DATA_READY")
    check(!Object.hasOwn(out, "layout"), "no unvalidated output");
  else {
    const c = compile(raw), v = makeValidator(out.layout, c);
    let r, guard = 0;
    do {
      r = v.step();
      check(++guard <= 7 * c.width * c.height + 1, "validator bound");
    } while (!r.done);
    same(r.state, "VALID", "accepted data independently rechecked");
    same(canonical(out.layout), out.ticket.acceptedCanonical, "ticket layout");
  }
}
const generated = run(makeJob(cfg()));
same(generated.status, "DATA_READY", "generated ready");
same(generated.source, "GENERATED", "generated source");
same(generated.stats.normalUsed, 124, "last permitted work accepted");
same(generated.stats.fallbackUsed, 0, "no fallback work after success");
inspect(generated, cfg());

const fallback = run(makeJob(cfg({ openThreshold: 0 })), 7);
same(fallback.source, "FALLBACK", "retry exhaustion fallback");
same(fallback.stats.normalUsed, 141, "three invalid attempts, 47 work each");
same(fallback.stats.fallbackUsed, 56, "reserved validation work");
same(fallback.ticket.attempts.map(a => a.state),
  ["INVALID", "INVALID", "INVALID"], "actual invalid, not UNKNOWN");
inspect(fallback, cfg({ openThreshold: 0 }));

const unknown = run(makeJob(cfg({ perAttemptWork: 10 })));
same(unknown.source, "FALLBACK", "unknown fallback");
same(unknown.ticket.attempts.map(a => a.state),
  ["UNKNOWN", "UNKNOWN", "UNKNOWN"], "generation incomplete");
same(unknown.stats.normalUsed, 30, "unknown cap exact");
const short = run(makeJob(cfg({ maxAttempts: 0, fallbackWork: 55 })));
same(short.code, "FALLBACK_UNKNOWN", "no false invalid on timeout");
inspect(short, cfg({ maxAttempts: 0, fallbackWork: 55 }));
const exact = run(makeJob(cfg({ maxAttempts: 0 })));
same(exact.source, "FALLBACK", "exact fallback boundary");
same(exact.stats.fallbackUsed, 56, "valid on last allowed operation");
same(exact.stats.started, 0, "zero normal attempts supported");

const badCells = Array(15).fill(0);
const badAsset = {
  id: "broken", version: "1",
  layout: { width: 5, height: 3, ...markers(compile(BASE)), cells: badCells }
};
const broken = run(makeJob(cfg({ maxAttempts: 0 }), badAsset));
same(broken.code, "FALLBACK_INVALID", "broken fallback refused");
inspect(broken, cfg({ maxAttempts: 0 }));
const noWork = run(makeJob(cfg({ normalWork: 0, fallbackWork: 0 })));
same(noWork.code, "FALLBACK_UNKNOWN", "no budget means no proof");
same(noWork.stats.started, 0, "no empty admitted attempt");

const cancelledJob = makeJob(cfg({ openThreshold: 0 }));
cancelledJob.step(); cancelledJob.cancel();
const cancelled = run(cancelledJob);
same(cancelled.status, "CANCELLED", "cancel never enters fallback");
same(cancelled.stats.fallbackUsed, 0, "cancel spends no fallback budget");
inspect(cancelled, cfg({ openThreshold: 0 }));
const immutable = JSON.stringify(cancelled);
cancelledJob.cancel(); cancelledJob.step();
same(JSON.stringify(cancelledJob.outcome()), immutable, "terminal stable");

for (const chunk of [1, 2, 11, 64])
  same(run(makeJob(cfg({ openThreshold: 170 })), chunk),
    run(makeJob(cfg({ openThreshold: 170 }))), "chunk-independent result");
for (let b = 0; b <= 124; b++) {
  const raw = cfg({ normalWork: b, maxAttempts: 1 });
  const out = run(makeJob(raw), 13);
  inspect(out, raw);
  same(out.source, b === 124 ? "GENERATED" : "FALLBACK", "boundary grid");
}
for (let seed = 0; seed < 48; seed++) {
  for (const openThreshold of [0, 64, 128, 192, 256]) {
    const raw = cfg({
      seed: "s" + seed, openThreshold,
      perAttemptWork: 140, normalWork: 280
    });
    const a = run(makeJob(raw), 17);
    inspect(a, raw);
    same(a, run(makeJob(raw), 3), "replay identical");
  }
}
let rejected = 0;
for (const patch of [
  { width: 4 }, { height: 0 }, { seed: "" },
  { normalWork: -1 }, { maxAttempts: 1.5 },
  { fallbackWork: NaN }, { openThreshold: 257 }, { extra: 1 }
]) {
  assert.throws(() => makeJob(cfg(patch)), /CONFIG_INVALID/); rejected++;
}
same(rejected, 8, "configuration rejected before job");
console.log(JSON.stringify({
  generated: { source: generated.source, work: generated.stats.normalUsed },
  fallback: {
    source: fallback.source, normalWork: fallback.stats.normalUsed,
    fallbackWork: fallback.stats.fallbackUsed,
    cause: fallback.ticket.fallbackCause
  },
  unknown: unknown.ticket.attempts.map(a => a.state),
  tooShort: short.code, brokenFallback: broken.code,
  cancel: cancelled.status, checks
}, null, 2));

```

### 7.1. Kết quả mẫu cần nhận được

Các số kiểm tra dưới đây là kết quả chạy mô hình, không phải số liệu GPU, thời gian CPU hay mức đảm bảo trải nghiệm người chơi:

```text
{
  "generated": {
    "source": "GENERATED",
    "work": 124
  },
  "fallback": {
    "source": "FALLBACK",
    "normalWork": 141,
    "fallbackWork": 56,
    "cause": "ATTEMPTS_EXHAUSTED"
  },
  "unknown": [
    "UNKNOWN",
    "UNKNOWN",
    "UNKNOWN"
  ],
  "tooShort": "FALLBACK_UNKNOWN",
  "brokenFallback": "FALLBACK_INVALID",
  "cancel": "CANCELLED",
  "checks": 213681
}
```

Số `checks` lớn vì bộ thử kiểm bất biến sau rất nhiều bước nhỏ, không vì đã thử 213.681 thiết bị hay màn có hình ảnh. Có 48 seed nhân năm ngưỡng sàn, các trần tổng từ 0 đến 124, các kích thước lát chạy khác nhau và những ca biên cố định. Đây vẫn là một bộ thử hữu hạn, không thay thế chứng minh tổng quát hoặc kiểm thử engine.

### 7.2. Đọc đúng các thành phần của chương trình

**compile:** kiểm schema cấu hình trước khi xây tác vụ. Kích thước bị chặn trong khoảng 3–15 và phải lẻ; seed có chiều dài và bảng ký tự giới hạn; số lượt và ngân sách phải là số nguyên an toàn. Trường thừa cũng bị bác, giúp phát hiện một tên tùy chọn viết sai thay vì im lặng bỏ qua.

**makeGenerator:** chỉ điền một ô hoặc một marker mỗi lần gọi. Vòng sinh không có thao tác “tìm đến khi thành công”. Đầu ra được đóng băng sau khi hoàn tất.

**makeValidator:** kiểm từng giá trị, BFS từng bước rồi xác minh liên thông. Kích thước đã bị chặn và mỗi ô chỉ được đưa vào hàng đợi một lần. Nó không phụ thuộc số lần khung hình được cập nhật.

**makeJob:** sở hữu toàn bộ bộ đếm, thứ tự chuyển pha và cổng công bố. Tác vụ con không thể tự tăng quỹ. Nhật ký không vượt số ứng viên đã khởi động.

**snapshotFallback:** tách dữ liệu dự phòng khỏi mảng mà bên gọi còn có thể giữ. Sửa mảng đầu vào sau khi khởi tạo job không được làm thay dự phòng giữa chừng. Hợp đồng nhận dữ liệu thuần của ứng dụng, không phải các object có getter/Proxy thực thi mã tùy ý; bài không xây một bộ cách ly đầu vào có thể chạy mã.

**finish:** chỉ có nhánh được xác minh hợp lệ mới có trường `layout`. Tất cả kết quả cuối được đóng băng. Không có trường “lastCandidate” công khai để tầng khác vô tình dùng nhầm.

**run:** là bộ dẫn cho kiểm thử. Nó chạy đến kết quả cuối và có một chốt chống lỗi kiểm thử. Trong engine, không sao chép vòng chạy đến cuối này vào mỗi khung hình; hãy dùng lát công việc hữu hạn và kiểm tra chi phí thật.

### 7.3. Một số quyết định có chủ đích

- Mã bắt exception nội bộ thành `INTERNAL_ERROR`, không chuyển một lỗi lập trình thành `INVALID`. Khi phát triển nên đưa stack trace vào kênh chẩn đoán có giới hạn và giữ artifact tái hiện; không hiện raw stack cho người chơi.
- Dự phòng vẫn phải kiểm tra lại cho job hiện tại. Nếu dùng cache chứng nhận, khóa cache phải chứa đủ phiên bản validator, luật, profile kích thước và nội dung; mẫu này chưa triển khai cache.
- Bố cục bị bác không được sửa một vài ô rồi giữ chứng nhận cũ. Sửa dữ liệu làm chứng nhận trước đó hết hiệu lực.
- Các ca `normalWork=0`, `maxAttempts=0` và `fallbackWork=0` được giữ hợp lệ ở tầng schema để thử đường biên. Trong cấu hình sản phẩm, có thể yêu cầu mạnh hơn để phát hiện sớm việc dự phòng không có đủ quỹ.
- Giá trị seed được suy từ cấu hình nội dung, không từ ngân sách. Thay ngân sách có thể thay nguồn thành công, nhưng không đổi chuỗi ứng viên theo chỉ số.
- Kiểm tra toàn bộ ô sàn liên thông là quy tắc cụ thể. Không tái sử dụng nó như bộ chứng minh cho jump gap, collider có bán kính, khóa tiêu hao, cửa một chiều hay checkpoint bắt buộc.

### 7.4. Vì sao có thể kết thúc?

Mỗi lần thực hiện tác vụ con tiêu một đơn vị từ quỹ hữu hạn. Mỗi lần khởi động ứng viên làm tăng bộ đếm bị chặn ở 12. Chuyển pha không tiêu đơn vị chỉ xuất hiện một số hữu hạn quanh việc khởi động, kết thúc lượt, sang dự phòng và kết thúc job.

BFS chỉ đưa mỗi ô vào hàng đợi một lần; bốn cạnh được xét theo thứ tự cố định; mọi mảng có kích thước tối đa 225 ô. Đường thoát dự phòng không gọi lại bộ sinh. Do đó, với các hàm nội bộ đúng hợp đồng và dữ liệu thuần, job không thể tiếp tục vô hạn chỉ nhờ các chuyển pha không tiêu công việc.

Đó là lập luận về thuật toán đã viết. Nó không thể bảo vệ một phiên bản sửa sau này mà `step()` lại chứa vòng lặp vô hạn, chờ I/O đồng bộ không giới hạn hoặc chạy callback bên thứ ba. Khi thay cài đặt tác vụ, phải đánh giá lại điều kiện “mỗi bước có chi phí bị chặn”.

## 8. Đưa kết quả vào engine: thêm một cổng công bố, không bỏ cổng cũ

### 8.1. Tách dữ liệu sinh với scene đang hoạt động

Một đường tích hợp thận trọng:

1. Chốt yêu cầu, phiên bản nội dung và token của phiên chơi.
2. Tạo job dữ liệu; có thể chạy chia lát hoặc ở worker thích hợp.
3. Nhận `DATA_READY`; kiểm tra token vẫn thuộc yêu cầu hiện tại.
4. Nạp đủ tài nguyên và dựng scene trong vùng staging chưa nhận input chơi.
5. Xác minh adapter đã chuyển tọa độ, collider, checkpoint và điểm xuất hiện đúng.
6. Chỉ sau khi mount thành công mới chuyển quyền input và hiển thị trạng thái “sẵn sàng”.
7. Nếu bị hủy hoặc kết quả cũ đến muộn, giải phóng staging và giữ màn trước hoặc màn điều hướng có thể dùng được.

Không xóa màn đang chơi chỉ vì bộ sinh bắt đầu thử. Khi chuyển màn thất bại, cần một trạng thái giao diện rõ: quay lại lựa chọn màn, thử lại theo quyết định mới của người chơi, hoặc báo không thể mở nội dung hiện tại. Một nút “Thử lại” không được tự bấm liên tục bởi chính handler thất bại.

Trong Godot, active scene tree không an toàn cho thao tác tùy ý từ thread. Phương án “sinh dữ liệu thuần ở nền, chuyển việc thêm scene về main thread theo API phù hợp” là ranh giới hữu ích; đừng suy rằng chạy generator ở thread thì mọi resource và node cũng có thể sửa từ thread đó. [Godot Thread-safe APIs 4.5](https://docs.godotengine.org/en/4.5/tutorials/performance/thread_safe_apis.html).

### 8.2. Giới hạn nạp tài nguyên là hợp đồng khác

Ngân sách bước của generator không kiểm soát được một lệnh nạp asset đang chặn luồng. Tài liệu Godot phân biệt yêu cầu nạp nền, thăm dò trạng thái và lấy resource; gọi hàm lấy kết quả trước khi nạp hoàn tất vẫn có thể chặn. Cần kiểm tra trạng thái và thiết kế đường lỗi của tầng nạp riêng. [Godot Background loading 4.5](https://docs.godotengine.org/en/4.5/tutorials/io/background_loading.html).

Ví dụ dự phòng chỉ dùng vật liệu và hình học cơ bản đã có sẵn có thể giảm phụ thuộc, nhưng đó là quyết định đóng gói nội dung phải kiểm tra trong build. Một file được gọi là `fallback` nhưng vẫn cần asset tùy chọn chưa tải không tự trở thành đường phục hồi đáng tin cậy.

Chứng nhận ở tầng dữ liệu cần gắn với ít nhất:

- Luật đang kiểm tra.
- Hình dạng và kích thước nhân vật mà adapter dự kiến.
- Quy ước đơn vị và biến đổi tọa độ.
- Các tài nguyên cần để biến dữ liệu thành scene.
- Phiên bản nội dung và validator.

Trong ví dụ, validator chỉ biết ô điểm đi bốn hướng. Nó không có bán kính nhân vật nên không chứng minh được một hành lang thực tế đủ rộng cho capsule. Kiểm tra đó thuộc một validator mạnh hơn hoặc phép kiểm bổ sung ở tầng dựng scene.

### 8.3. Hủy job không đồng nghĩa hủy mọi tác dụng đã xếp hàng

Cờ `cancelled` trong job được đọc trước bước tiếp theo. Nếu một phần dữ liệu đã được gửi sang tác vụ dựng scene bất đồng bộ, cờ đó không tự xóa tác vụ đã gửi.

Cần token dạng `sceneEpoch + requestId + contentVersion`, hoặc định danh có ý nghĩa tương đương:

- Bắt đầu yêu cầu mới làm yêu cầu cũ mất quyền công bố.
- Handler nhận kết quả so token với token hiện tại.
- Handler mount xong cũng kiểm lại trước khi cấp input, vì yêu cầu có thể bị hủy trong lúc mount.
- Dọn dẹp staging cũ phải idempotent.
- Không cho callback cũ hủy scene mới chỉ vì cả hai cùng tên file.

Tình huống cụ thể: yêu cầu 17 bắt đầu trong scene epoch 31. Người chơi quay về menu, epoch chuyển 32. Yêu cầu 17 trả `DATA_READY`. Dữ liệu ấy vẫn có thể hợp lệ về mặt đồ thị nhưng không còn quyền thay màn hiện tại. Đúng xử lý là bỏ kết quả và giải phóng phần dựng dở, không mở màn chỉ vì đã tính xong.

## 9. Điều chỉnh chính sách từ số liệu mà không che lỗi

### 9.1. Ghi lý do, không chỉ ghi số lần thử

Một bản thống kê có ích phải cho biết:

- Có bao nhiêu yêu cầu bị bác ở cấu hình trước khi sinh.
- Phân bố số ứng viên đã khởi động.
- Số ứng viên `INVALID` theo từng mã quy tắc.
- Số `UNKNOWN` khi đang sinh và khi đang kiểm tra.
- Tỷ lệ `GENERATED`, `FALLBACK`, `FAILED`, `CANCELLED`.
- Công việc mô hình đã dùng và thời gian thực đo riêng trên từng thiết bị/profile.
- Chi phí dựng scene và nạp asset tách khỏi chi phí dữ liệu.
- Số callback cũ bị bỏ, lỗi staging và thời điểm người chơi thực sự lấy lại quyền điều khiển.

Ví dụ: tỷ lệ `DISCONNECTED_FLOOR` cao gợi ý bộ đề xuất nên bảo đảm tuyến nối trước khi rải sàn. Tỷ lệ `UNKNOWN` cao khi kiểm tra có thể do validator cần thêm quỹ, do trạng thái tăng mạnh, hoặc do cách phân phối công việc không hợp lý. Hai biểu đồ ấy không nên gộp vào một cột “retry”.

### 9.2. Không suy xác suất thành công từ mong muốn

Nếu các lần thử thực sự độc lập và có cùng xác suất thành công p thì có thể dùng mô hình xác suất đơn giản để ước tính khả năng phải dùng dự phòng sau A lượt. Nhưng các seed gần nhau, luật sinh chung, lỗi cấu hình và một bộ đề xuất có thiên lệch khiến những giả định đó cần được kiểm tra, không được mặc định.

Bài này không dùng mô hình xác suất ấy để bảo đảm hoàn thành. Đường dự phòng tồn tại chính vì số lượt hữu hạn có thể không tạo được ứng viên đạt. Các tập seed cố định có ích để hồi quy, nhưng chỉ kiểm thử trên tập đó không đảm bảo mọi seed sẽ được sinh thành công.

Tăng `maxAttempts` có thể làm giảm dự phòng ở một tập thử nhưng tăng độ trễ và chi phí đuôi. Hãy chọn chính sách dựa trên thời gian thực của thiết bị mục tiêu, khả năng đáp ứng UI và giá trị đa dạng nội dung, chứ không chỉ tối đa hóa tỷ lệ “không dùng fallback”.

### 9.3. Không nới luật âm thầm

Các cách “cứu” màn có thể làm đổi thiết kế:

- Bỏ kiểm tra khóa để cửa tự mở.
- Dời exit vào vùng đã đi được mà không thông báo.
- Xóa chướng ngại bắt buộc của bài học.
- Tắt checkpoint hoặc rút phần thưởng đã hứa.
- Nhận ứng viên chưa kiểm tra xong vì trông có vẻ hợp lý.

Nếu một profile dễ hơn là sản phẩm được thiết kế, nó cần tên, quy tắc, validator và giao diện phù hợp. Đó không còn là cùng một yêu cầu bị thất bại nhưng được gắn nhãn thành công.

Dự phòng nên giữ các cam kết tối thiểu của yêu cầu: khả năng đi tiếp, chức năng checkpoint theo profile, thông tin mục tiêu và lối thoát có thể dùng. Không nhất thiết giữ mọi chi tiết trang trí hay cùng độ đa dạng.

## 10. Lỗi thường gặp và cách sửa

| Dấu hiệu | Nguyên nhân có thể có | Cách sửa và điều cần kiểm |
|---|---|---|
| Đã giới hạn ba lượt nhưng vẫn đứng ở loading | Một bước sinh hoặc kiểm tra chứa vòng lặp không bị chặn | Chia bước, chặn kích thước và đặt giới hạn bên trong, không chỉ vòng ngoài |
| Bật fallback nhưng hết quỹ trước khi kiểm nó | Quỹ thường và quỹ dự phòng bị dùng chung không có phần giữ trước | Cấp quỹ riêng; thử `normalWork=0` để thấy đường dự phòng có thể tự hoàn tất |
| Nhật ký báo “màn không có lời giải” khi timeout | Gộp `UNKNOWN` vào `INVALID` | Tách mã lý do và phần pha bị dừng; không công bố lời kết luận chưa có bằng chứng |
| Thi thoảng scene nhận mảng điền dở | Tầng UI/adapter đọc ứng viên đang sinh | Chỉ công bố layout trong kết quả cuối `DATA_READY`; snapshot tiến độ không chứa layout |
| Sửa một ứng viên làm mọi ứng viên sau thay đổi | Các lượt dùng chung PRNG đang tiến | Suy seed theo chỉ số, phiên bản và cấu hình nội dung |
| Cùng seed nhưng bản build mới khác màn | Thuật toán, phiên bản engine, thứ tự duyệt hoặc dữ liệu đã đổi | Lưu đủ phiên bản và artifact; không hứa tái hiện từ seed đơn độc |
| Kết luận đúng ở bước cuối lại bị bỏ | Kiểm trần sau khi tăng đếm nhưng trước khi xử lý kết luận | Viết quy ước biên; kiểm thử 123 và 124 bước cho cùng ứng viên |
| `fallback` cũng thất bại mà vẫn có layout | Nhánh lỗi giữ mảng cũ hoặc trả ứng viên cuối | Kết quả lỗi không có trường layout; thêm assertion bất biến |
| Thay asset dự phòng trong lúc job chạy làm kết quả lạ | Dùng chung dữ liệu mutable với bên gọi | Snapshot có kích thước bị chặn; nội dung có version và không sửa tại chỗ |
| Bản đồ hợp lệ nhưng capsule bị kẹt | Validator chỉ kiểm điểm trên lưới | Bổ sung profile hình học/collider và kiểm actual build, không tăng số retry để che sai mô hình |
| Job cũ mở màn sau khi người chơi đã quay về menu | Chỉ kiểm `cancelled` ở generator, không kiểm quyền mount | Dùng scene/request token và kiểm ở cả nhận dữ liệu lẫn bàn giao input |
| Số lỗi runtime tăng đến hết RAM | Lưu tất cả bước hoặc giữ mãi candidate bị bác | Chặn log, chỉ giữ tóm tắt theo lượt, tách artifact phát triển có hạn mức |
| Có `DATA_READY` nhưng khung hình vẫn giật khi nạp | Đo riêng generator rồi gọi nạp/dựng scene đồng bộ | Theo dõi asset/mount riêng, kiểm trạng thái tải trước khi lấy kết quả |
| Tỷ lệ fallback bằng 0 vì bộ đếm báo tất cả là generated | Nguồn thành công không được lưu hoặc bị đổi nhãn | Giữ source `GENERATED/FALLBACK`; không coi fallback là lỗi cần giấu |
| Hủy rồi hệ thống vẫn sinh lại liên tục | Handler lỗi tự tạo lại yêu cầu, hoặc retry counter reset | Hủy là trạng thái cuối; retry mới cần quyền rõ ràng và budget mới ở tầng sản phẩm |
| Exception bị thống kê như nội dung vô nghiệm | Catch tổng quát gán `INVALID` | Tách `INTERNAL_ERROR`; lưu artifact/chẩn đoán, không dùng retry để che lỗi lập trình |

Các nguyên nhân trong bảng là hướng điều tra, không phải bằng chứng chỉ từ một triệu chứng. Dùng trace và phiên bản cụ thể để xác nhận trước khi sửa.

## 11. Bài thực hành

Mỗi bài độc lập, bắt đầu lại từ dữ kiện của chính bài; không cộng các ngân sách hay kết quả giữa các bài. Các phép tính đều theo sổ đơn vị của chương trình, không theo thời gian thực.

### Bài 1 — Lập sổ cho ba ứng viên không hợp lệ

Dùng đúng `BASE`, chỉ đổi `openThreshold` thành 0. Mỗi ứng viên dùng 18 bước sinh và 29 bước phát hiện sàn tách rời. Dự phòng dùng 56 bước kiểm tra.

Hãy ghi:

1. Số ứng viên đã khởi động.
2. Công việc thông thường và dự phòng đã dùng.
3. Tổng đơn vị tác vụ con.
4. Nguồn dữ liệu và nguyên nhân chuyển nhánh.
5. Trạng thái của ba ứng viên: `INVALID` hay `UNKNOWN`? Giải thích bằng bằng chứng đã có.

### Bài 2 — Kết luận ở bước cuối

Bắt đầu từ `BASE` với ngưỡng 256, `maxAttempts=1`, `perAttemptWork=124`, `fallbackWork=56`.

Xét hai cấu hình độc lập:

- A: `normalWork=124`.
- B: `normalWork=123`.

Với mỗi cấu hình, nêu nguồn thành công, công việc từng nhánh, và trạng thái ứng viên. Hệ thống có được nhận dữ liệu toàn sàn của B vì chỉ còn thiếu một bước kiểm tra không?

### Bài 3 — Dự phòng không được đặc cách

Dùng `BASE`, đổi `maxAttempts=0` để đi thẳng sang dự phòng mặc định. Lập bảng cho `fallbackWork` lần lượt 0, 55 và 56.

Sau đó thay asset dự phòng bằng lưới 5×3 toàn ô 0 nhưng vẫn giữ các marker 5, 7, 9; `fallbackWork=56`. Nêu mã kết quả, số bước validator dùng trước khi tìm lỗi marker và sự hiện diện hay vắng mặt của `layout`.

Không có thao tác sửa ô hoặc reset được ngầm cho phép trong bài này.

### Bài 4 — Seed theo chỉ số không trượt theo ứng viên trước

Dùng cấu hình `BASE`. Tính seed của chỉ số 0, 1 và 2 bằng `seedFor`. Khởi tạo PRNG của chỉ số 2 và lấy tám giá trị đầu.

Trong một phép thử độc lập, tạo PRNG riêng cho chỉ số 1, lấy thêm 100 giá trị rồi bỏ nó đi. Sau đó khởi tạo lại PRNG chỉ số 2 bằng `seedFor(c,2)`, lấy tám giá trị. Hai dãy của chỉ số 2 phải có quan hệ gì?

Thay `normalWork` bằng 123 mà giữ các trường nội dung có làm `seedFor(c,2)` đổi không? Kết quả này có chứng minh các seed hoặc các chuỗi ngẫu nhiên độc lập thống kê hay không?

### Bài 5 — Hủy và kết quả cũ là hai ranh giới khác nhau

Một job bắt đầu trong `sceneEpoch=31`, `requestId=17`. Sau vài bước dữ liệu, người chơi quay về menu, scene hiện tại chuyển epoch 32. Một tác vụ staging đã nhận dữ liệu trước đó và có thể hoàn tất muộn.

Viết một bảng điều kiện chấp nhận:

- Job còn đang chạy mà nhận yêu cầu hủy.
- Kết quả `DATA_READY` của epoch 31 đến khi scene đang là 32.
- Staging của request 17 mount xong nhưng quyền input vẫn chưa bàn giao.
- Callback dọn dẹp request 17 chạy sau khi request 18 đã bắt đầu.

Chỉ rõ kiểm token ở đâu, cái gì được giải phóng và tại sao không được tự chạy fallback khi người chơi đã rời yêu cầu.

### Bài 6 — Đổi kích thước phải đổi phép tính, không đổi nghĩa ngân sách

Dùng chiều rộng 7, cao 5, ngưỡng 256, một ứng viên. Marker vẫn ở đầu, giữa và cuối hàng giữa. Mọi ô của ứng viên đều là sàn; dự phòng chỉ có hàng giữa là sàn.

1. Tính N, số bước sinh, số bước xác minh ứng viên toàn sàn và tổng công việc ứng viên.
2. Tính số bước kiểm tra dự phòng.
3. Đặt `perAttemptWork=284`, `normalWork=284`, `fallbackWork=106`. Kết quả nên đến từ nguồn nào?
4. Chỉ giảm `normalWork` xuống 283. Kết quả theo sổ công việc là gì?
5. Giải thích vì sao không thể đổi “284 bước” thành “284 microgiây” bằng cách nhìn các số trong mã.

## 12. Đáp án gợi ý cho bài thực hành

<details>
<summary>Mở sau khi đã tự lập sổ và chạy các ca biên</summary>

### Bài 1

Ba ứng viên được khởi động. Nhánh thường dùng `3 × 47 = 141` bước; dự phòng dùng 56; tổng là 197 đơn vị tác vụ con.

Nguồn cuối là `FALLBACK`, kết quả `DATA_READY/FALLBACK_VALID`, nguyên nhân chuyển nhánh `ATTEMPTS_EXHAUSTED`.

Cả ba ứng viên là `INVALID`, mã `DISCONNECTED_FLOOR`. Bộ kiểm tra đã tìm thấy ô sàn không thuộc thành phần của start, không phải chỉ bị ngắt giữa chừng.

### Bài 2

| Cấu hình | Kết quả | Ứng viên | Quỹ thường dùng | Quỹ dự phòng dùng |
|---|---|---|---:|---:|
| A: 124 bước | `DATA_READY/GENERATED_VALID` | `VALID` | 124 | 0 |
| B: 123 bước | `DATA_READY/FALLBACK_VALID` | `UNKNOWN` | 123 | 56 |

A nhận kết luận ở bước được phép cuối cùng. B chưa có kết luận nên không có quyền dùng layout ấy. Trường hợp cụ thể này người đọc có thể nhìn ra toàn sàn, nhưng bộ điều phối không được thay chứng nhận của validator bằng một suy đoán ngoài hợp đồng.

Ở B, ứng viên đang pha `VALIDATE`; mã `UNKNOWN` là `NORMAL_WORK_EXHAUSTED`. Tổng sổ công việc của B bằng 179.

### Bài 3

| Quỹ dự phòng | Kết quả | Bước đã dùng | Có layout? |
|---:|---|---:|---|
| 0 | `FAILED/FALLBACK_UNKNOWN` | 0 | Không |
| 55 | `FAILED/FALLBACK_UNKNOWN` | 55 | Không |
| 56 | `DATA_READY/FALLBACK_VALID` | 56 | Có |

Asset toàn ô 0 bị bác với `FAILED/FALLBACK_INVALID`. Validator dùng 15 bước kiểm các giá trị ô; ở cuối lượt schema nhận ra marker bị chặn, mã nội bộ `MARKER_BLOCKED`. Nó không cần BFS. Kết quả không có layout, dù quỹ còn dư.

Đây là lý do “hết quỹ” và “tìm lỗi thật” cần hai nhãn khác nhau.

### Bài 4

Seed theo cài đặt trong bài:

- Chỉ số 0: `2039140012`.
- Chỉ số 1: `2055917631`.
- Chỉ số 2: `2072695250`.

Tám giá trị `uint32` đầu của instance chỉ số 2 là `[396402762, 1989530206, 1460728337, 1661739448, 5314181, 1924489061, 4067158761, 1776755506]`. Đây là giá trị trả về nguyên vẹn của `rng32`, chưa lấy byte thấp hay đổi thành ô sàn.

Hai dãy tám giá trị của chỉ số 2 phải bằng nhau từng phần tử, vì đều bắt đầu từ cùng trạng thái riêng. Việc PRNG riêng của chỉ số 1 đã tiến bao xa không sửa trạng thái ấy.

Đổi `normalWork` không đổi seed ứng viên vì ngân sách không tham gia `configKey`. Kết quả này chỉ chứng minh tính tái lập và tách quyền sở hữu trạng thái trong phép thử; không chứng minh tính độc lập thống kê, không bảo đảm không va chạm seed và không biến hàm băm thành mật mã.

Có thể đối chiếu bằng cách tự gọi `rng32(seedFor(compile(BASE),2))` hai lần, mỗi lần lấy tám phần tử từ instance mới. Không cần hard-code cả dãy nếu mục tiêu là kiểm bất biến chống trượt stream.

### Bài 5

| Tình huống | Quyết định |
|---|---|
| Job đang chạy nhận hủy | Đặt cờ; trước bước kế tiếp hoàn tất `CANCELLED`, không dùng thêm quỹ dự phòng |
| Dữ liệu epoch 31 đến trong epoch 32 | Loại kết quả vì token không còn quyền; nếu có staging thì yêu cầu dọn dẹp đúng instance ấy |
| Staging request 17 mount xong | So token lần nữa trước cấp input/hiển thị sẵn sàng; nếu cũ thì tháo staging, không thay scene mới |
| Cleanup 17 đến sau khi 18 bắt đầu | Dọn theo handle/ID instance 17, không xóa theo tên chung hoặc xóa “scene hiện tại” |

Token thuộc tầng adapter/lifecycle của game; chương trình số ở bài này chưa triển khai mount engine. Hủy là quyết định người gọi, không phải bằng chứng bộ sinh thất bại nên cần thay nội dung bằng fallback.

Một hệ thống chỉ gọi `cancel()` ở job nhưng không chặn callback mount cũ vẫn có lỗi. Một hệ thống chỉ chặn mount nhưng không hủy tính toán có thể đúng hình ảnh nhưng lãng phí tài nguyên. Hai việc đều cần.

### Bài 6

N = 7×5 = 35.

- Sinh: N+3 = 38.
- Xác minh ứng viên toàn sàn: 7N+1 = 246.
- Tổng ứng viên: 284.
- Dự phòng R = 7: 2N+5R+1 = 70+35+1 = 106.

Với 284 bước thường, ứng viên kết luận hợp lệ đúng bước cuối và nguồn là `GENERATED`; dự phòng dùng 0.

Với 283 bước thường, ứng viên `UNKNOWN`, nguồn cuối là `FALLBACK`, nhánh dự phòng dùng 106. Tổng sổ công việc khi đó là 389.

Chi phí của một bước schema, một bước BFS, khởi tạo đối tượng và thao tác engine không giống nhau theo thời gian máy. Phải đo thực tế, gồm cả overhead và các khâu ngoài job, để có số microgiây.

</details>

## 13. Câu hỏi tự kiểm tra

1. Vì sao giới hạn số lượt bên ngoài không bảo đảm một lần sinh sẽ trả về?
2. Một validator bị dừng ở giữa quá trình duyệt nên mang nhãn gì? Cần bằng chứng nào để gọi `INVALID`?
3. Tại sao quỹ dự phòng phải được giữ trước, và dự phòng vẫn phải dùng cùng validator?
4. Nhận kết luận hợp lệ ở đơn vị cuối khác gì nhận một ứng viên còn thiếu một bước kiểm?
5. Trong ví dụ, checkpoint có bắt buộc phải ghé trước exit không? Hậu quả của việc hiểu sai điều này là gì?
6. Tại sao cùng seed chưa đủ cho tái hiện qua các phiên bản, và ticket nội bộ chưa phải gói tái hiện hoàn chỉnh?
7. Điều gì xảy ra nếu yêu cầu cũ có dữ liệu hợp lệ nhưng đã mất quyền thay scene?
8. Bộ thử 213.681 assertion có chứng minh thời gian loading, chất lượng bố cục hay khả năng chơi của người dùng trên mọi thiết bị không?

<details>
<summary>Đối chiếu lập luận của tám câu</summary>

1. Một lần gọi có thể chứa vòng lặp không bị chặn, tìm một điều kiện bất khả thi hoặc chờ bên ngoài mãi. Cần chặn công việc nội bộ và ranh giới gọi.
2. Dùng `UNKNOWN` nếu chưa có kết luận. `INVALID` cần vi phạm được xác định trong mô hình, chẳng hạn cell value sai hoặc ô sàn tách khỏi start.
3. Không giữ quỹ thì nhánh thường có thể lấy hết tài nguyên trước khi đường phục hồi được kiểm. Dự phòng không đặc cách vì có thể lỗi nội dung, profile hoặc phiên bản.
4. Kết luận ở bước cuối đã có bằng chứng trong quyền sử dụng; ứng viên thiếu bước chưa được chứng nhận, dù dữ liệu tình cờ có vẻ đơn giản.
5. Không. Nó chỉ là một marker sàn trong thành phần liên thông. Luật bắt buộc checkpoint đòi bộ kiểm mới, ví dụ trạng thái đã ghé hoặc phép chứng minh không có đường bypass theo hợp đồng khác.
6. Thuật toán, dữ liệu, thứ tự duyệt và PRNG có thể đổi. Ticket cần được đối chiếu với đúng mã và asset bất biến; chuỗi canonical nội bộ không bảo đảm tính toàn vẹn hay tự chứa mọi phụ thuộc.
7. Loại kết quả ở cổng nhận/mount, giải phóng staging theo định danh đúng và không cướp input. Tính hợp lệ dữ liệu và quyền công bố là hai điều kiện khác nhau.
8. Không. Nó chỉ tăng độ tin cậy của các bất biến được thử trong mô hình số. Engine, asset, collider, camera, UI, thiết bị và người chơi cần bằng chứng riêng.

</details>

## 14. Checklist nghiệm thu

- [ ] Cấu hình có schema, trần kích thước và đơn vị rõ trước khi cấp phát.
- [ ] Số lượt là tổng số ứng viên, không mơ hồ giữa lượt đầu và số retry.
- [ ] Một bước tác vụ con có chi phí bị chặn; không có vòng tìm kiếm không giới hạn bên trong.
- [ ] Có quỹ mỗi ứng viên, quỹ thường cộng dồn và quỹ xác minh dự phòng riêng.
- [ ] `VALID`, `INVALID`, `UNKNOWN` có ý nghĩa khác nhau và được giữ trong log.
- [ ] Kết quả không được nhận nếu chưa có chứng nhận; các trạng thái lỗi/hủy không có layout.
- [ ] Dự phòng có ID/profile/phiên bản, được snapshot và kiểm dưới luật hiện tại.
- [ ] Dự phòng sai hoặc không kiểm xong dẫn tới lỗi rõ, không xuất ứng viên cuối.
- [ ] Seed theo chỉ số và ticket đủ chẩn đoán; artifact/version cần cho tái hiện được lưu ở quy trình phát triển.
- [ ] Hủy và token scene/request được kiểm cả ở dữ liệu lẫn bàn giao scene/input.
- [ ] Các ca ngân sách 0, kết luận đúng biên, dự phòng lỗi, replay và kết quả cũ đã có kiểm thử.
- [ ] Thời gian thực, nạp asset, collider, camera và khả năng tiếp tục của người chơi được kiểm trên build mục tiêu trước khi tuyên bố chất lượng vận hành.

Trong bài đã chạy chương trình Node và các kiểm tra số; chưa chạy engine, nạp asset thật, dựng scene, đo CPU/GPU, render Mermaid hoặc quan sát người chơi. Các phép thử thực tế cuối checklist là công việc phải thực hiện khi tích hợp, không phải kết quả đã có từ mã mẫu.

Một hệ thống tốt không hứa “mọi seed đều cho màn đẹp”. Nó bảo đảm rằng mỗi yêu cầu có đường kết thúc rõ, không đưa dữ liệu chưa kiểm ra cho người chơi và không che đường thất bại dưới nhãn thành công.

## 15. Tài liệu tham khảo

Các nguồn dưới đây được mở đối chiếu khi biên soạn. Chúng hỗ trợ API hoặc hợp đồng nền, không xác nhận chi phí 124/56 bước, lưới nhà kính, ticket hay chính sách điều phối tự xây dựng trong bài. Đường tài liệu trực tuyến có thể thay đổi; khi áp dụng, khóa phiên bản phù hợp với dự án.

1. [Godot 4.5 — RandomNumberGenerator](https://docs.godotengine.org/en/4.5/classes/class_randomnumbergenerator.html): seed/state theo instance, lưu ý thuật toán bên dưới là chi tiết cài đặt và cách dùng trạng thái tái lập.
2. [Godot 4.5 — Time](https://docs.godotengine.org/en/4.5/classes/class_time.html): phân biệt đồng hồ lịch với `get_ticks_usec()`/`get_ticks_msec()` đơn điệu khi đo khoảng thời gian.
3. [Godot 4.5 — Thread-safe APIs](https://docs.godotengine.org/en/4.5/tutorials/performance/thread_safe_apis.html): giới hạn thao tác active scene tree và resource từ thread; cần đọc theo API thực tế được chọn.
4. [Godot 4.5 — Background loading](https://docs.godotengine.org/en/4.5/tutorials/io/background_loading.html): yêu cầu nạp nền, kiểm trạng thái và ranh giới mà thao tác lấy resource có thể chặn.
5. [W3C — High Resolution Time](https://www.w3.org/TR/hr-time-3/): mô hình đồng hồ đơn điệu và `performance.now()`; trang được đối chiếu là tài liệu đang phát triển, không lấy trạng thái bản nháp làm bảo đảm thiết bị cụ thể.
6. [WHATWG HTML — Web workers](https://html.spec.whatwg.org/multipage/workers.html#dom-worker-terminate): môi trường worker, vòng đời và kết thúc tác vụ, làm cơ sở phân biệt cô lập công việc với một cờ hủy cộng tác.
7. [Node.js — Assert](https://nodejs.org/api/assert.html): assertion theo chế độ strict dùng để kiểm trạng thái, cấu trúc dữ liệu và các ca từ chối trong chương trình thực hành.
