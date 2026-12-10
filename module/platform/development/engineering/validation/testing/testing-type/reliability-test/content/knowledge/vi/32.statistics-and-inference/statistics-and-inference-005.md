# Khoảng tin cậy của ước lượng tỷ lệ lỗi hoặc thời gian phục hồi

Một lần kiểm thử độ tin cậy chỉ quan sát được một mẫu hành vi của hệ thống. Nếu chạy 1.000 request và thấy 20 request lỗi, tỷ lệ lỗi quan sát là 2%; điều đó không chứng minh tỷ lệ lỗi thật của mọi request trong điều kiện tương tự chính xác bằng 2%. Nếu diễn tập failover ba lần và thời gian phục hồi lần lượt là 42, 51 và 68 giây, trung bình mẫu là 53,7 giây; con số đó cũng chưa cho biết mức bất định của ước lượng hoặc khả năng lần tiếp theo vượt ngưỡng RTO.

**Khoảng tin cậy (confidence interval, CI)** biểu diễn mức bất định do lấy mẫu quanh một ước lượng. Trong kiểm thử độ tin cậy, CI giúp diễn giải tỷ lệ lỗi, tỷ lệ phục hồi thành công, thời gian phục hồi và các phân vị độ trễ. Nó hỗ trợ quyết định dựa trên bằng chứng khi so sánh với SLI/SLO, RTO/RPO hoặc tiêu chí nghiệm thu.

CI không sửa được dữ liệu đo sai, mẫu không đại diện hoặc các lần thử phụ thuộc lẫn nhau. Muốn kết luận có ý nghĩa, trước tiên phải xác định đơn vị quan sát, cách lấy mẫu, định nghĩa lỗi, mốc thời gian phục hồi và điều kiện thử. Sau đó mới chọn phương pháp ước lượng và khoảng tin cậy phù hợp.

## 1. Ước lượng điểm và khoảng tin cậy

Ước lượng điểm là một con số tính từ mẫu. Ví dụ, trong n lần thử hợp lệ có x lần lỗi, tỷ lệ lỗi mẫu là:

    p̂ = x / n

Ước lượng điểm dễ đọc nhưng không thể hiện độ bất định. Hai kết quả cùng có tỷ lệ lỗi 2% có thể có độ tin cậy rất khác nhau:

- 2 lỗi trong 100 lần thử: mẫu nhỏ, khoảng bất định thường rộng.
- 200 lỗi trong 10.000 lần thử: mẫu lớn hơn nhiều, khoảng bất định thường hẹp hơn nếu các quan sát đủ độc lập và đại diện.

Khoảng tin cậy có dạng một cận dưới và một cận trên. Với mức tin cậy 95%, phương pháp xây dựng CI được thiết kế để nếu lặp lại quy trình lấy mẫu và tính khoảng rất nhiều lần trong cùng điều kiện, khoảng thu được sẽ bao phủ tham số thật khoảng 95% số lần. Sau khi đã tính một khoảng cụ thể, không nên diễn giải rằng xác suất tham số cố định nằm trong chính khoảng đó là 95%; tham số được xem là cố định, còn khoảng thay đổi theo mẫu.

CI hẹp cho thấy ước lượng chính xác hơn theo mô hình đã chọn. CI rộng cho thấy còn nhiều bất định. CI không tự nói rằng hệ thống tốt hay xấu; phải so sánh với ngưỡng kỹ thuật hoặc mục tiêu dịch vụ đã xác định trước.

## 2. Xác định đúng đơn vị quan sát và mẫu số

Trước khi tính tỷ lệ lỗi, hãy xác định mỗi quan sát đại diện cho điều gì. Trong kiểm thử độ tin cậy có thể có nhiều đơn vị:

- Một request hợp lệ từ góc nhìn client.
- Một giao dịch nghiệp vụ đã được chấp nhận.
- Một lần chạy fault injection.
- Một lần failover độc lập.
- Một lần phục hồi database hoặc broker.
- Một khoảng thời gian phơi nhiễm của một instance.

