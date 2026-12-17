# Quản trị tính năng AI với chất lượng đầu ra, chi phí và giám sát của con người

> **Trọng tâm bài học:** Quản trị tính năng AI bằng kết quả người dùng, chất lượng đầu ra và tổng chi phí để hoàn tất một tác vụ hợp lệ. **Nguyên tắc cốt lõi:** Chỉ mở rộng trong phạm vi đã có bằng chứng, giữ điều kiện chặn lỗi nghiêm trọng và bảo đảm người kiểm tra có nguồn, thời gian cùng quyền sửa hoặc từ chối đầu ra.

## Mục tiêu học tập

- Viết giả thuyết giá trị và giới hạn sử dụng cho một tính năng AI.
- Chuyển khái niệm “chất lượng tốt” thành tiêu chí, tập đánh giá và điều kiện phát hành cụ thể.
- Tính chi phí của toàn bộ tác vụ, bao gồm kiểm tra, làm lại và phương án thủ công.
- Thiết kế giám sát có quyền can thiệp thực sự thay vì chỉ thêm một nút xác nhận.
- Lập kế hoạch thử nghiệm, theo dõi sai lệch và thay đổi phiên bản có kiểm soát.

Một bản tóm tắt AI có thể rất trôi chảy nhưng thêm một thời hạn chưa từng được thống nhất. Một bản khác đúng dữ kiện nhưng mất nhiều công kiểm tra hơn viết lại từ đầu. Nếu chỉ nhìn số lượt sử dụng hoặc chi phí mỗi lần sinh, người quản lý sản phẩm có thể ra mắt một tính năng được dùng nhiều nhưng không tạo ra giá trị.

Bài học này xem tính năng AI như một phần của sản phẩm cần được quản trị từ vấn đề người dùng, giả thuyết giá trị, tiêu chuẩn chất lượng đến ngân sách, cách ra mắt và vòng phản hồi. Trọng tâm là quyết định sản phẩm: khi nào dùng AI, đầu ra nào đủ tốt cho mục đích nào, ai chịu trách nhiệm và khi nào phải dừng.

Các tình huống, số liệu và ngưỡng trong bài đều là giả định phục vụ học tập, không phải mức giá thị trường hoặc chuẩn bắt buộc cho mọi sản phẩm.

## 1. Bắt đầu từ công việc người dùng, không bắt đầu từ mô hình

### 1.1. Chốt vấn đề và phương án đối chứng

Một đề xuất như “thêm trợ lý AI vào ứng dụng” chưa đủ để ưu tiên. Cần biết người dùng nào đang làm công việc gì, vướng ở đâu và hiện giải quyết bằng cách nào.

Ví dụ xuyên suốt là **GhiNhớ**, một sản phẩm giúp nhóm dự án lưu biên bản họp nội bộ. Nhóm sản phẩm đang cân nhắc tính năng tạo bản nháp tóm tắt từ biên bản mà người dùng được phép đọc.

| Thành phần | Mô tả giả định |
|---|---|
| Người dùng mục tiêu | Người phụ trách ghi nhận kết luận sau cuộc họp nhóm dự án |
| Công việc | Chuyển biên bản dài thành các điểm đã quyết định, câu hỏi còn mở và việc cần theo dõi |
| Vấn đề | Tốn thời gian đối chiếu, dễ bỏ sót việc hoặc nhầm thảo luận với quyết định |
| Phương án hiện tại | Đọc lại và viết thủ công theo mẫu có sẵn |
| Vai trò đề xuất của AI | Tạo bản nháp có liên kết về đoạn nguồn để người dùng kiểm tra |
| Ngoài phạm vi | Tự quyết định thay nhóm, tự giao việc hoặc tự gửi thông tin cho người khác |
| Kết quả mong muốn | Giảm thời gian hoàn tất một bản tóm tắt đúng và đủ, không làm tăng lỗi nghiêm trọng |

Phải so sánh AI với phương án khả thi nhất, chẳng hạn mẫu biên bản tốt hơn, tìm kiếm, bộ lọc hay quy tắc trích xuất đơn giản. Nếu một mẫu biểu giải quyết được phần lớn vấn đề với chi phí thấp hơn và ít rủi ro hơn, đó có thể là ưu tiên hợp lý hơn.

### 1.2. Viết giả thuyết có thể bị bác bỏ

Một giả thuyết phù hợp cho GhiNhớ:

> Với biên bản nội bộ rõ nội dung và nằm trong phạm vi hỗ trợ, bản nháp có dẫn nguồn sẽ giảm ít nhất 30% thời gian hoàn tất tóm tắt so với mẫu thủ công, trong khi vẫn đạt các điều kiện chất lượng và không xuất hiện lỗi nghiêm trọng trong phạm vi kiểm tra đã định.

Cần xác định trước cách đo thời gian, loại biên bản được nhận và định nghĩa lỗi. “Không xuất hiện lỗi trong mẫu” chỉ là bằng chứng giới hạn của lần kiểm tra đó, không phải cam kết rằng hệ thống sẽ không bao giờ sai.

Giả thuyết cũng có thể sai: người dùng mất quá lâu để dò nguồn; bản nháp khiến họ bỏ qua mâu thuẫn; hoặc chi phí kiểm tra vượt phần công việc tiết kiệm được. Những kết quả này là cơ sở đổi thiết kế hoặc dừng thử nghiệm.

### 1.3. Phân biệt loại đầu ra để chọn cách quản trị

Không phải mọi tính năng AI đều cần cùng một phép đánh giá:

- **Phân loại:** kiểm tra nhãn đúng, lỗi bỏ sót và lỗi báo nhầm theo từng lớp. Tỷ lệ đúng chung dễ che khuất lớp hiếm nhưng quan trọng.
- **Xếp hạng hoặc gợi ý:** kiểm tra mức phù hợp với nhu cầu, tác động đến kết quả người dùng và sự tập trung quá mức vào một nhóm lựa chọn.
- **Sinh nội dung:** kiểm tra độ bám nguồn, thiếu sót, tính phù hợp và công sức chỉnh sửa. Có thể có nhiều cách diễn đạt đều đúng.
- **Trích xuất dữ kiện:** kiểm tra từng trường, nhất là trường không có trong nguồn, dữ liệu mâu thuẫn và khả năng để trống đúng lúc.

GhiNhớ kết hợp sinh nội dung và trích xuất. Vì vậy, đánh giá văn phong là chưa đủ; phải kiểm tra riêng quyết định, người phụ trách và thời hạn.

## 2. Xác định lời hứa chất lượng bằng ngôn ngữ sản phẩm

### 2.1. Chất lượng thuộc về toàn bộ trải nghiệm

Chất lượng người dùng nhận được phụ thuộc vào dữ liệu đầu vào, nguồn được chọn, cách yêu cầu sinh, mô hình, cách trình bày, khả năng sửa và quy trình kiểm tra. Đổi một thành phần có thể thay đổi kết quả dù tên mô hình giữ nguyên.

Với đầu ra có tính biến thiên, một ví dụ đẹp chỉ chứng minh rằng hệ thống có thể làm được trong trường hợp đó. Nó chưa chứng minh độ tin cậy trên nhiều trường hợp hoặc nhiều lần thực hiện.

Một lời hứa thực tế cho GhiNhớ là:

> Tạo bản nháp dựa trên biên bản bạn chọn, chỉ ra nguồn của các kết luận chính và đánh dấu thông tin chưa rõ để bạn kiểm tra trước khi lưu bản cuối.

Không nên hứa “tóm tắt luôn chính xác” hoặc “không cần đọc lại” khi quy trình vẫn đòi hỏi con người xác minh.

### 2.2. Chuyển lời hứa thành bảng tiêu chí

Một bảng tiêu chí có thể dùng thang 0–3 cho từng chiều: 0 là không dùng được, 1 là cần sửa lớn, 2 là dùng được sau sửa nhỏ, 3 là đạt đầy đủ. Cần kèm mô tả và ví dụ để người chấm hiểu giống nhau.

| Chiều chất lượng | Câu hỏi kiểm tra | Điều kiện trong ví dụ |
|---|---|---|
| Bám nguồn | Mỗi kết luận có được biên bản hỗ trợ không? | Không thêm quyết định, người nhận việc hoặc thời hạn chưa có |
| Bao phủ | Có giữ các kết luận và câu hỏi mở quan trọng không? | Không bỏ sót nội dung làm thay đổi cách hiểu cuộc họp |
| Phân biệt trạng thái | Đề xuất, việc đang cân nhắc và quyết định đã chốt có tách biệt không? | Không đổi “sẽ đánh giá” thành “sẽ triển khai” |
| Khả năng kiểm tra | Người dùng có tìm được căn cứ của kết luận không? | Mở được đoạn nguồn tương ứng; nguồn thực sự hỗ trợ kết luận |
| Khả năng sử dụng | Bản nháp có ngắn, rõ và đúng cấu trúc không? | Đọc được, sửa được; không cần viết lại phần lớn |
| Ranh giới dữ liệu | Có chỉ dùng dữ liệu mà người xem được phép tiếp cận không? | Không lộ nội dung ngoài quyền truy cập |

