# Trao đổi lỗi bị từ chối, hoãn xử lý hoặc cần làm rõ yêu cầu

Sau khi tiếp nhận và đánh giá một báo cáo lỗi, nhóm có thể quyết định không xem đó là defect, tạm hoãn xử lý hoặc yêu cầu người báo cáo bổ sung thông tin. Cả ba quyết định đều cần được truyền đạt rõ ràng, tôn trọng và có căn cứ. Nếu chỉ đổi trạng thái trong công cụ mà không giải thích, người báo cáo có thể không hiểu vì sao lỗi không được sửa, không biết cần cung cấp gì hoặc không biết khi nào vấn đề sẽ được xem xét lại.

Trong vận hành kiểm thử, cách trao đổi ảnh hưởng trực tiếp đến chất lượng bằng chứng, tốc độ xử lý và niềm tin giữa QA, phát triển, vận hành và sản phẩm. Một phản hồi tốt mô tả điều đã được xác minh, nêu quyết định cùng lý do, giải thích tác động, chỉ rõ hành động tiếp theo và cho biết điều kiện để xem xét lại. Nội dung trao đổi phải đủ cụ thể để người không dự buổi triage vẫn hiểu quyết định.

## 1. Phân biệt ba loại quyết định

Từ chối, hoãn và yêu cầu làm rõ là ba trạng thái khác nhau. Không dùng chung một câu trả lời hoặc một mã trạng thái cho cả ba.

| Quyết định | Ý nghĩa | Điều cần truyền đạt |
|---|---|---|
| Từ chối báo cáo như một defect | Bằng chứng hiện tại cho thấy hành vi không phải lỗi cần sửa theo tiêu chí đã thống nhất | Điều gì đã được kiểm tra, căn cứ từ yêu cầu hoặc bằng chứng, lý do từ chối và cách phản hồi nếu có thông tin mới |
| Hoãn xử lý | Vấn đề được công nhận hoặc vẫn có khả năng là defect, nhưng chưa được đưa vào chu kỳ xử lý hiện tại | Lý do ưu tiên, rủi ro, workaround, người theo dõi, mốc hoặc điều kiện xem xét lại |
| Cần làm rõ | Chưa đủ thông tin để xác nhận, phân loại hoặc quyết định hướng xử lý | Câu hỏi cụ thể, bằng chứng cần bổ sung, người cung cấp và thời điểm cập nhật |

Cần tách quyết định “không phải defect” khỏi “không tái hiện được”. Không tái hiện được chỉ có nghĩa là nhóm chưa xác nhận được hiện tượng trong điều kiện đã thử. Điều đó không chứng minh hành vi là đúng. Tương tự, hoãn xử lý không có nghĩa là lỗi đã được chấp nhận là rủi ro vĩnh viễn; báo cáo cần có người theo dõi và điều kiện xem xét lại.

## 2. Chuẩn bị trước khi gửi phản hồi

Trước khi trả lời người báo cáo, người phụ trách cần kiểm tra hồ sơ và thống nhất quyết định. Tối thiểu cần biết:

- Mã defect, tiêu đề, người báo cáo và thời điểm tiếp nhận.
- Phiên bản ứng dụng, commit/build, môi trường và cấu hình liên quan.
- Các bước tái hiện, kết quả mong đợi và kết quả thực tế.
- Log, stack trace, trace ID, ảnh chụp, báo cáo test hoặc bằng chứng khác.
- Kết quả kiểm tra yêu cầu, tiêu chí chấp nhận, thiết kế hoặc hợp đồng API liên quan.
- Các lần tái hiện đã thử, dữ liệu và điều kiện thực thi.
- Mức độ ảnh hưởng, workaround và rủi ro còn tồn tại.
- Người có thẩm quyền quyết định trạng thái và người chịu trách nhiệm tiếp theo.

Nếu quyết định dựa trên yêu cầu hoặc tiêu chí chấp nhận, hãy liên kết tới phiên bản tài liệu cụ thể. Không chỉ viết “theo thiết kế” nếu người báo cáo không thể biết thiết kế nào được áp dụng. Nếu quyết định dựa trên bằng chứng kỹ thuật, ghi rõ run ID, build, trace hoặc test case liên quan.

