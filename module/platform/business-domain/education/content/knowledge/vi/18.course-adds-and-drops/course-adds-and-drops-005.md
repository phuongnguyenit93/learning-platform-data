# Rút muộn theo trường hợp được xét riêng

> **Trọng tâm bài học:** Phân tích một hồ sơ rút muộn từ lúc tiếp nhận đến khi quyết định được thực thi và đối soát trên học vụ, thi, điểm và tài chính. **Nguyên tắc cốt lõi:** Chỉ thay đổi đúng lần đăng ký khi có quyết định đủ thẩm quyền và hiệu lực, theo chương trình của khóa, cơ sở và phiên bản chính sách áp dụng; không dùng việc rút để xóa lịch sử hoặc tự miễn các nghĩa vụ khác.

## Mục tiêu học tập

- Phân biệt học phần, lớp học phần, kỳ học, lần đăng ký, lần thi và hồ sơ xét riêng khi xác định phạm vi rút muộn.
- Xác định chính sách áp dụng và phân loại yêu cầu theo thời điểm tiếp nhận, thời điểm ký và ngày hiệu lực.
- Thiết kế kết luận có thể truy vết cho học vụ, điểm, phúc khảo và tài chính mà không gộp các thẩm quyền khác nhau.
- Tính nghĩa vụ học phí sau điều chỉnh và phân biệt số tiền giảm, số dư có thể hoàn và khoản đã chi hoàn.
- Kiểm chứng ảnh hưởng đến tiên quyết, công nhận tín chỉ, danh sách chờ và tranh suất cuối mà không tạo tác động lặp.
- Xây dựng tiêu chí nghiệm thu cho hồ sơ chờ xét, quyết định đến sau thi và thực thi một phần.

## 1. Phạm vi của nghiệp vụ

Rút muộn là đề nghị chấm dứt một lần đăng ký học phần sau hạn rút thông thường, được xem xét theo một cơ chế ngoại lệ có căn cứ. Đây không phải việc mở lại nút rút cho tất cả sinh viên, cũng không phải xóa đăng ký để làm như người học chưa từng tham gia lớp.

Trong quản lý đào tạo, một hồ sơ rút muộn có thể đồng thời ảnh hưởng đến kết quả học tập, điều kiện học tiếp, nghĩa vụ học phí, danh sách thi và tiến độ tốt nghiệp. Vì vậy, kết quả nghiệp vụ không chỉ là “được rút” hoặc “không được rút”. Nó phải trả lời rõ:

- Rút lần đăng ký nào, thuộc lớp học phần và kỳ học nào?
- Theo quy định của cơ sở đào tạo nào, phiên bản nào, áp dụng cho đối tượng nào?
- Người học có được ngừng học hoặc ngừng thi trong khi chờ xét không?
- Khi nào quyết định có hiệu lực? Dữ liệu điểm đã phát sinh được xử lý ra sao?
- Có miễn, giảm hoặc hoàn học phí không, và ai có quyền quyết định việc đó?
- Việc rút có làm thay đổi điều kiện tiên quyết, số tín chỉ đang học hoặc khả năng xét tốt nghiệp không?

Bài học tập trung vào phân tích những quyết định này trong miền giáo dục, không trình bày lại kỹ thuật BA cơ bản.

> Mọi mốc thời gian, mã kết quả và thẩm quyền cụ thể trong ví dụ dưới đây là dữ liệu học tập của cơ sở giả định EDU-A. Không áp dụng chúng như quy chế chung của các trường. Khi triển khai thật, phải thay bằng quy định có hiệu lực của đúng cơ sở và chương trình.

## 2. Phân biệt đúng đối tượng trước khi xét ngoại lệ

| Đối tượng | Ý nghĩa | Quan hệ với rút muộn |
|---|---|---|
| Học phần | Đơn vị kiến thức trong danh mục, ví dụ CS201 có 3 tín chỉ | Rút một lần đăng ký không xóa học phần khỏi danh mục hoặc chương trình |
| Lớp học phần | Lần tổ chức giảng dạy cụ thể của học phần trong kỳ, có lịch và sức chứa | Đề nghị phải chỉ đúng lớp; không hiểu “rút CS201” là rút mọi lớp CS201 |
| Kỳ học | Khoảng tổ chức đào tạo có lịch và các cửa sổ điều chỉnh | Xác định mốc rút, lịch thi và kỳ kế toán liên quan |
| Lần đăng ký | Quan hệ của một người học với một lớp học phần, có mã riêng và lịch sử trạng thái | Đây là đối tượng chính bị thay đổi bởi quyết định rút |
| Lần thi | Một lần dự thi hoặc được ghi nhận kết quả thi gắn với lần đăng ký, theo cấu trúc của cơ sở | Có thể phải chặn dự thi hoặc xử lý bản ghi đã tồn tại; không tự động xóa khi rút |
| Hồ sơ xét riêng | Yêu cầu xem xét một ngoại lệ, kèm lý do, bằng chứng và các kết luận | Là hồ sơ xử lý, không phải bản thân trạng thái học tập |
| Quyết định rút | Kết luận có thẩm quyền cho một phạm vi và ngày hiệu lực xác định | Là căn cứ cập nhật lần đăng ký cùng những tác động được phê duyệt |

Ví dụ, sinh viên đã trượt CS201 ở kỳ trước và đang học lại trong kỳ này. Nếu lần đăng ký hiện tại được rút muộn, lần đăng ký bị trượt trước đó vẫn tồn tại. Số lần học, cách chọn điểm để tính trung bình và điều kiện học lại đều phải xét theo chính sách riêng, không suy ra từ chữ “rút”.

Đổi lớp, hoãn thi, bảo lưu kết quả, tạm dừng học cả kỳ và công nhận tín chỉ là những nghiệp vụ khác. Một lý do sức khỏe có thể dẫn đến nhiều phương án, nhưng không được tự chuyển hồ sơ rút muộn thành một phương án khác mà không có căn cứ, thẩm quyền và sự xác nhận cần thiết của người học.

## 3. Xây dựng nền chính sách có phiên bản

### 3.1. Bộ quy tắc giả định để sử dụng trong bài

EDU-A ban hành chính sách học vụ `HV-RM/2026.1` cho kỳ `HK1-2026`. Sinh viên thuộc chương trình `CT-CNTT-K24/v2` được xác định là đối tượng áp dụng. Toàn bộ thời gian trong ví dụ dùng múi giờ `Asia/Ho_Chi_Minh`.

| Thành phần | Quy định giả định |
|---|---|
| Hạn điều chỉnh thông thường | Đến 17:00 ngày 13/09/2026 |
| Hạn rút thông thường | Đến 17:00 ngày 02/10/2026, tính cả đúng thời điểm này |
| Cửa sổ tiếp nhận rút muộn | Sau mốc trên và đến 17:00 ngày 13/11/2026, tính cả mốc kết thúc |
| Điều kiện hồ sơ | Sự kiện ngoài khả năng kiểm soát ảnh hưởng đáng kể đến việc tiếp tục học, có căn cứ phù hợp; không chỉ là dự đoán điểm thấp |
| Chờ xét | Sinh viên vẫn có trách nhiệm học và thi, trừ khi được cấp một chấp thuận tạm thời riêng |
| Thẩm quyền | Đơn vị học vụ thẩm định; hội đồng được phân quyền ra quyết định rút muộn |
| Ký hiệu kết quả khi chấp thuận | `RW`, được định nghĩa ở đây là rút theo quyết định ngoại lệ; không đưa điểm số của lần đăng ký này vào điểm trung bình |
| Dữ liệu đã có | Giữ lịch sử đăng ký, tham gia học và các điểm nguồn; không xóa bản ghi gốc |
| Tín chỉ | Không có tín chỉ tích lũy từ lần đăng ký đã rút |
| Học phí | Rút muộn không tự tạo quyền miễn, giảm hoặc hoàn; áp dụng chính sách tài chính riêng `TC-HP/2026.2` |
| Suất học được giải phóng | Không tự cấp lại cho danh sách chờ khi đã đóng cửa sổ tiếp nhận người học vào lớp |
| Yêu cầu xem xét lại | Có quy trình, thời hạn và người xử lý riêng; không tự đổi trạng thái quyết định cũ |

