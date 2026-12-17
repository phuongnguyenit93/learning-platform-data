# Giải thích bảng kê cho người bệnh theo số phát sinh, số đã nộp và số còn phải trả

> **Trọng tâm bài học:** Giải thích được từng nhóm số trên bảng kê bằng lời dễ hiểu, gắn với đúng lượt, phiên bản và mốc chốt. **Nguyên tắc cốt lõi:** Chi phí, phân bổ và dòng tiền phải đối chiếu riêng; chỉ kết luận số còn phải nộp của người bệnh từ phần đã xác nhận của chính họ, không từ tổng chưa thu của cơ sở.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt số phát sinh trước điều chỉnh, chi phí sau điều chỉnh, tiền thực nhận và số còn phải thu theo từng bên.
- Đối chiếu bảng kê với chứng từ thu, hoàn và phân bổ trách nhiệm mà không cộng trùng.
- Giải thích bằng ngôn ngữ thông thường khoản đã xác nhận và khoản còn đang kiểm tra.
- Xác định quyền xem, quyền nhận bảng kê và những chi tiết nội bộ không được đưa ra ngoài phạm vi được phép.
- Kiểm chứng bảng kê khi hoàn mới được duyệt, chứng từ đến sau mốc chốt hoặc cùng một sự kiện được gửi lại nhiều lần.

## 1. Phạm vi bài học

Một người bệnh có thể hỏi: “Tôi đã nộp tiền rồi, tại sao trên bảng kê vẫn còn số chưa thanh toán?”. Để trả lời đúng, nhân viên cần biết số đó thuộc lượt khám nào, đã tính những dịch vụ nào, khoản thu đã được ghi nhận hay chưa và phần chưa thu thuộc người bệnh hay bên khác. Chỉ đọc dòng tổng cộng dễ dẫn tới yêu cầu thu nhầm hoặc giải thích một khoản dự kiến như khoản đã chốt.

Bài này thuộc nghiệp vụ **viện phí trong vận hành cơ sở y tế**, tập trung vào cách BA mô tả dữ liệu, quy tắc đối chiếu và cách trình bày bảng kê dễ hiểu. Các kiến thức BA nền tảng được giả định đã có ở BUSINESS_ANALYSIS.

> Toàn bộ mã, dịch vụ và số tiền trong bài là **giả lập**. Các mức phân bổ chỉ là giả định đã được duyệt trong mô hình học tập, không xác lập quyền lợi bảo hiểm, nghĩa vụ pháp lý hay mức thanh toán theo một hợp đồng thực tế. Bài không hướng dẫn thanh toán thật, không tư vấn tài chính, pháp lý, bảo hiểm, chẩn đoán hoặc điều trị.

## 2. Bảng kê đang trả lời câu hỏi nào?

### 2.1. Bốn câu hỏi cần tách riêng

| Câu hỏi của người đọc | Dữ liệu cần dùng | Điều không được suy ra chỉ từ dữ liệu đó |
|---|---|---|
| Tôi đã phát sinh những khoản nào? | Các dòng dịch vụ được ghi nhận cho đúng lượt khám, cùng số lượng, đơn giá giả lập và điều chỉnh | Mọi dịch vụ trong lịch hẹn đều đã được thực hiện hoặc phải thu |
| Tôi đã nộp bao nhiêu? | Chứng từ thu đã có hiệu lực, được phân bổ đúng lượt; tiền hoàn đã hoàn tất được thể hiện riêng | Đề nghị thu, ảnh chụp chuyển tiền hoặc giao dịch chờ là tiền đã thực nhận |
| Tôi còn phải trả bao nhiêu? | Phần chi phí phân bổ cho người bệnh trừ khoản thực nhận ròng của chính người bệnh | Tổng tiền cơ sở chưa thu được đều do người bệnh trả |
| Vì sao bảng kê lần này khác lần trước? | Phiên bản bảng kê, mốc chốt và chuỗi điều chỉnh có liên kết chứng từ | Có thể xóa dòng cũ hoặc giải thích bằng một lý do không có bằng chứng |

“Đã nộp” nên là số thu gộp nhìn thấy trên các chứng từ người bệnh đã nộp. Nếu có hoàn tiền, trình bày thêm “đã hoàn” và “còn ghi nhận sau hoàn”, thay vì âm thầm thay số đã nộp bằng một số nhỏ hơn.

### 2.2. Bảng kê không thay thế mọi chứng từ khác

Trong mô hình của bài:

- **Bảng kê** giải thích các khoản phát sinh và tình trạng đối chiếu tại một mốc chốt.
- **Chứng từ thu** ghi nhận một khoản tiền đã nhận, với mã và trạng thái riêng.
- **Chứng từ hoàn** ghi nhận khoản đã trả lại khi nghiệp vụ hoàn hoàn tất.
- **Hóa đơn**, nếu có trong quy trình mô phỏng, là đối tượng chứng từ riêng; không mặc định một lần xuất bảng kê là một lần phát hành hóa đơn.
- **Thông tin phân bổ cho bên thứ ba** giải thích bên nào đang được ghi nhận chịu phần chi phí nào trong quy trình. Nó không tự chứng minh tiền đã về hoặc quyền lợi ngoài đời đã được xác lập.

Cách đặt tên và điều kiện có hiệu lực của từng chứng từ phải do quy trình được phê duyệt xác định. Giao diện cần dùng nhãn đúng, không dùng chung một trạng thái “đã thanh toán” cho cả việc đã phân bổ chi phí và đã nhận tiền.

## 3. Gắn số tiền với đúng đối tượng nghiệp vụ

| Đối tượng giả lập | Vai trò trong giải thích viện phí | Ranh giới cần giữ |
|---|---|---|
| Hồ sơ người bệnh `NB-GD-012` | Nhận diện hồ sơ đang đối chiếu | Không tự cộng mọi khoản của các hồ sơ có tên giống nhau |
| Lịch hẹn `LH-GD-012-A` | Dự kiến đến cơ sở vào một khung giờ | Lịch hẹn tự nó không chứng minh có chi phí đã ghi nhận |
| Lượt khám `LK-GD-012` | Phạm vi của bảng kê trong ví dụ | Một người có thể có nhiều lượt, không lấy tiền của lượt khác để trừ ngầm |
| Chỉ định `CD-GD-012-A` đến `CD-GD-012-E` | Liên kết từng yêu cầu dịch vụ với dòng viện phí | Chỉ định hủy phải đi qua quy trình điều chỉnh, không chỉ đổi chữ trên bảng kê |
| Kết quả `KQ-GD-012-B`, phiên bản 1 và 2 | Lưu vết kết quả vận hành đã được thay thế | Sửa phiên bản kết quả không tự sinh một lần thu phí mới |
| Bảng kê `BK-GD-012`, phiên bản 2 | Bản chụp tài chính để giải thích tại mốc chốt `T` | Không trộn tổng tiền của phiên bản 1 với chứng từ được cập nhật sau `T` |

Các mã chi tiết trên giúp truy vết trong học tập. Bản giải thích cho người bệnh chỉ cần hiển thị những mã thực sự cần đối chiếu; khóa kỹ thuật, mã tài khoản nội bộ hoặc dữ liệu của bên khác không nên xuất hiện chỉ vì hệ thống có lưu.

Một bảng kê có thể gộp nhiều lượt nếu quy trình cho phép, nhưng phải liệt kê rõ phạm vi, tránh dùng một nhãn “tổng viện phí” không biết bao gồm lượt nào. Bài này chỉ dùng **một lượt khám, một đơn vị tiền tệ và một mốc chốt**.

## 4. Từ điển các số tiền trên bảng kê

