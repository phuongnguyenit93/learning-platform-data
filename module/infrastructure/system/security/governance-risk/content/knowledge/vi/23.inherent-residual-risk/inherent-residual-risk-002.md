# Control effect

## Mục tiêu bài học

Sau bài học, người học có thể:

- Giải thích control effect (tác động của biện pháp kiểm soát) trong phân tích rủi ro an toàn thông tin.
- Phân biệt rủi ro vốn có, rủi ro hiện tại và rủi ro còn lại theo trạng thái kiểm soát.
- Phân tích cách kiểm soát phòng ngừa, phát hiện, ứng phó và phục hồi ảnh hưởng đến khả năng xảy ra hoặc mức độ tác động.
- Đánh giá riêng chất lượng thiết kế, mức triển khai và hiệu lực vận hành của một kiểm soát.
- Sử dụng bằng chứng để xác định mức giảm rủi ro hợp lý và ghi lại các giả định, giới hạn.
- Tránh tính trùng tác động kiểm soát hoặc đánh giá thấp rủi ro còn lại.

## 1. Control effect là gì?

Trong quản trị rủi ro an toàn thông tin, **control effect là tác động mà một hoặc nhiều biện pháp kiểm soát tạo ra đối với khả năng xảy ra, mức độ tác động hoặc cả hai của một kịch bản rủi ro**. Kiểm soát có thể làm cho sự kiện khó xảy ra hơn, giúp phát hiện và ngăn sự kiện lan rộng, giảm hậu quả hoặc khôi phục hoạt động nhanh hơn.

Ví dụ, xác thực đa yếu tố (MFA) làm giảm khả năng kẻ tấn công sử dụng riêng mật khẩu bị đánh cắp để đăng nhập. Giám sát đăng nhập bất thường có thể giúp phát hiện tài khoản bị chiếm quyền sớm hơn. Bản sao lưu đã kiểm thử có thể giảm thời gian gián đoạn và lượng dữ liệu bị mất khi hệ thống bị mã hóa. Ba kiểm soát này tác động vào các phần khác nhau của cùng một kịch bản.

Đánh giá control effect giúp tổ chức trả lời:

- Kiểm soát được thiết kế để ngăn chặn, phát hiện hay giảm hậu quả của sự kiện nào?
- Kiểm soát có bao phủ đúng tài sản, người dùng, quy trình và con đường tấn công liên quan không?
- Kiểm soát đã được triển khai và đang vận hành thực tế chưa?
- Bằng chứng nào cho thấy kiểm soát hoạt động hiệu quả?
- Kiểm soát làm thay đổi khả năng, tác động hay cả hai? Mức thay đổi có cơ sở nào?
- Sau khi tính đến các kiểm soát, rủi ro nào vẫn còn và ai chịu trách nhiệm theo dõi?

Không thể kết luận rủi ro thấp chỉ vì tổ chức có nhiều chính sách, công cụ hoặc quy trình. Điều quan trọng là kiểm soát cụ thể có tác dụng với kịch bản đang đánh giá hay không và tác dụng đó đã được xác minh đến đâu.

## 2. Mối liên hệ giữa kiểm soát và các trạng thái rủi ro

Để mô tả ảnh hưởng của kiểm soát, nhiều phương pháp quản trị phân biệt ba trạng thái:

- **Rủi ro vốn có (inherent risk):** mức rủi ro trước khi tính đến tác động của các biện pháp kiểm soát.
- **Rủi ro hiện tại (current risk):** mức rủi ro trong điều kiện đang vận hành, sau khi xem xét các kiểm soát hiện có và hiệu lực thực tế của chúng.
- **Rủi ro còn lại (residual risk):** mức rủi ro vẫn tồn tại sau khi các biện pháp xử lý đã được triển khai và đánh giá hiệu lực.

Một số tổ chức dùng thuật ngữ “residual risk” cho rủi ro sau khi tính mọi kiểm soát hiện có, không tách riêng “current risk”. Vì vậy, quy trình nội bộ cần định nghĩa rõ cách dùng thuật ngữ và thời điểm đo lường. Trong bài học này, current risk chỉ trạng thái hiện tại; residual risk chỉ trạng thái sau các hành động xử lý đã được triển khai và kiểm chứng.