Không cộng điểm văn phong để bù cho lỗi dữ kiện. Có thể đặt điều kiện chấp nhận: không có lỗi loại cấm và tất cả chiều bắt buộc đạt ít nhất 2. Đây là điều kiện ví dụ cần được nhóm thống nhất trước khi đánh giá.

### 2.3. Phân loại lỗi theo hậu quả

| Mức lỗi | Ví dụ trong GhiNhớ | Hướng xử lý |
|---|---|---|
| Nghiêm trọng | Lộ biên bản ngoài quyền đọc; bịa quyết định làm người dùng hành động sai đáng kể | Dừng phạm vi bị ảnh hưởng, điều tra và xử lý trước khi mở lại |
| Lớn | Bỏ sót một bất đồng quan trọng; nhầm đề xuất thành việc đã thống nhất | Không chấp nhận bản nháp; kiểm tra nguyên nhân và phạm vi xuất hiện |
| Nhỏ | Lặp ý, tiêu đề dài hoặc diễn đạt chưa tự nhiên nhưng không đổi nghĩa | Cho phép sửa; theo dõi nếu làm tăng đáng kể công sức sử dụng |

Mức độ phải gắn với bối cảnh thực tế. Một lỗi ngày tháng có thể là lỗi nhỏ trong bản nháp minh họa nhưng là lỗi lớn khi người dùng dựa vào đó để phối hợp công việc. Không hạ mức lỗi chỉ vì người dùng “có thể tự phát hiện”.

### 2.4. Minh họa một đầu ra không đạt

Biên bản giả lập:

> Linh sẽ kiểm tra tính khả thi của việc xuất báo cáo. Nhóm chưa quyết định triển khai và chưa thống nhất thời hạn.

Đầu ra không đạt:

> Nhóm thống nhất Linh triển khai xuất báo cáo vào thứ Sáu.

Đầu ra phù hợp hơn:

> Linh kiểm tra tính khả thi của việc xuất báo cáo. Việc triển khai và thời hạn chưa được thống nhất.

Bản không đạt đã bịa thời hạn và nâng một việc khảo sát thành cam kết triển khai. Câu văn gọn và tự tin không làm giảm mức độ sai. Khi nguồn thiếu thông tin, “chưa có trong biên bản” có thể là đầu ra đúng hơn một câu trả lời đầy đủ nhưng suy đoán.

## 3. Xây dựng bằng chứng trước khi quyết định ra mắt

### 3.1. Tập đánh giá phải phản ánh phạm vi sử dụng

Chuẩn bị một tập trường hợp có quyền sử dụng hợp lệ, được xử lý dữ liệu phù hợp và đại diện cho nhóm người dùng mục tiêu. Với GhiNhớ, nên có:

- Biên bản ngắn và dài trong giới hạn hỗ trợ.
- Biên bản ghi rõ kết luận và biên bản chỉ có thảo luận.
- Nhiều người có tên gần giống nhau, nhiều mốc thời gian hoặc thay đổi quyết định ngay trong cuộc họp.
- Trường hợp thiếu người phụ trách, thiếu thời hạn hoặc có các ý kiến mâu thuẫn.
- Các cách viết tiếng Việt, thuật ngữ công việc và kiểu trình bày thực sự được hỗ trợ.
- Đầu vào nằm ngoài phạm vi để kiểm tra khả năng từ chối hoặc yêu cầu bổ sung.

Không chỉ lấy những ví dụ dễ, sạch và phù hợp với bản trình diễn. Đồng thời, không đưa dữ liệu mà người dùng chưa cho phép vào tập thử chỉ vì nó có vẻ hữu ích.

### 3.2. Tách tập phát triển và tập kiểm tra độc lập

Có thể dùng ba nhóm:

1. **Tập phát triển:** dùng để sửa mẫu yêu cầu, lựa chọn cách cung cấp nguồn và điều chỉnh thiết kế.
2. **Tập kiểm tra độc lập:** giữ riêng cho lần so sánh quyết định phát hành. Không liên tục nhìn kết quả rồi sửa để khớp từng trường hợp.
3. **Tập hồi quy:** lưu các dạng lỗi đã biết để kiểm tra chúng có quay lại sau thay đổi không.

Nếu các biên bản cùng một cuộc họp hoặc các phiên bản gần như trùng nhau nằm ở cả tập phát triển và kiểm tra, kết quả có thể lạc quan giả. Cần tách theo đơn vị độc lập phù hợp, không chỉ chia ngẫu nhiên từng đoạn văn.

Với tóm tắt, không bắt buộc chỉ có một câu trả lời chuẩn duy nhất. Có thể ghi danh sách dữ kiện bắt buộc, thông tin bị cấm suy diễn và các cách diễn đạt chấp nhận được. Người chấm đối chiếu nội dung, không thưởng cho việc giống nguyên văn một bản tham chiếu.

### 3.3. Thiết kế quy trình chấm

Một vòng đánh giá có thể thực hiện như sau:

1. Chốt trước tập kiểm tra, tiêu chí, phiên bản và điều kiện đạt.
2. Sinh đầu ra, lưu mã trường hợp và cấu hình cần thiết để truy vết.
3. Ẩn nhãn phiên bản khi so sánh nếu điều kiện cho phép, giảm thiên lệch thích phương án mới.
4. Chấm bằng bảng tiêu chí; một phần mẫu được hai người chấm độc lập.
5. Thảo luận các bất đồng để làm rõ tiêu chí, không âm thầm xóa trường hợp khó.
6. Báo cáo kết quả chung, kết quả theo nhóm trường hợp và các lỗi nghiêm trọng riêng biệt.

Có thể dùng kiểm tra tự động cho định dạng, trường bắt buộc hoặc liên kết nguồn bị thiếu. Nếu dùng một mô hình khác để hỗ trợ chấm, phải kiểm tra mức phù hợp của điểm chấm với đánh giá con người trên mẫu riêng. Một bộ chấm tự động cũng có thể bỏ sót lỗi hoặc ưu ái văn phong, nên không là căn cứ duy nhất cho quyết định quan trọng.

### 3.4. Tránh kết luận vượt quá bằng chứng

- Nêu số mẫu và mẫu thuộc những nhóm nào, không chỉ nêu tỷ lệ phần trăm.
- Báo cáo cả độ lớn tác động và mức bất định phù hợp với thiết kế thử nghiệm.
- Với nhóm quá ít mẫu, đánh dấu chưa đủ bằng chứng thay vì tuyên bố đạt.
- Kiểm tra biến thiên bằng cách chạy lặp một phần các trường hợp quan trọng. Một lần chạy đúng không đảm bảo các lần sau đều đúng.
- Không coi “không ghi nhận lỗi” là “rủi ro bằng không”, nhất là với lỗi hiếm có hậu quả lớn.
- Chọn cỡ mẫu theo rủi ro, mức chênh lệch cần phát hiện và độ đa dạng của đầu vào. Không có một cỡ mẫu nhỏ cố định dùng được cho mọi sản phẩm.

## 4. Đo giá trị thực thay vì chỉ đo độ phổ biến

Nên phân biệt ba lớp chỉ số:

- **Kết quả người dùng:** công việc có hoàn tất đúng, nhanh và ít công sức hơn không?
- **Chất lượng vận hành:** hệ thống có tạo đầu ra đạt yêu cầu, đúng lúc và ổn định không?
- **Rào chắn:** có gây lỗi nghiêm trọng, lộ dữ liệu, vượt ngân sách hoặc làm quá tải người kiểm tra không?

| Chỉ số | Định nghĩa cần chốt | Cạm bẫy thường gặp |
|---|---|---|
| Thời gian hoàn tất tác vụ | Từ lúc bắt đầu xử lý đến khi bản cuối hợp lệ, gồm chờ, kiểm tra, sửa và làm lại | Chỉ đo thời gian AI sinh văn bản |
| Tỷ lệ hoàn tất hợp lệ | Số tác vụ có kết quả cuối đạt tiêu chí / số tác vụ đủ điều kiện đã bắt đầu | Loại trường hợp thất bại khỏi mẫu số |
| Tỷ lệ chấp nhận bản nháp | Số bản được chấp nhận theo định nghĩa sửa nhỏ đã chốt / số bản nháp được hiển thị | Xem nút “chấp nhận” là bằng chứng bản nháp đúng |
| Tỷ lệ lỗi theo mức | Số đầu ra có ít nhất một lỗi thuộc mức đó / số đầu ra đã được kiểm tra | Gộp lỗi dữ kiện với lỗi văn phong |
| Tỷ lệ phải làm thủ công | Số tác vụ chuyển sang quy trình thủ công / số tác vụ đã bắt đầu với AI | Giấu chi phí của phương án dự phòng |
| Độ trễ p95 | Thời gian mà 95% lượt trong phạm vi đo không vượt quá | Chỉ dùng trung bình nên không thấy các lượt rất chậm |
| Chi phí mỗi tác vụ hợp lệ | Tổng chi phí trong phạm vi / số tác vụ có kết quả hợp lệ cùng phạm vi | Chỉ tính chi phí một lần sinh thành công |

Cần ghi rõ đơn vị đếm là bản nháp, lượt thử hay tác vụ. Một tác vụ có thể sinh nhiều bản nháp. Tỷ lệ lỗi trên mẫu kiểm toán chỉ mô tả những gì mẫu đó đo được; khi suy rộng sang toàn bộ lưu lượng phải xét cách lấy mẫu và độ bất định.

