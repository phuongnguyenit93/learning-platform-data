# Xác định điều kiện cần đánh thức người trực ngay lập tức

Trong **DEVOPS_ALERTING_STRATEGY**, mục tiêu của cảnh báo vận hành là giúp đội ngũ nhận ra sự cố đủ sớm để giảm ảnh hưởng tới người dùng. Một cảnh báo đánh thức người trực (page) tạo ra gián đoạn có chủ ý: người nhận có thể đang ngoài giờ, đang nghỉ hoặc đang xử lý việc khác. Vì vậy, chỉ nên page khi tình huống cần một người có trách nhiệm phản ứng ngay và phản ứng đó có khả năng thay đổi kết quả.

Quyết định page cần dựa trên sức khỏe dịch vụ, mức độ ảnh hưởng thực tế hoặc sắp xảy ra, và mục tiêu dịch vụ (SLO). CPU cao, một pod khởi động lại hay một lần kiểm tra thất bại có thể là tín hiệu điều tra hữu ích, nhưng tự chúng chưa chứng minh rằng cần đánh thức con người.

## 1. Phân biệt page với cảnh báo thông thường

Một tín hiệu giám sát cho biết hệ thống đang có điều gì đó khác thường. Một cảnh báo page phải trả lời thêm ba câu hỏi:

1. **Có ảnh hưởng đáng kể tới người dùng hoặc hoạt động kinh doanh không?** Ví dụ: người dùng không thể đăng nhập, thanh toán thất bại, API quan trọng vượt mục tiêu độ trễ hoặc dữ liệu không được xử lý đúng hạn.
2. **Có cần hành động của con người ngay bây giờ không?** Nếu chờ tới giờ làm việc tiếp theo, phạm vi ảnh hưởng hoặc thiệt hại có tăng đáng kể không?
3. **Người trực có thể làm gì để cải thiện tình hình không?** Có hành động giảm thiểu, chuyển hướng lưu lượng, khôi phục thành phần, dừng một thay đổi hoặc kích hoạt quy trình ứng phó phù hợp không?

Thông thường, chỉ page khi cả ba câu trả lời đều là “có”. Một rủi ro nghiêm trọng và có căn cứ sắp gây ảnh hưởng lớn cũng có thể cần page trước khi người dùng bắt đầu báo lỗi; không phải đợi sự cố lan rộng mới hành động. Ngược lại, nếu không có hành động khẩn cấp nào có thể thực hiện, tín hiệu nên được ghi nhận để điều tra hoặc xử lý theo lịch.

| Loại thông báo | Khi nào dùng | Kỳ vọng với người nhận |
|---|---|---|
| Page | Ảnh hưởng nghiêm trọng hoặc sắp xảy ra, cần người phản ứng ngay | Xác nhận tiếp nhận và bắt đầu xử lý trong thời hạn trực |
| Ticket hoặc thông báo theo giờ làm việc | Có vấn đề cần khắc phục nhưng chưa cần can thiệp ngay | Điều tra và xử lý theo mức ưu tiên đã thống nhất |
| Dashboard hoặc log | Cần quan sát xu hướng, chẩn đoán hoặc lưu bằng chứng | Chủ động tra cứu khi điều tra hoặc rà soát |

Không nên biến mọi cảnh báo thành page. Nếu mọi dao động nhỏ đều đánh thức người trực, đội ngũ sẽ dần bỏ qua cảnh báo, phản ứng chậm hơn khi có sự cố thật và khó duy trì lịch trực bền vững.

## 2. Đo mức độ ảnh hưởng tới người dùng

Hãy bắt đầu từ hành vi mà người dùng cần thực hiện, sau đó chọn tín hiệu phản ánh trực tiếp hành vi đó. Với một dịch vụ web hoặc API, các tín hiệu thường hữu ích gồm:

- **Tính sẵn sàng:** tỷ lệ yêu cầu hợp lệ được xử lý thành công; khả năng đăng nhập, tìm kiếm, thanh toán hoặc hoàn tất một luồng nghiệp vụ quan trọng.
- **Độ trễ:** thời gian phản hồi của yêu cầu, đặc biệt là các phân vị cao như p95 hoặc p99 khi độ trễ của một nhóm người dùng có thể bị che khuất bởi giá trị trung bình.
- **Tính chính xác và toàn vẹn:** kết quả trả về sai, giao dịch bị ghi nhận hai lần, dữ liệu bị mất hoặc trạng thái không nhất quán.
- **Khả năng xử lý đúng hạn:** tuổi của công việc lâu nhất trong hàng đợi, độ trễ xử lý sự kiện hoặc nguy cơ bỏ lỡ thời hạn nghiệp vụ.
- **Sức chứa và khả năng phục hồi:** dấu hiệu cạn tài nguyên hoặc mất dự phòng khi chúng cho thấy dịch vụ sắp không thể đáp ứng tải.

