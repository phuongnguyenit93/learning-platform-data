# Evidence-based governance

## Governance dựa trên bằng chứng là gì?

Trong module `SECURITY_GOVERNANCE_RISK`, governance dựa trên bằng chứng (evidence-based governance) là cách tổ chức sử dụng thông tin có thể kiểm chứng để định hướng, đánh giá và giám sát các quyết định về rủi ro an toàn thông tin. Bằng chứng giúp trả lời những câu hỏi thực tế: tài sản nào đang được bảo vệ, rủi ro có vượt khẩu vị hay không, kiểm soát có hoạt động như thiết kế, hành động xử lý có đạt kết quả và rủi ro còn lại có được người có thẩm quyền chấp nhận hay không.

Một quyết định governance có chất lượng cần liên kết mục tiêu, dữ liệu, phân tích, người có thẩm quyền và hành động tiếp theo. Chẳng hạn, báo cáo nói rằng “quyền truy cập đặc quyền đã được rà soát” chưa đủ để kết luận rủi ro truy cập đã giảm. Người ra quyết định cần biết phạm vi tài khoản nào được rà soát, danh sách lấy từ đâu, ai thực hiện, thời điểm nào, ngoại lệ nào được phát hiện, ngoại lệ được xử lý ra sao và bằng chứng nào xác nhận kết quả.

Evidence-based governance không có nghĩa mọi quyết định đều phải dựa vào một con số duy nhất. Rủi ro an toàn thông tin thường có yếu tố bất định, dữ liệu không đầy đủ và tác động khó định lượng. Bằng chứng định lượng như log, số liệu cấu hình hoặc thời gian xử lý có thể kết hợp với bằng chứng định tính như phân tích kịch bản, phỏng vấn chủ sở hữu, kết quả diễn tập và đánh giá chuyên môn. Điều quan trọng là làm rõ căn cứ, giả định, giới hạn và mức độ tin cậy của từng kết luận.

## 1. Phân biệt bằng chứng, ý kiến và chỉ số

Các loại thông tin thường xuất hiện trong báo cáo quản trị có giá trị khác nhau:

- **Ý kiến hoặc nhận định:** cách một cá nhân hay nhóm nhìn nhận tình hình. Ý kiến có thể hữu ích để phát hiện vấn đề, nhưng cần được xác minh khi dùng làm căn cứ quyết định.
- **Tuyên bố:** khẳng định rằng một hoạt động đã được thực hiện hoặc một kiểm soát đang tồn tại, ví dụ “mọi tài khoản quản trị đều dùng MFA”. Tuyên bố cần được hỗ trợ bằng hồ sơ hoặc kiểm tra độc lập.
- **Bản ghi:** dữ liệu lưu lại một sự kiện hoặc hoạt động, ví dụ phiếu phê duyệt, log xác thực, kết quả rà soát quyền hoặc biên bản diễn tập.
- **Chỉ số:** phép đo được tính theo định nghĩa và nguồn dữ liệu cụ thể, ví dụ tỷ lệ tài khoản đặc quyền được bảo vệ bằng xác thực đa yếu tố.
- **Bằng chứng:** thông tin được đánh giá về tính liên quan, độ tin cậy, tính đầy đủ và khả năng truy xuất để hỗ trợ hoặc bác bỏ một kết luận.

Một bản ghi không tự động trở thành bằng chứng đủ mạnh. Ví dụ, ảnh chụp màn hình cấu hình MFA có thể chứng minh một tài khoản tại một thời điểm đã bật MFA, nhưng không chứng minh toàn bộ tài khoản đặc quyền trong phạm vi đều được bảo vệ trong suốt quý. Muốn đưa ra kết luận rộng hơn, cần biết tổng thể tài khoản, cách lấy mẫu, thời điểm, phạm vi và nguồn dữ liệu.

Tương tự, một chỉ số có thể đúng về mặt tính toán nhưng vẫn gây hiểu nhầm nếu mẫu số thiếu tài khoản, nguồn dữ liệu không cập nhật hoặc cách loại trừ không được công bố. Vì vậy, cần đánh giá cả nội dung lẫn cách tạo ra thông tin.

## 2. Bằng chứng cần trả lời câu hỏi quản trị cụ thể

Trước khi thu thập tài liệu hoặc yêu cầu báo cáo, hãy xác định quyết định cần hỗ trợ. Một câu hỏi rõ sẽ giúp xác định loại bằng chứng, phạm vi và mức độ kiểm tra phù hợp.

| Câu hỏi quản trị | Bằng chứng có thể cần | Kết luận cần hỗ trợ |
|---|---|---|
| Tài sản trọng yếu nào thuộc phạm vi? | Danh mục tài sản, sơ đồ phụ thuộc, xác nhận của chủ sở hữu, dữ liệu khám phá tài nguyên | Phạm vi và trách nhiệm đã được xác định đủ chưa |
| Rủi ro có vượt khẩu vị không? | Kịch bản rủi ro, tiêu chí đánh giá, dữ liệu sự cố, phân tích tác động, giả định | Có cần xử lý hoặc chuyển cấp phê duyệt không |
| Kiểm soát có được thiết kế phù hợp không? | Yêu cầu kiểm soát, phân tích rủi ro, kiến trúc, quy trình và tiêu chí chấp nhận | Kiểm soát có khả năng xử lý kịch bản mục tiêu không |
| Kiểm soát có vận hành hiệu quả không? | Log, hồ sơ thực hiện, mẫu kiểm tra, kết quả thử nghiệm, ngoại lệ | Có thể tin cậy vào kiểm soát ở mức nào |
| Hành động xử lý đã hoàn thành chưa? | Kế hoạch, người phụ trách, hồ sơ thay đổi, kết quả kiểm thử, tiêu chí hoàn thành | Có thể đóng hành động hay cần tiếp tục theo dõi |
| Rủi ro còn lại có thể chấp nhận không? | Đánh giá sau kiểm soát, ngoại lệ, tác động, phương án thay thế, thẩm quyền phê duyệt | Ai chấp nhận, trong thời hạn và điều kiện nào |
| Nhà cung cấp có đáp ứng yêu cầu không? | Hợp đồng, báo cáo kiểm toán, kết quả giám sát, sự cố, bằng chứng cấu hình và đánh giá định kỳ | Mức tin cậy và rủi ro phụ thuộc có phù hợp không |

