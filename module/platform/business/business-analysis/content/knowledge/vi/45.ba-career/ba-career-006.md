# Trình bày một dự án trong portfolio từ vấn đề, bằng chứng đến quyết định và giá trị

## Mục tiêu bài học

Sau bài này, bạn có thể:

- Kể lại một dự án BA bằng chuỗi: vấn đề → bằng chứng → phương án → quyết định → giá trị.
- Phân biệt đóng góp cá nhân với công việc của nhóm và thẩm quyền của người phê duyệt.
- Chọn minh chứng đủ sức bảo vệ kết luận thay vì chỉ trưng bày tài liệu.
- Viết một trang portfolio có số liệu, đánh đổi, điều kiện triển khai và giới hạn kết luận.

Trong module BUSINESS_ANALYSIS, khảo sát nhu cầu, BPMN, DMN, đặc tả, UAT và đối soát dữ liệu không phải các sản phẩm rời rạc. Portfolio cần cho thấy chúng đã giúp làm rõ vấn đề, kiểm soát rủi ro hoặc hỗ trợ một quyết định như thế nào. Không cần đưa mọi kỹ thuật của module vào cùng một dự án.

> Portfolio BA tốt không chỉ trả lời “tôi đã làm tài liệu gì”, mà trả lời “tôi đã giúp ai quyết định điều gì, dựa trên bằng chứng nào, trong phạm vi trách nhiệm nào”.

## 1. Chọn một câu chuyện có thể kiểm chứng

Một dự án nhỏ nhưng rõ vấn đề, rõ vai trò và có bằng chứng thường dễ bảo vệ hơn một dự án lớn chỉ có danh sách chức năng.

So sánh hai cách giới thiệu:

- **Liệt kê đầu việc:** “Tôi làm BPMN, bảng quyết định, tài liệu yêu cầu và UAT.”
- **Nêu giá trị phân tích:** “Tôi làm rõ điểm chuyển cấp duyệt và tiêu chí sẵn sàng chuyển dữ liệu. Kết quả kiểm thử phần duyệt không được dùng thay cho kết quả đối soát chuyển đổi.”

Cách thứ hai giúp người đọc đặt câu hỏi về tư duy BA. Các tài liệu là bằng chứng hỗ trợ, không phải bản thân kết quả kinh doanh.

### Khung sáu phần cho một trang

| Phần | Cần trả lời | Minh chứng phù hợp |
|---|---|---|
| Vấn đề và phạm vi | Ai gặp khó khăn, ở bước nào, cần cải thiện gì? | Sơ đồ hiện trạng, chỉ số nền, phạm vi đo |
| Vai trò cá nhân | Tôi phân tích gì, đề xuất gì, ai làm và ai duyệt? | Phân công, lịch sử phản biện, quyết định có chủ sở hữu |
| Bằng chứng | Tôi biết điều đó từ đâu? | Trích đoạn khảo sát, quy tắc, ca UAT, bảng đối soát |
| Hai phương án | Có thể xử lý theo những cách nào, đánh đổi ra sao? | Bảng so sánh trên cùng tiêu chí |
| Quyết định | Chọn hoặc đề xuất chọn gì, do ai, với điều kiện nào? | Nhật ký quyết định, trạng thái phê duyệt |
| Giá trị và giới hạn | Thay đổi đo được là gì, chưa thể kết luận gì? | Công thức, cỡ mẫu, kết quả trước/sau, bước đo tiếp |

Một trang là lớp tóm tắt. Phụ lục chỉ chứa vài bằng chứng quan trọng có mã tham chiếu, không phải một kho tệp buộc người đọc tự tìm câu chuyện.

## 2. Viết đúng vai trò, không nhận thay công của nhóm

Dùng động từ cụ thể gắn với phần việc thực sự làm:

- “Tôi khảo sát luồng hiện tại, phát hiện ca biên và lập bảng quyết định.”
- “Tôi thiết kế ca UAT và liên kết từng ca với yêu cầu.”
- “Tôi tổng hợp chênh lệch đối soát và đề xuất điều kiện kiểm tra lại.”