### 4.1. Số phát sinh và số sau điều chỉnh

Để tránh tranh luận vì cùng một từ mang hai nghĩa, BA nên định nghĩa:

```text
Phát sinh trước điều chỉnh = tổng các dòng tính phí đã được ghi nhận
Chi phí sau điều chỉnh = phát sinh trước điều chỉnh + điều chỉnh có dấu
```

Điều chỉnh tăng mang dấu dương; điều chỉnh giảm mang dấu âm. Một dịch vụ bị hủy sau khi đã tính phí vẫn cần dòng điều chỉnh liên kết về dòng gốc. Không giữ cả dòng gốc và một dòng thay thế dương mà quên phần giảm, cũng không xóa dấu vết để tổng trông đúng.

Ví dụ: đã ghi nhận 800.000 đồng cho một dịch vụ, sau đó hủy và được duyệt giảm toàn bộ. Bảng kê có thể biểu diễn `800.000 + (-800.000) = 0`. Điều này giải thích phần chi phí; tiền đã thu trước đó phải được đối chiếu ở nhóm chứng từ thu/hoàn, không tự biến mất theo dòng hủy.

### 4.2. Tiền thu, hoàn và thực nhận ròng

Với từng bên trả tiền:

```text
Thực nhận ròng = tiền thu đã có hiệu lực - tiền hoàn đã hoàn tất
```

Chỉ cộng những khoản đã được phân bổ đúng phạm vi bảng kê. Một khoản tạm ứng chưa xác định thuộc lượt nào cần hiển thị là “đang chờ phân bổ”, không vừa trừ ở lượt này vừa trừ ở lượt khác. Một chứng từ đã bị đảo phải được tính cùng bút toán đảo tương ứng, không được xem là tiền thu còn hiệu lực.

“Hoàn đã được duyệt” và “hoàn đã hoàn tất” là hai trạng thái khác nhau. Nếu chưa có bằng chứng nghiệp vụ hoàn tất, chưa giảm số tiền thực nhận ròng chỉ để làm cho số dư bằng không.

### 4.3. Còn phải thu và nộp thừa theo từng bên

Với bên `j`, giả sử phần chi phí đã phân bổ được xác nhận trong quy trình mô phỏng:

```text
Chênh lệch của bên j = chi phí phân bổ cho j - thực nhận ròng từ j
Còn phải thu từ j = max(chênh lệch của j, 0)
Nộp thừa của j = max(-chênh lệch của j, 0)
```

Nếu người bệnh đã nộp thừa, trình bày riêng số nộp thừa và trạng thái xử lý. Không dùng số âm không có chú giải dưới nhãn “còn phải trả”. Khoản nộp thừa cũng không tự đồng nghĩa đã được hoàn hoặc được phép bù trừ.

Một bên thứ ba còn thiếu 300.000 đồng không làm người bệnh phải trả thêm 300.000 đồng khi phần người bệnh đã được xác định và đã nộp đủ. Nếu trách nhiệm của một khoản chưa được xác định, cần ghi rõ phần chưa chốt; không tự chuyển khoản đó sang người bệnh.

### 4.4. Ba trục trạng thái không được nhập làm một

| Trục trạng thái | Ví dụ nhãn rõ nghĩa | Câu hỏi nó trả lời |
|---|---|---|
| Chi phí | Đã ghi nhận, đã điều chỉnh giảm, đang chờ kiểm tra | Dòng nào đang nằm trong tổng chi phí? |
| Phân bổ | Đã xác nhận trong quy trình, đang chờ xác nhận | Bên nào đang được ghi nhận chịu khoản nào? |
| Tiền | Đã thu có hiệu lực, đang chờ đối chiếu, hoàn đã hoàn tất | Tiền nào đã thực sự được ghi nhận? |

Một dòng “đã ghi nhận chi phí” có thể vẫn “chờ xác nhận phân bổ”. Một dòng có phân bổ rõ có thể chưa thu tiền. Người giải thích phải nêu đúng trục đang nói tới.

## 5. Sản phẩm mẫu: bảng kê mô phỏng phiên bản 2

### 5.1. Dữ kiện và giả định

Cơ sở giả lập lập `BK-GD-012`, phiên bản 2, cho `NB-GD-012` và duy nhất `LK-GD-012` tại mốc chốt `T`. Người đọc bảng kê đã được xác minh có quyền nhận thông tin của lượt này. Mọi chứng từ dưới đây có hiệu lực trước `T`, trừ khoản đang kiểm tra được tách riêng.

Đơn vị là **đồng (VND)**, hiển thị số nguyên. Dấu chấm phân tách hàng nghìn. Tất cả dòng có số lượng 1; đơn giá và mức phân bổ là quy ước học tập, không phải bảng giá hoặc mức hưởng thực tế. Không có thuế, giảm giá hay phí khác ngoài các dòng được nêu.

| Dòng giả lập | Liên kết chỉ định | Phát sinh trước điều chỉnh | Điều chỉnh | Chi phí sau điều chỉnh | Phần người bệnh | Phần bên thứ ba |
|---|---|---:|---:|---:|---:|---:|
| Dịch vụ A | `CD-GD-012-A` | 400.000 | 0 | 400.000 | 100.000 | 300.000 |
| Dịch vụ B | `CD-GD-012-B` | 600.000 | 0 | 600.000 | 200.000 | 400.000 |
| Dịch vụ C, đã hủy theo quy trình | `CD-GD-012-C` | 800.000 | -800.000 | 0 | 0 | 0 |
| Dịch vụ D | `CD-GD-012-D` | 300.000 | 0 | 300.000 | 300.000 | 0 |
| Dịch vụ E | `CD-GD-012-E` | 500.000 | 0 | 500.000 | 300.000 | 200.000 |
| **Tổng** | | **2.600.000** | **-800.000** | **1.800.000** | **900.000** | **900.000** |

Phần người bệnh và bên thứ ba trong bảng là phân bổ **sau điều chỉnh**, đã được ghi nhận theo quy trình mô phỏng tại `T`. Không phân bổ thêm 800.000 đồng đã hủy vào bất kỳ bên nào.

### 5.2. Chứng từ tiền của cùng phạm vi

| Chứng từ giả lập | Bên liên quan | Sự kiện | Số tiền | Trạng thái tại `T` |
|---|---|---|---:|---|
| `TH-GD-012-01` | Người bệnh | Thu | 600.000 | Có hiệu lực, phân bổ cho `LK-GD-012` |
| `TH-GD-012-02` | Người bệnh | Thu | 500.000 | Có hiệu lực, phân bổ cho `LK-GD-012` |
| `HO-GD-012-01` | Người bệnh | Hoàn | 200.000 | Đã hoàn tất, liên kết điều chỉnh dịch vụ C |
| `TH-GD-012-03` | Bên thứ ba | Thu | 600.000 | Có hiệu lực, phân bổ cho `LK-GD-012` |

Hai chứng từ thu từ người bệnh cộng thành 1.100.000 đồng. Sau khi hoàn 200.000 đồng, còn ghi nhận ròng 900.000 đồng. Việc giảm chi phí dịch vụ C là 800.000 đồng và hoàn tiền người bệnh là 200.000 đồng **không mâu thuẫn**: giảm phí tác động tổng chi phí, còn hoàn tiền phụ thuộc tổng phân bổ và tổng tiền đã nhận của người bệnh sau đối chiếu. Không dùng số giảm phí làm số hoàn tự động.

### 5.3. Đối chiếu từng bên trước khi nói tổng