Không đưa token, mật khẩu, cookie, dữ liệu cá nhân hoặc payload nhạy cảm vào phản hồi. Dùng ID đã khử nhận dạng và liên kết tới kho bằng chứng có quyền truy cập phù hợp.

## 3. Cấu trúc một phản hồi rõ ràng

Một thông báo xử lý lỗi nên có cấu trúc ổn định để người nhận nhanh chóng hiểu kết quả:

1. **Xác nhận đã xem xét:** nhắc đúng mã báo cáo và hiện tượng được báo.
2. **Kết quả kiểm tra:** nêu môi trường, phiên bản, điều kiện và bằng chứng đã xem.
3. **Quyết định:** từ chối, hoãn hay cần làm rõ; dùng đúng thuật ngữ trạng thái.
4. **Lý do:** giải thích bằng dữ kiện hoặc tiêu chí đã thống nhất.
5. **Tác động:** nêu điều gì vẫn bị ảnh hưởng, workaround hoặc rủi ro còn lại.
6. **Hành động tiếp theo:** chỉ rõ ai cần làm gì, ở đâu và khi nào.
7. **Điều kiện xem xét lại:** cho biết thông tin hoặc sự kiện nào có thể làm thay đổi quyết định.

Viết ngắn gọn nhưng không bỏ mất căn cứ. Tránh những câu như “đã đóng”, “không phải lỗi”, “để sau” hoặc “không tái hiện được” nếu không có lời giải thích và hướng tiếp theo.

## 4. Trao đổi khi báo cáo bị từ chối

Một báo cáo có thể bị từ chối như defect khi bằng chứng cho thấy hành vi phù hợp với yêu cầu đã thống nhất, lỗi thuộc về test hoặc dữ liệu kiểm thử, báo cáo mô tả yêu cầu mới thay vì lỗi hiện tại, hoặc vấn đề đã được ghi nhận ở một defect chính khác. Mỗi lý do cần được phân biệt và nêu rõ.

### Các căn cứ thường gặp

| Căn cứ | Điều cần xác minh | Cách giải thích |
|---|---|---|
| Hành vi đúng theo yêu cầu | Yêu cầu/tiêu chí chấp nhận đang có hiệu lực và phiên bản áp dụng | Trích dẫn điều khoản cụ thể và mô tả kết quả kiểm tra |
| Kỳ vọng của test không đúng | Assertion, test data hoặc test setup có sai không | Giải thích test cần điều chỉnh ở đâu và ai sở hữu |
| Yêu cầu mới hoặc thay đổi phạm vi | Báo cáo có mô tả chức năng chưa được cam kết không | Chuyển thành đề xuất thay đổi hoặc backlog sản phẩm theo quy trình |
| Báo cáo trùng | Có defect chính và bằng chứng xác nhận cùng vấn đề không | Liên kết tới mã defect chính; giữ thông tin riêng của báo cáo |
| Không có lỗi trong điều kiện đã xác minh | Các bước, phiên bản và môi trường đã được thử | Nêu rõ phạm vi thử và giới hạn kết luận; cân nhắc trạng thái chưa tái hiện thay vì từ chối |

Không dùng “as designed” như một câu kết luận tự thân. Nếu hành vi đúng theo thiết kế, hãy cho biết tài liệu nào mô tả hành vi đó, phiên bản nào được áp dụng và kết quả quan sát khớp với tiêu chí ở điểm nào.

Nếu báo cáo bị từ chối vì test sai, hãy chuyển hành động sửa test tới test owner. Không để người báo lỗi hiểu rằng sản phẩm đã được xác minh hoàn toàn nếu chỉ có assertion hoặc fixture bị sai. Nếu báo cáo là yêu cầu thay đổi, hướng dẫn người báo cáo tới kênh product backlog hoặc change request.

### Mẫu phản hồi từ chối

