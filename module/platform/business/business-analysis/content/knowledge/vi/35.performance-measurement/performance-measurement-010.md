# Thiết kế dashboard phù hợp với câu hỏi của người ra quyết định

Một dashboard có nhiều biểu đồ và màu sắc vẫn có thể không giúp người xem biết nên làm gì. Con số chờ trung bình giảm chưa cho biết phiếu nào đang bị bỏ lại. Tỷ lệ sai cấp bằng không có thể chỉ phản ánh cấp hiện tại sau khi đã sửa, trong khi người kiểm soát cần biết lỗi ban đầu. Một báo cáo đúng phép tính cũng có thể dẫn đến quyết định sai nếu thiếu phạm vi, mẫu số hoặc tình trạng dữ liệu.

Thiết kế dashboard bắt đầu từ **người ra quyết định, câu hỏi, hành động và bằng chứng cần có**. Sau đó BA mới chọn chỉ số, cách trình bày, bộ lọc và đường truy về dữ liệu. Mỗi thành phần cần trả lời được một câu hỏi có ý nghĩa, giúp người xem phân biệt điều đã biết với phần cần điều tra.

Bài học thuộc chương **Chỉ số và đo lường** của BUSINESS_ANALYSIS. Nội dung nối mục tiêu kinh doanh, quy trình và quy tắc với đặc tả, đối soát, nghiệm thu và đánh giá sau thay đổi. Mọi mã, bản phác thảo, vai trò, dữ liệu, điều kiện cảnh báo và kết quả bổ sung trong bài đều là **giả lập phục vụ học tập**. Không có dashboard thật được triển khai hoặc một quyết định kinh doanh thực tế được xác nhận trong bài.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Chuyển câu hỏi của người quyết định thành yêu cầu cho nội dung và tương tác của dashboard.
- Phân biệt góc nhìn điều phối công việc, kiểm soát chất lượng và đánh giá kết quả.
- Chọn chỉ số cùng mẫu số, phạm vi, mốc và trạng thái dữ liệu cần hiển thị.
- Chọn bảng hoặc biểu đồ phù hợp câu hỏi, tránh dùng cách trình bày làm sai nghĩa.
- Đặc tả bộ lọc, truy vết, quyền, thời điểm dữ liệu và xử lý nhóm rỗng.
- Kiểm chứng dashboard bằng phép tính và tác vụ ra quyết định, không chỉ bằng việc biểu đồ hiển thị được.
- Ghi giới hạn khi dữ liệu chưa đủ để so sánh, xác nhận mục tiêu hoặc quy kết nguyên nhân.

## 2. Bắt đầu bằng một tình huống quyết định

Trước khi vẽ màn hình, BA trao đổi với từng nhóm người xem:

1. Họ cần quyết định việc gì, trong phạm vi và quyền nào?
2. Quyết định diễn ra khi nào; chậm thông tin có hậu quả gì?
3. Họ cần biết hiện trạng, xu hướng, ngoại lệ hay một đối tượng cụ thể?
4. Điều gì sẽ khiến họ hành động khác đi?
5. Sau khi nhìn số, họ cần tra thêm dữ kiện nào để hành động đúng?

Câu “lãnh đạo cần xem tổng quan” chưa đủ. Cần làm rõ tổng quan để chọn nguồn lực, điều tra sai lệch, xem xét mở rộng giải pháp hay chỉ nhận biết tình hình. Các quyết định khác nhau có thể cần cùng dữ liệu nhưng mức chi tiết và nhịp xem khác nhau.

| Người xem giả lập | Câu hỏi | Hành động cần được hỗ trợ | Dữ kiện cần nhìn thấy |
|---|---|---|---|
| Đầu mối điều phối | Phiếu nào thuộc phạm vi tôi đang chưa được bắt đầu, chờ lâu đến đâu? | Tra phiếu, xác nhận người chịu trách nhiệm, điều phối theo quyền | Danh sách pending có tuổi chờ, đơn vị, cấp và người nhận hiện tại theo chính sách |
| Chủ quy trình | Điều kiện đầu vào/cấp duyệt có được tuân thủ, lỗi ở đâu? | Điều tra, giao xử lý, kiểm chứng sửa và bảo vệ kiểm soát | Sai cấp ban đầu, lỗi đầu vào, lịch sử và phiên bản quy tắc |
| Người xem xét kết quả thay đổi | Chờ có tốt hơn mà không bỏ nhóm khó hoặc làm sai kiểm soát không? | Tiếp tục theo dõi, bổ sung dữ liệu, điều chỉnh hoặc trình quyết định phạm vi | Cùng định nghĩa qua thời gian, nhóm còn chờ, dữ liệu thiếu và điều kiện so sánh |
| Chủ dữ liệu/báo cáo | Kết luận đang dựa trên dữ liệu đầy đủ đến đâu? | Đối soát nguồn, phục hồi mốc, công bố hiệu chỉnh | Độ đầy đủ mốc, bản dữ liệu, trạng thái nguồn và ảnh hưởng tới chỉ số |

Đây là phân vai học tập, không tự trao quyền phân công lại, sửa dữ liệu hoặc phê duyệt thay đổi cho bất kỳ ai. Dashboard cung cấp bằng chứng và đường đi tới công việc; quyền hành động vẫn dựa trên cơ chế thực tế.

### 2.1. Cùng một màn hình không nhất thiết phục vụ tốt mọi quyết định

Một danh sách 100 dòng có thể cần cho điều phối nhưng làm người xem xu hướng khó nhận ra kết quả. Một thẻ số lớn phù hợp nhận biết nhưng chưa đủ để xử lý một phiếu. Có thể thiết kế các góc nhìn liên kết với cùng định nghĩa, thay vì đưa mọi trường lên một trang.

Không nhất thiết tạo ba sản phẩm hoặc ba nguồn dữ liệu riêng. Điều cần tách là mục đích, quyền và mức chi tiết. Nếu cùng một con số xuất hiện ở nhiều góc nhìn, tên, công thức, phạm vi và phiên bản phải nhất quán.

### 2.2. Định nghĩa hành động trước khi thêm thành phần

Với mỗi thẻ, bảng hoặc biểu đồ, ghi một câu: “Người X dùng thành phần này để biết Y, rồi có thể làm Z trong phạm vi quyền”. Nếu chưa viết được, hỏi lại vì sao cần thành phần đó.

Một biểu đồ không có hành động ngay vẫn có thể hữu ích cho hiểu biết hoặc giám sát. Tuy nhiên, cần biết nó hỗ trợ câu hỏi nào và giới hạn nào, thay vì thêm vì dữ liệu đã có sẵn hoặc vì màn hình còn chỗ trống.

## 3. Tình huống xuyên suốt: dashboard quy trình duyệt phiếu

### 3.1. Dữ kiện nghiệp vụ bắt buộc

Quy trình dùng đồng Việt Nam, theo thứ tự:

1. Kiểm tra số tiền là **số nguyên dương**. Không tự làm tròn số thập phân để trở thành hợp lệ.
2. Nếu tiền hợp lệ nhưng phiếu thiếu chứng từ, trả bổ sung **trước khi chọn cấp duyệt**.
3. Chỉ với phiếu có tiền hợp lệ và đủ chứng từ: dưới 20.000.000 đồng chọn trưởng bộ phận; từ 20.000.000 đồng chọn giám đốc.
4. Cần đo thời gian chờ và tỷ lệ sai cấp.

Chọn cấp chưa phải ra quyết định duyệt. Cấp đúng chưa chứng minh một cá nhân cụ thể có quyền với phiếu; danh tính, đơn vị, ủy quyền và hiệu lực phải có quy tắc riêng nếu thuộc phạm vi hệ thống. Không suy quyền từ ngưỡng tiền.

Các giá trị 0, số âm hoặc 1,5 đồng không qua kiểm tra tiền. Phiếu 19.999.999 đồng thiếu chứng từ vẫn chưa được chọn cấp. Đúng 20.000.000 đồng và đủ chứng từ thuộc giám đốc. Dấu chấm tách hàng nghìn, 1,5 biểu diễn số thập phân; định dạng chuỗi nhập cần được làm rõ theo kênh thực tế.

### 3.2. Mục tiêu dashboard giả lập

Mục tiêu **DB-G1** là giúp người có trách nhiệm nhận biết chờ bắt đầu xem xét, sai cấp ban đầu, lỗi đầu vào và giới hạn dữ liệu để chọn hành động phù hợp. Bài chưa có ngưỡng chờ hoặc dữ liệu trước thay đổi đã được xác nhận; không tự gắn nhãn toàn quy trình đạt mục tiêu hoặc đã cải thiện.

Có ba góc nhìn đề xuất:

- **Điều phối:** danh sách phiếu chưa bắt đầu và thông tin để tìm đúng đầu mối.
- **Kiểm soát:** sai cấp/lỗi đầu vào, lịch sử và dữ liệu cần điều tra.
- **Đánh giá kết quả:** chỉ số có phạm vi, phân đoạn, chuỗi thời gian khi có dữ liệu đủ và các điều kiện bảo vệ.

Các ca hoàn tiền, Fit-Gap hai CRM, lựa chọn ba hồ sơ nhà cung cấp và giao hàng là các tình huống độc lập. Khi sử dụng ví dụ ở mục riêng, chúng không thêm phiếu, mẫu số hoặc ngưỡng vào dashboard duyệt phiếu.

## 4. Chốt định nghĩa trước khi chọn cách hiển thị