Không nên thu thập càng nhiều tài liệu càng tốt mà không có mục đích. Khối lượng tài liệu lớn nhưng không liên quan làm tăng chi phí rà soát và có thể che khuất thông tin quan trọng. Bằng chứng nên được chọn theo quyết định, rủi ro và tiêu chí cần xác minh.

## 3. Đánh giá chất lượng bằng chứng

Một kết luận đáng tin cậy cần bằng chứng đủ phù hợp với câu hỏi. Có thể xem xét các thuộc tính sau:

| Thuộc tính | Câu hỏi kiểm tra | Ví dụ dấu hiệu tốt |
|---|---|---|
| Liên quan | Bằng chứng có trực tiếp hỗ trợ câu hỏi và mục tiêu kiểm soát không? | Log xác thực được dùng để kiểm tra hoạt động đăng nhập trong phạm vi đã xác định |
| Độ tin cậy | Nguồn và phương pháp tạo bằng chứng có đáng tin không? | Dữ liệu lấy trực tiếp từ hệ thống nguồn, có kiểm soát truy cập và dấu thời gian |
| Tính đầy đủ | Bằng chứng có bao phủ tổng thể, khoảng thời gian và ngoại lệ cần xem xét không? | Có danh sách đầy đủ tài khoản, tiêu chí lọc, khoảng thời gian và kết quả đối chiếu |
| Tính kịp thời | Bằng chứng có đủ mới để phản ánh trạng thái đang được quyết định không? | Báo cáo gần thời điểm đánh giá và có chu kỳ cập nhật rõ |
| Khả năng truy xuất | Có thể xác định ai tạo, lấy từ đâu, khi nào và có thay đổi gì không? | Có mã tham chiếu, chủ sở hữu, thời điểm, phiên bản và đường dẫn lưu trữ |
| Tính toàn vẹn | Có cơ sở tin rằng bằng chứng không bị sửa đổi ngoài kiểm soát không? | Log được bảo vệ, bản xuất có kiểm soát và dấu kiểm tra toàn vẹn khi cần |
| Khả năng đối chiếu | Có nguồn khác xác nhận hoặc giúp phát hiện mâu thuẫn không? | Đối chiếu danh sách nhân sự với danh sách tài khoản và log đăng nhập |

Không có một thuộc tính đơn lẻ bảo đảm chất lượng. Log có thể được tạo tự động nhưng không đầy đủ nếu một máy chủ chưa gửi log hoặc đồng hồ hệ thống sai lệch. Biên bản phê duyệt có thể có chữ ký hợp lệ nhưng không chứng minh hành động kỹ thuật đã được triển khai. Báo cáo kiểm toán của nhà cung cấp có thể đáng tin cậy nhưng chỉ áp dụng cho dịch vụ, địa điểm và thời kỳ được nêu trong phạm vi báo cáo.

Khi bằng chứng có giới hạn, cần ghi rõ giới hạn đó thay vì diễn giải thành kết luận chắc chắn. Ví dụ: “Đã xác minh 30 tài khoản được chọn từ danh sách do nhóm vận hành cung cấp; chưa xác minh tính đầy đủ của tổng thể tài khoản trên tất cả tenant.” Cách ghi này giúp lãnh đạo hiểu phần nào đã được kiểm tra và phần nào còn chưa chắc chắn.

## 4. Xây dựng chuỗi bằng chứng có thể truy vết

Bằng chứng nên được quản lý theo một chuỗi từ câu hỏi ban đầu đến kết luận và hành động. Một chuỗi có thể gồm:

1. **Mục tiêu hoặc yêu cầu:** điều gì cần được bảo đảm, ví dụ chỉ người được phép mới có thể truy cập dữ liệu khách hàng.
2. **Rủi ro hoặc kịch bản:** điều gì có thể xảy ra nếu yêu cầu không được đáp ứng.
3. **Kiểm soát:** biện pháp nào được thiết kế để giảm khả năng hoặc tác động của kịch bản.
4. **Tiêu chí kiểm tra:** điều kiện nào cho thấy kiểm soát được thiết kế và vận hành đạt yêu cầu.
5. **Nguồn và phương pháp:** dữ liệu được lấy từ đâu, ai thu thập, trong khoảng thời gian và phạm vi nào.
6. **Kết quả và ngoại lệ:** điều gì đã được xác minh, điều gì không đạt, có giới hạn hoặc sai lệch nào.
7. **Kết luận và quyết định:** mức tin cậy, rủi ro còn lại, người phê duyệt và lý do.
8. **Hành động tiếp theo:** việc cần làm, người phụ trách, thời hạn, tiêu chí hoàn thành và thời điểm xem xét lại.