~~~text
Tiêu đề: Cập nhật DEF-2451 – Hành vi hiện tại phù hợp với tiêu chí đã thống nhất

Chào bạn,

Nhóm đã kiểm tra DEF-2451 trên build 2026.12.12.3 tại môi trường staging
với các bước tái hiện trong báo cáo.

Kết quả quan sát: API trả mã 409 khi đơn hàng đã ở trạng thái Confirmed.
Điều này khớp với tiêu chí AC-ORD-08 trong đặc tả đơn hàng phiên bản 4.2,
theo đó hệ thống không cho phép xác nhận lại một đơn đã xác nhận.

Vì vậy, nhóm không phân loại báo cáo này là defect của sản phẩm và sẽ
đóng báo cáo với lý do “Expected behavior”. Nếu bạn đang kiểm tra một
trường hợp khác, vui lòng gửi mã đơn thử nghiệm và trạng thái trước khi
thực hiện thao tác để nhóm xác minh thêm.

Nếu yêu cầu nghiệp vụ đã thay đổi, đề nghị tạo change request để Product
review phạm vi và tiêu chí mới.

Cảm ơn bạn.
~~~

Mẫu trên chỉ phù hợp khi yêu cầu thực sự đã được xác minh. Nếu tài liệu mâu thuẫn, chưa rõ hoặc đã lỗi thời, không nên từ chối chỉ dựa trên một diễn giải chưa được thống nhất.

## 5. Trao đổi khi lỗi bị hoãn xử lý

Hoãn xử lý là quyết định về thứ tự công việc. Báo cáo có thể đã được xác nhận là defect nhưng chưa được đưa vào chu kỳ hiện tại do mức tác động, nguồn lực, phụ thuộc kỹ thuật hoặc kế hoạch phát hành. Phản hồi cần cho người báo cáo biết lỗi vẫn được theo dõi.

Một thông báo hoãn cần nêu:

- **Trạng thái hiện tại:** defect đã được xác nhận, đang chờ ưu tiên hoặc chờ phụ thuộc.
- **Lý do hoãn:** ví dụ mức ảnh hưởng hiện tại, công việc có ưu tiên cao hơn, cần thay đổi kiến trúc hoặc chờ nhà cung cấp.
- **Rủi ro:** chức năng nào còn bị ảnh hưởng, phạm vi người dùng và nguy cơ phát sinh.
- **Workaround:** cách xử lý tạm thời đã được kiểm tra, giới hạn và điều kiện sử dụng.
- **Owner:** người hoặc nhóm theo dõi defect.
- **Mốc xem xét lại:** ngày, sprint, release planning hoặc sự kiện cụ thể.
- **Điều kiện nâng ưu tiên:** tác động tăng, workaround không còn dùng được, lỗi xuất hiện ở phạm vi lớn hơn hoặc có thêm bằng chứng.

Tránh ghi “deferred indefinitely” hoặc “để backlog” mà không có owner và điểm xem xét lại. Nếu chưa thể cam kết ngày sửa, hãy nói rõ chưa có lịch triển khai và đưa ra ngày cập nhật quyết định tiếp theo. Ngày xem xét lại không đồng nghĩa ngày phát hành bản sửa.

### Mẫu phản hồi hoãn

~~~text
Tiêu đề: Cập nhật DEF-2518 – Đã xác nhận, tạm hoãn triển khai bản sửa

Chào bạn,

Nhóm đã xác nhận lỗi định dạng ngày trên báo cáo xuất CSV ở build 2026.12.12.3.
Lỗi ảnh hưởng đến định dạng ngày của một số locale; dữ liệu lưu trong hệ thống
không bị thay đổi.

Nhóm tạm hoãn bản sửa khỏi sprint hiện tại vì đang ưu tiên xử lý lỗi ghi sai
số tiền có mức ảnh hưởng cao hơn. DEF-2518 vẫn được giữ mở, owner theo dõi là
nhóm Reporting.

Workaround đã kiểm tra: chọn định dạng ISO trong tùy chọn xuất báo cáo.
Workaround chỉ áp dụng cho CSV và không thay đổi định dạng trên màn hình.

