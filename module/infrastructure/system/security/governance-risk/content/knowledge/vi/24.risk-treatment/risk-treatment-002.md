# Risk mitigation

Risk mitigation (giảm thiểu rủi ro) là việc lựa chọn và triển khai các biện pháp nhằm giảm khả năng một kịch bản rủi ro xảy ra, giảm mức độ hậu quả khi sự kiện xảy ra hoặc đồng thời giảm cả hai. Trong an toàn thông tin, biện pháp có thể là thay đổi quy trình, phân quyền, cấu hình kỹ thuật, giám sát, đào tạo, sao lưu, ứng phó sự cố hoặc quản lý nhà cung cấp.

Trong module **SECURITY_GOVERNANCE_RISK**, giảm thiểu rủi ro giúp chuyển kết quả đánh giá thành hành động có chủ sở hữu, nguồn lực, thời hạn và bằng chứng. Mục tiêu là đưa rủi ro về mức phù hợp với khẩu vị và ngưỡng chịu đựng của tổ chức, đồng thời đáp ứng các nghĩa vụ bắt buộc. Một biện pháp chỉ được xem là có hiệu quả khi được thiết kế phù hợp, triển khai đúng phạm vi và có bằng chứng cho thấy nó vận hành như dự kiến.

## 1. Risk mitigation là gì?

Risk mitigation là phương án xử lý rủi ro tập trung vào việc giảm mức phơi lộ. Tổ chức có thể tác động đến:

- **Khả năng xảy ra:** làm giảm cơ hội hoặc điều kiện để sự kiện rủi ro xảy ra.
- **Tác động:** giới hạn phạm vi, thời gian hoặc mức độ hậu quả nếu sự kiện xảy ra.
- **Khả năng phát hiện và ứng phó:** nhận biết sự kiện sớm hơn, xử lý nhanh hơn và ngăn lan rộng.
- **Khả năng phục hồi:** khôi phục hoạt động, dữ liệu hoặc dịch vụ để giảm hậu quả kéo dài.

Ví dụ, để giảm rủi ro tài khoản nhân viên bị chiếm quyền, tổ chức có thể áp dụng MFA, giảm quyền truy cập, đào tạo chống lừa đảo, giám sát đăng nhập bất thường và thiết lập quy trình khóa tài khoản. MFA và đào tạo tác động đến khả năng xảy ra; giám sát rút ngắn thời gian phát hiện; quy trình khóa tài khoản giúp giới hạn tác động.

Giảm thiểu không có nghĩa loại bỏ hoàn toàn rủi ro. Kiểm soát có thể thất bại, bị né tránh, bị cấu hình sai hoặc không bao phủ một số trường hợp. Sau khi triển khai, tổ chức vẫn phải đánh giá residual risk (rủi ro còn lại), so sánh với ngưỡng và quyết định bước tiếp theo.

## 2. Phân biệt mitigation với các phương án xử lý rủi ro khác

Risk treatment (xử lý rủi ro) là quá trình lựa chọn và thực hiện phương án thay đổi rủi ro. Mitigation là một phương án trong số đó.

| Phương án | Mục đích | Ví dụ |
|---|---|---|
| Avoidance – Tránh rủi ro | Không bắt đầu hoặc chấm dứt hoạt động tạo ra rủi ro | Không triển khai chức năng thu thập dữ liệu nếu không thể bảo vệ phù hợp |
| Mitigation/reduction – Giảm thiểu | Giảm khả năng xảy ra hoặc tác động | Bật MFA, phân đoạn mạng, sao lưu và giám sát |
| Transfer/sharing – Chuyển giao/chia sẻ | Phân bổ một phần tổn thất hoặc trách nhiệm cho bên khác | Bảo hiểm, điều khoản bồi thường hoặc thuê dịch vụ có phân định trách nhiệm |
| Acceptance – Chấp nhận | Có chủ đích giữ lại rủi ro còn lại trong giới hạn và theo thẩm quyền | Chấp nhận rủi ro thấp có thời hạn, có chủ sở hữu và theo dõi |

Chuyển giao không loại bỏ mọi trách nhiệm. Ví dụ, thuê nhà cung cấp vận hành hệ thống không tự động chuyển hết trách nhiệm bảo vệ dữ liệu hoặc đáp ứng nghĩa vụ của tổ chức. Bảo hiểm có thể hỗ trợ một phần tổn thất tài chính nhưng không ngăn sự cố và không nhất thiết bao phủ mọi hậu quả.

Chấp nhận rủi ro cũng không phải là phương án thay thế để bỏ qua nghĩa vụ bắt buộc. Một tổ chức không thể tự phê duyệt việc không tuân thủ luật, điều kiện giấy phép hoặc điều khoản hợp đồng nếu nguồn nghĩa vụ không cho phép ngoại lệ.

Một kế hoạch xử lý có thể kết hợp nhiều phương án. Chẳng hạn, tổ chức dừng một chức năng rủi ro cao, giảm quyền truy cập ở phần còn lại, chuyển một phần trách nhiệm vận hành cho nhà cung cấp và chấp nhận có thời hạn phần residual risk nằm trong thẩm quyền.

## 3. Khi nào nên chọn giảm thiểu?

Giảm thiểu phù hợp khi tổ chức vẫn cần thực hiện hoạt động nhưng rủi ro hiện tại vượt khẩu vị, ngưỡng chịu đựng hoặc mức mà lãnh đạo mong muốn. Đây cũng là lựa chọn khi có biện pháp khả thi để giảm khả năng xảy ra hoặc hậu quả.

Các dấu hiệu thường gặp:

