# Xác định residual risk

Residual risk (rủi ro còn lại) là phần rủi ro vẫn tồn tại sau khi tổ chức đã áp dụng các biện pháp kiểm soát hoặc xử lý. Việc xác định residual risk giúp tổ chức hiểu mức phơi lộ thực tế còn lại, so sánh với khẩu vị và ngưỡng chịu đựng rủi ro, quyết định có cần xử lý thêm hay có thể chấp nhận theo thẩm quyền.

Trong module **SECURITY_GOVERNANCE_RISK**, đánh giá rủi ro không kết thúc khi kế hoạch xử lý được phê duyệt hoặc công cụ bảo mật được triển khai. Tổ chức cần xác minh kiểm soát có được thiết kế đúng, triển khai đủ phạm vi và vận hành hiệu quả hay không; sau đó đánh giá lại kịch bản rủi ro bằng tiêu chí nhất quán. Kết quả phải có căn cứ, chủ sở hữu, quyết định và bằng chứng để phục vụ giám sát, kiểm toán.

## 1. Residual risk là gì?

Rủi ro còn lại là mức rủi ro vẫn hiện hữu sau khi đã tính đến các biện pháp kiểm soát đang áp dụng hoặc sau khi thực hiện phương án xử lý. Kiểm soát có thể làm giảm khả năng xảy ra sự kiện, giảm tác động khi sự kiện xảy ra hoặc cả hai. Tuy nhiên, hiếm khi một biện pháp loại bỏ hoàn toàn mọi khả năng và hậu quả.

Ví dụ, tổ chức triển khai xác thực đa yếu tố (MFA) cho tài khoản quản trị để giảm nguy cơ bị chiếm quyền. MFA làm tăng khó khăn cho kẻ tấn công, nhưng vẫn còn rủi ro từ thiết bị đã bị chiếm quyền, phiên đăng nhập bị đánh cắp, cấu hình ngoại lệ hoặc tài khoản khôi phục không được bảo vệ. Phần rủi ro vẫn còn sau khi tính đến MFA và các kiểm soát liên quan chính là residual risk.

Residual risk cần được đánh giá theo một kịch bản cụ thể. Không nên ghi chung “rủi ro còn lại ở mức trung bình” nếu không xác định:

- Tài sản, dịch vụ hoặc mục tiêu nào có thể bị ảnh hưởng.
- Sự kiện nào có thể xảy ra và điều kiện nào tạo thuận lợi.
- Kiểm soát nào đang được tính đến.
- Kiểm soát đã được xác minh đến mức nào.
- Khả năng xảy ra và tác động còn lại được đánh giá theo tiêu chí nào.
- Ai chịu trách nhiệm theo dõi và ai có thẩm quyền chấp nhận.

Một quyết định chấp nhận residual risk không làm rủi ro biến mất. Nó xác nhận tổ chức hiểu mức rủi ro còn tồn tại, đã cân nhắc phương án và cho phép tiếp tục trong phạm vi, thời hạn và điều kiện được phê duyệt.

## 2. Phân biệt inherent risk, current risk và residual risk

Ba khái niệm này thường xuất hiện trong đánh giá rủi ro, nhưng cách dùng có thể khác nhau giữa các phương pháp. Tổ chức cần định nghĩa nhất quán trong tiêu chí đánh giá.

- **Inherent risk (rủi ro vốn có):** mức rủi ro của kịch bản trước khi tính đến các kiểm soát, theo phương pháp đánh giá đã chọn.
- **Current risk (rủi ro hiện tại):** mức rủi ro tại thời điểm đánh giá khi xét đến các kiểm soát hiện đang thực sự vận hành.
- **Residual risk (rủi ro còn lại):** mức rủi ro vẫn còn sau khi áp dụng các biện pháp xử lý đã thực hiện và được xác minh.

Trong một số quy trình, thuật ngữ residual risk được dùng cho rủi ro sau khi tính đến toàn bộ kiểm soát hiện hữu. Trong quy trình xử lý rủi ro, nó có thể chỉ phần còn lại sau khi triển khai kế hoạch xử lý. Vì vậy, hồ sơ cần ghi rõ trạng thái đang đánh giá: trước kiểm soát, sau kiểm soát hiện hữu hay sau hành động xử lý cụ thể.

| Trạng thái | Câu hỏi | Ví dụ |
|---|---|---|
| Inherent risk | Nếu chưa tính các kiểm soát, kịch bản có thể gây rủi ro ở mức nào? | Tài khoản quản trị có thể bị chiếm quyền và truy cập dữ liệu nhạy cảm |
| Current risk | Các kiểm soát đang vận hành làm thay đổi kịch bản ra sao? | MFA, giới hạn quyền và giám sát đăng nhập đang hoạt động |
| Residual risk sau xử lý | Sau khi hoàn thành các hành động xử lý, rủi ro nào vẫn còn? | Một số rủi ro từ chiếm phiên hoặc tài khoản khôi phục vẫn tồn tại |

Không nên dùng ba nhãn này thay thế cho nhau. Nếu báo cáo chỉ có một điểm số mà không nêu trạng thái, người đọc có thể hiểu nhầm rủi ro đã được giảm đến mức nào.

## 3. Residual risk không phải phép trừ đơn giản

Không thể luôn tính residual risk bằng cách lấy điểm inherent risk trừ đi một số điểm kiểm soát. Khả năng xảy ra và tác động không phải lúc nào cũng giảm theo tuyến tính; các kiểm soát có thể phụ thuộc lẫn nhau, có khoảng trống hoặc không vận hành như thiết kế.

