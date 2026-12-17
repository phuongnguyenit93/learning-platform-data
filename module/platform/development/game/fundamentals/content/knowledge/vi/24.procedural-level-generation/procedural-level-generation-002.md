# Tạo đường chính nối điểm xuất phát, checkpoint và lối ra trước khi thêm nhánh phụ

> **Trọng tâm bài học:** Dựng và kiểm chứng tuyến S → C → E trước khi mở ngách tùy chọn, đồng thời phân biệt một đường qua C với việc C nằm trên mọi đường đến E.
> **Nguyên tắc cốt lõi:** Mỗi lần thêm sàn phải giữ nguyên hợp đồng checkpoint bắt buộc; xác minh lại trên đồ thị sàn cuối cùng, kể cả khi dùng fallback. Bảo đảm đồ thị chỉ có hiệu lực trong mô hình di chuyển đã công bố, không thay kiểm thử collider, trigger hoặc trải nghiệm trong bản dựng.

## Mục tiêu học tập

1. Chuyển mục tiêu “đi qua checkpoint trước khi thoát” thành các bất biến có thể kiểm tra.
2. Tạo tuyến chính trước, lưu lại chứng cứ tuyến, rồi mới phát triển nhánh phụ có giới hạn.
3. Phân biệt một đường chứng cứ, đường ngắn nhất và mọi đường có thể đi.
4. Dùng duyệt đồ thị để phát hiện lối tắt bỏ qua checkpoint, vùng sàn cô lập và nhánh làm sai cấu trúc.
5. Giữ việc sinh màn có thể tái hiện bằng seed, phiên bản thuật toán và cấu hình đầy đủ.
6. Xử lý hết số lần thử bằng một fallback đã kiểm tra, hoặc từ chối hợp đồng không khả thi mà không âm thầm hạ yêu cầu.

Một màn chơi sinh tự động không nên bắt đầu bằng câu hỏi “đào bao nhiêu ô cho đẹp?”. Trước hết, người thiết kế phải biết người chơi xuất hiện ở đâu, cần đi qua mốc nào và rời màn ở đâu. Sau đó mới thêm những chỗ để khám phá.

Trong bài này, ta sinh một nhà kính ảo cho robot chở hạt giống. Robot đi từ **S** đến trạm kiểm tra **C**, rồi đến lối ra **E**. Các ngách chứa đồ trang trí hoặc hạt giống tùy chọn chỉ được thêm sau khi tuyến bắt buộc đã hợp lệ. Không có đối tượng thực, vũ khí hay hành vi bạo lực.

Có hai yêu cầu khác nhau cần giữ tách biệt:

- **Có một đường S → C → E:** đây là một chứng cứ rằng tuyến mong muốn tồn tại.
- **Không có đường S → E tránh C:** đây mới là điều kiện “checkpoint bắt buộc” trong đồ thị di chuyển của bài.

Vẽ được một đường đi qua C chưa đủ để bảo đảm người chơi thực sự phải đi qua C. Một nhánh phụ nối nhầm hai phía có thể phá yêu cầu thứ hai trong khi đường ban đầu vẫn còn nguyên.

## 1. Bối cảnh và phạm vi mô hình

Bạn cần biết mảng, tập hợp, hàm, tọa độ lưới và khái niệm hàng đợi. Ví dụ chạy bằng JavaScript độc lập, dùng thư viện có sẵn của Node.js để kiểm thử. Không cần engine, tài nguyên hình ảnh hoặc mạng để chạy chương trình.

### 1.1. Những gì bài này cố ý đơn giản hóa

Ta dùng một lưới hình chữ nhật, nhìn từ trên xuống, với các quy tắc sau:

| Thuộc tính | Hợp đồng của ví dụ |
|---|---|
| Vị trí logic | Một chỉ số ô nguyên, không phải tọa độ pixel |
| Di chuyển | Bốn hướng vuông góc, mỗi bước đi qua đúng một cạnh |
| Sàn và tường | `1` là sàn; `0` là tường |
| Chi phí bước | Mọi cạnh cùng chi phí |
| Cạnh | Hai chiều; không có rơi một chiều hay dịch chuyển tức thời |
| Cửa, chìa khóa | Chưa có trong bộ sinh này |
| Checkpoint | Một ô phải đi qua trên đường đến E |
| Phạm vi bảo đảm | Đồ thị tĩnh đã được tạo và kiểm tra |
| Tính đa dạng | Một họ hành lang và ngách có chủ ý giới hạn |
| Trải nghiệm thực | Cần kiểm tra riêng trong bản dựng của trò chơi |

Không suy ra rằng một nhân vật có kích thước thật sẽ đi lọt chỉ vì đường ô tồn tại. Không suy ra rằng checkpoint đã lưu tiến trình chỉ vì ô C có trên bản đồ. Không suy ra rằng tất cả người chơi sẽ nhận ra tuyến chính khi nhìn thấy một chuỗi dấu chấm trong sơ đồ.

Khi thêm nhảy, đường chéo, cửa đổi trạng thái, dịch chuyển hoặc vật thể di động, đồ thị phải phản ánh những cách di chuyển đó. Kết quả kiểm tra trên mô hình bốn hướng không tự động áp dụng cho mô hình mới.

## 2. Bắt đầu từ hợp đồng của tuyến, không từ số ô trống

### 2.1. Ba mốc phải có nghĩa riêng

- **S — điểm xuất phát:** vị trí hợp lệ khi bắt đầu một lượt.
- **C — checkpoint:** mốc trung gian do thiết kế yêu cầu.
- **E — lối ra:** vị trí kết thúc màn theo điều kiện đã định.

Trong mô hình này, S, C và E phải là ba ô sàn khác nhau. Chúng nằm trong phần nội thất, không ở biên tường. Nếu cho S trùng C, phép thử bỏ C ra khỏi đồ thị sẽ cần một hợp đồng khác. Để tránh đổi nghĩa trong lúc học, chương trình từ chối trường hợp đó.

“Checkpoint bắt buộc” không có nghĩa mọi ô sàn đều thuộc đường chính. Người chơi được phép đi nhầm một ngách, quay lại, rồi tiếp tục qua C. Điều bị cấm là một tuyến khác dẫn từ S đến E mà không cần C.

### 2.2. Các bất biến cần giữ

Ta dùng những bất biến sau cho mỗi bản đồ được trả về:

1. S, C, E là sàn hợp lệ và khác nhau.
2. Đường chính bắt đầu tại S, kết thúc tại E, chứa C đúng một lần.
3. Các ô liên tiếp của đường chính kề nhau theo bốn hướng.
4. Không có ô lặp trên đường chứng cứ.
5. Tất cả sàn đều nối được với S.
6. Có đường từ S đến C và từ C đến E.
7. Khi tạm coi C là không thể đi, E không còn tới được từ S.
8. Mỗi ngách mới chỉ nối vào phần đã có bằng một tiếp xúc.
9. Nhánh không mở một ô khác trên dải phân cách của checkpoint.
10. Số lần thử và chiều dài nhánh đều bị giới hạn.
11. Fallback phải qua cùng bộ kiểm tra, không được miễn kiểm tra.
12. Bản đồ không hợp lệ không được đưa sang bước dựng cảnh.

Bất biến 7 là phép thử mang ý nghĩa trực tiếp nhất đối với checkpoint bắt buộc. Các bất biến khác giúp quá trình tạo dễ lý giải, chẩn đoán và bảo trì hơn.

### 2.3. Đừng gọi tất cả yêu cầu là “có đường đi”

Ba câu hỏi dưới đây có đáp án độc lập:

| Câu hỏi | Ví dụ đạt điều này nhưng vẫn có vấn đề |
|---|---|
| E có tới được không? | Có lối đi S → E nhưng không qua trạm C |
| Có đường S → C → E không? | Có đường ấy, đồng thời có đường vòng tránh C |
| Mọi đường S → E có đi qua C không? | Có, nhưng C quá gần S nên nhịp độ không đạt ý đồ |

Do đó ta kiểm tra cả **tính bắt buộc** và **khoảng cách trước/sau checkpoint**. Hai mục tiêu không thay thế cho nhau.

## 3. Tạo checkpoint bắt buộc bằng một dải phân cách

### 3.1. Chọn một họ bố cục dễ chứng minh

Chiều rộng `w` là số lẻ. Gọi:

`mid = (w - 1) / 2`

Ta giữ cả cột `x = mid` là tường, trừ đúng ô C. S nằm bên trái và E nằm bên phải. Biên ngoài của lưới cũng là tường.

Với lưới rộng 15 ô, cột phân cách là `x = 7`. Nếu C ở hàng 3, chỉ ô `(7, 3)` trên cột ấy được mở.

Trong mô hình bốn hướng, để chuyển từ vùng `x < mid` sang vùng `x > mid`, một đường đi phải đi qua cột `x = mid`. Vì chỉ C là sàn trên cột này, đường đó phải đi qua C. Đây là lập luận xây dựng của riêng họ bố cục này.

Ta không chỉ tin vào lập luận ấy. Sau khi thêm nhánh, chương trình vẫn duyệt lại đồ thị để kiểm tra rằng E không tới được khi C bị loại bỏ. Việc kiểm tra độc lập bắt được lỗi sửa mã về sau, chẳng hạn một hàm mới vô tình mở thêm ô trên dải phân cách.

### 3.2. Liên hệ với khái niệm thống trị trong đồ thị

