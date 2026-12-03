# Đánh giá compensating control

## Mục tiêu bài học

Sau bài học, người học có thể:

- Giải thích compensating control (biện pháp kiểm soát bù trừ) và lý do tổ chức sử dụng trong quản trị ngoại lệ rủi ro.
- Phân biệt kiểm soát bù trừ với kiểm soát thay thế thông thường, biện pháp khắc phục và việc chấp nhận rủi ro.
- Đánh giá mức độ phù hợp của kiểm soát bù trừ với mục tiêu kiểm soát và kịch bản rủi ro cần xử lý.
- Kiểm tra thiết kế, phạm vi bao phủ, mức triển khai, hiệu lực vận hành và sự phụ thuộc của kiểm soát bù trừ.
- Thu thập bằng chứng và xác định phần rủi ro còn lại sau khi áp dụng kiểm soát.
- Ghi nhận ngoại lệ, điều kiện phê duyệt, thời hạn, kế hoạch khắc phục và yêu cầu đánh giá lại.

## 1. Compensating control là gì?

**Compensating control (kiểm soát bù trừ) là một hoặc nhiều biện pháp được thiết kế để giảm rủi ro phát sinh khi kiểm soát chính không thể triển khai, chưa thể triển khai đầy đủ hoặc không phù hợp với một phần phạm vi.** Biện pháp bù trừ cần xử lý được mục tiêu kiểm soát hoặc con đường rủi ro mà kiểm soát chính dự kiến xử lý.

Ví dụ, một máy chủ cũ không hỗ trợ cài tác nhân bảo vệ điểm cuối theo yêu cầu. Tổ chức có thể cô lập máy chủ trong một vùng mạng riêng, chỉ cho phép kết nối từ máy quản trị được kiểm soát, giới hạn ứng dụng được phép chạy, giám sát lưu lượng và kiểm tra tính toàn vẹn tệp. Tập hợp biện pháp này có thể giảm khả năng xâm nhập và phát hiện hành vi bất thường. Tuy nhiên, tổ chức phải xác minh các biện pháp có bao phủ đúng con đường tấn công và có hiệu lực thực tế hay không.

Kiểm soát bù trừ thường được xem xét trong một ngoại lệ có phạm vi cụ thể. Ngoại lệ có thể phát sinh vì giới hạn kỹ thuật, hệ thống cũ, phụ thuộc nhà cung cấp, yêu cầu vận hành hoặc thời gian chuyển đổi. Lý do đó cần được ghi lại và đánh giá, không tự động chứng minh rằng biện pháp bù trừ là đủ.

Một kiểm soát chỉ được xem là bù trừ khi tổ chức chứng minh được mối liên hệ giữa:

- Yêu cầu hoặc kiểm soát chính chưa đáp ứng.
- Mục tiêu bảo vệ mà yêu cầu đó nhằm đạt được.
- Kịch bản rủi ro và con đường sự kiện có thể xảy ra.
- Biện pháp bù trừ được đề xuất và tác động dự kiến của nó.
- Bằng chứng cho thấy biện pháp đã được triển khai và đang hoạt động.
- Mức rủi ro còn lại, người chịu trách nhiệm và quyết định có thẩm quyền.

Việc đặt tên một biện pháp là “compensating control” không làm cho nó tự động có hiệu lực. Hiệu quả phải được đánh giá theo kịch bản, phạm vi và mục tiêu kiểm soát.

## 2. Phân biệt kiểm soát bù trừ với các biện pháp khác

Các thuật ngữ có thể được dùng khác nhau giữa các tổ chức. Trong bài học này, có thể phân biệt theo mục đích và mối quan hệ với kiểm soát chính:

| Khái niệm | Mục đích | Ví dụ |
|---|---|---|
| Kiểm soát chính (primary control) | Biện pháp được chọn ban đầu để đáp ứng mục tiêu kiểm soát. | Tác nhân bảo vệ điểm cuối được cài trên máy chủ. |
| Kiểm soát bù trừ (compensating control) | Bù đắp khoảng trống khi kiểm soát chính không thể áp dụng hoặc chưa đáp ứng đầy đủ. | Cô lập máy chủ, giới hạn truy cập, allow-list ứng dụng và giám sát chuyên biệt. |
| Kiểm soát thay thế (alternative control) | Một cách thực hiện khác có thể đáp ứng cùng mục tiêu theo thiết kế được chấp thuận. | Dùng cơ chế xác thực tập trung khác để đáp ứng yêu cầu xác thực mạnh. |
| Biện pháp khắc phục (corrective action) | Loại bỏ nguyên nhân hoặc khôi phục trạng thái đáp ứng yêu cầu. | Nâng cấp máy chủ để có thể cài tác nhân bảo vệ theo chuẩn. |
| Chấp nhận rủi ro (risk acceptance) | Người có thẩm quyền quyết định duy trì phần rủi ro còn lại trong giới hạn được giao. | Chấp nhận ngoại lệ có thời hạn sau khi xem xét biện pháp và mức rủi ro còn lại. |

