# Chọn dự án làm hồ sơ năng lực và phân biệt đóng góp cá nhân với kết quả của nhóm

Một hồ sơ năng lực BA tốt không cần dự án lớn nhất. Nó cần một vấn đề có thật trong phạm vi được phép sử dụng, phần việc cá nhân có thể kiểm chứng và một lập luận trung thực về kết quả. Với bài mô phỏng, phải ghi rõ đó là mô phỏng, không trình bày như kinh nghiệm triển khai thật.

Bài học này dùng dự án giả lập rút ngắn thời gian duyệt mua hàng để luyện cách chọn dự án, chọn minh chứng và kể câu chuyện nghề nghiệp. Trọng tâm không phải làm đẹp tài liệu mà là trả lời được: **Bạn đã làm gì, ai quyết định, bằng chứng ở đâu và kết luận đi xa đến mức nào?**

## 1. Kết quả học tập

Sau bài này, bạn có thể:

- Chọn một dự án phù hợp với năng lực muốn chứng minh, thay vì chọn theo tên khách hàng hoặc quy mô ngân sách.
- Tách đầu ra do BA thực hiện, quyết định thuộc cấp có thẩm quyền và kết quả chung của nhóm.
- Xây dựng một trang portfolio có vấn đề, hai phương án, vai trò, bằng chứng kiểm thử và giới hạn kết luận.
- Trình bày số liệu cải tiến mà không biến tương quan thành quan hệ nhân quả hoặc nhận toàn bộ công lao.
- Nhận ra khi kết quả UAT tốt vẫn chưa đủ để tuyên bố sẵn sàng triển khai.

## 2. Chọn dự án theo bằng chứng, không theo độ hoành tráng

Portfolio là tập hợp minh chứng có chọn lọc. Nó không phải danh sách mọi nhiệm vụ bạn từng được giao, cũng không phải bản sao đầy đủ hồ sơ của tổ chức.

Một dự án nhỏ về quy tắc duyệt có thể thể hiện năng lực BA rõ hơn một dự án chuyển đổi lớn nếu bạn trực tiếp làm rõ yêu cầu, xử lý ca biên và truy vết đến kiểm thử. Ngược lại, tên dự án lớn không bù được việc bạn không xác định được phần việc của mình.

### 2.1. Kiểm tra điều kiện trước khi chấm điểm

Chỉ cân nhắc đưa dự án vào portfolio khi đáp ứng các điều kiện sau:

1. **Được phép sử dụng:** có quyền chia sẻ phần thông tin sẽ xuất hiện. Việc từng tham gia dự án không tự động cho phép công bố dữ liệu, ảnh màn hình hay tài liệu của dự án.
2. **Có thể bảo vệ tính riêng tư:** loại thông tin khách hàng, người dùng, tài khoản, giá và điều khoản nhạy cảm. Đổi tên chưa chắc đã đủ nếu tổ hợp số liệu vẫn nhận diện được tổ chức.
3. **Có phần việc cá nhân xác định:** biết mình tạo, sửa, rà soát hay điều phối đầu ra nào.
4. **Có bằng chứng phù hợp:** đủ để giải thích cách làm, không chỉ có lời kể về kết quả.

Nếu chưa có quyền chia sẻ, có thể viết lại một tình huống mô phỏng từ đầu bằng dữ liệu giả lập. Không mang dữ liệu thật vào bản mô phỏng rồi chỉ đổi tên. Ghi rõ những phần được dựng lại và không dùng nó để chứng minh bạn đã thực hiện một dự án thật.

### 2.2. Bảng chọn dự án

Đây là thang tự chọn bài, không phải chuẩn đánh giá chức danh hoặc tiêu chuẩn tuyển dụng.