```mermaid
flowchart TD
    A[Mục tiêu và yêu cầu] --> B[Kịch bản rủi ro]
    B --> C[Kiểm soát và tiêu chí]
    C --> D[Thu thập bằng chứng]
    D --> E[Kiểm tra chất lượng và phạm vi]
    E --> F[Phân tích kết quả và ngoại lệ]
    F --> G[Quyết định có thẩm quyền]
    G --> H[Hành động và thời hạn]
    H --> I[Theo dõi và đánh giá lại]
    I --> B
```

Chuỗi này cho phép người khác lần ngược từ quyết định đến nguồn thông tin. Nếu kết luận là “rủi ro còn lại nằm trong khẩu vị”, người rà soát phải tìm được đánh giá rủi ro, kiểm soát đã tính đến, bằng chứng về hiệu quả, giả định, ngoại lệ và người đã phê duyệt.

## 5. Bằng chứng trong đánh giá rủi ro

Đánh giá rủi ro thường chứa cả dữ liệu quan sát được và nhận định chuyên môn. Ví dụ, tần suất sự cố trong quá khứ là dữ liệu tham khảo, nhưng không tự dự báo đầy đủ khả năng xảy ra trong tương lai. Một kịch bản mới có thể chưa từng xảy ra tại tổ chức nhưng vẫn có khả năng hợp lý dựa trên kiến trúc, mối đe dọa, điểm yếu hoặc thông tin từ môi trường bên ngoài.

Khi đánh giá một kịch bản, nên ghi:

- Tài sản, dịch vụ, dữ liệu và mục tiêu có thể bị ảnh hưởng.
- Tác nhân hoặc điều kiện gây ra sự kiện, điểm yếu và đường tấn công có liên quan.
- Hậu quả về bảo mật, toàn vẹn, sẵn sàng, tài chính, pháp lý, khách hàng và hoạt động.
- Dữ liệu lịch sử, kết quả kiểm thử, thông tin mối đe dọa hoặc ý kiến chuyên gia được sử dụng.
- Giả định, khoảng trống dữ liệu, yếu tố bất định và mức độ tin cậy.
- Kiểm soát hiện tại và bằng chứng cho thấy kiểm soát đó hoạt động.
- Rủi ro vốn có, rủi ro còn lại và tiêu chí so sánh với khẩu vị hoặc dung sai.

Không nên tạo độ chính xác giả bằng cách đưa ra điểm số có nhiều chữ số thập phân khi dữ liệu đầu vào chỉ là ước lượng. Thang điểm định tính như thấp, trung bình, cao có thể hữu ích nếu tiêu chí được định nghĩa nhất quán, có ví dụ hiệu chuẩn và người đánh giá ghi lại căn cứ. Nếu dùng mô hình định lượng, cần công bố nguồn dữ liệu, giả định và cách xử lý phần không chắc chắn.

Khi thiếu dữ liệu, có thể dùng nhận định có cấu trúc, kịch bản giả định hoặc ý kiến chuyên gia. Cần ghi rõ đó là ước lượng, nêu lý do và xác định việc thu thập thêm dữ liệu nào có thể làm thay đổi quyết định. Thiếu dữ liệu không nên tự động được diễn giải thành rủi ro thấp.

## 6. Chứng minh hiệu quả kiểm soát

Đánh giá kiểm soát cần xem xét hai câu hỏi khác nhau:

- **Hiệu quả thiết kế:** nếu được thực hiện đúng, kiểm soát có đủ khả năng xử lý nguyên nhân hoặc hậu quả của rủi ro không?
- **Hiệu quả vận hành:** kiểm soát có được thực hiện nhất quán, đúng phạm vi, đúng thời điểm và tạo ra kết quả cần thiết không?

Ví dụ, chính sách yêu cầu thu hồi tài khoản khi nhân viên nghỉ việc có thể được thiết kế phù hợp. Để chứng minh hiệu quả vận hành, cần đối chiếu danh sách nhân sự nghỉ việc với tài khoản trên các hệ thống, kiểm tra thời điểm thu hồi, xác minh tài khoản dịch vụ hoặc tài khoản dùng chung có quy trình xử lý riêng và xem xét trường hợp bị trễ.

Một phương pháp kiểm tra kiểm soát thường gồm:

1. Xác định mục tiêu, chủ sở hữu, phạm vi và tần suất của kiểm soát.
2. Xác định tổng thể cần kiểm tra, ví dụ tất cả tài khoản đặc quyền trong kỳ.
3. Lấy dữ liệu từ nguồn phù hợp và kiểm tra tính đầy đủ của tổng thể.
4. Chọn mẫu theo rủi ro hoặc kiểm tra toàn bộ nếu khả thi và cần thiết.
5. Đối chiếu từng mẫu với tiêu chí, dấu thời gian và bằng chứng thực hiện.
6. Ghi nhận ngoại lệ, nguyên nhân, mức độ ảnh hưởng và khả năng xảy ra ở các đối tượng khác.
7. Đánh giá kết quả và xác định có thể dựa vào kiểm soát ở mức nào.

Kết quả kiểm tra mẫu cần mô tả cách chọn mẫu và giới hạn suy rộng. Nếu kiểm tra 20 hồ sơ trong tổng thể 2.000 hồ sơ và không thấy ngoại lệ, điều đó không chứng minh chắc chắn mọi hồ sơ đều đúng. Mức độ tin cậy phụ thuộc vào cách chọn mẫu, độ đồng nhất của tổng thể, tần suất kiểm soát, mục tiêu kiểm tra và mức rủi ro.