Nhóm sẽ xem xét lại ưu tiên trong buổi planning ngày 18/12. Nếu workaround
không sử dụng được hoặc phát hiện dữ liệu bị sai, vui lòng cập nhật báo cáo
kèm file mẫu đã khử thông tin nhạy cảm để nhóm đánh giá lại ngay.

Hiện chưa có ngày phát hành bản sửa được cam kết. Chúng tôi sẽ cập nhật quyết
định sau buổi planning.

Cảm ơn bạn.
~~~

Nếu lỗi có rủi ro bảo mật, mất dữ liệu hoặc ảnh hưởng nghiêm trọng đến tính toàn vẹn, không tự hoãn theo quy trình backlog thông thường. Chuyển tới quy trình incident hoặc escalation tương ứng.

## 6. Trao đổi khi cần làm rõ yêu cầu hoặc bằng chứng

Yêu cầu làm rõ phù hợp khi nhóm chưa thể xác định hành vi mong đợi, chưa tái hiện được, thiếu điều kiện đầu vào hoặc có nhiều cách hiểu về yêu cầu. Câu hỏi cần cụ thể và có thể trả lời được.

Các nhóm thông tin thường cần bổ sung:

| Nhóm | Câu hỏi cụ thể |
|---|---|
| Phiên bản | Lỗi xảy ra trên build/commit nào? |
| Môi trường | Có xảy ra trên staging và local hay chỉ trên một runner CI? |
| Điều kiện trước | Tài khoản có vai trò gì, bản ghi ở trạng thái nào, feature flag ra sao? |
| Bước tái hiện | Thao tác nào ngay trước khi lỗi xuất hiện? Có thể cung cấp các bước theo thứ tự không? |
| Tần suất | Lỗi xảy ra mọi lần hay chỉ một số lần? Tổng số lần thử và số lần lỗi là bao nhiêu? |
| Kết quả mong đợi | Theo yêu cầu hoặc ví dụ nghiệp vụ nào thì kết quả phải khác? |
| Bằng chứng | Có run ID, timestamp, request ID, log đã redaction hoặc ảnh chụp không? |
| Phạm vi | Có người dùng, dữ liệu hoặc chức năng nào khác bị ảnh hưởng không? |

Không gửi một danh sách dài các câu hỏi chung chung. Hãy hỏi những thông tin có khả năng thay đổi quyết định trước; sau khi có câu trả lời, mới yêu cầu thêm dữ liệu nếu cần.

### Mẫu yêu cầu làm rõ

~~~text
Tiêu đề: Cần bổ sung thông tin cho DEF-2590 – Lỗi chỉ xuất hiện khi chạy regression

Chào bạn,

Nhóm đã xem DEF-2590 và log CI đính kèm. Hiện chúng tôi chưa xác định
được lỗi bắt nguồn từ test hay từ dịch vụ phụ trợ vì báo cáo chưa có
thông tin về lần chạy cụ thể.

Bạn vui lòng bổ sung:
1. CI run ID và commit SHA của lần thất bại.
2. Lỗi xảy ra ở tất cả lần chạy hay chỉ một số lần? Nếu có thể, cho biết
   số lần thất bại trên tổng số lần thử.
3. Tên test chạy ngay trước test bị lỗi và số worker đang sử dụng.

Vui lòng không gửi token hoặc dữ liệu người dùng thật. Có thể đính kèm
log đã che thông tin xác thực.

Owner tiếp nhận: QA Automation.
Nhóm sẽ tiếp tục điều tra sau khi nhận được các thông tin trên và cập nhật
trạng thái trước 16:00 ngày làm việc tiếp theo.

Báo cáo hiện ở trạng thái “Need information”, chưa bị đóng.

Cảm ơn bạn.
~~~

Nếu người báo cáo không thể cung cấp dữ liệu, đề nghị một cách thay thế như run ID, dữ liệu giả lập, trace đã khử nhận dạng hoặc một phiên tái hiện có người cùng quan sát.

## 7. Cách viết để giảm tranh cãi và giữ sự hợp tác