- Rủi ro có thể giảm bằng kiểm soát kỹ thuật hoặc quy trình.
- Hoạt động cần tiếp tục vì có giá trị nghiệp vụ.
- Có khoảng trống kiểm soát đã được xác định.
- Rủi ro còn lại sau biện pháp dự kiến có thể nằm trong ngưỡng.
- Chi phí, thời gian và tác động triển khai có thể quản lý được.
- Nghĩa vụ hoặc cam kết yêu cầu tổ chức áp dụng biện pháp bảo vệ cụ thể.

Không nên mặc định mitigation luôn là lựa chọn tốt nhất. Nếu không thể giảm rủi ro xuống mức chấp nhận được, tổ chức cần xem xét thay đổi hoạt động, tránh rủi ro hoặc dừng hoạt động liên quan. Nếu biện pháp giảm thiểu không khả thi ngay, cần có kiểm soát tạm thời, thời hạn và quyết định của cấp có thẩm quyền.

## 4. Bắt đầu từ kịch bản rủi ro cụ thể

Không thể chọn kiểm soát tốt nếu rủi ro được mô tả quá chung. Kịch bản nên nêu tài sản, sự kiện, điều kiện gây ra và hậu quả đối với mục tiêu.

Một cấu trúc có thể sử dụng:

**Nguồn đe dọa hoặc nguyên nhân → điểm yếu/điều kiện → sự kiện → tài sản bị ảnh hưởng → hậu quả.**

Ví dụ:

> Kẻ tấn công sử dụng thông tin đăng nhập bị đánh cắp để truy cập tài khoản nhân viên có quyền xuất dữ liệu khách hàng. Do tài khoản chưa bật MFA và quyền xuất dữ liệu quá rộng, dữ liệu có thể bị truy cập hoặc lấy ra trái phép, gây ảnh hưởng quyền riêng tư, nghĩa vụ hợp đồng và uy tín tổ chức.

Kịch bản này cung cấp cơ sở để chọn biện pháp:

- MFA tác động đến việc sử dụng thông tin đăng nhập bị đánh cắp.
- Giới hạn quyền và kiểm soát xuất dữ liệu làm giảm phạm vi dữ liệu có thể bị lấy.
- Cảnh báo tải dữ liệu bất thường hỗ trợ phát hiện sớm.
- Quy trình khóa tài khoản và ứng phó sự cố giới hạn thời gian truy cập.
- Mã hóa và kiểm soát chia sẻ có thể giảm một số hậu quả tùy đường truy cập.

Nếu chỉ ghi “rủi ro lộ dữ liệu”, nhóm triển khai khó biết nên ưu tiên bảo vệ tài khoản, ứng dụng, dữ liệu hay quy trình chia sẻ. Một kịch bản rõ giúp kiểm soát nhắm đúng nguyên nhân và hậu quả.

## 5. Xác định mục tiêu giảm thiểu

Trước khi chọn biện pháp, cần xác định kết quả cần đạt. Mục tiêu nên gắn với mức rủi ro, tài sản, phạm vi và tiêu chí có thể xác minh.

Ví dụ mục tiêu:

- Giảm quyền truy cập trái phép vào dữ liệu khách hàng.
- Giới hạn số bản ghi có thể xuất trong một phiên làm việc.
- Phát hiện truy cập bất thường trong thời gian mục tiêu.
- Khôi phục dịch vụ quan trọng trong RTO đã được phê duyệt.
- Bảo đảm mọi tài khoản đặc quyền thuộc phạm vi được quản lý và rà soát.
- Đưa residual risk xuống mức phù hợp với khẩu vị và nghĩa vụ áp dụng.

Mục tiêu không nên chỉ là “triển khai công cụ X”. Việc mua và cài đặt công cụ là đầu ra dự án; kết quả quản trị là mức phơi lộ được giảm và kiểm soát hoạt động có hiệu quả.

Một mục tiêu tốt thường nêu:

1. Rủi ro hoặc kịch bản cần xử lý.
2. Tài sản, hệ thống và đối tượng thuộc phạm vi.
3. Khả năng xảy ra hoặc tác động cần giảm.
4. Mức hoặc tiêu chí kết quả mong muốn.
5. Thời hạn và người chịu trách nhiệm.
6. Bằng chứng dùng để xác minh.

## 6. Chọn kiểm soát tác động đúng nguyên nhân

Một biện pháp chỉ có giá trị khi nó xử lý được nguyên nhân hoặc làm giảm hậu quả của kịch bản. Không nên chọn kiểm soát chỉ vì công cụ đang phổ biến hoặc dễ mua.

Có thể phân nhóm kiểm soát theo chức năng:

| Loại kiểm soát | Vai trò | Ví dụ |
|---|---|---|
| Preventive – Phòng ngừa | Ngăn sự kiện hoặc làm giảm khả năng xảy ra | MFA, phân quyền tối thiểu, cấu hình an toàn, đào tạo |
| Detective – Phát hiện | Nhận biết sự kiện hoặc sai lệch | SIEM, cảnh báo, rà soát quyền, phát hiện bất thường |
| Corrective – Khắc phục | Sửa trạng thái hoặc loại bỏ điểm yếu | Vá lỗ hổng, thu hồi quyền, sửa cấu hình |
| Responsive – Ứng phó | Hạn chế phạm vi và thời gian sự cố | Cô lập thiết bị, khóa tài khoản, quy trình ứng phó |
| Recovery – Phục hồi | Khôi phục dữ liệu và hoạt động | Sao lưu, dự phòng, diễn tập khôi phục |

Một kiểm soát có thể thuộc nhiều nhóm tùy cách sử dụng. Ví dụ, phân đoạn mạng có thể ngăn di chuyển ngang và giới hạn tác động khi một vùng bị xâm nhập. Quan trọng là nêu rõ cơ chế kiểm soát làm thay đổi kịch bản ra sao.

## 7. Đánh giá các lựa chọn kiểm soát

