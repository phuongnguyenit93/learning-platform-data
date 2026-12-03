# Thực thi đúng tần suất

Trong chương **Vận hành kiểm soát**, thực thi đúng tần suất là việc thực hiện một hoạt động kiểm soát theo chu kỳ, thời điểm hoặc sự kiện đã được thiết kế và phê duyệt. Tần suất cần phù hợp với mục tiêu kiểm soát, mức độ rủi ro, tốc độ thay đổi của tài sản và khả năng phát hiện hoặc ngăn chặn tác động trước khi vượt ngưỡng chấp nhận.

Trong module **SECURITY_GOVERNANCE_RISK**, việc thực thi đúng tần suất giúp tổ chức bảo đảm các kiểm soát an toàn thông tin hoạt động nhất quán trên tài sản và dịch vụ trọng yếu. Một kiểm soát chỉ được xem là vận hành đáng tin cậy khi có lịch thực hiện rõ, người chịu trách nhiệm, kết quả được ghi nhận, sai lệch được xử lý và bằng chứng có thể kiểm tra. Tần suất phù hợp hỗ trợ giảm rủi ro, duy trì tuân thủ, cung cấp dữ liệu cho Risk Register và chứng minh hiệu lực kiểm soát với lãnh đạo, kiểm toán.

## 1. Thực thi đúng tần suất là gì?

**Thực thi đúng tần suất (control execution frequency)** là việc thực hiện kiểm soát theo nhịp đã xác định trong thiết kế kiểm soát hoặc theo sự kiện kích hoạt. Tần suất có thể được diễn đạt theo thời gian như liên tục, hằng ngày, hằng tuần, hằng tháng, hằng quý hoặc hằng năm; cũng có thể gắn với sự kiện như khi tạo tài khoản, thay đổi cấu hình, tiếp nhận nhân viên, phát hiện cảnh báo hoặc trước khi đưa hệ thống vào vận hành.

Ví dụ:

- Rà soát tài khoản đặc quyền mỗi tháng.
- Đối soát nhật ký truy cập quan trọng mỗi ngày.
- Kiểm tra bản sao lưu hằng ngày và thử khôi phục theo quý.
- Đánh giá quyền truy cập khi nhân viên chuyển vị trí hoặc nghỉ việc.
- Quét lỗ hổng theo lịch và sau khi triển khai thay đổi lớn.
- Kiểm tra quyền truy cập nhà cung cấp trước khi cấp và khi kết thúc hợp đồng.

Thực thi đúng tần suất không chỉ là hoàn thành một tác vụ vào một ngày nào đó. Tổ chức cần xác định khoảng thời gian cho phép, phạm vi phải kiểm tra, chất lượng kết quả, cách xử lý trường hợp bỏ lỡ và bằng chứng chứng minh công việc đã hoàn thành.

## 2. Phân biệt tần suất, thời hạn và thời điểm kích hoạt

Ba yếu tố này thường bị gộp trong quy trình, dẫn đến việc kiểm soát không được thực hiện đúng lúc.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Tần suất (frequency) | Nhịp lặp lại của hoạt động kiểm soát | Rà soát quyền truy cập mỗi tháng |
| Thời hạn (deadline / due date) | Thời điểm muộn nhất hoạt động phải hoàn tất | Hoàn thành rà soát trước ngày làm việc thứ năm của tháng kế tiếp |
| Cửa sổ thực hiện (execution window) | Khoảng thời gian được phép thực hiện để vẫn đáp ứng mục tiêu | Đối soát nhật ký trong vòng 24 giờ sau khi kết thúc ngày |
| Sự kiện kích hoạt (trigger) | Sự kiện làm phát sinh yêu cầu kiểm soát | Rà soát quyền khi nhân viên chuyển bộ phận |
| Thời gian phản hồi (response time) | Thời gian tối đa để bắt đầu hoặc hoàn tất hành động sau khi có tín hiệu | Điều tra cảnh báo nghiêm trọng trong vòng 30 phút |
| Chu kỳ rà soát (review cycle) | Khoảng thời gian đánh giá lại thiết kế và tần suất của kiểm soát | Xem xét tần suất kiểm tra quyền mỗi năm |

Một kiểm soát có thể được thực hiện hằng tháng nhưng phải hoàn tất trước một ngày cố định. Một kiểm soát khác không có chu kỳ cố định mà phải được kích hoạt ngay khi xảy ra sự kiện. Vì vậy, thiết kế cần chỉ rõ cả nhịp lặp lại lẫn thời hạn thực hiện.

## 3. Vì sao tần suất kiểm soát quan trọng?

Tần suất ảnh hưởng trực tiếp đến khả năng phát hiện sai lệch, tốc độ phản ứng, mức phơi nhiễm và chi phí vận hành.

- **Phát hiện sớm:** kiểm tra đủ thường xuyên giúp phát hiện thay đổi bất thường trước khi hậu quả lan rộng.
- **Giảm thời gian phơi nhiễm:** kiểm soát truy cập hoặc cấu hình được rà soát đúng lúc sẽ hạn chế thời gian quyền không phù hợp tồn tại.
- **Đáp ứng nghĩa vụ:** một số yêu cầu chính sách, hợp đồng hoặc quy định đặt ra chu kỳ kiểm tra cụ thể.
- **Duy trì hiệu lực:** kiểm soát có thể suy giảm theo thời gian khi hệ thống, người dùng và mối đe dọa thay đổi.
- **Phân bổ nguồn lực:** tần suất hợp lý giúp tập trung nỗ lực vào tài sản và rủi ro quan trọng.
- **Tạo bằng chứng:** lịch và kết quả thực hiện giúp chứng minh kiểm soát được vận hành theo thiết kế.