Ví dụ, tổ chức có thể triển khai mã hóa dữ liệu khi lưu. Biện pháp này giúp giảm tác động của việc lấy cắp phương tiện lưu trữ, nhưng không nhất thiết giảm nguy cơ người dùng được cấp quyền hợp lệ nhưng sử dụng dữ liệu sai mục đích. Mức residual risk phụ thuộc vào kịch bản và mục tiêu bảo vệ cụ thể.

Cách làm phù hợp là:

1. Mô tả lại kịch bản sau khi tính đến kiểm soát đã xác minh.
2. Đánh giá khả năng xảy ra còn lại.
3. Đánh giá tác động còn lại.
4. Áp dụng tiêu chí và ma trận đã được tổ chức phê duyệt.
5. Ghi căn cứ, giả định và giới hạn của kết quả.

Nếu tổ chức dùng mô hình số học, phải định nghĩa cách tính, ý nghĩa thang điểm và điều kiện áp dụng. Không nên tạo công thức tùy ý hoặc dùng một phép nhân điểm số để che khuất tác động nghiêm trọng, nghĩa vụ bắt buộc hay rủi ro phụ thuộc.

## 4. Kiểm soát ảnh hưởng đến residual risk như thế nào?

Kiểm soát có thể tác động đến rủi ro theo nhiều cách:

- **Phòng ngừa:** làm giảm khả năng sự kiện xảy ra, ví dụ MFA, phân quyền tối thiểu, cấu hình an toàn và đào tạo.
- **Phát hiện:** rút ngắn thời gian phát hiện hoặc tăng khả năng nhận biết, ví dụ giám sát nhật ký và cảnh báo hành vi bất thường.
- **Ứng phó:** giới hạn phạm vi hoặc thời gian tác động, ví dụ khóa tài khoản, cô lập thiết bị và quy trình ứng phó.
- **Phục hồi:** giảm hậu quả kéo dài, ví dụ sao lưu, dự phòng và kế hoạch khôi phục.
- **Chuyển giao hoặc chia sẻ:** phân bổ một phần tổn thất hoặc trách nhiệm theo hợp đồng hoặc bảo hiểm, trong khi tổ chức vẫn giữ các nghĩa vụ của mình.

Một kịch bản có thể cần nhiều lớp kiểm soát. Chẳng hạn, MFA giúp phòng ngừa chiếm tài khoản; giám sát giúp phát hiện đăng nhập bất thường; quy trình khóa tài khoản hạn chế sự cố; sao lưu và quy trình khôi phục hỗ trợ phục hồi dữ liệu. Đánh giá residual risk phải xem xét tổng thể các lớp này và những điểm phụ thuộc giữa chúng.

Không nên giả định có nhiều kiểm soát thì residual risk chắc chắn thấp. Các kiểm soát có thể cùng dựa vào một nguồn danh tính, một nhà cung cấp hoặc một quy trình vận hành; nếu thành phần chung gặp sự cố, nhiều lớp bảo vệ có thể suy giảm cùng lúc.

## 5. Xác minh kiểm soát trước khi tính đến hiệu quả

Chỉ những kiểm soát có liên quan và có đủ căn cứ mới nên được tính đến khi đánh giá residual risk. Cần phân biệt ba khía cạnh:

1. **Thiết kế (design):** kiểm soát có được thiết kế để xử lý nguyên nhân hoặc giảm tác động của kịch bản không?
2. **Triển khai (implementation):** kiểm soát đã được áp dụng vào đúng hệ thống, dữ liệu, người dùng và phạm vi chưa?
3. **Vận hành (operating effectiveness):** kiểm soát có hoạt động đúng, đủ thường xuyên và nhất quán trong khoảng thời gian cần đánh giá không?

Ví dụ, chính sách quy định tài khoản quản trị phải bật MFA là bằng chứng về yêu cầu thiết kế. Ảnh chụp cấu hình của một tài khoản là bằng chứng về trạng thái tại một thời điểm. Danh sách toàn bộ tài khoản quản trị, báo cáo cấu hình, nhật ký xác thực và kết quả kiểm tra mẫu có thể hỗ trợ đánh giá mức độ triển khai và vận hành.

| Trạng thái kiểm soát | Cách xử lý khi đánh giá |
|---|---|
| Chưa được thiết kế | Không tính hiệu quả giảm rủi ro |
| Đã thiết kế nhưng chưa triển khai | Ghi là kế hoạch hoặc kiểm soát dự kiến; chưa tính như kiểm soát đang vận hành |
| Đã triển khai nhưng chưa có bằng chứng vận hành | Ghi rõ giới hạn xác minh; không mặc định hiệu quả đầy đủ |
| Đang vận hành và có bằng chứng phù hợp | Có thể tính đến hiệu quả theo phạm vi và thời kỳ đã xác minh |
| Vận hành nhưng có ngoại lệ hoặc phát hiện | Đánh giá mức ảnh hưởng của ngoại lệ và phần kiểm soát còn hiệu lực |
| Không còn phù hợp hoặc đã lỗi thời | Không dựa vào kiểm soát đó nếu chưa được xác nhận lại |

Nếu chỉ xác minh được một phần phạm vi, không nên áp dụng kết quả cho toàn bộ hệ thống. Hãy ghi rõ nhóm tài khoản, môi trường hoặc thời kỳ chưa được kiểm tra.

## 6. Xác định phạm vi và thời điểm đánh giá