Một biện pháp thay thế có thể đồng thời đóng vai trò bù trừ trong một ngoại lệ. Điểm quan trọng là hồ sơ cần nêu rõ mục tiêu nào được đáp ứng, khoảng trống nào vẫn tồn tại và ai đã phê duyệt cách xử lý.

Kiểm soát bù trừ cũng không đồng nghĩa với việc xóa bỏ yêu cầu ban đầu. Nếu yêu cầu đến từ pháp luật, quy định hoặc hợp đồng và không cho phép ngoại lệ, tổ chức phải đáp ứng nghĩa vụ đó hoặc xử lý theo cơ chế được bên có thẩm quyền chấp nhận. Quyết định nội bộ không thể tự miễn trừ nghĩa vụ bắt buộc.

## 3. Khi nào cần xem xét kiểm soát bù trừ?

Một ngoại lệ có thể được đề xuất khi có lý do xác đáng cho thấy kiểm soát chính chưa thể thực hiện theo cách thông thường. Các tình huống thường gặp gồm:

- **Giới hạn công nghệ:** thiết bị hoặc hệ điều hành cũ không hỗ trợ cơ chế bảo vệ hiện hành.
- **Phụ thuộc nhà cung cấp:** tổ chức không thể thay đổi ngay một thành phần do nhà cung cấp quản lý hoặc do giới hạn hợp đồng.
- **Yêu cầu vận hành:** thay đổi kiểm soát ngay có thể gây gián đoạn dịch vụ trọng yếu hoặc ảnh hưởng đến an toàn vận hành.
- **Giai đoạn chuyển đổi:** hệ thống đang được thay thế, di chuyển hoặc nâng cấp theo kế hoạch có thời hạn.
- **Phạm vi đặc thù:** một nhóm tài sản hoặc quy trình có đặc điểm khác với môi trường tiêu chuẩn và cần biện pháp phù hợp riêng.

Trước khi đề xuất bù trừ, cần xác minh rằng tổ chức đã xem xét phương án triển khai kiểm soát chính, nâng cấp, thay thế hệ thống, thay đổi quy trình hoặc loại bỏ hoạt động. “Tốn thời gian” hay “không thuận tiện” không phải lý do đầy đủ nếu chưa phân tích tác động và phương án khác.

Ngoại lệ phải có phạm vi xác định: tài sản, hệ thống, tài khoản, địa điểm, dữ liệu, đơn vị, yêu cầu bị ảnh hưởng và khoảng thời gian. Không nên áp dụng một ngoại lệ chung cho toàn bộ tổ chức khi chỉ một số tài sản có giới hạn kỹ thuật.

## 4. Nguyên tắc đánh giá kiểm soát bù trừ

### Bám sát mục tiêu kiểm soát

Bắt đầu từ mục tiêu của kiểm soát chính. Nếu mục tiêu là ngăn truy cập trái phép vào dữ liệu, cần xác định kiểm soát bù trừ làm giảm khả năng truy cập bằng con đường nào. Nếu mục tiêu là bảo đảm khả năng khôi phục, cần chứng minh dữ liệu có thể được phục hồi trong thời gian và mức mất dữ liệu chấp nhận được.

Không nên chỉ so sánh tên hoặc số lượng biện pháp. Ba công cụ giám sát không nhất thiết bù được một kiểm soát xác thực bị thiếu nếu chúng không ngăn hoặc phát hiện được hành vi đăng nhập trái phép.

### Có hiệu quả phù hợp với rủi ro

Kiểm soát bù trừ cần tạo ra mức bảo vệ phù hợp với mục tiêu và mức rủi ro. Một biện pháp có thể làm giảm một phần khả năng nhưng để lại tác động nghiêm trọng nếu sự kiện vẫn xảy ra. Khi đó, cần đánh giá liệu tổ hợp kiểm soát có đủ để đưa rủi ro còn lại về giới hạn chấp nhận hay không.

### Bao phủ toàn bộ phạm vi ngoại lệ

Phải xác định chính xác tài sản, người dùng, giao diện, kết nối, dữ liệu và hoạt động thuộc ngoại lệ. Một biện pháp chỉ bảo vệ đường truy cập từ mạng văn phòng sẽ không bù trừ cho đường truy cập quản trị từ xa nếu đường đó vẫn mở.

### Hoạt động độc lập và đáng tin cậy