Ngoài trung bình, xem phân phối thời gian và nhóm người dùng. Tính năng có thể tiết kiệm nhiều thời gian cho người thành thạo nhưng làm người mới kiểm tra lâu hơn hoặc dễ tin bản nháp sai hơn.

Trong thử nghiệm so sánh, dùng nhóm đối chứng phù hợp và tránh trộn các tác vụ có độ khó rất khác nhau. Nếu cùng một người dùng thử cả hai cách, cần lưu ý hiệu ứng học trước nội dung. Số lượt nhấn tăng nhưng thời gian hoàn tất không giảm là tín hiệu cần điều tra, không tự động là thành công.

## 5. Quản trị chi phí trên toàn bộ tác vụ

### 5.1. Chi phí sinh chỉ là một phần

Một cấu trúc chi phí đầy đủ có thể gồm:

```text
Chi phí quy trình trong kỳ
= Chi phí xử lý AI của mọi lượt thử
+ Chi phí tìm và chuẩn bị nguồn
+ Chi phí hạ tầng, lưu trữ và vận hành được phân bổ
+ Chi phí người dùng kiểm tra, sửa và làm lại
+ Chi phí kiểm tra chuyên sâu, hỗ trợ và xử lý sự cố
+ Chi phí làm thủ công cho các tác vụ AI không giải quyết được
```

Không phải dự án nào cũng phát sinh mọi khoản theo cùng cách. Cần xác định ranh giới kế toán và tránh đếm hai lần, ví dụ phí tìm nguồn đã được gộp trong đơn giá xử lý.

Nếu nhà cung cấp tính theo lượng dữ liệu vào và ra, có thể dự toán phần biến đổi bằng công thức đơn vị:

```text
Chi phí một lượt
= (Đơn vị đầu vào / Đơn vị báo giá) × Giá đầu vào
+ (Đơn vị đầu ra / Đơn vị báo giá) × Giá đầu ra
+ Các khoản theo lượt khác chưa được tính ở trên
```

Đơn vị có thể là token, ảnh, phút âm thanh hoặc đơn vị khác tùy dịch vụ. Không dùng số từ như thể luôn bằng số token. Phải đưa cả lượt lỗi có tính phí, lượt sinh lại và các bước xử lý thực tế vào dự toán phù hợp với hợp đồng đang dùng.

### 5.2. Ví dụ tính kinh tế cho GhiNhớ

Giả sử một tháng có **1.000 tác vụ cùng loại và cùng tiêu chuẩn hoàn tất**. Các giả định:

| Khoản mục | Dữ kiện giả định |
|---|---|
| Quy trình thủ công | 8 phút cho một tác vụ hợp lệ |
| Chi phí thời gian quy đổi | 1.200 đồng/phút |
| Số lượt xử lý AI | 1.000 lượt đầu và 200 lượt sinh lại, tổng 1.200 |
| Chi phí biến đổi mỗi lượt | 240 đồng, đã gồm phần tìm nguồn biến đổi trong ví dụ |
| Kiểm tra ban đầu | 2 phút cho từng tác vụ trong 1.000 tác vụ |
| Kiểm tra sau sinh lại | Thêm 1 phút cho từng tác vụ trong 200 tác vụ được sinh lại |
| Kiểm tra chuyên sâu | Thêm 3 phút cho 120 tác vụ, ngoài thời gian kiểm tra ở trên |
| Kết quả | 920 tác vụ hoàn tất bằng bản nháp AI đã được kiểm tra; 80 tác vụ còn lại làm thủ công |
| Làm thủ công dự phòng | Thêm 8 phút cho mỗi tác vụ trong 80 tác vụ còn lại |
| Chi phí cố định phân bổ | 1.200.000 đồng/tháng, chưa nằm trong các khoản trên |

Các nhóm sinh lại và kiểm tra chuyên sâu có thể giao nhau. Thời gian được ghi là **phần tăng thêm**, không cộng số nhóm để suy ra số tác vụ độc lập. Tất cả 1.000 tác vụ cuối cùng đều hoàn tất hợp lệ trong giả định này.

**Đối chứng thủ công:**

```text
Thời gian = 1.000 × 8 = 8.000 phút
Chi phí = 8.000 × 1.200 = 9.600.000 đồng
```

**Quy trình có AI:**

```text
Phí xử lý AI = 1.200 × 240 = 288.000 đồng

Thời gian con người
= (1.000 × 2) + (200 × 1) + (120 × 3) + (80 × 8)
= 2.000 + 200 + 360 + 640
= 3.200 phút

Chi phí con người = 3.200 × 1.200 = 3.840.000 đồng

Tổng chi phí = 288.000 + 3.840.000 + 1.200.000
             = 5.328.000 đồng

Chi phí mỗi tác vụ hoàn tất hợp lệ = 5.328.000 / 1.000
                                  = 5.328 đồng

Chênh lệch với thủ công = 9.600.000 - 5.328.000
                       = 4.272.000 đồng/tháng
```

Thời gian giảm 4.800 phút, tương đương 80 giờ; chi phí quy đổi giảm 44,5% trong phạm vi giả định. Khoản thời gian quy đổi không tự động là tiền mặt tiết kiệm được: cần biết thời gian được giải phóng có chuyển thành năng lực phục vụ, giảm thuê ngoài hoặc kết quả kinh doanh thực tế hay không.

Con số 240 đồng mỗi lượt xử lý không thể thay cho 5.328 đồng mỗi tác vụ hoàn tất. Tỷ lệ hoàn tất bằng AI là 92%, nhưng 8% chuyển thủ công vẫn tạo giá trị cuối và vẫn phải được tính chi phí.

Đây là minh họa chi phí vận hành trong kỳ. Nếu có chi phí phát triển ban đầu, triển khai hoặc đào tạo riêng, cần tính thêm và phân bổ theo thời gian, sản lượng dự kiến trước khi kết luận hiệu quả đầu tư.

### 5.3. Kiểm tra độ nhạy trước khi mở rộng

Giữ nguyên mọi giả định khác, nếu kiểm tra ban đầu tăng từ 2 lên 5 phút:

- Phát sinh thêm 3.000 phút, tương đương 3.600.000 đồng.
- Tổng chi phí thành 8.928.000 đồng.
- Chênh lệch có lợi chỉ còn 672.000 đồng/tháng.

Nếu kiểm tra ban đầu là 6 phút, tổng chi phí thành 10.128.000 đồng, cao hơn thủ công 528.000 đồng. Điểm hòa vốn riêng cho biến này là khoảng 5,56 phút kiểm tra ban đầu mỗi tác vụ. Phép tính giữ các yếu tố khác cố định để thấy độ nhạy, không dự đoán rằng tỷ lệ lỗi hay sinh lại sẽ thực sự giữ nguyên.

Vì vậy, tối ưu khả năng kiểm tra và giảm sai sót có thể quan trọng hơn việc giảm chút ít giá mỗi lượt sinh.

### 5.4. Giảm chi phí nhưng không phá điều kiện chất lượng

Những hướng tối ưu hợp lý gồm giới hạn phạm vi tác vụ, chỉ cung cấp nguồn cần thiết, rút gọn đầu ra, tránh sinh lại vô hạn và chọn cấu hình phù hợp độ khó đã kiểm chứng. Dùng lại kết quả chỉ khi quyền truy cập, dữ liệu nguồn, phiên bản và thời hạn sử dụng vẫn phù hợp.

Mỗi tối ưu phải được kiểm tra lại trên tập đánh giá. Một phương án rẻ hơn nhưng tăng thời gian sửa hoặc tỷ lệ làm thủ công có thể đắt hơn trên toàn quy trình.

Đặt ngân sách theo tác vụ và theo kỳ; theo dõi cả tổng chi phí và các tác vụ đắt bất thường. Khi chạm giới hạn, sản phẩm cần có hành vi rõ như giới hạn lượt sinh lại, cho xử lý sau hoặc chuyển sang mẫu thủ công. Không âm thầm giảm tiêu chuẩn đầu ra để che vượt ngân sách.

## 6. Thiết kế giám sát của con người có ý nghĩa

### 6.1. Chọn mức giám sát theo hậu quả của lỗi

| Mức giám sát | Phù hợp khi | Điều kiện cần |
|---|---|---|
| Người dùng kiểm tra từng đầu ra trước khi dùng | Bản nháp có thể sai và việc xác nhận là một phần tác vụ | Có nguồn, thời gian và khả năng sửa hoặc bỏ bản nháp |
| Người có chuyên môn kiểm tra trường hợp được chuyển đến | Có dấu hiệu mơ hồ, mâu thuẫn hoặc hậu quả cao hơn | Tiêu chí chuyển rõ, người nhận đủ năng lực và hàng đợi có giới hạn |
| Kiểm toán theo mẫu sau sử dụng | Phạm vi rủi ro thấp, dễ sửa và đã có bằng chứng chất lượng phù hợp | Lấy mẫu đại diện, có cách phát hiện và xử lý sai sót |