Residual risk có ý nghĩa khi gắn với một phạm vi và thời điểm rõ ràng. Cùng một kịch bản có thể có mức rủi ro khác nhau giữa môi trường thử nghiệm và sản xuất, giữa dữ liệu công khai và dữ liệu nhạy cảm, hoặc trước và sau một thay đổi lớn.

Hồ sơ cần xác định:

- Hệ thống, tài sản, quy trình hoặc dịch vụ được đánh giá.
- Ranh giới và các thành phần phụ thuộc.
- Đơn vị, người dùng và nhà cung cấp liên quan.
- Kịch bản rủi ro cụ thể.
- Kiểm soát được tính đến và phạm vi áp dụng.
- Thời điểm hoặc khoảng thời gian đánh giá.
- Giả định, giới hạn dữ liệu và các phần chưa được xác minh.

Cần phân biệt thời điểm đánh giá với thời hạn chấp nhận. Ví dụ, đánh giá residual risk vào ngày 30 tháng 6 không có nghĩa quyết định chấp nhận tự động có hiệu lực vô thời hạn. Quyết định cần có ngày rà soát lại và sự kiện làm phát sinh đánh giá sớm hơn.

## 7. Đánh giá khả năng xảy ra còn lại

Khả năng xảy ra còn lại là khả năng kịch bản vẫn xảy ra khi tính đến các kiểm soát đã được xác minh. Việc đánh giá cần dựa trên dữ liệu và bối cảnh, không chỉ dựa vào cảm nhận rằng tổ chức đã triển khai nhiều công cụ.

Các yếu tố cần xem xét:

- Mức độ tiếp xúc với nguồn đe dọa hoặc điều kiện gây ra sự kiện.
- Khả năng khai thác điểm yếu còn tồn tại.
- Mức bao phủ thực tế của kiểm soát phòng ngừa.
- Khả năng né tránh hoặc vô hiệu hóa kiểm soát.
- Tần suất và chất lượng vận hành.
- Kết quả giám sát, sự cố và phát hiện trước đây.
- Mức độ phụ thuộc vào con người, nhà cung cấp và hệ thống khác.
- Các ngoại lệ, tài khoản cũ, cấu hình lệch hoặc môi trường chưa được bao phủ.

Ví dụ, MFA đã bật cho phần lớn tài khoản nhưng vẫn có tài khoản dịch vụ hoặc tài khoản khẩn cấp không áp dụng. Nếu các tài khoản này có quyền cao và không có kiểm soát bù đắp, khả năng xảy ra của kịch bản chiếm quyền có thể vẫn đáng kể.

Một thang định tính có thể dùng các mức hiếm, ít khả năng, có thể, thường xuyên và gần như chắc chắn. Mỗi mức cần có mô tả về tần suất, điều kiện và dữ liệu tham chiếu. Tổ chức cần quy định rõ cách xử lý khi dữ liệu không đủ để ước lượng.

## 8. Đánh giá tác động còn lại

Tác động còn lại là hậu quả có thể xảy ra nếu kịch bản vẫn xảy ra sau khi tính đến các biện pháp kiểm soát. Một kiểm soát có thể giảm khả năng xảy ra nhưng không giảm đáng kể mức nghiêm trọng khi sự kiện thành công.

Ví dụ, mã hóa ổ đĩa có thể giảm nguy cơ lộ dữ liệu khi thiết bị bị mất. Tuy nhiên, nếu tài khoản người dùng hợp lệ bị chiếm quyền và dữ liệu được truy cập qua ứng dụng, mã hóa ổ đĩa có thể không làm giảm tác động của kịch bản đó.

Khi đánh giá tác động, cần xem xét:

- Phạm vi dữ liệu, hệ thống, người dùng hoặc dịch vụ bị ảnh hưởng.
- Mức độ nhạy cảm và giá trị của tài sản.
- Thời gian gián đoạn và khả năng phục hồi.
- Tác động đến tính bí mật, toàn vẹn và sẵn sàng.
- Thiệt hại tài chính, chi phí khắc phục và bồi thường.
- Nghĩa vụ pháp lý, hợp đồng và yêu cầu thông báo.
- Ảnh hưởng đến khách hàng, nhân viên, đối tác và cá nhân.
- Uy tín, niềm tin và khả năng tiếp tục hoạt động.

Biện pháp phục hồi có thể giảm thời gian gián đoạn hoặc mức mất dữ liệu, nhưng cần có bằng chứng thử nghiệm. Một kế hoạch khôi phục chưa từng được diễn tập không đủ để giả định tác động đã giảm như thiết kế.

## 9. Sử dụng tiêu chí và ma trận đánh giá nhất quán

Tổ chức cần xác định trước cách kết hợp khả năng xảy ra và tác động để xếp mức residual risk. Thang đo cần có mô tả, ví dụ và ngưỡng hành động.

Ví dụ minh họa một ma trận định tính:

| Khả năng còn lại \ Tác động còn lại | Thấp | Trung bình | Cao | Nghiêm trọng |
|---|---|---|---|---|
| Hiếm | Thấp | Thấp | Trung bình | Cao |
| Ít khả năng | Thấp | Trung bình | Cao | Cao |
| Có thể | Trung bình | Trung bình | Cao | Rất cao |
| Thường xuyên | Trung bình | Cao | Rất cao | Rất cao |
| Gần như chắc chắn | Cao | Rất cao | Rất cao | Rất cao |