Nếu kiểm soát bù trừ phụ thuộc vào chính thành phần bị lỗi hoặc cùng một tài khoản có thể vô hiệu hóa cả kiểm soát chính lẫn kiểm soát bù trừ, hiệu quả tổng thể có thể thấp. Cần đánh giá các phụ thuộc, điểm lỗi đơn và quyền thay đổi cấu hình.

### Có thể kiểm chứng

Phải xác định bằng chứng và phép thử trước khi phê duyệt. Nếu không thể chứng minh kiểm soát hoạt động, mức giảm rủi ro chỉ là giả định. Tổ chức cần ghi nhận giới hạn bằng chứng và tránh xếp mức hiệu quả cao hơn những gì đã xác minh.

### Có thời hạn và lối thoát

Kiểm soát bù trừ thường gắn với ngoại lệ có thời hạn. Hồ sơ nên có ngày hết hạn, kế hoạch đưa kiểm soát chính trở lại hoặc loại bỏ tài sản khỏi phạm vi, cùng điều kiện gia hạn và người chịu trách nhiệm.

## 5. Quy trình đánh giá compensating control

Có thể thực hiện theo quy trình sau để đánh giá có cấu trúc và tạo được bằng chứng cho quyết định.

```mermaid
flowchart TD
    A[Xác định yêu cầu và khoảng trống kiểm soát] --> B[Mô tả kịch bản và mục tiêu bảo vệ]
    B --> C[Đề xuất biện pháp bù trừ]
    C --> D[Đánh giá thiết kế, phạm vi và phụ thuộc]
    D --> E[Kiểm tra triển khai và hiệu lực vận hành]
    E --> F[Đánh giá khả năng, tác động và rủi ro còn lại]
    F --> G{Đủ hiệu quả và đúng thẩm quyền?}
    G -->|Không| H[Điều chỉnh biện pháp hoặc chuyển cấp xử lý]
    H --> C
    G -->|Có| I[Phê duyệt ngoại lệ có điều kiện và thời hạn]
    I --> J[Theo dõi, kiểm tra và đánh giá lại]
    J --> K[Đóng ngoại lệ hoặc xin gia hạn có căn cứ]
```

### Bước 1: Xác định yêu cầu và khoảng trống

Ghi rõ kiểm soát chính hoặc yêu cầu nào chưa đáp ứng, phạm vi bị ảnh hưởng, lý do và thời điểm phát hiện. Xác minh khoảng trống là do thiết kế, thiếu triển khai, lỗi vận hành hay giới hạn công nghệ. Phân biệt lỗi tạm thời với giới hạn có tính cấu trúc.

### Bước 2: Mô tả mục tiêu và kịch bản rủi ro

Nêu tài sản, dữ liệu, dịch vụ và mục tiêu cần bảo vệ. Mô tả nguồn rủi ro, sự kiện có thể xảy ra, điểm yếu liên quan và hậu quả. Cần làm rõ kiểm soát chính dự kiến chặn bước nào trong kịch bản.

Ví dụ: máy chủ cũ không có tác nhân bảo vệ điểm cuối; mã độc có thể khai thác dịch vụ chưa vá hoặc tài khoản bị xâm phạm, sau đó thực thi và lan sang hệ thống khác, làm lộ hoặc mã hóa dữ liệu.

### Bước 3: Thiết kế tổ hợp kiểm soát bù trừ

Chọn biện pháp tác động trực tiếp đến các bước rủi ro. Có thể kết hợp kiểm soát phòng ngừa, phát hiện, ứng phó và phục hồi. Mỗi biện pháp cần có mục tiêu, phạm vi, chủ sở hữu, cấu hình, tần suất và điều kiện hoạt động.

Không nên đưa vào hồ sơ những biện pháp chỉ tồn tại trên kế hoạch. Nếu một biện pháp cần triển khai trước khi ngoại lệ có hiệu lực, phải ghi rõ điều kiện tiên quyết và bằng chứng hoàn thành.

### Bước 4: Đánh giá thiết kế và phạm vi

Kiểm tra tổ hợp có bao phủ tất cả con đường liên quan hay không, có điểm lỗi đơn hay không, có thể bị vô hiệu hóa bởi cùng một tài khoản hoặc thành phần hay không. Đánh giá liệu kiểm soát có thực hiện được mục tiêu với mức hiệu quả phù hợp không.

### Bước 5: Xác minh triển khai và hiệu lực vận hành

Kiểm tra cấu hình, quyền, nhật ký, quy trình và hoạt động thực tế. Thực hiện kiểm thử phù hợp với mục tiêu, chẳng hạn thử truy cập từ nguồn không được phép, xác minh cảnh báo được gửi đến người trực, hoặc diễn tập khôi phục dữ liệu.

### Bước 6: Đánh giá rủi ro còn lại