| Tiêu chí | 0 điểm | 1 điểm | 2 điểm |
|---|---|---|---|
| Vấn đề và phạm vi | Chỉ có tên dự án | Có vấn đề nhưng phạm vi mơ hồ | Nêu được đối tượng, vấn đề, phạm vi và điều không làm |
| Đóng góp cá nhân | Chỉ nói “nhóm đã làm” | Có nhiệm vụ nhưng chưa rõ đầu ra | Có đầu ra, phần việc và người rà soát hoặc quyết định |
| Truy vết bằng chứng | Chỉ có lời kể | Có tài liệu rời rạc | Nối được nhu cầu, quy tắc, kiểm thử và nhận xét |
| Phân tích lựa chọn | Chỉ nêu phương án đã dùng | Có phương án khác nhưng thiếu đánh đổi | Giải thích được ít nhất hai phương án và căn cứ đề xuất |
| Kết quả và giới hạn | Khẳng định chung chung | Có số liệu nhưng thiếu phạm vi đo | Có cách đo, kết quả và giới hạn kết luận |

Không chọn máy móc theo tổng điểm. Nếu mục tiêu là chứng minh năng lực phân tích quy tắc, một bảng quyết định có ca biên và truy vết tốt đáng ưu tiên hơn một bộ ảnh giao diện đẹp. Nếu thiếu minh chứng về kết quả, vẫn có thể dùng dự án để chứng minh quá trình phân tích, nhưng phải nói rõ chưa có dữ liệu đánh giá sau thay đổi.

## 3. Hồ sơ giả lập: rút ngắn thời gian duyệt mua hàng

### 3.1. Bối cảnh và trách nhiệm

Nhóm muốn giảm ít nhất 30% thời gian chờ duyệt mua hàng. Trong tình huống này:

- BA khảo sát quy trình, lập bảng quyết định và thiết kế ca UAT.
- Nhóm phát triển cấu hình luồng.
- Chủ quy trình duyệt chính sách.
- Hội đồng quyết định triển khai.
- Người đề nghị không được tự duyệt.

UAT là kiểm thử chấp nhận của người dùng đối với yêu cầu đã thống nhất. BA chuẩn bị ca UAT không có nghĩa là BA tự ký chấp nhận nghiệp vụ hoặc tự quyết định đưa hệ thống vào sử dụng.

| Việc hoặc quyết định | Phần việc BA có thể nêu | Không được nhận thành phần việc của BA |
|---|---|---|
| Làm rõ vấn đề | Tổng hợp phát hiện khảo sát, mô tả điểm chờ và câu hỏi còn mở | Tự đặt chính sách duyệt thay chủ quy trình |
| Quy tắc nghiệp vụ | Chuyển chính sách thành điều kiện rõ ràng, phát hiện thiếu hoặc mâu thuẫn | Tuyên bố mình ban hành ngưỡng duyệt |
| Cấu hình | Giải thích yêu cầu, hỗ trợ làm rõ khi có câu hỏi | Nhận là người cấu hình nếu nhóm phát triển thực hiện |
| UAT | Thiết kế ca, nối ca với quy tắc, tổng hợp kết quả được ghi nhận | Nhận toàn bộ công kiểm thử hoặc quyền ký chỉ vì đã soạn ca |
| Triển khai | Nêu rủi ro, phương án, điều kiện kiểm tra lại và kiến nghị | Nhận quyền quyết định của hội đồng |
| Kết quả cải tiến | Báo cáo số đo, giải thích phần đóng góp và giới hạn | Quy toàn bộ thay đổi số đo cho một cá nhân |

Cùng một người có thể kiêm nhiều vai trò ở tổ chức khác. Portfolio phải mô tả phân công của dự án cụ thể, không suy quyền quyết định từ tên chức danh.

### 3.2. Quy tắc cần giữ đúng

Thứ tự kiểm tra là một phần của yêu cầu:

1. Kiểm tra số tiền là **số nguyên dương**. Không hợp lệ thì báo lỗi dữ liệu; chưa xét chứng từ hoặc cấp duyệt.
2. Nếu số tiền hợp lệ nhưng thiếu chứng từ, trả lại để bổ sung; **chưa chọn cấp duyệt**.
3. Nếu hợp lệ và đủ chứng từ:
   - Dưới 20.000.000 đồng: trưởng bộ phận duyệt.
   - Từ 20.000.000 đồng: giám đốc duyệt.