Đây chỉ là ví dụ minh họa, không phải ma trận bắt buộc cho mọi tổ chức. Tổ chức phải hiệu chỉnh theo khẩu vị, ngưỡng chịu đựng, ngành nghề và hậu quả có thể xảy ra. Với rủi ro liên quan đến nghĩa vụ pháp lý hoặc an toàn con người, cần có quy tắc leo thang riêng thay vì để điểm tổng hợp làm giảm mức ưu tiên.

Không nên so sánh điểm giữa hai rủi ro nếu thang đo, định nghĩa hoặc giả định khác nhau. Khi thay đổi phương pháp, cần ghi lại phiên bản tiêu chí để giải thích sự thay đổi mức đánh giá.

## 10. Phân biệt residual risk dự kiến và residual risk thực tế

Trong kế hoạch xử lý, tổ chức thường ước lượng mức rủi ro còn lại sau khi hoàn thành các hành động. Đây là **residual risk dự kiến (target/projected residual risk)**. Nó là mục tiêu hoặc giả định lập kế hoạch, chưa phải kết quả đã được xác minh.

**Residual risk thực tế (actual residual risk)** là mức rủi ro được đánh giá sau khi các biện pháp đã triển khai và có đủ bằng chứng về phạm vi cũng như hiệu quả vận hành.

| Trạng thái | Cơ sở đánh giá | Cách sử dụng |
|---|---|---|
| Residual risk dự kiến | Thiết kế kiểm soát, kế hoạch và giả định về hiệu quả | Ước lượng kết quả, lập ngân sách và kế hoạch |
| Residual risk thực tế | Kiểm soát đã triển khai, kết quả vận hành và bằng chứng | Quyết định chấp nhận, xử lý bổ sung và báo cáo |

Ví dụ, dự án dự kiến MFA sẽ giảm khả năng chiếm tài khoản từ “thường xuyên” xuống “ít khả năng”. Chỉ sau khi xác nhận toàn bộ tài khoản trong phạm vi đã được cấu hình, ngoại lệ được xử lý và hoạt động xác thực được kiểm tra, tổ chức mới có cơ sở đánh giá mức thực tế.

Nếu kiểm soát chưa hoàn tất đúng hạn, cần cập nhật trạng thái và không báo cáo residual risk dự kiến như thể đã đạt được.

## 11. Xử lý bất định, dữ liệu thiếu và giả định

Đánh giá residual risk luôn có mức độ bất định. Dữ liệu sự cố có thể ít, log có thể thiếu, nhà cung cấp có thể không cung cấp đầy đủ bằng chứng hoặc kiểm soát chỉ được kiểm tra trên mẫu.

Cần ghi nhận:

- Dữ liệu nào đã có và nguồn của dữ liệu.
- Dữ liệu nào còn thiếu hoặc không đáng tin cậy.
- Giả định được dùng để đánh giá.
- Phạm vi chưa được kiểm tra.
- Mức độ ảnh hưởng của bất định đến khả năng xảy ra và tác động.
- Biện pháp bổ sung để giảm bất định, chẳng hạn mở rộng kiểm tra, tăng giám sát hoặc yêu cầu bằng chứng độc lập.

Không nên tự động gán mức thấp khi thiếu dữ liệu. Nếu không thể xác định khả năng xảy ra hoặc tác động, có thể dùng trạng thái “chưa đủ thông tin” và yêu cầu đánh giá bổ sung. Trong thời gian chờ, chủ sở hữu cần cân nhắc biện pháp thận trọng tương xứng với mức độ nghiêm trọng tiềm tàng.

Giả định cần có người xác nhận và thời hạn kiểm tra lại. Nếu giả định thay đổi, kết quả residual risk cũng cần được xem xét.

## 12. Xem xét phụ thuộc và rủi ro tập trung

Một kiểm soát có thể phụ thuộc vào tài sản hoặc dịch vụ khác. Ví dụ, MFA dựa vào dịch vụ định danh, hệ thống giám sát dựa vào nền tảng thu thập log, còn sao lưu phụ thuộc vào tài khoản quản trị và nhà cung cấp lưu trữ.

Khi đánh giá residual risk, cần xem xét:

- Các kiểm soát có dùng chung một hệ thống hoặc nhà cung cấp không?
- Một lỗi chung có thể làm nhiều kiểm soát mất hiệu lực cùng lúc không?
- Quyền quản trị và tài khoản khẩn cấp có được bảo vệ độc lập không?
- Nhà cung cấp có đủ khả năng cung cấp bằng chứng và hỗ trợ khi sự cố xảy ra không?
- Có phương án dự phòng khi dịch vụ hoặc nhân sự chủ chốt không sẵn sàng không?
- Các rủi ro riêng lẻ có thể kết hợp thành tác động lớn hơn không?

Ví dụ, tổ chức có thể có hai bản sao lưu nhưng cả hai đều nằm trong cùng một tài khoản quản trị và cùng một môi trường. Sự cố chiếm quyền tài khoản đó có thể ảnh hưởng cả dữ liệu sản xuất lẫn bản sao lưu. Vì vậy, số lượng bản sao không tự chứng minh mức rủi ro thấp; cần đánh giá tính độc lập, khả năng khôi phục và quyền truy cập.

## 13. So sánh residual risk với khẩu vị và ngưỡng chịu đựng

Sau khi đánh giá, cần so sánh residual risk với khẩu vị và ngưỡng chịu đựng do tổ chức xác lập.