Sau đó chỉ rõ phần việc không thuộc mình:

| Chủ thể trong tình huống | Trách nhiệm |
|---|---|
| BA | Khảo sát, phân tích, mô hình hóa, thiết kế ca UAT và trình bày khuyến nghị |
| Nhóm phát triển | Cấu hình luồng theo yêu cầu được chấp thuận |
| Chủ quy trình | Phê duyệt chính sách nghiệp vụ |
| Hội đồng có thẩm quyền | Quyết định triển khai |

BA có thể điều phối bất đồng, nhưng không vì vậy được tự thay đổi chính sách hoặc tự ký quyết định triển khai. Nếu chưa có phê duyệt, ghi “khuyến nghị” hoặc “đang chờ quyết định”, không viết “đã quyết định triển khai”.

Tránh câu “Tôi giảm thời gian duyệt 45%” nếu bạn chỉ thực hiện phần phân tích. Có thể viết: “Tôi phụ trách làm rõ quy tắc và thiết kế UAT; sau thay đổi do nhóm thực hiện, mẫu theo dõi ghi nhận mức giảm…”. Cách viết này vừa thể hiện đóng góp vừa không gán toàn bộ kết quả cho một cá nhân.

## 3. Xây chuỗi truy vết từ nhận định đến bằng chứng

Mỗi nhận định quan trọng cần có một đường kiểm tra ngắn:

```text
Vấn đề hoặc rủi ro
    → yêu cầu/quy tắc được thống nhất
    → đầu ra BA hỗ trợ thực hiện
    → ca kiểm thử hoặc phép đối soát
    → kết quả quan sát
    → khuyến nghị và người có quyền quyết định
```

Ví dụ, “quy trình chọn đúng cấp duyệt” cần được hỗ trợ bằng quy tắc và ca kiểm thử. Một ảnh màn hình luồng duyệt không đủ chứng minh trường hợp thiếu chứng từ hoặc đúng ngưỡng đã được xử lý đúng.

### Thứ tự quy tắc phải xuất hiện nhất quán

Trong tình huống mua hàng của bài này:

1. Kiểm tra số tiền là **số nguyên dương**. Nếu không hợp lệ, yêu cầu sửa số tiền và chưa chọn cấp duyệt.
2. Nếu số tiền hợp lệ nhưng thiếu chứng từ, trả lại để bổ sung và chưa chọn cấp duyệt.
3. Chỉ với phiếu hợp lệ, đủ chứng từ: dưới 20.000.000 đồng do trưởng bộ phận duyệt; từ 20.000.000 đồng do giám đốc duyệt.
4. Người đề nghị không được tự duyệt. Nếu người được xác định là cấp duyệt cũng là người đề nghị, phải áp dụng cơ chế thay thế đã được phê chuẩn; nếu chưa có cơ chế, ghi nhận điểm cần quyết định, không tự đặt người duyệt khác.

Đây là thứ tự đánh giá nghiệp vụ, không chỉ là cách sắp xếp câu chữ. Phiếu đúng 20 triệu nhưng thiếu chứng từ phải quay lại bổ sung, không chuyển ngay cho giám đốc.

### Chọn vài ca tiêu biểu thay vì chụp cả bộ UAT

Bảng dưới là **ca kiểm thử minh họa**, chưa phải bằng chứng đã thực thi:

| Ca | Dữ liệu | Kết quả mong đợi |
|---|---|---|
| U01 | Số tiền 0, đủ chứng từ | Không hợp lệ; chưa chọn cấp duyệt |
| U02 | Số tiền không nguyên hoặc âm | Không hợp lệ; chưa chọn cấp duyệt |
| U03 | 20.000.000 đồng, thiếu chứng từ | Trả bổ sung; chưa chọn cấp duyệt |
| U04 | 19.999.999 đồng, đủ chứng từ, không tự duyệt | Trưởng bộ phận duyệt |
| U05 | 20.000.000 đồng, đủ chứng từ, không tự duyệt | Giám đốc duyệt |
| U06 | Người đề nghị đồng thời là người được chọn duyệt | Không cho tự duyệt; xử lý theo cơ chế được phê chuẩn |