Thông điệp về lỗi thường liên quan đến công sức của người báo cáo và trách nhiệm của nhóm sở hữu sản phẩm. Dùng ngôn ngữ trung lập, tập trung vào hành vi và bằng chứng.

Nên:

- Mở đầu bằng việc xác nhận đã tiếp nhận và kiểm tra báo cáo.
- Dùng câu mô tả sự kiện: “Trên build X, thao tác Y trả về mã Z”.
- Nêu rõ phần nào đã xác minh và phần nào còn chưa chắc chắn.
- Dùng “nhóm chưa tái hiện được trong điều kiện A” thay cho “lỗi không tồn tại”.
- Nêu lý do ưu tiên có thể chia sẻ, không đổ lỗi cho cá nhân hoặc nhóm khác.
- Cảm ơn người báo cáo đã cung cấp dữ liệu hoặc chỉ ra vấn đề.
- Đưa ra hành động tiếp theo và mốc cập nhật thực tế.

Tránh:

- “Bạn dùng sai”, “test của bạn sai” hoặc “đây không phải việc của chúng tôi”.
- “Đã đóng vì không tái hiện được” khi chưa ghi rõ số lần và điều kiện thử.
- “Sẽ sửa sớm” khi chưa có owner hoặc kế hoạch.
- “Để sprint sau” khi chưa có quyết định ưu tiên hoặc ngày xem xét.
- Dùng thuật ngữ nội bộ mà người báo cáo không hiểu.
- Dùng lời hứa về thời điểm phát hành khi nhóm chưa có cam kết.

Khi có bất đồng, hãy quay lại tiêu chí chấp nhận, dữ liệu, log và bước tái hiện. Nếu tài liệu yêu cầu không rõ, ghi nhận điểm mâu thuẫn và chuyển người có thẩm quyền làm rõ thay vì để QA và developer tự diễn giải khác nhau.

## 8. Quản lý trạng thái và thời hạn phản hồi

Tên trạng thái có thể khác nhau giữa các công cụ, nhưng ý nghĩa cần nhất quán.

| Trạng thái | Điều kiện sử dụng | Thông tin bắt buộc |
|---|---|---|
| Rejected / Not a defect | Có căn cứ cho thấy không phải defect cần sửa | Lý do, yêu cầu hoặc bằng chứng tham chiếu, hướng xử lý khác nếu có |
| Deferred | Vấn đề được ghi nhận nhưng chưa xử lý trong chu kỳ hiện tại | Lý do ưu tiên, rủi ro, owner, workaround, ngày/điều kiện xem xét lại |
| Need information | Chưa đủ dữ liệu để quyết định | Câu hỏi, người cần trả lời, hạn phản hồi và trạng thái hiện tại |
| Cannot reproduce | Đã thử nhưng chưa tái hiện được | Môi trường, phiên bản, số lần thử, điều kiện và bằng chứng |
| Duplicate | Đã xác nhận báo cáo trùng | ID báo cáo chính và lý do liên kết |
| Reopened | Có bằng chứng mới hoặc bản sửa không giải quyết vấn đề | Build, bước tái hiện mới và bằng chứng bổ sung |

Đặt thời hạn phản hồi theo mức ảnh hưởng và thỏa thuận dịch vụ nội bộ. Với trạng thái Need information, có thể quy định thời điểm nhắc lại và cách xử lý khi không nhận được phản hồi. Không tự động biến báo cáo thành Rejected chỉ vì người báo cáo chưa trả lời; nếu phải đóng do quá hạn theo chính sách, ghi rõ lịch sử nhắc và cho biết cách mở lại.

Với Deferred, cần tạo điểm kiểm tra định kỳ hoặc gắn với sự kiện như release planning, kết quả benchmark, thay đổi phạm vi người dùng hoặc workaround bị loại bỏ. Nếu ngày xem xét bị dời, cập nhật lý do và người phê duyệt.

## 9. Xử lý phản hồi không đồng ý với quyết định