- **Risk appetite (khẩu vị rủi ro):** loại và mức rủi ro tổ chức sẵn sàng chấp nhận khi theo đuổi mục tiêu.
- **Risk tolerance (ngưỡng chịu đựng):** giới hạn cụ thể cho rủi ro hoặc hoạt động, thường được thể hiện bằng ngưỡng, chỉ số hoặc điều kiện.
- **Risk capacity (năng lực chịu rủi ro):** mức rủi ro tối đa tổ chức có thể chịu trước khi khả năng tiếp tục hoạt động hoặc đạt mục tiêu bị đe dọa nghiêm trọng.

Residual risk có thể được phân loại:

- Nằm trong khẩu vị và ngưỡng: tiếp tục theo dõi theo cơ chế đã quy định.
- Gần ngưỡng: tăng giám sát, xác định hành động dự phòng và thời điểm đánh giá lại.
- Vượt ngưỡng: cần xử lý thêm, thay đổi hoạt động hoặc trình cấp có thẩm quyền quyết định.
- Vượt năng lực chịu rủi ro hoặc có hậu quả không thể chấp nhận: có thể phải dừng hoặc thay đổi hoạt động.

Việc nằm trong khẩu vị không có nghĩa rủi ro không cần theo dõi. Ngược lại, một rủi ro có điểm thấp vẫn có thể cần xử lý nếu liên quan đến nghĩa vụ bắt buộc, quyền lợi cá nhân hoặc yêu cầu không được phép ngoại lệ.

## 14. Quyết định chấp nhận residual risk

Chấp nhận residual risk là quyết định có chủ đích của người có thẩm quyền sau khi đã xem xét mức rủi ro, phương án xử lý và hệ quả. Quyết định không được mặc định là trách nhiệm của người vận hành hoặc người triển khai kiểm soát.

Hồ sơ chấp nhận nên có:

1. Mã và mô tả kịch bản rủi ro.
2. Tài sản, quy trình và phạm vi chịu ảnh hưởng.
3. Inherent risk, kiểm soát hiện hữu và residual risk thực tế.
4. Bằng chứng về thiết kế, triển khai và hiệu lực kiểm soát.
5. Lý do chấp nhận và các phương án đã cân nhắc.
6. Tác động nếu rủi ro xảy ra.
7. Risk owner và người phê duyệt theo thẩm quyền.
8. Thời hạn chấp nhận, ngày rà soát và điều kiện hết hiệu lực.
9. Kiểm soát tiếp tục duy trì và chỉ số cảnh báo.
10. Sự kiện kích hoạt đánh giá lại.

Không nên coi im lặng, không phản hồi hoặc việc tiếp tục vận hành là bằng chứng chấp nhận rủi ro. Cần có quyết định rõ, được ghi nhận và có thể truy xuất.

Người phê duyệt cần hiểu rủi ro còn lại chứ không chỉ ký vào một điểm số. Báo cáo trình duyệt nên giải thích kịch bản, kiểm soát, giới hạn, phương án thay thế và hậu quả có thể xảy ra.

## 15. Khi nào không được chấp nhận residual risk?

Không phải mọi rủi ro đều có thể chấp nhận theo quyết định nội bộ. Một số nghĩa vụ pháp lý, điều kiện giấy phép, cam kết hợp đồng hoặc yêu cầu bảo vệ con người không thể được bỏ qua chỉ vì lãnh đạo đồng ý chịu rủi ro.

Cần phân biệt:

- **Chấp nhận rủi ro còn lại:** chấp nhận phần bất định hoặc khả năng tổn thất còn tồn tại trong khi vẫn đáp ứng các nghĩa vụ áp dụng.
- **Chấp nhận vi phạm nghĩa vụ:** không phải là quyền mà quyết định quản trị nội bộ có thể tự tạo ra.
- **Ngoại lệ hợp lệ:** chỉ tồn tại khi nguồn nghĩa vụ cho phép, được cơ quan hoặc bên có thẩm quyền chấp thuận theo đúng cơ chế và điều kiện.

Nếu kiểm soát hiện tại chưa đáp ứng nghĩa vụ bắt buộc, tổ chức cần tìm cách đáp ứng, thay đổi quy trình hoặc dịch vụ, xin hướng dẫn hoặc chấp thuận hợp lệ nếu cơ chế đó tồn tại, hoặc dừng hoạt động liên quan. Risk owner và người phê duyệt không thể biến một nghĩa vụ bắt buộc thành tùy chọn bằng cách ghi “accepted”.

## 16. Lập kế hoạch xử lý bổ sung khi residual risk vượt ngưỡng

Nếu residual risk thực tế vượt khẩu vị hoặc ngưỡng, tổ chức cần lựa chọn hành động tiếp theo. Phương án có thể gồm:

- Bổ sung kiểm soát phòng ngừa, phát hiện, ứng phó hoặc phục hồi.
- Mở rộng phạm vi kiểm soát đang có để bao phủ tài khoản, hệ thống hoặc dữ liệu bị bỏ sót.
- Thay đổi kiến trúc, quy trình hoặc cấu hình.
- Giảm quyền truy cập, giảm dữ liệu hoặc giới hạn chức năng.
- Thay nhà cung cấp hoặc bổ sung điều khoản và cơ chế giám sát.
- Dừng hoặc hoãn hoạt động cho đến khi rủi ro được giảm phù hợp.
- Phân bổ nguồn lực và chuyển vấn đề lên cấp quản trị.

Kế hoạch cần nêu hành động, người chịu trách nhiệm, thời hạn, nguồn lực, phụ thuộc, tiêu chí hoàn thành và bằng chứng cần thu thập. Nên xác định mức residual risk dự kiến sau hành động, nhưng phải đánh giá lại bằng chứng sau khi triển khai.