```mermaid
flowchart LR
    A[Rủi ro vốn có\nChưa tính kiểm soát] --> B[Áp dụng kiểm soát hiện có]
    B --> C[Rủi ro hiện tại\nKiểm soát đang vận hành]
    C --> D[Thực hiện kế hoạch xử lý]
    D --> E[Kiểm chứng hiệu lực]
    E --> F[Rủi ro còn lại\nSau xử lý]
```

Ví dụ, kịch bản chiếm quyền tài khoản có thể có rủi ro vốn có cao khi hệ thống cho phép đăng nhập bằng mật khẩu đơn lẻ. Nếu MFA đã triển khai cho toàn bộ tài khoản quan trọng và hoạt động đúng, khả năng xảy ra có thể giảm trong đánh giá rủi ro hiện tại. Nếu tổ chức bổ sung cảnh báo đăng nhập, quy trình khóa tài khoản và diễn tập ứng phó, sau khi các biện pháp này được triển khai và kiểm chứng, mức rủi ro còn lại có thể tiếp tục giảm.

Một kế hoạch kiểm soát chưa hoàn tất không làm giảm rủi ro hiện tại. Ví dụ, nếu dự án MFA mới được phê duyệt nhưng chưa triển khai, đánh giá phải phản ánh trạng thái chưa có MFA. Không được ghi nhận mức rủi ro thấp hơn dựa trên một biện pháp mới chỉ nằm trong kế hoạch.

## 3. Kiểm soát tác động đến khả năng và tác động ra sao?

Khi phân tích một kịch bản, cần xác định rõ kiểm soát làm thay đổi phần nào của chuỗi sự kiện. Một biện pháp có thể ảnh hưởng đến nhiều bước, nhưng không nên tự động giả định rằng mọi kiểm soát đều làm giảm cả khả năng và tác động.

### Kiểm soát làm giảm khả năng xảy ra

Kiểm soát phòng ngừa thường làm giảm khả năng sự kiện khởi phát hoặc làm giảm khả năng tác nhân hoàn thành một bước cần thiết. Ví dụ:

- MFA làm giảm khả năng đăng nhập trái phép bằng mật khẩu bị lộ.
- Quản lý bản vá làm giảm khả năng khai thác lỗ hổng đã biết.
- Phân quyền tối thiểu làm giảm số tài khoản có thể truy cập dữ liệu nhạy cảm.
- Phân đoạn mạng làm giảm khả năng mã độc lan từ một máy sang các hệ thống trọng yếu.
- Phê duyệt thay đổi và rà soát độc lập làm giảm khả năng thay đổi sai hoặc trái phép được đưa vào vận hành.

Các kiểm soát này không nhất thiết làm giảm hậu quả nếu sự kiện vẫn xảy ra. Ví dụ, MFA có thể ngăn một số cách chiếm tài khoản nhưng không tự giảm số hồ sơ bị lộ nếu kẻ tấn công vẫn truy cập được bằng một con đường khác.

### Kiểm soát làm giảm mức độ tác động

Kiểm soát phát hiện, ứng phó và phục hồi có thể giới hạn phạm vi, thời gian hoặc hậu quả của sự kiện. Ví dụ:

- Cảnh báo đăng nhập bất thường giúp phát hiện tài khoản bị chiếm quyền sớm.
- Giới hạn tốc độ truy vấn và cảnh báo tải dữ liệu hàng loạt có thể hạn chế lượng dữ liệu bị lấy đi.
- Kế hoạch ứng phó sự cố giúp cô lập máy bị nhiễm và giảm phạm vi lây lan.
- Bản sao lưu ngoại tuyến hoặc bất biến, nếu được bảo vệ và kiểm thử, giúp khôi phục dữ liệu sau mã độc tống tiền.
- Hệ thống dự phòng giúp duy trì dịch vụ khi thành phần chính bị lỗi.

Một số kiểm soát phát hiện không ngăn sự kiện đầu tiên. Chúng có thể làm giảm tác động nhờ rút ngắn thời gian kẻ tấn công hiện diện hoặc giới hạn số tài sản bị ảnh hưởng. Nếu không có khả năng phản ứng kịp thời, cảnh báo đơn thuần có thể không tạo ra mức giảm tác động đáng kể.

### Kiểm soát có thể tác động đến cả hai chiều

