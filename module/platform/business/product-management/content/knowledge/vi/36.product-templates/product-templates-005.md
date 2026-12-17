# Viết kế hoạch thử nghiệm với chỉ số chính, ngưỡng bảo vệ, thời hạn và quy tắc dừng

> **Trọng tâm bài học:** Viết một kế hoạch nối được quyết định sản phẩm với chỉ số chính, ngưỡng bảo vệ, thời hạn và hành động khi dữ liệu bất thường. **Nguyên tắc cốt lõi:** Chốt cách đo và quy tắc trước lần chạy mới; không lấy lợi ích để bù vi phạm an toàn, không gộp các vòng thử độc lập và không biến bản đề xuất thành phê duyệt triển khai.

## Mục tiêu học tập

- Thiết kế hợp đồng đo nêu đủ tử số, mẫu số, đơn vị phân tích, mốc bắt đầu và cửa sổ 60 giây.
- Phân biệt chỉ số chính, ngưỡng bảo vệ và kiểm tra chất lượng dữ liệu để đặt đúng thứ tự quyết định.
- Tính chênh lệch hai tỷ lệ độc lập và khoảng tin cậy 95% xấp xỉ từ dữ kiện đợt B.
- Phát hiện sai lệch phân nhóm, lọc mẫu sau phân nhóm và đếm trùng khi người chơi thử lại.
- Soạn lịch thử, bảng dừng/mở lại và bản nháp khuyến nghị có giới hạn bằng chứng, không tự nhận đã được phê duyệt.

Một kế hoạch thử nghiệm tốt không chỉ trả lời “đo gì?”. Nó phải cho phép hai người đọc cùng dữ liệu và đưa ra cùng một hành động: tiếp tục thu thập, điều tra chất lượng dữ liệu, dừng vì rủi ro hay đề nghị mở rộng. Điều này đặc biệt quan trọng trong quản lý sản phẩm: một thay đổi có thể làm chỉ số chính tốt lên nhưng vẫn không đáng ra mắt vì gây hại ở một khía cạnh khác.

Trong bài này, người học xây dựng biểu mẫu kế hoạch thử nghiệm phục vụ quyết định sản phẩm, từ giả thuyết về vấn đề của người dùng đến cách đo, thời hạn và quy tắc hành động. Tình huống xuyên suốt là `quyet-dinh-ra-mat`: có nên mở rộng giao diện nhận thưởng Q01 của Hành Trình Sao trước mùa M01?

## 1. Bắt đầu từ quyết định, không bắt đầu từ bảng số liệu

Người chơi đã hoàn thành Q01. Máy chủ cấp 100 vàng nhưng phản hồi có thể bị mất. Giao diện cũ còn để nút sáng nên người chơi không biết mình đã nhận thưởng hay chưa. Giao diện mới hiển thị trạng thái đang kiểm tra và cho phép lấy lại kết quả. Mỗi tài khoản chỉ có một quyền nhận thưởng Q01 trong mùa M01.

Bằng chứng ban đầu giúp xác định vấn đề nhưng không thay thế được kết quả thử nghiệm:

- PV01, phỏng vấn giả lập: người chơi thấy nút sáng nên tưởng chưa nhận được.
- PV02, phỏng vấn giả lập: người chơi muốn nhìn thấy số vàng đã cộng trước khi thoát màn.
- GD01, sổ giao dịch thử: hai yêu cầu của P01 trỏ cùng quyền Q01, chỉ có một bút toán cộng 100 vàng.
- DA01, thông báo dự án: đối tác giao muộn 10 ngày làm việc. Có thể hoãn hoạt ảnh ăn mừng và bộ lọc lịch sử; kiểm tra quyền nhận, hiển thị trạng thái và đối soát số dư phải có trước khi ra mắt.

Từ đó, câu hỏi sản phẩm là: **giao diện mới có giúp nhiều tài khoản nhìn thấy xác nhận nhận thưởng đúng hạn hơn mà không vượt giới hạn an toàn không?** Đây không phải câu hỏi “giao diện mới có làm người chơi hoàn thành Q01 nhiều hơn không?”. Q01 đã hoàn thành trước khi người chơi chờ xác nhận.

Ba mốc cần phân biệt:

1. Hoàn thành điều kiện nhiệm vụ.
2. Ghi nhận cấp thưởng trong sổ giao dịch.
3. Người chơi nhìn thấy xác nhận trên giao diện.

Bảng thử nghiệm trong tình huống chỉ đo mốc thứ ba trong một cửa sổ thời gian. Không suy từ một lần hiển thị sang một bút toán cấp thưởng, cũng không suy từ một bút toán sang việc người chơi đã thấy thông báo.

### Câu giả thuyết có thể kiểm chứng

> Với các tài khoản đủ điều kiện nhận Q01 trong M01, giao diện hiển thị trạng thái đang kiểm tra và cho phép lấy lại kết quả sẽ làm tăng tỷ lệ tài khoản nhìn thấy xác nhận nhận thưởng trong 60 giây, so với giao diện cũ. Mức cải thiện tối thiểu có giá trị là 2 điểm phần trăm. Không mở rộng nếu tỷ lệ phiên bị văng vượt 1% hoặc phát hiện cấp trùng.

Giả thuyết gắn được vấn đề, thay đổi, kết quả và giới hạn rủi ro. Nó không khẳng định trước rằng giao diện mới sẽ thắng.

## 2. Biểu mẫu kế hoạch tiền kiểm

**Tiền kiểm** ở đây nghĩa là chốt cách đánh giá trước khi xem kết quả để ra quyết định. Khi viết sau khi đã có dữ liệu, phải ghi đó là bản tái dựng hoặc đề xuất cho lần tiếp theo, không gọi là kế hoạch đã được đăng ký trước.

Biểu mẫu dưới đây dùng cho một thử nghiệm mới. Các mục đánh dấu “cần chốt” chưa có dữ kiện xác nhận trong tình huống. Các quy ước 60 giây, 2 điểm phần trăm, 1% và không cấp trùng là dữ kiện của bài tập, không phải chuẩn áp dụng mặc định cho mọi sản phẩm.

| Trường | Cách điền cho tình huống Q01 |
|---|---|
| Quyết định cần hỗ trợ | Có mở rộng giao diện mới hay giữ/quay về giao diện ổn định? |
| Vấn đề của người chơi | Không biết kết quả cấp thưởng khi phản hồi bị mất; dễ nhấn lại vì chưa thấy xác nhận. |
| Thay đổi được kiểm tra | Trạng thái đang kiểm tra và khả năng lấy lại kết quả. Không trộn thêm hoạt ảnh hoặc bộ lọc vào cùng một thay đổi nếu muốn biết tác động của luồng xác nhận. |
| Đối tượng và đơn vị phân nhóm | Tài khoản; mỗi tài khoản chỉ có một phiên đủ điều kiện trong thiết kế tình huống. Cần chốt chính xác tiêu chuẩn tuyển vào ở lần thử mới. |
| Nhánh đối chứng / thử nghiệm | Giao diện cũ / giao diện mới; chia đều theo tài khoản, giữ nhánh ổn định cho cùng tài khoản. |
| Chỉ số chính | Tỷ lệ tài khoản thấy xác nhận nhận thưởng trong 60 giây từ lúc đủ điều kiện, trên mọi tài khoản đã phân nhóm. |
| Mức cải thiện tối thiểu có giá trị | 2 điểm phần trăm tuyệt đối. |
| Ngưỡng bảo vệ | Dừng mở rộng khi tỷ lệ phiên bị văng của nhánh vượt 1% hoặc phát hiện cấp trùng. |
| Chất lượng dữ liệu | Kiểm tra tỷ lệ phân nhóm 50/50, tính duy nhất, độ đầy đủ và khả năng nối từ phân nhóm đến hiển thị và sổ thưởng. |
| Cỡ mẫu, thời gian tuyển, thời gian theo dõi | Cần chốt trước lần chạy mới; không lấy số quan sát cuối cùng làm bằng chứng rằng cỡ mẫu đã được chốt trước. |
| Thời điểm phân tích chính | Khi đạt điều kiện kết thúc đã thống nhất và mọi tài khoản liên quan đã đủ cửa sổ theo dõi; không dừng sớm chỉ vì thấy kết quả đẹp. |
| Người theo dõi, người quyết định, người thực hiện quay lui | Cần điền tên/vai trò và cách liên hệ trong kế hoạch thật; tình huống chưa cung cấp người phê duyệt. |
| Điều kiện mở lại | Bản sửa được kiểm tra, luồng nhận lại hoạt động đúng và sổ thưởng được đối soát; thiết kế và dữ liệu đủ tin cậy cho lần thử tiếp theo. |