Nếu hành động bị trễ, cần cập nhật rủi ro và báo cáo theo ngưỡng. Không nên để mức rủi ro trong sổ đăng ký thấp hơn thực tế chỉ vì kế hoạch xử lý đã được phê duyệt.

## 17. Theo dõi residual risk theo thời gian

Residual risk có thể thay đổi khi môi trường, tài sản, mối đe dọa, kiểm soát hoặc hoạt động thay đổi. Quyết định chấp nhận cần được rà soát theo chu kỳ và khi có sự kiện quan trọng.

Các sự kiện kích hoạt đánh giá lại:

- Xảy ra sự cố, gần xảy ra sự cố hoặc phát hiện kiểm soát thất bại.
- Có thay đổi về hệ thống, dữ liệu, kiến trúc hoặc quyền truy cập.
- Nhà cung cấp hoặc nhà thầu phụ thay đổi dịch vụ, địa điểm hoặc kiểm soát.
- Xuất hiện lỗ hổng hoặc kỹ thuật tấn công mới.
- Kết quả kiểm thử cho thấy kiểm soát không đạt.
- Chỉ số vượt ngưỡng hoặc xu hướng rủi ro xấu đi.
- Nghĩa vụ pháp lý, hợp đồng hoặc khẩu vị rủi ro thay đổi.
- Người chịu trách nhiệm, nguồn lực hoặc điều kiện vận hành thay đổi.
- Đến ngày rà soát hoặc hết hạn chấp nhận.

Theo dõi không chỉ là cập nhật ngày trong sổ đăng ký. Cần xem dữ liệu mới có làm thay đổi khả năng xảy ra, tác động hoặc hiệu lực kiểm soát không, rồi quyết định có cần xử lý hoặc trình phê duyệt lại.

## 18. Chỉ số hỗ trợ theo dõi residual risk

Chỉ số nên phản ánh cả trạng thái kiểm soát và mức phơi lộ còn lại. Có thể sử dụng:

| Nhóm chỉ số | Ví dụ | Ý nghĩa |
|---|---|---|
| Hiệu lực kiểm soát | Tỷ lệ kiểm soát trọng yếu đạt kiểm tra | Đánh giá mức độ kiểm soát thực sự vận hành |
| Ngoại lệ | Số ngoại lệ còn hiệu lực, quá hạn hoặc chưa có phê duyệt | Nhận diện khoảng trống chưa được giải quyết |
| Khắc phục | Số hành động xử lý quá hạn theo mức rủi ro | Theo dõi nguy cơ kéo dài |
| Sự cố | Số sự cố hoặc sự kiện gần xảy ra liên quan đến kịch bản | Cung cấp dữ liệu để cập nhật khả năng xảy ra |
| Phạm vi | Tỷ lệ tài sản hoặc tài khoản nằm trong phạm vi kiểm soát | Phát hiện phần bị bỏ sót |
| Rà soát | Tỷ lệ quyết định chấp nhận được xem xét đúng hạn | Theo dõi tính hiệu lực của quyết định |
| Xu hướng | Mức thay đổi residual risk theo kỳ | Nhận biết rủi ro tăng hoặc giảm |
| Bằng chứng | Tỷ lệ kiểm soát có bằng chứng đủ và truy xuất được | Đánh giá khả năng xác minh |

Mỗi chỉ số cần có định nghĩa, nguồn dữ liệu, chủ sở hữu, tần suất, ngưỡng và hành động khi vượt ngưỡng. Không nên sử dụng một chỉ số đơn lẻ để kết luận residual risk thấp. Ví dụ, tỷ lệ kiểm soát đạt kiểm tra cao không phản ánh các rủi ro chưa có kiểm soát hoặc phạm vi bị bỏ sót.

## 19. Bằng chứng cần có khi xác định residual risk

Một đánh giá có thể được kiểm tra lại khi hồ sơ lưu đầy đủ căn cứ và quyết định. Bằng chứng thường gồm:

- Mô tả kịch bản và tiêu chí đánh giá.
- Đánh giá inherent risk và trạng thái trước xử lý.
- Danh sách kiểm soát liên quan và chủ sở hữu kiểm soát.
- Tài liệu thiết kế, cấu hình và phạm vi triển khai.
- Kết quả kiểm tra vận hành, nhật ký, mẫu và báo cáo giám sát.
- Ngoại lệ, phát hiện và hành động khắc phục.
- Cơ sở đánh giá khả năng xảy ra và tác động còn lại.
- So sánh với khẩu vị và ngưỡng chịu đựng.
- Quyết định chấp nhận hoặc kế hoạch xử lý bổ sung.
- Bằng chứng phê duyệt, thời hạn và lịch rà soát.
- Chỉ số và kết quả theo dõi sau quyết định.

Bằng chứng cần có nguồn, thời điểm, phạm vi, người cung cấp hoặc phê duyệt và khả năng truy xuất. Một kế hoạch kiểm soát hoặc tuyên bố của chủ sở hữu chưa đủ để chứng minh kiểm soát đang vận hành. Nếu bằng chứng không đầy đủ, phải ghi rõ giới hạn và ảnh hưởng đến kết luận.

## 20. Ví dụ thực hành: Residual risk của kịch bản chiếm quyền tài khoản

Một doanh nghiệp sử dụng hệ thống CRM chứa dữ liệu khách hàng. Kịch bản rủi ro là kẻ tấn công lấy được thông tin đăng nhập của nhân viên qua email lừa đảo và truy cập dữ liệu trái phép.