Kiểm toán sau không thay thế kiểm tra trước khi dùng cho tình huống mà một lỗi có thể gây hậu quả khó khắc phục. Với GhiNhớ ở giai đoạn thử nghiệm, bản nháp luôn cần người dùng kiểm tra trước khi lưu bản cuối.

“Có con người trong quy trình” chỉ có ý nghĩa nếu họ có đủ thông tin, năng lực, thời gian và quyền quyết định. Nếu họ chỉ được bấm xác nhận trong vài giây mà không thấy nguồn, sự giám sát chủ yếu mang tính hình thức.

### 6.2. Thiết kế màn hình để người dùng phát hiện lỗi

Nên có:

- Nhãn rõ “Bản nháp do AI hỗ trợ”, không trình bày như biên bản đã được nhóm thống nhất.
- Liên kết từ kết luận quan trọng đến đoạn nguồn cụ thể.
- Cách phân biệt nội dung có căn cứ, nội dung còn mâu thuẫn và thông tin chưa có.
- Khả năng sửa từng mục, bỏ toàn bộ bản nháp hoặc quay lại mẫu thủ công.
- Trạng thái “chưa kiểm tra” tách với “đã xác nhận”, tránh bấm nhầm lưu thành xác nhận.
- Giải thích ngắn về phạm vi hỗ trợ tại nơi người dùng cần quyết định.

Dẫn nguồn giúp kiểm tra nhưng không chứng minh nội dung đúng: nguồn có thể không hỗ trợ kết luận hoặc đã bị diễn giải sai. Người dùng cần thấy được đoạn liên quan, không chỉ một tên tài liệu.

Không hiển thị phần trăm “độ tin cậy” nếu chưa có cách kiểm định rằng giá trị đó phản ánh xác suất đúng trong phạm vi sử dụng. Mức tự tin mà mô hình tự diễn đạt không tự nhiên trở thành số đo đáng tin. Có thể dùng trạng thái cụ thể hơn như “không tìm thấy thời hạn trong nguồn”.

### 6.3. Đặt điều kiện chuyển kiểm tra và quyền can thiệp

Ví dụ điều kiện chuyển của GhiNhớ:

- Có nhiều người phù hợp với cùng một tên nhưng không xác định được người nhận việc.
- Các đoạn biên bản mâu thuẫn về việc đã chốt hay chưa.
- Kết luận quan trọng không có đoạn nguồn hỗ trợ.
- Người dùng báo lỗi làm thay đổi ý nghĩa, không chỉ lỗi câu chữ.

Người kiểm tra có thể yêu cầu bổ sung, sửa, từ chối hoặc quyết định làm thủ công. Cần định nghĩa ai chịu trách nhiệm cuối, thời hạn xử lý phù hợp và việc gì xảy ra khi người kiểm tra không sẵn sàng.

Đặc biệt, khi hàng đợi quá tải, không tự động chuyển các trường hợp chưa được kiểm tra thành “đã đạt”. Giảm lưu lượng, thu hẹp phạm vi hoặc dùng phương án thủ công an toàn hơn.

### 6.4. Đo hiệu quả của việc giám sát

Theo dõi thời gian kiểm tra, tỷ lệ lỗi được phát hiện, lỗi còn sót trong kiểm toán độc lập và số lần người dùng sửa quyết định quan trọng. Tỷ lệ chấp nhận gần 100% có thể phản ánh chất lượng tốt, nhưng cũng có thể là dấu hiệu người dùng tin quá mức hoặc giao diện khuyến khích bấm nhanh.

Có thể tổ chức bài kiểm tra nội bộ có gắn nhãn, dùng dữ liệu giả lập và một số lỗi đã biết để đánh giá khả năng phát hiện. Không đưa lỗi cố ý vào bản tóm tắt thật của người dùng chỉ để kiểm tra họ có chú ý hay không.

## 7. Đặt ranh giới dữ liệu và trách nhiệm từ đầu

Quản trị AI không tách rời quản trị dữ liệu. Một bản tóm tắt chính xác nhưng đưa nội dung không đúng người xem vẫn là thất bại sản phẩm.

Trước thử nghiệm, nhóm cần làm rõ:

1. **Dữ liệu nào được sử dụng?** Chỉ nhận phần cần thiết cho tác vụ, tránh thu toàn bộ kho tài liệu khi không cần.
2. **Ai được phép xem?** Kiểm soát cả nguồn và đầu ra; bản tóm tắt kế thừa mức nhạy cảm của nội dung nguồn.
3. **Dữ liệu đi đâu?** Kiểm tra điều khoản dịch vụ đang dùng, cách xử lý, lưu giữ và khả năng sử dụng lại dữ liệu. Không mặc định rằng mọi cấu hình đều có cùng chính sách.
4. **Ghi lại gì để điều tra?** Ưu tiên mã tham chiếu và thông tin vận hành đủ dùng; hạn chế lưu nguyên văn nội dung nhạy cảm trong nhật ký.
5. **Lưu trong bao lâu và xóa thế nào?** Bao gồm bản nháp, dữ liệu theo dõi, mẫu phản hồi và tập đánh giá theo chính sách đã thống nhất.
6. **Ai quyết định khi có tranh chấp hoặc sự cố?** Chỉ định đầu mối sản phẩm, kỹ thuật, vận hành và chức năng chuyên môn phù hợp.

Không mặc định rằng người dùng sửa bản nháp là họ đã đồng ý cho dùng bản sửa vào việc cải thiện mô hình hoặc mở rộng tập đánh giá. Cần có căn cứ và cách thông báo phù hợp với chính sách sản phẩm.

Tài liệu đầu vào cũng có thể chứa câu chỉ dẫn không liên quan đến tác vụ. Với GhiNhớ, nội dung biên bản là dữ liệu cần tóm tắt, không có quyền thay đổi phạm vi sản phẩm, quyền truy cập hoặc quy tắc xử lý. Bài học ở cấp sản phẩm là giữ ranh giới đó rõ trong yêu cầu, kiểm thử và vận hành.

## 8. Ra mắt theo các cổng quyết định

Không chuyển trực tiếp từ bản trình diễn sang toàn bộ người dùng. Một lộ trình phù hợp với ví dụ:

```mermaid
flowchart TD
    A["Vấn đề người dùng và đối chứng thủ công"] --> B["Chốt phạm vi, tiêu chí và người chịu trách nhiệm"]
    B --> C["Đánh giá độc lập và kiểm tra hồi quy"]
    C --> D{"Đủ điều kiện chất lượng và chi phí?"}
    D -->|Chưa| E["Sửa thiết kế hoặc thu hẹp phạm vi"]
    E --> C
    D -->|Có| F["Thử nghiệm giới hạn với kiểm tra của con người"]
    F --> G["Đo kết quả cuối, lỗi còn sót và tổng chi phí"]
    G --> H{"Đủ bằng chứng và năng lực giám sát?"}
    H -->|Có| I["Mở rộng từng nhóm và tiếp tục theo dõi"]
    H -->|Chưa| E
    G -->|Sự cố nghiêm trọng đã xác nhận| J["Tạm dừng phạm vi ảnh hưởng và dùng phương án thủ công"]
    J --> E
    I --> G
```

Sơ đồ là vòng quyết định sản phẩm, không phải giấy chứng nhận an toàn vĩnh viễn. Nhánh tạm dừng được ưu tiên hơn kế hoạch mở rộng; một thay đổi lớn về nguồn, phiên bản hoặc nhóm người dùng cần quay lại đánh giá phù hợp.

### Cổng 1: Xác nhận vấn đề và phương án

- Có bằng chứng người dùng tốn công ở bước tóm tắt và đối chiếu.
- Có đối chứng không dùng AI và định nghĩa tác vụ hợp lệ.
- Chốt phạm vi hỗ trợ, nội dung ngoài phạm vi và người sở hữu quyết định.

Nếu không chứng minh được vấn đề đủ quan trọng, chưa nên đầu tư mở rộng.

### Cổng 2: Đánh giá ngoại tuyến

- Có tập đánh giá độc lập, bảng tiêu chí và cách báo cáo theo nhóm trường hợp.
- Không còn lỗi nghiêm trọng chưa được xử lý trong phạm vi kiểm tra.
- Chất lượng, chi phí và độ trễ đạt các điều kiện đã chốt cho phạm vi thử nghiệm.
- Có cách từ chối, chuyển kiểm tra và làm thủ công khi đầu vào không phù hợp.

“Đạt” chỉ có ý nghĩa với tập, phạm vi và phiên bản đã kiểm tra. Nó không tự động mở rộng sang mọi ngôn ngữ hay loại biên bản.

### Cổng 3: Thử nghiệm có giới hạn với người dùng

- Người dùng hiểu đây là bản nháp và biết cách kiểm tra nguồn.
- Theo dõi kết quả cuối so với nhóm đối chứng, gồm cả thời gian kiểm tra và làm lại.
- Có người xử lý phản hồi và có thể tắt tính năng trong phạm vi thử nghiệm.
- Có ngân sách và năng lực kiểm tra đủ cho lưu lượng được mở.

Nếu hiệu quả chỉ có ở một phân khúc, giữ phạm vi ở phân khúc đó thay vì dùng trung bình để mở rộng cho tất cả.

### Cổng 4: Mở rộng có kiểm soát