Một kiểm soát nhiều lớp có thể vừa làm giảm khả năng sự kiện tiến triển, vừa làm giảm hậu quả. Ví dụ, phân đoạn mạng kết hợp giám sát lưu lượng có thể làm giảm khả năng mã độc lan rộng và giúp phát hiện vùng mạng bị ảnh hưởng sớm hơn. Tuy nhiên, cần phân tích từng cơ chế cụ thể để tránh ghi nhận cùng một tác dụng hai lần.

| Loại kiểm soát | Tác dụng thường gặp | Ví dụ |
|---|---|---|
| Phòng ngừa (preventive) | Giảm khả năng sự kiện khởi phát hoặc thành công. | MFA, vá lỗi, phân quyền tối thiểu, kiểm soát truy cập vật lý. |
| Phát hiện (detective) | Phát hiện sự kiện sớm, hỗ trợ giới hạn phạm vi và thời gian ảnh hưởng. | Giám sát nhật ký, cảnh báo bất thường, phát hiện mã độc. |
| Ứng phó (responsive) | Ngăn sự kiện tiếp diễn hoặc lan rộng. | Cô lập thiết bị, khóa tài khoản, quy trình xử lý sự cố. |
| Khắc phục/phục hồi (corrective/recovery) | Khôi phục trạng thái chấp nhận được và giảm tổn thất kéo dài. | Khôi phục bản sao lưu, chuyển đổi dự phòng, kế hoạch duy trì hoạt động. |
| Răn đe (deterrent) | Làm giảm động cơ hoặc mức sẵn sàng thực hiện hành vi. | Cảnh báo giám sát, chế tài nội bộ, kiểm soát ra vào có ghi nhận. |

Phân loại trên mang tính chức năng. Một kiểm soát có thể phục vụ nhiều mục đích tùy cách triển khai. Điều cần ghi trong hồ sơ là tác dụng cụ thể đối với kịch bản đang đánh giá.

## 4. Thiết kế kiểm soát tốt chưa đủ

Để đánh giá control effect, cần xem xét ít nhất ba khía cạnh: thiết kế, triển khai và vận hành.

### Hiệu quả thiết kế (design effectiveness)

Thiết kế hiệu quả khi kiểm soát được lựa chọn phù hợp với nguyên nhân hoặc bước của kịch bản, có mục tiêu rõ, có chủ sở hữu và có khả năng giảm rủi ro theo cách dự kiến.

Ví dụ, tổ chức quy định MFA cho tài khoản quản trị để giảm nguy cơ truy cập trái phép. Thiết kế cần xác định loại tài khoản, hệ thống, phương thức xác thực, trường hợp ngoại lệ và cách xử lý khi mất thiết bị. Nếu chỉ bật MFA cho nhân viên văn phòng nhưng bỏ qua tài khoản dịch vụ và tài khoản quản trị đám mây, thiết kế chưa bao phủ đầy đủ phạm vi rủi ro.

### Mức độ triển khai (implementation)

Kiểm soát phải được cấu hình, cung cấp nguồn lực và đưa vào quy trình thực tế. Một chính sách có thể được phê duyệt nhưng chưa được cấu hình trên hệ thống; một công cụ có thể được mua nhưng chưa được kết nối với nguồn nhật ký cần giám sát.

Ví dụ, danh sách yêu cầu MFA đã được ban hành nhưng báo cáo cấu hình cho thấy một số tài khoản quản trị vẫn đăng nhập bằng mật khẩu đơn lẻ. Khi đó, kiểm soát chưa được triển khai đầy đủ và không thể ghi nhận hiệu quả cho toàn bộ phạm vi.

### Hiệu lực vận hành (operating effectiveness)

Kiểm soát vận hành hiệu quả khi hoạt động ổn định theo yêu cầu, đúng tần suất, đúng người chịu trách nhiệm và xử lý được các ngoại lệ. Cần xem xét liệu kiểm soát có được duy trì theo thời gian hay chỉ hoạt động tại thời điểm kiểm tra.

Ví dụ, hệ thống có chức năng cảnh báo đăng nhập bất thường nhưng cảnh báo không được gửi đến người trực, hoặc cảnh báo được gửi nhưng không ai xử lý theo thời hạn. Kiểm soát tồn tại về mặt kỹ thuật nhưng hiệu lực vận hành bị suy giảm.

Ba khía cạnh này có quan hệ nối tiếp. Thiết kế không phù hợp sẽ không tạo ra tác dụng mong muốn; thiết kế tốt nhưng chưa triển khai cũng không giảm rủi ro; kiểm soát đã triển khai nhưng không vận hành đúng có thể mất hiệu lực.