Một kế hoạch cần ghi cả điều **không** được thử. Ví dụ, giới hạn nhận thưởng một lần theo tài khoản–mùa–Q01 là yêu cầu đúng đắn nghiệp vụ, không phải thứ đem đánh đổi để cải thiện tốc độ hiển thị. Hai nhánh đều phải bảo vệ quyền nhận này.

## 3. Viết hợp đồng đo cho chỉ số chính

Tên như “tỷ lệ nhận thưởng thành công” quá mơ hồ: nó có thể chỉ việc hoàn thành nhiệm vụ, ghi sổ thành công hoặc thấy thông báo. Hãy dùng tên gắn đúng hành vi quan sát được: **tỷ lệ thấy xác nhận trong 60 giây**.

### 3.1. Tử số, mẫu số và cửa sổ thời gian

Với mỗi nhánh:

```text
n = số tài khoản được phân vào nhánh
x = số tài khoản trong n nhìn thấy ít nhất một xác nhận hợp lệ
    trong 60 giây kể từ lúc đủ điều kiện
p = x / n
```

Quy tắc đếm:

- Mẫu số bao gồm mọi tài khoản đã phân nhóm, kể cả tài khoản không có bản ghi hiển thị hoặc bị văng.
- Mỗi tài khoản được tính tối đa một lần trong tử số. Hiển thị lặp không tạo thêm thành công.
- Cửa sổ bắt đầu ở lúc đủ điều kiện, không bắt đầu ở lần nhấn lại hoặc lúc tải lại màn hình. Nếu đổi điểm bắt đầu giữa hai nhánh, phép so sánh không còn đo cùng một thứ.
- Xác nhận sau cửa sổ 60 giây không được tính vào chỉ số chính. Có thể ghi nhận riêng để chẩn đoán, nhưng không chuyển nó thành thành công đúng hạn.
- Người không có bằng chứng hiển thị đúng hạn không nằm trong tử số đã quan sát. Nếu việc thiếu bằng chứng đến từ lỗi ghi nhận, phải nêu giới hạn này và kiểm tra dữ liệu, không khẳng định chắc chắn rằng họ không nhìn thấy.

Trong tình huống, mỗi tài khoản chỉ có một phiên đủ điều kiện nên số phiên đủ điều kiện tương ứng với số tài khoản đã phân nhóm. Với sản phẩm cho phép nhiều phiên mỗi tài khoản, phải thiết kế lại đơn vị phân tích và cách tính độ bất định; không lấy công thức cho các quan sát độc lập áp dụng máy móc cho các lần lặp của cùng người.

### 3.2. Phân biệt lần nhấn với quyền nhận

Để nối hành vi trên giao diện với bằng chứng cấp thưởng, cần một hợp đồng dữ liệu có khóa nối rõ ràng. Bảng sau là **đề xuất thiết kế dữ liệu cho kế hoạch**, không phải tuyên bố rằng bộ sự kiện hoặc nhật ký này đã tồn tại trong tình huống.

| Khái niệm cần định danh | Mục đích trong kế hoạch |
|---|---|
| Mã thử nghiệm và vòng thử | Không gộp các lần chạy có cơ chế phân nhóm hoặc tập tài khoản khác nhau. |
| Mã tài khoản và nhánh đã gán | Theo dõi theo nhánh phân ban đầu; phát hiện đổi nhánh hoặc phân nhóm lặp. |
| Quyền nhận: tài khoản + M01 + Q01 | Xác định quyền nghiệp vụ duy nhất, không tạo quyền mới khi nhấn lại. |
| Mã lần nhấn hoặc yêu cầu | Phân biệt các hành động thử lại; nhiều yêu cầu có thể cùng trỏ một quyền nhận. |
| Mã phiên đủ điều kiện và thời điểm đủ điều kiện | Xác định mẫu số, cửa sổ 60 giây và tỷ lệ phiên bị văng. |
| Bằng chứng hiển thị và thời điểm hiển thị | Xác định tài khoản có thấy xác nhận đúng hạn hay không; loại đếm lặp khi tổng hợp. |
| Tham chiếu kết quả/sổ giao dịch | Đối soát việc cấp 100 vàng và phát hiện cấp trùng, độc lập với số lần hiển thị. |

Luồng kiểm tra được đề xuất:

```mermaid
flowchart TD
    A["Tài khoản được phân nhóm"] --> B["Phiên đủ điều kiện: giữ mốc bắt đầu"]
    B --> C["Lần nhấn hoặc mở lại ứng dụng"]
    C --> D["Tra cùng quyền tài khoản–M01–Q01"]
    D --> E["Kết quả cấp thưởng và tham chiếu sổ"]
    E --> F["Hiển thị xác nhận có thời điểm"]
    F --> G["Gộp tối đa một thành công mỗi tài khoản trong 60 giây"]
    A --> G
    E --> H["Đối soát sổ: phát hiện cấp trùng"]
    B --> I["Đếm phiên bị văng theo nhánh"]
    G --> J["Kiểm tra dữ liệu, ngưỡng bảo vệ và lợi ích"]
    H --> J
    I --> J
```

Sơ đồ là luồng đo **đề xuất**, không xác nhận bộ sự kiện đã được triển khai. Mũi tên từ phân nhóm tới bước tổng hợp giữ toàn bộ mẫu số; nhánh đối soát sổ tách riêng vì hiển thị lặp không đồng nghĩa cấp trùng.

Cần kiểm tra các trường hợp thành công, mất phản hồi, nhấn lại và mở lại ứng dụng. Trong mọi trường hợp, luồng đo phải giữ được thời điểm đủ điều kiện ban đầu và quyền nhận ban đầu. Không cộng thêm một thành công chỉ vì người chơi lấy lại cùng kết quả; cũng không kết luận cấp trùng chỉ vì có hai yêu cầu. Ngược lại, giao diện chỉ hiện một thông báo không chứng minh sổ giao dịch chỉ có một bút toán.

## 4. Đặt ngưỡng bảo vệ và điều kiện tin cậy trước khi xét lợi ích

Chỉ số chính cho biết thay đổi có ích theo mục tiêu hay không. Ngưỡng bảo vệ cho biết có lý do không được mở rộng dù chỉ số chính tốt lên hay không.

### 4.1. Hai ngưỡng của tình huống