Khi đưa vào portfolio, bổ sung phiên bản yêu cầu, kết quả thực tế, ngày kiểm thử, người xác nhận và mã lỗi nếu có. Không điền “đạt” chỉ vì bảng mong đợi đã viết đúng. Nếu mới thiết kế ca mà chưa thực thi, ghi đúng trạng thái đó.

### Mã tham chiếu phải dẫn đến được bằng chứng

Có thể dùng các mã ngắn như:

- **E1:** bảng quy tắc và phạm vi phê duyệt.
- **E2:** ca UAT cùng kết quả thực thi được xác nhận.
- **E3:** bảng số liệu trước/sau và định nghĩa chỉ số.
- **E4:** bảng đối soát nguồn–đích và danh sách chênh lệch.
- **E5:** khuyến nghị, người quyết định và điều kiện mở lại việc triển khai.

Đây là gợi ý tổ chức phụ lục. Không được tạo mã bằng chứng rồi coi mã đó là xác nhận rằng hồ sơ đã tồn tại.

## 4. Trình bày giá trị bằng chỉ số có định nghĩa

Một con số chỉ hữu ích khi người đọc biết nó đo điều gì.

### Thời gian chờ

Trong một dự án thực, cần thống nhất hai mốc bắt đầu và kết thúc, đơn vị giờ, cách tính giờ làm việc hay giờ liên tục, và cách xử lý thời gian chờ người đề nghị bổ sung chứng từ. Dùng cùng định nghĩa cho mẫu trước và sau.

```text
Thời gian chờ trung bình = Tổng thời gian chờ / Số phiếu quan sát

Mức giảm tương đối (%)
    = (Trung bình trước - Trung bình sau) / Trung bình trước × 100
```

Không đổi định nghĩa giữa hai mẫu để làm kết quả đẹp hơn. Nếu dữ liệu chưa đủ mô tả cách đo, nêu đó là giới hạn thay vì tự thêm một giả định rồi trình bày như sự thật.

### Tỷ lệ sai cấp

```text
Tỷ lệ sai cấp (%)
    = Số phiếu bị chuyển sai cấp / Số phiếu thuộc phạm vi kiểm tra cấp duyệt × 100
```

Cần mô tả mẫu số. Phiếu bị trả bổ sung chứng từ trước khi chọn cấp không mặc nhiên là phiếu sai cấp. Với báo cáo thực tế, hãy tách các trạng thái này để không trộn lỗi dữ liệu đầu vào với lỗi định tuyến.

Khi so sánh 25% với 0%, chênh lệch là **25 điểm phần trăm**. Viết “giảm 25%” sẽ dễ gây hiểu nhầm về cách tính.

### Tách ba tầng kết luận

| Tầng | Có thể trình bày | Không được tự suy ra |
|---|---|---|
| Đầu ra | Đã có bảng quy tắc, ca UAT, danh sách chênh lệch | Chỉ có tài liệu là quy trình đã tốt hơn |
| Kết quả quan sát | Thời gian chờ của mẫu sau thấp hơn mẫu trước | Mọi phiếu tương lai đều giảm tương tự |
| Giá trị kinh doanh | Có dấu hiệu cải thiện tốc độ và kiểm soát cấp duyệt | Toàn bộ thời gian chờ giảm là tiền lương tiết kiệm |

Thời gian chờ không phải thời gian nhân viên trực tiếp thao tác. Muốn tính lợi ích bằng tiền cần thêm dữ liệu về công thao tác, sản lượng, chi phí và cách quy đổi được chấp thuận. Mẫu nhỏ và phép so sánh trước/sau chưa tự chứng minh quan hệ nhân quả.

## 5. Cho thấy cách ra quyết định, không chỉ kể kết quả thuận lợi