## 5. Đánh giá mức độ hiệu quả của kiểm soát

Có thể đánh giá từng kiểm soát theo các câu hỏi sau:

1. **Mục tiêu:** Kiểm soát nhằm ngăn, phát hiện hay giảm hậu quả của sự kiện nào?
2. **Phạm vi:** Kiểm soát bao phủ hệ thống, dữ liệu, tài khoản, địa điểm và nhà cung cấp nào?
3. **Thiết kế:** Cơ chế có phù hợp với nguyên nhân và con đường sự kiện không?
4. **Triển khai:** Cấu hình, quy trình và nguồn lực đã được đưa vào sử dụng chưa?
5. **Vận hành:** Kiểm soát có hoạt động liên tục, đúng tần suất và có người xử lý không?
6. **Ngoại lệ:** Có tài khoản, thiết bị, ứng dụng hoặc quy trình nào nằm ngoài phạm vi không? Ngoại lệ có được phê duyệt và theo dõi không?
7. **Bằng chứng:** Có thể xác minh hiệu lực bằng dữ liệu, hồ sơ hoặc kết quả kiểm thử nào?
8. **Phụ thuộc:** Kiểm soát có phụ thuộc vào một người, hệ thống hoặc nhà cung cấp khác không?

Một thang đánh giá tham khảo:

| Mức | Nhãn | Diễn giải |
|---:|---|---|
| 0 | Không có/không phù hợp | Chưa có kiểm soát hoặc kiểm soát không liên quan đến kịch bản. |
| 1 | Yếu | Thiết kế hoặc triển khai có thiếu sót lớn; phạm vi bao phủ thấp; hiệu lực vận hành chưa được chứng minh. |
| 2 | Một phần | Có tác dụng nhưng còn ngoại lệ hoặc khoảng trống đáng kể; bằng chứng vận hành chưa đầy đủ. |
| 3 | Tốt | Thiết kế phù hợp, triển khai rộng và có bằng chứng cho thấy kiểm soát vận hành ổn định; còn một số giới hạn nhỏ. |
| 4 | Mạnh | Bao phủ đầy đủ phạm vi quan trọng, vận hành ổn định, được giám sát và kiểm thử định kỳ; ngoại lệ được quản lý chặt chẽ. |

Thang này chỉ là ví dụ. Tổ chức cần xác định cách chấm, yêu cầu bằng chứng và ý nghĩa của từng mức. Không nên dùng điểm kiểm soát như một con số phổ quát có thể trừ trực tiếp khỏi điểm rủi ro.

## 6. Bằng chứng chứng minh control effect

Bằng chứng giúp phân biệt kiểm soát được mô tả trên giấy với kiểm soát thực sự hoạt động. Loại bằng chứng phụ thuộc vào mục tiêu và cách thức vận hành của kiểm soát.

| Kiểm soát | Bằng chứng có thể xem xét |
|---|---|
| MFA | Báo cáo cấu hình, danh sách tài khoản được bao phủ, danh sách ngoại lệ, nhật ký xác thực và kết quả kiểm tra tài khoản đặc quyền. |
| Quản lý bản vá | Báo cáo tài sản, trạng thái phiên bản, lịch triển khai bản vá, ngoại lệ được phê duyệt và kết quả quét sau vá. |
| Rà soát quyền | Danh sách quyền trước/sau rà soát, xác nhận của chủ sở hữu, hồ sơ thu hồi quyền và nhật ký thay đổi. |
| Giám sát và cảnh báo | Quy tắc cảnh báo, nguồn nhật ký, kết quả kiểm thử, hồ sơ tiếp nhận và xử lý cảnh báo, thời gian phản hồi. |
| Sao lưu và phục hồi | Nhật ký sao lưu, cấu hình bảo vệ bản sao, quyền truy cập, kết quả kiểm thử khôi phục và thời gian phục hồi đo được. |
| Ứng phó sự cố | Kế hoạch được phê duyệt, phân công trực, biên bản diễn tập, hồ sơ sự cố và thời gian cô lập/khắc phục. |

Ưu tiên bằng chứng trực tiếp, mới và bao phủ đúng phạm vi. Một ảnh chụp cấu hình tại một thời điểm có thể chứng minh trạng thái khi chụp nhưng chưa đủ chứng minh kiểm soát vận hành ổn định trong cả năm. Cần kết hợp nhiều loại bằng chứng nếu kiểm soát có tính liên tục.