Không nên chỉ kiểm tra hồ sơ đã hoàn thành. Các trường hợp ngoại lệ, giao dịch thất bại, tài khoản bị bỏ sót và hành động quá hạn thường cung cấp thông tin quan trọng về cách kiểm soát hoạt động trong thực tế.

## 7. Sử dụng chỉ số để theo dõi governance

Chỉ số giúp theo dõi xu hướng và phát hiện khi cần điều tra sâu hơn. Chúng không thay thế bằng chứng gốc hoặc phán đoán quản trị. Ba nhóm chỉ số thường được dùng gồm:

- **KPI (Key Performance Indicator):** đo mức độ hoàn thành mục tiêu hoặc hiệu suất của hoạt động, ví dụ tỷ lệ hành động xử lý rủi ro hoàn thành đúng hạn.
- **KRI (Key Risk Indicator):** theo dõi tín hiệu cho thấy mức phơi nhiễm hoặc khả năng xảy ra rủi ro đang tăng, ví dụ số rủi ro cao vượt khẩu vị chưa có phương án được phê duyệt.
- **KCI (Key Control Indicator):** theo dõi trạng thái hoặc hiệu quả của kiểm soát, ví dụ tỷ lệ tài khoản đặc quyền được rà soát theo đúng chu kỳ.

Một chỉ số chỉ hữu ích khi có định nghĩa và quy tắc hành động. Mỗi chỉ số nên ghi rõ:

| Thành phần | Nội dung cần xác định |
|---|---|
| Mục đích | Câu hỏi quản trị hoặc rủi ro mà chỉ số theo dõi |
| Định nghĩa | Chính xác đại lượng nào được đếm hoặc đo |
| Công thức | Tử số, mẫu số, đơn vị và quy tắc làm tròn nếu có |
| Phạm vi | Hệ thống, đơn vị, loại tài sản và thời kỳ được bao phủ |
| Nguồn dữ liệu | Hệ thống nguồn, báo cáo, người cung cấp và thời điểm trích xuất |
| Chủ sở hữu | Người chịu trách nhiệm về chất lượng và giải thích chỉ số |
| Tần suất | Cách cập nhật và độ trễ dữ liệu |
| Ngưỡng | Mức bình thường, cảnh báo và mức cần chuyển cấp |
| Hành động | Ai phải làm gì khi chỉ số vượt ngưỡng |
| Giới hạn | Những điều chỉ số không thể chứng minh hoặc các trường hợp bị loại trừ |

Ví dụ, tỷ lệ tài khoản đặc quyền được bảo vệ bằng MFA có thể được tính như sau:

\[
\text{MFA coverage} = \frac{\text{Số tài khoản đặc quyền thuộc phạm vi đã bật MFA}}{\text{Tổng số tài khoản đặc quyền thuộc phạm vi}} \times 100\%
\]

Giả sử có 180 tài khoản đặc quyền trong phạm vi và 171 tài khoản đã bật MFA, tỷ lệ là 95%. Con số này chưa đủ để kết luận kiểm soát đạt yêu cầu. Cần kiểm tra 9 tài khoản còn lại có phải tài khoản khẩn cấp, tài khoản dịch vụ hay tài khoản bị bỏ sót; có ngoại lệ được phê duyệt không; MFA có được áp dụng cho mọi đường truy cập không; và dữ liệu tổng thể có bao gồm mọi tenant, nền tảng và tài khoản đặc quyền hay không.

Một bộ chỉ số cân bằng có thể gồm:

| Góc nhìn | Chỉ số minh họa | Câu hỏi quản trị |
|---|---|---|
| Phơi nhiễm rủi ro | Số rủi ro cao vượt khẩu vị; số rủi ro chưa có risk owner | Rủi ro quan trọng nào chưa được quản lý đúng mức? |
| Tiến độ xử lý | Tỷ lệ hành động rủi ro cao quá hạn; tuổi trung vị của hành động mở | Tổ chức có đang giảm rủi ro đúng thời hạn không? |
| Hiệu quả kiểm soát | Tỷ lệ kiểm soát trọng yếu đạt kiểm tra; số ngoại lệ lặp lại | Kiểm soát có vận hành đúng và ổn định không? |
| Truy cập | Thời gian thu hồi quyền sau nghỉ việc; số tài khoản đặc quyền không có chủ sở hữu | Quyền truy cập có được quản lý kịp thời không? |
| Sự cố | Thời gian phát hiện, thời gian khống chế, mức độ tái diễn | Khả năng phát hiện và ứng phó có cải thiện không? |
| Nhà cung cấp | Số nhà cung cấp trọng yếu quá hạn đánh giá; số phát hiện chưa khắc phục | Rủi ro bên thứ ba có được giám sát liên tục không? |
| Bằng chứng | Tỷ lệ kiểm soát trọng yếu có bằng chứng cập nhật; số hồ sơ thiếu nguồn hoặc chủ sở hữu | Lãnh đạo có đủ căn cứ để đưa ra quyết định không? |

Tránh đặt quá nhiều chỉ số khiến người xem mất tập trung. Nên chọn một số chỉ số gắn trực tiếp với mục tiêu, có dữ liệu đáng tin và có người chịu trách nhiệm hành động. Khi chỉ số thay đổi, cần xem xét cả nguyên nhân thực tế lẫn thay đổi trong cách thu thập dữ liệu.