1. **Phiên bị văng:** nếu tỷ lệ vượt 1% thì dừng mở rộng. Tính riêng từng nhánh trên tất cả phiên đủ điều kiện của nhánh đó, không lấy trung bình hai nhánh để che nhánh xấu. Tình huống có một phiên đủ điều kiện mỗi tài khoản nên dùng tổng được phân nhóm làm mẫu số cho số phiên bị văng được cung cấp.
2. **Cấp trùng:** phát hiện cấp trùng là điều kiện dừng, kể cả chỉ số hiển thị cải thiện. Đây là kiểm tra tính đúng đắn của cấp thưởng, không phải số lần người chơi nhấn nút.

Từ “vượt” có nghĩa là lớn hơn 1%; đúng 1% không phải vượt ngưỡng theo câu chữ của bài tập. Trong kế hoạch thực, cần ghi rõ công thức, cách xử lý số liệu đến trễ và người kiểm tra cảnh báo để không tranh luận lại khi đang có rủi ro.

Đây là **quy tắc hành động** được cho trong bài tập, không cần chờ kiểm định chênh lệch tỷ lệ văng có ý nghĩa thống kê rồi mới tuân thủ. Không đổi ngưỡng sau khi nhìn thấy kết quả để hợp thức hóa việc mở rộng.

### 4.2. Chất lượng dữ liệu là một cổng riêng

Dữ liệu không đáng tin thì chưa có cơ sở đánh giá tác động. Kiểm tra theo chuỗi, không chỉ kiểm tra bảng kết quả cuối:

| Điểm kiểm tra | Câu hỏi cần trả lời | Cách xử lý trong kế hoạch |
|---|---|---|
| Phân nhóm | Số tài khoản có phù hợp thiết kế 50/50? Có tài khoản đổi nhánh hoặc được gán nhiều lần không? | Điều tra sai lệch phân nhóm trước khi diễn giải tác động; chốt quy tắc cảnh báo cho lần chạy mới. |
| Đi từ phân nhóm đến giao diện | Bao nhiêu tài khoản có bản ghi hiển thị? Tỷ lệ thiếu có khác giữa hai nhánh không? | Giữ mẫu số theo phân nhóm; kiểm tra lỗi hiển thị và lỗi thu thập riêng. |
| Thời điểm | Có dùng cùng một mốc đủ điều kiện? Có ghi nhận trễ, lệch đồng hồ hoặc sự kiện đến sai thứ tự không? | Xác minh cách tính cửa sổ trước khi khóa số liệu. |
| Tính duy nhất | Một tài khoản có bị tính thành nhiều lần thành công không? | Tổng hợp tối đa một lần mỗi tài khoản, không theo số sự kiện. |
| Đối soát sổ thưởng | Các lần nhấn lại có cùng quyền nhận? Có bút toán cấp trùng không? | Kiểm tra bằng bằng chứng cấp thưởng, không suy từ số lần hiển thị. |

Không có sẵn một ngưỡng hiệu năng như thời gian phản hồi p95, giới hạn bộ nhớ hay số mẫu tối thiểu đã được phê duyệt trong dữ kiện. Nếu nhóm muốn thêm các ngưỡng đó, phải ghi là **đề xuất cần thống nhất**, nêu cách đo và chốt trước lần chạy tiếp theo.

## 5. Chốt thời hạn mà không biến nó thành lý do bỏ qua rủi ro

Kế hoạch nên có ít nhất ba loại thời gian:

- **Thời gian tuyển/phân nhóm:** khi nào bắt đầu và ngừng đưa tài khoản mới vào thử nghiệm.
- **Cửa sổ kết quả của mỗi tài khoản:** ở đây là 60 giây từ lúc đủ điều kiện cho chỉ số chính. Nó không thay thế thời gian theo dõi sự cố hoặc đối soát.
- **Thời điểm khóa dữ liệu và ra quyết định:** sau khi đủ thời gian theo dõi đã chốt, kiểm tra dữ liệu đến trễ và tổng hợp theo quy tắc đã ghi.

Sự chậm trễ 10 ngày làm việc của đối tác là ràng buộc tiến độ trong tình huống, không phải thời lượng A/B. Không suy ra thử nghiệm phải chạy 10 ngày, cũng không cắt ngắn theo dõi để kịp ra mắt.

### Lịch tương đối minh họa cho một lần thử mới

**Toàn bộ lịch dưới đây là đề xuất minh họa, chưa được xác nhận hoặc phê duyệt.** D0 là ngày bắt đầu giả định, không phải ngày đã xảy ra ở đợt A hay B.

| Mốc đề xuất | Việc cần hoàn thành | Nếu không đạt |
|---|---|---|
| Trước D0 | Chốt đối tượng, cỡ mẫu mục tiêu, thời hạn, hợp đồng đo, quyền quyết định và phương án quay lui; kiểm tra bản sửa và luồng nhận lại. | Chưa bắt đầu phân nhóm. |
| D0 đến D+7 | Ví dụ chọn một cửa sổ tuyển 7 ngày nếu nhóm xác nhận là phù hợp; theo dõi chất lượng dữ liệu và ngưỡng bảo vệ xuyên suốt. | Khi chạm điều kiện dừng, xử lý ngay, không chờ D+7. |
| Cuối cửa sổ tuyển | Đối chiếu cỡ mẫu thực tế với mục tiêu đã chốt và kiểm tra tài khoản cuối cùng có đủ cửa sổ đo hay chưa. | Nếu thiếu mẫu, ghi chưa đủ bằng chứng; không tự kéo dài theo chiều có lợi của kết quả. |
| Sau thời gian theo dõi đã chốt | Khóa dữ liệu, tính kết quả, đối soát cấp thưởng và viết bản nháp quyết định. | Nếu dữ liệu không đáng tin, ghi rõ giới hạn và kế hoạch điều tra. |

Con số 7 ngày chỉ minh họa cách viết lịch có điểm kết thúc. Kế hoạch thật phải chọn thời lượng theo lưu lượng, chu kỳ sử dụng, cỡ mẫu cần thiết và rủi ro của sản phẩm. Không thể xác nhận thời lượng đó là đủ từ dữ kiện hiện có.

### Cỡ mẫu và nguyên tắc xem số liệu

Trước lần chạy mới, cần tính cỡ mẫu dựa trên tỷ lệ nền dự kiến, mức cải thiện cần phát hiện, mức ý nghĩa và lực kiểm định mong muốn. Mức cải thiện có giá trị 2 điểm phần trăm là đầu vào nghiệp vụ, không tự nó xác định cỡ mẫu. Số 5.000 tài khoản mỗi nhánh trong đợt B là số quan sát của đợt B, không chứng minh đã có một tính toán cỡ mẫu tiền kiểm tương ứng.

Với kế hoạch phân tích cố định, tránh nhìn chênh lệch mỗi giờ rồi dừng ngay khi khoảng tin cậy vừa có lợi. Cách chọn thời điểm theo kết quả làm thay đổi đặc tính của suy luận thống kê. Nếu cần thiết kế phân tích tuần tự thì phải chọn phương pháp và quy tắc trước, không gọi việc xem liên tục rồi chọn điểm đẹp là một thiết kế tuần tự hợp lệ.

Có thể và cần theo dõi an toàn trong lúc chạy. **Dừng vì ngưỡng bảo vệ** khác với **dừng sớm để tuyên bố chiến thắng**. Hết thời hạn không có nghĩa là tự động mở rộng, và chưa hết thời hạn không có nghĩa là được bỏ qua một lần vượt ngưỡng đã xác minh.