Ước lượng khả năng và tác động sau khi tính các kiểm soát bù trừ đã được xác minh. Ghi rõ đường tấn công nào đã bị hạn chế, đường nào còn tồn tại, giả định và mức độ tin cậy. So sánh kết quả với tiêu chí chấp nhận của tổ chức.

### Bước 7: Trình phê duyệt và theo dõi ngoại lệ

Trình hồ sơ cho đúng người có thẩm quyền. Quyết định cần ghi phạm vi, biện pháp, điều kiện, người sở hữu, thời hạn, chỉ số theo dõi và kế hoạch khắc phục. Sau phê duyệt, theo dõi hiệu lực và đánh giá lại khi có thay đổi hoặc sự cố.

## 6. Đánh giá chất lượng kiểm soát bù trừ

Đánh giá một kiểm soát bù trừ cần xem xét nhiều khía cạnh, thay vì chỉ kiểm tra nó có được bật hay không.

| Khía cạnh | Câu hỏi đánh giá | Ví dụ bằng chứng |
|---|---|---|
| Phù hợp mục tiêu | Biện pháp có xử lý đúng mục tiêu kiểm soát bị thiếu không? | Bản đồ mục tiêu kiểm soát với kịch bản và các bước được bảo vệ. |
| Thiết kế | Cơ chế có đủ mạnh, rõ ràng và có chủ sở hữu không? | Tài liệu thiết kế, quy tắc truy cập, quy trình xử lý. |
| Phạm vi bao phủ | Tất cả tài sản, tài khoản, kết nối và dữ liệu thuộc ngoại lệ đã được bao phủ chưa? | Danh sách tài sản, sơ đồ mạng, báo cáo cấu hình và danh sách ngoại lệ. |
| Triển khai | Biện pháp đã được cấu hình và đưa vào hoạt động chưa? | Cấu hình thực tế, phiếu thay đổi, biên bản nghiệm thu. |
| Hiệu lực vận hành | Biện pháp có hoạt động ổn định và đúng tần suất không? | Nhật ký, báo cáo kiểm thử, hồ sơ cảnh báo và xử lý. |
| Độc lập và phụ thuộc | Biện pháp có phụ thuộc vào thành phần hoặc tài khoản dễ bị xâm phạm không? | Phân tích quyền, sơ đồ phụ thuộc, kiểm tra điểm lỗi đơn. |
| Khả năng phản ứng | Khi phát hiện vi phạm, ai xử lý và trong thời gian bao lâu? | Lịch trực, quy trình leo thang, hồ sơ diễn tập. |
| Khả năng duy trì | Biện pháp có thể được vận hành trong toàn bộ thời hạn ngoại lệ không? | Nguồn lực, hợp đồng, lịch bảo trì và phân công nhân sự. |
| Khả năng kiểm chứng | Có phép thử và tiêu chí thành công rõ ràng không? | Kế hoạch kiểm thử, kết quả, người xác nhận và ngày kiểm tra. |

### Đánh giá theo ba lớp

**Hiệu quả thiết kế (design effectiveness):** biện pháp có giải quyết nguyên nhân hoặc bước của kịch bản, có phạm vi và tiêu chí hoạt động phù hợp không?

**Mức độ triển khai (implementation):** cấu hình, nguồn lực, quyền truy cập và quy trình đã được đưa vào thực tế cho toàn bộ phạm vi chưa?

**Hiệu lực vận hành (operating effectiveness):** biện pháp có hoạt động liên tục, đúng lịch và được xử lý khi phát hiện sai lệch không?

Ví dụ, tổ chức có quy tắc cảnh báo truy cập trái phép trên tài liệu thiết kế. Nhưng nếu máy chủ ngoại lệ chưa gửi nhật ký vào hệ thống giám sát, kiểm soát chưa được triển khai cho đúng phạm vi. Nếu nhật ký đã gửi nhưng cảnh báo không có người trực xử lý, hiệu lực vận hành vẫn chưa đạt.

## 7. Thang đánh giá tham khảo

Tổ chức có thể dùng thang định tính để mô tả mức độ đáp ứng của kiểm soát bù trừ. Thang dưới đây chỉ là ví dụ; cần điều chỉnh theo phương pháp và khẩu vị rủi ro nội bộ.

| Mức | Nhãn | Diễn giải |
|---:|---|---|
| 0 | Không đáp ứng | Không có biện pháp phù hợp hoặc biện pháp không tác động đến mục tiêu kiểm soát. |
| 1 | Rất hạn chế | Có biện pháp nhưng thiết kế yếu, phạm vi thiếu lớn hoặc chưa có bằng chứng triển khai. |
| 2 | Đáp ứng một phần | Một số con đường rủi ro được xử lý; còn ngoại lệ đáng kể hoặc hiệu lực vận hành chưa được xác minh đầy đủ. |
| 3 | Đáp ứng tốt | Thiết kế phù hợp, bao phủ phần lớn phạm vi, có bằng chứng vận hành; còn khoảng trống nhỏ được quản lý. |
| 4 | Đáp ứng mạnh | Bao phủ đầy đủ phạm vi trọng yếu, hoạt động ổn định, được kiểm thử và giám sát; ngoại lệ và phụ thuộc được kiểm soát. |