## 8. Kết hợp nhiều nguồn và kiểm tra mâu thuẫn

Một nguồn dữ liệu hiếm khi trả lời đầy đủ mọi câu hỏi. Đối chiếu nhiều nguồn (triangulation) giúp tăng độ tin cậy và phát hiện điểm mù.

Ví dụ, để xác minh việc thu hồi quyền truy cập khi nhân viên nghỉ việc, có thể đối chiếu:

- Danh sách nhân sự nghỉ việc từ hệ thống nhân sự.
- Danh sách tài khoản và trạng thái từ hệ thống quản lý danh tính.
- Log đăng nhập sau thời điểm nghỉ việc.
- Phiếu yêu cầu thu hồi và dấu thời gian hoàn tất.
- Xác nhận của chủ sở hữu hệ thống hoặc đơn vị vận hành.

Nếu danh sách nhân sự có 12 người nghỉ việc nhưng chỉ tìm thấy 10 tài khoản trong báo cáo IAM, cần xác minh hai trường hợp còn lại có tài khoản cục bộ, tài khoản nhà cung cấp hoặc tài khoản không nằm trong nguồn dữ liệu hay không. Nếu phiếu yêu cầu ghi đã thu hồi nhưng log vẫn có đăng nhập thành công, phải điều tra sự khác biệt trước khi kết luận kiểm soát hiệu quả.

Khi các nguồn mâu thuẫn, không nên chọn nguồn cho kết quả thuận lợi nhất. Cần ghi nhận mâu thuẫn, xác định nguồn nào có thẩm quyền cho từng loại thông tin, kiểm tra thời điểm và phương pháp trích xuất, rồi yêu cầu chủ sở hữu giải thích. Mâu thuẫn có thể chỉ ra lỗi đồng bộ, danh mục thiếu, quy trình không được thực hiện hoặc dấu hiệu cần điều tra.

## 9. Ghi lại quyết định và căn cứ phê duyệt

Quyết định governance cần để lại dấu vết đủ để người khác hiểu bối cảnh và đánh giá lại sau này. Hồ sơ quyết định không chỉ ghi “đã phê duyệt”; nó cần mô tả thông tin mà người phê duyệt đã cân nhắc.

Một bản ghi quyết định nên có:

- Mã quyết định, ngày, phiên bản và phạm vi áp dụng.
- Vấn đề hoặc rủi ro cần quyết định và mục tiêu liên quan.
- Người đề xuất, risk owner, người tham vấn và người phê duyệt.
- Các bằng chứng đã xem xét, nguồn, thời điểm, phạm vi và giới hạn.
- Giả định, bất định, ý kiến khác biệt và thông tin còn thiếu.
- Các phương án đã cân nhắc cùng lợi ích, chi phí và rủi ro của từng phương án.
- Quyết định được chọn và lý do.
- Rủi ro còn lại, điều kiện chấp nhận, biện pháp bù trừ và thời hạn.
- Hành động, người phụ trách, thời hạn và tiêu chí hoàn thành.
- Ngày hoặc sự kiện kích hoạt lần xem xét tiếp theo.

Đối với quyết định chấp nhận rủi ro, người phê duyệt phải có thẩm quyền phù hợp với mức rủi ro và tác động. Hồ sơ cần thể hiện người đó đã được thông tin về rủi ro còn lại, thời hạn chấp nhận và những thay đổi sẽ khiến quyết định phải được xem xét lại. Việc một hành động quá hạn hoặc không có phản hồi không tự động tạo thành quyết định chấp nhận.

## 10. Quản lý bằng chứng và hồ sơ kiểm toán

Bằng chứng thường được tạo ra ở nhiều hệ thống và bởi nhiều nhóm. Nếu lưu trữ rời rạc, không có chủ sở hữu hoặc không kiểm soát phiên bản, tổ chức khó truy xuất và khó chứng minh tính toàn vẹn.

Một cơ chế quản lý bằng chứng nên xác định:

- **Nơi lưu trữ có kiểm soát:** vị trí chính thức, quyền đọc/ghi và cách liên kết bằng chứng với rủi ro hoặc kiểm soát.
- **Định danh và metadata:** mã hồ sơ, tên, nguồn, chủ sở hữu, thời điểm tạo, thời kỳ bao phủ và trạng thái.
- **Phiên bản và tính toàn vẹn:** lịch sử thay đổi, quyền sửa, dấu thời gian và biện pháp bảo vệ bản gốc khi cần.
- **Thời hạn lưu giữ:** thời gian lưu theo mục đích, nghĩa vụ pháp lý, hợp đồng và chính sách tổ chức.
- **Khả năng truy xuất:** tìm kiếm theo tài sản, rủi ro, kiểm soát, quyết định, kỳ báo cáo và đơn vị chịu trách nhiệm.
- **Bảo vệ thông tin:** phân quyền, mã hóa, che dữ liệu nhạy cảm và ghi nhận việc truy cập khi phù hợp.
- **Hủy an toàn:** xử lý hết thời hạn lưu giữ, kể cả bản sao và dữ liệu do bên thứ ba nắm giữ.