## 6. Viết quy tắc hành động thành bảng quyết định

Một bản kế hoạch sử dụng được cần quy định thứ tự xét. Nếu chỉ ghi “tăng ít nhất 2 điểm phần trăm thì mở rộng”, nhóm có thể bỏ qua sự cố hoặc dữ liệu không hợp lệ.

Bảng sau là **đề xuất quy trình ra quyết định cho lần thử mới**, kết hợp các ngưỡng đã cho của bài tập. Việc chọn mức độ bằng chứng cho lợi ích phải được thống nhất trước khi chạy.

| Điều kiện | Hành động được ghi trong kế hoạch |
|---|---|
| Có dấu hiệu phân nhóm hoặc dữ liệu không hợp lệ | Tạm ngừng diễn giải tác động và điều tra; không dùng kết quả đó để tuyên bố nhánh thắng. Nếu đồng thời có rủi ro an toàn, vẫn xử lý rủi ro ngay. |
| Tỷ lệ phiên bị văng vượt 1% hoặc phát hiện cấp trùng | Dừng mở rộng; thực hiện phương án quay về giao diện ổn định trong phạm vi đã được cho phép và xác minh nguyên nhân. Không dùng mức tăng chỉ số chính để bù trừ. |
| Không vi phạm ngưỡng, dữ liệu hợp lệ nhưng chưa đến điểm phân tích đã chốt | Tiếp tục theo kế hoạch; không tuyên bố thắng vì một ảnh chụp số liệu tạm thời. |
| Đã đến điểm phân tích nhưng không đủ bằng chứng về cải thiện có giá trị | Giữ giao diện ổn định; ghi “chưa đủ bằng chứng”, không đổi thành “hai nhánh chắc chắn như nhau”. |
| Dữ liệu hợp lệ, đủ theo dõi, không vi phạm ngưỡng và đạt tiêu chí lợi ích đã chốt | Đề nghị mở rộng có kiểm soát, kèm người quyết định và cách theo dõi tiếp; chưa coi bản đề nghị là phê duyệt triển khai. |

Một **đề xuất thận trọng** cho tiêu chí lợi ích là yêu cầu cận dưới khoảng tin cậy 95% của chênh lệch đạt ít nhất +2 điểm phần trăm. Đây là lựa chọn cho kế hoạch tương lai, không phải quy tắc thống kê đã được xác nhận trong hồ sơ A/B. Một nhóm khác có thể chọn quy tắc khác phù hợp chi phí và rủi ro; điều quan trọng là chốt trước và không sửa sau khi biết kết quả.

Nếu khoảng tin cậy còn bao gồm mức cải thiện nhỏ hơn 2 điểm phần trăm, một ước lượng điểm trên 2 chưa đủ cho tiêu chí thận trọng này. Nếu chênh lệch khác 0 có ý nghĩa thống kê nhưng quá nhỏ, cũng không mặc nhiên có giá trị sản phẩm. Và dù lợi ích rất rõ, ngưỡng bảo vệ vẫn có quyền chặn mở rộng.

## 7. Sản phẩm mẫu: kế hoạch thử mới và gói quyết định Q01

**Bối cảnh và đầu vào:** PV01/PV02 chỉ ra sự không chắc chắn khi chờ xác nhận; GD01 cho thấy hai yêu cầu của P01 cùng một quyền, chỉ một bút toán 100 vàng. DA01 yêu cầu kiểm tra quyền nhận, hiển thị trạng thái và đối soát số dư trước ra mắt. Hồ sơ A/B là hai vòng quan sát độc lập; mẫu dưới đây là **đề xuất cho lần thử mới**, không tái gán một kế hoạch tiền kiểm cho A hoặc B.

### Bản kế hoạch đầu ra để nhóm rà soát

| Thành phần | Nội dung của bản mẫu |
|---|---|
| Trạng thái sử dụng | Bản nháp chưa được phê duyệt; chưa bắt đầu thử mới, chưa gửi khuyến nghị hoặc thực hiện quay lui. |
| Quyết định và giả thuyết | Đánh giá việc mở rộng trạng thái đang kiểm tra/lấy lại kết quả; kỳ vọng tăng tỷ lệ thấy xác nhận đúng hạn mà không vượt ngưỡng an toàn. |
| Phạm vi | Giữ kiểm tra quyền nhận, hiển thị trạng thái và đối soát số dư; đề nghị hoãn hoạt ảnh ăn mừng và bộ lọc lịch sử theo DA01. Không coi các hạng mục bắt buộc là đã nghiệm thu. |
| Phân nhóm | Chia 50/50 theo tài khoản; một phiên đủ điều kiện mỗi tài khoản; giữ nhánh và quyền tài khoản–M01–Q01 qua các lần nhấn/mở lại. Tiêu chuẩn tuyển cụ thể còn cần chốt. |
| Hợp đồng đo | Tử số: tài khoản có ít nhất một xác nhận hợp lệ trong 60 giây từ lúc đủ điều kiện; mẫu số: mọi tài khoản đã phân nhóm, kể cả thiếu bản ghi hoặc bị văng; mỗi tài khoản chỉ tính một thành công. |
| Bảo vệ | Theo dõi phiên bị văng riêng từng nhánh; vượt 1% hoặc phát hiện cấp trùng thì dừng mở rộng. Đối chiếu sổ độc lập với số lần nhấn và số lần hiển thị. |
| Chất lượng dữ liệu | So phân nhóm thực tế với 50/50, kiểm tra đổi nhánh/trùng tài khoản, độ bao phủ hiển thị, khóa nối sổ và thời điểm. Bất thường thì ngừng diễn giải tác động, điều tra trước; xử lý an toàn vẫn có hiệu lực. |
| Cỡ mẫu và thời hạn | Cỡ mẫu mục tiêu, ngày giờ/múi giờ tuyển, thời gian theo dõi sự cố và hạn khóa dữ liệu chưa được chốt nên chưa cho bắt đầu. Lịch D0 đến D+7 ở mục 5 chỉ là đề xuất tuyển 7 ngày, cần thẩm định theo lưu lượng và cỡ mẫu; 10 ngày làm việc chậm đối tác không phải thời lượng thử. |
| Lợi ích và phân tích | Mức cải thiện có giá trị là +2 điểm phần trăm. Đề xuất dùng CI 95% hai tỷ lệ độc lập, cận dưới ít nhất +2 điểm; cần thống nhất trước thử, không gọi đó là quy tắc đã duyệt ở A/B. Không dừng sớm vì kết quả vừa có lợi. |
| Bảng hành động | Rủi ro vượt ngưỡng: dừng mở rộng, đề nghị quay về giao diện ổn định; dữ liệu lỗi: điều tra, không đọc tác động; chưa đến hạn: tiếp tục nếu an toàn; hết hạn nhưng thiếu bằng chứng: giữ ổn định; đạt mọi cổng: đề nghị mở rộng có kiểm soát. |
| Quyền và bàn giao | Nhóm phải chỉ định người theo dõi, người quyết định và người được phép quay lui, kèm cách liên hệ và phạm vi quyền. Hiện chưa có tên hoặc phê duyệt để khẳng định triển khai. |
| Mở lại | Kiểm tra bản sửa, luồng nhận lại và sổ thưởng; xác minh phân nhóm/nhật ký; chốt lại cỡ mẫu, thời hạn và quyền quyết định trước thử mới. Không kéo dài B để chờ tỷ lệ văng giảm. |