Không nên lấy điểm này rồi trừ trực tiếp khỏi điểm rủi ro. Mức đáp ứng là nhận định về kiểm soát; mức rủi ro còn lại vẫn cần được đánh giá theo khả năng và tác động của kịch bản. Nếu thiếu bằng chứng, có thể ghi “chưa đủ dữ liệu” thay vì mặc định mức trung bình.

## 8. Bằng chứng cần thu thập

Bằng chứng cần phản ánh cả việc triển khai và hiệu lực. Tùy biện pháp, có thể cần:

- Danh sách tài sản và xác nhận phạm vi ngoại lệ.
- Sơ đồ mạng, luồng dữ liệu, quy tắc tường lửa và cấu hình phân đoạn.
- Danh sách tài khoản, quyền truy cập, nguồn đăng nhập được phép và kết quả rà soát.
- Cấu hình allow-list ứng dụng, báo cáo thay đổi và nhật ký thực thi.
- Nhật ký giám sát, cảnh báo, thời điểm tiếp nhận, thời gian phản hồi và hồ sơ xử lý.
- Kết quả kiểm thử xâm nhập, kiểm thử cấu hình, kiểm tra truy cập hoặc diễn tập ứng phó.
- Báo cáo sao lưu, kết quả khôi phục và bằng chứng về quyền xóa/sửa bản sao lưu.
- Phiếu thay đổi, biên bản nghiệm thu, phê duyệt ngoại lệ và xác nhận của chủ sở hữu.
- Kế hoạch nâng cấp, thay thế hoặc loại bỏ tài sản khỏi phạm vi ngoại lệ.

Ưu tiên bằng chứng trực tiếp, mới và đúng phạm vi. Một ảnh chụp cấu hình chỉ chứng minh trạng thái tại thời điểm chụp; nhật ký theo thời gian và kết quả kiểm thử định kỳ có thể cung cấp bằng chứng mạnh hơn về hiệu lực vận hành.

Nếu có nhiều nguồn bằng chứng, cần kiểm tra tính nhất quán. Ví dụ, danh sách tài sản ghi nhận 20 máy chủ ngoại lệ nhưng báo cáo giám sát chỉ hiển thị 18 máy chủ; hai máy chủ thiếu nhật ký phải được xác minh trước khi kết luận phạm vi đã được bao phủ.

## 9. Ví dụ thực hành: máy chủ cũ không hỗ trợ tác nhân bảo vệ điểm cuối

Một doanh nghiệp sử dụng máy chủ cũ để điều khiển một quy trình nghiệp vụ. Nhà cung cấp xác nhận hệ điều hành không còn hỗ trợ phiên bản tác nhân bảo vệ điểm cuối hiện hành. Nâng cấp ngay có thể làm gián đoạn thiết bị nghiệp vụ; kế hoạch thay thế máy chủ dự kiến hoàn tất trong bốn tháng.

### Khoảng trống và kịch bản rủi ro

Kiểm soát chính là tác nhân bảo vệ điểm cuối có khả năng ngăn, phát hiện và hỗ trợ xử lý mã độc trên máy chủ. Khoảng trống là máy chủ không được tác nhân này bảo vệ. Kịch bản rủi ro: mã độc có thể xâm nhập qua kết nối hoặc tài khoản bị xâm phạm, thực thi trên máy chủ và lan sang hệ thống liên quan, gây gián đoạn hoặc làm sai lệch dữ liệu nghiệp vụ.

### Tổ hợp kiểm soát bù trừ

| Biện pháp | Mục tiêu | Cách xác minh |
|---|---|---|
| Cô lập trong vùng mạng riêng | Giảm khả năng tiếp cận máy chủ từ các vùng không cần thiết. | Kiểm tra sơ đồ mạng, luật tường lửa và thử kết nối từ các vùng không được phép. |
| Chỉ cho phép kết nối từ máy quản trị được kiểm soát | Giới hạn nguồn truy cập quản trị. | Kiểm tra danh sách nguồn, cấu hình truy cập và nhật ký phiên quản trị. |
| Allow-list ứng dụng và thay đổi được phê duyệt | Hạn chế chương trình không được phép thực thi. | Kiểm tra chính sách, danh sách ứng dụng, nhật ký chặn và quy trình phê duyệt. |
| Giám sát lưu lượng và nhật ký máy chủ | Phát hiện hoạt động bất thường. | Xác nhận nguồn nhật ký, thử cảnh báo và kiểm tra hồ sơ tiếp nhận. |
| Kiểm tra tính toàn vẹn và sao lưu được bảo vệ | Phát hiện thay đổi trái phép và hỗ trợ khôi phục. | Kiểm tra kết quả đối chiếu, nhật ký sao lưu và diễn tập phục hồi. |