Ở bài này, dấu thời gian tiếp nhận yêu cầu quyết định hồ sơ có nằm trong cửa sổ rút muộn hay không. Thời điểm phê duyệt có thể muộn hơn ngày đóng cửa sổ. Việc yêu cầu bổ sung bằng chứng không tự đặt lại thời điểm tiếp nhận. Đó là lựa chọn của `HV-RM/2026.1`, không phải nguyên tắc bắt buộc cho mọi cơ sở.

### 3.2. Vì sao không chỉ lưu “quy chế hiện hành”?

Một chính sách mới có thể thay đổi điều kiện hoặc ký hiệu kết quả, nhưng không mặc nhiên áp dụng hồi tố cho hồ sơ cũ. Để giải thích một quyết định, cần lưu ít nhất:

- Mã cơ sở đào tạo, bậc/hình thức đào tạo và nhóm đối tượng áp dụng.
- Phiên bản chương trình của khóa sinh viên, không chỉ năm nhập học.
- Phiên bản quy định học vụ, tài chính và quy định xử lý ngoại lệ liên quan.
- Ngày bắt đầu, kết thúc hiệu lực và điều khoản chuyển tiếp nếu có.
- Quy tắc chọn chính sách: theo kỳ đăng ký, thời điểm nộp hồ sơ hay một căn cứ được quy định khác.
- Điều khoản và lý do cụ thể được dùng để chấp thuận hoặc từ chối.

Nếu chưa xác định được chính sách áp dụng, hồ sơ phải được chuyển làm rõ, không mặc định lấy bản mới nhất. Nếu người học chuyển chương trình, cần xác định phiên bản áp dụng cho lần đăng ký đang xin rút và phiên bản dùng để đánh giá tiến độ về sau. Hai việc này có thể không trùng nhau.

## 4. Lý do ngoại lệ và yêu cầu chứng minh

Phân tích nghiệp vụ phải tách **lý do được trình bày**, **mức độ đủ căn cứ** và **kết luận thuộc thẩm quyền**. Một giấy tờ có thật chưa tự chứng minh việc tiếp tục học là không thể; ngược lại, không phải hoàn cảnh nào cũng có một mẫu giấy tờ duy nhất.

| Nhóm tình huống | Điều cần làm rõ | Điều không được suy diễn tự động |
|---|---|---|
| Sức khỏe hoặc tai nạn | Khoảng thời gian ảnh hưởng, khả năng tham gia học/thi, căn cứ phù hợp với quy định | Có giấy khám là chắc chắn được rút hoặc được hoàn học phí |
| Biến cố gia đình nghiêm trọng | Mối liên hệ với người học, thời gian và mức độ ảnh hưởng đến học tập | Mọi khó khăn gia đình đều được xét theo cùng một mức |
| Sự kiện bất khả kháng hoặc nghĩa vụ đặc biệt | Sự kiện có thuộc nhóm được quy định không, có bao trùm các hoạt động học bắt buộc không | Lý do ngoài ý muốn luôn làm mất mọi nghĩa vụ học phí |
| Sai sót quản lý của cơ sở | Ai gây ra, bản ghi nào sai, người học đã được thông báo ra sao | Dùng “rút tự nguyện” để che một lỗi đăng ký do nhà trường |
| Điểm quá trình thấp hoặc khó theo kịp | Có sự kiện độc lập đủ điều kiện xét riêng không | Xóa ảnh hưởng điểm thấp chỉ vì người học muốn cải thiện bảng điểm |

Với lỗi do cơ sở, cần phân biệt rút muộn theo nguyện vọng và sửa sai hồ sơ đăng ký. Nếu lớp bị gán nhầm từ đầu, quy trình hiệu chỉnh có thể phù hợp hơn. Báo cáo phải thể hiện đúng nguyên nhân để không làm tăng giả số sinh viên tự rút và không áp học phí sai.

### Bảo vệ dữ liệu trong hồ sơ

Hồ sơ sức khỏe, gia đình và giấy tờ nhận dạng có thể nhạy cảm. Cần xác định ai được xem tài liệu nguồn, ai chỉ được xem kết luận “đủ căn cứ”, thời hạn giữ và cách ghi nhận việc truy cập. Giảng viên cần biết sinh viên có còn trong danh sách lớp hay được phép dự thi không; không mặc nhiên cần biết toàn bộ lý do cá nhân.

Màn hình lớp học, danh sách thi và thông báo cho người học khác không được lộ nội dung minh chứng. Dữ liệu giả trong bài tập không phải lý do để thiết kế hệ thống thật lưu các thông tin nhạy cảm quá mức cần thiết.

## 5. Luồng xử lý một hồ sơ rút muộn

### Bước 1: Tiếp nhận đúng đối tượng

Yêu cầu phải tham chiếu mã lần đăng ký. Hệ thống xác minh người nộp có quyền yêu cầu cho người học đó, lần đăng ký có tồn tại, còn ở trạng thái có thể xét và thuộc đúng kỳ học.

Nếu một người gửi lại vì không thấy phản hồi, không tạo hai quyết định rút cho cùng một lần đăng ký. Có thể liên kết lần gửi bổ sung vào hồ sơ đang xử lý, hoặc từ chối hồ sơ trùng bằng một quy tắc rõ ràng. Một hồ sơ có nhiều học phần cần kết luận riêng cho từng lần đăng ký, không mặc định một kết luận áp dụng đồng loạt.

### Bước 2: Phân loại theo thời hạn và chính sách

Tại đúng 17:00 ngày 02/10/2026, yêu cầu vẫn nằm trong cơ chế rút thông thường của ví dụ. Sau mốc đó mới chuyển cơ chế rút muộn. Sau 17:00 ngày 13/11/2026, không tự tiếp nhận như hồ sơ đúng hạn; nếu có cơ chế xét sau hạn cuối thì phải xác định điều khoản và thẩm quyền riêng.

Đồng hồ tại máy người học không quyết định thời điểm tiếp nhận. Trường hợp cổng gặp sự cố cần có quy định về kênh thay thế và bằng chứng sự cố, không để cán bộ tùy ý lùi thời gian trên hồ sơ.

### Bước 3: Xác định hồ sơ đủ để xét

Cán bộ ghi rõ tài liệu thiếu, thời hạn bổ sung và việc quá hạn bổ sung sẽ dẫn đến đóng hồ sơ hay tiếp tục bằng một cơ chế khác. “Chờ bổ sung” không đồng nghĩa với “được rút tạm thời”.

Khi tiếp nhận, thông báo phải nêu trạng thái học/thi trong lúc chờ. Nếu có yêu cầu tạm miễn tham gia vì hoàn cảnh đặc biệt, kết quả của yêu cầu đó cần được ghi riêng, gồm phạm vi và ngày hết hiệu lực.

### Bước 4: Đánh giá tác động trước quyết định

Đơn vị học vụ kiểm tra chương trình của khóa, điều kiện tiên quyết/song hành, số tín chỉ còn đang học, trạng thái học lại và các lần thi đã có. Đơn vị tài chính cung cấp nghĩa vụ học phí hoặc phương án điều chỉnh theo thẩm quyền. Đây là đầu vào của quyết định, không phải việc tự động từ chối mọi trường hợp có tác động bất lợi.