Không được trộn các đơn vị này vào cùng một mẫu số. Ví dụ, 10.000 request trong một lần failover không tương đương 10.000 lần failover độc lập. Các request trong cùng một sự cố thường chịu chung trạng thái mạng, database, cache và tải nền; chúng có thể tương quan mạnh.

Mẫu số cần loại trừ những quan sát không thuộc định nghĩa SLI nhưng phải ghi rõ quy tắc loại trừ. Ví dụ, nếu SLI đo request hợp lệ do người dùng gửi, request kiểm tra nội bộ hoặc request bị từ chối bởi validation có thể được loại theo hợp đồng. Không loại timeout, lỗi phụ thuộc hoặc request thất bại chỉ vì chúng làm tỷ lệ xấu đi.

Với request có retry, cần xác định đang đo:

- Tỷ lệ lần gọi thất bại (attempt failure rate).
- Tỷ lệ thao tác nghiệp vụ cuối cùng thất bại sau tất cả retry.
- Tỷ lệ thao tác hoàn tất đúng hạn theo deadline người dùng.

Ba chỉ số này trả lời các câu hỏi khác nhau. Một thao tác có thể có ba lần attempt lỗi nhưng lần thứ tư thành công; attempt failure rate cao nhưng business operation success rate vẫn đạt. Ngược lại, retry có thể làm request thành công sau deadline và vẫn là lỗi theo SLI đúng hạn.

## 3. Khoảng tin cậy cho tỷ lệ lỗi

Giả sử mỗi lần thử có hai kết quả: lỗi hoặc không lỗi. Nếu các lần thử độc lập, cùng điều kiện và có xác suất lỗi p không đổi, số lần lỗi X có thể được mô hình hóa bằng phân phối nhị thức:

    X ~ Binomial(n, p)

Trong đó n là số lần thử hợp lệ và p là xác suất lỗi cần ước lượng. Ước lượng điểm là p̂ = x/n.

### Khoảng Wilson

Khoảng Wilson thường là lựa chọn thực tế tốt cho tỷ lệ nhị thức, đặc biệt khi mẫu vừa hoặc tỷ lệ gần 0 hay 1. Nó tránh một số vấn đề của khoảng Wald đơn giản, chẳng hạn cận dưới âm hoặc cận trên lớn hơn 1 khi mẫu nhỏ.

Với z là phân vị chuẩn tương ứng với mức tin cậy, khoảng Wilson có tâm và nửa độ rộng:

    center = (p̂ + z²/(2n)) / (1 + z²/n)

    half_width =
      z × sqrt(p̂(1-p̂)/n + z²/(4n²)) / (1 + z²/n)

Khoảng là center ± half_width, giới hạn trong [0, 1]. Với CI hai phía 95%, z xấp xỉ 1,96.

### Khoảng Clopper–Pearson

Khoảng Clopper–Pearson là khoảng nhị thức chính xác dựa trên phân phối nhị thức và thường có độ bao phủ ít nhất mức danh nghĩa. Nó hữu ích khi mẫu nhỏ hoặc số lỗi rất ít, nhưng có thể bảo thủ và rộng hơn Wilson.

### Vì sao không nên mặc định dùng Wald

Khoảng Wald thường được viết là:

    p̂ ± z × sqrt(p̂(1-p̂)/n)

Công thức này dựa trên xấp xỉ chuẩn và có thể hoạt động kém khi n nhỏ hoặc p gần 0/1. Đặc biệt, nếu quan sát 0 lỗi, độ rộng tính theo công thức này bằng 0, tạo ấn tượng sai rằng tỷ lệ lỗi đã được biết chính xác. Dùng Wilson hoặc khoảng chính xác phù hợp hơn cho tỷ lệ lỗi hiếm.

## 4. Ví dụ: diễn giải tỷ lệ lỗi với CI

Giả sử một test tạo 1.000 request hợp lệ dưới tải đã định. Có 20 request không hoàn tất đúng deadline:

    n = 1.000
    x = 20
    p̂ = 20 / 1.000 = 0,02 = 2%