Không nên thu thập nhiều dữ liệu cá nhân hoặc nội dung nhạy cảm hơn mức cần thiết chỉ để “có bằng chứng”. Có thể dùng bản trích xuất đã che dữ liệu, kết quả kiểm tra, mã tham chiếu hoặc xác nhận có kiểm soát nếu chúng đủ hỗ trợ kết luận. Việc lưu bằng chứng cũng phải tuân theo quyền truy cập và thời hạn lưu giữ phù hợp.

Đối với log, cần kiểm tra cấu hình ghi nhận, nguồn thời gian, đồng bộ đồng hồ, phạm vi hệ thống gửi log, thời gian lưu, quyền xóa và khả năng tìm kiếm. Một kho log tập trung không giúp ích nếu các hệ thống trọng yếu chưa gửi dữ liệu hoặc log bị xóa trước khi có thể điều tra.

## 11. Đánh giá bằng chứng từ nhà cung cấp

Tổ chức thường dựa vào chứng chỉ, báo cáo kiểm toán, bảng câu hỏi, cam kết hợp đồng và kết quả kiểm thử của nhà cung cấp. Các tài liệu này có thể giúp đánh giá nhưng cần được đọc trong đúng phạm vi.

Khi xem xét báo cáo của nhà cung cấp, cần kiểm tra:

- Dịch vụ, pháp nhân, địa điểm và hệ thống nào nằm trong phạm vi báo cáo?
- Thời kỳ báo cáo có bao phủ giai đoạn cần đánh giá không?
- Các kiểm soát được mô tả có liên quan đến dịch vụ mà tổ chức đang sử dụng không?
- Có ngoại lệ, phát hiện, giới hạn hoặc phần phụ thuộc vào kiểm soát của khách hàng không?
- Kết quả kiểm tra có nêu phương pháp, mẫu và kết luận không?
- Các phát hiện đã được khắc phục hoặc có kế hoạch xử lý được theo dõi chưa?
- Tổ chức có cần bằng chứng bổ sung về cấu hình, quyền truy cập, luồng dữ liệu hoặc vận hành thực tế của chính mình không?

Ví dụ, báo cáo độc lập của nhà cung cấp cloud có thể đánh giá kiểm soát hạ tầng của nhà cung cấp. Báo cáo đó không chứng minh rằng tổ chức đã cấu hình đúng quyền IAM, giới hạn mạng, mã hóa hoặc lưu trữ dữ liệu trong tài khoản của mình. Cần kết hợp bằng chứng của nhà cung cấp với bằng chứng cấu hình và vận hành thuộc trách nhiệm của khách hàng.

## 12. Xử lý khoảng trống bằng chứng và mức độ không chắc chắn

Trong thực tế, tổ chức có thể chưa thu thập đủ bằng chứng vì thiếu công cụ, thiếu quyền truy cập, dữ liệu bị phân tán hoặc kiểm soát chưa tạo hồ sơ. Cách xử lý cần phân biệt ba tình huống:

1. **Có bằng chứng cho thấy kiểm soát không đạt:** ghi nhận phát hiện, đánh giá tác động và kích hoạt xử lý.
2. **Có bằng chứng một phần nhưng chưa đủ kết luận:** nêu phần đã xác minh, phần chưa xác minh, mức độ tin cậy và bước thu thập bổ sung.
3. **Không có bằng chứng cần thiết:** ghi trạng thái chưa xác minh, điều tra nguyên nhân thiếu bằng chứng và đánh giá rủi ro của việc không thể chứng minh kiểm soát.

Không có bằng chứng không luôn đồng nghĩa kiểm soát chắc chắn không được thực hiện. Tuy nhiên, tổ chức cũng không thể kết luận kiểm soát hiệu quả nếu không có cơ sở kiểm chứng phù hợp. Việc thiếu bằng chứng có thể là một điểm yếu governance độc lập, vì lãnh đạo và kiểm toán không thể xác định mức rủi ro thực tế.

Khi bằng chứng chưa đủ, có thể áp dụng biện pháp tạm thời dựa trên mức độ rủi ro, như tăng giám sát, giới hạn quyền, kiểm tra thủ công, giảm phạm vi truy cập hoặc yêu cầu xác nhận bổ sung. Cần giao người phụ trách, thời hạn và tiêu chí kết thúc cho biện pháp tạm thời. Nếu rủi ro vượt khẩu vị, vấn đề cần được chuyển cấp theo thẩm quyền.

## 13. Những sai lầm thường gặp khi áp dụng evidence-based governance

| Sai lầm | Vì sao gây vấn đề | Cách cải thiện |
|---|---|---|
| Coi tài liệu chính sách là bằng chứng kiểm soát đang hoạt động | Tài liệu chỉ mô tả điều phải làm, không chứng minh việc thực hiện | Kết hợp chính sách với hồ sơ thực thi và kiểm tra vận hành |
| Chọn chỉ số dễ đo thay vì chỉ số có ý nghĩa | Báo cáo đẹp nhưng không phản ánh mức phơi nhiễm | Bắt đầu từ câu hỏi quản trị và rủi ro cần theo dõi |
| Chỉ dùng một nguồn dữ liệu | Dễ bỏ sót đối tượng hoặc không phát hiện dữ liệu sai | Đối chiếu nguồn độc lập và kiểm tra tính đầy đủ |
| Dùng dữ liệu cũ cho quyết định hiện tại | Kết luận không phản ánh thay đổi gần đây | Công bố thời điểm, độ trễ và chu kỳ cập nhật |
| Bỏ qua ngoại lệ và trường hợp thất bại | Đánh giá quá cao hiệu quả kiểm soát | Kiểm tra cả ngoại lệ, lỗi, mẫu không đạt và hành động quá hạn |
| Không ghi giả định và giới hạn | Người đọc hiểu kết luận chắc chắn hơn mức dữ liệu cho phép | Ghi rõ bất định, giới hạn mẫu và phần chưa xác minh |
| Thu thập tài liệu nhưng không nối với quyết định | Không rõ bằng chứng được dùng để làm gì | Liên kết từng bằng chứng với yêu cầu, rủi ro, kiểm soát và quyết định |
| Tạo bằng chứng hồi tố để phục vụ kiểm toán | Giảm độ tin cậy và che khuất vấn đề trong quy trình | Tích hợp ghi nhận vào lúc công việc diễn ra |
| Không giao người chịu trách nhiệm về chất lượng dữ liệu | Sai lệch kéo dài và không ai xử lý | Gán data owner, control owner và người duyệt báo cáo |
| Đánh đồng thiếu hồ sơ với kết luận kỹ thuật | Có thể kết luận sai về kiểm soát hoặc bỏ qua lỗ hổng chứng minh | Phân biệt “không đạt”, “chưa xác minh” và “đạt có giới hạn” |