### Đánh giá hiệu quả

Nhóm đánh giá cần kiểm tra các biện pháp có bao phủ mọi giao diện mạng và tài khoản quản trị hay không. Nếu máy chủ vẫn có kết nối Internet trực tiếp hoặc tài khoản quản trị có thể vô hiệu hóa allow-list, tổ hợp chưa đủ chặt. Nếu nhật ký không được thu thập liên tục hoặc không có người xử lý cảnh báo, lợi ích phát hiện bị hạn chế.

Giả sử kiểm thử xác nhận máy chủ chỉ giao tiếp với các hệ thống được cho phép, phiên quản trị phải đi qua máy trung gian có MFA, ứng dụng ngoài danh sách bị chặn và cảnh báo được xử lý trong thời hạn quy định. Các biện pháp này có thể giảm đáng kể khả năng xâm nhập và thời gian phát hiện. Tuy nhiên, chúng không nhất thiết cung cấp đầy đủ mọi khả năng ngăn chặn và khắc phục của tác nhân bảo vệ điểm cuối.

Nhóm phải ghi rõ phần rủi ro còn lại, chẳng hạn mã độc có thể đi qua một kết nối được cho phép, lỗ hổng chưa biết vẫn tồn tại hoặc thay đổi hợp lệ bị lạm dụng. Người có thẩm quyền quyết định có chấp nhận mức rủi ro này trong bốn tháng hay yêu cầu biện pháp bổ sung.

### Điều kiện ngoại lệ

Hồ sơ có thể yêu cầu:

1. Giữ máy chủ trong vùng mạng riêng và cấm kết nối Internet trực tiếp.
2. Chỉ cho phép quản trị qua máy trung gian được bảo vệ bằng MFA và ghi nhật ký phiên.
3. Kiểm tra allow-list và luật mạng hằng tuần; lưu kết quả.
4. Theo dõi cảnh báo liên tục trong giờ vận hành đã xác định và có đầu mối trực xử lý.
5. Kiểm thử sao lưu và khôi phục theo lịch, xác nhận thời gian phục hồi.
6. Hoàn tất thay thế máy chủ trước ngày hết hạn; mọi thay đổi phạm vi phải được đánh giá lại.

Nếu một điều kiện không đạt, người sở hữu phải báo cáo và chuyển cấp theo quy trình. Ngoại lệ không tự động được gia hạn khi đến hạn.

## 10. Đánh giá phụ thuộc và rủi ro phát sinh từ kiểm soát bù trừ

Kiểm soát bù trừ có thể tạo ra rủi ro mới nếu thiết kế hoặc vận hành không phù hợp. Cần xem xét:

- **Tập trung quyền:** một máy trung gian hoặc tài khoản quản trị trở thành điểm truy cập có quyền quá rộng.
- **Phụ thuộc công cụ:** hệ thống giám sát, máy chủ nhật ký hoặc dịch vụ cảnh báo ngừng hoạt động khiến kiểm soát mất tác dụng.
- **Phụ thuộc con người:** biện pháp yêu cầu kiểm tra thủ công nhưng không có người thay thế hoặc lịch trực phù hợp.
- **Mở rộng bề mặt tấn công:** thêm máy trung gian, cổng quản trị hoặc kết nối có thể tạo đường truy cập mới.
- **Mệt mỏi cảnh báo:** quá nhiều cảnh báo hoặc tiêu chí không rõ khiến sự kiện quan trọng bị bỏ sót.
- **Xung đột cấu hình:** luật mạng, allow-list hoặc quy trình khẩn cấp có thể bị thay đổi mà không được rà soát.

Một tổ hợp kiểm soát chỉ đáng tin cậy khi các phụ thuộc quan trọng cũng được quản lý. Ví dụ, nếu mọi cảnh báo đều gửi đến một nhân viên duy nhất, việc người đó nghỉ phép có thể làm mất khả năng phản ứng. Nếu máy trung gian có thể truy cập mọi máy chủ và dùng chung thông tin xác thực, nó có thể trở thành điểm lỗi đơn nghiêm trọng.

## 11. Ghi nhận ngoại lệ và quyết định

Hồ sơ ngoại lệ cần đủ thông tin để người phê duyệt và người kiểm tra hiểu tại sao kiểm soát bù trừ được lựa chọn và mức rủi ro nào vẫn tồn tại.