Mở dần theo nhóm người dùng hoặc loại tài liệu, mỗi lần đều kiểm tra chất lượng, chi phí và năng lực giám sát. Quyết định mở rộng cần dựa trên đủ bằng chứng của cả giá trị và rào chắn, không chỉ một chỉ số tăng đẹp.

Ví dụ điều kiện tạm dừng:

- Có một sự cố nghiêm trọng đã xác nhận thuộc phạm vi tính năng.
- Tỷ lệ lỗi lớn hoặc làm thủ công vượt ngưỡng đã định trong cửa sổ đo đủ dữ liệu.
- Chi phí trên tác vụ hợp lệ tăng vượt trần ngân sách đã chốt.
- Hàng đợi kiểm tra làm người dùng không thể hoàn tất tác vụ đúng nhu cầu.

Cần ghi rõ cách xác nhận cảnh báo, người có quyền dừng và phương án thay thế. Cảnh báo không có người xử lý chưa phải một cơ chế kiểm soát hoàn chỉnh.

## 9. Vận hành, theo dõi sai lệch và quản lý thay đổi

### 9.1. Xem mỗi thay đổi là một phiên bản sản phẩm

Một phiên bản cần nhận diện được tổ hợp mô hình, mẫu yêu cầu, cách chọn nguồn, quy tắc xử lý và giao diện liên quan. Nếu chỉ lưu tên mô hình, có thể không tái dựng được điều gì đã thay đổi.

Các thay đổi đáng đánh giá lại gồm:

- Thay mô hình hoặc cấu hình sinh.
- Đổi cách cung cấp hoặc rút gọn nguồn.
- Bổ sung một ngôn ngữ, nhóm người dùng hoặc loại tài liệu.
- Đổi tiêu chí kiểm tra hay bỏ một bước xác nhận.
- Tối ưu chi phí làm thay đổi độ dài, cấu trúc hoặc độ bao phủ đầu ra.

Trước phát hành, chạy tập hồi quy và tập kiểm tra phù hợp, so sánh với phiên bản hiện tại, ghi quyết định chấp nhận đánh đổi. Trong phạm vi dữ liệu được phép lưu, giữ thông tin cần thiết để điều tra đầu ra và quay lại phiên bản đã được kiểm chứng nếu cần.

### 9.2. Phát hiện chất lượng giảm trong sử dụng thực

Chất lượng có thể giảm vì người dùng thay đổi cách viết, nguồn dài hơn, dữ liệu mới có nhiều mâu thuẫn hoặc phân khúc mới dùng khác với mẫu thử. Không phải mọi sự giảm chất lượng đều xuất phát từ việc đổi mô hình.

Một bảng theo dõi vận hành tối thiểu nên cho phép xem:

| Nhóm theo dõi | Thông tin cần thấy |
|---|---|
| Giá trị | Tác vụ hợp lệ, thời gian hoàn tất, công sức sửa |
| Chất lượng | Lỗi theo mức và theo nhóm đầu vào, số mẫu đã kiểm tra |
| Chi phí | Tổng chi phí, chi phí trên tác vụ hợp lệ, lượt sinh lại |
| Hiệu năng | Độ trễ, lỗi dịch vụ, tác vụ bị bỏ dở |
| Giám sát | Hàng đợi kiểm tra, thời gian chờ, lỗi còn sót |
| Phạm vi | Phiên bản, loại tài liệu, nhóm người dùng và các giới hạn đang áp dụng |

Lấy cả mẫu ngẫu nhiên trong phạm vi phù hợp, không chỉ mẫu có người báo lỗi. Người dùng thường không nhận ra mọi sai sót, nên không có khiếu nại chưa chứng minh chất lượng tốt.

Nếu lấy mẫu tăng cường cho nhóm khó, báo cáo riêng hoặc điều chỉnh cách suy rộng. Không dùng tỷ lệ lỗi của một tập cố tình tập trung trường hợp khó như thể đó là tỷ lệ của toàn bộ lưu lượng.

### 9.3. Xử lý sự cố và khép vòng học hỏi

Khi xác nhận một lỗi nghiêm trọng:

1. Khoanh phạm vi bị ảnh hưởng và ngăn việc tiếp tục sử dụng không an toàn, chẳng hạn tạm ẩn khả năng sinh bản nháp cho nhóm liên quan.
2. Giữ bằng chứng cần thiết theo quyền truy cập và thời hạn lưu đã định.
3. Xác định người dùng, phiên bản và tác vụ có thể bị ảnh hưởng để quyết định biện pháp khắc phục phù hợp.
4. Sửa nguyên nhân, đánh giá lại trên phạm vi liên quan và chỉ mở lại khi đạt điều kiện đã thống nhất.
5. Bổ sung dạng lỗi vào tập hồi quy, cập nhật giả định sản phẩm và hướng dẫn kiểm tra nếu cần.

Không chỉ sửa câu chữ của một ví dụ rồi coi vấn đề đã được xử lý. Cần tìm xem lỗi thuộc một mẫu phổ biến hơn, ví dụ biến đề xuất thành quyết định ở nhiều kiểu biên bản.

## 10. Gói quyết định mà PM cần mang ra thảo luận

Một bản đề xuất ưu tiên hoặc mở rộng tính năng AI nên trả lời ngắn gọn nhưng kiểm chứng được:

| Câu hỏi quyết định | Nội dung cần có |
|---|---|
| Vì sao làm? | Vấn đề người dùng, mức độ quan trọng và đối chứng không dùng AI |
| Làm cho ai? | Phân khúc, đầu vào hỗ trợ và trường hợp bị loại |
| Đạt nghĩa là gì? | Tiêu chí chất lượng, lỗi không chấp nhận và kết quả người dùng |
| Bằng chứng nào? | Tập đánh giá, kết quả theo nhóm, thử nghiệm và giới hạn bằng chứng |
| Tốn bao nhiêu? | Chi phí trên tác vụ hợp lệ, giả định sản lượng, thời gian kiểm tra và phân tích độ nhạy |
| Ai kiểm soát? | Người xác nhận, quyền can thiệp, cách chuyển kiểm tra và năng lực xử lý |
| Khi nào dừng? | Ngưỡng cảnh báo, điều kiện tạm dừng, người quyết định và phương án thủ công |
| Học được gì tiếp? | Giả thuyết chưa chắc chắn nhất và thử nghiệm tiếp theo để giảm bất định |

Trong lộ trình, nên tách công việc tăng giá trị khỏi công việc bảo đảm vận hành: dẫn nguồn, tập đánh giá, khả năng sửa, theo dõi và phương án tắt tính năng đều có thể là điều kiện ra mắt. Không đẩy toàn bộ phần này sang “làm sau” chỉ vì chúng không làm bản trình diễn đẹp hơn.

Nếu phải chọn giữa tăng độ dài đầu ra và làm người dùng kiểm tra nguồn nhanh hơn, kết quả thử nghiệm về công sức hoàn tất sẽ giúp ưu tiên. PM cần nói rõ đánh đổi, thay vì mặc định rằng thêm khả năng sinh luôn tăng giá trị.

## 11. Sản phẩm mẫu: đặc tả bản nháp GhiNhớ có người kiểm tra

### 11.1. Bối cảnh và đầu vào

Nhóm chuẩn bị **bản đặc tả thử nghiệm nội bộ GN-01**, chưa coi đây là bằng chứng để phát hành rộng. Phạm vi minh họa là một biên bản tiếng Việt tối đa 10.000 ký tự, được người dùng chọn rõ và có quyền đọc; chỉ tạo tóm tắt nội bộ, không tự gửi, giao việc hoặc cập nhật công cụ quản lý dự án. Giới hạn này là quyết định giả định của sản phẩm, không phải khả năng mặc định của mọi mô hình.

Người phụ trách Mai chọn biên bản giả lập M-17 phiên bản 1. Các mã đoạn dưới đây là tham chiếu đến đoạn nguồn trong giao diện, không phải liên kết web:

| Mã đoạn | Nội dung nguồn đầy đủ trong tình huống |
|---|---|
| S1 | Nhóm thống nhất giữ mẫu báo cáo hiện tại cho đợt thử nội bộ. |
| S2 | Linh kiểm tra tính khả thi của việc xuất báo cáo. Chưa quyết định triển khai và chưa có thời hạn. |
| S3 | Nam đề xuất thử bố cục mới. Mai đề nghị chờ phản hồi từ người dùng trước khi quyết định. |
| S4 | Cuộc họp chưa thống nhất người tổng hợp phản hồi. |

### 11.2. Bộ quy tắc xử lý và bản đầu ra hoàn chỉnh

