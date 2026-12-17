# Sử dụng bảng thông số, mô phỏng và dữ liệu chơi thử

> **Trọng tâm bài học:** Dùng bảng thông số có đơn vị, mô phỏng ghép đúng tình huống và dữ liệu lượt thử có mẫu số rõ ràng để kiểm tra một quyết định cân bằng. **Nguyên tắc cốt lõi:** Giữ câu hỏi, đơn vị phân tích và mức chắc chắn khớp nhau; kết quả mô hình hoặc tỷ lệ gộp không tự trở thành bằng chứng về cùng một nhóm người chơi thật.

## Mục tiêu học tập

1. Tách bảng tham số đầu vào, kết quả mô phỏng và quan sát chơi thử thành ba loại bằng chứng khác nhau.
2. Ghi đơn vị, miền hợp lệ, phiên bản và ý nghĩa từng tham số thay vì chỉ lưu một cột số.
3. So sánh hai cấu hình trên cùng tình huống ngoại sinh, ghép đúng từng cặp và giữ cả lượt không hoàn thành.
4. Dùng sổ đăng ký lượt thử độc lập với kết quả để phát hiện thiếu dữ liệu, trùng bản ghi và thay đổi mẫu số.
5. Tính tỷ lệ theo nhóm kinh nghiệm và giải thích việc thứ hạng tổng hợp đảo chiều so với từng nhóm.
6. Viết kết luận có điều kiện và chỉ rõ điều cần xác minh trong bản build thật.

Một ô trong bảng tính có thể đổi rất nhanh. Điều khó hơn là biết con số mới giải quyết đúng vấn đề, dữ liệu nào đủ sức kiểm tra nó và điều gì vẫn chưa được chứng minh.

Giả sử trò chơi khu vườn có hai cấu hình. Trong mô phỏng, bản B tưới đủ luống cây ở nhiều tình huống hơn A. Trong một bảng chơi thử tổng hợp khác, tỷ lệ hoàn thành chung của B lại thấp hơn. Có nhất thiết mô phỏng sai, hay hai bảng đang trả lời hai câu hỏi khác nhau?

Bài này xây dựng một quy trình có thể tái hiện để nối **tham số → dự đoán → bằng chứng → quyết định thiết kế**. Mọi tên, mã người tham gia, thời tiết, ngưỡng và kết quả trong ví dụ đều được tự tạo để học. Không có người thật được tuyển, không có dữ liệu cá nhân được thu và không có engine được chạy trong ví dụ JavaScript.

## 1. Bối cảnh, phạm vi và điều kiện chuẩn bị

Cần biết biến, mảng, hàm, vòng lặp JavaScript; hiểu tick cập nhật, tài nguyên có giới hạn và điều kiện hoàn thành. Không cần thư viện thống kê. Nếu chưa quen tỷ lệ, luôn viết dạng `số lượt đạt / số lượt được tính` trước khi chuyển sang phần trăm.

Bài không triển khai nền tảng phân tích trực tuyến hay chứng nhận cân bằng. Chương trình chỉ kiểm tra hợp đồng của mô hình, phép đếm và phép tính; nó không đo chất lượng trải nghiệm.

## 2. Ba nguồn thông tin, ba giới hạn

### 2.1. Bảng thông số: điều nhóm thiết kế yêu cầu

Một hàng có thể nói mỗi lần tưới cấp 4 đơn vị nước và tốn 2 năng lượng. Nó chưa nói engine đã nạp đúng hàng, animation có trì hoãn tác dụng hay người chơi có hiểu bình tưới không.

Bảng tốt là một hợp đồng: tên đại lượng rõ, đơn vị xác định, miền và làm tròn cụ thể, giá trị dẫn xuất không sửa tay, có bản chụp và lịch sử thay đổi. Một người khác phải tái tạo được cấu hình đã dùng ngay cả khi bảng làm việc tiếp tục được sửa.

### 2.2. Mô phỏng: kết quả của giả định

Một mô hình nhỏ trả lời được: với cùng lịch mưa, chính sách tưới ngay khi sẵn sàng và cùng năng lượng, tăng lượng nước từ 4 lên 5 có giúp đạt mục tiêu trong nhiều tình huống hơn không?

Nhưng mô hình không có camera, lỗi thao tác, thời gian nhận biết hay cảm giác thú vị. Bot luôn bấm đúng lúc có thể là một giả định lạc quan, không phải “người chơi trung bình”.

### 2.3. Chơi thử: điều xảy ra trong điều kiện quan sát

Người mới có thể không tìm thấy bình tưới dù phép tính tài nguyên hoàn toàn hợp lệ. Đó là thông tin về việc phát hiện và sử dụng cơ chế mà mô phỏng chưa có.

Quan sát cũng có giới hạn. Nếu A chủ yếu được thử bởi người đã quen còn B bởi người mới, tỷ lệ chung không phải so sánh ngang bằng. Nếu chỉ lưu terminal khi hoàn thành, không biết có bao nhiêu lượt bị dừng hoặc mất dấu.

| Nguồn | Câu hỏi phù hợp | Không tự chứng minh |
| --- | --- | --- |
| Bảng tham số | Cấu hình đề xuất là gì, hợp lệ không? | Engine nạp đúng cấu hình |
| Kiểm tra đơn vị | Mã tuân thủ bất biến đã viết không? | Bất biến bao phủ mọi mục tiêu thiết kế |
| Mô phỏng | Chính sách giả định tạo kết quả gì? | Người thật thực hiện chính sách đó |
| Telemetry của build | Hành vi nào được ghi ở phiên bản nào? | Nguyên nhân và cảm nhận của người chơi |
| Quan sát tự nguyện | Người chơi hiểu gì, vướng ở đâu? | Tỷ lệ đại diện toàn cộng đồng |
| Thử nghiệm có thiết kế | Thay đổi liên hệ thế nào với mục tiêu đã định? | Mọi nhóm và tình huống đều hưởng lợi |

Không cần nén tất cả thành một “điểm cân bằng”. Tỷ lệ hoàn thành, thời gian, quyền kiểm soát, mức đa dạng lựa chọn và cảm nhận công bằng có thể thay đổi khác chiều. Giữ chúng riêng để thấy đánh đổi.

## 3. Từ bảng chỉnh số đến cấu hình có phiên bản

### 3.1. Hợp đồng luống cây

Có một luống cây cần đủ nước trước khi hết 24 tick. Tick là đơn vị thời gian mô phỏng; **không tự gán nó bằng một giây chơi thật**.

| Trường mã | Ý nghĩa và đơn vị | A | B | Miền chấp nhận |
| --- | --- | --- | --- | --- |
| `id` | Nhãn cấu hình | A | B | 1–64 ký tự chữ, số, gạch dưới hoặc gạch nối |
| `yieldUnits` | Nước/thao tác | 4 | 5 | Số nguyên 1–100 |
| `costUnits` | Năng lượng/thao tác | 2 | 2 | Số nguyên 1–100 |
| `cooldownTicks` | Khoảng sớm nhất giữa hai lần bắt đầu, tick | 3 | 3 | Số nguyên 1–1000 |
| `energyUnits` | Năng lượng đầu lượt | 16 | 16 | Số nguyên 0–10000 |
| `goalUnits` | Mục tiêu nước | 48 | 48 | Số nguyên 1–10000 |
| `horizonTicks` | Số tick xử lý | 24 | 24 | Số nguyên 1–1000 |

B chỉ đổi `yieldUnits`. Không đổi cả giá, deadline và năng lượng rồi gọi kết quả là tác động riêng của lượng nước.

Một bảng tính có thể dẫn xuất:

- Nước trên năng lượng: `yieldUnits / costUnits`.
- Số thao tác tối đa theo năng lượng: `floor(energyUnits / costUnits)`.
- Số thời điểm bắt đầu nếu luôn sẵn sàng: `1 + floor((horizonTicks - 1) / cooldownTicks)`.
- Giới hạn thao tác trước khi xét hoàn thành sớm: giá trị nhỏ hơn của hai giới hạn trên.

Cả A/B đều có tối đa 8 thao tác. Không mưa thì A tạo 32, B tạo 40 đơn vị nước; cả hai chưa đạt 48. Mưa và kết thúc sớm khiến tỷ số danh nghĩa chưa đủ để quyết định.

### 3.2. Tách vùng nhập, công thức và kết quả

Một cấu trúc bảng dễ duy trì có ba vùng:

1. **Đầu vào:** được phép chỉnh, có đơn vị và kiểm tra dữ liệu.
2. **Dẫn xuất:** tỷ số và giới hạn lý thuyết, không sửa tay.
3. **Kết quả:** mã phép chạy, tập tình huống và đầu ra có thể tái hiện.