Portfolio nên giữ cả bằng chứng ủng hộ và bằng chứng khiến bạn phải thận trọng.

Ví dụ:

- Kết quả UAT của luồng duyệt giúp đánh giá yêu cầu xử lý phiếu.
- Đối soát chuyển đổi giúp đánh giá dữ liệu có sẵn sàng sử dụng hay không.
- Một kết quả không thể thay thế cho kết quả còn lại.

“UAT đạt” không đồng nghĩa “mọi điều kiện triển khai đã đạt”. Ngược lại, dữ liệu chuyển đổi còn lỗi cũng không buộc phải phủ nhận toàn bộ phần kiểm thử luồng duyệt đã hoàn thành.

### Phân biệt bốn việc

1. **Nghiệm thu yêu cầu:** chức năng có đáp ứng phạm vi và tiêu chí đã thống nhất không?
2. **Đối soát dữ liệu:** nguồn và đích có đúng khóa, đúng đối tượng, đúng số liệu không?
3. **Quyết định triển khai:** người có thẩm quyền có chấp thuận triển khai với các điều kiện cụ thể không?
4. **Đánh giá sau thay đổi:** chỉ số vận hành và tác động có đáp ứng mục tiêu không?

Khi có hai phương án, so sánh chúng trên cùng tiêu chí: giá trị kỳ vọng, bằng chứng hỗ trợ, rủi ro chưa xử lý, điều kiện thực hiện và khả năng quay về. Không cần tự bịa số tiền hoặc xác suất để bảng trông “định lượng”.

Một khuyến nghị có thể kiểm tra lại cần nêu rõ:

- Điều gì phải được sửa hoặc chứng minh thêm?
- Ai chịu trách nhiệm xử lý và ai xác nhận?
- Khi nào xem xét lại: theo một mốc thống nhất hoặc một điều kiện hoàn thành cụ thể?
- Nếu thay đổi thất bại, ai có quyền kích hoạt phương án quay về?

Nếu chưa có lịch và người phụ trách, ghi “cần thống nhất”, không đặt thông tin giả vào phần kết quả đã xảy ra.

## 6. Chuẩn bị bản được phép chia sẻ

Bài tập dùng hoàn toàn dữ liệu giả lập. Khi làm portfolio từ một dự án thật, quyền được tham gia dự án không đồng nghĩa quyền công bố tài liệu dự án.

Trước khi chia sẻ:

- Loại thông tin nhận diện cá nhân, tên đối tác, địa chỉ liên hệ, số tài khoản, dữ liệu giao dịch và chi tiết nội bộ không được phép công bố.
- Kiểm tra nội dung ẩn, bình luận, lịch sử sửa, ảnh chụp, liên kết và quyền truy cập của phụ lục.
- Dùng dữ liệu tổng hợp hoặc tái tạo tình huống được phép; ghi rõ số liệu giả lập hoặc đã được biến đổi.
- Chỉ đưa mức chi tiết cần để chứng minh năng lực. Không đăng tài liệu thật để người xem “tin hơn”.
- Giữ nhất quán giữa câu chuyện, số liệu và phụ lục sau khi ẩn danh.

Một liên kết không mở được với người xem hoặc dẫn đến hồ sơ vượt quá phạm vi được chia sẻ không phải là minh chứng tốt. Hãy kiểm tra bản mà người đọc thực sự sẽ thấy.

## 7. Thực hành: một trang portfolio cho dự án duyệt mua hàng

### Hồ sơ giả lập

Bạn đóng vai BA trong dự án rút ngắn thời gian chờ duyệt mua hàng.

- BA khảo sát quy trình, lập bảng quyết định và thiết kế ca UAT.
- Nhóm phát triển cấu hình luồng; chủ quy trình duyệt chính sách; hội đồng quyết định triển khai.
- Số tiền phải là số nguyên dương. Nếu hợp lệ nhưng thiếu chứng từ, trả bổ sung trước khi chọn cấp.
- Với phiếu hợp lệ, đủ chứng từ, dưới 20 triệu đồng do trưởng bộ phận duyệt; từ 20 triệu đồng do giám đốc duyệt. Người đề nghị không tự duyệt.
- Mục tiêu: giảm ít nhất 30% thời gian chờ.