Ví dụ, rút CS201 có thể khiến sinh viên không còn đủ điều kiện học tiếp CS301. Người học phải được thông tin về hệ quả, nhưng việc có cho ngoại lệ với CS301 hay không là một quyết định khác. Không được để lần rút thứ nhất âm thầm tạo ra một lần rút thứ hai.

### Bước 5: Ra quyết định có phạm vi rõ ràng

Quyết định tối thiểu cần có:

1. Kết luận cho đúng lần đăng ký và lý do được viện dẫn.
2. Cơ sở, phiên bản chính sách và người có thẩm quyền.
3. Ngày ký, ngày hiệu lực và yêu cầu xử lý dữ liệu phát sinh trong khoảng chờ.
4. Ký hiệu kết quả, ảnh hưởng điểm trung bình và tín chỉ theo chính sách.
5. Kết luận tài chính hoặc trạng thái chờ một quyết định tài chính riêng.
6. Cách xử lý thi, điểm đã có và các yêu cầu phúc khảo đang mở.
7. Hướng dẫn yêu cầu xem xét lại cùng thời hạn áp dụng.

Nếu chỉ phê duyệt có điều kiện, phải nêu điều kiện hoàn tất và thời điểm nào trạng thái đăng ký thật sự thay đổi. Không hiển thị “đã rút” chỉ vì người có thẩm quyền đã đồng ý về nguyên tắc.

### Bước 6: Thực thi, đối soát và thông báo

Sau khi có quyết định đủ hiệu lực, hệ thống cập nhật lần đăng ký và gửi thay đổi đến danh sách lớp, quản lý thi, điểm, học phí và báo cáo tiến độ. Mỗi nơi phải biết quyết định nguồn và kết quả xử lý.

Không đánh dấu hồ sơ “hoàn tất thực thi” nếu bảng điểm đã cập nhật nhưng danh sách thi chưa xử lý. Phải cho phép nhận diện và xử lý phần đang lỗi mà không tạo thêm một quyết định hoặc lặp khoản hoàn. Người học cần nhận được kết luận chính thức, ảnh hưởng học tập, kết luận tài chính đã biết và phần nào còn đang chờ.

## 6. Tách trạng thái hồ sơ, đăng ký và thực thi

Một thiết kế chỉ có một cờ `withdrawn = true` không đủ diễn tả nghiệp vụ.

| Trục trạng thái | Ví dụ giá trị | Câu hỏi được trả lời |
|---|---|---|
| Hồ sơ xét riêng | Nháp, đã nộp, chờ bổ sung, đang thẩm định, đã chấp thuận, từ chối, người nộp rút yêu cầu | Việc xét ngoại lệ đang ở đâu? |
| Lần đăng ký | Đang học, đã rút theo quyết định, đã hoàn thành, đã hủy do hiệu chỉnh | Người học đang có quan hệ học tập nào với lớp? |
| Thực thi quyết định | Chưa đến ngày hiệu lực, đang cập nhật, cập nhật một phần, đã đối soát | Các hệ thống đã áp dụng đầy đủ quyết định chưa? |
| Tài chính | Không điều chỉnh, chờ xét, đã ghi giảm, chờ chi hoàn, đã chi hoàn | Khoản học phí đã được xử lý đến mức nào? |

Luồng hồ sơ có thể được mô tả như sau:

```mermaid
flowchart TD
    A["Đã nộp: lần đăng ký vẫn có hiệu lực"] --> B{"Hồ sơ đủ để xét?"}
    B -->|Chưa đủ| C["Chờ bổ sung theo hạn riêng"]
    C -->|Bổ sung hợp lệ| D["Thẩm định chính sách và tác động"]
    C -->|Hết hạn, đủ căn cứ đóng| E["Đóng hồ sơ, giữ lịch sử"]
    B -->|Đủ| D
    A -->|Rút yêu cầu đúng quy trình| F["Người nộp rút yêu cầu"]
    D --> G{"Kết luận có thẩm quyền"}
    G -->|Từ chối| H["Thông báo lý do và quyền xem xét lại"]
    G -->|Chấp thuận| I["Chờ đủ điều kiện và ngày hiệu lực"]
    I --> J["Áp dụng đúng lần đăng ký và các tác động được duyệt"]
    J --> K{"Các hệ thống đã đối soát?"}
    K -->|Chưa| L["Ghi phần lỗi, xử lý lại không lặp tác động"]
    L --> K
    K -->|Rồi| M["Hoàn tất thực thi và thông báo phần tài chính còn chờ"]
```

“Đóng hồ sơ do thiếu minh chứng”, “từ chối sau xét nội dung” và “người học rút yêu cầu” là ba kết quả khác nhau. Cần giữ đúng ý nghĩa để người học biết có thể bổ sung, nộp lại hoặc yêu cầu xem xét lại bằng đường nào.

Một hồ sơ đã chấp thuận không được đưa về nháp rồi sửa như chưa có quyết định. Nếu quyết định sai, phải có hành vi thu hồi, thay thế hoặc đính chính được phép, giữ liên kết đến bản trước và xử lý bù các tác động đã phát sinh.

## 7. Các tác động học vụ cần kiểm chứng

### 7.1. Điểm và lần thi

Với chính sách giả định, `RW` là ký hiệu kết quả của lần đăng ký, không phải điểm số 0. Dữ liệu điểm quá trình hoặc kết quả thi đã ghi nhận vẫn được giữ ở lịch sử nguồn, còn việc hiển thị trên bảng điểm và tính trung bình tuân theo quyết định có hiệu lực.

Nếu quyết định được ký sau khi sinh viên đã thi, cần đối chiếu thời điểm hiệu lực và quy định xử lý kết quả đã phát sinh. Không được xóa lần thi để “khớp” với ngày hiệu lực lùi về trước. Khi chính sách không cho phép hồi tố qua thời điểm đã hoàn tất học phần, hồ sơ phải đi theo cơ chế phù hợp hoặc bị từ chối có lý do.

Phúc khảo cũng là một quy trình khác. Hồ sơ phúc khảo đang mở không tự biến thành hồ sơ rút; việc rút không tự kết luận điểm gốc đúng hay sai. Quyết định cần xác định phúc khảo được tiếp tục, dừng hay chuyển xử lý theo điều khoản nào. Kết quả phúc khảo có thể vẫn cần được giữ dù không còn được dùng để tính trung bình của lần đăng ký đã rút.

### 7.2. Tiên quyết, song hành và chương trình của khóa

Giả sử `CT-CNTT-K24/v2` yêu cầu đạt CS201 trước khi đăng ký CS301. Sau khi rút CS201, lần đăng ký đó không tạo kết quả đạt và không đáp ứng tiên quyết. Nếu sinh viên đã có kết quả CS201 đạt từ trước hoặc tín chỉ tương đương đã được công nhận hợp lệ, phải dùng dữ liệu đó để đánh giá, không kết luận “rút CS201 nên chắc chắn thiếu tiên quyết”.

Nếu cùng khóa nhưng sinh viên được chuyển sang một phiên bản chương trình khác theo quyết định, phải đọc đúng quan hệ tiên quyết của phiên bản đang có hiệu lực với sinh viên. Không dùng danh mục học phần mới nhất làm thay cho chương trình áp dụng.

Khi CS201 là học phần song hành của CS202 và hai môn đang học cùng kỳ, việc rút CS201 tạo một tình huống cần xét theo quy tắc song hành. Hệ thống có thể cảnh báo, yêu cầu duyệt riêng hoặc điều chỉnh đăng ký liên quan nếu được quy định. Không âm thầm rút CS202 chỉ vì có cạnh quan hệ trong chương trình.

### 7.3. Học lại, học cải thiện và công nhận tín chỉ

Rút muộn không đồng nghĩa với “được học lại miễn phí” hoặc “lần học này không tính là một lần đăng ký”. Các cơ sở có thể định nghĩa giới hạn số lần học và cách thay thế điểm khác nhau. Cần tách:

- Số lần đăng ký đã phát sinh trong lịch sử.
- Số lần học được tính vào giới hạn học lại theo quy định.
- Kết quả nào được chọn tính điểm trung bình.
- Tín chỉ nào được tính vào chương trình và có bị trùng với tín chỉ đã công nhận không.

Một đề nghị công nhận tín chỉ đang chờ xét chưa đủ để thay cho CS201. Chỉ quyết định công nhận có hiệu lực, đúng học phần hoặc nhóm tương đương và đúng chương trình mới được dùng để kiểm tra điều kiện. Nếu sau đó người học xin rút CS201 vì đã được công nhận tín chỉ, vẫn phải xác định đúng quy trình và học phí; không xóa lần đăng ký theo suy luận tự động.

### 7.4. Tiến độ và xét tốt nghiệp

Sau quyết định, cần tính lại tín chỉ đang học, tín chỉ tích lũy và các nhóm yêu cầu chương trình bị ảnh hưởng. Rút một học phần tự chọn không nhất thiết làm thiếu điều kiện tốt nghiệp nếu người học đã đủ nhóm tự chọn bằng học phần khác; ngược lại, còn đủ tổng tín chỉ chưa chắc đã đủ một học phần bắt buộc.

Nếu hồ sơ xét tốt nghiệp đang chạy, cần nêu rõ nó dùng ảnh chụp dữ liệu tại thời điểm nào, quyết định rút có ảnh hưởng đến kết quả xét đó không và đơn vị nào xử lý. Không để hệ thống trả hai kết luận chính thức mâu thuẫn mà không có quy trình hiệu chỉnh.

## 8. Học phí: chấp thuận rút không phải chấp thuận hoàn tiền

Giả sử CS201 có 3 tín chỉ, đơn giá trong ví dụ là 650.000 đồng/tín chỉ. Học phí ban đầu là:

```text
3 × 650.000 = 1.950.000 đồng
```

`TC-HP/2026.2` quy định mặc định rút muộn không giảm học phí. Một quyết định tài chính ngoại lệ riêng, nếu được cấp đúng thẩm quyền, có thể cho giảm 50% học phí học phần này. Mức giảm khi được duyệt là 975.000 đồng. Không có phí khác, học bổng hoặc khoản đối trừ trong các dòng tính dưới đây.

| Tình huống độc lập | Nghĩa vụ sau quyết định | Đã nộp | Kết quả đối soát |
|---|---:|---:|---|
| Chỉ chấp thuận rút, không giảm | 1.950.000 | 1.950.000 | Không phát sinh tiền hoàn |
| Chấp thuận rút và giảm 50% | 975.000 | 1.950.000 | Dư 975.000, xử lý chuyển kỳ hoặc chi hoàn theo quy định |
| Chấp thuận rút và giảm 50% | 975.000 | 800.000 | Còn phải nộp 175.000, không có tiền hoàn |

Các dòng là các ca độc lập, không cộng dồn. Số dư chưa đồng nghĩa với đã chi hoàn. Nếu có khoản phải thu khác, việc được phép đối trừ phải được xác định trước khi kết luận số tiền thực nhận.

Điều chỉnh cần tạo chứng từ hoặc bút toán có tham chiếu quyết định. Không sửa số tiền ban đầu khiến mất dấu khoản đã thu. Nếu quyết định tài chính đến sau quyết định học vụ, lần đăng ký vẫn có thể đã rút trong khi tài chính còn chờ xét; thông báo phải thể hiện đúng hai trạng thái này.

## 9. Lịch học, sức chứa và danh sách chờ

Một sinh viên đã rút không còn nằm trong số người học đang hoạt động của lớp, nhưng “giảm số người đang học” và “mở một suất có thể đăng ký” không phải lúc nào cũng là cùng một sự kiện.

Tại EDU-A, cửa sổ nhận thêm người vào lớp đã đóng trước thời gian xét rút muộn. Do đó, một suất được giải phóng vào tháng 10 không tự gọi sinh viên ở danh sách chờ vào lớp. Việc còn chỗ vật lý không khắc phục được việc người mới đã bỏ lỡ nhiều tuần học bắt buộc.

Nếu một cơ sở cho phép nhận bù trong một trường hợp riêng, hệ thống phải kiểm tra lại điều kiện tiên quyết theo chương trình của người nhận, hạn tiếp nhận, trùng lịch học/thi và nghĩa vụ học phí. Danh sách chờ chỉ là thứ tự ưu tiên theo chính sách, không bảo đảm người đứng đầu luôn còn đủ điều kiện.

Nếu hai người cùng được xét cho suất cuối, chỉ một lần đăng ký được xác nhận khi sức chứa chỉ còn một. Hồ sơ “được đề nghị nhận suất” chưa phải đăng ký đã xác nhận. Nếu một quyết định rút được gửi xử lý lại do lỗi, không được giải phóng thêm một suất lần thứ hai.

Trong lúc đang chờ xét rút lớp cũ, sinh viên xin vào một lớp khác trùng lịch vẫn đang có đăng ký cũ có hiệu lực. Không bỏ qua kiểm tra trùng lịch chỉ vì tồn tại hồ sơ rút. Nếu có quyền giữ chỗ chờ kết quả rút, phải nêu rõ thời hạn giữ và điều kiện xác nhận, tránh biến giữ chỗ thành đăng ký thật ngoài sức chứa.

Tương tự, nếu người học yêu cầu hủy việc rút sau khi quyết định đã có hiệu lực, không tự phục hồi suất cũ. Cần quy trình được phép, kiểm tra sức chứa, lịch và điều kiện hiện tại; lịch sử rút vẫn phải được giữ.

## 10. Dữ liệu tối thiểu và các điều kiện luôn phải đúng

### 10.1. Dữ liệu cần truy vết

| Nhóm dữ liệu | Ví dụ nội dung cần giữ |
|---|---|
| Định danh học tập | Cơ sở, sinh viên, kỳ, học phần, lớp học phần, mã lần đăng ký |
| Ngữ cảnh chương trình | Khóa, mã và phiên bản chương trình áp dụng, các quyết định chuyển đổi liên quan |
| Hồ sơ yêu cầu | Mã hồ sơ, thời điểm tiếp nhận, nhóm lý do, nội dung đề nghị, tài liệu tham chiếu, lần bổ sung |
| Căn cứ xét | Các phiên bản chính sách và điều khoản; dữ liệu học vụ được dùng để ra quyết định |
| Quyết định | Kết luận, thẩm quyền, người ký, thời điểm ký/hiệu lực, phạm vi, quyết định trước nếu thay thế |
| Thực thi | Mã thay đổi, hệ thống nhận, thời điểm xử lý, kết quả, lỗi cần đối soát |
| Tài chính | Quyết định giảm/hoàn nếu có, nghĩa vụ trước/sau, chứng từ điều chỉnh, tình trạng chi hoàn |
| Thông tin đến người học | Nội dung chính đã thông báo, thời điểm, kênh và kết quả giao nhận |

Không cần sao chép toàn bộ tài liệu nhạy cảm sang mọi hệ thống. Thường chỉ cần một tham chiếu có kiểm soát quyền truy cập cùng kết luận đủ dùng cho từng nghiệp vụ.

### 10.2. Những điều kiện luôn phải đúng