Tần suất quá thưa có thể khiến sai lệch tồn tại lâu và làm tăng tác động. Tần suất quá dày có thể tạo chi phí, cảnh báo và công việc thủ công vượt khả năng xử lý. Mục tiêu là chọn nhịp thực hiện đủ nhanh để đáp ứng rủi ro và nghĩa vụ, đồng thời có thể duy trì ổn định.

## 4. Các kiểu tần suất kiểm soát

Tổ chức nên phân loại cách kích hoạt kiểm soát để lựa chọn lịch và cơ chế giám sát phù hợp.

| Kiểu thực hiện | Mô tả | Ví dụ |
|---|---|---|
| Liên tục (continuous) | Kiểm soát chạy thường xuyên hoặc theo thời gian thực | Chặn đăng nhập không đáp ứng chính sách, giám sát thay đổi cấu hình |
| Theo lịch (scheduled / periodic) | Thực hiện theo chu kỳ cố định | Rà soát quyền hằng tháng, kiểm tra nhà cung cấp hằng năm |
| Theo sự kiện (event-driven) | Thực hiện khi một sự kiện được ghi nhận | Thu hồi quyền khi nhân viên nghỉ việc |
| Theo giao dịch (transaction-based) | Thực hiện trên từng giao dịch hoặc từng trường hợp | Phê duyệt thay đổi đặc quyền trước khi cấp |
| Theo mẫu (sampling) | Kiểm tra một mẫu đại diện theo kỳ | Kiểm tra mẫu hồ sơ cấp quyền mỗi quý |
| Theo ngưỡng (threshold-triggered) | Thực hiện khi chỉ báo vượt mức đã đặt | Điều tra khi số lần đăng nhập thất bại vượt ngưỡng |
| Kết hợp (hybrid) | Kết hợp lịch định kỳ với sự kiện hoặc ngưỡng | Rà soát quyền hằng quý và rà soát bổ sung sau sự cố |

Kiểm soát liên tục không đồng nghĩa với việc con người phải xem từng sự kiện liên tục. Một hệ thống tự động có thể thực thi quy tắc liên tục, trong khi người vận hành kiểm tra cảnh báo theo SLA. Thiết kế cần tách tần suất của cơ chế kỹ thuật, tần suất giám sát và thời hạn xử lý cảnh báo.

## 5. Chọn tần suất dựa trên rủi ro

Không nên chọn tần suất chỉ vì một đơn vị quen làm hằng tháng hoặc vì một mẫu biểu có sẵn. Tần suất cần phản ánh rủi ro mà kiểm soát được giao nhiệm vụ xử lý.

Các yếu tố cần xem xét:

1. **Mức độ trọng yếu của tài sản:** hệ thống và dữ liệu trọng yếu thường cần kiểm soát thường xuyên hơn.
2. **Khả năng và tốc độ thay đổi:** quyền truy cập, cấu hình và dữ liệu thay đổi nhanh cần cơ chế phát hiện phù hợp.
3. **Mức độ đe dọa:** môi trường có nguy cơ bị tấn công cao có thể cần giám sát liên tục hoặc kiểm tra thường xuyên.
4. **Tác động nếu kiểm soát thất bại:** rủi ro ảnh hưởng khách hàng, nghĩa vụ hoặc hoạt động thiết yếu cần thời gian phát hiện ngắn.
5. **Hiệu lực kiểm soát khác:** có kiểm soát tự động hoặc kiểm soát bù đắp nào làm giảm nhu cầu kiểm tra thủ công không?
6. **Yêu cầu bắt buộc:** chính sách, hợp đồng hoặc quy định có thể đặt tần suất tối thiểu.
7. **Khả năng vận hành:** nhân sự, công cụ, nguồn dữ liệu và thời gian có đủ để duy trì lịch không?
8. **Lịch sử sai lệch và sự cố:** lỗi lặp lại hoặc phát hiện kiểm toán có thể yêu cầu tăng tần suất.
9. **Độ trễ phát hiện có thể chấp nhận:** tổ chức có thể chịu bao lâu trước khi biết kiểm soát đã thất bại?
10. **Phụ thuộc và cửa sổ nghiệp vụ:** hoạt động có thể chỉ thực hiện được trong khung bảo trì hoặc sau khi dữ liệu hoàn tất.

Một nguyên tắc hữu ích là tần suất phải đủ để giữ thời gian phơi nhiễm trong giới hạn chấp nhận. Nếu một quyền truy cập trái phép có thể gây thiệt hại lớn chỉ trong vài giờ, kiểm tra quyền mỗi quý sẽ không đủ để phát hiện thay đổi phát sinh giữa hai kỳ.

## 6. Xác định tần suất theo mục tiêu kiểm soát

Bắt đầu bằng câu hỏi kiểm soát cần đạt kết quả gì, sau đó xác định khi nào cần thực hiện để đạt mục tiêu đó.

| Mục tiêu kiểm soát | Cách thiết kế tần suất | Ví dụ |
|---|---|---|
| Ngăn hành động trái phép | Trước hoặc tại thời điểm hành động | Phê duyệt trước khi cấp quyền quản trị |
| Phát hiện thay đổi bất thường | Liên tục hoặc theo khoảng thời gian ngắn | Cảnh báo khi thay đổi nhóm đặc quyền |
| Xác nhận quyền còn phù hợp | Theo chu kỳ và khi có thay đổi nhân sự | Rà soát quyền hằng quý và khi chuyển vị trí |
| Duy trì khả năng khôi phục | Kiểm tra thường xuyên và thử nghiệm định kỳ | Kiểm tra job sao lưu hằng ngày, thử khôi phục hằng quý |
| Đáp ứng yêu cầu nhà cung cấp | Trước hợp đồng, theo kỳ và khi có thay đổi | Đánh giá nhà cung cấp hằng năm và trước gia hạn |
| Bảo đảm cấu hình an toàn | Liên tục phát hiện lệch chuẩn và rà soát định kỳ | Quét cấu hình mỗi ngày, đánh giá baseline mỗi quý |
| Xử lý lỗ hổng | Theo mức nghiêm trọng và thời hạn khắc phục | Theo dõi hằng ngày lỗ hổng nghiêm trọng quá hạn |