| Mẫu | Thời gian chờ của bốn phiếu | Kết quả kiểm tra cấp duyệt |
|---|---|---|
| Trước thay đổi | 8, 12, 10, 14 giờ | Một phiếu 20 triệu đồng chuyển sai cấp |
| Sau thay đổi | 5, 7, 6, 6 giờ | Không ghi nhận phiếu sai cấp trong mẫu |

Một lần chuyển đổi có 12 phiếu ở nguồn và 12 dòng ở đích. Số dòng khớp nhưng mã C07 bị trùng, mã C09 bị thiếu. Quản lý muốn triển khai vì UAT phần duyệt đạt; kế toán phản đối vì danh sách chuyển đổi còn lệch.

Hồ sơ chưa cung cấp kết quả thực thi từng ca UAT, định nghĩa chi tiết hai mốc đo thời gian, lịch triển khai, phân công sửa dữ liệu hay phê duyệt phương án quay về. Không tự biến những phần còn thiếu thành thành tích đã hoàn tất.

### Nhiệm vụ

1. Viết một câu nêu vấn đề và một câu giới hạn vai trò cá nhân.
2. Tính thời gian chờ trung bình trước/sau, mức giảm tương đối và tỷ lệ sai cấp trong từng mẫu.
3. Lập chuỗi truy vết cho hai kết luận:
   - Luồng duyệt cần kiểm tra đúng ngưỡng và đúng thứ tự chứng từ.
   - Chưa đủ căn cứ chấp thuận chuyển đổi dữ liệu.
4. Xây dựng hai phương án xử lý bất đồng triển khai, so sánh ít nhất ba tiêu chí và chọn một khuyến nghị. Đây là phương án bạn phân tích, không phải quyết định đã được hội đồng ban hành.
5. Viết bản portfolio một trang gồm: vấn đề, vai trò cá nhân, bằng chứng, hai phương án, khuyến nghị, giá trị và giới hạn.
6. Chỉ chọn ba phụ lục quan trọng nhất. Nêu thông tin còn thiếu để mỗi phụ lục trở thành bằng chứng có thể kiểm tra.

Không dùng hồ sơ thật trong bài thực hành. Không liên hệ người hay đơn vị nào; đây là tình huống để luyện phân tích và trình bày.

---

## 8. Tự đối chiếu

### 8.1. Kiểm tra phép tính và cách diễn đạt

```text
Trước: (8 + 12 + 10 + 14) / 4 = 11 giờ
Sau:   (5 + 7 + 6 + 6) / 4 = 6 giờ

Giảm tuyệt đối: 11 - 6 = 5 giờ
Giảm tương đối: 5 / 11 × 100 ≈ 45,45%

Sai cấp trước: 1 / 4 × 100 = 25%
Sai cấp sau:   0 / 4 × 100 = 0%
Chênh lệch tỷ lệ sai cấp: giảm 25 điểm phần trăm
```

Kết luận phù hợp: mẫu theo dõi ghi nhận mức giảm thời gian chờ vượt mục tiêu 30%. Không ghi nhận sai cấp trong bốn phiếu sau thay đổi.

Kết luận vượt bằng chứng: “Quy trình đã hết sai cấp”, “giảm 45,45% cho toàn bộ doanh nghiệp”, hoặc “tiết kiệm năm giờ lương trên mỗi phiếu”. Hai mẫu chỉ có bốn phiếu; chưa có dữ liệu chứng minh tính đại diện, ảnh hưởng riêng của thay đổi hay chi phí lao động tiết kiệm.

### 8.2. Kiểm tra bằng chứng chuyển đổi

Nếu ở đích có 12 dòng, trong đó C07 lặp hai lần và các mã khác không trùng, thì chỉ có 11 mã duy nhất. C09 vẫn chưa có dù tổng số dòng đã bằng nguồn.