Người báo cáo có thể không đồng ý khi defect bị từ chối hoặc hoãn. Điều đó không có nghĩa một bên phải thắng tranh luận; mục tiêu là xác định bằng chứng hoặc tiêu chí nào đang khác nhau.

Quy trình xử lý bất đồng:

1. Đề nghị người báo cáo chỉ rõ phần quyết định họ không đồng ý: expected behavior, phạm vi tác động, severity hay thứ tự ưu tiên.
2. Xác định tài liệu, dữ liệu hoặc lần chạy đang được hai bên sử dụng.
3. Nếu yêu cầu mơ hồ hoặc mâu thuẫn, chuyển Product/Business Owner hoặc người sở hữu đặc tả để quyết định.
4. Nếu bất đồng kỹ thuật, mời component owner hoặc reviewer độc lập xem bằng chứng.
5. Ghi kết luận, người quyết định và lý do vào defect.
6. Cập nhật trạng thái và giải thích điều kiện xem xét lại nếu có bằng chứng mới.

Cho phép escalation theo quy trình tổ chức, đặc biệt khi có rủi ro dữ liệu, bảo mật, tuân thủ hoặc ảnh hưởng phát hành. Không thay đổi trạng thái chỉ để kết thúc tranh luận; mọi thay đổi cần có căn cứ và người chịu trách nhiệm.

## 10. Khi nào cần mở lại báo cáo?

Một báo cáo đã bị từ chối hoặc hoãn có thể cần xem xét lại khi xuất hiện thông tin mới. Ví dụ:

- Có build mới tái hiện được cùng hành vi.
- Tài liệu yêu cầu hoặc tiêu chí chấp nhận được cập nhật.
- Có thêm người dùng, tenant hoặc luồng nghiệp vụ bị ảnh hưởng.
- Workaround không còn khả thi hoặc tạo rủi ro mới.
- Log/trace mới xác định nguyên nhân sản phẩm thay vì môi trường.
- Một defect liên quan đã được sửa nhưng triệu chứng vẫn còn.
- Người có thẩm quyền thay đổi quyết định ưu tiên hoặc phạm vi phát hành.

Khi mở lại, giữ lịch sử quyết định cũ và ghi rõ bằng chứng mới khiến quyết định thay đổi. Không xóa lý do từ chối hoặc hoãn trước đó; lịch sử giúp hiểu vì sao nhóm đã hành động theo cách cũ.

## 11. Ví dụ xử lý ba tình huống

### Tình huống A: Báo cáo bị từ chối

Người kiểm thử báo API trả 409 khi xác nhận lại đơn hàng. Nhóm kiểm tra hợp đồng API và thấy trạng thái Confirmed không cho phép xác nhận lần hai. Phản hồi cần trích dẫn tiêu chí, chỉ rõ trạng thái đơn trong lần thử và giải thích vì sao 409 là kết quả mong đợi. Nếu test đang mong 200, tạo hành động sửa assertion cho test owner.

### Tình huống B: Defect được hoãn

QA xác nhận một lỗi căn lề trên báo cáo PDF ở một locale. Lỗi không làm sai dữ liệu và có thể dùng định dạng xuất khác. Nhóm hoãn sửa để ưu tiên lỗi tính sai tổng tiền. Phản hồi cần nêu rõ tác động, workaround, owner và ngày xem xét lại. Nếu lỗi lan sang các locale khác hoặc làm mất nội dung, cần đánh giá lại severity và priority.

### Tình huống C: Cần làm rõ

Một test chỉ thất bại trên CI với thông báo timeout. Báo cáo chưa có run ID, commit và worker count. Nhóm yêu cầu ba thông tin này, giữ trạng thái Need information và ghi người phụ trách cùng thời hạn. Khi nhận được dữ liệu, QA có thể so sánh log giữa worker và xác định lỗi là race condition hay dịch vụ phụ trợ chậm.

## 12. Mẫu ghi nhận quyết định trong defect

Có thể dùng cấu trúc sau để lưu nội dung trao đổi và lịch sử quyết định:

~~~text
Defect ID:
Reporter:
Summary:
Build / commit:
Environment:
Reproduction steps:
Expected result:
Actual result:
Evidence reviewed:
Decision: Rejected / Deferred / Need information / Other
Decision rationale:
Acceptance criterion or technical evidence:
Impact and risk:
Workaround:
Owner:
Next action:
Information requested (if any):
Response due / review date:
Reopen or escalation condition:
Decision maker:
Decision timestamp:
~~~

Với mỗi lần thay đổi quyết định, thêm một bản ghi mới thay vì ghi đè nội dung cũ. Lịch sử nên cho biết ai quyết định, dựa trên bằng chứng nào, khi nào và điều kiện nào được đặt ra.

## 13. Chỉ số theo dõi chất lượng trao đổi

Theo dõi một số chỉ số để nhận biết quy trình có đang giúp báo cáo tiến triển hay không:

| Chỉ số | Ý nghĩa | Cách dùng |
|---|---|---|
| Time to first response | Thời gian từ khi báo cáo được gửi đến phản hồi đầu tiên có ý nghĩa | Phát hiện báo cáo bị bỏ quên |
| Time in Need information | Thời gian báo cáo chờ bổ sung | Phát hiện câu hỏi không rõ hoặc thiếu đầu mối |
| Deferred aging | Thời gian defect ở trạng thái hoãn | Phát hiện lỗi bị trì hoãn quá lâu |
| Reopen rate after rejection | Tỷ lệ báo cáo bị từ chối rồi mở lại | Đánh giá chất lượng căn cứ từ chối |
| Reopen rate after fix | Tỷ lệ mở lại sau xác minh bản sửa | Đánh giá tiêu chí xác minh |
| Decision-change rate | Tỷ lệ quyết định thay đổi sau khi có bằng chứng mới | Xem chất lượng triage và mức độ bất định |
| Reporter feedback | Phản hồi về mức rõ ràng và hữu ích của thông báo | Cải thiện cách giao tiếp |

Không đặt mục tiêu giảm số báo cáo mở lại bằng mọi giá. Một tỷ lệ mở lại hợp lý có thể phản ánh cơ chế xem xét lại đang hoạt động. Hãy đọc chỉ số cùng severity, thời gian xử lý và chất lượng bằng chứng.

## 14. Checklist trước khi gửi quyết định

- [ ] Đã xác định rõ quyết định là từ chối, hoãn hay cần làm rõ.
- [ ] Đã kiểm tra đúng build, môi trường, yêu cầu và bằng chứng liên quan.
- [ ] Lý do được diễn đạt bằng dữ kiện, không dựa trên nhận xét cá nhân.
- [ ] Nếu từ chối, đã nêu căn cứ và hướng xử lý khác khi phù hợp.
- [ ] Nếu hoãn, đã nêu rủi ro, workaround, owner và mốc xem xét lại.
- [ ] Nếu cần làm rõ, câu hỏi cụ thể, có thể trả lời và gắn với người cung cấp.
- [ ] Đã ghi thời hạn phản hồi hoặc thời điểm cập nhật thực tế.
- [ ] Đã giải thích cách phản hồi, escalation hoặc mở lại khi có bằng chứng mới.
- [ ] Không đưa secret hoặc dữ liệu cá nhân vào thông báo.
- [ ] Đã lưu quyết định, người phê duyệt, timestamp và bằng chứng trong defect.

## Kết luận

Trao đổi về defect bị từ chối, hoãn xử lý hoặc cần làm rõ phải giúp người báo cáo hiểu trạng thái, căn cứ và bước tiếp theo. Từ chối cần dựa trên yêu cầu hoặc bằng chứng đã xác minh; hoãn cần có lý do ưu tiên, rủi ro, owner và điểm xem xét lại; yêu cầu làm rõ cần nêu câu hỏi cụ thể cùng thời hạn phản hồi. Khi lưu lịch sử quyết định, cho phép xem xét lại và giao tiếp bằng ngôn ngữ trung lập, nhóm duy trì được sự hợp tác và khả năng truy vết trong toàn bộ vòng đời xử lý lỗi.