1. Hồ sơ trỏ tới đúng lần đăng ký; không cập nhật bằng mỗi mã học phần.
2. Nộp hồ sơ hoặc bổ sung minh chứng không tự làm thay đổi trạng thái đang học.
3. Không áp dụng quyết định rút nếu thiếu thẩm quyền, thiếu điều kiện bắt buộc hoặc chưa đến ngày hiệu lực.
4. Mỗi kết quả rút phải giải thích được bằng phiên bản chính sách và quyết định nguồn.
5. `RW` trong ví dụ không sinh tín chỉ tích lũy và không được đổi thành điểm 0 để tính trung bình.
6. Các lần đăng ký và lần thi trước đó không bị xóa theo lần đăng ký đang xét.
7. Thực thi lại cùng một quyết định không tạo thêm lần rút, suất trống hay khoản ghi giảm.
8. Chỉ quyết định tài chính hợp lệ mới làm thay đổi nghĩa vụ; số dư không được đánh dấu đã chi hoàn trước khi có giao dịch thực tế.
9. Được rút một học phần không tự phê duyệt ngoại lệ cho học phần tiên quyết/song hành liên quan.
10. Việc thu hồi hoặc sửa quyết định có lịch sử và đối soát hậu quả, không ghi đè quá khứ.

## 11. Sản phẩm mẫu: hồ sơ nộp trước thi, quyết định đến sau

### Dữ kiện

- Sinh viên `SV-A` thuộc `CT-CNTT-K24/v2`, đang học kỳ `HK1-2026` tại EDU-A.
- Lần đăng ký `REG-17` học CS201, lớp `LHP-CS201-01`, có 3 tín chỉ; đây là lần học lại sau một lần trượt ở kỳ trước.
- `HV-RM/2026.1` và `TC-HP/2026.2` là các chính sách đã xác định đúng đối tượng áp dụng.
- Người học gửi hồ sơ `RM-41` lúc 09:00 ngày 06/11/2026, có minh chứng cho một sự kiện đủ điều kiện xét riêng.
- Kỳ thi của lần đăng ký có bản ghi `EXAM-17-1`, dự kiến ngày 16/11/2026.
- Không có chấp thuận tạm thời cho ngừng học hoặc ngừng thi. Sinh viên dự thi ngày 16/11 trong khi chờ kết quả xét.
- Hội đồng ký quyết định rút ngày 18/11/2026, hiệu lực từ cùng ngày. Chính sách của ví dụ cho phép giải quyết hồ sơ nộp trong hạn sau thời điểm thi, với kết quả lần đăng ký đổi thành `RW` và giữ dữ liệu thi nguồn.
- Quyết định tài chính riêng chấp thuận giảm 50%; sinh viên đã nộp đủ 1.950.000 đồng, không có khoản phải thu khác trong ca này.
- CS301 của kỳ tiếp theo yêu cầu đã đạt CS201; sinh viên chưa có kết quả đạt hoặc tín chỉ tương đương được công nhận.

### Diễn giải đúng

Hồ sơ nộp ngày 06/11 nằm trong cửa sổ tiếp nhận rút muộn. Việc hội đồng ký ngày 18/11 không làm hồ sơ thành nộp trễ, vì chính sách dùng thời điểm tiếp nhận để xét hạn. Trước ngày hiệu lực, `REG-17` vẫn đang học, nên việc dự thi khi chờ xét không tự là hành vi sai.

Từ ngày 18/11, kết quả chính thức của `REG-17` là `RW`. `EXAM-17-1` và điểm nguồn nếu đã phát sinh vẫn được giữ, nhưng không đưa điểm đó vào điểm trung bình của lần đăng ký đã rút. Lần trượt CS201 ở kỳ trước cũng vẫn còn. Muốn biết điểm trung bình chung cuối cùng hoặc số lần được phép học tiếp phải áp dụng thêm đúng quy định chọn điểm và giới hạn học lại; không suy ra rằng mọi ảnh hưởng cũ đều biến mất.

CS301 chưa đủ tiên quyết theo dữ kiện đã cho. Phải thông báo và xử lý yêu cầu học CS301 theo cơ chế tương ứng; quyết định rút CS201 không cấp quyền bỏ qua điều kiện này.

Nghĩa vụ học phí còn 975.000 đồng, tạo số dư 975.000 đồng. Chỉ khi giao dịch chi hoàn thành công mới có thể báo “đã hoàn tiền”. Lớp CS201 giảm số người đang học nhưng không mở lại danh sách chờ do cửa sổ tiếp nhận vào lớp đã đóng.

### Đầu ra hoàn chỉnh để bàn giao thực thi

Bảng sau là phiếu kết luận mẫu của ca `RM-41`, dùng tên quyết định minh họa `QD-RM-41` và `QD-TC-41`. Đây là sản phẩm nghiệp vụ để các bên đối soát, không phải mẫu quyết định pháp lý dùng chung cho mọi cơ sở.

| Trường kết luận | Giá trị của ca mẫu |
|---|---|
| Đối tượng | EDU-A; `SV-A`; `HK1-2026`; CS201; `LHP-CS201-01`; chỉ lần đăng ký `REG-17` |
| Chương trình và căn cứ | `CT-CNTT-K24/v2`; `HV-RM/2026.1`; tài chính dùng `TC-HP/2026.2` |
| Hồ sơ và hạn | `RM-41`, nhận 09:00 ngày 06/11/2026, trong hạn; giữ nguyên dấu thời gian tiếp nhận |
| Kết luận học vụ | Hội đồng được phân quyền chấp thuận bằng `QD-RM-41`, ký và có hiệu lực ngày 18/11/2026 |
| Trước hiệu lực | `REG-17` vẫn đang học; không có miễn học/thi tạm thời; ghi nhận việc dự thi ngày 16/11 |
| Sau hiệu lực | `REG-17` đã rút; kết quả `RW`; không tạo tín chỉ tích lũy, không dùng điểm số của lần này để tính trung bình |
| Lịch sử thi và học lại | Giữ `EXAM-17-1`, điểm nguồn nếu đã có và lần trượt kỳ trước; không tự thay chính sách chọn điểm hoặc giới hạn học lại |
| Điều kiện học tiếp | Chưa đáp ứng tiên quyết CS301 từ dữ kiện hiện tại; chuyển kiểm tra/giải quyết yêu cầu học tiếp, không cấp ngoại lệ tự động |
| Kết luận tài chính | `QD-TC-41` do cấp có thẩm quyền tài chính duyệt giảm 50%; nghĩa vụ 1.950.000 → 975.000 đồng, đã nộp 1.950.000 đồng, số dư 975.000 đồng |
| Việc hoàn tiền | Lập chứng từ điều chỉnh tham chiếu `QD-TC-41`; chuyển số dư sang quy trình chi hoàn hoặc chuyển kỳ, chưa ghi “đã chi hoàn” |
| Sĩ số và danh sách chờ | Giảm một người học đang hoạt động, không mở quyền nhận bù sau cửa sổ tiếp nhận |
| Bằng chứng hoàn tất | Ghi kết quả đối soát danh sách lớp, thi, bảng điểm, học phí và tiến độ; chỉ hoàn tất thực thi học vụ khi các đầu mối liên quan xác nhận |

Thông báo mẫu cho người học: “Lần đăng ký REG-17 đã được rút từ ngày 18/11/2026 với kết quả RW. Điểm thi nguồn và lịch sử học lại được giữ; lần đăng ký này không tạo tín chỉ tích lũy. Bạn chưa đủ tiên quyết CS301 theo dữ kiện hiện có. Học phí còn 975.000 đồng sau quyết định giảm riêng; số dư 975.000 đồng đang chờ xử lý, chưa phải tiền đã hoàn. Vui lòng theo hướng dẫn xem xét lại kèm quyết định nếu cần.”

Ba tiêu chí nghiệm thu đầu-cuối của phiếu này:

1. **Given** hồ sơ đã nhận nhưng chưa đến ngày hiệu lực, **When** lập danh sách thi ngày 16/11, **Then** không loại `SV-A` chỉ vì có `RM-41`; phải xét đăng ký còn hiệu lực và việc không có chấp thuận tạm thời.
2. **Given** `QD-RM-41` đã có hiệu lực, **When** cập nhật kết quả hoặc nhận lại cùng quyết định, **Then** chỉ `REG-17` nhận `RW`, giữ điểm nguồn và lần học trước, không giải phóng suất hoặc ghi giảm thêm lần nữa.
3. **Given** học vụ đã áp dụng nhưng giao dịch chi hoàn chưa thành công, **When** người học xem kết quả, **Then** tách “đã rút” khỏi “còn chờ xử lý số dư”; không báo toàn bộ hồ sơ đã hoàn tiền.

