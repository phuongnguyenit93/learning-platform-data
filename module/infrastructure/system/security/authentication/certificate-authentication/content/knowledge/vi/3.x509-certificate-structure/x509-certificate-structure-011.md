# Diễn giải Not Before, Not After và ranh giới hiệu lực chứng chỉ

Trong chứng chỉ số X.509, hai trường **Not Before** và **Not After** xác định khoảng thời gian mà chứng chỉ được xem là còn hiệu lực về mặt thời gian. Not Before là thời điểm bắt đầu; Not After là thời điểm kết thúc. Khi kiểm tra chứng chỉ, bên xác minh phải so sánh thời điểm đánh giá với cả hai mốc này.

Một chứng chỉ có chữ ký hợp lệ vẫn có thể chưa được sử dụng vì thời điểm hiện tại còn trước Not Before hoặc đã sau Not After. Ngược lại, nằm trong khoảng thời gian hiệu lực cũng không đủ để kết luận chứng chỉ đáng tin cậy: bên xác minh còn phải kiểm tra chuỗi tin cậy, mục đích sử dụng, danh tính, trạng thái thu hồi và các chính sách liên quan.

Bài học trình bày cách diễn giải hai mốc thời gian và các ranh giới hiệu lực ở mức bảo mật hệ thống nói chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## Mục tiêu

Sau bài học, người học có thể:

- Xác định ý nghĩa của Not Before và Not After trong cấu trúc chứng chỉ X.509.
- Đánh giá một thời điểm có nằm trong khoảng hiệu lực hay không, bao gồm cả hai biên.
- Giải thích cách biểu diễn thời gian UTC trong chứng chỉ và tránh nhầm múi giờ khi hiển thị.
- Phân biệt hết hạn, chưa đến ngày có hiệu lực và thu hồi chứng chỉ.
- Phân tích ảnh hưởng của sai lệch đồng hồ, chứng chỉ trong chuỗi và việc kiểm tra chữ ký lịch sử.

## 1. Hai trường thời gian trong X.509

Trường Validity của chứng chỉ X.509 chứa hai thời điểm:

- **Not Before:** thời điểm sớm nhất mà chứng chỉ bắt đầu có hiệu lực.
- **Not After:** thời điểm muộn nhất mà chứng chỉ còn hiệu lực.

Hai giá trị này là một phần của nội dung chứng chỉ được tổ chức phát hành ký. Người xác minh đọc chúng từ chứng chỉ và so sánh với thời điểm đánh giá theo quy tắc kiểm tra chứng chỉ.

Có thể biểu diễn khoảng hiệu lực như sau:

Not Before ≤ thời điểm đánh giá ≤ Not After

Theo quy tắc của X.509, khoảng thời gian này bao gồm cả hai đầu mút. Do đó, tại đúng thời điểm Not Before, chứng chỉ đã bắt đầu có hiệu lực về mặt thời gian. Tại đúng thời điểm Not After, chứng chỉ vẫn nằm trong khoảng hiệu lực. Sau Not After, chứng chỉ đã hết hạn.

| Thời điểm đánh giá | Kết luận về thời gian |
|---|---|
| Trước Not Before | Chưa có hiệu lực |
| Đúng Not Before | Bắt đầu có hiệu lực |
| Nằm giữa hai mốc | Trong khoảng hiệu lực |
| Đúng Not After | Vẫn nằm trong khoảng hiệu lực |
| Sau Not After | Đã hết hạn |

Hai mốc phải tạo thành một khoảng hợp lệ: Not Before không được muộn hơn Not After. Nếu dữ liệu thời gian bị đảo ngược hoặc không thể diễn giải đúng, bên xác minh không thể coi chứng chỉ là hợp lệ.

## 2. Đọc một ví dụ cụ thể

Giả sử một chứng chỉ có khoảng hiệu lực:

| Trường | Giá trị UTC |
|---|---|
| Not Before | 2026-01-01 00:00:00Z |
| Not After | 2026-12-31 23:59:59Z |

Một số thời điểm đánh giá cho kết quả:

| Thời điểm đánh giá (UTC) | Kết quả |
|---|---|
| 2025-12-31 23:59:59Z | Chưa có hiệu lực |
| 2026-01-01 00:00:00Z | Có hiệu lực về mặt thời gian |
| 2026-06-15 12:00:00Z | Có hiệu lực về mặt thời gian |
| 2026-12-31 23:59:59Z | Có hiệu lực về mặt thời gian |
| 2027-01-01 00:00:00Z | Đã hết hạn |

Ví dụ cho thấy chỉ cần lệch qua một phía của ranh giới, kết luận thời gian đã thay đổi. Hệ thống không nên chỉ so sánh ngày trên lịch rồi bỏ qua giờ, phút và giây. Một chứng chỉ có thể bắt đầu hoặc kết thúc hiệu lực giữa một ngày theo múi giờ địa phương.

### Ranh giới là thời điểm, không phải ngày lịch

Not Before và Not After là các thời điểm đầy đủ. Nếu giao diện chỉ hiển thị ngày, người vận hành có thể không nhận ra chứng chỉ bắt đầu hiệu lực vào buổi chiều hoặc hết hạn trước khi ngày địa phương kết thúc.

Khi đọc một chứng chỉ, cần giữ đủ độ chính xác của giá trị thời gian được mã hóa. Khi chuyển sang định dạng dễ đọc, cần thể hiện múi giờ hoặc chỉ rõ rằng thời gian đã được chuyển sang múi giờ địa phương.

## 3. Thời gian trong chứng chỉ được biểu diễn theo UTC

Thời gian trong chứng chỉ X.509 theo hồ sơ sử dụng phổ biến của Internet được biểu diễn bằng UTC, thường có ký hiệu Z ở cuối. Z chỉ giờ UTC (Zulu), không phải múi giờ của người phát hành hoặc máy đang xem chứng chỉ.

Ví dụ:

- 20261212030000Z biểu diễn ngày 12 tháng 12 năm 2026 lúc 03:00:00 UTC.
- Nếu hệ thống hiển thị theo múi giờ UTC+7, cùng thời điểm đó là 10:00:00 ngày 12 tháng 12 năm 2026.

Hai cách hiển thị trên chỉ là hai biểu diễn của cùng một thời điểm. Không được coi thời gian đã chuyển sang giờ địa phương là một giá trị mới để so sánh với thời gian UTC trong chứng chỉ.

### UTCTime và GeneralizedTime

Trong hồ sơ chứng chỉ X.509 phổ biến theo RFC 5280, cách mã hóa thời gian phụ thuộc vào năm:

- Ngày đến hết năm 2049 được biểu diễn bằng UTCTime.
- Ngày từ năm 2050 trở đi được biểu diễn bằng GeneralizedTime.

UTCTime dùng hai chữ số cho năm. Quy tắc diễn giải là:

- 50 đến 99 tương ứng các năm 1950 đến 1999.
- 00 đến 49 tương ứng các năm 2000 đến 2049.

GeneralizedTime dùng bốn chữ số cho năm. Theo hồ sơ này, giá trị thời gian phải được thể hiện bằng giờ Greenwich/UTC, có giây và kết thúc bằng Z. Việc chọn kiểu thời gian là quy tắc định dạng dữ liệu; nó không làm thay đổi ý nghĩa của Not Before và Not After.

Khi kiểm tra bằng công cụ, cần phân biệt chuỗi thời gian được mã hóa với cách công cụ định dạng để hiển thị. Hai công cụ có thể trình bày cùng một thời điểm theo định dạng khác nhau mà không có mâu thuẫn.

## 4. Thời điểm đánh giá và sai lệch đồng hồ