**Trước xử lý:** tổ chức xác định tài khoản có quyền truy cập dữ liệu, MFA chưa được áp dụng đầy đủ, quyền của một số nhân viên rộng hơn nhu cầu và cảnh báo đăng nhập chưa được theo dõi liên tục. Inherent risk được đánh giá theo tiêu chí nội bộ dựa trên khả năng xảy ra và tác động.

**Kiểm soát đã triển khai:**

- Bật MFA cho tài khoản người dùng và tài khoản đặc quyền trong phạm vi.
- Thu hẹp quyền theo vai trò và nhu cầu công việc.
- Rà soát tài khoản không hoạt động và quyền dư thừa.
- Cấu hình cảnh báo đăng nhập bất thường.
- Thiết lập quy trình khóa tài khoản và ứng phó sự cố.

**Xác minh:** nhóm đánh giá kiểm tra danh sách tài khoản, báo cáo cấu hình MFA, quyền thực tế, nhật ký đăng nhập, kết quả rà soát và ticket xử lý. Phát hiện còn tài khoản dịch vụ không áp dụng MFA được ghi nhận riêng; nhóm vận hành giải thích cách xác thực thay thế và cung cấp bằng chứng kiểm soát bù đắp.

**Đánh giá residual risk:** khả năng xảy ra có thể giảm nhờ MFA và phân quyền; tác động vẫn có thể cao nếu tài khoản có quyền rộng bị chiếm hoặc dữ liệu bị xuất hàng loạt. Kết quả phải tính đến tài khoản dịch vụ, khả năng chiếm phiên và hiệu quả giám sát.

**Quyết định:** nếu residual risk còn trong ngưỡng, Risk owner trình cấp có thẩm quyền chấp nhận có thời hạn, kèm điều kiện xử lý tài khoản dịch vụ và theo dõi cảnh báo. Nếu vượt ngưỡng, tổ chức cần bổ sung kiểm soát hoặc giới hạn chức năng trước khi tiếp tục.

Ví dụ cho thấy việc bật MFA không tự động làm residual risk thấp. Kết luận phụ thuộc vào phạm vi, các ngoại lệ và bằng chứng vận hành.

## 21. Ví dụ thực hành: Residual risk của dịch vụ sao lưu thuê ngoài

Một hệ thống nghiệp vụ quan trọng sử dụng dịch vụ sao lưu do nhà cung cấp bên ngoài vận hành. Kịch bản rủi ro là dữ liệu sao lưu không thể khôi phục khi hệ thống chính gặp sự cố hoặc bị mã hóa bởi mã độc.

Các kiểm soát gồm mã hóa bản sao lưu, phân tách quyền quản trị, lưu bản sao độc lập và kiểm thử khôi phục định kỳ. Khi xác định residual risk, cần kiểm tra:

- Phạm vi dữ liệu và hệ thống thực sự được sao lưu.
- Tính độc lập của bản sao và quyền quản trị.
- Nhật ký tác vụ thành công, thất bại và xử lý lỗi.
- Khả năng nhà cung cấp truy cập hoặc xóa bản sao.
- Kết quả kiểm thử khôi phục và thời gian thực tế.
- RTO/RPO được thống nhất và kết quả đạt được.
- Quy trình liên lạc, hỗ trợ và xử lý khi nhà cung cấp gặp sự cố.

Nếu kiểm thử chỉ khôi phục một tập dữ liệu nhỏ, không nên suy rộng rằng toàn bộ hệ thống có thể phục hồi đúng mục tiêu. Residual risk cần phản ánh phạm vi chưa thử nghiệm, phụ thuộc nhà cung cấp và khả năng khôi phục trong điều kiện sự cố thực tế.

## 22. Quy trình xác định residual risk

Một quy trình thực hành có thể triển khai theo các bước:

1. Xác nhận kịch bản, phạm vi, tài sản và mục tiêu chịu ảnh hưởng.
2. Ghi lại inherent risk và tiêu chí đánh giá đang áp dụng.
3. Liệt kê các kiểm soát liên quan, chủ sở hữu và phạm vi bao phủ.
4. Kiểm tra thiết kế, triển khai và hiệu lực vận hành của từng kiểm soát.
5. Xác định ngoại lệ, điểm yếu và phụ thuộc có thể làm giảm hiệu quả.
6. Đánh giá lại khả năng xảy ra còn lại.
7. Đánh giá lại tác động còn lại.
8. Áp dụng ma trận hoặc phương pháp đánh giá đã được phê duyệt.
9. Ghi giả định, bất định và giới hạn bằng chứng.
10. So sánh residual risk với khẩu vị, ngưỡng và nghĩa vụ bắt buộc.
11. Quyết định xử lý bổ sung, chấp nhận có thẩm quyền hoặc thay đổi hoạt động.
12. Lưu bằng chứng, chỉ định người theo dõi và ngày đánh giá lại.

~~~mermaid
flowchart TD
    A[Xác nhận kịch bản và phạm vi] --> B[Ghi nhận inherent risk]
    B --> C[Liệt kê kiểm soát liên quan]
    C --> D[Kiểm tra thiết kế, triển khai và vận hành]
    D --> E{Bằng chứng đủ và kiểm soát hiệu lực?}
    E -->|Chưa| F[Ghi khoảng trống và bất định]
    E -->|Đủ| G[Đánh giá khả năng và tác động còn lại]
    F --> G
    G --> H[Xác định residual risk]
    H --> I[So sánh khẩu vị và ngưỡng]
    I --> J{Trong giới hạn?}
    J -->|Có| K[Trình chấp nhận và đặt lịch rà soát]
    J -->|Không| L[Xử lý bổ sung hoặc thay đổi hoạt động]
    L --> D
    K --> M[Theo dõi chỉ số và sự kiện kích hoạt]
    M --> N[Đánh giá lại khi có thay đổi]
    N --> C