Với mỗi lựa chọn, cần xem xét hiệu quả dự kiến, khả năng triển khai và chi phí toàn vòng đời.

Các tiêu chí tham khảo:

- Mức độ giảm khả năng xảy ra hoặc tác động.
- Mức độ bao phủ tài sản, người dùng, dữ liệu và môi trường.
- Khả năng tích hợp với kiến trúc hiện tại.
- Mức độ phức tạp và năng lực vận hành cần thiết.
- Chi phí mua sắm, triển khai, vận hành và bảo trì.
- Thời gian đưa vào sử dụng.
- Tác động đến trải nghiệm người dùng và quy trình nghiệp vụ.
- Rủi ro mới do chính biện pháp tạo ra.
- Khả năng cung cấp bằng chứng và kiểm tra hiệu quả.
- Phụ thuộc vào nhà cung cấp hoặc nhân sự chủ chốt.

Có thể so sánh các phương án theo bảng:

| Tiêu chí | Phương án A | Phương án B |
|---|---|---|
| Giảm khả năng xảy ra | Cao/trung bình/thấp theo đánh giá | Cao/trung bình/thấp theo đánh giá |
| Giảm tác động | Phạm vi hậu quả được giới hạn ra sao | Phạm vi hậu quả được giới hạn ra sao |
| Thời gian triển khai | Ước lượng và phụ thuộc | Ước lượng và phụ thuộc |
| Chi phí toàn vòng đời | Đầu tư và vận hành | Đầu tư và vận hành |
| Tác động nghiệp vụ | Thay đổi đối với người dùng và quy trình | Thay đổi đối với người dùng và quy trình |
| Bằng chứng hiệu quả | Chỉ số, log, kiểm thử | Chỉ số, log, kiểm thử |
| Rủi ro còn lại | Kịch bản vẫn có thể xảy ra | Kịch bản vẫn có thể xảy ra |

Không nên dùng điểm tổng hợp để che khuất điều kiện bắt buộc. Nếu một biện pháp là yêu cầu pháp lý hoặc điều khoản hợp đồng, chi phí cao không tự động cho phép bỏ qua; tổ chức cần tìm phương án đáp ứng phù hợp hoặc xử lý theo cơ chế hợp lệ.

## 8. Phân biệt kiểm soát hiện hữu, kiểm soát mới và kiểm soát dự kiến

Khi lập kế hoạch, cần ghi trạng thái kiểm soát chính xác để tránh báo cáo mức rủi ro thấp hơn thực tế.

- **Kiểm soát hiện hữu:** đã được thiết kế và triển khai; cần xác minh mức độ vận hành trước khi tính hiệu quả.
- **Kiểm soát mới đang triển khai:** công việc đã bắt đầu nhưng chưa bao phủ đủ phạm vi hoặc chưa vận hành ổn định.
- **Kiểm soát dự kiến:** mới nằm trong kế hoạch hoặc đề xuất, chưa được triển khai.
- **Kiểm soát đã xác minh:** có bằng chứng cho thấy thiết kế, phạm vi triển khai và hoạt động đáp ứng tiêu chí đã xác định.

Một kiểm soát dự kiến không được tính như thể đã giảm rủi ro. Nếu kế hoạch MFA sẽ hoàn thành trong tháng tới, mức rủi ro hiện tại vẫn phải phản ánh các tài khoản chưa được bảo vệ cho đến khi triển khai và xác minh xong.

Báo cáo nên tách rõ inherent risk, current risk, residual risk thực tế và residual risk dự kiến sau kế hoạch. Điều này giúp người phê duyệt hiểu trạng thái hiện tại và kết quả kỳ vọng.

## 9. Xác định hiệu lực thiết kế, triển khai và vận hành

Một kiểm soát cần được đánh giá trên ba khía cạnh:

1. **Thiết kế:** biện pháp có xử lý đúng nguyên nhân hoặc hậu quả của kịch bản không?
2. **Triển khai:** biện pháp đã áp dụng đúng tài sản, hệ thống, người dùng và môi trường chưa?
3. **Vận hành:** biện pháp có hoạt động nhất quán, đúng tần suất và tạo kết quả mong đợi không?

Ví dụ, chính sách quy định rà soát quyền mỗi quý là bằng chứng về thiết kế. Danh sách hệ thống đã cấu hình chu kỳ rà soát là bằng chứng triển khai một phần. Hồ sơ các kỳ rà soát, xác nhận của chủ sở hữu, ticket thu hồi quyền và kiểm tra mẫu là bằng chứng hỗ trợ đánh giá vận hành.

| Tình trạng | Cách phản ánh |
|---|---|
| Thiết kế chưa phù hợp | Không kỳ vọng kiểm soát giảm đúng kịch bản |
| Thiết kế phù hợp, chưa triển khai | Ghi nhận kế hoạch; chưa giảm mức rủi ro hiện tại |
| Đã triển khai một phần | Chỉ tính hiệu quả cho phạm vi đã xác minh |
| Đã triển khai, chưa có bằng chứng vận hành | Ghi rõ giới hạn; không giả định hiệu quả đầy đủ |
| Vận hành và có bằng chứng | Đánh giá mức giảm theo kết quả và phạm vi |
| Có ngoại lệ hoặc thất bại | Điều chỉnh hiệu quả, bổ sung hành động hoặc kiểm soát bù đắp |

Không nên chỉ kiểm tra rằng công cụ “đang bật”. Cần xác định công cụ bao phủ những gì, cảnh báo có được xử lý, ngoại lệ được kiểm soát và người chịu trách nhiệm có thực hiện đúng nhiệm vụ hay không.

## 10. Kết hợp nhiều lớp kiểm soát

Defense in depth (phòng vệ nhiều lớp) là cách sử dụng nhiều biện pháp bổ trợ nhau để một kiểm soát thất bại không dẫn đến hậu quả ngay lập tức. Các lớp cần có mục tiêu rõ và không phụ thuộc hoàn toàn vào cùng một điểm lỗi.