Đánh giá ảnh hưởng theo nhiều chiều, không chỉ nhìn vào một phần trăm:

- **Phạm vi:** một người dùng, một tenant, một vùng địa lý hay toàn bộ dịch vụ.
- **Mức độ:** thao tác bị chậm, bị lỗi tạm thời hay hoàn toàn không thể thực hiện.
- **Thời gian:** ảnh hưởng kéo dài bao lâu và có đang tăng nhanh không.
- **Tầm quan trọng:** luồng nghiệp vụ có phải chức năng cốt lõi, có thời hạn hoặc có tác động dây chuyền không.

Kết hợp tỷ lệ với số lượng tuyệt đối. Chẳng hạn, tỷ lệ lỗi 50% từ hai yêu cầu có thể chỉ là một mẫu quá nhỏ; ngược lại, 1% lỗi trên hàng triệu yêu cầu có thể ảnh hưởng tới rất nhiều người. Với dịch vụ ít lưu lượng, có thể dùng số lỗi tối thiểu, kiểm tra tổng hợp (synthetic check) hoặc tín hiệu từ luồng nghiệp vụ để tránh kết luận từ một mẫu không đủ lớn.

## 3. Dùng SLO và error budget để xác định mức khẩn cấp

SLO mô tả mức độ tin cậy mà dịch vụ cam kết đạt được trong một khoảng thời gian. SLI là phép đo dùng để đánh giá SLO, ví dụ tỷ lệ yêu cầu thành công hoặc tỷ lệ yêu cầu hoàn tất dưới ngưỡng độ trễ. Phần lỗi được SLO cho phép trong kỳ được gọi là **error budget**.

Tốc độ tiêu thụ error budget (burn rate) giúp so sánh tình hình hiện tại với mức lỗi cho phép:

\[
\text{burn rate} = \frac{\text{error ratio quan sát được}}{\text{error ratio cho phép theo SLO}}
\]

Ví dụ, một dịch vụ có SLO 99,9% trong 30 ngày cho phép error ratio là 0,1%. Nếu error ratio quan sát được là 1,44%, burn rate bằng 14,4 lần. Nếu tốc độ đó kéo dài một giờ, dịch vụ tiêu thụ khoảng 2% error budget của chu kỳ 30 ngày:

\[
14{,}4 \times \frac{1\text{ giờ}}{30 \times 24\text{ giờ}} = 2\%
\]

Burn rate cao trong một khoảng ngắn có thể báo hiệu sự cố đang làm cạn ngân sách lỗi rất nhanh. Burn rate thấp hơn nhưng kéo dài có thể cho thấy chất lượng dịch vụ đang suy giảm dai dẳng. Vì vậy, cảnh báo SLO thường kết hợp **cửa sổ ngắn** để phát hiện thay đổi nhanh và **cửa sổ dài** để xác nhận ảnh hưởng có ý nghĩa. Ví dụ tham khảo thường dùng cho SLO 30 ngày là burn rate 14,4 lần trên cặp cửa sổ 5 phút/1 giờ, hoặc 6 lần trên cặp 30 phút/6 giờ. Đây là điểm khởi đầu để thiết kế, không phải ngưỡng áp dụng máy móc cho mọi dịch vụ.

Khi chọn ngưỡng, cần xác định rõ:

1. SLI nào đại diện cho trải nghiệm người dùng và yêu cầu nào được tính vào mẫu số.
2. SLO áp dụng cho dịch vụ, luồng nghiệp vụ hay nhóm người dùng nào.
3. Mức tiêu thụ error budget nào đủ nhanh để cần phản ứng ngay.
4. Cửa sổ ngắn và dài nào giúp loại bỏ dao động nhất thời nhưng vẫn phát hiện sự cố kịp lúc.