Một chỉ số hoặc hồ sơ không nên được tối ưu chỉ để đạt màu xanh. Khi cách đánh giá trở thành mục tiêu, nhóm vận hành có thể vô tình chọn mẫu thuận lợi, loại bỏ ngoại lệ hoặc điều chỉnh định nghĩa để cải thiện con số. Người quản trị cần khuyến khích báo cáo trung thực, kể cả khi kết quả không thuận lợi, vì phát hiện sớm giúp tổ chức ra quyết định trước khi tác động trở nên nghiêm trọng.

## 14. Tình huống thực hành: kiểm soát truy cập của nhà cung cấp

Một doanh nghiệp cho phép nhà cung cấp hỗ trợ hệ thống quản lý khách hàng từ xa. Tổ chức yêu cầu mọi truy cập đặc quyền phải được phê duyệt, dùng MFA, có thời hạn và được ghi log. Ban quản lý nhận báo cáo hàng tháng cho biết 100% yêu cầu truy cập đều được phê duyệt.

Chỉ số này chưa trả lời được liệu mọi phiên truy cập thực tế có được kiểm soát hay không. Để đánh giá, nhóm governance xác định câu hỏi: “Các phiên truy cập đặc quyền của nhà cung cấp trong tháng có được phê duyệt, giới hạn thời gian, xác thực phù hợp và ghi nhận đầy đủ không?”

Nhóm thu thập các nguồn sau:

- Danh sách nhà cung cấp, nhân sự được phép và tài khoản đặc quyền từ hệ thống IAM.
- Danh sách yêu cầu truy cập, người phê duyệt, thời gian bắt đầu và kết thúc.
- Log VPN, hệ thống truy cập đặc quyền và log của ứng dụng mục tiêu.
- Cấu hình MFA và thời hạn hiệu lực của tài khoản.
- Danh sách nhân sự nhà cung cấp đã rời dự án hoặc thay đổi nhiệm vụ.
- Hồ sơ ngoại lệ, tài khoản khẩn cấp và kết quả rà soát quyền.

Khi đối chiếu, nhóm phát hiện có 40 yêu cầu được phê duyệt nhưng có 43 phiên truy cập thực tế; ba phiên còn lại đến từ một tài khoản hỗ trợ dùng chung. Một số phiên có log VPN nhưng thiếu log hoạt động trong ứng dụng. Nhóm cũng phát hiện một tài khoản vẫn hoạt động sau khi nhân sự nhà cung cấp kết thúc hợp đồng.

Kết luận không thể là “kiểm soát đạt 100%” chỉ vì mọi phiếu yêu cầu đã được phê duyệt. Bằng chứng cho thấy quy trình phê duyệt có hoạt động, nhưng danh mục tài khoản, truy vết phiên và thu hồi quyền có khoảng trống. Nhóm cần điều tra tài khoản dùng chung, xác định nguyên nhân thiếu log, thu hồi hoặc giới hạn tài khoản không còn cần thiết, đánh giá tác động của các phiên chưa truy vết và cập nhật rủi ro còn lại.

Quyết định quản trị cần ghi rõ risk owner, người phê duyệt, hành động khắc phục, thời hạn, biện pháp tạm thời và bằng chứng cần có để đóng phát hiện. Chỉ sau khi đối chiếu lại danh sách tài khoản, phiên truy cập và log ứng dụng trong phạm vi phù hợp, tổ chức mới có cơ sở kết luận mức hiệu quả kiểm soát sau khắc phục.

## 15. Mẫu hồ sơ bằng chứng cho một kiểm soát

Mẫu sau có thể dùng để chuẩn hóa việc thu thập và đánh giá bằng chứng. Tổ chức có thể điều chỉnh trường theo quy trình và công cụ đang sử dụng.