4. Không cho người đề nghị tự duyệt. Nếu người được xác định theo cấp duyệt cũng là người đề nghị, phải xử lý theo cơ chế thay thế đã được người có thẩm quyền thống nhất. Không tự bịa người duyệt thay trong portfolio.

Một bảng quy tắc ngắn nhưng đúng thứ tự thể hiện năng lực tốt hơn sơ đồ phức tạp mà đưa phiếu thiếu chứng từ đến cấp duyệt.

| Mã minh họa | Dữ liệu đầu vào | Kết quả mong đợi |
|---|---|---|
| UAT-01 | 0 đồng, đủ chứng từ | Báo số tiền không hợp lệ; chưa chọn cấp duyệt |
| UAT-02 | 19.999.999,5 đồng, đủ chứng từ | Báo số tiền không phải số nguyên; chưa chọn cấp duyệt |
| UAT-03 | 20.000.000 đồng, thiếu chứng từ | Trả bổ sung; chưa giao giám đốc duyệt |
| UAT-04 | 19.999.999 đồng, đủ chứng từ | Chọn trưởng bộ phận, đồng thời kiểm tra không tự duyệt |
| UAT-05 | 20.000.000 đồng, đủ chứng từ | Chọn giám đốc, đồng thời kiểm tra không tự duyệt |
| UAT-06 | Phiếu đủ điều kiện nhưng người đề nghị trùng người sẽ duyệt | Chặn tự duyệt; không coi là xử lý xong nếu chưa có cơ chế thay thế được duyệt |

Đây là **ca thiết kế minh họa**, không phải nhật ký đã chạy kiểm thử. Muốn dùng chúng làm bằng chứng UAT đã đạt, cần bổ sung kết quả thực tế, phiên bản được kiểm thử, người thực hiện và bằng chứng chấp nhận phù hợp. Nếu chưa có, chỉ ghi “đã thiết kế ca kiểm thử”.

## 4. Từ đầu ra đến đóng góp cá nhân có thể kiểm chứng

### 4.1. Bốn câu hỏi cho mỗi minh chứng

Với từng tài liệu, hãy ghi:

- **Tôi làm phần nào?** Tạo mới, sửa quy tắc, rà soát ca biên hay điều phối thống nhất?
- **Dựa vào đâu?** Phát hiện khảo sát, chính sách được duyệt hay lỗi kiểm thử?
- **Ai kiểm tra và ai quyết định?** Người rà soát nội dung có thể khác người ký chấp nhận.
- **Bằng chứng nào cho thấy việc đó?** Phiên bản tài liệu, nhận xét đã xử lý, biên bản thống nhất hoặc kết quả kiểm thử đã được phép sử dụng.

Không cần đưa lịch sử chỉnh sửa nội bộ ra công khai để chứng minh tác giả. Có thể mô tả nguồn kiểm chứng trong bản đã ẩn danh và chỉ cung cấp bằng chứng bổ sung khi được phép.

### 4.2. Một chuỗi truy vết gọn

| Nhu cầu hoặc rủi ro | Đầu ra có thể đưa vào hồ sơ | Đóng góp cá nhân cần nói rõ |
|---|---|---|
| Phiếu thiếu chứng từ bị chuyển tiếp | Bảng quyết định với bước kiểm tra chứng từ trước cấp duyệt | BA diễn đạt thứ tự điều kiện và làm rõ điểm dừng |
| Phiếu đúng 20 triệu bị chuyển sai cấp | Ca biên UAT-03 và UAT-05 | BA tách ca thiếu chứng từ khỏi ca đủ chứng từ tại cùng ngưỡng |
| Người đề nghị có thể tự duyệt | Ràng buộc và câu hỏi về người duyệt thay | BA phát hiện xung đột, không tự thay đổi chính sách |
| Cần chứng minh thời gian chờ giảm | Bảng đo trước và sau, định nghĩa chỉ số | BA phân tích số đo trong phạm vi được giao, không nhận công cấu hình |
| Đủ số dòng nhưng sai đối tượng chuyển đổi | Bảng đối soát theo khóa | Chỉ nhận phần đối soát nếu thực sự đã làm; nếu chưa, ghi đây là khoảng trống cần bổ sung |