Không page chỉ vì một chỉ số vừa vượt SLO trong một mẫu nhỏ. Hãy xác nhận lưu lượng đủ lớn, dùng các cửa sổ đo phù hợp và kiểm tra xem tín hiệu có phản ánh tác động thật hay không. Với lỗi nghiêm trọng như mất hoàn toàn khả năng thanh toán hoặc sai lệch dữ liệu, có thể cần ngưỡng phát hiện trực tiếp và nhanh hơn thay vì chờ đủ thời gian để burn rate tích lũy.

## 4. Gắn mức độ nghiêm trọng với hành động cần thiết

Mức độ nghiêm trọng nên mô tả ảnh hưởng và thời hạn phản ứng, không chỉ mô tả tên kỹ thuật của thành phần bị lỗi. Một cách phân loại tham khảo:

| Mức | Điều kiện điển hình | Cách xử lý |
|---|---|---|
| P1 – Khẩn cấp | Dịch vụ cốt lõi ngừng hoạt động hoặc suy giảm diện rộng; dữ liệu có nguy cơ mất/sai; nhiều người dùng không thể hoàn tất luồng quan trọng | Page ngay cho đội chịu trách nhiệm; điều phối ứng phó sự cố theo quy trình |
| P2 – Cao | Ảnh hưởng có giới hạn nhưng đang tăng, không có giải pháp thay thế phù hợp hoặc sắp vi phạm thời hạn nghiệp vụ | Page đội trực nếu cần hành động trong ca trực hiện tại; đánh giá phạm vi và xu hướng |
| P3 – Bình thường | Có bất thường hoặc suy giảm nhỏ, ổn định; chưa cần can thiệp ngoài giờ | Tạo ticket hoặc thông báo theo giờ làm việc; theo dõi trên dashboard |
| P4 – Thông tin | Sự kiện vận hành, thay đổi trạng thái hoặc tín hiệu phục vụ chẩn đoán | Ghi log hoặc hiển thị trên dashboard |

Tên mức và thời hạn xác nhận phải khớp với chính sách trực của tổ chức. Không gán P1 chỉ vì một máy chủ quan trọng báo đỏ; hãy xem dịch vụ có dự phòng không, người dùng có bị ảnh hưởng không và liệu có hành động khẩn cấp nào cần thực hiện không.

## 5. Đặt ngưỡng để cảnh báo có thể tin cậy

Một điều kiện page tốt cần mô tả được tín hiệu, phạm vi, cửa sổ đánh giá và tiêu chí xác nhận. Khi thiết kế, hãy cân nhắc các nguyên tắc sau:

- **Ưu tiên triệu chứng người dùng:** tỷ lệ giao dịch thất bại hoặc độ trễ của API thường có ý nghĩa trực tiếp hơn CPU, bộ nhớ hay số lần restart. Chỉ page theo nguyên nhân hạ tầng khi nó cho thấy ảnh hưởng hiện tại hoặc nguy cơ sắp xảy ra.
- **Dùng cửa sổ và thời gian duy trì phù hợp:** một đỉnh lỗi kéo dài vài giây có thể tự phục hồi; lỗi kéo dài hoặc tăng nhanh cần được phát hiện. Với sự cố nghiêm trọng, không đặt thời gian chờ dài đến mức làm chậm ứng phó.
- **Kiểm tra lượng mẫu:** đặt số yêu cầu tối thiểu hoặc một tín hiệu xác nhận độc lập để tránh page do lưu lượng quá thấp.
- **Tránh che khuất nhóm bị ảnh hưởng:** xem xét theo vùng, tenant, phiên bản hoặc luồng nghiệp vụ khi số liệu tổng hợp có thể làm loãng sự cố cục bộ.
- **Có hysteresis:** dùng ngưỡng phục hồi hoặc khoảng ổn định riêng để cảnh báo không liên tục bật/tắt khi chỉ số dao động sát ngưỡng.
- **Đính kèm ngữ cảnh:** cảnh báo cần chỉ rõ dịch vụ, môi trường, vùng bị ảnh hưởng, mức độ, SLI/SLO liên quan, chủ sở hữu và đường dẫn runbook.

Ví dụ logic minh họa cho một dịch vụ giao dịch quan trọng:

```text
PAGE khi:
  burn_rate_cua_so_5_phut >= 14.4
  VÀ burn_rate_cua_so_1_gio >= 14.4
  VÀ so_yeu_cau_hop_le >= nguong_mau_toi_thieu
  VÀ dich_vu_dang_o_moi_truong_production

Mức độ: P1 hoặc P2 theo phạm vi ảnh hưởng
Người nhận: đội sở hữu dịch vụ trong lịch trực
Ngữ cảnh: SLI bị vi phạm, vùng/luồng bị ảnh hưởng, liên kết dashboard và runbook
```

