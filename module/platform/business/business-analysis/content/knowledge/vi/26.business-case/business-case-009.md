# Tránh tính trùng lợi ích và phân biệt dự báo với cam kết

## 1. Mục tiêu và câu hỏi cốt lõi

Sau bài học, bạn có thể:

- nhận diện hai tên lợi ích đang mô tả cùng sự kiện, cùng giờ làm hoặc cùng dòng tiền;
- lập sổ lợi ích với phạm vi, đơn vị, đối chứng và quy tắc tổng hợp;
- tách chất lượng, công suất được giải phóng và tiết kiệm chi tiền;
- dự báo lợi ích theo mức sử dụng, lịch triển khai và công việc tăng thêm;
- phân biệt dự báo, mục tiêu, cam kết và kết quả đã được xác minh;
- xử lý một dự báo thay đổi mà vẫn giữ lịch sử, trách nhiệm và mục tiêu nhìn thấy được.

Hai câu hỏi cần trả lời trước khi cộng bất kỳ lợi ích nào:

> “Khoản này có thật sự là phần giá trị tăng thêm chưa được tính ở nơi khác không?”
>
> “Con số đang là điều được dự báo, điều muốn đạt, nghĩa vụ đã được chấp nhận hay kết quả đã đo?”

Một business case có thể có công thức đúng nhưng tổng lợi ích sai vì cùng giờ làm được định giá dưới nhiều tên. Một dự báo có thể được phân tích cẩn thận nhưng vẫn bị hiểu sai nếu trình bày như lời bảo đảm. BA cần kiểm soát cả phép tổng hợp lẫn trạng thái của phát biểu.

Các dữ liệu, mục tiêu, lịch triển khai, thẻ lợi ích và câu cam kết trong bài là **giả lập hoặc đề xuất học tập**. Không có phép thử hay kết quả kinh doanh thực tế được thực hiện khi viết bài. Ví dụ giúp xây cấu trúc lập luận; dự án thật phải có nguồn và người có phạm vi xác nhận tương ứng.

## 2. Tính trùng lợi ích xảy ra ở đâu?

### 2.1. Không chỉ là hai dòng giống hệt nhau

| Kiểu trùng | Ví dụ | Vì sao tổng bị phóng đại? |
|---|---|---|
| Cùng kết quả, khác tên | “bớt chuyển sai cấp” và “tăng năng suất” cùng dùng 8 giờ đã tránh | cùng nguồn lực được định giá hai lần |
| Cùng giá trị, khác cấp tổng hợp | lợi ích ba bộ phận đã có trong tổng chương trình | cộng tổng và các phần của tổng |
| Cùng giờ, hai cách sử dụng | giờ giải phóng vừa được gọi giảm tăng ca, vừa được dùng tạo thêm sản lượng | một giờ không đồng thời được phân bổ trọn vẹn cho cả hai |
| Cùng khoản tránh chi, hai chỗ | TCO tăng thêm đã trừ phí cũ, bảng lợi ích lại cộng phí cũ tránh được | cùng dòng tiền giảm đã được trừ hai lần |
| Cùng thời kỳ, nhiều lần ghi | số lũy kế năm đã gồm quý trước, vẫn cộng các quý vào năm | cộng số lũy kế với số phát sinh |
| Cùng sự kiện, nhiều dự án | dự án form và dự án quy tắc cùng nhận toàn bộ giờ giảm lỗi | lợi ích danh mục vượt kết quả duy nhất của tổ chức |
| Cùng khoản thiệt hại | tránh hoàn tiền lặp và thu hồi chính khoản hoàn lặp được cộng như hai lợi ích độc lập | chưa phân biệt dòng tiền đã mất, khoản tránh mất và phần thu hồi |

Tên khác nhau không chứng minh giá trị khác nhau. Ngược lại, cùng một sự kiện có thể tạo nhiều tác động **khác loại và thực sự độc lập**. Một phiếu không còn phải chuyển lại có thể bớt giờ thao tác nội bộ và bớt một khoản phí giao dịch trả ngoài. Có thể tính cả hai nếu có bằng chứng hai nguồn lực khác nhau, không được gộp sẵn trong một khoản và dùng cùng đối chứng.

Không nên “khử trùng” bằng cách xóa mọi lợi ích gắn cùng sự kiện. Hãy đi tới thành phần được đo và định giá: giờ của ai, khoản chi nào, đơn vị nào, khoảng thời gian nào và từ góc nhìn nào.

### 2.2. Trùng trong một mô hình và trùng giữa nhiều báo cáo

Một lợi ích có thể được hiển thị ở báo cáo dự án, báo cáo bộ phận và báo cáo toàn tổ chức để người đọc theo dõi. Hiển thị nhiều nơi không phải sai nếu chúng đều tham chiếu một mã và quy tắc không cộng lại.

Sai phát sinh khi các nơi tổng hợp coi các bản hiển thị là các lợi ích mới. Cần giữ mã nguồn, quan hệ cha–con và phạm vi tổng hợp. Một báo cáo có thể có cột “giờ thao tác”, “giá trị công suất quy đổi” và “số ca tránh được”; không cộng ba cột như ba khoản tiền.