| Bên | Chi phí phân bổ | Thu có hiệu lực | Hoàn đã hoàn tất | Thực nhận ròng | Còn phải thu | Nộp thừa |
|---|---:|---:|---:|---:|---:|---:|
| Người bệnh | 900.000 | 1.100.000 | 200.000 | 900.000 | 0 | 0 |
| Bên thứ ba | 900.000 | 600.000 | 0 | 600.000 | 300.000 | 0 |
| **Tổng** | **1.800.000** | **1.700.000** | **200.000** | **1.500.000** | **300.000** | **0** |

Đối chiếu phép tính:

```text
Chi phí sau điều chỉnh:
2.600.000 - 800.000 = 1.800.000

Phân bổ:
900.000 của người bệnh + 900.000 của bên thứ ba = 1.800.000

Người bệnh:
1.100.000 đã nộp - 200.000 đã hoàn = 900.000 còn ghi nhận
900.000 được phân bổ - 900.000 còn ghi nhận = 0 còn phải thu

Bên thứ ba:
900.000 được phân bổ - 600.000 đã nhận = 300.000 chưa thu

Toàn bảng:
1.500.000 thực nhận ròng + 300.000 chưa thu = 1.800.000
```

Kết luận đúng: **tại mốc chốt T, người bệnh không còn khoản phải trả trong phạm vi bảng kê; cơ sở còn 300.000 đồng chưa thu từ bên thứ ba theo phân bổ giả lập.** Không rút ngắn thành “còn phải trả 300.000 đồng”.

### 5.4. Khoản chưa đủ căn cứ không được lẫn vào tổng đã chốt

Hệ thống còn ghi nhận yêu cầu dịch vụ F dự kiến 250.000 đồng nhưng chưa đủ căn cứ xác nhận phát sinh và phân bổ tại `T`. Khoản này được đặt trong một vùng riêng:

| Khoản đang kiểm tra | Số dự kiến | Vấn đề còn mở | Ảnh hưởng đến bảng kê phiên bản 2 |
|---|---:|---|---|
| Dịch vụ F giả lập | 250.000 | Chưa xác nhận phát sinh tính phí và bên chịu | Chưa tính vào 1.800.000; chưa dùng làm yêu cầu thu |

Không ghi “tổng 2.050.000” rồi vẫn nói đó là số đã chốt. Cũng không ghi phần người bệnh của F bằng 0 như thể đã xác nhận được bên khác chi trả. Trạng thái đúng là **chưa xác định**.

Nếu sau đó F đủ điều kiện được ghi nhận, quy trình tạo phiên bản bảng kê mới, thể hiện phần chênh lệch, căn cứ và phân bổ tương ứng. Không sửa lặng lẽ bản đã giải thích trước đó. Khi còn khoản chờ kiểm tra, câu kết luận phải giữ giới hạn “trong phạm vi các khoản đã chốt của phiên bản 2 tại T”, thay vì hứa sẽ không có thêm phát sinh.

### 5.5. Điểm phân tích thiết kế

| Lựa chọn thiết kế | Vì sao cần trong tình huống này | Dấu hiệu kiểm chứng được |
|---|---|---|
| Lưu phạm vi lượt, phiên bản và mốc chốt cùng bản giải thích | Tránh đem tiền của lượt khác hoặc chứng từ đến muộn so với bản cũ rồi kết luận sai | Có thể mở lại đúng `BK-GD-012` phiên bản 2 tại `T` và tái lập các số ở mục 5.3 |
| Tách dòng phí, phân bổ và chứng từ thu/hoàn | Giảm phí C 800.000 không đồng nghĩa hoàn người bệnh 800.000 | Giữ được cả giảm phí 800.000, hoàn 200.000 và số còn phải thu của người bệnh bằng 0 |
| Tính chênh lệch theo từng bên trước khi tổng hợp | Tổng chưa thu 300.000 không thể hiện ai đang thiếu | Bảng và lời giải thích đều ghi 300.000 là phần bên thứ ba, không phải yêu cầu người bệnh nộp |
| Tách khoản F và tách bản nội bộ khỏi bản người nhận | Khoản chưa rõ không thành nghĩa vụ đã chốt; dữ liệu đối soát không bị lộ theo bảng kê | F có nhãn chưa xác định; bản xuất không chứa tài khoản, hợp đồng hay dữ liệu người khác |

### 5.6. Luồng đầu-cuối và tiêu chí nghiệm thu

Luồng của ca chính bắt đầu từ yêu cầu giải thích, xác minh quyền, chọn `NB-GD-012`/`LK-GD-012` và đóng phạm vi tại `T`. Nhân viên đối chiếu A–E, điều chỉnh C và bốn chứng từ tiền; tách F chưa xác nhận; sau đó tạo bảng từng bên ở mục 5.3 và bản giải thích hoàn chỉnh ở mục 6. Chỉ sau bước rà soát người nhận và nội dung được phép mới cung cấp bản mô phỏng, lưu tham chiếu phiên bản đã giải thích cùng vấn đề F còn mở. Bài học chỉ mô tả luồng này, không thực hiện gửi hay thu/hoàn tiền.

| Mã | Given — Dữ kiện | When — Thao tác mô phỏng | Then — Kết quả nghiệm thu |
|---|---|---|---|
| AC-01 | Có quyền hợp lệ, A–E và các chứng từ tại `T` như ca chính | Lập bản giải thích phiên bản 2 | Chi phí 1.800.000; người bệnh đã nộp 1.100.000, đã hoàn 200.000, còn ghi nhận 900.000 và còn phải nộp 0; bên thứ ba còn chưa thu 300.000 |
| AC-02 | F dự kiến 250.000, chưa xác nhận phát sinh và bên chịu | Tính tổng đã chốt | Không cộng F vào 1.800.000; hiển thị F riêng và không đặt phần người bệnh của F bằng 0 như một phân bổ đã xác nhận |
| AC-03 | Biến thể độc lập: hoàn 200.000 mới được duyệt | Xác định số dư tại cùng mốc | Thực nhận ròng người bệnh 1.100.000; nộp thừa 200.000 đang chờ xử lý; không ghi đã hoàn và không bù sang 300.000 của bên thứ ba |
| AC-04 | Người yêu cầu chưa chứng minh được quyền nhận chi tiết | Yêu cầu xem hoặc xuất bảng kê | Không lộ dòng dịch vụ, số tiền chi tiết hoặc bản sao; chuyển bước xác minh mà không đọc dữ liệu nhạy cảm để dò danh tính |
| AC-05 | Một chứng từ có hiệu lực sau `T` được xác nhận ở mốc mới | Cập nhật phần giải thích theo quy trình | Tạo bản mới tham chiếu bản trước, thể hiện chênh lệch và mốc mới; không âm thầm sửa bản đã cung cấp |
| AC-06 | Cùng mã chứng từ có hiệu lực được đọc lại hai lần, không phải hai chứng từ khác nhau | Tổng hợp tiền trong cùng lượt | Chứng từ chỉ đóng góp một lần; tổng vẫn tái lập được và không phát sinh khoản thu thứ hai |

## 6. Giải thích cho người bệnh bằng ba lớp thông tin

### 6.1. Lớp 1: câu trả lời trực tiếp

Với dữ liệu giả lập trên, có thể dùng lời giải thích:

> “Đây là bảng kê mô phỏng của lượt LK-GD-012, phiên bản 2 tại mốc T. Chi phí sau khi bỏ khoản dịch vụ C đã hủy là 1.800.000 đồng. Phần phân bổ cho người bệnh là 900.000 đồng. Anh/chị đã nộp 1.100.000 đồng và đã được hoàn 200.000 đồng, nên còn ghi nhận đủ 900.000 đồng. Theo các khoản đã chốt ở bản này, anh/chị không còn phải nộp thêm. Khoản 300.000 đồng chưa thu thuộc phần bên thứ ba trong tình huống, không phải số đang yêu cầu anh/chị nộp. Dịch vụ F vẫn đang kiểm tra và chưa tính vào tổng này.”