Các con số trong ví dụ chỉ minh họa cách kết hợp nhiều điều kiện. Cần hiệu chỉnh theo SLO, lưu lượng, mức độ quan trọng và thời gian phản ứng mà dịch vụ thực sự yêu cầu.

## 6. Ví dụ quyết định page hay không page

| Tình huống | Quyết định | Lý do |
|---|---|---|
| Tỷ lệ thanh toán thất bại tăng mạnh trên nhiều vùng và burn rate SLO vượt ngưỡng nhanh | Page | Luồng nghiệp vụ cốt lõi bị ảnh hưởng; hành động giảm thiểu ngay có thể hạn chế thiệt hại |
| Một replica khởi động lại nhưng các replica còn lại khỏe, độ trễ và tỷ lệ thành công vẫn bình thường | Không page | Có sự kiện cần quan sát, nhưng chưa có bằng chứng về ảnh hưởng người dùng hoặc nhu cầu can thiệp ngay |
| CPU đạt 95% trong thời gian ngắn nhưng dịch vụ còn đủ năng lực và SLI vẫn tốt | Không page chỉ dựa trên CPU | Đây là tín hiệu tài nguyên; cần theo dõi xu hướng hoặc kết hợp với dấu hiệu cạn sức chứa và suy giảm dịch vụ |
| Tuổi của công việc lâu nhất trong hàng đợi tăng liên tục và sắp vượt thời hạn xử lý cam kết | Page nếu cần can thiệp ngay | Độ trễ hàng đợi phản ánh nguy cơ bỏ lỡ thời hạn nghiệp vụ; số lượng công việc đơn thuần có thể không đủ để kết luận |
| Một lần synthetic check thất bại ở một điểm đo, các điểm khác và lưu lượng thật vẫn bình thường | Xác minh hoặc cảnh báo mức thấp | Có thể là lỗi riêng của điểm đo; cần kiểm tra lặp lại hoặc tín hiệu độc lập trước khi đánh thức người trực |

Các ví dụ cho thấy cùng một chỉ số có thể dẫn đến quyết định khác nhau tùy theo dự phòng, phạm vi ảnh hưởng, thời gian kéo dài và khả năng hành động. Mục tiêu là phát hiện sự cố có ý nghĩa với người dùng, không phải làm cho mọi biểu đồ luôn xanh.

## 7. Kiểm tra một điều kiện page trước khi đưa vào trực

Trước khi bật page cho một cảnh báo mới, hãy xác nhận các điểm sau:

- [ ] Có mô tả rõ trải nghiệm người dùng hoặc mục tiêu dịch vụ đang bị đe dọa.
- [ ] Có ngưỡng đo được, cửa sổ đánh giá và điều kiện xác nhận phù hợp với lưu lượng.
- [ ] Có lý do cần phản ứng ngay; chờ tới giờ làm việc tiếp theo sẽ làm tăng rủi ro hoặc ảnh hưởng.
- [ ] Người nhận có quyền và khả năng thực hiện hành động giảm thiểu.
- [ ] Có đội sở hữu, mức độ nghiêm trọng và runbook phù hợp.
- [ ] Có cách phân biệt sự cố thật với lỗi đo lường, bảo trì hoặc một thành phần đã có dự phòng.
- [ ] Có tiêu chí phục hồi để page được đóng khi dịch vụ ổn định trở lại.

Sau khi triển khai, theo dõi số page ngoài giờ, tỷ lệ page không cần hành động, thời gian xác nhận và thời gian giảm thiểu sự cố. Nếu người trực thường xuyên nhận cảnh báo nhưng không có hành động cụ thể, hãy xem lại ngưỡng, SLI, phạm vi hoặc mức độ của cảnh báo. Nếu sự cố người dùng xảy ra mà không có page, hãy xác định tín hiệu nào đã bỏ sót ảnh hưởng và điều chỉnh điều kiện phát hiện.

Một chiến lược tốt đánh thức đúng người vào đúng thời điểm với thông tin đủ để bắt đầu xử lý. Tiêu chí cốt lõi luôn là mức độ ảnh hưởng tới người dùng, tốc độ rủi ro tăng lên và giá trị của hành động con người ngay lúc đó.
