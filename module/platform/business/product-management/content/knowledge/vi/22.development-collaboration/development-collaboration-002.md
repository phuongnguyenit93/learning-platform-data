# Phối hợp discovery và delivery trong cùng nhóm sản phẩm

> **Trọng tâm bài học:** Kết nối việc tìm hiểu vấn đề, kiểm chứng giả định, xây dựng và học sau phát hành trong cùng một nhóm sản phẩm. **Nguyên tắc cốt lõi:** Discovery và delivery cùng phục vụ một kết quả người dùng; bằng chứng mới phải có thể thay đổi quyết định đầu tư, phạm vi hoặc cách phát hành, thay vì chỉ tạo thêm tài liệu bàn giao.

## Mục tiêu học tập

Một nhóm có thể giao tính năng đúng hạn nhưng vẫn không giải quyết được vấn đề đáng làm. Ngược lại, nhóm có thể hiểu người dùng khá rõ nhưng không biến hiểu biết đó thành thay đổi sử dụng được. Trong quản lý sản phẩm, phối hợp **discovery** và **delivery** giúp nối việc xác định vấn đề, kiểm chứng giả thuyết và lựa chọn hướng đi với việc xây dựng, ra mắt và đo lường sản phẩm.

Sau bài học, bạn có thể:

- Phân biệt câu hỏi mà discovery và delivery cần trả lời, đồng thời nhận ra phần giao nhau giữa chúng.
- Tổ chức sự tham gia của quản lý sản phẩm, thiết kế và kỹ thuật xuyên suốt một cơ hội cải tiến.
- Chuyển bằng chứng về người dùng thành một lát cắt sản phẩm nhỏ, có tiêu chí thành công và giới hạn rủi ro.
- Điều phối công việc khám phá, xây dựng và học sau phát hành mà không biến chúng thành ba bộ phận bàn giao cho nhau.
- Quyết định tiếp tục, thu hẹp, kiểm chứng thêm hoặc dừng dựa trên bằng chứng thay vì số đầu việc đã hoàn tất.

## 1. Discovery và delivery phục vụ cùng một kết quả

**Discovery**, hay khám phá sản phẩm, là các hoạt động giúp nhóm giảm bất định trước và trong khi đầu tư vào một hướng giải quyết. Nhóm tìm hiểu ai đang gặp vấn đề, vấn đề xảy ra trong hoàn cảnh nào, giá trị của việc giải quyết nó và những giả định cần kiểm chứng.

**Delivery**, hay xây dựng và đưa sản phẩm đến người dùng, là các hoạt động biến một giải pháp đã được lựa chọn thành khả năng hoạt động đáng tin cậy. Công việc bao gồm thiết kế chi tiết, triển khai, kiểm thử, vận hành, chuẩn bị ra mắt và thu thập tín hiệu sử dụng thực tế.

| Góc nhìn | Discovery thường tập trung | Delivery thường tập trung |
|---|---|---|
| Câu hỏi | Có nên giải quyết vấn đề này bằng cách này? | Làm thế nào để cung cấp thay đổi này an toàn, có chất lượng? |
| Bất định | Nhu cầu, hành vi, giá trị, khả năng sử dụng, khả thi và phù hợp kinh doanh | Chi tiết triển khai, tích hợp, độ tin cậy, khả năng vận hành và phát hành |
| Hoạt động | Quan sát, phỏng vấn, phân tích hành vi, thử mẫu, thử nghiệm kỹ thuật nhỏ | Xây dựng, kiểm thử, đo lường, phát hành có kiểm soát, hỗ trợ vận hành |
| Đầu ra hữu ích | Quyết định có căn cứ và giả định đã được làm rõ | Khả năng sản phẩm sử dụng được cùng dữ liệu về tác động |
| Dấu hiệu chưa đạt | Nhiều tài liệu nhưng chưa biết nên làm gì khác | Nhiều tính năng đã giao nhưng chưa biết người dùng được lợi gì |

Ranh giới này không tuyệt đối. Một thử nghiệm kỹ thuật có thể phục vụ discovery vì nó trả lời câu hỏi về tính khả thi. Một bản phát hành nhỏ có thể vừa mang lại giá trị thật vừa kiểm chứng giả thuyết. Khi xây dựng, nhóm vẫn có thể phát hiện rằng quy tắc nghiệp vụ không phù hợp với cách người dùng làm việc.

Điểm nối giữa hai loại công việc là **kết quả mong muốn**, không phải một bộ tài liệu bàn giao. Kết quả có thể là giúp khách hàng hoàn tất một tác vụ quan trọng dễ hơn, giảm sai sót của nhân viên hoặc cải thiện khả năng giữ chân một phân khúc. Số màn hình mới, số yêu cầu được đóng và số lần phát hành là đầu ra hoạt động, chưa đủ để kết luận kết quả đó đã xảy ra.

## 2. Hiểu đúng mô hình hai luồng công việc

Khi nói nhóm làm discovery và delivery song song, người ta thường nhắc đến cách làm **dual-track**. Có thể hiểu đây là hai trọng tâm công việc diễn ra trong một hệ thống phát triển sản phẩm, không phải hai nhóm độc lập.

```mermaid
flowchart TD
    A["Mục tiêu sản phẩm và kết quả mong muốn"] --> B["Hiểu vấn đề và bối cảnh người dùng"]
    B --> C["Làm rõ giả định rủi ro"]
    C --> D["Thử cách giải quyết với nhiều chuyên môn"]
    D --> E{"Đủ căn cứ để đầu tư?"}
    E -->|Chưa đủ| C
    E -->|Không đáng làm| J["Dừng và ghi lý do"]
    E -->|Có| F["Chọn lát cắt đầu cuối và điều kiện đo"]
    F --> G["Xây dựng và kiểm thử"]
    G --> H["Phát hành có kiểm soát"]
    H --> I["Học từ sử dụng và tác động phụ"]
    G -->|Phát hiện mới| C
    I --> K["Điều chỉnh ưu tiên và giả thuyết"]
    K --> B
```