Tối thiểu cần kiểm tra:

- Đủ đúng 12 khóa phiếu duy nhất, không chỉ đủ 12 dòng.
- Không còn khóa trùng hoặc thiếu khi so nguồn với đích.
- Mỗi khóa trỏ đến đúng đối tượng và các trường nghiệp vụ, số liệu cần đối soát khớp.
- Có người chịu trách nhiệm sửa và người xác nhận kết quả kiểm tra lại.

Chỉ xóa dòng C07 thừa chưa làm xuất hiện C09. Chỉ thêm C09 mà không xử lý C07 cũng chưa loại được lỗi trùng. Không tự chọn giữ bản nào nếu chưa có căn cứ xác định bản đúng.

### 8.3. Hai phương án minh họa và khuyến nghị

Các phương án dưới đây do người viết xây dựng để phân tích tình huống, không phải sự kiện đã xảy ra:

| Tiêu chí | A. Đề nghị triển khai cả luồng và dữ liệu ngay vì UAT đạt | B. Tách kết luận nghiệm thu phần duyệt khỏi quyết định chuyển đổi |
|---|---|---|
| Giá trị mong muốn | Đưa thay đổi vào sử dụng sớm | Giữ kết quả đã kiểm chứng, xử lý điều kiện còn thiếu |
| Bằng chứng hiện có | Có thông tin UAT đạt nhưng chưa đủ chứng cứ dữ liệu | Tận dụng UAT trong đúng phạm vi; dùng chênh lệch để đặt điều kiện |
| Rủi ro dữ liệu | C07 trùng, C09 thiếu chưa được giải quyết | Hoãn chuyển cho đến khi đối soát đạt |
| Điều kiện triển khai | Chưa đủ căn cứ trình chấp thuận toàn bộ | Cần xác nhận phụ thuộc giữa luồng mới và dữ liệu chuyển đổi |
| Đánh đổi | Có thể sớm hơn nhưng mang lỗi đã biết vào vận hành | Chậm phần chuyển đổi, cần thêm vòng sửa và kiểm tra |

**Khuyến nghị B:** có thể xem xét nghiệm thu riêng phần duyệt nếu đủ bằng chứng và đúng phạm vi; chưa chuyển đổi cho tới khi đủ 12 khóa duy nhất, đúng đối tượng và số liệu.

Nếu luồng mới phụ thuộc vào dữ liệu chuyển đổi, phải hoãn triển khai liên quan. Nếu có thể tách độc lập, vẫn cần người có thẩm quyền phê duyệt phạm vi triển khai riêng; BA không tự cho phép vận hành.

Mốc xem xét lại nên gắn với việc sửa C07/C09, chạy lại đối soát đầy đủ và xác nhận điều kiện quay về. Chủ thể sửa, chủ thể xác nhận, lịch và thẩm quyền kích hoạt quay về là các thông tin cần thống nhất, không phải dữ kiện đã có sẵn.

### 8.4. Bản portfolio tham khảo