Nếu phải loại một hàng vì lỗi đo, giữ lý do và số hàng trước/sau theo quy tắc đã đặt, không sửa kết quả để “khớp mong đợi”.

Khi trao đổi CSV, thống nhất delimiter, encoding, ký tự thập phân và cách trích dẫn ô. RFC 4180 mô tả quy ước phổ biến về hàng, header và dấu ngoặc kép; nó không thay schema kiểu số của trò chơi. Đừng để chuỗi `"4"` tự trở thành số 4 mà không xác thực. [RFC 4180](https://www.rfc-editor.org/info/rfc4180/)

### 3.3. Gói tái hiện tối thiểu

| Thành phần | Ví dụ | Vì sao cần |
| --- | --- | --- |
| Toàn bộ cấu hình | Object A/B bất biến | Bảng làm việc có thể đã thay đổi |
| Phiên bản mô hình | `bed-model-v1` | Thứ tự mưa và tưới có ảnh hưởng |
| Phiên bản generator | `lcg32-highbyte-v1` | Cùng seed nhưng thuật toán khác chưa chắc cùng băng |
| Tập tình huống | Seed nguyên 0–63 | Không chọn lại chỉ tình huống thuận lợi |
| Mẫu số và cửa sổ | 64 cặp, 24 tick | Không so tổng từ cửa sổ khác nhau |
| Chính sách | Tưới ngay khi được phép | Không đánh đồng bot này với mọi chiến lược |
| Môi trường | Ghi phiên bản Node khi áp dụng | Hữu ích khi điều tra khác biệt |
| Kết quả thô và tóm tắt | `seed,a,b` và `summary` | Kiểm tra lại ngoại lệ, không chỉ trung bình |

JSON trong ví dụ là bản chụp dữ liệu thuần để đọc lại. Không coi thứ tự khóa là một chuẩn canonicalization liên hệ thống, chữ ký an toàn hoặc định danh mật mã.

## 4. Khóa câu hỏi và tiêu chí trước khi xem số

Một giả thuyết đủ hẹp:

> Trong mô hình luống cây v1, với bot tưới ngay khi sẵn sàng, cùng 64 lịch mưa và cửa sổ 24 tick, B có nhiều lượt đạt 48 nước hơn A mà không vượt 16 năng lượng hay tạo trạng thái không hợp lệ.

Không viết: “Tăng nước làm game vui và công bằng hơn.” Mô hình này chưa đo nhận thức, điều khiển hay cảm nhận.

Thẻ phép thử cần ghi:

- **Biến thay đổi:** lượng nước 4 → 5.
- **Giữ nguyên:** giá, năng lượng, thời hạn, mưa, mục tiêu, chính sách.
- **Kết quả chính:** số hoàn thành trên toàn tập cố định.
- **Rào chắn:** năng lượng không âm; nước không vượt mục tiêu; một thao tác trừ chi phí một lần.
- **Phân tích phụ:** hiệu thời gian chỉ trong những cặp cả A và B cùng hoàn thành.
- **Giới hạn:** không dự báo tỷ lệ người chơi từ bot.
- **Bước kế:** xác minh nạp cấu hình và tương tác trong build thật.

### 4.1. Đơn vị phân tích không phải số dòng log

Một phiên có 200 sự kiện bấm không phải 200 người độc lập. Chạy lại 10.000 lần trên cùng lịch mưa cũng không tạo 10.000 tình huống ngoại sinh khác nhau.

Ở mô phỏng, đơn vị là **một cặp A/B trên cùng lịch mưa**. Ở fixture chơi thử phía sau, đơn vị là **một lượt đầu đủ điều kiện của một mã hư cấu**, mỗi mã gán một build. Không cộng hai loại thành tổng “số mẫu”.

Nếu có lượt lặp trên cùng người, đội hoặc bản đồ, giữ mã nhóm để đánh giá sự phụ thuộc. Không thay số người độc lập bằng số sự kiện.

### 4.2. Định nghĩa loại kết quả trước

Cần xác định khi nào bắt đầu lượt, mỗi người đóng góp bao nhiêu lượt, cách xử lý pause, dừng, lỗi kỹ thuật và terminal chưa đến. Không chỉ giữ “lượt hợp lệ” theo điều kiện được nghĩ ra sau khi thấy build nào thắng.

Trong bài, `assisted` nghĩa là nhận **gợi ý trực tiếp về lời giải nhiệm vụ**, không phải dùng remap, cỡ chữ lớn hay thiết bị thay thế. Không biến hỗ trợ tiếp cận thành dấu hiệu “chơi không hợp lệ”.

## 5. Mô phỏng ghép cặp: đổi cấu hình, không đổi mưa

### 5.1. Thứ tự cập nhật

Tạo trước băng mưa gồm 24 số, mỗi số 0 hoặc 2. Mỗi lượt độc lập:

1. Duyệt `t = 0..23`.
2. Cộng mưa, chặn nước tại 48.
3. Nếu chưa đủ nước, còn năng lượng và `t >= nextReady`, tưới một lần.
4. Trừ đúng 2 năng lượng, đặt `nextReady = t + 3`.
5. Đủ nước thì kết thúc, `elapsedTicks=t+1`.
6. Hết vòng lặp chưa đạt thì `done=false, elapsedTicks=null`.

`elapsedTicks` là số bước đã xử lý đến biên hoàn thành, không phải độ trễ thiết bị. Không có cast time, animation, đường đi hay nhiều luống tranh tài nguyên.

`wasted` chỉ đếm nước thừa ở các tick đã xử lý. Nếu lượt kết thúc sớm, không tính mưa tương lai như thể vẫn chạy hết cửa sổ.

### 5.2. Cùng seed chưa chắc cùng điều kiện

Nếu mỗi lần hành động rút RNG, A/B rẽ nhánh khác nhau có thể tiêu thụ số khác nhau. Số thứ năm trong chuỗi không còn gắn cùng sự kiện. Ví dụ tạo băng ngoại sinh hoàn chỉnh trước rồi đưa đúng băng vào hai lượt có state riêng.

Godot lưu ý thuật toán RNG bên dưới là chi tiết triển khai, dù seed cho phép tái tạo chuỗi trong ngữ cảnh được hỗ trợ. Khi chuyển sang engine, lưu phiên bản hoặc băng đầu vào nếu cần tái hiện chặt chẽ; đừng hứa mọi phiên bản tương lai giữ nguyên chuỗi. [Godot 4.5 — RandomNumberGenerator](https://docs.godotengine.org/en/4.5/classes/class_randomnumbergenerator.html)

Generator LCG nhỏ trong bài chỉ tạo fixture xác định. Không chứng minh độc lập thống kê, không dùng cho bảo mật và không coi seed 0–63 là mẫu đại diện tự nhiên của mọi thời tiết.

### 5.3. Giữ cả những lượt không đạt

| A | B | Cách dùng |
| --- | --- | --- |
| Đạt | Đạt | So hiệu thời gian trên chính cặp này |
| Không đạt | Đạt | B đổi một tình huống thành đạt |
| Đạt | Không đạt | Ngoại lệ cần điều tra |
| Không đạt | Không đạt | Vẫn nằm trong mẫu số, không xóa |

`Δ hoàn thành = (số B đạt - số A đạt) / số cặp`.

Nếu cùng đạt, `Δ thời gian = elapsedB - elapsedA`; số âm nghĩa là B sớm hơn. Trung bình có điều kiện phải kèm số cặp. NIST phân biệt mẫu ghép cặp bằng quan hệ một-một giữa các quan sát. Bài dùng hiệu số mô tả, **không** thực hiện t-test hay suy luận quần thể người chơi. [NIST — Two-Sample t-Test](https://www.itl.nist.gov/div898/handbook/eda/section3/eda353.htm)

### 5.4. Kết quả thực thi của tập fixture

| Chỉ số | Giá trị | Giới hạn diễn giải |
| --- | --- | --- |
| Cặp tình huống | 64 | Tập seed cố định |
| A đạt | 14/64 = 21,875% | Không phải tỷ lệ người chơi |
| B đạt | 55/64 = 85,9375% | Cùng mô hình và mưa |
| Chỉ B đạt | 41 | Giữ các seed để kiểm tra |
| Chỉ A đạt | 0 | Không thấy đảo chiều trong tập này |
| Hiệu hoàn thành | 0,640625 | 64,0625 **điểm phần trăm** |
| Cả hai đạt | 14 cặp | Mẫu số thời gian có điều kiện |
| Hiệu thời gian trung bình trên 14 cặp | Khoảng −3,2143 tick | Không đại diện mọi lượt |

Không so trung bình thời gian của 14 lượt A đạt với 55 lượt B đạt rồi gọi đó là hiệu trên cùng mức khó. Hai tập thành công khác thành phần.

Mã kiểm tra thêm seed 0–255 cho một số bất biến. Đây là kiểm tra hữu hạn, không phải chứng minh bao phủ mọi tình huống hay mọi luật game.

## 6. Chơi thử: lập mẫu số trước khi nhận kết quả

### 6.1. Registry và terminal là hai bảng

Trong một nghiên cứu được người chơi chấp thuận, bảng đăng ký có thể lưu mã nội bộ, build, nhóm kinh nghiệm xác định trước và điều kiện nhiệm vụ. Kết quả tham chiếu mã đó. Không cần tên thật, email hay dữ liệu nhạy cảm chỉ để đếm nhiệm vụ khu vườn. Chọn thời hạn giữ, quyền truy cập và cách rút lại theo bối cảnh; mã giả không tự làm dữ liệu vô danh.

Mọi mã trong chương trình đều hư cấu, chỉ nằm trong bộ nhớ.

| Dữ liệu | Hợp đồng |
| --- | --- |
| `enrolled: id,build,stratum` | Mỗi mã một lần, một build và một nhóm kinh nghiệm |
| `results: id,outcome,elapsedSec` | ID đã đăng ký, terminal và thời gian hợp lệ |
| Kết quả gửi lại nguyên vẹn | Đếm một terminal, tăng số bản trùng |
| Cùng ID nhưng terminal mâu thuẫn | Từ chối phân tích, không chọn bản thuận lợi |
| ID đăng ký chưa có kết quả | Giữ `missing`, không biến mất khỏi mẫu số |

Registry giúp tìm lượt bị mất mà chỉ một bảng kết quả không thể chỉ ra. Tuy vậy, tính duy nhất của ID trong mảng không chứng minh mỗi ID là một người khác nhau hoặc người đó chỉ thử một lần; điều ấy thuộc quy trình nghiên cứu và hệ thống nguồn.

### 6.2. Không gộp mọi loại “chưa thành công”

Fixture dùng deadline 120 giây của một đồng hồ nhiệm vụ đã định. Chương trình không đọc đồng hồ engine, chỉ xác thực đầu vào.

| `outcome` | Ý nghĩa | Thời gian hợp lệ |
| --- | --- | --- |
| `unaided` | Đạt trước/đúng hạn, không có gợi ý lời giải | 0–120 giây |
| `assisted` | Đạt với gợi ý lời giải | 0–120 giây |
| `timeout` | Quan sát đến hết hạn nhưng chưa đạt | Đúng 120 giây |
| `stopped` | Dừng tự nguyện | 0–120 giây |
| `technical` | Lỗi kỹ thuật, kết quả nhiệm vụ chưa xác định | 0–120 giây |
| `missing` | Không nhận được terminal | Không bịa thời gian |

`recordedUnaidedRate = unaided / n đăng ký` là tỷ lệ **đạt không gợi ý đã ghi nhận trên toàn bộ lượt đăng ký**. Khi có missing/technical, không gọi nó là tỷ lệ năng lực của người chơi. Mã đánh dấu `INCOMPLETE` và không chuẩn hóa nhóm đó như thể đã đủ quan sát.

`stopped` không có nghĩa là “không biết chơi”. Dù giữ nó trong mẫu số tỷ lệ ghi nhận, phải báo riêng số dừng, tôn trọng quyền dừng và không ép tiếp tục để làm đẹp bảng. Nếu cần một ước lượng khác, định nghĩa trước rồi báo thêm, không đổi tên chỉ số sau khi xem số.

### 6.3. Phạm vi đồng hồ và cơ hội thực hiện

Trong bản build thật cần biết:

- Màn và asset sẵn sàng từ lúc nào?
- UI đã trình bày hướng dẫn cần thiết chưa?
- Đồng hồ dùng thời gian thực, simulation hay thời gian không pause?
- Có overlay che nhiệm vụ hoặc thiết bị điều khiển bị ngắt không?
- Có lưu cấu hình, mode, bản đồ và các điều kiện cần cho câu hỏi không?
- Mất kết nối bộ thu có phân biệt được với dừng tự nguyện không?

Sự kiện được gửi tới UI chưa chứng minh người chơi đã thấy. Xác nhận UI đã trình bày cũng chưa chứng minh họ đã hiểu. Đo thời gian, kết quả nhiệm vụ, thao tác và lời giải thích tự nguyện qua các kênh riêng.

Không nên đặt câu hỏi dẫn dắt như “biển mới có rõ hơn không?” ngay sau khi bảo người tham gia rằng B là bản cải tiến. Hãy hỏi họ định làm gì, tìm thông tin nào và điều gì khiến họ chọn hướng đó.

### 6.4. Chia khối và thứ tự

Nếu kinh nghiệm có thể ảnh hưởng kết quả, xác định nhóm trước rồi cân nhắc phân bổ build ngẫu nhiên trong từng khối khi thiết kế cho phép. NIST mô tả blocking là cách kiểm soát những nguồn biến thiên quan trọng. Đây là nguyên tắc thiết kế, không phải phép sửa thần kỳ cho dữ liệu thu lệch. [NIST — Randomized block designs](https://www.itl.nist.gov/div898/handbook/pri/section3/pri332.htm)

Phân biệt ba cách ghép:

- **Cùng người thử hai build:** có quan hệ cặp, nhưng có học, mệt và ảnh hưởng thứ tự; cân nhắc counterbalance, không gọi lượt thứ hai là first exposure.
- **Hai nhóm khác nhau:** tránh một phần học chéo nhưng có thể khác kinh nghiệm, thiết bị hoặc tuyển chọn.
- **Mô phỏng cùng seed:** ghép tình huống ngoại sinh, không ghép con người và không xử lý được tác động học.

Chọn cách theo câu hỏi, ghi giới hạn trước khi chạy. Với dữ liệu quan sát không phân bổ ngẫu nhiên, không gọi tương quan là tác động nhân quả.

## 7. Khi tỷ lệ chung đảo chiều so với từng nhóm

### 7.1. Một fixture độc lập: tìm trạm nước không cần gợi ý

Ca này **khác** mô phỏng luống cây. A/B là nhãn hai build của nhiệm vụ tìm trạm; không có ánh xạ từ `yieldUnits` tới xác suất tìm trạm. Không dùng kết quả phần 5 để giải thích số liệu này.

Mỗi mã hư cấu xuất hiện một lần, chỉ thuộc một build. Trong bốn ô chính, mọi lượt không đạt không gợi ý đều là timeout; không có assisted/stopped/technical/missing.

| Nhóm trước phép thử | A đạt / đăng ký | Tỷ lệ A | B đạt / đăng ký | Tỷ lệ B |
| --- | --- | --- | --- | --- |
| Người mới, `newcomer` | 8/20 | 40% | 45/100 | 45% |
| Người quay lại, `returning` | 90/100 | 90% | 19/20 | 95% |
| Tổng | 98/120 | 81,6667% | 64/120 | 53,3333% |

B cao hơn 5 điểm phần trăm trong mỗi nhóm. Nhưng A có 20/120 người mới, B có 100/120. Hai tổng cùng 120 không tạo cùng thành phần kinh nghiệm.

Phép gộp không sai số học; nó mô tả hai hỗn hợp khác nhau. Lỗi là chuyển nó thành câu “A tốt hơn cho cùng quần thể” mà không kiểm tra thành phần.

### 7.2. Hỗn hợp mục tiêu chung

Giả sử **chỉ để minh họa**, chọn 50% người mới, 50% quay lại:

- A: `0,5 × 0,40 + 0,5 × 0,90 = 0,65`.
- B: `0,5 × 0,45 + 0,5 × 0,95 = 0,70`.
- B−A = 0,05, tức 5 điểm phần trăm.

Hỗn hợp này không phải traffic hiện tại, dự báo doanh số hay cơ cấu cộng đồng thật. Trong thực tế phải chọn và giải thích trọng số theo mục tiêu trước khi dùng để quyết định.

Nếu một build không có quan sát ở nhóm có trọng số dương, mã trả `NOT_ESTIMABLE`. Không âm thầm phân bổ trọng số sang nhóm còn lại. Nếu nhóm có missing hoặc technical, cũng chưa chuẩn hóa như thể đã quan sát đủ.

### 7.3. Điều bảng không nói

Bảng không cho biết cách tuyển/chia build của một nghiên cứu thật, sai số đo, độ bất định, cỡ mẫu cần thiết, cảm nhận rõ ràng, kết quả trên thiết bị khác hay quan hệ nhân quả.

Với dữ liệu thật cần phương pháp bất định phù hợp với thiết kế và đơn vị độc lập. Khoảng Wilson là một tham khảo cho tỷ lệ nhị thức theo giả định phù hợp; không phải cách biến mọi sự kiện lặp thành mẫu độc lập hoặc suy khoảng của hiệu hai tỷ lệ chỉ bằng trừ đầu mút. Bài không tính kiểm định hoặc khoảng tin cậy. [NIST — Confidence intervals for proportions](https://www.itl.nist.gov/div898/handbook/prc/section2/prc241.htm)

Kể cả khi phân tích chuyên sâu hơn được thêm, vẫn giữ bảng đếm, thời hạn và quy tắc bao phủ. Một giá trị p không thay mẫu số.

## 8. Sản phẩm mẫu: bộ đối chiếu cấu hình và dữ liệu độc lập

**Đầu vào cụ thể:** Hai snapshot A/B ở mục 3, 64 seed 0–63 và bốn ô đăng ký/kết quả hư cấu ở mục 7. Hai bộ dữ liệu được chạy trong hai nhánh riêng: lượng nước không được dùng để giải thích xác suất tìm trạm.

**Sản phẩm đầu-cuối:** Một chương trình Node.js tự chứa biên dịch cấu hình, tạo băng mưa bất biến, chạy từng cặp A/B, phân loại terminal theo registry, tính tỷ lệ theo nhóm và hỗn hợp minh họa, rồi in JSON ở mục 8.1. Giữ nguyên khối gốc thì bộ assertion in `checks=1599`; kết quả này kiểm chứng hợp đồng đã mã hóa, không phải số người đã thử.

**Nghiệm thu và ngoại lệ:** Mô phỏng phải trả A=14/64, B=55/64 và giữ cả lượt chưa đạt. Fixture độc lập phải giữ A=98/120, B=64/120 ở tỷ lệ gộp, đồng thời cho A=65%, B=70% dưới trọng số 50/50. Terminal mâu thuẫn bị từ chối; thiếu nhóm có trọng số dương trả NOT_ESTIMABLE thay vì đổi mẫu số. Những lựa chọn thiết kế và đánh đổi của sản phẩm được phân tích riêng ở mục 9.4.

Dùng Node.js có module chuẩn `node:assert/strict`. Lưu khối JavaScript UTF-8 rồi chạy `node ten-file.js` trong môi trường thực hành.

Chương trình không tải thư viện ngoài, không gửi mạng, không ghi file. Nó giữ mô phỏng và fixture chơi thử độc lập, từ chối dữ liệu sai, đếm terminal trùng nguyên vẹn một lần và giữ các lượt thiếu trong registry.

Đây không phải thư viện triển khai sản phẩm: dữ liệu từ engine hoặc file lớn cần lớp parse, giới hạn kích thước và xác thực riêng. Mã nhận object dữ liệu thuần trong bộ nhớ, không xác thực danh tính, không thực hiện hòa giải terminal hay lưu bền.

```javascript
"use strict";
const assert = require("node:assert/strict");
let checks = 0;
function ok(x) { checks++; assert.ok(x); }
function eq(a, b) { checks++; assert.deepEqual(a, b); }
function near(a, b, e = 1e-10) { ok(Math.abs(a - b) <= e); }
function rejects(f) { checks++; assert.throws(f); }
function integer(x, lo, hi, label) {
  if (!Number.isSafeInteger(x) || x < lo || x > hi) {
    throw Error("invalid " + label);
  }
}
function textId(x) {
  if (typeof x !== "string" || !/^[a-zA-Z0-9_-]{1,64}$/.test(x)) {
    throw Error("invalid id");
  }
}
function exactKeys(x, names) {
  if (!x || typeof x !== "object" || Array.isArray(x) ||
      Object.getPrototypeOf(x) !== Object.prototype) throw Error("object");
  if (Object.keys(x).sort().join("|") !== [...names].sort().join("|")) {
    throw Error("keys");
  }
}
const CFG_KEYS = ["id", "yieldUnits", "costUnits", "cooldownTicks",
  "energyUnits", "goalUnits", "horizonTicks"];
function compile(row) {
  exactKeys(row, CFG_KEYS);
  textId(row.id);
  integer(row.yieldUnits, 1, 100, "yieldUnits");
  integer(row.costUnits, 1, 100, "costUnits");
  integer(row.cooldownTicks, 1, 1000, "cooldownTicks");
  integer(row.energyUnits, 0, 10000, "energyUnits");
  integer(row.goalUnits, 1, 10000, "goalUnits");
  integer(row.horizonTicks, 1, 1000, "horizonTicks");
  return Object.freeze(Object.fromEntries(CFG_KEYS.map(k => [k, row[k]])));
}
const MODEL_VERSION = "bed-model-v1";
const RNG_VERSION = "lcg32-highbyte-v1";
function rainTape(seed, n) {
  integer(seed, 0, 0xffffffff, "seed");
  integer(n, 1, 1000, "tape length");
  let state = seed >>> 0;
  const tape = [];
  for (let t = 0; t < n; t++) {
    state = (Math.imul(1664525, state) + 1013904223) >>> 0;
    tape.push((state >>> 24) % 4 === 0 ? 2 : 0);
  }
  return Object.freeze(tape);
}
function run(row, tape) {
  const c = compile(row);
  if (!Array.isArray(tape) || tape.length !== c.horizonTicks) {
    throw Error("tape length");
  }
  for (const rain of tape) integer(rain, 0, 2, "rain");
  let water = 0, energy = c.energyUnits, nextReady = 0;
  let actions = 0, wasted = 0;
  for (let t = 0; t < c.horizonTicks; t++) {
    const rain = Math.min(tape[t], c.goalUnits - water);
    water += rain;
    wasted += tape[t] - rain;
    if (water < c.goalUnits && t >= nextReady && energy >= c.costUnits) {
      const useful = Math.min(c.yieldUnits, c.goalUnits - water);
      water += useful;
      wasted += c.yieldUnits - useful;
      energy -= c.costUnits;
      actions++;
      nextReady = t + c.cooldownTicks;
    }
    if (water === c.goalUnits) {
      return Object.freeze({done: true, elapsedTicks: t + 1,
        water, actions, spent: c.energyUnits - energy, wasted});
    }
  }
  return Object.freeze({done: false, elapsedTicks: null,
    water, actions, spent: c.energyUnits - energy, wasted});
}
function pairRuns(aRow, bRow, seeds) {
  const a = compile(aRow), b = compile(bRow);
  for (const k of CFG_KEYS.filter(k => k !== "id" && k !== "yieldUnits")) {
    if (a[k] !== b[k]) throw Error("more than yield changed: " + k);
  }
  if (a.id === b.id) throw Error("build IDs must differ");
  if (!Array.isArray(seeds) || seeds.length < 1 || seeds.length > 256) {
    throw Error("seed count");
  }
  const seen = new Set();
  for (const seed of seeds) {
    integer(seed, 0, 0xffffffff, "seed");
    if (seen.has(seed)) throw Error("duplicate seed");
    seen.add(seed);
  }
  const pairs = seeds.map(seed => {
    const tape = rainTape(seed, a.horizonTicks);
    return Object.freeze({seed, a: run(a, tape), b: run(b, tape)});
  });
  let aDone = 0, bDone = 0, bOnly = 0, aOnly = 0;
  let bothDone = 0, timeDeltaSum = 0;
  for (const p of pairs) {
    aDone += Number(p.a.done);
    bDone += Number(p.b.done);
    bOnly += Number(!p.a.done && p.b.done);
    aOnly += Number(p.a.done && !p.b.done);
    if (p.a.done && p.b.done) {
      bothDone++;
      timeDeltaSum += p.b.elapsedTicks - p.a.elapsedTicks;
    }
  }
  return Object.freeze({
    kind: "simulation", modelVersion: MODEL_VERSION, rngVersion: RNG_VERSION,
    configs: Object.freeze([a, b]), pairs: Object.freeze(pairs),
    summary: Object.freeze({n: pairs.length, aDone, bDone, bOnly, aOnly,
      completionDelta: (bDone - aDone) / pairs.length, bothDone,
      meanTimeDeltaBothDone: bothDone ? timeDeltaSum / bothDone : null})
  });
}
const OUTCOMES = ["unaided", "assisted", "timeout", "stopped", "technical"];
const STRATA = ["newcomer", "returning"];
const BUILDS = ["A", "B"];
function makeGroup() {
  return {n: 0, unaided: 0, assisted: 0, timeout: 0,
    stopped: 0, technical: 0, missing: 0};
}
function analyze(enrolled, results, deadlineSec = 120) {
  integer(deadlineSec, 1, 3600, "deadlineSec");
  if (!Array.isArray(enrolled) || !Array.isArray(results) ||
      enrolled.length > 4096 || results.length > 8192) throw Error("size");
  const registry = new Map();
  for (const e of enrolled) {
    exactKeys(e, ["id", "build", "stratum"]);
    textId(e.id);
    if (!BUILDS.includes(e.build) || !STRATA.includes(e.stratum) ||
        registry.has(e.id)) throw Error("enrollment");
    registry.set(e.id, Object.freeze({...e}));
  }
  const terminal = new Map();
  let duplicates = 0;
  for (const r of results) {
    exactKeys(r, ["id", "outcome", "elapsedSec"]);
    textId(r.id);
    if (!registry.has(r.id) || !OUTCOMES.includes(r.outcome)) {
      throw Error("unregistered/outcome");
    }
    if (!Number.isFinite(r.elapsedSec) || r.elapsedSec < 0 ||
        r.elapsedSec > deadlineSec) throw Error("elapsed");
    if (r.outcome === "timeout" && r.elapsedSec !== deadlineSec) {
      throw Error("timeout not at deadline");
    }
    const prior = terminal.get(r.id);
    if (prior) {
      if (prior.outcome !== r.outcome || prior.elapsedSec !== r.elapsedSec) {
        throw Error("conflicting terminal");
      }
      duplicates++;
    } else terminal.set(r.id, Object.freeze({...r}));
  }
  const groups = Object.fromEntries(BUILDS.map(b => [b,
    Object.fromEntries(STRATA.map(s => [s, makeGroup()]))]));
  for (const e of registry.values()) {
    const g = groups[e.build][e.stratum];
    g.n++;
    const r = terminal.get(e.id);
    g[r ? r.outcome : "missing"]++;
  }
  function finish(g) {
    const accounted = OUTCOMES.reduce((n, k) => n + g[k], g.missing);
    if (accounted !== g.n) throw Error("internal accounting");
    return Object.freeze({...g,
      recordedUnaidedRate: g.n ? g.unaided / g.n : null,
      dataStatus: !g.n ? "NO_DATA" :
        (g.missing || g.technical ? "INCOMPLETE" : "OBSERVED")});
  }
  const byBuild = {};
  for (const b of BUILDS) {
    const total = makeGroup();
    for (const s of STRATA) {
      for (const k of Object.keys(total)) total[k] += groups[b][s][k];
      groups[b][s] = finish(groups[b][s]);
    }
    byBuild[b] = finish(total);
    Object.freeze(groups[b]);
  }
  return Object.freeze({kind: "synthetic_fixture", deadlineSec, duplicates,
    groups: Object.freeze(groups), byBuild: Object.freeze(byBuild)});
}
function standardized(report, build, weights) {
  if (!BUILDS.includes(build)) throw Error("build");
  exactKeys(weights, STRATA);
  let sum = 0;
  for (const s of STRATA) {
    const w = weights[s];
    if (!Number.isFinite(w) || w < 0 || w > 1) throw Error("weight");
    sum += w;
  }
  if (Math.abs(sum - 1) > 1e-12) throw Error("weights sum");
  let value = 0;
  for (const s of STRATA) {
    if (!weights[s]) continue;
    const g = report.groups[build][s];
    if (!g.n || g.dataStatus !== "OBSERVED") {
      return Object.freeze({status: "NOT_ESTIMABLE", value: null});
    }
    value += weights[s] * g.recordedUnaidedRate;
  }
  return Object.freeze({status: "DESCRIPTIVE", value});
}
function syntheticFixture(spec) {
  const enrolled = [], results = [];
  for (const [build, stratum, n, unaided] of spec) {
    if (!BUILDS.includes(build) || !STRATA.includes(stratum)) throw Error("group");
    integer(n, 0, 4096, "n");
    integer(unaided, 0, n, "unaided");
    for (let i = 0; i < n; i++) {
      const id = build + "_" + stratum + "_" + i;
      enrolled.push({id, build, stratum});
      results.push({id, outcome: i < unaided ? "unaided" : "timeout",
        elapsedSec: i < unaided ? 60 : 120});
    }
  }
  return {enrolled, results};
}
const A = compile({id: "A", yieldUnits: 4, costUnits: 2, cooldownTicks: 3,
  energyUnits: 16, goalUnits: 48, horizonTicks: 24});
const B = compile({...A, id: "B", yieldUnits: 5});
const seedIds = Array.from({length: 64}, (_, i) => i);
const paired = pairRuns(A, B, seedIds);
eq(rainTape(0, 24), rainTape(0, 24));
ok(Object.isFrozen(A) && Object.isFrozen(paired.pairs));
eq(run(A, Array(24).fill(0)),
  {done: false, elapsedTicks: null, water: 32, actions: 8, spent: 16, wasted: 0});
eq(run(B, Array(24).fill(0)),
  {done: false, elapsedTicks: null, water: 40, actions: 8, spent: 16, wasted: 0});
for (const p of paired.pairs) {
  for (const r of [p.a, p.b]) {
    ok(r.water >= 0 && r.water <= 48);
    ok(r.spent >= 0 && r.spent <= 16);
    eq(r.spent, r.actions * 2);
    ok(r.done ? r.elapsedTicks >= 1 && r.elapsedTicks <= 24 :
      r.elapsedTicks === null);
  }
  if (p.a.done) {
    ok(p.b.done);
    ok(p.b.elapsedTicks <= p.a.elapsedTicks);
  }
}
for (let seed = 0; seed < 256; seed++) {
  const t = rainTape(seed, 24), ar = run(A, t), br = run(B, t);
  eq(t, rainTape(seed, 24));
  ok(!ar.done || br.done);
  ok(!ar.done || br.elapsedTicks <= ar.elapsedTicks);
  eq(run(A, t), ar);
}
eq(pairRuns(A, B, [...seedIds].reverse()).summary, paired.summary);
rejects(() => compile({...A, yieldUnits: "4"}));
rejects(() => compile({...A, mystery: 3}));
rejects(() => compile({...A, cooldownTicks: 0}));
rejects(() => run(A, Array(23).fill(0)));
rejects(() => run(A, [...Array(23).fill(0), NaN]));
rejects(() => pairRuns(A, {...B, costUnits: 3}, [1]));
rejects(() => pairRuns(A, B, [1, 1]));
rejects(() => pairRuns(A, B, []));
const fixture = syntheticFixture([
  ["A", "newcomer", 20, 8], ["A", "returning", 100, 90],
  ["B", "newcomer", 100, 45], ["B", "returning", 20, 19]
]);
const report = analyze(fixture.enrolled, fixture.results);
near(report.byBuild.A.recordedUnaidedRate, 98 / 120);
near(report.byBuild.B.recordedUnaidedRate, 64 / 120);
for (const s of STRATA) {
  near(report.groups.B[s].recordedUnaidedRate -
    report.groups.A[s].recordedUnaidedRate, 0.05);
}
const weights = {newcomer: 0.5, returning: 0.5};
near(standardized(report, "A", weights).value, 0.65);
near(standardized(report, "B", weights).value, 0.70);
eq(analyze([...fixture.enrolled].reverse(), [...fixture.results].reverse()), report);
const duplicated = analyze(fixture.enrolled,
  [...fixture.results, fixture.results[0]]);
eq(duplicated.byBuild, report.byBuild);
eq(duplicated.duplicates, 1);
rejects(() => analyze([...fixture.enrolled, fixture.enrolled[0]], fixture.results));
rejects(() => analyze(fixture.enrolled, [...fixture.results,
  {...fixture.results[0], outcome: "timeout", elapsedSec: 120}]));
rejects(() => analyze(fixture.enrolled, [{id: "unknown",
  outcome: "timeout", elapsedSec: 120}]));
rejects(() => analyze(fixture.enrolled, [{...fixture.results[0],
  elapsedSec: 121}]));
rejects(() => analyze(fixture.enrolled, [{...fixture.results[0],
  outcome: "timeout", elapsedSec: 119}]));
rejects(() => standardized(report, "A", {newcomer: 0.7, returning: 0.7}));
const partialEnrollment = [
  {id: "s1", build: "A", stratum: "newcomer"},
  {id: "s2", build: "A", stratum: "newcomer"},
  {id: "s3", build: "A", stratum: "newcomer"}
];
const partial = analyze(partialEnrollment, [
  {id: "s1", outcome: "unaided", elapsedSec: 60},
  {id: "s2", outcome: "stopped", elapsedSec: 30}
]);
eq(partial.byBuild.A.n, 3);
eq(partial.byBuild.A.missing, 1);
eq(partial.byBuild.A.stopped, 1);
near(partial.byBuild.A.recordedUnaidedRate, 1 / 3);
eq(standardized(partial, "A", weights),
  {status: "NOT_ESTIMABLE", value: null});
const empty = analyze([], []);
eq(empty.byBuild.A.recordedUnaidedRate, null);
eq(standardized(empty, "A", weights).status, "NOT_ESTIMABLE");
const output = {
  simulation: paired.summary,
  syntheticPlaytest: {
    A: {unaided: report.byBuild.A.unaided, n: report.byBuild.A.n,
      pooled: report.byBuild.A.recordedUnaidedRate,
      commonMix: standardized(report, "A", weights).value},
    B: {unaided: report.byBuild.B.unaided, n: report.byBuild.B.n,
      pooled: report.byBuild.B.recordedUnaidedRate,
      commonMix: standardized(report, "B", weights).value}
  },
  evidence: "model-and-synthetic-data-only"
};
console.log(JSON.stringify(output, null, 2));
console.log("checks=" + checks);

```

### 8.1. Đầu ra đối chiếu

```json
{
  "simulation": {
    "n": 64,
    "aDone": 14,
    "bDone": 55,
    "bOnly": 41,
    "aOnly": 0,
    "completionDelta": 0.640625,
    "bothDone": 14,
    "meanTimeDeltaBothDone": -3.2142857142857144
  },
  "syntheticPlaytest": {
    "A": {
      "unaided": 98,
      "n": 120,
      "pooled": 0.8166666666666667,
      "commonMix": 0.65
    },
    "B": {
      "unaided": 64,
      "n": 120,
      "pooled": 0.5333333333333333,
      "commonMix": 0.7
    }
  },
  "evidence": "model-and-synthetic-data-only"
}
```

Dòng cuối khối gốc là `checks=1599`. Khi thêm assertion, con số đổi; không dùng số lượng kiểm tra như bằng chứng thay cho các trường hợp và hợp đồng đã được kiểm tra.

### 8.2. Các nhánh sai đầu vào có chủ đích

| Đầu vào | Hành vi | Vì sao |
| --- | --- | --- |
| `yieldUnits: "4"` | Từ chối | Không tự chuyển kiểu |
| Trường cấu hình lạ | Từ chối | Bắt lỗi tên và kỳ vọng sai schema |
| Cooldown bằng 0 | Từ chối | Không có chính sách nhiều hành động/tick |
| Băng mưa thiếu tick hoặc có `NaN` | Từ chối trước chạy | Không mặc định dữ liệu thiếu thành 0 |
| Đổi cả giá và lượng nước | `pairRuns` từ chối | Phép so sánh này khóa đúng một tham số |
| Seed trùng | Từ chối | Không vô tình tăng trọng số một tình huống |
| Terminal chưa đăng ký | Từ chối | Kết quả không được tự tạo mẫu số |
| Terminal trùng nguyên vẹn | Đếm một lần | Retry giao thông điệp không là mẫu mới |
| Terminal trùng mâu thuẫn | Từ chối | Không chọn hàng thuận lợi |
| Timeout tại 119 trong cửa sổ 120 | Từ chối | Không khớp định nghĩa hết giờ |
| Nhóm trọng số dương không có mẫu | `NOT_ESTIMABLE` | Không bịa nhóm còn thiếu |
| Missing/technical trong nhóm | `INCOMPLETE`, không chuẩn hóa | Chưa có cơ sở coi quan sát đầy đủ |

Đây là kiểm tra dữ liệu, không phải cách loại người chơi để tăng tỷ lệ. Không chuyển stopped thành timeout hay xóa người có kết quả thấp vì họ làm bảng khó nhìn.

## 9. Nối bảng, mã và engine

### 9.1. Cổng cấu hình

Không dùng bảng đang sửa như nguồn thay đổi trực tiếp giữa tick:

1. Xuất một snapshot.
2. Parse kiểu, kiểm tra miền và bất biến liên trường.
3. Gắn version và lý do thay đổi.
4. Nạp ở đầu lượt hoặc ranh giới được thiết kế.
5. In cấu hình đã biên dịch trong debug view.
6. Nạp lỗi thì giữ bản hợp lệ cũ hoặc từ chối bắt đầu, không ghép nửa A nửa B.

Có thể dùng resource/asset dữ liệu của engine. Điều bắt buộc là người thiết kế và lập trình cùng biết giá trị nào thực sự điều khiển simulation. Giá trị runtime không khớp bảng là lỗi tích hợp trước khi là vấn đề cân bằng.

### 9.2. Cổng telemetry

Bộ chuyển đổi từ game cần tạo attempt trước khi bắt đầu, chụp build/mode/scenario, ghi terminal từ nơi có thẩm quyền, phân biệt giao lại với lượt mới, giữ các lượt đang chạy và gắn schema.

Hai định nghĩa unaided khác nhau không được gộp chỉ vì cột cùng tên. Nếu terminal mâu thuẫn, cách ly và điều tra nguồn thay vì chọn giá trị mới nhất mà chưa có hợp đồng.

Chương trình không thực hiện backend bền, xác thực, đồng hồ phân tán, handshake snapshot–subscription hay crash recovery. ID duy nhất trong mảng không bảo đảm tính duy nhất của người thật. Mã `kind:"synthetic_fixture"` cũng cố ý ngăn hiểu nhầm rằng mẫu phân tích này đã được nối vào telemetry sản phẩm.

### 9.3. Cổng hiệu năng và trải nghiệm

Số vòng lặp/assertion không phải mili giây CPU. Nếu thay đổi làm phát thêm hiệu ứng hoặc cập nhật UI nhiều hơn, cần đo build trên nền tảng đích.

Godot Profiler cho phép xem thời gian và phạm vi cập nhật; profiling có chi phí. Unity Profiler cho phép thu dữ liệu ứng dụng và thiết bị mục tiêu. Những công cụ đó đo hiệu năng, không tự chứng minh mức hiểu hay cảm nhận cân bằng. [Godot 4.5 — The Profiler](https://docs.godotengine.org/en/4.5/tutorials/scripting/debug/the_profiler.html), [Unity 6.0 — Profiler](https://docs.unity.com/en-us/engine/6000.0/manual/analysis/profiler)

```mermaid
flowchart TD
  A["Câu hỏi và chỉ số có phạm vi"] --> B["Bảng có đơn vị và phiên bản"]
  B --> C{"Schema và bất biến hợp lệ?"}
  C -- "Không" --> D["Sửa đầu vào, chưa so sánh"]
  C -- "Có" --> E["Tình huống cố định và mô phỏng ghép cặp"]
  E --> F["Giữ cả đạt, chưa đạt và ngoại lệ"]
  F --> G["Xác minh cấu hình, UI và đo build thật"]
  G --> H["Chơi thử tự nguyện theo kế hoạch"]
  H --> I{"Registry, terminal và nhóm đủ rõ?"}
  I -- "Chưa" --> J["Báo thiếu bằng chứng, điều tra"]
  I -- "Rõ" --> K["Báo đếm, nhóm, hỗn hợp và giới hạn"]
  K --> L["Quyết định có điều kiện, bước thử tiếp"]
```

Bài chỉ thực thi phần mô hình, dữ liệu tổng hợp và phép tính trong bộ nhớ; không thực hiện kiểm tra build thật hay chơi thử với người. Sơ đồ là quy trình đề xuất để học, không phải nhật ký hành động đã hoàn thành.

### 9.4. Vì sao chọn các thiết kế của ví dụ?

**Băng mưa bất biến:** tách tình huống ngoại sinh khỏi lượng RNG mà hành động tiêu thụ. Đánh đổi là không biểu diễn thời tiết có phản ứng với chính người chơi; nếu game cần phản ứng đó, phải khai báo một mô hình khác.

**Cấu hình biên dịch và bất biến:** tránh chỉnh một trường sau khi chạy một nửa lượt. Đánh đổi là người học cần tạo snapshot mới thay vì sửa object đang chạy, nhưng lịch sử so sánh trở nên rõ.

**Registry độc lập:** giữ được mẫu số và phát hiện terminal mất. Nó không giải quyết tự động việc đăng ký bị thiếu ngay từ nguồn; cần audit quy trình bắt đầu lượt.

**Từ chối terminal mâu thuẫn:** không đoán cái nào đúng trong hàm thống kê. Đánh đổi là cần điều tra trước khi có báo cáo, tốt hơn một số tổng hợp đẹp nhưng không biết nguồn.

**Không tự chuẩn hóa lại trọng số thiếu:** tránh biến 80/20 thành 100/0 mà không thông báo. Kết quả NOT_ESTIMABLE có thể bất tiện, nhưng giữ câu hỏi ban đầu nguyên vẹn.

**Giữ riêng hai ca học tập:** mô phỏng và fixture chơi thử không có cùng quan hệ nhân quả. Chúng cùng dạy quy trình bằng chứng, không cùng xác nhận một bản B sản phẩm.

## 10. Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân có thể | Cách sửa cụ thể |
| --- | --- | --- |
| Chạy lại khác nhưng không biết vì sao | Không giữ config/version | Chạy từ snapshot và generator phiên bản đã lưu |
| Cùng seed mà mưa A/B khác | RNG bị tiêu thụ theo nhánh | Sinh trước băng ngoại sinh hoặc khóa theo event |
| Tỷ lệ tăng sau “dọn dữ liệu” | Mẫu số chỉ còn lượt hoàn thành | So registry với terminal, báo đầy đủ các kết quả |
| 240 hàng bị gọi là 240 người | Retry bị đếm như mẫu | Dedup theo attempt, từ chối payload xung đột |
| Từng nhóm tăng nhưng tổng giảm | Hỗn hợp nhóm khác nhau | Báo số đếm theo nhóm và trọng số chung có giải thích |
| B có trung bình thời gian cao hơn dù đạt nhiều hơn | Tập thành công khác thành phần | Báo hiệu trên cặp cùng đạt và mẫu số |
| Không có dữ liệu thành 0% | Gộp 0/0 với 0/n | Dùng null/NO_DATA/NOT_ESTIMABLE |
| Timeout A=90, B=120 | Cửa sổ khác nhau | Gắn deadline vào hợp đồng, không gộp trực tiếp |
| Người dừng bị gọi là không biết chơi | Trạng thái đo biến thành đánh giá con người | Giữ stopped riêng, tôn trọng quyền dừng |
| Remap bị tính là gợi ý giải câu đố | Trộn hai loại hỗ trợ | Định nghĩa assisted theo nhiệm vụ |
| 10.000 seed bị gọi là người thử | Nhầm nguồn bằng chứng | Gắn kind, đơn vị và giả định |
| Đổi một ô mà runtime thay nhiều thứ | Nạp sai trường/đơn vị hoặc giữa tick | In snapshot config lúc bắt đầu |
| “Tăng 20%” không rõ nghĩa | Lẫn tương đối và điểm phần trăm | Ghi phân số, công thức, đơn vị |
| Chỉ số chính đổi sau khi thấy kết quả | Chọn kết quả thuận lợi | Khóa trước, đánh dấu phần khám phá riêng |
| Test qua nên game được coi công bằng | Mô hình bỏ qua nhận thức | Ghi giả định, xác minh build và trải nghiệm riêng |
| Log operation được gọi là thời gian CPU | Nhầm work với elapsed | Dùng profiler đúng thiết bị/phạm vi |
| Tổng mẫu bằng nhau nên bỏ qua nhóm | Không xem cơ cấu | Kiểm tra từng ô build × familiarity |
| Không tái hiện được ngoại lệ | Chỉ giữ trung bình | Giữ dữ kiện cần tái hiện theo quyền thu thập |

Kết luận “chưa đủ bằng chứng” có thể là kết quả đúng. Đừng thay một chỗ trống bằng một thứ hạng chắc chắn giả.

## 11. Bài thực hành

Các bài độc lập trừ khi nói dùng mã mục 8. Không dùng trạng thái đã chỉnh ở bài trước làm đầu vào ngầm. Mọi dữ liệu tự tạo.

### Bài 1 — Bảng và băng không mưa

Từ A tạo C với `id="C", yieldUnits=6`, giữ các trường khác. Dùng băng 24 số 0.

1. Tính số thao tác, nước, năng lượng và thời điểm hoàn thành.
2. Viết object đầu ra dự kiến.
3. Thêm hai assertion từ chối `cooldownTicks=0` và `yieldUnits="6"`.
4. Nêu vì sao kết quả này chưa quyết định C là thiết kế tốt.

### Bài 2 — Mẫu số không được tự nhỏ lại

Đăng ký 10 ID A-newcomer. Có 6 unaided ở giây 60, 1 assisted ở giây 80, 1 timeout ở 120, 1 stopped ở 30 và 1 chưa có terminal.

1. Tính tỷ lệ không gợi ý đã ghi nhận.
2. Báo n và sáu cột kết quả, kể cả technical/missing.
3. Báo dataStatus.
4. Phép tính 6/8 đã loại gì và đổi ý nghĩa ra sao?

Không gán kết quả giả cho lượt thiếu.

### Bài 3 — Hỗn hợp minh họa 80/20

Dùng đúng bốn ô phần 7. Chọn 80% newcomer, 20% returning.

1. Tính tỷ lệ mô tả chuẩn hóa A/B và hiệu B−A.
2. So với hỗn hợp 50/50.
3. Trong một bản sao riêng của fixture, xóa mọi mã A-returning khỏi cả `enrolled` và `results` trước khi phân tích, rồi yêu cầu 80/20. Kết quả nên là gì? Không chỉ xóa terminal, vì cách đó giữ nguyên các lượt đăng ký thành missing.
4. Vì sao tổng 120 ở mỗi build không đủ bảo đảm so sánh ngang bằng?

Không gọi trọng số minh họa là traffic thật.

### Bài 4 — Retry và terminal mâu thuẫn

Một ID `trial1` đã đăng ký A-newcomer. Terminal đầu là `{id:"trial1",outcome:"unaided",elapsedSec:60}`.

1. Gửi bản ghi đó hai lần; báo n, unaided, duplicates.
2. Thay bản thứ hai bằng timeout ở giây 120; chương trình phải làm gì?
3. Thử timeout ở 119; vì sao bị từ chối?
4. Nêu cách điều tra nguồn thật thay vì xóa tùy tiện một hàng.

### Bài 5 — Hai trung bình thành công có thể đánh lừa

Dấu `—` nghĩa là chưa đạt trong cửa sổ, không phải 0 tick.

| Seed | Tick đạt A | Tick đạt B |
| --- | --- | --- |
| 11 | 12 | 10 |
| 12 | — | 23 |
| 13 | 18 | 15 |
| 14 | — | — |

1. Tính tỷ lệ hoàn thành và hiệu.
2. Tính trung bình `B−A` trên các cặp cùng đạt.
3. Tính trung bình thời gian trên tập thành công riêng từng build.
4. Giải thích vì sao số thứ ba không bác bỏ số thứ hai.
5. Đề xuất báo cáo không che hai lượt A chưa đạt.

### Bài 6 — Viết lại thẻ phép thử

Nhóm định đổi đồng thời lượng nước, cỡ chữ và vị trí trạm; cho người quen thử A trước, người mới thử B; chỉ lưu lượt hoàn thành. Họ muốn nói “B giúp người mới tốt hơn”.

Viết lại kế hoạch có:

- Một thay đổi chính, hoặc khai báo rõ là so một gói thay đổi.
- Đơn vị, mẫu số và deadline.
- Quy tắc assisted/timeout/stopped/technical/missing.
- Nhóm kinh nghiệm và điều kiện thiết bị khi cần; không gọi lượt lặp là first exposure.
- Hai rào chắn và một xác minh config.
- Một câu kết luận khi dữ liệu thiếu.
- Không hứa cỡ mẫu chuẩn hay tác động chưa quan sát.

<details>
<summary>Gợi ý đối chiếu sáu bài</summary>

**Bài 1.** Tám thời điểm tưới là 0,3,6,9,12,15,18,21. Đạt 48 ở tick chỉ số 21, nên elapsedTicks=22. Object là `{done:true,elapsedTicks:22,water:48,actions:8,spent:16,wasted:0}`. Hai biến thể sai bị compile từ chối. Đây là kết quả của bot tưới tức thì, không chứng minh dễ hiểu, có lựa chọn tốt hoặc vui.

**Bài 2.** n=10, unaided=6, assisted=1, timeout=1, stopped=1, technical=0, missing=1. Tỷ lệ ghi nhận là 60%, trạng thái INCOMPLETE. 6/8 chỉ giữ unaided+assisted+timeout, bỏ người dừng và lượt thiếu; 75% là tỷ lệ có điều kiện trên tập khác, không là cải thiện thiết kế. Không xóa quyền dừng để tạo mẫu đẹp.

**Bài 3.** A=0,8×0,4+0,2×0,9=0,50. B=0,8×0,45+0,2×0,95=0,55. Hiệu vẫn 5 điểm phần trăm như 50/50; giá trị tuyệt đối đổi. Thiếu A-returning với trọng số dương trả NOT_ESTIMABLE, không tự đổi 80/20 thành 100/0. Cùng tổng 120 không xóa cơ cấu 20/100 và 100/20.

**Bài 4.** Gửi lặp nguyên vẹn: n=1, unaided=1, duplicates=1. Terminal mâu thuẫn gây lỗi conflicting terminal; timeout119 gây lỗi hợp đồng thời hạn. Nguồn thật cần dữ kiện gốc theo quyền thu thập, cách ly xung đột và kiểm tra nơi có thẩm quyền; không chọn hàng làm chỉ số cao. Ví dụ không cài dịch vụ hòa giải.

**Bài 5.** A 2/4=50%, B 3/4=75%; hiệu 25 điểm phần trăm. Hai hiệu chung là −2,−3, trung bình −2,5 tick. Trung bình trên tập thành công riêng A = 15, B = (10+23+15)/3 = 16. B nhận thêm tình huống khó seed 12 vào tập thành công, nên số 16 không nói B chậm hơn trên cùng tình huống. Báo bảng cặp, bOnly/aOnly và số cặp thời gian; không thay — bằng 0.

**Bài 6.** Một phương án là chỉ đổi vị trí biển chỉ trạm, giữ thông số/cỡ chữ và điều kiện khác tương đương, đơn vị một lượt đầu trong 120 giây và registry trước terminal. Xác định kinh nghiệm trước phân bổ; cân nhắc ngẫu nhiên trong khối phù hợp, giới hạn kết luận nếu không làm được. Giữ riêng mọi outcome. Rào chắn có thể là không tăng prompt che đường và không làm mất đường thao tác của thiết bị hỗ trợ. Xác minh config/level revision runtime. Kết luận thiếu: “Có X/Y terminal trong cửa sổ; chưa đủ để so sánh, cần xử lý mất quan sát trước khi quyết định.” Không ép người dừng tiếp tục.

</details>

## 12. Câu hỏi tự kiểm tra

1. Vì sao cùng seed nhưng rút RNG theo hành động chưa chắc tạo cùng điều kiện?
2. Hiệu mô phỏng 64,0625 điểm phần trăm có dự báo cùng mức tăng ở người thật không?
3. Vì sao chưa hoàn thành nên có elapsedTicks=null thay vì gán 24?
4. Registry tìm được vấn đề gì mà chỉ terminal không thể chỉ ra?
5. Tỷ lệ 98/120 của A sai số học ở đâu khi B cao hơn trong từng nhóm?
6. Khi nào không tính được hỗn hợp có trọng số dương?
7. Một nghìn sự kiện từ một phiên có là một nghìn đơn vị độc lập?
8. Assertion qua có xác nhận CPU, hiểu biết hoặc công bằng cảm nhận không?

<details>
<summary>Hướng tự giải thích</summary>

1. Nhánh khác tiêu thụ số khác, khiến cùng vị trí chuỗi gắn sự kiện khác. Tạo băng ngoại sinh trước hoặc khóa theo event.
2. Không. Chỉ là mô hình/chính sách/tập 64 băng cố định, không có người hoặc mô hình nhận thức.
3. Null biểu thị chưa quan sát thời điểm sự kiện. Gán 24 tạo thành công giả và lệch thống kê; phân tích kiểm duyệt cần phương pháp riêng.
4. Registry giữ dấu vết lượt đã bắt đầu nhưng mất terminal; chỉ bảng kết quả không biết lượt đã biến mất.
5. Không sai số học; nó mô tả hỗn hợp khác. Sai ở kết luận không điều kiện về cùng quần thể.
6. Khi nhóm thiếu quan sát hoặc chưa đủ dữ liệu theo hợp đồng. Không đổi trọng số âm thầm.
7. Không. Các sự kiện phụ thuộc cùng người/lượt/tình huống; giữ đơn vị theo thiết kế.
8. Không. Assertion chỉ kiểm tra điều đã mã hóa; profiling và kiểm tra build/trải nghiệm là bước riêng.

</details>

## 13. Checklist nghiệm thu

- [ ] Có câu hỏi cụ thể, chỉ số chính và rào chắn.
- [ ] Mọi tham số có đơn vị, miền và chủ sở hữu runtime.
- [ ] Hai config được chụp đầy đủ cùng phiên bản mô hình/generator.
- [ ] Cặp mô phỏng nhận đúng cùng tình huống ngoại sinh.
- [ ] Tập seed định trước, không bỏ lượt chưa đạt.
- [ ] Mô phỏng không bị gọi thành quan sát người chơi.
- [ ] Mẫu số từ registry, báo missing/technical/stopped riêng.
- [ ] Dedup và từ chối mâu thuẫn đã được kiểm tra.
- [ ] Báo đếm theo nhóm trước tỷ lệ gộp và trọng số.
- [ ] Thời gian có điều kiện ghi rõ số cặp.
- [ ] Giả định và điều chưa đo viết cạnh kết quả.
- [ ] Bước xác minh build hoặc thử tiếp được ghi, không hứa hiệu quả.

Checklist giúp người khác phản biện đường đi từ dữ kiện đến quyết định. Nó không là chứng nhận cân bằng hay tiếp cận.

## 14. Mẫu kết luận có thể kiểm tra lại

**Mô phỏng:**

> Trong bed-model-v1, seed 0–63 của lcg32-highbyte-v1 và bot tưới ngay khi sẵn sàng, B đạt 55/64 so với 14/64 của A. Có 41 tình huống chỉ B đạt và 0 chỉ A đạt trong tập này; hai config cùng giới hạn 16 năng lượng. Kết quả hỗ trợ dự đoán tăng khả năng đạt của mô hình, chưa kiểm tra đọc hiểu, điều khiển hoặc cảm nhận người chơi. Bước tiếp là xác minh cấu hình và thời điểm tác dụng trong build thật.

**Fixture tìm trạm độc lập:**

> Dữ liệu tổng hợp cho B cao hơn 5 điểm phần trăm trong từng nhóm. Tỷ lệ gộp B thấp hơn do thành phần kinh nghiệm khác nhau. Dưới hỗn hợp minh họa 50/50, tỷ lệ mô tả B=70%, A=65%. Không có người thật, phân bổ thực nghiệm hay phân tích nhân quả trong fixture; chưa được chọn build sản phẩm chỉ dựa trên phép tính.

Không nhập thành “B đã được chứng minh tốt hơn ở cả mô phỏng và 240 người chơi”. Không có 240 người thật và hai ca không cùng cơ chế.

Năng lực dùng bảng, mô phỏng và chơi thử không nằm ở số đồ thị. Nó nằm ở việc giữ **câu hỏi, đơn vị, dữ liệu và mức chắc chắn khớp nhau**.

## 15. Tài liệu tham khảo

Nguồn gốc dưới đây đã được mở và đối chiếu khi biên soạn. Chúng hỗ trợ phương pháp, thuật ngữ hoặc biên tích hợp; không xác nhận số liệu khu vườn, ngưỡng hay mô hình tự viết.

1. [NIST — Randomized block designs](https://www.itl.nist.gov/div898/handbook/pri/section3/pri332.htm): kiểm soát nguồn biến thiên và so sánh trong khối phù hợp.
2. [NIST — Two-Sample t-Test for Equal Means](https://www.itl.nist.gov/div898/handbook/eda/section3/eda353.htm): phân biệt ghép cặp; bài không thực hiện kiểm định.
3. [NIST — Confidence intervals for proportions](https://www.itl.nist.gov/div898/handbook/prc/section2/prc241.htm): tham khảo độ bất định theo giả định phù hợp, không áp dụng máy móc cho sự kiện lặp.
4. [Godot 4.5 — RandomNumberGenerator](https://docs.godotengine.org/en/4.5/classes/class_randomnumbergenerator.html): seed/state và giới hạn phụ thuộc thuật toán.
5. [Godot 4.5 — The Profiler](https://docs.godotengine.org/en/4.5/tutorials/scripting/debug/the_profiler.html): dữ liệu profiling, phạm vi và chi phí đo.
6. [Unity 6.0 — Profiler](https://docs.unity.com/en-us/engine/6000.0/manual/analysis/profiler): kiểm tra ứng dụng trên thiết bị đích; đọc phiên bản khớp dự án.
7. [RFC 4180 — Common Format and MIME Type for CSV Files](https://www.rfc-editor.org/info/rfc4180/): quy ước CSV phổ biến, không thay schema/kiểu số/encoding đã thỏa thuận.