Các bước thể hiện quan hệ giữa quyết định và bằng chứng của một cơ hội, không buộc cả nhóm dừng luồng này để bắt đầu luồng khác. Tên gọi dual-track cũng có thể gây hiểu lầm thành quy trình hai bộ phận; tác giả Marty Cagan đã lưu ý điều đó và chuyển sang cách gọi discovery và delivery liên tục trong [bài viết gốc của SVPG](https://www.svpg.com/dual-track-agile/).

Trong cùng một tuần, nhóm có thể đang:

- Đọc dữ liệu của thay đổi vừa phát hành.
- Xây dựng một lát cắt đã đủ căn cứ.
- Kiểm chứng giả định lớn nhất của cơ hội tiếp theo.

Không cần mỗi người chia đều thời gian cho cả hai luồng. Người đang xử lý một lỗi nghiêm trọng cần được tập trung. Điều cần bảo đảm là người đưa ra quyết định và người thực hiện vẫn có đủ ngữ cảnh chung, còn kết quả học được có thể thay đổi việc nhóm làm tiếp.

### Ba cách tổ chức dễ gây hiểu lầm

**Discovery đi trước đúng một sprint.** Cách sắp xếp này có thể hữu ích trong một hoàn cảnh cụ thể, nhưng không phải quy tắc. Có vấn đề chỉ cần một buổi làm rõ; có vấn đề cần theo dõi hành vi đủ lâu. Ép mọi phát hiện theo nhịp sprint dễ biến discovery thành công việc chuẩn bị đặc tả cho kỳ sau.

**Nhóm discovery nghĩ, nhóm delivery làm.** Khi kỹ sư chỉ nhận giải pháp hoàn chỉnh, nhóm mất cơ hội tìm cách giải quyết đơn giản hơn hoặc phát hiện sớm một giới hạn kỹ thuật. Khi nhà thiết kế rời đi sau khi giao bản vẽ, khác biệt giữa bản vẽ và trải nghiệm thật khó được xử lý kịp thời.

**Khám phá phải xong hết mới được xây dựng.** Không thể loại bỏ toàn bộ bất định. Nhóm cần giảm những bất định quan trọng đến mức phù hợp với chi phí và khả năng đảo ngược quyết định, sau đó học tiếp từ việc sử dụng thật.

## 3. Giữ chung mục tiêu, quyền quyết định và bằng chứng

### 3.1. Khởi đầu bằng một kết quả có phạm vi

Một mục tiêu quá rộng như “cải thiện trải nghiệm” không giúp nhóm lựa chọn giữa các hướng làm. Một mô tả hữu ích cần nói rõ:

1. **Người dùng nào:** phân khúc và hoàn cảnh liên quan.
2. **Tác vụ hay khó khăn nào:** hành vi hiện tại, điểm vướng và hệ quả.
3. **Thay đổi mong muốn:** người dùng hoặc doanh nghiệp sẽ đạt điều gì khác.
4. **Giới hạn cần tôn trọng:** chất lượng, an toàn, dữ liệu, vận hành và cam kết kinh doanh.
5. **Bằng chứng để đánh giá:** dữ liệu nào giúp biết đang tiến gần mục tiêu.

Ví dụ, “giảm số cuộc gọi hỗ trợ” có thể bị hiểu thành giấu số điện thoại. Nếu mục tiêu đầy đủ là “giúp khách đủ điều kiện tự đổi lịch thành công, đồng thời giảm nhu cầu phải gọi nhân viên”, nhóm có cơ sở để ưu tiên khả năng tự phục vụ mà vẫn giữ lối hỗ trợ cho người cần.

### 3.2. Chia sẻ trách nhiệm, làm rõ người chốt quyết định

Một nhóm sản phẩm thường cần sự phối hợp chặt giữa quản lý sản phẩm, thiết kế và kỹ thuật. Có thể gọi đây là bộ ba sản phẩm, nhưng tên gọi không thay thế trách nhiệm thực tế. Ở nhóm nhỏ, một người có thể kiêm nhiệm nhiều vai trò; ở nhóm lớn, dữ liệu, nghiên cứu, kiểm thử, vận hành và tuân thủ có thể cần tham gia từ sớm.

| Vai trò | Trong discovery | Trong delivery và sau phát hành |
|---|---|---|
| Quản lý sản phẩm | Làm rõ kết quả, giá trị và đánh đổi; tổng hợp bằng chứng để ưu tiên | Giữ phạm vi gắn với kết quả; điều phối ra mắt; theo dõi tác động và quyết định tiếp theo |
| Thiết kế/nghiên cứu | Tìm hiểu bối cảnh, dựng cách giải quyết, quan sát người dùng thực hiện tác vụ | Làm rõ trạng thái thực tế, xem xét khả năng sử dụng và tiếp cận; điều chỉnh theo phản hồi |
| Kỹ thuật | Chỉ ra giới hạn, khả năng tận dụng hệ thống và cách thử rẻ hơn | Triển khai, kiểm thử, bảo đảm độ tin cậy; thiết kế khả năng quan sát và dừng phát hành |
| Kiểm thử/chất lượng | Tìm tình huống biên và cách giả định có thể sai | Xác minh hành vi, hồi quy và điều kiện phát hành; tham gia phân tích sự cố |
| Dữ liệu | Kiểm tra định nghĩa chỉ số, dữ liệu nền và phương án đánh giá | Kiểm tra dữ liệu đo, phân tích tác động cùng giới hạn suy luận |
| Hỗ trợ/vận hành/kinh doanh | Đưa vào các trường hợp thực tế và ràng buộc triển khai | Chuẩn bị hỗ trợ, nhận biết vấn đề sớm và đóng vòng phản hồi |

Cần thống nhất ai có quyền chốt từng loại quyết định trong phạm vi tổ chức. Chẳng hạn, PM chịu trách nhiệm quyết định thứ tự ưu tiên được giao; kỹ thuật chịu trách nhiệm xác nhận mức an toàn vận hành; thiết kế dẫn dắt chất lượng tương tác. Những quyết định có nhiều đánh đổi được thảo luận chung với một người chịu trách nhiệm ghi nhận kết luận. PM không dùng quyền ưu tiên để bỏ qua yêu cầu bảo mật hay phát hành khi chưa đáp ứng điều kiện an toàn bắt buộc.

### 3.3. Cho mọi người tiếp cận bằng chứng gốc phù hợp

Bản tóm tắt “khách muốn tự phục vụ” có thể làm mất bối cảnh quan trọng. Một kỹ sư xem khách thất bại khi mạng chập chờn có thể đề xuất cách xử lý khác với người chỉ đọc danh sách tính năng.

Nhóm nên có nơi cùng xem được ghi chép nghiên cứu đã xử lý thông tin nhạy cảm, định nghĩa chỉ số, các mẫu thử, kết luận và câu hỏi còn mở. Quyền truy cập phải phù hợp với sự đồng ý của người tham gia và chính sách dữ liệu; không cần chia sẻ toàn bộ bản ghi hoặc thông tin cá nhân để đạt được hiểu biết chung.

## 4. Chuyển từ vấn đề sang giả định cần kiểm chứng

Không phải mọi câu hỏi đều cần nghiên cứu thêm. Nhóm ưu tiên những câu hỏi có thể thay đổi quyết định đầu tư.

### 4.1. Tách điều đã biết, điều suy ra và điều chưa biết

Một bản ghi ngắn có thể gồm:

- **Quan sát:** người dùng làm hoặc nói gì trong hoàn cảnh cụ thể; dữ liệu được lấy từ đâu.
- **Diễn giải:** nhóm cho rằng điều đó có ý nghĩa gì.
- **Giả thuyết:** nếu thay đổi X thì hành vi Y có thể cải thiện vì cơ chế Z.
- **Khoảng trống:** còn yếu tố nào có thể khiến cách giải thích này sai.

Ví dụ, “bốn người tham gia thử mẫu không tìm thấy nút xác nhận” là một quan sát trong một bài thử. “Mọi người đều muốn một nút lớn hơn” là suy rộng chưa có căn cứ. Có thể họ không hiểu phải chọn lịch mới trước, hoặc nhãn hiện tại không diễn đạt đúng hành động.

### 4.2. Xem xét các loại rủi ro

| Rủi ro | Câu hỏi gợi ý | Cách tìm bằng chứng có thể phù hợp |
|---|---|---|
| Giá trị | Người dùng có vấn đề đủ quan trọng để thay đổi hành vi không? | Quan sát công việc hiện tại, phỏng vấn về lần gần nhất, xem dấu vết hành vi |
| Khả năng sử dụng | Họ có hiểu và hoàn tất tác vụ không? | Thử mẫu hoặc sản phẩm với nhiệm vụ thực tế, quan sát chỗ mắc |
| Khả thi | Nhóm có thể cung cấp trải nghiệm này trong giới hạn kỹ thuật không? | Khảo sát hệ thống, thử kỹ thuật có giới hạn, kiểm tra dữ liệu và phụ thuộc |
| Phù hợp kinh doanh | Cách làm có đáp ứng mô hình kinh doanh, vận hành và quy định không? | Làm việc với người phụ trách liên quan, tính chi phí, kiểm tra quy tắc áp dụng |

Một cuộc phỏng vấn không chứng minh hệ thống chịu tải được. Một mẫu có thể bấm thử không chứng minh người dùng sẽ trả tiền. Một thử nghiệm kỹ thuật thành công cũng chưa cho biết giải pháp có đáng xây dựng hay không. Chọn phương pháp theo câu hỏi và ghi rõ điều phương pháp đó không trả lời được.

### 4.3. Chọn việc học đáng làm tiếp

Có thể ưu tiên giả định theo ba yếu tố định tính:

- Tác hại nếu giả định sai.
- Mức độ chưa chắc chắn hiện tại.
- Khả năng tìm bằng chứng có ích với chi phí chấp nhận được.

Không nhất thiết phải biến ba yếu tố thành điểm số chính xác giả tạo. Nếu giải pháp có nguy cơ làm mất lịch hẹn đang có của khách, cần làm rõ rủi ro này sớm hơn việc chọn hiệu ứng chuyển màn hình.

Trước mỗi hoạt động khám phá, ghi câu hỏi, cách kiểm tra, dấu hiệu khiến nhóm đổi hướng và thời điểm xem lại. Nếu không có kết quả nào làm thay đổi quyết định, hoạt động đó có thể chỉ đang tìm lý do để xác nhận ý tưởng đã chọn.

## 5. Từ bằng chứng sang một lát cắt có thể giao

### 5.1. “Đủ căn cứ” không đồng nghĩa “chắc chắn thành công”

Trước khi đầu tư delivery, nhóm cần trả lời được ở mức phù hợp với quyết định:

- Vấn đề và phân khúc ưu tiên có bằng chứng nào hỗ trợ?
- Vì sao cách giải quyết này đáng thử hơn các lựa chọn khác?
- Giả định rủi ro nhất đã được xử lý ra sao; còn lại bất định nào?
- Phạm vi nhỏ nhất vẫn giúp người dùng hoàn tất một tác vụ có giá trị là gì?
- Những trạng thái lỗi và giới hạn vận hành nào phải được giải quyết ngay?
- Nhóm sẽ phát hiện thành công, thất bại hoặc tác hại bằng cách nào?
- Có thể dừng, thu hồi hay khôi phục trạng thái an toàn đến đâu?

Đây là khung đối thoại, không phải cửa kiểm duyệt buộc mọi công việc phải qua một bộ tài liệu dày như nhau. Sửa một lỗi đã tái hiện rõ thường không cần discovery như một mô hình kinh doanh mới. Thay đổi khó đảo ngược hoặc có rủi ro lớn cần mức bằng chứng và thẩm định cao hơn.

### 5.2. Cắt dọc theo giá trị người dùng

Một lát cắt dọc cung cấp được hành trình tối thiểu từ đầu đến cuối. “Làm xong cơ sở dữ liệu tuần này, giao diện tháng sau” có thể là kế hoạch kỹ thuật, nhưng chưa phải một phần giá trị mà người dùng trải nghiệm và nhóm đo được.

Ví dụ với đổi lịch hẹn, một lát cắt có thể là:

> Khách có một lịch hẹn đơn, không có đặt cọc và còn hơn 24 giờ trước giờ hẹn, có thể chọn một khung giờ trống khác trong cùng chi nhánh; lịch cũ chỉ thay đổi khi lịch mới được xác nhận thành công.

Phạm vi này vẫn cần giao diện, quy tắc điều kiện, kiểm tra tình trạng chỗ, cập nhật lịch, thông báo và dữ liệu đo. Nhóm thu hẹp loại lịch được hỗ trợ để giữ giá trị đầu cuối, thay vì làm tất cả loại lịch nhưng chưa loại nào hoạt động hoàn chỉnh.

Những phần để sau phải được ghi rõ. Nếu lịch có đặt cọc, nhiều dịch vụ hoặc nhiều người tham gia chưa được hỗ trợ, sản phẩm cần giải thích giới hạn và chỉ ra cách nhận hỗ trợ. Không được âm thầm coi những trường hợp bị loại là đã giải quyết.

### 5.3. Mang theo lý do, không chỉ yêu cầu

Một thẻ công việc hữu ích cho người triển khai có thể theo cấu trúc:

```text
Kết quả hướng tới:
Người dùng và tình huống:
Bằng chứng hiện có:
Giả thuyết và bất định còn lại:
Phạm vi làm / không làm:
Hành vi mong đợi và các trạng thái lỗi:
Điều kiện chất lượng, dữ liệu và phát hành:
Cách đánh giá, người theo dõi và mốc xem lại:
Quyết định gần nhất và lý do:
```

Thẻ này liên kết tới bằng chứng, mẫu thử và quyết định đã có, không chép lại mọi thứ. Khi giới hạn kỹ thuật buộc thay đổi thiết kế, người triển khai có thể bảo vệ ý định ban đầu hoặc đề xuất cách tốt hơn thay vì chỉ hỏi cần làm đúng phiên bản bản vẽ nào.

## 6. Sản phẩm mẫu: phối hợp đầu cuối để khách tự đổi lịch hẹn

Toàn bộ bối cảnh, dữ liệu và ngưỡng trong trường hợp này là **giả định phục vụ học tập**, không phải chuẩn ngành hay kết quả của một sản phẩm thật.

### 6.1. Bối cảnh và mục tiêu

Một nền tảng đặt lịch dịch vụ đã có luồng tự đổi lịch nhưng nhiều khách vẫn gọi nhân viên. Nhóm được giao cải thiện khả năng tự phục vụ của khách đủ điều kiện, không được tạo lịch trùng hoặc làm mất lịch đang có khi thao tác thất bại.

Để phạm vi nhất quán, nhóm chỉ xét lịch một dịch vụ, một người, không có đặt cọc, đổi trong cùng chi nhánh và còn hơn 24 giờ trước giờ hẹn. Các quy tắc này là giả định của tình huống, không phải chính sách áp dụng cho mọi dịch vụ.

Trong một tuần quan sát nền, hệ thống ghi nhận 120 lượt bắt đầu đủ điều kiện, trong đó 36 lượt hoàn tất đổi lịch mà không cần nhân viên trợ giúp trong cửa sổ theo dõi 24 giờ. Tỷ lệ nền là:

```text
Tỷ lệ tự đổi lịch thành công = 36 / 120 × 100% = 30%
```

Một lượt được xác định bằng mã lần thử gắn với lịch gốc. Những lần mở lại hoặc thử lại cho cùng lịch trong cửa sổ đó được gộp theo quy tắc đã thống nhất. Chỉ các lượt đã đủ 24 giờ theo dõi mới vào báo cáo hoàn chỉnh. “Không cần trợ giúp” cần dữ liệu liên kết phù hợp từ kênh hỗ trợ; nếu chưa đo được đầy đủ, nhóm phải ghi rõ giới hạn thay vì coi không thấy liên hệ là chắc chắn không có liên hệ.

### 6.2. Khám phá vấn đề trước khi chốt tính năng

Một đề xuất ban đầu là “thêm trợ lý trò chuyện hướng dẫn đổi lịch”. Nhóm chưa đưa ngay đề xuất này vào kế hoạch xây dựng mà xem các lần thất bại gần nhất.

Trong sáu cuộc trao đổi với khách từng gặp lỗi, bốn người nói họ lo mất lịch cũ khi chọn lịch mới; ba người không hiểu trạng thái chờ sau khi bấm xác nhận. Một người có thể thuộc cả hai nhóm. Mẫu này được chọn từ khách gặp khó khăn nên có ích để tìm nguyên nhân, nhưng không đại diện cho toàn bộ khách hàng.

Kỹ sư kiểm tra luồng hiện tại và xác nhận trạng thái chờ chưa rõ ràng, còn thông báo lỗi chưa giải thích lịch cũ có được giữ lại hay không. Nhóm nêu giả thuyết:

> Nếu khách biết lịch cũ vẫn được giữ cho tới khi xác nhận lịch mới thành công, đồng thời hiểu trạng thái đang xử lý và kết quả thao tác, nhiều khách đủ điều kiện sẽ tự hoàn tất mà không gọi nhân viên.

Giả thuyết này có một cơ chế hành vi cụ thể. Nó cũng mở ra phương án đơn giản hơn việc xây trợ lý trò chuyện. Nhóm vẫn phải kiểm tra liệu thiếu khung giờ phù hợp hoặc lỗi đồng bộ mới là nguyên nhân lớn hơn.

### 6.3. Kết hợp discovery với công việc kỹ thuật

Nhóm thống nhất hai câu hỏi cần làm rõ trước khi triển khai đầy đủ:

1. Người dùng có hiểu cách đổi lịch và trạng thái lịch cũ trong mẫu tương tác không?
2. Hệ thống có bảo đảm một yêu cầu đổi lịch không tạo trùng chỗ hoặc xóa lịch cũ khi thất bại không?

Nhà thiết kế và PM quan sát người dùng thực hiện tác vụ trên mẫu. Kỹ sư tham gia xem các chỗ họ hiểu sai, đồng thời khảo sát cách xử lý xung đột khi hai khách chọn cùng một chỗ. Kiểm thử cùng nhóm xác định các trường hợp mạng chậm, bấm lặp và trạng thái khung giờ đã thay đổi.

Giới hạn thời gian cho việc khảo sát giúp nhóm tránh kéo dài vô tận. Kết thúc khoảng thời gian đó, nếu rủi ro vẫn chưa được làm rõ, nhóm quyết định thu hẹp phương án hoặc đầu tư thêm có chủ đích; không mặc định rằng hết thời gian là đủ an toàn để giao.

### 6.4. Lát cắt delivery và tiêu chí chấp nhận

Nhóm chọn cải thiện luồng hiện có cho phân khúc đã nêu, chưa mở rộng sang mọi loại lịch. Các tiêu chí chấp nhận gồm:

- Hiển thị rõ lịch hiện tại và điều kiện được đổi trước khi khách chọn giờ mới.
- Chỉ báo xác nhận thành công khi hệ thống đã ghi nhận lịch mới hợp lệ.
- Nếu chỗ vừa được người khác chọn, thông báo xung đột và cho phép chọn lại; lịch cũ vẫn còn hiệu lực.
- Việc bấm lại hoặc gửi lại yêu cầu do mạng không được tạo nhiều lần đổi ngoài ý muốn.
- Có trạng thái đang xử lý và cách khôi phục thông tin nếu người dùng mất kết nối hoặc đóng màn hình.
- Thông báo xác nhận phù hợp với trạng thái cuối cùng của hệ thống.
- Ghi đủ sự kiện cần đo, không đưa nội dung nhạy cảm không cần thiết vào dữ liệu phân tích.

Một tiêu chí nghiệm thu bổ sung là cách dùng bằng bàn phím, công nghệ hỗ trợ và thông báo lỗi phải được kiểm tra theo yêu cầu tiếp cận của sản phẩm. Cắt nhỏ phạm vi không đồng nghĩa bỏ chất lượng cơ bản.

Trong khi xây dựng, kỹ sư phát hiện một hệ thống tích hợp có thể trả kết quả chậm. Nhóm cập nhật trạng thái chờ và cách tra cứu kết quả thay vì mặc định báo thất bại ngay. Đây là học trong delivery làm thay đổi giải pháp; PM và thiết kế cần tham gia, không yêu cầu kỹ sư tự đoán ý định.

### 6.5. Phát hành có kiểm soát và đánh giá

Trước khi thử với người dùng thật, nhóm xác minh hành vi cốt lõi, dữ liệu đo, người trực theo dõi, cách tắt luồng mới và cách xử lý lịch đã bị thay đổi. Tắt một tính năng không tự đảo ngược mọi tác động đã phát sinh, nên phương án khôi phục dữ liệu phải được xem riêng.

Nhóm chọn một đợt thử giới hạn. Mục tiêu học tập giả định là đạt ít nhất 60% lượt tự đổi lịch thành công, nhưng không đánh đổi bằng lỗi gây mất lịch hoặc trùng chỗ. Đây là ngưỡng quyết định trong tình huống, không phải bảo đảm kết quả thống kê. Sự cố nghiêm trọng cần dừng mở rộng ngay, kể cả khi chỉ số chính đang tăng.

Sau khi đủ thời gian quan sát, 26 trong 40 lượt đủ điều kiện của đợt thử hoàn tất mà không cần nhân viên trợ giúp:

```text
Tỷ lệ quan sát trong đợt thử = 26 / 40 × 100% = 65%
Chênh lệch với tỷ lệ nền = 65% - 30% = 35 điểm phần trăm
```

Nhóm có thể nói đợt thử cho tín hiệu tích cực. Chưa thể kết luận thay đổi gây ra toàn bộ mức chênh lệch: nhóm thử có thể khác về cơ cấu khách, cửa hàng, khung giờ hoặc mức hỗ trợ, và quy mô quan sát còn nhỏ. Nếu cần kết luận nhân quả chắc hơn, nhóm phải chọn thiết kế đánh giá phù hợp, kiểm tra cỡ mẫu và điều kiện triển khai, thay vì chỉ so hai tỷ lệ trước và sau.

Không ghi nhận sự cố trong một đợt thử nhỏ cũng chưa chứng minh hệ thống an toàn trong mọi tình huống. Nhóm xem riêng lỗi kỹ thuật, xung đột lịch, phản ánh từ cửa hàng và độ đầy đủ của dữ liệu. Sau đó mới quyết định mở rộng từng bước, tiếp tục theo dõi hoặc sửa trước khi thử lại.

Trường hợp này cho thấy chuỗi liên kết: mục tiêu dẫn tới câu hỏi khám phá; bằng chứng thay đổi giải pháp; kỹ thuật làm rõ giới hạn; một lát cắt nhỏ tạo cơ hội học từ sản phẩm thật; dữ liệu sau phát hành lại điều chỉnh ưu tiên.

### 6.6. Sản phẩm đầu ra: bản quyết định dùng chung của nhóm

Đây là bản ghi đã điền hoàn chỉnh cho tình huống, dùng cùng các tiêu chí ở mục 6.4 để xây dựng, nghiệm thu và quyết định sau đợt thử:

| Thành phần | Nội dung được thống nhất |
|---|---|
| Kết quả và phạm vi | Tăng khả năng tự đổi lịch thành công cho lịch một dịch vụ, một người, không đặt cọc, cùng chi nhánh, còn hơn 24 giờ; giữ lịch cũ nếu chưa xác nhận được lịch mới |
| Bằng chứng và giới hạn | Nền 36/120 = 30%; phỏng vấn sáu khách gặp lỗi cho thấy lo mất lịch và không hiểu trạng thái chờ. Các nhóm phản ánh có thể giao nhau, không suy tỷ lệ phổ biến từ mẫu này |
| Quyết định đầu tư | Cải thiện xác nhận và trạng thái của luồng hiện có trước; chưa xây trợ lý trò chuyện, chưa hỗ trợ lịch nhiều dịch vụ, nhiều người hoặc có đặt cọc |
| Câu hỏi trước delivery | Quan sát khách thao tác để tìm chỗ hiểu sai; khảo sát kỹ thuật để xác minh cách giữ chỗ, chống gửi lặp và tra cứu kết quả chậm. Chưa mở thử thật nếu chưa xác nhận an toàn giao dịch |
| Tham gia và chốt việc | PM ghi quyết định phạm vi; thiết kế dẫn dắt thử tác vụ và kiểm tra luồng thật; kỹ thuật xác nhận điều kiện an toàn; kiểm thử xác minh tình huống biên; hỗ trợ đối chiếu liên hệ; người phụ trách dữ liệu kiểm tra báo cáo. Các vai trò cùng xem phát hiện làm đổi quyết định |
| Điều kiện phát hành | Kiểm thử đạt các tiêu chí 6.4, dữ liệu đo khớp trên ca kiểm chứng, có người theo dõi vận hành, có cách tắt luồng mới và xử lý riêng dữ liệu bị ảnh hưởng |
| Đánh giá và mốc xem lại | PM cùng dữ liệu và hỗ trợ xem lại sau khi toàn bộ 40 lượt của đợt thử đủ cửa sổ 24 giờ và nguồn hỗ trợ được đối soát; kỹ thuật/kiểm thử theo dõi an toàn trong suốt đợt thử |
| Kết luận đã quan sát | Khi dữ liệu đầy đủ: 26/40 = 65%, cao hơn nền 35 điểm phần trăm, vượt ngưỡng học tập 60%. Chỉ đề xuất mở rộng từng bước sau kiểm tra an toàn và phân khúc; chưa tuyên bố quan hệ nhân quả |

**Tiêu chí chấp nhận theo Given–When–Then cho các nhánh quyết định:**

| Mã | Given: điều kiện | When: sự kiện | Then: hành vi phải quan sát được |
|---|---|---|---|
| AC1 | Lịch đủ điều kiện và giờ mới còn chỗ | Khách xác nhận, hệ thống ghi nhận đổi lịch thành công | Lịch mới có hiệu lực, lịch cũ không còn chiếm chỗ; hiển thị và thông báo cùng trạng thái cuối |
| AC2 | Giờ mới vừa hết chỗ trước khi xác nhận | Hệ thống từ chối đổi lịch | Lịch cũ vẫn có hiệu lực; khách thấy lý do và được chọn giờ khác, không nhận xác nhận thành công |
| AC3 | Một yêu cầu đã được gửi nhưng chưa rõ kết quả | Khách mất mạng rồi mở lại hoặc gửi lại cùng yêu cầu | Tra cứu đúng kết quả yêu cầu ban đầu; không tạo thêm lần đổi, không coi hết thời gian chờ là bằng chứng thất bại |
| AC4 | Lịch có đặt cọc hoặc chỉ còn đúng 24 giờ | Khách truy cập luồng tự đổi của lát cắt này | Giải thích chưa đủ điều kiện, giữ nguyên lịch và cung cấp đường hỗ trợ; không tự nới quy tắc “hơn 24 giờ” |

**Ba lựa chọn thiết kế và lý do:**

1. **Thu hẹp loại lịch, giữ trọn hành trình:** nhóm vẫn đo được khách hoàn tất tác vụ, thay vì giao riêng giao diện hoặc cơ sở dữ liệu chưa dùng được. Các trường hợp bị loại có lối hỗ trợ rõ ràng.
2. **Gắn tiêu chí trạng thái với rủi ro giao dịch:** giữ lịch cũ khi chưa xác nhận và tra cứu yêu cầu đang chờ giúp tránh biến độ trễ thành mất lịch hoặc gửi lặp. Thử mẫu chỉ kiểm tra cách hiểu; kiểm thử hệ thống mới kiểm tra được các bất biến dữ liệu này.
3. **Ghi định nghĩa chỉ số và trách nhiệm ngay trong quyết định:** kỹ thuật biết phải quan sát gì, hỗ trợ biết dữ liệu cần đối soát, PM biết khi nào chưa được kết luận. Vì vậy 65% không bị biến thành lý do tự động mở rộng.

**Ngoại lệ sau phát hành:** nếu nguồn liên hệ hỗ trợ của một chi nhánh bị thiếu, kết quả “không cần trợ giúp” của các lượt liên quan chuyển thành chưa xác minh; giữ báo cáo riêng và chưa quyết định mở rộng từ tỷ lệ 65%. Nếu phát hiện mất lịch hoặc trùng chỗ do luồng mới, dừng mở rộng, tắt luồng theo kế hoạch an toàn, xử lý các lịch bị ảnh hưởng và xác minh lại trước khi thử tiếp; tắt luồng không thay thế khôi phục dữ liệu.

## 7. Điều phối nhịp làm việc mà không tăng gánh họp

### 7.1. Dùng một bức tranh công việc chung

Nhóm có thể có các trạng thái như:

```text
Cơ hội đã nhận diện
  -> Đang làm rõ vấn đề
  -> Đang kiểm chứng giả định
  -> Đã quyết định xây dựng
  -> Đang xây dựng và kiểm thử
  -> Đang theo dõi sau phát hành
  -> Đã ghi nhận kết quả và quyết định tiếp theo
```

Một cơ hội có thể quay lại trạng thái trước hoặc dừng. Không bắt mọi ý tưởng phải đi hết bảng. Một phát hiện “không đáng xây” có thể là kết quả tốt nếu giúp tránh đầu tư sai.

Công cụ quản lý có thể tách bảng nghiên cứu và bảng phát triển vì nhu cầu thao tác khác nhau. Khi đó, cần liên kết chúng bằng cơ hội, kết quả mong muốn và nhật ký quyết định. Không để một bên chỉ nhìn thấy danh sách cuộc phỏng vấn còn bên kia chỉ thấy danh sách tính năng.

### 7.2. Giới hạn việc đang làm

Nếu nhóm kiểm chứng quá nhiều hướng nhưng chỉ đủ sức xây một thay đổi, bằng chứng và thiết kế có thể cũ trước khi được dùng. Nếu nhóm chỉ tập trung giao liên tục, các giả định về nhu cầu có thể không bao giờ được xem lại.

Thay vì áp một tỷ lệ cố định như “một nửa thời gian cho discovery”, hãy xem:

- Delivery đang bị chặn vì thiếu quyết định gì?
- Giả định nào có thể khiến nhóm phải bỏ phần lớn công việc đang xây?
- Bao nhiêu cơ hội đã có căn cứ nhưng còn chờ quá lâu?
- Bao nhiêu thay đổi đã phát hành nhưng chưa ai đánh giá kết quả?
- Mức gián đoạn do lỗi và vận hành thực tế là bao nhiêu?

Nhóm có thể thử giới hạn một lát cắt delivery chính và một hoặc hai câu hỏi discovery quan trọng tại một thời điểm, rồi điều chỉnh theo quy mô và phụ thuộc. Đây là ví dụ về giới hạn việc đang làm, không phải định mức cho mọi nhóm. Không cần giữ mọi người bận tối đa nếu điều đó làm tăng chờ đợi và chuyển ngữ cảnh.

### 7.3. Một nhịp tuần minh họa

| Thời điểm | Trao đổi chính | Kết quả cần có |
|---|---|---|
| Đầu tuần | Xem kết quả sản phẩm, rủi ro và công việc đang bị chặn | Câu hỏi cần học, lát cắt cần hoàn thành và ưu tiên rõ ràng |
| Trong tuần | Người liên quan cùng quan sát người dùng hoặc xem bằng chứng; xử lý câu hỏi phát sinh khi xây dựng | Cập nhật giả định và quyết định ngay nơi lưu công việc |
| Trước phát hành | Kiểm tra chất lượng, đo lường, vận hành và kế hoạch dừng | Xác định có đủ điều kiện phát hành trong phạm vi đã chọn |
| Cuối tuần hoặc đúng mốc dữ liệu | Xem điều đã học và tác động đã quan sát | Quyết định tiếp tục, thay đổi, dừng hoặc chờ đủ dữ liệu |

Không cần tạo thêm bốn cuộc họp nếu các trao đổi hiện có đã phục vụ được những mục đích này. Có việc phù hợp cập nhật không đồng bộ; có quyết định mơ hồ cần cùng xem bằng chứng trực tiếp. Mỗi buổi trao đổi nên có câu hỏi hoặc quyết định cụ thể.

## 8. Quản lý thay đổi khi delivery đã bắt đầu

Cho phép học trong quá trình xây dựng không đồng nghĩa thay đổi phạm vi tùy tiện. Mỗi phát hiện mới cần được đánh giá theo tác động.

| Phát hiện | Cách xử lý phù hợp |
|---|---|
| Một nhãn khó hiểu nhưng không đổi luồng hay chi phí đáng kể | Làm rõ và sửa trong phạm vi đã thống nhất; cập nhật tiêu chí liên quan |
| Một trạng thái lỗi chưa được xử lý có thể làm mất dữ liệu | Dừng phần liên quan, bổ sung điều kiện an toàn và đánh giá lại thời gian/phạm vi |
| Một cách triển khai rẻ hơn vẫn giữ nguyên kết quả và chất lượng | Cùng xem xét, ghi lý do lựa chọn; không bám thiết kế cũ chỉ vì đã duyệt |
| Bằng chứng cho thấy phần lớn phân khúc ưu tiên không cần giải pháp | Xem lại quyết định đầu tư, kể cả phải dừng việc đang làm |
| Một đề xuất mới hấp dẫn nhưng không phục vụ mục tiêu hiện tại | Ghi vào cơ hội khác, không âm thầm cộng vào lát cắt đang giao |

Với thay đổi đáng kể, một ghi nhận ngắn nên nêu phát hiện, các lựa chọn, tác động tới giá trị/chi phí/rủi ro, người quyết định và kết luận. Khi đã có cam kết thời gian với bên liên quan, PM cần cập nhật đánh đổi sớm. Có thể giảm phạm vi để giữ mốc, thay mốc để giữ phạm vi hoặc hủy phần không còn giá trị; không nên hứa giữ nguyên cả hai khi bằng chứng cho thấy không khả thi.

Chi phí đã bỏ ra là thông tin về nguồn lực đã tiêu dùng, không phải bằng chứng rằng nên tiếp tục. Câu hỏi hữu ích là: từ thời điểm hiện tại, phần đầu tư tiếp theo có còn là lựa chọn tốt nhất không?

## 9. Đo cả dòng công việc lẫn tác động sản phẩm

### 9.1. Ba lớp tín hiệu cần phân biệt

**Kết quả sản phẩm:** người dùng có hoàn tất tác vụ tốt hơn không, doanh nghiệp có đạt kết quả mong muốn không? Trong ví dụ, chỉ số chính là tỷ lệ tự đổi lịch thành công của phân khúc đủ điều kiện.

**Giới hạn bảo vệ:** thành công có đi kèm tác hại không? Ví dụ gồm lịch trùng, lịch cũ bị mất khi đổi thất bại, tỷ lệ lỗi và gánh hỗ trợ phát sinh. Có giới hạn nghiêm trọng cần phản ứng ngay, không đợi đủ chu kỳ báo cáo.

**Sức khỏe dòng công việc:** nhóm mất bao lâu từ câu hỏi đến quyết định, từ quyết định đến thay đổi sử dụng được; bao nhiêu việc đang chờ; bao nhiêu thay đổi đã phát hành chưa được đánh giá? Các tín hiệu này giúp cải thiện cách phối hợp, không thay thế kết quả sản phẩm.

Không dùng số cuộc phỏng vấn làm thước đo cuối cùng cho discovery hoặc số điểm công việc làm thước đo giá trị delivery. Nhóm có thể tối ưu các con số ấy mà không giải quyết vấn đề nào đáng kể.

### 9.2. Thiết kế đo lường trước khi phát hành

Với mỗi chỉ số quan trọng, cần định nghĩa:

- Tên và ý nghĩa của chỉ số.
- Đối tượng đủ điều kiện và những trường hợp bị loại.
- Tử số, mẫu số hoặc cách tính phân phối.
- Điểm bắt đầu, cửa sổ quan sát và cách xử lý lặp.
- Nguồn dữ liệu, mức đầy đủ, người kiểm tra.
- Phân đoạn cần xem để tránh che khuất nhóm gặp khó khăn.
- Hành động dự kiến khi tín hiệu tốt, xấu hoặc chưa đủ rõ.

Trong ví dụ đổi lịch, không thể lấy số người bấm nút chia cho toàn bộ người dùng của nền tảng rồi gọi đó là tỷ lệ hoàn tất của người có nhu cầu đổi lịch. Cũng không nên loại các lỗi kỹ thuật sau khi bắt đầu khỏi mẫu số chỉ để tỷ lệ trông tốt hơn.

Khi so sánh giữa các giai đoạn, cần kiểm tra cùng định nghĩa, cùng điều kiện đủ và mức độ quan sát tương đương. Những thay đổi về kênh tiếp cận, mùa vụ, phân khúc và hỗ trợ thủ công đều có thể ảnh hưởng kết quả.

### 9.3. Đóng vòng học sau khi phát hành

Một thay đổi chỉ nên rời trạng thái theo dõi khi có người ghi nhận:

1. Đã cung cấp cho ai và trong điều kiện nào.
2. Điều thực tế xảy ra so với giả thuyết ban đầu.
3. Độ tin cậy và giới hạn của bằng chứng.
4. Tác động phụ và những nhóm chưa được phục vụ.
5. Quyết định tiếp theo, người chịu trách nhiệm và mốc xem lại nếu còn chờ.

Với tác động xuất hiện muộn, không ép kết luận vào cuối sprint. Chẳng hạn, đánh giá việc đổi lịch có ảnh hưởng đến tỷ lệ khách đến thực tế cần chờ tới khi các lịch liên quan diễn ra. Trước đó có thể báo tín hiệu sớm, nhưng phải gọi đúng tên là tín hiệu sớm.

## 10. Xử lý những tình huống phối hợp khó

### 10.1. Nhóm có hạn chót cố định

Phân loại phần thực sự bắt buộc và phần giả định có thể thay đổi. Dùng discovery để giảm rủi ro quan trọng nhất, không để mở rộng danh sách tính năng. Thỏa thuận một lát cắt có thể sử dụng được trong hạn chót, nêu rõ phần chưa hỗ trợ và kế hoạch quan sát sau ra mắt.

Nếu mức chất lượng bắt buộc không thể đạt trong thời gian còn lại, cần đưa đánh đổi lên người có thẩm quyền. Không gọi việc bỏ kiểm tra an toàn là “thử nhanh”.

### 10.2. Có nhiều nhóm hoặc nhà cung cấp phụ thuộc

Mời người phụ trách hệ thống phụ thuộc vào các câu hỏi khả thi và quy tắc dữ liệu sớm. Thống nhất giao diện phối hợp, hành vi lỗi, trách nhiệm theo dõi và thứ tự phát hành. Không cần mọi nhóm dự mọi buổi phỏng vấn, nhưng mỗi bên phải hiểu các quyết định nào có thể ảnh hưởng đến họ.

Nếu chỉ một nhóm có khả năng phát hành độc lập, hãy tìm lát cắt phù hợp với quyền kiểm soát đó. Khi chưa thể tách, ghi rõ phụ thuộc như một rủi ro của quyết định đầu tư thay vì che nó trong ước lượng lạc quan.

### 10.3. Quá ít người dùng để thử nghiệm diện rộng

Có thể kết hợp quan sát tác vụ, dữ liệu trường hợp cụ thể, thử với khách hàng phù hợp và kiểm tra vận hành. Ghi rõ mức suy rộng bị hạn chế. Không gọi một nhóm thử nhỏ là bằng chứng đại diện cho toàn bộ thị trường, và không trì hoãn vô hạn chỉ vì không đủ điều kiện làm một thí nghiệm quy mô lớn.

### 10.4. Lỗi sản xuất hoặc nợ kỹ thuật đang chiếm phần lớn năng lực

Ổn định hệ thống có thể là ưu tiên sản phẩm quan trọng nhất. Nhóm cần hiểu tác hại với người dùng, nguyên nhân và mức đầu tư khắc phục. Discovery lúc này có thể là làm rõ nơi thất bại và nhu cầu vận hành; delivery có thể là sửa lỗi, tăng khả năng quan sát hoặc giảm phụ thuộc. Không phải mọi cơ hội đều phải tạo màn hình hoặc tính năng mới.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả có thể có | Cách sửa cụ thể |
|---|---|---|
| PM và thiết kế liên tục “đẩy yêu cầu” sang kỹ thuật | Kỹ thuật không có ngữ cảnh hoặc cơ hội ảnh hưởng giải pháp; đến lúc ước lượng mới lộ phụ thuộc, buộc làm lại | Mời kỹ thuật xem bằng chứng và câu hỏi khả thi trước khi chốt lát cắt. Sai: giao bản vẽ trợ lý trò chuyện; đúng: cùng xác minh vì sao khách bỏ luồng đổi lịch |
| Backlog tăng nhanh, phần lớn ý tưởng chưa được dùng | Discovery bị đo bằng số đầu ra và mở quá nhiều hướng; bằng chứng cũ đi trước khi được xây | Giới hạn cơ hội đang khám phá theo năng lực thực tế; gắn mỗi cơ hội với kết quả và ngày xem lại, loại bỏ ý tưởng không còn căn cứ thay vì giữ để đủ backlog |
| Nhóm luôn xin thêm nghiên cứu nhưng không quyết định | Câu hỏi mơ hồ, chưa thống nhất mức bằng chứng; chi phí học tăng mà không giảm bất định quan trọng | Trước hoạt động kế tiếp, ghi quyết định cần hỗ trợ, rủi ro, dấu hiệu đổi hướng và hạn xem lại; ví dụ chỉ thử khả năng hiểu trạng thái chờ, không mở một nghiên cứu “trải nghiệm tổng thể” vô hạn |
| Thiết kế thay đổi liên tục trong khi lập trình | Phát hiện quan trọng đến muộn hoặc phạm vi không được bảo vệ; nhóm vừa làm lại vừa trượt cam kết | Phân loại thay đổi an toàn bắt buộc với ý tưởng thêm; ghi tác động và người chốt. Bổ sung xử lý mất lịch ngay, nhưng đưa đề xuất trợ lý mới sang cơ hội khác nếu không cần cho mục tiêu hiện tại |
| Hoàn thành đúng hạn nhưng không ai biết tác động | Delivery bị coi là kết thúc ở triển khai; thiếu dữ liệu và người theo dõi khiến nhóm không biết nên mở rộng hay dừng | Đưa đo lường vào lát cắt, kiểm chứng sự kiện trước phát hành; chỉ định PM xem kết quả với dữ liệu/hỗ trợ khi đủ cửa sổ quan sát, không đóng vòng học ngay lúc bật tính năng |
| Người dùng khen mẫu nhưng không sử dụng sản phẩm | Nhầm lời khen với hành vi; nhóm xây cả giải pháp dù chưa biết người dùng có nhu cầu hay tiếp cận được không | Thay câu hỏi “có thích không?” bằng quan sát tác vụ và bằng chứng về lần cần dùng gần nhất; sau phát hành kiểm tra sử dụng, khả năng tiếp cận và bối cảnh trước khi thêm tính năng |
| Chỉ số chính tăng nhưng khiếu nại tăng | Tối ưu cục bộ, thiếu giới hạn bảo vệ hoặc loại lỗi khỏi mẫu số; tỷ lệ đẹp che khuất tác hại | Giữ cả lượt lỗi đủ điều kiện trong mẫu số, xem theo phân khúc và kiểm tra lịch trùng/mất lịch; dừng mở rộng khi vi phạm điều kiện an toàn dù tỷ lệ tự phục vụ tăng |

Các dấu hiệu này là điểm bắt đầu điều tra, không phải chẩn đoán chắc chắn. Ví dụ, backlog dài có thể chứa nghĩa vụ đã được cam kết, không chỉ ý tưởng thừa. Nhóm cần xem bối cảnh trước khi áp dụng biện pháp.

## Bài thực hành

Các số liệu dưới đây là dữ liệu giả định riêng cho từng bài. Giải độc lập từng bài, không cộng dữ liệu các bài với sản phẩm mẫu.

### Bài 1. Nối câu hỏi với công việc và quyết định

**Đầu vào:** Một sản phẩm hóa đơn muốn giảm việc nhân viên nhập tay mã thuế. PM đề xuất thêm quét ảnh. Nhóm đang có bốn việc: (a) quan sát kế toán xử lý năm hóa đơn thật đã che dữ liệu riêng tư; (b) thử khả năng đọc mã thuế từ ảnh mờ bằng một khảo sát kỹ thuật giới hạn; (c) xây đường nhập có kiểm tra và cho sửa kết quả; (d) xem tỷ lệ mã thuế sai sau phát hành. Chưa có bằng chứng ảnh mờ là nguyên nhân nhập tay chính.

**Đầu ra:** Lập bảng bốn hàng, mỗi hàng nêu câu hỏi cần trả lời, trọng tâm discovery/delivery/phần giao nhau, người cần cùng tham gia và quyết định có thể đổi. Viết một câu kết quả người dùng, không mặc định phải quét ảnh.

### Bài 2. Ngoại lệ làm thay đổi phạm vi delivery

**Đầu vào:** Luồng tự đổi lịch chỉ hỗ trợ lịch không đặt cọc, một dịch vụ, một người, cùng chi nhánh, còn hơn 24 giờ. Khi xây dựng, nhóm gặp ba ca: (a) khách còn đúng 24 giờ; (b) hai khách cùng xác nhận giờ trống cuối cùng; (c) hệ thống tích hợp chưa trả kết quả sau thời gian chờ nhưng có thể đã xử lý thành công. Kinh doanh muốn bỏ qua các ca này để giữ ngày thử đã hẹn.

**Đầu ra:** Viết ba tiêu chí Given–When–Then, một cho mỗi ca; nêu điều phải xác minh cùng kỹ thuật/kiểm thử trước thử thật và quyết định phạm vi hoặc ngày thử cần PM ghi lại. Không yêu cầu thiết kế mã nguồn.

### Bài 3. Đọc số liệu thiếu mà không tự tạo thành công

**Đầu vào:** Một luồng xuất báo cáo có 80 lượt bắt đầu đủ điều kiện đã đủ cửa sổ theo dõi 24 giờ. Có 48 lượt đã xác minh xuất thành công và không cần hỗ trợ; 12 lượt xuất thành công nhưng thiếu dữ liệu hỗ trợ; 20 lượt không xuất thành công. Ba nhóm không giao nhau và phủ đủ 80 lượt. Ngưỡng nội bộ để xem xét mở rộng là ít nhất 70% lượt tự phục vụ thành công, cùng điều kiện không có sự cố mất dữ liệu. Chưa ghi nhận sự cố, nhưng chưa hoàn tất đối soát 12 lượt.

**Đầu ra:** Tính tỷ lệ thành công đã xác minh trên toàn bộ lượt đủ điều kiện và khoảng tỷ lệ có thể có nếu chỉ còn bất định ở 12 lượt. Viết kết luận có được mở rộng ngay không và giao rõ một việc kiểm tra tiếp theo cho dữ liệu/hỗ trợ, một việc cho kỹ thuật.

### Bài 4. Tổng hợp bản quyết định của một nhóm sản phẩm

**Đầu vào:**

Dùng trường hợp đổi lịch hẹn ở phần 6. Nhóm còn năng lực cho một lát cắt chính trong chu kỳ sắp tới. Bên kinh doanh đề nghị thêm trợ lý trò chuyện; thiết kế muốn làm rõ trạng thái lịch; kỹ thuật cho biết cần xử lý an toàn khi hai người cùng chọn một chỗ.

Hãy chuẩn bị một bản quyết định ngắn, gồm:

1. Kết quả mong muốn và phân khúc bắt đầu, không dùng tên tính năng để thay cho vấn đề.
2. Hai giả định cần kiểm chứng sớm nhất; giải thích vì sao chúng quan trọng hơn các giả định còn lại.
3. Một hoạt động khám phá cho mỗi giả định, bằng chứng mong đợi và giới hạn kết luận.
4. Lát cắt giao đầu tiên, phần chưa làm và ít nhất ba trạng thái lỗi phải tính đến.
5. Cách PM, thiết kế, kỹ thuật và hỗ trợ cùng tham gia mà không biến thành chuỗi bàn giao.
6. Chỉ số chính với tử số, mẫu số, cửa sổ quan sát; hai giới hạn bảo vệ.
7. Quyết định khi quan sát 26/40 lượt thành công, không ghi nhận sự cố nghiêm trọng nhưng dữ liệu liên hệ hỗ trợ của một chi nhánh chưa đầy đủ.

Hoàn thành câu trả lời trước khi đọc phần gợi ý.

**Đầu ra:** Bản quyết định ngắn đáp ứng đủ bảy yêu cầu trên; tách quan sát, giới hạn bằng chứng và quyết định tiếp theo.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 sau khi tự làm</summary>

#### Bài 1

Kết quả có thể là “Giúp kế toán ghi nhận mã thuế chính xác với ít nhập tay hơn, vẫn kiểm tra và sửa được khi cần”. Cách viết này giữ chỗ cho giải pháp khác nếu quét ảnh không giải quyết nguyên nhân chính.

| Việc | Câu hỏi và trọng tâm | Cùng tham gia | Quyết định có thể đổi |
|---|---|---|---|
| a | Vì sao phải nhập tay, lỗi xảy ra ở đâu? Discovery | PM, thiết kế/nghiên cứu, kỹ thuật xem bằng chứng cần thiết | Chọn nguyên nhân và nhóm hóa đơn ưu tiên, có nên đầu tư quét ảnh |
| b | Đọc được ảnh mờ với mức sai chấp nhận được không? Discovery về khả thi dù có hoạt động kỹ thuật | Kỹ thuật, PM, thiết kế, kiểm thử | Thu hẹp loại ảnh, đổi cách nhập hoặc dừng phương án |
| c | Làm sao cung cấp luồng có thể kiểm tra và sửa sai? Delivery, có thể phát sinh discovery | Kỹ thuật, thiết kế, kiểm thử, PM | Cắt phạm vi mà vẫn giữ được kiểm tra/sửa; xem lại nếu phát hiện sai nghiêm trọng |
| d | Thay đổi có giảm sai mã thuế thật không? Phần giao nhau giữa học và vận hành sản phẩm | Dữ liệu, hỗ trợ, PM, thiết kế, kỹ thuật | Tiếp tục, sửa hay dừng; không chỉ kết luận đã giao xong |

Tên công việc không quyết định bản chất của nó: khảo sát kỹ thuật ở b nhằm giảm bất định trước đầu tư, còn dữ liệu ở d quay lại định hướng khám phá tiếp theo.

#### Bài 2

1. **Given** lịch chỉ còn đúng 24 giờ, **When** khách mở luồng tự đổi, **Then** không cho dùng lát cắt này, giữ lịch và chỉ đường hỗ trợ. “Đúng 24 giờ” không thỏa điều kiện “hơn 24 giờ”; cần xác minh cách tính thời điểm ở phía hệ thống.
2. **Given** hai yêu cầu cạnh tranh một chỗ, **When** cùng xác nhận, **Then** chỉ một yêu cầu được chốt; người còn lại nhận xung đột, giữ lịch cũ và được chọn lại. Cần kỹ thuật/kiểm thử xác minh cập nhật lịch và giữ chỗ không tạo trùng hoặc mất lịch.
3. **Given** chưa rõ kết quả yêu cầu, **When** hết thời gian chờ hoặc khách mở lại, **Then** hiển thị trạng thái chưa xác định và tra cứu đúng yêu cầu ban đầu; không báo thất bại chắc chắn hay tạo lần đổi mới tùy tiện. Cần xác minh gửi lặp không gây đổi nhiều lần và kết quả hiển thị cuối cùng khớp dữ liệu.

PM ghi rằng chưa mở thử thật nếu an toàn ở ca 2–3 chưa được xác minh; có thể đổi ngày thử hoặc thu hẹp sang phạm vi đã kiểm chứng được mà vẫn có giá trị, nhưng không tự hạ điều kiện an toàn. Ngày hẹn không phải bằng chứng hệ thống đã an toàn.

#### Bài 3

- Tỷ lệ thành công đã xác minh trên toàn bộ 80 lượt: **48/80 = 60%**. Đây là cận dưới trong dữ liệu đang có, chưa phải tỷ lệ cuối cùng.
- Nếu không lượt nào trong 12 lượt thiếu dữ liệu đạt điều kiện thì tỷ lệ cuối là 60%; nếu cả 12 đều đạt thì **(48 + 12)/80 = 75%**. Khoảng có thể có là **60%–75%**, không phải khoảng tin cậy thống kê; cần ít nhất 56 lượt đạt để chạm 70%, tức thêm ít nhất 8/12 lượt phải được xác minh thành công.
- Chưa đủ căn cứ mở rộng theo ngưỡng đã đặt: ngưỡng 70% nằm trong khoảng chưa xác định. Không bỏ 12 lượt khỏi mẫu số hoặc coi cả 12 là thành công chỉ vì không thấy yêu cầu hỗ trợ.
- Dữ liệu/hỗ trợ đối soát 12 mã lần thử trong cửa sổ 24 giờ rồi cập nhật báo cáo; kỹ thuật kiểm tra cảnh báo, lỗi xuất và tính toàn vẹn dữ liệu, không dùng “chưa ghi nhận sự cố” làm bảo đảm tuyệt đối. Sau đó nhóm mới xem lại điều kiện mở rộng.

#### Bài 4

Một bản quyết định đạt yêu cầu cần đủ bảy ý tương ứng:

1. **Kết quả và phân khúc:** giúp khách có lịch một dịch vụ, một người, không đặt cọc, cùng chi nhánh và còn hơn 24 giờ tự đổi lịch thành công mà không mất lịch đang có. Mục tiêu không mặc định cần xây trợ lý trò chuyện, vì bằng chứng đang chỉ tới nỗi lo mất lịch và trạng thái chưa rõ.
2. **Hai giả định ưu tiên:** khách hiểu luồng xác nhận mới; hệ thống xử lý đổi chỗ an toàn. Giả định thứ nhất có thể làm toàn bộ cải tiến không được dùng; giả định thứ hai có thể gây mất lịch hoặc trùng chỗ. Cả hai quyết định giá trị/an toàn trước khi cân nhắc mở rộng kênh hướng dẫn. Có thể chọn giả định khác nếu nêu được bằng chứng cho thấy nó rủi ro hơn.
3. **Hoạt động và giới hạn:** quan sát khách thực hiện tác vụ trên mẫu, chú ý họ có giải thích đúng trạng thái lịch cũ và bước xác nhận không; kết quả cho biết chỗ hiểu sai, không chứng minh tác động kinh doanh. Khảo sát hoặc thử kỹ thuật có giới hạn với xung đột, gửi lặp và phản hồi chậm để kiểm tra bất biến lịch; kết quả chỉ có giá trị trong phạm vi điều kiện đã thử, không tự chứng minh giá trị người dùng.
4. **Lát cắt và ngoại lệ:** cải thiện trọn luồng hiện có từ xem điều kiện đến xác nhận và tra cứu kết quả, cho phân khúc đã giới hạn; chưa làm trợ lý, lịch đặt cọc, nhiều dịch vụ/người hoặc đổi chi nhánh. Mạng chậm cần trạng thái chờ/tra cứu, gửi lặp không tạo thêm lần đổi, chỗ vừa hết giữ lịch cũ và cho chọn lại; không báo thành công khi trạng thái chưa rõ.
5. **Cùng tham gia:** kỹ thuật tham gia từ câu hỏi khả thi; thiết kế ở lại khi kiểm tra sản phẩm thật; PM giữ kết nối với kết quả và đánh đổi; hỗ trợ góp dữ liệu và chuẩn bị xử lý trường hợp chưa hỗ trợ. Cùng cập nhật một bản quyết định khi phát hiện đổi phạm vi, thay vì mỗi vai trò giao một tài liệu rồi rời đi.
6. **Đo và bảo vệ:** tử số là lượt đủ điều kiện đã xác minh đổi lịch thành công và không cần nhân viên trong 24 giờ; mẫu số là toàn bộ lượt bắt đầu đủ điều kiện đã đủ cửa sổ 24 giờ, kể cả lượt lỗi. Gộp mở lại/thử lại theo mã lần thử gắn lịch gốc; không đưa lượt chưa đủ cửa sổ vào báo cáo hoàn chỉnh. Hai giới hạn bảo vệ là không tạo lịch trùng và không làm mất lịch cũ khi đổi chưa thành công, vì tỷ lệ tự phục vụ tăng không bù được các tác hại này.
7. **Quyết định:** 26/40 là 65%, nhưng tiêu chí “không cần hỗ trợ” chưa được xác minh đầy đủ nếu một nguồn dữ liệu bị thiếu. Ghi kết quả là chưa hoàn chỉnh, giao dữ liệu/hỗ trợ đối soát nguồn thiếu và giữ riêng phần chưa quan sát được; không mặc định các lượt đó đều thành công. Chưa mở rộng chỉ dựa vào tỷ lệ này. Có thể tiếp tục thử giới hạn nếu điều kiện an toàn được đáp ứng và nhóm nêu rõ điều đang học; chưa có sự cố được ghi nhận không chứng minh an toàn tuyệt đối.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một khảo sát kỹ thuật nhỏ có thể là discovery, dù người làm đang viết mã thử?
2. Discovery và delivery song song có đòi hỏi discovery luôn đi trước đúng một sprint không? Vì sao?
3. Một prototype được người dùng thao tác thành công đã chứng minh đủ giá trị kinh doanh và an toàn hệ thống chưa?
4. Thời gian từ câu hỏi đến quyết định giảm có đủ chứng minh kết quả sản phẩm tốt hơn không? Cần xem thêm lớp tín hiệu nào?
5. Khi tắt tính năng bằng cờ phát hành, có thể coi dữ liệu đã bị thay đổi tự động được khôi phục không? Vì sao?
6. Khi bộ ba sản phẩm chưa đồng thuận, vì sao chỉ bỏ phiếu theo sở thích dễ dẫn đến quyết định yếu? Nên làm gì trước khi chốt?

<details>
<summary>Mở đáp án câu hỏi tự kiểm tra 1–6</summary>

1. Discovery được nhận diện bởi câu hỏi giảm bất định. Mã thử khảo sát khả thi giúp quyết định có nên xây hay nên thu hẹp, chưa phải khả năng sẵn sàng cung cấp cho người dùng thật.
2. Không. Độ dài việc khám phá tùy rủi ro và bằng chứng; hai trọng tâm có thể diễn ra trên các cơ hội khác nhau trong cùng tuần. Quy tắc cứng một sprint dễ biến khám phá thành chuẩn bị đặc tả thay vì hỗ trợ quyết định.
3. Chưa. Thử mẫu cung cấp bằng chứng về cách hiểu và thao tác trong điều kiện thử; giá trị thật cần hành vi/bối cảnh phù hợp, còn an toàn cần xác minh trên hệ thống và điều kiện vận hành liên quan.
4. Chưa. Đó là tín hiệu sức khỏe dòng công việc. Cần xem kết quả người dùng/doanh nghiệp và giới hạn bảo vệ, vì quyết định nhanh hơn vẫn có thể dẫn tới xây sai hoặc gây tác hại.
5. Không. Cờ phát hành chủ yếu kiểm soát khả năng tiếp tục dùng luồng; các giao dịch đã ghi nhận vẫn tồn tại. Cần phương án đối soát và xử lý dữ liệu bị ảnh hưởng, tránh đảo ngược tùy tiện giao dịch hợp lệ.
6. Sở thích không phản ánh bằng chứng hay rủi ro. Nhóm cần làm rõ điểm bất đồng, cùng xem quan sát, cân nhắc chuyên môn và thử giả định có hệ quả lớn nếu cần; sau đó người có quyền chốt ghi lựa chọn và đánh đổi để mọi người cùng thực hiện.

</details>

## Checklist nghiệm thu

- [ ] Kết quả mong muốn nêu rõ người dùng, tác vụ và thay đổi cần đạt, không chỉ tên tính năng sẽ giao.
- [ ] Quan sát, diễn giải và giả thuyết được tách; nguồn bằng chứng và giới hạn suy rộng được ghi lại.
- [ ] Mỗi câu hỏi discovery đang mở gắn với quyết định có thể đổi, cách kiểm tra và mốc xem lại.
- [ ] PM, thiết kế và kỹ thuật cùng xem bằng chứng rủi ro; các vai trò hỗ trợ cần thiết đã được mời đúng việc.
- [ ] Lát cắt đầu tiên đi hết hành trình có giá trị; phần chưa hỗ trợ và lối hỗ trợ thay thế được nêu rõ.
- [ ] Tiêu chí chấp nhận bao phủ thành công, không đủ điều kiện, xung đột, gửi lặp và kết quả chưa rõ.
- [ ] Kỹ thuật/kiểm thử đã xác minh các bất biến an toàn bắt buộc, không dùng prototype thay kiểm tra hệ thống.
- [ ] Chỉ số có tử số, mẫu số, cửa sổ quan sát, quy tắc gộp lặp; ca lỗi không bị loại để làm đẹp tỷ lệ.
- [ ] Nguồn dữ liệu hỗ trợ được đối soát; các lượt thiếu dữ liệu hiển thị là chưa xác minh, không tự coi thành công.
- [ ] Có giới hạn bảo vệ, người theo dõi, điều kiện dừng mở rộng, cách tắt luồng và xử lý riêng dữ liệu bị ảnh hưởng.
- [ ] Thay đổi phạm vi trong delivery có lý do và người chốt; phát hiện an toàn được tách khỏi ý tưởng bổ sung.
- [ ] Có người chịu trách nhiệm xem kết quả sau đủ thời gian quan sát và ghi quyết định tiếp tục, sửa, thu hẹp hoặc dừng.

## 11. Tóm tắt để áp dụng

Discovery và delivery cần chia sẻ mục tiêu, ngữ cảnh và vòng phản hồi. Discovery giúp nhóm lựa chọn việc đáng làm và giảm rủi ro; delivery tạo ra thay đổi thật để người dùng hưởng lợi và nhóm tiếp tục học. Cả hai đều cần sự tham gia của nhiều chuyên môn.

Khi bắt đầu một cơ hội, hãy làm rõ vấn đề, giả định rủi ro nhất và quyết định cần hỗ trợ. Khi chuyển sang xây dựng, giữ nguyên lý do lựa chọn, thu hẹp thành lát cắt đầu cuối và thiết kế cách đo cùng điều kiện phát hành. Khi sản phẩm đã đến tay người dùng, đối chiếu giả thuyết với dữ liệu đủ chất lượng, rồi điều chỉnh ưu tiên và lộ trình.

Câu hỏi kết thúc một vòng phối hợp không chỉ là “đã giao xong chưa?”, mà còn là: **người dùng đã đạt kết quả tốt hơn chưa, chúng ta biết điều đó bằng cách nào, và bằng chứng này thay đổi việc gì tiếp theo?**

## Tài liệu tham khảo

1. [Marty Cagan / Silicon Valley Product Group — Dual-Track Agile](https://www.svpg.com/dual-track-agile/). Tra cứu quan hệ discovery–delivery và cộng tác PM, thiết kế, kỹ thuật; đọc cả phần cập nhật giải thích giới hạn của tên gọi dual-track.
2. [Teresa Torres / Product Talk — Product Trios: What They Are, Why They Matter, and How to Get Started](https://www.producttalk.org/product-trios/). Tra cứu cách bộ ba cùng xây hiểu biết, cân bằng chuyên môn, xử lý bất đồng và tham gia cùng nhóm chịu trách nhiệm xây sản phẩm.
3. [GOV.UK Service Manual — How the discovery phase works](https://www.gov.uk/service-manual/agile-delivery/how-the-discovery-phase-works). Tra cứu cách xác định vấn đề, ràng buộc và quyết định có nên đầu tư tiếp. Tài liệu mô tả giai đoạn discovery của dịch vụ công Anh; không áp nguyên các giai đoạn đó thành quy trình bắt buộc cho nhóm sản phẩm liên tục trong bài.