Kết quả báo cáo không nên chỉ ghi “tỷ lệ lỗi là 2%”. Cần ghi phương pháp và khoảng tin cậy, ví dụ: “ước lượng 2,0%; CI Wilson hai phía 95% là khoảng 1,3% đến 3,1%” (giá trị minh họa làm tròn). Khoảng này cho thấy tỷ lệ lỗi tương thích với nhiều giá trị quanh 2%; mẫu chưa xác định tỷ lệ thật đến một chữ số thập phân.

Nếu mục tiêu là tỷ lệ lỗi không quá 1%, CI 95% trên không hỗ trợ kết luận đạt vì cả ước lượng điểm và cận dưới đều lớn hơn 1%. Nếu mục tiêu là không quá 4%, cận trên 3,1% nằm dưới 4%, nên bằng chứng từ mẫu này phù hợp với tiêu chí đó, với điều kiện giả định lấy mẫu và điều kiện thử hợp lệ.

Quy tắc ra quyết định phải được định nghĩa trước. Có thể yêu cầu cận trên của CI không vượt ngưỡng để tuyên bố đạt, hoặc dùng một quy tắc nghiệm thu một phía đã thống nhất. Không chọn cách diễn giải sau khi thấy CI.

## 5. Trường hợp không quan sát thấy lỗi

Không thấy lỗi trong mẫu không chứng minh xác suất lỗi bằng 0. Nếu có n lần thử độc lập và không có lỗi, quy tắc gần đúng “3/n” cho cận trên một phía 95% của tỷ lệ lỗi:

    p_upper ≈ 3 / n

Ví dụ:

| Số lần thử không lỗi | Cận trên gần đúng 95% |
| ---: | ---: |
| 100 | 3% |
| 1.000 | 0,3% |
| 10.000 | 0,03% |
| 100.000 | 0,003% |

Đây là xấp xỉ cho trường hợp không có lỗi và quan sát độc lập. Với mẫu nhỏ hoặc yêu cầu độ chính xác cao, dùng cận chính xác nhị thức. Nếu 100 lần failover đều thành công, dữ liệu vẫn có thể tương thích với tỷ lệ lỗi vài phần trăm; không nên báo cáo “failover thành công 100% trong mọi trường hợp”.

Muốn chứng minh tỷ lệ lỗi thấp, cần đủ số lần thử độc lập. Tăng số request trong cùng một sự cố không nhất thiết thay thế được việc tăng số lần diễn tập độc lập, vì các request cùng sự cố có thể chịu chung một nguyên nhân.

## 6. Chọn cỡ mẫu theo độ chính xác mong muốn

Cỡ mẫu nên được xác định trước dựa trên tỷ lệ dự kiến, sai số chấp nhận và mức tin cậy. Với xấp xỉ chuẩn cho tỷ lệ, công thức sơ bộ là:

    n ≈ z² × p(1-p) / e²

Trong đó:

- z là phân vị theo mức tin cậy.
- p là tỷ lệ dự kiến từ dữ liệu trước hoặc giả định lập kế hoạch.
- e là nửa độ rộng mong muốn của khoảng.

Nếu chưa biết p, dùng p = 0,5 tạo cỡ mẫu bảo thủ lớn nhất theo công thức này. Công thức chỉ là bước lập kế hoạch; với lỗi hiếm, mẫu nhỏ hoặc quan sát phụ thuộc, nên dùng phương pháp chính xác hơn và điều chỉnh theo thiết kế thử.

Ví dụ, nếu cần ước lượng tỷ lệ lỗi quanh 2% với sai số tuyệt đối khoảng 1 điểm phần trăm ở mức 95%, công thức sơ bộ dùng p = 0,02 cho cỡ mẫu xấp xỉ 753 quan sát độc lập. Con số này không bảo đảm đủ số lần fault injection độc lập nếu các request được gom trong một vài đợt chạy.

Khi lập kế hoạch, cũng cần tính:

- Số lần chạy bị loại do lỗi hạ tầng test.
- Tỷ lệ lỗi rất thấp và số sự kiện cần để ước lượng cận trên.
- Phân tầng theo loại request, vùng hoặc cấu hình.
- Mức biến thiên giữa các lần chạy.
- Ngân sách thời gian và chi phí tạo sự cố có kiểm soát.