Government Efficiency Framework phân biệt lợi ích có giảm chi tiền với lợi ích không làm giảm chi, đồng thời nhấn mạnh tránh tính trùng trong báo cáo. Bài dùng nguyên tắc này làm tham khảo phương pháp, không áp các yêu cầu báo cáo khu vực công Anh cho mọi tổ chức. Xem [GOV.UK — Government Efficiency Framework](https://www.gov.uk/government/publications/the-government-efficiency-framework/the-government-efficiency-framework--2).

## 3. Lập ranh giới trước khi lập sổ lợi ích

### 3.1. Tình huống chính và điều kiện không được đánh đổi

Dữ kiện giả lập:

1. Trước tiên kiểm tra số tiền là số nguyên dương theo đơn vị đồng.
2. Nếu tiền hợp lệ nhưng thiếu chứng từ, trả lại bổ sung trước khi chọn cấp duyệt.
3. Chỉ với phiếu hợp lệ và đủ chứng từ: trưởng bộ phận duyệt dưới `20000000` đồng; giám đốc duyệt từ `20000000` đồng.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Đúng `20000000` thuộc giám đốc. Không làm tròn tiền lẻ để phiếu sai đi tiếp. Chọn cấp chưa có nghĩa đã phê duyệt cuối cùng, đã gán một cá nhân hoặc đã thanh toán.

Để xử lý dữ liệu chưa biết, bài đề xuất chứng từ chưa xác minh thì cần xác minh, chưa chọn cấp. `FULL` phải là đã xác minh đủ, không chỉ có tệp tải lên. Cách xử lý bổ sung này cần người đúng phạm vi xác nhận khi áp dụng thật.

Không tạo “lợi ích giảm chờ” bằng việc cho phiếu thiếu chứng từ đi thẳng tới cấp duyệt. Không tạo “năng suất” bằng việc làm tròn tiền lẻ để bỏ bước sửa. Cơ chế được đánh giá vẫn phải đáp ứng điều kiện đúng; thời gian ngắn hơn do bỏ yêu cầu không phải lợi ích tương đương.

### 3.2. Đối tượng, thời kỳ và góc nhìn

| Nội dung phải chốt | Ví dụ quy ước trong bài |
|---|---|
| Đối tượng đếm | phiếu duy nhất, lần định tuyến đầu và thao tác có mã |
| Góc nhìn | một đơn vị và tổng nguồn lực của đơn vị đó |
| Kỳ | tháng cơ sở, tháng ổn định và năm đầu kể từ t0 được giữ riêng |
| Phạm vi công việc | tiếp nhận/chứng từ/chọn cấp, không gồm thanh toán hoặc ký thay |
| Đối chứng | kết quả dự kiến nếu không áp dụng thay đổi trong cùng bối cảnh |
| Nguồn lực | giờ thao tác chủ động, khoản chi thực, trạng thái chất lượng |
| Đơn vị tiền | số tiền trên phiếu theo đồng; giá trị lợi ích quy đổi báo triệu đồng |
| Trạng thái | dữ liệu cơ sở giả lập, dự báo, mục tiêu hoặc minh họa kết quả |

Chưa có dòng lợi ích bằng tiền thì không tự dùng số tiền của phiếu làm tiền doanh nghiệp tiết kiệm. Một phiếu 20 triệu định tuyến đúng không có nghĩa tiết kiệm 20 triệu; cần biết tác động thực của việc định tuyến sai và giá trị tăng thêm so với đối chứng.

### 3.3. Đường cơ sở không tự là đối chứng tương lai

Đường cơ sở mô tả kết quả trong một kỳ đã quan sát hoặc, trong bài, được cung cấp như dữ liệu giả lập. Đối chứng trả lời điều gì có khả năng xảy ra trong cùng thời kỳ tương lai nếu không có thay đổi.

Nếu một chương trình đào tạo khác đã được xác nhận sẽ giảm lỗi dù dự án này không làm, phần giảm đó không tự thuộc lợi ích của dự án mới. Nếu lưu lượng hoặc loại phiếu đổi, cần so cùng bối cảnh hoặc giải thích phương pháp điều chỉnh.

Green Book nhấn mạnh giả định phải rõ và kịch bản không có can thiệp phải hợp lý để nhận diện phần kết quả tăng thêm. Đây là nguyên tắc tham khảo về đánh giá, không phải một nguồn quy định mục tiêu cho tình huống. Xem [GOV.UK — Green Book](https://www.gov.uk/government/publications/the-green-book--2/the-green-book-2026).

## 4. Sổ lợi ích và quan hệ giữa các khoản

### 4.1. Mẫu sổ

```text
benefitId, phiên bản, tên:
Kết quả cần đo và người hưởng lợi:
Đối tượng/sự kiện gốc, khóa chống đếm trùng:
Phạm vi, góc nhìn và kỳ:
Đường cơ sở, đối chứng và nguồn:
Cơ chế tạo lợi ích và phụ thuộc:
Đơn vị gốc, công thức, đơn giá nếu quy đổi:
Loại: chất lượng / công suất / giảm chi tiền / khác
Trạng thái: dự báo / mục tiêu / cam kết / thực tế đã xác minh
Khoảng/kịch bản và giả định:
Mã lợi ích cha, khoản thay thế hoặc có thể chồng lấn:
Được cộng ở tổng nào, không được cộng ở tổng nào:
Chủ sở hữu và người xác nhận:
Bằng chứng, mốc xem lại và lý do cập nhật:
```

Một lợi ích có thể có nhiều lớp thông tin: số lỗi tránh được, giờ thao tác tránh được, giá trị công suất. Chúng tham chiếu cùng mã hoặc quan hệ dẫn xuất. Chọn lớp đưa vào từng tổng, không biến mỗi cách biểu diễn thành một khoản mới.

### 4.2. Đánh dấu quan hệ để tổng hợp đúng

| Quan hệ | Cách xử lý |
|---|---|
| A là phần của B | cộng các phần hoặc dùng B, không dùng cả hai |
| A và B là hai cách định giá cùng nguồn lực | chọn một cách phù hợp góc nhìn, giữ cách còn lại như thông tin |
| A/B chồng một phần | phân tách phần giao hoặc dùng khóa/sự kiện để loại trùng |
| A và B là hai lựa chọn dùng cùng công suất | phân bổ lượng nguồn lực, không cấp trọn lượng cho hai việc |
| A và B độc lập | có thể cộng trong cùng đơn vị/góc nhìn/kỳ nếu căn cứ phù hợp |
| A cần B mới xảy ra | ghi phụ thuộc, không vì có quan hệ nhân quả mà tự coi trùng hoặc độc lập |

Một bảng quan hệ giúp người lập mô hình tìm phần cần xử lý. Việc ghi “không trùng” chưa đủ; cần bằng chứng ranh giới nguồn lực, khoản tiền và quy tắc phân bổ.

## 5. Ví dụ: cùng 11 giờ không tạo bốn khoản lợi ích

### 5.1. Dữ liệu cơ sở và giả thuyết

Tạo thêm dữ liệu học tập cho một tháng có 400 phiếu duy nhất:

| Nhóm | Số phiếu | Tình trạng giả lập |
|---|---:|---|
| Tiền không hợp lệ | 40 | xử lý ở tiền trước, chưa được chọn cấp |
| Tiền hợp lệ nhưng thiếu chứng từ | 60 | 15 phiếu vẫn bị đưa tới cấp duyệt trái điều kiện |
| Tiền hợp lệ, đủ chứng từ | 300 | 30 phiếu bị chọn sai cấp lần đầu |
| Tổng | 400 | ba nhóm không chồng lấn tại ảnh chụp xét |

Dự báo ở mức dùng ổn định giả định: số phiếu và cơ cấu tương tự, đối chứng không có thay đổi vẫn là 30 ca sai cấp; phương án mới kỳ vọng còn 6 ca. Giả định mỗi ca chuyển lại tránh được bớt 20 phút thao tác chủ động. Trong nhóm thiếu chứng từ, giả định tránh 15 lần chuyển không cần thiết, mỗi lần bớt 12 phút trả/nhận; việc xác minh và bổ sung thật vẫn phải thực hiện.

Đây là giả thuyết lợi ích, chưa là kết quả đã đạt hoặc quyền cho phép sai sáu phiếu. Quy tắc chức năng vẫn yêu cầu cấp đúng cho mọi phiếu đủ điều kiện. Mức lỗi vận hành dự báo không thay đổi quy tắc nghiệp vụ.

### 5.2. Tính phần gốc có thể cộng

```text
B01 — thao tác chuyển sai cấp tránh được:
(30 − 6) × 20 / 60 = 8 giờ/tháng

B02 — thao tác chuyển phiếu thiếu chứng từ tránh được:
15 × 12 / 60 = 3 giờ/tháng

B00 — tổng hai nhóm không chồng:
8 + 3 = 11 giờ/tháng
```

Hai nhóm phiếu tách nhau, và 20/12 phút được giả định đo các thao tác không trùng. Nếu trong dữ liệu thật hai nhóm có giao hoặc thời gian đã gồm cả hai công việc, phải phân rã trước khi cộng.

Đơn giá công sức quy đổi giả lập là 200000 đồng/giờ:

```text
B01: 8 × 200000 = 1.6 triệu/tháng
B02: 3 × 200000 = 0.6 triệu/tháng
B00: 11 × 200000 = 2.2 triệu/tháng
```

B00 là tổng của B01/B02. Trong bảng giá trị công suất, dùng B00 = 2.2 hoặc B01+B02 = 2.2; không cộng cả ba thành 4.4 triệu.

### 5.3. Một bảng sai có vẻ hợp lý

| Dòng người viết đề xuất | Số quy đổi, triệu/tháng | Chẩn đoán |
|---|---:|---|
| Giảm chuyển sai cấp B01 | 1.6 | nguồn giờ gốc |
| Giảm trả lại chứng từ B02 | 0.6 | nguồn giờ gốc khác B01 theo giả định |
| Tăng năng suất 11 giờ B00 | 2.2 | lặp tổng B01+B02 |
| Tiết kiệm quỹ lương tương ứng 11 giờ | 2.2 | lại cùng nguồn giờ, chưa có kế hoạch giảm khoản chi |
| Tổng sai | **6.6** | chỉ có 2.2 triệu giá trị công suất gộp trước công việc tăng thêm |

Đổi tên “tăng năng suất” thành “cải thiện hiệu quả” không làm nó thành khoản khác. Một chỉ số chất lượng “giảm 24 ca sai cấp” vẫn có thể được báo cùng 8 giờ để giải thích, nhưng không tự tạo thêm một khoản tiền nếu chính 8 giờ đã được quy từ 24 ca đó.

### 5.4. Giữ công việc tăng thêm và tránh trừ hai lần

Giả định cách mới cần 2 giờ/tháng đối soát/giám sát thường xuyên, chưa có trong 11 giờ tránh được. Ở mức dùng đầy đủ:

```text
Công suất gộp = 11 giờ/tháng
Công việc tăng thêm = 2 giờ/tháng
Công suất ròng = 9 giờ/tháng
Giá trị ròng quy đổi = 9 × 200000 = 1.8 triệu/tháng
```

Trong phân tích nguồn lực, có hai cách trình bày nhất quán:

- báo lợi ích gộp 2.2 triệu và ghi công việc tăng thêm 0.4 triệu ở chi phí vận hành; hoặc
- báo công suất ròng 1.8 triệu, đồng thời chỉ rõ 0.4 đã được khấu trừ ở đó.

Không dùng 1.8 ở lợi ích rồi lại trừ cùng 0.4 trong chi phí mà không điều chỉnh mô hình. Nếu TCO đã có toàn bộ 2 giờ đối soát, bảng giá trị ròng phải nối rõ để người lập business case chọn cách tổng hợp không lặp. Chi phí thiết lập, đào tạo và phần vận hành khác cũng cần giữ trong mô hình phù hợp, chưa được coi là biến mất vì ví dụ đang tính một khoản ròng.

### 5.5. Khi nào một phần có thể thật sự giảm chi tiền?

Trong tình huống cơ sở chưa có kế hoạch giảm lương, tăng ca hoặc thuê ngoài, nên **chưa có khoản giảm chi tiền đã được xác nhận** từ 11 giờ. Có công suất ròng kỳ vọng khác với có tiền tiết kiệm.

Xét một nhánh giả lập riêng chỉ để học phân bổ: nếu có bằng chứng 3 trong 11 giờ gộp thay thế giờ tăng ca thực trả, đơn giá 250000 đồng/giờ, và được phép cắt khoản chi đó, thì:

- 3 giờ tạo khoản giảm chi tiền kỳ vọng 0.75 triệu/tháng;
- 8 giờ gộp còn lại là công suất có thể dùng cho việc khác;
- nếu 2 giờ giám sát là công việc nội bộ lấy từ phần 8 giờ, công suất còn lại ròng là 6 giờ, quy đổi 1.2 triệu theo đơn giá 200000 đồng/giờ.

Báo 0.75 triệu giảm chi và 6 giờ công suất ròng thành hai loại rõ ràng. Không cộng 0.75 lên trên 2.2 của toàn 11 giờ như thể ba giờ tăng ca chưa nằm trong đó. Không cùng lúc hứa dùng cả 11 giờ cho công việc mới và cắt 3 giờ khỏi quỹ tăng ca.

Nhánh này cần thêm dữ kiện khác cơ sở và không tự được cộng vào dự báo cơ sở. Một khoản giảm chi có thể cần người có quyền điều chỉnh kế hoạch tăng ca/thuê; việc đặt mục tiêu chưa chứng minh khoản tiền đã giảm thực tế.

## 6. Kiểm tra lợi ích giao nhau giữa bộ phận và dự án

### 6.1. Truy tới thao tác nhỏ nhất cần phân biệt

Một phiếu có thể có nhiều thao tác và nhiều người. Dùng khóa phù hợp cho phép đo, chẳng hạn:

```text
caseId + actionId + actorGroup + khoảng thời gian thao tác
```

Khóa này là cấu trúc đề xuất, không phải một tiêu chuẩn dữ liệu bắt buộc. Nếu người tiếp nhận bớt 10 phút và người duyệt bớt 10 phút thực sự khác nhau, tổng 20 phút có thể hợp lệ. Nếu cả hai cùng báo một khoảng 20 phút đã được đo toàn chuỗi, không cộng thành 40.

Không dùng riêng `caseId` để loại mọi giờ thứ hai của cùng phiếu, vì có thể xóa công việc khác thật sự. Cũng không dùng riêng tên bộ phận như bảo đảm không trùng, vì một tổng của bộ phận có thể đã gồm giờ được đội khác quy đổi.

Một bảng đối soát có thể gồm: mã phiếu/sự kiện, thao tác, người/nhóm, phút, loại giá trị, benefitId, tổng được phép đưa vào và nguồn. Không nhất thiết phải thu mọi chi tiết cho tất cả lợi ích; mức dữ liệu cần đủ cho quyết định, tính trọng yếu và khả năng kiểm tra.

### 6.2. Hai dự án cùng đóng góp cho một kết quả

Giả định dự án F sửa form, dự án R chuẩn hóa quy tắc; cả hai cần có để tránh phần thao tác chuyển sai cấp. Tổng đơn vị vẫn chỉ có 8 giờ/tháng B01 theo giả thuyết. Không cho F nhận đủ 8, R nhận đủ 8 rồi báo danh mục tạo 16.

Có thể quản trị bằng một trong các cách:

- giữ một lợi ích chung có chủ sở hữu, hai dự án là bên đóng góp;
- phân bổ giá trị ghi nhận giữa dự án theo quy ước được xác nhận, tổng phần phân bổ không vượt khoản chung;
- giữ báo cáo “đóng góp vào” ở từng dự án nhưng loại chúng khỏi phép cộng tổng lợi ích danh mục.

Tỷ lệ phân bổ không tự chứng minh quan hệ nhân quả. Nếu tổ chức chia 50/50 để quản trị báo cáo, đó là quy ước, không phải bằng chứng mỗi dự án độc lập tạo 4 giờ. Đánh giá lợi ích của cả gói so với đối chứng và giữ giới hạn của việc quy cho từng thành phần.

### 6.3. Khoản tránh chi đã nằm trong chi phí tăng thêm

Ví dụ giả lập riêng: chi phí tương lai của giải pháp mới là 120 triệu; hiện trạng tương đương phải chi 30 triệu. Nếu đã trình phần chi tăng thêm là `120 − 30 = 90`, không cộng 30 “tiết kiệm hệ thống cũ” ở lợi ích rồi trừ khỏi 90 lần nữa.

Hai cách có thể cho cùng kết quả khi nhất quán:

```text
Cách A: lợi ích khác − 120 chi mới + 30 chi cũ tránh được
Cách B: lợi ích khác − 90 chi tăng thêm
```

Không dùng `lợi ích khác + 30 − 90`. Giữ tổng tuyệt đối của mỗi kịch bản cùng cầu nối chênh lệch để người xem biết khoản nào đã được xử lý. Nếu hợp đồng cũ chưa ngừng được, 30 có thể chưa phải khoản tránh được; phải xác nhận phạm vi, thời điểm và nghĩa vụ.

### 6.4. Thời kỳ và giá trị lũy kế

Nếu một lợi ích tháng 1 là 10, tháng 2 là 12, lũy kế hết tháng 2 là 22 thì không cộng 10+12+22 thành 44. Phải ghi rõ cột là phát sinh, lũy kế hay giá trị tại một thời điểm.

Cũng không cộng dự báo năm cũ với dự báo năm cập nhật cho cùng khoảng thời gian. Đó là hai phiên bản của cùng kỳ, không phải hai kỳ lợi ích. Báo cáo cần liên kết phiên bản gốc, bản cập nhật và kết quả thực tế.

## 7. Dự báo, mục tiêu, cam kết và thực tế là bốn lớp khác nhau

### 7.1. Định nghĩa dùng trong bài

| Lớp phát biểu | Câu hỏi trả lời | Ví dụ giả lập | Cần ghi gì? |
|---|---|---|---|
| Dự báo | với dữ kiện và giả định hiện tại, điều gì được kỳ vọng xảy ra? | ở mức dùng đầy đủ, 9 giờ công suất ròng/tháng | mô hình, điều kiện, kỳ, phiên bản và mức bất định |
| Mục tiêu | tổ chức muốn đạt mức nào trong phạm vi nào? | hướng tới tỷ lệ sai cấp 2% trong tập vận hành đã định | nguồn quyền, mốc, định nghĩa, chủ sở hữu và phụ thuộc |
| Cam kết | ai đã chấp nhận làm/đảm nhận kết quả gì theo cơ chế nào? | chủ quy trình nhận tổ chức xác minh và báo cáo theo mốc đã thống nhất | người, đối tượng, phạm vi, thời hạn, điều kiện và bằng chứng chấp nhận |
| Thực tế | đã quan sát hoặc xảy ra điều gì? | 10/300 phiếu sai cấp trong tháng báo cáo | nguồn, thời kỳ, độ bao phủ và cách tính |
| Kết quả đã xác minh | phần thực tế nào đã đủ đối soát theo tiêu chí? | số giờ thao tác tránh được được đối chiếu với đối chứng có căn cứ | người xác nhận, phạm vi, phiên bản dữ liệu và giới hạn |

Các nhãn này là cách quản trị thông tin đề xuất. Cơ chế pháp lý hoặc hợp đồng của một cam kết thật phụ thuộc nội dung và thẩm quyền; bài không kết luận tính ràng buộc pháp lý từ một câu mẫu.

Dự báo có thể cao hơn hoặc thấp hơn mục tiêu. Cam kết có thể gắn với hoạt động hoặc kết quả, nhưng không được tự suy từ việc có một dự báo. Thực tế có thể khác tất cả các lớp trên mà không thay đổi con số gốc đã được ghi nhận.

### 7.2. Phê duyệt tài liệu không tự biến mọi dự báo thành bảo đảm

Người có quyền có thể chấp nhận một business case để phân bổ nguồn lực với một dự báo có bất định đã biết. Điều đó không tự làm mọi con số trong phụ lục thành bảo đảm sẽ đạt. Phải đọc quyết định cụ thể: phê duyệt phạm vi nào, cam kết nguồn lực nào, mục tiêu nào và điều kiện gì.

Ngược lại, không dùng chữ “chỉ là dự báo” để né một nghĩa vụ kết quả đã được người có quyền chấp nhận rõ. Hồ sơ cần tách quyết định, nghĩa vụ, mô hình dự báo và giả định. Nếu mục tiêu hoặc cam kết có thay đổi, ghi quyết định thay đổi riêng; không âm thầm sửa về đúng số thực tế rồi gọi là hoàn thành.

### 7.3. Cam kết về điều kiểm soát được và kết quả có phụ thuộc

Có thể cam kết việc tổ chức đo đường cơ sở, thử ca bắt buộc, phân công người xác minh hoặc cung cấp dữ liệu đúng mốc, trong phạm vi người đó được giao và đã nhận việc. Việc hoàn thành những hoạt động đó chưa đủ để khẳng định lợi ích cuối xảy ra.

Có thể có cam kết về kết quả, nhưng cần nêu điều kiện, định nghĩa đo và phân quyền. Giảm chờ phụ thuộc cả dữ liệu, áp dụng thực tế, lưu lượng và năng lực người duyệt; một đội chỉ sửa form không thể tự đại diện mọi bên bảo đảm kết quả toàn quy trình.

Mẫu ghi cam kết đề xuất:

```text
commitmentId:
người/vai trò đã nhận và căn cứ quyền:
đối tượng: hoạt động / kết quả / nguồn lực
phạm vi, mốc bắt đầu/kết thúc:
tiêu chí và nguồn đo:
điều kiện, phụ thuộc và phần ngoài quyền:
bằng chứng chấp nhận:
cách báo chênh lệch, xử lý và xem lại:
```

Không ghi “đội vận hành cam kết” khi họ chưa nhận hoặc chưa biết phần công việc. Có thể ghi “cần xác nhận đầu mối và phạm vi cam kết” để giữ vấn đề rõ ràng.

### 7.4. Bốn cách viết cùng một con số

| Cách viết | Đánh giá |
|---|---|
| “Giải pháp sẽ tiết kiệm 21.6 triệu tiền lương mỗi năm.” | không đúng căn cứ ví dụ: 21.6 là công suất ròng quy đổi ở một năm đủ mức dùng, chưa là chi tiền giảm |
| “Dự báo ở mức dùng đầy đủ có 9 giờ công suất ròng/tháng, giá trị quy đổi 1.8 triệu, theo giả định hiện tại.” | đúng trạng thái dự báo, cần dẫn mô hình và phiên bản |
| “Mục tiêu là giảm sai cấp từ 10% xuống 2% ở cùng phạm vi.” | phát biểu mục tiêu, cần người xác nhận và kế hoạch đo; chưa phải đã đạt |
| “Người có quyền đã nhận trách nhiệm đạt mục tiêu X theo điều kiện Y và tiêu chí Z.” | chỉ dùng khi có bằng chứng cam kết thật, chưa suy từ dự báo |

Không dùng từ “dự kiến” ở một chú thích nhỏ trong khi phần đầu tuyên bố chắc chắn hoàn vốn từ toàn bộ giá trị. Trạng thái phải nhất quán ở tóm tắt, bảng số, slide và quyết định đang đề nghị.

## 8. Dự báo theo thời gian và mức áp dụng

### 8.1. Một năm ổn định khác năm đầu triển khai

Từ mô hình mục 5, ở mức dùng đầy đủ giả định có 11 giờ thao tác tránh được và 2 giờ giám sát tăng thêm mỗi tháng, còn 9 giờ ròng. Nếu giữ đủ 12 tháng thì `9×12 = 108` giờ ròng/năm, quy đổi 21.6 triệu ở đơn giá 200000 đồng/giờ.

Đó là **mức năm hóa ở trạng thái ổn định**, không tự là dự báo năm đầu. Cần lịch bắt đầu, mức áp dụng và chi phí tăng thêm theo từng giai đoạn. Nếu giải pháp chỉ được dùng từ quý 2, không ghi một năm đầy đủ lợi ích ngay từ tháng 1.

### 8.2. Dự báo cơ sở năm đầu, hoàn toàn giả lập

Giả định kế hoạch:

- quý 1 chưa đưa vào sử dụng, chưa có lợi ích vận hành hoặc công việc giám sát thường xuyên của mô hình này;
- quý 2 áp dụng cho 50% khối lượng so sánh được, quý 3 là 80%, quý 4 là 100%;
- phần khối lượng áp dụng có cùng cơ cấu và hiệu quả tránh thao tác với mức dùng đầy đủ;
- 2 giờ giám sát là phần cố định mỗi tháng kể từ khi bắt đầu dùng, không giảm tỷ lệ thuận với mức bao phủ;
- công sức thiết lập/đào tạo được theo dõi trong chi phí triển khai riêng, không bị bỏ khỏi business case vì bảng này chỉ tính công suất vận hành.

Mức bao phủ ở đây là tỷ trọng công việc tương đương thực sự đi qua cơ chế mới, không chỉ tỷ lệ tài khoản đã được tạo hoặc người đã xem đào tạo. Các tỷ lệ là giả định, chưa phải số đo.

| Quý | Bao phủ giả định | Giờ tránh được gộp/quý | Giờ giám sát tăng thêm/quý | Công suất ròng/quý | Giá trị ròng quy đổi, triệu |
|---|---:|---:|---:|---:|---:|
| Q1 | 0% | 0 | 0 | 0 | 0 |
| Q2 | 50% | `11×0.50×3 = 16.5` | 6 | 10.5 | 2.10 |
| Q3 | 80% | `11×0.80×3 = 26.4` | 6 | 20.4 | 4.08 |
| Q4 | 100% | `11×1.00×3 = 33` | 6 | 27 | 5.40 |
| Tổng năm đầu | — | **75.9** | **18** | **57.9** | **11.58** |

Dự báo công suất ròng năm đầu là 57.9 giờ, quy đổi 11.58 triệu, chưa là khoản giảm chi tiền. Không cộng 11.58 với 21.6 của mức năm hóa cho cùng năm đầu: đó là hai mô tả khác của lịch/mức dùng.

### 8.3. Không giảm cả lợi ích ròng bằng một hệ số chung

Nếu tính `9 giờ ròng × mức bao phủ × số tháng`, tổng năm đầu sẽ là 62.1 giờ. Cách đó ngầm giảm cả 2 giờ giám sát theo bao phủ, trái giả định chi phí cố định đã đặt, làm cao hơn kết quả đúng của mô hình 4.2 giờ.

Công thức đúng với các giả định đang dùng:

```text
Công suất ròng kỳ t = công suất gộp đầy đủ × bao phủ t − giám sát tăng thêm t
```

Phần triển khai mới có thể làm công việc tăng thêm lớn hơn lợi ích trong một kỳ. Không cắt giá trị âm về 0 để che nguồn lực bị sử dụng. Giữ lợi ích gộp và phần tăng thêm tách được, rồi xem mô hình chi phí–lợi ích có trừ cùng việc hai lần không.

### 8.4. Đổi đối chứng làm đổi phần tăng thêm

Xét một kịch bản nhạy riêng ở mức dùng đầy đủ: một cải tiến khác đã được xác nhận sẽ làm sai cấp giảm từ 30 xuống 24 ngay cả khi không có dự án này. Dự báo với dự án vẫn là 6.

```text
Phần giảm tăng thêm có thể gắn với dự án = 24 − 6 = 18 ca
Giờ chuyển lại tránh được = 18×20/60 = 6 giờ/tháng
Cộng nhóm chứng từ giữ như giả định cũ = 3 giờ/tháng
Trừ giám sát tăng thêm = 2 giờ/tháng
Công suất ròng trong kịch bản mới = 7 giờ/tháng
```

Không dùng `30−6` rồi nhận cả phần `30−24` vào hai sáng kiến. Tuy nhiên, nếu hai sáng kiến tương tác, cần mô hình gói và bằng chứng phù hợp; phép trừ trên chỉ hợp lệ với giả định đã nêu, chưa tự xác lập quan hệ nhân quả ngoài đời.

Kịch bản này không thay dữ liệu đường cơ sở 30; nó thay đối chứng tương lai. Báo rõ việc sửa giả định và nguồn, không sửa đường cơ sở thành 24 như thể đó là điều từng quan sát.

### 8.5. Khoảng bất định không phải cam kết hoặc xác suất tự có

Có thể thử kịch bản bao phủ chậm hơn, hiệu quả giảm lỗi thấp hơn hoặc giám sát tốn nhiều công sức hơn khi có căn cứ. Ghi những giả định đi cùng nhau; không ghép mọi cực trị tùy ý rồi gọi là khoảng xác suất 95%.

Không nhân thêm một “hệ số tin cậy 80%” tùy chọn để làm số dự báo trông thận trọng. Nếu đã giảm bao phủ vì chưa chắc áp dụng, lại nhân cùng rủi ro lần nữa có thể điều chỉnh trùng. Muốn dùng giá trị kỳ vọng theo xác suất, cần các kịch bản, xác suất và quan hệ phụ thuộc có căn cứ; còn bảng thấp/cơ sở/cao chỉ là kịch bản khi chưa có xác suất.

Một dự báo có độ chắc thấp không trở thành chắc chắn sau khi được làm tròn xuống. Cần nói rõ dữ kiện nào yếu và phép kiểm tra nào giúp giảm phần chưa biết.

## 9. Cập nhật dự báo mà không xóa mục tiêu hoặc kết quả

### 9.1. Giữ bốn cột trong báo cáo

```text
Mục tiêu/bản cam kết đang có hiệu lực
Dự báo gốc được dùng lúc quyết định
Dự báo cập nhật tốt nhất tại ngày báo cáo
Kết quả thực tế đã đối soát đến ngày báo cáo
```

Dự báo cập nhật cần phản ánh điều nhóm hiện biết, kể cả khi thấp hơn cam kết. Không ép dự báo vẫn bằng mục tiêu để tránh màu đỏ; cũng không sửa mục tiêu xuống bằng dự báo rồi gọi là đã đạt. Hai hành động cập nhật có thể liên quan nhưng cần quyết định và dấu vết riêng.

### 9.2. Ví dụ nguyên nhân lệch

Nếu quý 2 bao phủ thực chỉ 40% thay vì 50%, kết quả thấp hơn có thể do triển khai chậm hoặc kênh chưa được đưa vào. Nếu đủ bao phủ nhưng không giảm thời gian thao tác như dự kiến, giả thuyết cơ chế hoặc số phút cơ sở cần được xem lại.

Phân tích theo các thành phần:

- số và cơ cấu công việc;
- mức áp dụng thực sự;
- chênh lệch lỗi/kết quả so với đối chứng;
- phút thao tác tránh được mỗi sự kiện;
- công việc tăng thêm;
- đơn giá quy đổi, dòng chi thực và thời kỳ;
- dữ liệu chưa đủ hoặc thay cách đo.

Không gán mọi chênh lệch cho đội công nghệ. Dữ liệu, người dùng, quy tắc, công suất xử lý hoặc giả định ban đầu đều có thể là nguyên nhân. Chỉ kết luận sau khi có bằng chứng trong phạm vi.

### 9.3. Cầu nối giữa hai bản dự báo

Một cầu nối có thể ghi:

```text
Dự báo trước
± ảnh hưởng khối lượng/cơ cấu
± ảnh hưởng lịch và mức áp dụng
± ảnh hưởng hiệu quả thực hiện
± ảnh hưởng công việc tăng thêm
± thay đổi đối chứng hoặc cách định giá có căn cứ
= dự báo cập nhật
```

Nếu các yếu tố tương tác, nêu quy tắc phân rã hoặc dùng kịch bản chung; không mặc định cộng các chênh lệch đơn biến là chính xác. Mục đích là giải thích thay đổi, không tạo một công thức phân bổ nguyên nhân tùy ý.

Lưu người cập nhật, ngày chốt dữ liệu, phiên bản và người xác nhận phần thay đổi. Báo rõ phần thực tế đã đo và phần còn dự báo, không ghép hai số thành một kết quả “đã thực hiện” cho cả năm.

## 10. Xác minh kết quả mà không đổi định nghĩa giữa chừng

### 10.1. Tỷ lệ sai cấp: đúng đối tượng và mẫu số

Định nghĩa đề xuất:

```text
Tỷ lệ sai cấp lần đầu =
  số phiếu tiền hợp lệ, đủ chứng từ bị chọn sai cấp ngay lần đầu
  / số phiếu tiền hợp lệ, đủ chứng từ đã định tuyến lần đầu × 100%
```

Trong dữ liệu cơ sở: `30/300 = 10%`. Mục tiêu giả định `6/300 = 2%` tương ứng giảm 8 **điểm phần trăm**, hoặc giảm tương đối 80% nếu so trên cùng phạm vi. Đây vẫn là mục tiêu/dự báo, không phải kết quả đã đạt.

Nếu một kỳ báo cáo giả lập có 10/300 ca sai, tỷ lệ quan sát là khoảng 3.33%. Không báo đạt 2% và không sửa mục tiêu về 3.33% để làm khớp. Cũng chưa tự chứng minh dự án tạo toàn bộ chênh lệch với 10%: cần đối chứng, cơ cấu tập, mức áp dụng và chất lượng dữ liệu.

Phiếu thiếu chứng từ vẫn được chọn cấp là lỗi tiếp nhận riêng. Không thêm 60 phiếu thiếu chứng từ vào mẫu số 300 để làm tỷ lệ thấp hơn. Sửa lại cấp sau đó không xóa cấp lần đầu. Nếu thiếu log, báo phần chưa xác định và độ bao phủ; không thay cấp thực tế chưa biết bằng cấp mong đợi.

Mẫu số bằng không là chưa có dữ liệu đo tỷ lệ trong tập đó, không phải 0% sai cấp. Khi mức dùng thay đổi, giữ cả số ca và tỷ lệ để người đọc thấy phạm vi.

### 10.2. Thời gian chờ không phải thời gian lao động

Định nghĩa đề xuất:

```text
Chờ đã kết thúc = bắt đầu xử lý tại cấp duyệt − vào hàng đợi cấp duyệt
Tuổi hàng đợi mở = mốc báo cáo − vào hàng đợi cấp duyệt
```

Hàng đợi cấp duyệt bắt đầu sau khi phiếu tiền hợp lệ và đủ chứng từ. Thời điểm phê duyệt xong khác bắt đầu xử lý. Nếu cần đo chờ tiếp nhận hoặc bổ sung, dùng chỉ số riêng có mốc rõ.

Ví dụ độc lập với bảng 400 phiếu, cùng ngày và múi giờ:

| Ca | Vào hàng đợi | Bắt đầu xử lý | Trạng thái ở 11:00 | Kết quả |
|---|---|---|---|---|
| W1 | 08:00 | 08:30 | đã bắt đầu | chờ đã kết thúc 30 phút |
| W2 | 08:10 | chưa bắt đầu | đang mở đã xác nhận | tuổi mở 170 phút; chờ đã kết thúc chưa có |

Không nhập W2 bằng 0 vào trung bình chờ đã kết thúc. Cũng không trộn 170 với 30 như hai giá trị cùng loại. Timestamp vắng chưa tự chứng minh đang mở nếu trạng thái cũng chưa được xác nhận.

Một phiếu W1 chờ 30 phút không có nghĩa người xử lý đã làm 30 phút cho nó. 20/12 phút trong công thức lợi ích là **thao tác chủ động tránh được**, cần đo riêng. Không quy toàn bộ thời gian chờ thành quỹ lương tiết kiệm rồi cộng với giờ thao tác đã định giá.

Chờ giảm có thể là lợi ích dịch vụ khác với công suất nội bộ. Có thể báo cả hai nếu giữ đơn vị và tránh định giá cùng tác động hai lần. Khi chưa có phương pháp định giá và căn cứ phù hợp, giữ lợi ích chờ dưới dạng thời gian/chất lượng thay vì tự tạo khoản tiền.

### 10.3. Đối chiếu lợi ích thực với cơ chế dự báo

Để xác minh 8 giờ chuyển lại tránh được, cần số ca theo phạm vi, thời gian thao tác và một đối chứng có căn cứ. Chỉ thấy số lỗi giảm chưa đủ để xác nhận 20 phút mỗi ca hoặc toàn bộ giờ thực sự được giải phóng.

Để xác minh giảm chi tiền, cần khoản chi đã giảm hoặc không còn phải trả so với đối chứng, thời điểm và người xác nhận. Một hóa đơn chưa đến hạn không chứng minh khoản chi đã biến mất. Trì hoãn thanh toán sang năm sau khác với tiết kiệm chi phí.

Để xác minh tái sử dụng công suất, cần người sở hữu xác nhận giờ làm đã chuyển vào công việc có ích hoặc hỗ trợ kết quả nào trong phạm vi. Không coi việc ghi “có thể làm thêm” là sản lượng thực tế. Nếu cùng thời gian đã dùng để giảm tăng ca, không nhận thêm toàn bộ sản lượng từ nó.

### 10.4. Bằng chứng và trách nhiệm xác nhận

| Phần | Vai trò đề xuất cần xác nhận | Bằng chứng |
|---|---|---|
| quy tắc và kết quả đúng | chuyên gia nghiệp vụ/nguồn quy tắc | ca, phạm vi và phiên bản |
| số sự kiện và dữ liệu | chủ dữ liệu/vận hành | mã phiếu, lần định tuyến đầu, trường hợp thiếu log |
| thời gian thao tác | người thực hiện và chủ quy trình | quan sát có định nghĩa, cách lấy mẫu và ngoại lệ |
| công việc tăng thêm | đầu mối vận hành | giờ giám sát, đối soát, hỗ trợ và quan hệ với TCO |
| khoản chi giảm thực | đầu mối theo dõi chi phí được giao | hợp đồng/kế hoạch chi, hóa đơn, kỳ và phần tránh được |
| sử dụng công suất | chủ đơn vị/quy trình | công việc nhận thêm hoặc nguồn lực được phân bổ lại |
| tổng hợp và khuyến nghị | BA cùng chủ sở hữu lợi ích | sổ lợi ích, quan hệ trùng, phép tính, kịch bản và giới hạn |

Vai trò phải gắn người giữ và phạm vi nhận trách nhiệm trong hồ sơ thật. Chủ sở hữu lợi ích không tự bảo đảm mọi dự báo sẽ xảy ra; họ chịu trách nhiệm quản lý, theo dõi, giải thích và thực hiện phần được giao. Cam kết cụ thể cần có căn cứ riêng.

## 11. Áp dụng cách kiểm soát này vào các tình huống độc lập

### 11.1. Hoàn tiền: tránh mất tiền và thu hồi tiền không tự là hai lợi ích

Dữ kiện giả lập riêng: đơn 900000 đồng, hai lần hoàn gốc R1 300000, R2 200000; R2 gửi lại cùng mã. Giả định hai lần gốc đã được ghi nhận thành công, không có khoản khác trong phạm vi. Số dư sau hai lần là 400000, bản R2 gửi lại không tạo khoản hoàn thứ ba.

Nếu cơ chế hiện tại đã loại đúng bản trùng, không được tự nhận 200000 là lợi ích tăng thêm chỉ vì cơ chế mới cũng loại được. Cần đối chứng: trong tình huống nào, với tần suất nào và mức tiền nào thực sự có thể bị xử lý lặp nếu không thay đổi?

Nếu một khoản hoàn lặp 200000 đã thật sự xảy ra rồi được thu hồi, ghi riêng tiền ra, tiền thu hồi, mốc và công sức khôi phục. Không cùng báo tránh mất 200000 **và** thu hồi 200000 cho chính một khoản mà không chỉ ra hai kịch bản. Tránh mất và thu hồi là hai mô tả khác nhau về trạng thái của khoản đó.

Nếu có phí giao dịch thực trả cho lần xử lý lặp và công sức đối soát, chúng có thể là các tác động độc lập cần đo. Không tự giả định chúng đã có trong 200000 hoặc đương nhiên phát sinh. Cần khóa yêu cầu, phạm vi đơn hàng, trạng thái ghi nhận và số lần tác động; hai khoản bằng nhau không tự là trùng.

Phí công nghệ chống lặp thuộc chi phí giải pháp, còn tiền hoàn hợp lệ là dòng nghiệp vụ đơn hàng. Giữ ranh giới khi tính business case. Không lấy ngưỡng phiếu 20 triệu làm chính sách hoàn tiền vì dữ kiện không cung cấp điều đó.

### 11.2. Fit-Gap hai CRM: không cộng sản lượng và doanh thu như hai lớp cùng nguồn

Bài Fit-Gap dùng CRM_A/CRM_B giả lập. Mỗi phương án phải được đánh giá trên cùng nhu cầu và bằng chứng. `UNKNOWN` là phần chưa có căn cứ, không tự là `FIT`, `GAP` hoặc một mức lợi ích chắc chắn.

Nếu dự báo CRM giúp giải phóng giờ xử lý để bán hàng, cần tách chuỗi: giờ thực có thể tái dùng → hoạt động tăng thêm → kết quả bán hàng tăng thêm → giá trị phù hợp. Không cộng toàn bộ giá trị giờ đó với toàn bộ lợi nhuận tăng thêm do chính giờ ấy tạo ra khi hai số đang là hai cách định giá cùng nguồn lực/kết quả.

Giờ được tái dùng có thể được báo như chỉ số dẫn dắt, kết quả bán hàng là chỉ số sau cùng. Doanh thu cũng không tự là lợi ích ròng: còn chi phí phục vụ, biên giá trị và đối chứng. Bài không cung cấp những dữ kiện đó nên không đặt một con số doanh thu hoặc lợi nhuận thực tế.

Không cộng lợi ích đầy đủ của CRM_A và CRM_B nếu chúng là hai lựa chọn thay thế cho cùng phạm vi. Nếu tổ chức chọn một gói kết hợp, phải mô tả lại phạm vi, dữ liệu, chi phí và lợi ích không trùng, thay vì cộng hai business case riêng.

### 11.3. Ba hồ sơ nhà cung cấp: lời hứa lợi ích không bù điều kiện

Bài lựa chọn nhà cung cấp dùng ba hồ sơ NCC_1, NCC_2, NCC_3, độc lập với hai CRM. Giả định NCC_1 và NCC_3 đã chứng minh đủ điều kiện; NCC_2 chưa chứng minh đủ. Loại NCC_2 trước khi chấm trong vòng hiện tại.

Dự báo tiết kiệm cao, demo đẹp hoặc một câu “cam kết hiệu quả” của NCC_2 không bù điều kiện chưa chứng minh. Không gán điểm 0 rồi đưa vào xếp hạng như hồ sơ đã được chấm. Nếu được phép bổ sung, xác nhận đủ điều kiện trước bước chấm và lưu căn cứ.

Đối với hồ sơ đủ điều kiện, phân biệt: lời ước lượng của bên cung cấp, mục tiêu của tổ chức, kết quả demo đã đối soát và nghĩa vụ được ghi nhận đúng thẩm quyền. Một câu trong tài liệu bán hàng không tự được xem là nghĩa vụ kết quả đã được hai bên chấp nhận; ngược lại, nếu có nghĩa vụ cụ thể thì không làm nhẹ bằng cách gọi lại là dự báo. Cần người có trách nhiệm với hồ sơ giao kết xác nhận nội dung và phạm vi, không suy trạng thái từ việc cùng dùng chữ “cam kết”.

### 11.4. API giao hàng: không đếm bản gửi lại thành kết quả phục vụ mới

Đối soát theo cặp mã vận đơn–mã sự kiện. Giả định WB001 kỳ vọng E1, E2, E3 theo thứ tự nghiệp vụ; thực nhận E1, E3, E3 gửi lại rồi E2. Có bốn lần nhận nhưng ba sự kiện duy nhất. Bản E3 lặp không được áp tác động nghiệp vụ lần hai.

Một dashboard ghi bốn bản tin xử lý không chứng minh bốn lần giao hàng hoặc bốn kết quả tạo giá trị. Phí kỹ thuật có thể tính theo số lần nhận, còn lợi ích nghiệp vụ có thể theo sự kiện duy nhất hoặc vận đơn hoàn tất. Phải dùng đúng đơn vị cho mỗi phép đo.

E2 chưa nhận ngay sau E3 có thể đến muộn; muốn nghi thất lạc cần nguồn kỳ vọng và mốc chờ đã thống nhất. Khi E2 tới, khép khoảng trống và đối soát theo hợp đồng, không lấy dòng nhận cuối làm trạng thái nghiệp vụ mới nhất một cách mặc định. Sự kiện hoàn toàn chưa nhận khác bản tin có `eventId = null`.

Nếu cơ chế mới giảm đối soát thủ công, đo công việc tránh được thực sự. Không tính cả “giảm bản lỗi”, “giảm sự cố” và “giảm giờ xử lý” thành ba khoản tiền khi cùng dựa vào một tập giờ. Ngược lại, giờ thao tác và phí phát lại trả ngoài có thể độc lập nếu được chứng minh và chưa nằm trong một tổng khác.

## 12. Quy trình kiểm soát trước khi trình business case

### 12.1. Sáu bước thực hành

1. **Chốt ranh giới:** góc nhìn, thời kỳ, đối chứng, phương án và đơn vị gốc.
2. **Lập sổ:** mã duy nhất cho kết quả gốc, phép quy đổi và trạng thái thông tin.
3. **Vẽ quan hệ:** phần–tổng, cùng nguồn lực, phần giao, dự án đóng góp và cách dùng thay thế.
4. **Tính theo thời gian:** mức áp dụng, độ trễ, công việc tăng thêm và kịch bản có căn cứ.
5. **Đối soát trạng thái:** giữ dự báo/mục tiêu/cam kết/thực tế riêng, xác nhận đúng phạm vi.
6. **Tổng hợp và theo dõi:** chỉ cộng các khoản độc lập, lưu phiên bản, chênh lệch và việc cần xem lại.

Đây là quy trình phân tích nội dung, không thay cơ chế phê duyệt của tổ chức. Mức chi tiết phải phù hợp tác động của quyết định. Không thu dữ liệu chi tiết không cần thiết chỉ để hoàn tất mọi ô trong biểu mẫu.

### 12.2. Những phép đối soát cần làm được

| Phép đối soát | Kết quả trong ví dụ |
|---|---|
| các phần bằng tổng gốc | 8 + 3 = 11 giờ gộp/tháng |
| gộp trừ công việc tăng thêm bằng ròng | 11 − 2 = 9 giờ ròng/tháng |
| quy đổi cùng đơn vị | 9×200000 = 1.8 triệu/tháng |
| không cộng tổng với các phần | không dùng 1.6+0.6+2.2 thành lợi ích mới |
| nguồn lực được phân bổ không vượt tổng | nhánh tăng ca dùng 3, công suất khác dùng 8 trong 11 giờ gộp |
| phát sinh bằng tổng kỳ | 10.5+20.4+27 = 57.9 giờ ròng năm đầu |
| gộp năm trừ công việc tăng thêm khớp ròng | 75.9 − 18 = 57.9 |
| năm hóa không bị dùng như năm đầu | 108 giờ ổn định khác 57.9 giờ theo lịch triển khai |
| phần tăng thêm theo đối chứng đúng | kịch bản đối chứng 24, với dự án 6 → tránh 18 ca, không phải 24 |
| nguồn mục tiêu và dự báo tách biệt | dự báo cập nhật không tự sửa mục tiêu/cam kết |

Nếu tổng trong báo cáo bộ phận và danh mục khác nhau, giải thích bằng phạm vi, loại lợi ích, mã nguồn và quy tắc phân bổ. Không làm cho chúng bằng nhau bằng cách xóa lợi ích chưa hiểu hoặc cộng các bản sao.

### 12.3. Cách viết tóm tắt không gây hiểu nhầm

Một câu phù hợp với mô hình cơ sở của bài:

> Dự báo phiên bản giả lập F1 cho năm đầu là 57.9 giờ công suất ròng, quy đổi 11.58 triệu đồng, theo mức bao phủ 0%/50%/80%/100% và 2 giờ giám sát mỗi tháng từ quý 2. Chưa có khoản giảm chi tiền được xác nhận. 108 giờ/năm là mức năm hóa khi đủ sử dụng, không cộng vào năm đầu. Mục tiêu giảm sai cấp và cam kết của các vai trò được quản lý riêng; cần đối soát thực tế và đối chứng trước khi xác nhận lợi ích đạt.

Câu không cần dùng hết mọi dữ kiện ở mọi cuộc họp, nhưng phải giữ thông tin có thể làm người nhận hiểu sai bản chất giá trị. Phụ lục chứa công thức và căn cứ; tiêu đề không được đổi công suất thành tiền tiết kiệm chắc chắn.

## 13. Bài tập

### Bài 1 — Khử trùng một bảng lợi ích

Bảng đang đề xuất lợi ích tháng: giảm chuyển sai cấp 1.6 triệu, giảm trả lại chứng từ 0.6 triệu, tăng năng suất 2.2 triệu và tiết kiệm lương 2.2 triệu. Tất cả dùng cùng số liệu 8+3 giờ trong bài; chưa có kế hoạch giảm khoản chi.

1. Tính tổng sai và tổng gộp đúng theo nguồn lực duy nhất.
2. Nêu các dòng được giữ như chỉ số/giải thích thay vì khoản tiền cộng thêm.
3. Tính ròng nếu thêm 2 giờ giám sát, đơn giá 200000 đồng/giờ.
4. Nếu TCO đã có hai giờ giám sát, trình bày lợi ích/chi phí thế nào để không trừ lại?
5. Nêu tình huống cùng sự kiện vẫn có hai lợi ích độc lập hợp lệ.

### Bài 2 — Dự báo theo lịch triển khai

Dùng bao phủ Q1/Q2/Q3/Q4 là 0%/50%/80%/100%, 11 giờ gộp mỗi tháng khi đủ mức dùng, giám sát cố định 2 giờ/tháng từ quý 2, đơn giá quy đổi 200000 đồng/giờ.

1. Tính giờ gộp, giờ tăng thêm và giờ ròng năm đầu.
2. Tính giá trị quy đổi và mức năm hóa khi đủ sử dụng cả năm.
3. Tại sao không nhân 9 giờ ròng với bao phủ để ra cùng kết quả?
4. Vì sao chưa được gọi kết quả là khoản tiết kiệm lương cam kết?

### Bài 3 — Đối chứng và phần đóng góp

Giả định tương lai không có dự án cũng sẽ còn 24 ca sai cấp nhờ một sáng kiến khác; có dự án kỳ vọng còn 6. Nhóm thiếu chứng từ vẫn tránh 3 giờ, giám sát 2 giờ/tháng; 20 phút/ca chuyển lại như cũ.

1. Tính phần giảm tăng thêm và công suất ròng ở mức dùng đầy đủ.
2. Có sửa dữ liệu cơ sở 30 thành 24 không?
3. Nếu hai dự án cùng cần cho một lợi ích, có cho mỗi dự án nhận toàn bộ rồi cộng vào danh mục không?
4. Nếu phần chi mới tăng thêm đã trừ chi cũ, bảng lợi ích có cộng chi cũ tránh được lần nữa không?

### Bài 4 — Phân biệt trạng thái và trách nhiệm

Phân loại và sửa các câu sau:

- “Business case được duyệt nên 21.6 triệu công suất quy đổi đã trở thành tiền tiết kiệm được bảo đảm.”
- “Mục tiêu 2%, tháng này 3.33%, hãy sửa mục tiêu về 3.33% để báo đã đạt.”
- “Đội vận hành chưa nhận việc nhưng được ghi cam kết hỗ trợ toàn tổ chức.”
- “Dự báo cập nhật thấp hơn cam kết; giữ số dự báo bằng cam kết để tránh báo cáo xấu.”

Nêu nội dung tối thiểu của một cam kết rõ phạm vi và cách giữ lịch sử khi dự báo đổi.

### Bài 5 — Đơn vị đo và các bài thực hành độc lập

1. Tính sai cấp cơ sở 30/300 và mục tiêu 6/300; nêu điểm phần trăm và giảm tương đối, cùng trạng thái của chúng trong bài.
2. W1 từ 08:00 tới 08:30 đã bắt đầu xử lý, W2 vào 08:10 còn mở lúc 11:00: tính chỉ số và giải thích vì sao không quy cả thời gian chờ thành giờ lương tiết kiệm.
3. Đơn 900000, R1 300000, R2 200000, R2 gửi lại: số dư đúng là gì? Nếu đối chứng cũng chặn đúng R2 trùng, có nhận 200000 thành lợi ích tăng thêm không?
4. Với hai CRM thay thế, có cộng toàn bộ lợi ích A+B không? NCC_2 trong ba hồ sơ chưa chứng minh đủ điều kiện nhưng hứa tiết kiệm cao nhất: xử lý thế nào?
5. WB001 nhận E1, E3, E3, E2: có bao nhiêu lần nhận và sự kiện duy nhất, cần gì để nghi thất lạc E2, vì sao không dùng cùng số đếm cho giá trị nghiệp vụ và phí kỹ thuật?

## 14. Tự đối chiếu đáp án

### Đáp án Bài 1

Tổng sai là 6.6 triệu/tháng. Hai nguồn giờ gốc chỉ là 8+3 = 11 giờ, quy đổi 2.2 triệu gộp. “Tăng năng suất” là tổng của hai phần; “tiết kiệm lương” lại dùng cùng giờ và chưa có khoản chi giảm. Có thể giữ các mô tả/số ca như chỉ số liên quan, không cộng tiền của chúng lần nữa.

Trừ 2 giờ giám sát còn 9 giờ, quy đổi 1.8 triệu ròng. Nếu TCO đã tính công việc đó, dùng lợi ích gộp và chi phí tương ứng, hoặc nối rõ khoản đã trừ khi dùng ròng; không trừ cùng 0.4 triệu hai lần.

Cùng một ca có thể tránh 10 phút thao tác và một phí giao dịch trả ngoài thật sự khác, nếu phí chưa nằm trong định giá giờ hoặc khoản khác và đối chứng/căn cứ phù hợp. Cần chứng minh nguồn lực/tiền tách biệt, không chỉ hai tên khác nhau.

### Đáp án Bài 2

Giờ gộp Q2/Q3/Q4 là 16.5/26.4/33, tổng 75.9. Giám sát là 6 mỗi quý từ Q2, tổng 18. Ròng là 57.9 giờ, quy đổi 11.58 triệu năm đầu. Mức ổn định cả năm là 108 giờ ròng, quy đổi 21.6 triệu; không cộng hai số cho cùng năm.

Nhân 9 với bao phủ làm giảm luôn công việc giám sát cố định, cho 62.1 giờ thay vì 57.9, cao hơn 4.2. Cần tính gộp theo bao phủ rồi trừ phần tăng thêm đúng lịch.

Đây là dự báo công suất với giả định, chưa có khoản chi lương giảm, cam kết đúng thẩm quyền hoặc kết quả đã xác minh. Một dự báo được chấp thuận làm căn cứ kế hoạch không tự là bảo đảm tiền tiết kiệm.

### Đáp án Bài 3

Phần giảm tăng thêm là `24−6 = 18` ca, cho 6 giờ chuyển lại tránh được. Cộng 3 giờ chứng từ và trừ 2 giám sát, còn 7 giờ ròng/tháng theo kịch bản. Đường cơ sở vẫn là 30; 24 là đối chứng tương lai trong nhánh mới, cần nguồn xác nhận.

Không cộng toàn bộ cùng lợi ích ở hai dự án thành gấp đôi danh mục. Có thể dùng một lợi ích chung, phân bổ theo quy ước hoặc báo phần đóng góp không cộng. Quy ước phân bổ chưa chứng minh mỗi dự án độc lập tạo phần giá trị đó.

Không trừ/cộng khoản chi cũ tránh được hai lần. Dùng các tổng tuyệt đối có cầu nối, hoặc mô hình tăng thêm nhất quán. Không biến khoản tránh chi thành tiền được cấp cho dự án nếu nó chưa được bố trí như nguồn thật.

### Đáp án Bài 4

Câu đầu nhầm phê duyệt với bảo đảm, công suất với tiền. Cần đọc quyết định được chấp nhận, giữ 21.6 là mức năm hóa công suất giả lập, chưa là tiền giảm đã xác nhận.

Câu thứ hai đổi mục tiêu để che chênh lệch. Giữ thực tế 3.33% riêng với mục tiêu 2%, báo khoảng cách và nguyên nhân có căn cứ. Thay mục tiêu nếu được quyết định hợp lệ cần lịch sử, không gọi như đã đạt mục tiêu cũ.

Câu thứ ba chưa có bằng chứng người/vai trò nhận trách nhiệm hoặc quyền cho phạm vi. Ghi cần xác nhận phân công và phạm vi cam kết. Câu thứ tư làm sai dự báo hiện tại; dự báo cần phản ánh điều biết tốt nhất, song song với cam kết và việc xử lý chênh lệch.

Cam kết cần người/vai trò và căn cứ quyền, đối tượng, phạm vi, mốc, tiêu chí/nguồn đo, điều kiện/phụ thuộc và bằng chứng nhận. Giữ dự báo gốc, bản cập nhật, mục tiêu/cam kết và thực tế cùng phiên bản/ngày chốt; không ghi đè tất cả thành một cột.

### Đáp án Bài 5

Cơ sở giả lập là 10%, mục tiêu là 2%; chênh 8 điểm phần trăm, giảm tương đối 80%. Chưa có kết quả sau thay đổi trong bài để khẳng định cải thiện đã đạt. Phiếu thiếu chứng từ bị chọn cấp theo dõi riêng, không đưa vào mẫu số đủ điều kiện để làm tỷ lệ thấp đi.

W1 chờ đã kết thúc 30 phút. W2 có tuổi mở 170 phút; chờ đã kết thúc chưa có. Người xử lý không nhất thiết lao động suốt khoảng chờ đó, nên không mặc định đổi toàn thời gian lịch thành giờ lương rồi cộng với phút thao tác tránh được.

Số dư sau hai lần hoàn gốc là 400000; bản R2 lặp không giảm thêm. Nếu đối chứng cũng chặn đúng, chưa có khoản tránh mất 200000 tăng thêm từ việc cơ chế mới giữ đúng kết quả. Có thể còn lợi ích khác nhưng phải có dữ kiện riêng.

Không cộng toàn lợi ích hai CRM thay thế. Nếu kết hợp phải mô tả gói và phần giá trị không trùng. NCC_2 bị loại trước chấm trong vòng hiện tại; lời hứa lợi ích không bù điều kiện. Nếu được phép bổ sung, xác minh đủ điều kiện trước khi đưa vào chấm; ba hồ sơ không lấy dữ kiện của hai CRM.

Có bốn lần nhận và ba sự kiện duy nhất. E2 chưa đến sau E3 có thể đến muộn; cần nguồn kỳ vọng và mốc chờ đã thống nhất để nghi thất lạc. Phí kỹ thuật có thể theo lần nhận theo hợp đồng; giá trị nghiệp vụ không tự tăng theo bản trùng, sự kiện cũng không tự là một giao dịch tiền.

## 15. Những lỗi thường gặp khi trình lợi ích

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Đổi tên cùng giờ thành nhiều khoản | tổng lợi ích phóng đại | truy nguồn lực gốc và quan hệ phần–tổng |
| Đồng thời dùng toàn bộ giờ để cắt chi và tăng sản lượng | cùng nguồn lực được cấp hai lần | phân bổ lượng giờ, cách dùng và bằng chứng |
| Tính net benefit rồi trừ lại cùng công việc vận hành | giá trị bị thấp do đếm chi phí hai lần | nối gộp/ròng với TCO |
| Cộng dự báo cũ và mới cùng kỳ | đếm phiên bản thành lợi ích khác | giữ cầu nối phiên bản, không cộng |
| Nhân mức năm hóa cho năm triển khai | nhận lợi ích trước khi được sử dụng | dự báo theo lịch và bao phủ thật |
| Nhân bao phủ vào mọi chi phí tăng thêm | mất chi phí cố định lúc sử dụng ít | tách gộp, cố định và biến đổi |
| Coi baseline là đối chứng mãi mãi | nhận kết quả sẽ xảy ra dù không làm | cập nhật đối chứng có căn cứ |
| Mỗi dự án nhận toàn lợi ích chung | danh mục vượt giá trị tổ chức | dùng lợi ích chung hoặc quy tắc phân bổ |
| Giờ công được gọi là tiền tiết kiệm | business case hiểu sai khả năng chi trả | tách công suất, giảm chi và chất lượng |
| Khoảng kịch bản được gọi là xác suất | mức chắc chắn không có căn cứ | công bố giả định và loại ước lượng |
| Phê duyệt business case bằng bảo đảm mọi số | trách nhiệm và kỳ vọng bị suy rộng | giữ quyết định, dự báo và nghĩa vụ riêng |
| Sửa mục tiêu/forecast bằng actual không dấu vết | mất khả năng đánh giá và trách nhiệm | lưu các lớp, phiên bản và lý do đổi |
| Tính bản gửi lại thành kết quả mới | số lượng và giá trị sai | giữ đúng khóa, sự kiện duy nhất và mục đích đo |

Một lợi ích có thể được mô tả bằng nhiều chỉ số, nhưng chỉ được đưa vào từng tổng theo ranh giới và quy tắc cộng rõ. Một con số tương lai có thể hỗ trợ quyết định, nhưng cần giữ nguyên trạng thái dự báo, điều kiện và mức bất định cho tới khi có căn cứ khác để xác nhận.