Một tài liệu do bạn soạn không làm mọi quyết định trong đó thành quyết định của bạn. Chẳng hạn, “tôi lập bảng quyết định từ chính sách của chủ quy trình” chính xác hơn “tôi quyết định ai được duyệt”.

### 4.3. Viết bằng động từ có phạm vi

**Chưa tốt:**

> Tôi xây dựng hệ thống duyệt mua hàng, giảm 45,45% thời gian và triển khai thành công.

Câu này gộp khảo sát, chính sách, cấu hình, kiểm thử và triển khai vào một cá nhân. Nó còn tuyên bố triển khai thành công dù dữ liệu chuyển đổi đang có sai lệch.

**Tốt hơn trong hồ sơ giả lập:**

> Trong bài mô phỏng, tôi khảo sát luồng duyệt, lập bảng quyết định và thiết kế ca UAT cho ngưỡng 20 triệu đồng, chứng từ và ràng buộc không tự duyệt. Nhóm phát triển chịu trách nhiệm cấu hình; chủ quy trình duyệt chính sách. Mẫu theo dõi ghi nhận thời gian chờ trung bình giảm từ 11 xuống 6 giờ. Tôi trình bày đây là kết quả của mẫu nhỏ, không phải tác động đã được chứng minh riêng của cá nhân, và chưa kết luận sẵn sàng triển khai do sai lệch chuyển đổi.

Trong dự án thật, chỉ dùng động từ “khảo sát”, “lập” hoặc “thiết kế” khi đó đúng là phần bạn thực hiện. Nếu chỉ tham gia rà soát, viết “tôi rà soát và đề xuất sửa…” rồi chỉ ra nội dung sửa.

## 5. Trình bày kết quả mà không phóng đại

### 5.1. Số liệu trước và sau

Dữ liệu giả lập có bốn thời gian chờ trước thay đổi: 8, 12, 10, 14 giờ; sau thay đổi: 5, 7, 6, 6 giờ. Trước có một phiếu 20 triệu chuyển sai cấp; sau không ghi nhận sai cấp trong mẫu.

| Chỉ số của mẫu | Trước | Sau | Diễn giải |
|---|---:|---:|---|
| Thời gian chờ trung bình | 11 giờ | 6 giờ | Giảm 5 giờ, tương đương khoảng 45,45% |
| Phiếu sai cấp trên bốn phiếu được đánh giá mỗi giai đoạn | 1/4 = 25% | 0/4 = 0% | Không ghi nhận sai cấp trong mẫu sau |

Cách tính:

```text
Trung bình trước = (8 + 12 + 10 + 14) / 4 = 11 giờ
Trung bình sau   = (5 + 7 + 6 + 6) / 4 = 6 giờ

Tỷ lệ giảm = (11 - 6) / 11 × 100% ≈ 45,45%
Mục tiêu của mẫu: giảm ít nhất 30% → đạt theo số liệu đã cho.
```

Khi áp dụng ngoài bài giả lập, phải thống nhất điểm bắt đầu, điểm kết thúc, cách xử lý phiếu bị trả bổ sung và tập phiếu dùng làm mẫu số. Phiếu chưa đủ điều kiện chọn cấp không được tùy tiện ghi thành “duyệt đúng cấp” để làm đẹp tỷ lệ.

### 5.2. Điều được và chưa được kết luận

**Có thể kết luận:** trong mẫu giả lập, thời gian chờ trung bình giảm khoảng 45,45%, vượt mục tiêu 30%; mẫu sau không ghi nhận sai cấp.

**Chưa thể kết luận:**