### 4.1. Thời gian chờ bắt đầu

    Chờ = mốc người duyệt thực sự bắt đầu xem xét
           − mốc phân công ban đầu vào hàng đợi

Mốc bắt đầu phải có nghĩa nghiệp vụ đã được xác nhận; tải nền danh sách hoặc thời điểm hoàn tất không tự thay mốc đó. Sửa phân công không đặt lại mốc đầu. Có thể lưu mốc sửa để giải thích, không xóa thời gian đã chờ.

Chỉ phiếu đã bắt đầu và có đủ mốc hợp lệ mới có chờ hoàn chỉnh để tính trung bình theo định nghĩa. Dashboard phải nêu số lượng và phạm vi nhóm tính được. Không cho phiếu chưa bắt đầu hoặc thiếu mốc bằng không phút.

### 4.2. Phiếu chưa bắt đầu tại mốc chốt

    Tỷ lệ chưa bắt đầu = số phiếu đủ điều kiện đã phân công nhưng chưa bắt đầu
                          / số phiếu đủ điều kiện đã phân công trong nhóm đã chốt

    Tuổi chờ pending = mốc chốt − mốc phân công ban đầu

Tuổi chờ là khoảng đã chờ đến lúc quan sát, không phải chờ hoàn chỉnh đến bắt đầu. Khi mốc quan sát đổi, tuổi thay đổi nếu phiếu còn pending. Không giữ một tuổi chờ cũ dưới nhãn trạng thái trực tiếp hiện tại.

### 4.3. Tỷ lệ sai cấp ban đầu

    Sai cấp ban đầu = số mã phiếu đủ điều kiện chọn sai cấp lần đầu
                       / số mã phiếu đủ điều kiện đã phân công lần đầu

Giữ mã phiếu duy nhất trong cùng nhóm/cửa sổ. Đã sửa đúng vẫn phải nhìn thấy lỗi ban đầu. Cấp hiện tại đúng là thông tin khác; không dùng nó để báo 0% sai cấp ban đầu.

Phiếu tiền không hợp lệ hoặc thiếu chứng từ mà vẫn được chọn/tạo cấp hoặc phân công là **lỗi kiểm soát đầu vào**, báo riêng. Không đưa chúng vào mẫu số phiếu đủ điều kiện để làm loãng tỷ lệ sai cấp.

### 4.4. Độ đầy đủ mốc của nhóm đã bắt đầu

    Độ đầy đủ mốc = số phiếu đã bắt đầu có đủ mốc hợp lệ để tính chờ
                    / số phiếu được xác nhận đã bắt đầu trong nhóm đủ điều kiện

Đã bắt đầu nhưng mất mốc khác chưa bắt đầu. Nếu nguồn không thể xác định trạng thái, cần nhóm chưa rõ trạng thái và giới hạn riêng, không tự đưa vào pending. Bộ dữ liệu mẫu có nguồn xác nhận trạng thái độc lập để làm rõ trường hợp thiếu mốc.

Nếu mẫu số không có phần tử, hiển thị chưa xác định cùng số lượng/căn cứ, không tự cho 0% hoặc 100%. Nhóm không có phiếu chờ tính được cũng không có trung bình bằng không. Thời gian bổ sung chứng từ trước đủ điều kiện vào hàng đợi là đoạn riêng nếu muốn đo toàn hành trình.

## 5. Bộ dữ liệu DASH-01 tự chứa

### 5.1. Phạm vi và giả định

Mọi thời điểm cùng ngày **12/10/2027, UTC+7**, tính phút lịch. Nhóm được chọn theo **phân công lần đầu trong [08:00, 09:00)**, chốt trạng thái tại **10:00**. Nguồn xác nhận có 12 mã phiếu đủ điều kiện A1–A8/B1–B4, tiền nguyên dương/chứng từ đủ tại lần phân công đầu. Không có gửi lại bị đếm thành phiếu mới hoặc thay đổi tiền/chứng từ trong cửa sổ.

Đơn vị là đơn vị phiếu tại lúc tiếp nhận, cố định cho mục đích phân đoạn trong bài. Mọi mốc phân công đầu và cấp đầu của nhóm 12 có nguồn đáng tin cậy. A7 đã bắt đầu được xác nhận từ nguồn riêng nhưng chưa có mốc bắt đầu đủ tin cậy để tính chờ.

Hai dòng X1/X2 ở bảng sau là lỗi đầu vào được tạo trong dữ liệu thử, không thuộc nhóm 12 đủ điều kiện. Không có quyết định tài chính thật được tạo. Các sai lệch ở dữ liệu mẫu không phải phát hiện về một sản phẩm thực tế.

### 5.2. Mười hai phiếu đủ điều kiện

| Mã | Đơn vị | Tiền, đồng | Cấp và mốc phân công ban đầu | Sửa sau đó | Trạng thái tại 10:00 |
|---|---|---:|---|---|---|
| A1 | DV-A | 10.000.000 | Trưởng bộ phận 08:00 | Không | Bắt đầu 08:10 |
| A2 | DV-A | 20.000.000 | Trưởng bộ phận 08:05 | Giám đốc 08:12 | Bắt đầu 08:20 |
| A3 | DV-A | 30.000.000 | Giám đốc 08:10 | Không | Bắt đầu 08:30 |
| A4 | DV-A | 19.999.999 | Trưởng bộ phận 08:15 | Không | Bắt đầu 08:40 |
| A5 | DV-A | 12.000.000 | Trưởng bộ phận 08:15 | Không | Bắt đầu 08:45 |
| A6 | DV-A | 18.000.000 | Trưởng bộ phận 08:20 | Không | Bắt đầu 09:10 |
| A7 | DV-A | 40.000.000 | Giám đốc 08:25 | Không | Đã bắt đầu, thiếu mốc |
| A8 | DV-A | 5.000.000 | Trưởng bộ phận 08:20 | Không | Chưa bắt đầu |
| B1 | DV-B | 8.000.000 | Trưởng bộ phận 08:00 | Không | Bắt đầu 09:00 |
| B2 | DV-B | 25.000.000 | Trưởng bộ phận 08:05 | Giám đốc 08:15 | Bắt đầu 09:35 |
| B3 | DV-B | 20.000.000 | Giám đốc 08:10 | Không | Chưa bắt đầu |
| B4 | DV-B | 9.000.000 | Trưởng bộ phận 08:15 | Không | Chưa bắt đầu |

### 5.3. Lỗi đầu vào phải nhìn thấy riêng

| Mã | Đơn vị | Điều kiện đầu vào | Phân công trong dữ liệu thử | Kết luận |
|---|---|---|---|---|
| X1 | DV-A | 0 đồng, chứng từ đủ | Trưởng bộ phận 08:30 | Vi phạm kiểm tra tiền trước đi tiếp |
| X2 | DV-B | 7.000.000 đồng, chứng từ thiếu | Trưởng bộ phận 08:35 | Vi phạm bổ sung trước chọn cấp |

Có 14 mã trong phạm vi dữ liệu thử mở rộng, nhưng các phép đo sai cấp/chờ/pending của nhóm đủ điều kiện dùng đúng 12 mã. X1/X2 vẫn có đường tra cứu và giao xử lý riêng, không bị bỏ khỏi dashboard chỉ vì không thuộc mẫu số 12.

Bộ đề chưa có danh tính người nhận, chính sách quyền chi tiết, dữ liệu nhiều ngày hoặc mục tiêu chờ. Bản phác thảo có thể nêu trường cần bổ sung, nhưng không tự bịa người đang chịu trách nhiệm hay đường tự động phân công lại.

## 6. Tính trước bằng tay để biết dashboard phải thể hiện gì

### 6.1. Kết quả chung

Tám phiếu đủ điều kiện đã bắt đầu và có đủ mốc có chờ:

    A1: 10; A2: 15; A3: 20; A4: 25;
    A5: 30; A6: 50; B1: 60; B2: 90 phút

Tổng **300 phút**, trung bình **300/8 = 37,5 phút**. Đây là trung bình của **tám phiếu đủ mốc trong chín phiếu được xác nhận đã bắt đầu**, không phải chờ của mọi 12 phiếu.

Có **ba phiếu chưa bắt đầu**, tỷ lệ **3/12 = 25%**:

| Phiếu | Phân công đầu | Tuổi chờ ở 10:00 |
|---|---|---:|
| A8 | 08:20 | 100 phút |
| B3 | 08:10 | 110 phút |
| B4 | 08:15 | 105 phút |

A7 là một trường hợp **đã bắt đầu nhưng thiếu mốc**, không phải pending hoặc không phút. Độ đầy đủ mốc của nhóm đã bắt đầu là **8/9 ≈ 88,89%**.

A2 và B2 sai cấp lần đầu rồi được sửa, nên tỷ lệ sai cấp ban đầu **2/12 ≈ 16,67%**. Cấp hiện tại đúng không làm tỷ lệ này thành 0%. Có **hai lỗi đầu vào** X1/X2 báo riêng; không thêm chúng vào mẫu số để thành 2/14.

### 6.2. Phân đoạn theo đơn vị

| Chỉ số/thành phần | DV-A | DV-B | Chung |
|---|---:|---:|---:|
| Đủ điều kiện đã phân công | 8 | 4 | 12 |
| Đã bắt đầu, đủ mốc | 6 | 2 | 8 |
| Tổng chờ nhóm tính được | 150 phút | 150 phút | 300 phút |
| Chờ trung bình nhóm tính được | 25 phút | 75 phút | 37,5 phút |
| Đã bắt đầu, thiếu mốc | 1 | 0 | 1 |
| Chưa bắt đầu | 1 | 2 | 3 |
| Tỷ lệ chưa bắt đầu | 12,5% | 50% | 25% |
| Sai cấp ban đầu | 1 | 1 | 2 |
| Tỷ lệ sai cấp ban đầu | 12,5% | 25% | 16,67% |
| Độ đầy đủ mốc của nhóm đã bắt đầu | 6/7 ≈ 85,71% | 2/2 = 100% | 8/9 ≈ 88,89% |