Để xác định chứng chỉ có nằm trong khoảng hiệu lực hay không, bên xác minh cần có một thời điểm đánh giá đáng tin cậy. Trong trường hợp thông thường, đó là thời điểm hiện tại theo đồng hồ của hệ thống xác minh.

Nếu đồng hồ sai, kết quả kiểm tra có thể sai theo cả hai hướng:

- **Đồng hồ chạy chậm:** hệ thống có thể cho rằng chứng chỉ chưa đến Not Before, dù thời điểm thực tế đã nằm trong khoảng hiệu lực.
- **Đồng hồ chạy nhanh:** hệ thống có thể cho rằng chứng chỉ vẫn còn hiệu lực trong khi thời điểm thực tế đã sau Not After, hoặc cho rằng chứng chỉ đã bắt đầu hiệu lực sớm hơn thực tế.

Sai lệch thời gian thường xuất hiện khi thiết bị mới khởi động, mất kết nối với nguồn thời gian, cấu hình múi giờ không nhất quán hoặc nguồn đồng bộ thời gian không đáng tin cậy.

### Đồng bộ thời gian và dung sai

Các hệ thống cần đồng bộ đồng hồ với nguồn thời gian đáng tin cậy, giám sát độ lệch và cảnh báo khi sai lệch vượt ngưỡng vận hành. Việc hiển thị thời gian nên nêu rõ UTC hoặc múi giờ đang dùng.

Một số giao thức hoặc chính sách vận hành có thể cho phép dung sai nhỏ để xử lý độ trễ và sai lệch đồng hồ. Dung sai đó là quy tắc của giao thức hoặc hệ thống xác minh; nó không thay đổi hai giá trị Not Before và Not After đã được tổ chức phát hành ký. Không nên tự ý kéo dài thời hạn chứng chỉ để che giấu lỗi đồng hồ.

Nếu thời gian hệ thống không đáng tin cậy đến mức không thể xác định vị trí hiện tại so với ranh giới hiệu lực, hệ thống cần xử lý theo chính sách an toàn, chẳng hạn từ chối thao tác nhạy cảm và yêu cầu khôi phục đồng bộ thời gian.

## 5. Hiệu lực thời gian không đồng nghĩa chứng chỉ đáng tin cậy

Kiểm tra Not Before và Not After chỉ trả lời câu hỏi về khoảng thời gian. Việc chấp nhận chứng chỉ còn phụ thuộc nhiều kiểm tra khác.

| Kiểm tra | Câu hỏi cần trả lời |
|---|---|
| Khoảng hiệu lực | Thời điểm đánh giá có nằm giữa Not Before và Not After không? |
| Chữ ký và chuỗi chứng nhận | Chứng chỉ có chữ ký hợp lệ và đường dẫn tin cậy phù hợp không? |
| Danh tính | Tên hoặc danh tính trong chứng chỉ có khớp với chủ thể cần xác minh không? |
| Mục đích sử dụng | Chứng chỉ có được phép dùng cho hoạt động đang thực hiện không? |
| Ràng buộc chính sách | Các giới hạn và điều kiện trong chứng chỉ có được đáp ứng không? |
| Trạng thái thu hồi | Chứng chỉ có bị thu hồi theo cơ chế kiểm tra áp dụng không? |

Ví dụ, một chứng chỉ có Not Before và Not After hợp lệ nhưng chữ ký của tổ chức phát hành không xác minh được thì không thể được chấp nhận chỉ vì thời gian còn hạn. Tương tự, chứng chỉ có thể còn trong khoảng hiệu lực nhưng đã bị thu hồi do khóa riêng bị lộ.

## 6. Phân biệt chưa có hiệu lực, hết hạn và bị thu hồi

Ba trạng thái này thường bị nhầm lẫn nhưng có nguyên nhân khác nhau:

| Trạng thái | Nguyên nhân | Quan hệ với Not Before/Not After |
|---|---|---|
| Chưa có hiệu lực | Thời điểm đánh giá nằm trước Not Before | Chưa đến ranh giới bắt đầu |
| Hết hạn | Thời điểm đánh giá nằm sau Not After | Đã vượt ranh giới kết thúc |
| Bị thu hồi | Tổ chức phát hành hoặc cơ chế có thẩm quyền đánh dấu chứng chỉ không còn được tin cậy trước khi hết hạn | Có thể xảy ra bất kỳ lúc nào trong khoảng hiệu lực |

Thu hồi không sửa Not After. Chứng chỉ bị thu hồi vẫn có thể hiển thị một ngày hết hạn ở tương lai, nhưng trạng thái thu hồi có thể khiến nó không được chấp nhận tại thời điểm kiểm tra. Ngược lại, chứng chỉ chưa bị thu hồi vẫn không hợp lệ về thời gian nếu chưa đến Not Before hoặc đã qua Not After.

Thông tin thu hồi có thể được cung cấp qua danh sách thu hồi chứng chỉ (CRL) hoặc giao thức kiểm tra trạng thái trực tuyến (OCSP), tùy chính sách và hạ tầng. Bên xác minh cần đánh giá tính mới, nguồn gốc và khả năng truy cập của thông tin trạng thái theo yêu cầu bảo mật. Không nên suy luận rằng không nhận được thông tin thu hồi đồng nghĩa chứng chỉ chắc chắn chưa bị thu hồi.

## 7. Ranh giới hiệu lực trong một chuỗi chứng chỉ

Một chứng chỉ máy chủ hoặc thiết bị thường được xác minh cùng các chứng chỉ trung gian để tạo thành đường dẫn tới một điểm tin cậy. Mỗi chứng chỉ trong đường dẫn được kiểm tra theo các điều kiện áp dụng, bao gồm khoảng hiệu lực.

Ví dụ:

| Chứng chỉ | Not Before | Not After |
|---|---|---|
| Chứng chỉ chủ thể | 01-03-2026 | 01-03-2027 |
| Chứng chỉ trung gian | 01-01-2025 | 01-01-2027 |

Tại thời điểm 15-02-2027, chứng chỉ chủ thể vẫn còn trong khoảng hiệu lực, nhưng chứng chỉ trung gian đã hết hạn. Đường dẫn chứng nhận có thể không được chấp nhận dù chứng chỉ cuối cùng còn hạn.

Việc xử lý điểm tin cậy gốc (trust anchor) có thể khác với cách kiểm tra một chứng chỉ thông thường; điểm tin cậy thường được cấu hình và quản lý riêng theo chính sách. Không nên mặc định rằng chỉ cần kiểm tra ngày hết hạn của chứng chỉ cuối cùng là đã hoàn thành kiểm tra thời gian cho toàn bộ đường dẫn.

Khi thay chứng chỉ trung gian hoặc gia hạn, tổ chức cần xem xét thời hạn của các chứng chỉ liên quan và khả năng tương thích của đường dẫn trong thời gian chuyển tiếp.

## 8. Chứng chỉ hết hạn và xác minh chữ ký lịch sử

Chứng chỉ hết hạn có nghĩa là nó không còn được chấp nhận cho hoạt động xác thực hiện tại theo khoảng hiệu lực thông thường. Tuy nhiên, một tài liệu đã được ký khi chứng chỉ còn hiệu lực có thể cần được xác minh nhiều năm sau đó.

Trong tình huống lưu trữ dài hạn, hệ thống có thể đánh giá chữ ký tại một thời điểm lịch sử đáng tin cậy thay vì chỉ dùng thời điểm hiện tại. Việc đó đòi hỏi bằng chứng đáng tin cậy về thời điểm ký, dữ liệu chứng chỉ và chuỗi tin cậy, trạng thái thu hồi tại thời điểm liên quan, cùng chính sách lưu trữ và xác minh áp dụng.