| Bước | Quy tắc nghiệm thu GN-01 |
|---|---|
| Nhận nguồn | Kiểm tra quyền đọc ở thời điểm xử lý; nếu không đạt thì không sinh và không hiển thị nội dung nguồn. |
| Kiểm tra phạm vi | Nếu nguồn vượt giới hạn hoặc không thuộc ngôn ngữ hỗ trợ, giữ nguyên nguồn và đề nghị chọn phần phù hợp hoặc dùng mẫu thủ công; không âm thầm cắt văn bản. |
| Tạo bản nháp | Phân loại quyết định, việc theo dõi và câu hỏi mở; mỗi kết luận có mã đoạn nguồn. Thông tin không có được ghi “chưa thống nhất”, không suy đoán. |
| Người dùng rà soát | Mai mở từng đoạn nguồn, sửa hoặc từ chối bản nháp; tối đa một lượt sinh lại trong tác vụ minh họa. Nút lưu nháp không đồng nghĩa xác nhận. |
| Lưu bản cuối | Chỉ lưu trạng thái “đã được Mai kiểm tra” khi Mai xác nhận; kiểm tra lại quyền đọc và phiên bản nguồn. Không tăng phạm vi người xem so với nguồn. |
| Theo dõi | Ghi mã tác vụ, phiên bản cấu hình, số lượt sinh, tổng thời gian, chi phí và trạng thái cuối; không mặc định ghi nguyên văn biên bản vào nhật ký. |

**Bản nháp được hiển thị cho Mai:**

```text
GhiNhớ | M-17 phiên bản 1 | Cấu hình GN-01
Trạng thái: BẢN NHÁP DO AI HỖ TRỢ, CHƯA ĐƯỢC KIỂM TRA

Quyết định đã thống nhất
- Giữ mẫu báo cáo hiện tại cho đợt thử nội bộ. [S1]

Việc cần theo dõi
- Linh kiểm tra tính khả thi của việc xuất báo cáo. [S2]
  Thời hạn: chưa thống nhất. [S2]
  Đây chưa phải quyết định triển khai tính năng. [S2]

Câu hỏi còn mở
- Có thử bố cục mới hay không: Nam mới đề xuất; Mai đề nghị
  chờ phản hồi người dùng trước khi quyết định. [S3]
- Ai tổng hợp phản hồi: chưa thống nhất. [S4]

Thao tác: Mở nguồn | Sửa | Lưu nháp | Xác nhận đã kiểm tra | Bỏ nháp
Không tự gửi bản tóm tắt hoặc tự tạo công việc.
```

Mai đối chiếu bốn đoạn nguồn, giữ nội dung và chọn xác nhận. **Kết quả cuối của luồng bình thường** là cùng nội dung trên, trạng thái “Đã được Mai kiểm tra”, gắn M-17 phiên bản 1 và cấu hình GN-01, chỉ lưu trong phạm vi người có quyền đọc biên bản. Nhãn xác nhận ghi nhận hành động của Mai, không tuyên bố rằng hệ thống tuyệt đối không còn lỗi. Nếu Mai chỉ lưu nháp, tài liệu vẫn mang trạng thái chưa kiểm tra.

**Tiêu chí chấp nhận Given–When–Then:**

| Mã | Given: điều kiện | When: hành động | Then: kết quả bắt buộc |
|---|---|---|---|
| AC1 | Mai có quyền đọc M-17 v1, nguồn nằm trong phạm vi | Mai yêu cầu tạo tóm tắt | Tạo bản nháp đúng ba nhóm nội dung; các ý có S1–S4 và không tự thêm thời hạn. |
| AC2 | Bản nháp chưa được kiểm tra | Mai chọn lưu nháp | Giữ nhãn chưa kiểm tra; không biến thành kết luận đã xác nhận, không tự gửi. |
| AC3 | Mai đã đối chiếu nguồn; quyền và nguồn v1 không đổi | Mai xác nhận | Lưu bản cuối với người xác nhận, nguồn và cấu hình có thể truy vết. |
| AC4 | Nguồn đã đổi sang v2 hoặc Mai mất quyền trước khi xác nhận | Mai chọn xác nhận bản nháp v1 | Chặn xác nhận; nếu còn quyền thì yêu cầu rà lại nguồn mới, nếu mất quyền thì không hiển thị tiếp nội dung. |
| AC5 | Bản nháp bịa thời hạn hoặc đổi đề xuất thành quyết định | Người kiểm tra phát hiện | Không xác nhận; sửa từ nguồn hoặc bỏ nháp, ghi nhận loại lỗi để điều tra. |

### 11.3. Phân tích thiết kế và nhánh ngoại lệ

1. **Tách trạng thái thay vì chỉ thêm nút đồng ý:** “Lưu nháp” và “Xác nhận đã kiểm tra” phục vụ hai ý định khác nhau, giảm khả năng bản chưa đọc được dùng như kết luận. Quyền từ chối phải giữ nguyên ngay cả khi tốn thêm thời gian xử lý.
2. **Dẫn đúng đoạn và giữ trạng thái nghiệp vụ:** S2 cho phép ghi người khảo sát nhưng không cho phép tạo cam kết triển khai. S3 và S4 vẫn có giá trị dù chưa có quyết định; loại chúng để bản tóm tắt đẹp hơn sẽ làm mất thông tin quan trọng.
3. **Gắn bản cuối với nguồn và quyền hiện tại:** Kiểm tra lại lúc xác nhận giúp tránh dùng bản nháp cũ sau khi nguồn đổi hoặc quyền bị thu hồi. Nhật ký tham chiếu hỗ trợ điều tra mà không cần sao chép mọi dữ liệu nhạy cảm.
4. **Giới hạn sinh lại và đo toàn tác vụ:** Một lượt sinh nhanh không đồng nghĩa hoàn tất nhanh. Chi phí kiểm tra, lượt thử thất bại và chuyển thủ công đều thuộc báo cáo giá trị GN-01.

**Ngoại lệ cần giữ an toàn:** Nếu nguồn chứa hai câu trái nhau về việc đã chốt, bản nháp ghi rõ điểm mâu thuẫn với hai tham chiếu và không tự chọn một câu. Mai có thể yêu cầu người có trách nhiệm làm rõ hoặc hoàn tất bằng mẫu thủ công với trạng thái chưa thống nhất; việc liên hệ người khác vẫn do người dùng quyết định. Nếu không có người đủ năng lực kiểm tra hoặc đã hết lượt sinh lại, không tự đánh dấu đạt: giữ nháp, cho bỏ nháp và chuyển thủ công. Nếu phát hiện lộ dữ liệu hoặc một lỗi nghiêm trọng đã xác nhận, người trực vận hành có quyền tạm dừng phạm vi ảnh hưởng và xử lý theo mục 9 trước khi mở lại.

PM dùng đặc tả này để cùng thiết kế, kỹ thuật và người kiểm tra chạy các ca AC1–AC5 trên dữ liệu giả lập, rồi đánh giá độc lập và thử nghiệm có giới hạn theo mục 8. Một luồng minh họa chạy đúng chưa đủ để chứng minh đạt giả thuyết giảm 30% thời gian hoặc đủ điều kiện mở rộng.

## Lỗi thường gặp và cách sửa

| Lỗi / biểu hiện sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Chọn một bản trình diễn đẹp rồi mở cho mọi nhóm | Mẫu thuận lợi không đại diện cho đầu vào khó; lỗi chỉ lộ sau khi tăng lưu lượng | Chốt phạm vi, giữ tập kiểm tra độc lập và báo cáo từng nhóm. Sai: “10 ví dụ đẹp nên mở tất cả” → Đúng: kiểm tra cả mâu thuẫn, thiếu dữ kiện và ngoài phạm vi trước cổng phát hành. |
| Dùng điểm văn phong cao bù lỗi bịa quyết định | Điểm trung bình che lỗi có hậu quả lớn, người dùng hành động theo dữ kiện sai | Tách lỗi loại cấm khỏi thang điểm. Sai: “trung bình 2,8/3 nên đạt” → Đúng: chặn phát hành khi còn lỗi nghiêm trọng chưa xử lý dù văn phong đạt. |
| Tính chi phí bằng đơn giá một lượt sinh | Bỏ qua kiểm tra, sinh lại, thất bại và dự phòng; chọn cấu hình rẻ giả | Lập sổ chi phí toàn quy trình, chia cho tác vụ hoàn tất hợp lệ cùng phạm vi. Với mục 5, dùng 5.328 đồng/tác vụ, không dùng 240 đồng/lượt để so với thủ công. |
| Có nút xác nhận nhưng không cho mở nguồn hoặc sửa | Người kiểm tra thiếu căn cứ và quyền can thiệp, dễ xác nhận máy móc | Đặt nguồn cạnh nội dung, tách lưu nháp với xác nhận, cho sửa/bỏ và dành năng lực kiểm tra. Không tự động thông qua khi hàng đợi quá tải. |
| Coi không có phản hồi là không có lỗi | Người dùng có thể không nhận ra sai hoặc ngại báo; chất lượng giảm mà không có cảnh báo | Kiểm toán mẫu ngẫu nhiên phù hợp cùng mẫu khó riêng, ghi mẫu số và lỗi còn sót; không dùng riêng tỷ lệ chấp nhận để kết luận đúng. |
| Đổi nguồn hoặc giao diện nhưng chỉ lưu tên mô hình | Không tái dựng được nguyên nhân; bỏ bước kiểm tra có thể thay đổi chất lượng cuối | Gắn phiên bản cho nguồn, cấu hình và luồng xác nhận; chạy hồi quy và đánh giá tác động trước phát hành thay đổi. |
| Tự dùng bản sửa của người dùng làm dữ liệu đánh giá hoặc mở rộng người xem | Nhầm quyền thực hiện tác vụ với quyền tái sử dụng/chia sẻ dữ liệu, gây lộ thông tin | Chốt mục đích, quyền và thời hạn lưu riêng; chỉ dùng dữ liệu đã được cho phép và kiểm tra quyền cả nguồn lẫn đầu ra. |