Không dừng test ngay khi kết quả “đẹp” nếu chưa đạt cỡ mẫu và quy tắc dừng đã đăng ký trước. Việc liên tục xem CI rồi dừng đúng lúc cận dưới/cận trên vừa đạt ngưỡng có thể làm sai mức bao phủ thống kê thông thường.

## 7. CI cho thời gian phục hồi

Thời gian phục hồi thường là biến liên tục, có phân phối lệch phải: nhiều lần phục hồi nhanh nhưng một số lần kéo dài do retry, failover, rebuild hoặc đối soát. Trung bình có thể bị kéo lên bởi một vài lần rất lâu; trung vị và phân vị cao có thể mô tả hành vi điển hình và đuôi phân phối tốt hơn.

Với mỗi lần diễn tập độc lập, cần định nghĩa:

- Mốc bắt đầu: thời điểm fault được xác nhận hoặc thời điểm dịch vụ mất tiêu chí phục vụ.
- Mốc kết thúc: thời điểm luồng nghiệp vụ đầu cuối trở lại tiêu chí, không chỉ process báo healthy.
- Quy tắc xử lý thời gian bị gián đoạn một phần.
- Điều kiện thử, tải, phiên bản, topology và loại fault.
- Deadline tối đa của bài diễn tập.

Nếu thời gian phục hồi của các lần thử là t₁, t₂, ..., tₙ, có thể ước lượng trung bình mẫu hoặc trung vị. CI phải phù hợp với mục tiêu:

- CI trung bình: hữu ích khi chi phí tổng hoặc thời gian kỳ vọng là chỉ số quan tâm; cần chú ý phân phối lệch và ngoại lệ.
- CI trung vị: hữu ích khi mô tả lần phục hồi điển hình và ít nhạy với giá trị cực lớn.
- CI phân vị cao như p90/p95: hữu ích khi quan tâm trải nghiệm đuôi, nhưng thường cần mẫu lớn hơn.

Không dùng CI của trung bình để kết luận trực tiếp rằng p95 thời gian phục hồi đạt RTO. Đại lượng thống kê và ngưỡng phải khớp nhau.

## 8. Chọn phương pháp CI cho thời gian phục hồi

### Khoảng t dựa trên trung bình

Nếu các thời gian độc lập, không quá lệch và không có ngoại lệ chi phối, có thể dùng:

    mean ± t_(n-1, 1-α/2) × s / sqrt(n)

Trong đó mean là trung bình mẫu, s là độ lệch chuẩn mẫu và t là phân vị phân phối Student. Với mẫu nhỏ, t thường lớn hơn z để phản ánh bất định khi ước lượng độ lệch chuẩn.

Nếu phân phối thời gian phục hồi lệch mạnh, khoảng t có thể không đáng tin với mẫu nhỏ. Hãy xem histogram, box plot hoặc phân vị; cân nhắc bootstrap hoặc mô hình phù hợp.

### Bootstrap

Bootstrap lấy mẫu lại có hoàn lại từ các lần thử đã quan sát, tính lại thống kê quan tâm nhiều lần và dùng các phân vị của phân phối bootstrap làm khoảng. Có thể dùng cho trung vị, phân vị hoặc chênh lệch trước/sau khi không muốn dựa vào xấp xỉ chuẩn.

Bootstrap chỉ phản ánh biến thiên mà mẫu đã ghi nhận. Nếu các lần thử có cụm theo ngày, vùng hoặc cụm sự cố, không nên lấy lại từng request độc lập. Cần bootstrap theo đơn vị độc lập phù hợp, chẳng hạn theo lần diễn tập hoặc theo cụm ngày.

### Log-transform

Thời gian phục hồi thường dương và lệch phải. Trong một số trường hợp, lấy log thời gian rồi tính khoảng cho trung bình log có thể phù hợp hơn; khi chuyển ngược, khoảng trở thành khoảng nhân cho thước đo trên thang gốc. Cần nêu rõ đang ước lượng trung bình hình học hay đại lượng nào, không diễn giải thành CI của trung bình số học.

### Phân vị và thứ tự thống kê