Chờ trung bình gộp không phải (25 + 75)/2 = 50 phút. Trọng số đúng là số phiếu tính được: (25 × 6 + 75 × 2)/8 = **37,5 phút**. Tỷ lệ sai cấp chung cũng phải dùng 2/12, không lấy trung bình hai tỷ lệ 12,5% và 25% thành 18,75%.

DV-B có chờ trung bình cao hơn trong hai phiếu đo được và tỷ lệ pending lớn hơn ở mốc này. Chưa đủ dữ liệu về loại phiếu, tải, nguồn lực hoặc điều kiện để kết luận nguyên nhân hoặc xếp hạng năng lực của DV-B. Cần hiển thị số lượng và giới hạn ngay cạnh số đo, không chỉ một cột xếp hạng.

### 6.3. Trung vị và phân vị bổ sung

Nếu dashboard cần mô tả phân bố tám thời lượng hoàn chỉnh, trung vị theo quy ước lấy trung bình hai phần tử giữa là **(25 + 30)/2 = 27,5 phút**. Theo cách p95 lấy phần tử ở vị trí làm tròn lên của 0,95 × N, vị trí là 8 nên **p95 = 90 phút**.

Đây là chỉ số của **tám phiếu đủ mốc**, không phải phân bố chờ hoàn chỉnh của 12 phiếu. Ba pending chưa có mốc bắt đầu và A7 thiếu mốc không được tự gán thời lượng để tính p95. Các phương pháp phân vị có thể khác; nếu dùng cần ghi phương pháp trong từ điển chỉ số.

Bộ mẫu chỉ có một ngày và tám thời lượng hoàn chỉnh. Không vẽ một đường xu hướng nhiều ngày, dự báo tương lai hoặc kết luận ổn định từ dữ liệu chưa có. Một phân vị trên mẫu nhỏ có thể rất nhạy với từng giá trị.

## 7. Thiết kế bố cục theo thứ tự câu hỏi

Có thể dùng một bố cục chung với các góc nhìn thay đổi nội dung chính. Phác thảo dưới đây mô tả **cấu trúc thông tin**, không phải một giao diện đã được triển khai hoặc lựa chọn bố cục bắt buộc:

    [Góc nhìn] [Phạm vi đơn vị/quyền] [Nhóm dữ liệu] [Mốc chốt]
    [Phiên bản dữ liệu] [Lần cập nhật] [Chất lượng và giới hạn]

    [Tình trạng chính + số lượng/mẫu số]
    [Ngoại lệ hoặc điều cần chú ý + đường đi tiếp]

    [So sánh/diễn giải phù hợp câu hỏi]
    [Danh sách hoặc chi tiết có thể truy về nguồn]

    [Định nghĩa] [Điểm chưa đủ bằng chứng] [Đầu mối/việc theo dõi]

Đưa mốc, phạm vi và chất lượng ở nơi người xem nhận biết sớm. Đừng để một bộ lọc bị ẩn làm người xem tưởng số của DV-A là toàn tổ chức, hoặc để dòng “dữ liệu chưa đủ” chỉ xuất hiện sau khi họ đã quyết định từ một thẻ số lớn.

### 7.1. Góc nhìn điều phối

Câu hỏi chính: **phiếu nào chưa được bắt đầu và cần đầu mối xem xét?**

- Đầu trang: ba phiếu chưa bắt đầu trong 12 phiếu đủ điều kiện, mốc 10:00 và phạm vi đang xem.
- Nội dung chính: danh sách B3, B4, A8 có tuổi chờ 110, 105, 100 phút, sắp theo tuổi giảm dần; hiển thị mã, đơn vị, cấp kỳ vọng/cấp hiện tại theo nghĩa cần dùng và mốc đầu.
- Thông tin tiếp: người nhận/trách nhiệm hiện tại theo chính sách nếu dữ liệu đã có; trong bộ mẫu chỉ đánh dấu chưa cung cấp, không tự điền tên.
- Đường đi: mở đúng hồ sơ hoặc tạo/gắn việc theo dõi qua cơ chế được phép, giữ ngữ cảnh bộ lọc và mã phiếu.

Không chỉ hiển thị “chờ trung bình 37,5 phút” làm số chính cho điều phối, vì ba pending chưa góp vào số đó. Cũng không tự gắn B3/B4/A8 là “vi phạm cam kết” khi chưa có ngưỡng hoặc lịch áp dụng. Có thể sắp theo tuổi để ưu tiên xem, nhưng quyết định nghiệp vụ vẫn cần bối cảnh.

### 7.2. Góc nhìn kiểm soát

Câu hỏi chính: **quy tắc nào đang có sai lệch, ở đối tượng nào và có đủ dữ kiện để xử lý không?**

- Hiển thị 2/12 sai cấp ban đầu, liên kết A2/B2 và lịch sử sửa.
- Hiển thị hai lỗi đầu vào riêng: X1 kiểm tra tiền, X2 thiếu chứng từ trước chọn cấp.
- Phân biệt cấp kỳ vọng, cấp thực ban đầu và cấp hiện tại, kèm nguồn quy tắc.
- Hiển thị A7 thiếu mốc trong một mục chất lượng dữ liệu, không nhập vào danh sách pending.
- Có cột phát hiện/việc theo dõi nếu nguồn này được xác nhận; chưa có dữ kiện thì không gắn “đang xử lý” hoặc “đã đóng”.

Tỷ lệ 16,67% cần cạnh **2/12**, tên nhóm và mốc; con số phần trăm riêng có thể làm người xem không thấy quy mô. Lỗi đầu vào không được cộng vào mẫu số đó và cũng không bị biến mất vì không đủ điều kiện cho chỉ số chính.

### 7.3. Góc nhìn đánh giá kết quả

Câu hỏi chính: **kết quả quy trình có phù hợp mục tiêu mà vẫn bảo vệ điều bắt buộc không?**

- Báo chờ trung bình 37,5 phút với số đo được 8/9 đã bắt đầu; pending 3/12, tuổi lớn nhất 110 phút và A7 thiếu mốc.
- So sánh đơn vị với mẫu số, cơ cấu và nhóm chưa đo được; không dùng xếp hạng đơn giản để quy nguyên nhân.
- Khi có nhiều lượt phù hợp, thể hiện xu hướng theo cùng định nghĩa, nhóm/mốc và phiên bản; đánh dấu thay đổi định nghĩa hoặc hiệu chỉnh.
- Chỉ thể hiện đường mục tiêu/cảnh báo khi có ngưỡng được xác nhận cùng thời hạn, phạm vi và dấu so sánh.

DASH-01 chưa có chuỗi thời gian, đường cơ sở, ngưỡng chờ hoặc quyết định mở rộng. Góc nhìn mẫu nên ghi chưa có cơ sở so sánh thay vì dựng dữ liệu cho đầy màn hình hoặc báo xanh như đã đạt mục tiêu.

## 8. Chọn cách trình bày theo nhiệm vụ

| Câu hỏi | Cách trình bày phù hợp để đánh giá | Cần kèm theo |
|---|---|---|
| Có bao nhiêu ngoại lệ cần chú ý? | Thẻ số ngắn có tên rõ và đường tới danh sách | Số lượng, mẫu số nếu là tỷ lệ, phạm vi, mốc và giới hạn |
| Phiếu nào cần xem? | Bảng danh sách có sắp xếp/tìm kiếm | Khóa, tuổi chờ, trách nhiệm, trạng thái và quyền |
| Hai nhóm khác nhau ra sao? | Bảng so sánh hoặc biểu đồ thanh có trục/đơn vị rõ | Số đo được, tổng nhóm, thiếu dữ liệu và cùng định nghĩa |
| Kết quả thay đổi qua thời gian thế nào? | Đường theo thời gian với các mốc đo có nghĩa | Cửa sổ, chốt, mẫu số, nguồn/phiên bản và ghi chú thay đổi |
| Chờ tập trung hoặc có đuôi dài không? | Điểm dữ liệu, phân bố hoặc các phân vị phù hợp lượng dữ liệu | Nhóm đủ mốc và pending tách nghĩa, phương pháp phân vị |
| Những trạng thái nào tạo thành một tổng? | Bảng hoặc thanh chồng cho các nhóm không chồng lặp | Cùng mẫu số và nhãn phân loại, không thêm lỗi đầu vào vào nhóm đủ điều kiện |

Không cần mọi dạng đồ thị. Với ba pending, một bảng thường cho hành động rõ hơn một biểu đồ tròn. Với hai tỷ lệ sai cấp, bảng có 1/8 và 1/4 có thể dễ hiểu hơn một thẻ phần trăm được tô màu.

### 8.1. Quy mô và trục cần giữ nghĩa

Khi dùng thanh so sánh số lượng hoặc thời lượng, lựa chọn trục phải không phóng đại khác biệt một cách gây hiểu sai; hiển thị đơn vị và quy ước rõ. Nếu có nhiều thang hoặc tỷ lệ, tránh đặt chúng lên một trục mà người xem không nhận biết.