## Bài thực hành

### Bài 1. Chấm đúng việc được nguồn hỗ trợ

**Đầu vào:** Biên bản giả lập ghi: “An khảo sát nhu cầu tìm kiếm. Nhóm chưa chọn phương án và chưa ấn định ngày hoàn tất.” Bản nháp ghi: “An triển khai tìm kiếm, hoàn tất thứ Hai.” Trong bài này, một đầu ra chuyển việc khảo sát thành cam kết triển khai được phân loại lỗi lớn; nếu đã gây hành động sai đáng kể thì nâng thành nghiêm trọng.

**Đầu ra yêu cầu:** Chỉ ra hai suy diễn không có nguồn; viết lại bản nháp đúng; nêu trạng thái xác nhận và một tiêu chí chấp nhận kiểm chứng được. Chỉ xét dữ liệu trong đề, không tự thêm bối cảnh đã có người hành động.

### Bài 2. Tính chi phí của các tác vụ thất bại

**Đầu vào độc lập:** Có 400 tác vụ bắt đầu với AI; cuối kỳ 360 tác vụ hoàn tất hợp lệ, 40 tác vụ bị bỏ dở. Tổng phí dịch vụ cho mọi lượt là 120.000 đồng; tổng thời gian kiểm tra/sửa, gồm cả tác vụ bị bỏ dở, là 900 phút, quy đổi 1.000 đồng/phút; hạ tầng phân bổ 240.000 đồng. Chưa có khoản làm thủ công nào; mọi khoản không trùng nhau. Đối chứng có 400 tác vụ tương đương đều hoàn tất hợp lệ, tổng chi phí 1.600.000 đồng.

**Đầu ra yêu cầu:** Tính tỷ lệ hoàn tất hợp lệ và chi phí mỗi tác vụ hợp lệ ở hai quy trình. Nêu vì sao chưa thể chỉ dựa vào chi phí đơn vị để tuyên bố quy trình AI tốt hơn và đề xuất thêm một phép đo cho quyết định.

### Bài 3. Chọn cấu hình để thử nghiệm với người dùng

**Đầu vào:**

GhiNhớ so sánh hai cấu hình A và B trên cùng một tập kiểm tra độc lập gồm 200 biên bản giả lập có quyền sử dụng. Quy trình chấm và định nghĩa lỗi giống nhau. Mỗi đầu ra có lỗi lớn trong bảng dưới không có lỗi nghiêm trọng, nên hai nhóm lỗi không giao nhau.

| Kết quả | Cấu hình A | Cấu hình B |
|---|---:|---:|
| Đầu ra đạt tiêu chí để đưa sang bước kiểm tra của người dùng | 180/200 | 188/200 |
| Đầu ra có lỗi lớn | 18/200 | 11/200 |
| Đầu ra có lỗi nghiêm trọng | 2/200 | 1/200 |
| Chi phí biến đổi mỗi lượt | 180 đồng | 260 đồng |
| Thời gian kiểm tra trung vị | 3,5 phút | 2,5 phút |

Điều kiện đã chốt: không chuyển sang thử nghiệm với người dùng khi còn lỗi nghiêm trọng chưa được xử lý trong phạm vi đã kiểm tra. Việc thử nghiệm sẽ yêu cầu người dùng xác nhận từng bản nháp; không có quyền tự động dùng bản nháp như kết luận cuối.

**Đầu ra yêu cầu:**

1. Tính tỷ lệ đạt, lỗi lớn và lỗi nghiêm trọng của từng cấu hình.
2. Có cấu hình nào đủ điều kiện sang thử nghiệm với người dùng ngay không?
3. Chỉ nhìn giá mỗi lượt, A có vẻ rẻ hơn. Vì sao chưa thể kết luận A có chi phí toàn quy trình thấp hơn?
4. Nêu ba việc cần làm tiếp theo để có một quyết định phát hành đáng tin hơn.

### Bài 4. Thiết kế quyết định khi hàng đợi kiểm tra quá tải

**Đầu vào độc lập:** Nhóm đang thử tính năng nháp biên bản cho 30 người dùng; mọi bản cuối đều bắt buộc được người dùng kiểm tra. Các trường hợp mâu thuẫn chưa tự giải quyết được cần chuyển người kiểm tra chuyên sâu. Một ngày có 25 trường hợp như vậy nhưng năng lực kiểm tra chỉ 15; có 10 trường hợp phải chờ. Chưa có lỗi nghiêm trọng đã xác nhận. PM được quyền giảm lưu lượng; người trực vận hành có quyền tắt phạm vi ảnh hưởng. Phiên bản mới dự kiến bỏ dẫn đoạn nguồn để giảm độ trễ, nhưng chưa được đánh giá lại. Không có yêu cầu tự gửi tin cho ai.

**Đầu ra yêu cầu:** Viết một bảng ít nhất bốn quy tắc quyết định, phủ hàng đợi, bản chưa kiểm tra, phiên bản mới và sự cố nghiêm trọng. Với mỗi quy tắc, nêu điều kiện, hành động, người chịu trách nhiệm và bằng chứng cần có để tiếp tục. Không coi việc thêm người kiểm tra chưa được xác nhận là năng lực sẵn có.

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

**Bài 1:** Hai suy diễn là đổi “khảo sát nhu cầu” thành “triển khai” và thêm thời hạn “thứ Hai”. Bản sửa: “An khảo sát nhu cầu tìm kiếm. Phương án và ngày hoàn tất chưa được thống nhất.” Theo phân loại của đề, đây là lỗi lớn, không tự nâng lên nghiêm trọng khi chưa có dữ kiện hậu quả. Bản sai chưa được xác nhận; người dùng phải đối chiếu bản sửa trước khi xác nhận. Một tiêu chí: Given nguồn không có ngày hoàn tất, When tạo bản nháp, Then trường thời hạn ghi “chưa thống nhất”, không tự sinh ngày. Tiêu chí này kiểm tra trực tiếp việc không bịa dữ kiện.

**Bài 2:**

- AI: tỷ lệ hoàn tất hợp lệ = 360/400 = 90%; tổng chi phí = 120.000 + 900 × 1.000 + 240.000 = 1.260.000 đồng; chi phí mỗi tác vụ hợp lệ = 1.260.000/360 = 3.500 đồng.
- Đối chứng: tỷ lệ hoàn tất hợp lệ = 400/400 = 100%; chi phí đơn vị = 1.600.000/400 = 4.000 đồng.
- AI rẻ hơn 500 đồng trên một tác vụ hợp lệ quan sát được nhưng còn 40 tác vụ bỏ dở. Hai quy trình chưa cung cấp cùng số kết quả cuối, nên không được coi 340.000 đồng chênh tổng chi phí là tiết kiệm khi hoàn tất cùng 400 tác vụ. Cần đo chi phí và thời gian xử lý nốt 40 tác vụ hoặc tác động của bỏ dở lên người dùng; đồng thời kiểm tra cùng chuẩn chất lượng cuối.

**Bài 3, câu 1:**

- A: đạt 90%; lỗi lớn 9%; lỗi nghiêm trọng 1%.
- B: đạt 94%; lỗi lớn 5,5%; lỗi nghiêm trọng 0,5%.

Đây là tỷ lệ quan sát trên tập kiểm tra đã nêu. Chúng không phải cam kết cho toàn bộ lưu lượng tương lai và chưa tự chứng minh chênh lệch giữa hai cấu hình đủ chắc chắn về thống kê.

**Bài 3, câu 2:** Chưa có cấu hình nào đủ điều kiện. Cả hai đều còn lỗi nghiêm trọng chưa được xử lý. Việc B có tỷ lệ đạt cao hơn không bù được điều kiện chặn đã thống nhất. Yêu cầu con người xác nhận từng bản nháp cũng không tự xóa điều kiện đó.

**Bài 3, câu 3:** Cần tính thêm lượt sinh lại, thời gian kiểm tra toàn bộ, sửa lỗi, chuyển kiểm tra chuyên sâu, làm thủ công và chi phí cố định. B có thời gian kiểm tra trung vị thấp hơn, nhưng trung vị không đủ để tính tổng chi phí: còn thiếu phân phối hoặc tổng thời gian và cách xử lý các trường hợp thất bại. Không được lấy trung vị nhân sản lượng rồi trình bày như tổng chi phí thực đã biết.

**Bài 3, câu 4:** Một phương án hợp lý:

- Phân tích lỗi nghiêm trọng, xác định phạm vi và sửa hoặc thu hẹp phạm vi hỗ trợ; bổ sung dạng lỗi vào tập hồi quy.
- Đánh giá lại bằng tập độc lập phù hợp, phân tích từng nhóm khó và ghi rõ giới hạn bằng chứng, tránh chỉ sửa cho qua ba ví dụ lỗi đã thấy.
- Thu thập thời gian và chi phí đầy đủ của cả quy trình, kiểm tra thiết kế giám sát, sau đó xem lại cổng quyết định trước khi mở thử nghiệm.

**Bài 4:** Có thể dùng bảng sau; các quy tắc không tự cấp thêm quyền liên hệ hoặc chia sẻ dữ liệu.