### Vì sao chọn cách thiết kế này?

- **Một lần đăng ký làm đơn vị quyết định:** `REG-17` tách khỏi mã học phần CS201 nên lần trượt kỳ trước và những lần học sau không bị cập nhật nhầm.
- **Ba mốc thời gian giải quyết ba câu hỏi:** ngày nhận xác định đúng hạn, ngày ký chứng minh quyết định, ngày hiệu lực chi phối thay đổi học tập. Việc thi trong lúc chờ không bị diễn giải lại thành vi phạm tự động.
- **Học vụ và tài chính có căn cứ riêng:** hai quyết định liên kết cho phép công bố rút đúng lúc, đồng thời truy vết khoản giảm và khoản chi thực tế mà không gộp quyền duyệt.
- **Hoàn tất dựa trên đối soát:** một màn hình đã hiển thị `RW` chưa bảo đảm danh sách thi hoặc sổ học phí nhất quán. Trạng thái thực thi một phần giúp xử lý lỗi mà không phát sinh tác động trùng.

### Nhánh ngoại lệ khi điều kiện thay đổi

Nếu quy định thật không cho rút khi đã dự thi, kết luận của ca trên phải thay đổi. Nếu chỉ cho hồ sơ chưa hoàn tất đánh giá, cần xác định thời điểm nào được coi là hoàn tất. Không lấy kết quả của ca giả định để áp cho mọi cơ sở chỉ vì cùng có từ “rút muộn”.

Chẳng hạn, nếu đổi riêng điều khoản thành “đã dự thi thì không đủ điều kiện rút”, hồ sơ vẫn có thể được ghi nhận là nộp trong hạn nhưng phải nhận kết luận từ chối rút có căn cứ. Khi đó không áp dụng `RW`, không giải phóng suất và không suy ra quyền giảm học phí; một yêu cầu hỗ trợ khác phải đi bằng đúng quy trình riêng. Nếu danh sách thi cập nhật lỗi sau một quyết định hợp lệ, giữ trạng thái thực thi một phần, chặn kết luận hoàn tất và đối soát lỗi đó, không hủy dữ liệu thi nguồn để che lỗi.

## 12. Ma trận tình huống cần kiểm chứng

| Tình huống | Kết quả hoặc điều cần xác minh |
|---|---|
| Nộp đúng 17:00 ngày 02/10/2026 | Thuộc rút thông thường trong chính sách ví dụ, không bị đẩy sang xét riêng |
| Nộp ngay sau hạn rút thông thường | Phải vào đúng cơ chế rút muộn, không kế thừa quyền rút tự động |
| Nộp đúng 17:00 ngày 13/11/2026 | Vẫn trong cửa sổ rút muộn; còn phải xét nội dung |
| Nộp sau hạn cuối, viện dẫn sự cố cổng | Kiểm tra quy định kênh dự phòng và bằng chứng; không tự sửa thời gian nhận |
| Hồ sơ chờ bổ sung khi đến ngày thi | Trạng thái dự thi phụ thuộc đăng ký và chấp thuận tạm thời, không phụ thuộc nhãn “chờ bổ sung” |
| Một sinh viên có hai lần đăng ký CS201 ở hai kỳ | Chỉ thay đổi lần đăng ký được nêu trong quyết định |
| Gửi lặp cùng hồ sơ hoặc nhận lặp quyết định | Không tạo thêm hồ sơ độc lập hoặc tác động trùng trái quy tắc |
| Lớp đã ghi điểm, có phúc khảo chưa xử lý | Giữ dữ liệu nguồn; xác định riêng số phận phúc khảo và hiệu lực kết quả |
| Rút học phần song hành của một môn đang học | Đánh giá lại theo chương trình của khóa; không tự rút dây chuyền |
| Tín chỉ tương đương đã được công nhận có hiệu lực | Kiểm tra đúng ánh xạ và chương trình trước khi kết luận thiếu tiên quyết |
| Chấp thuận rút, tài chính từ chối giảm | Học vụ có thể đã rút trong khi nghĩa vụ học phí không đổi |
| Đã ghi giảm nhưng chưa chi hoàn | Thông báo số dư hoặc trạng thái chờ hoàn, không báo hoàn thành tiền |
| Còn một suất được phép nhận bù, hai người cùng xác nhận | Chỉ một đăng ký được xác nhận; người còn lại giữ trạng thái phù hợp |
| Quyết định bị thu hồi sau khi đã cập nhật các nơi | Có quyết định liên kết, kiểm tra sức chứa và thực hiện xử lý bù có đối soát |

Các kiểm chứng cần đối chiếu cả màn hình người học, danh sách giảng viên, hệ thống thi, bảng điểm, sổ học phí và báo cáo. Kiểm tra duy nhất thông báo “rút thành công” chưa chứng minh nghiệp vụ đã nhất quán.

## Bài thực hành

### Đề bài độc lập, từ phân loại đến xử lý biên

Sử dụng chính sách và đơn giá giả định đã nêu trong bài, trừ điều khoản nhận bù bổ sung riêng trong Bài 4. Bốn ca độc lập, không cộng số tiền, suất học hoặc kết quả giữa các ca.

**Bài 1 – Ca A, phân loại hồ sơ:** `SV-B` nộp hồ sơ lúc 16:59 ngày 13/11/2026. Đến ngày 14/11 hồ sơ còn thiếu tài liệu, được yêu cầu bổ sung đúng quy trình. Chưa có quyết định tạm ngừng học/thi. Sinh viên cho rằng “đã nộp trước hạn nên không cần thi ngày 16/11”.

**Bài 2 – Ca B, đối soát tài chính:** `SV-C` được chấp thuận rút một lần đăng ký 3 tín chỉ, quyết định rút đã có hiệu lực và có quyết định giảm 50% học phí học phần. Người học mới nộp 800.000 đồng. Hệ thống đề xuất chi hoàn 975.000 đồng vì đó là mức giảm đã duyệt.

**Bài 3 – Ca C, kiểm chứng điều kiện học tiếp:** `SV-D` rút CS201 đã có hiệu lực. Người học xin đăng ký CS301 kỳ sau. Chương trình áp dụng yêu cầu đạt CS201 trước CS301. Hồ sơ có quyết định công nhận một học phần ngoài trường tương đương CS201, đã có hiệu lực và được phép dùng đáp ứng tiên quyết trong chính chương trình đó. Một cán bộ muốn từ chối vì thấy lần đăng ký CS201 vừa mang ký hiệu `RW`.

Với mỗi Bài 1–3, lập bốn dòng đầu ra:

1. Đâu là trạng thái hồ sơ, đâu là trạng thái lần đăng ký?
2. Kết luận nào có thể đưa ra ngay từ dữ kiện và kết luận nào phải chờ quyết định khác?
3. Dữ liệu hoặc chứng từ nào phải được giữ để giải thích kết quả?
4. Thông báo ngắn nào giúp người học hiểu đúng nghĩa vụ tiếp theo?