Chờ 25/75 phút là đại lượng khác tỷ lệ 12,5/50%. Không cộng vào một điểm “sức khỏe” không có định nghĩa rồi tô màu chung. Nếu dùng chỉ số tổng hợp vì một mục đích có căn cứ, vẫn giữ thành phần, trọng số, điều kiện chặn và giới hạn; bài không có cơ sở để tạo điểm tổng hợp đó.

### 8.2. Màu không thay nhãn hoặc tiêu chí

Màu có thể giúp nhận biết nhóm cần chú ý, nhưng cần nhãn, ký hiệu hoặc văn bản để người không nhận biết màu vẫn hiểu. Không chỉ dùng đỏ/xanh để phân biệt sai cấp, pending và thiếu mốc; chúng là các loại tình trạng khác nhau.

Chưa có ngưỡng chờ không có nghĩa mọi phiếu đều màu xanh. Có thể dùng nhãn mô tả như “chưa có mục tiêu được xác nhận” và sắp theo tuổi. Một lỗi quy tắc có căn cứ có thể được đánh dấu sai lệch mà không cần sáng tạo ngưỡng tỷ lệ cho phép.

### 8.3. Số lượng chữ số cần tương xứng bằng chứng

16,67% giúp đọc tỷ lệ 2/12; hiển thị 16,6666667% không làm dữ liệu đáng tin hơn. Có thể làm tròn khi hiển thị, nhưng giữ giá trị gốc và quy tắc khi so ngưỡng. Thời gian đo bằng phút hoặc mốc có độ chính xác giới hạn không tự cho phép kết luận đến mili giây.

Một phép đo có mẫu số nhỏ cần số lượng cạnh tỷ lệ. DV-B có 1/4 sai cấp khác về lượng bằng chứng so với một nhóm hàng nghìn phiếu, dù cùng 25%. Dashboard không nên khiến người xem bỏ qua quy mô và độ đầy đủ.

## 9. Bộ lọc phải có nghĩa, tác động nhất quán và đường quay lại

Một dashboard dễ sai nghĩa khi thẻ số dùng mẫu số toàn tập nhưng bảng chỉ hiện một đơn vị mà không báo rõ. BA cần đặc tả phạm vi áp dụng của từng bộ lọc và thành phần nào cố ý không bị ảnh hưởng.

| Bộ lọc đề xuất | Nghĩa cần chốt | Hành vi cần kiểm chứng |
|---|---|---|
| Đơn vị | Đơn vị phiếu tại lúc tiếp nhận trong DASH-01 | Chọn DV-A thì các thẻ chỉ số theo nhóm chuyển sang mẫu số tám; trạng thái lọc hiện rõ |
| Cấp | Cấp kỳ vọng, cấp thực ban đầu hay hiện tại? | Nhãn chỉ đúng loại, không đưa A2 vào nhóm kỳ vọng trưởng bộ phận vì nó từng bị chọn sai |
| Cửa sổ phân công | Thời điểm phân công lần đầu, khoảng [đầu, cuối) | Đúng 09:00 không nằm trong [08:00, 09:00); không tự dùng giờ sửa |
| Mốc chốt | Trạng thái/tác động được quan sát đến thời điểm nào? | Tuổi pending và nhóm trạng thái cùng mốc, không trộn dữ liệu hiện tại với số lịch sử |
| Trạng thái | Đã bắt đầu đủ mốc, thiếu mốc, pending hoặc lỗi đầu vào | Các nhóm không bị gán cùng nghĩa; lọc không làm đổi định nghĩa mẫu số âm thầm |
| Mã phiếu | Tra đúng đối tượng được phép xem | Không bỏ kiểm tra quyền vì người dùng biết mã; giữ đường trở về ngữ cảnh |

### 9.1. Lọc ngoại lệ khác với đổi mẫu số

Khi người xem bấm thẻ sai cấp 2/12 để mở hai dòng A2/B2, đó là **xem chi tiết tử số**, không tự biến tỷ lệ thành 2/2 = 100%. Nếu muốn một thẻ chỉ báo “hai phiếu đang hiển thị”, đặt tên riêng; giữ định nghĩa chỉ số gốc hoặc nêu rõ phạm vi thay đổi.

Tương tự, mở ba pending không biến tỷ lệ pending thành 3/3. Dashboard nên giữ dấu vết “chi tiết ba phiếu trong nhóm 12” và bộ lọc/cửa sổ gốc. Người dùng cần biết mình đang xem danh sách ngoại lệ hay một nhóm dữ liệu mới để tính lại chỉ số.

Chọn DV-A thật sự thay tập phân tích thì tỷ lệ sai cấp là 1/8 = 12,5%, pending 1/8 và chờ trung bình 150/6 = 25 phút. Dữ liệu thiếu mốc A7 vẫn hiển thị trong phạm vi DV-A. Chọn DV-B thì sai cấp 1/4 = 25%, pending 2/4, chờ trung bình 150/2 = 75 phút. Không giữ 2/12 dưới nhãn “DV-A” mà không giải thích.

### 9.2. Đường truy về dữ liệu và trách nhiệm

Từ một chỉ số, người xem cần tìm được các mã đóng góp vào tử số/mẫu số trong phạm vi quyền. Từ mã phiếu, cần xem dữ kiện và lịch sử liên quan: cấp kỳ vọng/cấp đầu/cấp hiện tại, mốc đầu, sửa, bắt đầu và nguồn chất lượng dữ liệu.

Nếu hệ thống khác giữ hồ sơ, liên kết cần đi đúng mã, đúng phạm vi và không tiết lộ dữ liệu ngoài quyền. Khi không có quyền chi tiết, kết quả phải phản ánh giới hạn được thiết kế theo chính sách, không tự giả vờ danh sách trống nghĩa không có phiếu.

Đường hành động như giao việc điều tra, mở yêu cầu hỗ trợ hoặc phân công lại chỉ có khi quy trình và quyền cho phép. Bài không tự tạo chức năng phân công lại hoặc người nhận. Có thể đặc tả nhu cầu và điểm mở, rồi nhóm lựa chọn thiết kế phù hợp.

### 9.3. Nhớ lựa chọn và chia sẻ ngữ cảnh

Nếu lưu/chia sẻ một góc nhìn, cần biết đó là đường tới dữ liệu hiện tại với bộ lọc hay một ảnh chụp tại mốc cũ. Người nhận mở lại sau có thể thấy số khác nếu nguồn đã đổi. Ghi rõ phiên bản, mốc dữ liệu và loại liên kết khi dùng làm bằng chứng cho quyết định.

Một bản xuất cần mang tên chỉ số, bộ lọc, mốc chốt, phiên bản nguồn/định nghĩa và trạng thái dữ liệu cần thiết. Xuất mỗi hình biểu đồ mà mất mẫu số/giới hạn có thể khiến người nhận hiểu sai. Quyền xuất và phạm vi chi tiết cần theo chính sách được xác nhận, không mặc định mọi người được tải toàn bộ dữ liệu.

## 10. Hiển thị thời điểm và chất lượng để người xem biết có thể tin đến đâu

### 10.1. Bốn mốc khác nhau

| Mốc | Ý nghĩa | Ví dụ trong mô hình |
|---|---|---|
| Cửa sổ chọn nhóm | Phiếu nào thuộc tập đang đánh giá? | Phân công đầu [08:00, 09:00) |
| Thời điểm chốt nghiệp vụ | Trạng thái/tuổi chờ được xem đến lúc nào? | 10:00 ngày 12/10/2027, UTC+7 |
| Thời điểm dữ liệu về/cập nhật | Dữ liệu nguồn được lấy hoặc dashboard tính lại lúc nào? | Một mốc riêng do hệ thống cung cấp, chưa có giá trị thật trong bộ đề |
| Thời điểm người dùng xem/xuất | Khi nào người đọc nhìn hoặc lưu bản này? | Không tự thay các mốc phía trên |

Nhãn “cập nhật gần đây” quá mơ hồ khi người xem cần điều phối công việc hiện tại. Cần nêu đúng mốc/độ trễ có căn cứ. Một lần làm mới trang không chứng minh nguồn phía sau vừa cung cấp dữ liệu mới.

DASH-01 là ảnh chụp 10:00. Nếu vẫn dùng nó lúc 10:20, không nên hiển thị như tuổi chờ thời gian thực. Khi có ảnh chụp mới, cập nhật theo trạng thái mới và giữ mốc, không tự giả định mọi pending vẫn chưa bắt đầu nếu chưa có nguồn.

### 10.2. Dữ liệu chưa đủ cần xuất hiện cùng chỉ số bị ảnh hưởng

A7 làm chờ trung bình chỉ bao phủ tám trong chín phiếu đã bắt đầu. Thẻ 37,5 phút nên kèm “8/9 đã bắt đầu đủ mốc; một thiếu mốc” và đường tới A7. Ba pending là nhóm riêng, không tính vào thiếu mốc của một sự kiện chưa xảy ra.

Không dùng một màu chất lượng chung duy nhất nếu từng nguồn có độ đầy đủ khác nhau. Có thể đủ cấp đầu để tính tỷ lệ sai cấp nhưng thiếu mốc cho chờ. Một lời cảnh báo trên toàn trang không thay việc chỉ rõ chỉ số nào bị ảnh hưởng và tác động đến kết luận.

Nếu toàn bộ nguồn bị gián đoạn, hiển thị trạng thái chưa có dữ liệu hoặc dữ liệu tại mốc cũ theo quy tắc đã chốt, không đưa 0 vào mọi thẻ. “Không có phiếu”, “không có quyền xem”, “chưa có dữ liệu”, “bộ lọc không có phần tử” và “nguồn đang lỗi” là các tình huống khác nhau cần phản hồi phù hợp.