Trong thuật ngữ đồ thị, nói C thống trị E khi lấy S làm điểm vào có nghĩa mọi đường từ S đến E đều qua C. Có thể đọc định nghĩa tổng quát trong [tài liệu dominator của Boost Graph Library](https://www.boost.org/doc/libs/1_89_0/libs/graph/doc/lengauer_tarjan_dominator.htm).

Bài này chỉ có một checkpoint cần xét, nên không cài đặt thuật toán dựng toàn bộ cây dominator. Ta dùng phép thử nhỏ hơn:

- Xác nhận E tới được khi C còn mở.
- Duyệt từ S nhưng không được bước vào C.
- Nếu vẫn tìm thấy E, checkpoint có lối tránh.

Phải có bước đầu. Nếu E vốn không tới được, việc “không tìm thấy E khi bỏ C” không phải bằng chứng về một màn chơi hợp lệ.

### 3.3. Một giới hạn thiết kế đáng chấp nhận ở bản đầu

Dải phân cách có thể khiến họ bản đồ dễ nhận ra. Đó là sự đánh đổi: ta đổi một phần tự do hình dạng lấy một bất biến đơn giản, dễ kiểm chứng.

Sau này, có thể thay dải thẳng bằng:

- Một đường phân vùng gấp khúc.
- Hai cụm phòng nối bởi một hành lang bắt buộc.
- Một chuỗi nhiều điểm thống trị.
- Một cửa logic chỉ mở sau khi checkpoint được xác nhận.

Mỗi cách cần một bộ hợp đồng rõ ràng. Không nên bỏ dải phân cách rồi giữ nguyên tuyên bố bảo đảm như thể không có gì thay đổi.

## 4. Đường chính là chứng cứ, nhánh phụ là phần mở rộng có kiểm soát

### 4.1. Xây đường theo hai chặng

Với C nằm tại `(mid, cy)`, ta tạo:

- Chặng trái: từ S đến ô ngay bên trái C.
- Bước vào C.
- Bước ra ô ngay bên phải C.
- Chặng phải: đến E.

Mỗi chặng dùng các bước đơn điệu: tiến theo trục x hoặc tiến theo trục y về phía đích. Khi có hai hướng cùng hợp lệ, bộ sinh chọn một hướng bằng nguồn số giả ngẫu nhiên đã được định nghĩa.

Đường chính được lưu thành mảng chỉ số ô. Mảng ấy không chỉ để tô một màu gỡ lỗi. Nó còn là chứng cứ có thể kiểm tra: thứ tự mốc, tính kề nhau, không lặp, số cạnh trước C và sau C.

### 4.2. Chọn tọa độ và chỉ số nhất quán

Quy ước của ví dụ:

- `x` tăng sang phải.
- `y` tăng xuống dưới.
- Gốc `(0, 0)` ở góc trên trái.
- `id = y * width + x`.
- Tọa độ hợp lệ: `0 <= x < width`, `0 <= y < height`.

Từ một `id`:

- `x = id % width`.
- `y = floor(id / width)`.

Đơn vị của độ dài tuyến là **cạnh di chuyển**, không phải số ô. Một tuyến gồm 21 ô có 20 cạnh. Đây là khác biệt nhỏ nhưng gây lỗi ngưỡng checkpoint rất thường xuyên.

Ví dụ S `(1, 1)`, C `(7, 3)`:

- Chênh theo x là 6.
- Chênh theo y là 2.
- Chặng S → C gồm 8 cạnh, 9 ô tính cả hai đầu.

### 4.3. Giới hạn chiều dài của họ đường đơn điệu

Với S cố định ở `(1, 1)`, E ở `(w - 2, h - 2)`, ta có:

`before = mid + cy - 2`

`after = width - mid + height - cy - 4`

Cộng lại:

`before + after = width + height - 6`

Thay hàng checkpoint làm thay đổi tỷ lệ hai chặng, nhưng **không thay đổi tổng độ dài đường chính** trong họ sinh này. Đổi seed không thể tạo một tuyến chính dài gấp đôi khi công thức đã cố định tổng ấy.

Đây không phải lỗi cần che giấu bằng từ “ngẫu nhiên”. Nếu thiết kế cần nhiều khoảng độ dài, phải thay thuật toán: cho phép đường vòng có kiểm soát, chọn vị trí S/E khác hoặc dùng đồ thị phòng. Khi đó phải đo lại các giới hạn và giữ phép kiểm checkpoint bắt buộc.

### 4.4. Thêm ngách mà không vô tình thêm lối tắt

Mỗi lần thử nhánh:

1. Chọn một ô sàn đã có, trừ C, làm điểm gắn.
2. Chọn độ dài mục tiêu từ 1 đến giới hạn.
3. Chỉ xét một ô tường ở cùng phía dải phân cách.
4. Ô mới phải ở nội thất.
5. Ô mới phải tiếp xúc đúng một ô sàn hiện hữu, chính là ô đang đứng.
6. Mở ô ấy, rồi tiếp tục từ đó.
7. Nếu không còn ứng viên, dừng nhánh hiện tại, không cố đào bằng mọi giá.

Điểm 5 quan trọng vì cạnh của lưới được suy ra từ sàn kề nhau. Ta không thể nói “nhánh không nối vào đường chính lần thứ hai” chỉ dựa vào danh sách cạnh đã định vẽ. Một ô mới ở cạnh sàn cũ sẽ tạo một cạnh đi được, dù người viết mã không ghi cạnh ấy vào danh sách mong muốn.

Với điều kiện đúng một tiếp xúc, mỗi ô thêm vào là một lá của phần đồ thị đã tồn tại. Bắt đầu từ một đường đơn, kết quả vẫn là cây. Ngách có thể phân nhánh vì một lần thử sau được phép chọn điểm gắn trên nhánh trước, nhưng không tạo vòng.

Trong phạm vi này:

- Đường S → E là duy nhất và chính là đường đã lưu.
- Một ngách không chứa vật bắt buộc.
- Người chơi có thể đi vào rồi quay lại.
- Không có vòng tròn khám phá. Muốn có vòng, phải đổi chính sách chứ không coi cây là đã hỗ trợ vòng.

## 5. Seed, phiên bản và fallback có giới hạn

### 5.1. Seed không phải toàn bộ hợp đồng tái hiện

Ta tự định nghĩa một bộ sinh số nguyên 32-bit nhỏ trong ví dụ. Nó dùng phép nhân 32-bit qua `Math.imul` và đưa kết quả về số không dấu bằng `>>> 0`. Cách tính phép nhân được quy định trong [ECMAScript](https://tc39.es/ecma262/multipage/numbers-and-dates.html#sec-math.imul).

Bộ này phục vụ ví dụ học tập, không phải mật mã và không được dùng để bảo đảm tính công bằng của phần thưởng có giá trị. Phép ánh xạ sang một số nguyên nhỏ cũng không được quảng cáo là phép lấy mẫu đồng đều tuyệt đối. Mục tiêu là định nghĩa tường minh và chạy lại được cùng chuỗi quyết định.

Để tái hiện một màn, cần ít nhất:

- Seed số nguyên 32-bit không dấu.
- Tất cả cấu hình sinh.
- Phiên bản thuật toán.
- Quy tắc duyệt ứng viên và thứ tự các hướng.
- Ngữ nghĩa số học của bản cài đặt.

Lưu thêm ảnh chụp dữ liệu bố cục đã chuẩn hóa rất hữu ích cho lỗi hồi quy. Nó cho biết chính xác bản đồ đã được kiểm tra, kể cả khi thuật toán ở phiên bản sau đổi cách dùng seed.

Nếu dùng RNG của engine, hãy đọc cam kết phiên bản của engine. [Godot RandomNumberGenerator 4.5](https://docs.godotengine.org/en/4.5/classes/class_randomnumbergenerator.html) có seed và state riêng, nhưng tài liệu lưu ý thuật toán bên dưới là chi tiết cài đặt. Đừng mặc nhiên xem một seed là mã lưu trữ vĩnh viễn độc lập với mọi thay đổi engine.

### 5.2. Chỉ thử lại vì chất lượng được định nghĩa, không che lỗi bất biến

Ví dụ cho phép `maxAttempts` từ 0 đến 8. Mỗi lần chọn một hàng C, rồi xét độ dài tối thiểu trước/sau C.

- Nếu hàng không đạt ngưỡng thiết kế, thử lượt kế tiếp trong ngân sách.
- Nếu hàng đạt nhưng bộ kiểm tra phát hiện cấu trúc sai, ném lỗi `GENERATOR_BUG`.
- Không lặp lại âm thầm để “thử đến khi hết thấy lỗi” của thuật toán.

Hai loại thất bại này cần cách xử lý khác nhau. Thử lại có thể hợp lý với một ứng viên chưa đạt chất lượng. Nó không phải cách sửa một hàm xây nhánh làm hỏng bất biến.

### 5.3. Fallback tối giản, vẫn dùng đúng hợp đồng

Trước khi thử ngẫu nhiên, chương trình kiểm tra xem có hàng checkpoint nào có thể đáp ứng hai ngưỡng hay không.

Nếu không có, trả về `NO_FEASIBLE_ROW`, số lần thử bằng 0. Không tạo một màn trống, không đưa C ra biên và không giảm ngưỡng mà không báo.

Nếu có nhưng các lượt thử đều không chọn được hàng đạt, fallback:

1. Chọn hàng hợp lệ đầu tiên theo thứ tự tăng dần.
2. Dựng đường chuẩn theo thứ tự trục xác định.
3. Không thêm nhánh.
4. Chạy lại cùng `audit`.
5. Chỉ trả dữ liệu khi kiểm tra đạt.

Fallback được phép ít phong phú hơn. Nó không được phép không chơi được.

`maxAttempts: 0` là cách kiểm thử chủ động nhánh fallback, không phải lỗi cấu hình. Số nhánh yêu cầu là ngân sách thử, không phải số nhánh tối thiểu, nên fallback không có nhánh vẫn đúng hợp đồng của bài.

## 6. Ví dụ hoàn chỉnh: tuyến nhà kính và một lỗi lối tránh

### 6.1. Đầu vào và đầu ra mong đợi

Cấu hình mẫu:

| Tham số | Giá trị | Ý nghĩa |
|---|---:|---|
| width | 15 | Số cột, gồm cả tường biên |
| height | 11 | Số hàng, gồm cả tường biên |
| seed | 17 | Seed số nguyên |
| branchAttempts | 18 | Tối đa 18 lượt khởi tạo nhánh |
| branchMaxLen | 4 | Mỗi lượt tối đa 4 ô mới |
| minBefore | 3 | Số cạnh tối thiểu S → C |
| minAfter | 3 | Số cạnh tối thiểu C → E |
| maxAttempts | 4 | Tối đa 4 lần chọn hàng C |

Đầu ra là dữ liệu sàn, ba mốc, chứng cứ đường chính, sổ các nhánh đã mở, nguồn `sampled/fallback`, số lần thử và báo cáo kiểm tra. Không phải một cảnh đã dựng xong.

Với bản mã trong bài, seed 17 cho 20 cạnh đường chính, 8 cạnh trước C, 12 cạnh sau C, 31 ô sàn và 8 nhánh có ít nhất một ô mới. Những số này là kết quả xác định của ví dụ, không phải benchmark hay đặc tính thống kê chung.

### 6.2. Vì sao thiết kế theo cách này?

**Quyết định 1: tách hai phía bằng cột tường.** Ta cần một lý do rõ ràng khiến C bắt buộc. Nhược điểm là hình dáng ít tự do hơn, nhưng phù hợp một bài nền tảng về bảo đảm tuyến.

**Quyết định 2: dựng toàn bộ đường chính trước.** Nhánh không được tiêu thụ không gian rồi buộc đường bắt buộc đi vòng chữa cháy. Chứng cứ chính cũng không phụ thuộc vào số lượt thử nhánh.

**Quyết định 3: chỉ thêm ô có một tiếp xúc.** Quy tắc này ngăn vòng và lối tắt bên trong mỗi phía. Nó còn giúp chứng minh tất cả nhánh quay về được trong mô hình hai chiều.

**Quyết định 4: kiểm lại trên mảng sàn cuối cùng.** Bộ kiểm tra không chỉ đọc lời khai `main` hay `branches`. Nó suy ra cạnh thực từ các ô sàn để phát hiện sự khác biệt giữa ý định và bản đồ thực tế.

**Quyết định 5: giữ fallback tối giản.** Khi hết thử, giữ tuyến an toàn quan trọng hơn giữ số lượng nhánh. Yêu cầu nhánh tối thiểu, nếu bổ sung, phải trở thành một điều kiện mới với cách từ chối rõ ràng.

### 6.3. Lỗi cố ý: đào một hàng nối hai phía

Lấy bản fallback có C ở `(7, 7)`. Sau đó mở hàng `y = 8` từ `x = 1` đến `x = 13`.

Đường S → C → E cũ vẫn còn. Tuy nhiên có thể đi từ phía trái xuống hàng mới, băng qua `(7, 8)`, rồi lên phía phải mà không bước vào C. Bộ kiểm tra báo `CHECKPOINT_BYPASS` và `SEPARATOR_BROKEN`.

Tình huống này cho thấy tại sao không nên chỉ xác nhận rằng đường chính còn nguyên sau khi thêm nội dung.

### 6.4. Hết không gian nhánh không phải lỗi hoàn thành màn

Một số lượt thử không mở được ô nào. Điều ấy bình thường: vùng có thể đã chật, điểm gắn không có tường hợp lệ hoặc ô mới sẽ tiếp xúc hai sàn.

Đừng sửa bằng cách cho phép đào xuyên dải phân cách. Chỉ ghi nhận có ít nhánh hơn ngân sách và, nếu cần, thay đổi họ bố cục ở một phiên bản thiết kế khác.

## 7. Quy trình sinh và kiểm tra

```mermaid
flowchart TD
  A["Nhận seed và cấu hình"] --> B{"Schema và miền giá trị hợp lệ?"}
  B -- "Không" --> X["Từ chối, không công bố màn"]
  B -- "Có" --> C{"Có hàng checkpoint khả thi?"}
  C -- "Không" --> X
  C -- "Có" --> D["Thử hàng C trong ngân sách"]
  D --> E{"Đủ độ dài hai chặng?"}
  E -- "Không, còn lượt" --> D
  E -- "Không, hết lượt" --> F["Dựng fallback chuẩn, không nhánh"]
  E -- "Có" --> G["Dựng S đến C đến E"]
  G --> H["Thêm ngách cùng phía, một tiếp xúc"]
  H --> I["Duyệt sàn và tạm bỏ C"]
  F --> I
  I --> J{"Mọi bất biến đạt?"}
  J -- "Không" --> K["Báo lỗi cấu trúc, không che bằng retry"]
  J -- "Có" --> L["Đóng băng snapshot logic"]
  L --> M["Adapter dựng cảnh và kiểm tra bản dựng"]
```

Sơ đồ kết thúc ở adapter chứ không tuyên bố màn đã sẵn sàng cho người chơi. Engine có thể tạo sai collider, sai kích thước, sai ô trigger hoặc còn tác vụ dựng cảnh chưa hoàn tất. Đó là một lớp kiểm tra khác với đồ thị số học.

## 8. Chương trình tự chứa: đường chính trước, ngách sau

Sao chép toàn bộ khối sau vào `greenhouse-route.cjs`, chạy bằng `node greenhouse-route.cjs`. Tệp này là ví dụ để người học tự tạo trong môi trường thực hành của họ; không cần thư viện ngoài. Các phép thử dùng `node:assert/strict`.

Bản mã giới hạn kích thước lưới, độ dài nhánh và số lần thử trước khi cấp phát dữ liệu chính. Đầu vào được mong đợi là dữ liệu JavaScript/JSON thông thường, không phải đối tượng có getter độc hại. Bộ kiểm tra snapshot cũng ràng buộc kích thước mảng để tránh coi một cấu trúc tùy ý là bản đồ hợp lệ.

```javascript
"use strict";

const assert = require("node:assert/strict");
let checks = 0;
function ok(value, note) { checks++; assert.ok(value, note); }
function eq(actual, expected, note) {
  checks++; assert.deepEqual(actual, expected, note);
}
function throws(fn, pattern) { checks++; assert.throws(fn, pattern); }

const VERSION = "greenhouse-route-v1";
const DIRS = [[1, 0], [0, 1], [-1, 0], [0, -1]];
const DEFAULT = {
  width: 15, height: 11, seed: 17,
  branchAttempts: 18, branchMaxLen: 4,
  minBefore: 3, minAfter: 3, maxAttempts: 4
};

function config(input = {}, complete = false) {
  if (!input || typeof input !== "object" || Array.isArray(input))
    throw new Error("BAD_CONFIG");
  const keys = Object.keys(DEFAULT);
  if (Object.keys(input).some(k => !keys.includes(k)) ||
      (complete && Object.keys(input).length !== keys.length))
    throw new Error("BAD_CONFIG_KEYS");
  const c = {...DEFAULT, ...input};
  const integer = (v, lo, hi) =>
    Number.isSafeInteger(v) && v >= lo && v <= hi;
  if (!integer(c.width, 9, 61) || c.width % 2 !== 1 ||
      !integer(c.height, 7, 41) ||
      !integer(c.seed, 0, 0xffffffff) ||
      !integer(c.branchAttempts, 0, 200) ||
      !integer(c.branchMaxLen, 1, 8) ||
      !integer(c.minBefore, 0, 1000) ||
      !integer(c.minAfter, 0, 1000) ||
      !integer(c.maxAttempts, 0, 8))
    throw new Error("BAD_CONFIG_VALUE");
  return c;
}

function rng32(seed) {
  let state = seed >>> 0;
  return {
    next() {
      state = (Math.imul(state, 1664525) + 1013904223) >>> 0;
      return state;
    },
    int(n) {
      if (!Number.isSafeInteger(n) || n < 1 || n > 0x100000000)
        throw new Error("BAD_RANGE");
      return Math.floor((this.next() / 0x100000000) * n);
    }
  };
}

function freezeDeep(value) {
  if (value && typeof value === "object" && !Object.isFrozen(value)) {
    for (const item of Object.values(value)) freezeDeep(item);
    Object.freeze(value);
  }
  return value;
}

function id(x, y, w) { return y * w + x; }
function xy(i, w) { return [i % w, Math.floor(i / w)]; }
function adjacent(a, b, w) {
  const [ax, ay] = xy(a, w), [bx, by] = xy(b, w);
  return Math.abs(ax - bx) + Math.abs(ay - by) === 1;
}
function neighbors(i, w, h) {
  const [x, y] = xy(i, w), out = [];
  for (const [dx, dy] of DIRS) {
    const nx = x + dx, ny = y + dy;
    if (nx >= 0 && nx < w && ny >= 0 && ny < h)
      out.push(id(nx, ny, w));
  }
  return out;
}

function bfs(cells, w, h, from, blocked = -1) {
  const distance = Array(cells.length).fill(-1);
  const parent = Array(cells.length).fill(-1);
  if (from === blocked || cells[from] !== 1)
    return {distance, parent, visited: 0};
  const queue = [from];
  distance[from] = 0;
  for (let head = 0; head < queue.length; head++) {
    const current = queue[head];
    for (const next of neighbors(current, w, h)) {
      if (next !== blocked && cells[next] === 1 && distance[next] < 0) {
        distance[next] = distance[current] + 1;
        parent[next] = current;
        queue.push(next);
      }
    }
  }
  return {distance, parent, visited: queue.length};
}

function mainFor(c, cy, random, canonical) {
  const w = c.width, h = c.height, mid = (w - 1) / 2;
  const start = id(1, 1, w), checkpoint = id(mid, cy, w);
  const exit = id(w - 2, h - 2, w);
  const main = [start];
  function toward(tx, ty) {
    let [x, y] = xy(main[main.length - 1], w);
    while (x !== tx || y !== ty) {
      const choices = [];
      if (x !== tx) choices.push([Math.sign(tx - x), 0]);
      if (y !== ty) choices.push([0, Math.sign(ty - y)]);
      const [dx, dy] = choices[canonical ? 0 : random.int(choices.length)];
      x += dx; y += dy; main.push(id(x, y, w));
    }
  }
  toward(mid - 1, cy);
  main.push(checkpoint, id(mid + 1, cy, w));
  toward(w - 2, h - 2);
  return {start, checkpoint, exit, main};
}

function rowFits(c, cy) {
  const mid = (c.width - 1) / 2;
  const before = mid + cy - 2;
  const after = c.width - mid + c.height - cy - 4;
  return before >= c.minBefore && after >= c.minAfter;
}

function branchInto(c, cells, main, random) {
  const w = c.width, h = c.height, mid = (w - 1) / 2;
  const anchors = main.filter(i => i % w !== mid);
  const branches = [];
  let probes = 0;
  for (let attempt = 0; attempt < c.branchAttempts; attempt++) {
    let current = anchors[random.int(anchors.length)];
    const anchor = current, side = Math.sign(current % w - mid);
    const length = 1 + random.int(c.branchMaxLen), added = [];
    for (let step = 0; step < length; step++) {
      const options = neighbors(current, w, h).filter(next => {
        probes++;
        const [x, y] = xy(next, w);
        if (x <= 0 || x >= w - 1 || y <= 0 || y >= h - 1 ||
            x === mid || Math.sign(x - mid) !== side || cells[next] !== 0)
          return false;
        const touching = neighbors(next, w, h).filter(n => cells[n] === 1);
        return touching.length === 1 && touching[0] === current;
      });
      if (options.length === 0) break;
      current = options[random.int(options.length)];
      cells[current] = 1;
      added.push(current);
      anchors.push(current);
    }
    if (added.length) branches.push({anchor, cells: added});
  }
  return {branches, probes};
}

function audit(level) {
  const issues = [];
  const issue = name => { if (!issues.includes(name)) issues.push(name); };
  let c;
  try { c = config(level && level.config, true); }
  catch { return {ok: false, issues: ["INVALID_CONFIG"]}; }
  const w = c.width, h = c.height, n = w * h, mid = (w - 1) / 2;
  const validId = v => Number.isSafeInteger(v) && v >= 0 && v < n;
  if (!level || level.version !== VERSION ||
      !["sampled", "fallback"].includes(level.source) ||
      !Number.isSafeInteger(level.attemptsMade) ||
      level.attemptsMade < 0 || level.attemptsMade > c.maxAttempts ||
      (level.source === "sampled" && level.attemptsMade === 0) ||
      (level.source === "fallback" && level.attemptsMade !== c.maxAttempts) ||
      !Array.isArray(level.cells) || level.cells.length !== n ||
      level.cells.some(v => v !== 0 && v !== 1) ||
      !Array.isArray(level.main) || level.main.length > n ||
      !level.main.every(validId) ||
      !Array.isArray(level.branches) ||
      level.branches.length > c.branchAttempts ||
      ![level.start, level.checkpoint, level.exit].every(validId))
    return {ok: false, issues: ["BAD_SCHEMA"]};

  const {cells, main, start, checkpoint, exit} = level;
  const [cx, cy] = xy(checkpoint, w);
  if (start !== id(1, 1, w) || exit !== id(w - 2, h - 2, w) ||
      cx !== mid || cy < 2 || cy > h - 3 ||
      new Set([start, checkpoint, exit]).size !== 3)
    issue("BAD_MARKERS");
  if (![start, checkpoint, exit].every(i => cells[i] === 1))
    issue("MARKER_BLOCKED");
  for (let y = 0; y < h; y++)
    for (let x = 0; x < w; x++) {
      const i = id(x, y, w);
      if ((x === 0 || x === w - 1 || y === 0 || y === h - 1) && cells[i])
        issue("OPEN_BORDER");
      if (x === mid && cells[i] && i !== checkpoint)
        issue("SEPARATOR_BROKEN");
    }

  const ci = main.indexOf(checkpoint);
  if (main.length < 3 || main[0] !== start ||
      main[main.length - 1] !== exit ||
      new Set(main).size !== main.length ||
      main.some(i => cells[i] !== 1) ||
      main.some((i, k) => k > 0 && !adjacent(main[k - 1], i, w)) ||
      ci < 1 || ci >= main.length - 1)
    issue("BAD_MAIN");
  if (ci < c.minBefore || main.length - 1 - ci < c.minAfter)
    issue("SEGMENT_TOO_SHORT");

  const built = new Set(main);
  for (const branch of level.branches) {
    if (!branch || !validId(branch.anchor) || !built.has(branch.anchor) ||
        branch.anchor % w === mid ||
        !Array.isArray(branch.cells) || branch.cells.length < 1 ||
        branch.cells.length > c.branchMaxLen ||
        !branch.cells.every(validId)) {
      issue("BAD_BRANCH"); continue;
    }
    let previous = branch.anchor;
    const side = Math.sign(previous % w - mid);
    for (const i of branch.cells) {
      const [x, y] = xy(i, w);
      const touching = neighbors(i, w, h).filter(j => built.has(j));
      if (built.has(i) || cells[i] !== 1 ||
          x <= 0 || x >= w - 1 || y <= 0 || y >= h - 1 ||
          x === mid || Math.sign(x - mid) !== side ||
          !adjacent(previous, i, w) ||
          touching.length !== 1 || touching[0] !== previous)
        issue("BAD_BRANCH");
      built.add(i); previous = i;
    }
  }
  if (level.branches.length > c.branchAttempts) issue("TOO_MANY_BRANCHES");
  const floorCount = cells.reduce((sum, v) => sum + v, 0);
  if (built.size !== floorCount || [...built].some(i => cells[i] !== 1))
    issue("UNDOCUMENTED_FLOOR");

  const fromStart = bfs(cells, w, h, start);
  const fromCheckpoint = bfs(cells, w, h, checkpoint);
  const without = bfs(cells, w, h, start, checkpoint);
  if (fromStart.visited !== floorCount) issue("DISCONNECTED_FLOOR");
  if (fromStart.distance[checkpoint] < 0 ||
      fromCheckpoint.distance[exit] < 0) issue("NO_MAIN_CONNECTION");
  if (without.distance[exit] >= 0) issue("CHECKPOINT_BYPASS");
  let edgeCount = 0;
  for (let i = 0; i < n; i++)
    if (cells[i])
      for (const j of neighbors(i, w, h))
        if (j > i && cells[j]) edgeCount++;
  if (edgeCount !== floorCount - 1) issue("FLOOR_NOT_TREE");
  if (fromStart.distance[checkpoint] !== ci ||
      fromCheckpoint.distance[exit] !== main.length - 1 - ci)
    issue("MAIN_NOT_UNIQUE_SHORTEST");

  return {
    ok: issues.length === 0, issues, floorCount, edgeCount,
    before: fromStart.distance[checkpoint],
    after: fromCheckpoint.distance[exit],
    bypass: without.distance[exit] >= 0
  };
}

function assemble(c, cy, random, source, attemptsMade) {
  const route = mainFor(c, cy, random, source === "fallback");
  const cells = Array(c.width * c.height).fill(0);
  for (const i of route.main) cells[i] = 1;
  const growth = source === "fallback" ? {branches: [], probes: 0} :
    branchInto(c, cells, route.main, random);
  const level = {
    version: VERSION, config: {...c}, source, attemptsMade,
    start: route.start, checkpoint: route.checkpoint, exit: route.exit,
    cells, main: route.main, branches: growth.branches
  };
  const report = audit(level);
  if (!report.ok)
    throw new Error("GENERATOR_BUG:" + report.issues.join(","));
  return {ok: true, level: freezeDeep(level), report, probes: growth.probes};
}

function generate(input = {}) {
  const c = config(input);
  let fallbackRow = null;
  for (let cy = 2; cy <= c.height - 3; cy++)
    if (rowFits(c, cy)) { fallbackRow = cy; break; }
  if (fallbackRow === null)
    return {ok: false, reason: "NO_FEASIBLE_ROW", attemptsMade: 0};
  for (let trial = 0; trial < c.maxAttempts; trial++) {
    const seed = (c.seed + Math.imul(trial, 0x9e3779b9)) >>> 0;
    const random = rng32(seed);
    const cy = 2 + random.int(c.height - 4);
    if (!rowFits(c, cy)) continue;
    return assemble(c, cy, random, "sampled", trial + 1);
  }
  return assemble(c, fallbackRow, rng32(c.seed), "fallback", c.maxAttempts);
}

function ascii(level) {
  const {width: w, height: h} = level.config;
  return Array.from({length: h}, (_, y) =>
    Array.from({length: w}, (_, x) => {
      const i = id(x, y, w);
      return i === level.start ? "S" : i === level.checkpoint ? "C" :
        i === level.exit ? "E" : level.cells[i] ? "." : "#";
    }).join("")).join("\n");
}
function clone(value) { return JSON.parse(JSON.stringify(value)); }

// Tests: both generated output and deliberately broken snapshots.
for (const width of [9, 15, 21]) {
  for (const height of [7, 11, 15]) {
    for (let seed = 0; seed < 48; seed++) {
      const result = generate({width, height, seed});
      const again = generate({width, height, seed});
      ok(result.ok, "valid contract produces a level");
      ok(audit(result.level).ok, "independent audit");
      eq(result.level, again.level, "same input, same snapshot");
      eq(result.report.bypass, false, "checkpoint mandatory");
      eq(result.report.edgeCount, result.report.floorCount - 1, "tree");
      eq(result.level.main.length - 1, width + height - 6, "known limit");
      ok(result.probes <= 4 * 18 * 4, "bounded branch probes");
      const noBranches = generate({width, height, seed, branchAttempts: 0});
      eq(result.level.main, noBranches.level.main, "main before branches");
      eq(noBranches.report.floorCount, noBranches.level.main.length);
    }
  }
}
const fallback = generate({width: 15, height: 11, seed: 17,
  minBefore: 12, minAfter: 7, maxAttempts: 0});
ok(fallback.ok);
eq(fallback.level.source, "fallback");
eq(xy(fallback.level.checkpoint, 15), [7, 7]);
eq([fallback.report.before, fallback.report.after], [12, 8]);
eq(fallback.level.branches.length, 0);
eq(fallback.probes, 0);
eq(generate({minBefore: 1000}).reason, "NO_FEASIBLE_ROW");
eq(generate({minBefore: 1000}).attemptsMade, 0);
throws(() => generate({width: 10}), /BAD_CONFIG_VALUE/);
throws(() => generate({seed: -1}), /BAD_CONFIG_VALUE/);
throws(() => generate({seed: "17"}), /BAD_CONFIG_VALUE/);
throws(() => generate({branchAttempts: Infinity}), /BAD_CONFIG_VALUE/);
throws(() => generate({maxAttempts: 9}), /BAD_CONFIG_VALUE/);
throws(() => generate({typo: 2}), /BAD_CONFIG_KEYS/);
throws(() => generate(null), /BAD_CONFIG/);
ok(generate({seed: 0xffffffff}).ok);
const sample = generate({seed: 17});
throws(() => { sample.level.cells[0] = 1; }, /read only|readonly/i);
const bypass = clone(fallback.level);
for (let x = 1; x < 14; x++) bypass.cells[id(x, 8, 15)] = 1;
const badReport = audit(bypass);
ok(badReport.issues.includes("CHECKPOINT_BYPASS"));
ok(badReport.issues.includes("SEPARATOR_BROKEN"));
const cut = clone(sample.level);
cut.cells[cut.checkpoint] = 0;
ok(audit(cut).issues.includes("MARKER_BLOCKED"));
ok(audit(cut).issues.includes("NO_MAIN_CONNECTION"));
const isolated = clone(fallback.level);
isolated.cells[id(1, 9, 15)] = 1;
ok(audit(isolated).issues.includes("DISCONNECTED_FLOOR"));
const wrongMain = clone(sample.level);
wrongMain.main.reverse();
ok(audit(wrongMain).issues.includes("BAD_MAIN"));
const malformed = clone(sample.level);
malformed.cells[0] = 2;
eq(audit(malformed), {ok: false, issues: ["BAD_SCHEMA"]});
const unknownVersion = clone(sample.level);
unknownVersion.version = "greenhouse-route-v999";
eq(audit(unknownVersion), {ok: false, issues: ["BAD_SCHEMA"]});
const missingConfig = clone(sample.level);
delete missingConfig.config.seed;
eq(audit(missingConfig), {ok: false, issues: ["INVALID_CONFIG"]});

console.log(ascii(sample.level));
console.log(JSON.stringify({
  version: VERSION,
  mainEdges: sample.level.main.length - 1,
  before: sample.report.before,
  after: sample.report.after,
  floorCount: sample.report.floorCount,
  branches: sample.level.branches.length,
  source: sample.level.source,
  attemptsMade: sample.level.attemptsMade,
  probes: sample.probes,
  fallback: {
    checkpoint: xy(fallback.level.checkpoint, 15),
    before: fallback.report.before,
    after: fallback.report.after
  },
  checks
}, null, 2));

```

### 8.1. Kết quả mẫu và cách đọc

Chương trình in bản đồ ASCII sau cho cấu hình mặc định:

```text
###############
#S#############
#...####.######
#.#....C..##.##
#.#.#.###.##..#
#####.###....##
##########.#..#
#############.#
#############.#
#############E#
###############
```

Ký hiệu `#` là tường, `.` là sàn thường. S và E không nhất thiết nằm trên cùng một hàng. Trên cột giữa, C là ô sàn duy nhất.

Phần tổng hợp cuối cùng:

```json
{
  "version": "greenhouse-route-v1",
  "mainEdges": 20,
  "before": 8,
  "after": 12,
  "floorCount": 31,
  "branches": 8,
  "source": "sampled",
  "attemptsMade": 1,
  "probes": 84,
  "fallback": {
    "checkpoint": [7, 7],
    "before": 12,
    "after": 8
  },
  "checks": 3914
}
```

Đây là kết quả của bản mã được trình bày, không phải cam kết rằng mọi bộ sinh dùng seed 17 cho cùng hình. Đổi thứ tự hướng trong `DIRS`, cách lấy mẫu hoặc thuật toán tạo đường có thể đổi kết quả. Khi thay đổi có chủ đích làm mất tính tái hiện, cần nâng phiên bản.

`checks` là số lần gọi các hàm bọc kiểm tra trong chương trình. Nó không phải số seed duy nhất, số người đã chơi hay một thước đo chất lượng trải nghiệm. Tập sinh theo ma trận gồm 432 tổ hợp kích thước/seed; mỗi tổ hợp kiểm tra nhiều bất biến.

### 8.2. Các vai trò trong mã

| Hàm | Trách nhiệm | Điều không nên nhét thêm vào |
|---|---|---|
| `config` | Chuẩn hóa và từ chối giá trị ngoài miền | Tự sửa width chẵn thành lẻ mà không báo |
| `rng32` | Chuỗi quyết định tái hiện được theo ngữ nghĩa đã định | Dùng chung với hiệu ứng giao diện hoặc phần thưởng thật |
| `mainFor` | Tạo chứng cứ S → C → E | Dựng asset, phát âm thanh hay lưu checkpoint |
| `branchInto` | Thêm sàn có kiểm soát và ghi sổ nhánh | Phá tường để ép đạt đủ số nhánh |
| `audit` | Đọc snapshot và kiểm tra sàn thực | Tin vô điều kiện vào metadata do bộ sinh khai |
| `assemble` | Lắp dữ liệu và chỉ chấp nhận khi audit đạt | Nuốt lỗi cấu trúc rồi công bố tạm |
| `generate` | Quản lý thử giới hạn và fallback | Vòng lặp vô hạn cho đến khi “đẹp” |
| `ascii` | Hiển thị dữ liệu để xem nhanh | Định nghĩa lại tính đi được của ô |

Mặc dù `audit` độc lập với luồng xây dựng, nó vẫn là mã cùng dự án. Một lỗi chung về quy ước tọa độ có thể lọt qua cả hai. Vì thế ma trận seed, trường hợp cố ý phá, các công thức tính tay và kiểm tra trong engine vẫn cần thiết.

### 8.3. Tại sao dựng lại từng nhánh trong audit?

Dữ liệu nhánh là lời giải thích cách sàn được thêm. Bộ kiểm tra bắt đầu từ `main`, rồi lần lượt thêm lại các ô nhánh vào tập `built`. Với mỗi ô mới, nó kiểm tra số tiếp xúc với phần đã được dựng.

Điều này kiểm tra cả:

- Nhánh có bắt đầu từ nơi đã tồn tại không.
- Nhánh có được khai theo thứ tự kề nhau không.
- Một ô có bị khai hai lần không.
- Có ô sàn cuối cùng nào không nằm trong chứng cứ chính hoặc sổ nhánh không.
- Một nhánh có xâm nhập dải giữa hoặc đổi phía không.

Sau đó vẫn phải duyệt **mảng sàn cuối cùng**. Chỉ kiểm sổ xây dựng mà không đối chiếu sàn có thể bỏ sót một hàm khác đã mở thêm ô.

Audit không phải bằng chứng mật mã rằng một snapshot thực sự được sinh từ seed khai trong nó. Đó là kiểm tra cấu trúc và hợp đồng. Muốn đối chiếu nguồn gốc, có thể sinh lại từ đúng phiên bản/cấu hình rồi so sánh dữ liệu chuẩn hóa; muốn xác thực gói từ bên ngoài còn cần một lớp tin cậy khác.

## 9. Đọc các bảo đảm đúng mức

### 9.1. Điều đã được kiểm tra bằng chương trình

Chương trình thực thi những nhóm kiểm tra sau:

- Tái hiện cùng đầu vào cho cùng snapshot.
- Ma trận kích thước và seed hợp lệ cho sàn nối liền.
- Không có đường tránh checkpoint.
- Số cạnh đồ thị sàn bằng số đỉnh trừ một.
- Tổng cạnh đường chính đúng giới hạn của họ đường đơn điệu.
- Đổi số lần thử nhánh không thay đường chính đã dựng trước.
- Fallback được kích hoạt chủ động và có hàng C đúng dự kiến.
- Hợp đồng không khả thi bị từ chối trước khi thử ngẫu nhiên.
- Cấu hình sai bị từ chối.
- Snapshot đã trả về bị đóng băng ở các lớp dữ liệu.
- Các đột biến cố ý mở lối tránh, chặn C, tạo sàn cô lập, đảo đường hoặc đổi schema đều bị phát hiện.

Đó là kiểm chứng dữ liệu và thuật toán ở mức ví dụ. Không có engine chạy ngầm trong các assertion này.

### 9.2. Vì sao cây nối liền không gây ngách một chiều trong mô hình?

Ta cho mọi cạnh sàn kề nhau đi được cả hai chiều. Nếu toàn bộ sàn nối với S và E cũng nằm trong thành phần đó, từ mọi ô sàn đều có đường quay ra E. Trong một cây, đường ấy là duy nhất.

Nhận định này phụ thuộc ba điều kiện: đồ thị không đổi, cạnh hai chiều và người chơi không mất khả năng đi qua cạnh. Nếu thêm cửa đóng vĩnh viễn, vật phẩm tiêu hao hoặc rơi một chiều, việc duyệt vị trí đơn thuần không còn đủ. Cần đưa trạng thái liên quan vào đỉnh tìm kiếm, chẳng hạn `(vị trí, đã_lấy_chìa, trạng_thái_cửa)`.

Ngay cả ở đồ thị tĩnh, người chơi vẫn có thể thấy khó chịu vì ngách dài, thiếu dấu hiệu quay lại hoặc phần thưởng không đáng công. Không mắc kẹt về mặt hình thức không đồng nghĩa ngách có giá trị thiết kế.

### 9.3. Tại sao không dùng một lần tìm đường ngắn nhất là đủ?

BFS với cạnh đồng giá tìm được khoảng cách tính bằng số cạnh. Đây là vai trò được mô tả trong [tài liệu BFS của Boost Graph Library](https://www.boost.org/doc/libs/1_89_0/libs/graph/doc/breadth_first_search.html).

Nhưng đường ngắn nhất chỉ là một đường. Nếu đường qua C dài 4 cạnh và lối tránh dài 5 cạnh, một lần tìm đường ngắn nhất vẫn trả về tuyến qua C. Người chơi thích khám phá có thể chọn lối tránh dài hơn. Muốn kiểm tra “mọi đường đều qua C”, phải hỏi một câu khác, như phép duyệt sau khi bỏ C trong bài.

Cũng không cần cài A* chỉ để kiểm tra tính liên thông của lưới nhỏ này. BFS là đủ cho cạnh đồng giá. Khi thay mô hình chi phí hoặc cần tìm đường lúc chơi, lựa chọn thuật toán có thể khác.

### 9.4. Bảo toàn checkpoint không đồng nghĩa bảo toàn nhịp độ

Một nhánh cùng phía có thể không bỏ qua C nhưng vẫn:

- Kéo dài thời gian người chơi tìm C.
- Tạo nhiều quyết định trước khi cơ chế mới được giới thiệu.
- Có phần thưởng trông bắt buộc dù thực chất là tùy chọn.
- Làm cảnh quá rối, khó nhìn đường.
- Đẩy checkpoint ra khỏi vùng dễ nhận biết của camera.

Vì thế, sau khi bảo đảm cấu trúc, còn cần ngân sách khám phá và kiểm tra trải nghiệm. Có thể giới hạn tổng ô nhánh, độ sâu tính từ tuyến chính hoặc số ngã rẽ giữa hai mốc. Ví dụ hiện tại chỉ ràng buộc mỗi lượt nhánh và số lượt thử, chưa bảo đảm một nhịp độ khám phá cụ thể.

## 10. Từ snapshot logic sang màn trong engine

### 10.1. Có một ranh giới công bố rõ ràng

Một luồng tích hợp hợp lý:

1. Nhận yêu cầu tạo màn với định danh lượt chơi và phiên bản yêu cầu.
2. Sinh vào dữ liệu riêng, không thay màn đang hoạt động.
3. Chạy audit, giữ snapshot đã chấp nhận.
4. Adapter dựng sàn, tường, mốc và collider theo snapshot đó.
5. Chờ những phần dựng cảnh bắt buộc hoàn tất.
6. Kiểm tra đường đi/collider/trigger trên bản dựng thực.
7. Chỉ khi đúng yêu cầu hiện tại, chuyển quyền điều khiển sang màn mới.
8. Hủy hoặc bỏ kết quả đến muộn thuộc yêu cầu cũ.

Bước 5 không được thay bằng “đã gọi hàm đặt tile”. Một số engine xử lý cập nhật theo đợt. Chẳng hạn [TileMapLayer của Godot 4.5](https://docs.godotengine.org/en/4.5/classes/class_tilemaplayer.html) có các cập nhật dồn vào cuối khung hình. Adapter cần theo đúng hành vi phiên bản engine, không suy luận trạng thái sẵn sàng chỉ từ việc hàm API đã trả về.

Một thất bại ở adapter không phải lý do sửa mảng sàn bằng tay rồi vẫn gắn báo cáo audit cũ. Hãy dựng lại hoặc tăng revision, kiểm tra lại và giữ nguồn dữ liệu nhất quán.

### 10.2. Đồng nhất cách di chuyển của bộ kiểm và trò chơi

Nếu dùng AStarGrid2D để đối chiếu, cần đồng nhất miền lưới, ô solid và quy tắc đường chéo. [Tài liệu AStarGrid2D 4.5](https://docs.godotengine.org/en/4.5/classes/class_astargrid2d.html) tách các cấu hình này. Ví dụ bài học là bốn hướng; adapter phải tắt đường chéo khi dùng phép kiểm tương đương.

Những khác biệt cần kiểm tra thêm trong một bản dựng:

| Bộ kiểm dữ liệu | Nguy cơ trong cảnh thực | Phép kiểm thích hợp |
|---|---|---|
| Sàn là một ô đi được | Collider trang trí chặn cả lối | Chạy nhân vật có kích thước thật qua tuyến |
| Cột giữa chỉ mở C | Nhân vật nhảy qua tường bên cạnh | Kiểm mô hình di chuyển thực, không chỉ raster |
| C và E là ô riêng | Trigger quá rộng chồng lên nhau | Hiện vùng trigger và kiểm thứ tự xác nhận |
| Biên là tường | Một điểm spawn nằm ngoài collider | Kiểm chuyển đổi cell → world và vị trí thân |
| Lưới đã nối | Navigation đang dùng revision cũ | Chờ cập nhật và đối chiếu định danh bản dựng |
| ASCII dễ theo dõi | Camera che mốc hoặc font dấu hiệu khó đọc | Kiểm hiển thị thật với tùy chọn tiếp cận |

Bộ sinh không nên tự nới rộng tuyên bố bảo đảm sau mỗi bảng. Cần thu thập đúng bằng chứng cho từng lớp.

### 10.3. Đi qua ô C và xác nhận checkpoint là hai việc

Một hợp đồng runtime đơn giản là: khi chuyển vị trí logic vào C thành công, trạng thái `visitedC` được bật ngay trong cùng giao dịch logic. Việc phát sáng biểu tượng hay phát âm thanh diễn ra sau đó và không quyết định người chơi có quyền ra E hay không.

Nếu trò chơi yêu cầu người chơi bấm nút tại C, thì “C nằm trên mọi đường” không đủ. Người chơi có thể đi qua nhưng không xác nhận. Khi ấy, E phải kiểm `checkpointActivated`, có gợi ý hợp lý và lối quay lại nếu chưa kích hoạt.

Tương tự, một checkpoint để hồi phục sau thất bại cần dữ liệu khôi phục được định nghĩa riêng: vị trí, trạng thái màn, vật phẩm nào giữ lại, thao tác đang chờ nào bị hủy. Bộ sinh ở bài này chỉ bố trí mốc và bảo toàn tuyến, không cài đặt lưu dữ liệu bền vững hay khôi phục thế giới.

### 10.4. Thêm nhiều checkpoint không chỉ là thêm nhiều ký tự C

Với thứ tự S → C1 → C2 → E, cần bảo đảm từng mốc không bị bỏ qua theo hợp đồng. Một cách xây dựng là chia thành ba vùng với mỗi ranh giới chỉ có một cửa mốc. Sau đó kiểm thứ tự bằng đồ thị trạng thái hoặc các phép duyệt phù hợp.

Chỉ kiểm “mọi C đều tới được từ S” không chứng minh chúng được gặp theo thứ tự. Chỉ chèn C1/C2 vào mảng `main` cũng không cấm nhánh nối chéo.

Nếu checkpoint có thể lựa chọn thay vì bắt buộc, hãy đổi tên yêu cầu và phép kiểm. Không dùng một validator bắt buộc thứ tự để loại những màn vốn được thiết kế cho tự do khám phá.

## 11. Chi phí, giới hạn và cách gỡ lỗi

### 11.1. Đếm công việc trước khi đo thời gian

Gọi `A` là số lượt thử nhánh, `L` là chiều dài tối đa mỗi lượt. Mỗi bước xét nhiều nhất bốn ô lân cận, nên:

`candidateProbes <= 4 * A * L`

Với A = 18 và L = 4, giới hạn là 288 lần xét ứng viên. Kết quả 84 của seed mẫu nằm trong giới hạn này.

Mỗi phép xét hợp lệ còn có thể xem bốn ô xung quanh ứng viên. Con số 288 không phải tổng số lần đọc ô của toàn chương trình và càng không phải mili giây CPU. Nó không tính các lượt BFS, khởi tạo mảng, đóng băng snapshot hay kiểm thử.

Trong lưới bốn hướng, số cạnh tỷ lệ với số ô. Các lượt duyệt và quét đầy đủ trong audit có chi phí theo kích thước bản đồ; phần phát triển nhánh bị chặn bởi A và L. Những giới hạn đầu vào ngăn ví dụ phình vô hạn, nhưng chưa thay thế việc đo thời gian/bộ nhớ trên nền tảng mục tiêu.

### 11.2. Nhật ký nên mô tả quyết định nào?

Một bản ghi lỗi hữu ích nên có:

- Phiên bản thuật toán và config đầy đủ.
- Seed, nguồn sampled/fallback và số lượt đã thử.
- Định danh snapshot hoặc bản dữ liệu chuẩn hóa.
- Tên bất biến sai.
- Tọa độ liên quan, như ô mở thêm trên dải giữa.
- Cách tái hiện nhỏ nhất khi đã rút gọn lỗi.

Không ghi “seed xấu” như thể đó là nguyên nhân cuối cùng. Nếu seed hợp lệ tạo màn hỏng, trách nhiệm nằm ở hợp đồng hoặc thuật toán. Seed chỉ giúp tái hiện.

Với lỗi lối tránh, hiển thị một đường S → E trong đồ thị đã bỏ C thường có ích hơn chỉ in `false`. Ví dụ đã lưu `parent` trong BFS để có thể phát triển tính năng chẩn đoán ấy. Bản chính chưa xuất đường lối tránh thành báo cáo đầy đủ.

### 11.3. Những điều bộ mã chưa làm

- Không đo độ vui, khó hiểu hay mức hấp dẫn của phần thưởng.
- Không lấy mẫu đồng đều trên mọi bản đồ hợp lệ.
- Không tạo phòng rộng, cầu thang, nền tảng nhảy hoặc đường chéo.
- Không điều phối nhiều nhân vật cùng lúc.
- Không làm mới bản đồ đang có người đứng trong đó.
- Không bảo đảm vật thể trang trí thật không che hoặc chặn đường.
- Không dựng engine, nướng navigation hay chạy thử với người.
- Không chứng nhận khả năng tiếp cận.
- Không xác thực dữ liệu không tin cậy bằng chữ ký.
- Không thực hiện lưu/khôi phục checkpoint bền vững.

Biết rõ các giới hạn giúp bạn mở rộng đúng chỗ thay vì phụ thuộc nhầm vào một bảo đảm chưa từng có.

## 12. Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân thường gặp | Cách sửa và xác minh |
|---|---|---|
| Đi tới E nhưng chưa gặp C | Chỉ kiểm một đường chứng cứ | Duyệt lại với C bị chặn, phải không tìm thấy E |
| Sau khi thêm ngách, E vẫn tới được nên tưởng đạt | Phép kiểm liên thông không kiểm mốc bắt buộc | Kiểm riêng hai điều kiện có tuyến và không có lối tránh |
| Bản đồ có vòng không dự kiến | Ô mới tiếp xúc hai sàn cũ | Tính tiếp xúc trên sàn thực, yêu cầu đúng một ô |
| Một nhánh xuyên dải giữa | Hàm đào bỏ qua ràng buộc vùng | Chặn mọi ứng viên ở cột giữa, trừ C của đường chính |
| Đếm nhầm độ dài | Dùng số ô thay số cạnh | Tuyến k ô có k−1 cạnh; có test tính tay |
| Đổi seed mãi mà tổng đường vẫn bằng nhau | Họ đường đơn điệu cố định tổng độ dài | Đọc công thức, đổi họ bố cục nếu cần biến thiên thật |
| Thỉnh thoảng đứng mãi ở màn tải | Retry không có giới hạn | Giới hạn lượt thử, dùng fallback hoặc từ chối rõ |
| Fallback sinh C sát S hơn yêu cầu | Fallback tự nới minBefore | Chạy cùng audit và giữ nguyên config |
| Hai máy cùng seed nhưng khác bố cục | Khác thuật toán, thứ tự duyệt hoặc phiên bản | Lưu version/config và snapshot chuẩn hóa, không chỉ seed |
| Trang trí thay đổi tuyến chính | Dùng chung luồng quyết định ở giai đoạn sớm | Giữ dựng tuyến trước; thiết kế luồng trang trí độc lập khi thêm |
| Audit đạt nhưng nhân vật không đi lọt | Mô hình ô không chứa kích thước/collider thật | Kiểm clearance và chạy motor trong engine |
| Đã đứng trên C nhưng không lưu tiến trình | Nhầm bố trí mốc với xác nhận runtime | Định nghĩa sự kiện/điều kiện kích hoạt riêng |
| Một mảng sàn lạ được trả về như thể hợp lệ | Chỉ tin metadata main/branches | Đối chiếu toàn bộ sàn, schema và cạnh suy ra |
| Có sàn không tới được | Hàm phụ mở ô không nối phần đã có | Duyệt từ S và so số ô được thăm với tổng sàn |
| Lỗi bất biến bị che sau vài lần thử | Retry dùng cho cả bug cấu trúc | Phân biệt không đạt chất lượng với GENERATOR_BUG |
| Phép kiểm cũ vẫn được dùng sau khi thêm teleport | Đồ thị không phản ánh cách di chuyển mới | Mở rộng mô hình cạnh/trạng thái và hồi quy lối tránh |

## 13. Bài thực hành

Mỗi bài dưới đây là một tình huống độc lập. Các dữ kiện không cộng dồn giữa các bài. Tự viết đầu ra dự kiến trước khi chạy mã.

### Bài 1 — Tính tay hợp đồng của đường chính

Cho lưới w = 15, h = 11, S = (1, 1), E = (13, 9), C ở cột giữa.

1. Với C = (7, 3), tính số cạnh trước C, sau C, tổng cạnh và số ô của đường chính.
2. Có hàng C nào đáp ứng đồng thời minBefore = 9 và minAfter = 12 không? Chỉ xét cy từ 2 đến 8.
3. Với minBefore = 12, minAfter = 7 và maxAttempts = 0, fallback chọn hàng nào? Có bao nhiêu nhánh, bao nhiêu ô sàn?

**Đầu ra cần nộp:** các số tính được, khoảng cy hợp lệ hoặc lý do khoảng rỗng; phân biệt rõ ô và cạnh.

### Bài 2 — Đường ngắn nhất đi qua C nhưng C không bắt buộc

Xét đồ thị hai chiều có các cạnh:

- S–A, A–C, C–B, B–E.
- Thêm A–U, U–V, V–B.

Không có cạnh nào khác.

1. Đường ngắn nhất S → E qua C có bao nhiêu cạnh?
2. Khi bỏ C, còn đường nào tới E? Viết đường ấy và số cạnh.
3. Vì sao một lần tìm đường ngắn nhất bình thường có thể không phát hiện lỗi?
4. Nếu bỏ cạnh V–B, hai ô U, V có thể trở thành ngách tùy chọn hợp lệ không, giả sử chúng không mang vật bắt buộc?

**Đầu ra cần nộp:** hai đường, độ dài, kết luận bắt buộc/không bắt buộc và một phép kiểm phù hợp.

### Bài 3 — Ngân sách thử không phải số nhánh bảo đảm

Một bộ sinh có branchAttempts = 18, branchMaxLen = 4.

1. Tính giới hạn trên số ứng viên được xét theo công thức của bài.
2. Nếu mỗi ứng viên hợp lệ còn xem nhiều nhất bốn lân cận, tính giới hạn thô cho riêng số lần đọc lân cận trong nhóm phép xét ấy.
3. Kết quả chỉ có 8 nhánh đã mở được sàn có vi phạm ngân sách không?
4. Khi maxAttempts = 0 và fallback không có nhánh, có thể trả kết quả “đạt đủ 18 nhánh” không?

**Đầu ra cần nộp:** các giới hạn, hai kết luận và giải thích vì sao những số này không phải mili giây hay độ đa dạng.

### Bài 4 — Một ô thêm vào tạo bao nhiêu cạnh?

Một đồ thị sàn đang nối liền, có 31 ô và 30 cạnh. Ô ứng viên chưa được mở, nằm ở nội thất cùng phía dải phân cách.

1. Nếu ô mới tiếp xúc đúng một ô sàn cũ, tính số đỉnh/cạnh sau khi mở.
2. Nếu nó tiếp xúc hai ô sàn cũ, tính số đỉnh/cạnh và cho biết vì sao không còn là cây.
3. Trường hợp thứ hai có luôn bỏ qua checkpoint không?
4. Nếu ứng viên nằm ở cột phân cách nhưng không phải C, có nên nhận nó chỉ vì số tiếp xúc đang bằng một không?

**Đầu ra cần nộp:** bảng hai trường hợp, hai kết luận riêng về cây và checkpoint.

### Bài 5 — Tái hiện một lỗi sau khi đổi thuật toán

Bạn nhận phiếu lỗi chỉ ghi “seed 17, đường bị khác”. Hai bản chương trình có cùng công thức PRNG nhưng bản mới đổi thứ tự `DIRS`. Cấu hình branchAttempts của người báo lỗi cũng không được ghi lại.

1. Vì sao seed 17 chưa đủ?
2. Liệt kê các thông tin tối thiểu cần thêm để tái hiện chính xác.
3. Với chính bản mã trong bài, so sánh đường chính khi branchAttempts = 0 và 18, mọi tham số khác giữ mặc định.
4. Điền số ô sàn tương ứng cho seed 17 trong hai cấu hình đó. Có được suy rộng rằng mọi seed đều chênh đúng 10 ô không?

**Đầu ra cần nộp:** mẫu phiếu lỗi ngắn, các kết luận về đường chính, hai số sàn và giới hạn suy luận.

### Bài 6 — Không để hiệu ứng checkpoint quyết định trạng thái chơi

Dùng snapshot hợp lệ của chương trình. Trạng thái lượt chơi ban đầu là:

`{ cell: start, visitedC: false, finished: false }`

Quy tắc cần triển khai cho một bước đi logic:

- Chỉ nhận một ô sàn kề bốn hướng với vị trí hiện tại.
- Khi nhận bước vào C, cập nhật visitedC trong cùng bước.
- Chỉ kết thúc nếu vị trí mới là E và visitedC đã đúng.
- Không nhận thêm bước sau khi kết thúc.
- Một hiệu ứng hiển thị đến muộn không thay đổi visitedC.
- Việc khôi phục một checkpoint phải cung cấp visitedC theo hợp đồng riêng; không suy ra một lần lưu thành công chỉ từ vị trí.

1. Viết giả mã xử lý một bước.
2. Chạy toàn bộ `main.slice(1)` của seed 17: trạng thái cuối cần là gì?
3. Nếu cảnh cho người chơi dịch chuyển thẳng S → E nhưng hàm logic không có quy tắc teleport, hàm có nên nhận bước đó không?
4. Nếu game yêu cầu bấm xác nhận tại C thay vì tự kích hoạt khi bước vào, cần đổi điều kiện nào? Vì sao topology chưa đủ?

**Đầu ra cần nộp:** giả mã, trạng thái cuối, ca bị từ chối và hợp đồng kích hoạt sửa đổi.

<details>
<summary>Đáp án và giải thích để tự đối chiếu</summary>

### Đáp án bài 1

1. mid = 7. before = 7 + 3 − 2 = 8. after = 15 − 7 + 11 − 3 − 4 = 12. Tổng 20 cạnh, 21 ô.
2. before = cy + 5 nên cy ≥ 4. after = 15 − cy nên cy ≤ 3. Không có cy thỏa cả hai. Đây là hợp đồng không khả thi, không phải lý do thử seed mãi.
3. before ≥ 12 đòi cy ≥ 7; after ≥ 7 đòi cy ≤ 8. Hai hàng khả thi là 7 và 8. Fallback chọn hàng đầu là 7, cho 12 cạnh trước và 8 cạnh sau. Không nhánh, 21 ô sàn. maxAttempts = 0 không tự giảm minBefore.

### Đáp án bài 2

1. S → A → C → B → E có 4 cạnh.
2. Bỏ C vẫn có S → A → U → V → B → E, dài 5 cạnh.
3. BFS thông thường chọn đường 4 cạnh qua C. Điều đó không cấm đường khác dài hơn tránh C.
4. Bỏ V–B khiến U, V chỉ nối về A, trở thành ngách đi vào rồi quay ra trong mô hình hai chiều. Nếu chúng là tùy chọn và không có cơ chế một chiều hay trạng thái tiêu hao, cấu trúc này không tạo lối tránh.

Phép kiểm trực tiếp là xác nhận E tới được ở đồ thị đầy đủ và không tới được khi C bị loại bỏ.

### Đáp án bài 3

1. 4 × 18 × 4 = 288 lần xét ứng viên.
2. Giới hạn thô cho riêng nhóm đọc lân cận được hỏi là 4 × 288 = 1.152. Không gồm những lượt quét/BFS khác.
3. Không vi phạm. 18 là số lượt thử tối đa, không phải số nhánh tối thiểu. Một lượt có thể không mở được ô nào.
4. Không. Fallback đạt hợp đồng tuyến và các ngưỡng của bài, nhưng không tạo 18 nhánh. Báo đúng nguồn fallback và số nhánh thực.

Các số đếm là giới hạn công việc của mô hình; muốn biết thời gian thực phải đo trên nền tảng mục tiêu.

### Đáp án bài 4

| Tiếp xúc của ô mới | Đỉnh sau mở | Cạnh sau mở | Cây? |
|---|---:|---:|---|
| Một sàn cũ | 32 | 31 | Vẫn là cây nếu đồ thị trước đúng và ô mới thật sự là ô mới |
| Hai sàn cũ | 32 | 32 | Đồ thị nối liền có vòng, không còn là cây |

Tạo vòng cùng một phía không nhất thiết bỏ qua C, nên cần phân biệt hai lỗi. Tuy nhiên chương trình đã chọn chính sách không vòng thì vẫn phải từ chối trường hợp hai tiếp xúc.

Ứng viên ở cột giữa khác C bị từ chối kể cả chỉ có một tiếp xúc. Nó phá bất biến xây dựng. Không nên đợi một lần đào tiếp theo biến nó thành lối tránh mới báo lỗi.

### Đáp án bài 5

Seed chỉ khởi tạo chuỗi số; thứ tự ánh xạ các số ấy sang lựa chọn có thể đổi. Cần version, config đầy đủ, quy tắc số học/PRNG và dữ liệu bố cục hoặc định danh bản dựng tương ứng. Một phiếu tốt còn có bước tái hiện, kết quả thực và tên bất biến kỳ vọng.

Với chính greenhouse-route-v1 trong bài:

- branchAttempts = 0 và 18 cho cùng main với seed 17.
- Cả hai có 20 cạnh chính.
- Không nhánh: 21 ô sàn.
- 18 lượt thử nhánh: 31 ô sàn trong kết quả mẫu.
- Không suy rộng mọi seed chênh 10 ô. Điều kiện tiếp xúc và không gian có thể cho số ô nhánh khác.

Nếu sửa thứ tự DIRS, cần coi đó là thay đổi có thể ảnh hưởng tái hiện và quản lý phiên bản tương ứng.

### Đáp án bài 6

Giả mã minh họa, không phải bộ nhận lệnh mạng hay motor engine hoàn chỉnh:

```text
step(state, next, level):
    nếu state.finished: từ chối "ALREADY_FINISHED"
    nếu next không phải id nguyên hợp lệ: từ chối "BAD_CELL"
    nếu next không là sàn hoặc không kề state.cell: từ chối "BAD_MOVE"
    seen = state.visitedC hoặc next == level.checkpoint
    trả trạng thái mới:
        cell = next
        visitedC = seen
        finished = next == level.exit và seen
```

Với seed 17, vị trí E có id = 9 × 15 + 13 = 148. Đi theo toàn bộ main cho `{ cell: 148, visitedC: true, finished: true }`.

Bước thẳng S → E không kề nhau nên bị từ chối. Nếu cảnh đã teleport nhưng logic không biết, đó là bất đồng adapter cần sửa, không phải lý do bỏ kiểm tra.

Khi C cần tương tác, thay “bước vào C bật visitedC” bằng trạng thái checkpointActivated chỉ được bật sau lệnh tương tác hợp lệ. E xét trạng thái ấy. Người chơi đi qua C mà không bấm phải còn cách hiểu yêu cầu và quay lại; việc bảo đảm tuyến đi qua C chỉ giải quyết một phần bài toán.

</details>

## 14. Câu hỏi tự kiểm tra

1. Có đường S → C → E khác gì C nằm trên mọi đường S → E?
2. Vì sao dải giữa chỉ mở C bảo vệ được checkpoint trong mô hình bài này?
3. Tại sao phải kiểm tra mảng sàn cuối cùng, không chỉ danh sách main?
4. Điều kiện một tiếp xúc bảo vệ điều gì, và loại bỏ loại thiết kế nào?
5. Tổng chiều dài đường chính có thay theo cy hoặc seed trong bộ sinh này không?
6. Fallback được phép bớt phong phú đến mức nào, và không được thay điều gì?
7. Một snapshot audit đạt có chứng minh checkpoint đã được lưu trong engine không?
8. Khi bổ sung đường chéo hoặc teleport, phép kiểm bắt buộc phải thay như thế nào?

<details>
<summary>Gợi ý trả lời câu tự kiểm tra</summary>

1. Câu đầu là tồn tại ít nhất một đường mong muốn; câu sau là không tồn tại bất kỳ lối tránh C nào tới E. Chứng cứ tồn tại không chứng minh tính bắt buộc.
2. S và E nằm ở hai phía. Bước bốn hướng không thể đổi phía mà không chạm cột giữa, và C là sàn duy nhất ở cột đó. Lập luận mất hiệu lực nếu mô hình cho đi xuyên tường hay vượt vùng.
3. Hàm khác có thể mở thêm ô tạo cạnh thật mà main không khai. Validator phải xét chính dữ liệu sẽ được dựng, không chỉ ý định.
4. Nó giữ phần sàn được mở như cây có các ngách quay về, ngăn vòng và shortcut ở họ thiết kế này. Nó không hỗ trợ vòng khám phá; muốn vòng cần chính sách và kiểm tra khác.
5. Không. Tổng là width + height − 6. cy chỉ chia lại độ dài trước/sau C, còn seed chọn hình dạng và các nhánh trong miền đã định.
6. Fallback có thể không có nhánh vì nhánh không có ngưỡng tối thiểu ở đây. Nó vẫn phải giữ cùng cấu hình, tuyến, checkpoint bắt buộc và các ngưỡng độ dài; nếu bất khả thi thì từ chối.
7. Không. Audit kiểm đồ thị tĩnh. Kích hoạt, lưu bền vững và khôi phục checkpoint là các giao dịch runtime riêng; collider/trigger thực cũng cần kiểm tra.
8. Đồ thị tìm kiếm phải có mọi cạnh mới hoặc trạng thái di chuyển liên quan. Sau đó lặp lại phép kiểm lối tránh trên mô hình ấy, không giữ kết luận từ đồ thị bốn hướng cũ.

</details>

## 15. Checklist nghiệm thu

- [ ] Mô hình di chuyển và đơn vị độ dài được ghi rõ.
- [ ] S, C, E là ba mốc khác nhau, đều ở sàn nội thất.
- [ ] main là chuỗi kề nhau, không lặp, đi từ S qua C đến E.
- [ ] Ngưỡng trước/sau C dùng số cạnh, không dùng nhầm số ô.
- [ ] Tất cả sàn nối với S và E thực sự tới được.
- [ ] Bỏ C làm E không tới được trong đúng mô hình di chuyển.
- [ ] Nhánh tuân thủ miền, tiếp xúc và ngân sách đã chọn.
- [ ] Các lỗi cấu trúc không bị che bởi retry ngẫu nhiên.
- [ ] Fallback được kích hoạt bằng test và qua cùng audit.
- [ ] Seed, version, config và snapshot cần thiết để tái hiện được giữ lại.
- [ ] Adapter không dùng báo cáo cũ cho dữ liệu/collider đã thay đổi.
- [ ] Kết quả số học, kiểm tra engine và quan sát người chơi được báo riêng.

Một màn có tuyến hợp lệ là nền để thiết kế tiếp, không phải điểm kết thúc của thiết kế màn. Hãy giữ phần bắt buộc có thể chứng minh, phần tùy chọn có giới hạn, và phần cần quan sát người chơi được kiểm tra bằng đúng loại bằng chứng.

## 16. Tài liệu tham khảo

Những nguồn sau được đối chiếu khi soạn bài. Chúng hỗ trợ thuật ngữ hoặc API cụ thể, không chứng nhận thiết kế nhà kính, PRNG học tập, số liệu seed 17 hay trải nghiệm của người chơi trong ví dụ.

1. [Boost Graph Library 1.89 — Breadth-First Search](https://www.boost.org/doc/libs/1_89_0/libs/graph/doc/breadth_first_search.html): duyệt theo số cạnh và giới hạn của câu hỏi tìm đường ngắn nhất; mã JavaScript trong bài là bản tự xây dựng.
2. [Boost Graph Library 1.89 — Dominator Tree](https://www.boost.org/doc/libs/1_89_0/libs/graph/doc/lengauer_tarjan_dominator.htm): định nghĩa điểm thống trị theo mọi đường từ điểm vào; bài chỉ dùng một phép kiểm loại bỏ C, không cài thuật toán Lengauer–Tarjan.
3. [ECMAScript — Math.imul](https://tc39.es/ecma262/multipage/numbers-and-dates.html#sec-math.imul): ngữ nghĩa phép nhân 32-bit; không phải đánh giá chất lượng thống kê của bộ RNG mẫu.
4. [Godot 4.5 — RandomNumberGenerator](https://docs.godotengine.org/en/4.5/classes/class_randomnumbergenerator.html): seed/state và giới hạn phụ thuộc cài đặt khi quản lý tái hiện.
5. [Godot 4.5 — AStarGrid2D](https://docs.godotengine.org/en/4.5/classes/class_astargrid2d.html): đối chiếu miền lưới, ô solid, đường chéo khi xây adapter tìm đường.
6. [Godot 4.5 — TileMapLayer](https://docs.godotengine.org/en/4.5/classes/class_tilemaplayer.html): lớp tile và thời điểm cập nhật khi chuyển từ dữ liệu logic sang cảnh.
7. [Node.js — Assert](https://nodejs.org/api/assert.html): assertion ở chế độ strict dùng trong chương trình. Các assertion không thay việc kiểm thử engine hoặc playtest.