Đây là mẫu hội thoại học tập, không phải thông báo gửi tới người thật. Trong thực tế, chỉ người có thẩm quyền và đã xác minh phạm vi được phép mới giải thích số liệu tương ứng.

### 6.2. Lớp 2: cho thấy ba nhóm số

Một bản tóm tắt cho người bệnh nên đặt gần nhau:

```text
BẢNG KÊ MÔ PHỎNG BK-GD-012, PHIÊN BẢN 2, MỐC T
Phạm vi: lượt LK-GD-012

CHI PHÍ
Phát sinh trước điều chỉnh:       2.600.000 đồng
Điều chỉnh giảm dịch vụ C:          800.000 đồng
Chi phí sau điều chỉnh:           1.800.000 đồng

PHẦN NGƯỜI BỆNH
Chi phí phân bổ:                    900.000 đồng
Đã nộp:                          1.100.000 đồng
Đã hoàn tất hoàn:                   200.000 đồng
Còn ghi nhận sau hoàn:              900.000 đồng
Còn phải nộp tại mốc T:                   0 đồng

PHẦN BÊN THỨ BA TRONG MÔ HÌNH
Phân bổ:                           900.000 đồng
Đã nhận:                           600.000 đồng
Chưa thu từ bên thứ ba:             300.000 đồng

ĐANG KIỂM TRA, CHƯA TÍNH VÀO TỔNG ĐÃ CHỐT
Dịch vụ F: dự kiến 250.000 đồng; chưa xác định bên chịu.
```

Nhãn “điều chỉnh giảm” trong mẫu dùng số dương để người đọc dễ hiểu; dữ liệu tính toán vẫn dùng dấu âm. Thiết kế phải nhất quán, tránh vừa in dấu âm vừa dùng phép trừ khiến người đọc hiểu thành cộng lại.

### 6.3. Lớp 3: chứng từ và câu hỏi cần kiểm tra

Nếu người bệnh hỏi thêm, nhân viên có thể chỉ vào các chứng từ được phép xem để giải thích hai lần nộp, lần hoàn và dòng hủy. Không cần đưa toàn bộ nhật ký hệ thống, trao đổi với đối tác hoặc cấu hình giá nội bộ ra ngoài.

Những câu hỏi giúp kiểm tra mức độ dễ hiểu:

- “Anh/chị đang muốn đối chiếu hai lần nộp hay dòng dịch vụ đã hủy?”
- “Khoản chưa rõ nằm ở dòng nào trên bản đang xem?”
- “Anh/chị muốn kiểm tra số đã hoàn hay số còn ghi nhận sau hoàn?”

Không yêu cầu người bệnh tự hiểu thuật ngữ bút toán, mã lỗi hoặc tự đọc bảng đối soát kỹ thuật. Nếu số liệu họ cung cấp chưa khớp, ghi nhận vấn đề để kiểm tra theo quy trình, không kết luận họ chưa nộp chỉ vì màn hình chưa thấy tiền.

## 7. Quy trình xác minh và phát hành bản giải thích

```mermaid
flowchart TD
    A["Nhận yêu cầu giải thích bảng kê"] --> B{"Đã xác minh quyền xem và quyền nhận?"}
    B -->|Chưa| C["Dừng hiển thị chi tiết và thực hiện xác minh theo quy trình"]
    B -->|Rồi| D["Chọn đúng hồ sơ, lượt khám, phiên bản và mốc chốt"]
    D --> E["Đối chiếu dòng phí, điều chỉnh, phân bổ, thu và hoàn"]
    E --> F{"Có khoản chưa rõ hoặc lệch?"}
    F -->|Có| G["Tách phần đã xác nhận và phần đang kiểm tra"]
    F -->|Không| H["Lập tóm tắt phát sinh, đã nộp, đã hoàn, còn phải thu từng bên"]
    G --> H
    H --> I["Kiểm tra nội dung tối thiểu và nơi nhận được phép"]
    I --> J["Giải thích bằng lời dễ hiểu và ghi nhận phiên bản đã cung cấp"]
```

### 7.1. Kiểm tra quyền trước khi mở chi tiết

BA cần làm rõ cả quyền của nhân viên và quyền của người nhận:

1. Nhân viên có đúng vai trò, phạm vi cơ sở và nhiệm vụ đang xử lý không? Quyền truy cập viện phí không mặc định bao gồm quyền xem nội dung kết quả chuyên môn.
2. Người yêu cầu là người bệnh hay người đại diện? Nếu là đại diện, quyền đại diện có hiệu lực và bao gồm thông tin tài chính của lượt đang hỏi không?
3. Người đã nộp tiền có được phép nhận toàn bộ bảng kê hay chỉ chứng từ của khoản đã nộp? Không mặc định người thanh toán hộ có quyền xem mọi dịch vụ.
4. Nếu cung cấp bản sao, nơi nhận và phạm vi chia sẻ đã được xác minh chưa? Không gửi chỉ vì một địa chỉ xuất hiện trong ghi chú cũ.
5. Nếu có nhiều người tại quầy hoặc trong cuộc trao đổi, nội dung nào được phép nói trước họ?

Không xác minh được quyền thì dừng việc lộ chi tiết và chuyển sang bước xác minh phù hợp. Không đọc to tên dịch vụ hoặc số tiền nhạy cảm để “hỏi xem có đúng người không”. Quy tắc xác minh cụ thể phải lấy từ chính sách được phê duyệt của đơn vị, không tự đặt câu hỏi thu thập thêm thông tin không cần thiết.

### 7.2. Chọn đúng phiên bản và mốc đối chiếu

Mỗi lần giải thích cần gắn với mã bảng kê, phiên bản, phạm vi lượt và mốc chốt. Phiên bản đã cung cấp được lưu vết; bản mới tham chiếu bản trước và nêu lý do thay đổi ở mức người nhận được phép biết.

Nếu chứng từ thu đến sau mốc chốt, có thể có hai số đúng ở hai thời điểm khác nhau. Cần làm rõ mốc, cập nhật theo quy trình và đối chiếu lại trước khi đưa kết luận mới; không đọc số cũ như trạng thái hiện tại.

### 7.3. Đối chiếu và bảo vệ thông tin

Nhật ký nội bộ nên đủ để người có thẩm quyền truy lại ai xem, ai giải thích, phiên bản nào đã cung cấp, căn cứ điều chỉnh và vấn đề còn mở. Bản người bệnh nhận chỉ chứa phần cần thiết và được phép:

| Thông tin | Dùng để đối chiếu nội bộ | Bản giải thích bên ngoài |
|---|---|---|
| Mã bảng kê, phạm vi lượt, tổng phí, thu/hoàn liên quan | Có | Hiển thị trong phạm vi người nhận được phép |
| Diễn giải dòng dịch vụ và lý do giảm phí dễ hiểu | Có | Hiển thị mức tối thiểu cần đối chiếu |
| Khóa kỹ thuật, tài khoản xử lý, ghi chú nhân sự | Khi nhiệm vụ yêu cầu | Không tự đưa vào |
| Giá vốn, điều khoản thương mại hoặc trao đổi riêng với bên thứ ba | Chỉ vai trò được phép | Không lộ trong bảng kê chỉ vì cùng một hồ sơ |
| Nội dung kết quả chuyên môn, dữ liệu của người khác | Không cần cho phép tính trong bài | Không đính kèm vào giải thích viện phí |