### Tiêu chí kiểm tra luồng trước lần thử mới

Các tiêu chí dưới đây là **đề xuất nghiệm thu**, không phải báo cáo các ca đã đạt.

| Ca | Given – Khi điều kiện đã có | When – Khi hành động xảy ra | Then – Bằng chứng cần kiểm |
|---|---|---|---|
| Thành công | Tài khoản đủ điều kiện Q01 trong M01 | Nhận kết quả cấp 100 vàng và hiển thị xác nhận | Nối được lần nhấn, quyền nhận, tham chiếu sổ và thời điểm hiển thị; tính tối đa một thành công nếu trong 60 giây. |
| Mất phản hồi | Sổ đã ghi 100 vàng nhưng phản hồi bị mất | Giao diện kiểm tra lại kết quả | Giữ mốc đủ điều kiện và quyền cũ; không tạo bút toán mới; chỉ ghi nhận thấy xác nhận khi có bằng chứng hiển thị. |
| Nhấn lại | Một quyền có nhiều lần nhấn/yêu cầu như GD01 | Người chơi yêu cầu lại | Phân biệt các lần nhấn nhưng cùng nối một quyền; đối soát một lần cấp 100 vàng, không đếm nhiều thành công. |
| Mở lại ứng dụng | Tài khoản đã có quyền và mốc đủ điều kiện ban đầu | Người chơi mở lại để tra kết quả | Không đổi nhánh hoặc khởi động lại đồng hồ 60 giây; hiển thị muộn được lưu chẩn đoán nhưng không cộng vào thành công đúng hạn. |

**Ba lựa chọn thiết kế và lý do:**

1. Tách khóa lần nhấn khỏi khóa quyền để truy vết thử lại mà không biến thử lại thành nhiều quyền nhận hoặc nhiều người thành công.
2. Giữ mẫu số phân nhóm và đồng hồ ban đầu để không thưởng cho nhánh làm mất bản ghi hoặc đặt lại cửa sổ khi mở ứng dụng.
3. Tách cổng dữ liệu, an toàn và lợi ích để một CI đẹp không hợp thức hóa mở rộng khi tỷ lệ văng vượt ngưỡng; tách người đề nghị khỏi người duyệt để không tạo quyền triển khai ngầm.

**Nhánh ngoại lệ:** Nếu chưa đối soát được sổ khi phản hồi mất, kết quả UI không đủ chứng minh đã cấp hay chưa cấp; giữ trạng thái cần xác minh và không thiết kế thao tác cấp mới trên một quyền chưa rõ. Nếu thiếu cỡ mẫu, lịch hoặc người có thẩm quyền trong bản kế hoạch, kết luận là **chưa sẵn sàng bắt đầu**, không điền giả một phê duyệt cho đủ biểu mẫu. Đầu ra cuối luồng là một gói kế hoạch có điều kiện mở cổng rõ ràng; các kết quả A/B được xử lý riêng trong bài tập dưới đây.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Gọi chỉ số chính là “tỷ lệ hoàn thành Q01” | Q01 đã hoàn thành trước khi chờ xác nhận; tên sai khiến nhóm suy diễn thay đổi hành vi nhiệm vụ. | Đổi thành “tỷ lệ tài khoản thấy xác nhận trong 60 giây từ lúc đủ điều kiện”, ghi đủ tử/mẫu số. |
| Chia cho số người có bản ghi hiển thị | Lọc theo một điều kiện sau phân nhóm có thể loại chính các ca lỗi; hai nhánh không còn cùng cơ sở so sánh. | Giữ mọi tài khoản được phân nhóm trong mẫu số; báo riêng độ bao phủ và điều tra phần thiếu. |
| Nhấn lại thì tạo quyền mới hoặc đặt lại đồng hồ | Trộn đơn vị yêu cầu với quyền nhận có thể che độ trễ, đếm lặp hoặc gây cấp trùng. | Nhiều mã lần nhấn cùng trỏ tài khoản–M01–Q01; dùng mốc đủ điều kiện ban đầu và khử trùng theo tài khoản. |
| Thấy A lệch 60/40 nhưng vẫn chọn nhánh thắng | Chưa xác minh cơ chế phân nhóm và dữ liệu nên chênh lệch không đáng tin để diễn giải tác động. | Dừng ở kiểm tra tính hợp lệ; điều tra từ gán nhóm tới hiển thị, không tính hiệu quả A để ra quyết định và không gộp vào B. |
| Lấy tỷ lệ văng gộp 1% hoặc lấy +5 điểm để bù 1,4% | Tổng hợp che nhánh gây hại; chỉ số chính không thay thế ngưỡng bảo vệ. | Tính riêng 0,6% và 1,4%; nhánh mới vượt 1% nên đề nghị dừng mở rộng, quay về ổn định. |
| Hẹn chạy 10 ngày vì đối tác chậm 10 ngày hoặc dừng khi CI vừa đẹp | Hạn dự án không xác định cỡ mẫu; chọn thời điểm có lợi làm sai thiết kế phân tích cố định. | Chốt cỡ mẫu, tuyển, theo dõi, khóa dữ liệu trước chạy; vẫn theo dõi/dừng vì an toàn, không kéo dài để săn kết quả. |
| Viết “đã được duyệt, đã quay lui” trong bản nháp | Không có bằng chứng phê duyệt/thực hiện; người đọc có thể tưởng rủi ro đã được xử lý. | Dùng “đề nghị”, ghi người quyết định còn cần chốt và bằng chứng phải có trước thực hiện. |

## Bài thực hành

Năm bài dưới đây độc lập: mỗi bài dùng dữ kiện chung và bảng A/B, không cần kết quả của bài trước. Làm từ hợp đồng đo cơ bản tới xử lý bất thường, tính toán, kiểm tra chọn mẫu rồi tổng hợp quyết định; chỉ mở đáp án sau khi tự giải.

### Dữ kiện chung

- Thiết kế chia đều 50/50 theo tài khoản; mỗi tài khoản có một phiên đủ điều kiện.
- Q01 đã hoàn thành trước khi chờ xác nhận; mỗi quyền tài khoản–M01–Q01 chỉ được cấp 100 vàng một lần.
- Chỉ số chính là tỷ lệ thấy xác nhận trong 60 giây kể từ lúc đủ điều kiện, trên mọi tài khoản đã phân nhóm; đếm tối đa một lần mỗi tài khoản.
- Mức cải thiện tối thiểu có giá trị: 2 điểm phần trăm.
- Dừng mở rộng nếu tỷ lệ phiên bị văng vượt 1% hoặc phát hiện cấp trùng.
- Đợt A kết thúc khi phát hiện bất thường. Đợt B dùng tập tài khoản khác sau khi sửa cơ chế phân nhóm và xác minh lại nhật ký. Không gộp hai đợt. Cả hai đợt không phát hiện cấp trùng. Đợt B đã đủ thời gian theo dõi theo kế hoạch.

| Đợt | Nhánh | Được phân nhóm | Có bản ghi hiển thị | Xác nhận trong 60 giây | Phiên bị văng |
|---|---|---:|---:|---:|---:|
| A | Cũ | 6.000 | 5.900 | 4.200 | 42 |
| A | Mới | 4.000 | 3.900 | 3.200 | 28 |
| B | Cũ | 5.000 | 4.950 | 3.500 | 30 |
| B | Mới | 5.000 | 4.940 | 3.750 | 70 |

### Yêu cầu đầu ra từng bài