Không thể chỉ lấy ngày ghi trong tài liệu hoặc thời gian do người ký tự khai báo làm bằng chứng thời điểm ký đáng tin cậy. Một dấu thời gian được cung cấp bởi dịch vụ đóng dấu thời gian tin cậy có thể hỗ trợ xác minh thời điểm, nhưng bản thân dấu thời gian cũng phải được kiểm tra theo chính sách.

Do đó, hai câu hỏi cần được tách biệt:

- Chứng chỉ có được chấp nhận để xác thực một kết nối hoặc giao dịch ngay lúc này không?
- Chữ ký được tạo trong quá khứ có thể được xác minh đáng tin cậy tại thời điểm ký không?

Hai câu hỏi có thể dùng thời điểm đánh giá khác nhau và cần bằng chứng khác nhau.

## 9. Gia hạn và chuyển tiếp chứng chỉ

Tổ chức thường phát hành chứng chỉ mới trước khi chứng chỉ hiện tại hết hạn để có thời gian triển khai, phân phối và kiểm tra. Hai chứng chỉ có thể có khoảng hiệu lực chồng lấn:

~~~text
Chứng chỉ cũ:  |-------------------------|
Chứng chỉ mới:             |-------------------------|
                            <--- khoảng chồng lấn --->
~~~

Khoảng chồng lấn giúp quá trình chuyển đổi diễn ra liên tục nếu các bên đã tin cậy chứng chỉ mới và có thể sử dụng khóa tương ứng. Nó không có nghĩa chứng chỉ cũ tự động bị thu hồi hoặc chứng chỉ mới tự động được chấp nhận ở mọi nơi.

Kế hoạch gia hạn nên xác định:

- Thời điểm phát hành và phân phối chứng chỉ mới.
- Thời điểm hệ thống và đối tác bắt đầu chấp nhận chứng chỉ mới.
- Cách chuyển đổi khóa và bảo vệ khóa riêng.
- Thời điểm dừng sử dụng chứng chỉ cũ.
- Cách thu hồi chứng chỉ cũ nếu khóa bị lộ hoặc không còn được phép sử dụng.
- Cách giám sát các hệ thống vẫn đang trình chứng chỉ cũ.

Gia hạn chứng chỉ không nên chỉ là thay ngày hết hạn. Nếu khóa riêng cũ có nguy cơ bị lộ, cần đánh giá việc tạo cặp khóa mới, thu hồi chứng chỉ cũ và cập nhật các bên tin cậy.

## 10. Quy trình diễn giải và kiểm tra thời gian

Khi nhận một chứng chỉ cần xác minh, có thể đi theo trình tự:

1. Đọc chính xác Not Before và Not After từ dữ liệu chứng chỉ.
2. Diễn giải kiểu thời gian và xác nhận giá trị được biểu diễn theo UTC.
3. Lấy thời điểm đánh giá đáng tin cậy; không trộn giờ địa phương với UTC.
4. Kiểm tra Not Before không muộn hơn Not After.
5. So sánh thời điểm đánh giá với cả hai ranh giới, tính cả hai đầu mút.
6. Kiểm tra các chứng chỉ khác trong đường dẫn theo chính sách áp dụng.
7. Kiểm tra chữ ký, danh tính, mục đích sử dụng, giới hạn và trạng thái thu hồi.
8. Ghi nhận kết quả và nguyên nhân từ chối đủ rõ để hỗ trợ vận hành và điều tra.

Kết quả kiểm tra thời gian nên phân biệt ít nhất ba tình huống: chưa có hiệu lực, đang trong khoảng hiệu lực và đã hết hạn. Nếu không đọc được giá trị hoặc không có thời điểm đánh giá đáng tin cậy, kết quả nên thể hiện là không thể xác định thay vì mặc định hợp lệ.

## 11. Những lỗi thường gặp