Ví dụ giảm rủi ro ransomware:

- Quản lý danh tính và MFA giảm khả năng chiếm tài khoản.
- Vá lỗ hổng và cấu hình an toàn giảm điểm xâm nhập.
- Phân đoạn mạng hạn chế lan rộng.
- EDR và giám sát giúp phát hiện hoạt động bất thường.
- Sao lưu độc lập hỗ trợ phục hồi dữ liệu.
- Kế hoạch ứng phó giúp cô lập, điều tra và khôi phục.

Nhiều lớp không có nghĩa là tự động an toàn. Nếu mọi lớp đều phụ thuộc vào cùng một tài khoản quản trị hoặc nền tảng định danh, một sự cố chung có thể vô hiệu hóa chúng. Cần kiểm tra tính độc lập, phụ thuộc, quyền quản trị và khả năng vận hành khi một thành phần bị lỗi.

## 11. Ưu tiên biện pháp theo mức rủi ro

Tổ chức thường có nhiều rủi ro và nguồn lực giới hạn. Việc ưu tiên cần dựa trên mức rủi ro, nghĩa vụ, tác động và tính cấp thiết.

Các yếu tố nên xem xét:

- Mức residual risk hiện tại so với khẩu vị và ngưỡng.
- Mức độ nghiêm trọng nếu sự kiện xảy ra.
- Nghĩa vụ pháp lý, hợp đồng hoặc điều kiện giấy phép.
- Tài sản và quy trình trọng yếu bị ảnh hưởng.
- Khả năng khai thác và mức phơi lộ hiện tại.
- Tốc độ rủi ro có thể tăng.
- Tính khả thi, thời gian và chi phí triển khai.
- Phụ thuộc và rủi ro do trì hoãn.
- Mức độ chắc chắn của bằng chứng.

Có thể chia ưu tiên thành khẩn cấp, cao, trung bình và thấp, nhưng cần định nghĩa tiêu chí. Rủi ro có hậu quả nghiêm trọng hoặc liên quan nghĩa vụ bắt buộc có thể cần xử lý ngay dù điểm tổng hợp không cao.

Không nên chỉ ưu tiên dựa trên chi phí thấp hoặc khả năng triển khai nhanh. Một biện pháp dễ làm nhưng không xử lý nguyên nhân chính sẽ không giảm rủi ro như mong muốn.

## 12. Lập kế hoạch xử lý rủi ro

Risk treatment plan (kế hoạch xử lý rủi ro) chuyển phương án đã chọn thành các công việc có thể quản lý và xác minh.

Kế hoạch nên có:

- Mã và mô tả kịch bản rủi ro.
- Mục tiêu xử lý và mức rủi ro hiện tại.
- Biện pháp được lựa chọn và lý do.
- Kiểm soát mới hoặc thay đổi kiểm soát hiện hữu.
- Chủ sở hữu rủi ro và người chịu trách nhiệm từng hành động.
- Phạm vi, mốc triển khai và thời hạn.
- Ngân sách, nhân lực, công cụ và phụ thuộc.
- Rủi ro triển khai và biện pháp kiểm soát tạm thời.
- Tiêu chí nghiệm thu và bằng chứng cần tạo.
- Residual risk dự kiến và cách xác minh sau triển khai.
- Người phê duyệt, trạng thái và lịch báo cáo.

Ví dụ:

| Hành động | Chủ sở hữu | Thời hạn | Bằng chứng hoàn thành |
|---|---|---|---|
| Bật MFA cho tài khoản đặc quyền | IAM | Theo kế hoạch được duyệt | Báo cáo phạm vi, cấu hình và kết quả kiểm tra |
| Rà soát quyền truy cập CRM | Chủ sở hữu CRM | Theo chu kỳ dự án | Danh sách quyền, xác nhận và ticket thu hồi |
| Cấu hình cảnh báo xuất dữ liệu lớn | SOC/An toàn thông tin | Theo kế hoạch được duyệt | Quy tắc cảnh báo, kiểm thử và log xử lý |
| Diễn tập khóa tài khoản bị chiếm | Ứng phó sự cố | Sau triển khai | Biên bản diễn tập và hành động cải tiến |

Thời hạn cần được xác định theo mức rủi ro, năng lực và nghĩa vụ áp dụng; bảng chỉ minh họa cách phân công, không phải lịch bắt buộc.

## 13. Phân định trách nhiệm trong hoạt động mitigation

Giảm thiểu rủi ro cần phối hợp giữa nhiều vai trò. Không nên giao toàn bộ trách nhiệm cho bộ phận an toàn thông tin nếu rủi ro phát sinh trong quy trình nghiệp vụ hoặc tài sản thuộc đơn vị khác.

| Vai trò | Trách nhiệm |
|---|---|
| Risk owner | Chịu trách nhiệm về rủi ro, lựa chọn hoặc trình phương án xử lý và theo dõi residual risk |
| Asset/System owner | Xác định yêu cầu bảo vệ, phạm vi tài sản và phối hợp triển khai |
| Control owner | Thiết kế, vận hành và cung cấp bằng chứng về kiểm soát |
| Đơn vị thực hiện | Hoàn thành hành động theo kế hoạch, báo cáo trở ngại và kết quả |
| An toàn thông tin | Tư vấn biện pháp, tiêu chuẩn kỹ thuật, giám sát và thách thức phù hợp |
| Quản lý rủi ro/tuân thủ | Hỗ trợ phương pháp, tổng hợp, theo dõi và báo cáo |
| Mua sắm/pháp chế | Hỗ trợ hợp đồng, nghĩa vụ và điều kiện nhà cung cấp |
| Cấp phê duyệt | Phê duyệt nguồn lực, ngoại lệ và chấp nhận rủi ro theo thẩm quyền |
| Kiểm toán nội bộ | Đánh giá độc lập; không nhận trách nhiệm vận hành kiểm soát mà sau đó phải kiểm toán |