### 10.3. Nhánh hiệu chỉnh mốc của A7

Đây là **dữ kiện bổ sung cho một lượt hiệu chỉnh riêng**, không tự sửa kết quả gốc:

> Lúc 10:12, nguồn có thẩm quyền xác nhận A7 thực sự bắt đầu lúc 08:55, đúng phiếu, có bằng chứng đủ tin cậy. Không có dữ kiện khác thay đổi trong nhánh.

A7 chờ 08:55 − 08:25 = **30 phút**. Bản hiệu chỉnh cho mốc nghiệp vụ 10:00 có:

- DV-A: bảy phiếu đủ mốc, tổng 150 + 30 = **180 phút**, trung bình **180/7 ≈ 25,71 phút**.
- Chung: chín phiếu đủ mốc, tổng **330 phút**, trung bình **330/9 ≈ 36,67 phút**.
- Độ đầy đủ mốc **9/9 = 100%**; pending, sai cấp ban đầu và lỗi đầu vào không đổi.

Giữ bản gốc, nguồn mới, lý do, thời điểm biết và phiên bản kết quả. Không gọi số trung bình giảm từ 37,5 xuống 36,67 là công việc đã xử lý nhanh hơn trong 12 phút sau chốt; nó là thay đổi bằng chứng cho cùng mốc. Nếu A7 thực sự bắt đầu lúc 10:12, đó là sự kiện mới sau chốt với trạng thái khác; không hiệu chỉnh nó thành đã bắt đầu trước 10:00.

Bản hiệu chỉnh cần diễn giải phù hợp người dùng, không làm họ phải tự tìm tại sao số cũ đổi. Nếu nguồn chỉ suy đoán 08:55 từ thời điểm hoàn tất hoặc giá trị trung bình, chưa đủ để ghi thành mốc thật.

## 11. Quyền xem, cảnh báo và hành động là yêu cầu sản phẩm

### 11.1. Tách quyền tổng hợp và quyền chi tiết

Người xem có thể được phép xem một số tổng hợp nhưng không có quyền tra từng hồ sơ; người điều phối một đơn vị không tự có quyền thao tác phiếu của đơn vị khác. Cơ chế và chính sách cụ thể cần được chủ dữ liệu/quy trình/quyền xác nhận.

Trong DASH-01 chưa có ma trận quyền chi tiết. Vì vậy bài chỉ thiết kế khung phạm vi và các điểm cần xác nhận, không nói mọi vai trò được xem đủ cả hai đơn vị. Khi nghiệm thu, phải có ca quyền phù hợp trên nguồn thực thi, không chỉ ẩn một nút hoặc bộ lọc.

Nếu một tổng hợp quá nhỏ có thể làm lộ thông tin chi tiết ngoài mục đích, cần xem xét cách trình bày và truy cập theo chính sách. Không tự đặt ngưỡng ẩn nhóm hoặc một nghĩa vụ pháp lý chưa được cung cấp; xác định đúng người ra quyết định và hậu quả với việc điều phối/kiểm soát.

### 11.2. Cảnh báo cần người nhận và một bước tiếp theo

Một cảnh báo có ích cần: điều kiện, phạm vi, mốc/cửa sổ, nguồn dữ liệu, mức chắc chắn, người nhận, hành động và cách theo dõi kết quả. Không tạo cảnh báo đỏ cho mọi số lớn nếu chưa biết ngưỡng và trách nhiệm.

Với sai cấp A2/B2, có căn cứ quy tắc để mở việc điều tra, dù chưa có ngưỡng chờ. Với ba pending, có thể cung cấp danh sách sắp tuổi để người có quyền xem xét, nhưng chưa tự gọi chúng quá hạn khi không có cam kết thời gian đã xác nhận.

Nếu có một ngưỡng được chốt sau này, ghi phiên bản và hiệu lực; ca đúng ngưỡng phải dùng dấu so sánh đúng. Không đổi ngưỡng sau quan sát để báo các phiếu trong quá khứ đã đạt kế hoạch cũ.

### 11.3. Dashboard không tự quy trách nhiệm cá nhân

Chờ dài có thể liên quan phân công, tải, phụ thuộc, lịch hoặc người xử lý. Trước khi dùng số để đánh giá con người, cần xác nhận mục đích, phạm vi trách nhiệm, định nghĩa và dữ liệu đủ. Một bảng xếp hạng đơn vị không làm mối quan hệ nhân quả tự xuất hiện.

Có thể thiết kế đường xem các dữ kiện cần điều tra mà không gán nhãn “làm việc kém”. Báo điều đã thấy và câu hỏi cần làm rõ, giữ việc quyết định trong đúng quyền. Phản hồi người dùng về số liệu không phản ánh công việc là nguồn để kiểm tra, không nên tự coi là né tránh đánh giá.

## 12. Viết yêu cầu dashboard có thể bàn giao

Một yêu cầu tốt nối nội dung, hành vi và cơ sở dữ liệu. Ví dụ:

> Khi người dùng được phép xem góc nhìn điều phối cho nhóm phân công đầu [08:00, 09:00) ở mốc 10:00, dashboard hiển thị ba phiếu chưa bắt đầu A8/B3/B4, tuổi tương ứng 100/110/105 phút và đường tới hồ sơ theo quyền. Thẻ pending ghi 3/12 = 25%. A7 đã bắt đầu nhưng thiếu mốc được thể hiện riêng, không nằm trong danh sách pending hoặc mang chờ không phút. Phạm vi bộ lọc và mốc luôn nhìn thấy.

Đây là yêu cầu hành vi trên bộ dữ liệu mẫu, chưa phải quyết định chọn công cụ hoặc bố cục màn hình. Có thể liên kết với từ điển chỉ số, bản phác thảo và ma trận quyền có phiên bản thay vì lặp mọi chi tiết trong câu.

| Thành phần cần bàn giao | Nội dung |
|---|---|
| Mục tiêu/góc nhìn | Người xem, câu hỏi, quyết định và hành động trong quyền |
| Nội dung/chỉ số | Định nghĩa, mẫu số, đơn vị, nhóm, nguồn và dữ liệu chất lượng |
| Hiển thị | Cách trình bày, nhãn, quy ước màu/trục, số lượng chữ số và giải thích cần có |
| Tương tác | Bộ lọc, phạm vi áp dụng, sắp xếp, tìm kiếm, truy vết, xuất/chia sẻ và quay lại |
| Trạng thái ngoại lệ | Nhóm rỗng, thiếu nguồn/quyền, dữ liệu cũ, lỗi, chưa đủ bằng chứng và hiệu chỉnh |
| Quyền và trách nhiệm | Người được xem/thao tác, nguồn chính sách, người nhận điều tra và người xác nhận |
| Lịch/phiên bản | Cửa sổ, chốt, cập nhật, công bố và lịch sử thay đổi |
| Kiểm chứng | Dữ liệu tự tính, tiêu chí, tác vụ người dùng, nguồn đầu/đích và giới hạn |

Một nguyên mẫu có thể giúp làm rõ tác vụ, tên và cách lọc. Nó chưa chứng minh dữ liệu, quyền hoặc công thức thực thi đúng. Người dùng thấy dashboard dễ đọc cũng chưa chứng minh mọi mốc nguồn đều có nghĩa đúng.

## 13. Kiểm chứng cả số liệu và tác vụ ra quyết định

Một dashboard có thể tải được và biểu đồ hiển thị đúng bố cục nhưng vẫn chưa đáp ứng yêu cầu. Kế hoạch kiểm chứng cần hai lớp: phép tính/nguồn và tác vụ của người quyết định.

| Mã dự kiến | Tình huống | Kỳ vọng trên DASH-01 |
|---|---|---|
| DB-T1 | Mở toàn bộ nhóm đủ điều kiện | Chờ 37,5 phút của tám phiếu đủ mốc, pending 3/12, sai cấp 2/12, thiếu mốc một trong chín đã bắt đầu |
| DB-T2 | Chọn DV-A | Mẫu số tám; chờ 25 phút của sáu đủ mốc; pending 1/8; sai cấp 1/8; A7 vẫn báo thiếu mốc |
| DB-T3 | Chọn DV-B | Mẫu số bốn; chờ 75 phút của hai đủ mốc; pending 2/4; sai cấp 1/4 |
| DB-T4 | Mở chi tiết sai cấp | A2/B2, cấp đầu/hiện tại/kỳ vọng đúng; tỷ lệ gốc không tự thành 2/2 |
| DB-T5 | Mở pending | B3/B4/A8 và tuổi 110/105/100 tại 10:00; không có A7 |
| DB-T6 | Kiểm tra lỗi đầu vào | X1/X2 hiện riêng, không tăng mẫu số nhóm đủ điều kiện từ 12 lên 14 |
| DB-T7 | Nhóm không có phần tử | Thể hiện không có đối tượng theo bộ lọc và các chỉ số chưa xác định; không giả 0% là đã đạt |
| DB-T8 | Nguồn lỗi hoặc chưa có dữ liệu mới | Phản hồi đúng tình trạng nguồn/mốc, không thay toàn bộ thẻ bằng không |
| DB-T9 | Quyền chi tiết/tổng hợp | Theo chính sách đã xác nhận; không lộ hồ sơ chỉ vì biết mã hoặc đổi tham số lọc |
| DB-T10 | Hiệu chỉnh A7 | Giữ bản gốc và nguồn hiệu chỉnh; bản mới chờ chung 36,67 phút, đủ mốc 9/9, các nhóm khác không đổi |
| DB-T11 | Xuất/chia sẻ | Bản có phạm vi, mốc, đơn vị, định nghĩa/phiên bản và giới hạn cần thiết, đúng quyền |
| DB-T12 | Người dùng giải thích và tìm việc | Phân biệt chờ hoàn chỉnh/pending/thiếu, tìm đúng phiếu cần xem và nêu bước tiếp trong quyền |