1. **Hợp đồng đo:** Với Q01 đã hoàn thành và cửa sổ 60 giây, viết công thức tử/mẫu số, đơn vị đếm và mốc bắt đầu. Nêu cách xử lý hiển thị lặp, mất bản ghi, nhấn lại và mở lại ứng dụng sau cửa sổ; không cần tính số liệu A/B ở bài này.
2. **Tính hợp lệ của A:** Với thiết kế 50/50 và 6.000/4.000 tài khoản được phân nhóm, lập bảng kỳ vọng – quan sát và ba điểm cần điều tra từ gán nhóm tới hiển thị. Kết luận có được diễn giải tác động hay gộp vào B không; không tính chênh lệch hiệu quả của A.
3. **Lợi ích và an toàn B:** Chỉ dùng hai hàng B; tính hai tỷ lệ chính, chênh lệch tuyệt đối, SE và CI 95% xấp xỉ cho hai tỷ lệ độc lập, tỷ lệ văng từng nhánh. Viết một câu hành động theo ngưỡng 1%, kể cả khi CI vượt +2 điểm phần trăm.
4. **Thiếu bản ghi ở B:** Với 4.950/5.000 và 4.940/5.000 bản ghi, tính độ bao phủ, số thiếu và tỷ lệ đúng hạn nếu lọc còn người có bản ghi. Giải thích vì sao không dùng chúng thay chỉ số chính; nêu hai kiểm tra chẩn đoán mà không gán sẵn nguyên nhân phần thiếu.
5. **Tổng hợp kế hoạch và khuyến nghị:** Dựa toàn bộ dữ kiện Q01, DA01 và hai đợt độc lập, bàn giao một bản nháp gồm: kế hoạch thử tiếp theo có thời hạn/quy tắc dừng, quyết định giao diện hiện tại, phạm vi hoãn/bắt buộc và điều kiện mở lại. Đánh dấu đề xuất so với quan sát, ghi cỡ mẫu/người quyết định/lịch thật chưa được chốt; không tuyên bố đã gửi, được duyệt hoặc thực hiện quay lui.

## Đáp án gợi ý

<details>
<summary>Bài 1: Hợp đồng đo và các trường hợp biên</summary>

- Đơn vị phân nhóm/phân tích là tài khoản; mỗi tài khoản có một phiên đủ điều kiện. Với từng nhánh, n là mọi tài khoản đã phân nhóm; x là số tài khoản có bằng chứng thấy xác nhận trong 60 giây từ lúc đủ điều kiện; p = x/n.
- Mỗi tài khoản chỉ góp tối đa một thành công. Hiển thị lặp không tăng x; nhiều lần nhấn vẫn cùng quyền tài khoản–M01–Q01, không tạo lại quyền hoặc đặt lại đồng hồ.
- Tài khoản thiếu bản ghi vẫn ở n và chưa có bằng chứng để vào x; đồng thời báo giới hạn đo lường, không mặc định họ thực sự chưa thấy.
- Mở lại sau cửa sổ có thể lấy lại kết quả nhưng không biến thành thành công đúng hạn. Đề xuất khóa định nghĩa biên trong hợp đồng trước chạy: độ trễ không âm và không quá 60 giây; kiểm tra độ chính xác đồng hồ/ghi nhận, không nới cửa sổ riêng cho nhánh mới.

Cách viết này giữ câu hỏi đo nhất quán và phân biệt xác nhận UI với bằng chứng cấp 100 vàng; chỉ thay đổi tên sự kiện mà không giữ đơn vị/mốc bắt đầu thì vẫn đo sai.

</details>

<details>
<summary>Bài 2: Đợt A dừng ở kiểm tra tính hợp lệ</summary>

| Nhánh A | Kỳ vọng 50/50 trên 10.000 | Quan sát | Lệch so với kỳ vọng |
|---|---:|---:|---:|
| Cũ | 5.000 | 6.000 | +1.000 |
| Mới | 5.000 | 4.000 | −1.000 |

Ba điểm cần điều tra: (1) cơ chế gán/giữ nhánh theo tài khoản và trùng định danh; (2) điều kiện trích xuất có bỏ người đã được phân nhóm khỏi bảng không; (3) độ đầy đủ/khóa nối từ phân nhóm tới hiển thị, gồm phần thiếu ở từng nhánh. Đây là các hướng kiểm tra, chưa phải nguyên nhân được xác nhận.

### Đợt A: không diễn giải tác động

Đợt A có 10.000 tài khoản được phân nhóm. Với thiết kế 50/50, kỳ vọng là 5.000 mỗi nhánh nhưng quan sát là 6.000 và 4.000, tức 60/40. Sai lệch đã xuất hiện ngay ở phân nhóm, không chỉ ở bước hiển thị.

Cần điều tra cơ chế gán nhóm, điều kiện vào bảng dữ liệu và đường đi từ phân nhóm đến hiển thị trước khi diễn giải tác động. Bảng không cho phép khẳng định nguyên nhân chính xác của sai lệch. Việc đợt A không phát hiện cấp trùng cũng không làm cơ chế phân nhóm trở nên hợp lệ.

**Không tính hiệu quả để chọn nhánh thắng ở A, không gộp A với B và không coi việc B đã sửa phân nhóm là sửa hồi tố cho A.** Hai đợt dùng tài khoản khác nhau và diễn ra dưới điều kiện vận hành khác nhau.

</details>

<details>
<summary>Bài 3: Tính lợi ích và kiểm tra ngưỡng bảo vệ của B</summary>

### Đợt B: tính chỉ số chính trên mẫu số phân nhóm

Gọi C là giao diện cũ, T là giao diện mới:

```text
p_C = 3.500 / 5.000 = 0,70 = 70%
p_T = 3.750 / 5.000 = 0,75 = 75%

Delta = p_T - p_C = 0,05 = +5 điểm phần trăm
```

Đây là mức tăng tuyệt đối 5 điểm phần trăm, không phải 5% tương đối. Nó đo khả năng thấy xác nhận đúng hạn, không đo mức tăng số lần hoàn thành Q01 hoặc số vàng thực nhận.

Khoảng tin cậy 95% xấp xỉ cho chênh lệch hai tỷ lệ độc lập, dùng sai số chuẩn không gộp:

```text
SE = sqrt[p_T × (1 - p_T) / n_T + p_C × (1 - p_C) / n_C]
   = sqrt[0,75 × 0,25 / 5.000 + 0,70 × 0,30 / 5.000]
   ≈ 0,008916

CI_95% ≈ Delta ± 1,96 × SE
       ≈ 0,05 ± 0,017476
       ≈ [0,032524; 0,067476]
       ≈ [+3,25; +6,75] điểm phần trăm
```

Công thức xấp xỉ này phù hợp với cách phân tích hai nhánh độc lập ở đây, mỗi tài khoản chỉ đóng góp một kết quả và số quan sát thành công/thất bại đều lớn. Khoảng tin cậy phản ánh bất định lấy mẫu trong các giả định đó, không sửa được lỗi phân nhóm, đo sai hoặc bỏ mất sự kiện có hệ thống. Không diễn đạt rằng “95% người chơi được cải thiện từ 3,25 đến 6,75 điểm”.

Trong B, ước lượng lợi ích và cả cận dưới đều lớn hơn mức cải thiện có giá trị 2 điểm phần trăm. Nhưng vẫn chưa được kết luận nên mở rộng: phải xét ngưỡng bảo vệ.

### Đợt B: ngưỡng bảo vệ quyết định hành động cuối cùng