Một hành động có thể có người thực hiện và người chịu trách nhiệm cuối cùng khác nhau. Ma trận RACI có thể giúp làm rõ vai trò, nhưng cần bảo đảm mỗi kết quả có một người chịu trách nhiệm cuối cùng và điểm bàn giao rõ.

## 14. Đánh giá chi phí và lợi ích

Chi phí mitigation không chỉ là giá mua công cụ. Cần tính toàn bộ chi phí trong vòng đời:

- Mua sắm, bản quyền hoặc thuê bao.
- Tích hợp và triển khai.
- Nhân sự vận hành, giám sát và hỗ trợ.
- Bảo trì, nâng cấp, kiểm thử và đào tạo.
- Chi phí chuyển đổi và gián đoạn khi triển khai.
- Chi phí phụ thuộc nhà cung cấp và thoát khỏi dịch vụ.
- Chi phí cơ hội do thay đổi quy trình hoặc giảm tiện ích.

Lợi ích có thể gồm giảm khả năng xảy ra, giảm tổn thất khi sự kiện xảy ra, giảm thời gian phục hồi, đáp ứng nghĩa vụ và tăng độ tin cậy. Nếu tổ chức có mô hình ALE, có thể tham khảo mức giảm tổn thất kỳ vọng, nhưng cần ghi rõ giả định và bất định.

\[
\text{Lợi ích ròng ước lượng}
=
\text{Tổn thất kỳ vọng giảm được}
-
\text{Chi phí kiểm soát}
\]

Đây chỉ là một góc nhìn tài chính. Quyết định còn phải cân nhắc nghĩa vụ bắt buộc, an toàn con người, tác động phi tài chính, khẩu vị rủi ro và chiến lược. Không nên loại bỏ một biện pháp cần thiết chỉ vì lợi ích tài chính ước lượng thấp hơn chi phí.

## 15. Quản lý rủi ro phát sinh từ chính biện pháp mitigation

Một kiểm soát mới có thể tạo ra rủi ro khác. Ví dụ:

- MFA gây khóa tài khoản hàng loạt nếu quy trình khôi phục không sẵn sàng.
- Công cụ giám sát thu thập quá nhiều dữ liệu cá nhân.
- Phân đoạn mạng làm gián đoạn kết nối nghiệp vụ nếu quy tắc sai.
- Sao lưu tập trung tạo mục tiêu hấp dẫn cho kẻ tấn công.
- Dịch vụ bảo mật thuê ngoài tạo phụ thuộc mới vào nhà cung cấp.
- Kiểm soát phê duyệt quá chặt làm chậm hoạt động thiết yếu.
- Cảnh báo quá nhiều gây mệt mỏi và bỏ sót cảnh báo quan trọng.

Trước khi triển khai, cần đánh giá tác động đến kiến trúc, quy trình, quyền riêng tư, tính sẵn sàng, khả năng vận hành và các kiểm soát khác. Nên thử nghiệm trên phạm vi phù hợp, có kế hoạch quay lui và người có thẩm quyền chấp thuận thay đổi.

Sau triển khai, theo dõi cả rủi ro ban đầu lẫn rủi ro mới. Một biện pháp chỉ có lợi khi mức giảm rủi ro tổng thể lớn hơn rủi ro và chi phí mà nó tạo ra.

## 16. Triển khai theo giai đoạn và kiểm soát thay đổi

Với hệ thống trọng yếu, không nên áp dụng thay đổi diện rộng mà không đánh giá ảnh hưởng. Có thể triển khai theo giai đoạn:

1. Xác định phạm vi thử nghiệm và điều kiện thành công.
2. Chuẩn bị môi trường, dữ liệu và phương án quay lui.
3. Thử nghiệm với nhóm hoặc hệ thống đại diện.
4. Kiểm tra chức năng, hiệu năng, bảo mật và tác động nghiệp vụ.
5. Ghi nhận lỗi, ngoại lệ và phản hồi.
6. Điều chỉnh cấu hình hoặc quy trình.
7. Phê duyệt mở rộng theo từng đợt.
8. Theo dõi sau triển khai và xác nhận ổn định.

Mỗi thay đổi cần theo quy trình quản lý thay đổi của tổ chức. Nếu biện pháp liên quan đến quyền đặc quyền, dữ liệu nhạy cảm hoặc dịch vụ quan trọng, cần kiểm tra phê duyệt, phân tách nhiệm vụ, thời gian triển khai và cách phục hồi khi thất bại.

Không nên coi việc hoàn tất cài đặt là hoàn thành mitigation. Cần xác minh kiểm soát được cấu hình đúng, bao phủ phạm vi và tạo kết quả theo mục tiêu.

## 17. Kiểm soát tạm thời và xử lý khi chậm tiến độ

Có thể không triển khai ngay biện pháp dài hạn do phụ thuộc ngân sách, nhà cung cấp hoặc thay đổi kiến trúc. Khi đó, cần đánh giá biện pháp tạm thời để giảm rủi ro trong thời gian chờ.

Ví dụ, trước khi hoàn tất MFA cho mọi tài khoản, tổ chức có thể giới hạn truy cập quản trị qua VPN hoặc jump host được kiểm soát, giảm số tài khoản đặc quyền, tăng giám sát và yêu cầu xác nhận truy cập. Biện pháp tạm thời phải có chủ sở hữu, phạm vi, thời hạn và kế hoạch thay thế.

Khi hành động bị trễ:

- Cập nhật trạng thái và lý do.
- Đánh giá mức rủi ro hiện tại có tăng không.
- Xác định kiểm soát tạm thời còn hiệu lực.
- Báo cáo cấp có thẩm quyền nếu vượt ngưỡng hoặc ảnh hưởng nghĩa vụ.
- Điều chỉnh nguồn lực, phạm vi hoặc kế hoạch.
- Ghi ngày hoàn thành mới và người chịu trách nhiệm.

Không được tự động hạ mức rủi ro chỉ vì đã có kế hoạch hoặc gia hạn thời hạn.

## 18. Xác định residual risk sau mitigation

Sau khi triển khai, tổ chức cần đánh giá lại rủi ro dựa trên kiểm soát thực sự hoạt động.

Các bước:

1. Xác nhận kịch bản và phạm vi vẫn phù hợp.
2. Liệt kê kiểm soát đã triển khai.
3. Kiểm tra thiết kế, phạm vi triển khai và hiệu lực vận hành.
4. Ghi ngoại lệ, điểm yếu và phụ thuộc.
5. Đánh giá lại khả năng xảy ra.
6. Đánh giá lại tác động.
7. Áp dụng tiêu chí hoặc ma trận đã phê duyệt.
8. So sánh residual risk với khẩu vị và ngưỡng.
9. Xác định xử lý bổ sung hoặc trình chấp nhận theo thẩm quyền.
10. Ghi ngày rà soát và sự kiện kích hoạt đánh giá lại.

Cần phân biệt residual risk dự kiến với residual risk thực tế. Mức dự kiến được tính khi lập kế hoạch; mức thực tế chỉ được xác định sau khi kiểm soát triển khai và có bằng chứng phù hợp.

Nếu kiểm soát chỉ bao phủ 80% tài khoản trong phạm vi, không thể áp dụng hiệu quả đó cho 100%. Nếu kiểm soát hoạt động tốt nhưng tác động khi sự cố xảy ra vẫn nghiêm trọng, residual risk có thể vẫn cao.

## 19. Chấp nhận residual risk và thẩm quyền

Khi residual risk nằm trong giới hạn được phép, Risk owner có thể trình người có thẩm quyền xem xét chấp nhận. Quyết định cần dựa trên thông tin đầy đủ và không được hiểu là rủi ro đã biến mất.

Hồ sơ chấp nhận nên nêu:

- Kịch bản, tài sản và phạm vi.
- Mức rủi ro trước và sau xử lý.
- Kiểm soát đã triển khai và bằng chứng hiệu quả.
- Rủi ro còn lại và giới hạn.
- Lý do chấp nhận thay vì xử lý thêm.
- Người chịu trách nhiệm theo dõi.
- Cấp phê duyệt và căn cứ thẩm quyền.
- Thời hạn, điều kiện và lịch rà soát.
- Sự kiện làm quyết định hết hiệu lực hoặc phải đánh giá lại.

Không được dùng chấp nhận rủi ro để bỏ qua nghĩa vụ bắt buộc. Nếu rủi ro vượt khẩu vị, cần xử lý thêm, giới hạn hoạt động hoặc trình cấp cao hơn theo cơ chế quản trị.

## 20. Giám sát hiệu quả của biện pháp

Mitigation cần được theo dõi sau khi đưa vào vận hành. Chỉ số nên phản ánh kết quả kiểm soát và mức phơi lộ, không chỉ số lượng hoạt động đã thực hiện.

Một số chỉ số tham khảo:

| Nhóm | Chỉ số | Ý nghĩa |
|---|---|---|
| Bao phủ | Tỷ lệ tài sản/tài khoản thuộc phạm vi đã được kiểm soát | Phát hiện phần bị bỏ sót |
| Hiệu lực | Tỷ lệ kiểm soát trọng yếu đạt kiểm tra | Đánh giá vận hành |
| Phát hiện | Thời gian trung bình phát hiện sự kiện | Đo khả năng nhận biết |
| Ứng phó | Thời gian khóa tài khoản/cô lập thiết bị | Đo tốc độ giới hạn tác động |
| Khắc phục | Tỷ lệ hành động hoàn thành đúng hạn | Theo dõi thực hiện kế hoạch |
| Ngoại lệ | Số ngoại lệ quá hạn hoặc chưa được phê duyệt | Nhận diện rủi ro tồn đọng |
| Kết quả | Số sự cố lặp lại hoặc mức tổn thất theo kịch bản | Đánh giá xu hướng rủi ro |
| Phục hồi | Tỷ lệ thử nghiệm khôi phục đạt RTO/RPO | Xác minh khả năng phục hồi |

Mỗi chỉ số cần có định nghĩa, công thức, nguồn dữ liệu, chủ sở hữu, tần suất và ngưỡng hành động. Một chỉ số tốt phải dẫn đến hành động khi kết quả không đạt.

Không nên dùng “số lượng công cụ đã cài đặt” hoặc “số khóa đào tạo” làm bằng chứng duy nhất về hiệu quả. Cần xem người dùng có hoàn thành, cấu hình có bao phủ, cảnh báo có được xử lý và rủi ro có giảm hay không.

## 21. Bằng chứng về hoạt động giảm thiểu

Bằng chứng cho phép người quản lý, chức năng giám sát và kiểm toán xác minh biện pháp đã được triển khai và vận hành.

Bằng chứng có thể gồm:

- Quyết định lựa chọn phương án xử lý và phê duyệt nguồn lực.
- Kế hoạch xử lý với chủ sở hữu, thời hạn và tiêu chí hoàn thành.
- Thiết kế kiểm soát, cấu hình và tài liệu triển khai.
- Danh sách tài sản, tài khoản hoặc hệ thống thuộc phạm vi.
- Ticket thay đổi, phê duyệt và kết quả kiểm thử.
- Nhật ký, báo cáo giám sát và cảnh báo được xử lý.
- Kết quả kiểm tra mẫu hoặc đánh giá độc lập.
- Hồ sơ đào tạo, diễn tập và phản hồi người dùng.
- Đánh giá residual risk và quyết định chấp nhận.
- Chỉ số theo dõi, ngoại lệ và hành động khắc phục.