**Bài 4 – Ca D, tranh suất cuối và quyết định gửi lại:** Trong một nhánh độc lập của EDU-A, văn bản có thẩm quyền `NB-01` cho phép nhận bù đến 17:00 ngày 20/11/2026, ngoại lệ với cửa sổ thông thường. Trước khi rút `REG-D`, lớp có 30/30 người đang học. Quyết định rút `QD-D` có hiệu lực ngày 18/11; cùng quyết định được chuyển đến bộ phận cập nhật hai lần. Không có rút hay thêm người nào khác. Danh sách chờ có `WL-1` ưu tiên trước `WL-2`; cả hai đã vượt kiểm tra tiên quyết theo chương trình, lịch học/thi và điều kiện tài chính hiện tại. `NB-01` chỉ cho một lời mời còn hiệu lực tại một thời điểm: mời người đủ điều kiện ưu tiên cao nhất, hết hạn mới mời người sau. Lời mời cho `WL-1` còn hiệu lực đến 12:00 ngày 19/11. Lúc 11:00 ngày 19/11, cả hai đều gửi yêu cầu xác nhận; sức chứa chưa bị giữ bởi yêu cầu khác và `WL-1` vẫn đủ điều kiện.

Đầu ra cần có: (a) sĩ số và suất có thể nhận ngay sau rút, trước xác nhận; (b) kết quả của từng người lúc 11:00 và sĩ số sau đó; (c) quy tắc ngăn lặp khi nhận lại `QD-D`; (d) những bằng chứng tối thiểu cần giữ để giải quyết khiếu nại tranh suất, không sao chép lý do sức khỏe của người rút sang danh sách chờ.

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

**Bài 1 – Ca A:** Hồ sơ nhận trong hạn và đang chờ bổ sung, chưa được chấp thuận rút; lần đăng ký vẫn đang học. Việc thiếu tài liệu được xử lý theo thời hạn bổ sung, không làm tự động mất ngày tiếp nhận ban đầu. Người học vẫn phải thực hiện nghĩa vụ thi khi chưa có chấp thuận tạm thời vì nộp hồ sơ không thay thế một quyết định. Giữ dấu thời gian tiếp nhận, yêu cầu và hạn bổ sung, lịch sử trạng thái cùng kết quả tra cứu chấp thuận tạm thời. Thông báo: “Hồ sơ đã nhận đúng hạn, đang chờ bổ sung; bạn chưa được phép ngừng học/thi, cần thực hiện lịch thi hiện tại trừ khi có quyết định khác.” Chưa thể khẳng định hồ sơ sẽ được duyệt.

**Bài 2 – Ca B:** Hồ sơ đã chấp thuận, lần đăng ký đã rút theo quyết định có hiệu lực; việc chi hoàn là trạng thái riêng. Nghĩa vụ gốc là 1.950.000 đồng, giảm 975.000 đồng, nghĩa vụ còn 975.000 đồng. Đã nộp 800.000 đồng nên còn phải nộp 175.000 đồng. Không có tiền dư để hoàn vì mức giảm làm giảm nghĩa vụ chứ không phải tiền đã thu. Giữ khoản thu, quyết định rút, quyết định giảm và chứng từ điều chỉnh; không thực hiện đề xuất chi hoàn sai. Thông báo: “Bạn đã được rút; học phí sau giảm còn 975.000 đồng, đã nộp 800.000 đồng nên còn phải nộp 175.000 đồng, không phát sinh tiền hoàn trong ca này.”

**Bài 3 – Ca C:** Hồ sơ rút đã được chấp thuận và có hiệu lực, lần đăng ký CS201 mang `RW`. `RW` không tạo kết quả đạt CS201 nhưng không xóa quyết định công nhận tín chỉ độc lập. Theo dữ kiện, tiên quyết CS201 được đáp ứng bằng kết quả tương đương đã công nhận. Vẫn phải kiểm tra lịch, hạn đăng ký, sức chứa và nghĩa vụ liên quan trước khi xác nhận CS301. Giữ quyết định rút, quyết định công nhận có hiệu lực, ánh xạ tương đương và phiên bản chương trình để giải thích hai kết quả không mâu thuẫn. Thông báo: “Điều kiện tiên quyết CS201 đã được đáp ứng bằng tín chỉ được công nhận; yêu cầu CS301 còn chờ kiểm tra các điều kiện đăng ký khác.” Không được từ chối chỉ vì có `RW` hoặc xác nhận chỉ vì đã vượt tiên quyết.

**Bài 4 – Ca D:** Sau rút, sĩ số hoạt động là 29/30, có một suất được phép nhận bù nhờ `NB-01`. Hai lần nhận `QD-D` chỉ phản ánh một quyết định, không tạo sĩ số 28/30 hay hai suất. Lúc 11:00, xác nhận `WL-1` trong lời mời còn hiệu lực và giữ điều kiện sức chứa khi ghi nhận; sĩ số trở lại 30/30. `WL-2` không được xác nhận, vẫn ở danh sách chờ vì chưa có lời mời hợp lệ cho người này và suất cuối đã được cấp. Quy tắc thực thi nhận diện cùng mã quyết định và cùng lần đăng ký, ghi nhận tác động đã áp dụng để không giảm sĩ số lần nữa, kể cả lần gửi lại đến sau lúc `WL-1` đã vào lớp. Giữ `NB-01`, quyết định và phạm vi `QD-D`, trạng thái xử lý, số chỗ trước/sau, thứ tự chờ, hiệu lực lời mời, kết quả kiểm tra điều kiện và thời điểm xác nhận. Danh sách chờ chỉ cần căn cứ phân suất, không cần minh chứng cá nhân của người rút.

</details>

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Dùng một phê duyệt rút để miễn học phí, hủy lần thi và bỏ qua tiên quyết | Gộp những quyết định khác thẩm quyền; tạo quyền lợi không được cấp | Sai: “rút là xóa tất cả”. Đúng: giữ quyết định rút, quyết định tài chính và ngoại lệ học tiếp riêng, liên kết từng phạm vi |
| Lấy ngày ký làm ngày nộp hoặc tự lùi hiệu lực về trước khi thi | Nhầm ba mốc thời gian; loại hồ sơ đúng hạn hoặc áp dụng hồi tố trái điều khoản | Giữ riêng ngày tiếp nhận, ký và hiệu lực; kiểm tra điều khoản hồi tố trước khi thay cách dùng điểm đã phát sinh |
| Xóa lần đăng ký, điểm nguồn hoặc lần thi để bảng điểm không còn điểm | Nhầm không dùng tính trung bình với không tồn tại; mất dấu học lại, phúc khảo và khiếu nại | Gắn `RW` đúng lần đăng ký, giữ nguồn và kết luận riêng về phúc khảo; không đổi `RW` thành điểm 0 |
| Cán bộ duyệt tùy ý vì lý do “đáng thông cảm” | Không kiểm tra phạm vi phân quyền; quyết định không có căn cứ và khó giải trình | Ghi điều khoản, thẩm quyền, người ký và minh chứng đủ dùng; chuyển đúng cấp khi vượt quyền, giới hạn người xem tài liệu nhạy cảm |
| Dùng bản chương trình mới nhất cho mọi khóa | Cùng mã học phần nhưng quan hệ tiên quyết/tốt nghiệp có thể khác; từ chối hoặc cấp quyền sai | Đối chiếu cơ sở, khóa, phiên bản chương trình và quyết định chuyển đổi trước khi kiểm tra; dùng tín chỉ công nhận hợp lệ nếu có |
| Hiển thị “đã rút, đã hoàn tiền” ngay khi hội đồng chấp thuận | Gộp hồ sơ, hiệu lực, thực thi và tài chính; người học ngừng thi sai hoặc chờ khoản tiền chưa được chi | Tách bốn trục trạng thái; chỉ báo đã rút từ hiệu lực, đã chi hoàn từ giao dịch thành công và còn lỗi đối soát ở đâu |
| Giảm sĩ số rồi tự mời danh sách chờ sau hạn | Nhầm chỗ trống với quyền được nhận; người mới không đáp ứng thời lượng học hoặc trùng lịch | Kiểm tra cửa sổ/ngoại lệ nhận bù, tiên quyết, lịch học/thi và lời mời trước xác nhận; bảo đảm chỉ một người nhận suất cuối |
| Nhận lại quyết định rồi ghi giảm tiền hoặc giải phóng suất lần nữa | Không nhận diện tác động đã thực hiện; sai số dư và vượt sức chứa khi nhận bù | Tra mã quyết định, lần đăng ký và tác động đã ghi nhận; chỉ xử lý phần còn lỗi, lưu lần gửi lại nhưng không tạo tác động mới |