Tần suất phải gắn với phạm vi. Ví dụ, “rà soát quyền hằng quý” cần nói rõ rà soát toàn bộ tài khoản hay chỉ tài khoản đặc quyền, tài khoản dịch vụ, nhà cung cấp hoặc một nhóm hệ thống. Nếu phạm vi không rõ, tổ chức có thể hoàn thành lịch nhưng bỏ sót phần quan trọng.

## 7. Thiết kế lịch kiểm soát có thể thực hiện

Một lịch kiểm soát tốt cần chuyển tần suất thành các mốc vận hành cụ thể.

Mỗi lịch nên xác định:

- Mã kiểm soát và mục tiêu.
- Tài sản, hệ thống, dữ liệu hoặc đơn vị thuộc phạm vi.
- Tần suất và sự kiện kích hoạt.
- Ngày bắt đầu chu kỳ và quy tắc tính kỳ.
- Cửa sổ thực hiện và hạn hoàn tất.
- Ngày nghỉ, cuối tuần và lịch bảo trì được áp dụng thế nào.
- Múi giờ chuẩn và cách xử lý hệ thống chạy ở nhiều khu vực.
- Người thực hiện, người kiểm tra và người phê duyệt.
- Nguồn dữ liệu và công cụ sử dụng.
- Tiêu chí đạt, tiêu chí sai lệch và hành động khi thất bại.
- Bằng chứng cần lưu và thời hạn lưu giữ.

Ví dụ, một kiểm soát rà soát quyền hằng tháng có thể quy định:
- Chu kỳ tính từ ngày đầu đến ngày cuối tháng.
- Danh sách tài khoản được trích xuất vào ngày làm việc đầu tiên của tháng sau.
- Chủ sở hữu hệ thống hoàn thành rà soát trong ba ngày làm việc.
- Quyền không còn cần thiết được thu hồi theo thời hạn đã xác định.
- Người kiểm tra xác nhận danh sách, quyết định và bằng chứng thu hồi.
- Hồ sơ được lưu cùng mã kiểm soát và kỳ rà soát.

Lịch cần có quy tắc khi dữ liệu nguồn chưa sẵn sàng, người thực hiện nghỉ, hệ thống ngừng hoạt động hoặc ngày đến hạn rơi vào ngày nghỉ. Không nên tự động dời hạn mà không có quy định và dấu vết.

## 8. Thực thi đúng tần suất với kiểm soát liên tục

Kiểm soát liên tục thường dựa trên công cụ tự động, nhưng vẫn cần quản trị lịch vận hành và giám sát.

Ví dụ:
- Hệ thống IAM tự động áp dụng chính sách mật khẩu và MFA tại thời điểm đăng nhập.
- Công cụ giám sát phát hiện thay đổi cấu hình trái phép theo thời gian thực.
- Hệ thống DLP kiểm tra luồng dữ liệu khi có hành vi truyền dữ liệu.
- Công cụ quản lý điểm cuối đánh giá trạng thái bảo vệ theo chu kỳ ngắn.
- SIEM phân tích sự kiện liên tục và tạo cảnh báo theo quy tắc.

Khi thiết kế kiểm soát liên tục, cần xác định:
- Tần suất thu thập dữ liệu và độ trễ tối đa.
- Hệ thống có hoạt động khi nguồn telemetry bị mất không?
- Quy tắc có được cập nhật và kiểm thử định kỳ không?
- Ai nhận cảnh báo và thời hạn xử lý là bao lâu?
- Cảnh báo trùng lặp hoặc sai được xử lý thế nào?
- Có cơ chế phát hiện chính công cụ giám sát bị dừng hoặc cấu hình sai không?
- Nhật ký có được đồng bộ thời gian và bảo vệ khỏi sửa đổi không?

Nếu công cụ không gửi dữ liệu, trạng thái “không có cảnh báo” không chứng minh rằng không có sự kiện. Cần có kiểm soát về tính sẵn sàng của nguồn dữ liệu, heartbeat, hàng đợi sự kiện và cảnh báo khi telemetry bị gián đoạn.

## 9. Thực thi đúng tần suất với kiểm soát định kỳ

Kiểm soát định kỳ thường cần phối hợp giữa người thực hiện, dữ liệu đầu vào và người xác nhận.

Một chu kỳ vận hành nên có các bước:

1. **Lập lịch:** tạo nhiệm vụ theo kỳ, gán người phụ trách và hạn hoàn thành.
2. **Chuẩn bị dữ liệu:** trích xuất danh sách hoặc báo cáo từ nguồn chính thức.
3. **Xác nhận phạm vi:** kiểm tra dữ liệu có đủ tài sản, tài khoản, giao dịch hoặc đơn vị cần rà soát.
4. **Thực hiện:** áp dụng thủ tục kiểm soát theo hướng dẫn.
5. **Ghi kết quả:** đánh dấu đạt, không đạt, ngoại lệ hoặc chưa thể kết luận.
6. **Xử lý sai lệch:** tạo hành động khắc phục, gán owner và thời hạn.
7. **Kiểm tra:** người được phân công xác nhận kết quả và bằng chứng.
8. **Lưu hồ sơ:** lưu theo mã kiểm soát, kỳ và phiên bản.
9. **Theo dõi:** kiểm tra hành động đến hạn và đưa kết quả vào báo cáo.