DB-T9 chưa thể thực hiện đủ nếu chưa có ma trận quyền. DB-T10 là kiểm tra một nhánh dữ kiện bổ sung, không cộng với dữ liệu gốc thành lượt có thêm phiếu. Các dòng đều là kế hoạch dự kiến, chưa phải kết quả chạy trên một sản phẩm thật.

### 13.1. Kiểm tra ngữ nghĩa trước hình thức

Từ dashboard, chọn một số phiếu và truy về nguồn: tiền/chứng từ tại lần đầu, cấp kỳ vọng, cấp đầu, sửa và mốc bắt đầu. So dữ liệu toàn tập theo khóa để tìm thiếu/dư/trùng, không chỉ các phiếu tình cờ được chọn.

Nếu danh mục nguồn bị thiếu, dashboard có thể tính đúng trên một tập không đầy đủ. Cần bằng chứng nguồn thuộc phạm vi, cách lấy đủ, phiên bản và mốc. Khi bảng lịch sử có nhiều dòng, kiểm tra truy vấn không nhân số phiếu/tác động qua phép nối.

Nhãn “chờ trung bình 37,5 phút” có thể cần bổ sung nhóm, mẫu số và tình trạng thiếu ngay cả khi phép tính đúng. Đây là lỗi thiết kế thông tin nếu khiến người xem hiểu sai kết quả cần quyết định, không chỉ là việc làm đẹp câu chữ.

### 13.2. Quan sát một tác vụ quyết định

Đề nghị người điều phối tìm phiếu pending tuổi cao nhất, xác định dữ kiện còn thiếu trước khi điều phối và đi đến hồ sơ đúng quyền. Đề nghị người kiểm soát giải thích vì sao A2 vẫn là sai cấp ban đầu dù hiện là giám đốc. Đề nghị người xem kết quả nói số 37,5 bao phủ nhóm nào và điều gì chưa đủ để kết luận toàn quy trình tốt hơn.

Ghi người tham gia, tác vụ, dữ liệu, điều kiện, trợ giúp và kết quả. Hoàn thành sau gợi ý không được tính như tự hoàn thành. Không tự chọn một tỷ lệ thành công hoặc thời gian làm tác vụ sau khi thấy kết quả rồi dùng làm ngưỡng nghiệm thu hồi tố.

Phản hồi “giao diện đẹp/dễ hiểu” là một đầu vào, chưa thay quan sát tác vụ. Nếu người dùng diễn giải sai vì bộ lọc hoặc nhãn, ghi tình huống/bằng chứng và kiểm chứng lại phần sửa. Chưa đủ mẫu hoặc nhóm thì nêu giới hạn, không suy đại diện mọi người dùng tương lai.

### 13.3. Kết luận và theo dõi sửa

Có bằng chứng mâu thuẫn tiêu chí thì ghi chưa đạt trong phạm vi. Thiếu nguồn để xác nhận thì ghi chưa đủ bằng chứng. Thiếu môi trường/quyền/dữ liệu nên chưa chạy được thì ghi bị chặn, có đầu vào và người xử lý. Không gộp những trạng thái này thành đạt vì biểu đồ đang có số.

Sau sửa, nhận đúng phiên bản, xem ảnh hưởng công thức/nguồn/bộ lọc/nhãn/quyền và chạy lại phần liên quan. Giữ kết quả cũ, nguồn và mốc. Người có quyền nghiệm thu quyết định theo phạm vi; BA hoặc người làm dashboard không tự có quyền chấp nhận mọi giới hạn hoặc cho phép mở rộng sử dụng.

## 14. Những cách dashboard dẫn người xem đến kết luận sai

| Cách làm | Người xem có thể hiểu sai | Cách sửa theo câu hỏi |
|---|---|---|
| Chỉ có thẻ trung bình lớn | Mọi phiếu đã chờ khoảng đó, không còn nhóm treo | Thêm số đo được, pending/tuổi và thiếu mốc; đường tới danh sách |
| Chỉ nhìn cấp hiện tại | Sai cấp ban đầu đã bằng không | Giữ chỉ số và lịch sử đầu, hiện tại dùng tên riêng |
| Một màu xanh cho toàn dashboard | Mọi mục tiêu đã đạt | Tách trạng thái từng nghĩa vụ/chất lượng; chỉ gắn mục tiêu có căn cứ |
| Trung bình tỷ lệ/nhóm không trọng số | Hai nhóm không cùng quy mô có ảnh hưởng ngang nhau mà không biết | Tính tổng tử/mẫu hoặc trọng số đúng, ghi định nghĩa nếu chủ ý đo cấp nhóm |
| Thay đổi bộ lọc nhưng thẻ vẫn toàn tập | Số toàn bộ bị coi là số nhóm đang xem | Ghi phạm vi áp dụng, phản hồi lọc và giải thích thành phần cố định |
| Bấm ngoại lệ làm tỷ lệ 100% | Sai phạm trông phổ biến hơn vì mẫu số bị đổi thành tử số | Phân biệt xem chi tiết với đổi nhóm phân tích |
| Trục/đơn vị không rõ | Một chênh lệch nhỏ bị phóng đại hoặc phút bị nhầm giờ | Đơn vị, trục, nhãn và quy ước nhất quán |
| Không có dữ liệu được hiển thị thành 0 | Người xem tưởng không có lỗi/chờ | Tách thiếu nguồn, không quyền, nhóm rỗng và kết quả thật bằng không |
| Mỗi lần tải trang đổi số lịch sử không ghi lý do | Người xem tưởng quy trình cải thiện/xấu đi | Mốc/phiên bản, hiệu chỉnh và nguồn được nêu |
| Có bảng xếp hạng nhưng thiếu cơ cấu/mẫu số | Người xem quy nguyên nhân cho đơn vị/cá nhân | Giữ nhóm, khối lượng, thiếu dữ liệu và câu hỏi điều tra |
| Tự thêm đường xu hướng/dự báo | Một ngày dữ liệu thành bằng chứng xu hướng | Chỉ dùng dữ liệu có nguồn hoặc ghi cần bổ sung |

Không cần mặc định người tạo dashboard cố ý gây hiểu sai. Có thể đó là dữ liệu sẵn có hoặc một thiết kế chưa được đi qua bằng tác vụ. BA dùng các tình huống cụ thể để chỉ ra nghĩa bị mất và cách kiểm chứng sửa.

### Giữ đúng đối tượng ở các ca độc lập

Với hoàn tiền, dữ kiện đơn 900.000 đồng có hai lần hoàn 300.000 và 200.000 đồng, yêu cầu thứ hai gửi trùng. Nếu giả định RF-01/RF-02 là hai ý định hợp lệ, bản gửi lại vẫn cùng RF-02, cả hai hoàn tất đúng một lần và không có điều chỉnh khác, tổng đúng là **500.000 đồng**, còn lại **400.000 đồng**. Ba dòng lần truyền không được làm thẻ “đã hoàn” thành 700.000 đồng. Cần phân biệt đếm lặp do báo cáo với tác động tài chính lặp thật bằng mã ý định và kết quả cuối.

Timeout chưa chứng minh chưa hoàn. Dashboard hoàn tiền cần trạng thái chưa biết, kết quả cuối và phần ghi nhận còn thiếu theo hợp đồng; không tự cho người dùng tạo mã mới để gửi lại. Nó là ca độc lập, không dùng mẫu số 12 phiếu hoặc ngưỡng cấp 20.000.000 đồng để đặt chính sách hoàn.

Với giao hàng, đối soát sự kiện API đến khác thứ tự, trùng hoặc chưa thấy cần cặp **mã vận đơn/mã sự kiện** trong namespace đã xác nhận và nguồn kỳ vọng độc lập. Tổng bản nhận bằng số kỳ vọng chưa chắc đủ sự kiện; phản hồi tiếp nhận không tự là đã áp dụng đúng. Một dashboard cần phân biệt tiếp nhận, kết quả tại đích, dữ liệu còn thiếu và thời điểm chốt.

Fit-Gap hai CRM và lựa chọn ba hồ sơ nhà cung cấp là các ca độc lập; hồ sơ chưa chứng minh đủ điều kiện phải được loại trước chấm điểm trong bài tương ứng. Điểm lựa chọn phương án hoặc hồ sơ không tự là chỉ số hiệu quả vận hành của giải pháp. Không ghép chúng thành một thẻ điểm tổng với chờ hoặc sai cấp của DASH-01.

## 15. Bài tập thực hành

Phần này chỉ nêu đề bài. Phần tự đối chiếu ở mục 16. Dùng đúng DASH-01 gốc; nhánh hiệu chỉnh A7 được nêu riêng. Các ca hoàn tiền/giao hàng độc lập, không cộng đối tượng hoặc mẫu số với phiếu.

### A. Từ người ra quyết định đến góc nhìn

Người đề nghị dashboard nói:

> Cần trang tổng quan cho mọi cấp quản lý, càng nhiều biểu đồ càng tốt. Một số trung bình, một tỷ lệ chất lượng chung và màu xanh/đỏ là đủ. Người xem tự tìm việc cần làm.