> **Dự án: Rút ngắn thời gian chờ duyệt mua hàng — tình huống giả lập**
>
> **Vấn đề và mục tiêu:** Quy trình cần giảm ít nhất 30% thời gian chờ và kiểm soát đúng cấp duyệt. Mẫu trước gồm bốn phiếu, trung bình 11 giờ; có một phiếu 20 triệu đồng chuyển sai cấp.
>
> **Vai trò của tôi:** Khảo sát quy trình, lập bảng quyết định và thiết kế ca UAT. Nhóm phát triển cấu hình luồng, chủ quy trình duyệt chính sách, hội đồng quyết định triển khai. Tôi không thay các chủ thể này phê duyệt.
>
> **Bằng chứng chính:** Bảng quy tắc kiểm tra số nguyên dương trước, chứng từ sau, rồi mới chọn cấp duyệt; ca biên đúng 20 triệu đồng và ca ngăn tự duyệt. UAT phần duyệt được báo đạt; cần kèm kết quả từng ca và người xác nhận để bảo vệ kết luận. Bảng đối soát phát hiện C07 trùng, C09 thiếu dù nguồn và đích đều có 12 dòng.
>
> **Hai phương án:** A là đề nghị triển khai cả luồng và dữ liệu ngay theo kết quả UAT. B là tách nghiệm thu phần duyệt khỏi quyết định chuyển đổi, giữ điều kiện đối soát dữ liệu. A nhanh hơn về trình tự nhưng bỏ qua sai lệch đã biết; B cần thêm vòng sửa và kiểm tra.
>
> **Khuyến nghị:** Chọn B để trình người có thẩm quyền. Chưa chuyển đổi cho tới khi đủ 12 khóa duy nhất, đúng đối tượng và số liệu. Nếu luồng mới phụ thuộc dữ liệu này, hoãn triển khai liên quan. Cần thống nhất người sửa, người xác nhận, mốc xem xét lại và phương án quay về.
>
> **Giá trị quan sát:** Mẫu sau gồm bốn phiếu có trung bình 6 giờ, giảm khoảng 45,45% so với mẫu trước, vượt mục tiêu trong mẫu. Sai cấp giảm từ 1/4 xuống 0/4. Đóng góp phân tích của tôi là làm rõ quy tắc, ca kiểm thử và căn cứ tách các quyết định, không phải toàn bộ thành quả của nhóm.
>
> **Giới hạn:** Dữ liệu giả lập, mẫu nhỏ; chưa thể suy rộng, khẳng định nguyên nhân hay quy thời gian chờ thành tiết kiệm lương. Chưa có quyết định triển khai trong hồ sơ.

Bản này là ví dụ cách diễn đạt. Khi nộp bài, liên kết ba phụ lục phù hợp: quy tắc và UAT, số liệu đo, đối soát và điều kiện triển khai. Từng phụ lục phải phân biệt rõ phần đã có, phần mới thiết kế và phần đang chờ xác nhận.

## 9. Rà soát trước khi dùng portfolio

Tự chấm mỗi tiêu chí từ 0 đến 2:

| Tiêu chí | 0 điểm | 1 điểm | 2 điểm |
|---|---|---|---|
| Vai trò | Nhận chung công của nhóm hoặc nhận quyền không có | Có nêu vai trò nhưng chưa tách thẩm quyền | Rõ phần cá nhân, phần nhóm, người duyệt |
| Truy vết | Chỉ có nhận định | Có tài liệu nhưng chưa nối được với kết luận | Mỗi kết luận chính có bằng chứng và trạng thái |
| Đánh đổi | Chỉ kể một phương án | Có hai phương án nhưng chưa so sánh | Cùng tiêu chí, có lý do chọn và điều kiện xem xét lại |
| Tác động | Sai phép tính hoặc khẳng định quá mức | Số liệu đúng nhưng thiếu định nghĩa hoặc giới hạn | Số liệu đúng, rõ phạm vi, giới hạn và phần cần đo tiếp |

Điểm là công cụ phản biện hồ sơ, không phải thang quy đổi chức danh. Bất kỳ tiêu chí nào 0 điểm đều cần sửa trước khi dùng. Lỗi lộ dữ liệu, bịa bằng chứng hoặc nhận sai thẩm quyền phải được xử lý dù tổng điểm cao.

### Ba câu hỏi nên tự trả lời thành tiếng

1. “Phần nào là việc của bạn, phần nào là quyết định của người khác?”
2. “Vì sao UAT đạt mà bạn vẫn đề nghị chưa chuyển đổi?”
3. “Bạn có thể khẳng định gì từ mức giảm 11 xuống 6 giờ, và điều gì chưa thể khẳng định?”

Câu trả lời tốt quay về bằng chứng, trách nhiệm và giới hạn. Đó là phần thể hiện năng lực BA rõ hơn số lượng sơ đồ hay độ dài bộ tài liệu.