| Trường thông tin | Nội dung cần ghi |
|---|---|
| Mã ngoại lệ | Định danh duy nhất để tham chiếu. |
| Yêu cầu/kiểm soát chính | Yêu cầu chưa đáp ứng và mục tiêu cần bảo vệ. |
| Phạm vi | Tài sản, hệ thống, tài khoản, dữ liệu, đơn vị và môi trường. |
| Lý do ngoại lệ | Giới hạn kỹ thuật, phụ thuộc, yêu cầu vận hành hoặc giai đoạn chuyển đổi; kèm bằng chứng. |
| Kịch bản rủi ro | Nguồn, sự kiện, điểm yếu và hậu quả có thể xảy ra. |
| Kiểm soát bù trừ | Mục tiêu, chủ sở hữu, phạm vi, cấu hình và cách vận hành từng biện pháp. |
| Đánh giá hiệu quả | Thiết kế, triển khai, vận hành, phụ thuộc và kết quả kiểm thử. |
| Bằng chứng | Nhật ký, cấu hình, báo cáo, biên bản kiểm thử và xác nhận. |
| Rủi ro còn lại | Khả năng, tác động, mức rủi ro, giả định và độ tin cậy. |
| Người sở hữu rủi ro | Người chịu trách nhiệm theo dõi ngoại lệ và hành động. |
| Người phê duyệt | Cấp có thẩm quyền theo ma trận phê duyệt. |
| Điều kiện và thời hạn | Chỉ số theo dõi, tần suất kiểm tra, ngày hết hạn và điều kiện gia hạn. |
| Kế hoạch khắc phục | Hành động đưa kiểm soát chính trở lại hoặc loại bỏ tài sản khỏi phạm vi. |

Quyết định phê duyệt cần thể hiện rõ ngoại lệ có được chấp nhận, chấp nhận có điều kiện hay bị từ chối. Người sở hữu rủi ro và chủ sở hữu kiểm soát phải được thông báo về nghĩa vụ của mình. Người đánh giá có thể đề xuất mức hiệu quả nhưng không mặc nhiên có quyền chấp nhận rủi ro.

## 12. Theo dõi và đánh giá lại

Kiểm soát bù trừ có thể mất hiệu lực khi hệ thống, cấu hình, nhân sự hoặc môi trường thay đổi. Cần đánh giá lại khi:

- Có thay đổi về tài sản, hệ điều hành, ứng dụng, luồng dữ liệu hoặc kết nối.
- Phạm vi ngoại lệ tăng hoặc xuất hiện tài khoản, thiết bị mới.
- Một kiểm soát bù trừ bị vô hiệu hóa, lỗi hoặc không đạt kết quả kiểm thử.
- Có sự cố hoặc dấu hiệu cho thấy biện pháp không ngăn/phát hiện được sự kiện như dự kiến.
- Nhà cung cấp thay đổi điều kiện hỗ trợ hoặc xuất hiện bản nâng cấp cho phép triển khai kiểm soát chính.
- Người vận hành, nguồn lực hoặc nhà cung cấp kiểm soát thay đổi.
- Có phương thức đe dọa mới làm giảm hiệu quả của tổ hợp kiểm soát.
- Ngoại lệ đến ngày hết hạn hoặc điều kiện phê duyệt không được đáp ứng.

Việc rà soát cần xác định tiếp tục sử dụng, điều chỉnh, gia hạn có căn cứ hay đóng ngoại lệ. Nếu gia hạn, phải đánh giá lại lý do, hiệu lực, rủi ro còn lại và thẩm quyền; không sao chép phê duyệt cũ mà không xem xét bằng chứng mới.

Ngoại lệ nên được đóng khi kiểm soát chính đã được triển khai và kiểm chứng, hệ thống đã được thay thế hoặc tài sản không còn thuộc phạm vi. Khi đóng, lưu bằng chứng hoàn tất, ngày đóng và người xác nhận.

## 13. Lỗi thường gặp khi đánh giá compensating control

- **Chỉ đổi tên biện pháp:** gọi một biện pháp hiện có là “bù trừ” mà không chứng minh mối liên hệ với mục tiêu kiểm soát.
- **Đếm số lượng thay cho hiệu quả:** nhiều biện pháp không đồng nghĩa với mức bảo vệ tương đương; cần đánh giá tác dụng thực tế.
- **Bỏ sót con đường rủi ro:** kiểm soát chỉ bảo vệ một giao diện nhưng tài sản còn đường truy cập khác.
- **Không kiểm tra độc lập:** kiểm soát bù trừ phụ thuộc vào cùng tài khoản hoặc thành phần bị ảnh hưởng.
- **Dựa vào tài liệu thay cho vận hành:** chính sách đã ban hành nhưng cấu hình hoặc quy trình chưa thực hiện.
- **Chấp nhận cảnh báo mà không có phản ứng:** phát hiện không tạo ra giảm tác động nếu không có người tiếp nhận và xử lý.
- **Tính biện pháp dự kiến:** kế hoạch tương lai bị tính như kiểm soát đang hoạt động.
- **Không ghi nhận rủi ro còn lại:** giả định kiểm soát bù trừ loại bỏ hoàn toàn rủi ro.
- **Không giới hạn thời hạn:** ngoại lệ tạm thời trở thành thường xuyên mà không có kế hoạch khắc phục.
- **Bỏ qua nghĩa vụ bắt buộc:** dùng phê duyệt nội bộ để thay thế yêu cầu pháp lý hoặc hợp đồng.