~~~

Quy trình cần có điểm kiểm tra rõ. Nếu chưa xác minh được kiểm soát, phải phản ánh điều đó trong đánh giá thay vì giả định hiệu quả. Nếu residual risk vượt ngưỡng, hành động tiếp theo cần được giao và theo dõi đến khi có kết quả.

## 23. Những sai lầm thường gặp

- Coi residual risk là điểm số còn lại sau khi trừ một tỷ lệ kiểm soát.
- Nhầm residual risk dự kiến với residual risk thực tế.
- Tính các kiểm soát mới chỉ nằm trong kế hoạch như thể đã vận hành.
- Dùng chính sách hoặc cấu hình làm bằng chứng duy nhất về hiệu quả kiểm soát.
- Không kiểm tra phạm vi, ngoại lệ và tài khoản bị bỏ sót.
- Giảm tác động chỉ vì đã có biện pháp phòng ngừa, dù biện pháp đó không làm giảm hậu quả khi sự kiện xảy ra.
- Không xem xét phụ thuộc chung và rủi ro tập trung.
- Gán mức thấp khi thiếu dữ liệu hoặc không có bằng chứng.
- Chấp nhận rủi ro vượt thẩm quyền hoặc không có thời hạn.
- Dùng quyết định nội bộ để bỏ qua nghĩa vụ pháp lý hoặc hợp đồng bắt buộc.
- Không cập nhật đánh giá khi xảy ra sự cố hoặc thay đổi quan trọng.
- Đóng kế hoạch xử lý khi chưa kiểm tra kết quả thực tế.

## 24. Danh sách tự rà soát khi xác định residual risk

| Câu hỏi | Bằng chứng hoặc hành động cần có |
|---|---|
| Kịch bản và phạm vi đã rõ chưa? | Mô tả sự kiện, tài sản, quy trình và ranh giới |
| Inherent risk được xác định theo tiêu chí nào? | Phương pháp, thang đo và căn cứ |
| Các kiểm soát liên quan đã được liệt kê đầy đủ chưa? | Danh mục kiểm soát, chủ sở hữu và phạm vi |
| Thiết kế kiểm soát có xử lý đúng kịch bản không? | Mô tả thiết kế và yêu cầu kiểm soát |
| Kiểm soát đã triển khai đủ phạm vi chưa? | Cấu hình, danh sách đối tượng và kết quả kiểm tra |
| Hiệu lực vận hành đã được xác minh chưa? | Nhật ký, báo cáo, mẫu và bằng chứng thực hiện |
| Ngoại lệ và phụ thuộc đã được tính đến chưa? | Danh sách ngoại lệ, nhà cung cấp và thành phần dùng chung |
| Khả năng và tác động còn lại có căn cứ không? | Phân tích cập nhật và dữ liệu hỗ trợ |
| Bất định và giới hạn đã được ghi nhận chưa? | Giả định, dữ liệu thiếu và kế hoạch xác minh |
| Residual risk có nằm trong khẩu vị và ngưỡng không? | So sánh với tiêu chí và nghĩa vụ áp dụng |
| Người chấp nhận có đúng thẩm quyền không? | Ma trận thẩm quyền và quyết định phê duyệt |
| Thời hạn và điều kiện rà soát có rõ không? | Ngày hết hạn, chỉ số và sự kiện kích hoạt |
| Bằng chứng có thể truy xuất không? | Hồ sơ, mã tham chiếu, nguồn và người xác nhận |

## 25. Tự kiểm tra kết quả học tập

Sau khi hoàn thành bài học, người học cần có khả năng:

1. Giải thích residual risk và phân biệt với inherent risk, current risk và residual risk dự kiến.
2. Mô tả cách kiểm soát phòng ngừa, phát hiện, ứng phó và phục hồi ảnh hưởng đến rủi ro.
3. Phân biệt hiệu lực thiết kế, triển khai và vận hành của kiểm soát.
4. Đánh giá lại khả năng xảy ra và tác động sau khi tính đến kiểm soát đã xác minh.
5. Sử dụng tiêu chí và ma trận đánh giá nhất quán, không dựa vào phép trừ điểm tùy ý.
6. Ghi nhận bất định, dữ liệu thiếu, ngoại lệ và phụ thuộc.
7. So sánh residual risk với khẩu vị, ngưỡng chịu đựng và nghĩa vụ bắt buộc.
8. Xác định người có thẩm quyền chấp nhận và điều kiện của quyết định.
9. Lập kế hoạch xử lý bổ sung và theo dõi residual risk theo thời gian.
10. Duy trì bằng chứng để giải thích cách đánh giá và quyết định quản trị.

Xác định residual risk giúp tổ chức hiểu phần rủi ro vẫn còn sau các biện pháp bảo vệ, biết kiểm soát nào thực sự có hiệu quả và quyết định có căn cứ về việc tiếp tục, xử lý thêm hay thay đổi hoạt động. Khi đánh giá dựa trên kịch bản, bằng chứng và tiêu chí thống nhất, chủ sở hữu rủi ro có thể giải trình rõ mức rủi ro còn lại, điều kiện chấp nhận và thời điểm cần xem xét lại.