Hãy viết ba tình huống quyết định: điều phối pending, kiểm soát cấp/đầu vào và xem kết quả quy trình. Với mỗi tình huống ghi người/vai trò, câu hỏi, hành động trong quyền, phạm vi/thời điểm, chỉ số/danh sách và bằng chứng cần tra tiếp.

Nêu phần chưa đủ để chốt, như quyền, ngưỡng, người nhận ngoại lệ hoặc chuỗi thời gian. Không tự tạo dữ liệu xu hướng hoặc một thẩm quyền chỉ từ chức danh quản lý.

### B. Tính nội dung DASH-01

1. Tính chờ tám phiếu đủ mốc, tổng và trung bình chung; trung vị/p95 theo phương pháp bài.
2. Tính theo DV-A/DV-B: mẫu số đủ điều kiện, số đo được, WAIT, pending, sai cấp và đầy đủ mốc.
3. Vì sao trung bình 25/75 thành 50 phút không là WAIT chung? Vì sao trung bình 12,5%/25% không là sai cấp toàn tập?
4. Viết danh sách pending kèm tuổi đúng mốc, và cách hiển thị A7.
5. X1/X2 xuất hiện ở đâu, có tăng mẫu số 12 không?
6. Có đủ để xếp DV-B làm việc kém, xác nhận cả quy trình đạt hoặc báo đã cải thiện qua thời gian không?

### C. Phác thảo cấu trúc thông tin

Thiết kế trên giấy hoặc bằng bảng mô tả một góc nhìn điều phối:

- Phạm vi, cửa sổ, mốc chốt và trạng thái chất lượng.
- Thẻ chính có tên/đơn vị/mẫu số đúng.
- Danh sách để hành động, thứ tự sắp xếp, trường chưa có dữ kiện và đường truy vết.
- Vị trí/nhãn cho A7 thiếu mốc và lỗi đầu vào.
- Các thông tin cần người dùng hiểu trước khi quyết định.

Không cần tạo ứng dụng. Không tự điền tên người nhận, nút phân công lại hoặc cảnh báo quá hạn khi đề chưa có quyền/ngưỡng.

### D. Bộ lọc và tương tác

1. Khi chọn DV-A, các thẻ/chỉ số cần đổi thành gì? Mốc chốt có tự đổi không?
2. Khi bấm chi tiết hai sai cấp, có đổi tỷ lệ thành 2/2 không? Cách ghi ngữ cảnh nào tránh nhầm?
3. A2 thuộc cấp kỳ vọng nào, cấp thực đầu nào, cấp hiện tại nào? Nếu bộ lọc chỉ ghi “cấp duyệt”, cần làm rõ gì?
4. Nhóm rỗng, thiếu nguồn và không có quyền xem chi tiết cần phản hồi giống nhau không?
5. Bản xuất/chia sẻ cần thông tin nào để người khác hiểu đúng khi mở sau một giờ hoặc một ngày?

### E. Dữ liệu đến muộn và quyền kết luận

Dùng nhánh A7: nguồn xác nhận lúc 10:12 rằng A7 bắt đầu 08:55, các dữ kiện khác không đổi.

1. Tính chờ A7, WAIT DV-A/chung và đầy đủ mốc hiệu chỉnh cho mốc 10:00.
2. Pending, sai cấp và lỗi đầu vào có đổi không?
3. Ghi cách thể hiện phiên bản/lý do/nguồn, giữ kết quả gốc và thông tin tới người xem.
4. Có được nói quy trình đã nhanh hơn vì trung bình giảm sau lần cập nhật không?
5. Nếu A7 thực sự bắt đầu 10:12 thay vì 08:55, có thể áp cùng hiệu chỉnh không? Nêu điều phải đổi trong kịch bản/ảnh chụp.

### F. Kiểm chứng tác vụ và báo kết quả

Chuẩn bị ba tác vụ cho người dùng đại diện: tìm pending cần xem trước, giải thích A2 và diễn giải số 37,5 phút. Mỗi tác vụ cần tiêu chí, dữ liệu, điều kiện trợ giúp và nguồn quan sát.

Nhánh kết quả giả lập: trong sáu người tham gia một phiên, ba tự hoàn thành đúng các tác vụ được giao, hai hoàn thành sau trợ giúp và một chưa hoàn thành. Chưa có ngưỡng nghiệm thu định lượng đã được xác nhận.

Có thể ghi năm trong sáu tự làm được, dashboard đã đạt cho toàn bộ người dùng không? Viết kết luận đúng phạm vi, điều cần điều tra và đầu ra kiểm chứng lại. Không tự gán nguyên nhân là thiếu kỹ năng hoặc thiết kế sai khi chưa đủ dữ kiện.

### G. Hai ca độc lập

Hoàn tiền: dùng giả định ở mục 14. Tính tổng đúng và số sai nếu cộng ba lần truyền, nêu nguồn/khóa cần để biết tác động thật. Không tự quy đối tác đã hoàn hai lần từ một bảng bị nhân dòng.

Giao hàng: nguồn kỳ vọng có S1/S2/S3 của một vận đơn. Tại 08:35 có S1 và hai bản S3 cùng nội dung, S2 tới 08:40. Giả định mã sự kiện ổn định/duy nhất trong vận đơn và danh mục nguồn đầy đủ, các mốc cùng ngày/múi giờ. Ghi bản nhận/sự kiện duy nhất/thiếu và bao phủ nhận ở 08:35, cách cập nhật lượt sau, phần không được suy về áp dụng đúng khi chưa có bằng chứng đích.

## 16. Gợi ý tự đối chiếu

### A. Câu hỏi quyết định dẫn đến nội dung khác nhau

Điều phối cần biết phiếu nào chưa bắt đầu, tuổi và trách nhiệm hiện tại, rồi tra hồ sơ/giao theo dõi trong quyền. Nội dung chính là pending và danh sách theo mã, không chỉ trung bình nhóm đã bắt đầu. Kiểm soát cần lần sai ban đầu, lỗi đầu vào, lịch sử và nguồn quy tắc, rồi giao điều tra/kiểm chứng. Người xem kết quả cần chỉ số, nhóm còn chờ/thiếu dữ liệu, phân đoạn và chuỗi thời gian phù hợp trước khi xem xét điều chỉnh hoặc mở rộng.

Chưa có quyền chi tiết, tên người nhận, ngưỡng chờ hoặc dữ liệu nhiều ngày trong DASH-01. Ghi chúng là đầu vào cần làm rõ. Không tạo một thẻ điểm chất lượng, dự báo hay màu xanh toàn trang để thay những phần chưa có căn cứ.

Các góc nhìn có thể dùng chung định nghĩa và nguồn nhưng cần mức chi tiết/tương tác khác nhau. Một dashboard cho mọi người không được làm quyền và phạm vi trở nên mơ hồ.

### B. Các số phải giữ đúng nhóm

Tám chờ hoàn chỉnh là **10, 15, 20, 25, 30, 50, 60, 90 phút**, tổng **300**, WAIT **37,5 phút**. Trung vị **27,5**, p95 theo vị trí làm tròn lên thứ tám là **90 phút**, đều của tám phiếu đủ mốc.

| Thành phần | DV-A | DV-B | Chung |
|---|---:|---:|---:|
| Đủ điều kiện đã phân công | 8 | 4 | 12 |
| Đủ mốc để tính WAIT | 6 | 2 | 8 |
| WAIT | 25 phút | 75 phút | 37,5 phút |
| Pending | 1/8 = 12,5% | 2/4 = 50% | 3/12 = 25% |
| Sai cấp ban đầu | 1/8 = 12,5% | 1/4 = 25% | 2/12 ≈ 16,67% |
| Đầy đủ mốc nhóm đã bắt đầu | 6/7 ≈ 85,71% | 2/2 = 100% | 8/9 ≈ 88,89% |

50 phút là trung bình hai nhóm đơn vị có trọng số ngang nhau, khác trung bình tám phiếu tính được. WAIT chung dùng trọng số sáu/hai. Tỷ lệ sai cấp chung dùng tổng hai lỗi trên tổng 12, không trung bình 12,5% và 25% thành 18,75%.

Pending theo tuổi giảm dần: **B3 110 phút, B4 105 phút, A8 100 phút**, cùng tại 10:00. A7 nằm nhóm đã bắt đầu thiếu mốc riêng. X1/X2 báo hai lỗi đầu vào, không tăng mẫu số chỉ số nhóm đủ điều kiện. Những người có quyền cần đường tới các đối tượng này, không chỉ một chú thích cuối trang.

DV-B có kết quả cao hơn trong nhóm quan sát nhưng chưa có cơ sở quy nguyên nhân/năng lực. Không có mục tiêu chờ hoặc dữ liệu nhiều lượt nên chưa báo đạt/cải thiện. Một phiếu sai ở mỗi đơn vị và hai lỗi đầu vào cần điều tra theo quy tắc, không bị bù bởi chờ trung bình thuận lợi ở nhóm khác.

### C. Bố cục ưu tiên công việc cần xử lý

Đầu trang nên nêu nhóm phân công đầu [08:00, 09:00), mốc 10:00, UTC+7, đơn vị/quyền đang xem và phiên bản dữ liệu. Các thẻ chính gồm pending 3/12, tuổi lớn nhất 110 phút, sai cấp 2/12 và phần chất lượng phù hợp; nếu hiển thị WAIT thì kèm tám đủ mốc/một thiếu trong chín đã bắt đầu.