CI cho trung vị hoặc phân vị có thể được xây dựng từ thứ tự thống kê và phân phối nhị thức, hoặc bằng bootstrap. Với mẫu nhỏ, CI của p95 có thể rất rộng hoặc không xác định hữu ích vì chưa có đủ quan sát ở đuôi. Cần báo cáo cỡ mẫu cùng khoảng, không chỉ ghi “p95 đạt”.

## 9. Thời gian phục hồi bị kiểm duyệt

Một bài diễn tập có thể chưa phục hồi khi hết thời hạn quan sát. Ví dụ, test dừng sau 10 phút nhưng dịch vụ vẫn chưa đạt tiêu chí. Không được loại lần chạy đó khỏi dữ liệu hoặc gán thời gian phục hồi bằng đúng 10 phút; thời gian thật lớn hơn 10 phút nhưng chưa biết là bao nhiêu.

Đây là quan sát bị kiểm duyệt phải (right-censored). Phân tích sống còn (survival analysis) có thể xử lý loại dữ liệu này. Kaplan–Meier ước lượng xác suất chưa phục hồi theo thời gian; từ đó có thể ước lượng phân phối thời gian đến phục hồi và CI của đường sống còn.

Nếu tất cả các lần thử đều đã phục hồi, phương pháp đơn giản hơn có thể đủ. Nếu có nhiều lần chưa phục hồi tại thời điểm kết thúc, hãy giữ các quan sát kiểm duyệt và dùng phương pháp phù hợp. Không tính trung bình chỉ trên các lần phục hồi thành công vì điều đó tạo thiên lệch lạc quan.

Ví dụ, có 10 lần failover; 8 lần phục hồi trong 60 giây, 2 lần vẫn chưa phục hồi khi test kết thúc ở 120 giây. Báo cáo phải giữ cả 2 lần chưa phục hồi là dữ liệu kiểm duyệt, đồng thời nêu rõ deadline quan sát. Không báo cáo “trung bình 42 giây” bằng cách bỏ hai lần đó.

## 10. So sánh thời gian phục hồi với RTO

RTO là mục tiêu thời gian tối đa cho phép để khôi phục dịch vụ theo định nghĩa đã thống nhất. Cần phân biệt:

- Thời gian đến khi dependency process healthy.
- Thời gian đến khi client kết nối lại.
- Thời gian đến request đầu tiên thành công.
- Thời gian đến khi luồng nghiệp vụ và SLI trở lại tiêu chí.

Đối với mục tiêu dịch vụ, mốc cuối thường có ý nghĩa nhất. Nếu RTO là 60 giây, lần thử có process healthy sau 20 giây nhưng request nghiệp vụ chỉ thành công sau 75 giây vẫn vi phạm RTO.

Khi so sánh với RTO, có thể dùng:

- Tỷ lệ lần thử phục hồi trong RTO cùng CI nhị thức.
- CI của trung vị hoặc phân vị thời gian phục hồi.
- Phân tích sống còn nếu có lần thử chưa phục hồi khi hết thời gian quan sát.

Nếu yêu cầu là “ít nhất 99% lần phục hồi trong 60 giây”, chỉ CI của thời gian trung bình không đủ. Cần ước lượng xác suất hoàn tất trước 60 giây hoặc tỷ lệ vượt RTO và khoảng tin cậy tương ứng.

## 11. Độc lập, tương quan và thiết kế thử nghiệm

Giả định độc lập rất dễ bị vi phạm trong kiểm thử độ tin cậy:

- Nhiều request cùng đi qua một instance và một connection pool.
- Nhiều lần đo nằm trong cùng một đợt outage.
- Các lần diễn tập liên tiếp dùng chung cache, dữ liệu hoặc trạng thái replica.
- Các lần chạy trong cùng ngày chịu cùng tải nền hoặc phiên bản phụ thuộc.
- Các request retry là nhiều attempt của cùng một thao tác nghiệp vụ.