Việc biết một bên thứ ba được phân bổ 900.000 đồng không đồng nghĩa được phép tiết lộ hợp đồng, tài khoản ngân hàng, mã đối soát riêng hoặc hồ sơ khác của bên đó.

## 8. Xử lý chênh lệch và bất định một cách trung thực

### 8.1. Người bệnh có thông tin nộp tiền nhưng hệ thống đang chờ đối chiếu

Không cộng khoản chờ vào “đã nhận có hiệu lực” khi chưa đủ căn cứ. Cũng không khẳng định chưa có thanh toán hoặc yêu cầu nộp lặp ngay chỉ vì trạng thái chưa cập nhật.

Cách mô tả phù hợp trong tình huống giả lập:

> “Khoản này đang chờ đối chiếu nên chưa nằm trong số tiền đã xác nhận trên bản hiện tại. Bộ phận có thẩm quyền cần kiểm tra liên kết chứng từ với đúng lượt trước khi kết luận số còn phải nộp.”

Vấn đề phải có đầu mối xử lý, thông tin cần kiểm tra và trạng thái theo dõi. Chỉ đưa thời điểm phản hồi khi quy trình hoặc người phụ trách đã xác nhận, không hứa một mốc không có căn cứ.

### 8.2. Đã duyệt hoàn nhưng chưa hoàn tất

Biến thể độc lập của ví dụ: giữ nguyên mọi số, nhưng `HO-GD-012-01` mới **được duyệt**, chưa hoàn tất tại `T`.

- Người bệnh đã nộp 1.100.000 đồng; hoàn đã hoàn tất bằng 0.
- Thực nhận ròng từ người bệnh vẫn là 1.100.000 đồng, cao hơn phần phân bổ 900.000 đồng.
- Người bệnh không còn phải thu, có 200.000 đồng nộp thừa đang chờ xử lý hoàn.
- Bên thứ ba vẫn còn 300.000 đồng chưa thu.

Không nói “đã hoàn 200.000 đồng”. Không lấy `300.000 - 200.000 = 100.000` rồi đưa 100.000 đồng thành số người bệnh phải nộp. Khoản phải thu của một bên và khoản phải hoàn cho bên khác phải được trình bày riêng.

Nếu cần kiểm tra cân đối ở mức tổng trong biến thể này:

```text
Chi phí sau điều chỉnh = thực nhận ròng + tổng phải thu - tổng nộp thừa
1.800.000 = 1.700.000 + 300.000 - 200.000
```

Đẳng thức này kiểm tra sổ, không cho phép bù trừ giữa các bên. Không cộng biến thể này với ca chính vì đó là hai trạng thái thay thế của cùng một khoản hoàn.

### 8.3. Chưa xác nhận phần bên thứ ba chịu

Phải phân biệt hai tình huống:

- **Đã xác nhận phân bổ nhưng chưa nhận tiền:** như 300.000 đồng của bên thứ ba trong ca chính.
- **Chưa xác định bên chịu:** như dịch vụ F, hoặc một dòng đã phát sinh nhưng phân bổ còn chờ xác minh.

Với dòng đã phát sinh nhưng chưa rõ phân bổ, có thể trình bày chi phí đã ghi nhận và phần chưa phân bổ trong khu vực riêng, tùy mô hình bảng kê. Tuy nhiên, không tính phần chưa phân bổ vào số phải trả đã xác nhận của người bệnh. Điều kiện tổng phân bổ bằng chi phí chỉ áp dụng khi phân bổ đã đầy đủ; nếu chưa, phải chỉ rõ khoảng còn thiếu thay vì làm cho số khớp bằng một bên trả mặc định.

### 8.4. Kết quả đối chiếu không khớp

Trình tự xử lý nên đi từ phạm vi đến chứng từ:

1. So sánh đúng mã hồ sơ, đúng lượt, đúng phiên bản và mốc chốt.
2. Kiểm tra một khoản thu có bị ghi nhận hai lần, đảo mà chưa liên kết hoặc phân bổ sang lượt khác không.
3. Kiểm tra dòng hủy có điều chỉnh tài chính đã có hiệu lực chưa.
4. Kiểm tra hoàn là đã hoàn tất hay mới đề nghị/duyệt.
5. Kiểm tra phân bổ từng bên và khoản chưa rõ, không suy đoán từ tổng chưa thu.
6. Ghi nhận phần đã xác minh và phần chưa rõ; chuyển đúng vai trò, không tự sửa số để kết thúc trao đổi.

## 9. Liên hệ các ngoại lệ vận hành y tế

| Ngoại lệ giả lập | Điều phải kiểm tra trước khi giải thích tiền | Cách giữ dấu vết và tránh thu nhầm |
|---|---|---|
| Hai lịch `LH-GD-012-A` và `LH-GD-012-B` bị trùng | Có thực sự phát sinh hai lượt hoặc hai dịch vụ hợp lệ không? | Không tính phí hai lần chỉ vì có hai lịch; xử lý lịch trùng và đối chiếu các dòng phí liên quan |
| Hai hồ sơ nghi trùng người bệnh | Đã có người có thẩm quyền xác minh, phê duyệt liên kết/gộp chưa? Chứng từ thuộc hồ sơ nào? | Không tự gộp vì tên giống nhau; lưu ánh xạ định danh và đối chiếu thu/hoàn, không sao chép chứng từ thành khoản thu thứ hai |
| Dịch vụ C đã thu rồi bị hủy | Trạng thái hủy, điều chỉnh phí và hoàn tiền đang ở bước nào? | Giữ dòng gốc và điều chỉnh; tiền hoàn có chứng từ, trạng thái riêng; trong ca chính giảm phí 800.000 nhưng hoàn người bệnh 200.000 |
| Kết quả B được thay bằng phiên bản mới | Chỉ thay phiên bản kết quả hay có dịch vụ tính phí mới được phê duyệt? | Lưu liên kết phiên bản 1 sang 2; không tự tạo phí mới hoặc xóa phí cũ chỉ từ sự kiện sửa kết quả |

Những kiểm tra này phục vụ tính nhất quán nghiệp vụ. Nội dung chuyên môn của kết quả và quyết định chẩn đoán, điều trị không nằm trong phạm vi giải thích viện phí.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách thiết kế lại |
|---|---|---|
| Một ô “còn nợ” cho toàn cơ sở mà không có bên chịu | Người bệnh tưởng phải trả cả phần bên khác | Tách số còn phải thu theo bên; ưu tiên hiển thị phần người bệnh |
| Trừ điều chỉnh hủy lần nữa khỏi tiền đã nộp | Nhầm giảm phí với dòng tiền và làm sai số dư | Hai luồng phí và tiền được đối chiếu qua phân bổ, không dùng chung biến |
| Ghi hoàn đã duyệt thành hoàn đã xong | Số thực nhận ròng và thông tin trả cho người bệnh sai | Hiển thị riêng đề nghị, duyệt và hoàn tất; chỉ bước hoàn tất đi vào tiền hoàn thực tế |
| Cộng dự kiến với đã chốt | Một khả năng thành yêu cầu thu | Tách vùng dự kiến/đang kiểm tra, ghi rõ chưa nằm trong tổng nào |
| Ẩn dòng hủy để bảng gọn | Người đọc không hiểu khác biệt giữa hai bản | Cho xem dòng gốc và điều chỉnh dễ hiểu, có liên kết phiên bản |
| Chỉ hiện số ròng 900.000 dưới nhãn “đã nộp” | Người bệnh thấy sai vì có chứng từ nộp 1.100.000 | Hiện đã nộp 1.100.000, đã hoàn 200.000, còn ghi nhận 900.000 |
| Dùng tạm ứng chưa phân bổ ở nhiều lượt | Hai lượt cùng giảm số phải trả bằng một khoản tiền | Theo dõi phân bổ một lần, có phần còn chưa phân bổ rõ ràng |
| Gửi toàn bộ màn hình nội bộ cho dễ giải thích | Lộ dữ liệu nhân sự, đối tác hoặc thông tin chuyên môn không cần thiết | Có mẫu xuất theo đối tượng nhận, rà soát phạm vi trước khi cung cấp |
| Đổi số cũ mà không đổi phiên bản | Không biết ai đã được giải thích bản nào | Lưu bản đã cung cấp, tạo bản thay thế có căn cứ và mốc chốt |