- **Bỏ qua giờ, phút và giây:** chỉ so sánh ngày có thể chấp nhận nhầm chứng chỉ đã qua Not After hoặc từ chối nhầm chứng chỉ vừa bắt đầu hiệu lực.
- **Nhầm UTC với giờ địa phương:** thời điểm hiển thị khác nhau không có nghĩa dữ liệu chứng chỉ khác nhau. Luôn xác định múi giờ trước khi so sánh.
- **Xem Not After là thời điểm đầu tiên không hợp lệ:** ranh giới Not After được tính trong khoảng hiệu lực; thời điểm sau nó mới nằm ngoài khoảng.
- **Dùng đồng hồ hệ thống sai:** đồng hồ lệch có thể làm chứng chỉ bị đánh giá là chưa có hiệu lực hoặc đã hết hạn sai thực tế.
- **Nhầm hết hạn với thu hồi:** hết hạn do vượt Not After; thu hồi là trạng thái riêng có thể xuất hiện trước khi hết hạn.
- **Chỉ kiểm tra chứng chỉ cuối:** một chứng chỉ trung gian trong đường dẫn có thể đã hết hạn hoặc không đáp ứng chính sách.
- **Tin ngày ký do tài liệu tự khai báo:** xác minh lịch sử cần bằng chứng thời điểm đáng tin cậy và trạng thái chứng chỉ tại thời điểm liên quan.
- **Gia hạn quá sát thời điểm hết hạn:** các hệ thống phụ thuộc có thể chưa nhận chứng chỉ mới, gây gián đoạn xác thực.

## 12. Bài tập tự kiểm tra

1. Một chứng chỉ có Not Before là 08:00 UTC và Not After là 18:00 UTC cùng ngày. Đánh giá chứng chỉ tại 07:59:59, 08:00:00, 18:00:00 và 18:00:01 UTC. Giải thích từng kết quả.
2. Một công cụ hiển thị Not After là 02:00 ngày hôm sau theo giờ UTC+7. Giá trị đó tương ứng thời điểm nào theo UTC? Vì sao không nên so sánh chuỗi giờ địa phương trực tiếp với dữ liệu UTC?
3. Chứng chỉ chủ thể còn hạn nhưng chứng chỉ trung gian đã hết hạn. Có thể kết luận đường dẫn tin cậy hợp lệ không? Cần kiểm tra thêm điều gì?
4. Chứng chỉ còn ba tháng hiệu lực nhưng đã bị thu hồi do khóa riêng bị lộ. Vì sao Not After không quyết định trạng thái chấp nhận chứng chỉ trong trường hợp này?
5. Một thiết bị có đồng hồ chạy chậm mười phút và báo chứng chỉ chưa đến Not Before. Hãy xác định nguyên nhân có thể xảy ra và cách xử lý vận hành an toàn.
6. Một tài liệu được ký khi chứng chỉ còn hiệu lực nhưng được kiểm tra sau ngày hết hạn. Cần những bằng chứng nào để đánh giá chữ ký tại thời điểm lịch sử?
7. Lập kế hoạch gia hạn một chứng chỉ có nhiều hệ thống phụ thuộc, xác định khoảng chồng lấn, thời điểm triển khai chứng chỉ mới và cách dừng sử dụng chứng chỉ cũ.

## Kết luận

Not Before và Not After xác định hai ranh giới của khoảng hiệu lực thời gian trong chứng chỉ X.509; cả hai đầu mút đều thuộc khoảng này. Giá trị cần được diễn giải theo UTC và so sánh với một thời điểm đánh giá đáng tin cậy. Kiểm tra thời gian chỉ là một phần của xác minh chứng chỉ: chuỗi tin cậy, danh tính, mục đích sử dụng và trạng thái thu hồi vẫn cần được đánh giá riêng. Hiểu rõ các ranh giới này giúp tránh lỗi do múi giờ, đồng hồ sai, chuỗi chứng chỉ hết hạn và nhầm lẫn giữa hết hạn với thu hồi.