Bằng chứng cần có nguồn gốc, thời điểm, phạm vi, người tạo hoặc phê duyệt và khả năng truy xuất. Một ảnh chụp cấu hình tại một thời điểm không chứng minh kiểm soát vận hành liên tục. Cần kết hợp dữ liệu cấu hình, nhật ký và kết quả kiểm tra phù hợp.

## 22. Ví dụ thực hành: Giảm rủi ro chiếm quyền tài khoản

Một doanh nghiệp sử dụng hệ thống CRM chứa dữ liệu khách hàng. Đánh giá cho thấy một số tài khoản nhân viên chưa bật MFA, quyền xuất dữ liệu rộng và cảnh báo đăng nhập chưa được theo dõi liên tục.

**Kịch bản:** kẻ tấn công lấy thông tin đăng nhập qua phishing, đăng nhập vào tài khoản nhân viên và xuất dữ liệu khách hàng.

**Mục tiêu mitigation:** giảm khả năng chiếm quyền thành công, giới hạn lượng dữ liệu có thể truy cập và rút ngắn thời gian phát hiện.

**Biện pháp:**

1. Bật MFA cho tài khoản người dùng và tài khoản đặc quyền trong phạm vi.
2. Rà soát và giới hạn quyền theo vai trò.
3. Tách quyền xem, sửa và xuất dữ liệu.
4. Cảnh báo khi tải dữ liệu vượt ngưỡng hoặc đăng nhập từ điều kiện bất thường.
5. Thiết lập quy trình khóa tài khoản và điều tra.
6. Đào tạo người dùng nhận diện phishing và báo cáo kịp thời.

**Triển khai:** IAM chịu trách nhiệm cấu hình MFA; chủ sở hữu CRM phê duyệt vai trò; SOC theo dõi cảnh báo; bộ phận nghiệp vụ xác nhận nhu cầu truy cập.

**Xác minh:** kiểm tra danh sách tài khoản, báo cáo MFA, ma trận quyền, log xuất dữ liệu, kết quả kiểm thử cảnh báo và ticket xử lý.

**Residual risk:** vẫn có thể tồn tại rủi ro chiếm phiên, tài khoản dịch vụ hoặc truy cập của nhà cung cấp. Các trường hợp này cần được ghi nhận và xử lý riêng. Không được kết luận rủi ro đã hết chỉ vì MFA đã bật.

## 23. Ví dụ thực hành: Giảm rủi ro ransomware và gián đoạn dịch vụ

Một hệ thống xử lý đơn hàng có nguy cơ bị ransomware làm mã hóa dữ liệu và ngừng hoạt động.

**Mục tiêu:** giảm khả năng mã độc xâm nhập và lan rộng, đồng thời bảo đảm dữ liệu và dịch vụ có thể phục hồi trong mục tiêu đã phê duyệt.

**Biện pháp phòng ngừa:**

- Vá lỗ hổng và quản lý cấu hình an toàn.
- MFA cho tài khoản quản trị và truy cập từ xa.
- Giới hạn quyền ghi và quyền quản trị.
- Phân đoạn mạng giữa người dùng, máy chủ và vùng sao lưu.
- Bảo vệ email và thiết bị đầu cuối.

**Biện pháp phát hiện và ứng phó:**

- EDR và giám sát hành vi bất thường.
- Cảnh báo hoạt động mã hóa hàng loạt.
- Quy trình cô lập thiết bị và khóa tài khoản.
- Kịch bản điều tra và thông báo sự cố.

**Biện pháp phục hồi:**

- Sao lưu độc lập, bảo vệ khỏi sửa đổi trái phép.
- Kiểm thử khôi phục định kỳ.
- Tài liệu hóa thứ tự phục hồi các phụ thuộc.
- Diễn tập đưa dịch vụ trở lại hoạt động.

Kết quả cần được xác minh qua báo cáo vá lỗi, cấu hình MFA, quy tắc phân đoạn, nhật ký EDR, log sao lưu và kết quả thử nghiệm khôi phục. Nếu chưa thử khôi phục toàn bộ chuỗi dịch vụ, cần ghi rõ giới hạn và không giả định RTO đã đạt.

## 24. Quy trình risk mitigation tổng thể

Một quy trình thực hành có thể triển khai theo các bước:

1. Xác nhận kịch bản, tài sản, phạm vi và mức rủi ro hiện tại.
2. Xác định mục tiêu giảm khả năng xảy ra hoặc tác động.
3. Phân tích nguyên nhân, kiểm soát hiện hữu và khoảng trống.
4. Đề xuất các phương án kiểm soát hoặc thay đổi hoạt động.
5. Đánh giá hiệu quả, chi phí, thời gian, phụ thuộc và rủi ro phát sinh.
6. Chọn phương án và xác định thẩm quyền phê duyệt.
7. Lập kế hoạch với chủ sở hữu, nguồn lực, thời hạn và bằng chứng.
8. Triển khai, thử nghiệm và quản lý thay đổi.
9. Xác minh thiết kế, phạm vi triển khai và hiệu lực vận hành.
10. Đánh giá residual risk và so sánh với khẩu vị.
11. Xử lý bổ sung hoặc trình chấp nhận theo thẩm quyền.
12. Theo dõi chỉ số, ngoại lệ và sự kiện kích hoạt đánh giá lại.