## 10. Quy tắc nghiệp vụ cần chốt trong đặc tả

Đặc tả cho chức năng giải thích bảng kê nên trả lời được những câu hỏi cụ thể sau, thay vì chỉ yêu cầu “hiển thị đúng số dư”:

1. **Phạm vi:** bảng kê thuộc một lượt hay nhiều lượt; điều kiện đưa một dòng vào phạm vi là gì?
2. **Mốc chốt:** các sự kiện nào có hiệu lực tại mốc chốt; chứng từ đến muộn được xử lý ở phiên bản nào?
3. **Tính phí:** cách ghi số lượng, đơn giá và điều chỉnh; hiển thị làm tròn ra sao nếu mô hình thực tế có số lẻ?
4. **Phân bổ:** ai xác nhận phần người bệnh, phần bên khác và phần chưa xác định; cách thể hiện thay đổi phân bổ?
5. **Thu/hoàn:** trạng thái nào được tính vào thực nhận ròng; cách liên kết chứng từ đảo và khoản phân bổ lại?
6. **Nộp thừa:** có hiển thị riêng không; điều kiện đề nghị hoàn hoặc bù trừ là gì; ai phê duyệt?
7. **Bất định:** khoản chờ kiểm tra nằm ở đâu, tác động đến kết luận nào và do vai trò nào xử lý?
8. **Quyền truy cập:** người giải thích được xem gì, người nhận được nhận gì; có cần kiểm tra lại quyền khi xuất bản sao không?
9. **Dấu vết:** lưu phiên bản đã cung cấp, căn cứ điều chỉnh, người thực hiện và trạng thái vấn đề ra sao?

Quy tắc phân bổ và xử lý nộp thừa trong hệ thống thật cần căn cứ chính sách, thẩm quyền và quy trình được phê duyệt. BA không tự đặt quyền lợi, không chuyển phần chưa rõ sang người bệnh để bảng cân bằng và không mặc định một cách xử lý là đúng cho mọi cơ sở.

## Bài thực hành

Bốn bài độc lập dưới đây dùng VND nguyên đồng và dữ liệu giả lập. Không cộng các bài với nhau hoặc với ca `BK-GD-012`. Các phân bổ được nêu là giả định đã xác nhận trong mô hình học tập, không phải mức quyền lợi hay nghĩa vụ thực tế.

### Bài 1 — Tách số đã nộp và số còn phải thu

**Đầu vào:** `BK-TH-012-A`, một lượt `LK-TH-012-A`, phiên bản 1 tại `T-A`; chi phí sau điều chỉnh 1.240.000. Phân bổ người bệnh 740.000, bên thứ ba 500.000. Người bệnh đã nộp có hiệu lực 800.000 và đã hoàn tất hoàn 60.000. Bên thứ ba đã nộp có hiệu lực 200.000, không có hoàn. Không có khoản chờ, thu khác hoặc phân bổ khác.

**Đầu ra:** Lập bảng hai bên gồm phân bổ, đã thu, đã hoàn, thực nhận ròng, còn phải thu và nộp thừa; viết hai câu giải thích phần người bệnh và phần chưa thu của bên thứ ba. Kiểm chứng tổng chi phí bằng thực nhận ròng cộng phải thu trừ nộp thừa.

### Bài 2 — Hủy dịch vụ nhưng hoàn mới được duyệt

**Đầu vào:** `BK-TH-012-B` tại `T-B` ghi dịch vụ X 700.000 và Y 600.000; Y bị hủy và có điều chỉnh giảm đã có hiệu lực 600.000. Sau điều chỉnh, phân bổ đã xác nhận là người bệnh 400.000 và bên thứ ba 300.000. Người bệnh đã nộp có hiệu lực 650.000; hoàn 250.000 mới **được duyệt**, chưa hoàn tất. Bên thứ ba chưa nộp. Dịch vụ Z dự kiến 110.000 chưa xác nhận phát sinh hoặc bên chịu. Không có khoản khác.

**Đầu ra:** Tính chi phí đã chốt, tiền thực nhận ròng, phải thu và nộp thừa từng bên. Viết một đoạn giải thích tối đa bốn câu, nói rõ trạng thái hoàn và Z; chỉ ra vì sao không được lấy nộp thừa người bệnh bù cho bên thứ ba. Không thực hiện giao dịch.

### Bài 3 — Quyền nhận không đi theo việc thanh toán hộ

**Đầu vào:** Người yêu cầu `ND-TH-012-C` đã được xác minh danh tính, được phép nhận **chỉ chứng từ khoản mình nộp** `TH-TH-012-C` cho lượt `LK-TH-012-C`; chưa có quyền nhận toàn bộ bảng kê. Họ yêu cầu gửi toàn bộ màn hình tới một địa chỉ cũ chưa xác minh. Màn hình có sáu nhóm: chứng từ của họ; các dòng dịch vụ toàn lượt; mã đối soát riêng của đối tác; tài khoản nhân viên xử lý; nội dung kết quả chuyên môn; bảng kê của một người khác đang mở cạnh bên.

**Đầu ra:** Lập bảng sáu nhóm, chỉ rõ nhóm nào có thể nằm trong bản dành cho người yêu cầu theo quyền hiện có, nhóm nào phải loại. Nêu cách xử lý yêu cầu gửi và việc mở rộng phạm vi; viết một câu phản hồi không tiết lộ dữ liệu bị hạn chế. Chỉ thiết kế cách xử lý, không gửi bản sao hoặc liên hệ ai.

### Bài 4 — Thiết kế bản cập nhật có sự kiện lặp

**Đầu vào:** `BK-TH-012-D` phiên bản 1 tại `T1` có chi phí 900.000; phân bổ người bệnh 500.000 và bên thứ ba 400.000. Tiền thu có hiệu lực trước `T1`: người bệnh 350.000, bên thứ ba 250.000; không có hoàn. Sau `T1`, trước `T2`, chứng từ mới `TH-TH-012-D-02` thu của người bệnh 150.000 có hiệu lực đúng lượt; cùng mã chứng từ này xuất hiện trong hai thông báo đồng bộ giống nhau. Không có khoản thu mới của bên thứ ba. Một yêu cầu dịch vụ 200.000 vẫn là dự kiến chưa xác nhận; có hai lịch hẹn trùng nhưng không thêm dịch vụ tính phí; kết quả được thay phiên bản nhưng không có khoản phí mới được phê duyệt.

**Đầu ra:** Lập bản tóm tắt phiên bản 2 tại `T2`, ghi phần thay đổi so với phiên bản 1 và phần chưa chốt. Viết ít nhất năm tiêu chí Given–When–Then bao phủ chứng từ lặp, bản cũ, khoản dự kiến, lịch trùng và sửa kết quả; liệt kê các dấu vết cần giữ để tái lập lời giải thích mà không đưa nội dung chuyên môn ra bản viện phí.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Bảng đối chiếu:

| Bên | Phân bổ | Đã thu | Đã hoàn | Thực nhận ròng | Còn phải thu | Nộp thừa |
|---|---:|---:|---:|---:|---:|---:|
| Người bệnh | 740.000 | 800.000 | 60.000 | 740.000 | 0 | 0 |
| Bên thứ ba | 500.000 | 200.000 | 0 | 200.000 | 300.000 | 0 |

Kiểm chứng: `940.000 + 300.000 - 0 = 1.240.000`. Có thể nói: “Trong các khoản đã chốt của bản 1 tại T-A, phần người bệnh là 740.000 đồng; đã nộp 800.000 và đã hoàn 60.000, nên không còn phải nộp. Khoản 300.000 đồng chưa thu là phần bên thứ ba trong mô hình, không phải khoản yêu cầu người bệnh trả.” Giữ cả số đã nộp và đã hoàn vì chỉ nói “đã nộp 740.000” sẽ không khớp chứng từ thu.

**Bài 2.** Chi phí đã chốt là `700.000 + 600.000 - 600.000 = 700.000`. Người bệnh thực nhận ròng 650.000 vì chưa có hoàn hoàn tất; phải thu 0 và nộp thừa 250.000. Bên thứ ba thực nhận ròng 0, phải thu 300.000, nộp thừa 0. Kiểm chứng: `650.000 + 300.000 - 250.000 = 700.000`.

Đoạn giải thích mẫu: “Theo các khoản đã chốt của bản tại T-B, chi phí còn 700.000 đồng sau khi giảm dịch vụ Y; phần người bệnh là 400.000 đồng. Người bệnh đã nộp 650.000 đồng, chưa có hoàn hoàn tất, nên không còn phải nộp và có 250.000 đồng nộp thừa đang chờ xử lý hoàn đã duyệt. Khoản 300.000 đồng chưa thu thuộc bên thứ ba, được theo dõi riêng, không bù ngầm với khoản nộp thừa của người bệnh. Z dự kiến 110.000 đồng còn đang kiểm tra và chưa nằm trong tổng đã chốt.” Không dùng giảm phí 600.000 làm số đã hoàn; giảm phí và tiền hoàn là hai luồng khác nhau.

**Bài 3.** Phạm vi thiết kế:

| Nhóm | Xử lý theo quyền đã nêu |
|---|---|
| Chứng từ `TH-TH-012-C` của người yêu cầu | Chỉ các trường cần thiết, được phép của chứng từ này có thể vào bản dành cho họ |
| Các dòng dịch vụ toàn lượt | Loại khỏi bản hiện có vì quyền chưa bao gồm toàn bảng kê |
| Mã đối soát riêng của đối tác | Loại, không cần để xác nhận khoản họ đã nộp |
| Tài khoản nhân viên xử lý | Không đưa tài khoản nội bộ vào bản; dùng mẫu chứng từ đã được phê duyệt |
| Nội dung kết quả chuyên môn | Loại, không nằm trong quyền nhận chứng từ thu đã nêu |
| Bảng kê của người khác | Loại hoàn toàn và tránh để xuất hiện trong ảnh chụp/màn hình chia sẻ |

Không gửi tới địa chỉ cũ khi nơi nhận chưa được xác minh. Muốn nhận toàn bảng kê phải qua quy trình xác minh và cấp quyền/phạm vi thích hợp; không coi xác minh danh tính hay thanh toán hộ là đủ. Có thể phản hồi: “Quyền đã xác minh hiện chỉ bao gồm chứng từ khoản anh/chị nộp; yêu cầu nhận toàn bộ bảng kê và địa chỉ nhận cần được kiểm tra theo quy trình trước khi cung cấp.” Không dùng việc giải thích hạn chế này để đọc ra tên dịch vụ hoặc nội dung của người bệnh.

**Bài 4.** Bản 1 giữ nguyên tại `T1`: người bệnh còn phải thu 150.000 và bên thứ ba còn phải thu 150.000. Bản 2 tại `T2` tham chiếu bản 1, giữ chi phí 900.000 và phân bổ 500.000/400.000; người bệnh đã nộp `350.000 + 150.000 = 500.000`, còn phải thu 0; bên thứ ba đã nộp 250.000, còn phải thu 150.000. Không bên nào có nộp thừa hoặc hoàn. Tổng thực nhận ròng 750.000 cộng chưa thu 150.000 bằng 900.000. Khoản dự kiến 200.000 nằm riêng, chưa xác định bên chịu, không phải chi phí đã chốt. Thay đổi tài chính duy nhất của bản 2 là khoản thu người bệnh 150.000 được xác nhận sau `T1`.

Năm tiêu chí nghiệm thu tối thiểu:

1. **Given** hai thông báo cùng `TH-TH-012-D-02`, **When** tổng hợp tại `T2`, **Then** chỉ cộng 150.000 một lần; nộp thừa không bị tạo giả do đọc lặp.
2. **Given** đã có bản 1 được lưu, **When** phát hành bản 2 trong mô phỏng, **Then** bản 1 vẫn tái lập được tại `T1` và bản 2 nêu chứng từ mới cùng chênh lệch 150.000.
3. **Given** khoản dự kiến 200.000 chưa xác nhận, **When** tạo lời giải thích, **Then** hiển thị riêng ngoài 900.000 và không gán thành phần người bệnh phải nộp.
4. **Given** hai lịch hẹn trùng nhưng không thêm dịch vụ tính phí, **When** tính bảng kê, **Then** không nhân đôi chi phí; chuyển vấn đề lịch trùng theo luồng vận hành riêng.
5. **Given** kết quả có phiên bản thay thế mà không có phí mới được phê duyệt, **When** dựng bản 2, **Then** không sinh thêm khoản thu và không đưa nội dung kết quả vào bản giải thích tiền.