Nếu coi mọi request là độc lập, CI có thể hẹp giả tạo. Hãy chọn đơn vị phân tích phù hợp với câu hỏi. Khi cần đánh giá tỷ lệ lỗi request trong một cửa sổ, có thể dùng request làm đơn vị nhưng phải xử lý tương quan theo cụm hoặc dùng phương pháp robust. Khi đánh giá khả năng failover, đơn vị thường là lần diễn tập độc lập.

Các cách cải thiện thiết kế:

- Lặp lại qua nhiều lần diễn tập độc lập và thời điểm khác nhau.
- Phân tầng theo vùng, loại fault, phiên bản và mức tải.
- Reset dữ liệu và trạng thái theo quy trình đã định.
- Ghi seed, Run ID và config revision.
- Không chạy đồng thời nhiều fault có thể ảnh hưởng lẫn nhau nếu mục tiêu là đo từng fault riêng.
- Nếu muốn kiểm tra tương tác giữa fault, thiết kế ma trận phối hợp và phân tích từng tổ hợp.

## 12. So sánh trước và sau thay đổi

Khi đánh giá bản sửa, CI có thể dùng để xem tỷ lệ lỗi hoặc thời gian phục hồi thay đổi đến mức nào. Cần giữ điều kiện tương đương giữa hai nhóm:

- Cùng loại fault, tải, dữ liệu, topology và cửa sổ đo.
- Ghi rõ phiên bản ứng dụng, cấu hình và dependency.
- Dùng cùng định nghĩa failure và recovery.
- Lặp đủ số lần ở cả hai nhóm.
- Nếu có thể, ghép cặp các lần chạy theo seed, thời điểm hoặc cấu hình tương đương.

Với dữ liệu ghép cặp, phân tích chênh lệch từng cặp thường loại bớt biến thiên chung. Ví dụ, nếu cùng một fault profile được chạy trên bản cũ và bản mới trong điều kiện tương đương, tính chênh lệch thời gian phục hồi cho từng cặp rồi xây CI cho chênh lệch.

Không kết luận bản mới tốt hơn chỉ vì CI của hai nhóm ít chồng lấn hoặc nhiều chồng lấn. Hãy ước lượng trực tiếp chênh lệch hoặc tỷ số quan tâm và CI của nó. “Không có ý nghĩa thống kê” cũng không đồng nghĩa hai phiên bản tương đương; để chứng minh không kém hơn cần biên non-inferiority được định nghĩa trước.

## 13. Đọc CI cùng SLI/SLO và tiêu chí nghiệm thu

Giả sử mục tiêu là tỷ lệ lỗi không quá 1%. Có thể quy định:

- **Đạt rõ ràng:** cận trên CI của tỷ lệ lỗi nằm dưới hoặc bằng 1%.
- **Không đạt rõ ràng:** cận dưới CI nằm trên 1%.
- **Chưa đủ bằng chứng:** CI cắt qua ngưỡng 1%.

Đây là một quy tắc quyết định minh họa. Nhóm cần xác định trước CI một phía hay hai phía, mức tin cậy, cách xử lý nhiều SLI và yêu cầu cỡ mẫu.

Nếu CI cắt qua ngưỡng, không nên tự động gọi là pass hoặc fail. Có thể cần tăng mẫu, chạy thêm lần độc lập hoặc xem lại thiết kế đo. Nếu có hard gate như mất dữ liệu đã xác nhận, một vi phạm có bằng chứng vẫn có thể làm bài test fail dù CI của tỷ lệ lỗi tổng thể còn rộng.

Với thời gian phục hồi, nếu RTO là 60 giây và CI 95% cho trung vị là 45–58 giây, kết quả hỗ trợ rằng trung vị nằm dưới RTO, nhưng không chứng minh mọi lần phục hồi đều dưới 60 giây. Nếu mục tiêu là p95 dưới 60 giây, cần CI của p95 hoặc xác suất vượt ngưỡng, không dùng CI trung vị.

## 14. Ví dụ tổng hợp: tỷ lệ vượt RTO

Một nhóm chạy 200 diễn tập failover độc lập theo cùng fault profile. Có 7 lần không phục hồi trong 60 giây:

    n = 200
    x = 7
    p̂ = 7 / 200 = 3,5%