- Mọi loại phiếu và mọi thời điểm đều cải thiện như vậy.
- Hệ thống sẽ không bao giờ chuyển sai cấp.
- Một mình BA tạo ra toàn bộ mức giảm.
- Giảm 5 giờ chờ đồng nghĩa giảm 5 giờ công thao tác hoặc tiết kiệm tương ứng tiền lương.

Thời gian chờ là khoảng thời gian hồ sơ đợi được xử lý; công thao tác là thời gian người lao động thực sự làm việc trên hồ sơ. Muốn quy đổi thành lợi ích tài chính cần đo công thao tác, khối lượng và chi phí phù hợp, không dùng thời gian chờ thay thế.

Với bốn phiếu mỗi giai đoạn, hãy viết “kết quả quan sát trong mẫu” thay vì “hiệu quả đã được chứng minh trên toàn bộ hoạt động”.

### 5.3. Vì sao chưa được ghi “triển khai thành công”?

Khi chuyển 12 phiếu, số dòng nguồn và đích bằng nhau, nhưng C07 bị trùng và C09 bị thiếu. Đủ 12 dòng không có nghĩa là đủ 12 đối tượng đúng. Nếu chỉ có hai sai lệch này thì đích chỉ có 11 khóa duy nhất.

Cần tách hai kết luận:

- Luồng duyệt có thể được nghiệm thu riêng nếu đáp ứng phạm vi và bằng chứng UAT đã thống nhất.
- Việc chuyển dữ liệu vẫn phải hoãn cho đến khi đối soát đạt: đủ 12 khóa duy nhất, đúng đối tượng và đúng số liệu.

BA cần nêu sai lệch, ảnh hưởng, bên chịu trách nhiệm sửa và điều kiện kiểm tra lại; hội đồng quyết định triển khai theo thẩm quyền. Không dùng việc UAT đạt để bỏ qua C07/C09. Cũng không nhận là mình đã sửa hoặc ký cho chuyển dữ liệu nếu chưa được giao và chưa có bằng chứng thực hiện.

Một hồ sơ có phát hiện dẫn đến hoãn hợp lý vẫn là hồ sơ có giá trị. Nó cho thấy bạn bảo vệ điều kiện chấp nhận thay vì chỉ kể kết quả thuận lợi.

## 6. Trình bày hai phương án và quyền quyết định

Phần “hai phương án” cho thấy bạn biết cân nhắc đánh đổi, không chỉ mô tả giải pháp cuối cùng. Dưới đây là hai phương án **đề xuất cho bài mô phỏng**, không phải lịch sử quyết định đã được chứng minh.

| Phương án | Cách làm | Đánh đổi cần giải thích |
|---|---|---|
| A. Chuẩn hóa hướng dẫn và nhắc việc thủ công | Giữ các quy tắc duyệt, dùng checklist chứng từ và hướng dẫn phân cấp thống nhất | Ít thay đổi kỹ thuật hơn nhưng vẫn phụ thuộc việc kiểm tra và chuyển phiếu của con người |
| B. Cấu hình luồng theo quy tắc | Kiểm tra số tiền, chứng từ rồi mới xác định cấp; có kiểm soát không tự duyệt và ghi nhận trạng thái | Tăng khả năng kiểm soát nhất quán nhưng cần làm rõ yêu cầu, cấu hình, kiểm thử và điều kiện chuyển dữ liệu |

Cả hai phương án đều phải tuân thủ chính sách. Không được tạo phương án “bỏ kiểm tra chứng từ” chỉ để có một lựa chọn nhanh hơn.

BA có thể đề xuất B nếu muốn kiểm soát định tuyến nhất quán và có điều kiện thực hiện. Tuy vậy:

- Chủ quy trình vẫn duyệt chính sách.
- Nhóm phát triển vẫn chịu trách nhiệm cấu hình.
- Hội đồng vẫn quyết định triển khai.
- Sai lệch C07/C09 vẫn là điều kiện chưa đạt, không biến mất vì phương án B có ưu điểm.