Không nên xem việc gửi email nhắc lịch là bằng chứng kiểm soát đã được thực hiện. Bằng chứng phải thể hiện thủ tục thực tế, dữ liệu được kiểm tra, kết quả và sai lệch phát hiện.

## 10. Thực thi kiểm soát theo sự kiện

Một số hoạt động cần được thực hiện ngay khi có sự kiện, không thể chờ đến kỳ định kỳ tiếp theo.

| Sự kiện | Kiểm soát cần kích hoạt | Thời điểm |
|---|---|---|
| Nhân viên mới vào làm | Cấp quyền theo vai trò và phê duyệt | Trước khi truy cập tài nguyên |
| Nhân viên chuyển vị trí | Rà soát, thay đổi hoặc thu hồi quyền cũ | Khi thay đổi có hiệu lực |
| Nhân viên nghỉ việc | Thu hồi quyền và thiết bị | Theo thời điểm chấm dứt được quy định |
| Thay đổi cấu hình trọng yếu | Đánh giá, phê duyệt và kiểm tra sau thay đổi | Trước và sau khi triển khai |
| Nhà cung cấp bắt đầu hoặc kết thúc dịch vụ | Thẩm định, cấp quyền, thu hồi quyền và xử lý dữ liệu | Trước khi bắt đầu và khi kết thúc |
| Phát hiện cảnh báo nghiêm trọng | Điều tra, phân loại và ứng phó | Theo SLA của mức độ cảnh báo |
| Sự cố an toàn thông tin | Bảo toàn bằng chứng, cô lập và đánh giá tác động | Ngay khi quy trình ứng phó được kích hoạt |
| Thay đổi pháp lý hoặc hợp đồng | Rà soát yêu cầu và kiểm soát liên quan | Trong thời hạn chuyển đổi áp dụng |

Kiểm soát theo sự kiện cần có nguồn kích hoạt đáng tin cậy. Ví dụ, quy trình thu hồi quyền khi nhân viên nghỉ việc phụ thuộc vào dữ liệu nhân sự chính xác và tích hợp giữa HR, IAM và bộ phận vận hành. Nếu nguồn sự kiện đến trễ, kiểm soát có thể được thực hiện đúng theo dữ liệu nhận được nhưng vẫn không đáp ứng mục tiêu bảo vệ.

## 11. Xử lý trường hợp bỏ lỡ hoặc thực hiện trễ

Một kiểm soát bị bỏ lỡ là dấu hiệu cần đánh giá, không nên chỉ đánh dấu hoàn thành muộn rồi bỏ qua.

Khi phát hiện một kỳ kiểm soát chưa được thực hiện, cần:
1. Xác định kỳ, phạm vi và thời điểm kiểm soát đáng lẽ phải hoàn tất.
2. Ghi nhận nguyên nhân: thiếu người, dữ liệu lỗi, công cụ ngừng, phụ thuộc nhà cung cấp hoặc lịch không khả thi.
3. Đánh giá khoảng thời gian tài sản đã không được kiểm tra.
4. Xác định có cần thực hiện bù ngay hay không.
5. Đánh giá rủi ro phát sinh trong khoảng thời gian bỏ lỡ.
6. Thông báo và nâng cấp theo mức độ ảnh hưởng.
7. Tạo hành động khắc phục nguyên nhân gốc.
8. Lưu dấu vết kỳ bị bỏ lỡ, quyết định và kết quả xử lý.

Không nên tạo bằng chứng hồi tố như thể kiểm soát đã diễn ra đúng lịch. Nếu có thực hiện bù sau hạn, phải ghi ngày thực tế, lý do trễ và kết quả. Việc này giúp báo cáo phản ánh đúng hiệu lực vận hành.

### 11.1. Khi nào cần thực hiện bù?

Thực hiện bù có thể phù hợp khi hoạt động vẫn còn giá trị và có thể giảm rủi ro của khoảng thời gian bỏ lỡ. Tuy nhiên, việc bù không xóa được sự kiện kiểm soát đã không đúng hạn.

Ví dụ, nếu rà soát quyền truy cập tháng trước bị bỏ lỡ, tổ chức có thể thực hiện rà soát ngay, kiểm tra nhật ký thay đổi trong khoảng thời gian đó và thu hồi quyền không phù hợp. Hồ sơ vẫn phải ghi nhận kỳ trước bị trễ và đánh giá tác động.

### 11.2. Khi nào phải nâng cấp?

Cần nâng cấp nếu kiểm soát bị bỏ lỡ liên quan đến:
- Tài sản hoặc dữ liệu trọng yếu.
- Nghĩa vụ pháp lý hoặc hợp đồng.
- Lỗ hổng nghiêm trọng hoặc dấu hiệu xâm nhập.
- Quyền truy cập đặc quyền.
- Kiểm soát có vai trò ngăn chặn hoặc phát hiện sự cố nghiêm trọng.
- Việc bỏ lỡ lặp lại hoặc không có nguồn lực để thực hiện bù.

## 12. Kiểm soát nhiều kỳ và nguyên tắc tính chu kỳ

Các cụm từ như “hằng tháng”, “mỗi quý” hoặc “mỗi 90 ngày” có thể dẫn đến cách tính khác nhau nếu không được định nghĩa.

| Cách mô tả | Điểm cần làm rõ |
|---|---|
| Hằng tháng | Ngày cố định trong tháng, ngày làm việc thứ N hay khoảng thời gian kể từ lần thực hiện trước? |
| Hằng quý | Theo quý lịch, quý tài chính hay mỗi ba tháng kể từ ngày bắt đầu? |
| Mỗi 90 ngày | Tính theo ngày lịch hay ngày làm việc? Cách xử lý năm nhuận và thay đổi múi giờ? |
| Hằng năm | Theo năm dương lịch, năm tài chính hay 12 tháng từ lần thực hiện trước? |
| Liên tục | Độ trễ thu thập và xử lý tối đa là bao nhiêu? Có khoảng gián đoạn cho phép không? |
| Theo sự kiện | Nguồn sự kiện, thời điểm bắt đầu tính SLA và trường hợp sự kiện đến trễ là gì? |