Danh sách chính là B3/B4/A8, theo tuổi giảm dần, có mã/đơn vị/cấp/mốc đầu và trường người nhận chỉ khi dữ liệu/chính sách đã có. Đường tới hồ sơ giữ ngữ cảnh và kiểm tra quyền. A7 và X1/X2 ở mục riêng có tên/nghĩa rõ.

Không tự đặt nút phân công lại hoặc nhãn quá hạn khi thiếu quyền/ngưỡng. Có thể ghi nhu cầu liên kết công việc/theo dõi để người có trách nhiệm xác nhận. Cấu trúc thông tin này là một đề xuất cần được kiểm chứng với tác vụ, không phải bố cục đã được phê duyệt.

### D. Bộ lọc và chi tiết không cùng thay đổi mẫu số

Chọn DV-A thay tập thành tám phiếu và các số theo hàng DV-A ở bảng; mốc chốt vẫn 10:00 nếu người dùng không chọn một lượt dữ liệu khác. A7 vẫn làm độ đầy đủ mốc 6/7, không biến mất khỏi chất lượng chỉ vì chưa tính WAIT.

Bấm chi tiết sai cấp mở A2/B2 và giữ ngữ cảnh **hai trong 12**. Không tự báo 100% vì đang xem hai dòng của tử số. Nếu thành phần nào có phạm vi riêng, phải ghi để người dùng hiểu; không để một thẻ toàn bộ mang nhãn bộ lọc đơn vị.

A2 có **cấp kỳ vọng giám đốc, cấp thực đầu trưởng bộ phận, cấp hiện tại giám đốc**. Bộ lọc chỉ ghi cấp duyệt cần làm rõ đang dùng trường/mốc nào. Tên giống nhau chưa có nghĩa tương đương.

Nhóm rỗng, nguồn lỗi/chưa về và không quyền xem là các trạng thái khác nhau. Cách phản hồi phải theo chính sách quyền và thiết kế, không cùng giả thành 0% lỗi hoặc không có phiếu. Bản xuất/chia sẻ cần tên/đơn vị, nhóm/bộ lọc, mốc, định nghĩa/nguồn/phiên bản và giới hạn; chỉ rõ đường tới dữ liệu hiện tại hay ảnh chụp lịch sử.

### E. Hiệu chỉnh không tự là cải thiện vận hành

A7 chờ **30 phút**. DV-A có bảy đủ mốc, tổng **180**, WAIT **180/7 ≈ 25,71 phút**. Chung chín đủ mốc, tổng **330**, WAIT **330/9 ≈ 36,67 phút**. Độ đầy đủ mốc **9/9 = 100%**. Pending, sai cấp và hai lỗi đầu vào không đổi trong nhánh.

Giữ bản gốc 37,5 phút và lý do bản hiệu chỉnh, nguồn xác nhận 08:55, thời điểm biết 10:12, phạm vi chỉ số ảnh hưởng và phiên bản. Người xem cần biết kết quả đổi vì có thêm bằng chứng mốc cũ; không nói công việc tự nhanh hơn trong khoảng sau chốt.

Nếu A7 thực sự bắt đầu **10:12**, đó là sự kiện sau 10:00. Nó mâu thuẫn với dữ kiện gốc A7 đã bắt đầu ở 10:00, nên trước hết cần làm rõ nguồn/trạng thái hoặc tách một nhánh/kịch bản mới; không tự thay mốc hiệu chỉnh 08:55 bằng 10:12 rồi coi các dữ kiện khác vẫn nhất quán. Ảnh chụp 10:00 trong một ca thật sự bắt đầu sau chốt phải phản ánh pending hoặc trạng thái chưa rõ theo nguồn, còn lượt sau mới có sự kiện bắt đầu.

Điểm này cho thấy hiệu chỉnh không chỉ là thêm một timestamp: cần đối chiếu cả trạng thái, nguồn và mốc quan sát để không tạo một bộ dữ liệu tự mâu thuẫn.

### F. Quan sát người dùng cần ghi mức trợ giúp

Một tác vụ có thể yêu cầu người điều phối tìm B3 là pending tuổi lớn nhất, nêu dữ kiện trách nhiệm còn thiếu và đến hồ sơ đúng quyền. Tác vụ kiểm soát yêu cầu giải thích A2 vẫn sai ban đầu dù đã sửa. Tác vụ đánh giá yêu cầu nói số 37,5 chỉ gồm tám phiếu đủ mốc và chưa chứng minh mục tiêu toàn quy trình.

Ghi dữ liệu, phiên bản, quyền, điều kiện trợ giúp, hành động, kết quả và bằng chứng. Sáu người của nhánh có **ba tự hoàn thành, hai sau trợ giúp, một chưa hoàn thành**. Không báo năm tự làm, không suy toàn bộ người dùng đã làm được hoặc mọi phản hồi đều đã hết.

Chưa có ngưỡng nghiệm thu được xác nhận thì không tự thêm sau phiên để gắn đạt. Có thể ghi vấn đề/thông tin cần điều tra, xem bước khiến người dùng hiểu sai hoặc bị chặn, rồi sửa/kiểm chứng lại đúng phần. Chưa đủ dữ kiện để quy một nguyên nhân duy nhất do người dùng hoặc thiết kế.

Mẫu nhỏ và điều kiện cụ thể giới hạn kết luận. Người có thẩm quyền xem bằng chứng/phạm vi trước quyết định, không suy phê duyệt từ một lời khen giao diện hoặc việc đã gửi báo cáo.

### G. Đúng đối tượng và tầng kết quả ở các ca độc lập

Hoàn tiền: theo giả định hai ý định thành công đúng một lần, tổng **500.000 đồng**, còn **400.000 đồng**. Cộng bản gửi lại thành khoản thứ ba cho số sai **700.000/200.000 đồng**. Cần khóa ý định, từng lần truyền, mã kết quả cuối, nội dung/đơn vị và nguồn tài chính; dòng bị nhân qua phép nối chưa chứng minh tác động thật bị lặp.

Giao hàng **08:35**: **ba bản nhận, hai sự kiện duy nhất, một bản nhận lại**, S2 chưa thấy theo danh mục. Bao phủ nhận **2/3 ≈ 66,67%**. Sau 08:40 có **bốn bản nhận, ba sự kiện duy nhất**, bao phủ nhận **100%** trong lượt mới; giữ kết quả cũ và lịch sử nhận muộn. Chưa thấy tại một mốc không tự là mất vĩnh viễn.

Dữ liệu nhận chưa chứng minh áp dụng đúng hoặc kết quả cuối. Cần nội dung/trạng thái/tác động đích và mốc theo hợp đồng. Không gọi bao phủ nhận là tỷ lệ giao hàng thành công, không ghép vào DASH-01 và không suy quy tắc cập nhật trạng thái từ thứ tự nhận nếu chưa được xác nhận.

## 17. Mẫu yêu cầu dashboard theo quyết định

| Mục | Nội dung cần ghi |
|---|---|
| Người xem/quyền | Vai trò, phạm vi dữ liệu, quyền xem tổng hợp/chi tiết và hành động |
| Quyết định | Câu hỏi, thời điểm/nhịp xem, hậu quả nếu thông tin chậm/sai và việc tiếp theo |
| Góc nhìn | Điều phối, kiểm soát, đánh giá hoặc mục đích khác có căn cứ |
| Chỉ số | Mã/tên, công thức, đơn vị, tử/mẫu, cấp hạt, nhóm và nguồn |
| Tập/mốc | Cửa sổ chọn, thời điểm chốt, múi giờ, cập nhật/công bố và phiên bản |
| Trình bày | Thẻ/bảng/biểu đồ, trục, nhãn, màu có phương tiện thay thế và số chữ số |
| Bộ lọc | Trường/mốc nhóm, phạm vi áp dụng từng thành phần, mặc định và phản hồi khi đổi |
| Truy vết/hành động | Từ số tới mã/dữ kiện/lịch sử, đường quay lại, việc được phép và điểm chưa rõ |
| Chất lượng/ngoại lệ | Thiếu mốc, pending, chưa rõ trạng thái, lỗi nguồn, nhóm rỗng, ngoài phạm vi và không có quyền |
| Hiệu chỉnh/chia sẻ | Bản gốc/mới, lý do/nguồn, ảnh chụp hay dữ liệu hiện tại, thông tin đi kèm bản xuất |
| Mục tiêu/cảnh báo | Ngưỡng có căn cứ, điều kiện, người nhận, hành động và giới hạn quyền |
| Kiểm chứng | Dữ liệu tự tính, phép nối/tổng hợp, ca bộ lọc/quyền và tác vụ người dùng |
| Trách nhiệm | Chủ nghĩa, chủ dữ liệu, người thiết kế/thực hiện/kiểm chứng và người có quyền chấp nhận |
| Kết luận/giới hạn | Phần đã có bằng chứng, phần chưa đủ, ca chưa làm và quyết định chưa được suy ra |

Trước khi chốt, đi qua một quyết định thật bằng dữ liệu mẫu: người xem nhận ra điều cần chú ý, hiểu đúng phạm vi, tìm được bằng chứng và biết bước tiếp trong quyền. Nếu một thành phần không hỗ trợ câu hỏi hoặc dễ tạo suy luận sai, làm rõ nó trước khi thêm biểu đồ hay màu sắc.

Dashboard có ích khi giúp người quyết định hiểu đúng tình trạng và chọn hành động có căn cứ. Thiết kế theo câu hỏi, giữ mẫu số/mốc/chất lượng nhìn thấy được và tạo đường truy vết phù hợp giúp mỗi con số có ý nghĩa vượt ra ngoài việc lấp đầy màn hình.