~~~mermaid
flowchart TD
    A[Xác nhận kịch bản và mức rủi ro] --> B[Đặt mục tiêu giảm thiểu]
    B --> C[Phân tích nguyên nhân và khoảng trống]
    C --> D[Đề xuất các biện pháp]
    D --> E[Đánh giá hiệu quả, chi phí và rủi ro mới]
    E --> F[Chọn phương án và phê duyệt]
    F --> G[Lập kế hoạch, giao chủ sở hữu]
    G --> H[Triển khai và kiểm thử]
    H --> I{Kiểm soát đạt tiêu chí?}
    I -->|Chưa| J[Khắc phục hoặc điều chỉnh]
    J --> H
    I -->|Đạt| K[Xác minh vận hành]
    K --> L[Đánh giá residual risk]
    L --> M{Trong khẩu vị và ngưỡng?}
    M -->|Không| D
    M -->|Có| N[Chấp nhận theo thẩm quyền]
    N --> O[Theo dõi và đánh giá lại]
    O --> C
~~~

Quy trình cần xác định điểm dừng và điều kiện chuyển cấp. Nếu kiểm soát không đạt hoặc rủi ro vượt ngưỡng, không nên đóng kế hoạch chỉ vì dự án đã kết thúc.

## 25. Những sai lầm thường gặp

- Chọn công cụ trước khi mô tả rõ kịch bản rủi ro.
- Chỉ tập trung giảm khả năng xảy ra mà bỏ qua tác động và phục hồi.
- Coi mitigation là loại bỏ hoàn toàn rủi ro.
- Tính kiểm soát dự kiến như kiểm soát đang vận hành.
- Chỉ xác nhận công cụ đã cài đặt mà không kiểm tra phạm vi và hiệu lực.
- Giao toàn bộ trách nhiệm cho bộ phận an toàn thông tin.
- Không xem xét rủi ro phát sinh do kiểm soát mới.
- Ưu tiên theo chi phí thấp thay vì mức rủi ro và nghĩa vụ.
- Không có chủ sở hữu, thời hạn hoặc tiêu chí nghiệm thu.
- Không chuẩn bị kiểm soát tạm thời khi kế hoạch bị chậm.
- Giảm điểm rủi ro trước khi có bằng chứng.
- Chấp nhận residual risk vượt thẩm quyền hoặc không có thời hạn.
- Không theo dõi chỉ số, ngoại lệ và sự cố sau triển khai.
- Đóng hành động khi chưa xác minh kết quả thực tế.

## 26. Danh sách tự rà soát kế hoạch mitigation

| Câu hỏi | Bằng chứng hoặc hành động cần có |
|---|---|
| Kịch bản và phạm vi đã rõ chưa? | Mô tả rủi ro, tài sản, hệ thống và quy trình |
| Mục tiêu giảm thiểu có đo được không? | Tiêu chí khả năng, tác động, phạm vi hoặc thời gian |
| Biện pháp có xử lý đúng nguyên nhân không? | Liên kết giữa kịch bản, điểm yếu và kiểm soát |
| Đã xem xét nhiều phương án chưa? | So sánh hiệu quả, chi phí, thời gian và phụ thuộc |
| Kiểm soát hiện hữu và mới được phân biệt chưa? | Trạng thái thiết kế, triển khai và vận hành |
| Rủi ro phát sinh từ kiểm soát đã được xem xét chưa? | Đánh giá tác động, quyền riêng tư và tính sẵn sàng |
| Chủ sở hữu và thẩm quyền đã rõ chưa? | Risk owner, control owner, người phê duyệt |
| Kế hoạch có nguồn lực và thời hạn không? | Ngân sách, nhân lực, mốc và phụ thuộc |
| Tiêu chí nghiệm thu có cụ thể không? | Kiểm thử, phạm vi bao phủ và bằng chứng |
| Có phương án tạm thời nếu chậm tiến độ không? | Kiểm soát bù đắp, thời hạn và leo thang |
| Residual risk đã được đánh giá lại chưa? | Bằng chứng vận hành và ma trận rủi ro |
| Quyết định chấp nhận có đúng thẩm quyền không? | Hồ sơ phê duyệt và thời hạn |
| Có cơ chế giám sát sau triển khai không? | Chỉ số, ngưỡng, báo cáo và lịch rà soát |

## 27. Tự kiểm tra kết quả học tập

Sau khi hoàn thành bài học, người học cần có khả năng:

1. Giải thích risk mitigation và phân biệt với tránh, chuyển giao/chia sẻ và chấp nhận rủi ro.
2. Viết kịch bản rủi ro cụ thể làm cơ sở lựa chọn kiểm soát.
3. Xác định mục tiêu giảm khả năng xảy ra, tác động hoặc thời gian phục hồi.
4. Chọn biện pháp phòng ngừa, phát hiện, khắc phục, ứng phó và phục hồi phù hợp.
5. Đánh giá hiệu quả, chi phí, tính khả thi, phụ thuộc và rủi ro mới của kiểm soát.
6. Phân biệt kiểm soát hiện hữu, đang triển khai, dự kiến và đã xác minh.
7. Đánh giá thiết kế, triển khai và hiệu lực vận hành.
8. Lập kế hoạch xử lý có chủ sở hữu, nguồn lực, thời hạn và tiêu chí nghiệm thu.
9. Xác định residual risk và trình chấp nhận đúng thẩm quyền.
10. Theo dõi hiệu quả bằng chỉ số, bằng chứng và sự kiện kích hoạt đánh giá lại.

Risk mitigation giúp tổ chức biến đánh giá rủi ro thành các biện pháp có thể thực hiện và kiểm chứng. Khi kiểm soát được lựa chọn theo kịch bản, có chủ sở hữu, được triển khai đúng phạm vi và xác minh bằng bằng chứng, tổ chức có thể giảm mức phơi lộ một cách có trách nhiệm, giải thích residual risk và điều chỉnh hành động khi bối cảnh thay đổi.