| Chỉ số | Giao diện cũ | Giao diện mới | Đối chiếu |
|---|---:|---:|---|
| Tỷ lệ phiên bị văng | 30 / 5.000 = 0,6% | 70 / 5.000 = 1,4% | Nhánh mới vượt ngưỡng 1%. |
| Cấp trùng | Không phát hiện | Không phát hiện | Không có tín hiệu cấp trùng trong dữ kiện được cung cấp. |

Mức 1,4% vi phạm quy tắc dừng dù chỉ số chính tăng. Tỷ lệ gộp 100/10.000 = 1% sẽ che việc nhánh mới vượt ngưỡng; không được dùng tỷ lệ gộp để hợp thức hóa mở rộng.

**Khuyến nghị từ B: dừng mở rộng và quay về giao diện ổn định trong khi xác minh nguyên nhân.** Đợt B đã đủ thời gian theo dõi theo kế hoạch; không cần kéo dài chỉ để chờ một kết quả an toàn hơn. Dữ liệu cho thấy tỷ lệ văng của nhánh mới vượt ngưỡng, nhưng chưa xác định được thành phần kỹ thuật cụ thể gây ra sự cố. Không gán nguyên nhân cho một bước giao diện khi chưa có bằng chứng.

</details>

<details>
<summary>Bài 4: Độ bao phủ bản ghi và sai lệch do lọc mẫu</summary>

### Vì sao không chỉ phân tích người có bản ghi hiển thị?

Ở B:

- Cũ có 4.950/5.000 = 99% tài khoản có bản ghi hiển thị; thiếu 50.
- Mới có 4.940/5.000 = 98,8%; thiếu 60.

Nếu lọc còn những người có bản ghi, tỷ lệ sẽ là 3.500/4.950 ≈ 70,71% và 3.750/4.940 ≈ 75,91%. Các con số này không còn trả lời câu hỏi trên mọi tài khoản phân nhóm. Điều kiện “có bản ghi hiển thị” xuất hiện sau phân nhóm và có thể chịu ảnh hưởng của chính giao diện hoặc lỗi thu thập. Lọc theo nó có thể chọn ra hai tập người khác nhau và bỏ các trường hợp thất bại ra ngoài đánh giá.

Cách làm đúng là giữ mẫu số phân nhóm cho chỉ số chính, đồng thời báo độ bao phủ ghi nhận và điều tra phần thiếu như một kiểm tra chất lượng dữ liệu. Không suy rằng toàn bộ phần thiếu là do văng hoặc toàn bộ là lỗi nhật ký; bảng tổng hợp chưa cho phép nối các trường hợp đó.

Hai kiểm tra phù hợp là đối chiếu nhật ký phân nhóm với đường đi đủ điều kiện → hiển thị bằng cùng khóa tài khoản/phiên và so sự kiện phía ứng dụng với dữ liệu tiếp nhận để tìm trễ, mất hoặc trùng. Cần kiểm tra thêm khả năng nối với nhật ký văng, không kết luận phần thiếu trùng hoàn toàn với phần văng chỉ từ các tổng số.

</details>

<details>
<summary>Bài 5: Kế hoạch tiếp theo và bản nháp khuyến nghị ra mắt</summary>

### Kế hoạch cho lần thử tiếp theo

Một đầu ra đạt yêu cầu có thể dùng gói kế hoạch ở mục 7, với các phần sau viết tường minh:

- **Quyết định/giả thuyết:** thử trạng thái đang kiểm tra và lấy lại kết quả cho tài khoản đủ điều kiện Q01, kỳ vọng cải thiện thấy xác nhận trong 60 giây mà không làm vượt ngưỡng an toàn. Mẫu số giữ mọi tài khoản phân nhóm 50/50, đếm tối đa một thành công mỗi tài khoản.
- **Giới hạn và cổng bắt đầu:** chỉ bắt đầu sau kiểm tra bản sửa, nhận lại và sổ thưởng; phải chốt tiêu chuẩn tuyển, cỡ mẫu, lịch có múi giờ, người theo dõi/quyết định/quay lui. Đây còn là việc cần thống nhất, không có người duyệt ngầm.
- **Thời hạn:** có thể đề xuất tuyển D0 đến D+7 như mục 5 nhưng phải xác nhận phù hợp trước chạy; chỉ phân tích khi đã kết thúc tuyển, đủ cỡ mẫu/theo dõi đã thống nhất, xử lý dữ liệu đến trễ và khóa dữ liệu. Nếu thiếu mẫu, báo chưa đủ bằng chứng; không tự gia hạn theo chiều có lợi. Dừng an toàn không chờ hết hạn.
- **Quy tắc:** dữ liệu bất thường thì không đọc tác động; vượt 1% phiên văng ở bất kỳ nhánh hoặc phát hiện cấp trùng thì dừng mở rộng; không vi phạm nhưng chưa đủ điều kiện kết luận thì giữ ổn định. Đề xuất cận dưới CI 95% ít nhất +2 điểm cho lợi ích chỉ có hiệu lực nếu được chốt trước lần chạy mới; đạt mọi cổng mới đề nghị mở rộng.

Kế hoạch tương lai không thay kết luận hiện tại của B: B đã đủ thời gian theo dõi và vượt ngưỡng văng. Vì vậy không được đề nghị kéo dài B như cách xử lý thiếu mẫu của một thử nghiệm khác.

### Bản nháp khuyến nghị gắn với quyết định ra mắt

**Bản nháp để nhóm dự án xem xét. Chưa gửi, chưa phải phê duyệt và không khẳng định đã thực hiện thay đổi.**

> Đợt A có sai lệch 60/40 ngay tại phân nhóm so với thiết kế 50/50 nên không được dùng để diễn giải tác động hoặc gộp với B. Đợt B dùng tập tài khoản khác sau khi sửa phân nhóm và xác minh lại nhật ký, đã đủ thời gian theo dõi theo kế hoạch.
>
> Ở B, giao diện mới tăng tỷ lệ tài khoản thấy xác nhận trong 60 giây từ 70% lên 75%, chênh +5 điểm phần trăm; khoảng tin cậy 95% xấp xỉ từ +3,25 đến +6,75 điểm. Tuy nhiên, tỷ lệ phiên bị văng của nhánh mới là 1,4%, vượt ngưỡng 1%, so với 0,6% ở nhánh cũ. Hai đợt không phát hiện cấp trùng, nhưng điều này không bù được việc vượt ngưỡng văng.
>
> Đề nghị dừng mở rộng và quay về giao diện ổn định trong khi xác minh nguyên nhân. Với đối tác chậm 10 ngày làm việc, có thể hoãn hoạt ảnh ăn mừng và bộ lọc lịch sử. Phạm vi bắt buộc trước ra mắt vẫn gồm kiểm tra quyền nhận, hiển thị trạng thái và đối soát số dư. Đây là đề nghị về phạm vi, không phải xác nhận các hạng mục đã hoàn tất hoặc đã được nghiệm thu. Không gọi giao diện cũ là đã đáp ứng mọi yêu cầu chỉ vì nó là nhánh ổn định hơn trong B.
>
> Chỉ mở lại thử nghiệm sau khi kiểm tra được bản sửa, luồng nhận lại và sổ thưởng. Đề xuất cho lần thử mới: xác minh phân nhóm, đối chiếu dữ liệu từ đủ điều kiện đến hiển thị, kiểm tra mất phản hồi/nhấn lại/mở lại ứng dụng, chốt cỡ mẫu và thời hạn trước khi chạy, đồng thời giữ quy tắc dừng khi vượt 1% phiên văng hoặc phát hiện cấp trùng. Người quyết định, lịch cụ thể và tiêu chí hiệu năng bổ sung còn cần được nhóm thống nhất.