Tổ chức cần chọn một quy tắc nhất quán và áp dụng trong lịch, báo cáo, công cụ tự động. Nếu chính sách yêu cầu “mỗi 90 ngày”, không nên tự diễn giải thành “một lần mỗi quý” vì hai cách có thể tạo khoảng cách thời gian khác nhau.

Cần lưu ngày thực hiện gần nhất, ngày đến hạn kế tiếp và số ngày từ lần thực hiện gần nhất. Khi một kỳ bị bỏ lỡ, không nên tự động đặt lại chu kỳ từ ngày hoàn thành muộn nếu điều đó tạo khoảng cách dài hơn dự kiến; quy tắc lập lịch lại phải được xác định.

## 13. Lựa chọn tần suất cho một số miền kiểm soát

Các tần suất trong bảng chỉ là ví dụ để thiết kế. Tổ chức phải điều chỉnh theo chính sách, nghĩa vụ áp dụng, mức trọng yếu, dữ liệu và năng lực vận hành.

| Miền kiểm soát | Tần suất hoặc trigger tham khảo | Lý do |
|---|---|---|
| Tài khoản đặc quyền | Kiểm soát cấp quyền theo từng yêu cầu; rà soát định kỳ hằng tháng hoặc hằng quý | Quyền cao có thể gây tác động lớn |
| Tài khoản người dùng thông thường | Theo sự kiện nhân sự và rà soát định kỳ theo mức rủi ro | Quyền thay đổi theo vai trò và nhu cầu |
| Nhật ký hệ thống trọng yếu | Thu thập liên tục; rà soát cảnh báo theo SLA | Cần phát hiện nhanh sự kiện bất thường |
| Sao lưu | Chạy theo lịch phù hợp với RPO; kiểm tra kết quả mỗi lần; thử khôi phục định kỳ | Bảo đảm dữ liệu có thể phục hồi |
| Lỗ hổng | Quét định kỳ và sau thay đổi; theo dõi khắc phục theo mức nghiêm trọng | Bề mặt tấn công thay đổi thường xuyên |
| Cấu hình an toàn | Phát hiện lệch chuẩn tự động; rà soát baseline định kỳ | Hạn chế cấu hình không an toàn tồn tại |
| Nhà cung cấp trọng yếu | Thẩm định trước hợp đồng; giám sát liên tục theo SLA; rà soát định kỳ và trước gia hạn | Rủi ro bên thứ ba thay đổi theo dịch vụ |
| Đào tạo nhận thức | Khi tuyển dụng, định kỳ và khi thay đổi vai trò hoặc mối đe dọa | Duy trì hiểu biết và hành vi phù hợp |
| Kế hoạch ứng phó sự cố | Rà soát định kỳ, sau sự cố và sau thay đổi lớn | Bảo đảm quy trình còn phù hợp |
| Khôi phục thảm họa | Kiểm tra kỹ thuật định kỳ và diễn tập theo kế hoạch | Xác nhận năng lực phục hồi thực tế |

Không nên sao chép các ví dụ thành quy định cứng mà không đánh giá bối cảnh. Một hệ thống giao dịch có mức thay đổi và tác động cao có thể cần rà soát thường xuyên hơn một hệ thống nội bộ ít thay đổi.

## 14. Phân công vai trò trong vận hành kiểm soát

Tần suất chỉ thực hiện được khi trách nhiệm được phân định rõ.

| Vai trò | Trách nhiệm |
|---|---|
| Control owner — chủ sở hữu kiểm soát | Định nghĩa mục tiêu, phạm vi, tần suất, tiêu chí đạt và bằng chứng; theo dõi hiệu lực tổng thể |
| Control operator — người thực hiện | Thực hiện hoạt động đúng lịch hoặc trigger, ghi kết quả và báo sai lệch |
| Reviewer — người kiểm tra | Kiểm tra tính đầy đủ, chính xác và bằng chứng của lần thực hiện |
| Approver — người phê duyệt | Phê duyệt kết quả hoặc ngoại lệ trong phạm vi thẩm quyền |
| Asset / system owner | Cung cấp thông tin tài sản, phạm vi và phụ thuộc |
| Risk owner | Đánh giá tác động khi kiểm soát bị bỏ lỡ hoặc thất bại, quyết định xử lý rủi ro trong thẩm quyền |
| GRC / control assurance | Theo dõi lịch, tổng hợp chỉ số, kiểm tra chất lượng hồ sơ và báo cáo |
| IT / Security Operations | Duy trì công cụ, nguồn dữ liệu, lịch tự động và xử lý lỗi kỹ thuật |
| Quản lý đơn vị | Bảo đảm nguồn lực, giải quyết phụ thuộc và xử lý việc quá hạn |
| Kiểm toán nội bộ | Đánh giá độc lập thiết kế và vận hành kiểm soát theo phạm vi |

Người thực hiện không nhất thiết là chủ sở hữu kiểm soát. Tách vai trò giúp tránh tình trạng một người vừa thực hiện, tự xác nhận và tự kết luận kiểm soát hiệu quả mà không có kiểm tra phù hợp.

## 15. Bằng chứng cho mỗi lần thực hiện

Bằng chứng cần chứng minh kiểm soát đã được thực hiện đúng kỳ, đúng phạm vi và theo đúng thủ tục. Một dấu tick hoặc trạng thái “Completed” đơn lẻ thường không đủ.