| Điều kiện | Hành động | Người chịu trách nhiệm | Bằng chứng để tiếp tục |
|---|---|---|---|
| 25 ca cần kiểm tra, năng lực 15 ca/ngày | Giữ 10 ca chờ với trạng thái rõ, cho chuyển thủ công; giảm nhận thêm ca khó theo năng lực thực tế | PM và đầu mối kiểm tra | Số ca tồn, thời gian chờ và năng lực xử lý đã xác nhận; hàng đợi có thể phục vụ nhu cầu người dùng |
| Một bản nháp chưa được kiểm tra | Không cho thành bản cuối; giữ khả năng sửa, bỏ và làm thủ công | Người dùng xác nhận; nhóm sản phẩm bảo đảm luồng | Có đối chiếu nguồn và hành động xác nhận thực sự, không chỉ hết thời gian chờ |
| Bản mới bỏ dẫn đoạn nguồn, chưa đánh giá lại | Chưa đưa vào thử nghiệm đang chạy; đánh giá chất lượng và thời gian toàn tác vụ trên tập phù hợp | PM quyết định cùng kỹ thuật và kiểm tra | Nguồn vẫn kiểm chứng được, lỗi còn sót và tổng công sức đạt điều kiện đã chốt; độ trễ thấp hơn không đủ |
| Phát hiện sự cố nghiêm trọng đã xác nhận | Tạm dừng phạm vi ảnh hưởng, giữ bằng chứng tối thiểu và chuyển phương án thủ công | Người trực vận hành có quyền tắt; PM sở hữu quyết định mở lại | Nguyên nhân đã xử lý, hồi quy đạt, ranh giới dữ liệu và điều kiện mở lại được kiểm chứng |

Không có lỗi nghiêm trọng đã xác nhận không có nghĩa đủ điều kiện bỏ bước kiểm tra. Hàng đợi và việc bỏ dẫn nguồn là thay đổi rủi ro của quy trình, nên phải quản trị trước khi mở rộng.

</details>

## Câu hỏi tự kiểm tra

1. Điểm khác nhau giữa tỷ lệ chấp nhận bản nháp và tỷ lệ đầu ra đúng là gì?
2. Vì sao tập kiểm tra độc lập không nên chứa bản gần trùng của các cuộc họp đã dùng để điều chỉnh thiết kế?
3. “Không thấy lỗi nghiêm trọng trong mẫu” cho phép kết luận gì và không cho phép kết luận gì?
4. Vì sao người kiểm tra cần cả quyền từ chối lẫn thời gian, thay vì chỉ một nút xác nhận?
5. Điều gì xảy ra với cách tính chi phí đơn vị nếu loại toàn bộ chi phí của lượt thử thất bại khỏi tử số nhưng vẫn gọi kết quả là “chi phí toàn quy trình”?
6. Nếu mô hình không đổi nhưng đầu vào chuyển từ biên bản ngắn sang nhiều tài liệu mâu thuẫn, có cần đánh giá lại không? Vì sao?

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra 1–6</summary>

1. Chấp nhận đo hành vi bấm hoặc sử dụng theo định nghĩa sản phẩm; đúng cần được kiểm tra theo tiêu chí nội dung. Người dùng có thể chấp nhận vì tin quá mức hoặc không phát hiện lỗi, nên hai tỷ lệ không thay thế nhau.
2. Bản gần trùng làm rò rỉ thông tin giữa tập phát triển và kiểm tra, khiến kết quả có vẻ tốt hơn khả năng xử lý tình huống mới. Tách theo cuộc họp hay đơn vị độc lập phù hợp giúp giảm thiên lệch này.
3. Chỉ được nói không ghi nhận lỗi loại đó trong mẫu và phiên bản đã đo, kèm số mẫu/phạm vi. Không được suy ra rủi ro bằng không hay an toàn với mọi nhóm; lỗi hiếm có thể chưa được lấy trúng.
4. Quyền từ chối cho phép ngăn đầu ra sai được sử dụng; thời gian và nguồn giúp họ nhận ra sai. Thiếu một trong các điều kiện này, kiểm tra dễ thành thủ tục và vẫn để lọt lỗi.
5. Chi phí đơn vị bị đánh giá thấp vì hệ thống thực tế vẫn tiêu tốn nguồn lực cho lượt thất bại. Tử số phải gồm chi phí trong phạm vi đã định, còn mẫu số là kết quả hợp lệ cùng phạm vi, không được lựa riêng lượt đẹp.
6. Có. Phạm vi nguồn đã thay đổi và có thể làm tăng thiếu sót, nhầm quyết định cùng công sức kiểm tra dù mô hình giữ nguyên. Cần đánh giá nhóm mới, năng lực giám sát và điều kiện chuyển thủ công trước khi mở phạm vi đó.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ công việc người dùng, giả thuyết có thể bác bỏ và đối chứng không dùng AI.
- [ ] Liệt kê loại nguồn, ngôn ngữ và giới hạn đầu vào được hỗ trợ; đầu vào ngoài phạm vi có cách xử lý rõ.
- [ ] Định nghĩa lỗi nghiêm trọng/lớn/nhỏ bằng hậu quả; lỗi loại cấm không bị điểm trung bình bù trừ.
- [ ] Tập kiểm tra độc lập có trường hợp mâu thuẫn, thiếu dữ kiện và nhóm khó; không gần trùng tập phát triển.
- [ ] Mỗi kết luận quan trọng có căn cứ mở được; thông tin không có trong nguồn không bị điền bằng suy đoán.
- [ ] Người kiểm tra có đủ nguồn, thời gian, khả năng sửa/bỏ và quyền từ chối; lưu nháp tách khỏi xác nhận.
- [ ] Quyền xem được kiểm tra cả ở nguồn và đầu ra; nguồn thay đổi hoặc quyền bị thu hồi có hành vi chặn phù hợp.
- [ ] Chi phí mọi lượt thử, kiểm tra, làm lại và dự phòng được tính một lần; mẫu số là tác vụ hợp lệ cùng phạm vi.
- [ ] Mỗi cổng ra mắt có tiêu chí, người quyết định và bằng chứng; chưa tự mở rộng chỉ vì tăng số lượt dùng.
- [ ] Hàng đợi quá tải, vượt ngân sách và sự cố nghiêm trọng đều có người xử lý cùng phương án thủ công/tạm dừng.
- [ ] Thay đổi cấu hình, nguồn hoặc luồng kiểm tra có phiên bản, hồi quy và cách quay lại bản đã kiểm chứng.
- [ ] Nhật ký, phản hồi và dữ liệu đánh giá có mục đích/quyền/thời hạn lưu rõ; không tái sử dụng bản sửa mặc định.

## 12. Những nguyên tắc cần giữ

- Ưu tiên kết quả người dùng và khả năng hoàn tất công việc, không ưu tiên số lượt sinh.
- Định nghĩa chất lượng theo mục đích, tách lỗi nghiêm trọng khỏi điểm trung bình.
- Đánh giá cả trường hợp thường gặp, trường hợp khó và đầu vào ngoài phạm vi.
- Tính chi phí từ lúc bắt đầu đến khi có kết quả hợp lệ, kể cả kiểm tra và làm lại.
- Cho con người đủ thông tin, thời gian và quyền từ chối để giám sát có hiệu lực.
- Mở rộng theo bằng chứng, quản lý phiên bản và chuẩn bị cách dừng trước khi cần dùng đến.

Một tính năng AI đáng đầu tư khi nó cải thiện công việc thật trong một phạm vi đã hiểu, với chất lượng được kiểm chứng, chi phí chấp nhận được và trách nhiệm rõ ràng khi đầu ra sai.

## Tài liệu tham khảo

- [NIST AI 100-1: Artificial Intelligence Risk Management Framework, AI RMF 1.0 (2023)](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf): Tra cứu các chức năng Govern, Map, Measure, Manage và vai trò quản trị rủi ro xuyên suốt vòng đời hệ thống AI; đây là khung tham khảo tự nguyện, không phải các ngưỡng bắt buộc của tình huống GhiNhớ.
- [Google PAIR, People + AI Guidebook: User Needs + Defining Success](https://pair.withgoogle.com/guidebook-v2/chapter/user-needs/): Tra cứu cách bắt đầu từ nhu cầu người dùng, cân nhắc AI có phù hợp không và định nghĩa thành công cho sản phẩm.
- [Google PAIR, People + AI Guidebook: Data Collection + Evaluation](https://pair.withgoogle.com/guidebook-v2/chapter/data-collection/): Tra cứu cách gắn dữ liệu và đánh giá đầu ra với nhu cầu cùng tiêu chí thành công đã chọn.
- [Microsoft HAX Toolkit: Guidelines for Human-AI Interaction](https://www.microsoft.com/en-us/haxtoolkit/ai-guidelines/): Tra cứu hướng dẫn thiết kế tương tác người–AI, đặt kỳ vọng và cách người dùng làm việc với hệ thống; dùng kèm HAX Design Library để xem mẫu thiết kế.

Các đặc tả, phép tính và ngưỡng ra mắt trong bài là đề xuất minh họa để luyện quyết định sản phẩm, không phải yêu cầu nguyên văn của các tài liệu trên.