Khi bằng chứng chưa đủ, ghi rõ giới hạn và mức độ tin cậy. Không nên mặc định kiểm soát hoạt động tốt chỉ vì chưa có sự cố; sự vắng mặt của sự cố có thể do chưa bị thử thách hoặc chưa được phát hiện.

## 7. Ước lượng mức giảm rủi ro

Tổ chức có thể dùng phương pháp định tính, bán định lượng hoặc định lượng để xem xét mức giảm rủi ro do kiểm soát tạo ra. Cách áp dụng phải phù hợp với phương pháp đánh giá đã phê duyệt.

### Cách tiếp cận định tính

Nhóm đánh giá mô tả khả năng và tác động trước và sau khi tính kiểm soát, kèm lý do. Ví dụ:

- Trước MFA: khả năng tài khoản bị chiếm quyền bằng mật khẩu bị lộ được xếp mức 4.
- Sau khi MFA được triển khai đầy đủ và kiểm chứng: khả năng có thể giảm xuống mức 2 hoặc 3 tùy phương thức tấn công còn lại.
- Tác động nếu tài khoản đặc quyền vẫn bị chiếm quyền có thể vẫn ở mức 4 vì dữ liệu và chức năng quản trị vẫn có giá trị cao.

Điểm quan trọng là kiểm soát làm thay đổi khả năng, còn tác động có thể giữ nguyên. Nhóm cần mô tả con đường tấn công nào đã bị ngăn và con đường nào vẫn còn.

### Cách tiếp cận bán định lượng

Nếu phương pháp dùng thang điểm khả năng (L) và tác động (I), tổ chức có thể tính điểm rủi ro tham khảo:

\[
R = L \times I
\]

Giả sử trước kiểm soát, `L=4`, `I=4`, điểm rủi ro vốn có là `16`. Sau khi xác minh MFA, giám sát và giới hạn quyền hoạt động hiệu quả, nhóm đánh giá `L=2`, trong khi `I=4` vẫn giữ nguyên. Điểm rủi ro hiện tại tham khảo là `8`.

Các con số chỉ minh họa cách sử dụng thang điểm. Không có nghĩa kiểm soát đã làm rủi ro giảm chính xác 50%. Điểm định tính là thang thứ bậc, không phải xác suất hoặc giá trị tổn thất đo lường trực tiếp. Tổ chức cần nêu tiêu chí, bằng chứng và lý do cho mỗi thay đổi điểm.

### Cách tiếp cận định lượng

Khi có dữ liệu đáng tin cậy, tổ chức có thể ước lượng tần suất sự kiện, xác suất thành công, thời gian gián đoạn hoặc tổn thất trước và sau kiểm soát. Ví dụ, kết quả diễn tập có thể cho thấy thời gian khôi phục giảm từ 12 giờ xuống 3 giờ sau khi cải thiện quy trình và bản sao lưu.

Ước lượng định lượng cần nêu rõ khoảng thời gian, nguồn dữ liệu, giả định và độ bất định. Không nên suy ra mức giảm từ một thử nghiệm đơn lẻ nếu điều kiện thử nghiệm khác xa môi trường thực tế.

## 8. Tránh tính trùng hoặc phóng đại tác động kiểm soát

Một số lỗi khiến mức rủi ro hiện tại hoặc còn lại thấp hơn thực tế:

- **Tính cùng một tác dụng nhiều lần:** MFA, chính sách mật khẩu và cảnh báo đăng nhập có thể cùng liên quan đến chiếm quyền tài khoản. Cần xác định mỗi biện pháp chặn bước nào và tránh trừ lặp cùng một phần khả năng.
- **Cộng điểm kiểm soát một cách cơ học:** ba kiểm soát có điểm 2 không có nghĩa rủi ro tự động giảm sáu điểm. Tác dụng phụ thuộc vào quan hệ, phạm vi và hiệu lực thực tế.
- **Tính kiểm soát dự kiến:** kế hoạch mua công cụ hoặc chính sách đang chờ phê duyệt chưa tạo ra hiệu lực hiện tại.
- **Bỏ qua ngoại lệ:** một kiểm soát bao phủ 95% tài khoản vẫn để lại 5% tài khoản cần đánh giá riêng, nhất là khi đó là tài khoản đặc quyền.
- **Chỉ xem xét thiết kế:** có quy trình hoặc công cụ không đồng nghĩa chúng được thực hiện đúng và liên tục.
- **Dùng một bằng chứng quá cũ:** trạng thái cấu hình hoặc kết quả kiểm thử trước đây có thể không còn phản ánh hiện tại.
- **Cho rằng kiểm soát loại bỏ hoàn toàn rủi ro:** tác nhân có thể dùng con đường khác, lỗi vận hành vẫn có thể xảy ra và kiểm soát có thể thất bại.
- **Giảm cả khả năng lẫn tác động không có căn cứ:** một biện pháp phòng ngừa thường không làm giảm hậu quả nếu sự kiện vẫn xảy ra.