Dấu vết nội bộ tối thiểu gồm mã hồ sơ/lượt liên quan, mã và phiên bản bảng kê, hai mốc chốt, mã chứng từ duy nhất cùng trạng thái và thời điểm hiệu lực, liên kết thay thế bản, căn cứ thay đổi, người xử lý và phạm vi bản đã cung cấp. Chỉ giữ tham chiếu cần thiết tới phiên bản kết quả và sự kiện lịch trùng, không sao chép nội dung chuyên môn vào nhật ký giải thích viện phí. Bản bên ngoài tiếp tục được lọc theo quyền nhận; nhật ký nội bộ không phải phụ lục tự động của bảng kê.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao bảng kê, chứng từ thu và hóa đơn phải là các đối tượng phân biệt dù cùng liên quan một lượt?
2. Tổng số cơ sở chưa thu được có luôn là số người bệnh phải trả không? Cần xem thêm điều gì?
3. Một dòng đã ghi nhận chi phí có chứng minh phân bổ đã được xác nhận và tiền đã về không? Nêu ba trục trạng thái liên quan.
4. Vì sao hai bảng kê khác mốc chốt có thể có số còn phải thu khác nhau mà không nhất thiết một bản bị tính sai?
5. Hai hồ sơ có cùng tên có được tự gộp và cộng các khoản thu vào một bảng kê để giải thích nhanh không?
6. Khi người đọc chưa rõ một khoản, câu giải thích và hồ sơ vấn đề còn mở cần có gì, thay vì hứa “sẽ không phát sinh thêm” hoặc một ngày trả lời chưa được xác nhận?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Mỗi đối tượng trả lời một câu hỏi khác nhau:** bảng kê tổng hợp chi phí và tình trạng đối chiếu; chứng từ thu ghi nhận một khoản tiền có hiệu lực; hóa đơn là chứng từ riêng theo quy trình. Dùng chung định danh/trạng thái dễ biến việc xuất bảng kê thành bằng chứng đã thu hoặc đã phát hành hóa đơn khi chưa có sự kiện tương ứng.
2. **Không.** Phải xem phạm vi, phân bổ đã xác nhận và thực nhận ròng của từng bên tại cùng mốc chốt. Khoản chưa thu của bên thứ ba không tự trở thành phần người bệnh chịu; khoản chưa phân bổ còn phải nêu là chưa xác định.
3. **Không.** Ba trục là chi phí, phân bổ và tiền. Sự kiện ghi nhận chi phí chỉ xác định một trục; cần căn cứ riêng để biết bên chịu và tiền đã có hiệu lực, nếu không giao diện “đã thanh toán” sẽ che giấu việc đang chờ xử lý.
4. **Vì sự kiện có thể có hiệu lực giữa hai mốc**, chẳng hạn thu mới hoặc hoàn hoàn tất. Phải tái lập từng bản với phạm vi và chứng từ ở mốc tương ứng rồi nêu chênh lệch; đọc bản cũ như số hiện tại hoặc trộn chứng từ hai mốc mới gây sai kết luận.
5. **Không.** Trùng tên chỉ là dấu hiệu cần kiểm tra. Phải xác minh định danh và được người có thẩm quyền phê duyệt liên kết/gộp, giữ ánh xạ nguồn và chứng từ duy nhất để tránh nhận nhầm người hoặc ghi hai lần một khoản thu.
6. **Nêu đúng phần đã xác nhận, phần đang kiểm tra và giới hạn kết luận theo phiên bản/mốc chốt.** Hồ sơ vấn đề cần dòng bị hỏi, căn cứ cần đối chiếu, đầu mối xử lý có thẩm quyền và trạng thái theo dõi; chỉ nêu thời điểm phản hồi khi đã được xác nhận. Như vậy người nhận biết điều còn mở mà không bị hiểu thành nghĩa vụ đã chốt hay lời hứa không có căn cứ.

</details>

## Checklist trước khi xuất bản

- [ ] Xác minh cả quyền của nhân viên lẫn quyền nhận và nơi nhận bản sao; người trả hộ không mặc định được xem toàn bộ bảng kê.
- [ ] Ghi rõ mã bảng kê, phiên bản, phạm vi lượt, mốc chốt và đơn vị tiền; không trộn lượt hoặc chứng từ sau mốc.
- [ ] Tái tính được phát sinh trước điều chỉnh cộng điều chỉnh có dấu bằng chi phí sau điều chỉnh; giữ liên kết dòng hủy với dòng gốc.
- [ ] Tách số đã nộp, hoàn đã hoàn tất và còn ghi nhận; khoản hoàn mới duyệt chưa làm giảm thực nhận ròng.
- [ ] Chỉ cộng chứng từ có hiệu lực, đúng phạm vi một lần; tạm ứng chưa phân bổ và khoản đang đối chiếu không bị dùng để trừ lặp.
- [ ] Tính phải thu và nộp thừa riêng từng bên; không chuyển phần bên thứ ba còn thiếu sang người bệnh hoặc tự bù trừ giữa các bên.
- [ ] Tách khoản dự kiến/chưa phân bổ khỏi số phải nộp đã xác nhận; lời giải thích giữ đúng giới hạn các khoản đã chốt.
- [ ] Với ca chính, tái lập được 1.800.000 chi phí, 900.000 thực nhận ròng người bệnh, 0 người bệnh phải nộp và 300.000 bên thứ ba chưa thu.
- [ ] Thử nhánh hoàn mới duyệt, chứng từ đến muộn, sự kiện lặp, lịch trùng và sửa kết quả; không sinh phí hoặc tiền giả từ các sự kiện này.
- [ ] Giữ phiên bản đã cung cấp, căn cứ chênh lệch và trạng thái vấn đề còn mở; hồ sơ trùng chỉ liên kết/gộp sau xác minh và phê duyệt.
- [ ] Kiểm tra bản xuất không chứa dữ liệu người khác, kết quả chuyên môn, tài khoản nội bộ hay thông tin thương mại riêng của bên thứ ba không cần thiết.
- [ ] Dùng lời giải thích dễ hiểu, không hứa thời hạn hoặc số tiền ngoài căn cứ mô phỏng; toàn bộ ví dụ vẫn là giả lập và không phải tư vấn hay giao dịch thực tế.

## 11. Tóm tắt

Giải thích bảng kê rõ ràng bắt đầu bằng **đúng người được nhận, đúng lượt, đúng phiên bản và đúng mốc chốt**. Sau đó tách ba nhóm: chi phí phát sinh sau điều chỉnh, tiền đã nộp/đã hoàn, và số còn phải thu của từng bên. Khoản chưa xác nhận được trình bày riêng cùng giới hạn của kết luận.

Trong ca giả lập chính: phát sinh 2.600.000 đồng, giảm 800.000 đồng, còn chi phí 1.800.000 đồng. Người bệnh được phân bổ 900.000 đồng, đã nộp 1.100.000 đồng và đã hoàn 200.000 đồng nên không còn phải nộp trong phạm vi đã chốt. Bên thứ ba còn 300.000 đồng chưa thu. Dịch vụ F dự kiến 250.000 đồng vẫn ngoài tổng đã chốt. Một lời giải thích tốt giữ được cả phép tính này lẫn sự riêng tư và những điều còn chưa biết.

## Tài liệu tham khảo

Các nguồn chính thức sau dùng để đối chiếu khái niệm dữ liệu và ranh giới trao đổi. Bài sử dụng bản **HL7 FHIR R4 4.0.1** cố định, không khẳng định đây là bản mới nhất hay ánh xạ bảng kê giả lập thành một tài nguyên FHIR duy nhất. Công thức, số tiền và phân bổ trong bài là thiết kế học tập; các nguồn này không xác lập quyền lợi bảo hiểm, nghĩa vụ pháp lý hoặc quy trình thu/hoàn của một cơ sở cụ thể.

1. [HL7 FHIR R4 — Account](https://hl7.org/fhir/R4/account.html). Tra cứu phạm vi tài khoản tài chính và các bên liên quan; phần Scope and Usage/Background and Context giúp phân biệt tài khoản với logic tính số dư, phân bổ bên chịu của hệ thống viện phí.
2. [HL7 FHIR R4 — Invoice](https://hl7.org/fhir/R4/invoice.html). Tra cứu hóa đơn, dòng tính phí, người nhận và quan hệ với Account/ChargeItem; hỗ trợ phân biệt đối tượng chứng từ với bản giải thích chi phí tại một mốc chốt.
3. [HL7 FHIR R4 — PaymentReconciliation](https://hl7.org/fhir/R4/paymentreconciliation.html). Tra cứu liên kết khoản tiền với các mục được thanh toán; phần Boundaries and Relationships làm rõ phản hồi phân xử chi phí không tự chứng minh đã thanh toán.
4. [HL7 FHIR R4 — ExplanationOfBenefit](https://hl7.org/fhir/R4/explanationofbenefit.html). Tra cứu mô hình thông tin hướng tới người bệnh và lưu ý bảo vệ thông tin riêng của cơ sở/bên chi trả; không coi EOB là chứng từ thu hoặc bản sao toàn bộ đối soát nội bộ.
5. [HL7 FHIR R4 — Security](https://hl7.org/fhir/R4/security.html). Tra cứu phân biệt xác thực, kiểm soát truy cập và nhật ký kiểm toán; dùng để rà soát quyền xem, quyền cung cấp và dấu vết phiên bản, không coi FHIR tự thay thế chính sách bảo mật của đơn vị.