Một bản ghi thực hiện nên có:

| Trường | Nội dung |
|---|---|
| Control ID | Mã kiểm soát ổn định |
| Execution ID | Mã duy nhất của lần thực hiện |
| Kỳ kiểm soát | Tháng, quý, ngày hoặc trigger cụ thể |
| Phạm vi | Tài sản, hệ thống, tài khoản, giao dịch hoặc đơn vị được kiểm tra |
| Thời điểm | Thời gian bắt đầu và hoàn tất, múi giờ |
| Người thực hiện | Người hoặc tài khoản dịch vụ đã thực hiện |
| Thủ tục | Các bước hoặc quy tắc đã áp dụng |
| Nguồn dữ liệu | Báo cáo, hệ thống hoặc tập dữ liệu đầu vào |
| Kết quả | Đạt, không đạt, ngoại lệ, không áp dụng hoặc chưa thể kết luận |
| Sai lệch | Mô tả phát hiện, mức độ và liên kết ticket |
| Người kiểm tra | Người xác nhận độc lập hoặc theo phân quyền |
| Bằng chứng | Nhật ký, báo cáo, ảnh chụp, truy vấn hoặc biên bản |
| Hành động tiếp theo | Owner, thời hạn và trạng thái khắc phục |

Bằng chứng cần có nguồn gốc, dấu thời gian, phạm vi và quyền truy cập phù hợp. Với bằng chứng tự động, cần giữ thông tin về phiên bản quy tắc, job, cấu hình hoặc truy vấn đã tạo ra kết quả.

## 16. Kiểm tra chất lượng thực thi

Hoàn thành đúng lịch chưa chắc đã đạt mục tiêu kiểm soát. Cần kiểm tra cả chất lượng thực hiện.

Một lần thực thi có thể được đánh giá theo các tiêu chí:
- Đúng kỳ và đúng cửa sổ thời gian.
- Đủ phạm vi, không bỏ sót tài sản hoặc đối tượng.
- Dữ liệu đầu vào đầy đủ và có nguồn rõ ràng.
- Thủ tục được thực hiện đúng phiên bản.
- Kết quả được đánh giá theo tiêu chí đã phê duyệt.
- Sai lệch được ghi nhận và chuyển xử lý.
- Bằng chứng có thể truy xuất và không bị sửa đổi trái phép.
- Người kiểm tra có đủ thẩm quyền và tính độc lập phù hợp.

Nếu danh sách tài khoản dùng để rà soát thiếu tài khoản dịch vụ hoặc tài khoản nhà cung cấp, lần rà soát có thể đúng lịch nhưng phạm vi không đầy đủ. Nếu job sao lưu chạy thành công nhưng không kiểm tra khả năng khôi phục, tổ chức chưa chứng minh được dữ liệu có thể sử dụng khi cần.

## 17. Tự động hóa lịch và giám sát thực thi

Hệ thống quản lý kiểm soát có thể tự động tạo nhiệm vụ, gửi nhắc nhở, thu thập kết quả và cảnh báo quá hạn. Tự động hóa giúp giảm bỏ sót nhưng cũng tạo ra rủi ro nếu lịch hoặc dữ liệu cấu hình sai.

Các năng lực nên xem xét:
- Tạo lịch dựa trên tần suất và ngày bắt đầu.
- Tự động gán người thực hiện theo vai trò.
- Nhắc trước hạn và nâng cấp khi quá hạn.
- Tạo nhiệm vụ theo sự kiện từ HR, IAM, CMDB hoặc hệ thống thay đổi.
- Thu thập kết quả từ API, SIEM, IAM, EDR, backup hoặc nền tảng khác.
- Phát hiện job không chạy, chạy thất bại hoặc thiếu dữ liệu.
- Ghi lịch sử thay đổi lịch, owner và tiêu chí.
- Tạo báo cáo theo Control ID, kỳ, đơn vị và mức rủi ro.

Cần kiểm tra chính cơ chế tự động:
- Đồng bộ thời gian và múi giờ.
- Xử lý ngày nghỉ và lịch tài chính.
- Phát hiện job bị tắt hoặc bị thay đổi.
- Kiểm soát quyền quản trị lịch và quy tắc.
- Lưu log thực thi và kết quả.
- Cơ chế chạy lại có tránh tạo bản ghi trùng không?
- Khi tích hợp bị gián đoạn, ai chịu trách nhiệm và xử lý trong bao lâu?

Không nên xem trạng thái thành công của một job là bằng chứng duy nhất. Cần xác minh dữ liệu đầu vào, kết quả và cảnh báo lỗi để chứng minh kiểm soát thực sự đạt mục tiêu.

## 18. Quản lý ngoại lệ về tần suất

Có thể có trường hợp kiểm soát không thể thực hiện đúng lịch do hệ thống ngừng, thiếu dữ liệu, người phụ trách vắng mặt hoặc phụ thuộc bên ngoài. Mọi sai khác so với tần suất được duyệt cần được quản lý.

Hồ sơ ngoại lệ nên ghi:
- Control ID và kỳ bị ảnh hưởng.
- Tần suất hoặc thời hạn ban đầu.
- Lý do không thể thực hiện.
- Phạm vi và thời gian bị ảnh hưởng.
- Rủi ro phát sinh khi bỏ lỡ.
- Biện pháp bù đắp.
- Người chịu trách nhiệm và người phê duyệt.
- Thời hạn khôi phục lịch chuẩn.
- Bằng chứng và ngày rà soát.

Ngoại lệ không nên được dùng để hợp thức hóa việc bỏ qua kiểm soát lặp đi lặp lại. Nếu lịch không khả thi, control owner cần xem lại thiết kế, nguồn lực hoặc cơ chế tự động hóa. Nếu việc thay đổi tần suất làm tăng rủi ro hoặc vi phạm yêu cầu bắt buộc, cần trình đúng cấp có thẩm quyền.