Quay về giao diện ổn định là hành động giảm rủi ro của thử nghiệm; nó không tự giải quyết hết vấn đề mất phản hồi hay chứng minh sản phẩm đã sẵn sàng ra mắt. Kế hoạch ra mắt phải kiểm tra riêng các hạng mục bắt buộc mà DA01 đã nêu.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hoàn thành Q01, ghi sổ cấp thưởng và nhìn thấy xác nhận phải là ba khái niệm khác nhau trong kế hoạch?
2. Ngưỡng bảo vệ khác mục tiêu cải thiện và kiểm tra chất lượng dữ liệu ở điểm nào?
3. Khoảng tin cậy 95% có sửa được lỗi chọn mẫu hoặc mất sự kiện có hệ thống không? Vì sao?
4. Khi nào “chưa đủ bằng chứng cải thiện có giá trị” khác với “hai nhánh tương đương”?
5. Vì sao theo dõi an toàn liên tục không đồng nghĩa được dừng phân tích cố định ngay khi chỉ số chính đẹp?
6. Nếu tỷ lệ văng đúng 1% và chưa phát hiện cấp trùng thì đã đủ điều kiện mở rộng chưa? “Không phát hiện” có nghĩa bảo đảm không tồn tại không?

<details>
<summary>Đáp án câu hỏi tự kiểm tra 1–6</summary>

1. Ba mốc có thể lệch nhau: nhiệm vụ đã xong và sổ đã ghi nhưng người chơi chưa thấy do mất phản hồi. Dùng mốc UI để kết luận về hai mốc còn lại sẽ thay đổi câu hỏi sản phẩm hoặc tạo cảm giác cấp thưởng nhiều hơn khi thực ra chỉ thấy xác nhận nhanh hơn.
2. Mục tiêu cải thiện là lợi ích cần đạt; ngưỡng bảo vệ chặn mở rộng khi gây hại dù lợi ích đạt; kiểm tra dữ liệu xác định phép so sánh có đáng tin hay không. Không dùng loại này bù loại kia vì chúng trả lời ba câu hỏi khác nhau.
3. Không. CI chỉ lượng hóa bất định lấy mẫu trong các giả định của phép tính; dữ liệu thiếu có hệ thống hoặc phân nhóm sai có thể làm ước lượng lệch, kể cả CI rất hẹp.
4. Chưa đủ bằng chứng có thể do thiếu thông tin hoặc mức cải thiện chưa vượt tiêu chí đã chốt; không chứng minh hai nhánh giống nhau. Muốn kết luận tương đương phải có thiết kế, biên tương đương và phân tích phù hợp được xác định trước.
5. Dừng vì an toàn bảo vệ người dùng theo quy tắc đã chốt; dừng khi chỉ số vừa đẹp lại chọn thời điểm dựa trên lợi ích quan sát và có thể làm sai suy luận của kế hoạch cố định. Phân tích tuần tự cần phương pháp và quy tắc tiền kiểm riêng, không chỉ đổi tên việc nhìn liên tục.
6. Đúng 1% chưa “vượt” ngưỡng theo dữ kiện, nhưng vẫn phải kiểm tra dữ liệu, mức lợi ích, đủ thời gian/mẫu và quyền quyết định trước khi đề nghị mở rộng. “Không phát hiện” chỉ mô tả bằng chứng hiện có; độ đầy đủ của đối soát vẫn cần xác minh, không bảo đảm tuyệt đối không có cấp trùng.

</details>

## Checklist nghiệm thu

- [ ] Viết được quyết định, đối tượng và thay đổi được thử; không trộn hoạt ảnh/bộ lọc vào luồng xác nhận nếu không thuộc giả thuyết.
- [ ] Nêu đủ tử/mẫu số, đơn vị tài khoản, mốc đủ điều kiện và cửa sổ 60 giây; giữ cả người thiếu bản ghi/bị văng trong mẫu số.
- [ ] Khóa quy tắc nhiều lần nhấn cùng một quyền tài khoản–M01–Q01, tối đa một thành công và không đặt lại đồng hồ khi mở lại.
- [ ] Có tiêu chí cho thành công, mất phản hồi, nhấn lại và mở lại; đối soát sổ riêng với bằng chứng hiển thị.
- [ ] Kiểm tra phân nhóm 50/50, đổi nhánh, trùng và đường nối tới hiển thị; không diễn giải tác động A hoặc gộp A vào B.
- [ ] Tính riêng tỷ lệ văng từng nhánh, đối chiếu điều kiện vượt 1% và phát hiện cấp trùng; không dùng tỷ lệ gộp hoặc lợi ích để bù.
- [ ] Phân biệt mức cải thiện +2 điểm phần trăm với tiêu chí thống kê tương lai còn cần chốt; ghi đúng CI xấp xỉ và giới hạn giả định.
- [ ] Ghi cỡ mẫu, thời gian tuyển, thời gian theo dõi, khóa dữ liệu và cách xử lý thiếu mẫu/đến trễ; nếu chưa chốt thì chưa bắt đầu thử mới.
- [ ] Nêu thứ tự xử lý dữ liệu lỗi, rủi ro, chưa đủ bằng chứng và đạt mọi cổng; điều kiện dừng an toàn không chờ hết hạn.
- [ ] Ghi quyền theo dõi, quyết định, quay lui và điều kiện mở lại; không biến bản nháp thành một phê duyệt hay tuyên bố đã làm.
- [ ] Tách phạm vi bắt buộc theo DA01 với phần có thể hoãn; không coi giao diện ổn định là đã đạt mọi tiêu chí ra mắt.

## Ghi nhớ

Giá trị của biểu mẫu nằm ở tính nhất quán giữa câu hỏi, cách đo và hành động. Trong Q01, thấy xác nhận nhanh hơn là một lợi ích có bằng chứng ở B, nhưng vượt ngưỡng văng là lý do không mở rộng. Một kế hoạch tốt khiến quyết định đó rõ ràng trước khi nhóm bị cuốn theo con số tăng trưởng.


## Tài liệu tham khảo

1. [Microsoft Research: Diagnosing Sample Ratio Mismatch in A/B Testing](https://www.microsoft.com/en-us/research/articles/diagnosing-sample-ratio-mismatch-in-a-b-testing/)
   Tra cách nhận diện sai lệch tỷ lệ phân nhóm và lý do phải kiểm tra tính hợp lệ trước khi diễn giải tác động.
2. [Microsoft Research: Patterns of Trustworthy Experimentation – During-Experiment Stage](https://www.microsoft.com/en-us/research/articles/patterns-of-trustworthy-experimentation-during-experiment-stage/)
   Tra phân loại chỉ số chất lượng dữ liệu, ngưỡng bảo vệ và việc theo dõi cảnh báo trong lúc thử; không lấy thời lượng ví dụ của nguồn làm thời hạn đã duyệt cho Q01.
3. [NIST Dataplot: Difference of Proportions Confidence Interval](https://www.itl.nist.gov/div898/software/dataplot/refman1/auxillar/diffprop.htm)
   Tra công thức khoảng tin cậy cho chênh lệch hai tỷ lệ và các phương pháp; công thức chuẩn xấp xỉ trong B là một lựa chọn theo giả định mẫu lớn, không sửa được lỗi dữ liệu.