Trong portfolio, ghi tách **“đề xuất của tôi”**, **“quyết định của người có thẩm quyền”** và **“tình trạng thực hiện”**. Chưa có quyết định thì ghi “đề xuất”, không đổi thành “đã triển khai”.

## 7. Khung portfolio một trang

Một trang là cách buộc bạn chọn thông tin quan trọng; bằng chứng chi tiết có thể để ở phần đính kèm đã được phép chia sẻ. Không cần thu nhỏ chữ để nhét toàn bộ tài liệu vào một trang.

### Mẫu điền

| Phần | Nội dung nên có |
|---|---|
| Tên và loại tình huống | Tên vấn đề; dự án thật được phép chia sẻ hay bài mô phỏng |
| Vấn đề và mục tiêu | Ai bị ảnh hưởng, phạm vi, chỉ số và mục tiêu |
| Vai trò cá nhân | Hai hoặc ba đầu ra cụ thể; ai cấu hình, ai duyệt chính sách, ai quyết định |
| Lựa chọn | Hai phương án, đánh đổi và đề xuất cá nhân |
| Quyết định | Người có thẩm quyền, căn cứ và trạng thái; ghi chưa biết nếu chưa có |
| Bằng chứng | Trích đoạn quy tắc, ca UAT, kết quả thực tế nếu có, bảng đo và đối soát |
| Kết quả và giới hạn | Mức thay đổi trong mẫu, việc chưa đạt, kết luận chưa được phép suy ra |
| Bài học tiếp theo | Một khoảng trống cụ thể và cách tạo minh chứng bù đắp |

### Bản minh họa rút gọn

> **Duyệt mua hàng: kiểm soát phân cấp và thời gian chờ.** Bài mô phỏng dùng hoàn toàn dữ liệu giả lập, không phải dự án đã triển khai thật.
>
> **Vấn đề:** có phiếu 20 triệu bị chuyển sai cấp; mục tiêu giảm ít nhất 30% thời gian chờ. Phạm vi gồm quy tắc chọn cấp, thiết kế UAT và đọc số liệu trước/sau.
>
> **Phần việc cá nhân trong mô phỏng:** khảo sát luồng, lập bảng quyết định, thiết kế ca biên cho số tiền, chứng từ và không tự duyệt. Không nhận phần cấu hình của nhóm phát triển, quyền duyệt chính sách của chủ quy trình hoặc quyền triển khai của hội đồng.
>
> **Lựa chọn:** so sánh checklist và nhắc việc thủ công với cấu hình luồng theo quy tắc. Đề xuất cấu hình để giảm phụ thuộc chuyển phiếu thủ công, kèm điều kiện kiểm thử và đối soát.
>
> **Minh chứng:** bảng quy tắc kiểm tra số nguyên dương trước, chứng từ sau, cấp duyệt cuối; ca 20 triệu thiếu chứng từ phải trả bổ sung; bảng tính thời gian chờ; ghi nhận C07 trùng và C09 thiếu. Các ca thiết kế chưa thay cho nhật ký chạy UAT.
>
> **Kết quả được cung cấp:** trung bình 11 xuống 6 giờ, giảm khoảng 45,45%; sai cấp từ 1/4 xuống 0/4 trong mẫu. Không suy ra tiết kiệm lương hoặc hiệu quả trên toàn bộ hoạt động.
>
> **Trạng thái và giới hạn:** có thể xem xét nghiệm thu riêng phần duyệt khi đủ bằng chứng; hoãn chuyển dữ liệu đến khi đủ 12 khóa duy nhất, đúng đối tượng và số liệu. Chưa tuyên bố triển khai thành công.
>
> **Cần bổ sung:** minh chứng thực hiện và rà soát đối soát theo khóa, không chỉ kiểm tra tổng số dòng.

Bản này giúp người đọc hỏi sâu vào đúng phần việc của bạn. Nó không cần một lời tuyên bố rằng bạn “phụ trách toàn bộ dự án”.

## 8. Bài thực hành