## 19. Ví dụ: rà soát tài khoản đặc quyền hằng tháng

Một doanh nghiệp có hệ thống thanh toán và cơ sở dữ liệu khách hàng được phân loại trọng yếu. Các tài khoản đặc quyền có thể thay đổi khi nhân viên chuyển nhóm, nhà cung cấp hỗ trợ hoặc dự án triển khai mới.

**Mục tiêu kiểm soát**

Bảo đảm chỉ tài khoản có nhu cầu và phê duyệt hợp lệ mới duy trì quyền đặc quyền; quyền không còn cần thiết được thu hồi kịp thời.

**Thiết kế tần suất**

- Cấp quyền: theo từng yêu cầu, phải được phê duyệt trước khi cấp.
- Thu hồi quyền: theo sự kiện nhân sự hoặc kết thúc hợp đồng.
- Rà soát định kỳ: hằng tháng đối với tài khoản đặc quyền trên hệ thống trọng yếu.
- Giám sát đăng nhập: liên tục, cảnh báo theo quy tắc đã duyệt.

**Quy trình thực hiện hằng tháng**

1. Nhóm IAM trích xuất danh sách tài khoản đặc quyền từ nguồn chính thức.
2. Control operator đối chiếu với danh sách nhân sự, nhà cung cấp và hệ thống thuộc phạm vi.
3. Asset owner hoặc người được ủy quyền xác nhận từng tài khoản còn cần thiết.
4. Tài khoản không có căn cứ hoặc không còn cần thiết được tạo yêu cầu thu hồi.
5. Nhóm IAM thực hiện thu hồi và lưu nhật ký.
6. Reviewer kiểm tra mẫu hoặc toàn bộ trường hợp theo tiêu chí đã thiết kế.
7. Control owner xác nhận kết quả, sai lệch và hành động còn mở.
8. Hồ sơ kỳ được lưu với ngày thực hiện, người tham gia và bằng chứng.

**Xử lý khi trễ**

Nếu người xác nhận vắng mặt, hồ sơ cần được chuyển cho người thay thế đã được ủy quyền. Nếu dữ liệu IAM không đầy đủ, cần ghi nhận phạm vi chưa kiểm tra, đánh giá rủi ro và nâng cấp khi liên quan tài khoản trọng yếu. Không được đánh dấu hoàn tất khi chưa xác minh danh sách.

**Bằng chứng**

Lưu danh sách tài khoản có dấu thời gian, kết quả xác nhận, ticket thu hồi, nhật ký IAM, bằng chứng kiểm tra và phê duyệt. Báo cáo cần thể hiện số tài khoản thuộc phạm vi, số đã rà soát, số chưa xác định owner và số quyền bị thu hồi.

Ví dụ này cho thấy kiểm soát định kỳ hằng tháng phải kết hợp với kiểm soát theo sự kiện và giám sát liên tục. Chu kỳ tháng không thay thế việc thu hồi quyền ngay khi nhân viên nghỉ việc.

## 20. Chỉ số đánh giá việc thực thi đúng tần suất

Chỉ số cần phản ánh cả tính đúng hạn, độ bao phủ, chất lượng và kết quả xử lý.

| Chỉ số | Cách đo tham khảo | Ý nghĩa |
|---|---|---|
| Tỷ lệ thực hiện đúng hạn | Số lần hoàn tất trong cửa sổ / tổng lần đến hạn trong kỳ | Đo tuân thủ lịch |
| Tỷ lệ bỏ lỡ | Số lần không thực hiện / tổng lần đến hạn | Phát hiện kiểm soát bị gián đoạn |
| Tỷ lệ bao phủ phạm vi | Số đối tượng đã kiểm tra / tổng đối tượng thuộc phạm vi | Đo mức đầy đủ |
| Tỷ lệ thực hiện có bằng chứng | Số lần có bằng chứng đạt yêu cầu / tổng lần được báo hoàn tất | Đo khả năng kiểm chứng |
| Tỷ lệ phát hiện sai lệch | Số lần phát hiện sai lệch / tổng lần thực hiện | Theo dõi kết quả kiểm soát; cần phân tích theo bối cảnh |
| Thời gian xử lý sai lệch | Thời gian từ phát hiện đến khi khắc phục hoặc có quyết định | Đo tốc độ xử lý |
| Tỷ lệ job tự động thành công | Số lần chạy thành công và được xác minh / tổng lần dự kiến | Đo độ tin cậy tự động hóa |
| Tỷ lệ ngoại lệ tần suất | Số kỳ được miễn hoặc dời lịch / tổng kỳ đến hạn | Theo dõi sai khác khỏi thiết kế |
| Tỷ lệ tái diễn | Số sai lệch lặp lại cùng nguyên nhân / tổng sai lệch | Đánh giá hiệu quả khắc phục nguyên nhân gốc |
| Độ trễ phát hiện | Thời gian từ khi sai lệch phát sinh đến khi được phát hiện | Đánh giá mức phơi nhiễm do chu kỳ kiểm soát |

Cần định nghĩa mẫu số, nguồn dữ liệu, kỳ đo và cách xử lý trường hợp chưa đến hạn. Tỷ lệ hoàn thành cao không nhất thiết chứng minh kiểm soát hiệu quả nếu phạm vi bị thiếu hoặc kết quả không được xác minh. Tỷ lệ phát hiện sai lệch cao có thể cho thấy kiểm soát đang phát hiện tốt, hoặc môi trường có nhiều vấn đề; cần xem xét cùng mức độ và xu hướng.

## 21. Rà soát và điều chỉnh tần suất