Hãy đánh giá từng kiểm soát theo kịch bản, lập bản đồ bước mà kiểm soát tác động và giải thích mức giảm bằng bằng chứng. Khi nhiều kiểm soát phụ thuộc nhau, cần xem xét hiệu quả của cả chuỗi thay vì giả định tác dụng độc lập.

## 9. Ví dụ tổng hợp: kiểm soát mã độc tống tiền

Một doanh nghiệp lưu dữ liệu đơn hàng trên máy chủ nội bộ. Kịch bản là mã độc tống tiền xâm nhập, lan đến máy chủ dữ liệu và làm bản sao lưu không thể sử dụng, khiến hoạt động bán hàng bị gián đoạn.

### Rủi ro vốn có

Trước khi tính đến kiểm soát, nhóm đánh giá xem xét khả năng hệ thống bị xâm nhập và mã hóa dữ liệu cùng bản sao lưu. Giả sử thang nội bộ cho kết quả `L=4` và `I=5`. Rủi ro vốn có được xếp ở mức rất cao theo ma trận giả định.

### Kiểm soát hiện có và tác động

| Kiểm soát | Bằng chứng cần có | Tác động dự kiến |
|---|---|---|
| Vá lỗi định kỳ | Báo cáo tài sản, trạng thái bản vá và ngoại lệ. | Giảm khả năng khai thác lỗ hổng đã biết. |
| Phân đoạn mạng | Sơ đồ mạng, luật truy cập và kết quả kiểm thử đường truyền. | Giảm khả năng mã độc lan sang máy chủ và vùng sao lưu. |
| Bảo vệ điểm cuối | Báo cáo bao phủ, trạng thái cập nhật, cảnh báo và kết quả kiểm tra. | Giảm khả năng mã độc thực thi hoặc tồn tại mà không bị phát hiện. |
| Sao lưu bất biến | Cấu hình lưu trữ, quyền xóa/sửa, nhật ký sao lưu và kiểm thử khôi phục. | Giảm tác động bằng cách giữ bản sao có thể phục hồi. |
| Kế hoạch ứng phó | Biên bản diễn tập, danh sách trực và hồ sơ xử lý cảnh báo. | Giảm thời gian phát hiện, cô lập và phục hồi. |

Giả sử nhóm xác minh các kiểm soát phòng ngừa bao phủ phần lớn máy chủ và phân đoạn mạng hoạt động đúng, nhưng vẫn còn một số máy chủ cũ chưa được vá. Bản sao lưu bất biến đã được thiết lập và thử khôi phục thành công. Nhóm có thể đánh giá khả năng giảm từ mức 4 xuống mức 2 hoặc 3 tùy tiêu chí và mức ngoại lệ. Tác động có thể giảm từ mức 5 xuống mức 3 hoặc 4 nếu thời gian khôi phục và lượng dữ liệu mất được chứng minh đã giảm.

Không nên tự động chọn mức thấp nhất. Nhóm phải kiểm tra liệu bản sao lưu có tách biệt thực sự, thông tin xác thực có được bảo vệ, quyền xóa có bị giới hạn và bài kiểm thử có đại diện cho tình huống sự cố không. Nếu một tài khoản quản trị bị chiếm quyền vẫn có thể xóa bản sao lưu, tác động có thể cao hơn dự kiến.

### Rủi ro hiện tại và rủi ro còn lại

Rủi ro hiện tại phản ánh những kiểm soát đang hoạt động tại thời điểm đánh giá. Nếu doanh nghiệp còn kế hoạch thay thế máy chủ cũ và bổ sung diễn tập, các biện pháp chưa hoàn thành không được tính vào mức hiện tại.