## Câu hỏi tự kiểm tra

1. Vì sao một quyết định chỉ ghi “rút CS201” mà không có mã lần đăng ký là chưa đủ rõ?
2. Hồ sơ đã chấp thuận nhưng ngày hiệu lực ở tuần sau có làm lần đăng ký thành đã rút ngay không? Vì sao?
3. Vì sao `RW` không được quy đổi thành điểm 0, và dữ liệu thi nguồn cần được giữ để làm gì?
4. Nếu có yêu cầu phúc khảo đang mở khi rút có hiệu lực, điều gì phải được xác định thay vì tự xóa yêu cầu đó?
5. Một suất trống sau rút có khác quyền đăng ký của người đứng đầu danh sách chờ như thế nào?
6. Khi quy chế mới được ban hành giữa quá trình xét hồ sơ, cần tra những căn cứ nào trước khi đổi chính sách áp dụng?

<details>
<summary>Đáp án gợi ý cho câu hỏi 1–6</summary>

1. **Chưa xác định quan hệ học tập bị thay đổi:** CS201 là học phần, có thể có nhiều lớp, kỳ và lần học lại. Cần mã lần đăng ký cùng sinh viên, lớp, kỳ và cơ sở để không rút nhầm những lần khác.
2. **Không tự thay đổi ngay:** chấp thuận là kết quả xét hồ sơ, còn hiệu lực quyết định khi nào đăng ký đổi trạng thái. Trong khoảng chờ, nghĩa vụ học/thi vẫn theo trạng thái hiện tại trừ chấp thuận tạm thời riêng.
3. **Khác bản chất kết quả:** `RW` ở ví dụ là rút và không dùng điểm số lần này tính trung bình; điểm 0 sẽ kéo trung bình xuống sai quy tắc. Giữ dữ liệu thi nguồn để giải trình sự kiện đã xảy ra, xử lý phúc khảo hoặc hiệu chỉnh quyết định mà không dựng lại lịch sử.
4. **Xác định cách xử lý theo đúng điều khoản:** phúc khảo được tiếp tục, dừng hay chuyển luồng, ai có thẩm quyền và kết quả còn được dùng ở đâu. Rút không chứng minh điểm gốc đúng/sai nên phải giữ yêu cầu, dữ liệu và kết luận có căn cứ.
5. **Chỗ vật lý chưa đủ tạo quyền:** còn phải có cửa sổ tiếp nhận hoặc ngoại lệ hợp lệ, người nhận đủ điều kiện chương trình/lịch và lời mời đúng thứ tự. Xác nhận cũng phải giữ giới hạn sức chứa để không cấp suất cuối cho hai người.
6. **Tra phạm vi và chuyển tiếp:** đối chiếu cơ sở, khóa, phiên bản chương trình, thời điểm hiệu lực, điều khoản chuyển tiếp và quy tắc chọn chính sách theo kỳ hay thời điểm nhận hồ sơ. Không đổi chỉ vì văn bản mới nhất xuất hiện; hồ sơ cũ cần giữ căn cứ quyết định có thể truy vết.

</details>

## Checklist nghiệm thu

- [ ] Hồ sơ và quyết định xác định cùng cơ sở, sinh viên, kỳ, lớp học phần và mã lần đăng ký, không cập nhật bằng mã học phần đơn lẻ.
- [ ] Đã ghi phiên bản chương trình theo khóa, chính sách học vụ/tài chính áp dụng và căn cứ chuyển tiếp nếu có.
- [ ] Đã kiểm chứng thời điểm trùng hạn nhận, ngay trước và sau hạn; ngày ký và hiệu lực được lưu riêng.
- [ ] Hồ sơ chờ bổ sung không tự miễn học/thi; mọi chấp thuận tạm thời có phạm vi và ngày hết hiệu lực.
- [ ] Quyết định có người đúng thẩm quyền, điều kiện hoàn tất và kết luận cho từng lần đăng ký; chưa đủ hiệu lực không hiển thị đã rút.
- [ ] `RW` không tạo tín chỉ hoặc điểm 0; lần học trước, lần thi và điểm nguồn vẫn truy vết được.
- [ ] Yêu cầu phúc khảo mở có kết luận xử lý được viện dẫn, không bị xóa theo quyết định rút.
- [ ] Tiên quyết/song hành, công nhận tín chỉ và yêu cầu tốt nghiệp được đánh giá theo đúng chương trình, không rút dây chuyền tự động.
- [ ] Học phí trước/sau, khoản đã thu, số dư và giao dịch chi hoàn khớp; không lấy số tiền giảm làm tiền hoàn.
- [ ] Danh sách chờ chỉ nhận suất trong cửa sổ/ngoại lệ cho phép; đã kiểm chứng trùng lịch và hai người tranh suất cuối.
- [ ] Nhận lại cùng quyết định không lặp cập nhật sĩ số, điểm hoặc tài chính; lỗi từng đầu mối có trạng thái và kết quả đối soát.
- [ ] Thông báo phân biệt phần hoàn tất/phần chờ; quyền xem minh chứng và lịch sử quyết định không làm lộ dữ liệu cá nhân cho lớp hoặc danh sách chờ.

## Tổng kết

Rút muộn theo trường hợp được xét riêng là một quyết định học vụ có căn cứ, không phải thao tác xóa đăng ký. Phân tích tốt phải định danh chính xác lần đăng ký, chốt đúng chương trình và phiên bản chính sách, tách việc xét hồ sơ khỏi hiệu lực học tập, rồi kiểm chứng các tác động đến thi, điểm, học phí, tiên quyết và tiến độ.

Tiêu chí hoàn tất không chỉ là hồ sơ đã được duyệt. Đó là khi quyết định được thực thi đúng phạm vi, lịch sử còn giải thích được, các hệ thống liên quan đã đối soát và người học biết rõ mình còn phải làm gì.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra quy định gốc và so sánh cách tổ chức nghiệp vụ, không chứng thực bộ chính sách giả định EDU-A. Với chính sách thật, cần lấy đúng bản có hiệu lực và phạm vi áp dụng; các liên kết là cổng chính thức để tra theo tên nguồn, không phải đường dẫn đoán tới trang con.

1. **Bộ Giáo dục và Đào tạo – Thông tư 08/2021/TT-BGDĐT, Quy chế đào tạo trình độ đại học.** Tra khung tổ chức đào tạo, đăng ký học tập, đánh giá kết quả, công nhận/chuyển đổi tín chỉ và trách nhiệm ban hành quy định cụ thể của cơ sở. Cổng chính thức: [moet.gov.vn](https://moet.gov.vn/).
2. **University of Washington, Office of the University Registrar – Former Quarter Drop.** Tra ví dụ quy trình xét rút theo hoàn cảnh đặc biệt của kỳ đã qua, yêu cầu hồ sơ và cách phân biệt điều chỉnh học vụ với hệ quả tài chính; không dùng tiêu chí của trường này thay quy chế địa phương. Cổng chính thức: [registrar.washington.edu](https://registrar.washington.edu/).
3. **University of Michigan, College of Literature, Science, and the Arts – Late Add/Late Drop.** Tra cách một đơn vị đào tạo phân biệt thay đổi đăng ký trong hạn và yêu cầu muộn, luồng phê duyệt và kết quả trên hồ sơ học tập. Cổng chính thức: [lsa.umich.edu](https://lsa.umich.edu/).