Tần suất cần được xem xét lại khi điều kiện vận hành thay đổi. Không nên giữ lịch cũ chỉ vì nó đã được dùng trong nhiều năm.

Các sự kiện kích hoạt rà soát:
- Tài sản được nâng hoặc hạ mức trọng yếu.
- Có sự cố, phát hiện kiểm toán hoặc vi phạm lặp lại.
- Tần suất bỏ lỡ tăng hoặc nguồn lực không đủ.
- Công nghệ hoặc công cụ tự động thay đổi.
- Mối đe dọa hoặc tốc độ khai thác thay đổi.
- Có yêu cầu mới từ pháp luật, khách hàng hoặc hợp đồng.
- Quy trình nghiệp vụ hoặc nhà cung cấp thay đổi.
- Kiểm soát khác được bổ sung hoặc loại bỏ.
- Dữ liệu cho thấy tần suất hiện tại không phát hiện sai lệch đủ sớm.

Khi tăng hoặc giảm tần suất, cần:
1. Mô tả vấn đề và bằng chứng dẫn đến đề xuất.
2. Đánh giá tác động đến khả năng phát hiện và thời gian phơi nhiễm.
3. Kiểm tra yêu cầu bắt buộc và khẩu vị rủi ro.
4. Xác định chi phí, nguồn lực và khả năng tự động hóa.
5. Trình phê duyệt đúng thẩm quyền.
6. Cập nhật tài liệu kiểm soát, lịch và hệ thống.
7. Thông báo cho người thực hiện và người kiểm tra.
8. Theo dõi kết quả sau thay đổi để xác nhận tần suất mới phù hợp.

Không được giảm tần suất chỉ để làm giảm khối lượng công việc nếu chưa đánh giá tác động. Cũng không nên tăng tần suất mà không xác định ai xử lý kết quả, vì điều đó có thể tạo ra lượng cảnh báo và hồ sơ tồn đọng lớn hơn.

## 22. Những lỗi thường gặp

- **Chỉ ghi “định kỳ” mà không xác định chu kỳ:** người thực hiện không biết ngày hoặc cửa sổ cần hoàn tất.
- **Không phân biệt tần suất và thời hạn:** hoạt động được thực hiện mỗi tháng nhưng không có hạn hoàn thành rõ.
- **Chọn tần suất theo thói quen:** bỏ qua mức trọng yếu và tốc độ thay đổi của rủi ro.
- **Dùng lịch định kỳ cho sự kiện cần xử lý ngay:** quyền không phù hợp hoặc sự cố tồn tại đến kỳ rà soát tiếp theo.
- **Không xác định phạm vi:** hoàn thành lịch nhưng bỏ sót tài khoản, hệ thống hoặc nhà cung cấp.
- **Coi job thành công là kiểm soát hiệu quả:** không xác minh dữ liệu đầu vào và kết quả.
- **Không phát hiện job bị dừng:** không có heartbeat hoặc giám sát nguồn telemetry.
- **Đánh dấu hoàn tất hồi tố:** làm sai lệch lịch sử và báo cáo tuân thủ.
- **Gia hạn lịch mà không có phê duyệt:** tạo khoảng thời gian kiểm soát không được thực hiện theo thiết kế.
- **Không xử lý kỳ bị bỏ lỡ:** sai lệch tiếp tục tồn tại mà không đánh giá rủi ro.
- **Không xem xét múi giờ và ngày nghỉ:** lịch tự động chạy sai thời điểm hoặc bỏ sót cửa sổ.
- **Không rà soát tần suất:** thiết kế không còn phù hợp với môi trường và mối đe dọa hiện tại.
- **Chỉ đo đúng hạn:** bỏ qua chất lượng, độ bao phủ và hiệu lực của kiểm soát.

## 23. Tự kiểm tra thiết kế và vận hành tần suất

Khi thiết kế hoặc rà soát một kiểm soát, hãy kiểm tra:

1. Mục tiêu kiểm soát và rủi ro được xử lý có được xác định rõ không?
2. Tần suất là liên tục, định kỳ, theo sự kiện, theo giao dịch hay theo ngưỡng?
3. Ngày đến hạn, cửa sổ thực hiện, múi giờ và quy tắc ngày nghỉ có rõ không?
4. Phạm vi tài sản, dữ liệu, tài khoản hoặc giao dịch có đầy đủ không?
5. Tần suất có phù hợp với mức trọng yếu, tốc độ thay đổi và tác động nếu bỏ lỡ không?
6. Có người thực hiện, người kiểm tra và người chịu trách nhiệm rõ ràng không?
7. Nguồn dữ liệu và công cụ có được giám sát về tính đầy đủ và sẵn sàng không?
8. Kết quả có tiêu chí đạt, sai lệch và hành động tiếp theo không?
9. Trường hợp bỏ lỡ hoặc trễ hạn có quy trình ghi nhận, đánh giá rủi ro và nâng cấp không?
10. Bằng chứng có chứng minh đúng kỳ, đúng phạm vi và chất lượng thực hiện không?
11. Chỉ số có đo cả đúng hạn, độ bao phủ, chất lượng và độ trễ phát hiện không?
12. Có sự kiện và chu kỳ rà soát để điều chỉnh tần suất khi bối cảnh thay đổi không?

Thực thi đúng tần suất giúp kiểm soát hoạt động ổn định và phù hợp với nhịp thay đổi của rủi ro. Khi lịch được xác định rõ, trách nhiệm được giao, phạm vi được kiểm tra, kết quả được xác minh và kỳ bỏ lỡ được xử lý minh bạch, tổ chức có thể duy trì hiệu lực kiểm soát, giảm thời gian phơi nhiễm và chứng minh việc vận hành theo đúng thiết kế.