Sau khi máy chủ cũ được vá hoặc thay thế, diễn tập ứng phó hoàn tất và kết quả được xác minh, tổ chức có thể đánh giá lại để xác định rủi ro còn lại. Rủi ro vẫn tồn tại vì mã độc mới, lỗi con người, tài khoản bị xâm phạm hoặc sự cố nhà cung cấp vẫn có thể xảy ra. Người có thẩm quyền cần quyết định chấp nhận, theo dõi hoặc yêu cầu xử lý thêm.

## 10. Ghi nhận control effect trong hồ sơ rủi ro

Để quyết định có thể được xem xét lại, hồ sơ nên thể hiện mối liên hệ giữa kịch bản, kiểm soát và mức thay đổi rủi ro.

| Trường thông tin | Nội dung cần ghi |
|---|---|
| Kịch bản rủi ro | Sự kiện có thể xảy ra, tài sản và mục tiêu chịu ảnh hưởng. |
| Rủi ro vốn có | Mức khả năng, tác động và căn cứ trước khi tính kiểm soát. |
| Kiểm soát liên quan | Tên, mục tiêu, chủ sở hữu và phạm vi của từng kiểm soát. |
| Loại tác động | Giảm khả năng, giảm tác động hoặc hỗ trợ cả hai. |
| Thiết kế và triển khai | Cách kiểm soát được thiết kế, trạng thái triển khai và ngoại lệ. |
| Hiệu lực vận hành | Kết quả kiểm tra, tần suất, thời gian hoạt động và cách xử lý ngoại lệ. |
| Bằng chứng | Tài liệu, nhật ký, báo cáo cấu hình, kết quả kiểm thử hoặc diễn tập. |
| Rủi ro hiện tại | Mức đánh giá sau khi xem xét kiểm soát đang hoạt động. |
| Kế hoạch xử lý | Hành động còn thiếu, người phụ trách và thời hạn. |
| Rủi ro còn lại | Mức đánh giá sau khi biện pháp xử lý đã hoàn tất và được kiểm chứng. |
| Quyết định | Chấp nhận, theo dõi, chuyển cấp hoặc xử lý thêm; người có thẩm quyền. |

Ví dụ ghi nhận ngắn:

| Trường | Giá trị minh họa |
|---|---|
| Kịch bản | Tài khoản quản trị bị chiếm quyền và dữ liệu nhân sự bị truy cập trái phép. |
| Rủi ro vốn có | Khả năng 4, tác động 4; mức cao theo tiêu chí giả định. |
| Kiểm soát | MFA, phân quyền tối thiểu, giám sát đăng nhập và quy trình khóa tài khoản. |
| Loại tác động | MFA giảm khả năng đăng nhập trái phép; giám sát và khóa tài khoản giảm thời gian truy cập trái phép. |
| Bằng chứng | Báo cáo bao phủ MFA, danh sách quyền, nhật ký cảnh báo và hồ sơ xử lý. |
| Rủi ro hiện tại | Khả năng 2, tác động 4; mức trung bình theo tiêu chí giả định. |
| Kế hoạch xử lý | Rà soát tài khoản dịch vụ và diễn tập khóa tài khoản bị xâm phạm. |
| Rủi ro còn lại | Chỉ xác định sau khi hoàn tất và kiểm chứng các hành động. |

Hồ sơ phải nêu rõ ai đánh giá hiệu lực kiểm soát, ai sở hữu rủi ro và ai có thẩm quyền chấp nhận rủi ro còn lại. Bộ phận triển khai kiểm soát có thể cung cấp bằng chứng, nhưng quyết định chấp nhận rủi ro cần thuộc đúng cấp quản lý theo quy định của tổ chức.

## 11. Khi nào cần đánh giá lại tác động kiểm soát?

Control effect có thể thay đổi theo thời gian. Cần xem xét lại khi:

- Hệ thống, dữ liệu, quy trình hoặc nhà cung cấp thay đổi.
- Phạm vi kiểm soát thay đổi, có tài khoản hoặc thiết bị mới chưa được bao phủ.
- Xuất hiện ngoại lệ, lỗi cấu hình hoặc kiểm soát bị vô hiệu hóa.
- Kết quả kiểm thử, kiểm toán hoặc diễn tập cho thấy kiểm soát không đạt yêu cầu.
- Sự cố thực tế cho thấy kiểm soát bị vượt qua hoặc không phát hiện kịp thời.
- Nhân sự phụ trách thay đổi hoặc quy trình xử lý không còn được thực hiện.
- Có phương thức đe dọa mới làm giảm hiệu quả của kiểm soát hiện tại.
- Hợp đồng, quy định hoặc tiêu chí chấp nhận rủi ro thay đổi.