| Trường | Ví dụ nội dung |
|---|---|
| Mã kiểm soát | IAM-PRIV-01 |
| Mục tiêu kiểm soát | Chỉ người được phê duyệt mới có thể sử dụng quyền đặc quyền |
| Rủi ro liên quan | Tài khoản đặc quyền bị lạm dụng hoặc bị chiếm quyền |
| Chủ sở hữu kiểm soát | Quản lý vận hành danh tính |
| Tần suất | Liên tục đối với cấp quyền; rà soát theo chu kỳ |
| Tiêu chí đạt | Có phê duyệt, MFA, thời hạn và log cho mọi tài khoản/phiên thuộc phạm vi |
| Tổng thể kiểm tra | Danh sách tài khoản và phiên đặc quyền trong kỳ |
| Nguồn bằng chứng | IAM, PAM, VPN, log ứng dụng, phiếu phê duyệt |
| Phương pháp | Đối chiếu tổng thể, kiểm tra ngoại lệ và lấy mẫu phiên |
| Kết quả | Số đạt, số không đạt, số chưa xác minh và nguyên nhân |
| Giới hạn | Hệ thống chưa gửi log hoặc tài khoản ngoài danh mục chưa được xác minh |
| Kết luận | Thiết kế/vận hành đạt, không đạt hoặc chưa đủ bằng chứng; nêu mức tin cậy |
| Hành động | Việc cần làm, người phụ trách, thời hạn và tiêu chí đóng |
| Phê duyệt và rà soát | Người xem xét, ngày phê duyệt và điều kiện đánh giá lại |

Hồ sơ cần liên kết đến bằng chứng gốc hoặc bản trích xuất có kiểm soát. Nếu chỉ lưu kết luận mà không lưu nguồn, người rà soát sau này sẽ không thể tái hiện phương pháp hoặc kiểm tra xem dữ liệu có thay đổi không.

## 16. Tổ chức chu kỳ governance dựa trên bằng chứng

Để bằng chứng thực sự hỗ trợ quản trị, tổ chức cần đưa việc tạo, kiểm tra và sử dụng bằng chứng vào hoạt động thường ngày. Chủ sở hữu tài sản xác nhận phạm vi và mức quan trọng; risk owner xem xét kịch bản và mức rủi ro; control owner duy trì hồ sơ thực hiện; nhóm assurance hoặc kiểm toán kiểm tra độc lập theo thẩm quyền; lãnh đạo sử dụng kết quả để ưu tiên và quyết định.

Một chu kỳ vận hành có thể gồm:

1. Xác định mục tiêu, khẩu vị rủi ro và câu hỏi quản trị.
2. Chọn chỉ số, tiêu chí và bằng chứng cần thiết.
3. Thu thập dữ liệu từ nguồn có chủ sở hữu và kiểm soát phù hợp.
4. Xác minh phạm vi, chất lượng, thời điểm và giới hạn của dữ liệu.
5. Phân tích xu hướng, ngoại lệ và thay đổi so với kỳ trước.
6. Đánh giá rủi ro còn lại và chuẩn bị phương án quyết định.
7. Ghi lại quyết định, thẩm quyền, lý do và điều kiện.
8. Theo dõi hành động, kiểm tra kết quả và cập nhật bằng chứng.
9. Điều chỉnh tiêu chí hoặc phạm vi khi xuất hiện sự cố, thay đổi hay thông tin mới.

Chu kỳ này tạo ra phản hồi liên tục. Nếu một chỉ số xấu đi, tổ chức cần xác định đó là do rủi ro tăng, kiểm soát suy giảm hay nguồn dữ liệu thay đổi. Nếu kiểm soát đạt nhưng sự cố vẫn xảy ra, cần xem xét liệu tiêu chí có đúng với kịch bản, phạm vi có đầy đủ và bằng chứng có phản ánh hoạt động thực tế hay không.

## Tự kiểm tra

Trước khi trình một báo cáo hoặc quyết định governance, hãy tự hỏi:

- Câu hỏi quản trị và quyết định cần hỗ trợ đã được xác định rõ chưa?
- Bằng chứng có liên quan trực tiếp đến mục tiêu, rủi ro và kiểm soát không?
- Nguồn, thời điểm, phạm vi và phương pháp thu thập có được ghi lại không?
- Tổng thể và các trường hợp ngoại lệ có được xem xét không?
- Có đối chiếu nguồn độc lập hoặc giải thích mâu thuẫn không?
- Kết luận có nêu giới hạn, giả định và mức độ không chắc chắn không?
- Người phê duyệt có thẩm quyền và đã xem xét rủi ro còn lại không?
- Hành động tiếp theo có người phụ trách, thời hạn và tiêu chí hoàn thành không?
- Hồ sơ có thể được truy xuất và bảo vệ trong suốt thời hạn lưu giữ không?

Nếu chưa trả lời được, báo cáo cần ghi rõ phần chưa xác minh và bước tiếp theo. Một báo cáo trung thực về giới hạn bằng chứng giúp lãnh đạo quyết định có hiểu biết hơn một kết luận chắc chắn nhưng không có cơ sở.

## Kết luận

Evidence-based governance kết nối mục tiêu an toàn thông tin với bằng chứng, phân tích, quyền quyết định và hành động. Bằng chứng cần liên quan, đáng tin, đủ phạm vi, kịp thời và có thể truy xuất; chỉ số cần có định nghĩa, nguồn dữ liệu, ngưỡng và hành động; quyết định cần ghi lại căn cứ, giả định, thẩm quyền và rủi ro còn lại.

Khi tổ chức phân biệt tuyên bố với kết quả đã kiểm chứng, đối chiếu nhiều nguồn, công khai giới hạn và duy trì dấu vết quyết định, lãnh đạo có thể ưu tiên nguồn lực dựa trên mức rủi ro thực tế hơn. Bằng chứng vì thế trở thành một phần của chu kỳ quản trị và cải tiến liên tục, hỗ trợ cả quyết định vận hành lẫn kiểm toán.