## 14. Bài tập áp dụng

Một tổ chức tài chính sử dụng ứng dụng cũ để xử lý một số giao dịch nội bộ. Ứng dụng không hỗ trợ MFA và nhà cung cấp chưa có bản nâng cấp trong sáu tháng tới. Tài khoản vận hành có quyền truy cập dữ liệu giao dịch; ứng dụng kết nối với cơ sở dữ liệu và một dịch vụ báo cáo. Tổ chức có thể đặt ứng dụng trong vùng mạng riêng, giới hạn truy cập qua máy trung gian, giám sát truy vấn và ghi lại phiên quản trị.

**Yêu cầu:**

1. Xác định kiểm soát chính chưa đáp ứng, mục tiêu kiểm soát và phạm vi ngoại lệ.
2. Viết một kịch bản rủi ro nếu thông tin đăng nhập bị lộ hoặc tài khoản bị lạm dụng.
3. Đánh giá từng biện pháp bù trừ theo thiết kế, triển khai, hiệu lực vận hành và phạm vi.
4. Xác định các con đường truy cập còn lại và phụ thuộc của máy trung gian, hệ thống giám sát.
5. Đề xuất bằng chứng và phép thử để xác minh hiệu quả của tổ hợp kiểm soát.
6. Ước lượng rủi ro còn lại, nêu giả định và mức độ tin cậy.
7. Đề xuất điều kiện, thời hạn, người sở hữu, cấp phê duyệt và kế hoạch đóng ngoại lệ.

**Gợi ý phân tích:**

- Máy trung gian cần được bảo vệ bằng MFA, phân quyền tối thiểu, quản lý phiên và giám sát; nếu máy này có thể bị truy cập trực tiếp hoặc dùng chung tài khoản, hiệu quả bù trừ giảm.
- Vùng mạng riêng cần được kiểm tra bằng luật mạng và phép thử từ các nguồn không được phép; cần kiểm tra cả kết nối đến cơ sở dữ liệu và dịch vụ báo cáo.
- Giám sát truy vấn chỉ có tác dụng khi dữ liệu được thu thập đầy đủ, ngưỡng cảnh báo phù hợp và có người xử lý trong thời hạn.
- Ghi phiên quản trị hỗ trợ truy vết nhưng không tự ngăn hành vi trái phép; cần kết hợp kiểm soát quyền và cơ chế chặn phù hợp.
- Ngoại lệ cần hết hạn khi có bản nâng cấp hoặc sau sáu tháng; nếu nhà cung cấp tiếp tục trì hoãn, phải đánh giá lại và trình phê duyệt mới.

## Ghi nhớ

- Compensating control là biện pháp bù đắp khoảng trống của kiểm soát chính bằng cách xử lý mục tiêu kiểm soát hoặc con đường rủi ro liên quan.
- Đánh giá phải bắt đầu từ yêu cầu, mục tiêu, kịch bản và phạm vi ngoại lệ.
- Cần kiểm tra thiết kế, triển khai, hiệu lực vận hành, phạm vi bao phủ, phụ thuộc và khả năng phản ứng.
- Bằng chứng phải trực tiếp, mới và đúng phạm vi; kiểm soát trên tài liệu chưa chứng minh hiệu lực.
- Rủi ro còn lại cần được đánh giá riêng; không giả định kiểm soát bù trừ loại bỏ hoàn toàn rủi ro.
- Ngoại lệ cần người sở hữu, người phê duyệt đúng thẩm quyền, điều kiện theo dõi, ngày hết hạn và kế hoạch khắc phục.
- Phải đánh giá lại khi bối cảnh hoặc hiệu lực kiểm soát thay đổi và đóng ngoại lệ khi kiểm soát chính đã được khôi phục hoặc tài sản được loại bỏ.

Đánh giá compensating control giúp tổ chức xử lý các giới hạn thực tế mà vẫn duy trì kỷ luật quản trị rủi ro. Quyết định chỉ có cơ sở khi biện pháp bù trừ được kiểm chứng, phần rủi ro còn lại được hiểu rõ và ngoại lệ được quản lý đến khi đóng.