Tổ chức nên đặt chu kỳ kiểm tra định kỳ cho kiểm soát quan trọng và rà soát ngay khi có sự kiện làm thay đổi hiệu lực. Không nên tiếp tục sử dụng một mức giảm rủi ro cũ khi bằng chứng đã lỗi thời.

## 12. Bài tập áp dụng

Một công ty cung cấp dịch vụ lưu trữ hồ sơ khách hàng. Hệ thống có MFA cho người dùng nội bộ, phân quyền theo vai trò, giám sát nhật ký và sao lưu hằng ngày. Báo cáo rà soát cho thấy MFA chưa bao phủ một số tài khoản dịch vụ; cảnh báo truy cập bất thường được gửi qua email nhưng chưa có lịch trực xử lý ngoài giờ; bản sao lưu chưa được diễn tập khôi phục trong sáu tháng.

**Yêu cầu:**

1. Viết một kịch bản rủi ro có thể làm lộ hồ sơ khách hàng hoặc khiến dịch vụ không sẵn sàng.
2. Xác định rủi ro vốn có trước khi tính đến các kiểm soát.
3. Với từng kiểm soát, xác định nó tác động đến khả năng, tác động hay cả hai.
4. Đánh giá riêng thiết kế, triển khai và hiệu lực vận hành của MFA, giám sát nhật ký và sao lưu.
5. Liệt kê bằng chứng cần thu thập để xác minh tác động của từng kiểm soát.
6. Đề xuất mức rủi ro hiện tại và giải thích các ngoại lệ còn tồn tại.
7. Đề xuất hành động xử lý; mô tả điều kiện cần đạt trước khi xác định rủi ro còn lại.

**Gợi ý phân tích:**

- MFA có thể giảm khả năng chiếm tài khoản, nhưng tài khoản dịch vụ chưa được bao phủ vẫn tạo ra con đường rủi ro.
- Giám sát có thể phát hiện hành vi bất thường; nếu không có người xử lý ngoài giờ, hiệu quả giảm tác động bị hạn chế.
- Sao lưu hằng ngày chưa chứng minh khả năng khôi phục. Cần kiểm tra tính toàn vẹn, quyền truy cập, khả năng tách biệt và kết quả diễn tập.
- Không nên tính một biện pháp dự kiến như kiểm soát đang hoạt động hoặc trừ điểm cho cùng một tác dụng nhiều lần.
- Rủi ro còn lại chỉ được xác định sau khi hành động xử lý hoàn tất và hiệu lực được kiểm chứng.

## Ghi nhớ

- Control effect là tác động của kiểm soát đến khả năng xảy ra hoặc mức độ tác động của kịch bản rủi ro.
- Kiểm soát phòng ngừa thường làm giảm khả năng; kiểm soát phát hiện, ứng phó và phục hồi thường giới hạn phạm vi, thời gian hoặc hậu quả.
- Cần phân biệt hiệu quả thiết kế, mức độ triển khai và hiệu lực vận hành.
- Bằng chứng phải đúng phạm vi, đủ mới và thể hiện kiểm soát thực sự hoạt động.
- Rủi ro vốn có chưa tính kiểm soát; rủi ro hiện tại phản ánh kiểm soát đang vận hành; rủi ro còn lại được xác định sau xử lý và kiểm chứng.
- Không tính kiểm soát dự kiến, không cộng/trừ điểm máy móc và không ghi nhận cùng một tác dụng nhiều lần.
- Mức giảm rủi ro phải có căn cứ, giả định, chủ sở hữu và người có thẩm quyền xem xét.

Đánh giá đúng control effect giúp tổ chức hiểu phần rủi ro đã được kiểm soát và phần vẫn còn tồn tại. Kết quả này hỗ trợ quyết định đầu tư, ưu tiên xử lý, chấp nhận rủi ro còn lại và duy trì hoạt động kiểm soát phù hợp với mục tiêu quản trị rủi ro an toàn thông tin.