Dùng duy nhất tình huống giả lập trong bài. Không sử dụng hồ sơ thật, không liên hệ người hay tổ chức nào để hoàn thành bài tập.

### Đề bài

1. Dùng bảng ở mục 2 để đánh giá khả năng đưa dự án duyệt mua hàng vào portfolio. Chỉ ra hai minh chứng mạnh và một minh chứng còn thiếu. Không cho điểm tối đa chỉ vì đã có tỷ lệ giảm thời gian.
2. Viết một trang theo khung ở mục 7. Nêu hai phương án, đề xuất của BA và thẩm quyền quyết định. Phân biệt rõ phần dữ kiện được cung cấp với phần bạn đề xuất thêm cho bài mô phỏng.
3. Viết đoạn giới thiệu 90 giây với ba phần: vấn đề, đóng góp cá nhân và kết quả có giới hạn. Không dùng “tôi triển khai thành công”.
4. Tự kiểm tra ba câu hỏi:
   - Phiếu 20 triệu thiếu chứng từ sẽ đi đâu? Còn phiếu 0 đồng thiếu chứng từ?
   - Vì sao đủ 12 dòng vẫn chưa đủ điều kiện chuyển dữ liệu?
   - Bạn cần thêm dữ liệu gì trước khi nói dự án tiết kiệm chi phí lao động?

### Tự đối chiếu

- Hai minh chứng phù hợp là bảng quyết định có thứ tự điều kiện và bộ ca UAT có ngưỡng 20 triệu. Nếu chưa có kết quả chạy và xác nhận chấp nhận, không gọi chúng là bằng chứng UAT đã đạt.
- Một khoảng trống phù hợp là bằng chứng đối soát theo khóa hoặc nhật ký thực hiện UAT. Chọn khoảng trống đúng với những gì hồ sơ của bạn thực sự thiếu.
- Phiếu 20 triệu thiếu chứng từ phải trả bổ sung, chưa chọn cấp. Phiếu 0 đồng bị báo lỗi số tiền trước khi xét chứng từ.
- C07 trùng và C09 thiếu cho thấy tổng số dòng có thể khớp trong khi tập đối tượng sai. Phải kiểm tra tính duy nhất, độ đầy đủ, ánh xạ đối tượng và số liệu.
- Mức giảm thời gian chờ là khoảng 45,45%, không phải bằng chứng giảm chi phí lao động. Cần số đo công thao tác, khối lượng và cơ sở chi phí trước khi tính lợi ích đó.
- Quyết định cuối cùng vẫn thuộc hội đồng. Nếu chỉ đề xuất phương án, ghi rõ đó là đề xuất; không dựng thêm một phê duyệt đã xảy ra.

## 9. Rà soát trước khi dùng hồ sơ

Chấm 0–2 cho mỗi tiêu chí sau: 0 là thiếu hoặc sai, 1 là có nhưng chưa đủ kiểm chứng, 2 là rõ và nhất quán.

| Tiêu chí | Dấu hiệu đạt 2 điểm |
|---|---|
| Xác định vai trò | Tách được người phân tích, cấu hình, duyệt chính sách và quyết định triển khai |
| Truy vết bằng chứng | Nối được vấn đề với đầu ra cá nhân và bằng chứng; không nhầm ca thiết kế với kết quả chạy |
| Phân tích đánh đổi | So sánh hai phương án hợp lệ và nói rõ lý do đề xuất |
| Giải thích tác động | Tính đúng chỉ số, nêu mẫu nhỏ, không quy thời gian chờ thành công lao động hoặc bỏ qua C07/C09 |

Điểm cao không bù cho việc dùng dữ liệu không được phép chia sẻ hoặc nhận phần việc của người khác. Nếu có một trong hai vấn đề đó, cần sửa trước khi sử dụng.

**Nguyên tắc chốt:** kể kết quả của nhóm bằng sự trân trọng, kể phần việc của mình bằng bằng chứng, và kể giới hạn bằng sự rõ ràng. Đó là cách một portfolio BA tạo được niềm tin mà không cần phóng đại.