Ở đây p là xác suất một lần diễn tập vượt RTO. Báo cáo nên dùng CI Wilson hoặc Clopper–Pearson cho tỷ lệ 3,5%, ghi rõ hai phía hay một phía và mức tin cậy. Nếu SLO yêu cầu ít hơn 1% diễn tập vượt RTO, ước lượng điểm đã cao hơn mục tiêu; không cần diễn giải trung bình thời gian phục hồi để che tỷ lệ vượt ngưỡng.

Đồng thời, cần báo cáo phân phối thời gian của 193 lần phục hồi trong hạn, cùng hai nhóm: phục hồi sát ngưỡng và phục hồi rất nhanh. Nếu có lần test bị dừng do hết 120 giây mà chưa phục hồi, giữ chúng là quan sát kiểm duyệt thay vì bỏ khỏi phân tích.

## 15. Các sai lầm thường gặp

- Chỉ báo cáo ước lượng điểm mà không có khoảng bất định.
- Dùng khoảng Wald cho tỷ lệ lỗi rất thấp hoặc không có lỗi.
- Diễn giải 0 lỗi thành xác suất lỗi bằng 0.
- Coi request trong cùng outage là các lần thử độc lập.
- Thay đổi mẫu số hoặc quy tắc loại trừ sau khi xem kết quả.
- Bỏ các lần phục hồi chưa hoàn tất khỏi thống kê thời gian.
- Dùng CI trung bình để kết luận p95 hoặc xác suất đạt RTO.
- Chọn phương pháp CI sau khi xem phương pháp nào cho kết quả thuận lợi.
- Dừng thu thập mẫu khi CI vừa chạm ngưỡng mà không có quy tắc sequential đã định.
- Nhầm CI rộng với hệ thống chắc chắn không ổn định; CI rộng trước hết cho thấy bằng chứng chưa chính xác.
- Nhầm CI hẹp với kết quả không thiên lệch; mẫu lớn vẫn có thể sai nếu phép đo sai.
- Dùng CI của hai nhóm riêng thay cho CI của chênh lệch khi so sánh phiên bản.

## 16. Checklist lập kế hoạch và báo cáo CI

- [ ] Câu hỏi thống kê và tham số cần ước lượng được xác định rõ.
- [ ] Đơn vị quan sát, mẫu số, định nghĩa lỗi và quy tắc retry được ghi trước.
- [ ] Điều kiện thử, tải, fault profile, phiên bản và cửa sổ đo được kiểm soát.
- [ ] Cỡ mẫu và quy tắc dừng được xác định trước khi xem kết quả.
- [ ] Mức tin cậy và phương pháp CI phù hợp với loại dữ liệu.
- [ ] Tỷ lệ nhị thức dùng Wilson hoặc phương pháp chính xác khi phù hợp.
- [ ] Không lỗi quan sát được báo kèm cận trên, không kết luận xác suất bằng 0.
- [ ] Thời gian phục hồi có mốc bắt đầu/kết thúc và quy tắc kiểm duyệt rõ.
- [ ] Các lần chưa phục hồi khi hết deadline được giữ trong phân tích.
- [ ] Tương quan theo request, instance, đợt sự cố hoặc ngày được xem xét.
- [ ] So sánh trước/sau dùng điều kiện tương đương và CI của chênh lệch khi cần.
- [ ] CI được diễn giải cùng SLO/RTO và hard gate đã định nghĩa trước.
- [ ] Báo cáo có ước lượng điểm, cận dưới/cận trên, cỡ mẫu, phương pháp và giới hạn.

Khoảng tin cậy giúp diễn giải mức bất định của tỷ lệ lỗi và thời gian phục hồi, nhưng chỉ đáng tin khi thiết kế lấy mẫu và phép đo phù hợp. Hãy xác định đơn vị quan sát, giữ cả các lần chưa phục hồi, chọn phương pháp đúng cho tỷ lệ hoặc thời gian và so sánh CI với ngưỡng đã thống nhất. Khi đó, kết luận về SLI/SLO và RTO/RPO sẽ thể hiện rõ điều gì đã được chứng minh, điều gì còn chưa chắc chắn và cần thêm bằng chứng nào.
